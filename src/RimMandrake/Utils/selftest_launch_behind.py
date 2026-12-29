#!/usr/bin/env python3
"""selftest_launch_behind.py - every start of a game goes through launch_behind.guarded, the one shared function.

RIMMANDRAKE_LAUNCH_GAME_BEHIND_HIS_WINDOWS_IT_STEALS_FOCUS. Offline, no Windows. Checks:
  every_start_goes_through_guarded:
  guarded_paths        in game_instance.py, every launch act (a call that carries STEAM_URL, or the _ps/_run call of a
                       function that builds a start of GAME_EXE: launch_behind.start_script or a Start-Process) sits inside a launch_behind.guarded(...)
                       argument, or in a private function that is itself reached only through one. No public function
                       (launch, fire_a, main, ...) reaches a launch act outside guarded.
  no_other_starter     no other file under src/RimMandrake starts the game itself (rungameid, a Start-Process of
                       RimWorldWin64, start_script or a WMI Win32_Process Create): every tool goes through game_instance.
  planted_paths_red    planted faults turn the two checks above red: the named game's start unguarded, either start
                       written into guarded's arguments with no lambda (it runs before the guard), a new public function
                       that starts the exe directly, and a second file that fires rungameid.
  the_guard_is_up_before_the_launch_fires, a_front_reason_starts_no_guard_and_says_why,
  a_guard_that_cannot_start_never_stops_the_launch:
                       guarded() starts the guard before the launch; with a front reason (argument or RM_LAUNCH_FRONT)
                       it starts none and says why; a guard that cannot start never stops the launch.
  start_guard_waits_for_ready, start_guard_planted_red:
                       the REAL start_guard (the checks above replace it) in a stand-in world: ok only once READY is
                       there, the full READY_S wait then `no READY`, `COULD NOT START` for no pid or an error, the
                       launch fired each time; a copy that does not wait and a copy that calls a timeout ok go red.
  a_direct_start_shows_the_window_without_activating_it:
                       start_script's text shows the window without activating it (normal with a front reason); and
  direct_starts_use_start_script
                       game_instance's direct starts (_start_direct_a, _launch_named) build their start with
                       start_script(..., front=front) and nothing writes a Start-Process of GAME_EXE; a planted
                       Start-Process start and a dropped front reason go red.
  the_guard_is_off_while_held_and_back_at_the_release, a_guard_started_on_a_held_game_starts_off,
  the_hold_readings_never_turn_unknown_into_an_answer, the_hold_hooks_fire_at_the_release,
  a_walk_is_not_ready_while_the_guard_is_on,
  lifting_his_windows_never_sets_topmost, a_launch_under_a_hold_leaves_every_guard_off:
                       the hold protocol (a hold file beside each guard log, the C# CheckHold, pause and resume, the
                       hooks in control.switch / driver_lock.release and acquire, and walk_stage.guard_off), plus that
                       Sink never passes a WS_EX_TOPMOST window as hWndInsertAfter (which pinned CONDUCTOR topmost on
                       2026-12-06) and that launching under a hold starts no guard for a held game, starts paused when
                       any local game is held, and pauses every live guard, each with planted faults.
  a_guard_ends_with_its_own_game, a_guard_costs_almost_nothing, the_pauses_never_leave_a_game_in_front,
  the_guards_check_can_read_red:
                       the guard is handed its own game and ends with it, lists no processes per tick, and pauses only
                       among game windows, each with planted faults; and the verdict of the live check
                       `focus_probe.py guards` on written records.
  a_shown_game_is_heard_and_its_music_never, only_a_game_held_for_him_is_heard, the_sound_waits_for_the_window,
  every_start_is_silent, the_next_claim_silences_a_game_that_a_walk_left_loud:
                       the sound of a game follows its window (game_sound.drive, shown, silence, follow, silent_start and the
                       hooks in driver_lock), on a stand-in game, with planted faults.
Each check above is part of a promise test of the same name on design/specs/2026-11-27-launch-behind/boundary.md.
Exit 0 all pass, 1 a check failed.
"""
import ast
import os
import re
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
sys.path.insert(0, HERE)
import launch_behind  # noqa: E402

GI = os.path.join(HERE, "game_instance.py")
FAILS = []


def check(name, ok, detail=""):
    print("%s %s%s" % ("PASS" if ok else "FAIL", name, (": " + detail) if detail else ""))
    if not ok:
        FAILS.append(name)


def _is_guarded_call(node):
    if not isinstance(node, ast.Call):
        return False
    f = node.func
    return ((isinstance(f, ast.Attribute) and f.attr == "guarded") or
                                           (isinstance(f, ast.Name) and f.id == "guarded"))


def _names(node):
    return {n.id for n in ast.walk(node) if isinstance(n, ast.Name)}


def _strs(node):
    return [n.value for n in ast.walk(node) if isinstance(n, ast.Constant) and isinstance(n.value, str)]


def unguarded_starts(source):
    """-> [(function, line, why)] for each public function that reaches a launch act outside launch_behind.guarded."""
    tree = ast.parse(source)
    funcs = {n.name: n for n in tree.body if isinstance(n, ast.FunctionDef)}
    parent = {}
    for n in ast.walk(tree):
        for c in ast.iter_child_nodes(n):
            parent[c] = n

    def inside_guarded(node):
        """True when the call runs in the body of the lambda passed as guarded's launch callback."""
        n = node
        while n in parent:
            p = parent[n]
            if isinstance(p, ast.Lambda) and n is p.body:
                arg = parent.get(p)
                if _is_guarded_call(arg) and arg.args[:1] == [p]:
                    return True
                if isinstance(arg, ast.keyword) and arg.arg == "fire" and _is_guarded_call(parent.get(arg)):
                    return True
            n = p
        return False

    acts = {}           # function -> [(line, why)] of launch acts outside guarded
    for name, fn in funcs.items():
        builds_start = (any("Start-Process" in s for s in _strs(fn)) and "GAME_EXE" in _names(fn)) or any(
            isinstance(c, ast.Call) and isinstance(c.func, ast.Attribute) and c.func.attr == "start_script"
            for c in ast.walk(fn))
        for c in ast.walk(fn):
            if not isinstance(c, ast.Call) or inside_guarded(c):
                continue
            callee = c.func.id if isinstance(c.func, ast.Name) else (c.func.attr if isinstance(c.func, ast.Attribute)
                                                                       else "")
            if "STEAM_URL" in _names(c) or any("rungameid" in s for s in _strs(c)):
                acts.setdefault(name, []).append((c.lineno, "fires the Steam URL"))
            elif builds_start and callee in ("_ps", "_run", "run", "Popen"):
                acts.setdefault(name, []).append((c.lineno, "runs a start of GAME_EXE"))
    reach = dict(acts)
    changed = True
    while changed:              # a function that calls a reaching function outside guarded reaches too
        changed = False
        for name, fn in funcs.items():
            if name in reach:
                continue
            for c in ast.walk(fn):
                if isinstance(c, ast.Call) and isinstance(c.func, ast.Name) and c.func.id in reach and \
                        not inside_guarded(c):
                    reach[name] = [(c.lineno, "calls %s outside guarded" % c.func.id)]
                    changed = True
                    break
    return [(n, w[0][0], w[0][1]) for n, w in sorted(reach.items()) if not n.startswith("_")]


START_RE = re.compile(r"rungameid|Start-Process[^\n]{0,200}(RimWorldWin64|GAME_EXE)|start_script\(|Win32_Process -MethodName Create",
                      re.I)
SCAN_SKIP = ("game_instance.py", "launch_behind.py", "fake_two_games.py", "selftest_launch_behind.py")


def other_starters(root):
    """-> [path:line] of files under root (py, sh, ps1) other than game_instance.py that start the game themselves."""
    hits = []
    for d, dirs, files in os.walk(root):
        dirs[:] = [x for x in dirs if x not in (".git", "Source", "__pycache__", "bin", "obj")]
        for fn in files:
            if not fn.endswith((".py", ".sh", ".ps1")) or fn in SCAN_SKIP or fn.startswith("selftest_"):
                continue
            p = os.path.join(d, fn)
            try:
                with open(p, encoding="utf-8", errors="replace") as f:
                    lines = f.read().splitlines()
            except OSError:
                continue
            for i, ln in enumerate(lines, 1):
                if START_RE.search(ln.split("#", 1)[0]):        # a comment that names the route starts nothing
                    hits.append("%s:%d" % (os.path.relpath(p, root), i))
    return hits


def _src():
    with open(GI, encoding="utf-8") as f:
        return f.read()


def t_every_start_goes_through_guarded():
    _guarded_paths()
    _no_other_starter()
    _planted_paths_red()


def _guarded_paths():
    bad = unguarded_starts(_src())
    check("guarded_paths", not bad, "; ".join("%s line %d %s" % b for b in bad) or "every start is guarded")


def _no_other_starter():
    hits = other_starters(os.path.join(REPO, "src", "RimMandrake"))
    check("no_other_starter", not hits, ", ".join(hits) or "only game_instance.py starts a game")


def _planted_paths_red():
    src = _src()
    a = src.replace("launch_behind.guarded(lambda: _ps(script), w.log or log, front, game=name, windowless=headless)", "(_ps(script), 'unguarded')")
    check("planted_named_start_unguarded", a != src and bool(unguarded_starts(a)),
          "%s" % (unguarded_starts(a) if a != src else "the plant did not apply"))
    for what, old in (("named", "launch_behind.guarded(lambda: _ps(script), w.log or log, front, game=name, windowless=headless)"),
                      ("steam", "launch_behind.guarded(lambda: _fire_a(sleep, clock, front), a_player_log(), front, game=DEFAULT)")):
        e = src.replace(old, old.replace("guarded(lambda: ", "guarded(", 1))     # the launch runs before guarded is called
        check("planted_%s_start_eager" % what, e != src and bool(unguarded_starts(e)),
              "%s" % (unguarded_starts(e) if e != src else "the plant did not apply"))
    b = src + "\n\ndef quick_start(flags=()):\n    _start_direct_a(list(flags))\n"
    check("planted_public_direct_start", bool(unguarded_starts(b)), "%s" % unguarded_starts(b))
    eager = src + ("\n\ndef quick_start():\n"
                   "    return launch_behind.guarded(lambda started=_start_direct_a([]): started, 'L')\n")
    hits = unguarded_starts(eager)
    check("planted_lambda_default_start_eager", any(name == "quick_start" for name, _, _ in hits), "%s" % hits)
    for label, callback, want_hit in (
            ("invoked_lambda_start_eager", "(lambda: _start_direct_a([]))()", True),
            ("nested_call_in_callback_is_deferred", "lambda: (lambda: _start_direct_a([]))()", False)):
        planted = src + ("\n\ndef quick_start():\n"
                         "    return launch_behind.guarded(%s, 'L')\n" % callback)
        hits = unguarded_starts(planted)
        check(label, any(name == "quick_start" for name, _, _ in hits) == want_hit, "%s" % hits)
    c = src.replace("launch_behind.guarded(lambda: _fire_a(sleep, clock, front), a_player_log(), front, game=DEFAULT)",
                    "(_fire_a(sleep, clock, front), 'unguarded')")
    check("planted_steam_route_unguarded", c != src and bool(unguarded_starts(c)),
          "%s" % (unguarded_starts(c) if c != src else "the plant did not apply"))
    with tempfile.TemporaryDirectory() as d:
        with open(os.path.join(d, "quick_launch.py"), "w") as f:
            f.write('import subprocess\nsubprocess.run(["cmd.exe", "/c", "start", "", "steam://rungameid/294100"])\n')
        with open(os.path.join(d, "own_start.py"), "w") as f:
            f.write('import launch_behind\nscript = launch_behind.start_script("C:\\\\G\\\\RimWorldWin64.exe", "C:\\\\G", [])\n')
        with open(os.path.join(d, "clean.py"), "w") as f:
            f.write('import game_instance\ngame_instance.launch("b")\n')
        hits = other_starters(d)
        check("planted_second_starter", sorted(hits) == ["own_start.py:2", "quick_launch.py:2"], "%s" % hits)


class _Fake:
    """start_guard replaced for one test: records the order of guard and launch."""

    def __init__(self, ok=True):
        self.calls, self.ok, self.real = [], ok, launch_behind.start_guard

    def __enter__(self):
        os.environ.pop(launch_behind.FRONT_ENV, None)
        launch_behind.start_guard = lambda log, **k: (self.calls.append(("guard", log)), (
            (True, "guard pid 1") if self.ok else (False, "guard: COULD NOT START (planted)")))[1]
        return self

    def fire(self):
        self.calls.append(("fire",))
        return "fired"

    def __exit__(self, *a):
        launch_behind.start_guard = self.real
        os.environ.pop(launch_behind.FRONT_ENV, None)


def t_the_guard_is_up_before_the_launch_fires():
    with _Fake() as f:
        r, note = launch_behind.guarded(f.fire, "L")
        check("guard_before_fire", f.calls == [("guard", "L"), ("fire",)] and r == "fired" and "behind" in note,
              "%s %r" % (f.calls, note))


def t_a_front_reason_starts_no_guard_and_says_why():
    with _Fake() as f:
        r, note = launch_behind.guarded(f.fire, "L", front="owner sitting")
        check("front_arg_no_guard", f.calls == [("fire",)] and "owner sitting" in note, "%s %r" % (f.calls, note))
    with _Fake() as f:
        os.environ[launch_behind.FRONT_ENV] = "his look at ArchBig"
        r, note = launch_behind.guarded(f.fire, "L")
        check("front_env_no_guard", f.calls == [("fire",)] and "his look" in note, "%s %r" % (f.calls, note))


