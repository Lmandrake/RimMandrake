#!/usr/bin/env python3
"""selftest_drivers_hold_steve_games.py - a full in-game driver with a model may hold Steve1 or Steve2, as it holds
ArchBig or ArchSmall: the Dispatch tick sends a waiting visit to any free game of the four, started on SteveDesktop
(detached_helper.py launch --host) with RM_GAME_INSTANCE naming its game there.

Item RIMMANDRAKE_LET_MODEL_DRIVERS_HOLD_STEVEDESKTOP_GAMES (the owner, 2026-12-10: "Yes to lifting the driver rule for
SteveDesktop"). Measured 2026-12-10: 295 of 528 SteveDesktop readings over three mods' visit rows were COULD NOT LOOK,
and a visit waited for an Archmagi game (FlowWorks: driver_busy) while both SteveDesktop games were up. Page:
design/specs/2026-11-23-tick-names-steve-games/boundary.md.

  python3 selftest_drivers_hold_steve_games.py      every case; exit 1 on any failure

The fixture world, the bridge and the detached helper are selftest_tick_names_steve_games.py's stand-ins; no game, ssh,
queue or ledger is touched. The tick runs on Archmagi (RM_HOST=archmagi), so Steve1 and Steve2 are another machine's.
"""
import json
import os
import sys
from unittest.mock import patch

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.dont_write_bytecode = True
import selftest_tick_names_steve_games as T  # noqa: E402
import maturation as M  # noqa: E402
import maturation_dispatch as MD  # noqa: E402

W = T.W


def capture_launch(mod, cap, item, **kw):
    W["launched"].append(dict(kw, mod=mod, item=item))
    return 0, "DETACHED rm-detached-test-steve", "rm-detached-test-steve"


def launched_row(rd):
    return rd["mods"]["Pyrelands"], W["launched"][0] if len(W["launched"]) == 1 else {}


def t_a_waiting_visit_drives_a_free_steve_game():
    """RIMMANDRAKE_LET_MODEL_DRIVERS_HOLD_STEVEDESKTOP_GAMES, the acceptance test. Measured 2026-12-10: a visit waited for
    an Archmagi game (FlowWorks: driver_busy) while both SteveDesktop games were up. With ArchBig and ArchSmall held and
    Steve1 free, the tick launches the visit's driver on Steve1, started on SteveDesktop."""
    T.arch_held()
    T.set_blocks(T.W["root"], "Pyrelands", [])
    W["launched"] = []
    row, kw = launched_row(T.tick(fx={"launch": capture_launch}))
    with open(os.path.join(HERE, "fixtures", "settings", "rimflow", "maturation_dispatch.json"), encoding="utf-8") as f:
        shipped = json.load(f).get("host_games") or []
    ok = (row.get("decision") == "launched" and kw.get("game") == "stevedesktop" and kw.get("host") == "stevedesktop"
          and "stevedesktop" in shipped and "stevedesktop.b" in shipped)
    if not ok:
        print("     decision %s (%s); launch game %s, host %s; shipped host_games %s" % (
            row.get("decision"), (row.get("why") or "")[:200], kw.get("game"), kw.get("host"), shipped))
    return ok


def t_steve2_when_steve1_is_driven():
    T.arch_held()
    T.W["held"]["stevedesktop"] = "driver lock held by RUNNER for: a lane job"
    W["launched"] = []
    row, kw = launched_row(T.tick(fx={"launch": capture_launch}))
    return (row.get("decision") == "launched" and kw.get("game") == "stevedesktop.b" and kw.get("host") == "stevedesktop")


def t_the_tick_starts_a_steve_holder_from_the_packet():
    """A waiting visit with a recorded session takes the only free game, Steve2, and still reconciles."""
    T.arch_held()
    W["held"]["stevedesktop"] = "driver lock held by RUNNER for: a lane job"
    W["launched"] = []
    plan = {"action": "resume", "session_id": "sess-1", "reconcile": True,
            "why": "resume session sess-1; the last run was killed: reconcile first"}
    with (patch.object(MD, "pilot_ledger", return_value=True),
          patch.object(MD.modledger, "resume_plan", return_value=plan),
          patch.object(MD, "reading", wraps=MD.reading) as reading):
        row, kw = launched_row(T.tick(fx={"launch": capture_launch}))
    # The public reading omits holder details. Inspect the tick's row before it is rendered.
    holder = next((r.get("holder") or {} for r in reading.call_args.args[1] if r["mod"] == "Pyrelands"), {})
    ok = (row.get("decision") == "launched" and kw.get("game") == "stevedesktop.b"
          and kw.get("host") == "stevedesktop" and "session" not in kw and kw.get("reconcile") == plan["why"]
          and holder.get("action") == "packet" and holder.get("rotated_from") == "sess-1")
    if not ok:
        print("     decision %s (%s); holder %s; launch %s" % (
            row.get("decision"), row.get("why"), holder, kw))
    return ok


