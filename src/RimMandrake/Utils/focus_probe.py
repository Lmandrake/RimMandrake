#!/usr/bin/env python3
r"""focus_probe.py - does a game that we launch take the foreground, or sit above his windows? The probe is the test.

RIMMANDRAKE_LAUNCH_GAME_BEHIND_HIS_WINDOWS_IT_STEALS_FOCUS. A hidden Windows process (launch_behind.CS, RmWin.Probe)
samples ten times a second, and also logs each foreground event (SetWinEventHook), from before the launch command to
after one map load:
  - the foreground window (handle, process, title);
  - each window of a watched process (RimWorldWin64, steam, steamwebhelper): its z position, whether it is new (it did
    not exist at the probe's start), and how many windows that were on screen at the start sit below it.

    python3 src/RimMandrake/Utils/focus_probe.py run --game ArchSmall [--no-map] [--out DIR]
        stop the game if it runs, start the probe, game_instance.launch(wait), wait for the main menu, load a quicktest
        map, take one screenshot through the bridge, stop the probe, judge.
    python3 src/RimMandrake/Utils/focus_probe.py judge <probe.jsonl> [--marks marks.json]   judge a record again

    python3 src/RimMandrake/Utils/focus_probe.py windows [--idle-s 60] [--wait-s 1800]
        no game: the guard's hold, tried on small test windows that push themselves forward (WINDOW_CASES says what each
        case must read). It waits until he has given no input for --idle-s, because a case takes the foreground for a
        moment; about 40 s in all. For a day when every game is held.

    python3 src/RimMandrake/Utils/focus_probe.py guards
        no game: two guards, each for a stand-in game of its own, must each end with that game and cost less than
        GUARD_CORE of a processor core; about 40 s, and nothing takes the foreground.

Take the game first: game_lock.py run <game> --for "<what>" -- python3 .../focus_probe.py run --game <game>

The verdict, the last line:
  PROBE GREEN   no sample had a new watched window in the foreground, and no foreground event of one lasted over
                FLICKER_MS (a shorter one is counted beside the verdict); no sample had a new watched window above a
                window that was on screen at the start; the screenshot after the map load has content.
  PROBE RED     a steal or a window above his windows, with the phase of the launch at which it came (fired, process
                seen, bridge up, main menu, map load, after the map); or a blank or missing screenshot.
  COULD NOT LOOK  the probe wrote no samples, or the launch failed: no verdict about the game.
Exit 0 GREEN, 1 RED, 2 COULD NOT LOOK.

A foreground change to a window that is not a new watched window (his own click) is counted as `other`, never as a steal,
except a game or Steam window that was open before the launch, in front when the sample at the change reads no input
of his for over NO_INPUT_MS + PERIOD_MS (the guard's own rule): that is a steal (a record with no `idle` reads `other`).
"""
import argparse
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import launch_behind  # noqa: E402

PERIOD_MS = 100
# A foreground event of the game that the next row (event or sample) shows already undone within this time is a
# flicker, reported beside the verdict, not a steal. 50 ms is three frames of a 60 Hz screen: a window that comes and
# goes in that time is not seen to come to the front. Danger of a larger value: a steal that he sees, read as a flicker.
# A keystroke that lands in those milliseconds still reaches the game; the verdict line counts the flickers.
FLICKER_MS = 50
# A game or Steam window that was open before the launch, in front with no input of his for this long when the
# foreground came to it, is the launch's doing (MEASURED 2026-11-27: Steam's "Launching..." closed and Windows handed
# the foreground to the other game). The guard's own bound (launch_behind.CS OnFg, `SinceInput() > 1000`); the
# selftest holds the two equal. The first sample of the change reads up to PERIOD_MS after the change itself.
NO_INPUT_MS = 1000
# The probe's own life bound. Danger: a probe left sampling forever if this script dies before its stop file. The
# longest record is one launch and one map load: ArchSmall's small list measured about 90 s to the menu plus about 90 s
# for a quicktest map (CLAUDE.md, Facts you cannot guess); the full list's cold load about 25 min. 3 h is past 10 x the
# small run and covers the full list.
PROBE_S = 10800


