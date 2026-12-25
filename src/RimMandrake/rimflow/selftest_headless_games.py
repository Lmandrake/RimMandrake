#!/usr/bin/env python3
"""selftest_headless_games.py - the promises of design/specs/2026-12-23-more-test-games/boundary.md, one test each.

Nothing here reads or writes a live lock, game or bridge: the instances root is a throwaway folder and no start runs.
"""
import atexit
import contextlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import types

TMP = tempfile.mkdtemp(prefix="st_headless_")
atexit.register(shutil.rmtree, TMP, True)
for _k in ("RM_GAME_INSTANCE", "RM_GAME_USERDATA", "RM_GAME_LOGDIR", "RM_HOST_GUARD_GEN", "RM_HOST_GUARD_GAME",
           "RM_DRIVER_PID", "RIMFLOW_DRIVER_LOCK", "RM_GAME_INSTANCES", "RM_GAME_JOB"):
    os.environ.pop(_k, None)
os.makedirs(os.path.join(TMP, "ledger", "items"))
os.environ.update(RM_HOST="stevedesktop", RM_INSTANCES_ROOT=os.path.join(TMP, "instances"),
                  RIMFLOW_LEDGER=os.path.join(TMP, "ledger"), RM_CONTROL_DB=os.path.join(TMP, "control.db"))
HERE = os.path.dirname(os.path.abspath(__file__))
UTILS = os.path.join(os.path.dirname(HERE), "Utils")
for _p in (UTILS, HERE):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import game_instance as GI       # noqa: E402
import game_lock as GL           # noqa: E402
import game_names as GN          # noqa: E402
import game_wait as GW           # noqa: E402
import launch_behind             # noqa: E402
import log_route                 # noqa: E402
import rimbridge_client as RC    # noqa: E402

FAILS = []


def check(cond, msg, detail=""):
    print(("ok   " if cond else "FAIL ") + msg + ("" if cond else "  %s" % (detail,))[:600])
    if not cond:
        FAILS.append(msg)


def cli(*args):
    p = subprocess.run([sys.executable, os.path.join(HERE, "game_lock.py"), *args], capture_output=True, text=True)
    return p.returncode, p.stdout + p.stderr


def t_a_headless_game_is_claimed_by_name_through_the_same_lock():
    os.makedirs(GI.data_dir("h"), exist_ok=True)
    who = ["--identity-json", json.dumps(GL.driver_lock.my_identity())]
    rc, out = cli("claim", "steveh1", "--for", "a test", "--seat", "BENCH", *who)
    check(rc == 0, "SteveH1 is claimed by name", out)
    lock = os.path.join(TMP, "instances", "h", "DRIVER_LOCK.json")
    check(os.path.isfile(lock), "its lock is instances/h/DRIVER_LOCK.json", os.listdir(GI.data_dir("h")))
    rc, out = cli("query", "SteveH1")
    check(rc != 0 and "SteveH1: HELD by BENCH" in out, "query names it as held", out)
    rc, out = cli("release", "SteveH1", *who)
    check(rc == 0 and "SteveH1: FREE" in cli("query", "stevedesktop.h")[1], "it is released and reads free", out)
    check(GW.wanted(only="steveh2") == [("SteveH2", "stevedesktop", "i")], "a wait names it", GW.wanted(only="steveh2"))
    check((GI.port("h"), GI.port("i")) == (5181, 5182), "its port is its own", (GI.port("h"), GI.port("i")))
    for f in (GI.port, GI.data_dir, GI.log_path, GI.lock_path, GI.token_path):
        got = [f(l) for l in ("b", "c", "d", "h", "i")]
        check(len(set(got)) == len(got), "no two games share %s" % f.__name__, got)


