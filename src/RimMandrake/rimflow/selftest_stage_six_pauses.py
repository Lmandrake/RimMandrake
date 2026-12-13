#!/usr/bin/env python3
"""selftest_stage_six_pauses.py -- the promises of design/specs/2026-12-13-stage-six-pauses-records-decide/boundary.md,
by name.

Line RIMMANDRAKE_LET_TICK_RESOLVE_STAGE_SIX_PAUSES_RECORDS_DECIDE. The fixtures are the records of 2026-12-13: the
ledger events of Pyrelands' two road-back runs under RIMMANDRAKE_DRIVE_PYRELANDS_IN_GAME_VISIT_ONE_RUN_TWO (a bridge
taken at 04:20Z and released at 06:21Z by ...1797134987; a verify pass and a close by ...1797181473), and LeaningScrub's
stopped driver ...1797158619 (a bridge taken at 10:45Z, no release, its item open). The pipe_off case is SteveDesktop's
store on that day: his 2026-12-02 mirror of the LeaningScrub hold (ct_000031) stood there, lifted on Archmagi
(ct_000887, 2026-12-09).

Fixtures only: a temp ledger, a temp control store and copy, stand-in bridge readings; no real unit, game or lock.

    python3 src/RimMandrake/rimflow/selftest_stage_six_pauses.py      exit 0: every check passes
"""
import atexit
import json
import os
import shutil
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.dont_write_bytecode = True
ROOT = tempfile.mkdtemp(prefix="stage_six_pauses_")
atexit.register(shutil.rmtree, ROOT, True)
os.environ.update(RM_HOST="archmagi", RM_CONTROL_DB=os.path.join(ROOT, "control.db"), RM_MATURATION_DISPATCH_DIR=os.path.join(ROOT, "state"),
                  RM_RUN_VOIDS_FILE=os.path.join(ROOT, "voids.json"))
os.environ.pop("RM_CONTROL_SNAPSHOT", None)
import selftest_maturation as SM                # noqa: E402
import selftest_maturation_dispatch as SD       # noqa: E402
import control as C                             # noqa: E402
import maturation as M                          # noqa: E402
import maturation_dispatch as MD                # noqa: E402
import report_cards as RC                       # noqa: E402
import tick_scope as TS                         # noqa: E402

C.init(os.environ["RM_CONTROL_DB"])
SM.isolate(ROOT)
FAILS = []
P = "Pyrelands"
ITEM = "RIMMANDRAKE_DRIVE_PYRELANDS_IN_GAME_VISIT_ONE_RUN_TWO"
U1 = "rm-detached-bench-rimmandrake-drive-pyrelands-in-game-visi-1797134987"
U2 = "rm-detached-bench-rimmandrake-drive-pyrelands-in-game-visi-1797181473"
LS_ITEM = "RIMMANDRAKE_DRIVE_LEANINGSCRUB_IN_GAME_ACCEPTANCE_VISIT_ONE"
U3 = "rm-detached-bench-rimmandrake-drive-leaningscrub-in-game-a-1797158619"
RUNS = {U1: {"item": ITEM, "at": 1797134987.2993395}, U2: {"item": ITEM, "at": 1797181473.2634687},
        U3: {"item": LS_ITEM, "at": 1797158619.654165}}
# the ledger lines of 2026-12-13 (BENCH.jsonl on origin/main), fields the readers do not use left out
EVENTS = [
    {"seat": "CONDUCTOR", "event": "bridge", "state": "taken", "why": "delegated: bridge idle (free)",
     "purpose": "Pyrelands Test Pilot sitting on " + ITEM, "role_unit": U1, "ts": "2026-12-13T04:20:19Z",
     "tsn": 1797135619933850509},
    {"seat": "CONDUCTOR", "event": "bridge", "state": "released", "role_unit": U1, "ts": "2026-12-13T06:21:36Z",
     "tsn": 1797142896375601373},
    {"seat": "CONDUCTOR", "event": "bridge", "state": "taken", "host": "stevedesktop",
     "why": "delegated: bridge idle (free)", "purpose": "LeaningScrub in-game acceptance visit 1", "role_unit": U3,
     "ts": "2026-12-13T10:45:48Z", "tsn": 1797158748031368233},
    {"seat": "CONDUCTOR", "event": "verify", "id": ITEM, "result": "pass", "config": "close", "sha": "9fe5b1797b3e",
     "role_unit": U2, "ts": "2026-12-13T17:59:42Z", "tsn": 1797184782846704669},
    {"seat": "CONDUCTOR", "event": "close", "id": ITEM, "sha": "9fe5b1797b3e", "role_unit": U2,
     "noRemainder": "the live runs are owed by the UNRUN rows in unrun.jsonl, which the next live pass reads",
     "ts": "2026-12-13T17:59:50Z", "tsn": 1797184790217322884},
]