DIRECT_STARTS = ("_start_direct_a", "_launch_named")      # the page: ArchBig's direct start, a named game


def direct_start_faults(source):
    """-> [why] where game_instance's own starts leave the WMI route: a direct start that does not build its script with
    launch_behind.start_script(..., front=front), or any function that writes a Start-Process of GAME_EXE."""
    try:
        tree = ast.parse(source)
    except SyntaxError as e:
        return ["the source does not parse (%s)" % e]
    funcs = {n.name: n for n in tree.body if isinstance(n, ast.FunctionDef)}
    bad = []
    for name in DIRECT_STARTS:
        fn = funcs.get(name)
        calls = [c for c in ast.walk(fn) if isinstance(c, ast.Call) and isinstance(c.func, ast.Attribute)
                 and c.func.attr == "start_script"] if fn else []
        if not calls:
            bad.append("%s builds no launch_behind.start_script" % name)
        elif not all(any(k.arg == "front" and isinstance(k.value, ast.Name) and k.value.id == "front" for k in c.keywords)
                     for c in calls):
            bad.append("%s does not hand its front reason to start_script" % name)
    for name, fn in funcs.items():
        if "GAME_EXE" in _names(fn) and any("Start-Process" in x for x in _strs(fn)):
            bad.append("%s writes a Start-Process of GAME_EXE" % name)
    return bad


def t_a_direct_start_shows_the_window_without_activating_it():
    os.environ.pop(launch_behind.FRONT_ENV, None)
    plain = launch_behind.start_script(r"C:\Program Files\G\RimWorldWin64.exe", "C:\\G", ["-a", "it's x"],
                                       env_set=[("GABP_TOKEN", "t")], env_remove=("GABP_SERVER_PORT",))
    front = launch_behind.start_script("C:\\G\\RimWorldWin64.exe", "C:\\G", [], front="owner sitting")
    check("start_through_wmi_noactivate", "-MethodName Create" in plain and "ShowWindow=[uint16]4;" in plain
          and "@('GABP_TOKEN','GABP_SERVER_PORT') -notcontains" in plain and "+ @('GABP_TOKEN=t')" in plain
          and "$q + 'it''s x' + $q" in plain and '"' not in plain and "Start-Process" not in plain, plain)
    check("start_front_shows_normal", "ShowWindow=[uint16]1;" in front, front)
    src = _src()
    bad = direct_start_faults(src)
    check("direct_starts_use_start_script", not bad, "; ".join(bad) or "%s build their start with start_script(front=front)"
          % " and ".join(DIRECT_STARTS))
    ps = ('script = launch_behind.start_script("%s\\\\%s" % (gdir, exe_in(game_dir(name))), gdir, args,',
          'script = _ps_text("Start-Process -FilePath \'%s\\\\%s\'" % (gdir, GAME_EXE), gdir, args,')
    for what, old, new in (("start_process", ps[0], ps[1]),
                           ("front_dropped", "env_remove=(\"GABP_SERVER_PORT\", \"GABP_TOKEN\"), front=front)",
                            "env_remove=(\"GABP_SERVER_PORT\", \"GABP_TOKEN\"))")):
        planted = src.replace(old, new, 1)
        check("planted_direct_start_red:" + what, planted != src and bool(direct_start_faults(planted)),
              "%s" % (direct_start_faults(planted) if planted != src else "the plant did not apply"))


def t_a_guard_that_cannot_start_never_stops_the_launch():
    with _Fake(ok=False) as f:
        r, note = launch_behind.guarded(f.fire, "L")
        check("guard_failure_still_launches", f.calls == [("guard", "L"), ("fire",)] and r == "fired"
              and "COULD NOT START" in note, "%s %r" % (f.calls, note))


def _guard_world(sg_name, ready_after, spawn="pid"):
    """The real start_guard (or a planted copy, by name) in a stand-in world: the scratch folder is a temp folder, the
    hidden start returns a pid (or None, or raises), and the guard writes its READY after `ready_after` sleeps (None:
    never). The clock moves 0.2 s per sleep. -> readings: ok, note, sleeps, seconds waited, READY there when it returned,
    and through guarded(): whether the launch fired and whether READY was there when it fired."""
    import shutil
    seams = ("_storage", "win_path", "_exe", "_spawn_hidden")
    saved = {k: getattr(launch_behind, k) for k in seams}
    tmp = tempfile.mkdtemp(prefix="lb_guard_")
    w = {"sleeps": 0, "now": 1000.0, "ready": None}

    def spawn_hidden(argv):
        if spawn == "raise":
            raise OSError("planted: no WMI")
        w["ready"] = argv[-1]
        return None if spawn == "none" else 4242

    def sleep(s):
        w["sleeps"] += 1
        w["now"] += s
        if ready_after is not None and w["sleeps"] >= ready_after and w["ready"]:
            open(w["ready"], "w").close()

    try:
        launch_behind._storage = lambda: tmp
        launch_behind.win_path = lambda p: p
        launch_behind._exe = lambda n: n
        launch_behind._spawn_hidden = spawn_hidden
        sg = getattr(launch_behind, sg_name)
        ok, note = sg("L", sleep=sleep, clock=lambda: w["now"])
        out = {"ok": ok, "note": note, "sleeps": w["sleeps"], "waited": round(w["now"] - 1000.0, 1),
               "ready_at_return": bool(w["ready"]) and os.path.exists(w["ready"])}
        for f in os.listdir(tmp):
            if f.endswith(".ready"):
                os.remove(os.path.join(tmp, f))
        w.update(sleeps=0, now=1000.0, ready=None)
        real, fired = launch_behind.start_guard, []
        launch_behind.start_guard = lambda log, **k: sg(log, sleep=sleep, clock=lambda: w["now"])
        os.environ.pop(launch_behind.FRONT_ENV, None)
        try:
            r, gnote = launch_behind.guarded(lambda: fired.append(bool(w["ready"]) and os.path.exists(w["ready"]))
                                             or "fired", "L")
        finally:
            launch_behind.start_guard = real
        out.update(fired=r == "fired", ready_when_fired=fired[:1] == [True], guarded_note=gnote)
        return out
    finally:
        for k, v in saved.items():
            setattr(launch_behind, k, v)
        shutil.rmtree(tmp, ignore_errors=True)


def _start_guard_ready_reds(sg_name):
    """-> the readings of the stand-in world that break the promise (empty: it keeps it)."""
    bad = []
    a = _guard_world(sg_name, ready_after=3)
    if not (a["ok"] and a["ready_at_return"] and a["sleeps"] >= 3 and a["fired"] and a["ready_when_fired"]
            and "behind" in a["guarded_note"]):
        bad.append(("READY after 3 polls", a))
    b = _guard_world(sg_name, ready_after=None)
    if not (not b["ok"] and "no READY" in b["note"] and b["waited"] >= launch_behind.READY_S and b["fired"]
            and "no READY" in b["guarded_note"]):
        bad.append(("no READY ever", b))
    for spawn in ("none", "raise"):
        c = _guard_world(sg_name, ready_after=1, spawn=spawn)
        if not (not c["ok"] and "COULD NOT START" in c["note"] and c["fired"] and "COULD NOT START" in c["guarded_note"]):
            bad.append(("hidden start " + spawn, c))
    return bad


def _planted_start_guard(name, old, new):
    """Define launch_behind.<name>: a copy of the real start_guard with one fault planted (old -> new)."""
    import inspect
    src = inspect.getsource(launch_behind.start_guard)
    assert src.count(old) == 1, "the plant's anchor is found %d times: %s" % (src.count(old), old)
    exec(compile(src.replace(old, new).replace("def start_guard(", "def %s(" % name, 1), "<planted>", "exec"),
         launch_behind.__dict__)


def t_start_guard_waits_for_ready():
    """the-guard-is-up-before-the-launch-fires and a-guard-that-cannot-start-never-stops-the-launch, on the REAL
    start_guard (the tests above replace it): it returns ok only once READY is there, waits READY_S for it, and says
    `no READY` or `COULD NOT START` while the launch still fires. Two planted copies must turn it red."""
    bad = _start_guard_ready_reds("start_guard")
    check("start_guard_waits_for_ready", not bad, "%d of 4 cases broken%s" % (len(bad), "".join(
        "; %s: %s" % (c, r) for c, r in bad)))
    plants = (("_planted_no_wait", "if os.path.exists(ready):", "if True:"),
              ("_planted_timeout_ok", 'return False, "guard: no READY', 'return True, "guard: no READY'))
    for name, old, new in plants:
        try:
            _planted_start_guard(name, old, new)
            red = _start_guard_ready_reds(name)
        except AssertionError as e:     # the anchor moved: the plant is not planted, so it proves nothing
            red = []
            print("  (plant %s not planted: %s)" % (name, e))
        finally:
            launch_behind.__dict__.pop(name, None)
        check("start_guard_planted_red:" + name, bool(red), "%d of 4 cases broken: %s" % (
            len(red), ", ".join("%s (ok %s, waited %s s)" % (c, r["ok"], r["waited"]) for c, r in red)))


def _probe_rows(old_fg_idle, idle_on_rows=True):
    """A stand-in probe record (focus_probe's rows): his window (h 1) in front at the start, the other game (h 50, open
    before the launch) and the new game (h 99, below his windows). From sample 10 the other game is in front for 20
    samples; the first of them reads `old_fg_idle` ms since his last input (the 2026-11-27 case: Steam's "Launching..."
    closed and Windows handed the foreground to ArchSmall)."""
    his = {"h": 1, "pid": 10, "name": "firefox", "title": "his page"}
    other = {"h": 50, "pid": 20, "name": "RimWorldWin64", "title": "RimWorld by Ludeon Studios"}
    new = {"h": 99, "pid": 30, "title": "RimWorld by Ludeon Studios", "z": 9, "new": True, "iconic": False, "start_below": 0}
    rows = [{"k": "start", "t": 0, "fg": his, "onscreen": [his, other], "existed": [1, 50]}]
    for i in range(40):
        fg = other if 10 <= i < 30 else his
        row = {"k": "s", "t": 100 * (i + 1), "fg": fg, "watched": [new]}
        if idle_on_rows:
            row["idle"] = (old_fg_idle + 100 * (i - 10)) if 10 <= i < 30 else 5000 + 100 * i
        rows.append(row)
    return rows


def t_the_probe_sees_the_other_game_handed_the_foreground():
    """LIVE line 1 (the window in front before the launch is in front at each sample), read by focus_probe.judge: the
    other game brought forward with no input of his (the guard's own rule) is a steal; his own click on it is not."""
    import focus_probe
    handed = focus_probe.judge(_probe_rows(5000))
    clicked = focus_probe.judge(_probe_rows(60))
    check("probe_other_game_handed_is_red", handed["verdict"] == "RED" and handed["steal_samples"] == 20,
          "verdict %s, %s steal samples of 20, %s other" % (handed["verdict"], handed.get("steal_samples"),
                                                           handed.get("other_fg_samples")))
    check("probe_his_click_on_the_other_game_is_green", clicked["verdict"] == "GREEN" and clicked["other_fg_samples"] == 20,
          "verdict %s, %s other samples of 20" % (clicked["verdict"], clicked.get("other_fg_samples")))
    rule = "SinceInput() > %d" % getattr(focus_probe, "NO_INPUT_MS", -1)
    check("probe_and_guard_share_the_no_input_bound", rule in launch_behind.CS and '\\"idle\\":" + SinceInput()'
          in launch_behind.CS, "%r in the guard, and the probe's sample carries idle" % rule)


def t_the_guard_watches_a_one_seven_game():
    """RimWorld 1.7 runs as RimWorld.exe (ArchBig, 1.7.5028, since 2026-12-03 13:38 PST). A guard that read only
    RimWorldWin64 processes saw no new game: it never ended on the game's exit and never treated a 1.7 window by its
    process. Each process name of game_instance.GAME_EXES is watched and read."""
    import game_instance
    names = [x[:-4] for x in game_instance.GAME_EXES]
    cs = launch_behind.CS
    check("guard_watches_every_game_exe", all(n in launch_behind.WATCH for n in names), "WATCH %s, games %s" % (launch_behind.WATCH, names))
    check("guard_reads_every_game_process", 'GetProcessesByName("RimWorldWin64")' not in cs
          and "GetProcesses()" in _cs_body(cs, "GameProcs") and "in gwatch" in _cs_body(cs, "GameProcs"),
          "the guard's process reads take their names from WATCH")


