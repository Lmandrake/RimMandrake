#!/usr/bin/env python3
"""bridge_hours: hours at least one game of this machine was held, from the hold history beside each game's driver lock
(driver_lock.py writes one line per take and per release, whichever door made it).

The measure behind the 2026-11-01 FOUNDRY management analysis (removed; git show f5089a41d:design/RimMandrake/foundry_management_analysis_2026-11-01.md): 14.6 h a day in the best v2 week,
2.5 h a day in early v3. It read the ledger's `bridge` events until 2026-12-22: `game_lock.py claim|run` writes none, so
a week of HanSolo runs and walks on ArchBig and ArchSmall read 20 h (BRIDGE_LANE_LOW, incident
ops_watch-20261222081547). A hold is cut at CAP_S so one forgotten lock cannot read as a day of driving. A held lock is
still not proof of driving; this reads the lane's occupancy, nothing finer. Two games held at once count once, so a day
is 24 h at most and the target keeps its meaning.
"""
import calendar
import sys
import time
from pathlib import Path

CAP_S = 6 * 3600


def lock_histories(now, span_s, cap_s=CAP_S):
    """-> ({game: its history rows}, None), or ({}, why) when any game's history cannot be read over the whole span: a
    game left out would read as a game nobody held. The span starts cap_s early, so a hold open at its start counts."""
    rf = str(Path(__file__).resolve().parent.parent / "rimflow")
    if rf not in sys.path:
        sys.path.insert(0, rf)
    import driver_lock
    import game_lock
    out = {}
    for g in game_lock.games():
        name = game_lock.game_names.show(g)
        rows = driver_lock.holds(game_lock.lock_path(g), now - span_s - cap_s, now)
        if rows is None:
            return {}, "%s's cannot be read over the whole window" % name
        out[name] = rows
    return (out, None) if out else ({}, "this machine has no game")


def held_hours(histories, now, span_s, cap_s=CAP_S):
    """-> hours of (now - span_s, now] in which at least one game was held. `histories` holds one list of history rows
    per game, each oldest first (driver_lock.holds). A take during a hold ends that hold and starts the next; a hold
    still open at the end runs to `now`. Pure (tested)."""
    begin, spans = now - span_s, []
    for rows in histories:
        start = None
        for r in rows:
            t = calendar.timegm(time.strptime(r["at"], "%Y-%m-%dT%H:%M:%SZ"))
            if start is not None:
                spans.append((start, min(t, start + cap_s)))
            start = t if r["event"] == "take" else None
        if start is not None:
            spans.append((start, min(now, start + cap_s)))
    total, upto = 0.0, begin
    for a, b in sorted(spans):
        a, b = max(a, upto), min(b, now)
        if b > a:
            total += b - a
            upto = b
    return round(total / 3600.0, 2)