def _read(path):
    rows = []
    try:
        with open(path, encoding="utf-8-sig", errors="replace") as f:
            for ln in f:
                ln = ln.strip()
                if ln:
                    try:
                        rows.append(json.loads(ln))
                    except ValueError:
                        pass
    except OSError:
        pass
    return rows


def _phase(t, marks):
    ph = "before the launch"
    for name, at in sorted(((k, v) for k, v in marks.items() if v), key=lambda kv: kv[1]):
        if t >= at:
            ph = name
    return ph


def _timeline(rows, most=40):
    """Each change of the foreground, as 'seconds after the probe started: process pid title' (the first `most`)."""
    t0, last, out = rows[0]["t"], None, []
    for r in rows:
        if r.get("k") in ("s", "event"):
            fg = r.get("fg") or {}
            key = (fg.get("h"), fg.get("title"))
            if key != last:
                out.append("%.1f %s %s %s %s" % ((r["t"] - t0) / 1000.0, r["k"], fg.get("name"), fg.get("pid"),
                                                 fg.get("title")))
                last = key
    return out[:most]


def judge(rows, marks=None, shot=None):
    """rows of a probe record -> dict with verdict GREEN / RED / COULD NOT LOOK and each fault."""
    marks = marks or {}
    start = [r for r in rows if r.get("k") == "start"]
    samples = [r for r in rows if r.get("k") == "s"]
    if not start or not samples:
        return {"verdict": "COULD NOT LOOK", "why": "the probe record has %s start line and %d samples" % (
            "a" if start else "no", len(samples))}
    on0 = set(start[0].get("existed") or [w["h"] for w in start[0].get("onscreen", [])])    # every window at the start
    watch = {n.lower() for n in launch_behind.WATCH}

    def thief(fg):          # a new window of a watched process, or the game's "Not Responding" ghost (a dwm window)
        if not fg or fg.get("h") in on0 or not fg.get("h"):
            return False
        return (fg.get("name") or "").lower() in watch or (fg.get("title") or "").lower().startswith("rimworld by ludeon")

    start_h = (start[0].get("fg") or {}).get("h")

    def handed(fg, idle):   # a game or Steam window open before the launch, brought forward with no input of his
        return (fg.get("h") in on0 and fg.get("h") != start_h and isinstance(idle, (int, float))
                and idle > NO_INPUT_MS + PERIOD_MS and ((fg.get("name") or "").lower() in watch
                                                         or (fg.get("title") or "").lower().startswith("rimworld by ludeon")))

    steals, above, others, run_h, run_idle = [], [], 0, None, None
    for r in samples:
        fg = r.get("fg") or {}
        if fg.get("h") != run_h:        # the foreground changed: his input is judged at the change, not after it
            run_h, run_idle = fg.get("h"), r.get("idle")
        if thief(fg) or handed(fg, run_idle):
            steals.append({"t": r["t"], "how": "sample", "phase": _phase(r["t"], marks), "fg": fg})
        elif fg.get("h") != start_h:
            others += 1
        for w in r.get("watched", []):
            if w.get("new") and w.get("start_below", 0) > 0 and not w.get("iconic"):
                above.append({"t": r["t"], "phase": _phase(r["t"], marks), "win": w})
    zseq = [r for r in rows if r.get("k") in ("s", "b", "show")]

    def z_flicker(t):
        """A sample above his windows inside a short z flash: a "show" of a new watched window at or before t, and a
        row (sample or burst) with nothing above his windows within FLICKER_MS of that show -> its length, else None."""
        shows = [r["t"] for r in zseq if r.get("k") == "show" and r["t"] <= t]
        if not shows:
            return None
        t0 = shows[-1]
        for r in zseq:
            if r["t"] <= t or r.get("k") == "show":
                continue
            clear = r.get("above") == 0 if r.get("k") == "b" else not any(
                w.get("new") and w.get("start_below", 0) > 0 and not w.get("iconic") for w in r.get("watched", []))
            if clear:
                return (r["t"] - t0) if r["t"] - t0 <= FLICKER_MS else None
        return None
    seq = [r for r in rows if r.get("k") in ("s", "event", "b")]     # b: the 5 ms burst after each event
    flickers = []
    for i, r in enumerate(seq):
        if r.get("k") == "event" and thief(r.get("fg")):
            if "now" in r and not thief(r["now"]):
                ms = 0          # the event came, and the foreground was already not the game when it was read
            else:
                back = next((x["t"] for x in seq[i + 1:] if not thief(x.get("now") or x.get("fg"))), None)
                ms = (back - r["t"]) if back is not None else None
            item = {"t": r["t"], "how": "event", "phase": _phase(r["t"], marks), "fg": r["fg"], "ms": ms}
            if ms is not None and ms <= FLICKER_MS:
                flickers.append(item)
            else:
                steals.append(item)
    # A sample inside a flicker that the event hook and its burst measured is that flicker, not a steal of its own:
    # whether a 10 Hz sample lands inside a 30 ms flicker is chance, and the verdict is not.
    spans = [(f["t"], f["t"] + f["ms"]) for f in flickers]
    kept = [x for x in steals if x["how"] != "sample" or not any(a <= x["t"] <= b for a, b in spans)]
    in_flicker = len(steals) - len(kept)
    steals = kept
    zf = [z_flicker(a["t"]) for a in above]
    for a, ms in zip(above, zf):
        if ms is not None:
            flickers.append({"t": a["t"], "how": "z", "phase": a["phase"], "ms": ms})
    above = [a for a, ms in zip(above, zf) if ms is None]
    in_flicker += sum(1 for ms in zf if ms is not None)
    seen_new = any(w.get("new") for r in samples for w in r.get("watched", []))
    out = {"samples": len(samples), "span_s": round((samples[-1]["t"] - samples[0]["t"]) / 1000.0, 1),
           "steal_samples": sum(1 for s in steals if s["how"] == "sample"),
           "steal_events": sum(1 for s in steals if s["how"] == "event"),
           "above_samples": len(above), "other_fg_samples": others, "game_window_seen": seen_new,
           "flickers": len(flickers), "flicker_ms_max": max([f["ms"] for f in flickers] or [0]),
           "first_steals": sorted(steals, key=lambda s: s["t"])[:4], "first_above": above[:2],
           "timeline": _timeline(rows),
           "steal_phases": sorted({s["phase"] for s in steals}), "above_phases": sorted({a["phase"] for a in above}),
           "marks": marks, "shot": shot}
    faults = []
    if steals:
        faults.append("the game took the foreground (%d samples, %d events; phases %s)" % (
            out["steal_samples"], out["steal_events"], ", ".join(out["steal_phases"])))
    if above:
        faults.append("a new game window sat above a window of his (%d samples; phases %s)" % (
            len(above), ", ".join(out["above_phases"])))
    if not seen_new:
        out.update(verdict="COULD NOT LOOK", why="the probe never saw a new game window")
        return out
    if shot is not None and not shot.get("ok"):
        faults.append("the screenshot behind his windows has no content: %s" % shot.get("why"))
    out["verdict"] = "RED" if faults else "GREEN"
    out["why"] = "; ".join(faults) or "the game stayed behind and took no focus"
    if flickers:
        out["why"] += "; %d flicker(s) (in front or above his windows) put back within %d ms, %d sample(s) inside them" % (
            len(flickers), out["flicker_ms_max"], in_flicker)
    return out