def check(cond, what):
    print(("PASS " if cond else "FAIL ") + what)
    if not cond:
        FAILS.append(what)


def ledger(events, name="today"):
    root = os.path.join(ROOT, name)
    d = os.path.join(root, "infrastructure", "state", "ledger", "events")
    os.makedirs(d, exist_ok=True)
    with open(os.path.join(d, "BENCH.jsonl"), "w", encoding="utf-8") as f:
        f.write("".join(json.dumps(e) + "\n" for e in events))
    return root


def facts(**kw):
    """Pyrelands visit 2 at 10:54 AM PST 2026-12-13: nothing live, no SUMMARY.md, the two road-back runs in it."""
    f = {"mod": P, "version": "0.3.0", "visit": 2, "stage": "in_game", "owed": "no exit block",
         "exit": {"state": "no_exit_block", "no_summary": True, "record": "design/concepts/Pyrelands/version/in_game/visit_2"},
         "live_units": [], "ingame_live": [], "ingame_games": {}, "ingame_runs": [U1, U2], "to_run": ["sc_burn_line_walks"],
         "open_set": {}, "box_runs": {}, "run_tokens": {}, "killed": {}}
    f.update(kw)
    return f


def cfg(**kw):
    c = dict(SD.load_cfg(), advancing=[P], ingame_enabled=True, max_live=4, game_instances=["a", "b"], host_games=[],
             ingame_cap_tokens=1000000)
    c.update(kw)
    return c


def free(purpose, game="a"):
    return True, "free (stand-in)"


def decide(f, c=None):
    s, row, puts = {}, {"mod": P}, []

    def put(d, why, need=None):
        row["decision"], row["why"], row["need"] = d, why, need
        puts.append(d)
    go = MD.decide_ingame(c or cfg(), s, f, row, put, 1797186000.0, (True, "test account"), 0, [], free, ([], 0), {})
    return go, row


def t_the_ledger_reader_reads_bridge_and_verify():
    root = ledger(EVENTS)
    got = M.ledger_hand_runs(root, RUNS)
    check(isinstance(got, dict) and got.get(U1, {}).get("settled") is True and got.get(U2, {}).get("settled") is True,
          "the-ledger-reader-reads-bridge-and-verify: both Pyrelands runs are settled by today's records (%s)" % got)
    w3 = (got or {}).get(U3) or {}
    check(w3.get("settled") is False and "bridge" in (w3.get("why") or ""),
          "the-ledger-reader-reads-bridge-and-verify: LeaningScrub's stopped driver kept a bridge with no release (%s)"
          % w3)
    with TS.scope(kept_dir=os.path.join(ROOT, "kept")):
        scoped = M.ledger_hand_runs(root, RUNS)
    check(scoped == got, "the-ledger-reader-reads-bridge-and-verify: the tick's index gives the line scan's answer "
          "(%s vs %s)" % (scoped, got))


def t_an_unread_ledger_pauses():
    got = M.ledger_hand_runs(os.path.join(ROOT, "no_ledger_here"), RUNS)
    check(got is None, "an-unread-ledger-pauses: a missing ledger folder reads None, never settled (%s)" % got)
    bad = os.path.join(ROOT, "bad_utf8")
    bad_d = os.path.join(bad, "infrastructure", "state", "ledger", "events")
    os.makedirs(bad_d, exist_ok=True)
    with open(os.path.join(bad_d, "BENCH.jsonl"), "wb") as f:
        f.write(b"\xff\xfe\n")
    check(M.ledger_hand_runs(bad, RUNS) is None,
          "an-unread-ledger-pauses: a shard that cannot be decoded reads None, never settled")
    with TS.scope(kept_dir=os.path.join(ROOT, "kept_bad")):
        check(M.ledger_hand_runs(bad, RUNS) is None,
              "an-unread-ledger-pauses: inside a tick scope, an undecodable shard still reads None")
    go, row = decide(facts(hand_reads=None))
    check(go is False and row.get("decision") == "hand_run_seen" and row.get("need"),
          "an-unread-ledger-pauses: the visit pauses at hand_run_seen with its Needs Conductor line (%s)"
          % row.get("decision"))