# ---- the hold: the guard is OFF while a game is held for him, and back at the release (owner, 2026-12-05) ------------
class _World:
    """A stand-in guard folder with live guards. Each `sleep` lets every simulated guard answer its hold file the way the
    C# of an older build does (one `pause` line when the file appears, one `resume` line when it goes), or with
    per_game as this build does (a line per change of the held set, naming the set); a deaf guard never answers. `look` is the tasklist reading per pid: alive, gone or unknown."""

    def __init__(self, n=1, deaf=(), procs=None, per_game=False):
        import json
        import time
        self.json, self.d, self.now = json, tempfile.mkdtemp(prefix="lb_hold_"), 1000.0
        self.deaf, self.procs, self.guards, self.per_game = set(deaf), dict(procs or {}), [], per_game
        t = time.time()
        for i in range(n):
            stem = "guard_2026120%d_%d" % (i, i)
            pid = 7000 + i
            self.guards.append({"stem": stem, "pid": pid, "paused": False, "games": []})
            self.procs.setdefault(pid, "alive")
            with open(os.path.join(self.d, stem + ".ready"), "w"):
                pass
            os.utime(os.path.join(self.d, stem + ".ready"), (t, t))
            self.line(stem, {"k": "ready", "pid": pid})

    def line(self, stem, rec):
        with open(os.path.join(self.d, stem + ".jsonl"), "a", encoding="utf-8") as f:
            f.write(self.json.dumps(rec) + "\n")

    def sleep(self, s):
        self.now += s
        for g in self.guards:
            if g["pid"] in self.deaf:
                continue
            hold = os.path.join(self.d, g["stem"] + ".hold")
            on = os.path.exists(hold)
            if self.per_game:           # a guard of this build: one line per change of the set, with the set
                games = sorted(launch_behind._read_hold(hold) or ())
                if games != g["games"]:
                    g.update(games=games, paused=on)
                    self.line(g["stem"], {"k": "pause" if on else "resume", "games": games})
            elif on != g["paused"]:
                g["paused"] = on
                self.line(g["stem"], {"k": "pause" if on else "resume"})

    def clock(self):
        return self.now

    def look(self, pid):
        return self.procs.get(pid, "gone")

    def kw(self):
        return dict(d=self.d, look=self.look, sleep=self.sleep, clock=self.clock)

    def held(self, stem):
        return os.path.exists(os.path.join(self.d, stem + ".hold"))

    def done(self):
        import shutil
        shutil.rmtree(self.d, ignore_errors=True)


def _planted(name, fn, old, new):
    """Define launch_behind.<name>: a copy of launch_behind.<fn> with one fault planted (old -> new)."""
    import inspect
    src = inspect.getsource(getattr(launch_behind, fn))
    assert src.count(old) == 1, "the plant's anchor is found %d times: %s" % (src.count(old), old)
    exec(compile(src.replace(old, new).replace("def %s(" % fn, "def %s(" % name, 1), "<planted>", "exec"),
         launch_behind.__dict__)


def _hold_bad(pause_fn="pause", resume_fn="resume", state_fn="guard_state"):
    """-> (cases read, [the readings that break the promise]) of the stand-in world. A planted function is passed by name;
    guard_state is swapped in for the run when it is planted."""
    L = launch_behind
    P, R = getattr(L, pause_fn), getattr(L, resume_fn)
    real_gs = L.guard_state
    L.guard_state = getattr(L, state_fn)
    bad, n = [], 0

    def case(label, ok, got):
        nonlocal n
        n += 1
        if not ok:
            bad.append("%s: %s" % (label, got))

    try:
        # 1 a live guard: the walk pauses it, with the guard's own `pause` line behind it
        w = _World()
        r = P("a", **w.kw())
        case("pause: a live guard goes off", r["off"] and w.held(w.guards[0]["stem"]) and w.guards[0]["paused"], r)
        # 2 still held (pipe off stays): resume changes nothing
        r = R("a", hold_state=lambda g: "held", **w.kw())
        case("resume: held stays off", not r["resumed"] and w.guards[0]["paused"] and w.held(w.guards[0]["stem"]), r)
        # 3 could not look at the hold: never read as free
        r = R("a", hold_state=lambda g: "unknown", **w.kw())
        case("resume: unknown hold changes nothing", not r["resumed"] and w.guards[0]["paused"], r)
        # 4 released: the guard is back, by its own `resume` line
        r = R("a", hold_state=lambda g: "free", **w.kw())
        case("resume: free turns it back on", r["resumed"] and not w.guards[0]["paused"]
             and not w.held(w.guards[0]["stem"]), r)
        w.done()
        # 5 two games held: releasing one leaves the other's pause
        w = _World()
        P("a", **w.kw())
        P("b", **w.kw())
        r = R("a", hold_state=lambda g: "free", **w.kw())
        case("resume: game b still holds the guard off", w.guards[0]["paused"] and not r["resumed"], r)
        R("b", hold_state=lambda g: "free", **w.kw())
        case("resume: the last release turns it on", not w.guards[0]["paused"], w.guards[0])
        w.done()
        # 6 two guards (a guard of the other game pins his window too): both go off
        w = _World(n=2)
        r = P("a", **w.kw())
        case("pause: every live guard goes off", r["off"] and all(g["paused"] for g in w.guards), r)
        w.done()
        # 7 an older guard that never answers is not off
        w = _World(deaf={7000})
        r = P("a", **w.kw())
        case("pause: a deaf guard is not off", not r["off"] and not r["unknown"], r)
        w.done()
        # 8 could not look at the process: never gone, never off
        w = _World(procs={7000: "unknown"})
        r = P("a", **w.kw())
        case("pause: an unreadable process is not off", not r["off"] and r["unknown"], r)
        w.done()
        # 9 a gone guard, an ended guard: nothing to turn off
        w = _World(procs={7000: "gone"})
        r = P("a", **w.kw())
        case("pause: a gone guard counts as off", r["off"] and not w.held(w.guards[0]["stem"]), r)
        w.done()
        w = _World()
        w.line(w.guards[0]["stem"], {"k": "end", "why": "bound"})
        r = P("a", **w.kw())
        case("pause: an ended guard counts as off", r["off"], r)
        w.done()
        # 10 an unreadable log is unknown, never gone
        w = _World()
        os.remove(os.path.join(w.d, w.guards[0]["stem"] + ".jsonl"))
        r = P("a", **w.kw())
        case("pause: an unreadable log is not off", not r["off"] and r["unknown"], r)
        w.done()
        # 11 no guard at all: nothing to turn off, and it is said
        w = _World(n=0)
        r = P("a", **w.kw())
        case("pause: no guard", r["off"] and "0 paused" in r["line"], r)
        w.done()
        # 12 a resume nobody answers is not "resumed"
        w = _World()
        P("a", **w.kw())
        w.deaf.add(7000)
        r = R("a", hold_state=lambda g: "free", **w.kw())
        case("resume: a deaf guard is not resumed", not r["resumed"], r)
        w.done()
    finally:
        L.guard_state = real_gs
    return n, bad


def t_the_guard_is_off_while_held_and_back_at_the_release():
    """Promises hold_off_and_resume: pause/resume in the stand-in world, then planted faults both ways."""
    n, bad = _hold_bad()
    check("hold_off_and_resume", not bad, "%d of %d cases broken%s" % (len(bad), n, "".join("; " + b for b in bad)))
    plants = (
        ("_p_left_on", "pause", "_change(g, True,", "_change(g, False,"),                    # guard left on during a hold
        ("_p_no_resume", "resume", "_change(g, False,", "_change(g, True,"),                  # not resumed after release
        ("_p_resume_ignores_hold", "resume", "hs = (hold_state or hold_state_of)(game)", 'hs = "free"'),  # resumes while held
        ("_p_resume_unknown", "resume", 'if hs != "free":', 'if hs == "held":'),              # unknown read as free
    )
    for name, fn, old, new in plants:
        try:
            _planted(name, fn, old, new)
            if fn == "pause":
                red = _hold_bad(pause_fn=name)
            else:
                red = _hold_bad(resume_fn=name)
        except AssertionError as e:
            red = (0, [])
            print("  (plant %s not planted: %s)" % (name, e))
        finally:
            launch_behind.__dict__.pop(name, None)
        check("hold_planted_red:" + name, bool(red[1]), "%d of %d cases broken: %s" % (len(red[1]), red[0], "; ".join(
            b.split(":")[0] + ":" + b.split(":")[1] for b in red[1][:4])))
    gs_plants = (
        ("_g_unknown_is_gone", 'if alive == "gone":', 'if alive != "alive":'),                  # unknown process read as gone
        ("_g_file_is_pause", "if has_file and acked_pause:", "if has_file:"),                    # a file with no `pause` line
        ("_g_no_line_is_off", 'if recs[-1].get("k") == "end":', 'if recs[-1].get("k") in ("end", "ready"):'),
    )
    for name, old, new in gs_plants:
        try:
            _planted(name, "guard_state", old, new)
            red = _hold_bad(state_fn=name)
        except AssertionError as e:
            red = (0, [])
            print("  (plant %s not planted: %s)" % (name, e))
        finally:
            launch_behind.__dict__.pop(name, None)
        check("hold_planted_red:" + name, bool(red[1]), "%d of %d cases broken: %s" % (len(red[1]), red[0], "; ".join(
            b.split(":")[0] + ":" + b.split(":")[1] for b in red[1][:4])))


def t_a_guard_started_on_a_held_game_starts_off():
    """A guard started on a game that is already held for him does not push his window back: its hold file is there before
    the guard is, and the note says it is off. A hold that cannot be read leaves it ON and says COULD NOT LOOK."""
    out = {}
    for hs in ("held", "free", "unknown"):
        seen = {}
        saved = {k: getattr(launch_behind, k) for k in ("_storage", "win_path", "_exe", "_spawn_hidden", "_letter")}
        tmp = tempfile.mkdtemp(prefix="lb_start_")
        try:
            launch_behind._storage = lambda: tmp
            launch_behind.win_path = lambda p: p
            launch_behind._exe = lambda n: n
            launch_behind._letter = lambda g: str(g)

            def spawn(argv):
                seen["hold_at_spawn"] = os.path.exists(argv[-2])
                open(argv[-1], "w").close()
                return 4242
            launch_behind._spawn_hidden = spawn
            ok, note = launch_behind.start_guard("L", sleep=lambda s: None, clock=lambda: 0.0, game="b",
                                                 hold_state=lambda g: hs)
            out[hs] = (ok, note, seen.get("hold_at_spawn"))
        finally:
            for k, v in saved.items():
                setattr(launch_behind, k, v)
            import shutil
            shutil.rmtree(tmp, ignore_errors=True)
    h, f, u = out["held"], out["free"], out["unknown"]
    check("start_on_a_held_game_is_off", h[0] and h[2] is True and "guard OFF" in h[1]
          and f[2] is False and "guard OFF" not in f[1] and u[2] is False and "COULD NOT LOOK" in u[1],
          "held: hold file before the guard %s, free: %s, unknown: %s (3 cases read)" % (h[2], f[2], u[2]))


def t_the_hold_readings_never_turn_unknown_into_an_answer():
    """hold_state_of and proc_state: a reading that could not look is "unknown", never free/held and never gone."""
    L = launch_behind
    hs = lambda r: L.hold_state_of("a", query=(lambda g: r) if not isinstance(r, Exception) else (_ for _ in ()).throw(r))
    cases = [({"state": "FREE"}, "free"), ({"state": "HELD", "pipe_hold": "x"}, "held"), ({"state": "HIS_HOLD"}, "held"),
             ({"state": "HELD", "owner_hold": {"a": 1}}, "held"), ({"state": "UNKNOWN", "cause": "no lock"}, "unknown"),
             ({"state": "FREE", "cause": "unreadable"}, "unknown"), (None, "unknown"), ("x", "unknown")]
    bad = [(r, want, hs(r)) for r, want in cases if hs(r) != want]
    try:
        raised = L.hold_state_of("a", query=lambda g: 1 / 0)
    except Exception as e:      # noqa: BLE001
        raised = "raised %s" % e
    check("hold_state_reads", not bad and raised == "unknown", "%d of %d cases broken %s; query raising: %s" % (
        len(bad), len(cases), bad, raised))

    class R_:
        def __init__(self, rc=0, out=""):
            self.returncode, self.stdout = rc, out

    def run(r):
        def f(*a, **k):
            if isinstance(r, Exception):
                raise r
            return r
        return f
    rows = [("alive", R_(0, '"powershell.exe","77","Services","0","50 K"\n'), "alive"),
            ("other program on the pid", R_(0, '"notepad.exe","77","Console","1","9 K"\n'), "gone"),
            ("no tasks", R_(0, "INFO: No tasks are running which match the specified criteria.\n"), "gone"),
            ("rc 1", R_(1, ""), "unknown"), ("empty output", R_(0, ""), "unknown"),
            ("garbage", R_(0, "tasklist: something else\n"), "unknown"),
            ("timeout", subprocess_timeout(), "unknown"), ("not found", FileNotFoundError("tasklist"), "unknown")]
    bad = [(w, got) for w, r, want in rows for got in [L.proc_state(77, run=run(r))] if got != want]
    check("proc_state_reads", not bad, "%d of %d cases broken: %s" % (len(bad), len(rows), bad))
    try:
        _planted("_ps_empty_is_gone", "proc_state", 'if "no tasks" in (r.stdout or "").lower():',
                 'if "no tasks" in (r.stdout or "").lower() or not (r.stdout or "").strip():')
        _planted("_ps_rc_is_gone", "proc_state", "if r.returncode != 0:\n        return \"unknown\"",
                 "if r.returncode != 0:\n        return \"gone\"")
        res = {}
        for name in ("_ps_empty_is_gone", "_ps_rc_is_gone"):
            f = getattr(L, name)
            res[name] = [w for w, r, want in rows if f(77, run=run(r)) != want]
    finally:
        L.__dict__.pop("_ps_empty_is_gone", None)
        L.__dict__.pop("_ps_rc_is_gone", None)
    check("proc_state_planted_red", all(res.values()), "planted faults read wrong on: %s" % res)


def subprocess_timeout():
    import subprocess
    return subprocess.TimeoutExpired("tasklist", 30)


