#!/usr/bin/env python3
"""selftest_walk_look_gate.py - the Walk brief card stages the walk and needs a fresh judge's look READY.

Page: design/specs/2026-12-13-walk-brief-card-needs-the-look/boundary.md (line
RIMMANDRAKE_GATE_HIS_WALK_ON_STAGED_WALK_AND_JUDGED_LOOK). One t_ test per promise,
with the promise's name. Offline: a git fixture, a fake walk_stage process, a fake game picker; no game, no model.
"""
import contextlib
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from unittest.mock import patch

HERE = os.path.dirname(os.path.abspath(__file__))
UTILS = os.path.join(os.path.dirname(HERE), "Utils")
for _p in (HERE, UTILS):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import maturation as M              # noqa: E402
import maturation_autonomy as A     # noqa: E402
import maturation_dispatch as MD    # noqa: E402

MOD, VER = "WalkGate", "0.1.0"
FAILS = []
TMP = tempfile.mkdtemp(prefix="walk_look_gate_")
os.environ["RM_HOST"] = "archmagi"     # the tick's machine: Steve1 and Steve2 are another machine's games here
os.environ["RM_MATURATION_DISPATCH_DIR"] = os.path.join(TMP, "dispatch")
CONFIG = {"save": "WALK", "stations": [
    {"name": "the cord", "rect": [1, 1, 4, 4], "look": "one cord from the wall to the lamp",
     "test_now": "flip the switch", "open": ["his pick: which cord colour?", "a known fault: the cut end"]}]}


def check(name, good, got=""):
    print("%s %s%s" % ("ok  " if good else "FAIL", name, "" if good else "  [read: %s]" % (got,)))
    if not good:
        FAILS.append(name)