def _shot(B):
    """One bridge screenshot -> {ok, path, bytes, why}. Content: a PNG over 50 kB (a black 1280x720 PNG is about 4 kB)."""
    try:
        r = B.call("rimworld/take_screenshot", fileName="focus_probe", suppressMessage=True) or {}
    except Exception as e:      # noqa: BLE001
        return {"ok": False, "why": "take_screenshot: %s" % e}
    p = r.get("path") or ""
    lp = p
    if os.name != "nt" and len(p) > 2 and p[1] == ":":      # under Windows Python the path is already native
        lp = "/mnt/%s/%s" % (p[0].lower(), p[3:].replace("\\", "/"))
    for _ in range(20):
        if os.path.exists(lp):
            break
        time.sleep(0.5)
    try:
        n = os.path.getsize(lp)
    except OSError:
        return {"ok": False, "path": p, "why": "no file at %s" % lp}
    return {"ok": n > 50000, "path": p, "bytes": n, "why": "%d bytes" % n}


def bridge_steps(do_map=True):
    """Under Windows Python (the bridge binds Windows loopback): wait for the main menu, load one quicktest map, take
    one screenshot -> {marks, shot}. Times are epoch ms."""
    import validation_core as vc
    from await_lifecycle import await_lifecycle

    marks = {}
    B = vc.Bridge()
    ready = await_lifecycle(B.call, "menu", deadline_s=900)
    if not ready.ok:
        raise RuntimeError("main menu was not observed: %s" % ready.reason)
    marks["main menu"] = int(time.time() * 1000)
    time.sleep(15)          # dialogs at the menu
    shot = None
    if do_map:
        marks["map load"] = int(time.time() * 1000)
        B.call("rimworld/start_debug_game_ready", timeoutMs=900000, readiness="mapData", pauseIfNeeded=True)
        marks["after the map"] = int(time.time() * 1000)
        time.sleep(10)
        shot = _shot(B)
        time.sleep(5)
    return {"marks": marks, "shot": shot}


