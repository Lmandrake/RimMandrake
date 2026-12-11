#!/usr/bin/env python3
"""A filing the alarm pass could not make is kept and made by the next alarm pass; no other pass files
(design/specs/2026-11-22-sense-families-cheap/boundary.md, the-alarm-pass-files-in-its-own-pass). The sense phase runs apart
from the 15 s beat, so there is no held-filer unit and no light-pass filing any more: a deferral (the filer ran out of
the pass's deadline) is no try, and the next pass that measures the alarm family files it.
  deferred   a deferred filing stays PENDING, counted in deferred_n, with no try;
  next       the next alarm pass files it, and it is OPEN on its item;
  failed     a filing that fails for real counts a try and keeps the error;
  light      a pass that does not measure the alarm family calls no filer, with an alarm PENDING;
  fence      a fenced generation files nothing.
Fixture-only: stub collectors, a stub filer, temp dirs."""
import json
import os
import sys
import tempfile as _tf
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
_TMP = Path(_tf.mkdtemp(prefix="selftest_ops_watch_deferred_filing_"))
os.environ["RM_OPS_WATCH_DIR"] = str(_TMP / "ops")
os.environ.pop("METRONOME_DEADLINE", None)
import ops_watch as OW  # noqa: E402

FAILS = []


def check(name, cond, detail=""):
    print(("PASS " if cond else "FAIL ") + name + ("" if cond else "  %s" % (detail,)))
    if not cond:
        FAILS.append(name)


OW.COLLECTORS = {f: (lambda fam: lambda now, rules, ctx: {"%s.stub" % fam: OW.M(1, "n")})(f) for f in OW.ORDER}
rules = OW.load_rules()
ops = _TMP / "ops"
AP = ops / "alarms.json"
bound = OW.compose_max_age_s(rules)[0]
now = time.time()
OW.run(now=now - 3 * bound, rules=rules)          # seed every series
for i, f in enumerate(OW.ORDER):                   # read again but pager: pager is blind, and sense.families_blind crosses
    if f not in ("pager", "flow"):
        OW.run(now=now - 200 + i, rules=rules, families=[f], compose=True)
calls = []


def filer(result):
    def f(todo, conf):
        calls.append([a["name"] for a in todo])
        return dict({a["name"]: result for a in todo}, _publish="published")
    return f


def blind_alarm():
    st = json.loads(AP.read_text())
    return [v for k, v in st.items() if k.endswith(":sense.families_blind")][0]


tried = blind_alarm().get("last_try")
OW.run(now=now, rules=rules, families=["flow"], compose=True, filer=filer(OW.FILING_DEFERRED))
a = blind_alarm()
check("deferred: PENDING, counted, no try (its earlier error and try stand)", a["state"] == "PENDING"
      and a.get("deferred_n") == 1 and not a.get("tries") and "filing off" in str(a.get("error"))
      and a.get("last_try") == tried and "deferred_at" not in a, (tried, a))

del calls[:]
OW.run(now=now + 60, rules=rules, families=["companion"], compose=True, filer=filer(None))
check("light: a pass that does not measure the alarm family calls no filer", calls == [], calls)

OW.run(now=now + 120, rules=rules, families=["flow"], compose=True, filer=filer(None))
a = blind_alarm()
check("next: the next alarm pass files it, OPEN on its item", len(calls) == 1 and a["state"] == "OPEN" and a.get("item"), (calls, a))

AP.unlink()
OW.run(now=now + 180, rules=rules, families=["flow"], compose=True, filer=filer("rimflow refused"))
a = blind_alarm()
check("failed: a real failure counts a try and keeps the error", a["state"] == "PENDING" and a.get("tries") == 1
      and a.get("error") == "rimflow refused" and a.get("last_try"), a)

AP.unlink()
del calls[:]
try:
    OW.run(now=now + 240, rules=rules, families=["flow"], compose=True, filer=filer(None),
           still_owner=lambda what: "filing" not in what)
    fenced = False
except OW.Fenced:
    fenced = True
check("fence: a fenced pass raises Fenced and files nothing", fenced and calls == [], (fenced, calls))
print("ALL PASS" if not FAILS else "FAILED: %s" % FAILS)
sys.exit(1 if FAILS else 0)
