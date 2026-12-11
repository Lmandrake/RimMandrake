#!/usr/bin/env python3
"""The disk family reads its clone censuses from the census record, which a slower clock keeps (design/specs/
2026-12-11-waste-reads/ops_watch.md: the pool, stranded-clone and seat-dirt censuses are 75 % of the disk pass's 30 CPU s,
and 144 process starts a pass, every round).
  first    no record: the pass reads the three censuses once and keeps the record;
  carried  a whole record not older than CENSUS_MAX_AGE_S: the pass reads none of them, its points are the record's, with
           the record's age;
  stale    an older record: the pass reads them again (a dead clock leaves no frozen reading);
  broken   a record with an error in one part is not used, and the part that failed reads "pool unreadable", never 0;
  clock    `ops_watch.py census` reads the three and keeps the record.
Fixture-only: stub censuses, a temp store."""
import json
import os
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
TMP = Path(tempfile.mkdtemp(prefix="selftest_ops_watch_census_"))
os.environ.update({"RM_OPS_WATCH_DIR": str(TMP / "ops"), "RM_OPS_DISKS": "root=%s" % TMP, "RM_SCRATCH_REAP_RUNS": str(TMP / "reap.jsonl"),
                   "RM_OPS_WATCH_LIVE_DIR": str(TMP / "live_elsewhere")})
(TMP / "ops").mkdir()
import ops_watch as OW  # noqa: E402
import scratch_clone  # noqa: E402

FAILS = []
NOW = float(int(time.time()))
reads = {"pool": 0, "stranded": 0, "seat": 0}


def check(cond, msg):
    print(("PASS " if cond else "FAIL ") + msg)
    if not cond:
        FAILS.append(msg)


def pool(cached_sizes=False):
    reads["pool"] += 1
    return {"count": 3, "max_clones": 10, "gb": 4.2, "margin_gb": 50.0, "floor_gb": 210, "root_free_gb": 260.0, "oldest_h": 5.0,
            "breach": 0, "stranded": [], "unpushed": [], "clones": []}


def stranded():
    reads["stranded"] += 1
    return {"stranded": ["/scr/x/y"], "rows": [{"path": "/scr/x/y", "stranded": True, "holds": ["1 commit(s) on no remote"]}]}


def seat():
    reads["seat"] += 1
    return {"disk.seat_dirt": OW.M(2, "paths dirty in the seat and role clones", paths=["a.md"], fresh=1, tidy_late=0)}


scratch_clone.pool_reading, scratch_clone.scratch_stranded, OW.seat_dirt_reading = pool, stranded, seat
OW.load_reading = OW.rimworld_version_reading = OW.whea_reading = lambda now: {}
OW.root_growth = lambda sd, now, rules: {}
OW.scratch_outside = lambda san, now, rules: {}
OW.scratch_dirty = lambda san: {}
rules = {"series_days": 8}
CEN = OW.ops_dir() / "census.json"


def total():
    return sum(reads.values())


def keys(out):
    return {k: out[k].get("v") for k in ("disk.pool_clones", "disk.pool_breach", "disk.seat_dirt")}


out1 = OW.c_disk(NOW, rules, {})
check(total() == 3 and CEN.exists(), "first: no record: the three censuses are read once and the record is kept (%s)" % reads)
check(keys(out1) == {"disk.pool_clones": 3, "disk.pool_breach": 1, "disk.seat_dirt": 2}, "first: the readings (%s)" % keys(out1))

out2 = OW.c_disk(NOW + 600, rules, {})
check(total() == 3, "carried: ten minutes later none is read again (%s)" % reads)
check(keys(out2) == keys(out1), "carried: the same readings (%s)" % keys(out2))
check(out2["disk.pool_breach"]["x"].get("census_age_min") == 10.0 and out2["disk.seat_dirt"]["x"].get("census_age_min") == 10.0,
      "carried: each says how old the census is (%s, %s)" % (out2["disk.pool_breach"]["x"].get("census_age_min"),
                                                           out2["disk.seat_dirt"]["x"].get("census_age_min")))

out3 = OW.c_disk(NOW + OW.CENSUS_MAX_AGE_S + 60, rules, {})
check(total() == 6 and keys(out3) == keys(out1), "stale: past the bound the pass reads them again (%s)" % reads)
check(out3["disk.pool_breach"]["x"].get("census_age_min") == 0.0, "stale: and says the reading is new")

rec = json.loads(CEN.read_text())
rec["errors"] = {"pool": "OSError: no pool"}
rec.pop("pool")
CEN.write_text(json.dumps(rec))
out4 = OW.c_disk(rec["t"] + 60, rules, {})
check(total() == 9 and out4["disk.pool_breach"]["v"] == 1, "broken: a record with an error is read again (%s)" % reads)

for k in reads:
    reads[k] = 0
CEN.unlink()
rc = OW.main(["census"])
rec = json.loads(CEN.read_text())
check(rc == 0 and total() == 3 and not rec["errors"] and set(("pool", "stranded", "seat")) <= set(rec), "clock: `census` reads the three and keeps the record (%s)" % reads)

scratch_clone.pool_reading = lambda cached_sizes=False: (_ for _ in ()).throw(OSError("no pool"))
OW.c_disk(rec["t"] + OW.CENSUS_MAX_AGE_S + 60, rules, {})
out5 = OW.c_disk(rec["t"] + OW.CENSUS_MAX_AGE_S + 120, rules, {})
check(out5["disk.pool_breach"]["v"] == 9999 and "pool unreadable" in str(out5["disk.pool_breach"]["x"].get("why")),
      "broken: a census that cannot read the pool says so (9999), not 0 (%s)" % out5["disk.pool_breach"])
print("\n%d failed" % len(FAILS))
sys.exit(1 if FAILS else 0)