def t_the_host_switch_keeps_drivers_off_steve():
    """The host work switch (his: SteveDesktop on pipeline work only) is a hold: a mod's visit driver never goes there."""
    T.arch_held()
    sw = os.path.join(T.W["root"], "host_work_switch.json")
    with open(sw, "w") as f:
        json.dump({"switches": [{"host": "SteveDesktop", "mode": "pipeline", "date": "2026-11-24", "said": "x"}],
                   "lifted": []}, f)
    os.environ["RM_HOST_SWITCH_FILE"] = sw
    W["launched"] = []
    try:
        row, kw = launched_row(T.tick(fx={"launch": capture_launch}))
    finally:
        os.environ.pop("RM_HOST_SWITCH_FILE", None)
    why = row.get("why") or ""
    return (row.get("decision") == "bridge_held" and not W["launched"] and "Steve1" in why and "Steve2" in why
            and "pipeline work only" in why)


def t_a_closed_machine_keeps_drivers_off_steve():
    """The user's hold on a machine (machine_closed.py) binds the tick's own pick of a game: a mod's visit driver never
    goes to a closed SteveDesktop. Measured 2026-12-12 4:39 PM PST: with SteveDesktop closed for its disk
    reconfiguration and both Archmagi games held, the tick started WreckedMachines's in-game visit 1 on SteveDesktop
    (rm-detached-bench-rimmandrake-drive-wreckedmachines-in-gam-1797122339). With the hold lifted the same tick
    launches there again."""
    import machine_closed as MC
    T.arch_held()
    text = MC.text({"machine": "SteveDesktop", "reason": "its disks are being reconfigured", "ends_when": "he lifts it",
                    "date": "2026-12-12", "said": "do NOT launch anything else on SteveDesktop"})
    W["launched"] = []
    with patch.object(MC, "closed_texts", lambda p=None: {"SteveDesktop": text}):
        row, _kw = launched_row(T.tick(fx={"launch": capture_launch}))
    closed_launches = list(W["launched"])
    why = row.get("why") or ""
    W["launched"] = []
    with patch.object(MC, "closed_texts", lambda p=None: {}):
        row2, kw2 = launched_row(T.tick(fx={"launch": capture_launch}))
    ok = (row.get("decision") == "bridge_held" and not closed_launches and MC.CLOSED_MARK in why
          and "Steve1" in why and "Steve2" in why
          and row2.get("decision") == "launched" and kw2.get("host") == "stevedesktop")
    if not ok:
        print("     closed: decision %s, launches %d, why %s; lifted: decision %s, host %s" % (
            row.get("decision"), len(closed_launches), why[:300], row2.get("decision"), kw2.get("host")))
    return ok


def t_the_launch_starts_the_driver_on_its_steve_game():
    """maturation.launch_mod given Steve2: the run starts on SteveDesktop (--host), drives its game b there, reads Steve2's
    bridge, repairs nothing on this machine, and its brief names Steve2 and the game-repair it runs there first."""
    open(T.W["log"], "w").close()
    seen = []

    def no_companion(game="a"):
        raise AssertionError("a SteveDesktop game's companion is read on SteveDesktop, never here")
    r = M.launch_mod(T.W["root"], "Pyrelands", 20, "RIMMANDRAKE_DRIVE_PYRELANDS_IN_GAME_ACCEPTANCE_VISIT_TEST",
                     bridge=lambda p, s, game="a": (seen.append(game) or (True, "TAKEABLE  free")),
                     companion=no_companion, twins=lambda *a: ([], None), game="stevedesktop.b")
    rows = T.launches()
    if r[0] != 0 or len(rows) != 1:
        print("     launch: rc %s %s" % (r[0], (r[1] or "")[:300]))
        return False
    argv = json.loads(rows[0])
    with open(argv[argv.index("--brief-file") + 1], encoding="utf-8") as f:
        brief = f.read()
    game_part = brief.split("## Your game", 1)[-1]
    return (seen == ["stevedesktop.b"] and argv[argv.index("--host") + 1] == "stevedesktop"
            and "RM_GAME_INSTANCE=b" in argv and "Steve2" in game_part and "ArchSmall" not in game_part
            and "game-repair Pyrelands --game Steve2" in brief)