def t_a_settled_hand_run_launches_the_owed_pass():
    reads = M.ledger_hand_runs(ledger(EVENTS), RUNS)
    go, row = decide(facts(hand_reads=reads))
    check(row.get("decision") != "hand_run_seen" and go is True and row.get("decision") == "launch",
          "a-settled-hand-run-launches-the-owed-pass: Pyrelands visit 2 launches its owed driver (got %s: %s)"
          % (row.get("decision"), row.get("why")))
    check(sorted(row.get("hand_settled") or []) == sorted([U1, U2]),
          "a-settled-hand-run-launches-the-owed-pass: the row names the settled runs (%s)" % row.get("hand_settled"))


def t_a_hand_run_that_kept_a_game_pauses():
    ev = [e for e in EVENTS if e.get("state") != "released"]
    reads = M.ledger_hand_runs(ledger(ev, "kept_game"), RUNS)
    go, row = decide(facts(hand_reads=reads))
    check(go is False and row.get("decision") == "hand_run_seen" and U1 in (row.get("why") or "")
          and U2 not in (row.get("why") or "") and "release" in (row.get("need") or ""),
          "a-hand-run-that-kept-a-game-pauses: the run that took ArchBig with no release pauses the visit, named "
          "alone, its reason said (%s | %s)" % (row.get("why"), row.get("need")))


def t_a_hand_run_whose_item_is_open_pauses():
    reopen = {"seat": "CONDUCTOR", "event": "live", "id": ITEM, "result": "broken",
              "ts": "2026-12-13T18:05:00Z", "tsn": 1797185100000000000}
    for name, ev in (("no_close", [e for e in EVENTS if e["event"] != "close"]),
                     ("no_verify", [e for e in EVENTS if e["event"] != "verify"]),
                     ("failed_verify", [dict(e, result="fail") if e["event"] == "verify" else e for e in EVENTS]),
                     ("dropped", [dict(e, event="drop") if e["event"] == "close" else e for e in EVENTS]),
                     ("superseded", [dict(e, event="supersede") if e["event"] == "close" else e for e in EVENTS]),
                     ("reopened", list(EVENTS) + [reopen]),
                     ("closed_before", [dict(e, tsn=1797100000000000000) if e["event"] in ("close", "verify") else e
                                        for e in EVENTS])):
        reads = M.ledger_hand_runs(ledger(ev, name), RUNS)
        go, row = decide(facts(hand_reads=reads))
        check(go is False and row.get("decision") == "hand_run_seen" and ITEM in (row.get("need") or ""),
              "a-hand-run-whose-item-is-open-pauses (%s): the visit pauses and the line names the item (%s)"
              % (name, row.get("need")))


def t_one_driver_stays():
    reads = M.ledger_hand_runs(ledger(EVENTS), RUNS)
    go, row = decide(facts(hand_reads=reads, live_units=[U2], ingame_live=[U2], ingame_games={U2: "a"}))
    check(row.get("decision") == "live" and not row.get("hand_settled"),
          "one-driver-stays: a live hand run reads live; a settled reading never launches beside it (%s)"
          % row.get("decision"))


def _snapshot(switches, owner_holds=None, age=0):
    copy = os.path.join(ROOT, "snapshot.json")
    now = time.time()
    doc = {"schema": 1, "rev": 992, "sent_at": now - age, "sent_at_utc": "x", "source_host": "Archmagi",
           "settings": {}, "owner_holds": owner_holds or {}, "advancing": [], "all_switches": [], "last_act_at": now,
           "mod_switches": {}, "switches": switches}
    with open(copy, "w", encoding="utf-8") as f:
        json.dump(doc, f)
    return copy