def _bridge_steps_windows(letter, do_map):
    import subprocess
    import game_instance as gi
    env = dict(os.environ)
    out = subprocess.run([sys.executable, os.path.join(HERE, "game_instance.py"), "env", letter], capture_output=True,
                         text=True, timeout=60)
    for ln in out.stdout.splitlines():
        if ln.startswith("export ") and "=" in ln:
            k, v = ln[7:].split("=", 1)
            env[k] = v.strip("'\"")
    env["PYTHONIOENCODING"] = "utf-8"
    env["WSLENV"] = env.get("WSLENV", "") + ":PYTHONIOENCODING"
    me = subprocess.run(["wslpath", "-w", os.path.abspath(__file__)], capture_output=True, text=True,
                        timeout=60).stdout.strip()
    # Danger: a game that never answers holds the run; the steps' own waits end at 900 s each (menu, map), so 3600 s.
    r = subprocess.run(["python.exe", me, "bridge-steps"] + ([] if do_map else ["--no-map"]), env=env,
                       capture_output=True, text=True, timeout=3600, stdin=subprocess.DEVNULL)
    for ln in reversed((r.stdout or "").splitlines()):
        if ln.startswith("STEPS "):
            return json.loads(ln[6:])
    raise RuntimeError("bridge steps exit %d: %s" % (r.returncode, (r.stderr or r.stdout)[-2000:]))  # cut-ok: the tail of a failed run's own output


def run(game, out_dir, do_map=True):
    import game_instance as gi
    letter = gi.check_name(game)
    os.environ[gi.INSTANCE_ENV] = letter
    os.makedirs(out_dir, exist_ok=True)
    stamp = time.strftime("%Y%m%dT%H%M%S")
    rec = os.path.join(out_dir, "probe_%s_%s.jsonl" % (gi._n(letter), stamp))
    stop = rec + ".stop"
    marks = {}
    log = lambda m: print("focus_probe: %s" % m, flush=True)   # noqa: E731
    if gi.pid(letter):
        rc, text = gi.stop(name=letter, purpose="focus_probe: a cold launch to measure", wait_s=120)
        log("stop: %s" % text)
        if gi.pid(letter):
            return {"verdict": "COULD NOT LOOK", "why": "the game would not stop: %s" % text}
    pid = launch_behind._spawn_hidden(launch_behind.ps_argv("probe", launch_behind.win_path(rec), PROBE_S, PERIOD_MS,
                                                            launch_behind.win_path(stop), ",".join(launch_behind.WATCH)))
    for _ in range(300):
        if _read(rec):
            break
        time.sleep(0.2)
    if not _read(rec):
        return {"verdict": "COULD NOT LOOK", "why": "the probe (pid %s) wrote nothing to %s" % (pid, rec)}
    log("probe pid %s -> %s" % (pid, rec))
    shot, steps_error = None, None
    try:
        marks["launch fired"] = int(time.time() * 1000)
        rc, text = gi.launch(letter, wait=True)
        log("launch rc %d: %s" % (rc, text))
        marks["bridge up"] = int(time.time() * 1000)
        if rc != 0:
            return {"verdict": "COULD NOT LOOK", "why": "launch failed: %s" % text, "record": rec}
        try:
            steps = _bridge_steps_windows(letter, do_map)
        except (RuntimeError, OSError, ValueError) as e:     # the record so far still judges; the map part is unseen
            steps_error = str(e)
            log("bridge steps: %s" % e)
        else:
            marks.update(steps.get("marks") or {})
            shot = steps.get("shot")
            log("screenshot: %s" % shot)
    finally:
        with open(stop, "w") as f:
            f.write("stop")
        for _ in range(100):
            if any(r.get("k") == "end" for r in _read(rec)):
                break
            time.sleep(0.2)
    res = judge(_read(rec), marks, shot)
    res["record"] = rec
    if steps_error:
        res["steps_error"] = steps_error
        if res.get("verdict") == "GREEN":
            res.update(verdict="COULD NOT LOOK", why="the launch stayed behind, but the bridge steps failed (%s): the "
                       "main menu and the map load were not seen" % steps_error[:300])  # cut-ok: the full text is in steps_error
    with open(rec + ".marks.json", "w") as f:
        json.dump({"marks": marks, "shot": shot}, f)
    return res