def t_a_held_session_never_goes_to_steve():
    """RIMMANDRAKE_REPAIR_GIMMESOMESLACK_FORM_REFUSAL_AT_THE_RUN_SIX: GimmeSomeSlack's visit driver went to a SteveDesktop
    game with its holder session to resume, and detached_helper refused "--resume ... cannot run with --host
    stevedesktop" (2026-12-11). A holder session is a transcript of this machine: a visit on another machine's game
    starts there fresh from the holder's packet (the rotate path), from the tick's placement and from launch_mod alike."""
    row = {"holder": {"action": "resume", "session_id": "sess-1", "why": "resume session sess-1"}}
    kw = MD.placed_kw({}, "Pyrelands", {"session": "sess-1", "reconcile": "r"}, row, {}, capture_launch,
                      game="stevedesktop.b")
    placed = (kw.get("host") == "stevedesktop" and "session" not in kw and kw.get("reconcile") == "r"
              and row["holder"].get("action") == "packet" and "sess-1" in row["holder"].get("why", ""))
    open(T.W["log"], "w").close()
    r = M.launch_mod(T.W["root"], "Pyrelands", 20, "RIMMANDRAKE_DRIVE_PYRELANDS_IN_GAME_ACCEPTANCE_VISIT_TEST",
                     bridge=lambda p, s, game="a": (True, "TAKEABLE  free"), companion=lambda game="a": None,
                     twins=lambda *a: ([], None), game="stevedesktop.b", session="sess-1")
    rows = T.launches()
    argv = json.loads(rows[0]) if r[0] == 0 and len(rows) == 1 else []
    brief = ""
    if argv:
        with open(argv[argv.index("--brief-file") + 1], encoding="utf-8") as f:
            brief = f.read()
    launched = (bool(argv) and "--resume" not in argv and argv[argv.index("--host") + 1] == "stevedesktop"
                and "holder, resumed" not in brief and "sess-1" in brief)
    if not (placed and launched):
        print("     placed %s %s; launch rc %s %s; argv %s" % (placed, row, r[0], (r[1] or "")[:300], argv[-8:]))
    return placed and launched


class Ran:
    def __init__(self, rc, out, err=""):
        self.returncode, self.stdout, self.stderr = rc, out, err


def t_a_steve_lock_is_read_on_steve():
    """bridge_idle for Steve1 asks its lock on SteveDesktop, over its WSL door; FREE is takeable, HELD, his hold and a
    reading that fails are not (could not look is never free)."""
    seen = []

    def runner(answer):
        def run(argv, **kw):
            seen.append(argv)
            return answer
        return run
    was = os.environ.pop("MATURATION_BRIDGE_IDLE", None)
    try:
        free = M.bridge_idle("a visit", game="stevedesktop", runner=runner(Ran(0, json.dumps(
            {"game": "a", "state": "FREE", "line": "Steve1: FREE"}) + "\n")))
        held = M.bridge_idle("a visit", game="stevedesktop.b", runner=runner(Ran(75, json.dumps(
            {"game": "b", "state": "HELD", "line": "Steve2: HELD by RUNNER"}) + "\n")))
        his = M.bridge_idle("a visit", game="stevedesktop", runner=runner(Ran(3, json.dumps(
            {"game": "a", "state": "HIS_HOLD", "pipe_hold": "his walk", "line": "Steve1: his hold"}))))
        blind = M.bridge_idle("a visit", game="stevedesktop", runner=runner(Ran(255, "", "ssh: connect timed out")))
        flight = M.bridge_idle("flyer flight test", game="stevedesktop", runner=runner(Ran(0, "")))
    finally:
        if was is not None:
            os.environ["MATURATION_BRIDGE_IDLE"] = was
    first = " ".join(seen[0][-1:]) if seen else ""
    ok = (free[0] is True and held[0] is False and his[0] is False and blind[0] is False and "timed out" in blind[1]
          and flight[0] is False and len(seen) == 4 and "stevedesktop-wsl" in " ".join(seen[0])
          and "game_lock.py query Steve1 --json" in first and "query Steve2" in " ".join(seen[1]))
    if not ok:
        print("     free %s held %s his %s blind %s flight %s; argv %s" % (free, held, his, blind, flight, seen[:1]))
    return ok