def t_pipe_off_reads_the_copy_on_steve():
    said = "And stop the new biome mods work. Only Pyrelands as a biome mod right now."
    C.hold_owner("LeaningScrub", said, date="2026-11-16")      # SteveDesktop's 2026-12-02 mirror (ct_000031)
    C.switch("item:LOCAL_STOPPED_ITEM", True, "stopped (at_easy_spot): local run")
    before = RC.pipe_off("LeaningScrub", "in_game")
    check(bool(before and before.get("owner")), "pipe-off-reads-the-copy-on-steve: on Archmagi the store's hold "
          "binds, as before (%s)" % before)
    old = os.environ.get("RM_CONTROL_SNAPSHOT")
    os.environ["RM_CONTROL_SNAPSHOT"] = _snapshot([])
    try:
        got = RC.pipe_off("LeaningScrub", "in_game")
        check(got is None, "pipe-off-reads-the-copy-on-steve: a hold kept only in SteveDesktop's store blocks "
              "nothing (got %s)" % got)
        w = RC.ticket_switch(LS_ITEM, "LeaningScrub")
        check(w is None, "pipe-off-reads-the-copy-on-steve: the continuation's switch wait reads no hold (got %s)" % w)
        got = RC.pipe_off("Anything", "in_game", item="LOCAL_STOPPED_ITEM")
        check(bool(got) and not got.get("owner"), "pipe-off-reads-the-copy-on-steve: the local store's own item "
              "stop still binds (%s)" % got)
        allowed = {"date": "2026-11-16", "said": "implement the thing"}
        os.environ["RM_CONTROL_SNAPSHOT"] = _snapshot(
            [{"scope": "mod:Cauldron", "layer": "owner", "why": "his hold", "said": "stop Cauldron",
              "date": "2026-11-16", "until": None, "act": "ct_000001", "at_pacific": "x"}],
            {"Cauldron": {"mod": "Cauldron", "date": "2026-11-16", "said": "stop Cauldron", "store": True,
                          "design_allowed": allowed}})
        got = RC.pipe_off("Cauldron", "in_game") or {}
        check(got.get("owner") is True and "stop Cauldron" in (got.get("why") or "")
              and got.get("design_allowed") == allowed,
              "pipe-off-reads-the-copy-on-steve: his hold in the copy blocks, with his design words (%s)" % got)
        os.environ["RM_CONTROL_SNAPSHOT"] = _snapshot([], age=86400)
        got = RC.pipe_off("LeaningScrub", "in_game")
        check(RC._is_blind(got), "pipe-off-reads-the-copy-on-steve: a stale copy is could-not-look, never 'no switch' "
              "(%s)" % got)
        w = RC.ticket_switch(LS_ITEM, "LeaningScrub")
        check(isinstance(w, str) and w.startswith("Launch waits") and w == RC.ticket_switch(LS_ITEM, "LeaningScrub"),
              "pipe-off-reads-the-copy-on-steve: on a stale copy the continuation waits, one fixed line (%s)" % w)
    finally:
        if old is None:
            os.environ.pop("RM_CONTROL_SNAPSHOT", None)
        else:
            os.environ["RM_CONTROL_SNAPSHOT"] = old


def t_a_hand_launch_places_like_the_tick():
    seen = []

    def busy_a(purpose, game="a"):
        seen.append(game)
        return (False, "held by BENCH (stand-in)") if game == "a" else (True, "free (stand-in)")
    c = cfg(game_instances=["a", "b"], host_games=["stevedesktop", "stevedesktop.b"])
    real_switch = MD.host_switch_refusal
    MD.host_switch_refusal = lambda g: None         # SteveDesktop open to drivers (the stand-in)
    try:
        _places(c, seen, busy_a)
        MD.host_switch_refusal = lambda g: "closed for its disk (stand-in)" if g == "stevedesktop" else None
        game, whys = MD.hand_place(c, P, 2, facts(), bridge=lambda p, game="a": (game == "stevedesktop", "x"))
        check(game is None and any("closed for its disk" in w for w in whys),
              "a-hand-launch-places-like-the-tick: a machine closed to drivers is never picked (%s, %s)" % (game, whys))
    finally:
        MD.host_switch_refusal = real_switch