# ---- the hold per window, on test windows (no game) -----------------------------------------------------------------
# A window of 170 x 60 in the corner of the screen, from RmTestWin.exe in a folder of its own per stand-in game. "push":
# from 0.5 s to 2.5 s after it shows it brings itself to the front four times a second (an Alt tap gives it the right).
TEST_EXE = "RmTestWin"
TEST_CS = r"""
using System; using System.Drawing; using System.Runtime.InteropServices; using System.Windows.Forms;
public class RmTestWin : Form {
  [DllImport("user32.dll")] static extern bool SetForegroundWindow(IntPtr h);
  [DllImport("user32.dll")] static extern void keybd_event(byte vk, byte scan, uint flags, UIntPtr extra);
  protected override bool ShowWithoutActivation { get { return true; } }
  [STAThread] static void Main(string[] a) {
    RmTestWin f = new RmTestWin(); f.Text = a[0]; bool push = a[1] == "push"; int life = int.Parse(a[2]), n = 0;
    f.FormBorderStyle = FormBorderStyle.FixedToolWindow; f.StartPosition = FormStartPosition.Manual; f.Size = new Size(170, 60);
    Rectangle s = Screen.PrimaryScreen.WorkingArea; f.Location = new Point(s.Right - 180, s.Bottom - 70);
    Timer t = new Timer(); t.Interval = 250;
    t.Tick += delegate {
      n++;
      if (push && n >= 2 && n <= 10) {
        keybd_event(0x12, 0, 0, UIntPtr.Zero); keybd_event(0x12, 0, 2, UIntPtr.Zero);
        f.BringToFront(); SetForegroundWindow(f.Handle);
      }
      if (n * 250 > life * 1000) f.Close();
    };
    t.Start(); Application.Run(f);
  }
}
"""
# (name, the hold file's games, windows in order: (game, "push"/"still", "before"/"after" the guard's start), what the last
# second must read: the front one of the two test windows, and whether that window may have the foreground)
WINDOW_CASES = (
    ("guard off (control: the test window does come forward)", ["*"], (("a", "still", "before"), ("b", "push", "after")),
     {"top": "b", "b_fg": True}),
    ("a held, b launched: b stays behind a and his windows", ["a"], (("a", "still", "before"), ("b", "push", "after")),
     {"top": "a", "b_fg": False}),
    ("a held and opened after the guard of b: a is never pushed", ["a"], (("b", "still", "after"), ("a", "push", "after")),
     {"top": "a", "a_fg": True}),
    ("both held: neither is pushed", ["a", "b"], (("a", "still", "before"), ("b", "push", "after")),
     {"top": "b", "b_fg": True}),
    ("none held: b stays behind", [], (("a", "still", "before"), ("b", "push", "after")), {"top": "a", "b_fg": False}),
)