def _exec_planted(module, name, fn, old, new):
    """Define module.<name>: a copy of module.<fn> with one fault planted (old -> new)."""
    import inspect
    src = inspect.getsource(getattr(module, fn))
    assert src.count(old) == 1, "the plant's anchor is found %d times: %s" % (src.count(old), old)
    exec(compile(src.replace(old, new).replace("def %s(" % fn, "def %s(" % name, 1), "<planted>", "exec"), module.__dict__)


def _hooks_bad(switch_name="switch", release_name="release"):
    """-> (cases read, [readings that break the promise]): control.<switch_name> and driver_lock.<release_name>, with
    launch_behind.resume replaced by a recorder, the control store and the lock a temp file."""
    import shutil
    rim = os.path.join(HERE, "..", "rimflow")
    if rim not in sys.path:
        sys.path.insert(0, rim)
    import control
    import driver_lock
    import game_lock
    L = launch_behind
    calls, bad, n = [], [], 0

    def case(label, ok, got):
        nonlocal n
        n += 1
        if not ok:
            bad.append("%s: %s" % (label, got))

    real_resume, real_pause, real_sw, real_gr = L.resume, L.pause, control._switch, control._guard_resume
    real_gol = game_lock.game_of_lock
    sw, rel = getattr(control, switch_name), getattr(driver_lock, release_name)
    tmp = tempfile.mkdtemp(prefix="lb_dl_")
    lock = os.path.join(tmp, "driver.lock")
    try:
        L.resume = lambda g, **k: calls.append(g) or {"resumed": True, "line": "guard ON again for %s" % g}
        L.pause = lambda g, **k: {"off": True, "unknown": False, "line": "guard OFF for %s" % g}
        control._switch = lambda *a, **k: {"act": None, "replayed": False, "had": True, "still": [], "cancelled": []}
        # control.switch: `pipe on game:b` on the real store (p None) resumes; every other switch does not
        for label, args, kw, want in (
                ("pipe on game:b", ("game:b", False, "why"), {}, ["b"]),
                ("pipe off game:b", ("game:b", True, "why"), {}, []),
                ("pipe on a mod", ("mod:X", False, "why"), {}, []),
                ("pipe on game:b on a test store", ("game:b", False, "why"), {"p": "/nonexistent/test.db"}, [])):
            del calls[:]
            try:
                r = sw(*args, **kw)
            except Exception as e:      # noqa: BLE001
                r = e
            case("control: " + label, calls == want and (not want or "ON again" in str((r or {}).get("guard"))), (calls, r))
        # a guard that raises never fails the pipe act
        L.resume = lambda g, **k: 1 / 0
        r = sw("game:b", False, "why")
        case("control: a failing guard does not fail the act", isinstance(r, dict) and "COULD NOT RESUME" in str(r.get("guard")), r)
        # driver_lock.release: his OWNER lock resumes; another seat's, a refused release and a no-game lock do not
        L.resume = lambda g, **k: calls.append(g) or {"resumed": True, "line": "guard ON again for %s" % g}
        game_lock.game_of_lock = lambda path: "b" if path == lock else None
        me = driver_lock.my_identity()
        for seat, want in (("OWNER", ["b"]), ("BENCH", [])):
            del calls[:]
            took = driver_lock.acquire(lock, seat, "walk", me)
            r = rel(lock, seat, me) if took.get("ok") else took
            case("driver_lock: release of a %s lock" % seat, took.get("ok") and r.get("ok") and calls == want
                 and (not want or "ON again" in str(r.get("guard"))), (calls, r))
        del calls[:]
        driver_lock.acquire(lock, "OWNER", "walk", me)
        r = rel(lock, "BENCH", dict(me, pid=1))
        case("driver_lock: a refused release", not r["ok"] and not calls, (calls, r))
        driver_lock.release(lock, "OWNER", me)
        del calls[:]
        game_lock.game_of_lock = lambda path: None
        driver_lock.acquire(lock, "OWNER", "walk", me)
        r = rel(lock, "OWNER", me)
        case("driver_lock: a lock that is no game's", r["ok"] and not calls and not r.get("guard"), (calls, r))
        L.resume = lambda g, **k: 1 / 0
        game_lock.game_of_lock = lambda path: "b"
        driver_lock.acquire(lock, "OWNER", "walk", me)
        r = rel(lock, "OWNER", me)
        case("driver_lock: a failing guard does not fail the release", r["ok"] and "COULD NOT RESUME" in str(r.get("guard")), r)
    finally:
        L.resume, L.pause, control._switch, control._guard_resume = real_resume, real_pause, real_sw, real_gr
        game_lock.game_of_lock = real_gol
        shutil.rmtree(tmp, ignore_errors=True)
    return n, bad


def t_the_hold_hooks_fire_at_the_release():
    """`pipe on game:<g>` (control.switch, off=False, the real store) and the release of an OWNER lock
    (driver_lock.release) call launch_behind.resume for that game; `pipe off`, a mod, a test store, another seat's lock,
    a refused release and a lock that is no game's do not; a guard that fails never fails the act. Planted faults: a
    hook removed, and a hook that fires on the wrong act."""
    import control
    import driver_lock
    n, bad = _hooks_bad()
    check("hold_hooks_fire_at_the_release", not bad, "%d of %d cases broken%s" % (len(bad), n, "".join("; " + b for b in bad)))
    plants = (("control", "switch", "_h_sw_no_hook", "if not off and scope.startswith", "if False and scope.startswith"),
              ("control", "switch", "_h_sw_on_off", "if not off and scope.startswith", "if scope.startswith"),
              ("driver_lock", "release", "_h_rel_no_hook", 'cur.get("seat") == "OWNER":', "False:"),
              ("driver_lock", "release", "_h_rel_any_seat", 'cur.get("seat") == "OWNER":', "True:"))
    for modname, fn, name, old, new in plants:
        mod = control if modname == "control" else driver_lock
        try:
            _exec_planted(mod, name, fn, old, new)
            red = _hooks_bad(**({"switch_name": name} if modname == "control" else {"release_name": name}))
        except AssertionError as e:
            red = (0, [])
            print("  (plant %s not planted: %s)" % (name, e))
        finally:
            mod.__dict__.pop(name, None)
        check("hold_hooks_planted_red:" + name, bool(red[1]), "%d of %d cases broken: %s" % (len(red[1]), red[0], "; ".join(
            b.split(":")[0] + ":" + b.split(":")[1] for b in red[1][:3])))


def _walk_bad(fn_name="guard_off"):
    """-> (cases read, [readings that break the promise]) of walk_stage.<fn_name> with a stand-in pause, and of stage_main's
    order (R.stage, then guard_off, then the READY print that carries its line)."""
    import walk_stage
    bad, n = [], 0
    f = getattr(walk_stage, fn_name)
    rows = (("off", {"off": True, "unknown": False, "line": "guard OFF for ArchSmall (1 paused, 0 ended, 0 gone)"}, None),
            ("still on", {"off": False, "unknown": False, "line": "guard NOT OFF for ArchSmall: x running"}, walk_stage.EX_FAULT),
            ("could not look", {"off": False, "unknown": True, "line": "guard: COULD NOT LOOK (x)"}, walk_stage.EX_BLIND))
    for label, got, want in rows:
        n += 1
        try:
            line = f("b", pause=lambda g, got=got: got)
            code = None
        except walk_stage.Stop as e:
            line, code = None, e.code
        ok = (code is None and "OFF" in (line or "") and "pipe on game:b" in line) if want is None else (code == want)
        if not ok:
            bad.append("%s: line %r code %r (want %r)" % (label, line, code, want))
    src = open(os.path.join(HERE, "walk_stage.py"), encoding="utf-8").read()
    i = src.find("r = R.stage(cfg)")       # the guard call (kept on under --keep-guard) between the staging and READY
    j, k = src.find("guard_off(letter)", max(i, 0)), src.find('print("READY %s on %s: save')
    n += 1
    if not (0 < i < j < k and "total, guard)" in src[k:k + 400]):
        bad.append("stage_main order: stage %d, guard_off %d, READY %d" % (i, j, k))
    return n, bad


def t_a_walk_is_not_ready_while_the_guard_is_on():
    """walk_stage ends its staging with the launch guard OFF for its game, and READY says so; a guard that is still on is
    NOT READY (exit 1), a guard that could not be looked at is NOT READY (exit 2). Planted faults: the check ignores a
    guard that is on, and reads "could not look" as a fault."""
    import walk_stage
    n, bad = _walk_bad()
    check("a_walk_is_not_ready_while_the_guard_is_on", not bad, "%d of %d cases broken%s" % (len(bad), n, "".join("; " + b for b in bad)))
    plants = (("_w_ignores_on", 'if not got["off"]:', "if False:"),
              ("_w_unknown_is_fault", "EX_BLIND if got[\"unknown\"] else EX_FAULT", "EX_FAULT"))
    for name, old, new in plants:
        try:
            _exec_planted(walk_stage, name, "guard_off", old.replace('\\"', '"'), new.replace('\\"', '"'))
            red = _walk_bad(name)
        except AssertionError as e:
            red = (0, [])
            print("  (plant %s not planted: %s)" % (name, e))
        finally:
            walk_stage.__dict__.pop(name, None)
        check("walk_planted_red:" + name, bool(red[1]), "%d of %d cases broken: %s" % (len(red[1]), red[0], "; ".join(red[1][:2])))


def _sink_topmost_faults(cs):
    """-> [why] where RmWin.Sink could promote a non-topmost window to WS_EX_TOPMOST (2026-12-06: passing a topmost
    window such as Shell_TrayWnd from ZOrder() as hWndInsertAfter in SetWindowPos pinned his CONDUCTOR terminal
    always-on-top)."""
    bad = []
    if not re.search(r"GetWindowLong\s*\(\s*IntPtr\s+\w+\s*,\s*int\s+\w+\s*\)", cs):
        bad.append("no GetWindowLong import to read WS_EX_TOPMOST")
    if not re.search(r"IsTopmost\s*\(\s*IntPtr\s+\w+\s*\)", cs) or "-20" not in cs or ("0x00000008" not in cs and "0x8" not in cs):
        bad.append("no IsTopmost(IntPtr) reading GWL_EXSTYLE (-20) & WS_EX_TOPMOST (0x8)")
    m_sink = re.search(r"static\s+void\s+Sink\s*\([^{]+\{(.*?)\n  \}", cs, re.S)
    if not m_sink:
        return bad + ["Sink() not found in CS"]
    sink = m_sink.group(1)
    if "gi > 0 ? z[gi - 1] : IntPtr.Zero" in sink:
        bad.append("Sink uses raw z[gi - 1] without skipping WS_EX_TOPMOST windows")
    if not re.search(r"\bIntPtr\s+after\s*=\s*LiftAnchor\s*\(\s*z\s*,\s*gi\s*\)\s*;", sink):
        bad.append("Sink does not initialize its insert-after anchor with LiftAnchor(z, gi)")
    moves = re.findall(r"\bSetWindowPos\s*\(\s*w\s*,\s*([^;]+)", sink)
    lifts = [move for move in moves if not re.match(r"new\s+IntPtr\s*\(\s*-2\s*\)\s*,", move)]
    if not lifts or any(not re.match(r"after\s*,", move) for move in lifts):
        bad.append("Sink must pass after as hWndInsertAfter when lifting a window")
    if not re.search(r"\|\|\s*IsTopmost\(w\)\s*\)\s*continue\s*;", sink):
        bad.append("Sink does not skip or guard IsTopmost(w)")
    if "new IntPtr(-2)" not in sink:
        bad.append("Sink has no HWND_NOTOPMOST (-2) guard if a lifted window became topmost")
    m_la = re.search(r"static\s+IntPtr\s+LiftAnchor\s*\([^{]+\{(.*?)\n  \}", cs, re.S)
    if not m_la:
        bad.append("LiftAnchor() helper not found in CS")
    else:
        la = m_la.group(1)
        if "!IsTopmost(" not in la or "IntPtr.Zero" not in la:
            bad.append("LiftAnchor does not skip topmost windows and fall back to HWND_TOP (IntPtr.Zero)")
    return bad


def t_lifting_his_windows_never_sets_topmost():
    """RIMMANDRAKE_HUNT_WHAT_PINNED_HIS_TERMINAL_ALWAYS_ON_TOP: Sink must never pass a WS_EX_TOPMOST window as
    hWndInsertAfter to SetWindowPos (which promotes non-topmost windows into the topmost band). Planted parent line
    and a bypass at the lift call must turn the check red."""
    bad = _sink_topmost_faults(launch_behind.CS)
    check("sink_never_sets_topmost", not bad, "; ".join(bad) or "Sink filters WS_EX_TOPMOST via LiftAnchor + IsTopmost + HWND_NOTOPMOST")
    planted = launch_behind.CS.replace("IntPtr after = LiftAnchor(z, gi);", "IntPtr after = gi > 0 ? z[gi - 1] : IntPtr.Zero;", 1)
    red = _sink_topmost_faults(planted) if planted != launch_behind.CS else []
    check("sink_topmost_planted_red", planted != launch_behind.CS and bool(red),
          "; ".join(red) if red else "the plant did not apply")

    lift = "SetWindowPos(w, after,"
    bypass = launch_behind.CS.replace(lift, "SetWindowPos(w, (gi > 0 ? z[gi-1] : IntPtr.Zero),", 1)
    red = _sink_topmost_faults(bypass) if bypass != launch_behind.CS else []
    check("sink_topmost_anchor_bypass_planted_red", bypass != launch_behind.CS and bool(red),
          "; ".join(red) if red else ("the lift bypass went undetected" if bypass != launch_behind.CS
                                     else "the plant did not apply"))

    skip = "|| IsTopmost(w)) continue;"
    inverted = launch_behind.CS.replace(skip, "|| !IsTopmost(w)) continue;", 1)
    red = _sink_topmost_faults(inverted)
    check("sink_topmost_skip_inversion_planted_red", inverted != launch_behind.CS and bool(red),
          "; ".join(red) or "the inverted skip went undetected")