def t_no_asker_for_any_game_gets_a_headless_one():
    names = {n for n, _k, _m, _l in GN.HEADLESS}
    letters, keys = {"h", "i"}, {"stevedesktop.h", "stevedesktop.i"}
    check(not names & ({g[0] for g in GN.GAMES} | set(GN.names_on("stevedesktop"))), "GAMES and names_on leave them out")
    check(not letters & set(GN.letters_on("stevedesktop")), "letters_on leaves them out")
    check(not keys & set(GN.keys_on("stevedesktop")), "keys_on leaves them out")
    check(not letters & set(GI.instances()), "game_instance.instances leaves them out", GI.instances())
    check(not names & {r[0] for k in ("tier", "full") for r in GW.wanted(k)}, "wait and claim --any leave them out")
    os.makedirs(GI.game_dir("h"), exist_ok=True)
    open(os.path.join(GI.game_dir("h"), "RimWorld.exe"), "w").close()
    check(not letters & {r["game"] for r in GL.query_all()}, "query_all leaves them out")


def t_query_all_shows_the_headless_games_apart():
    shutil.rmtree(GI.game_dir("i"), True)           # another test planted it
    os.makedirs(GI.game_dir("h"), exist_ok=True)
    open(os.path.join(GI.game_dir("h"), "RimWorld.exe"), "w").close()
    ready = os.path.join(GI.data_dir("h"), "JawaBench", "companion_profile.json")      # `prepare` writes it last
    shutil.rmtree(os.path.dirname(ready), True)
    check("SteveH" not in cli("query", "all")[1], "an install that is still being copied is not offered")
    os.makedirs(os.path.dirname(ready))
    open(ready, "w").close()
    _rc, out = cli("query", "all")
    lines = [ln for ln in out.splitlines() if ln.startswith("SteveH")]
    check(len(lines) == 1 and "SteveH1" in lines[0] and "no pictures" in lines[0],
          "query all prints the installed one, marked, and not the one with no install", out)
    p = subprocess.run([sys.executable, os.path.join(HERE, "game_lock.py"), "query", "all", "--json"],
                       capture_output=True, text=True)
    d = json.loads(p.stdout)
    check([(r["game"], r["headless"]) for r in d["headless"]] == [("h", True)] and "h" not in [r["game"] for r in d["games"]],
          "--json gives it under headless and not under games", p.stdout)


def _start(letter):
    """-> (the start's PowerShell, whether a window guard was asked for), with nothing started."""
    seen = {"script": None, "guard": False}

    def ps(script, timeout=60):
        seen["script"] = script
        return types.SimpleNamespace(returncode=0, stdout="PID|1|0", stderr="")

    def start_guard(*_a, **_k):
        seen["guard"] = True
        return True, "guard"

    @contextlib.contextmanager
    def window(*_a, **_k):
        yield types.SimpleNamespace(log=None, wait_open=lambda *_a, **_k: None, text=lambda: "")
    os.makedirs(GI.game_dir(letter), exist_ok=True)
    open(os.path.join(GI.game_dir(letter), "RimWorld.exe"), "w").close()
    keep = (GI._ps, GI.pid, GI.inherited_flags, launch_behind.start_guard, launch_behind._hold_state, log_route.window)
    GI._ps, GI.pid, GI.inherited_flags = ps, lambda _n=None: 1, lambda *_a: []
    launch_behind.start_guard, launch_behind._hold_state, log_route.window = start_guard, lambda *_a: "free", window
    try:
        rc, text = GI._launch_named(letter, GI.data_dir(letter), False, 1, lambda _s: None, lambda: 0.0)
    finally:
        (GI._ps, GI.pid, GI.inherited_flags, launch_behind.start_guard, launch_behind._hold_state,
         log_route.window) = keep
    check(rc == 0, "the start of %s is read as started" % GN.show(letter), text)
    return seen["script"] or "", seen["guard"]


def t_a_headless_start_has_the_engine_switch_and_no_window_switch():
    for l in ("h", "i"):
        script, guard = _start(l)
        check("-Headless" in script and "-NoCrashDialog" in script and "-screen-" not in script and not guard,
              "%s starts with no window" % GN.show(l), (guard, script))
        check("GABP_SERVER_PORT=%d" % GI.port(l) in script, "%s starts on its own port" % GN.show(l), script)
    script, guard = _start("d")
    check("-Headless" not in script and "-screen-width" in script and guard, "Steve4 starts as before", (guard, script))