def judge_windows(rows, want):
    """-> (ok, reading) of one case from the probe's rows: the samples of the last second in which both windows show."""
    both = [r for r in rows if r.get("k") == "s" and len({w["title"] for w in r["watched"]} & {"RmTest a", "RmTest b"}) == 2]
    last = [r for r in both if r["t"] > both[-1]["t"] - 1000] if both else []
    if len(last) < 3:
        return None, "only %d samples show both windows" % len(last)
    z = lambda r, g: next(w for w in r["watched"] if w["title"] == "RmTest " + g)   # noqa: E731
    tops = {"a" if z(r, "a")["z"] < z(r, "b")["z"] else "b" for r in last}
    got = {"top": tops.pop() if len(tops) == 1 else "mixed"}
    for g in ("a", "b"):
        n = sum(1 for r in last if r["fg"]["title"] == "RmTest " + g)
        got[g + "_fg"] = True if n == len(last) else (False if n == 0 else "mixed")
    got["his_windows_below_b"] = max(z(r, "b")["start_below"] for r in last)
    ok = all(got[k] == v for k, v in want.items()) and (want["top"] == "b" or got["his_windows_below_b"] == 0)
    return ok, "%s over %d samples" % (json.dumps(got), len(last))


def _test_windows(d, psrun):
    """-> ({"a": exe, "b": exe} of the test window, each in the folder of its stand-in game, why it did not compile or "")."""
    lb = launch_behind
    exe = {}
    for g in ("a", "b"):
        os.makedirs(os.path.join(d, g), exist_ok=True)
        exe[g] = os.path.join(d, g, TEST_EXE + ".exe")
    src = os.path.join(d, TEST_EXE + ".cs")
    with open(src, "w", encoding="utf-8") as f:
        f.write(TEST_CS)
    for g in exe:
        if not os.path.exists(exe[g]):
            r = psrun("Add-Type -TypeDefinition (Get-Content -Raw -LiteralPath '%s') -ReferencedAssemblies System.Windows.Forms,"
                      "System.Drawing -OutputType WindowsApplication -OutputAssembly '%s'" % (lb.win_path(src), lb.win_path(exe[g])))
            if not os.path.exists(exe[g]):
                return {}, "the test window did not compile: %s" % (r.stderr or r.stdout)
    return exe, ""


def _psrun(script):
    import subprocess
    return subprocess.run([launch_behind._exe("powershell.exe"), "-NoProfile", "-NonInteractive", "-Command", script],
                          capture_output=True, text=True, timeout=120, stdin=subprocess.DEVNULL)


# The bar of one guard's processor use (the Conductor's target, 2026-12-22). Danger: six guards used 3 of the 18 threads of
# Guardian, more than its three games.
GUARD_CORE = 0.05
GUARD_START_MS = 5000        # the first 5 s, one core at most: the runtime compiles the loop there (1.2 s, MEASURED 2026-12-22)
GUARD_LIVES = {"b": 10, "a": 25}     # seconds that each stand-in game runs: b ends first, while a still runs


def judge_guards(ends, gone, lives=None):
    """-> (verdict, lines). ends: {game: its guard's end record or None}; gone: {game: when its window's process ended, ms}."""
    lines, bad, blind = [], 0, 0
    for g in sorted(lives or GUARD_LIVES):
        e = ends.get(g)
        if not e or not gone.get(g) or e.get("life_ms", 0) <= 6000 or e.get("first_5s_cpu_ms", -1) < 0:
            blind += 1
            lines.append("COULD NOT LOOK guard of %s: end line %s, exit of its game %s" % (g, e, gone.get(g)))
            continue
        core = (e["cpu_ms"] - e["first_5s_cpu_ms"]) / (e["life_ms"] - 5000)
        late = (e["t"] - gone[g]) / 1000.0
        ok = e["why"] == "the game exited" and -0.5 <= late <= 5 and core < GUARD_CORE and e["first_5s_cpu_ms"] < GUARD_START_MS
        bad += not ok
        lines.append("%s guard of %s: ended (%s) %.1f s after its own game, %.4f of a core over %.0f s, after %d ms of processor in its first 5 s" % (
            "PASS" if ok else "FAIL", g, e["why"], late, core, e["life_ms"] / 1000.0 - 5, e["first_5s_cpu_ms"]))
    return ("RED" if bad else "COULD NOT LOOK" if blind else "GREEN"), lines


