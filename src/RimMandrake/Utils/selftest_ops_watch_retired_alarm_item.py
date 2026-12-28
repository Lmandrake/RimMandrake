#!/usr/bin/env python3
"""selftest_ops_watch_retired_alarm_item.py -- OPS_WATCH_FIX_RETIRED_ALARM_ITEM: an alarm whose one fixed item was
dropped or superseded files a successor instead of failing "a retired item holds no promise" three times.

Real ops_watch.real_filer against a fake ledger_publish module (a fake clone) that refuses `live` on a retired name as the
ledger does. Expect: the successor is spawned and raised, the filer reports the rename, run_alarms keeps the alarm
OPEN on the successor, and the next repeat reopens the successor (not the retired item)."""
import json
import os
from unittest.mock import patch
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "rimflow"))
TMP = Path(tempfile.mkdtemp(prefix="selftest_ops_retired_alarm_"))
os.environ["RM_OPS_WATCH_DIR"] = str(TMP / "ops")
os.environ["RM_DATA_ROOT"] = str(TMP / "data")
(TMP / "ops").mkdir()
ing_dir = TMP / "clone" / "src/RimMandrake/Utils"
ing_dir.mkdir(parents=True)
(ing_dir / "ledger_publish.py").write_text('''
CALLS = []
RETIRED = {"SCRATCH_DIRT_MEASURE_AT_END"}
def rimflow(*a):
    CALLS.append(a)
    if a[0] == "live":
        if a[1] in RETIRED:
            return 1, "%s is dropped: a retired item holds no promise" % a[1]
        return 0, "ok"
    return 0, "ok"
def publish(n, message=""):
    return "published"
''')
import ops_watch as OW  # noqa: E402

FAILS = []


def ok(c, w):
    print(("PASS " if c else "FAIL ") + w)
    if not c:
        FAILS.append(w)


rules = dict(OW.load_rules())
rules["alarm"] = dict(OW.alarm_conf(rules), clone=str(TMP / "clone"))
rules["targets"] = [{"tag": "X", "key": "k", "op": ">", "value": 0, "alarm": True}]
OW.alarm_receiver_problem = lambda c, tag=None: None
OW.qhome = lambda: TMP
ing = OW.ledger_publisher(rules["alarm"]["clone"])
retired = "SCRATCH_DIRT_MEASURE_AT_END"
aid = "X:k"
path = TMP / "ops" / "alarms.json"
now = 1793764000
path.write_text(json.dumps({aid: {"state": "PENDING", "name": retired, "title": "t", "reopen": True}}))
points = {"k": OW.M(1, "fixture")}
with patch.object(OW, "ledger_publisher", return_value=ing):
    OW.run_alarms(points, rules, now, {retired}, OW.real_filer, open_ids=set())
    state = json.loads(path.read_text())[aid]
    new = state.get("item") or ""
    ok(state["state"] == "OPEN" and new.startswith(retired + "_") and state["name"] == new,
       "repeat persists an open alarm on its successor")
    calls = ing.CALLS
    spawned = [a[a.index("--name") + 1] for a in calls if a[0] == "spawn"]
    ok(spawned == [new] and [a[1] for a in calls if a[0] == "raise"] == [new],
       "the successor was spawned and raised")
    ing.CALLS.clear()
    OW.run_alarms(points, rules, now + 900, {retired, new}, OW.real_filer, open_ids=set())
    ok([a[:2] for a in ing.CALLS] == [("live", new), ("raise", new)],
       "the next repeat reopens and raises the persisted successor")
print("%s: %d failure(s)" % ("FAIL" if FAILS else "PASS", len(FAILS)))
sys.exit(1 if FAILS else 0)
