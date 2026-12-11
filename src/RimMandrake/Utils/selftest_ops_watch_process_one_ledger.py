#!/usr/bin/env python3
"""The process family reads the ledger the pass already holds (design/specs/2026-12-11-waste-reads/ops_watch.md,
duplicate-decider: c_flow read the dispatch clone's origin/main and c_process the bench clone's working tree, 112,288
and 112,295 events in one pass).

  shared   a pass that measured flow (ctx["events"]) gives c_process those events: its bridge hours are read from them and
           the ledger is not read a second time;
  alone    a pass without flow reads the ledger itself, as before, and the hours are the same for the same events;
  failed   a ledger that cannot be read leaves the two bridge readings UNMEASURED with the cause, and the commit shares stay.
Fixture-only: a stub git window, a counted ledger reader."""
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
import ops_ledger  # noqa: E402

FAILS = []
NOW = float(int(time.time()))


def check(name, cond, detail=""):
    print(("PASS " if cond else "FAIL ") + name + ("" if cond else "  -- %s" % (detail,)))
    if not cond:
        FAILS.append(name)


def bridge(hours_ago, state):
    return {"event": "bridge", "state": state, "seat": "BENCH", "ts": OW.iso(NOW - hours_ago * 3600)}


# one hold of 2 h that ended 3 h ago, and one of 1 h that ended 1 h ago
EVENTS = [bridge(5, "taken"), bridge(3, "released"), bridge(2, "taken"), bridge(1, "released")]
RULES = {"process_regex": "^design/"}
reads = []


class FakeModel:
    @staticmethod
    def read_clone(path):
        reads.append(path)
        if FakeModel.fail:
            raise OSError("ledger shard unreadable")
        return list(EVENTS)
    fail = False


def process(ctx):
    del reads[:]
    with patch.object(OW, "git_window", lambda since, rx, now=None: [[NOW - 60, 2, True]]), \
            patch.object(ops_ledger, "_model", lambda: FakeModel):
        return OW.c_process(NOW, RULES, ctx)


alone = process({})
check("alone: the pass reads the ledger once itself", len(reads) == 1, reads)
check("alone: bridge hours are 3 over 24 h", alone["process.bridge_h_24h"]["v"] == 3.0 and alone["process.bridge_h_7d"]["v"] == 3.0, alone)

shared = process({"events": list(EVENTS)})
check("shared: the pass's own events are used and no ledger is read", reads == [], reads)
check("shared: the readings are the same as when it reads itself",
      {k: v["v"] for k, v in shared.items()} == {k: v["v"] for k, v in alone.items()}, (shared, alone))

empty = process({"events": []})
check("shared empty: no ledger reread and zero bridge hours",
      not reads and empty["process.bridge_h_24h"]["v"] == empty["process.bridge_h_7d"]["v"] == 0, (reads, empty))

FakeModel.fail = True
failed = process({})
check("failed: an unreadable ledger leaves the bridge hours UNMEASURED with the cause",
      failed["process.bridge_h_24h"]["m"] == "UNMEASURED" and "unreadable" in failed["process.bridge_h_24h"]["why"]
      and failed["process.share_24h"]["m"] == "MEASURED", failed)
FakeModel.fail = False

# the whole pass: flow, then process, in one run: the ledger is read by flow only
OW.COLLECTORS["flow"] = lambda now, rules, ctx: (ctx.update(events=list(EVENTS)) or {"flow.stub": OW.M(1, "n")})
del reads[:]
with patch.object(OW, "git_window", lambda since, rx, now=None: [[NOW - 60, 2, True]]), patch.object(ops_ledger, "_model", lambda: FakeModel):
    dg = OW.run(now=NOW, rules=dict(RULES, series_days=8, targets=[], alarm={"clone": "x", "parent": "y"}),
                families=["flow", "process"], compose=True)
check("run: a flow-then-process pass reads no ledger for process", reads == [], reads)
print("\n%d failed" % len(FAILS))
sys.exit(1 if FAILS else 0)
