#!/usr/bin/env python3
"""The process family reads no ledger (design/specs/2026-12-11-waste-reads/ops_watch.md, duplicate-decider: it read a second
copy of 112,295 events a pass). Its bridge hours come from the hold history beside each game's driver lock, which every
door writes; the ledger's bridge events miss a `game_lock.py claim` (incident ops_watch-20261222081547).

  history  the bridge hours are read from the hold histories, by game, and a week over the BRIDGE_LANE_LOW line raises
           no flag while a week under it does;
  failed   a history that cannot be read leaves the two bridge readings UNMEASURED with the cause, and the commit shares stay;
  run      a flow-then-process pass reads no ledger for process.
Fixture-only: a stub git window, stub hold histories, a counted ledger reader."""
import json
import os
import sys
import tempfile
import time
from pathlib import Path
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE / "ops_core"))
TMP = Path(tempfile.mkdtemp(prefix="selftest_ops_watch_process_one_ledger_"))
os.environ["RM_OPS_WATCH_DIR"] = str(TMP / "ops")
os.environ.pop("METRONOME_DEADLINE", None)
(TMP / "ops").mkdir()
import ops_watch as OW  # noqa: E402
import bridge_hours  # noqa: E402
import ops_ledger  # noqa: E402

FAILS = []
NOW = float(int(time.time()))


def check(name, cond, detail=""):
    print(("PASS " if cond else "FAIL ") + name + ("" if cond else "  -- %s" % (detail,)))
    if not cond:
        FAILS.append(name)


def row(hours_ago, event):
    return {"event": event, "at": OW.iso(NOW - hours_ago * 3600)}


# ArchBig: one hold of 2 h that ended 3 h ago; ArchSmall: one of 1 h that ended 1 h ago
ROWS = {"ArchBig": [row(5, "take"), row(3, "release")], "ArchSmall": [row(2, "take"), row(1, "release")]}
BUSY = {"ArchBig": [r for d in range(7) for r in (row(24 * (7 - d) - 1, "take"), row(24 * (7 - d) - 6, "release"))],
        "ArchSmall": [r for d in range(7) for r in (row(24 * (7 - d) - 8, "take"), row(24 * (7 - d) - 13, "release"))]}
RULES = {"process_regex": "^design/"}
TARGETS = json.loads((HERE.parent / "rimflow/fixtures/settings/Utils/ops_watch_rules.json").read_text())
reads, calls = [], []


class FakeModel:
    @staticmethod
    def read_clone(path):
        reads.append(path)
        return []


def process(got):
    """c_process over the histories `got` (a pair as bridge_hours.lock_histories gives, or an exception to raise)."""
    def histories(now, span_s):
        calls.append((now, span_s))
        if isinstance(got, Exception):
            raise got
        return got
    del reads[:], calls[:]
    with patch.object(OW, "git_window", lambda since, rx, now=None: [[NOW - 60, 2, True]]), \
            patch.object(ops_ledger, "_model", lambda: FakeModel), patch.object(bridge_hours, "lock_histories", histories):
        return OW.c_process(NOW, RULES, {})


def low(points):
    return [f for f in OW.andon(points, {}, {}, TARGETS, NOW) if f.get("tag") == "BRIDGE_LANE_LOW"]


quiet = process((ROWS, None))
check("history: no ledger is read", reads == [], reads)
check("history: lock_histories is asked for the 7-day window at NOW", calls == [(NOW, 7 * 86400)], calls)
check("history: bridge hours are 3 over 24 h, by game 2 and 1",
      quiet["process.bridge_h_24h"]["v"] == quiet["process.bridge_h_7d"]["v"] == 3.0
      and quiet["process.bridge_h_24h"]["x"]["by_game"] == {"ArchBig": 2.0, "ArchSmall": 1.0}, quiet)
check("history: a week under the line raises BRIDGE_LANE_LOW", len(low(quiet)) == 1, low(quiet))
busy = process((BUSY, None))
check("history: 10 h a day over two games reads 10 h in 24 h and 70 h in 7 d and raises no flag",
      busy["process.bridge_h_24h"]["v"] == 10.0 and busy["process.bridge_h_7d"]["v"] == 70.0 and not low(busy),
      (busy, low(busy)))

for name, got in (("unread", ({}, "ArchSmall's cannot be read")), ("raises", OSError("ArchSmall lock path"))):
    failed = process(got)
    check("failed (%s): the bridge hours read UNMEASURED with the cause and the shares stay" % name,
          all(failed["process." + k]["m"] == "UNMEASURED" and "ArchSmall" in failed["process." + k]["why"]
              for k in ("bridge_h_24h", "bridge_h_7d")) and failed["process.share_24h"]["m"] == "MEASURED", failed)

# the whole pass: flow, then process, in one run: the ledger is read by flow only
OW.COLLECTORS["flow"] = lambda now, rules, ctx: (ctx.update(events=[]) or {"flow.stub": OW.M(1, "n")})
del reads[:]
with patch.object(OW, "git_window", lambda since, rx, now=None: [[NOW - 60, 2, True]]), patch.object(ops_ledger, "_model", lambda: FakeModel), \
        patch.object(bridge_hours, "lock_histories", lambda now, span_s: (ROWS, None)):
    dg = OW.run(now=NOW, rules=dict(RULES, series_days=8, targets=[], alarm={"clone": "x", "parent": "y"}),
                families=["flow", "process"], compose=True)
check("run: a flow-then-process pass reads no ledger for process", reads == [], reads)
st = json.loads((TMP / "ops" / "status.json").read_text())["points"]
check("run: process records the bridge hours from lock histories even when flow sets ctx['events']",
      all(st["process." + k].get("m") == "MEASURED" and st["process." + k].get("v") == 3.0
          for k in ("bridge_h_24h", "bridge_h_7d")),
      {k: st.get("process." + k) for k in ("bridge_h_24h", "bridge_h_7d")})
print("\n%d failed" % len(FAILS))
sys.exit(1 if FAILS else 0)