def _launch_hold_bad(guarded_name="guarded", start_guard_name="start_guard", switch_name="switch", acquire_name="acquire",
                     _acquire_fenced_name=None):
    """-> (cases read, [readings that break the promise]): launching under a look hold (a held game itself, or the
    other local game while one is held), plus pipe off / OWNER acquire pausing live guards immediately."""
    import shutil
    rim = os.path.join(HERE, "..", "rimflow")
    if rim not in sys.path:
        sys.path.insert(0, rim)
    import control
    import driver_lock
    import game_lock
    L = launch_behind
    G = getattr(L, guarded_name)
    SG = getattr(L, start_guard_name)
    SW = getattr(control, switch_name)
    ACQ = getattr(driver_lock, acquire_name)
    if _acquire_fenced_name:    # acquire calls _acquire_fenced, where the OWNER pause now stands: plant it there
        from unittest import mock
        with mock.patch.object(driver_lock, "_acquire_fenced", getattr(driver_lock, _acquire_fenced_name)):
            return _launch_hold_bad(guarded_name, start_guard_name, switch_name, acquire_name)
    bad, n = [], 0

    def case(label, ok, got):
        nonlocal n
        n += 1
        if not ok:
            bad.append("%s: %s" % (label, got))

    # Case 1: launching a HELD game (`b` held) starts NO new guard AND pauses an already-running live guard
    w = _World(n=1)
    seams = ("_storage", "win_path", "_exe", "_spawn_hidden", "start_guard", "pause", "hold_state_of", "_letter", "_local_games")
    saved = {k: getattr(L, k) for k in seams if hasattr(L, k)}
    os.environ.pop(L.FRONT_ENV, None)
    spawned = []
    fired = []
    try:
        L._storage = lambda: w.d
        L.win_path = lambda p: p
        L._exe = lambda name: name
        L._letter = lambda g: str(g).lower()[-1]
        L._local_games = lambda game=None: ["a", "b"]
        L.hold_state_of = lambda g, **k: "held" if str(g).lower().endswith("b") else "free"
        L.start_guard = lambda *a, **k: spawned.append((a, k)) or (True, "guard pid 9999")
        real_pause = saved["pause"]
        L.pause = lambda g, **k: real_pause(g, **w.kw())
        res, note = G(lambda: fired.append("b") or "launched", "L", game="b")
        case("held game launch starts no new guard and pauses live guard",
             res == "launched" and fired == ["b"] and not spawned and w.guards[0]["paused"]
             and w.held(w.guards[0]["stem"]) and "guard OFF" in note,
             {"spawned": spawned, "live_paused": w.guards[0]["paused"], "note": note})
    except Exception as e:      # noqa: BLE001
        case("held game launch starts no new guard and pauses live guard", False, "raised %s: %s" % (type(e).__name__, e))
    finally:
        for k, v in saved.items():
            setattr(L, k, v)
        w.done()

    # Case 2: launching the OTHER game (`a` free while `b` is held) starts the new guard with `b` in its hold file (it
    # leaves b's window alone and keeps a behind) AND reaches any already-running live guard (2026-12-06: ArchBig launched at 09:48 and 09:57 while ArchSmall
    # was held under pipe off game:ArchSmall, and both unpaused guards sank ArchSmall).
    w = _World(n=1, per_game=True)
    saved = {k: getattr(L, k) for k in seams if hasattr(L, k)}
    seen = {}
    try:
        L._storage = lambda: w.d
        L.win_path = lambda p: p
        L._exe = lambda name: name
        L._letter = lambda g: str(g).lower()[-1]
        L._local_games = lambda game=None: ["a", "b"]
        real_pause = saved["pause"]
        L.pause = lambda g, **k: real_pause(g, **w.kw())

        def spawn_b_held(argv):
            hold_p = argv[-2]
            seen["hold_exists"] = os.path.exists(hold_p)
            seen["hold_games"] = L._read_hold(hold_p) if os.path.exists(hold_p) else None
            open(argv[-1], "w").close()
            return 4243

        L._spawn_hidden = spawn_b_held
        hs = lambda g: "held" if str(g).lower().endswith("b") else "free"
        ok, note = SG("L", sleep=lambda s: None, clock=lambda: 0.0, game="a", hold_state=hs)
        live_hold = L._read_hold(os.path.join(w.d, w.guards[0]["stem"] + ".hold"))
        case("other game launch while b is held hands the guard b's hold and reaches live guards",
             ok and seen.get("hold_exists") is True and seen.get("hold_games") == {"b"}
             and w.guards[0]["paused"] and w.guards[0]["games"] == ["b"] and live_hold == {"b"}
             and "guard OFF" not in note
             and "leaves %s alone" % launch_behind._show("b") in note,
             {"ok": ok, "seen": seen, "live_paused": w.guards[0]["paused"],
              "live_games": w.guards[0]["games"], "live_hold": live_hold, "note": note})
    except Exception as e:      # noqa: BLE001
        case("other game launch while b is held hands the guard b's hold and reaches live guards", False, "raised %s: %s" % (type(e).__name__, e))
    finally:
        for k, v in saved.items():
            setattr(L, k, v)
        w.done()

    # Case 3: unknown hold on launched game is NEVER read as held (starts guard ON and says COULD NOT LOOK)
    w = _World(n=0)
    saved = {k: getattr(L, k) for k in seams if hasattr(L, k)}
    seen = {}
    try:
        L._storage = lambda: w.d
        L.win_path = lambda p: p
        L._exe = lambda name: name
        L._letter = lambda g: str(g).lower()[-1]
        L._local_games = lambda game=None: ["a", "b"]
        L.hold_state_of = lambda g, **k: "unknown"

        def spawn_u(argv):
            seen["hold_exists"] = os.path.exists(argv[-2])
            open(argv[-1], "w").close()
            return 4244

        L._spawn_hidden = spawn_u
        L.start_guard = lambda log, **k: SG(log, sleep=lambda s: None, clock=lambda: 0.0, **k)
        res, note = G(lambda: "launched", "L", game="b")
        case("unknown hold starts guard ON and says COULD NOT LOOK",
             res == "launched" and seen.get("hold_exists") is False and "COULD NOT LOOK" in note,
             {"seen": seen, "note": note})
    except Exception as e:      # noqa: BLE001
        case("unknown hold starts guard ON and says COULD NOT LOOK", False, "raised %s: %s" % (type(e).__name__, e))
    finally:
        for k, v in saved.items():
            setattr(L, k, v)
        w.done()

    # Case 4: `pipe off game:b` and `OWNER` bridge lock acquire pause live guards immediately
    pcalls = []
    real_pause, real_resume, real_sw = L.pause, L.resume, control._switch
    real_gol = game_lock.game_of_lock
    tmp = tempfile.mkdtemp(prefix="lb_pause_hooks_")
    lock = os.path.join(tmp, "driver.lock")
    try:
        L.pause = lambda g, **k: pcalls.append(g) or {"off": True, "unknown": False, "line": "guard OFF for %s" % g}
        L.resume = lambda g, **k: {"resumed": True, "line": "guard ON again for %s" % g}
        control._switch = lambda *a, **k: {"act": None, "replayed": False, "had": True, "still": [], "cancelled": []}
        for label, args, kw, want in (
                ("pipe off game:b", ("game:b", True, "his look"), {}, ["b"]),
                ("pipe on game:b does not pause", ("game:b", False, "done"), {}, []),
                ("pipe off a mod does not pause", ("mod:X", True, "why"), {}, []),
                ("pipe off game:b on test store does not pause", ("game:b", True, "why"), {"p": "/nonexistent/test.db"}, [])):
            del pcalls[:]
            r = SW(*args, **kw)
            case("control pause: " + label, pcalls == want and (not want or "OFF" in str((r or {}).get("guard"))), (pcalls, r))
        L.pause = lambda g, **k: 1 / 0
        r = SW("game:b", True, "his look")
        case("control pause: failing guard does not fail pipe off", isinstance(r, dict) and "COULD NOT PAUSE" in str(r.get("guard")), r)

        L.pause = lambda g, **k: pcalls.append(g) or {"off": True, "unknown": False, "line": "guard OFF for %s" % g}
        game_lock.game_of_lock = lambda path: "b" if path == lock else None
        me = driver_lock.my_identity()
        for seat, want in (("OWNER", ["b"]), ("BENCH", [])):
            del pcalls[:]
            r = ACQ(lock, seat, "his look", me)
            if r.get("ok"):
                driver_lock.release(lock, seat, me)
            case("driver_lock acquire: %s seat" % seat, r.get("ok") and pcalls == want
                 and (not want or "OFF" in str(r.get("guard"))), (pcalls, r))
        L.pause = lambda g, **k: 1 / 0
        r = ACQ(lock, "OWNER", "his look", me)
        if r.get("ok"):
            driver_lock.release(lock, "OWNER", me)
        case("driver_lock acquire: failing guard does not fail acquire", r.get("ok") and "COULD NOT PAUSE" in str(r.get("guard")), r)
    except Exception as e:      # noqa: BLE001
        case("pause hooks on pipe off and OWNER acquire", False, "raised %s: %s" % (type(e).__name__, e))
    finally:
        L.pause, L.resume, control._switch = real_pause, real_resume, real_sw
        game_lock.game_of_lock = real_gol
        shutil.rmtree(tmp, ignore_errors=True)

    return n, bad


def t_a_launch_under_a_hold_spares_the_held_game():
    """RIMMANDRAKE_HUNT_WHAT_PINNED_HIS_TERMINAL_ALWAYS_ON_TOP: a launch of a held game starts no guard and pauses
    already-running live guards; a launch of the other game while one is held starts a guard that leaves the held one
    alone, and every live guard hears of the hold;
    `pipe off game:<g>` and an OWNER lock acquire pause live guards immediately. Planted faults must turn red."""
    rim = os.path.join(HERE, "..", "rimflow")
    if rim not in sys.path:
        sys.path.insert(0, rim)
    import control
    import driver_lock
    n, bad = _launch_hold_bad()
    check("launch_under_hold_leaves_guards_off", not bad,
          "%d of %d cases broken%s" % (len(bad), n, "".join("; " + b for b in bad)))
    plants = (
        (launch_behind, "guarded", "_lh_starts_guard_when_held", 'if game and _hold_state(game, hold_state) == "held":', "if False:"),
        (launch_behind, "guarded", "_lh_no_pause_existing", "p = pause(game)", 'p = {"off": True, "unknown": False, "line": "skipped"}'),
        (launch_behind, "start_guard", "_lh_only_launched_game", "_held_games(game, hold_state)", "([_letter(game)] if (hold_state or hold_state_of)(game) == 'held' else [], [])"),
        (launch_behind, "start_guard", "_lh_live_guard_wrong_game", "pause(hg, d=d)", "pause(game, d=d)"),
        (control, "switch", "_lh_no_pipe_off_pause", "elif off and scope.startswith", "elif False and scope.startswith"),
        (driver_lock, "_acquire_fenced", "_lh_no_owner_acq_pause", 'if res.get("ok") and seat == "OWNER":', "if False:"),
    )
    for mod, fn, name, old, new in plants:
        try:
            _exec_planted(mod, name, fn, old, new)
            kw = {fn + "_name": name}
            red = _launch_hold_bad(**kw)
        except AssertionError as e:
            red = (0, [])
            print("  (plant %s not planted: %s)" % (name, e))
        finally:
            mod.__dict__.pop(name, None)
        check("launch_hold_planted_red:" + name, bool(red[1]), "%d of %d cases broken: %s" % (
            len(red[1]), red[0], "; ".join(b.split(":")[0] for b in red[1][:3])))


def _world_b_launched(held, start_guard_name="start_guard", world=None, game="a"):
    """start_guard for ArchBig (`a`) with the games of `held` held for him -> what the guard was handed: its arguments
    (by the page's order: ... watch, own game, games, hold, ready), the hold file at its start, and the note."""
    L = launch_behind
    w = world or _World(n=0)
    seams = ("_storage", "win_path", "_exe", "_spawn_hidden", "pause", "_letter", "_local_games")
    saved = {k: getattr(L, k) for k in seams}
    seen = {}
    try:
        L._storage = lambda: w.d
        L.win_path = lambda p: p
        L._exe = lambda name: name
        L._letter = lambda g: str(g).lower()[-1]
        L._local_games = lambda game=None: ["a", "b"]
        real_pause = saved["pause"]
        L.pause = lambda g, **k: real_pause(g, **w.kw())

        def spawn(argv):
            seen["games"], seen["own"] = argv[-3], argv[-4]
            seen["hold"] = L._read_hold(argv[-2])
            seen["script"] = argv[argv.index("-File") + 1]
            open(argv[-1], "w").close()
            return 4300
        L._spawn_hidden = spawn
        ok, note = getattr(L, start_guard_name)("L", sleep=lambda s: None, clock=lambda: 0.0, game=game,
                                                hold_state=lambda g: "held" if g in held else "free")
        return dict(seen, ok=ok, note=note)
    finally:
        for k, v in saved.items():
            setattr(L, k, v)
        if world is None:
            w.done()