def t_a_headless_start_puts_off_the_autosave():
    import re
    days = {}
    for letter in ("h", "c"):
        path = os.path.join(TMP, "prefs_%s.xml" % letter)
        with open(path, "w", encoding="utf-8") as f:
            f.write("<PrefsData>\n  <autosaveIntervalDays>14</autosaveIntervalDays>\n  <autosavesCount>10</autosavesCount>\n</PrefsData>\n")
        GI.seed_prefs(path, headless=GN.is_headless(letter))
        with open(path, encoding="utf-8") as f:
            days[letter] = re.findall(r"<autosaveIntervalDays>([^<]*)<", f.read())
    check(days["h"] == [GI.NO_AUTOSAVE_DAYS] and 1000 < float(GI.NO_AUTOSAVE_DAYS) < 2 ** 31 / 60000, "a headless game gets no autosave", days)
    check(days["c"] == ["14"], "a game with a window keeps its own", days)
    no_tag, fresh = {}, {}
    for letter in ("h", "c"):
        p_no_tag = os.path.join(TMP, "prefs_no_tag_%s.xml" % letter)
        with open(p_no_tag, "w", encoding="utf-8") as f:
            f.write("<PrefsData>\n  <autosavesCount>10</autosavesCount>\n</PrefsData>\n")
        GI.seed_prefs(p_no_tag, headless=GN.is_headless(letter))
        with open(p_no_tag, encoding="utf-8") as f:
            no_tag[letter] = re.findall(r"<autosaveIntervalDays>([^<]*)<", f.read())
        p_fresh = os.path.join(TMP, "prefs_fresh_%s.xml" % letter)
        if os.path.exists(p_fresh):
            os.remove(p_fresh)
        GI.seed_prefs(p_fresh, headless=GN.is_headless(letter))
        with open(p_fresh, encoding="utf-8") as f:
            fresh[letter] = re.findall(r"<autosaveIntervalDays>([^<]*)<", f.read())
    check(no_tag["h"] == [GI.NO_AUTOSAVE_DAYS] and GI.NO_AUTOSAVE_DAYS not in no_tag["c"],
          "a headless Prefs.xml lacking autosaveIntervalDays gets it inserted, a windowed one does not", no_tag)
    check(fresh["h"] == [GI.NO_AUTOSAVE_DAYS] and GI.NO_AUTOSAVE_DAYS not in fresh["c"],
          "a fresh headless Prefs.xml gets no autosave, a fresh windowed one does not", fresh)
    seen = {}
    was = {k: getattr(GI, k) for k in ("running", "install", "ensure_token", "seed_prefs", "seed_site_saves", "seed_def_settings")}
    try:
        GI.running, GI.install, GI.ensure_token = (lambda n=None: False), (lambda n=None, **k: (None, [])), (lambda n=None: "t")
        GI.seed_site_saves = GI.seed_def_settings = lambda n=None: None
        for letter in ("h", "c"):
            GI.seed_prefs = lambda path, headless=False, _l=letter: seen.update({_l: headless})
            GI.prepare(letter)
    finally:
        for k, v in was.items():
            setattr(GI, k, v)
    check(seen == {"h": True, "c": False}, "prepare asks for it at the start of a headless game and of no other", seen)


def t_a_picture_call_to_a_headless_game_is_refused_by_name():
    for tool in ("rimworld/take_screenshot", "jawa/take_screenshot", "rimworld/screenshot_cell_rect", "jawa/artboard_capture"):
        why = RC._picture_refusal(tool, 5181)
        check(why and "SteveH1" in why and "Steve1" in why, "%s to 5181 is refused, with the repair" % tool, why)
        check(RC._picture_refusal(tool, 5177) is None, "%s to Steve4 passes" % tool)
    check(RC._picture_refusal("jawa/get_defs", 5181) is None, "a state call to 5181 passes")
    b = RC.RimBridge.__new__(RC.RimBridge)      # the refusal stands in the one door of every call, before a send
    b.port = 5182
    try:
        b._call_one("rimworld/take_screenshot", {})
        check(False, "the client's call refuses it")
    except RC.HeadlessGameError as e:
        check("SteveH2" in str(e), "the client's call refuses it", e)