def guards_check():
    """Two guards, each for a stand-in game of its own (a small still window that takes no focus): each must end when its own
    game ends, though the other still runs, and cost less than GUARD_CORE. About 40 s; no game, and no wait for his input."""
    lb = launch_behind
    d = os.path.join(lb._storage(), "windows_check")
    exe, why = _test_windows(d, _psrun)
    if why:
        return {"verdict": "COULD NOT LOOK", "why": why}
    gmap = "|".join("%s=%s" % (g, lb.win_path(os.path.dirname(exe[g]))) for g in exe)
    base = {g: os.path.join(d, "%s_guard_%s" % (time.strftime("%Y%m%dT%H%M%S"), g)) for g in exe}
    for g in exe:
        lb._spawn_hidden(lb.ps_argv("guard", lb.win_path(base[g] + ".jsonl"), "", "none", 1, 60, 90, TEST_EXE + ",steam,steamwebhelper",
                                    g, gmap, lb.win_path(base[g] + ".hold"), lb.win_path(base[g] + ".ready")))
    end = time.time() + lb.READY_S
    while time.time() < end and not all(os.path.exists(b + ".ready") for b in base.values()):
        time.sleep(0.2)
    for g in ("a", "b"):
        _psrun(lb.test_window_script(lb.win_path(exe[g]), ["RmTest " + g, "still", str(GUARD_LIVES[g])]))
    # each stand-in game's exit, read by one Windows process on the clock that the guards use
    r = _psrun("$e=[datetime]'1970-01-01'; $p=@(Get-Process %s -EA SilentlyContinue); $f=@{}; "
               "foreach ($x in $p) { $f[$x.Id]=$x.Path; [void]$x.Handle }; while ($p.Count) { foreach ($x in $p) { if ($x.HasExited) "
               "{ 'EXIT|' + $f[$x.Id] + '|' + [long]($x.ExitTime.ToUniversalTime()-$e).TotalMilliseconds } }; "
               "$p=@($p | Where-Object { -not $_.HasExited }); Start-Sleep -Milliseconds 100 }" % TEST_EXE)
    gone = {}
    for ln in (r.stdout or "").splitlines():
        parts = ln.strip().split("|")
        if len(parts) == 3 and parts[0] == "EXIT":
            for g in exe:
                if parts[1].lower() == lb.win_path(exe[g]).lower():
                    gone[g] = int(parts[2])
    ends = {}
    for _ in range(80):
        ends = {g: next((x for x in _read(base[g] + ".jsonl") if x.get("k") == "end"), None) for g in exe}
        if all(ends.values()):
            break
        time.sleep(0.1)
    v, lines = judge_guards(ends, gone)
    print("\n".join(lines))
    return {"verdict": v, "why": "; ".join(lines), "record": sorted(base.values())}


