#!/usr/bin/env python3
"""The harm: an in-game run that ended with no record because every game was held is a system failure, and its mod
goes on. left_open_continue.no_game read "no take row in the run's life" as "the game was free", so a game held from
before the launch to after the end (no row in that span) read free, the run read as a run that had a game and wasted
it, and the tick STOPPED the mod (Pyrelands, 2026-12-14 8:52 AM PST: ArchSmall held since 5:27 AM).
PASS reading: a game held at the launch by another holder is not free for the run; the run "took no game in its life".
FAIL reading: such a run reads "was free at its launch". A game that truly was free keeps the guard; a hold that cannot
be read keeps the guard and says so."""
import os
import sys
import tempfile
import json

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import left_open_continue as LOC  # noqa: E402
import driver_lock as DL  # noqa: E402

FAILS = []


def check(ok, name):
    print(("ok   " if ok else "FAIL ") + name)
    if not ok:
        FAILS.append(name)


REC = {"unit": "rm-visit", "item": "RIMMANDRAKE_DRIVE_PYRELANDS_IN_GAME_VISIT_SIX_RUN_THREE", "at": 1000.0,
       "ended": 2000.0, "continue_games_free": ["ArchSmall"], "env": {"RM_GAME_INSTANCE": "b"}}
TAKE = {"event": "take", "at": "2026-12-14T13:27:02Z", "seat": "BENCH", "purpose": "another run's rehearsal",
        "role_unit": "rm-other"}
orig = LOC.in_game_run
LOC.in_game_run = lambda rec: True
try:
    no_rows = lambda rec, since, until: {"ArchSmall": []}
    why, reading = LOC.no_game(REC, 2000.0, {"holds": no_rows, "held_at": lambda rec, g, t: TAKE if t == REC["at"] else None})
    check(bool(why) and "held at its launch" in why and reading is None,
          "held-before-launch: the run took no game in its life (%s | %s)" % (why, reading))
    why, reading = LOC.no_game(REC, 2000.0, {"holds": no_rows, "held_at": lambda rec, g, t: None})
    check(why is None and "was free at its launch" in (reading or ""),
          "truly-free: the guard stands (%s | %s)" % (why, reading))

    def cannot(rec, g, t):
        raise ValueError("no history")
    why, reading = LOC.no_game(REC, 2000.0, {"holds": no_rows, "held_at": cannot})
    check(why is None and "could not be read" in (reading or ""),
          "unread-hold: the guard stands and says could not be read (%s | %s)" % (why, reading))
    taken = lambda rec, since, until: {"ArchSmall": [dict(TAKE, at="2026-12-14T16:40:00Z")]}
    why, reading = LOC.no_game(REC, 2000.0, {"holds": taken, "held_at": cannot})
    check(bool(why) and "was taken at" in why, "taken-in-life: unchanged (%s)" % why)
finally:
    LOC.in_game_run = orig

with tempfile.TemporaryDirectory() as tmp:
    path = os.path.join(tmp, "DRIVER_LOCK.json")
    rows = [{"event": "take", "at": "2026-12-14T10:00:00Z", "seat": "A"},
            {"event": "release", "at": "2026-12-14T11:00:00Z", "seat": "A"},
            {"event": "take", "at": "2026-12-14T13:27:02Z", "seat": "B"}]
    with open(path + DL.HISTORY_SUFFIX, "w") as f:
        f.write("".join(json.dumps(r) + "\n" for r in rows))
    import calendar, time
    ep = lambda s: calendar.timegm(time.strptime(s, "%Y-%m-%dT%H:%M:%SZ"))
    check((DL.held_at(path, ep("2026-12-14T16:37:00Z")) or {}).get("seat") == "B", "held_at: a hold from before stands")
    check(DL.held_at(path, ep("2026-12-14T12:00:00Z")) is None, "held_at: after a release the game is free")
    check((DL.held_at(path, ep("2026-12-14T10:30:00Z")) or {}).get("seat") == "A", "held_at: the first hold")
    for bad, name in ((ep("2026-12-14T09:00:00Z"), "before the history begins"),):
        try:
            DL.held_at(path, bad)
            check(False, "held_at: %s is unknown, not free" % name)
        except ValueError:
            check(True, "held_at: %s is unknown, not free" % name)
    try:
        DL.held_at(os.path.join(tmp, "none.json"), 1.0)
        check(False, "held_at: no history is unknown, not free")
    except ValueError:
        check(True, "held_at: no history is unknown, not free")

print("%d failed" % len(FAILS) if FAILS else "ALL PASS")
sys.exit(1 if FAILS else 0)