def _cs_body(cs, name):
    """-> the body of a method of RmWin (its text to the closing brace at two spaces), or ""."""
    m = re.search(r"static\s+[\w<>]+\s+%s\s*\([^{]*\{(?:\n(.*?)\n  \}|([^\n]*)\}\n)" % name, cs, re.S)
    return (m.group(1) or m.group(2)) if m else ""


def _hold_per_window_faults(cs):
    """-> [why] where the C# guard could stay off for a game that is not held, or act on the window of one that is."""
    bad = []
    if re.search(r"if\s*\(\s*paused\s*\)", cs):
        bad.append("one `paused` switch turns the guard off for every game")
    check_hold = _cs_body(cs, "CheckHold")
    if "ReadHold(" not in check_hold or '\\"games\\":' not in check_hold:
        bad.append("CheckHold does not read the games in the hold file and log them")
    if 'Add("*")' not in check_hold:
        bad.append("CheckHold does not hold every window when ReadHold fails to read the hold file")
    if 'Add("*")' not in _cs_body(cs, "ReadHold"):
        bad.append("ReadHold does not hold every window when a hold file has no readable games list")
    if "!LeftAlone(h)" not in _cs_body(cs, "IsNewWatched"):
        bad.append("IsNewWatched counts the window of a held game as one to push")
    if "!LeftAlone(h)" not in _cs_body(cs, "OnFg"):
        bad.append("OnFg takes the foreground from the window of a held game")
    for fn in ("ZCheck", "Sink"):
        if "His(" not in _cs_body(cs, fn):
            bad.append("%s does not count a held game's window as one of his" % fn)
    if "LeftAlone(h)" not in _cs_body(cs, "His"):
        bad.append("His does not include a held game's window opened after guard start")
    left = _cs_body(cs, "LeftAlone")
    m_empty = re.search(r"Count\s*==\s*0\s*\)\s*return\s+false\s*;", left)
    m_unk = re.search(r'l\s*==\s*"\?"', left)
    if not m_empty or (m_unk and m_empty.start() > m_unk.start()):
        bad.append("LeftAlone does not return false when no hold stands before checking unknown game windows")
    if not re.search(r'Contains\("\*"\)\s*\)\s*return\s+true\s*;', left):
        bad.append("LeftAlone does not leave every window alone when the hold file could not be read")
    if ".Contains(l)" not in left:
        bad.append("LeftAlone does not leave a held game's window alone")
    if 'l == "?"' not in left:
        bad.append("a game window that cannot be told apart is not left alone during a hold")
    if "Letter(h)" not in left:
        bad.append("LeftAlone does not identify the window's game via Letter(h)")
    letter = _cs_body(cs, "Letter")
    if not re.search(r'"steam"[^\n]*\)\s*return\s+""\s*;', letter):
        bad.append('Letter does not return "" for Steam windows (they would be left alone during a hold)')
    if "ImagePath(" not in letter or "gameDirs" not in letter:
        bad.append("Letter does not match the process image path against the games install-folder map")
    return bad


def t_a_hold_is_per_game_window():
    """The owner, 2026-12-22: "[Please make testing non-walk games be in the background again, they're appearing over my
    windows]". ArchSmall was held for his walk, and the guard of each test launch of ArchBig started off. A held, B
    launched: the guard is on for B and leaves A alone. Planted faults must turn it red."""
    one = _world_b_launched({"b"})
    games = dict(x.split("=", 1) for x in (one.get("games") or "").split("|") if "=" in x)
    check("a_held_b_launched_the_guard_is_on_for_b_and_leaves_a_alone",
          one["ok"] and one.get("hold") == {"b"} and set(games) == {"a", "b"} and "guard OFF" not in one["note"]
          and "guard ON for" in one["note"] and "leaves" in one["note"], "%s" % one)
    both = _world_b_launched({"a", "b"})
    check("both_held_neither_is_pushed", both["ok"] and both.get("hold") == {"a", "b"} and "guard OFF" in both["note"],
          "%s" % both)
    cs = launch_behind.CS
    bad = _hold_per_window_faults(cs)
    check("the_guard_acts_per_window", not bad, "; ".join(bad) or "each act asks LeftAlone, and a held game's window is his")
    for what, old, new in (
            ("held_game_pushed", "Watched(h, gwatch) && !LeftAlone(h); }", "Watched(h, gwatch); }"),
            ("held_game_loses_focus", "bool thief = !LeftAlone(h) && ", "bool thief = "),
            ("off_for_every_game", "  static void ZCheck() {\n", "  static void ZCheck() {\n    if (paused) return;\n"),
            ("held_game_not_his", "if (His(z[i]) && OnScreen(z[i])) lowest", "if (OnScreen(z[i])) lowest"),
            ("his_drops_held_window", "&& LeftAlone(h));", "&& false);"),
            ("unreadable_hold_not_left_alone", 'if (s.Contains("*")) return true;', 'if (s.Contains("*")) return false;'),
            ("held_letter_ignored", 'return s.Contains(l) || l == "?";', 'return l == "?";'),
            ("readhold_empty_on_unreadable", 'if (got.Count == 0) got.Add("*");', ""),
            ("checkhold_free_on_unreadable", 'now.Add("*");', ""),
            ("unknown_game_pushed", ' || l == "?"', ""),
            ("no_hold_drops_early_return", "    if (s.Count == 0) return false;\n", ""),
            ("steam_treated_as_unknown",
             'if (Name(pid).StartsWith("steam", StringComparison.OrdinalIgnoreCase)) return "";',
             'if (Name(pid).StartsWith("steam", StringComparison.OrdinalIgnoreCase)) return "?";'),
            ("letter_ignores_game_dirs",
             "foreach (KeyValuePair<string, string> g in gameDirs) if (path.StartsWith(g.Key, StringComparison.OrdinalIgnoreCase)) l = g.Value;",
             "")):
        planted = cs.replace(old, new, 1)
        red = _hold_per_window_faults(planted) if planted != cs else []
        check("per_window_planted_red:" + what, bool(red), "; ".join(red) or "the plant did not apply or went undetected")


def _per_game_bad(state_fn="guard_state"):
    L = launch_behind
    real_gs = L.guard_state
    L.guard_state = getattr(L, state_fn)
    bad = []
    try:
        w = _World(per_game=True)
        try:
            r1 = L.pause("b", **w.kw())
            r2 = L.pause("a", **w.kw())
            r3 = L.resume("a", hold_state=lambda g: "free", **w.kw())
            if not (r1["off"] and r2["off"] and r3["resumed"] and w.guards[0]["games"] == ["b"]):
                bad.append("pause b, pause a, resume a: %s %s %s %s" % (r1, r2, r3, w.guards))
            w.deaf.add(7000)
            r4 = L.pause("a", **w.kw())         # the file holds a and b, the guard's last line holds b only
            if r4["off"]:
                bad.append("a guard that answered for b only reads off for a: %s" % r4)
            r5 = L.resume("a", hold_state=lambda g: "free", **w.kw())
            if not r5["resumed"]:
                bad.append("back to the answered set: %s" % r5)
        finally:
            w.done()
        w = _World(per_game=True)
        try:
            L.pause("b", **w.kw())
            L.pause("a", **w.kw())
            w.deaf.add(7000)
            r6 = L.resume("a", hold_state=lambda g: "free", **w.kw())
            if r6["resumed"] or "NOT resumed" not in r6["line"]:
                bad.append("deaf guard still logging [a, b] read as resumed for a: %s" % r6)
        finally:
            w.done()
    finally:
        L.guard_state = real_gs
    return bad


def t_a_per_game_guard_answers_for_its_games():
    """A guard of this build names its held games in its `pause` line. pause(b) is answered only when the line holds b;
    resume(a) while b stays held turns the guard back on for a only once a leaves the guard's last line. A guard of an
    older build names no games: it is off for every game, and stays read as that."""
    bad = _per_game_bad()
    check("a_per_game_guard_answers_for_its_games", not bad, "; ".join(bad) or "6 acts read")
    try:
        _planted("_pg_subset_only", "guard_state",
                 'set(acks[-1]["games"]) != want:',
                 'not want.issubset(set(acks[-1]["games"])):')
        red = _per_game_bad(state_fn="_pg_subset_only")
    except AssertionError as e:
        red = []
        print("  (plant _pg_subset_only not planted: %s)" % e)
    finally:
        launch_behind.__dict__.pop("_pg_subset_only", None)
    check("per_game_planted_red:_pg_subset_only", bool(red), "; ".join(red) or "the plant did not apply or went undetected")


def _own_end_faults(cs):
    """-> [why] where the C# guard could outlive its own game, or end while its own game runs."""
    bad = []
    guard, lst, own, alive = (_cs_body(cs, n) for n in ("Guard", "ListOwn", "OwnGame", "OwnAlive"))
    if not re.search(r"if\s*\(ownProcs\.Count > 0\)[^\n]*\n?[^\n]*!OwnAlive\(\)", guard):
        bad.append("Guard does not end on the exit of its own game's processes")
    if "OwnGame(" not in lst:
        bad.append("ListOwn counts the process of another game as one of its own, so the guard lives until that game ends too")
    if "ImagePath(" not in own or "ownLetter" not in own:
        bad.append("OwnGame does not tell a process's game by its install folder")
    if "unread" not in own:
        bad.append("OwnGame takes one failed read of a process's path as an answer")
    if "WaitForSingleObject(" not in alive:
        bad.append("OwnAlive does not ask the process itself")
    return bad


def t_a_guard_ends_with_its_own_game():
    """A guard counted every game process that started after it as its own, so each launch of another game kept it alive:
    six guards for three games on Guardian (MEASURED 2026-12-22 21:15 PST). It is handed the letter of the game that it
    was started for, and ends when that game's processes have ended."""
    for game, want in (("a", "a"), ("ArchSmall", "l"), (None, "")):
        got = _world_b_launched(set(), game=game)
        check("the_guard_is_handed_its_own_game:%s" % game, got["ok"] and got.get("own") == want, "own %r" % got.get("own"))
    cs = launch_behind.CS
    bad = _own_end_faults(cs)
    check("a_guard_ends_with_its_own_game", not bad, "; ".join(bad) or "own processes by install folder, exit by handle")
    for what, old, new in (
            ("counts_every_game", "if (!OwnGame((uint)id)) continue;", ""),
            ("never_ends", "if (!OwnAlive())", "if (false)"),
            ("one_failed_read_is_an_answer", "unread.TryGetValue(pid, out n); unread[pid] = ++n; return n >= 3;", "return true;")):
        planted = cs.replace(old, new, 1)
        red = _own_end_faults(planted) if planted != cs else []
        check("own_end_planted_red:" + what, bool(red), "; ".join(red) or "the plant did not apply or went undetected")


def _cost_faults(cs):
    """-> [why] where the C# guard could cost more than a sliver of a core."""
    bad = []
    guard = _cs_body(cs, "Guard")
    loop = guard[guard.find("while (true)"):]
    if "GetProcess" in loop or "GameProcs(" in loop:
        bad.append("the loop lists every process of the machine (13 to 36 ms a listing, MEASURED on Guardian 2026-12-22)")
    if "GetProcessById" in "".join(_cs_body(cs, n) for n in ("ListOwn", "OwnAlive")):
        bad.append("a listing per game process seen (Process.GetProcessById: 36 ms each on Guardian)")
    m = re.search(r"if \(now >= nextList\) \{ ListOwn\(startPids\); nextList = now \+ \(ownProcs\.Count > 0 \? (\d+) : (\d+)\)", loop)
    if not m or int(m.group(1)) < 5000 or int(m.group(2)) < 1000:
        bad.append("ListOwn has no gate of a second before its game is seen and 5 s after")
    if loop.count("ListOwn(") != 2:
        bad.append("ListOwn is called %d times in the loop, not at its gate and once at the end" % loop.count("ListOwn("))
    if "ReadToEnd" in loop or "ReadToEnd" in _cs_body(cs, "MarkerIn") or ".Seek(" not in _cs_body(cs, "MarkerIn"):
        bad.append("the game's log is read whole at each look, and it grows")
    if "Thread.Yield" in guard or "timeBeginPeriod(1)" not in guard or "timeEndPeriod(1)" not in guard:
        bad.append("the 400 ms after a hidden window spin a whole core, and each Steam notification is such a window")
    if "failUntil" not in _cs_body(cs, "OnFg"):
        bad.append("a restore that Windows refuses is tried and logged at every 10 ms poll (17 MB of log, MEASURED)")
    if "SinkMayWait(" not in _cs_body(cs, "ZCheck"):
        bad.append("two guards that each lift the other's game sink without end (8765 sinks in 5 min, MEASURED)")
    missing_end = [k for k in ("life_ms", "cpu_ms", "first_5s_cpu_ms") if '\\"%s\\":' % k not in guard]
    if missing_end:
        bad.append("the end line drops %s" % ", ".join(missing_end))
    return bad