def t_headless_idle_frame_is_paced_and_busy_frame_is_not():
    """The arithmetic runs in C# (UnitsHeadless.cs, by Utils/selftest_tps_record.py, which fails when a unit of CS_UNITS
    does not run). Here: that unit is on the list, and the game's frame loop sleeps by the function it tests."""
    tools = os.path.join(UTILS, "..", "bridgetools")
    unit = "HeadlessIdleFrameIsPacedAndBusyFrameIsNot"
    check('"%s"' % unit in _text(os.path.join(UTILS, "selftest_tps_record.py")), "the C# unit is on the list that must run")
    src = _text(os.path.join(tools, "TpsMathSelfTest", "UnitsHeadless.cs"))
    check("void T_%s(" % unit in src and "C.SleepMs(C.BusyMs) == 0" in src, "the C# unit tests SleepMs")
    check("JawaBenchHeadlessCore.SleepMs(" in _text(os.path.join(tools, "JawaBench.BridgeTools", "JawaBenchHeadless.cs")),
          "the frame loop of the game sleeps by SleepMs")


def t_a_headless_game_finishes_a_gravship_flight():
    """The flight itself needs the engine (seen live, see the page). Here: the three waits that a headless game never ends are
    answered in the code, and the check goes red on the code without one of them."""
    folder = os.environ.get("RM_COMPANION_SRC") or os.path.join(UTILS, "..", "bridgetools", "JawaBench.BridgeTools")
    grav, head = (_text(os.path.join(folder, n)) for n in ("JawaBenchGravshipTools.cs", "JawaBenchHeadless.cs"))
    lands = grav[grav.find('"jawa/gravship_land"'):]

    def order(text, *marks):
        at = [text.find(m) for m in marks]
        return -1 not in at and at == sorted(at)

    def faults(grav, head, lands):
        leave = grav[grav.find("private static string LeaveWithNoPicture()"):grav.find("private static string GravshipLaunchBlockedReason()")]
        return [n for n, ok in (
            ("take-off", "bool noPicture = skipCutscene || JawaBenchHeadless.Headless;" in grav and order(
                grav, "Find.GravshipController.InitiateTakeoff(engine, target);", "try { stuck = LeaveWithNoPicture(); }")
                and order(leave, "hooks.Remove(camera);", "GravshipUtility.GenerateGravship(engine)", "ended.Invoke(ctrl, null);")),
            ("rooms", order(leave, "TryRebuildDirtyRegionsAndRooms();", "?.RebuildData();")),
            ("new map", order(head, "if (!Headless) return;", "CurrentEvent?.GetValue(null)", "_drawn?.SetValue(waits, true);")),
            ("standing map", "var marker = PendingLandingMarker(out var markerMap);" in lands
                and "if (!marker.Spawned) GenSpawn.Spawn(marker, targetPos, markerMap);" in lands)) if not ok]
    check(faults(grav, head, lands) == [], "the companion answers each wait of a headless flight", faults(grav, head, lands))
    for name, g, h, l in (("take-off", grav.replace("skipCutscene || JawaBenchHeadless.Headless", "skipCutscene"), head, lands),
                          ("rooms", grav.replace("from.regionAndRoomUpdater.TryRebuildDirtyRegionsAndRooms();", ""), head, lands),
                          ("new map", grav, head.replace("_drawn?.SetValue(waits, true);", ""), lands),
                          ("standing map", grav, head, lands.replace("if (!marker.Spawned) GenSpawn", "GenSpawn"))):
        check(faults(g, h, l) == [name], "without its %s answer the check is red" % name, faults(g, h, l))


def _text(path):
    with open(path, encoding="utf-8") as fh:
        return fh.read()


def main():
    for f in (t_a_headless_game_is_claimed_by_name_through_the_same_lock,
              t_no_asker_for_any_game_gets_a_headless_one,
              t_query_all_shows_the_headless_games_apart,
              t_a_headless_start_has_the_engine_switch_and_no_window_switch,
              t_a_headless_start_puts_off_the_autosave,
              t_a_picture_call_to_a_headless_game_is_refused_by_name,
              t_headless_idle_frame_is_paced_and_busy_frame_is_not,
              t_a_headless_game_finishes_a_gravship_flight):
        print("== " + f.__name__[2:])
        try:
            f()
        except Exception as e:      # noqa: BLE001
            check(False, f.__name__, "%s: %s" % (type(e).__name__, e))
    print("%d failed" % len(FAILS))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