def _places(c, seen, busy_a):
    game, whys = MD.hand_place(c, P, 2, facts(), bridge=busy_a)
    check(game == "b" and seen[:2] == ["a", "b"] and any("held by BENCH" in w for w in whys),
          "a-hand-launch-places-like-the-tick: ArchBig held, the launch takes ArchSmall and says why not ArchBig "
          "(%s, %s)" % (game, whys))
    seen.clear()

    def steve_only(purpose, game="a"):
        seen.append(game)
        return (True, "free (stand-in)") if game.startswith("stevedesktop") else (False, "held (stand-in)")
    game, whys = MD.hand_place(c, P, 2, facts(), bridge=steve_only)
    check(game == "stevedesktop", "a-hand-launch-places-like-the-tick: with both Arch games held it takes Steve1, "
          "a game the tick's placement knows (%s, read %s)" % (game, seen))
    game, whys = MD.hand_place(c, P, 2, facts(), bridge=lambda p, game="a": (False, "held (stand-in)"))
    check(game is None and len(whys) == 4, "a-hand-launch-places-like-the-tick: no free game: none, with one reason "
          "per game (%s)" % whys)
    seen.clear()
    game, whys = MD.hand_place(c, P, 2, facts(), bridge=busy_a, only_game="stevedesktop.b")
    check(game == "stevedesktop.b" and seen == ["stevedesktop.b"],
          "a-hand-launch-places-like-the-tick: --game names one game and reads only that one (%s, read %s, %s)"
          % (game, seen, whys))
    seen.clear()
    game, whys = MD.hand_place(c, P, 2, facts(full_list=["sc_burn_line_walks"]), bridge=busy_a)
    check(game is None and seen == ["a"] and len(whys) == 4 and sum("full list" in w for w in whys) == 3,
          "a-hand-launch-places-like-the-tick: a full-list-only visit reads game a only and excludes the rest "
          "(%s, read %s, %s)" % (game, seen, whys))


def t_the_launch_command_takes_the_placed_game():
    """a-hand-launch-places-like-the-tick, the command: `maturation.py launch Pyrelands` at in-game acceptance hands
    launch_mod the game hand_place picked; with none free it refuses with the wait mark and launches nothing."""
    got, real = {}, {k: getattr(M, k) for k in ("load", "ingame_facts", "launch_mod")}
    M.load = lambda root, mod: {"stage": "in_game"}
    M.ingame_facts = lambda root, mod, **k: facts()
    M.launch_mod = lambda root, mod, cap, item, **kw: (got.update(kw, mod=mod) or (0, "LAUNCHED (stand-in)", "u"))
    real_place = MD.hand_place
    try:
        MD.hand_place = lambda c, mod, n, f, bridge=None, only_game=None: (
            (only_game or "stevedesktop"), [])
        rc = M.main(["launch", P, "--budget-usd", "5", "--item", ITEM])
        check(rc == 0 and got.get("game") == "stevedesktop",
              "a-hand-launch-places-like-the-tick: the command launches on the placed game (rc %s, %s)" % (rc, got))
        got.clear()
        rc = M.main(["launch", P, "--budget-usd", "5", "--item", ITEM, "--game", "Steve2"])
        check(rc == 0 and got.get("game") == "stevedesktop.b",
              "a-hand-launch-places-like-the-tick: --game Steve2 reaches the launch as its key (%s)" % got)
        got.clear()
        MD.hand_place = lambda c, mod, n, f, bridge=None, only_game=None: (None, ["ArchBig: held (stand-in)"])
        rc = M.main(["launch", P, "--budget-usd", "5", "--item", ITEM])
        check(rc == 2 and not got, "a-hand-launch-places-like-the-tick: no free game refuses and launches nothing")
        game, why = M.hand_game(ROOT, P, place=lambda *a, **k: (None, ["ArchBig: held (stand-in)"]))
        check(game is None and why.startswith(M.WAIT_MARK) and "ArchBig: held" in why,
              "a-hand-launch-places-like-the-tick: the refusal is a wait and names each game's reason (%s)" % why)
    finally:
        MD.hand_place = real_place
        for k, v in real.items():
            setattr(M, k, v)


def main():
    for t in (t_the_ledger_reader_reads_bridge_and_verify, t_an_unread_ledger_pauses,
              t_a_settled_hand_run_launches_the_owed_pass, t_a_hand_run_that_kept_a_game_pauses,
              t_a_hand_run_whose_item_is_open_pauses, t_one_driver_stays, t_pipe_off_reads_the_copy_on_steve,
              t_a_hand_launch_places_like_the_tick, t_the_launch_command_takes_the_placed_game):
        try:
            t()
        except Exception as e:  # noqa: BLE001 - a raise is that promise's FAIL, the others still run
            check(False, "%s raised %s: %s" % (t.__name__, type(e).__name__, e))
    print("%d failed" % len(FAILS) if FAILS else "ALL PASS")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