def t_a_run_on_steve_is_named_by_its_steve_game():
    """A live driver started on SteveDesktop holds its game there: its record's host and RM_GAME_INSTANCE name Steve2,
    never this machine's ArchSmall."""
    recs = {"u1": {"host": "stevedesktop", "env": {"RM_GAME_INSTANCE": "b"}},
            "u2": {"host": "stevedesktop", "env": {}},
            "u3": {"env": {"RM_GAME_INSTANCE": "b"}}}
    was = MD.DH.read_record
    MD.DH.read_record = lambda unit, root=None: recs.get(unit)
    try:
        got = [MD.run_game({"unit": u}) for u in ("u1", "u2", "u3")]
    finally:
        MD.DH.read_record = was
    return got == ["stevedesktop.b", "stevedesktop", "b"]


def main():
    env_was = {k: os.environ.get(k) for k in T.ENV_KEYS}
    rec_was = MD.DH.read_record
    try:
        T.setup()
        T.chk(t_a_waiting_visit_drives_a_free_steve_game,
              "a-waiting-visit-drives-a-free-steve-game: ArchBig and ArchSmall are held and Steve1 is free: the tick "
              "launches the visit's driver on Steve1, started on SteveDesktop, and the shipped settings give it both games")
        T.chk(t_steve2_when_steve1_is_driven,
              "steve2-when-steve1-is-driven: ArchBig, ArchSmall and Steve1 are held: the driver goes to Steve2")
        T.chk(t_the_tick_starts_a_steve_holder_from_the_packet,
              "the-tick-starts-a-steve-holder-from-the-packet: with only Steve2 free, the tick places the waiting "
              "holder there, drops its local session and keeps reconciliation")
        T.chk(t_the_host_switch_keeps_drivers_off_steve,
              "the-host-switch-keeps-drivers-off-steve: the host work switch puts SteveDesktop on pipeline work only: no "
              "visit driver goes there, and the wait names Steve1, Steve2 and the switch")
        T.chk(t_a_closed_machine_keeps_drivers_off_steve,
              "a-closed-machine-keeps-drivers-off-steve: the user closed SteveDesktop to new launches: no visit driver "
              "goes there, the wait names Steve1, Steve2 and the hold, and with the hold lifted the tick launches there")
        T.chk(t_the_launch_starts_the_driver_on_its_steve_game,
              "the-launch-starts-the-driver-on-its-steve-game: launch_mod on Steve2 starts the run on SteveDesktop with "
              "RM_GAME_INSTANCE=b, reads Steve2's bridge, repairs nothing here, and briefs Steve2 and its game-repair")
        T.chk(t_a_held_session_never_goes_to_steve,
              "a-held-session-never-goes-to-steve: a visit on a SteveDesktop game with a holder session to resume "
              "starts there fresh from the packet: no --resume beside --host, from the tick and from launch_mod")
        T.chk(t_a_steve_lock_is_read_on_steve,
              "a-steve-lock-is-read-on-steve: Steve1's bridge is read from its lock on SteveDesktop over its WSL door: "
              "FREE is takeable; HELD, his hold, a failed reading and a flyer flight are not")
        T.chk(t_a_run_on_steve_is_named_by_its_steve_game,
              "a-run-on-steve-is-named-by-its-steve-game: a live driver whose record names host SteveDesktop holds "
              "Steve1 or Steve2, never ArchBig or ArchSmall")
    finally:
        T.restore(env_was, rec_was)
    print("%s selftest_drivers_hold_steve_games: %d failed" % ("FAIL" if T.FAILS else "PASS", len(T.FAILS)))
    return 1 if T.FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
