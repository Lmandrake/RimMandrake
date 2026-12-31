#!/usr/bin/env python3
"""selftest_ops_watch_removed_key.py — a series taken out of a collector on purpose is not silent.

f933849106 (RIMMANDRAKE_REMOVE_GRANT_EXPIRY_CHECKS_ONCE_FOUR_COMPANIONS_REDEPLOYED) took companion.grant_hours_left
out of c_companion. last_measured.json keeps its last MEASURED time for good, so the andon silent rule flagged it
"no longer reported by its collector" on every pass from 2026-11-25 (seen 47.7 h at the 2026-11-27 03:31Z digest):
a blind instrument in the digest that is no instrument. REMOVED_FAMILIES retires a whole family; REMOVED_KEYS
retires one key of a family that still runs.

Checks: (1) a REMOVED_KEYS key gone past its limit raises no silent flag; (2) a sibling key of the same family gone
past its limit still does; (3) ops_memory.retired_key says the removed key is retired; (4) its open alarm leaves; (5) an incident that holds it can close.

    python3 src/RimMandrake/Utils/selftest_ops_watch_removed_key.py
"""
import json
import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
os.environ["RM_OPS_WATCH_DIR"] = tempfile.mkdtemp(prefix="selftest_ops_watch_removed_key_")
import ops_watch as ow  # noqa: E402
import ops_memory as om  # noqa: E402
sys.path.append(str(Path(__file__).resolve().parents[1] / "rimflow"))

FAILS = []
NOW = 1_800_000_000.0
HOUR = 3600


def ok(cond, what, got=None):
    print(("PASS " if cond else "FAIL ") + what + ("" if cond else "  got: %r" % (got,)))
    if not cond:
        FAILS.append(what)


R = ow.load_rules()
GONE = "companion.grant_hours_left"
SIB = "companion.grant_visible"
ok(GONE in getattr(ow, "REMOVED_KEYS", ()), "0: %s is in ops_watch.REMOVED_KEYS" % GONE, getattr(ow, "REMOVED_KEYS", None))
lm = {GONE: NOW - 48 * HOUR, SIB: NOW - 48 * HOUR, "companion.grant_test": NOW - 60}
points = {"companion.grant_test": ow.M(1, "")}      # the family still reports; both keys are absent from this pass
silent = {f["key"] for f in ow.andon(points, {}, lm, R, NOW) if f["rule"] == "silent"}
ok(GONE not in silent, "1: %s, taken out of its collector, raises no silent flag" % GONE, sorted(silent))
ok(SIB in silent, "2: %s, gone from a family that still runs, is still silent" % SIB, sorted(silent))
# 2b: the collector of a stopped lane still writes the key (2026-12-28: 11 such flags stood 9 h after the readings were taken out)
STILL, LIVE = "maturation.paused", "disk.root_free_gb"
got = {f["key"] for f in ow.andon({STILL: ow.U("not ticking"), LIVE: ow.U("no answer")}, {}, {STILL: NOW - 48 * HOUR, LIVE: NOW - 48 * HOUR},
                                 R, NOW)}
ok(STILL not in got, "2b: a removed key that is still written raises no flag", sorted(got))
ok(LIVE in got, "2b: a live key that reads UNMEASURED is still silent", sorted(got))
for k in ("steve.fault_min", "steve.state", "production.G1"):
    ok(ow.removed_key(k), "2c: %s, a reading of the stopped steward, is removed" % k)
# 2d: the lane's waste readings deferred to steve.jobs_24h, itself removed, so they read silent (incident ops_watch-20261231170012)
QUIET = dict(ow.U("no attempt finished in the last 6 h"), judged_by="steve.jobs_24h")
got = {f["key"] for f in ow.andon({"production.%s" % g: QUIET for g in ("G3", "G6", "G7")}, {},
                                 {"production.%s" % g: NOW - 90 * HOUR for g in ("G3", "G6", "G7")}, R, NOW)}
ok(not got, "2d: a waste reading of the stopped test lane raises no flag", sorted(got))
for k in ["production.G%d" % n for n in range(2, 9)]:
    ok(ow.removed_key(k), "2d: %s, read from the stopped test lane's records, is removed" % k)
ok(not ow.removed_key("production.G9"), "2d: production.G9 (agent use of the bridge) is still read")
ok(om.retired_key(GONE), "3: ops_memory.retired_key(%s) is True" % GONE)
ok(not om.retired_key(SIB), "3: ops_memory.retired_key(%s) is False" % SIB)

# 4: an open alarm on a removed key leaves, also when no target row carries its tag any more (STEVE_STALL, STEVE_INCIDENT_
# UNCLAIMED on 2026-12-27: target_retired answers False for a tag that no row carries, so both stayed OPEN for good)
STALL, OTHER = "STEVE_STALL:steve.unowned_stall_min", "STEVE_WORK_DISK:steve.work_disk_free_gb"
entry = {"state": "OPEN", "item": "OPS_X", "name": "OPS_X", "since": "2026-12-28T06:34:38Z", "title": "t", "tries": 1}
(ow.ops_dir() / "alarms.json").write_text(json.dumps({STALL: entry, OTHER: entry}), encoding="utf-8")
ow.run_alarms({"steve.work_disk_free_gb": ow.M(3, "")}, R, NOW, set(), lambda todo, conf: {})
left = json.loads((ow.ops_dir() / "alarms.json").read_text(encoding="utf-8"))
ok(STALL not in left, "4: the open alarm of a removed key leaves", sorted(left))
ok(OTHER in left, "4: the open alarm of a live key stays", sorted(left))
import incident  # noqa: E402
ok(incident.retired_sane({"points": {}}, "steve.unowned_stall_min") is True, "5: an incident reads a removed key as sane")
ok(incident.retired_sane({"points": {}}, "steve.work_disk_free_gb") is None, "5: a live key is not read as removed")

print("%d failure(s)" % len(FAILS))
sys.exit(1 if FAILS else 0)