def t_a_guard_costs_almost_nothing():
    """A guard used 0.3 to 0.66 of a core on Guardian (MEASURED 2026-12-22): two listings of every process per tick, one
    more for each game process it had seen. The live reading is `focus_probe.py guards`, and each guard's end line."""
    cs = launch_behind.CS
    bad = _cost_faults(cs)
    check("a_guard_costs_almost_nothing", not bad, "; ".join(bad) or "no listing per tick, no whole log, no endless act")
    guard_body = _cs_body(cs, "Guard")
    missing_end = [k for k in ("life_ms", "cpu_ms", "first_5s_cpu_ms") if '\\"%s\\":' % k not in guard_body]
    check("the_end_line_carries_the_cost", not missing_end,
          ("missing %s on the end line" % ", ".join(missing_end)) if missing_end
          else "life_ms, cpu_ms and first_5s_cpu_ms on the end line")
    for what, old, new in (
            ("listing_every_tick", "if (now >= nextList) {", "{"),
            ("listing_ten_times_a_second", "(ownProcs.Count > 0 ? 10000 : 2000)", "(ownProcs.Count > 0 ? 100 : 100)"),
            ("process_by_id", "if (!OwnAlive())", "Process.GetProcessById(1); if (!OwnAlive())"),
            ("log_read_whole", "fs.Seek(markerAt, SeekOrigin.Begin);", "new StreamReader(fs).ReadToEnd();"),
            ("restore_without_pause", "failUntil", "neverRead"),
            ("hide_spins", "Thread.Sleep(1);", "Thread.Yield();"),
            ("sink_fight", "SinkMayWait(z[i])", "false"),
            ("end_drops_life_ms", '\\"life_ms\\":', '\\"x\\":'),
            ("end_drops_cpu_ms", '\\"cpu_ms\\":', '\\"x\\":'),
            ("end_drops_first_5s_cpu_ms", '\\"first_5s_cpu_ms\\":', '\\"x\\":')):
        planted = cs.replace(old, new) if what == "restore_without_pause" else cs.replace(old, new, 1)
        red = _cost_faults(planted) if planted != cs else []
        check("cost_planted_red:" + what, bool(red), "; ".join(red) or "the plant did not apply or went undetected")


def t_the_guards_check_can_read_red():
    """judge_guards, the verdict of the live check `focus_probe.py guards`, on records written here."""
    import focus_probe as P
    good = {"a": {"t": 25500, "why": "the game exited", "cpu_ms": 1500, "first_5s_cpu_ms": 1200, "life_ms": 25000},
            "b": {"t": 10500, "why": "the game exited", "cpu_ms": 1300, "first_5s_cpu_ms": 1200, "life_ms": 10000}}
    gone = {"a": 25000, "b": 10000}
    for name, ends, want in (
            ("both_end_and_cost_little", good, "GREEN"),
            ("b_lives_on_with_a", dict(good, b=dict(good["b"], t=25500)), "RED"),
            ("ends_before_its_game", dict(good, a=dict(good["a"], t=10500)), "RED"),
            ("ends_at_its_bound", dict(good, b=dict(good["b"], why="bound 3600 s")), "RED"),
            ("half_a_core", dict(good, a=dict(good["a"], cpu_ms=12500)), "RED"),
            ("lived_too_short_to_read", dict(good, b=dict(good["b"], first_5s_cpu_ms=-1)), "COULD NOT LOOK"),
            ("no_end_line", dict(good, a=None), "COULD NOT LOOK")):
        v, lines = P.judge_guards(ends, gone)
        check("guards_check_reads:" + name, v == want, "%s, wanted %s" % (v, want))


def _calm_faults(cs):
    """-> [why] where the pauses could leave a game in front of one of his own windows."""
    bad = []
    z = _cs_body(cs, "ZCheck")
    if not re.search(r"i < lowestPlain \|\| !SinkMayWait\(z\[i\]\)", z) or "!GameWin(z[i])) lowestPlain = i" not in z:
        bad.append("a game above a window of his that is no game can wait for its sink")
    put = _cs_body(cs, "PutBack")
    if "TopPlain()" not in put:
        bad.append("with no previous window the game keeps the foreground, though another window of his is on screen")
    return bad


def t_the_pauses_never_leave_a_game_in_front():
    """The pause between two sinks is only for a game window that sits above other game windows and above no other window
    of his; and when his previous window has closed, his highest window on screen takes the foreground back."""
    cs = launch_behind.CS
    bad = _calm_faults(cs)
    check("the_pauses_never_leave_a_game_in_front", not bad, "; ".join(bad) or "a pause only among game windows")
    for what, old, new in (
            ("every_sink_can_wait", "i < lowestPlain || !SinkMayWait(z[i])", "!SinkMayWait(z[i])"),
            ("no_next_window", "prev = TopPlain();", "")):
        planted = cs.replace(old, new, 1)
        red = _calm_faults(planted) if planted != cs else []
        check("pauses_planted_red:" + what, bool(red), "; ".join(red) or "the plant did not apply or went undetected")


def t_builds_never_share_a_script():
    """The guard's scripts lie in one folder that every clone and every frozen snapshot writes. Two builds with one file
    name overwrite each other between the write and the start, and a guard then runs the other build's code."""
    L = launch_behind
    tmp = tempfile.mkdtemp(prefix="lb_scripts_")
    saved = {k: getattr(L, k) for k in ("_storage", "CS", "win_path", "_exe")}
    try:
        L._storage, L.win_path, L._exe = (lambda: tmp), (lambda p: p), (lambda n: n)
        mine = L.ps_argv("guard")
        L.CS = L.CS + "\n// another build"
        other = L.ps_argv("guard")
        f1, f2 = mine[mine.index("-File") + 1], other[other.index("-File") + 1]
        named = [re.search(r"'(rmwin[^']*\.cs)'", open(f, encoding="utf-8").read()).group(1) for f in (f1, f2)]
        ok = f1 != f2 and named[0] != named[1] and open(os.path.join(tmp, named[1]), encoding="utf-8").read() == L.CS \
            and open(os.path.join(tmp, named[0]), encoding="utf-8").read() == saved["CS"]
        check("builds_never_share_a_script", ok, "%s reads %s, %s reads %s" % (
            os.path.basename(f1), named[0], os.path.basename(f2), named[1]))
    finally:
        for k, v in saved.items():
            setattr(L, k, v)
        import shutil
        shutil.rmtree(tmp, ignore_errors=True)


def t_the_window_check_can_read_red():
    """focus_probe.judge_windows, the reading behind the live check of the hold: green only on what the case must read, and
    never a verdict from a record with too few samples. A test window start refuses a game's exe."""
    import focus_probe
    his_ok = {"top": "a", "b_fg": False}

    def rows(za, zb, fg, below=0, n=20):
        return [{"k": "s", "t": 100 * i, "fg": {"title": fg}, "watched": [
            {"title": "RmTest a", "z": za, "start_below": 0}, {"title": "RmTest b", "z": zb, "start_below": below}]}
            for i in range(n)]
    got = [focus_probe.judge_windows(r, his_ok)[0] for r in (
        rows(1, 9, "his page"), rows(9, 1, "his page"), rows(1, 9, "RmTest b"), rows(1, 9, "his page", below=2),
        rows(1, 9, "his page", n=2), [])]
    check("window_check_reads", got == [True, False, False, False, None, None], "%s" % got)
    try:
        launch_behind.test_window_script("C:\\G\\RimWorld.exe", [])
        refused = False
    except ValueError:
        refused = True
    check("a_test_window_is_no_game", refused, "RimWorld.exe refused: %s" % refused)


def _test_folder_pause_ok(mine, list_fn="list_guards", change_fn="_change"):
    """True when default list_guards() and pause('b') (with d omitted) see and pause a stand-in guard placed in `mine`."""
    import json
    import time
    L = launch_behind
    stem = "guard_20261222_test"
    ready = os.path.join(mine, stem + ".ready")
    log = os.path.join(mine, stem + ".jsonl")
    hold = os.path.join(mine, stem + ".hold")
    lock = os.path.join(mine, "guards.lock")
    t = time.time()
    now = [1000.0]
    acked = [False]
    real_lg, real_ch = L.list_guards, L._change

    def sleep(s):
        now[0] += s
        if os.path.exists(hold) and not acked[0]:
            acked[0] = True
            with open(log, "a", encoding="utf-8") as f:
                f.write(json.dumps({"k": "pause", "games": ["b"]}) + "\n")

    try:
        with open(ready, "w", encoding="utf-8"):
            pass
        os.utime(ready, (t, t))
        with open(log, "w", encoding="utf-8") as f:
            f.write(json.dumps({"k": "ready", "pid": 7099}) + "\n")
        L.list_guards = getattr(L, list_fn)
        L._change = getattr(L, change_fn)
        listed = [g["stamp"] for g in L.list_guards()]
        r = L.pause("b", look=lambda pid: "alive" if pid == 7099 else "gone", sleep=sleep, clock=lambda: now[0])
        return listed == [stem] and r["off"] and "1 paused" in r["line"] and os.path.exists(hold), (listed, r)
    finally:
        L.list_guards, L._change = real_lg, real_ch
        for p in (ready, log, hold, lock):
            try:
                os.remove(p)
            except FileNotFoundError:
                pass


def t_a_test_never_reaches_a_live_guard():
    """MEASURED 2026-12-22: six selftests that hold a game in a store or lock of their own (`pipe off game:b`, an OWNER
    claim) paused the REAL guards through the hooks, at each landing, for both games; test games then came up over his
    windows with no game held. In a test the guard folder is a folder of the test."""
    import shutil
    rim = os.path.join(HERE, "..", "rimflow")
    if rim not in sys.path:
        sys.path.insert(0, rim)
    import test_process
    from unittest import mock
    L = launch_behind
    mine = L._storage()
    with mock.patch.object(test_process, "under_test", lambda: False):
        real = L._storage()
    check("a_test_never_reaches_a_live_guard", mine != real and os.path.isdir(mine) and not L.list_guards()
          and real.endswith(os.path.join("scratch", "launch_behind")), "a test's folder %s, the real one %s" % (mine, real))
    r = L.pause("b")
    check("a_tests_pause_finds_no_guard", r["off"] and "0 paused" in r["line"], r["line"])
    ok, detail = _test_folder_pause_ok(mine)
    check("a_tests_default_pause_uses_test_folder", ok, "%s" % (detail,))
    other = tempfile.mkdtemp(prefix="lb_other_")
    try:
        for name, fn in (("_lg_bypasses_storage", "list_guards"), ("_ch_bypasses_storage", "_change")):
            try:
                _planted(name, fn, "d = d or _storage()", "d = d or %r" % other)
                kw = {"list_fn": name} if fn == "list_guards" else {"change_fn": name}
                rok, rdetail = _test_folder_pause_ok(mine, **kw)
            except AssertionError as e:
                rok, rdetail = True, "plant not planted: %s" % e
            finally:
                L.__dict__.pop(name, None)
            check("test_folder_planted_red:" + name, not rok, "%s" % (rdetail,))
    finally:
        shutil.rmtree(other, ignore_errors=True)


class _FakePrefs:
    """A game's Verse.Prefs behind jawa/static_call: what game_sound.drive talks to."""

    def __init__(self, **have):
        self.v = dict({"Master": 0.0, "Game": 1.0, "Music": 0.0, "Ambient": 1.0, "UI": 1.0}, **have)
        self.loud, self.fail = [], ()

    def call(self, method, args):
        act, name = method[:3], method[len("get_Volume"):]
        if method in self.fail:
            return {"success": False, "error": "planted refusal"}
        if act == "set":
            self.v[name] = float(args)
            if self.v["Master"] > 0 and self.v["Music"] > 0:
                self.loud.append(method)            # music was heard at this moment
            return {"success": True, "result": "null"}
        return {"success": True, "result": "%g" % self.v[name]}


def t_a_shown_game_is_heard_and_its_music_never():
    """game_sound.drive on a stand-in game: `on` opens master, game, ambient and UI, `off` closes the master, and music is 0
    after both and is never heard on the way."""
    import game_sound as S
    f = _FakePrefs()
    r = S.drive("on", f.call)
    check("sound_on", r["ok"] and f.v == {"Master": S.MASTER_ON, "Game": 1, "Music": 0, "Ambient": 1, "UI": 1}, str(r))
    f = _FakePrefs(Game=0.0, Ambient=0.3, UI=0.0, Music=0.4)
    r = S.drive("on", f.call)
    check("sound_on_opens_a_closed_volume_and_keeps_his_own", r["ok"] and not f.loud and f.v["Music"] == 0
          and (f.v["Game"], f.v["Ambient"], f.v["UI"]) == (1, 0.3, 1), "%s heard %s" % (f.v, f.loud))
    f = _FakePrefs(Master=0.35)
    check("sound_on_keeps_his_own_master", S.drive("on", f.call)["ok"] and f.v["Master"] == 0.35, str(f.v))
    f = _FakePrefs(Master=0.8, Music=0.4)
    r = S.drive("off", f.call)
    check("sound_off", r["ok"] and f.v["Master"] == 0 and f.v["Music"] == 0 and not f.loud, "%s heard %s" % (f.v, f.loud))
    f = _FakePrefs(Music=0.4)
    f.fail = ("set_VolumeMusic",)
    r = S.drive("on", f.call)
    check("a_music_that_stays_on_is_not_ok", not r["ok"] and "planted refusal" in r["why"] and f.v["Master"] == 0, str(r))

    f = _FakePrefs(Music=0.4)

    def acknowledged_without_change(method, args):
        if method == "set_VolumeMusic":
            return {"success": True, "result": "null"}
        return f.call(method, args)

    r = S.drive("on", acknowledged_without_change)
    check("music_readback_blocks_master", not r["ok"] and r["after"]["Music"] == 0.4
          and r["after"]["Master"] == 0 and not f.loud, "%s heard %s" % (r, f.loud))
    f = _FakePrefs()
    f.fail = ("get_VolumeUI",)
    try:
        S.drive("on", f.call)
        red = False
    except ValueError:
        red = f.v["Master"] == 0
    check("a_volume_that_does_not_read_opens_nothing", red, str(f.v))