def git(root, *args):
    r = subprocess.run(["git", "-C", root] + list(args), capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stderr
    return r.stdout.strip()


def put(root, rel, text):
    p = os.path.join(root, rel)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8") as f:
        f.write(text if isinstance(text, str) else json.dumps(text, indent=1))


def commit(root, msg="x"):
    git(root, "add", "-A")
    git(root, "commit", "-q", "-m", msg)
    return git(root, "rev-parse", "HEAD")


def fixture(name, stage="pre_human", arrivals=1):
    root = os.path.join(TMP, name)
    os.makedirs(root)
    git(root, "init", "-q", "-b", "main")
    git(root, "config", "user.email", "selftest@example.invalid")
    git(root, "config", "user.name", "selftest")
    src = "src/RimMandrake/%s/" % MOD
    put(root, src + "About/About.xml", "<ModMetaData><name>WalkGate</name></ModMetaData>")
    put(root, src + "Assemblies/WalkGate.dll", "dll 1")
    put(root, src + "CHANGELOG.md", "# notes\n")
    put(root, src + "Source/Thing.cs", "class Thing {}\n")
    v = "design/concepts/%s/version/" % MOD
    put(root, v + "walk_stage.json", CONFIG)
    put(root, v + "small_list.json", {"tier": "small"})
    put(root, v + "VERSION.json", {"version": VER})
    put(root, v + "stage_record.json", {"mod": MOD, "version": VER, "stage": stage, "pre_human_arrivals": arrivals,
                                        "moves": [], "cycles": {"visit": 0, "total": 0}})
    commit(root, "fixture")
    return root


def record(root, state, build=None, lines=(), arrival=1, captures="D:\\ClaudeWork\\rimmandrake\\showings\\walk_look_x"):
    b = build if build is not None else M.walk_look_build(root, MOD)[0]
    put(root, "design/concepts/%s/%s" % (MOD, M.WALK_LOOK % arrival),
        {"mod": MOD, "arrival": arrival, "state": state, "lines": list(lines), "why": None, "build": b, "sha": "abc1234",
         "game": "ArchSmall", "captures": captures, "model": "opus", "unit": "rm-walk-look-x", "at": "now"})


def clauses(res):
    return [r["clause"] for r in res["verdict"]["refusals"]]


def route(root, stage="pre_human", s=None):
    """The tick's route for one row at `stage`, its other readers faked: no walk ticket, every earlier card complete,
    no check owed, no Designer chain."""
    row = {"mod": MOD, "stage": stage, "decision": "not_offline"}
    with patch.object(A, "_walk_prep", return_value=False), patch.object(A, "_cards_wait", return_value=False):
        A._route(root, {}, s if s is not None else {}, {"live_units": []}, row, VER, lambda m: None, lambda m: True,
                 lambda *a, **k: [], fx_walk_owed=lambda r, m: {"owed": {}, "why": []})
    return row


def t_the_walk_needs_a_ready_look_on_the_build_of_now():
    root = fixture("clause")
    none = M.walk_look_read(root, MOD)
    ev = M.evaluate(root, MOD, "his_walk", by="CONDUCTOR", why="x")
    ref = next((r for r in ev["verdict"]["refusals"] if r["clause"] == "walk_look"), {})
    check("the-walk-needs-a-ready-look-on-the-build-of-now: no record refuses walk_look, and the refusal names the "
          "record and the unit's command", not none["ready"] and "walk_look" in clauses(ev)
          and M.WALK_LOOK % 1 in str(ref.get("would_pass")) and "walk-look-unit" in str(ref.get("smallest_fix")),
          (none["why"], clauses(ev), ref))
    record(root, "READY")
    ev = M.evaluate(root, MOD, "his_walk", by="CONDUCTOR", why="x")
    check("the-walk-needs-a-ready-look-on-the-build-of-now: a READY record on the build of HEAD meets walk_look",
          M.walk_look_read(root, MOD)["ready"] and "walk_look" not in clauses(ev), clauses(ev))
    for state in ("NOT READY", "COULD NOT LOOK"):
        record(root, state, lines=["station 1: tile t1: a cut cord end"])
        check("the-walk-needs-a-ready-look-on-the-build-of-now: %s is not met" % state,
              not M.walk_look_read(root, MOD)["ready"]
              and "walk_look" in clauses(M.evaluate(root, MOD, "his_walk", by="CONDUCTOR", why="x")))
    put(root, "design/concepts/%s/%s" % (MOD, M.WALK_LOOK % 1), "{not json")
    check("the-walk-needs-a-ready-look-on-the-build-of-now: an unreadable record is not met",
          not M.walk_look_read(root, MOD)["ready"])
    record(root, "READY")
    put(root, "src/RimMandrake/%s/CHANGELOG.md" % MOD, "# notes, more\n")
    put(root, "src/RimMandrake/%s/Source/Thing.cs" % MOD, "class Thing { int x; }\n")
    commit(root, "a note and C# source that ships no new DLL")
    check("the-walk-needs-a-ready-look-on-the-build-of-now: a note or unbuilt C# source is not a new build",
          M.walk_look_read(root, MOD)["ready"], M.walk_look_read(root, MOD)["why"])
    put(root, "src/RimMandrake/%s/Assemblies/WalkGate.dll" % MOD, "dll 2")
    commit(root, "a new DLL")
    got = M.walk_look_read(root, MOD)
    check("the-walk-needs-a-ready-look-on-the-build-of-now: a READY look of another build is not met",
          not got["ready"] and any("build of now" in w for w in got["why"]), got["why"])
    record(root, "READY")
    put(root, "design/concepts/%s/version/walk_stage.json" % MOD, dict(CONFIG, save="WALK2"))
    commit(root, "a new walk config")
    check("the-walk-needs-a-ready-look-on-the-build-of-now: a changed walk config is a new build",
          not M.walk_look_read(root, MOD)["ready"])
    record(root, "READY")
    put(root, "design/concepts/%s/version/small_list.json" % MOD, {"tier": "small", "want": ["WalkGate"]})
    commit(root, "a new small list")
    got = M.walk_look_read(root, MOD)
    ev = M.evaluate(root, MOD, "his_walk", by="CONDUCTOR", why="x")
    check("the-walk-needs-a-ready-look-on-the-build-of-now: a changed small list is a new build",
          not got["ready"] and "walk_look" in clauses(ev), (got["why"], clauses(ev)))
    record(root, "READY")
    with patch.object(M, "walk_look_build", return_value=(None, "git could not be read")):
        got = M.walk_look_read(root, MOD)
    check("the-walk-needs-a-ready-look-on-the-build-of-now: a build that cannot be read is not met",
          not got["ready"] and any("could not be read" in w for w in got["why"]), got["why"])

    root = fixture("second_arrival", arrivals=2)
    record(root, "READY")
    ev = M.evaluate(root, MOD, "his_walk", by="CONDUCTOR", why="x")
    check("the-walk-needs-a-ready-look-on-the-build-of-now: arrival 1 READY cannot satisfy arrival 2",
          not M.walk_look_read(root, MOD)["ready"] and "walk_look" in clauses(ev), clauses(ev))
    record(root, "READY", arrival=2)
    ev = M.evaluate(root, MOD, "his_walk", by="CONDUCTOR", why="x")
    check("the-walk-needs-a-ready-look-on-the-build-of-now: arrival 2 READY satisfies arrival 2",
          M.walk_look_read(root, MOD)["ready"] and "walk_look" not in clauses(ev), clauses(ev))


def t_open_lines_refuse_nothing():
    root = fixture("open")
    record(root, "READY")
    ev = M.evaluate(root, MOD, "his_walk", by="CONDUCTOR", why="x")
    row = route(root)
    check("open-lines-refuse-nothing: stations with OPEN lines and a READY look: the clause is met and the tick "
          "completes the card", "walk_look" not in clauses(ev) and row.get("aut") == "autocard"
          and row.get("card_to") == "his_walk", (clauses(ev), row))


def t_no_walk_config_starts_its_build():
    root = fixture("noconfig")
    os.remove(os.path.join(root, "design", "concepts", MOD, "version", "walk_stage.json"))
    commit(root, "no walk config")
    row = route(root)
    check("no-walk-config-starts-its-build: no walk_stage.json is one steward run that writes it, never blocked",
          row.get("aut") == "steward" and row.get("steward_kind") == "walk_config" and row.get("decision") != "blocked"
          and "walk_stage.json" in str(row.get("steward_need")), row)
    put(root, "design/concepts/%s/version/walk_stage.json" % MOD, {"save": "WALK", "stations": [{"name": "s", "rect": [1, 1, 0, 4]}]})
    row2 = route(root)
    check("no-walk-config-starts-its-build: a wrong walk config is a steward run too, on its own state",
          row2.get("steward_kind") == "walk_config" and row2.get("steward_key") != row.get("steward_key"), row2)
    name = A.item_name(dict(row, mod="ExplosiveKnockback"), set())
    check("no-walk-config-starts-its-build: its item has a name", bool(name) and "WALK_CONFIG" in name, name)


class Launched:
    def __init__(self):
        self.calls = []

    def __call__(self, argv, spec, **kw):
        self.calls.append((argv, spec))
        return subprocess.CompletedProcess(argv, 0, "", "")


def t_the_tick_stages_and_looks_on_a_free_game():
    root = fixture("look")
    row = route(root)
    bn = M.walk_look_build(root, MOD)[0]
    check("the-tick-stages-and-looks-on-a-free-game: no record is the act autowalklook, keyed on the build",
          row.get("aut") == "autowalklook" and row.get("steward_key", "").endswith(bn), row)
    st = {"mods": {MOD: {}}}
    picked = []
    fx = {"pick_game": lambda cfg, bridge, purpose, held=None, only=None: (picked.append(held) or ("b", [])),
          "walk_look_unit": lambda mod, game, seat: (0, "STARTED rm-walk-look-x", "rm-walk-look-x")}
    A.walk_look_launch({}, st, [row, {"mod": "Other", "game": "a", "decision": "launch"}], row, 100, fx)
    s = st["mods"][MOD]
    check("the-tick-stages-and-looks-on-a-free-game: the unit starts on the free game, booked; a game another run takes "
          "this tick is held", row.get("decision") == "live" and s.get("walk_look_unit", {}).get("game") == "b"
          and s["steward"][row["steward_key"]]["unit"] == "rm-walk-look-x" and picked == [{"a": "(this tick: Other)"}],
          (row, s, picked))
    row3 = route(root, s=s)
    row3["aut"] = "autowalklook"
    held = A._walk_look_unit_holds(row3, s, root, {"unit_active": lambda u: True})
    check("the-tick-stages-and-looks-on-a-free-game: while the unit runs the row is live", held
          and row3.get("decision") == "live", row3)
    import control as C
    fake = Launched()
    with patch.object(C, "launch_unit", fake):
        rc, text, unit = MD.walk_look_unit(MOD, "b", "BENCH", now=5)
    argv, spec = fake.calls[0]
    check("the-tick-stages-and-looks-on-a-free-game: the unit runs walk-look-unit on that game through the one launch "
          "door, held by `pipe off game:`", rc == 0 and unit == "rm-walk-look-walkgate-5" and spec.get("family") == "walk_look"
          and spec.get("game") == "b" and "walk-look-unit" in argv and argv[argv.index("--game") + 1] == "b"
          and "walk_look" in C.FAMILIES, (rc, text, spec, argv))


def t_no_free_game_is_a_wait():
    root = fixture("wait")
    row = route(root)
    st = {"mods": {MOD: {}}}
    reasons = ["ArchBig: driven by rm-x", "ArchSmall: his hold"]
    A.walk_look_launch({}, st, [row], row, 100, {"pick_game": lambda *a, **k: (None, reasons),
        "walk_look_unit": lambda *a: (_ for _ in ()).throw(AssertionError("no unit without a game"))})
    check("no-free-game-is-a-wait: no free game reads launch_wait with each game's reason, nothing booked",
          row.get("decision") == "launch_wait" and "launch_wait" in A.WAIT and all(r in row.get("why", "") for r in reasons)
          and not any(st["mods"][MOD].get(k) for k in ("steward", "walk_look_unit")), (row, st))
    s = {"steward": {"k": {"unit": "u1", "failed": None, "tries": 1}},
         "walk_look_unit": {"unit": "u1", "game": "a", "key": "k"}}
    r2 = {"mod": MOD, "aut": "autowalklook", "steward_key": "k"}
    held = A._walk_look_unit_holds(r2, s, root, {"unit_active": lambda u: False, "walk_look_result": lambda m: {
        "unit": "u1", "state": "wait", "text": "the game was taken before the walk stager's lock"}})
    check("no-free-game-is-a-wait: a unit whose game was taken before its lock is a wait, its try not spent",
          held and r2.get("decision") == "launch_wait" and "k" not in s["steward"] and "walk_look_unit" not in s, (r2, s))


class Ran:
    """A subprocess.run stand-in: records argv, answers with one stdout and exit code."""

    def __init__(self, out, rc=0):
        self.out, self.rc, self.calls = out, rc, []

    def __call__(self, argv, **kw):
        self.calls.append(argv)
        return subprocess.CompletedProcess(argv, self.rc, self.out, "")


def t_a_walk_look_may_take_a_stevedesktop_game():
    root = fixture("steve")
    row = route(root)
    st = {"mods": {MOD: {}}}
    seen = []

    def pick(cfg, bridge, purpose, held=None, only=None):
        seen.append((list(cfg.get("game_instances") or []), dict(only or {})))
        return "stevedesktop.b", ["ArchBig: driven by rm-x", "ArchSmall: driven by rm-y"]
    cfg = {"game_instances": ["a", "b"], "host_games": ["stevedesktop", "stevedesktop.b"]}
    with patch.object(MD, "host_switch_refusal", lambda g: "SteveDesktop is closed" if g == "stevedesktop" else None):
        A.walk_look_launch(cfg, st, [row], row, 100, {"pick_game": pick, "walk_look_unit": lambda mod, game, seat: (
            0, "SteveDesktop: STARTED rm-walk-look-walkgate-9", "rm-walk-look-walkgate-9")})
    s = st["mods"][MOD]
    check("a-walk-look-may-take-a-stevedesktop-game: the look picks over this machine's games, then host_games; a closed "
          "host game is refused by name", seen == [(["a", "b", "stevedesktop", "stevedesktop.b"],
                                                    {"stevedesktop": "SteveDesktop is closed"})], seen)
    check("a-walk-look-may-take-a-stevedesktop-game: the unit on Steve2 is booked with its game",
          row.get("decision") == "live" and s.get("walk_look_unit", {}).get("game") == "stevedesktop.b", (row, s))
    import control as C
    ran = Ran('STARTING\n{"rc": 0, "text": "STARTED rm-walk-look-walkgate-9: walk_stage.py", "unit": "rm-walk-look-walkgate-9"}\n')
    with patch.object(C, "launch_unit", side_effect=AssertionError("a SteveDesktop game's unit starts there")):
        rc, text, unit = MD.walk_look_unit(MOD, "stevedesktop.b", "BENCH", runner=ran)
    cmd = " ".join(ran.calls[0]) if ran.calls else ""
    check("a-walk-look-may-take-a-stevedesktop-game: its unit starts on SteveDesktop over its door, in the seat clone "
          "after ./sync", rc == 0 and unit == "rm-walk-look-walkgate-9" and "mandrake@stevedesktop-wsl" in cmd
          and "./sync" in cmd and "walk-look-start WalkGate --game Steve2 --seat BENCH" in cmd and "SteveDesktop" in text,
          (rc, text, unit, cmd))
    rc, text, unit = MD.walk_look_unit(MOD, "stevedesktop.b", "BENCH", runner=Ran("COULD NOT LAUNCH: the host's seat "
                                                                                    "clone could not sync\n", rc=75))
    check("a-walk-look-may-take-a-stevedesktop-game: a start that failed there names why and starts nothing",
          rc != 0 and unit is None and "could not sync" in text, (rc, text, unit))
    res = {"mod": MOD, "unit": "rm-walk-look-walkgate-9", "state": "ok", "sha": "abc1234", "look": "READY", "text": "x"}
    ran = Ran(json.dumps({"active": False, "result": res}) + "\n")
    got = MD.walk_look_state(MOD, "rm-walk-look-walkgate-9", "stevedesktop.b", runner=ran)
    check("a-walk-look-may-take-a-stevedesktop-game: the tick reads its unit and result on SteveDesktop",
          got == (False, res) and "walk-look-state WalkGate --unit rm-walk-look-walkgate-9" in " ".join(ran.calls[0]),
          (got, ran.calls))
    got = MD.walk_look_state(MOD, "u", "stevedesktop.b", runner=Ran("", rc=255))
    check("a-walk-look-may-take-a-stevedesktop-game: a state that cannot be read there is could not look, never ended",
          got == (None, None), got)
    seen = []
    with patch.object(MD, "walk_look_state", lambda m, u, g: seen.append(g) or (False, res)):
        r3 = {"mod": MOD, "aut": "autowalklook", "steward_key": "k"}
        s3 = {"steward": {"k": {"unit": res["unit"], "failed": None, "tries": 1}},
              "walk_look_unit": {"unit": res["unit"], "game": "stevedesktop.b", "key": "k"}}
        held = A._walk_look_unit_holds(r3, s3, root, {"tree_holds": lambda r, sha: True})
    check("a-walk-look-may-take-a-stevedesktop-game: an ended unit there is read as one here: its result booked",
          not held and seen == ["stevedesktop.b"] and "walk_look_unit" not in s3 and s3["steward"]["k"]["landed"] == "x"
          and not s3["steward"]["k"]["failed"], (held, seen, s3))
    out = io.StringIO()
    with patch.object(MD, "walk_look_unit", lambda mod, game, seat, **kw: (0, "STARTED u7", "u7")), \
            contextlib.redirect_stdout(out):
        rc = MD.main(["walk-look-start", MOD, "--game", "Steve2", "--seat", "BENCH"])
    line = [x for x in out.getvalue().splitlines() if x.startswith("{")]
    check("a-walk-look-may-take-a-stevedesktop-game: walk-look-start prints the start as one JSON line",
          rc == 0 and line and json.loads(line[-1]) == {"rc": 0, "text": "STARTED u7", "unit": "u7"}, out.getvalue())
    out = io.StringIO()
    with patch.object(MD, "unit_active", lambda u: False), patch.object(MD, "walk_look_result", lambda m: res), \
            contextlib.redirect_stdout(out):
        rc = MD.main(["walk-look-state", MOD, "--unit", "u7"])
    line = [x for x in out.getvalue().splitlines() if x.startswith("{")]
    check("a-walk-look-may-take-a-stevedesktop-game: walk-look-state prints the unit's state and result as one JSON line",
          rc == 0 and line and json.loads(line[-1]) == {"active": False, "result": res}, out.getvalue())


def t_the_unit_reaches_windows():
    import control as C
    import detached_helper as DH
    fake = Launched()
    with patch.object(C, "launch_unit", fake), patch.object(DH, "unit_interop", lambda: "/run/WSL/9_interop"), \
            patch.object(DH, "unit_path", lambda base, exe: "/usr/bin:/mnt/c/Users/x/AppData/Local/Microsoft/WindowsApps"):
        rc, text, unit = MD.walk_look_unit(MOD, "b", "BENCH", now=6)
    argv = fake.calls[0][0] if fake.calls else []
    check("the-unit-reaches-windows: the unit gets a working interop socket and the Windows dirs on its PATH",
          rc == 0 and "WSL_INTEROP=/run/WSL/9_interop" in argv
          and "PATH=/usr/bin:/mnt/c/Users/x/AppData/Local/Microsoft/WindowsApps" in argv, argv)


def t_the_unit_carries_the_machine_settings():
    import control as C
    fake = Launched()
    with patch.object(C, "launch_unit", fake), patch.dict(os.environ, {
            "RM_BIG_ROOT": "/home/mandrake/rmbig", "RM_BIG_KINDS": "scratch,helper,mod",
            "RM_GAME_USERDATA": "/mnt/c/Users/sjlewis/rimworld-userdata"}):
        MD.walk_look_unit(MOD, "b", "BENCH", now=7)
    argv = fake.calls[0][0] if fake.calls else []
    check("the-unit-carries-the-machine-settings: the unit carries the machine's own settings (its clone pool's disk, its "
          "game paths), as a detached run does", "RM_BIG_ROOT=/home/mandrake/rmbig" in argv
          and "RM_BIG_KINDS=scratch,helper,mod" in argv
          and "RM_GAME_USERDATA=/mnt/c/Users/sjlewis/rimworld-userdata" in argv, argv)


def t_a_wait_refusal_on_the_walk_look_retries():
    root = fixture("wait_retry", stage="his_walk")
    bn = M.walk_look_build(root, MOD)[0]
    floor_err = ("scratch_clone failed (exit 1): scratch_clone: FAILED: POOL REFUSED: disk floor: 4.44 GB free on the "
                 "filesystem for /home/mandrake/rm/runs/clones, less the largest clone (0.0 GB), is under the 210 GB "
                 "floor (slot_allocator.ops.disk_brake_free_gb in control store); free disk or remove a finished "
                 "clone, then retry")
    bad_floor = ("scratch_clone failed (exit 1): scratch_clone: FAILED: POOL REFUSED: the pool's disk floor "
                 "RM_POOL_FLOOR_GB cannot be read: ValueError: could not convert string to float: 'bad'")

    def raise_floor(_item):
        raise RuntimeError(floor_err)

    def raise_bad(_item):
        raise RuntimeError(bad_floor)

    res_wait = MD.walk_look_worker(MOD, "b", "u-floor", take=raise_floor, showings=os.path.join(TMP, "showings"))
    res_fail = MD.walk_look_worker(MOD, "b", "u-bad-floor", take=raise_bad, showings=os.path.join(TMP, "showings"))
    check("a-wait-refusal-on-the-walk-look-retries: walk_look_worker marks POOL REFUSED disk floor as wait, unreadable "
          "floor as fail", res_wait.get("state") == "wait" and res_fail.get("state") == "fail", (res_wait, res_fail))

    s_hold = {"steward": {"k": {"unit": "u-old", "failed": None, "tries": 1}},
              "walk_look_unit": {"unit": "u-old", "game": "stevedesktop.b", "key": "k"}}
    r_hold = {"mod": MOD, "aut": "autowalklook", "steward_key": "k"}
    held = A._walk_look_unit_holds(r_hold, s_hold, root, {
        "unit_active": lambda u: False,
        "walk_look_result": lambda m: {"unit": "u-old", "state": "fail", "text": "RuntimeError: " + floor_err}})
    check("a-wait-refusal-on-the-walk-look-retries: an ended unit whose fail text is a wait refusal drops its try and "
          "reads launch_wait", held and r_hold.get("decision") == "launch_wait" and "k" not in s_hold["steward"]
          and "walk_look_unit" not in s_hold, (held, r_hold, s_hold))

    key = "%s|his_walk|autowalklook|%s" % (VER, bn)
    for label, failed_text, want_retry in (
        ("disk_floor_wait", "RuntimeError: " + floor_err, True),
        ("non_wait_fault", "the look reads COULD NOT LOOK", False),
    ):
        st = {"mods": {MOD: {"steward": {key: {"item": None, "unit": "u-prev", "at": 90,
                                               "failed": failed_text, "landed": failed_text, "tries": 1}}}}}
        row = {"mod": MOD, "stage": "his_walk", "decision": "not_offline"}
        facts = {MOD: {"version": VER, "live_units": [], "ended_runs": []}}
        fx = {"designer_state": lambda m: None, "version_locked": lambda m: True,
              "version_evidence": lambda m: None, "open_items": lambda ids, **kw: [],
              "live_endings": lambda ids: {}, "version_bugs": lambda *a, **k: [],
              "adopt_walk": lambda *a, **k: None, "walk_owed": lambda r, m: {"owed": {}, "why": []},
              "walk_prep": lambda *a, **k: False, "cards_states": lambda *a, **k: {}}
        with patch.object(A, "_walk_prep", return_value=False), patch.object(A, "_cards_wait", return_value=False):
            rows_out, launches_out = A.resolve(root, {}, st, facts, [row], [], 100, fx)
        if want_retry:
            ok = MOD in launches_out and rows_out[0].get("decision") == "autowalklook"
        else:
            ok = MOD not in launches_out and rows_out[0].get("decision") == "launch_failed"
        check("a-wait-refusal-on-the-walk-look-retries: resolve %s -> retry=%s" % (label, want_retry),
              ok, (rows_out[0], launches_out))


def t_a_walk_look_takes_a_freed_game_first():
    def first_free(cfg, bridge, purpose, held=None, only=None):
        for g in cfg.get("game_instances") or []:
            if g not in (held or {}) and g not in (only or {}):
                return g, []
        return None, ["every game: %s" % sorted(held or {})]
    look1 = {"mod": "Ignition", "stage": "his_walk", "aut": "autowalklook", "decision": "autowalklook", "steward_key": "k1"}
    look2 = {"mod": "FlowWorks", "stage": "his_walk", "aut": "autowalklook", "decision": "autowalklook", "steward_key": "k2"}
    share = {"mod": "LeaningScrub", "stage": "in_game", "decision": "launch", "game": "a", "why": "a share"}
    later = {"mod": "Other", "stage": "his_walk", "decision": "launch", "game": "b", "why": "a deploy at his walk"}
    rows = [share, later, look1, look2]     # the advancing list's order: Ignition first
    st = {"mods": {"Ignition": {}, "FlowWorks": {}, "LeaningScrub": {}, "Other": {},
                   "Busy": {"walk_look_unit": {"unit": "rm-walk-look-busy-1", "game": "c"}}}}
    cfg = {"game_instances": ["a", "b", "c"]}
    launches = A.walk_looks_first(cfg, st, rows, ["LeaningScrub", "Other", "FlowWorks", "Ignition"],
                                  {"pick_game": first_free, "unit_active": lambda u: True})
    check("a-walk-look-takes-a-freed-game-first: a game this tick gave a mod at an earlier stage goes to the walk look; "
          "that row waits a tick, the look named", look1.get("walk_look_pick", (None,))[0] == "a"
          and share.get("decision") == "launch_wait" and "Ignition" in share.get("why", "")
          and "LeaningScrub" not in launches, (look1, share, launches))
    check("a-walk-look-takes-a-freed-game-first: a row at the same stage keeps its game; a running unit's game and the "
          "first look's game are never picked again", later.get("decision") == "launch" and "Other" in launches
          and look2.get("walk_look_pick", ("x",))[0] is None, (later, look2))
    st["mods"]["Ignition"] = {}
    A.walk_look_launch(cfg, st, rows, look1, 100, {
        "pick_game": lambda *a, **k: (_ for _ in ()).throw(AssertionError("the pick was made")),
        "walk_look_unit": lambda mod, game, seat: (0, "STARTED u1", "u1")})
    check("a-walk-look-takes-a-freed-game-first: the look starts on the game it was given, read once",
          look1.get("decision") == "live" and st["mods"]["Ignition"].get("walk_look_unit", {}).get("game") == "a", look1)
    pre_look = {"mod": "PreMod", "stage": "pre_human", "aut": "autowalklook", "decision": "autowalklook", "steward_key": "kp"}
    his_look = {"mod": "HisMod", "stage": "his_walk", "aut": "autowalklook", "decision": "autowalklook", "steward_key": "kh"}
    A.walk_looks_first({"game_instances": ["a"]}, {"mods": {"PreMod": {}, "HisMod": {}}}, [pre_look, his_look],
                       ["PreMod", "HisMod"], {"pick_game": first_free})
    check("a-walk-look-takes-a-freed-game-first: his_walk picks before pre_human even when pre_human appears first",
          his_look.get("walk_look_pick", (None,))[0] == "a" and pre_look.get("walk_look_pick", ("x",))[0] is None,
          (pre_look, his_look))


def t_a_not_ready_look_sends_its_faults_to_the_builder():
    root = fixture("faults")
    lines = ["station 1: tile s01_t00: a cut cord end beside the lamp", "station 1: tile s01_t01: the switch is unwired"]
    record(root, "NOT READY", lines=lines)
    row = route(root)
    need = str(row.get("steward_need"))
    check("a-not-ready-look-sends-its-faults-to-the-builder: one steward run names each fault, the record and the "
          "captures; the stage stays", row.get("aut") == "steward" and row.get("steward_kind") == "walk_look_faults"
          and all(x in need for x in lines) and M.WALK_LOOK % 1 in need and "walk_look_x" in need
          and row.get("stage") == "pre_human" and (M.load(root, MOD) or {}).get("stage") == "pre_human", row)
    name = A.item_name(row, set())
    check("a-not-ready-look-sends-its-faults-to-the-builder: its item has a name", bool(name) and "WALK_LOOK" in name,
          name)
    put(root, "src/RimMandrake/%s/Assemblies/WalkGate.dll" % MOD, "dll fixed")
    commit(root, "the fix")
    booked = {"steward": {row["steward_key"]: {"item": "FIX_ITEM", "unit": "u-fix", "failed": None, "tries": 1}}}
    check("a-not-ready-look-sends-its-faults-to-the-builder: the fix run, booked and ended, changes the build, so the "
          "tick looks again", route(root, s=booked).get("aut") == "autowalklook")
    unbooked = route(root)
    check("a-not-ready-look-sends-its-faults-to-the-builder: a build that changed with no fix run ever booked gets the "
          "fix run of the look's own build, not a look",
          unbooked.get("aut") == "steward" and unbooked.get("steward_key") == row["steward_key"], unbooked)
    record(root, "COULD NOT LOOK")
    s = {"steward": {"k": {"unit": "u1", "failed": None, "tries": 1}},
         "walk_look_unit": {"unit": "u1", "game": "a", "key": "k"}}
    r2 = {"mod": MOD, "aut": "autowalklook", "steward_key": "k"}
    held = A._walk_look_unit_holds(r2, s, root, {"unit_active": lambda u: False, "tree_holds": lambda r, sha: True,
                                                  "walk_look_result": lambda m: {"unit": "u1", "state": "ok", "sha": "abc",
                                                                                 "look": "COULD NOT LOOK",
                                                                                 "text": "the look reads COULD NOT LOOK"}})
    check("a-not-ready-look-sends-its-faults-to-the-builder: a COULD NOT LOOK is the act's failure, tried again only "
          "when transient", not held and s["steward"]["k"]["failed"] and not A.transient(s["steward"]["k"]["failed"]),
          s)


def t_an_ended_look_of_another_mod_holds_no_game():
    # 2026-12-13 11:55 PM PST: FlowWorks and GimmeSomeSlack waited on the fix runs of their looks, so their rows were no
    # walk look act and nothing read that their walk-look units had ended; ArchBig and Steve2 read "driven by" the dead
    # units and ExplosiveKnockback's look waited 26 min beside a free Steve2
    def first_free(cfg, bridge, purpose, held=None, only=None):
        for g in cfg.get("game_instances") or []:
            if g not in (held or {}):
                return g, []
        return None, ["%s: driven by %s" % (g, (held or {})[g]) for g in cfg.get("game_instances") or []]
    res = {"unit": "rm-walk-look-fixing-1", "state": "ok", "text": "the look reads NOT READY", "look": "NOT READY"}

    def state(units):
        return {"mods": {"Waiting": {}, "Fixing": {"walk_look_unit": {"unit": "rm-walk-look-fixing-1", "game": "a",
                                                                      "key": "k"}}}}
    look = {"mod": "Waiting", "stage": "pre_human", "aut": "autowalklook", "decision": "autowalklook", "steward_key": "kw"}
    st = state(None)
    A.walk_looks_first({"game_instances": ["a"]}, st, [look], ["Waiting"], {
        "pick_game": first_free, "unit_active": lambda u: False, "walk_look_result": lambda m: res})
    wu = st["mods"]["Fixing"]["walk_look_unit"]
    check("an-ended-look-of-another-mod-holds-no-game: a walk-look unit that ended holds its game no more, though its "
          "own mod's row never read the end", look.get("walk_look_pick", (None,))[0] == "a", look)
    check("an-ended-look-of-another-mod-holds-no-game: the end and its result are kept on the record for its own mod",
          wu.get("ended") is True and wu.get("result") == res, wu)
    for word, active in (("runs", True), ("cannot be read", None)):
        look = {"mod": "Waiting", "stage": "pre_human", "aut": "autowalklook", "decision": "autowalklook",
                "steward_key": "kw"}
        st = state(None)
        A.walk_looks_first({"game_instances": ["a"]}, st, [look], ["Waiting"], {
            "pick_game": first_free, "unit_active": lambda u, active=active: active, "walk_look_result": lambda m: res})
        check("an-ended-look-of-another-mod-holds-no-game: a unit that %s keeps its game" % word,
              look.get("walk_look_pick", ("x",))[0] is None
              and not st["mods"]["Fixing"]["walk_look_unit"].get("ended"), look)


def _first_free(cfg, bridge, purpose, held=None, only=None):
    for g in cfg.get("game_instances") or []:
        if g not in (held or {}) and g not in (only or {}):
            return g, []
    return None, ["%s: driven by %s" % (g, (held or {}).get(g)) for g in cfg.get("game_instances") or []]


def t_a_walk_look_never_takes_the_game_of_a_live_driver():
    # 2026-12-14 2:05 AM PST: the tick of 2:03 AM launched the ExplosiveKnockback visit 6 driver on Steve3; it was still
    # making its clone (no lock) when the next tick started Ignition's walk look on Steve3, so the driver's take was
    # refused (exit 75) and it ended with 0 of 14 checks run
    drv = "rm-detached-bench-rimmandrake-drive-explosiveknockback-in-1"

    def world(live):
        st = {"mods": {"Ignition": {}, "ExplosiveKnockback": {"ingame_auto": [{"unit": drv, "visit": 6}]}}}
        raw = {"ExplosiveKnockback": {"ingame_live": [drv] if live else [],
                                      "ingame_games": {drv: "b"} if live else {}}}
        # the tick's own placement: the lock of b reads FREE (the driver has not claimed it yet)
        facts = MD.place_drivers({"game_instances": ["a", "b"]}, st, raw, {"locks": lambda g: {"state": "FREE"}})
        return st, dict({"game_instances": ["b", "a"]}, _facts=facts)

    look = {"mod": "Ignition", "stage": "his_walk", "aut": "autowalklook", "decision": "autowalklook", "steward_key": "k"}
    st, cfg = world(True)
    A.walk_looks_first(cfg, st, [look], ["Ignition"], {"pick_game": _first_free, "unit_active": lambda u: True})
    check("a-walk-look-never-takes-the-game-of-a-live-driver: the look's first pick skips the game of a driver that an "
          "earlier tick launched and that holds no lock yet", look.get("walk_look_pick", (None,))[0] == "a", look)
    seen = {}

    def pick(cfg, bridge, purpose, held=None, only=None):
        seen.update(held or {})
        return _first_free(cfg, bridge, purpose, held=held, only=only)
    row = {"mod": "Ignition", "stage": "his_walk", "aut": "autowalklook", "decision": "autowalklook", "steward_key": "k"}
    A.walk_look_launch(cfg, st, [row], row, 100, {"pick_game": pick, "unit_active": lambda u: True,
                                                  "walk_look_unit": lambda mod, game, seat: (0, "STARTED u", "u")})
    check("a-walk-look-never-takes-the-game-of-a-live-driver: the act's own pick holds that game too, by the driver",
          seen.get("b") == drv and st["mods"]["Ignition"].get("walk_look_unit", {}).get("game") == "a", (seen, row))
    st, cfg = world(False)
    look = {"mod": "Ignition", "stage": "his_walk", "aut": "autowalklook", "decision": "autowalklook", "steward_key": "k"}
    A.walk_looks_first(cfg, st, [look], ["Ignition"], {"pick_game": _first_free, "unit_active": lambda u: True})
    check("a-walk-look-never-takes-the-game-of-a-live-driver: a driver that is no longer live holds no game",
          look.get("walk_look_pick", (None,))[0] == "b", look)


    # Drive the same case through the tick so it must pass its placed facts to the real picker.
    import control as C
    import selftest_maturation as SM
    import selftest_maturation_dispatch as SD

    root = fixture("tick_live_driver", stage="his_walk")
    state_dir = os.path.join(root, "dispatch")
    env = {"RM_MATURATION_DISPATCH_DIR": state_dir, "RM_CONTROL_DB": os.path.join(root, "control.db")}
    other = "ExplosiveKnockback"
    st, _ = world(True)
    os.makedirs(state_dir)
    MD._write(os.path.join(state_dir, "state.json"), st)
    raw = {MOD: {"live_units": []}, other: {"live_units": [drv], "ingame_live": [drv], "ingame_games": {drv: "b"}}}
    row = {"mod": MOD, "stage": "his_walk", "aut": "autowalklook", "decision": "autowalklook", "steward_key": "k"}
    started = []

    def start(mod, game, seat):
        started.append((mod, game))
        return 0, "STARTED rm-walk-look-test", "rm-walk-look-test"

    fx = {"autonomy": False, "facts": lambda: raw, "locks": lambda g: {"state": "FREE"},
          "game_locks": list, "reservations": lambda games: {}, "account": lambda: (True, "KEEP"),
          "known": set, "record": lambda u: None, "releases": lambda: ([], 0), "clone": lambda: (0, 0),
          "convergence": SD.no_convergence, "pick_game": _first_free, "walk_look_unit": start}
    was = SM.isolate(root)
    try:
        with (patch.dict(os.environ, env), patch.object(MD.DH, "read_record", return_value=None),
              patch.object(MD, "decide", return_value=([row], [MOD]))):
            C.init(env["RM_CONTROL_DB"], seed_settings=True)
            cfg = dict(SD.load_cfg(), advancing=[MOD], game_instances=["b", "a"], host_games=[], enabled=True)
            MD.tick(root, cfg, True, fx=fx, now=100)
    finally:
        SM.restore(was)
    check("a-walk-look-never-takes-the-game-of-a-live-driver: the tick starts the look on a while the unlocked driver sits on b",
          started == [(MOD, "a")], (started, row))


def t_a_visit_never_takes_the_game_of_a_starting_walk_look():
    # the mirror: the in-game launch counted live drivers and deploy units only, so a walk-look unit that had started
    # and not locked yet left its game open to a visit's launch
    look = "rm-walk-look-ignition-1"
    st = {"mods": {"Ignition": {"walk_look_unit": {"unit": look, "game": "b", "key": "k"}},
                   "ExplosiveKnockback": {}}}
    drivers, games_of = MD.game_drivers(st, {}, {"unit_active": lambda u: True})
    check("a-visit-never-takes-the-game-of-a-starting-walk-look: a running walk-look unit drives its game for the "
          "in-game launch", MD.held_games(drivers, games_of) == {"b": look}, (drivers, games_of))
    drivers, games_of = MD.game_drivers(st, {}, {"unit_active": lambda u: True}, but="Ignition")
    check("a-visit-never-takes-the-game-of-a-starting-walk-look: a mod's own walk look is left out only when asked",
          MD.held_games(drivers, games_of) == {}, (drivers, games_of))
    res = {"unit": look, "state": "ok", "text": "READY", "look": "READY"}
    drivers, games_of = MD.game_drivers(st, {}, {"unit_active": lambda u: False, "walk_look_result": lambda m: res})
    check("a-visit-never-takes-the-game-of-a-starting-walk-look: a walk-look unit that ended holds no game",
          MD.held_games(drivers, games_of) == {} and st["mods"]["Ignition"]["walk_look_unit"].get("ended") is True,
          (drivers, games_of))


    import control as C
    import selftest_maturation as SM
    import selftest_maturation_dispatch as SD

    root = fixture("tick_starting_look", stage="in_game")
    state_dir = os.path.join(root, "dispatch")
    env = {"RM_MATURATION_DISPATCH_DIR": state_dir, "RM_CONTROL_DB": os.path.join(root, "control.db")}
    os.makedirs(state_dir)
    MD._write(os.path.join(state_dir, "state.json"), {
        "mods": {"Ignition": {"walk_look_unit": {"unit": look, "game": "b", "key": "k"}}}})
    facts = {MOD: {"mod": MOD, "stage": "in_game", "version": VER, "owed": "run", "visit": 1,
                   "live_units": [], "ingame_live": [], "ingame_runs": [], "run_tokens": {},
                   "certificate": {"ok": True, "rows": [], "to": "in_game"}}}
    started = []

    def deploy(mod, game, kind, purpose, seat):
        started.append((mod, game, kind))
        return 0, "STARTED rm-game-deploy-test", "rm-game-deploy-test"

    fx = {"autonomy": False, "facts": lambda: facts, "unit_active": lambda u: u == look,
          "locks": lambda g: {"state": "FREE"}, "bridge": SD.FREE_BRIDGE,
          "account": lambda: (True, "KEEP"), "record": lambda u: None, "releases": lambda: ([], 0),
          "reservations": lambda games: {}, "game_locks": list, "clone": lambda: (0, 0),
          "known": set, "convergence": SD.no_convergence, "game_deploy": deploy}
    was = SM.isolate(root)
    try:
        with (patch.dict(os.environ, env), patch.object(MD, "game_hold", return_value=None),
              patch.object(MD, "lock_says", return_value=""),
              patch.object(MD, "host_switch_refusal", return_value=None)):
            C.init(env["RM_CONTROL_DB"], seed_settings=True)
            cfg = dict(SD.load_cfg(), advancing=[MOD], game_instances=["b", "a"], host_games=[],
                       enabled=True, ingame_enabled=True, max_live=4)
            MD.tick(root, cfg, True, fx=fx, now=100)
    finally:
        SM.restore(was)
    check("a-visit-never-takes-the-game-of-a-starting-walk-look: the tick starts the visit deploy on a with both "
          "locks free and the starting look booked on b",
          started == [(MOD, "a", "visit")], started)


def t_no_second_look_while_the_fix_run_of_the_look_is_live():
    root = fixture("fix_live", stage="his_walk")
    lines = ["station 1: tile s01_t00: a cut cord end beside the lamp"]
    record(root, "NOT READY", lines=lines)
    commit(root, "the look")
    first = route(root, stage="his_walk")
    key = first.get("steward_key")
    # the fix run of the look, booked as the tick books a Gemini whole job (FlowWorks, 2026-12-13 10:01 PM PST)
    s = {"steward": {key: {"item": "FIX_ITEM", "unit": "rm-gemini-job-1", "whole_job": True, "failed": None,
                           "tries": 1}}}
    put(root, "design/concepts/%s/version/walk_stage.json" % MOD, dict(CONFIG, note="another run's config repair"))
    commit(root, "a change of the build that is not the fix")

    def at(f, stage="his_walk"):
        row = {"mod": MOD, "stage": stage, "decision": "not_offline"}
        with patch.object(A, "_walk_prep", return_value=False), patch.object(A, "_cards_wait", return_value=False):
            A._route(root, {}, s, f, row, VER, lambda m: None, lambda m: True, lambda *a, **k: [],
                     fx_walk_owed=lambda r, m: {"owed": {}, "why": []})
        return row
    live_unit = at({"live_units": ["rm-gemini-job-1"]})
    check("no-second-look-while-the-fix-run-of-the-look-is-live: a fix run listed only in live_units holds the look",
          live_unit.get("aut") is None and live_unit.get("decision") == "live"
          and live_unit.get("waits_on") == "rm-gemini-job-1", live_unit)
    live = at({"live_units": [], "whole_live": [{"item": "FIX_ITEM", "unit": "rm-gemini-job-1"}]})
    check("no-second-look-while-the-fix-run-of-the-look-is-live: a build changed by another commit while the fix run "
          "of the NOT READY look runs starts no look; the row waits on the fix run",
          live.get("aut") is None and live.get("decision") == "live" and live.get("waits_on") == "rm-gemini-job-1"
          and "FIX_ITEM" in live.get("why", ""), live)
    pre = at({"live_units": [], "whole_live": [{"unit": "rm-gemini-job-1"}]}, stage="pre_human")
    check("no-second-look-while-the-fix-run-of-the-look-is-live: at pre_human a fix run live as a whole job holds "
          "the look too", pre.get("aut") is None and pre.get("decision") == "live", pre)
    queued = at({"live_units": [], "whole_queued": [{"item": "FIX_ITEM"}]})
    check("no-second-look-while-the-fix-run-of-the-look-is-live: a fix run queued for room holds the look",
          queued.get("aut") is None and queued.get("decision") == "live", queued)
    blind = at({"live_units": None})
    check("no-second-look-while-the-fix-run-of-the-look-is-live: live runs that cannot be read start no look (a wait)",
          blind.get("aut") is None and blind.get("decision") == "launch_wait", blind)
    ended = at({"live_units": [], "whole_live": []})
    check("no-second-look-while-the-fix-run-of-the-look-is-live: once the fix run ended, the changed build gets its look",
          ended.get("aut") == "autowalklook", ended)
    root2 = fixture("fix_spent", stage="his_walk")
    record(root2, "NOT READY", lines=lines)
    commit(root2, "the look")
    row = route(root2, stage="his_walk", s={"steward": {key: {"item": "FIX_ITEM", "unit": "u-ended", "tries": 1}}})
    check("no-second-look-while-the-fix-run-of-the-look-is-live: a fix run that ended with no change of the build starts "
          "no look (the faults' steward key, which the gate reads spent)",
          row.get("aut") == "steward" and row.get("steward_key") == key, row)


def t_an_unfixed_look_gets_its_fix_run_before_a_new_look():
    """Ignition, 2026-12-14 6:11 AM PST: commits of other tickets landed while the look ran; it read NOT READY and the
    tick started a new look one minute later, with no fix run of the 17 defects."""
    root = fixture("fix_never", stage="his_walk")
    lines = ["station 1: tile s01_t00: a cut cord end beside the lamp"]
    record(root, "NOT READY", lines=lines)
    commit(root, "the look")
    key = route(root, stage="his_walk").get("steward_key")
    put(root, "design/concepts/%s/version/walk_stage.json" % MOD, dict(CONFIG, note="another ticket's commit"))
    commit(root, "a change of the build that is not the fix")
    never = route(root, stage="his_walk", s={"steward": {}})
    check("an-unfixed-look-gets-its-fix-run-before-a-new-look: a build changed before any fix run of the NOT READY look "
          "was booked gets that fix run, keyed on the look's own build, and no look",
          never.get("aut") == "steward" and never.get("steward_kind") == "walk_look_faults"
          and never.get("steward_key") == key and all(x in str(never.get("steward_need")) for x in lines), never)
    ended = route(root, stage="his_walk", s={"steward": {key: {"item": "FIX_ITEM", "unit": "u-ended", "tries": 1}}})
    check("an-unfixed-look-gets-its-fix-run-before-a-new-look: after a fix run was booked and ended, the changed build "
          "gets its look", ended.get("aut") == "autowalklook", ended)


def t_a_fix_run_that_landed_no_fix_is_run_again_not_looked_at():
    """FlowWorks, 2026-12-14 7:48 AM PST: the fix run of the look of 6:51 AM (123 defects) ended in 71 s with a runner
    error ([Errno 7] Argument list too long: agy); an art commit of another ticket had changed the build meanwhile, and
    the tick read the errored end as a landed fix and started a new look on Steve3 at 7:56 AM."""
    root = fixture("fix_unlanded", stage="his_walk")
    lines = ["station 1: tile s01_t00: a cut cord end beside the lamp"]
    record(root, "NOT READY", lines=lines)
    commit(root, "the look")
    key = route(root, stage="his_walk").get("steward_key")
    put(root, "design/concepts/%s/version/walk_stage.json" % MOD, dict(CONFIG, note="another ticket's commit"))
    commit(root, "a change of the build that is not the fix")
    cfg = {"max_live": 2, "launch_tries": 3, "steward_cap_tokens": 1000, "fix_cap_tokens": 1000}

    def at(end, tries=1, same=False, launch_failure=None):
        s = {"steward": {key: {"item": "FIX_ITEM", "unit": None if launch_failure else "rm-gemini-job-1",
                               "whole_job": True, "failed": launch_failure, "tries": tries, "filed": True}}}
        f = {"live_units": [], "whole_live": [], "whole_queued": [], "whole_by_item": {}}
        if end is not None:
            f["whole_by_item"]["FIX_ITEM"] = dict({"item": "FIX_ITEM", "state": "whole_returned"}, **end)
        row = {"mod": MOD, "stage": "his_walk", "decision": "not_offline"}
        with patch.object(A, "_walk_prep", return_value=False), patch.object(A, "_cards_wait", return_value=False):
            A._route(same or root, {}, s, f, row, VER, lambda m: None, lambda m: True, lambda *a, **k: [],
                     fx_walk_owed=lambda r, m: {"owed": {}, "why": []})
        gate = A._gate(cfg, s, row, 0, VER, live=[], f=f, root=root) if row.get("aut") == "steward" else None
        return row, gate
    for name, end in (("a runner error", {"outcome": "error", "why": "[Errno 7] Argument list too long: agy"}),
                      ("a void", {"outcome": "void", "why": "its unit is gone with no result"}),
                      ("a kill", {"outcome": "killed", "why": "the runner was stopped before landing"}),
                      ("a start that never came", {"outcome": "void", "never_started": True, "why": "handed back"})):
        row, gate = at(end)
        check("a-fix-run-that-landed-no-fix-is-run-again-not-looked-at: a fix run that ended with %s starts no look; "
              "the fix run of the look's own build goes again" % name,
              row.get("aut") == "steward" and row.get("steward_key") == key and gate and gate[0]
              and (row.get("retry_of") or {}).get("item") == "FIX_ITEM", (row, gate))
    row, gate = at({"outcome": "error", "why": "[Errno 7] Argument list too long: agy"}, tries=3)
    check("a-fix-run-that-landed-no-fix-is-run-again-not-looked-at: the same fault again and again stops for the "
          "Conductor under launch_tries, its cause in the line, and still starts no look",
          row.get("aut") == "steward" and gate and not gate[0] and gate[1][0] == "steward_spent"
          and "Argument list too long" in gate[1][1] and "clear" in gate[1][1], (row, gate))
    launch_failure = "systemd-run did not answer"
    for tries in (1, 3):
        row, gate = at(None, tries=tries, launch_failure=launch_failure)
        if tries == 1:
            expected = gate and gate[0] and (row.get("retry_of") or {}).get("item") == "FIX_ITEM"
        else:
            expected = gate and not gate[0] and gate[1][0] == "steward_spent" and launch_failure in gate[1][1]
        check("a-fix-run-that-landed-no-fix-is-run-again-not-looked-at: failed launch on try %d keeps the original "
              "fix key after an unrelated build change" % tries,
              row.get("aut") == "steward" and row.get("steward_key") == key
              and launch_failure in row.get("fix_unlanded", "") and expected, (row, gate))
    row, gate = at({"outcome": "done", "why": "landed"})
    check("a-fix-run-that-landed-no-fix-is-run-again-not-looked-at: a fix run that returned done on a changed build "
          "gets the look", row.get("aut") == "autowalklook", row)
    root2 = fixture("fix_nothing", stage="his_walk")
    record(root2, "NOT READY", lines=lines)
    commit(root2, "the look")
    row, gate = at({"outcome": "done", "why": "returned, committed nothing"}, same=root2)
    check("a-fix-run-that-landed-no-fix-is-run-again-not-looked-at: a fix run that returned with no commit that "
          "changes the mod since the look's build goes again; the same build gets no second look",
          row.get("aut") == "steward" and row.get("steward_key") == key and gate and gate[0]
          and (row.get("retry_of") or {}).get("item") == "FIX_ITEM", (row, gate))


def t_a_failed_look_is_tried_again_on_changed_pipeline_code():
    root = fixture("code_retry", stage="his_walk")
    bn = M.walk_look_build(root, MOD)[0]
    key = "%s|his_walk|autowalklook|%s" % (VER, bn)
    failed = ("the look reads COULD NOT LOOK; NOT READY Ignition on ArchBig: probe: no python.exe on PATH: the bridge "
              "is reachable only from Windows Python")
    st = {"mods": {MOD: {}}}
    row = {"mod": MOD, "stage": "his_walk", "aut": "autowalklook", "steward_key": key}
    A.walk_look_launch({"_code": "tree-old"}, st, [row], row, 100, {
        "pick_game": lambda *a, **k: ("b", []), "walk_look_unit": lambda mod, game, seat: (0, "STARTED u1", "u1")})
    check("a-failed-look-is-tried-again-on-changed-pipeline-code: the look's booking names the pipeline code it ran on",
          st["mods"][MOD]["steward"][key].get("code") == "tree-old", st)
    facts = {MOD: {"version": VER, "live_units": [], "ended_runs": []}}
    fx = {"designer_state": lambda m: None, "version_locked": lambda m: True, "version_evidence": lambda m: None,
          "open_items": lambda ids, **kw: [], "live_endings": lambda ids: {}, "version_bugs": lambda *a, **k: [],
          "adopt_walk": lambda *a, **k: None, "walk_owed": lambda r, m: {"owed": {}, "why": []}}
    for label, code, want_retry in (("the tick's code changed since", "tree-new", True),
                                    ("the same code", "tree-old", False)):
        st = {"mods": {MOD: {"steward": {key: {"item": None, "unit": "u1", "at": 90, "failed": failed,
                                               "landed": failed, "tries": 1, "code": "tree-old"}}}}}
        r = {"mod": MOD, "stage": "his_walk", "decision": "not_offline"}
        with patch.object(A, "_walk_prep", return_value=False), patch.object(A, "_cards_wait", return_value=False):
            rows_out, launches_out = A.resolve(root, {"_code": code}, st, facts, [r], [], 100, fx)
        ok = (MOD in launches_out and rows_out[0].get("decision") == "autowalklook") if want_retry else (
            MOD not in launches_out and rows_out[0].get("decision") == "launch_failed")
        check("a-failed-look-is-tried-again-on-changed-pipeline-code: %s -> look again=%s (no launch_failed, so no form "
              "repair run)" % (label, want_retry), ok, (rows_out[0], launches_out))


    start_failure = "COULD NOT LAUNCH: walk-look service could not start"
    for code, tries, want_retry in (("tree-old", 1, False), ("tree-new", 1, True), ("tree-new", 2, False)):
        st = {"mods": {MOD: {}}}
        launch = route(root, stage="his_walk")
        A.walk_look_launch({"_code": "tree-old"}, st, [launch], launch, 90, {
            "pick_game": lambda *a, **k: ("b", []),
            "walk_look_unit": lambda mod, game, seat: (1, start_failure, None)})
        booking = st["mods"][MOD].get("steward", {}).get(key, {})
        check("a-failed-look-is-tried-again-on-changed-pipeline-code: a failed start books its pipeline code",
              launch.get("decision") == "launch_failed" and booking.get("code") == "tree-old"
              and booking.get("failed") == start_failure, (launch, booking))
        booking["tries"] = tries
        row = {"mod": MOD, "stage": "his_walk", "decision": "not_offline"}
        with patch.object(A, "_walk_prep", return_value=False), patch.object(A, "_cards_wait", return_value=False), \
                patch.object(A.PC, "used", side_effect=lambda mod, resource, measured: measured), \
                patch.object(A.PC, "limit", side_effect=lambda mod, resource, default: default):
            rows_out, launches_out = A.resolve(root, {"_code": code, "launch_tries": 2}, st, facts, [row], [], 100, fx)
        check("a-failed-look-is-tried-again-on-changed-pipeline-code: failed start on tree-old, tick on %s, %d of 2 tries"
              % (code, tries),
              (MOD in launches_out) == want_retry
              and rows_out[0].get("decision") == ("autowalklook" if want_retry else "launch_failed"),
              (rows_out[0], launches_out))


def t_a_push_race_refusal_on_the_walk_look_retries():
    """RIMMANDRAKE_REPAIR_IGNITION_FORM_REFUSAL_AT_THE_RUN_TWELVE (2026-12-13 22:40 PST): land.sh lost 5 push races
    in 26 s landing Ignition's walk look on Steve2 and refused 'push rejected 5 times: origin keeps moving'. That
    transient push race retries under launch_tries instead of emitting launch_failed; a non-moving rejection still fails."""
    root = fixture("push_race_retry", stage="his_walk")
    bn = M.walk_look_build(root, MOD)[0]
    key = "%s|his_walk|autowalklook|%s" % (VER, bn)
    race_err = (
        "land.sh exit 2: land.sh: origin moved during the push; rebuilding on the new tip (try 2)\n"
        "To github-rimmandrake-write:Lmandrake/RimMandrake.git\n"
        " ! [remote rejected]       8d2f36c3bc35b1db51b01c2315d18398c400a51f -> main "
        "(cannot lock ref 'refs/heads/main': is at 1f43db72976478c6ba786ce4a97f729beba2d2c8 but expected "
        "f0924de2ca1189ecf680b8d64c7526de412b63f0)\n"
        "error: failed to push some refs to 'github-rimmandrake-write:Lmandrake/RimMandrake.git'\n"
        "REFUSED: push rejected 5 times: origin keeps moving"
    )
    unmoved_err = "land.sh exit 2: REFUSED: push rejected 5 times without origin moving"
    plain_err = "land.sh exit 2: REFUSED: push failed"
    check("a-push-race-refusal-on-the-walk-look-retries: origin-keeps-moving matches transient; non-moving refusals do not",
          A.transient(race_err) and not A.transient(unmoved_err) and not A.transient(plain_err),
          (A.transient(race_err), A.transient(unmoved_err), A.transient(plain_err)))
    facts = {MOD: {"version": VER, "live_units": [], "ended_runs": []}}
    fx = {"designer_state": lambda m: None, "version_locked": lambda m: True, "version_evidence": lambda m: None,
          "open_items": lambda ids, **kw: [], "live_endings": lambda ids: {}, "version_bugs": lambda *a, **k: [],
          "adopt_walk": lambda *a, **k: None, "walk_owed": lambda r, m: {"owed": {}, "why": []}}
    for label, err, tries, want_retry in (
        ("push race exhaustion", race_err, 1, True),
        ("push race at the launch limit", race_err, 2, False),
        ("unconfirmed non-moving rejection", unmoved_err, 1, False),
    ):
        st = {"mods": {MOD: {"steward": {key: {"item": None, "unit": "u-race", "at": 90, "failed": err,
                                               "landed": err, "tries": tries}}}}}
        r = {"mod": MOD, "stage": "his_walk", "decision": "not_offline"}
        with patch.object(A, "_walk_prep", return_value=False), patch.object(A, "_cards_wait", return_value=False), \
                patch.object(A.PC, "used", side_effect=lambda mod, resource, measured: measured), \
                patch.object(A.PC, "limit", side_effect=lambda mod, resource, default: default):
            rows_out, launches_out = A.resolve(root, {"launch_tries": 2}, st, facts, [r], [], 100, fx)
        ok = (MOD in launches_out and rows_out[0].get("decision") == "autowalklook") if want_retry else (
            MOD not in launches_out and rows_out[0].get("decision") == "launch_failed")
        check("a-push-race-refusal-on-the-walk-look-retries: %s -> retry=%s" % (label, want_retry),
              ok, (rows_out[0], launches_out))


def t_a_ready_look_completes_the_card():
    root = fixture("ready")
    record(root, "READY")
    row = route(root)
    check("a-ready-look-completes-the-card: a READY look on the build of now completes the Walk brief card into his_walk",
          row.get("aut") == "autocard" and row.get("card") == "pre_human" and row.get("card_to") == "his_walk", row)


def t_a_mod_at_his_walk_is_owed_the_look_first():
    root = fixture("hiswalk", stage="his_walk")
    row = route(root, stage="his_walk")
    check("a-mod-at-his-walk-is-owed-the-look-first: no look: the row is the look's act, not his walk; the stage stays",
          row.get("aut") == "autowalklook" and row.get("decision") != "owner" and "not offered" in row.get("why", "")
          and (M.load(root, MOD) or {}).get("stage") == "his_walk", row)
    record(root, "NOT READY", lines=["station 1: tile t: a fault"])
    row = route(root, stage="his_walk")
    check("a-mod-at-his-walk-is-owed-the-look-first: a NOT READY look: its fault steward, not his walk",
          row.get("steward_kind") == "walk_look_faults" and row.get("decision") != "owner", row)
    record(root, "READY")
    row = route(root, stage="his_walk")
    check("a-mod-at-his-walk-is-owed-the-look-first: a READY look: the row is his walk (owner) as before",
          row.get("decision") == "owner" and not row.get("aut"), row)


def t_the_unit_lands_what_it_saw():
    root = fixture("worker")
    head = git(root, "rev-parse", "HEAD")
    bn = M.walk_look_build(root, MOD)[0]
    cases = [("READY", 0, {"state": "READY", "lines": [], "model": "opus"}, "READY WalkGate on ArchSmall: ...", []),
             ("NOT READY", 1, {"state": "NOT READY", "lines": ["station 1: tile t1: a cut end"]},
              "NOT READY WalkGate on ArchSmall: look: 1 fault(s)", ["station 1: tile t1: a cut end"]),
             ("NOT READY", 1, None, "NOT READY WalkGate on ArchSmall: list: a needed mod is not installed: X",
              ["NOT READY WalkGate on ArchSmall: list: a needed mod is not installed: X"]),
             ("COULD NOT LOOK", 2, None, "NOT READY WalkGate on ArchSmall: look: COULD NOT LOOK: no judge", []),
             ("COULD NOT LOOK", 2, {"state": "READY", "lines": []},
              "NOT READY WalkGate on ArchSmall: look: COULD NOT LOOK: staging failed", []),
             ("COULD NOT LOOK", 0, {"state": "NOT READY", "lines": []}, "READY?", None),
             ("COULD NOT LOOK", 0, None, "READY WalkGate on ArchSmall: look READY", [])]
    for k, (want, rc, look, last, lines) in enumerate(cases):
        landed, staged = [], []

        def runner(argv, **kw):
            if argv[:1] == ["git"]:
                return subprocess.CompletedProcess(argv, 0, head + "\n", "")
            if any(str(a).endswith("walk_stage.py") for a in argv):
                staged.append(argv)
                out = argv[argv.index("--out") + 1]
                os.makedirs(out, exist_ok=True)
                if look is not None:
                    with open(os.path.join(out, "walk_look.json"), "w") as f:
                        json.dump(look, f)
                return subprocess.CompletedProcess(argv, rc, "step list ...\n%s\n" % last, "")
            landed.append((argv, kw.get("cwd")))
            return subprocess.CompletedProcess(argv, 0, "PUBLISHED 1234567\n", "")
        p = os.path.join(root, "design", "concepts", MOD, M.WALK_LOOK % 1)
        if os.path.exists(p):
            os.remove(p)
        res = MD.walk_look_worker(MOD, "b", "u-%d" % k, take=lambda item: (root, ""), runner=runner,
                                  showings=os.path.join(TMP, "showings"))
        rec = json.load(open(p)) if os.path.exists(p) else {}
        good = (res["state"] == "ok" and res["look"] == rec.get("state") and rec.get("build") == bn
                and rec.get("sha") == head and landed and landed[0][0][-1] == "design/concepts/%s/%s" % (MOD, M.WALK_LOOK % 1)
                and "--keep-guard" in staged[0] and staged[0][staged[0].index("--game") + 1] == MD._GN.show("b"))
        if want == "COULD NOT LOOK" and lines is None:     # exit 0 and a look that is not READY: never READY
            good = good and rec.get("state") == "COULD NOT LOOK"
        else:
            good = good and rec.get("state") == want and rec.get("lines") == lines
        check("the-unit-lands-what-it-saw: exit %d, look %s -> %s, landed" % (
            rc, (look or {}).get("state"), want), good, (res, rec))
    # a look of three passes: the record keeps its defects, passes and carry; the landing states the defects
    look3 = {"state": "NOT READY", "lines": ["DEFECT station 1 s1 [named by 2 of 3: pass 1,3] a stub (tile t, cells 1,2,4,3)"],
             "passes": 3, "pass_states": ["NOT READY", "READY", "NOT READY"], "named_by": {"2": 1},
             "defects": [{"station": "s1", "n": 1, "tile": "t", "cells": [1, 2, 4, 3], "thing": "stub", "kind": "art",
                          "what": "a stub", "words": [], "named_by": 2, "passes": [1, 3], "carried": True}],
             "carried": {"last_defects": 4, "still_named": 1, "not_named": 3}, "could_not_look": []}
    landed = []

    def runner3(argv, **kw):
        if argv[:1] == ["git"]:
            return subprocess.CompletedProcess(argv, 0, head + "\n", "")
        if any(str(a).endswith("walk_stage.py") for a in argv):
            out = argv[argv.index("--out") + 1]
            os.makedirs(out, exist_ok=True)
            with open(os.path.join(out, "walk_look.json"), "w") as f:
                json.dump(look3, f)
            return subprocess.CompletedProcess(argv, 1, "NOT READY WalkGate on ArchSmall: look: 1 defect(s)\n", "")
        landed.append(argv)
        return subprocess.CompletedProcess(argv, 0, "PUBLISHED 1234567\n", "")
    MD.walk_look_worker(MOD, "b", "u-3p", take=lambda item: (root, ""), runner=runner3,
                        showings=os.path.join(TMP, "showings"))
    p = os.path.join(root, "design", "concepts", MOD, M.WALK_LOOK % 1)
    rec = json.load(open(p)) if os.path.exists(p) else {}
    msg = landed[0][landed[0].index("-m") + 1] if landed else ""
    check("the-unit-lands-what-it-saw: a three-pass look keeps its defects, passes and carry; the subject states them",
          rec.get("defects") == look3["defects"] and rec.get("pass_states") == look3["pass_states"]
          and rec.get("carried") == look3["carried"] and "1 of the last look's 4 defect(s) still named" in msg
          and "named by 3 of 3: 0, 2 of 3: 1, 1 of 3: 0" in msg and "line(s)" not in msg, (msg, sorted(rec)))
    landed, p = [], os.path.join(root, "design", "concepts", MOD, M.WALK_LOOK % 1)
    os.remove(p)

    def held(argv, **kw):
        if argv[:1] == ["git"]:
            return subprocess.CompletedProcess(argv, 0, head + "\n", "")
        if any(str(a).endswith("walk_stage.py") for a in argv):
            return subprocess.CompletedProcess(argv, 75, "NOT READY WalkGate on ArchSmall: lock: the game is held\n", "")
        landed.append(argv)
        return subprocess.CompletedProcess(argv, 0, "PUBLISHED 1234567\n", "")
    res = MD.walk_look_worker(MOD, "b", "u-75", take=lambda item: (root, ""), runner=held,
                              showings=os.path.join(TMP, "showings"))
    check("the-unit-lands-what-it-saw: exit 75 lands nothing and reads wait",
          res["state"] == "wait" and not landed and not os.path.exists(p) and MD.walk_look_result(MOD)["unit"] == "u-75",
          res)


    def stage_then_advance(argv, **kw):
        if argv[:1] == ["git"]:
            return subprocess.run(argv, **kw)
        if any(str(a).endswith("walk_stage.py") for a in argv):
            out = argv[argv.index("--out") + 1]
            put(out, "walk_look.json", {"state": "READY", "lines": []})
            put(root, "src/RimMandrake/%s/Assemblies/WalkGate.dll" % MOD, "dll 2")
            commit(root, "a new DLL after staging the old build")
            return subprocess.CompletedProcess(argv, 0, "READY WalkGate on ArchSmall\n", "")
        return subprocess.CompletedProcess(argv, 0, "PUBLISHED 1234567\n", "")

    res = MD.walk_look_worker(MOD, "b", "u-head-advanced", take=lambda item: (root, ""), runner=stage_then_advance,
                              showings=os.path.join(TMP, "showings"))
    rec = json.load(open(p)) if os.path.exists(p) else {}
    current_build, _ = M.walk_look_build(root, MOD)
    ev = M.evaluate(root, MOD, "his_walk", by="CONDUCTOR", why="x")
    check("the-unit-lands-what-it-saw: a READY look keeps the staged build when HEAD advances",
          res.get("state") == "ok" and rec.get("state") == "READY" and rec.get("sha") == head
          and rec.get("build") == bn and current_build is not None and current_build != bn
          and "walk_look" in clauses(ev), (res, rec, current_build, clauses(ev)))


def t_a_multiline_staging_fault_still_lands_not_ready():
    # RIMMANDRAKE_REPAIR_PYRELANDS_FORM_REFUSAL_AT_THE_RUN_FIFTEEN (2026-12-13): walk_stage.py exited 1 after printing
    # a multi-line SaveableFromNode exception under NOT READY; walk_look_worker took only lines[-1] (the XML Subnode),
    # so walk_look_record wrote COULD NOT LOOK instead of NOT READY and paused Pyrelands as a form refusal.
    root = fixture("multiline_fault")
    head = git(root, "rev-parse", "HEAD")
    bn = M.walk_look_build(root, MOD)[0]
    p = os.path.join(root, "design", "concepts", MOD, M.WALK_LOOK % 1)

    final_verdict = (
        "NOT READY %s on ArchBig: exception: SaveableFromNode exception: System.ArgumentException: "
        "Can't load abstract class Verse.MapComponent\r\n"
        "[Ref 4AA1F715]\n"
        "   at Verse.ScribeExtractor.SaveableFromNode[T](XmlNode subNode, Object[] ctorArgs)\n"
        "Subnode:\n"
        "<li Class=\"RimMandrake.EnvironmentalHazards.RM_MapComponent_ThresholdSmokeColumn\" /> (tick 677500)\n" % MOD
    )

    multiline_stdout = (
        "step list 0.1s 20 mods\n"
        "NOT READY WalkGate on ArchBig: probe: earlier diagnostic\n"
        "first exception: SaveableFromNode exception: System.ArgumentException: Can't load abstract class Verse.MapComponent\n"
        + final_verdict
    )

    def run_worker(rc, stdout, stderr=""):
        if os.path.exists(p):
            os.remove(p)

        def runner(argv, **kw):
            if argv[:1] == ["git"]:
                return subprocess.CompletedProcess(argv, 0, head + "\n", "")
            if any(str(a).endswith("walk_stage.py") for a in argv):
                out = argv[argv.index("--out") + 1]
                os.makedirs(out, exist_ok=True)
                return subprocess.CompletedProcess(argv, rc, stdout, stderr)
            return subprocess.CompletedProcess(argv, 0, "PUBLISHED 1234567\n", "")

        res = MD.walk_look_worker(MOD, "a", "u-ml-%d" % rc, take=lambda item: (root, ""), runner=runner,
                                  showings=os.path.join(TMP, "showings"))
        rec = json.load(open(p, encoding="utf-8")) if os.path.exists(p) else {}
        return res, rec

    res, rec = run_worker(1, multiline_stdout)
    check("a-multiline-staging-fault-still-lands-not-ready: exit 1 lands the full final verdict only",
          res["state"] == "ok" and res["look"] == "NOT READY" and rec.get("state") == "NOT READY"
          and rec.get("build") == bn and rec.get("lines") == [" ".join(final_verdict.split())], (res, rec))
    row = route(root)
    check("a-multiline-staging-fault-still-lands-not-ready: the landed NOT READY routes to the builder fault steward",
          row.get("aut") == "steward" and row.get("steward_kind") == "walk_look_faults"
          and "RM_MapComponent_ThresholdSmokeColumn" in str(row.get("steward_need")), row)

    res_crash, rec_crash = run_worker(1, "step list ...\n", "Traceback (most recent call last):\nRuntimeError: boom\n")
    check("a-multiline-staging-fault-still-lands-not-ready: exit 1 traceback without NOT READY still lands COULD NOT LOOK",
          res_crash["state"] == "ok" and res_crash["look"] == "COULD NOT LOOK"
          and rec_crash.get("state") == "COULD NOT LOOK" and rec_crash.get("lines") == [], (res_crash, rec_crash))

    res_blind, rec_blind = run_worker(2, "NOT READY %s on ArchBig: look: COULD NOT LOOK: no judge\ndetail line 2\n" % MOD)
    check("a-multiline-staging-fault-still-lands-not-ready: exit 2 multi-line NOT READY stays COULD NOT LOOK with full why",
          res_blind["state"] == "ok" and res_blind["look"] == "COULD NOT LOOK"
          and rec_blind.get("state") == "COULD NOT LOOK" and rec_blind.get("lines") == []
          and "COULD NOT LOOK: no judge" in str(rec_blind.get("why"))
          and "detail line 2" in str(rec_blind.get("why")), (res_blind, rec_blind))

    direct = MD.walk_look_record(MOD, 1, 1, "NOT READY %s on ArchBig: exception: line1\nline2" % MOD, None, bn, None,
                                 head, "a", "/tmp/out", "u-direct", "now")
    check("a-multiline-staging-fault-still-lands-not-ready: walk_look_record collapses newlines in direct NOT READY input",
          direct.get("state") == "NOT READY" and direct.get("lines") == ["NOT READY %s on ArchBig: exception: line1 line2" % MOD],
          direct)


def t_walk_look_clone_cleans_its_side_effects():
    """RIMMANDRAKE_REPAIR_IGNITION_FORM_REFUSAL_AT_THE_RUN_THIRTEEN (2026-12-14): walk_stage.py rebuilds write
    design/concepts/<Mod>/version/scene_runs.jsonl (Ignition's scene.py accept) and design/concepts/<Mod>/look_cells/*
    (FlowWorks, ExplosiveKnockback, etc.) inside the reused RIMMANDRAKE_LOOK_AT_WALK_OF_<MOD>.det clone. Leaving them
    dirty wedged ./sync on the next walk look once upstream touched the same file. walk_look_worker cleans its rebuild
    side effects before land.sh and on exit, and heals a clone already stranded by dirty/untracked side effects while
    refusing to drop unrelated dirty files or unlanded local commits."""
    d = tempfile.mkdtemp(prefix="walk_look_side_effects_", dir=TMP)
    origin = os.path.join(d, "origin.git")
    repo = os.path.join(d, "RIMMANDRAKE_LOOK_AT_WALK_OF_%s.det" % MOD.upper())
    subprocess.run(["git", "init", "-q", "--bare", "-b", "main", origin], check=True, timeout=120)
    subprocess.run(["git", "clone", "-q", origin, repo], check=True, capture_output=True, timeout=120)
    git(repo, "config", "user.email", "selftest@example.invalid")
    git(repo, "config", "user.name", "selftest")
    src = "src/RimMandrake/%s/" % MOD
    put(repo, src + "About/About.xml", "<ModMetaData><name>WalkGate</name></ModMetaData>")
    put(repo, src + "Assemblies/WalkGate.dll", "dll 1")
    put(repo, src + "other.txt", "base\n")
    v = "design/concepts/%s/version/" % MOD
    put(repo, v + "walk_stage.json", CONFIG)
    put(repo, v + "small_list.json", {"tier": "small"})
    put(repo, v + "VERSION.json", {"version": VER})
    put(repo, v + "stage_record.json", {"mod": MOD, "version": VER, "stage": "his_walk", "pre_human_arrivals": 1,
                                        "moves": [], "cycles": {"visit": 0, "total": 0}})
    scene_rel = v + "scene_runs.jsonl"
    cells_rel = "design/concepts/%s/look_cells/WALK_STAGED.json" % MOD
    new_cells_rel = "design/concepts/%s/look_cells/WALK_NEW.json" % MOD
    other_mod_rel = "design/concepts/OtherMod/version/scene_runs.jsonl"
    rec_rel = "design/concepts/%s/%s" % (MOD, M.WALK_LOOK % 1)
    put(repo, scene_rel, '{"row": 1}\n')
    put(repo, cells_rel, '{"cells": 1}\n')
    put(repo, other_mod_rel, '{"other": 1}\n')
    base = commit(repo, "base")
    git(repo, "push", "-q", "origin", "HEAD:main")
    git(repo, "fetch", "-q", "origin", "main")

    def real_git_runner(land_rc=0, dirty_during_stage=False):
        seen_dirty_at_land = []

        def runner(argv, cwd=None, **kw):
            if argv[:1] == ["git"]:
                return subprocess.run(argv, cwd=cwd, capture_output=True, text=True, timeout=120)
            if any(str(a).endswith("walk_stage.py") for a in argv):
                out = argv[argv.index("--out") + 1]
                put(out, "walk_look.json", {"state": "READY", "lines": []})
                if dirty_during_stage:
                    put(repo, scene_rel, '{"row": 1}\n{"row": 2}\n')
                    put(repo, cells_rel, '{"cells": 2}\n')
                    put(repo, new_cells_rel, '{"cells": 3}\n')
                return subprocess.CompletedProcess(argv, 0, "READY %s on ArchSmall\n" % MOD, "")
            # land.sh stand-in: record whether rebuild side effects were already cleaned before land.sh
            st_before = git(repo, "status", "--porcelain", "-uall", "--", scene_rel,
                            "design/concepts/%s/look_cells" % MOD)
            seen_dirty_at_land.append(st_before)
            if land_rc == 0:
                return subprocess.CompletedProcess(argv, 0, "PUBLISHED 1234567\n", "")
            return subprocess.CompletedProcess(argv, land_rc, "", "REFUSED: push failed\n")
        return runner, seen_dirty_at_land

    # (a) Stranded dirty scene_runs.jsonl overlapping upstream: healed and taken again, succeeds
    put(repo, scene_rel, '{"row": 1}\n{"row": 99}\n')
    takes = []

    def take_overlap(item):
        takes.append(item)
        st_raw = subprocess.run(["git", "-C", repo, "status", "--porcelain", "-uall"], capture_output=True, text=True,
                                check=True, timeout=120).stdout
        st_lines = [ln.rstrip("\r\n") for ln in st_raw.splitlines() if ln.strip()]
        if st_lines:
            dirty_p = [ln[3:] for ln in st_lines if len(ln) > 3]
            if any(ln.startswith("?? ") for ln in st_lines):
                raise RuntimeError(
                    "reused %s but its ./sync failed (exit 1): REFUSED: %d untracked file(s) sit where upstream "
                    "adds a DIFFERENT file: %s. Move them aside yourself, then sync" % (
                        repo, len(dirty_p), ", ".join(dirty_p)))
            raise RuntimeError(
                "reused %s but its ./sync failed (exit 1): REFUSED: %d dirty file(s) really overlap upstream's "
                "change: %s. Publish or move aside YOUR edit to those paths, then sync" % (
                    repo, len(dirty_p), ", ".join(dirty_p)))
        return repo, "reused"

    runner_a, _ = real_git_runner()
    res_a = MD.walk_look_worker(MOD, "b", "u-heal-dirty", take=take_overlap, runner=runner_a,
                                showings=os.path.join(TMP, "showings"))
    check("walk-look-clone-cleans-its-side-effects: stranded dirty scene_runs.jsonl is restored and take_clone retries",
          len(takes) == 2 and res_a.get("state") == "ok" and res_a.get("healed")
          and open(os.path.join(repo, scene_rel)).read() == '{"row": 1}\n', (takes, res_a))

    # (b) Stranded untracked unlanded look record: removed and take_clone retries
    takes.clear()
    put(repo, rec_rel, '{"state": "OLD"}\n')
    res_b = MD.walk_look_worker(MOD, "b", "u-heal-untracked", take=take_overlap, runner=runner_a,
                                showings=os.path.join(TMP, "showings"))
    check("walk-look-clone-cleans-its-side-effects: stranded untracked walk_look_arrival record is removed and retries",
          len(takes) == 2 and res_b.get("state") == "ok" and res_b.get("healed"), (takes, res_b))
    if os.path.exists(os.path.join(repo, rec_rel)):
        os.remove(os.path.join(repo, rec_rel))

    # (c) Dirty non-side-effect file (or another mod's scene_runs.jsonl) is NEVER dropped: refusal stands
    for label, dirty_rel in (("mod source file", src + "other.txt"), ("another mod's scene_runs.jsonl", other_mod_rel)):
        git(repo, "reset", "-q", "--hard", base)
        put(repo, scene_rel, '{"row": 1}\n{"row": 99}\n')
        put(repo, dirty_rel, "keep-me\n")
        takes.clear()
        res_keep = MD.walk_look_worker(MOD, "b", "u-keep", take=take_overlap, runner=runner_a,
                                       showings=os.path.join(TMP, "showings"))
        check("walk-look-clone-cleans-its-side-effects: %s is kept and refusal stands" % label,
              len(takes) == 1 and res_keep.get("state") == "fail" and not res_keep.get("healed")
              and "really overlap upstream's change" in str(res_keep.get("text"))
              and open(os.path.join(repo, dirty_rel)).read() == "keep-me\n", (takes, res_keep))

    # (d) Unlanded local commit ahead of origin/main is NEVER dropped even if only touching scene_runs.jsonl
    git(repo, "reset", "-q", "--hard", base)
    put(repo, scene_rel, '{"row": 1}\n{"row": 2}\n')
    local_sha = commit(repo, "unlanded local commit")
    put(repo, scene_rel, '{"row": 1}\n{"row": 2}\n{"row": 3}\n')
    takes.clear()
    res_ahead = MD.walk_look_worker(MOD, "b", "u-ahead", take=take_overlap, runner=runner_a,
                                    showings=os.path.join(TMP, "showings"))
    check("walk-look-clone-cleans-its-side-effects: unlanded local commit is kept and refusal stands",
          len(takes) == 1 and res_ahead.get("state") == "fail" and not res_ahead.get("healed")
          and git(repo, "rev-parse", "HEAD") == local_sha, (takes, res_ahead))

    # (e) Prevention: rebuild side effects written during walk_stage.py are cleaned before land.sh and on exit
    git(repo, "reset", "-q", "--hard", base)
    runner_e, dirty_at_land = real_git_runner(land_rc=0, dirty_during_stage=True)
    res_e = MD.walk_look_worker(MOD, "b", "u-clean-ok", take=lambda item: (repo, "reused"), runner=runner_e,
                                showings=os.path.join(TMP, "showings"))
    check("walk-look-clone-cleans-its-side-effects: rebuild side effects are cleaned before land.sh and stay clean",
          res_e.get("state") == "ok" and dirty_at_land == [""]
          and open(os.path.join(repo, scene_rel)).read() == '{"row": 1}\n'
          and open(os.path.join(repo, cells_rel)).read() == '{"cells": 1}\n'
          and not os.path.exists(os.path.join(repo, new_cells_rel))
          and os.path.exists(os.path.join(repo, rec_rel)), (res_e, dirty_at_land))

    # (f) Failed landing also cleans the unlanded look record while leaving unrelated edits untouched
    git(repo, "reset", "-q", "--hard", base)
    if os.path.exists(os.path.join(repo, rec_rel)):
        os.remove(os.path.join(repo, rec_rel))
    put(repo, src + "other.txt", "unrelated\n")
    runner_f, _ = real_git_runner(land_rc=2, dirty_during_stage=True)
    res_f = MD.walk_look_worker(MOD, "b", "u-clean-fail", take=lambda item: (repo, "reused"), runner=runner_f,
                                showings=os.path.join(TMP, "showings"))
    check("walk-look-clone-cleans-its-side-effects: failed landing cleans side effects and unlanded look record, "
          "leaving unrelated edits intact",
          res_f.get("state") == "fail"
          and open(os.path.join(repo, scene_rel)).read() == '{"row": 1}\n'
          and not os.path.exists(os.path.join(repo, new_cells_rel))
          and not os.path.exists(os.path.join(repo, rec_rel))
          and open(os.path.join(repo, src + "other.txt")).read() == "unrelated\n", res_f)


def t_a_changed_rebuild_script_is_a_new_build():
    root = fixture("rebuild_script_build")
    v = "design/concepts/%s/version/" % MOD
    src = "src/RimMandrake/%s/" % MOD
    save_rel = src + "review/walk_save.py"
    other_rel = src + "review/unrelated.py"
    scene_arg_rel = src + "northstar/walk_scene.py"
    shared_rel = "src/RimMandrake/Utils/scene.py"
    concept_rel = "design/concepts/%s/version/in_game/visit_1/walk_save.py" % MOD

    put(root, save_rel, "STRIP = 250\n")
    put(root, other_rel, "note 1\n")
    put(root, scene_arg_rel, "SCENE = 1\n")
    put(root, shared_rel, "RUNNER = 1\n")
    put(root, concept_rel, "CONCEPT = 1\n")
    cfg = dict(CONFIG, rebuild={"save_as": "WALK", "steps": [
        {"run": save_rel, "args": ["{out}", "--fresh-map"]},
        {"run": shared_rel, "args": ["accept", scene_arg_rel, "--game", "ArchSmall"]},
        {"run": concept_rel, "args": []},
    ]})
    put(root, v + "walk_stage.json", cfg)
    sha0 = commit(root, "add rebuild scripts")
    b0, err0 = M.walk_look_build(root, MOD)
    check("a-changed-rebuild-script-is-a-new-build: initial build readable", b0 is not None and err0 is None, (b0, err0))

    # Changing the mod-local rebuild step `run` script produces a new build hash; older rev stays at b0.
    record(root, "NOT READY", build=b0, lines=["NOT READY WalkGate: rebuild timed out"])
    put(root, save_rel, "STRIP = 25\n")
    commit(root, "fix walk_save strip size")
    b1, _ = M.walk_look_build(root, MOD)
    b0_old, _ = M.walk_look_build(root, MOD, rev=sha0)
    check("a-changed-rebuild-script-is-a-new-build: editing rebuild.steps[].run changes walk_look_build",
          b1 is not None and b1 != b0 and b0_old == b0, (b0, b1, b0_old))

    # A finished fix run on b0 now routes to autowalklook on b1 (never loops as fix_unlanded).
    key_b0 = "%s|his_walk|walk_look_faults|%s" % (VER, A._h([b0, "NOT READY WalkGate: rebuild timed out"]))
    st = {"steward": {key_b0: {"unit": "rm-fix-1", "item": "FIX_1", "tries": 1}}}
    row = route(root, stage="his_walk", s=st)
    check("a-changed-rebuild-script-is-a-new-build: staging-only fix advances route to autowalklook",
          row.get("aut") == "autowalklook" and not row.get("fix_unlanded"), row)

    # Editing a mod-local script named in rebuild.steps[].args changes walk_look_build.
    put(root, scene_arg_rel, "SCENE = 2\n")
    commit(root, "edit scene arg script")
    b2, _ = M.walk_look_build(root, MOD)
    check("a-changed-rebuild-script-is-a-new-build: editing mod-local rebuild.steps[].args script changes build",
          b2 is not None and b2 != b1, (b1, b2))

    # Editing a concept-dir rebuild script changes walk_look_build.
    put(root, concept_rel, "CONCEPT = 2\n")
    commit(root, "edit concept rebuild script")
    b3, _ = M.walk_look_build(root, MOD)
    check("a-changed-rebuild-script-is-a-new-build: editing concept-dir rebuild script changes build",
          b3 is not None and b3 != b2, (b2, b3))

    # Stays green: editing a shared runner outside the mod or an unrelated non-shippable file keeps the same build.
    put(root, shared_rel, "RUNNER = 2\n")
    put(root, other_rel, "note 2\n")
    commit(root, "edit shared runner and unrelated note")
    b4, _ = M.walk_look_build(root, MOD)
    check("a-changed-rebuild-script-is-a-new-build: editing shared runner or unrelated file does not change build",
          b4 == b3, (b3, b4))


def t_the_pipeline_staging_keeps_the_guard():
    import game_lock
    import walk_stage as WS
    for keep in (True, False):
        with tempfile.TemporaryDirectory(prefix="st_keep_guard_") as d:
            env = {WS.AIMED_ENV: "a", WS.HELD_ENV: "1",
                   WS.LIST_ENV: json.dumps({"want": [], "spec": {"tier": "t"}, "rows": []})}
            out = io.StringIO()
            with (
                patch.dict(os.environ, env),
                patch.object(game_lock, "check_game", return_value="a"),
                patch.object(game_lock, "run", side_effect=AssertionError("offline test must not take the game lock")),
                patch.object(WS, "load_config", return_value={"save": "S", "stations": [{"name": "s", "rect": [1, 2, 3, 4]}]}),
                patch.object(WS, "walk_labels", return_value=([], [])),
                patch.object(WS, "test_now_stale", return_value=None),
                patch.object(WS, "_win", side_effect=str),
                patch.object(WS, "guard_off", return_value="guard OFF for his look") as off,
                patch.object(WS.Run, "deploy"),
                patch.object(WS.Run, "game_up"),
                patch.object(WS.Run, "stage", return_value={"save": "S"}),
                patch.object(WS.Run, "look", return_value="look READY"),
                contextlib.redirect_stdout(out),
            ):
                rc = WS.main(["M", "--game", "ArchBig", "--out", d] + (["--keep-guard"] if keep else []))
            ready = [ln for ln in out.getvalue().splitlines() if ln.startswith("READY ")]
            if keep:
                good = rc == 0 and off.call_count == 0 and ready and "guard kept on" in ready[0]
            else:
                good = rc == 0 and off.call_count == 1 and ready and "guard OFF" in ready[0]
            check("the-pipeline-staging-keeps-the-guard: %s" % (
                "--keep-guard prints READY with guard kept on and leaves the guard on" if keep else
                "without it the guard goes off for his look, as before"), good, out.getvalue())


def t_a_dead_walk_look_units_dirty_clone_is_swept():
    """RIMMANDRAKE_LAND_SCENE_RUN_ROW_AT_WALK_LOOK_END (2026-12-17): a walk-look unit that died before its `finally` left
    RIMMANDRAKE_LOOK_AT_WALK_OF_Ignition.det dirty with one scene_runs.jsonl row and no detached record; the pool read it as
    stranded and rang CLONE_POOL_BREACH. The sweep of `return --all` restores it once the dirt is an hour old, and leaves a
    fresh one, a clone with other dirt, and a clone with an unlanded commit alone."""
    d = tempfile.mkdtemp(prefix="walk_look_sweep_", dir=TMP)
    clones = os.path.join(d, "clones")
    rel = "design/concepts/%s/version/scene_runs.jsonl" % MOD

    def make(name, extra_dirt=None, unlanded=False):
        origin = os.path.join(d, name + ".origin.git")
        repo = os.path.join(clones, name)
        subprocess.run(["git", "init", "-q", "--bare", "-b", "main", origin], check=True, timeout=120)
        subprocess.run(["git", "clone", "-q", origin, repo], check=True, capture_output=True, timeout=120)
        git(repo, "config", "user.email", "selftest@example.invalid")
        git(repo, "config", "user.name", "selftest")
        put(repo, rel, '{"row": 1}\n')
        put(repo, "other.txt", "base\n")
        commit(repo, "base")
        git(repo, "push", "-q", "origin", "HEAD:main")
        git(repo, "fetch", "-q", "origin", "main")
        if unlanded:
            put(repo, "other.txt", "unlanded\n")
            commit(repo, "unlanded")
        put(repo, rel, '{"row": 1}\n{"row": 2}\n')
        if extra_dirt:
            put(repo, extra_dirt, "mine\n")
        return repo

    stale = make("RIMMANDRAKE_LOOK_AT_WALK_OF_%s.det" % MOD.upper())
    other = make("RIMMANDRAKE_LOOK_AT_WALK_OF_OTHER.det", extra_dirt="other.txt")
    ahead = make("RIMMANDRAKE_LOOK_AT_WALK_OF_AHEAD.det", unlanded=True)
    young_name = "RIMMANDRAKE_LOOK_AT_WALK_OF_YOUNG.det"
    young = make(young_name)
    now = time.time() + 7200
    real = lambda argv, cwd=None, **kw: subprocess.run(argv, cwd=cwd, capture_output=True, text=True, timeout=120)  # noqa: E731
    # the young clone's dirt is two hours old only under `now`; give it dirt from "now" by moving the clock back for it
    young_t = time.time()
    os.utime(os.path.join(young, rel), (young_t + 7000, young_t + 7000))
    said = MD.sweep_stranded_walk_look_clones([clones], 3600, runner=real, now=lambda: now)
    check("the dead unit's stale clone is cleaned", git(stale, "status", "--porcelain", "-uall").strip() == "" and len(said) == 1,
          "status %r said %r" % (git(stale, "status", "--porcelain", "-uall"), said))
    check("a clone with other dirt is left", "M other.txt" in git(other, "status", "--porcelain", "-uall"))
    check("a clone with an unlanded commit is left", "scene_runs" in git(ahead, "status", "--porcelain", "-uall"))
    check("a clone touched inside the grace is left", "scene_runs" in git(young, "status", "--porcelain", "-uall"))


def main():
    tests = (t_the_walk_needs_a_ready_look_on_the_build_of_now, t_a_changed_rebuild_script_is_a_new_build,
             t_open_lines_refuse_nothing,
             t_no_walk_config_starts_its_build, t_the_tick_stages_and_looks_on_a_free_game, t_no_free_game_is_a_wait,
             t_a_walk_look_may_take_a_stevedesktop_game, t_the_unit_reaches_windows,
             t_the_unit_carries_the_machine_settings, t_a_wait_refusal_on_the_walk_look_retries,
             t_a_walk_look_takes_a_freed_game_first,
             t_an_ended_look_of_another_mod_holds_no_game,
             t_a_walk_look_never_takes_the_game_of_a_live_driver,
             t_a_visit_never_takes_the_game_of_a_starting_walk_look,
             t_a_not_ready_look_sends_its_faults_to_the_builder,
             t_no_second_look_while_the_fix_run_of_the_look_is_live, t_an_unfixed_look_gets_its_fix_run_before_a_new_look,
             t_a_fix_run_that_landed_no_fix_is_run_again_not_looked_at,
             t_a_failed_look_is_tried_again_on_changed_pipeline_code,
             t_a_push_race_refusal_on_the_walk_look_retries, t_a_ready_look_completes_the_card,
             t_a_mod_at_his_walk_is_owed_the_look_first, t_the_unit_lands_what_it_saw,
             t_a_multiline_staging_fault_still_lands_not_ready,
             t_walk_look_clone_cleans_its_side_effects, t_a_dead_walk_look_units_dirty_clone_is_swept,
             t_the_pipeline_staging_keeps_the_guard)
    try:
        for t in tests:
            try:
                t()
            except Exception as e:  # noqa: BLE001 - a case that raises is a red case, and the others still run
                import traceback
                traceback.print_exc()
                check(t.__name__[2:].replace("_", "-"), False, "raised %s: %s" % (type(e).__name__, e))
    finally:
        shutil.rmtree(TMP, ignore_errors=True)
    print("selftest_walk_look_gate: %s (%d fail)" % ("FAIL" if FAILS else "PASS", len(FAILS)))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