def windows_check(idle_s, wait_s):
    import subprocess
    lb = launch_behind
    d = os.path.join(lb._storage(), "windows_check")
    ps, psrun = lb._exe("powershell.exe"), _psrun
    exe, why = _test_windows(d, psrun)
    if why:
        return {"verdict": "COULD NOT LOOK", "why": why}
    idle_ps = ("Add-Type -TypeDefinition (Get-Content -Raw -LiteralPath '%s'); $e = (Get-Date).AddSeconds(%d); "
               "while ((Get-Date) -lt $e) { $i = [RmWin]::Idle(); if ($i -gt %d) { 'IDLE ' + $i; exit }; Start-Sleep 2 }"
               % (lb.win_path(os.path.join(lb._storage(), lb.scripts()[1][:-4] + ".cs")), wait_s, idle_s * 1000))
    r = subprocess.run([ps, "-NoProfile", "-NonInteractive", "-Command", idle_ps], capture_output=True, text=True,
                       timeout=wait_s + 120, stdin=subprocess.DEVNULL)
    if "IDLE" not in (r.stdout or ""):
        return {"verdict": "COULD NOT LOOK", "why": "he gave input all the time for %d s: %s" % (wait_s, (r.stderr or "").strip()[:300])}  # cut-ok: an error's first line
    life = 9
    start = lambda g, how: psrun(lb.test_window_script(lb.win_path(exe[g]),   # noqa: E731
                                                       ["RmTest " + g, how, str(life)]))
    gmap = "|".join("%s=%s" % (g, lb.win_path(os.path.dirname(exe[g]))) for g in exe)
    out = []
    for i, (name, held, wins, want) in enumerate(WINDOW_CASES):
        base = os.path.join(d, "%s_%d" % (time.strftime("%Y%m%dT%H%M%S"), i))
        for g, how, when in wins:
            if when == "before":
                start(g, how)
        if held:
            lb._write_hold(base + ".hold", set(held))
        lb._spawn_hidden(lb.ps_argv("guard", lb.win_path(base + ".guard.jsonl"), "", "none", 1, 60, 8, TEST_EXE, "", gmap,
                                    lb.win_path(base + ".hold"), lb.win_path(base + ".ready")))
        lb._spawn_hidden(lb.ps_argv("probe", lb.win_path(base + ".probe.jsonl"), 8, PERIOD_MS, lb.win_path(base + ".stop"),
                                    TEST_EXE))
        for _ in range(100):
            if os.path.exists(base + ".ready") and _read(base + ".probe.jsonl"):
                break
            time.sleep(0.1)
        for g, how, when in wins:
            if when == "after":
                start(g, how)
        for _ in range(150):
            if any(r.get("k") == "end" for r in _read(base + ".probe.jsonl")):
                break
            time.sleep(0.1)
        ok, got = judge_windows(_read(base + ".probe.jsonl"), want)
        acts = [r["k"] for r in _read(base + ".guard.jsonl")]
        out.append({"case": name, "ok": ok, "read": got, "want": want, "guard": {k: acts.count(k) for k in dict.fromkeys(acts)},
                    "record": base})
        print("%s %s: %s; guard %s" % ({True: "PASS", False: "FAIL", None: "COULD NOT LOOK"}[ok], name, got, out[-1]["guard"]),
              flush=True)
        time.sleep(max(0, life - 7))      # the test windows close themselves before the next case
    bad = [c for c in out if not c["ok"]]
    v = "GREEN" if not bad else ("COULD NOT LOOK" if any(c["ok"] is None for c in bad) else "RED")
    return {"verdict": v, "why": "%d of %d window cases read as they must" % (len(out) - len(bad), len(out)), "cases": out}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    r.add_argument("--game", required=True)
    r.add_argument("--no-map", action="store_true")
    r.add_argument("--out", default=None)
    b = sub.add_parser("bridge-steps")
    b.add_argument("--no-map", action="store_true")
    j = sub.add_parser("judge")
    j.add_argument("record")
    j.add_argument("--marks", default=None)
    wi = sub.add_parser("windows")
    wi.add_argument("--idle-s", type=int, default=60)
    wi.add_argument("--wait-s", type=int, default=1800)
    sub.add_parser("guards")
    a = ap.parse_args(argv)
    if a.cmd == "bridge-steps":
        print("STEPS " + json.dumps(bridge_steps(not a.no_map)))
        return 0
    if a.cmd == "guards":
        res = guards_check()
    elif a.cmd == "windows":
        res = windows_check(a.idle_s, a.wait_s)
    elif a.cmd == "run":
        res = run(a.game, a.out or os.path.join(launch_behind._storage(), "probe"), not a.no_map)
    else:
        m = {}
        if a.marks:
            with open(a.marks) as f:
                m = json.load(f)
        res = judge(_read(a.record), m.get("marks"), m.get("shot"))
    print(json.dumps(res, indent=1, default=str))
    v = res.get("verdict")
    print("PROBE %s: %s" % (v, res.get("why")))
    return {"GREEN": 0, "RED": 1}.get(v, 2)


if __name__ == "__main__":
    sys.exit(main())