def _sound_bad(shown_fn="shown", silence_fn="silence", unheld_fn="silence_unheld"):
    """-> (cases read, [readings that break the promise]) of the sound's decider, with a stand-in game."""
    import shutil
    L = launch_behind
    bad, n = [], 0
    calls = []

    def case(label, ok, got):
        nonlocal n
        n += 1
        if not ok:
            bad.append("%s: %s" % (label, got))

    def game(ok=True, why=""):
        def call(g, mode):
            calls.append((g, mode, os.path.exists(mark)))
            return {"ok": ok, "why": why}
        return call
    on, off, unheld = getattr(L, shown_fn), getattr(L, silence_fn), getattr(L, unheld_fn)
    d = tempfile.mkdtemp(prefix="lb_sound_")
    mark = os.path.join(d, "DRIVER_LOCK.json.sound")
    real = L._sound_mark
    L._sound_mark = lambda g: mark
    up, down = (lambda g: 4242), (lambda g: None)
    try:
        for hs in ("free", "unknown"):
            r = on("b", hold_state=lambda g, hs=hs: hs, call=game())
            case("shown while the hold reads %s" % hs, not r["on"] and not calls and not os.path.exists(mark), (calls, r))
        r = on("b", hold_state=lambda g: "held", call=game())
        case("shown while held", r["on"] and calls == [("b", "on", True)], (calls, r))      # the mark stands before the sound
        # the walk ends: only a silence that read back takes the mark away
        del calls[:]
        r = off("b", call=game(False, "COULD NOT LOOK (x)"), pid=up)
        case("a silence that failed", not r["off"] and os.path.exists(mark) and "NOT OFF" in r["line"], r)
        for hs, want in (("held", False), ("unknown", False), ("free", True)):
            del calls[:]
            line = unheld("b", hold_state=lambda g, hs=hs: hs, call=game(), pid=up)
            case("the next claim, hold %s" % hs, (calls == [("b", "off", True)]) == want and os.path.exists(mark) != want,
                 (calls, line))
        del calls[:]
        r = off("b", call=game(), pid=up)
        case("no mark, no call", r == {"off": True, "line": None} and not calls, (calls, r))
        on("b", hold_state=lambda g: "held", call=game(False, "the bridge did not answer"))
        case("a sound that failed half way leaves the mark", os.path.exists(mark), "no mark")
        del calls[:]
        r = off("b", call=game(), pid=down)
        case("a game that does not run", r["off"] and not calls and not os.path.exists(mark), (calls, r))
    finally:
        L._sound_mark = real
        shutil.rmtree(d, ignore_errors=True)
    return n, bad


def t_only_a_game_held_for_him_is_heard():
    """shown, silence and silence_unheld in a stand-in world, then planted faults."""
    n, bad = _sound_bad()
    check("only_a_game_held_for_him_is_heard", not bad, "%d of %d cases broken%s" % (len(bad), n, "".join("; " + b for b in bad)))
    for name, kw, fn, old, new in (
            ("_s_unknown_is_held", "shown_fn", "shown", 'if hs != "held":', 'if hs == "free":'),
            ("_s_mark_dropped", "silence_fn", "silence", '(doc is None or doc.get("ok"))', "True"),
            ("_s_claim_over_his_hold", "unheld_fn", "silence_unheld", "hs = _hold_state(game, hold_state)", 'hs = "free"')):
        try:
            _planted(name, fn, old, new)
            red = _sound_bad(**{kw: name})
        except AssertionError as e:
            red = (0, [])
            print("  (plant %s not planted: %s)" % (name, e))
        finally:
            launch_behind.__dict__.pop(name, None)
        check("sound_planted_red:" + name, bool(red[1]), "%d of %d cases broken" % (len(red[1]), red[0]))


def t_the_sound_waits_for_the_window():
    """follow: silent while the window is behind, on at the first FRONT, again for a new process of the game, tried again
    when the bridge does not answer yet, and over at the release."""
    L = launch_behind

    def run(states, fronts, pids, ons):
        states, fronts, pids, ons, said, on = list(states), list(fronts), list(pids), list(ons), [], []

        def turn_on(g):
            on.append(len(fronts))
            ok = ons.pop(0) if ons else True
            return {"on": ok, "line": "sound %s" % ("ON" if ok else "NOT ON")}
        L.follow("b", say=said.append, hold_state=lambda g: states.pop(0) if states else "free",
                 pid=lambda g: pids.pop(0) if len(pids) > 1 else pids[0], front=lambda p, stop: fronts.pop(0) if fronts else "NOT YET",
                 turn_on=turn_on, sleep=lambda s: None)
        return on, said
    on, said = run(["held"] * 5, ["NOT YET"] * 9, [7], [])
    check("behind_is_silent", not on and "not held" in said[-1], "%s %s" % (on, said))
    on, said = run(["held"] * 6, ["NOT YET", "NOT YET", "FRONT", "FRONT"], [7], [])
    check("the_first_front_turns_it_on_once", on == [1], "%s %s" % (on, said))
    on, said = run(["held"] * 6, ["FRONT", "FRONT", "FRONT"], [7, 7, 8], [])
    check("a_new_process_is_turned_on_again", len(on) == 2, "%s %s" % (on, said))
    on, said = run(["held"] * 4, ["FRONT"] * 4, [7], [False, False, True])
    check("a_bridge_that_is_not_up_is_asked_again", len(on) == 3 and said[:2] == ["sound NOT ON", "sound ON"], "%s %s" % (on, said))
    on, said = run(["unknown"] * 3, ["FRONT"] * 3, [7], [])
    check("a_hold_that_does_not_read_is_silent", not on, "%s %s" % (on, said))
    on, said = run(["held"] * 3, ["COULD NOT LOOK"] * 3, [7], [])
    check("a_front_that_does_not_read_is_silent", not on, "%s %s" % (on, said))


def t_every_start_is_silent():
    """guarded writes master 0 and music 0 into the Prefs.xml of the game before the launch fires, on each of its routes."""
    import shutil
    import game_instance
    L = launch_behind
    d = tempfile.mkdtemp(prefix="lb_prefs_")
    prefs = os.path.join(d, "Prefs.xml")
    read = lambda: open(prefs, encoding="utf-8").read()     # noqa: E731
    loud = "<PrefsData>\n  <volumeMaster>0.8</volumeMaster>\n  <volumeGame>0.7</volumeGame>\n  <volumeMusic>0.4</volumeMusic>\n</PrefsData>"
    real = L.start_guard, L.pause, game_instance.mods_config, L._sound_mark
    mark = os.path.join(d, "x.sound")
    try:
        L.start_guard, L.pause = (lambda *a, **k: (True, "guard")), (lambda g, **k: {"line": "off"})
        game_instance.mods_config = lambda name=None: os.path.join(d, "ModsConfig.xml")
        L._sound_mark = lambda g: mark
        for label, kw in (("behind", {}), ("front", {"front": "sitting"}), ("held", {"hold_state": lambda g: "held"}),
                          ("headless", {"windowless": True})):
            for text in (loud, "<PrefsData>\n</PrefsData>", None):
                if text is None:
                    os.remove(prefs)
                else:
                    with open(prefs, "w", encoding="utf-8") as f:
                        f.write(text)
                open(mark, "w").close()
                kw = dict({"hold_state": lambda g: "free"}, **kw)
                at_fire, note = L.guarded(read, game="b", **kw)
                check("silent_start:%s:%s" % (label, "loud" if text == loud else "bare" if text else "no file"),
                      "<volumeMaster>0</volumeMaster>" in at_fire and "<volumeMusic>0</volumeMusic>" in at_fire
                      and (text != loud or "<volumeGame>0.7</volumeGame>" in at_fire) and not os.path.exists(mark)
                      and "volume 0 written" in note, note)
        check("a_silent_file_is_left_alone", L.silent_start("b") == "" and game_instance.silence_prefs(prefs) is False)
        game_instance.mods_config = lambda name=None: 1 / 0
        fired, note = L.guarded(lambda: "fired", game="b", hold_state=lambda g: "free")
        check("a_sound_that_fails_never_stops_a_launch", fired == "fired" and "COULD NOT BE WRITTEN" in note, note)
        game_instance.mods_config = lambda name=None: "/nonexistent/live/ModsConfig.xml"
        check("a_test_never_writes_a_live_prefs", L.silent_start("b") == "", "")
    finally:
        L.start_guard, L.pause, game_instance.mods_config, L._sound_mark = real
        shutil.rmtree(d, ignore_errors=True)


def _claims_bad(acquire_name="_acquire_fenced"):
    """-> the acts that called the silence, for a claim of each seat with and without the mark of a walk."""
    import shutil
    rim = os.path.join(HERE, "..", "rimflow")
    if rim not in sys.path:
        sys.path.insert(0, rim)
    import driver_lock
    import game_lock
    L = launch_behind
    real = L.silence_unheld, L.pause, L.resume, game_lock.game_of_lock
    d, got = tempfile.mkdtemp(prefix="lb_claim_"), []
    lock, take = os.path.join(d, "driver.lock"), getattr(driver_lock, acquire_name)
    try:
        calls = []
        L.silence_unheld = lambda g, **k: calls.append(g) or None
        L.pause = L.resume = lambda g, **k: {"line": "x"}
        game_lock.game_of_lock = lambda path: "b"
        me = driver_lock.my_identity()
        for seat, marked in (("BENCH", True), ("BENCH", False), ("OWNER", True)):
            del calls[:]
            if marked:
                open(lock + L.SOUND_MARK, "w").close()
            r = take(lock, seat, "x", me, None, False, None)
            got.append((seat, marked, r["ok"], list(calls)))
            driver_lock.release(lock, seat, me)
            if marked:
                os.remove(lock + L.SOUND_MARK)
        L.silence_unheld = lambda g, **k: 1 / 0
        open(lock + L.SOUND_MARK, "w").close()
        got.append(("BENCH", "failing", take(lock, "BENCH", "x", me, None, False, None)["ok"], []))
        driver_lock.release(lock, "BENCH", me)
    finally:
        L.silence_unheld, L.pause, L.resume, game_lock.game_of_lock = real
        shutil.rmtree(d, ignore_errors=True)
    return got


def t_the_next_claim_silences_a_game_that_a_walk_left_loud():
    want = [("BENCH", True, True, ["b"]), ("BENCH", False, True, []), ("OWNER", True, True, []), ("BENCH", "failing", True, [])]
    got = _claims_bad()
    check("the_next_claim_silences_a_game_that_a_walk_left_loud", got == want, str(got))
    import driver_lock
    try:
        _exec_planted(driver_lock, "_c_no_hook", "_acquire_fenced", 'elif res.get("ok") and', "elif False and")
        red = _claims_bad("_c_no_hook")
    finally:
        driver_lock.__dict__.pop("_c_no_hook", None)
    check("claim_planted_red:_c_no_hook", red != want, str(red))
    # the release: resume silences once the game reads free, and not while it is held
    L = launch_behind
    real, calls = (L.silence, L._change), []
    try:
        L.silence, L._change = (lambda g, *a: calls.append(g) or {"off": True, "line": "sound OFF"}), (lambda *a, **k: [])
        r = [L.resume("b", hold_state=lambda g, hs=hs: hs)["line"] for hs in ("held", "unknown", "free")]
    finally:
        L.silence, L._change = real
    check("the_release_silences", calls == ["b"] and r[2].endswith("; sound OFF"), "%s %s" % (calls, r))


def main():
    t_a_test_never_reaches_a_live_guard()
    t_the_window_check_can_read_red()
    t_a_hold_is_per_game_window()
    t_a_per_game_guard_answers_for_its_games()
    t_a_guard_ends_with_its_own_game()
    t_a_guard_costs_almost_nothing()
    t_the_guards_check_can_read_red()
    t_the_pauses_never_leave_a_game_in_front()
    t_builds_never_share_a_script()
    t_the_guard_watches_a_one_seven_game()
    t_every_start_goes_through_guarded()
    t_the_guard_is_up_before_the_launch_fires()
    t_a_front_reason_starts_no_guard_and_says_why()
    t_a_guard_that_cannot_start_never_stops_the_launch()
    t_start_guard_waits_for_ready()
    t_the_probe_sees_the_other_game_handed_the_foreground()
    t_a_direct_start_shows_the_window_without_activating_it()
    t_the_hold_readings_never_turn_unknown_into_an_answer()
    t_the_guard_is_off_while_held_and_back_at_the_release()
    t_a_guard_started_on_a_held_game_starts_off()
    t_the_hold_hooks_fire_at_the_release()
    t_a_walk_is_not_ready_while_the_guard_is_on()
    t_lifting_his_windows_never_sets_topmost()
    t_a_launch_under_a_hold_spares_the_held_game()
    t_a_shown_game_is_heard_and_its_music_never()
    t_only_a_game_held_for_him_is_heard()
    t_the_sound_waits_for_the_window()
    t_every_start_is_silent()
    t_the_next_claim_silences_a_game_that_a_walk_left_loud()
    print("selftest_launch_behind: %s" % ("ALL PASS" if not FAILS else "FAILED: " + ", ".join(FAILS)))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
