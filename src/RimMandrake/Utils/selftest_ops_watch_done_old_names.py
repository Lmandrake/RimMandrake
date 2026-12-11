#!/usr/bin/env python3
"""done_jobs does not stat the old done records again every pass (design/specs/2026-12-11-waste-reads/ops_watch.md:
1,966 files to find 209 records in the 7 d window, 3.0 s of wall on /mnt/d a pass).

A done record's mtime is never before its `finished` time, so a record seen older than the window (since - one day) can
only be older still: its name is kept (done_old_cache.json) and the next pass skips it without a stat.
  same     the records returned, and the unreadable ones named, are the same as without the memory;
  fewer    a second pass stats only the files the memory does not hold;
  wider    a call for a wider window than the memory was made for (since = 0) stats and reads them all;
  pruned   a name that left the folder leaves the memory.
Fixture-only: a temp queue folder."""
import json
import os
import sys
import tempfile
import time
from pathlib import Path
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
TMP = Path(tempfile.mkdtemp(prefix="selftest_ops_watch_done_old_"))
os.environ["RM_OPS_WATCH_DIR"] = str(TMP / "ops")
os.environ["TESTQ_QUEUE"] = str(TMP / "q")
DONE = TMP / "q" / "done"
DONE.mkdir(parents=True)
(TMP / "ops").mkdir()
import ops_watch as OW  # noqa: E402

FAILS = []
NOW = float(int(time.time()))
DAY = 86400.0


def check(name, cond, detail=""):
    print(("PASS " if cond else "FAIL ") + name + ("" if cond else "  -- %s" % (detail,)))
    if not cond:
        FAILS.append(name)


def rec(name, age_days, body=None):
    t = NOW - age_days * DAY
    p = DONE / name
    p.write_text(json.dumps(body or {"finished": OW.iso(t), "job": {"id": name}, "result": {"outcome": "DONE"}}))
    os.utime(p, (t, t))


for i in range(40):
    rec("old%02d.json" % i, 20 + i / 10.0)       # 20 to 24 days old: past the window and its day
rec("edge.json", 7.5)                            # past the 7 d window, inside the day beside it: still statted
rec("new1.json", 1.0)
rec("new2.json", 0.1)
(DONE / "torn.json").write_text("{not json")     # unreadable and recent: named bad
os.utime(DONE / "torn.json", (NOW - 60, NOW - 60))
SINCE = NOW - 7 * DAY


def done(since=SINCE):
    bad, stats = [], []
    real = os.path.getmtime
    with patch.object(os.path, "getmtime", lambda f: (stats.append(os.path.basename(str(f))), real(f))[1]):
        out = OW.done_jobs(since, bad, NOW)
    return [d["job"]["id"] for _f, d in out], sorted(bad), stats


first_ids, first_bad, first_stats = done()
second_ids, second_bad, second_stats = done()
check("same: a second pass returns the same records and names the same unreadable one",
      first_ids == second_ids == ["new1.json", "new2.json"] and first_bad == second_bad == ["torn.json"], (first_ids, second_ids, first_bad, second_bad))
check("first: every file is statted once the first time (and the unreadable one again to date it)", len(first_stats) >= 43, len(first_stats))
check("fewer: a second pass stats only the files that are not old", sorted(set(second_stats)) == ["edge.json", "new1.json", "new2.json", "torn.json"]
      and len(second_stats) <= 5, second_stats)
cache = json.loads((OW.ops_dir() / "done_old_cache.json").read_text())
check("memory: the 40 old names are kept, and not the recent ones", sorted(cache) == ["old%02d.json" % i for i in range(40)], sorted(cache)[:5])

wider_ids, wider_bad, wider_stats = done(NOW - 21 * DAY)
check("wider nonzero: cached records now inside the window are returned",
      wider_ids == ["old%02d.json" % i for i in range(10, -1, -1)] + ["edge.json", "new1.json", "new2.json"]
      and wider_bad == ["torn.json"], (wider_ids, wider_bad, wider_stats))

wide_ids, wide_bad, wide_stats = done(0)
check("wider: since 0 reads every record again", len(wide_stats) >= 43 and len(wide_ids) == 43, (len(wide_stats), len(wide_ids)))
check("wider: and leaves the memory as it was", json.loads((OW.ops_dir() / "done_old_cache.json").read_text()) == cache)

(DONE / "old00.json").unlink()
done()
check("pruned: a name that left the folder leaves the memory", "old00.json" not in json.loads((OW.ops_dir() / "done_old_cache.json").read_text()))

(OW.ops_dir() / "done_old_cache.json").write_text("{torn")
again_ids, _b, again_stats = done()
check("torn memory: read as empty, the answer is the same", again_ids == first_ids and len(again_stats) >= 42, (again_ids, len(again_stats)))
print("\n%d failed" % len(FAILS))
sys.exit(1 if FAILS else 0)
