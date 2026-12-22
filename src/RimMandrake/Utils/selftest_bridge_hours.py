#!/usr/bin/env python3
"""selftest_bridge_hours: the bridge occupancy reading, on hand-made hold histories and on a real lock history written by
driver_lock (a claim that writes no ledger event must count: BRIDGE_LANE_LOW rang falsely on 2026-12-19..22)."""
import datetime as dt
import os
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

os.environ["RM_HOST"] = "archmagi"        # letters a and b read as ArchBig and ArchSmall on any host
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "rimflow"))
import bridge_hours as BH
import driver_lock
import game_lock

NOW = dt.datetime(2026, 11, 1, 12, tzinfo=dt.timezone.utc).timestamp()
FAILS = []


def ev(hours_ago, event):
    t = dt.datetime.fromtimestamp(NOW - hours_ago * 3600, dt.timezone.utc)
    return {"event": event, "at": t.strftime("%Y-%m-%dT%H:%M:%SZ")}


def check(name, got, want):
    if got != want:
        FAILS.append("%s: got %r, want %r" % (name, got, want))


DAY = 86400


def one(*rows):
    return BH.held_hours([list(rows)], NOW, DAY)


check("no game", BH.held_hours([], NOW, DAY), 0.0)
check("no hold", one(), 0.0)
check("one hold", one(ev(5, "take"), ev(3, "release")), 2.0)
check("open hold runs to now", one(ev(2, "take")), 2.0)
check("a hold is capped", one(ev(20, "take"), ev(1, "release")), 6.0)
check("an open hold is capped", one(ev(20, "take")), 6.0)
check("clipped at the window start", one(ev(25, "take"), ev(23, "release")), 1.0)
check("wholly before the window", one(ev(30, "take"), ev(28, "release")), 0.0)
check("take during a hold ends it", one(ev(12, "take"), ev(4, "take"), ev(2, "release")), 8.0)
check("stray release", one(ev(5, "release")), 0.0)
check("two games held at once count once", BH.held_hours(
    [[ev(5, "take"), ev(3, "release")], [ev(4, "take"), ev(2, "release")]], NOW, DAY), 3.0)
check("a hold inside the other game's hold adds nothing", BH.held_hours(
    [[ev(6, "take"), ev(1, "release")], [ev(4, "take"), ev(3, "release")]], NOW, DAY), 5.0)
check("two games held apart both count", BH.held_hours(
    [[ev(9, "take"), ev(8, "release")], [ev(4, "take"), ev(2, "release")]], NOW, DAY), 3.0)

tmp = Path(tempfile.mkdtemp(prefix="selftest_bridge_hours_"))
paths = {"a": str(tmp / "a.json"), "b": str(tmp / "b.json")}


def write(g, *rows):
    for hours_ago, event in rows:
        with patch.object(driver_lock, "_now", lambda: ev(hours_ago, event)["at"]):
            driver_lock._history(paths[g], event, {"seat": "BENCH"})


def histories(span=DAY):
    with patch.object(game_lock, "games", lambda: ["a", "b"]), patch.object(game_lock, "lock_path", paths.get):
        return BH.lock_histories(NOW, span)


write("a", (40, "take"), (39, "release"), (26, "take"), (22, "release"))
rows, why = histories()
check("a game with no history leaves the reading unread", (rows, bool(why) and "ArchSmall" in why), ({}, True))
write("b", (40, "take"), (39, "release"), (5, "take"), (3, "release"))
rows, why = histories()
check("both games are read by name", (sorted(rows), why), (["ArchBig", "ArchSmall"], None))
check("claims that wrote no ledger event count, a hold open at the window start too",
      BH.held_hours(rows.values(), NOW, DAY), 4.0)
rows, why = histories(7 * DAY)
check("a history younger than the window is unread, never a low count", (rows, bool(why)), ({}, True))

print("selftest_bridge_hours: %s" % ("FAIL " + "; ".join(FAILS) if FAILS else "OK"))
sys.exit(1 if FAILS else 0)
