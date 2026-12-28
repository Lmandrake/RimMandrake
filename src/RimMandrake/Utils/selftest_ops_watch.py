#!/usr/bin/env python3
"""selftest for ops_watch.py (V3_ROLES_BUILD_EIGHT_CHAIRS_ONE_TABLE, the Dispatcher's measurement arm for Operations).

Fixtures only: the store, the steward files, the testq done records and the scratch-reap log live under a temp dir;
no real ledger, systemd, filer or meter is touched (collectors that would are replaced). Covers: runway, the four Andon
rules (band, run, silent, target and its marks), the alarm edge (file once, hold while crossed, hold on UNMEASURED,
re-arm and note after it clears, PENDING retried after a failed filing), a collector that raises turning into
UNMEASURED never 0, the Steve collector's unowned-stall and INVALID-streak logic, the testing "caught" rule, the
production de-dup, the digest's deltas, and the CLI's install plan writing nothing.

    python3 src/RimMandrake/Utils/selftest_ops_watch.py
"""
import copy
import json
import os
import re
import shutil
import subprocess
import types
import sys
import tempfile
import time
from pathlib import Path
from unittest.mock import patch

FIXTURE_ROOT = Path(__file__).resolve().parents[1] / "rimflow/fixtures/settings"

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
TMP = Path(tempfile.mkdtemp(prefix="selftest_ops_watch_"))
os.environ["RM_OPS_WATCH_DIR"] = str(TMP / "ops")
os.environ["TESTQ_QUEUE"] = str(TMP / "q")
os.environ["RM_SCRATCH_REAP_RUNS"] = str(TMP / "reap.jsonl")
os.environ["RM_OPS_DISKS"] = "root=%s" % TMP
os.environ["RM_TESTING_METRICS_DIR"] = str(TMP / "no_testing_metrics")     # no collector call may read the real one
os.environ["RM_ACCOUNT_RESETS_DIR"] = str(TMP / "account_resets")     # nor the server's live Codex percent
os.environ["RM_DATA_ROOT"] = str(TMP / "data")      # REAL mint_name reaches rmpaths: a bare box has no root and no Lodestar
import ops_watch as OW  # noqa: E402
OW.CENSUS_MAX_AGE_S = -1        # the disk cases read the censuses in the pass (the census record is selftest_ops_watch_census.py's)

# Operations and the owner tune these alarm lines: the cases run on the ones shipped 2026-11-15
# (RIMMANDRAKE_PIN_TUNABLES_OUT_OF_SELFTESTS; tunable_sweep.py ops_watch_rules.json --only 'targets/*').
PIN_TARGETS = {
    "steve.seats_absent_min": {"value": 10, "worse": {"factor": 2}},
    "steve.incident_unclaimed_min": {"value": 30, "worse": {"factor": 2}},
    "steve.invalid_streak": {"value": 3, "worse": {"factor": 2}},
    "disk.root_free_gb": {"tag": "DISK_LOW", "value": 210, "worse": {"add": 50}},
    "timers.deploy_update_age_min": {"value": 90, "worse": {"factor": 2}}}


def pin_rules(r):
    for t in r.get("targets") or ():
        if isinstance(t, dict) and t.get("key") in PIN_TARGETS and PIN_TARGETS[t["key"]].get("tag", t.get("tag")) == t.get("tag"):
            t.update(json.loads(json.dumps(PIN_TARGETS[t["key"]])))
    return r
_load_rules = OW.load_rules
OW.load_rules = lambda *a, **k: pin_rules(_load_rules(*a, **k))
REAL_MINT = OW.mint_name
FIX = "OPS_TIMER_REPAIR_" + OW.alarm_twist("OPS_TIMER_REPAIR")   # the timers rule's fixed id

for _k in [k for k in os.environ if k.startswith("GIT_")]:      # nor may a collector's git follow a hook's GIT_DIR out of the fixture
    del os.environ[_k]

FAILS = []
H = 3600.0
DAY = 86400.0
NOW = 1793050000.0
RULES = OW.load_rules()
# A token alarm on one account's runway, as the example of the runway rules below (judged elsewhere, ESTIMATE marks, the
# Operations-only route). No shipped row rings on it (OP-20261225T1515Z: accounts.fleet_unserved_pts does), so the row is
# this test's own.
RULES["targets"].append({"key": "accounts.*.runway", "op": "<", "value": 1.0, "alarm": True, "worse": {"factor": 2},
                         "tag": "RUNWAY_LOW", "name": "OPS_RUNWAY_RESCUE", "marks": ["MEASURED", "ESTIMATE"]})


def check(name, cond, detail=""):
    print(("PASS " if cond else "FAIL ") + name + ("" if cond else "  %s" % (detail,)))
    if not cond:
        FAILS.append(name)


# the queues checks run first, in their own process (OPS_QUEUES_READING_RESTORE_HQXV): a crash later in this file
# cannot hide them, and each of their lines counts here as it does there.
# The timeout is a hang guard, not a speed bar. Danger: a child that hangs holds this selftest and the publish door for
# good. Measured need: the child ran 4 minutes alone on the loaded machine (2026-11-27), and the old 120 s guard killed
# it twice that day. 2400 s is 10 times that need.
_qp = subprocess.run([sys.executable, str(HERE / "selftest_ops_watch_queues.py")], capture_output=True, text=True,
                     timeout=2400, stdin=subprocess.DEVNULL)
for _ql in _qp.stdout.splitlines():
    if _ql.startswith(("PASS ", "FAIL ")):
        check(_ql[5:].split("  ", 1)[0], _ql.startswith("PASS "), _ql)
check("queues: the standalone queues selftest exits 0", _qp.returncode == 0, (_qp.returncode, _qp.stderr[-300:]))


def wj(p, obj):
    p = Path(p)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(obj))


def rules(**over):
    r = json.loads(json.dumps(RULES))
    r.update(over)
    return r


# ---------------------------------------------------------------- runway
check("runway: 50% left at 1%/h, 100 h to reset -> 0.5", OW.runway(50, 1.0, 100) == 0.5)
check("runway: no burn -> capped 10", OW.runway(50, 0, 100) == 10.0)
check("runway: no reset time -> None", OW.runway(50, 1.0, None) is None)
check("runway: cap 10", OW.runway(90, 0.01, 10) == 10.0)

# ---------------------------------------------------------------- Andon
M = OW.M
hist = {"x.a": [(NOW - (i + 2) * H, 10.0 + (i % 2)) for i in range(30)]}
fl = OW.andon({"x.a": M(30.0)}, hist, {}, rules(targets=[]), NOW)
check("band: 30 vs a 10-11 baseline flags", any(f["rule"] == "band" and f["key"] == "x.a" for f in fl), fl)
check("band: the flag names its window", any("baseline" in f["window"] for f in fl if f["rule"] == "band"))
fl = OW.andon({"x.a": M(10.5)}, hist, {}, rules(targets=[]), NOW)
check("band: 10.5 inside the band does not flag", not any(f["rule"] == "band" for f in fl), fl)
few = {"x.a": hist["x.a"][:5]}
fl = OW.andon({"x.a": M(99.0)}, few, {}, rules(targets=[]), NOW)
check("band: under min_points no flag", not any(f["rule"] == "band" for f in fl), fl)
flat = {"x.a": [(NOW - (i + 2) * H, 100.0) for i in range(30)]}
fl = OW.andon({"x.a": M(102.0)}, flat, {}, rules(targets=[]), NOW)
check("band: a flat series uses the sigma floor (102 vs 100 does not flag)", not any(f["rule"] == "band" for f in fl), fl)
fl = OW.andon({"x.a": OW.U("blind")}, hist, {}, rules(targets=[]), NOW)
check("band: an UNMEASURED point never flags band", not any(f["rule"] == "band" for f in fl), fl)
skip = {"disk.root_used_gb": [(NOW - (i + 2) * H, 10.0) for i in range(30)]}
fl = OW.andon({"disk.root_used_gb": M(500.0)}, skip, {}, rules(targets=[]), NOW)
check("band: a skipped key (disk.*_used_gb) does not flag", not any(f["rule"] == "band" for f in fl), fl)

rr = rules(targets=[], run={"n": 4, "keys": ["k.*"]})
rise = {"k.r": [(NOW - (10 - i) * H, v) for i, v in enumerate([1, 2, 2, 3, 4])]}
fl = OW.andon({"k.r": M(5.0)}, rise, {}, rr, NOW)
check("run: 1,2,2,3,4,5 is 4 rises in a row (equal neighbours collapse)",
      any(f["rule"] == "run" and "rising 4" in f["detail"] for f in fl), fl)
fl = OW.andon({"k.r": M(3.5)}, rise, {}, rr, NOW)
check("run: a reversal breaks the run", not any(f["rule"] == "run" for f in fl), fl)
fl = OW.andon({"z.r": M(5.0)}, {"z.r": rise["k.r"]}, {}, rr, NOW)
check("run: a key not listed is not run-checked", not any(f["rule"] == "run" for f in fl), fl)

sr = rules(targets=[])
fl = OW.andon({"steve.lane_word": OW.U("steward.json missing")}, {}, {"steve.lane_word": NOW - 3 * H}, sr, NOW)
check("silent: MEASURED 3 h ago, now UNMEASURED, limit 2 h -> flag",
      any(f["rule"] == "silent" and f["key"] == "steve.lane_word" for f in fl), fl)
fl = OW.andon({"steve.lane_word": OW.U("x")}, {}, {"steve.lane_word": NOW - 1 * H}, sr, NOW)
check("silent: within its hours no flag", not any(f["rule"] == "silent" for f in fl), fl)
fl = OW.andon({"tps.ratio_median": OW.U("game off")}, {}, {"tps.ratio_median": NOW - 30 * H}, sr, NOW)
check("silent: tps.* (game off is normal) never flags", not any(f["rule"] == "silent" for f in fl), fl)
fl = OW.andon({"steve.lane_word": OW.U("x")}, {}, {}, sr, NOW)
check("silent: never MEASURED in the baseline -> no flag (nothing went blind)", not fl, fl)

tr = rules(band={**RULES["band"], "keys": []})
fl = OW.andon({"accounts.a.runway": OW.E(0.5, "avg burn")}, {}, {}, tr, NOW)
check("target: an ESTIMATE runway < 1 flags (marks allow ESTIMATE)",
      any(f["rule"] == "target" and f.get("tag") == "RUNWAY_LOW" for f in fl), fl)
fl = OW.andon({"steve.invalid_streak": OW.E(5, "guess")}, {}, {}, tr, NOW)
check("target: an ESTIMATE where only MEASURED counts does not flag", not any(f["rule"] == "target" for f in fl), fl)
fl = OW.andon({"disk.root_free_gb": M(300.0)}, {}, {}, tr, NOW)
tags = sorted(f.get("tag") for f in fl if f["rule"] == "target")
check("target: 300 GB free on / is DISK_TWO_DAYS (flag) but not DISK_LOW", tags == ["DISK_TWO_DAYS"], tags)
fl = OW.andon({"disk.root_free_gb": M(100.0)}, {}, {}, tr, NOW)
tags = sorted(f.get("tag") for f in fl if f["rule"] == "target")
check("target: 100 GB free on / is DISK_LOW and DISK_TWO_DAYS", tags == ["DISK_LOW", "DISK_TWO_DAYS"], tags)

# ---------------------------------------------------------------- alarms (edge-triggered)
calls = []


def filer_ok(todo, conf):
    calls.append([dict(a) for a in todo])
    known.update(a["name"] for a in todo if not a.get("note_only"))  # the real ledger now holds the name
    return {a["name"]: None for a in todo}


def filer_bad(todo, conf):
    calls.append([dict(a) for a in todo])
    return {a["name"]: "push refused" for a in todo}


known = set()
MINTS = []


def fake_mint(tag, known, prefix):
    # unique per mint and never a known name, so a re-mint on retry or a reused name after a clear shows up
    MINTS.append(prefix)
    for i in range(100):
        name = "%s_%s" % (prefix, "AB12" if i == 0 else "C%03d" % (len(MINTS) * 100 + i))
        if name not in known:
            return name
    raise RuntimeError("no name")


def no_mint(tag, known, prefix):
    raise RuntimeError("no mintable alarm name for " + tag)


OW.mint_name = no_mint
pts = {"timers.failed_units": M(2)}
st = OW.run_alarms(pts, RULES, NOW, known, filer_bad)
a = st.get("TIMER_FAILED:timers.failed_units") or {}
check("alarm: an unnameable alarm stays PENDING and said, the pass survives",
      a.get("state") == "PENDING" and "no mintable" in (a.get("error") or "") and a.get("tries") == 1 and not calls, a)
OW.mint_name = fake_mint
st = OW.run_alarms(pts, RULES, NOW, known, filer_bad)
a = st.get("TIMER_FAILED:timers.failed_units") or {}
check("alarm: a NEW crossing tries to file", len(calls) == 1 and calls[0][0]["name"] == FIX + "_AB12", calls)
check("alarm: a failed filing stays PENDING with the error", a.get("state") == "PENDING" and a.get("error") == "push refused", a)
st = OW.run_alarms(pts, RULES, NOW + 900, known, filer_ok)
a = st.get("TIMER_FAILED:timers.failed_units") or {}
check("alarm: PENDING is retried next pass and opens", len(calls) == 2 and a.get("state") == "OPEN" and a.get("item"), a)
check("alarm: the retry keeps the same name and mints nothing", calls[1][0]["name"] == FIX + "_AB12"
      and MINTS.count(FIX) == 1, (calls[1], MINTS))
st = OW.run_alarms(pts, RULES, NOW + 1800, known, filer_ok)
check("alarm: still crossed and OPEN -> nothing filed again", len(calls) == 2, calls)
st = OW.run_alarms({"timers.failed_units": OW.U("systemctl failed")}, RULES, NOW + 2700, known, filer_ok)
check("alarm: an UNMEASURED reading holds the alarm (no clear, no file)",
      len(calls) == 2 and (st.get("TIMER_FAILED:timers.failed_units") or {}).get("state") == "OPEN", st)
CP = RULES["alarm"]["clear_passes"]
check("alarm: rules hold off a clear for more than one pass", CP > 1, CP)
st = OW.run_alarms({"timers.failed_units": M(0)}, RULES, NOW + 3600, known, filer_ok)
check("alarm: one clear reading does not clear (hysteresis)",
      (st.get("TIMER_FAILED:timers.failed_units") or {}).get("state") == "OPEN" and len(calls) == 2, st)
st = OW.run_alarms(pts, RULES, NOW + 3700, known, filer_ok)
check("alarm: crossing again during hysteresis files nothing and resets the clear count",
      len(calls) == 2 and (st.get("TIMER_FAILED:timers.failed_units") or {}).get("clear_seen") == 0, st)
for i in range(CP):
    st = OW.run_alarms({"timers.failed_units": M(0)}, RULES, NOW + 3800 + i, known, filer_ok)
    if i < CP - 1:
        check("alarm: clear reading %d of %d keeps it OPEN, no note" % (i + 1, CP),
              (st.get("TIMER_FAILED:timers.failed_units") or {}).get("state") == "OPEN" and len(calls) == 2, st)
check("alarm: clear_passes clear readings in a row re-arm the alarm and note the item",
      "TIMER_FAILED:timers.failed_units" not in st and len(calls) == 3 and calls[2][0].get("note_only")
      and calls[2][0]["item"] == FIX + "_AB12", calls[-1])
st = OW.run_alarms(pts, RULES, NOW + 4500, known, filer_ok)
check("alarm: a second crossing after the clear files a NEW item under a NEW name", len(calls) == 4
      and not calls[3][0].get("note_only") and calls[3][0]["name"] != FIX + "_AB12", calls)
calls.clear()
st = OW.run_alarms({"disk.root_free_gb": M(50.0)}, RULES, NOW, known, None)
a = st.get("DISK_LOW:disk.root_free_gb") or {}
check("alarm: without --file-alarms the crossing is recorded PENDING and nothing is filed",
      a.get("state") == "PENDING" and "filing off" in (a.get("error") or "") and not calls, a)
check("alarm: DISK_TWO_DAYS (alarm false) never makes an alarm", not any(k.startswith("DISK_TWO_DAYS") for k in st), st)
log = (TMP / "ops" / "alarms_log.jsonl").read_text().splitlines()
ev = [json.loads(x)["event"] for x in log]
check("alarm: the log records crossed / file_failed / filed / cleared", all(e in ev for e in
                                                                             ("crossed", "file_failed", "filed", "cleared")), ev)

# a failed filing keeps retrying while the reading is UNMEASURED (the crossing was real)
calls.clear()
(TMP / "ops" / "alarms.json").unlink()
st = OW.run_alarms({"steve.invalid_streak": M(4)}, RULES, NOW, known, filer_bad)
st = OW.run_alarms({"steve.invalid_streak": OW.U("steward.json missing")}, RULES, NOW + 900, known, filer_ok)
a = st.get("STEVE_INVALID:steve.invalid_streak") or {}
check("alarm: PENDING + UNMEASURED still retries the filing, same name, and opens",
      len(calls) == 2 and calls[1][0]["name"] == calls[0][0]["name"] and a.get("state") == "OPEN", (calls, a))
# a pass that filed and died before saving: the next pass finds the name in the ledger and never files it twice
calls.clear()
(TMP / "ops" / "alarms.json").unlink()


def filer_dies(todo, conf):
    calls.append([dict(x) for x in todo])
    raise SystemExit("killed mid-filing")


died = False
try:
    OW.run_alarms({"disk.d_free_gb": M(10.0)}, RULES, NOW, known, filer_dies)
except SystemExit:
    died = True
check("alarm: (fixture) the first pass died inside the spawn after one call", died and len(calls) == 1, calls)
saved = OW.read_json(TMP / "ops" / "alarms.json") or {}
nm = (saved.get("DISK_LOW:disk.d_free_gb") or {}).get("name")
check("alarm: the minted name is on disk before the spawn", nm == OW.alarm_prefix({"name": "OPS_DISK_DRAIN", "key": "disk.d_free_gb"}, "DISK_LOW", "disk.d_free_gb", {}, "x") + "_AB12", saved)
st = OW.run_alarms({"disk.d_free_gb": M(10.0)}, RULES, NOW + 900, {nm}, filer_ok)
a = st.get("DISK_LOW:disk.d_free_gb") or {}
check("alarm: a name already in the ledger opens without a second spawn (the retry adds no call)",
      len(calls) == 1 and a.get("state") == "OPEN" and a.get("item") == nm, (calls, a))
# one pass at a time
import contextlib, fcntl, io  # noqa: E402,E401
with open(TMP / "ops" / "run.lock", "w") as lk:
    fcntl.flock(lk, fcntl.LOCK_EX)
    try:
        OW.run(now=NOW, rules=RULES, filer=None, families=["disk"])
        busy = False
    except OW.Busy:
        busy = True
    _cap = io.StringIO()
    with contextlib.redirect_stdout(_cap):
        _rc_main = OW.main(["run", "--family", "disk"])
check("run: a second pass while one holds run.lock raises Busy", busy)
check("run: main exits 0 and says skipped while the lock is held", _rc_main == 0 and "skipped:" in _cap.getvalue(),
      (_rc_main, _cap.getvalue()))

# ---------------------------------------------------------------- Steve collector (fixture QHOME)
Q = TMP / "q"
wj(Q / "steward.json", {"epoch": NOW - 60, "state": "RUNNING", "fault": False, "incident": None, "since": None})
wj(Q / "steward_watch.json", {"epoch": NOW - 30, "incident": None})


def job(i, outcome, fin, started=None, fail=0, findings=None, item=None):
    d = {"job": {"id": "j%d" % i, "item": item}, "finished": OW.iso(fin),
         "result": {"outcome": outcome, "counts": {"PASS": 1, "FAIL": fail}, "started": OW.iso(started or fin - 600),
                    "finished": OW.iso(fin)}}
    if findings is not None:
        d["ingested"] = {"groups": {item or "X": {"findings": findings}}}
    p = Q / "done" / ("j%d.json" % i)
    wj(p, d)
    os.utime(p, (fin, fin))


job(1, "DONE", NOW - 5 * H)
job(2, "INVALID", NOW - 4 * H)
job(3, "INVALID", NOW - 3 * H)
job(4, "INVALID", NOW - 2 * H)
ctx = {}
s = OW.c_steve(NOW, RULES, ctx)
check("steve: 3 trailing INVALID -> streak 3 MEASURED", s["steve.invalid_streak"] == {**s["steve.invalid_streak"], "v": 3, "m": "MEASURED"}, s["steve.invalid_streak"])
check("steve: RUNNING with live heartbeats -> unowned stall 0", s["steve.unowned_stall_min"]["v"] == 0.0, s["steve.unowned_stall_min"])
check("steve: jobs_24h counts the fixture", s["steve.jobs_24h"]["v"] == 4, s["steve.jobs_24h"])
wj(Q / "steward.json", {"epoch": NOW - 60, "state": "UNREACHABLE", "fault": True, "incident": None,
                        "since": OW.iso(NOW - 45 * 60)})
s = OW.c_steve(NOW, RULES, {})
check("steve: a 45 min fault with no steward incident -> unowned stall 45",
      abs(s["steve.unowned_stall_min"]["v"] - 45) < 0.2, s["steve.unowned_stall_min"])
wj(Q / "steward.json", {"epoch": NOW - 60, "state": "UNREACHABLE", "fault": True, "incident": "INC1",
                        "since": OW.iso(NOW - 45 * 60)})
s = OW.c_steve(NOW, RULES, {})
check("steve: the same fault with a steward incident is owned -> 0", s["steve.unowned_stall_min"]["v"] == 0.0,
      s["steve.unowned_stall_min"])
wj(Q / "steward.json", {"epoch": NOW - 50 * 60, "state": "RUNNING", "fault": False, "incident": None, "since": None})
wj(Q / "steward_watch.json", {"epoch": NOW - 40 * 60, "incident": None})
s = OW.c_steve(NOW, RULES, {})
check("steve: steward AND watcher both silent > 30 min -> unowned stall = heartbeat age",
      abs(s["steve.unowned_stall_min"]["v"] - 50) < 0.2, s["steve.unowned_stall_min"])
wj(Q / "steward_watch.json", {"epoch": NOW - 40 * 60, "incident": {"item": "STEVE_LANE_UNSTICK_AB12"}})
_ic = OW.incident_unowned
OW.incident_unowned = lambda inc: False
s = OW.c_steve(NOW, RULES, {})
check("steve: an open incident is not an unowned stall (its ownership cannot be seen, so unknown)", s["steve.unowned_stall_min"]["v"] is None, s["steve.unowned_stall_min"])
OW.incident_unowned = lambda inc: True
s = OW.c_steve(NOW, RULES, {})
check("steve: a closed incident owns nothing when steward and watcher are both silent",
      abs(s["steve.unowned_stall_min"]["v"] - 50) < 0.2, s["steve.unowned_stall_min"])
OW.incident_unowned = _ic
check("steve: an incident with no item owns nothing", OW.incident_unowned({"item": None}) is True
      and OW.incident_unowned({"level": 1}) is True and OW.incident_unowned("text") is True, "")
wj(Q / "steward_watch.json", {"epoch": NOW - 40 * 60, "incident": {"item": None}})
s = OW.c_steve(NOW, RULES, {})
check("steve: dead watcher, unfiled incident -> the stall is reported, not UNMEASURED",
      abs((s["steve.unowned_stall_min"]["v"] or 0) - 50) < 0.2, s["steve.unowned_stall_min"])
# OPS_STEVE_UNSTICK_VHRP: a torn ledger blinds the ladder; the steward and watcher now keep writing, so the
# blind ladder itself must read as nobody escalating, never as an owned incident or an unknown
_blind = {"item": None, "level": 0, "error": "ledger unreadable: DISPATCHER.jsonl line 620 is not valid JSON"}
wj(Q / "steward_watch.json", {"epoch": NOW - 30, "incident": _blind})
s = OW.c_steve(NOW, RULES, {})
check("steve: steward silent 50 min, watcher alive but its ladder blind on the ledger -> unowned 50",
      s["steve.unowned_stall_min"]["m"] == "MEASURED" and abs((s["steve.unowned_stall_min"]["v"] or 0) - 50) < 0.2
      and "blind" in (s["steve.unowned_stall_min"].get("x") or {}).get("why", ""), s["steve.unowned_stall_min"])
wj(Q / "steward_watch.json", {"epoch": NOW - 30, "incident": {"item": None, "level": 0, "error": None}})
s = OW.c_steve(NOW, RULES, {})
check("steve: steward silent, watcher alive on a working ladder -> not a stall (unknown, never alarmed)",
      s["steve.unowned_stall_min"]["v"] is None, s["steve.unowned_stall_min"])
wj(Q / "steward.json", {"epoch": NOW - 60, "state": "UNREACHABLE", "fault": True, "incident": _blind,
                        "since": OW.iso(NOW - 45 * 60)})
s = OW.c_steve(NOW, RULES, {})
check("steve: a 45 min fault whose incident's ladder is blind on the ledger -> unowned 45",
      abs((s["steve.unowned_stall_min"]["v"] or 0) - 45) < 0.2, s["steve.unowned_stall_min"])
wj(Q / "steward.json", {"epoch": NOW - 60, "state": "UNREACHABLE", "fault": True,
                        "incident": dict(_blind, item="STEVE_LANE_UNSTICK_AB12"), "since": OW.iso(NOW - 45 * 60)})
s = OW.c_steve(NOW, RULES, {})
check("steve: a ledger error on an incident that already holds an item is still owned -> 0",
      s["steve.unowned_stall_min"]["v"] == 0.0, s["steve.unowned_stall_min"])
check("steve: ladder_blind wants the steward's exact prefix and no item",
      OW.ladder_blind(_blind) and not OW.ladder_blind({"item": None, "error": "no receiver: x"})
      and not OW.ladder_blind("ledger unreadable: x") and not OW.ladder_blind(None), "")
_pc_real = sys.modules.get("ops_ledger")
_led_items = {"OPEN_ONE": types.SimpleNamespace(open=True), "SHUT_ONE": types.SimpleNamespace(open=False)}
_pc = types.ModuleType("ops_ledger")
_pc.read_ledger = lambda **kw: []
_pc._model = lambda: types.SimpleNamespace(replay=lambda evs: types.SimpleNamespace(items=_led_items))
sys.modules["ops_ledger"] = _pc
check("steve: an item the readable ledger never heard of owns nothing", OW.incident_unowned({"item": "NOT_THERE"}) is True, "")
check("steve: a closed item owns nothing", OW.incident_unowned({"item": "SHUT_ONE"}) is True, "")
check("steve: an open item owns the stall", OW.incident_unowned({"item": "OPEN_ONE"}) is False, "")
_pc.read_ledger = lambda **kw: 1 / 0
check("steve: an unreadable ledger does not say unowned (c_flow says it aloud)",
      OW.incident_unowned({"item": "OPEN_ONE"}) is False, "")
if _pc_real is not None:
    sys.modules["ops_ledger"] = _pc_real
else:
    del sys.modules["ops_ledger"]
wj(Q / "steward_watch.json", {"epoch": NOW - 40 * 60, "incident": None})
_it = types.SimpleNamespace(id="STEVE_LANE_UNSTICK_F1", state="proposed", blocked=False, created_at=NOW + 3600)
_wd = types.SimpleNamespace(items={"a": _it})
_md = types.SimpleNamespace(lease_status=lambda i, n: "none", epoch=lambda v: v)
check("steve: a future incident time is UNMEASURED, not 0 min",
      OW.steve_incident_unclaimed(_wd, _md, NOW, RULES)["m"] == "UNMEASURED", "")
(Q / "steward.json").unlink()
s = OW.c_steve(NOW, RULES, {})
check("steve: no steward.json -> state UNMEASURED, not a number", s["steve.state"]["m"] == "UNMEASURED"
      and s["steve.unowned_stall_min"]["v"] is None, s["steve.state"])

# ---------------------------------------------------------------- testing "caught"
d0 = {"job": {"item": "IT_A"}, "finished": OW.iso(NOW), "result": {"counts": {"FAIL": 0}, "finished": OW.iso(NOW)}}
check("caught: no FAIL, no finding, no close -> nothing", not OW.caught(d0, {}, 24))
check("caught: a FAIL row counts", OW.caught({**d0, "result": {"counts": {"FAIL": 1}}}, {}, 24))
check("caught: a close of the run item within 24 h counts", OW.caught(d0, {"IT_A": [NOW + 5 * H]}, 24))
check("caught: a close 30 h later does not", not OW.caught(d0, {"IT_A": [NOW + 30 * H]}, 24))
check("caught: a close BEFORE the run does not", not OW.caught(d0, {"IT_A": [NOW - H]}, 24))
check("caught: an ingested finding counts", OW.caught({**d0, "ingested": {"groups": {"IT_A": {"findings": ["F"]}}}}, {}, 24))
t = OW.c_testing(NOW, RULES, {"steve_jobs": [], "closes": None})
check("selftest: the testing collector reads a fixture dir before its first call",
      os.environ["RM_TESTING_METRICS_DIR"].startswith(str(TMP)), "")
check("testing: an unreadable ledger -> UNMEASURED (never 0)", t["testing.nothing_h_7d"]["m"] == "UNMEASURED", t)

# ---------------------------------------------------------------- disk (fixture mount + reap log)
Path(os.environ["RM_SCRATCH_REAP_RUNS"]).write_text(json.dumps({"ts": OW.iso(NOW - H), "rows": [
    {"verdict": "YOUNG", "bytes": 3e9}, {"verdict": "REFUSE", "bytes": 1e9}, {"verdict": "DELETED", "bytes": 9e9}]}) + "\n")
dk = OW.c_disk(NOW, RULES, {})
check("disk: the fixture mount reads MEASURED", dk["disk.root_free_gb"]["m"] == "MEASURED", dk["disk.root_free_gb"])
check("disk: scratch = YOUNG + REFUSE (DELETED is gone)", dk["disk.scratch_total_gb"]["v"] == 4.0, dk["disk.scratch_total_gb"])
os.environ.update({"RM_POOL_ROOT": str(TMP / "pool"), "RM_OBJSTORE_STATE": str(TMP / "objstate"), "RM_POOL_MAX_CLONES": "2",
                   "RM_POOL_FLOOR_GB": "1",
                   "RM_SCRATCH_ROOT": str(TMP / "scr"), "RM_SESSION_GLOB": str(TMP / "nosession*"), "SCRATCH_REAP_MIRRORS": str(TMP / "m.git")})
dk = OW.c_disk(NOW, RULES, {})
check("disk: an empty pool reads 0 breaches, measured", dk["disk.pool_breach"]["v"] == 0 and dk["disk.pool_breach"]["m"] == "MEASURED"
      and dk["disk.pool_clones"]["v"] == 0, dk["disk.pool_breach"])
# a helper's clone outside the pool, with a commit no mirror holds and idle two hours: the same alarm, with no pool in sight
_g = {**os.environ, "GIT_CONFIG_GLOBAL": "/dev/null", "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t",
      "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@t"}
subprocess.run(["git", "init", "-q", "--bare", str(TMP / "m.git")], check=True)
subprocess.run(["git", "init", "-q", "-b", "main", str(TMP / "scr" / "b")], check=True)
subprocess.run(["git", "-C", str(TMP / "scr" / "b"), "commit", "-q", "--allow-empty", "-m", "base"], check=True, env=_g)
subprocess.run(["git", "-C", str(TMP / "scr" / "b"), "push", "-q", str(TMP / "m.git"), "HEAD:refs/remotes/origin/main"], check=True, env=_g)
subprocess.run(["git", "-C", str(TMP / "scr" / "b"), "commit", "-q", "--allow-empty", "-m", "stranded"], check=True,
               env={**_g, "GIT_AUTHOR_DATE": "1700000000 +0000", "GIT_COMMITTER_DATE": "1700000000 +0000"})
for _n in ("HEAD", "logs/HEAD", "index"):
    if (TMP / "scr/b/.git" / _n).exists():
        os.utime(TMP / "scr/b/.git" / _n, (time.time() - 7200, time.time() - 7200))
import scratch_reap as _sr
import scratch_clone as _sc
_sr._MIRROR_TIPS = _sc._MAIN_PRINTS = None
dk = OW.c_disk(NOW, RULES, {})
check("disk: a stranded clone under rm/scratch raises disk.pool_breach", dk["disk.pool_breach"]["v"] == 1, dk["disk.pool_breach"])
# work_belt-20261209112455: one pass read two clean clones stranded and the series kept only their paths, so nobody could
# say afterwards what the reader saw. The series row keeps each stranded clone's holds.
check("disk: the breach row keeps what each stranded clone holds",
      (dk["disk.pool_breach"].get("x") or {}).get("holds", {}).get(str(TMP / "scr" / "b")) == ["1 commit(s) on no remote"],
      dk["disk.pool_breach"])
shutil.rmtree(TMP / "scr")
for _i in range(3):
    subprocess.run(["git", "init", "-q", str(TMP / "pool" / ("c%d" % _i))], check=True)
dk = OW.c_disk(NOW, RULES, {})
check("disk: three clones over a cap of two is a breach", dk["disk.pool_breach"]["v"] >= 1 and dk["disk.pool_clones"]["v"] == 3, dk["disk.pool_breach"])
dk = OW.c_disk(NOW + 10 * H, RULES, {})
check("disk: a reap log 11 h old -> scratch UNMEASURED", dk["disk.scratch_total_gb"]["m"] == "UNMEASURED", dk["disk.scratch_total_gb"])
_rec = Path(os.environ["RM_SCRATCH_REAP_RUNS"]).with_name("last_run.json")
_rec.unlink(missing_ok=True)
dk = OW.c_disk(NOW, RULES, {})
check("disk: no expiry record reads over the alarm line, never silent", dk["disk.scratch_ok_age_h"]["v"] > 3
      and dk["disk.scratch_ok_age_h"]["m"] == "MEASURED", dk["disk.scratch_ok_age_h"])
_rec.write_text(json.dumps({"ok": False, "failures": ["rmtree x"], "last_ok_epoch": NOW - 5 * H}))
dk = OW.c_disk(NOW, RULES, {})
check("disk: a failing expiry keeps aging from its last CLEAN run", dk["disk.scratch_ok_age_h"]["v"] == 5.0, dk["disk.scratch_ok_age_h"])
_rec.write_text(json.dumps({"ok": True, "last_ok_epoch": NOW + 12 * H}))
dk = OW.c_disk(NOW, RULES, {})
check("disk: a clean run in the future proves nothing and alarms", dk["disk.scratch_ok_age_h"]["v"] > 3, dk["disk.scratch_ok_age_h"])
_rec.write_text(json.dumps({"ok": True, "last_ok_epoch": NOW - H}))
dk = OW.c_disk(NOW, RULES, {})
check("disk: a clean expiry an hour ago is under the line", dk["disk.scratch_ok_age_h"]["v"] == 1.0, dk["disk.scratch_ok_age_h"])
_rec.write_text(json.dumps({"ok": True, "last_ok_epoch": NOW - 3 * H - 10}))
dk = OW.c_disk(NOW, RULES, {})
check("disk: ten seconds past the line is past it, rounding never clears a stale record", dk["disk.scratch_ok_age_h"]["v"] > 3, dk["disk.scratch_ok_age_h"])
check("disk: a stale expiry owes the Conductor a line, an OPEN alarm reaches no one else",
      [t for v in RULES.values() if isinstance(v, list) for t in v if isinstance(t, dict) and t.get("tag") == "SCRATCH_EXPIRY_DOWN"
       and t.get("conductor_log")], "no conductor_log")
_rec.unlink()
os.environ["RM_OPS_DISKS"] = "root=/no/such/mount_ops_watch"
dk = OW.c_disk(NOW, RULES, {})
check("disk: a missing mount -> UNMEASURED, never 0", dk["disk.root_free_gb"]["m"] == "UNMEASURED"
      and dk["disk.root_free_gb"]["v"] is None, dk["disk.root_free_gb"])
os.environ["RM_OPS_DISKS"] = "root=%s" % TMP

# ---------------------------------------------------------------- run(): a raising collector, de-dup, digest
saved = dict(OW.COLLECTORS)
state = {"n": 0}


def fake_disk(now, rules, ctx):
    state["n"] += 1
    if state["n"] == 2:
        raise OSError("mount gone")
    return {"disk.root_free_gb": M(400.0 - state["n"]), "disk.d_free_gb": M(1000.0)}


def fake_prod(now, rules, ctx):
    ctx["production_src_t"] = 1234.0
    return {"production.P1": M(5)}


for k in list(OW.COLLECTORS):
    OW.COLLECTORS[k] = (lambda now, rules, ctx: {})
OW.COLLECTORS["disk"] = fake_disk
OW.COLLECTORS["production"] = fake_prod
OW.mint_name = lambda tag, known, prefix: prefix + "_CD34"
r0 = OW.run(now=NOW - DAY, rules=RULES, filer=None)
r1 = OW.run(now=NOW - 60, rules=RULES, filer=None)
r2 = OW.run(now=NOW, rules=RULES, filer=None)
k = r1["kpis"]
check("run: a raising collector -> its keys UNMEASURED with the error (never 0)",
      k["disk.root_free_gb"]["m"] == "UNMEASURED" and k["disk.root_free_gb"]["v"] is None
      and "mount gone" in (k["disk._collector"]["why"] or ""), k.get("disk.root_free_gb"))
recs = [json.loads(x) for x in OW.series_path("disk").read_text().splitlines()]
k = r2["kpis"]
check("run: every pass appends one disk record (3)", len(recs) == 3, len(recs))
prod = OW.series_path("production").read_text().splitlines()
check("run: production with an unchanged source record is not re-appended", len(prod) == 1, len(prod))
check("run: status.json carries the points for the allocator",
      json.loads((TMP / "ops" / "status.json").read_text())["points"]["disk.d_free_gb"]["v"] == 1000.0)
check("run: a key's first MEASURED sample counts in the digest's n7 (1, review night r1)",
      r0["kpis"]["production.P1"]["n7"] == 1, r0["kpis"]["production.P1"])
check("run: digest d24 for d_free_gb is 0 (1000 a day ago, 1000 now)", k["disk.d_free_gb"]["d24"] == 0.0, k["disk.d_free_gb"])
check("run: digest d24 is the real change (399 a day ago, 397 now)", k["disk.root_free_gb"]["d24"] == -2.0, k["disk.root_free_gb"])
check("run: the digest.md exists and leads with the headline",
      (TMP / "ops" / "digest.md").read_text().splitlines()[2].startswith("runway"))
def fake_prod_new(now, rules, ctx):
    ctx["production_src_t"] = 1235.0
    return {"production.P1": M(6)}


OW.COLLECTORS["production"] = fake_prod_new
OW.run(now=NOW + 1, rules=RULES, filer=None)
check("run: a changed production source record IS appended", len(OW.series_path("production").read_text().splitlines()) == 2)
OW.COLLECTORS.clear()
OW.COLLECTORS.update(saved)

# ---------------------------------------------------------------- flags keep their first-open time
fl1 = json.loads((TMP / "ops" / "flags.json").read_text())["flags"]
check("flags: flags.json written", isinstance(fl1, list))

# ---------------------------------------------------------------- GPT review fixes (2026-10-27)
check("runway: an unknown burn rate is None, not 'no burn'", OW.runway(50, None, 100) is None)
check("runway: a spent quota is 0 whatever the rate, even with no rate yet", OW.runway(0, 0, 100) == 0.0
      and OW.runway(-1, 2.0, 50) == 0.0 and OW.runway(0, None, 166) == 0.0)
check("epoch: NaN / bool are not times", OW.epoch(float("nan")) is None and OW.epoch(True) is None)
calls.clear()
(TMP / "ops" / "alarms.json").unlink()


def filer_raises(todo, conf):
    raise OSError("ingest.lock: permission denied")


st = OW.run_alarms({"disk.c_free_gb": M(5.0)}, RULES, NOW, set(), filer_raises)
a = st.get("DISK_LOW:disk.c_free_gb") or {}
check("alarm: a filer that raises leaves the alarm PENDING with the error (the pass goes on)",
      a.get("state") == "PENDING" and "filer raised OSError" in (a.get("error") or ""), a)
sp = OW.series_path("zz")
sp.parent.mkdir(parents=True, exist_ok=True)
sp.write_text('[]\n{"t": "bad"}\n{"t": 5, "points": null}\n{"t": %d, "points": {"zz.a": null, "zz.b": {"v": 1, "m": "MEASURED"}}}\n{"t": 1' % NOW)
recs = OW.read_series("zz", 0)
check("read_series: torn and foreign lines are skipped, not fatal", len(recs) == 1, recs)
check("history: a null point is skipped", OW.history(recs) == {"zz.b": [(NOW, 1.0)]}, OW.history(recs))
fl = OW.andon({}, {}, {"disk.d_free_gb": NOW - 5 * H}, rules(targets=[]), NOW)
check("silent: a key its collector stopped reporting still goes silent",
      any(f["rule"] == "silent" and f["key"] == "disk.d_free_gb" for f in fl), fl)
# a key UNMEASURED longer than series_days keeps its silent flag (last_measured.json outlives the series)
_pts = {"steve.lane_word": {"m": "UNMEASURED", "why": "x"}, "disk.d_free_gb": {"v": 5.0, "m": "MEASURED"}}
_lm, _sv = OW.carry_last_measured({}, {"steve.lane_word": NOW - 40 * 24 * H, "old.key": NOW - 400 * 24 * H}, _pts, NOW)
check("silent outlives series: the saved last MEASURED fills a key the loaded history lost",
      _lm.get("steve.lane_word") == NOW - 40 * 24 * H, _lm)
check("silent outlives series: a measured key is stamped now; a key past the retire horizon is dropped",
      _sv.get("disk.d_free_gb") == NOW and "old.key" not in _sv and "steve.lane_word" in _sv, _sv)
check("silent outlives series: a retired key not reported is not handed to the 'gone' rule",
      "old.key" not in _lm and "gone.key" not in OW.carry_last_measured({}, {"gone.key": NOW - H}, {}, NOW)[0])
fl = OW.andon(_pts, {}, _lm, rules(targets=[]), NOW)
check("silent outlives series: the flag fires for a key blind past the series window",
      any(f["rule"] == "silent" and f["key"] == "steve.lane_word" for f in fl), fl)
os.environ["RM_OPS_DISKS"] = "d=/mnt/zz_ops_watch_not_mounted"
_du, OW.shutil.disk_usage = OW.shutil.disk_usage, lambda p: type("U", (), {"total": 1e12, "used": 0, "free": 1e12})
s = OW.c_disk(NOW, RULES, {})       # df would answer here: only the mount guard can refuse
OW.shutil.disk_usage = _du
check("disk: a /mnt drive that is not a mount point is UNMEASURED (df would read the parent volume)",
      s["disk.d_free_gb"]["m"] == "UNMEASURED", s["disk.d_free_gb"])
os.environ["RM_OPS_DISKS"] = "root=%s" % TMP
Path(os.environ["RM_SCRATCH_REAP_RUNS"]).write_text(json.dumps({"ts": OW.iso(NOW - H), "rows": []}) + "\n")
s = OW.c_disk(NOW, RULES, {})
check("disk: a reaper run with no rows is UNMEASURED, not 0 GB", s["disk.scratch_total_gb"]["m"] == "UNMEASURED", s)
Path(os.environ["RM_SCRATCH_REAP_RUNS"]).write_text(json.dumps({"ts": OW.iso(NOW - H), "rows": [
    {"verdict": "YOUNG", "bytes": 2e9}, {"verdict": "REFUSE"}]}) + "\n")
s = OW.c_disk(NOW, RULES, {})
check("disk: a row with no byte count makes scratch an ESTIMATE", s["disk.scratch_total_gb"]["m"] == "ESTIMATE"
      and s["disk.scratch_total_gb"]["v"] == 2.0, s["disk.scratch_total_gb"])
Path(os.environ["RM_SCRATCH_REAP_RUNS"]).write_text(json.dumps({"ts": OW.iso(NOW - H), "rows": [
    {"verdict": "YOUNG", "bytes": 2e9}, {"verdict": [], "bytes": 1e9}]}) + "\n")
s = OW.c_disk(NOW, RULES, {})
check("disk: an unhashable verdict costs its row, not the scratch total", s["disk.scratch_total_gb"]["m"] == "ESTIMATE"
      and s["disk.scratch_total_gb"]["v"] == 2.0, s["disk.scratch_total_gb"])
Path(os.environ["RM_SCRATCH_REAP_RUNS"]).write_text(json.dumps({"ts": OW.iso(NOW - H), "rows": [
    {"verdict": "YOUNG", "bytes": 2e9}, {"verdict": "REFUSE", "bytes": float("nan")}]}) + "\n")
s = OW.c_disk(NOW, RULES, {})
check("disk: a NaN byte count costs its row, not the scratch total", s["disk.scratch_total_gb"]["m"] == "ESTIMATE"
      and s["disk.scratch_total_gb"]["v"] == 2.0, s["disk.scratch_total_gb"])
check("run: NaN is no measurement, a state string and a zero are",
      not OW.counts_as_measured(OW.M(float("nan"), "x")) and OW.counts_as_measured(OW.M("OK", "x"))
      and OW.counts_as_measured(OW.M(0, "x")))
wj(Q / "steward.json", {"epoch": NOW - 60, "state": "UNREACHABLE", "fault": True, "incident": None, "since": "garbage"})
s = OW.c_steve(NOW, RULES, {})
check("steve: a fault with no readable since is UNMEASURED duration, not 0 min",
      s["steve.fault_min"]["m"] == "UNMEASURED" and s["steve.unowned_stall_min"]["m"] == "UNMEASURED", s)
wj(Q / "steward.json", {"epoch": NOW - 90 * 60, "state": "RUNNING", "fault": False, "incident": None, "since": None})
s = OW.c_steve(NOW, RULES, {})
check("steve: a 90 min old steward state is an ESTIMATE, not MEASURED now", s["steve.state"]["m"] == "ESTIMATE", s["steve.state"])
SD = TMP / "streams2"
SD.mkdir()
(SD / "series.jsonl").write_text(json.dumps({"t": NOW - 60, "measures": {
    "P1": {"m": "ERROR", "v": 0}, "P2": {"m": "ESTIMATE", "v": 3}, "P3": {"m": "MEASURED", "v": 7}}}) + "\n")
old_sd = os.environ.get("RM_STREAMS_DIR")
os.environ["RM_STREAMS_DIR"] = str(SD)
s = OW.c_production(NOW, RULES, {})
check("production: a mark outside the three is UNMEASURED with no value",
      s["production.P1"]["m"] == "UNMEASURED" and s["production.P1"]["v"] is None and s["production.P2"]["m"] == "ESTIMATE"
      and s["production.P3"]["m"] == "MEASURED", s)
if old_sd is None:
    os.environ.pop("RM_STREAMS_DIR")
else:
    os.environ["RM_STREAMS_DIR"] = old_sd

# ---------------------------------------------------------------- testing: provisional "caught nothing" (review round 3)
TD = TMP / "testing_metrics3"
TD.mkdir()
old_td = os.environ.get("RM_TESTING_METRICS_DIR")
os.environ["RM_TESTING_METRICS_DIR"] = str(TD)
young = [(NOW - H, {"result": {"outcome": "DONE", "started": OW.iso(NOW - 3 * H)}, "job": {"item": "IT_Y"}})]
grown = [(NOW - 30 * H, {"result": {"outcome": "DONE", "started": OW.iso(NOW - 32 * H)}, "job": {"item": "IT_G"}})]
mute = [(NOW - 30 * H, {"result": {"started": OW.iso(NOW - 32 * H)}, "job": {"item": "IT_M"}})]
t = OW.c_testing(NOW, RULES, {"steve_jobs": grown + mute, "closes": {}})
check("testing: a done record with no outcome is not counted as caught-nothing (ESTIMATE, 2 h not 4)",
      t["testing.steve_nothing_h_7d"]["m"] == "ESTIMATE" and t["testing.steve_nothing_h_7d"]["v"] == 2.0, t)
t = OW.c_testing(NOW, RULES, {"steve_jobs": young, "closes": {}})
check("testing: no settled job at all: the Steve total is an ESTIMATE, the young job told beside it",
      t["testing.steve_nothing_h_7d"]["m"] == "ESTIMATE" and t["testing.steve_nothing_h_7d"]["x"].get("young") == 1, t)
t = OW.c_testing(NOW, RULES, {"steve_jobs": grown + young, "closes": {}})
check("testing: one settled and one young job read MEASURED on the settled hours, the young one told beside (the lane is "
      "never without a young job)", t["testing.steve_nothing_h_7d"]["m"] == "MEASURED" and t["testing.steve_nothing_h_7d"]["v"] == 2.0
      and t["testing.steve_nothing_h_7d"]["x"].get("young") == 1 and t["testing.steve_nothing_h_7d"]["x"].get("young_h") == 2.0, t)
t = OW.c_testing(NOW, RULES, {"steve_jobs": grown, "closes": {}})
check("testing: a job past its close window counts MEASURED", t["testing.steve_nothing_h_7d"]["m"] == "MEASURED"
      and t["testing.steve_nothing_h_7d"]["v"] == 2.0, t)
U_ = {"m": "UNMEASURED", "v": None}
rows = []
for i in range(7):
    a_ = {"busy_pct": 50, "window_h": 10, "findings": 0, "closed_after_pass": 0, "regressions": 0, "fail_split": {"mod": 0}}
    if i == 3:
        a_.update(closed_after_pass=U_, regressions=U_)        # findings 0 known, the close counter unseen
    rows.append({"day": time.strftime("%Y-%m-%d", time.localtime(NOW - i * DAY)), "machines": {"archmagi": a_}})
(TD / "history.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
t = OW.c_testing(NOW, RULES, {"steve_jobs": grown, "closes": {}})
check("testing: a caught-nothing day with an unseen counter makes the week an ESTIMATE, not MEASURED",
      t["testing.archmagi_nothing_h_7d"]["m"] == "ESTIMATE" and t["testing.archmagi_nothing_h_7d"]["x"].get("soft_days") == 1, t)
rows[3]["machines"]["archmagi"].update(closed_after_pass=0, regressions=0, busy_pct={"m": "ESTIMATE", "v": 50})
(TD / "history.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
t = OW.c_testing(NOW, RULES, {"steve_jobs": grown, "closes": {}})
check("testing: an ESTIMATE-marked day value keeps the week an ESTIMATE",
      t["testing.archmagi_nothing_h_7d"]["m"] == "ESTIMATE" and t["testing.nothing_h_7d"]["m"] == "ESTIMATE", t)
rows[3]["machines"]["archmagi"]["busy_pct"] = 50
(TD / "history.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
t = OW.c_testing(NOW, RULES, {"steve_jobs": grown, "closes": {}})
check("testing: (control) seven fully measured days are MEASURED 35 h", t["testing.archmagi_nothing_h_7d"]["m"] == "MEASURED"
      and t["testing.archmagi_nothing_h_7d"]["v"] == 35.0 and t["testing.nothing_h_7d"]["m"] == "MEASURED", t)
_today = rows[0]
rows[0] = dict(_today, day=time.strftime("%Y-%m-%d", time.localtime(NOW + DAY)))
(TD / "history.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
t = OW.c_testing(NOW, RULES, {"steve_jobs": grown, "closes": {}})
check("testing: a future day does not complete the week", t["testing.archmagi_nothing_h_7d"]["m"] == "ESTIMATE"
      and t["testing.archmagi_nothing_h_7d"]["x"].get("blind_days") == 1, t)
rows[0] = _today
(TD / "history.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows) + json.dumps(rows[0])[:30] + "\n")
t = OW.c_testing(NOW, RULES, {"steve_jobs": grown, "closes": {}})
check("testing: a torn row in the window taints the week", t["testing.archmagi_nothing_h_7d"]["m"] == "ESTIMATE", t)
(TD / "history.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows)
                                  + '{"day": "2000-01-01", "mach\n')
t = OW.c_testing(NOW, RULES, {"steve_jobs": grown, "closes": {}})
check("testing: a torn row from long ago does not", t["testing.archmagi_nothing_h_7d"]["m"] == "MEASURED", t)
t = OW.c_testing(NOW, RULES, {"steve_jobs": grown, "closes": None})
check("testing: an unreadable ledger costs the Steve half, Archmagi still reads",
      t["testing.archmagi_nothing_h_7d"]["m"] == "MEASURED" and t["testing.steve_nothing_h_7d"]["m"] == "UNMEASURED"
      and t["testing.nothing_h_7d"]["m"] == "UNMEASURED", t)
rows[3]["machines"]["archmagi"]["busy_pct"] = float("nan")
(TD / "history.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
t = OW.c_testing(NOW, RULES, {"steve_jobs": grown, "closes": {}})
_v = t["testing.archmagi_nothing_h_7d"].get("v")
check("testing: a NaN busy_pct is one blind day of the week: the six others stand",
      _v == 30.0 and t["testing.archmagi_nothing_h_7d"]["m"] == "ESTIMATE"
      and t["testing.archmagi_nothing_h_7d"]["x"].get("blind_days") == 1, t)
rows[3]["machines"]["archmagi"].update(busy_pct=U_, window_h=U_, closed_after_pass={"m": "MEASURED", "v": 2})
(TD / "history.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
t = OW.c_testing(NOW, RULES, {"steve_jobs": grown, "closes": {}})
check("testing: a day that caught something adds no hours, so its unseen busy time does not blind the week",
      t["testing.archmagi_nothing_h_7d"]["m"] == "MEASURED" and t["testing.archmagi_nothing_h_7d"]["v"] == 30.0, t)
rows[3]["machines"]["archmagi"]["closed_after_pass"] = {"m": "ESTIMATE", "v": 2}
(TD / "history.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
t = OW.c_testing(NOW, RULES, {"steve_jobs": grown, "closes": {}})
check("testing: only a MEASURED catch clears a day of unseen busy time", t["testing.archmagi_nothing_h_7d"]["m"] == "ESTIMATE"
      and t["testing.archmagi_nothing_h_7d"]["x"].get("blind_days") == 1, t)
rows[3]["machines"]["archmagi"].update(busy_pct=50, window_h=10, closed_after_pass=0)
if old_td is None:
    os.environ.pop("RM_TESTING_METRICS_DIR")
else:
    os.environ["RM_TESTING_METRICS_DIR"] = old_td
sp = OW.soft_point({"m": "ERROR", "v": 0, "why": "x"})
check("backfill/production share one normaliser: ERROR -> UNMEASURED, no value", sp["m"] == "UNMEASURED" and sp["v"] is None, sp)

# ---------------------------------------------------------------- review round 4
wj(Q / "steward.json", {"epoch": NOW - 60 * 60, "state": "RUNNING", "fault": False, "incident": None, "since": None})
wj(Q / "steward_watch.json", {"epoch": NOW - 60, "incident": None})
s = OW.c_steve(NOW, RULES, {})
check("steve: a stale steward cannot report MEASURED 0 fault or 0 stall (it would clear a real alarm)",
      s["steve.fault_min"]["m"] == "UNMEASURED" and s["steve.unowned_stall_min"]["m"] == "UNMEASURED", s)
wj(Q / "steward.json", {"epoch": "NaN", "state": "RUNNING", "fault": False})
s = OW.c_steve(NOW, RULES, {})
check("steve: a NaN steward epoch is unreadable -> UNMEASURED", s["steve.state"]["m"] == "UNMEASURED", s["steve.state"])
DD = Q / "done"
DD.mkdir(parents=True, exist_ok=True)
for i in range(3):
    wj(DD / ("inv%d.json" % i), {"finished": OW.iso(NOW - (10 - i) * 60), "job": {"id": "j%d" % i},
                                 "result": {"outcome": "INVALID", "started": OW.iso(NOW - 20 * 60)}})
(DD / "zz_torn.json").write_text('{"finished": "2026-')
wj(Q / "steward.json", {"epoch": NOW - 60, "state": "RUNNING", "fault": False, "incident": None, "since": None})
s = OW.c_steve(NOW, RULES, {})
check("steve: a torn done record makes the INVALID streak an ESTIMATE (no alarm on a readable subset)",
      s["steve.invalid_streak"]["m"] == "ESTIMATE" and s["steve.invalid_streak"]["v"] >= 3, s["steve.invalid_streak"])
check("steve: with a torn done record the last-done age is an ESTIMATE too",
      s["steve.last_done_age_min"]["m"] == "ESTIMATE", s["steve.last_done_age_min"])
for f in DD.iterdir():
    f.unlink()
calls.clear()
(TMP / "ops" / "alarms.json").unlink(missing_ok=True)
OW.mint_name = lambda tag, known, prefix: "OPS_SAME_" + ("AB12" if "OPS_SAME_AB12" not in known else "CD34")
st = OW.run_alarms({"disk.c_free_gb": M(10.0), "disk.d_free_gb": M(10.0)}, RULES, NOW, set(), filer_ok)
nm = sorted(a.get("name") for a in st.values())
check("alarm: two crossings in one pass never get the same name", len(set(nm)) == 2, nm)
n0 = len(calls)
(TMP / "ops" / "alarms.json").write_text('{"DISK_LOW:disk.c_free_gb": {"state": "OP')
st = OW.run_alarms({"disk.c_free_gb": M(10.0), "disk.d_free_gb": M(10.0)}, RULES, NOW + 900, set(), filer_ok)
check("alarm: an unreadable alarms.json holds all filing (no duplicate items) and is left for a human",
      len(calls) == n0 and st.get("_alarm_state", {}).get("state") == "UNREADABLE"
      and (TMP / "ops" / "alarms.json").read_text().endswith('"OP'), st)
(TMP / "ops" / "alarms.json").unlink()
# OPS_ALARMS_FIX_FIXED_ITEM_ID: planted repeat and clear. One alarm, one id; the repeat reopens it and is counted.
_fake_mint, OW.mint_name = OW.mint_name, REAL_MINT
read_alarms = lambda: json.loads((TMP / "ops" / "alarms.json").read_text())
calls.clear()
_known = set()
_f1 = lambda todo, conf: (calls.append([dict(a) for a in todo]), _known.update(a["name"] for a in todo if not a.get("note_only")),
                          {a["name"]: None for a in todo})[2]
_pts = {"timers.failed_units": M(2)}
OW.run_alarms(_pts, RULES, NOW, _known, _f1)
check("fixed id: the first crossing spawns under the rule's own name, no random suffix",
      len(calls) == 1 and calls[0][0]["name"] == FIX and not calls[0][0]["reopen"], calls)
for _i in range(RULES["alarm"]["clear_passes"]):
    OW.run_alarms({"timers.failed_units": M(0)}, RULES, NOW + 60 * (_i + 1), _known, _f1)
check("fixed id: a clear re-arms the alarm", "TIMER_FAILED:timers.failed_units" not in read_alarms(), read_alarms())
calls.clear()
OW.run_alarms(_pts, RULES, NOW + 3600, _known, _f1)
check("fixed id: a repeat reuses the SAME name and asks to reopen it, not to spawn a new item",
      len(calls) == 1 and calls[0][0]["name"] == FIX and calls[0][0]["reopen"] is True, calls)
# the filer turns a reopen into `rimflow live <same id> --result broken`, never a spawn
_stub = TMP / "stubclone" / "src/RimMandrake/Utils/testq"
_stub.mkdir(parents=True)
(_stub / "ingest.py").write_text("import json, os\ndef rimflow(*a):\n    open(os.environ['STUB_LOG'], 'a').write(json.dumps(a) + '\\n')\n    return 0, ''\n"
                                 "def publish(n, message=''):\n    return 'ok'\n")
_qh = os.environ.get("TESTQ_QUEUE")
os.environ["TESTQ_QUEUE"] = str(TMP / "qhome")
os.environ["STUB_LOG"] = str(TMP / "stub.log")
(TMP / "qhome").mkdir(exist_ok=True)
_cf = {"clone": str(TMP / "stubclone"), "lock_wait_s": 1, "parent": "P", "for": "BENCH", "needs": "offline"}
_res = OW.real_filer(calls[0] if calls else [], _cf)   # an empty `calls` already failed above; do not crash past it
(TMP / "stub.log").touch()      # an empty `calls` writes nothing, and that is a FAIL below, not a crash
_seen = [json.loads(l) for l in (TMP / "stub.log").read_text().splitlines()]
check("fixed id: the filer records `live <same id> --result broken` and spawns nothing",
      _res.get(FIX) is None and len(_seen) == 2 and _seen[0][:4] == ["live", FIX, "--result", "broken"], (_res, _seen))
# T2 (ALARMS_REWIRE_OFF_RETIRED_BENCH): a reopened alarm is raised, so the BENCH queue offers it first
check("T2: a reopened alarm is raised after its `live`", _seen[1:] and _seen[1][:2] == ["raise", FIX], _seen)
(TMP / "stub.log").write_text("")
# RIMMANDRAKE_FIX_ALARM_RECEIVER_TRUSTS_RETIRED_RELENTLESS_POOL: nothing drains BENCH offline in the real table now the
# Relentless pool is retired; the filing path is tested against a fixture table with a drainer row (tag "a")
_routes = json.loads((FIXTURE_ROOT / "rimflow/alarm_routes.json").read_text(encoding="utf-8"))
_routes["drainers"] = [{"by": "fixture", "seat": "BENCH", "needs": ["offline"], "tags": ["a"]}]
(TMP / "routes.json").write_text(json.dumps(_routes), encoding="utf-8")
_rt = os.environ.get("RIMFLOW_ROUTES")
os.environ["RIMFLOW_ROUTES"] = str(TMP / "routes.json")
_res = OW.real_filer([{"name": "OPS_T2_NEW_Q", "title": "t", "aid": "b:x"}], _cf)
check("T2: a new alarm whose tag no drainer takes is not filed: no receiver, nothing spawned",
      "no receiver" in str(_res.get("OPS_T2_NEW_Q")) and not (TMP / "stub.log").read_text(), _res)
_res = OW.real_filer([{"name": "OPS_T2_NEW_X", "title": "t", "aid": "a"}], _cf)
_seen = [json.loads(l) for l in (TMP / "stub.log").read_text().splitlines()]
check("T2: a new alarm a drainer takes is spawned --for BENCH --needs offline, then raised",
      _res.get("OPS_T2_NEW_X") is None and [x[0] for x in _seen] == ["spawn", "raise"]
      and _seen[0][_seen[0].index("--for") + 1] == "BENCH" and _seen[1][1] == "OPS_T2_NEW_X", (_res, _seen))
(TMP / "stub.log").write_text("")
_res = OW.real_filer([{"name": "OPS_T2_NEW_Y", "title": "t", "aid": "a"}], dict(_cf, needs="live"))
_seen = [json.loads(l) for l in (TMP / "stub.log").read_text().splitlines()]
check("T2: a needs=live alarm for BENCH (no program wakes it) is not filed: no receiver, nothing spawned",
      "no receiver" in str(_res.get("OPS_T2_NEW_Y")) and not _seen, (_res, _seen))
(TMP / "stub.log").write_text("")
_res = OW.real_filer([{"name": "OPS_T2_NEW_Z", "title": "t", "aid": "a"}], dict(_cf, **{"for": "NOBODY"}))
check("T2: an alarm for a seat nobody wakes is not filed",
      "no receiver" in str(_res.get("OPS_T2_NEW_Z")) and not (TMP / "stub.log").read_text(), _res)
(_stub / "ingest.py").write_text("import json, os\ndef rimflow(*a):\n    open(os.environ['STUB_LOG'], 'a').write(json.dumps(a) + '\\n')\n"
                                 "    return (1, 'raise refused') if a[0] == 'raise' else (0, '')\n"
                                 "def publish(n, message=''):\n    return 'ok'\n")
_res = OW.real_filer([{"name": "OPS_T2_NEW_W", "title": "t", "aid": "a"}], _cf)
check("T2: a failed raise leaves the alarm filed (a retry would re-spawn) and says so under _raise",
      _res.get("OPS_T2_NEW_W") is None and "raise refused" in str((_res.get("_raise") or {}).get("OPS_T2_NEW_W")), _res)
if _rt is None:
    os.environ.pop("RIMFLOW_ROUTES", None)
else:
    os.environ["RIMFLOW_ROUTES"] = _rt
if _qh is None:
    os.environ.pop("TESTQ_QUEUE", None)
else:
    os.environ["TESTQ_QUEUE"] = _qh
OW.mint_name = _fake_mint
OW.append("disk", {"schema": OW.SCHEMA, "t": NOW + 10, "family": "disk", "points": {"disk.weird": 7}})
saved = dict(OW.COLLECTORS)


def dies(now, rules, ctx):
    raise OSError("gone again")


OW.COLLECTORS["disk"] = dies
try:
    r = OW.run(now=NOW + 20, rules=RULES, filer=None, families=["disk"])
    ok = r["kpis"].get("disk.weird", {}).get("m") == "UNMEASURED"
except Exception as e:  # noqa: BLE001
    ok, r = False, repr(e)
check("run: a non-dict point in the last record does not abort the collector-error fallback", ok, r)
OW.COLLECTORS.clear()
OW.COLLECTORS.update(saved)
SD3 = TMP / "streams3"
SD3.mkdir()
(SD3 / "series.jsonl").write_text(json.dumps({"t": "NaN", "measures": {"P1": {"m": "MEASURED", "v": 1}}}) + "\n")
old_sd = os.environ.get("RM_STREAMS_DIR")
os.environ["RM_STREAMS_DIR"] = str(SD3)
s = OW.c_production(NOW, RULES, {})
check("production: a NaN record time is unreadable -> UNMEASURED, not fresh", list(s) == ["production._collector"], s)
if old_sd is None:
    os.environ.pop("RM_STREAMS_DIR")
else:
    os.environ["RM_STREAMS_DIR"] = old_sd

OW.append("disk", {"schema": OW.SCHEMA, "t": 1e999, "family": "disk", "points": {"disk.inf": M(1.0)}})
check("series: a record with an infinite time is skipped (it would mute the silent flag forever)",
      not any("disk.inf" in r["points"] for r in OW.read_series("disk", 0)))

for f in DD.iterdir():
    f.unlink()
for i, age in enumerate((8 * DAY, 2 * H, H)):
    wj(DD / ("old%d.json" % i), {"finished": OW.iso(NOW - age), "job": {"id": "o%d" % i},
                                 "result": {"outcome": "INVALID", "started": OW.iso(NOW - age - 600)}})
    os.utime(DD / ("old%d.json" % i), (NOW - age, NOW - age))
s = OW.c_steve(NOW, RULES, {})
check("steve: an INVALID run that started before the 7 d window is counted whole (3, not 2)",
      s["steve.invalid_streak"]["v"] == 3 and s["steve.jobs_24h"]["v"] == 2, s["steve.invalid_streak"])
wj(DD / "old0.json", {"finished": OW.iso(NOW - 8 * DAY), "job": {"id": "o0"}, "result": {"started": OW.iso(NOW - 8 * DAY - 600)}})
os.utime(DD / "old0.json", (NOW - 8 * DAY, NOW - 8 * DAY))
s = OW.c_steve(NOW, RULES, {})
check("steve: a streak stopped by a record with no outcome is an ESTIMATE", s["steve.invalid_streak"]["m"] == "ESTIMATE"
      and s["steve.invalid_streak"]["v"] == 2, s["steve.invalid_streak"])
for f in DD.iterdir():
    f.unlink()

# ---------------------------------------------------------------- the token word list the blind digest reads
_GITENV = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}     # -C does not beat an inherited GIT_DIR
_GITENV.update(GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1")           # nor may a user hooksPath run on these commits
rx = OW.tt_regex(rules())
check("tokentalk: the word list matches whole words only (a bare cap and 'tokenizer' do not)",
      rx.search("save tokens") and rx.search("Budget!") and not rx.search("the log cap") and not rx.search("tokenizer")
      and rx.search("the daily cap"))

# ---------------------------------------------------------------- digest_blind.md: an ALLOW-LIST (review U N2/F6, V V1)
RX = OW.tt_regex(RULES)
# realistic: every account, codex and tokentalk series the live digest carries, production.B (the week used, phrased
# with no token word: review V's leak), a flag and an alarm on each, plus a brand-new family nobody named
SECRET = {"accounts.lukas.runway": 0.8213, "accounts.lukas.week_left_pct": 41.37, "accounts.lukas.hours_to_reset": 77.71,
          "accounts.system.runway": 0.8117, "accounts.system.week_left_pct": 23.93,
          "accounts.system.hours_to_reset": 51.29, "codex.runway": 0.6431, "codex.week_used_pct": 61.83,
          "codex.hours_to_reset": 33.07, "tokentalk.role.producer.share": 12.77, "tokentalk.BENCH.share": 4.391,
          "production.B": 93.17, "newfam.thing": 5.551}
pts = {k: M(v) for k, v in SECRET.items()}
pts["production.B"] = dict(M(93.17), unit="% of the week used (highest account)")
pts.update({"steve.state": M("ok"), "steve.invalid_streak": M(0), "disk.root_free_gb": M(300.0),
            "disk.c_free_gb": M(120.0), "production.A1": M(14.0), "production.G7": dict(M(9.0), unit="per merged commit"),
            "tps.stalls": M(2.0), "flow.untriaged_findings": OW.U("collector error: the burn table was unreadable")})
fl = [{"rule": "target", "tag": "RUNWAY_LOW", "key": "accounts.lukas.runway", "window": "now", "detail": "0.8213 < 1"},
      {"rule": "z", "tag": "WEEK_HOT", "key": "production.B", "window": "7d", "detail": "93.17 rising"},
      {"rule": "z", "tag": "NEW", "key": "newfam.thing", "window": "now", "detail": "5.551"},
      {"rule": "target", "tag": "DISK_TWO_DAYS", "key": "disk.root_free_gb", "window": "now", "detail": "300 < 420"}]
al = {"RUNWAY_LOW:accounts.lukas.runway": {"state": "OPEN", "since": "x", "for": "Operations", "item": None},
      "RUNWAY_LOW:codex.runway": {"state": "OPEN", "since": "x", "legacy_item": "OPS_RUNWAY_RESCUE_E2BB"},
      "DISK_LOW:disk.root_free_gb": {"state": "OPEN", "since": "x", "item": "OPS_DISK_DRAIN"}}
dg = OW.build_digest(pts, {}, fl, al, NOW, 1.0)
blind = OW.blind_digest_md(dg, RULES)
full = OW.digest_md(dg)
hits = [ln for ln in blind.splitlines() if RX.search(ln)]
check("blind digest: no line holds a token_talk term (ops_watch_rules.json word list)", not hits, hits)
leak = [k for k in SECRET if k in blind or k.split(".", 1)[1] in blind.split()] + \
       [x for v in SECRET.values() for x in {str(v), OW.fmt(v)} if x in blind]
check("blind digest (allow-list): no account, codex, tokentalk, production.B or unnamed key, nor any of their values",
      not leak and "week" not in blind and "OPS_RUNWAY" not in blind and "RUNWAY" not in blind
      and "Operations" not in blind.split("\n", 1)[1], (leak, blind))
check("blind digest: production.B's row is gone, production A1 and G7 stay",
      not any(ln.startswith("B |") for ln in blind.splitlines()) and any(ln.startswith("A1 |") for ln in blind.splitlines())
      and any(ln.startswith("G7 |") for ln in blind.splitlines()), blind)
check("blind digest: the full digest DOES carry them (the instrument can see)",
      all(OW.fmt(v) in full for v in (0.8213, 93.17, 0.6431)) and "% of the week used" in full, full[:300])
check("blind digest: health stays (steve, disk, stalls, disk alarm, disk flag), counts over allowed keys only",
      "steve ok" in blind and "DISK_LOW:disk.root_free_gb" in blind and "DISK_TWO_DAYS" in blind
      and "stalls" in blind and "1 flag(s), 1 alarm(s) open" in blind, blind)
check("blind digest: every allowed key is a real family of ours (no wildcard crept in)",
      all("." in k and "*" not in k and k.split(".")[0] in ("companion", "disk", "flow", "plan", "process", "production", "seats", "steve",
                                                              "testing", "timers", "tps", "v3") for k in OW.BLIND_KEYS)
      and "production.B" not in OW.BLIND_KEYS and not any(OW.is_token_key(k) for k in OW.BLIND_KEYS))
check("blind digest: run() writes digest_blind.md", (TMP / "ops" / "digest_blind.md").exists())
# ---------------------------------------------------------------- V2: account/runway alarms are Operations', never items
filed = []
def filer_rec(todo, conf):
    filed.extend(todo)
    return {a["name"]: None for a in todo}      # None is what run_alarms reads as filed
ap = OW.ops_dir() / "alarms.json"
ap.unlink(missing_ok=True)
st = OW.run_alarms({"accounts.lukas.runway": M(0.5), "codex.runway": M(0.25), "disk.c_free_gb": M(5.0)},
                   RULES, NOW, set(), filer_rec)
ta = {k: a for k, a in st.items() if k.startswith("RUNWAY")}
check("V2: an account/runway crossing files NO ledger item (the blind roles read `rimflow queue`)",
      set(ta) == {"RUNWAY_LOW:accounts.lukas.runway", "RUNWAY_LOW:codex.runway"}
      and not [t for t in filed if OW.is_token_key(t["aid"].split(":", 1)[1])], filed)
check("V2: it is kept OPEN for Operations with a number-free title naming no account",
      all(a.get("state") == "OPEN" and a.get("for") == "Operations" and not a.get("item")
          and not re.search(r"\d", a.get("title") or "1") and "lukas" not in a["title"] for a in ta.values()), ta)
check("V2: a non-account alarm (disk) still files for BENCH", any(t["aid"].startswith("DISK") for t in filed)
      and any(k.startswith("DISK") and a.get("state") == "OPEN" and a.get("item") for k, a in st.items()), st)
ap.write_text(json.dumps({"RUNWAY_LOW:accounts.system.runway": {
    "state": "OPEN", "since": "x", "item": "OPS_RUNWAY_RESCUE_C01D", "name": "OPS_RUNWAY_RESCUE_C01D",
    "title": "Ops alarm RUNWAY_LOW: accounts.system.runway = 0.81"}}))
filed.clear()
st = OW.run_alarms({"accounts.system.runway": M(0.5)}, RULES, NOW + 900, set(), filer_rec)
mv = st.get("RUNWAY_LOW:accounts.system.runway") or {}
check("V2: an alarm filed as an item before the fix moves to Operations (legacy_item kept, never noted again)",
      mv.get("for") == "Operations" and mv.get("legacy_item") == "OPS_RUNWAY_RESCUE_C01D" and not mv.get("item")
      and "0.81" not in mv.get("title", "") and not filed, (mv, filed))
for _i in range(RULES["alarm"]["clear_passes"]):
    st = OW.run_alarms({"accounts.system.runway": M(5.0)}, RULES, NOW + 1800 + _i, set(), filer_rec)
check("V2: when it clears, no clear note lands on the legacy item",
      not filed and "RUNWAY_LOW:accounts.system.runway" not in st, (filed, st))
ap.unlink(missing_ok=True)
# opt-in: the suite proper is fixtures only, so its assertions do not depend on the live directory
live = Path(os.environ.get("RM_OPS_WATCH_LIVE") or TMP / "no_live") / "digest.json"
if live.exists():
    ld = json.loads(live.read_text())
    lb = OW.blind_digest_md(ld, RULES)
    fams = {k.split(".", 1)[0] for k in OW.BLIND_KEYS}
    bad = sorted({"## " + k.split(".", 1)[0] for k in ld.get("kpis") or {} if k.split(".", 1)[0] not in fams}
                 & set(lb.splitlines()))
    check("blind digest over the live digest.json: no token term, no withheld key, no week reading (%d lines)"
          % len(lb.splitlines()),
          not [ln for ln in lb.splitlines() if RX.search(ln)] and "week" not in lb and not bad
          and not any(ln.startswith("B |") for ln in lb.splitlines()) and len(lb.splitlines()) > 5, lb[:400])

# ---------------------------------------------------------------- OPSWATCH_SILENCE_FRESH_WEEK_RUNWAY
# a week under 6 h old has no slope yet; it used to read UNMEASURED and the live dispatcher alarmed account:unmeasured
# every tick. Its runway is now an ESTIMATE from the week's burn with its age floored at FRESH_WEEK_H.
import types  # noqa: E402
_saved = {m: sys.modules.get(m) for m in ("account_usage", "slot_allocator")}


def _fake_accounts(accts):
    sys.modules["account_usage"] = types.SimpleNamespace(read_now=lambda now: {"accounts": accts}, new_process_account=lambda: "owned",
                                                         registry=lambda: {"owned": "o@x", "lent": "l@x"})
    sys.modules["slot_allocator"] = types.SimpleNamespace(slope=lambda *a: (None, 0, 0.0), lent_plan=lambda p=None: (
        {"accounts": {}}, None), lent_set=lambda p=None: set(), loan=None)


def _acct(used, h, src="MEASURED"):
    return {"source": src, "stale": False, "week_pct_left": 100.0 - used, "week_pct_used": used,
            "hours_to_week_reset": h, "week_resets_at": "2026-11-04T13:00:00-08:00", "measured_at": "x"}


try:
    _fake_accounts({"fresh": _acct(1.0, 167.0), "zero": _acct(0.0, 167.5), "hot": _acct(30.0, 165.0),
                    "old": _acct(50.0, 68.0), "unk": {"source": "UNMEASURED", "why": "nothing"}})
    out = OW.c_accounts(NOW, RULES, {})
    _ok_slope = sys.modules["slot_allocator"].slope
    sys.modules["slot_allocator"].slope = lambda a, r, n, rules: (rules["fit"]["window_h"], 0, 0.0)  # reads the rule as the real one does
    _nf = OW.c_accounts(NOW, {k: v for k, v in RULES.items() if k != "accounts_fit"}, {})
    sys.modules["slot_allocator"].slope = _ok_slope
    check("accounts: no accounts_fit costs the slope, said aloud; readings and runway stay",
          _nf["accounts.old.week_left_pct"]["m"] == "MEASURED" and _nf["accounts.old.runway"]["v"] is not None
          and "accounts_fit" in _nf.get("accounts._collector", {}).get("why", ""), _nf.get("accounts._collector"))
    fr = out["accounts.fresh.runway"]
    check("fresh week: runway is an ESTIMATE, not UNMEASURED", fr["m"] == "ESTIMATE" and fr["v"] is not None, fr)
    check("fresh week: 1%% used in its first hour reads ample (>= 1), so no alarm", (fr["v"] or 0) >= 1.0, fr)
    check("fresh week: the why says the week is fresh", "fresh" in fr.get("why", ""), fr)
    check("fresh week: nothing used reads the cap (not being spent)", out["accounts.zero.runway"]["v"] == 10.0,
          out["accounts.zero.runway"])
    hot = out["accounts.hot.runway"]
    check("fresh week: a heavy burn (30%% in 3 h) still reads under 1 (it still flags)",
          hot["m"] == "ESTIMATE" and hot["v"] is not None and hot["v"] < 1.0, hot)
    old = out["accounts.old.runway"]
    check("older week: the plain week average is unchanged (50%% over 100 h, 68 h left -> 1.47)",
          old["m"] == "ESTIMATE" and old["v"] == 1.47 and "fresh" not in old.get("why", ""), old)
    check("an UNMEASURED reading still reads UNMEASURED", out["accounts.unk.runway"]["m"] == "UNMEASURED")
    r, how = OW.week_avg_rate(3.0, 167.0)
    check("week_avg_rate: under the floor the age counts as FRESH_WEEK_H", r == 3.0 / OW.FRESH_WEEK_H and "fresh" in how,
          (r, how))
    check("week_avg_rate: no figure -> None", OW.week_avg_rate(None, 100.0) == (None, None))

    # ------------------------------------------------------------ LENT_ALARM_MEASURE_THE_LOAN_NOT_WEEK
    sys.modules.pop("slot_allocator", None)
    _sa_real = _saved["slot_allocator"] or __import__("importlib").import_module("slot_allocator")
    # The loan is the line of the lent account's step in the account plan (its one home since
    # RIMMANDRAKE_SETTLE_CODEX_LINE_STEVEN_GUARD_VERSION_CONFLICTS): here leave 52 while at most 48 h have passed since
    # its reset, as Steven's first plan step; no evening share, so the numbers are the step's.
    import account_plan as _AP
    _PLAN = _AP.first_plan()
    _PLAN["numbers"]["evening_share_pct"] = 0
    _PLAN["accounts"]["lent"] = {"kind": "claude", "lent": True}
    _PLAN["steps"].append({"name": "lent", "use": "lent", "leave": 52, "when": "hours_since_reset <= 48"})
    def _fake_sa(plan, slope):
        return types.SimpleNamespace(slope=slope, lent_plan=lambda p=None: (plan, None),
                                     lent_set=_sa_real.lent_set, loan=_sa_real.loan)
    def _lent_pass(accts, slopes=None, email="o@x"):
        _fake_accounts(accts)
        sys.modules["account_usage"].new_process_account = lambda: {"o@x": "owned", "l@x": "lent"}.get(email)
        sys.modules["slot_allocator"] = _fake_sa(_PLAN, lambda name, *a: (slopes or {}).get(name, (None, 0, 0.0)))
        return OW.c_accounts(NOW, RULES, {})
    _AL = {"targets": [t for t in RULES["targets"] if "accounts." in t["key"] and "runway" in t["key"]]}
    def _alarmed(pts, key):
        return (any(f.get("tag") == "RUNWAY_LOW" and f["key"] == key for f in OW.andon(pts, {}, {}, _AL, NOW)),
                OW.target_state(pts, _AL).get("RUNWAY_LOW:" + key))
    _slope = {"lent": (0.7, 20, 6.0)}
    # RIMMANDRAKE_REAIM_LOAN_RUNWAY_ALARM_WAKES_OPS_AT_EVERY_RESET: the loan target rang at every reset of the lent seat
    # (35 crossings 2026-11-03..11-26, each an Operations run that read no danger): the drain to the leave line is the
    # plan's own work, and a run that finishes past it is the plan's account_end. The danger, the pool dry when the
    # window ends, is accounts.fleet_stop_h. loan_runway stays a reading that judges the lent week runway (no alarm).
    check("lent: no rule row rings on accounts.*.loan_runway (retired; the pool running dry is FLEET_STOP_NEAR)",
          not any(t["key"] == "accounts.*.loan_runway" for t in RULES["targets"]))
    check("lent: the danger stays guarded: FLEET_STOP_NEAR alarms on accounts.fleet_stop_h",
          any(t["key"] == "accounts.fleet_stop_h" and t.get("alarm") and t["op"] == "<" for t in RULES["targets"]))
    # past the window, 52% used, burning at 0.7%/h: the week says 0.74, the loan is closed and we are not on it
    _o = _lent_pass({"lent": _acct(52.0, 93.0)}, _slope)
    check("lent: the week runway still reads the week (account_pick and role_launch use it)",
          _o["accounts.lent.runway"]["v"] == 0.74 and _o["accounts.lent.runway"]["m"] == "MEASURED", _o["accounts.lent.runway"])
    check("lent: outside the window, not on it: the loan reads closed, no alarm",
          _o["accounts.lent.loan_runway"]["v"] == 10.0 and _alarmed(_o, "accounts.lent.runway") == (False, False)
          and not any(_alarmed(_o, "accounts.lent.loan_runway")), _o["accounts.lent.loan_runway"])
    _o = _lent_pass({"lent": _acct(49.0, 140.0)}, _slope)
    check("lent: over the cap inside the window, not on it: no alarm (the meter cannot tell his use from ours)",
          _o["accounts.lent.loan_runway"]["v"] == 10.0 and not _alarmed(_o, "accounts.lent.loan_runway")[0])
    _o = _lent_pass({"lent": _acct(52.0, 93.0)}, _slope, email="l@x")
    check("lent: this machine still on a closed loan reads 0 and rings nothing (a live run finishing past the line)",
          _o["accounts.lent.loan_runway"]["v"] == 0.0 and not any(_alarmed(_o, "accounts.lent.loan_runway"))
          and _alarmed(_o, "accounts.lent.runway") == (False, False), _o["accounts.lent.loan_runway"])
    # open loan: 40% left to the cap, 20 h of window left. 1%/h lasts 40 h -> 2.0; the week reads 92/(1*140)=0.66
    _o = _lent_pass({"lent": {**_acct(8.0, 140.0)}}, {"lent": (1.0, 20, 6.0)})
    check("lent: inside the window the loan is measured, cap over burn over the window's hours",
          _o["accounts.lent.loan_runway"]["v"] == 2.0 and _o["accounts.lent.loan_runway"]["m"] == "MEASURED"
          and not _alarmed(_o, "accounts.lent.loan_runway")[0], _o["accounts.lent.loan_runway"])
    check("lent: the same burn would have alarmed against the week", _o["accounts.lent.runway"]["v"] == 0.66, _o["accounts.lent.runway"])
    _o = _lent_pass({"lent": _acct(8.0, 140.0)}, {"lent": (4.0, 20, 6.0)})
    check("lent: a burn that eats the cap before the window ends reads under 1 and rings nothing (the plan's drain)",
          _o["accounts.lent.loan_runway"]["v"] == 0.5 and not any(_alarmed(_o, "accounts.lent.loan_runway"))
          and _alarmed(_o, "accounts.lent.runway") == (False, False))
    # 2026-11-25: the plan's temporary line (SYSTEM_THEN_STEVEN_TO_FLOOR_2026_11_20.steven) opened steven until his reset,
    # 8.3 h out, far past his 48 h window. The allowance gave 29 points, but the loan read 0 MEASURED ("this machine is on a
    # closed loan") and held a false RUNWAY_LOW on his rung for 12.8 h. Under a temporary line the window is that line's life.
    _fake_accounts({"lent": _acct(40.0, 20.0)})
    sys.modules["account_usage"].new_process_account = lambda: "lent"
    _ex_until = __import__("datetime").datetime.fromtimestamp(NOW + 20 * 3600, __import__("datetime").timezone.utc).isoformat()
    _ex = dict(_PLAN, steps=[{"name": "EX", "use": "lent", "leave": 30, "from": _AP.iso(NOW - 3600), "ends": _ex_until}]
               + _PLAN["steps"])
    sys.modules["slot_allocator"] = _fake_sa(_ex, lambda *a: (1.0, 20, 6.0))
    _o = OW.c_accounts(NOW, RULES, {})
    check("lent: under the plan's temporary line the loan runs to that line's end (30 points, 1%/h, 20 h -> 1.5), not closed",
          _o["accounts.lent.loan_runway"]["v"] == 1.5 and _o["accounts.lent.loan_runway"]["m"] == "MEASURED"
          and not _alarmed(_o, "accounts.lent.loan_runway")[0], _o["accounts.lent.loan_runway"])
    _o = _lent_pass({"lent": _acct(52.0, 93.0)}, _slope, email=None)
    check("lent: closed loan and the machine's login unreadable is UNMEASURED, never a clean 10",
          _o["accounts.lent.loan_runway"]["m"] == "UNMEASURED", _o["accounts.lent.loan_runway"])
    _o = _lent_pass({"lent": {"source": "UNMEASURED", "why": "nothing"}})
    check("lent: an UNMEASURED reading reads UNMEASURED on the loan too", _o["accounts.lent.loan_runway"]["m"] == "UNMEASURED")
    check("lent: an owned account has no loan and keeps its week alarm",
          "accounts.owned.loan_runway" not in _lent_pass({"owned": _acct(90.0, 60.0)}))
    _fake_accounts({"lent": _acct(52.0, 93.0)})
    sys.modules["slot_allocator"] = _fake_sa(None, lambda *a: (0.7, 20, 6.0))
    sys.modules["slot_allocator"].lent_plan = lambda p=None: (None, "COULD NOT LOOK: control store unreadable (x)")
    _o = OW.c_accounts(NOW, RULES, {})
    check("lent: the account plan unreadable is said aloud and the week judges, so the alarm fails loud",
          "account plan" in _o["accounts._collector"]["why"] and _alarmed(_o, "accounts.lent.runway")[0], _o["accounts._collector"])
    # the 2026-10-31 second cause: a parked account whose reading lapses to ESTIMATE read as drawing at its week's average
    _est = _acct(80.0, 60.0, "ESTIMATE")
    _o = _lent_pass({"parked": _est}, {"parked": (0.0, 20, 6.0)})
    check("estimate: a parked account with flat readings reads flat, no alarm",
          _o["accounts.parked.runway"]["v"] == 10.0 and _o["accounts.parked.runway"]["m"] == "ESTIMATE", _o["accounts.parked.runway"])
    _o = _lent_pass({"parked": _est})
    check("estimate: parked with no recorded slope is UNMEASURED, never the week's average (which reads 0.45, an alarm)",
          _o["accounts.parked.runway"]["m"] == "UNMEASURED" and not _alarmed(_o, "accounts.parked.runway")[0], _o["accounts.parked.runway"])
    _o = _lent_pass({"parked": _est}, email=None)
    check("estimate: an unreadable login is not 'live': still no week's average",
          _o["accounts.parked.runway"]["m"] == "UNMEASURED", _o["accounts.parked.runway"])
    _o = _lent_pass({"owned": _est})
    check("estimate: the live account with no slope keeps the week's average",
          _o["accounts.owned.runway"]["m"] == "ESTIMATE" and _o["accounts.owned.runway"]["v"] == 0.45, _o["accounts.owned.runway"])
    _o = _lent_pass({"parked": {**_est, "week_pct_left": 0.0, "week_pct_used": 100.0}})
    check("estimate: a spent parked account still reads 0", _o["accounts.parked.runway"]["v"] == 0.0, _o["accounts.parked.runway"])
finally:
    for m, v in _saved.items():
        if v is None:
            sys.modules.pop(m, None)
        else:
            sys.modules[m] = v

# ---------------------------------------------------------------- unclaimed steward incident (owner 2026-10-28)
import types as _ty
_M = _ty.SimpleNamespace(epoch=lambda ts: ts, lease_status=lambda it, now: it.lease)
def _it(iid, state, age_min, lease=None, blocked=False):
    return _ty.SimpleNamespace(id=iid, state=state, open=state != "done", blocked=blocked, lease=lease,
                               created_at=NOW - age_min * 60)
def _w(*its):
    return _ty.SimpleNamespace(items={i.id: i for i in its})
_P = "STEVE_LANE_UNSTICK_"
r = OW.steve_incident_unclaimed(_w(_it(_P + "PAUSED_UNOWNED_C45B", "proposed", 21)), _M, NOW, RULES)
check("incident: today's 21 min unclaimed case -> 21 MEASURED", r["m"] == "MEASURED" and abs(r["v"] - 21) < 0.1, r)
_tg = [t for t in RULES["targets"] if t["key"] == "steve.incident_unclaimed_min"][0]
check("incident: 21 min is under the alarm line: the steward's wake is still due", _tg["alarm"] and r["v"] <= _tg["value"], _tg)
_lad = re.search(r"^L1_S, L2_S, L3_S = (\d+), (\d+), (\d+)", (OW.HERE / "testq" / "steward.py").read_text(encoding="utf-8"), re.M)
_gap = (int(_lad.group(2)) - int(_lad.group(1))) / 60.0
check("incident: the line sits above the steward's ladder gap (item born T+10, wake at T+30)", _tg["value"] > _gap, (_tg["value"], _gap))
for _v, _want in ((20.3, False), (22.2, False), (17.8, False), (24.2, False), (38.9, True), (55.8, True), (348.8, True)):
    check("incident: %.1f min %s the line (a measured alarm or ladder age)" % (_v, "breaches" if _want else "stays under"), (_v > _tg["value"]) == _want, _tg["value"])
r = OW.steve_incident_unclaimed(_w(_it(_P + "A", "doing", 40)), _M, NOW, RULES)
check("incident: a claimed (doing) incident -> 0", r["v"] == 0.0, r)
r = OW.steve_incident_unclaimed(_w(_it(_P + "A", "doing", 40, lease="lapsed")), _M, NOW, RULES)
check("incident: doing with its lease lapsed has no claimant -> its age", abs(r["v"] - 40) < 0.1, r)
r = OW.steve_incident_unclaimed(_w(_it(_P + "A", "doing", 40, blocked=True)), _M, NOW, RULES)
check("incident: blocked with no lane fault (or the machine down) is waiting on the right thing -> 0", r["v"] == 0.0, r)
r = OW.steve_incident_unclaimed(_w(_it(_P + "OFFLINE_UNOWNED_6D94", "doing", 3000, blocked=True)), _M, NOW, RULES, NOW - 75 * 60)
check("incident: 2026-11-03's 75 min of BRAKED under an item blocked on the old outage reads the fault's age, over the line",
      abs(r["v"] - 75) < 0.1 and r["v"] > 30, r)
r = OW.steve_incident_unclaimed(_w(_it(_P + "A", "ready", 10, blocked=True)), _M, NOW, RULES, NOW - 75 * 60)
check("incident: a blocked item younger than the fault reads its own age", abs(r["v"] - 75) > 1 and abs(r["v"] - 10) < 0.1, r)
r = OW.steve_incident_unclaimed(_w(_it(_P + "A", "ready", 90, lease="live", blocked=True)), _M, NOW, RULES, NOW - 75 * 60)
check("incident: a live lease on a blocked item is a claimant -> 0", r["v"] == 0.0, r)
_q0 = OW.qhome(); _q0.mkdir(parents=True, exist_ok=True)
_sj0 = _q0 / "steward.json"; _sj0b = _sj0.read_text() if _sj0.exists() else None
for _st, _fault, _hb, _want in (("BRAKED", True, 60, NOW - 4500), ("UNREACHABLE", True, 60, None), ("BRAKED", False, 60, None), ("BRAKED", True, 3600, None)):
    _sj0.write_text(json.dumps({"state": _st, "fault": _fault, "epoch": NOW - _hb, "since": OW.iso(NOW - 4500)}))
    check("lane_fault_since: %s fault=%s heartbeat %d s -> %s" % (_st, _fault, _hb, _want), OW.lane_fault_since(NOW) == _want, OW.lane_fault_since(NOW))
_sj0.unlink()
check("lane_fault_since: no steward.json -> None", OW.lane_fault_since(NOW) is None, "")
if _sj0b is not None:
    _sj0.write_text(_sj0b)
_calls, _rf0, _sr0 = [], OW.real_filer, OW.steve_release_start
OW.steve_release_start = lambda: _calls.append(1) or {"why": "x"}
OW.real_filer = lambda todo, conf: None
try:
    OW.run(now=NOW, rules=RULES, filer=None, families=["disk"])
    OW.run(now=NOW, rules=RULES, filer=lambda todo, conf: None, families=["disk"])
    check("steve_release: not on a pass that files nothing, nor a test's filer", _calls == [], _calls)
    OW.run(now=NOW, rules=RULES, filer=OW.real_filer, families=["disk"], compose=True)
    check("steve_release: not on a compose pass without the steve family", _calls == [], _calls)
    _dg = OW.run(now=NOW, rules=RULES, filer=OW.real_filer, families=["steve"], compose=True)
    check("steve_release: a filing pass runs it, once, and its failure is a flag", _calls == [1] and any(f.get("rule") == "brake_release" for f in _dg.get("flags") or []), _dg.get("flags"))
finally:
    OW.real_filer, OW.steve_release_start = _rf0, _sr0
r = OW.steve_incident_unclaimed(_w(_it(_P + "A", "ready", 40, lease="live")), _M, NOW, RULES)
check("incident: a live lease -> 0", r["v"] == 0.0, r)
r = OW.steve_incident_unclaimed(_w(_it(_P + "A", "ready", 40, lease="lapsed")), _M, NOW, RULES)
check("incident: a lapsed lease is unclaimed again", abs(r["v"] - 40) < 0.1, r)
r = OW.steve_incident_unclaimed(_w(_it("OTHER_ITEM", "proposed", 90), _it(_P + "B", "done", 90), _it(_P + "C", "built", 90)), _M, NOW, RULES)
check("incident: other items and closed incidents do not count", r["v"] == 0.0, r)
r = OW.steve_incident_unclaimed(_w(_it(_P + "A", "proposed", 5), _it(_P + "B", "proposed", 30)), _M, NOW, RULES)
check("incident: the oldest of several counts", abs(r["v"] - 30) < 0.1, r)
r = OW.steve_incident_unclaimed(_w(_it(_P + "BRAKED_OWNER_2E27", "proposed", 36), _it(_P + "BRAKED_UNOWNED_A", "ready", 36, lease="live")), _M, NOW, RULES)
check("incident: an OWNER rung beside a held item -> 0 (ETBS: 2E27 read 35.9 with a wake on the incident)", r["v"] == 0.0, r)
r = OW.steve_incident_unclaimed(_w(_it(_P + "BRAKED_OWNER_2E27", "proposed", 90), _it(_P + "BRAKED_UNOWNED_A", "proposed", 12)), _M, NOW, RULES)
check("incident: an OWNER rung hides no unclaimed seat item", abs(r["v"] - 12) < 0.1 and r["x"]["first"] == [_P + "BRAKED_UNOWNED_A"], r)

_active = _it(_P + "BRAKED_UNOWNED_BRAKED_ABCDEF", "ready", 900)
_parked = _it(_P + "PAUSED_UNOWNED_PAUSED_ABCDEF", "ready", 1800, blocked=True)
_parked.blocked_reason = "steward: waiting for lane cause PAUSED_ABCDEF (red canary)"
_inc = {"item": _active.id, "state": "BRAKED", "opened": OW.iso(NOW - 31 * 60)}
try:
    _sj0.write_text(json.dumps({"incident": _inc, "epoch": NOW}))
    r = OW.steve_incident_unclaimed(_w(_active, _parked), _M, NOW, RULES, NOW - 41 * 60)
    check("incident: an old ticket and an unrelated wait leave the current 31 min clock", r["v"] == 31.0, r)
    _sj0.write_text(json.dumps({"incident": dict(_inc, item=None), "epoch": NOW}))
    r = OW.steve_incident_unclaimed(_w(_parked), _M, NOW, RULES)
    check("incident: a due rung that could not file still crosses the Operations target", r["v"] == 31.0, r)
    _sj0.write_text(json.dumps({"incident": None, "epoch": NOW}))
    r = OW.steve_incident_unclaimed(_w(_active, _parked), _M, NOW, RULES)
    check("incident: after recovery even a delayed wait write has no age", r["v"] == 0.0, r)
    _sj0.write_text(json.dumps({"incident": dict(_inc, opened="torn"), "epoch": NOW}))
    r = OW.steve_incident_unclaimed(_w(_active), _M, NOW, RULES)
    check("incident: an unreadable incident clock is unmeasured", r["m"] == "UNMEASURED", r)
    # 2026-12-05: READY_QWVYRZ closed 08:20Z with its fix; the lane sat GAME_PAUSED with no fault, so no green job could
    # end the steward's record, and the reading climbed past 1385 min on an incident nobody had left to claim.
    _shut = _it(_P + "STALLED_UNOWNED_READY_QWVYRZ", "done", 1400)
    _dorm = dict(_inc, item=_shut.id, state="READY", opened=OW.iso(NOW - 1385 * 60))
    _sj0.write_text(json.dumps({"state": "GAME_PAUSED", "fault": False, "incident": _dorm, "epoch": NOW}))
    r = OW.steve_incident_unclaimed(_w(_shut), _M, NOW, RULES)
    check("incident: a closed item under a steward with no fault (lane paused) is no unclaimed incident -> 0",
          r["m"] == "MEASURED" and r["v"] == 0.0, r)
    _sj0.write_text(json.dumps({"state": "BRAKED", "fault": True, "incident": _dorm, "epoch": NOW}))
    r = OW.steve_incident_unclaimed(_w(_shut), _M, NOW, RULES)
    check("incident: a closed item while the lane is still in fault stays unclaimed (its age)", r["v"] == 1385.0, r)
    _sj0.write_text(json.dumps({"state": "RUNNING", "fault": False, "incident": _dorm, "epoch": NOW}))
    r = OW.steve_incident_unclaimed(_w(_shut), _M, NOW, RULES)
    check("incident: RUNNING is not recovery: a closed item keeps its age", r["v"] == 1385.0, r)
finally:
    if _sj0b is None:
        _sj0.unlink()
    else:
        _sj0.write_text(_sj0b)

import ops_ledger as _pc  # noqa: E402
with open(str(FIXTURE_ROOT / "Utils/ops_watch_rules.json"), encoding="utf-8") as _f:
    _real = json.load(_f)
_bad = [t["name"] for t in _real["targets"] if t.get("name") and _pc._model().mint_problems(t["name"] + "_A1B2", set())]
check("every shipped rule's name mints: a refused prefix kills the whole pass", not _bad, _bad)
# ---- one bad rule, row, entry or write costs only itself and is said aloud (Codex review 2026-10-31)
_bad_rules = dict(RULES)
_bad_rules["targets"] = [{"key": "x.*", "op": "~", "value": 1, "tag": "BADOP", "alarm": True},
                         {"key": "x.*", "op": ">", "value": 1, "tag": "A:B", "alarm": True}, "junk",
                         {"key": "x.k", "op": ">", "value": 1, "tag": "GOOD", "alarm": True, "name": "OPS_DISK_FULL_DIAGNOSE"}]
_pts = {"x.k": OW.M(5.0, "n")}
_fl = OW.andon(_pts, {}, {}, _bad_rules, NOW)
check("rules: three bad targets each raise a bad_target flag", sum(f["rule"] == "bad_target" for f in _fl) == 3, _fl)
check("rules: the good target still fires beside the bad ones", any(f.get("tag") == "GOOD" for f in _fl), _fl)
check("rules: only the good target reaches the alarm state", OW.target_state(_pts, _bad_rules) == {"GOOD:x.k": True},
      OW.target_state(_pts, _bad_rules))
_ap = OW.ops_dir() / "alarms.json"
_ap.write_text(json.dumps({"GOOD:x.k": "junk", "OLD:y.z": 5}), encoding="utf-8")
_filed = []
_st = OW.run_alarms(_pts, _bad_rules, NOW, set(), lambda todo, conf: _filed.extend(todo) or {a["name"]: None for a in todo})
check("alarms: a non-object state entry holds that alarm and files nothing",
      _st["GOOD:x.k"]["state"] == "UNREADABLE" and _st["OLD:y.z"]["state"] == "UNREADABLE" and not _filed, (_st, _filed))
_ap.write_text(json.dumps({"GOOD:x.k": {"state": "OPEN"}, "OTHER:y.z": {"state": "OPEN", "item": "X_Y_Z"}}), encoding="utf-8")
_tk = OW.is_token_key
OW.is_token_key = lambda k: 1 / 0 if k == "x.k" else False
try:
    _r2 = copy.deepcopy(_bad_rules)
    _r2["targets"].append(dict([t for t in _r2["targets"] if isinstance(t, dict) and t.get("tag") == "GOOD"][0], key="y.z", tag="OTHER"))
    _st = OW.run_alarms({"x.k": OW.M(0.0, "n"), "y.z": OW.M(0.0, "n")}, _r2, NOW, set(), None)
finally:
    OW.is_token_key = _tk
check("alarms: a step that raises costs its alarm only and records why", "alarm step raised" in str(_st["GOOD:x.k"].get("error"))
      and _st["OTHER:y.z"].get("clear_seen") == 1, _st)
_ap.unlink()

import account_usage as _AU
_rn = _AU.read_now
_AU.read_now = lambda now: {"accounts": {"nullrow": None}}
try:
    _a = OW.c_accounts(NOW, RULES, {})
finally:
    _AU.read_now = _rn
check("accounts: a malformed account is UNMEASURED, not a lost family", _a["accounts.nullrow.runway"]["m"] == "UNMEASURED", _a)

_ss = OW.streams_series
_sf = TMP / "streams_null.jsonl"
_sf.write_text(json.dumps({"t": NOW - 60, "measures": {"nullm": None}}) + "\n", encoding="utf-8")
OW.streams_series = lambda: _sf
try:
    _p = OW.c_production(NOW, RULES, {})
finally:
    OW.streams_series = _ss
check("production: a null measure says so instead of vanishing", _p["production.nullm"]["m"] == "UNMEASURED", _p)

_qh = OW.qhome
_q2 = TMP / "q_streak"
(_q2 / "done").mkdir(parents=True)
OW.qhome = lambda: _q2
try:
    for i in range(3):
        wj(_q2 / "done" / ("inv%d.json" % i), {"finished": OW.iso(NOW - (10 - i) * 60), "job": {"id": "j%d" % i},
                                               "result": {"outcome": "INVALID", "started": OW.iso(NOW - 20 * 60)}})
    wj(_q2 / "done" / "pass.json", {"finished": OW.iso(NOW - 3600), "job": {"id": "p"}, "result": {"outcome": "DONE"}})
    wj(_q2 / "done" / "noout.json", {"finished": OW.iso(NOW - 2 * 3600), "job": {"id": "n"}, "result": {}})
    (_q2 / "done" / "old_torn.json").write_text('{"finished": "2026-')
    os.utime(_q2 / "done" / "old_torn.json", (NOW - 3 * 3600, NOW - 3 * 3600))
    wj(_q2 / "steward.json", {"epoch": NOW - 60, "state": "RUNNING", "fault": False, "incident": None, "since": None})
    _s = OW.c_steve(NOW, RULES, {})
    check("steve: bad records older than the run leave the streak MEASURED, so its alarm can fire",
          _s["steve.invalid_streak"]["m"] == "MEASURED" and _s["steve.invalid_streak"]["v"] == 3, _s["steve.invalid_streak"])
    check("steve: those bad records still mark the window counts", _s["steve.jobs_24h"]["m"] == "ESTIMATE", _s["steve.jobs_24h"])
    os.utime(_q2 / "done" / "old_torn.json", (NOW, NOW))
    _s = OW.c_steve(NOW, RULES, {})
    check("steve: a torn record inside the run keeps the streak an ESTIMATE", _s["steve.invalid_streak"]["m"] == "ESTIMATE",
          _s["steve.invalid_streak"])
finally:
    OW.qhome = _qh

_ap2 = OW.append
def _no_room(*a):
    raise OSError("no space left")
OW.append = _no_room
(OW.ops_dir() / "flags.json").write_text("[1]", encoding="utf-8")
(OW.ops_dir() / "last_measured.json").write_text("[2]", encoding="utf-8")
_ap.write_text("[3]", encoding="utf-8")
try:
    _r = OW.run(now=NOW + 7, rules=_bad_rules, families={"v3"})
finally:
    OW.append = _ap2
    _ap.unlink()
_fl = json.loads((OW.ops_dir() / "flags.json").read_text(encoding="utf-8"))["flags"]
check("run: an unwritable series is a flag and the pass finishes", any(f["rule"] == "series_write" for f in _fl), _fl)
check("run: an unreadable alarms.json is a flag, not a quiet zero", any(f["rule"] == "alarm_state" for f in _fl), _fl)
check("run: wrong-shaped flags.json and last_measured.json are survived", any(f["rule"] == "bad_target" for f in _fl), _fl)
check("run: an unreadable last_measured.json is said aloud and kept",
      any(f["key"] == "last_measured" and "unreadable" in f["detail"] for f in _fl)
      and (OW.ops_dir() / "last_measured.json").read_text(encoding="utf-8") == "[2]", _fl)
(OW.ops_dir() / "last_measured.json").write_text('{"t": {"x.k": "soon"}}', encoding="utf-8")
OW.run(now=NOW + 8, rules=_bad_rules, families={"v3"})
_fl = json.loads((OW.ops_dir() / "flags.json").read_text(encoding="utf-8"))["flags"]
check("run: a bad stamp in last_measured.json is said aloud and kept",
      any(f["key"] == "last_measured" for f in _fl) and "soon" in (OW.ops_dir() / "last_measured.json").read_text(encoding="utf-8"), _fl)
(OW.ops_dir() / "last_measured.json").unlink()
_r2 = OW.run(now=NOW + 20, rules=_bad_rules, families={"v3"})
_fl2 = json.loads((OW.ops_dir() / "flags.json").read_text(encoding="utf-8"))["flags"]
_old = [f for f in _fl2 if f["rule"] == "bad_target"]
check("flags: a flag keeps its first-open time across passes", _old and all(f["since"] == OW.iso(NOW + 7) for f in _old), _fl2)
_rr = copy.deepcopy(RULES)
_rr["run"]["n"] = 0
_rr["run"]["keys"] = ["x.*"]
_fl = OW.andon({"x.k": OW.M(5.0, "n")}, {"x.k": [(NOW - 60, 4.0), (NOW - 30, 3.0)]}, {}, _rr, NOW)
check("rules: a run rule of n=0 is a flag, not a dead pass", any(f["rule"] == "bad_rule" for f in _fl), _fl)
_rm = copy.deepcopy(_bad_rules)
_rm["targets"] = [{"key": "x.k", "op": ">", "value": 1, "tag": "M", "marks": ["MESURED"], "alarm": True},
                  {"key": "x.k", "op": ">", "value": 1, "tag": "DUP", "alarm": True},
                  {"key": "x.k", "op": ">", "value": 9, "tag": "DUP", "alarm": True}]
_fl = OW.andon({"x.k": OW.M(5.0, "n")}, {}, {}, _rm, NOW)
check("rules: a misspelled mark is a bad target", any(f["rule"] == "bad_target" for f in _fl), _fl)
check("rules: a later row on the same alarm id cannot hide a crossing",
      OW.target_state({"x.k": OW.M(5.0, "n")}, _rm) == {"DUP:x.k": True}, OW.target_state({"x.k": OW.M(5.0, "n")}, _rm))
_ap.write_text(json.dumps({"DUP:x.k": {"state": "OPEN"}}), encoding="utf-8")
_filed.clear()
_ok = lambda todo, conf: _filed.extend(todo) or {a["name"]: None for a in todo}
_st = OW.run_alarms({"x.k": OW.M(5.0, "n")}, _rm, NOW, set(), _ok)
check("alarms: OPEN with no item told nobody, so it is filed", len(_filed) == 1 and _st["DUP:x.k"].get("item"), (_filed, _st))
check("alarms: the title quotes the row that crossed", "line > 1" in _filed[0]["title"], _filed)
_ap.write_text(json.dumps({"DUP:x.k": {"state": "PENDING", "name": "OPS_DISK_FULL_DIAGNOSE_AB12", "title": "t", "tries": "bad"}}), encoding="utf-8")
_st = OW.run_alarms({"x.k": OW.M(5.0, "n")}, _rm, NOW, set(), _ok)
check("alarms: a corrupt retry counter does not stop the pass, and a good filing opens",
      json.loads(_ap.read_text(encoding="utf-8"))["DUP:x.k"]["state"] == "OPEN", _ap.read_text(encoding="utf-8")[:300])
_ap.unlink()
_AU.read_now = lambda now: {"accounts": {"zgood": {"source": "ESTIMATE", "week_pct_left": 50.0, "hours_to_week_reset": 10.0,
                                                   "week_pct_used": 50.0}, "strpct": {"source": "ESTIMATE", "week_pct_left": "bad"}}}
try:
    _a = OW.c_accounts(NOW, RULES, {})
finally:
    _AU.read_now = _rn
check("accounts: a row that raises costs itself, the next account still reads",
      _a["accounts.strpct.runway"]["m"] == "UNMEASURED" and _a["accounts.zgood.week_left_pct"]["m"] == "ESTIMATE", _a)
_rt = copy.deepcopy(_bad_rules)
_rt["token_talk"]["terms"] = list(_rt["token_talk"]["terms"]) + ["("]
OW.run(now=NOW + 30, rules=_rt, families={"v3"})
check("digest: a bad token_talk term fails the blind digest closed and aloud",
      "unavailable" in (OW.ops_dir() / "digest_blind.md").read_text(encoding="utf-8"))
check("rules: an enormous integer value is a bad target, not a dead pass", OW.target_problem(
    {"key": "x", "op": ">", "value": 10 ** 400, "tag": "T"}) is not None)
check("accounts: NaN is no reading of runway", OW.runway(50.0, float("nan"), 10.0) is None)
_ap.write_text(json.dumps({"DUP:x.k": {"state": "OPEN", "for": "Operations"}}), encoding="utf-8")
_filed.clear()
OW.run_alarms({"x.k": OW.M(5.0, "n")}, _rm, NOW, set(), _ok)
check("alarms: a non-token alarm marked for Operations with no item is filed", len(_filed) == 1, _filed)
_ap.write_text(json.dumps({"DUP:x.k": {"state": "OPEN", "item": 123}}), encoding="utf-8")
OW.qhome = lambda: _q2
(_q2 / "done" / "old_torn.json").unlink()
wj(_q2 / "done" / "listresult.json", {"finished": OW.iso(NOW - 5 * 60), "job": {"id": "l"}, "result": [1]})
os.utime(_q2 / "done" / "listresult.json", (NOW, NOW))
wj(_q2 / "steward.json", {"epoch": NOW - 60})
try:
    _s = OW.c_steve(NOW, RULES, {})
    check("steve: a done record with a list result is one bad record, not a lost family",
          _s["steve.invalid_streak"]["m"] == "ESTIMATE", _s["steve.invalid_streak"])
    check("steve: a steward record with no state or fault is unknown, not healthy",
          _s["steve.unowned_stall_min"]["m"] == "UNMEASURED", _s["steve.unowned_stall_min"])
finally:
    OW.qhome = _qh
OW.run(now=NOW + 40, rules=_rm, families={"v3"})
check("digest: a non-string item is repaired to pending, and the digest still names the alarm",
      "PENDING DUP:x.k" in (OW.ops_dir() / "digest.md").read_text(encoding="utf-8"), (OW.ops_dir() / "digest.md").read_text(encoding="utf-8")[:400])
_ap.unlink()
_rb = copy.deepcopy(_rr)
_rb["band"]["min_points"] = "20"
_rb["band"]["keys"] = ["x.*"]
_rb["band"]["skip"] = []
_rb["run"]["n"] = 2
_fl = OW.andon({"x.k": OW.M(5.0, "n")}, {"x.k": [(NOW - 90, 1.0), (NOW - 60, 2.0), (NOW - 30, 3.0)]}, {}, _rb, NOW)
check("rules: a bad band rule leaves the run rule working", any(f["rule"] == "run" for f in _fl)
      and any(f["rule"] == "bad_rule" and f["tag"] == "band" for f in _fl), _fl)
_ap.write_text(json.dumps({"DUP:x.k": {"state": "OPEN", "item": ["bad"], "name": ["bad"]}}), encoding="utf-8")
_filed.clear()
_rc = copy.deepcopy(_rm)
_rc["alarm"]["clear_passes"] = "four"
OW.run_alarms({"x.k": OW.M(5.0, "n")}, _rc, NOW, set(), _ok)
check("alarms: a bad clear_passes, and an item or name of the wrong type, still file", len(_filed) == 1, _filed)
_ap.unlink()
_sj = OW.systemctl_json
OW.systemctl_json = lambda *a: [{"unit": "x.service"}] if a[0] == "list-units" else [{"unit": "t", "next": "unknown"}]
try:
    _t = OW.c_timers(NOW, RULES, {})
finally:
    OW.systemctl_json = _sj
check("timers: a bad timer row keeps the failed-unit count MEASURED", _t["timers.failed_units"]["v"] == 1
      and _t["timers.overdue_timers"]["m"] == "ESTIMATE", _t)
check("testing: a job with list counts is not a caught job, and does not raise",
      OW.caught({"result": {"counts": ["bad"]}, "job": {"item": ["x"]}, "ingested": 5}, {}, 1) is False)
_lm, _keep = OW.carry_last_measured({}, {"x.k": 1e20}, {"x.k": OW.U("gone")}, NOW)
check("silence: a future saved time is dropped, not a muted key", "x.k" not in _lm and "x.k" not in _keep, (_lm, _keep))
OW.qhome = lambda: _q2
wj(_q2 / "steward.json", {"epoch": NOW + 3600, "state": "RUNNING", "fault": False})
try:
    _s = OW.c_steve(NOW, RULES, {})
finally:
    OW.qhome = _qh
check("steve: a steward record from the future is unknown, not a fresh heartbeat", _s["steve.state"]["m"] == "UNMEASURED", _s["steve.state"])
_dm = OW.digest_md
_digest_before = None
OW.digest_md = lambda dg: (globals().__setitem__("_digest_before", dg.get("headline")), len(5))[1]
try:
    OW.run(now=NOW + 50, rules=_rm, families={"v3"})
finally:
    OW.digest_md = _dm
_dtxt = (OW.ops_dir() / "digest.md").read_text(encoding="utf-8")
check("digest: a render failure writes the failure and the headline", "failed to render" in _dtxt and _digest_before and _digest_before in _dtxt, _dtxt[:300])
_ap.write_text(json.dumps({"DUP:x.k": {"state": "PENDING", "name": "OPS_DISK_FULL_DIAGNOSE_AB12", "title": "t", "tries": "bad"}}), encoding="utf-8")
_filed.clear()
OW.run_alarms({"x.k": OW.U("off")}, _rm, NOW, set(), _ok)
_st = json.loads(_ap.read_text(encoding="utf-8"))
_n1 = len(_filed)
OW.run_alarms({"x.k": OW.U("off")}, _rm, NOW + 60, set(), _ok)
check("alarms: a corrupt retry count still opens on a good filing, and is never filed twice",
      _n1 == 1 and _st["DUP:x.k"]["state"] == "OPEN" and len(_filed) == 1, (_filed, _st))
_ap.write_text(json.dumps({"DUP:x.k": {"state": "OPEN", "item": "NO_SUCH_ITEM", "name": "NO_SUCH_ITEM"}}), encoding="utf-8")
_filed.clear()
OW.run_alarms({"x.k": OW.M(5.0, "n")}, _rm, NOW, {"OTHER_ITEM"}, _ok)
check("alarms: OPEN on an item the ledger never held is filed", len(_filed) == 1, _filed)
_ap.write_text(json.dumps({"DUP:x.k": {"state": "OPEN", "item": "NO_SUCH_ITEM", "name": "NO_SUCH_ITEM"}}), encoding="utf-8")
_filed.clear()
OW.run_alarms({"x.k": OW.M(5.0, "n")}, _rm, NOW, set(), _ok)
check("alarms: control: an unread ledger judges no OPEN item", not _filed, _filed)
_ap.unlink()
check("numbers: a 401-digit integer is no number and no time, not a crash",
      OW.num({"v": 10 ** 400}) is None and OW.epoch(10 ** 400) is None and OW.finite(1.0) and not OW.finite(10 ** 400))
_lm, _keep = OW.carry_last_measured({}, {"x.k": 10 ** 400}, {"x.k": OW.U("gone")}, NOW)
check("silence: an overflowing saved time is dropped", "x.k" not in _keep, _keep)
OW.qhome = lambda: _q2
wj(_q2 / "steward.json", {"epoch": NOW - 60, "state": "RUNNING", "fault": True, "since": OW.iso(NOW + 86400)})
for _i in range(3):
    wj(_q2 / "done" / ("inv%d.json" % _i), {"finished": OW.iso(NOW - 600 + _i), "job": {"id": "i%d" % _i}, "result": {"verdict": "INVALID"}})
_bad = []
wj(_q2 / "done" / "tomorrow.json", {"finished": OW.iso(NOW + 86400), "job": {"id": "t"}, "result": {"verdict": "PASS"}})
_j = OW.done_jobs(NOW - 3600, _bad, NOW)
check("steve: a done record from the future is unreadable, not the newest result",
      "tomorrow.json" in _bad and not [1 for _f, _d in _j if _d["job"]["id"] == "t"]
      and [1 for _f, _d in OW.done_jobs(NOW - 3600, None) if _d["job"]["id"] == "t"], _bad)
try:
    _s = OW.c_steve(NOW, RULES, {})
finally:
    OW.qhome = _qh
check("steve: a fault that starts in the future has an unknown duration, not a healthy 0",
      _s["steve.fault_min"]["m"] == "UNMEASURED" and _s["steve.unowned_stall_min"]["m"] != "MEASURED", _s["steve.fault_min"])
_fc = TMP / "fake_clone" / "src/RimMandrake/Utils/testq"
_fc.mkdir(parents=True, exist_ok=True)
(_fc / "ingest.py").write_text(
    "def rimflow(*a):\n    if any('\\x00' in x for x in a):\n        raise ValueError('embedded null byte')\n    return 0, ''\n"
    "def publish(n, message=''):\n    return None\n", encoding="utf-8")
# this check is about the NUL: its clone answers the receiver question, or the live tree's rules decide it (T2 tests those)
(_fc.parents[1] / "rimflow").mkdir(parents=True, exist_ok=True)
(_fc.parents[1] / "rimflow" / "incident.py").write_text("def receiver_problem(seat, needs):\n    return None\n", encoding="utf-8")
# RIMMANDRAKE_FIX_ALARM_RECEIVER_TRUSTS_RETIRED_RELENTLESS_POOL: a filing clone whose incident.py predates the drainer
# table (no `tag`) would trust the retired pool, so it fails CLOSED and nothing spawns
_old = OW.alarm_receiver_problem({"clone": str(TMP / "fake_clone"), "for": "BENCH", "needs": "offline"}, "x")
check("receiver: an incident.py with no tag parameter fails closed", "predates the drainer table" in str(_old), _old)
(_fc.parents[1] / "rimflow" / "incident.py").write_text("def receiver_problem(seat, needs, sch=None, table=None, tag=None):\n"
                                                         "    return None\n", encoding="utf-8")
_fr = OW.real_filer([{"name": "A", "title": "bad\x00", "aid": "x"}, {"name": "B", "title": "good", "aid": "y"}],
                    {"clone": str(TMP / "fake_clone"), "parent": "P", "for": "BENCH", "needs": "offline", "lock_wait_s": 1})
check("filer: an alarm the spawn cannot carry costs itself, the next still files",
      "ValueError" in str(_fr.get("A")) and _fr.get("B") is None and "B" in _fr, _fr)
_cxm, _dirs = sys.modules.get("csuite_codex_limits"), OW.codex_dirs
_cxs = types.SimpleNamespace()
sys.modules["csuite_codex_limits"] = _cxs
_rs = OW.iso(NOW + 3 * 86400)
OW.codex_dirs = lambda: [str(TMP)]
_cxs.readings = lambda *a, **k: ([(OW.iso(NOW - 3600), 90.0, 10080, _rs, None, None, None, "x"),
                                   (OW.iso(NOW - 60), "broken", 10080, _rs, None, None, None, "x")], 1)
_c1 = OW.c_codex(NOW, RULES, {})
_cxs.readings = lambda *a, **k: ([(OW.iso(NOW - 3600), 90.0, 10080, _rs, None, None, None, "x"),
                                   (OW.iso(NOW + 86400), 0.0, 10080, OW.iso(NOW + 8 * 86400), None, None, None, "x")], 1)
_c2 = OW.c_codex(NOW, RULES, {})
_cxs.readings = lambda *a, **k: ([(OW.iso(NOW - 4 * 3600), 100.0, 10080, _rs, None, None, None, "x"),
                                   (OW.iso(NOW - 60), -1.0, 10080, _rs, None, None, None, "x")], 1)
_cn = OW.c_codex(NOW, RULES, {})
_cxs.readings = lambda *a, **k: ([(OW.iso(NOW - 3600), 90.0, 10080, _rs, None, None, None, "x"),
                                   (OW.iso(NOW - 60), 5.0, "10080", _rs, None, None, None, "x")], 1)
_ct = OW.c_codex(NOW, RULES, {})
check("codex: a newer record with a text window leaves the older reading a floor",
      _ct["codex.week_used_pct"]["m"] == "ESTIMATE" and _ct["codex.week_used_pct"]["v"] == 90.0, _ct["codex.week_used_pct"])
check("codex: negative usage is no reading; the older one stays, as a floor",
      _cn["codex.week_used_pct"]["v"] == 100.0 and _cn["codex.week_used_pct"]["m"] == "ESTIMATE", _cn["codex.week_used_pct"])
def _cxrun(*pts, reset=_rs):
    """c_codex over weekly readings given as (hours ago, used %)."""
    _cxs.readings = lambda *a, **k: ([(OW.iso(NOW - h * 3600), u, 10080, reset, None, None, None, "x") for h, u in pts], 1)
    return OW.c_codex(NOW, RULES, {})["codex.runway"]
_cbusy = _cxrun((10, 20.0), (5, 30.0), (0.5, 40.0))         # moving: the 24 h slope, 20% over 9.5 h
_cfl4 = _cxrun((22, 20.0), (18, 40.0), (8, 44.0), (4, 46.0))    # flat 4 h: 2% over the last 6 h
_cfl20 = _cxrun((23, 10.0), (20, 60.0))                     # yesterday's burst (16.7%/h), silent for 20 h
_cfl30 = _cxrun((35, 10.0), (30, 60.0))                     # silent past the 24 h window: no week average either
_cone = _cxrun((4, 30.0))                                   # one reading, 4 h ago, nothing before it
_cwob = _cxrun((12, 20.0), (5, 41.0), (2, 40.0), (1, 41.0))     # moved an hour ago: not flat
_cxs.readings = lambda *a, **k: ([(OW.iso(NOW - 12 * 3600), 20.0, 10080, _rs, None, None, None, "x"),
                                   (OW.iso(NOW - 8 * 3600), 40.0, 10080, _rs, None, None, None, "x"),
                                   (OW.iso(NOW - 60), "broken", 10080, _rs, None, None, None, "x")], 1)
_cnew = OW.c_codex(NOW, RULES, {})["codex.runway"]          # silent only because the newest record cannot be read
_cspent = _cxrun((30, 90.0), (10, 100.0))
_cdrop = _cxrun((9, 50.0), (7, 20.0), (4, 20.0))             # the window fell: never a negative rate
_cquiet = _cxrun((20, 1.0), (7, 5.0), (5, 8.0), (3.2, 11.0), (1, 11.0))    # burst inside the last 6 h, then flat 3.2 h
check("codex: a moving meter keeps the 24 h slope, MEASURED",
      _cbusy["m"] == "MEASURED" and _cbusy["x"]["rate_pct_h"] == round(20 / 9.5, 3), _cbusy)
check("codex: flat 4 h reads the last 6 h to now, not the 24 h slope",
      _cfl4["x"]["rate_pct_h"] == round(2 / 6, 3) and _cfl4["x"]["rate_from"] == "flat", _cfl4)
check("codex: a flat rate is marked: ESTIMATE, and the why says flat and names the spot blind to other machines",
      _cfl4["m"] == "ESTIMATE" and "flat since" in _cfl4["why"] and "elsewhere" in _cfl4["why"], _cfl4)
check("codex: yesterday's burst no longer haunts a silent 20 h (no burn, capped)",
      _cfl20["v"] == 10.0 and _cfl20["x"]["rate_pct_h"] == 0 and _cfl20["m"] == "ESTIMATE", _cfl20)
check("codex: past the slope window a silent meter does not fall back to the week average",
      _cfl30["x"]["rate_from"] == "flat" and _cfl30["x"]["rate_pct_h"] == 0, _cfl30)
check("codex: one old reading counts as flat, zero burn since it", _cone["x"]["rate_pct_h"] == 0, _cone)
check("codex: a wobble that came back an hour ago is not flat", _cwob["m"] == "MEASURED", _cwob)
check("codex: a spent quota stays 0 however flat", _cspent["v"] == 0.0, _cspent)
check("codex: a falling meter is no burn, never negative", _cdrop["x"]["rate_pct_h"] == 0, _cdrop)
check("codex: a meter gone quiet never reads a higher burn than its 24 h slope (2026-12-21: 1.43 -> 0.64 false RUNWAY_LOW)",
      _cquiet["x"]["rate_pct_h"] == round(10 / 19, 3) and _cquiet["v"] > 1, _cquiet)
_ctick = _cxrun((19, 1.0), (15, 16.0), (11, 19.0), (7.3, 20.0), (0.6, 21.0), (0.59, 20.0), (0.3, 21.0))  # burst, quiet, one point (and its jitter)
check("codex: a one-point tick after a quiet spell keeps the recent burn, not the burst (2026-12-27: 10.0 -> 0.51 false RUNWAY_LOW)",
      _ctick["x"]["rate_from"] == "flat" and _ctick["x"]["rate_pct_h"] == round(1 / 6, 3) and "flat since" in _ctick["why"], _ctick)
_ctwo = _cxrun((19, 1.0), (15, 16.0), (11, 19.0), (7.3, 20.0), (0.3, 22.0))
check("codex: two points inside flat_h are a burn again, the 24 h slope", _ctwo["x"]["rate_from"] != "flat", _ctwo)
check("flat_rate: moved inside flat_h -> None", OW.flat_rate([(NOW - 7200, 5.0), (NOW - 60, 6.0)], NOW, 3, 6) is None)
check("flat_rate: no reading before the window: span runs from the first reading to now",
      OW.flat_rate([(NOW - 5 * 3600, 5.0), (NOW - 4 * 3600, 15.0)], NOW, 3, 6) == (2.0, NOW - 4 * 3600))
check("codex: an unreadable newer record is not flatness",
      _cnew["m"] == "ESTIMATE" and _cnew["x"]["rate_from"] != "flat" and _cnew["x"]["rate_pct_h"] == 5.0, _cnew)
# The server's own percent (account_resets polls it each 15 min): an idle Codex writes no rollout, yet it was read.
# 2026-12-23: rollouts silent 7.8 h read ESTIMATE 84 while the server had said 85 for half an hour.
_srv = TMP / "account_resets" / "series.jsonl"
_srv.parent.mkdir(parents=True, exist_ok=True)
def _server(*rows, extra=""):
    _srv.write_text("".join(json.dumps({"ts": OW.iso(NOW - h * 3600), "codex_meters": m}) + "\n" for h, m in rows) + extra)
_rse = OW.epoch(_rs)
def _cxall(*pts):
    _cxrun(*pts)
    return OW.c_codex(NOW, RULES, {})
_server((7, {"codex primary": [84, _rse]}), (0.6, {"codex primary": [85, _rse]}), (0.1, {"codex primary": [85, _rse]}))
_csv = _cxall((8, 84.0))
_server((7, {"codex primary": [84, _rse]}), (3.5, {"codex primary": [84, _rse]}), (0.1, {"codex primary": [84, _rse]}))
_csf = _cxall((8, 84.0))
_server((7, {"codex primary": [84, _rse]}), (0.1, {}), extra='{"ts": "torn')
_csb = _cxall((8, 84.0))
_server((0.1, {"codex_other primary": [3, _rse], "codex primary": ["x", _rse]}), (-24, {"codex primary": [1, _rse]}))
_cso = _cxall((8, 84.0))
_server((0.1, {"codex primary": [85, _rse]}))
OW.codex_dirs = lambda: [str(TMP / "no_sessions")]
_csn = OW.c_codex(NOW, RULES, {})
OW.codex_dirs = lambda: [str(TMP)]
_srv.unlink()
check("codex: the server's newer percent is the reading, MEASURED, past a silent rollout",
      _csv["codex.week_used_pct"]["v"] == 85.0 and _csv["codex.week_used_pct"]["m"] == "MEASURED", _csv)
check("codex: a flat meter that the server was asked about is a MEASURED flat, not blind to other machines",
      _csf["codex.runway"]["m"] == "MEASURED" and _csf["codex.runway"]["x"]["rate_from"] == "flat"
      and "unseen" not in str(_csf["codex.runway"]), _csf["codex.runway"])
check("codex: a server that did not answer, and a torn line, measure nothing: the old reading stays a floor",
      _csb["codex.week_used_pct"]["m"] == "ESTIMATE" and _csb["codex.runway"]["m"] == "ESTIMATE", _csb)
check("codex: another limit's percent, a text percent and a row from tomorrow are not the reading",
      _cso["codex.week_used_pct"]["v"] == 84.0 and _cso["codex.week_used_pct"]["m"] == "ESTIMATE", _cso)
check("codex: no sessions folder on this machine, the server alone is a reading",
      _csn["codex.week_used_pct"]["v"] == 85.0 and _csn["codex.week_used_pct"]["m"] == "MEASURED", _csn)
OW.codex_dirs = _dirs
if _cxm is not None:
    sys.modules["csuite_codex_limits"] = _cxm
else:
    del sys.modules["csuite_codex_limits"]
check("codex: a newer broken record leaves the older reading an ESTIMATE, said aloud",
      _c1["codex.week_used_pct"]["v"] == 90.0 and _c1["codex.week_used_pct"]["m"] == "ESTIMATE", _c1["codex.week_used_pct"])
check("codex: a record from tomorrow is not the reading", _c2["codex.week_used_pct"]["v"] == 90.0
      and _c2["codex.week_used_pct"]["m"] == "ESTIMATE", _c2["codex.week_used_pct"])
_sj = OW.systemctl_json
def _nofail(*a):
    if a[0] == "list-units":
        raise RuntimeError("down")
    return [{"unit": "t", "next": 1}]
OW.systemctl_json = _nofail
try:
    _t = OW.c_timers(NOW, RULES, {})
finally:
    OW.systemctl_json = _sj
check("timers: list-units failing still reads the timers", _t["timers.failed_units"]["m"] == "UNMEASURED"
      and _t["timers.overdue_timers"]["v"] == 1, _t)
_rx = copy.deepcopy(RULES)
del _rx["run"]
_fl = OW.andon({"disk.root_free_gb": OW.M(5.0, "GB")}, {}, {}, _rx, NOW)
check("andon: a missing rule section is one flag, and the other rules still run",
      len([f for f in _fl if f["rule"] == "bad_rule"]) == 1 and [f for f in _fl if f["rule"] == "bad_rule"][0]["key"] == "rules.run"
      and any(f["key"] == "disk.root_free_gb" and f["rule"] != "bad_rule" for f in _fl), _fl[:3])
_rx = copy.deepcopy(RULES)
del _rx["alarm"]
OW.run(now=NOW + 60, rules=_rx, families={"v3"})
_dg = (OW.ops_dir() / "digest.md").read_text(encoding="utf-8")
check("run: a missing alarm section is said aloud, and the digest goes out", "NO ALARM CAN BE FILED" in _dg, _dg[:300])
_aj = OW.atomic_json
def _full(path, obj):
    if str(path).endswith("last_measured.json"):
        raise OSError(28, "No space left on device")
    return _aj(path, obj)
OW.atomic_json = _full
_ra = OW.run_alarms
_ran = []
OW.run_alarms = lambda *a, **k: (_ran.append(1), _ra(*a, **k))[1]
try:
    OW.run(now=NOW + 70, rules=RULES, families={"v3"})
finally:
    OW.atomic_json, OW.run_alarms = _aj, _ra
check("run: a full disk at last_measured.json still runs the alarms", _ran == [1], _ran)
_rp = TMP / "rules_torn.json"
_rp.write_text(json.dumps({"series_days": 8}), encoding="utf-8")
OW.load_rules(_rp)
_rp.write_text('{"series_days": 8, ', encoding="utf-8")
_lr = OW.load_rules(_rp)
check("rules: a torn file falls back to the last good copy, said aloud", _lr.get("series_days") == 8 and _lr.get("_load_error"), _lr)
_rp.write_text("[1]", encoding="utf-8")
check("rules: a list root is torn too", OW.load_rules(_rp).get("_load_error"))
_rp.write_text(json.dumps({"series_days": 8, "silent": {"default_h": 24}, "band": {"k_sigma": 3}}), encoding="utf-8")
OW.load_rules(_rp)
for _bad in ('"silent": {"default_h": 1e309}', '"band": {"k_sigma": 1e309}', '"band": {"k_sigma": NaN}',
             '"targets": [{"max": -Infinity}]'):
    _rp.write_text('{"series_days": 8, %s}' % _bad, encoding="utf-8")
    _lr = OW.load_rules(_rp)
    check("rules: a nonfinite limit is a bad write, last good copy in use, said aloud (%s)" % _bad,
          _lr.get("_load_error") and "rules." in _lr["_load_error"] and _lr["silent"]["default_h"] == 24, _lr)
_dj = {"result": {"outcome": {"status": "INVALID"}}, "job": {}}
check("steve: an outcome that is no string is no outcome", OW.outcome_of(_dj) is None and OW.outcome_of({"result": {"outcome": "DONE"}}) == "DONE")
OW.qhome = lambda: _q2
wj(_q2 / "steward.json", {"epoch": NOW - 60, "state": "RUNNING", "fault": False, "reason": 42})
try:
    _s = OW.c_steve(NOW, RULES, {})
finally:
    OW.qhome = _qh
check("steve: a numeric reason costs nothing", _s["steve.state"]["m"] == "MEASURED", _s["steve.state"])
import ops_ledger as _pc  # noqa: E402
_rl, _si = _pc.read_ledger, OW.steve_incident_unclaimed
def _boom(*a):
    raise TypeError("bad steve_incident")
_pc.read_ledger, OW.steve_incident_unclaimed = (lambda *a, **k: []), _boom
try:
    _f = OW.c_flow(NOW, RULES, {})
finally:
    _pc.read_ledger, OW.steve_incident_unclaimed = _rl, _si
check("flow: a bad steve_incident rule costs its own reading, the family's others survive",
      _f["steve.incident_unclaimed_min"]["m"] == "UNMEASURED" and any(k.startswith("flow.") and p["m"] == "MEASURED" for k, p in _f.items()), _f)
_rx = copy.deepcopy(RULES)
_rx["targets"] = [{"key": "disk.root_free_bg", "op": "<", "value": 210, "alarm": False, "tag": "T_X", "title_field": None, "marks": ["MEASURED"]}]
_cs = dict(OW.COLLECTORS)
OW.COLLECTORS.clear()
OW.COLLECTORS["disk"] = lambda now, rules, ctx: {"disk.root_free_gb": OW.M(500.0, "GB")}
OW.ORDER, _od = ("disk",), OW.ORDER
try:
    _dg = OW.run(now=NOW + 80, rules=_rx, filer=None)
    _txt = (OW.ops_dir() / "flags.json").read_text(encoding="utf-8")
finally:
    OW.ORDER = _od
    OW.COLLECTORS.clear()
    OW.COLLECTORS.update(_cs)
check("run: a target key matching no reading is said aloud", "matches no reading" in _txt, _txt[:300])
_sp = OW.series_path("steve")
_sp.parent.mkdir(parents=True, exist_ok=True)
_T0 = NOW + 7200
OW.COLLECTORS["steve"] = lambda now, rules, ctx: {"steve.lane_word": OW.M("RUNNING", "steward state")}
_rq = copy.deepcopy(RULES)
_rq["targets"] = []
_rq["silent"] = {"keys": ["steve.lane_word"], "skip": [], "per_key": {}, "default_h": 1}
OW.run(now=_T0, rules=_rq, families={"steve"})
OW.COLLECTORS["steve"] = lambda now, rules, ctx: {"steve.lane_word": OW.U("gone")}
OW.run(now=_T0 + 3 * 3600, rules=_rq, families={"steve"})
OW.COLLECTORS.update(_cs)
_txt = (OW.ops_dir() / "flags.json").read_text(encoding="utf-8")
check("silent: a state string that went unmeasured raises the flag, through run", '"silent"' in _txt and "steve.lane_word" in _txt, _txt[:300])
# the string's own first pass must reach last_measured.json: a later pass past series_days has nothing else to read
_ops_keep = os.environ["RM_OPS_WATCH_DIR"]
os.environ["RM_OPS_WATCH_DIR"] = str(TMP / "ops_silence_persist")
try:
    OW.COLLECTORS["steve"] = lambda now, rules, ctx: {"steve.lane_word": OW.M("RUNNING", "steward state")}
    OW.run(now=_T0, rules=_rq, families={"steve"})
    OW.COLLECTORS["steve"] = lambda now, rules, ctx: {"steve.lane_word": OW.U("gone")}
    OW.run(now=_T0 + (_rq.get("series_days", 8) + 2) * 86400, rules=_rq, families={"steve"})
    OW.COLLECTORS.update(_cs)
    _txt = (OW.ops_dir() / "flags.json").read_text(encoding="utf-8")
    check("silent: a state string measured once, then blind past series_days, raises the flag",
          '"silent"' in _txt and "steve.lane_word" in _txt, _txt[:300])
finally:
    os.environ["RM_OPS_WATCH_DIR"] = _ops_keep
_fp = OW.series_path("steve")
with open(_fp, "a", encoding="utf-8") as _fh:
    _fh.write(json.dumps({"t": _T0 + 400 * 86400, "ts": "x", "points": {"steve.lane_word": OW.M("RUNNING", "s")}}) + "\n")
OW.COLLECTORS["steve"] = lambda now, rules, ctx: {"steve.lane_word": OW.U("gone")}
OW.run(now=_T0 + 4 * 3600, rules=_rq, families={"steve"})
OW.COLLECTORS.update(_cs)
_txt = (OW.ops_dir() / "flags.json").read_text(encoding="utf-8")
check("silent: a series row from the future does not read as just measured", '"silent"' in _txt, _txt[:300])
_rp.write_text(json.dumps({"series_days": 8}), encoding="utf-8")
OW.load_rules(_rp)
_rp.write_text(json.dumps({"series_days": "8"}), encoding="utf-8")
_lr = OW.load_rules(_rp)
check("rules: a string series_days is torn, and never becomes the last good copy",
      _lr.get("series_days") == 8 and _lr.get("_load_error") and OW.read_json(OW.ops_dir() / "rules_last_good.json")["series_days"] == 8, _lr)
OW.qhome = lambda: _q2
wj(_q2 / "steward.json", {"epoch": NOW - 60, "state": "FAULT", "fault": None, "since": OW.iso(NOW - 3600), "reason": "x"})
try:
    _s = OW.c_steve(NOW, RULES, {})
finally:
    OW.qhome = _qh
check("steve: a null fault is unknown, never a healthy 0", _s["steve.fault_min"]["m"] == "UNMEASURED", _s["steve.fault_min"])
_ap2 = OW.ops_dir() / "alarms.json"
_ap2.write_text(json.dumps({"DISK_LOW:disk.root_free_gb": {"state": "OPEN", "item": "X_Y_Z", "clear_seen": "3", "since": OW.iso(NOW)}}), encoding="utf-8")
_st = OW.run_alarms({"disk.root_free_gb": OW.M(500.0, "GB")}, RULES, NOW, set(), None)
check("alarm: a string clear_seen restarts the count instead of crashing", _st.get("DISK_LOW:disk.root_free_gb", {}).get("clear_seen") == 1, _st)
check("testing: a string FAIL count is unreadable, not a catch", OW.fail_count_unreadable({"result": {"counts": {"FAIL": "0"}}})
      and not OW.fail_count_unreadable({"result": {"counts": {"FAIL": 0}}}) and not OW.caught({"result": {"counts": {"FAIL": "0"}}, "job": {}}, {}, 24), "")
_rc = copy.deepcopy(RULES)
_rc.setdefault("alarm", {})["clear_passes"] = float("inf")
_ap2.write_text(json.dumps({"DISK_LOW:disk.root_free_gb": {"state": "OPEN", "item": "X_Y_Z", "since": OW.iso(NOW)}}), encoding="utf-8")
_st = OW.run_alarms({"disk.root_free_gb": OW.M(500.0, "GB")}, _rc, NOW, set(), None)
check("alarm: an infinite clear_passes falls back to 4, the alarm neither crashes nor clears at once",
      _st.get("DISK_LOW:disk.root_free_gb", {}).get("clear_seen") == 1, _st)
for _i in (2, 3):
    _st = OW.run_alarms({"disk.root_free_gb": OW.M(500.0, "GB")}, _rc, NOW + _i, set(), lambda t, c: {})
check("alarm: the fallback holds the alarm through three clear readings",
      _st.get("DISK_LOW:disk.root_free_gb", {}).get("clear_seen") == 3, _st)
_st = OW.run_alarms({"disk.root_free_gb": OW.M(500.0, "GB")}, _rc, NOW + 4, set(), lambda t, c: {})
check("alarm: the fallback clears on the fourth", "DISK_LOW:disk.root_free_gb" not in _st, _st)
os.environ["RM_OPS_DISKS"] = "root=%s,d,=x,e=" % TMP
_d = OW.c_disk(NOW, RULES, {})
check("disk: a bad entry is its own UNMEASURED disk, the good one still reads",
      _d["disk.root_free_gb"].get("m") == "MEASURED" and _d["disk.d_free_gb"].get("m") == "UNMEASURED"
      and _d["disk.bad2_free_gb"].get("m") == "UNMEASURED" and _d["disk.e_used_gb"].get("m") == "UNMEASURED", _d)
os.environ["RM_OPS_DISKS"] = "root=%s" % TMP
_saved = {k: os.environ.pop(k, None) for k in ("RM_OPS_ALARM_CLONE", "RM_OPS_ALARM_PARENT")}
for _rc in ({k: v for k, v in RULES.items() if k != "alarm"},
            dict(RULES, alarm={k: v for k, v in RULES["alarm"].items() if k not in ("clone", "parent")})):
    _ap2.write_text("{}", encoding="utf-8")
    _st = OW.run_alarms({"disk.root_free_gb": OW.M(0.0, "GB")}, _rc, NOW, set(), OW.real_filer)
    _e = _st.get("DISK_LOW:disk.root_free_gb", {})
    check("alarm: no filing settings cost filing only: PENDING with the error on it",
          _e.get("state") == "PENDING" and "filer raised" in str(_e.get("error")), _st)
for _k, _v in _saved.items():
    if _v is not None:
        os.environ[_k] = _v
_rd = copy.deepcopy(RULES)
_sv = OW.COLLECTORS["disk"]
def _dead(*a):
    raise RuntimeError("source gone")
OW.COLLECTORS["disk"] = _dead
OW.series_path("disk").unlink(missing_ok=True)
OW.run(now=NOW + 90, rules=_rd, families={"disk"})
OW.COLLECTORS["disk"] = _sv
_fl = json.loads((OW.ops_dir() / "flags.json").read_text(encoding="utf-8"))["flags"]
check("run: a collector with no history left is still flagged by name",
      [f for f in _fl if f["rule"] == "collector" and f["key"] == "disk._collector" and "source gone" in f["detail"]], _fl[:3])
_run = OW.subprocess.run
def _tps(ratio, stalls, smax):
    OW.subprocess.run = lambda *a, **k: types.SimpleNamespace(returncode=0, stdout=json.dumps({"summary": {
        "coverage": "FRESH", "ratioMedian": ratio, "stalls": stalls, "stallMaxS": smax}}), stderr="")
    try:
        return OW.c_tps(NOW, RULES, {})
    finally:
        OW.subprocess.run = _run
_t = _tps("fast", "2", "x")
check("tps: text from the recorder is UNMEASURED in all three readings",
      all(_t[k].get("m") == "UNMEASURED" for k in ("tps.ratio_median", "tps.stalls", "tps.stall_max_s")), _t)
_t = _tps(0.9, 2, 1.5)
check("tps: numbers still read MEASURED",
      all(_t[k].get("m") == "MEASURED" for k in ("tps.ratio_median", "tps.stalls", "tps.stall_max_s")), _t)
_gh = OW.game_health
OW.game_health = lambda now: {"game.health_probe": OW.M(1, "probe")}
OW.subprocess.run = lambda *a, **k: types.SimpleNamespace(returncode=2, stdout="", stderr="boom")
try:
    _t = OW.c_tps(NOW, RULES, {})
finally:
    OW.subprocess.run, OW.game_health = _run, _gh
check("tps: a failed recorder keeps the game-health readings and reads its own three UNMEASURED",
      _t.get("game.health_probe", {}).get("m") == "MEASURED"
      and all(_t[k].get("m") == "UNMEASURED" for k in ("tps.ratio_median", "tps.stalls", "tps.stall_max_s")), _t)
# RIMMANDRAKE_MAKE_A_GAME_S_SPEED_INDEPENDENT_OF_THE_WINDOWS: standing check alarms when a driven graphical game reads ~3.8 fps
def _tps_driven(locks, fps_by_game):
    def _fake_run(argv, **kw):
        s = " ".join(str(x) for x in argv)
        if "game_lock.py" in s:
            return types.SimpleNamespace(returncode=0, stdout=json.dumps({"games": locks}), stderr="")
        if "--game" in argv:
            gname = argv[argv.index("--game") + 1]
            info = fps_by_game.get(gname)
            if info is None:
                return types.SimpleNamespace(returncode=4, stdout="", stderr="no data")
            return types.SimpleNamespace(returncode=0, stdout=json.dumps({"summary": info}), stderr="")
        return types.SimpleNamespace(returncode=0, stdout=json.dumps({"summary": {
            "coverage": "FRESH", "ratioMedian": 0.98, "fpsMedian": 60.0, "stalls": 0, "stallMaxS": 0.0}}), stderr="")
    OW.game_health = lambda now: {}
    OW.subprocess.run = _fake_run
    try:
        return OW.c_tps(NOW, RULES, {})
    finally:
        OW.subprocess.run, OW.game_health = _run, _gh
_t_slow = _tps_driven(
    [{"name": "ArchBig", "game": "a", "state": "HELD", "purpose": "live walk"},
     {"name": "ArchSmall", "game": "b", "state": "FREE", "purpose": ""}],
    {"ArchBig": {"coverage": "FRESH", "ratioMedian": 0.13, "fpsMedian": 3.8, "stalls": 0, "stallMaxS": 0.0}},
)
_fl_slow = OW.andon(_t_slow, {}, {}, RULES, NOW)
check("tps: driven graphical game at 3.8 fps measures tps.driven_fps_min=3.8 and raises DRIVEN_GAME_LOW_FPS",
      _t_slow.get("tps.driven_fps_min", {}).get("m") == "MEASURED"
      and _t_slow["tps.driven_fps_min"].get("v") == 3.8
      and any(f.get("rule") == "target" and f.get("tag") == "DRIVEN_GAME_LOW_FPS" for f in _fl_slow),
      (_t_slow.get("tps.driven_fps_min"), _fl_slow))
_t_fast = _tps_driven(
    [{"name": "ArchBig", "game": "a", "state": "HELD", "purpose": "live walk"}],
    {"ArchBig": {"coverage": "FRESH", "ratioMedian": 0.99, "fpsMedian": 58.0, "stalls": 0, "stallMaxS": 0.0}},
)
_fl_fast = OW.andon(_t_fast, {}, {}, RULES, NOW)
check("tps: driven graphical game at 58 fps stays quiet on DRIVEN_GAME_LOW_FPS",
      _t_fast.get("tps.driven_fps_min", {}).get("v") == 58.0
      and not any(f.get("tag") == "DRIVEN_GAME_LOW_FPS" for f in _fl_fast),
      (_t_fast.get("tps.driven_fps_min"), _fl_fast))
_t_idle = _tps_driven(
    [{"name": "ArchBig", "game": "a", "state": "FREE", "purpose": ""},
     {"name": "SteveH1", "game": "h", "state": "HELD", "purpose": "headless run"}],
    {"ArchBig": {"coverage": "FRESH", "ratioMedian": 0.13, "fpsMedian": 3.8, "stalls": 0, "stallMaxS": 0.0},
     "SteveH1": {"coverage": "FRESH", "ratioMedian": 0.95, "fpsMedian": 1.0, "stalls": 0, "stallMaxS": 0.0}},
)
_fl_idle = OW.andon(_t_idle, {}, {}, RULES, NOW)
check("tps: undriven graphical game or driven headless game reads UNMEASURED and does not alarm",
      _t_idle.get("tps.driven_fps_min", {}).get("m") == "UNMEASURED"
      and not any(f.get("tag") == "DRIVEN_GAME_LOW_FPS" for f in _fl_idle),
      (_t_idle.get("tps.driven_fps_min"), _fl_idle))
_qd = TMP / "q_unlistable"
_qd.mkdir(exist_ok=True)
(_qd / "a.json").write_text("{}", encoding="utf-8")
(_qd / "b.txt").write_text("", encoding="utf-8")
check("queues: _mtimes lists by pattern, and an absent dir holds nothing",
      len(OW._mtimes(_qd, "*.json")) == 1 and OW._mtimes(TMP / "q_absent", "*.json") == [])
_ld = OW.os.listdir
def _denied(d):
    raise PermissionError(13, "Permission denied", str(d))
OW.os.listdir = _denied
try:
    OW._mtimes(_qd, "*.json")
    check("queues: a dir that cannot be listed raises, never a calm empty", False)
except PermissionError:
    check("queues: a dir that cannot be listed raises, never a calm empty", True)
finally:
    OW.os.listdir = _ld
_rows = [{"seat": "S", "do": "ring", "at": OW.iso(NOW - 600), "ring_id": "r1", "idle_since": NOW - 700},
         {"seat": "S", "do": "ring", "at": OW.iso(NOW + 60), "ring_id": "r2", "idle_since": NOW + 50}]
check("seats: the open ring must be in the run read at now, not a row from after it",
      OW.st_idle_since(_rows, "S", {"ring": {"ring_id": "r2"}}, NOW) is None
      and OW.st_idle_since(_rows, "S", {"ring": {"ring_id": "r1"}}, NOW) == (NOW - 700, 1))
check("seats: idle again after work, no ring yet, is not idle with work (nh_streak outlives the busy spell)",
      OW.st_idle_since(_rows, "S", {"nh_streak": 2, "idle_since": NOW - 60}, NOW) is False
      and OW.st_idle_since(_rows, "S", {"nh_streak": 2, "idle_since": NOW - 700}, NOW) == (NOW - 700, 1))
_rr = copy.deepcopy(RULES)
_rok = [k for k in OW.ranges_of(_rr) if k.startswith(OW.REPORT_ONLY)]
if _rok:
    _rr.setdefault("targets", []).append({"key": "*." + _rok[0].rsplit(".", 1)[-1], "op": ">", "value": 1, "alarm": True})
check("ranges: a wildcard target that reaches a real report-only metric is refused (RO1)",
      bool(_rok) and any("RO1" in x for x in OW.ranges_problems(_rr)), (_rok, OW.ranges_problems(_rr)))
for _bad in (True, [[]]):
    _rr = copy.deepcopy(RULES)
    _k0 = sorted(OW.ranges_of(_rr))[0]
    OW.ranges_of(_rr)[_k0]["idle_if"] = _bad
    check("ranges: idle_if %r is a refused shape, not a crash" % (_bad,),
          any("idle_if" in x for x in OW.ranges_problems(_rr)), OW.ranges_problems(_rr))
_tw = {"name": "OPS_ALARM_DIAGNOSE_SAME", "key": "a.b"}
_held = OW.alarm_prefix(_tw, "T1", "a.b", {}, "T1:a.b")
check("alarm: two exact-key rules with one name get two names",
      OW.alarm_prefix(_tw, "T2", "a.c", {"T1:a.b": {"name": _held}}, "T2:a.c") != _held
      and OW.alarm_prefix(_tw, "T1", "a.b", {"T1:a.b": {"name": _held}}, "T1:a.b") == _held, _held)
sys.path.insert(0, str(Path(OW.__file__).parent / "testq"))
import schema as _schema  # noqa: E402
check("steve: the outcome words are the schema's", tuple(OW.OUTCOMES) == tuple(_schema.OUTCOMES), _schema.OUTCOMES)
check("steve: a misspelt outcome is no outcome", OW.outcome_of({"result": {"outcome": "INVALD"}}) is None)
OW.qhome = lambda: _q2
wj(_q2 / "steward.json", {"epoch": NOW - 50 * 60, "state": "RUNNING", "fault": False, "since": None})
wj(_q2 / "steward_watch.json", {"epoch": NOW + 86400})
try:
    _s = OW.c_steve(NOW, RULES, {})
finally:
    OW.qhome = _qh
check("steve: a watcher from the future does not hide the stall", _s["steve.unowned_stall_min"]["m"] == "MEASURED" and _s["steve.unowned_stall_min"]["v"] > 0, _s["steve.unowned_stall_min"])
check("patterns: a bare string is one key, not its characters", OW.matches("a.b", "a.*") and not OW.matches("a", "a.*"))
check("v3: a reason that is no string still renders", isinstance(OW.c_v3(NOW, {"v3_owed": {"k": {"reason": "x"}}}, {})["v3.k"]["why"], str))
# STEVE_SEATS_FIX_DIE_ON_REBOOT: both seats back after a boot, or an alarm through the ledger and the Conductor log.
_cfg = RULES["steve_seats"]
_probe_real, _run_real = OW.steve_seat_probe, OW.subprocess.run


def _ssh_says(out):
    OW.subprocess.run = lambda *a, **k: subprocess.CompletedProcess(a, 0, out, "")
    try:
        return _probe_real(_cfg)
    finally:
        OW.subprocess.run = _run_real


check("seats: the probe reads uptime and the seats that answered", _ssh_says("120\nup seat-runner\nprobe-done\n") == (True, 120, {"seat-runner"}))
check("seats: a probe cut short is no reading, not absent seats", _ssh_says("120\nup seat-runner\n")[0] is False)
_seen_t = []


def _ssh_in_beat(left):
    """steve_seat_probe with METRONOME_DEADLINE `left` s away -> (result, the ssh timeout it asked for or None)."""
    _seen_t.clear()
    _old = os.environ.get("METRONOME_DEADLINE")
    os.environ["METRONOME_DEADLINE"] = str(time.time() + left)
    OW.subprocess.run = lambda *a, **k: (_seen_t.append(k.get("timeout")),
                                         subprocess.CompletedProcess(a, 0, "120\nprobe-done\n", ""))[1]
    try:
        return _probe_real(_cfg), (_seen_t or [None])[0]
    finally:
        OW.subprocess.run = _run_real
        if _old is None:
            os.environ.pop("METRONOME_DEADLINE", None)
        else:
            os.environ["METRONOME_DEADLINE"] = _old


_r, _t = _ssh_in_beat(15)
check("seats: inside a beat the ssh ends before the beat's kill, so a hung host still reads unreachable",
      _t is not None and _t <= 15 - OW.SEAT_PROBE_RESERVE_S + 0.5 and _r[0] is True, (_r, _t))
_r, _t = _ssh_in_beat(1)
check("seats: a beat with no room left probes nothing and reads no reading, not an unreachable machine",
      _r == (None, None, set()) and _t is None, (_r, _t))
check("seats: both seats are named and the ready text covers both screens",
      set(_cfg["seats"]) == {"seat-server", "seat-runner"} and re.search(_cfg["ready"], "✔ Connected · Capacity: 1/32")
      and re.search(_cfg["ready"], "/remote-control is active"))
# OPS_STEVE_SEATS_RESTORE_QTWK_NZXC (2026-12-01): an interactive seat's "/remote-control is active" banner scrolls off
# the visible pane once it talks; the footer pill stays ("/rc active", shortened to "/rc" after 5 shows; else
# "/rc reconnecting", "/rc failed", "/rc connecting…"). The probe's own grep -E decides, so the test runs grep -E.
_FOOT = "  ⏵⏵ bypass permissions on (shift+tab to cycle)                                   %s   "


def _grep_ready(screen):
    return subprocess.run(["grep", "-qE", _cfg["ready"]], input=screen, text=True).returncode == 0


_talk = "● Mandrake, your message came through as just \"+\".\n  Then run /rc to continue this session\n"
for _pill, _up in (("/rc", True), ("/rc active", True), ("/rc failed", False), ("/rc reconnecting", False),
                   ("/rc connecting…", False), ("", False)):
    check("seats: an interactive seat whose banner scrolled off reads %s from its footer pill %r"
          % ("up" if _up else "absent", _pill), _grep_ready(_talk + _FOOT % _pill) is _up, _pill)


def _seats(reach, up, seen, now=NOW):
    OW.steve_seat_probe = lambda cfg: (reach, up, set(seen))
    try:
        return OW.c_steve_seats(now, RULES, {})["steve.seats_absent_min"]
    finally:
        OW.steve_seat_probe = _probe_real


_both = list(_cfg["seats"])
check("seats: both live reads 0", _seats(True, 9000, _both)["v"] == 0.0)
_p = _seats(True, 1200, ["seat-runner"])
check("seats: absent since the boot counts from the boot", _p["v"] == 20.0 and "seat-server" in _p["x"]["said"], _p)
_p = _seats(True, 1500, [], NOW + 300)
check("seats: the count holds across looks", _p["v"] == 25.0, _p)
check("seats: back up clears", _seats(True, 9000, _both, NOW + 600)["v"] == 0.0 and not (OW.ops_dir() / "steve_seats.json").exists())
_p = _seats(True, 90000, ["seat-server"])
check("seats: lost long after boot counts from the first look, so a switch of seconds cannot alarm", _p["v"] == 0.0, _p)
_seats(True, 9000, _both, NOW)
OW.steve_seat_probe = lambda cfg: (None, None, set())
try:
    check("seats: a beat with no room to probe writes no reading", OW.c_steve_seats(NOW, RULES, {}) == {})
finally:
    OW.steve_seat_probe = _probe_real
def _siblings_eat_the_beat():
    """STEVE_SEATS_FIX_SIBLINGS_EAT_THE_BEAT: a 5 s beat whose c_steve spends all but 1.5 s of it (less than the
    probe's reserve plus minimum) -> what c_steve_all says of the seats."""
    _old_env, _old_cs = os.environ.get("METRONOME_DEADLINE"), OW.c_steve
    dl = time.time() + 5
    os.environ["METRONOME_DEADLINE"] = str(dl)
    OW.c_steve = lambda now, rules, ctx: (time.sleep(max(0.0, dl - 1.5 - time.time())), {})[1]
    OW.subprocess.run = lambda *a, **k: subprocess.CompletedProcess(a, 0, "9000\nup seat-server\nup seat-runner\n"
                                                                     "probe-done\n", "")
    try:
        return OW.c_steve_all(NOW, RULES, {}).get("steve.seats_absent_min")
    finally:
        OW.subprocess.run, OW.c_steve = _run_real, _old_cs
        if _old_env is None:
            os.environ.pop("METRONOME_DEADLINE", None)
        else:
            os.environ["METRONOME_DEADLINE"] = _old_env


_p = _siblings_eat_the_beat()
check("seats: siblings that spend the whole beat do not starve the seat probe",
      _p is not None and _p["m"] == "MEASURED" and _p["v"] == 0.0, _p)
_p = _seats(False, None, [])
check("seats: a machine out of reach counts as absent, not silent", _p["m"] == "MEASURED" and _p["x"]["said"] == "unreachable", _p)
_p = _seats(False, None, [], NOW + 1200)
check("seats: and crosses the line", _p["v"] == 20.0, _p)
_seats(True, 9000, _both, NOW)
_clog = TMP / "conductor_log.md"
_r = json.loads(json.dumps(RULES))
_rows = [t for v in _r.values() if isinstance(v, list) for t in v if isinstance(t, dict) and t.get("key") == "steve.seats_absent_min"]
for _t in _rows:
    _t["conductor_log"] = str(_clog)
check("seats: the rule alarms and owes the Conductor", _rows and _rows[0]["alarm"] and _rows[0]["value"] == 10)
(OW.ops_dir() / "alarms.json").unlink(missing_ok=True)
OW.run_alarms({"steve.seats_absent_min": M(5.0)}, _r, NOW, known, filer_ok)
check("seats: under the line nothing is filed", not _clog.exists())
_st = OW.run_alarms({"steve.seats_absent_min": OW.M(20.0, "min", said="seat-server absent")}, _r, NOW, known, filer_ok)
_a = _st.get("STEVE_SEATS:steve.seats_absent_min") or {}
check("seats: over the line a ledger item is filed, naming the seat", _a.get("state") == "OPEN" and "seat-server absent" in (_a.get("title") or ""), _a)
check("seats: and the Conductor log has the line", _clog.exists() and _a.get("item", "?") in _clog.read_text() and "seat-server absent" in _clog.read_text())
# RIMMANDRAKE_ALARM_STEVEDESKTOP_RUNNER_SYNC_REFUSED_SIX_HOURS_UNSEEN: SteveDesktop's runners.json ok=False alarms
_rb = {}
# Exercise the exact SEAT_PROBE shell framing against a runners.json written WITHOUT a trailing newline
_rf = TMP / "runners_no_nl.json"
_rf.write_text('{"/home/mandrake/rm/dispatch": {"ok": false, "rc": 2, "why": "REFUSED: dirty"}}', encoding="utf-8")
_probe_snippet = OW.SEAT_PROBE.replace("/home/mandrake/rm/tip-check/runners.json", str(_rf))
_probe_tail = "\n".join(["echo 120", "echo up seat-runner"] + _probe_snippet.splitlines()[2:])
_sh_out = subprocess.run(["sh", "-c", _probe_tail], capture_output=True, text=True, check=True).stdout
OW.subprocess.run = lambda *a, **k: subprocess.CompletedProcess(a, 0, _sh_out, "")
try:
    _rp = _probe_real(_cfg, runners_out=_rb)
finally:
    OW.subprocess.run = _run_real
check("runner sync: probe parses no-trailing-newline runners.json via SEAT_PROBE framing without changing the 3-tuple",
      _rp == (True, 120, {"seat-runner"}) and isinstance(_rb.get("runners"), dict)
      and _rb["runners"]["/home/mandrake/rm/dispatch"]["ok"] is False, (_rp, _rb))
_rb_cut = {}
OW.subprocess.run = lambda *a, **k: subprocess.CompletedProcess(
    a, 0, "120\nup seat-runner\nrunners-start\n{}runners-end\nprobe-done\n", ""
)
try:
    _probe_real(_cfg, runners_out=_rb_cut)
finally:
    OW.subprocess.run = _run_real
check("runner sync: cut/fused runners framing sets runners_err (UNMEASURED, never silent empty)",
      _rb_cut.get("runners") is None and bool(_rb_cut.get("runners_err")), _rb_cut)
# RIMMANDRAKE_KEEP_GUARDIAN_S_SECOND_WORK_DISK_FROM_FILLING: ~/rmbig read 0 MB free at 4:26 AM PST 2026-12-27 and a run lost a
# command's output. The free room fell about 6 GB an hour for 9 h, and no line of the Conductor's log said so.
_WD = "steve.work_disk_free_gb"


def _disk_says(out):
    box = {}
    OW.subprocess.run = lambda *a, **k: subprocess.CompletedProcess(a, 0, "120\nup seat-runner\n%sprobe-done\n" % out, "")
    try:
        return _probe_real(_cfg, runners_out=box), OW.c_steve_work_disk(box).get(_WD)
    finally:
        OW.subprocess.run = _run_real


_wd_got, _wd_pt = _disk_says("rmbig-free 700000000\n")
check("work disk: the seat probe carries ~/rmbig's free room, in GB", _wd_got == (True, 120, {"seat-runner"})
      and _wd_pt["m"] == "MEASURED" and _wd_pt["v"] == 0.7, (_wd_got, _wd_pt))
for _wd_out in ("", "rmbig-free \n", "rmbig-free df: no such file\n"):
    _wd_pt = _disk_says(_wd_out)[1]
    check("work disk: no readable number is UNMEASURED, never 0 (%r)" % _wd_out, _wd_pt["m"] == "UNMEASURED", _wd_pt)
_wd_sh = [ln for ln in OW.SEAT_PROBE.splitlines() if "rmbig-free" in ln]
_wd_o = subprocess.run(["sh", "-c", _wd_sh[0].replace("/home/mandrake/rmbig", str(TMP))], capture_output=True, text=True).stdout if _wd_sh else ""
_wd_real = shutil.disk_usage(TMP).free
check("work disk: the probe's own shell line reads the disk", _wd_o.startswith("rmbig-free ") and
      abs(int(_wd_o.split()[1]) - _wd_real) < 2e9, (_wd_o, _wd_real))
_wd_o = subprocess.run(["sh", "-c", _wd_sh[0].replace("/home/mandrake/rmbig", str(TMP / "not_mounted"))], capture_output=True, text=True).stdout if _wd_sh else ""
check("work disk: a folder that is not there gives no number", _wd_o.split() == ["rmbig-free"], _wd_o)
_wd_rows = [t for t in json.loads((OW.HERE / "ops_watch_rules.json").read_text())["targets"] if t["key"] == _WD]
check("work disk: one rule calls the Conductor, with hours left at the measured fall (6 GB an hour, 21 the worst)",
      len(_wd_rows) == 1 and _wd_rows[0]["op"] == "<" and _wd_rows[0]["value"] >= 20 and _wd_rows[0]["alarm"] and _wd_rows[0].get("conductor_log"), _wd_rows)
if _wd_rows:
    _dlog = TMP / "disk_log.md"
    _wd_rules = json.loads(json.dumps(RULES))
    _wd_rules["targets"] = [dict(_wd_rows[0], conductor_log=str(_dlog))]
    (OW.ops_dir() / "alarms.json").unlink(missing_ok=True)
    OW.run_alarms({_WD: OW.c_steve_work_disk({"rmbig_free": 26.9e9})[_WD]}, _wd_rules, NOW, known, filer_ok)
    check("work disk: over the line nothing is said", not _dlog.exists())
    OW.run_alarms({_WD: OW.c_steve_work_disk({"rmbig_free": 19.4e9})[_WD]}, _wd_rules, NOW, known, filer_ok)
    check("work disk: under the line the Conductor's log says how much is left", _dlog.exists() and "19.4" in _dlog.read_text(),
          _dlog.read_text() if _dlog.exists() else None)
    (OW.ops_dir() / "alarms.json").unlink(missing_ok=True)
_ok_runners = {"/home/mandrake/rm/dispatch": {"ok": True}}
_bad_runners = {"/home/mandrake/rm/dispatch": {"ok": False, "rc": 2, "why": "REFUSED: dirty"}}
_r0 = OW.c_steve_runner_sync(NOW, RULES, {}, runners=_ok_runners).get("steve.runner_sync_fail_min")
check("runner sync: ok=True reads 0.0", _r0 and _r0["m"] == "MEASURED" and _r0["v"] == 0.0, _r0)
_r1 = OW.c_steve_runner_sync(NOW, RULES, {}, runners=_bad_runners).get("steve.runner_sync_fail_min")
check("runner sync: first refusal starts fail_since at 0.0 with refusal line",
      _r1 and _r1["m"] == "MEASURED" and _r1["v"] == 0.0 and "REFUSED: dirty" in (_r1["x"].get("said") or ""), _r1)
_r2 = OW.c_steve_runner_sync(NOW + 1200, RULES, {}, runners=_bad_runners).get("steve.runner_sync_fail_min")
check("runner sync: refusal persisting 20 min reads 20.0", _r2 and _r2["m"] == "MEASURED" and _r2["v"] == 20.0, _r2)
_r3 = OW.c_steve_runner_sync(NOW + 1500, RULES, {}, runners=_ok_runners).get("steve.runner_sync_fail_min")
check("runner sync: recovery clears fail_since back to 0.0",
      _r3 and _r3["v"] == 0.0 and not (OW.ops_dir() / "steve_runner_sync.json").exists(), _r3)
_ru = OW.c_steve_runner_sync(NOW, RULES, {}, runners=None, runners_err="runners.json absent").get("steve.runner_sync_fail_min")
check("runner sync: unreadable/absent runners.json reads UNMEASURED, never 0", _ru and _ru["m"] == "UNMEASURED", _ru)
_rs_rows = [t for v in _r.values() if isinstance(v, list) for t in v if isinstance(t, dict) and t.get("key") == "steve.runner_sync_fail_min"]
for _t in _rs_rows:
    _t["conductor_log"] = str(_clog)
check("runner sync: the rule alarms and owes the Conductor", _rs_rows and _rs_rows[0]["alarm"] and _rs_rows[0]["value"] == 15)
(OW.ops_dir() / "alarms.json").unlink(missing_ok=True)
_rst = OW.run_alarms({"steve.runner_sync_fail_min": OW.M(20.0, "min", said="/home/mandrake/rm/dispatch (rc 2): REFUSED: dirty")}, _r, NOW, known, filer_ok)
_ra = _rst.get("STEVE_RUNNER_SYNC:steve.runner_sync_fail_min") or {}
check("runner sync: over the line a ledger item is filed naming the refusal",
      _ra.get("state") == "OPEN" and "REFUSED: dirty" in (_ra.get("title") or ""), _ra)
# rerun_at_main: HEAD == origin/main is not enough, a dirty working tree is not the code main holds
_rg = TMP / "rerun_git"
_signing_config = TMP / "signing.gitconfig"
_signing_config.write_text("[commit]\n\tgpgsign = true\n[gpg]\n\tprogram = /bin/false\n")
with patch.dict(os.environ, {"GIT_CONFIG_GLOBAL": str(_signing_config)}):
    _genv = dict(_GITENV, GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@t",
                 GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@t")


def _g(*a, cwd=None):
    subprocess.run(["git", *a], cwd=str(cwd or _rg), env=_genv, check=True, capture_output=True, text=True, timeout=60)


# The dispatch timer has fetched the claim; both worktrees and Bench's own ref still predate it.
_dispatch, _bench = TMP / "ledger-dispatch", TMP / "ledger-bench"
_ledger = _dispatch / "infrastructure/state/ledger"
_ledger.mkdir(parents=True)
_g("init", "-q", "-b", "main", cwd=_dispatch)
_incident = "STEVE_LANE_UNSTICK_FIXTURE_9A40"
_file = dict(event="file", id=_incident, seat="CONDUCTOR", title="Steve lane braked", kind="task",
             ts=OW.iso(NOW - 60 * 60), **{"for": "CONDUCTOR"})
(_ledger / "events.jsonl").write_text(json.dumps(_file) + "\n")
_g("add", "infrastructure/state/ledger/events.jsonl", cwd=_dispatch)
try:
    _g("commit", "-qm", "file incident", cwd=_dispatch)
except subprocess.CalledProcessError as _e:
    check("fixture git: commits ignore the user's signing config", False, _e.stderr)
    sys.exit(1)
check("fixture git: commits ignore the user's signing config", True)
_g("clone", "-q", str(_dispatch), str(_bench), cwd=TMP)
(_ledger / "events").mkdir()
_claim = dict(event="claim", id=_incident, seat="CONDUCTOR", ts=OW.iso(NOW - 60))
_lease = dict(_claim, event="lease", action="take", token="BENCH.fixture", expires=OW.iso(NOW + 3600))
(_ledger / "events/BENCH.jsonl").write_text("".join(json.dumps(e) + "\n" for e in (_lease, _claim, dict(_claim, event="start"))))
_g("add", "infrastructure/state/ledger/events/BENCH.jsonl", cwd=_dispatch)
_g("commit", "-qm", "claim incident", cwd=_dispatch)
_g("update-ref", "refs/remotes/origin/main", "HEAD", cwd=_dispatch)
_g("checkout", "-q", "--detach", "HEAD^", cwd=_dispatch)
_key = "steve.incident_unclaimed_min"
with patch.dict(os.environ, {"RM_OPS_RERUN_ROOT": str(_dispatch), "RM_OPS_WATCH_DIR": str(TMP / "ledger-ops")}), \
        patch.object(OW, "lane_fault_since", return_value=None), patch.object(OW, "ghost_runs_reading", return_value=OW.M(0)), \
        patch.object(_pc.read_ledger, "__defaults__", ([_bench],)):
    _reading = OW.c_flow(NOW, RULES, {})[_key]
    check("flow: the claim on dispatch origin/main reads 0 min through the collector",
          _reading["m"] == "MEASURED" and _reading["v"] == 0.0, _reading)
    _g("update-ref", "-d", "refs/remotes/origin/main", cwd=_dispatch)
    OW.run(now=NOW, rules=rules(targets=[]), families={"flow"})
    _points = OW.read_json(OW.ops_dir() / "status.json")["points"]
    _reading = _points.get(_key, {})
    check("flow: missing dispatch origin/main is UNMEASURED even on the first pass",
          _reading.get("m") == "UNMEASURED" and _reading.get("v") is None
          and "origin/main" in _reading.get("why", ""), _reading)


_g("init", "-q", "--bare", "-b", "main", str(_rg / "origin.git"), cwd=TMP)
_g("clone", "-q", str(_rg / "origin.git"), str(_rg / "w"), cwd=TMP)
_rw = _rg / "w"
(_rw / "src").mkdir()
(_rw / "src/t.py").write_text("x = 1\n")
_g("add", "src/t.py", cwd=_rw)
_g("commit", "-q", "-m", "t", cwd=_rw)
_g("push", "-q", "origin", "HEAD:main", cwd=_rw)
(_rw / "stub.md").write_text("untracked outside src\n")
_v = OW.rerun_at_main(["src/t.py"], 30, root=_rw)
check("rerun: a clean tree at origin/main reruns (untracked files outside src do not count)",
      "working tree" not in _v[1], _v)
(_rw / "src/t.py").write_text("x = 2\n")
_v = OW.rerun_at_main(["src/t.py"], 30, root=_rw)
check("rerun: a tracked edit is not origin/main: unmeasured, never green", _v[0] == "unmeasured" and "src/t.py" in _v[1], _v)
(_rw / "src/t.py").write_text("x = 1\n")
(_rw / "src/new.py").write_text("y = 1\n")
_v = OW.rerun_at_main(["src/t.py"], 30, root=_rw)
check("rerun: an untracked file under src is not origin/main either", _v[0] == "unmeasured" and "src/new.py" in _v[1], _v)
(_rw / "src/new.py").unlink()
# CD3 #1: an untracked *.py anywhere (a skill selftest's untracked sibling) runs too
(_rw / "skills/x").mkdir(parents=True)
(_rw / "skills/x/helper.py").write_text("z = 1\n")
_v = OW.rerun_at_main(["src/t.py"], 30, root=_rw)
check("rerun: an untracked .py outside src is not origin/main either", _v[0] == "unmeasured" and "helper.py" in _v[1], _v)
(_rw / "skills/x/helper.py").unlink()
# CD3 #2: a stand-in run_selftests.py; quiet it is green (the instrument can see green), moving HEAD mid-run it is not
_rsp = _rw / "src/RimMandrake/Utils/run_selftests.py"
_rsp.parent.mkdir(parents=True)
_rsp.write_text("print('RESULT: GREEN 1 passed')\n")
_g("add", str(_rsp.relative_to(_rw)), cwd=_rw)
_g("commit", "-q", "-m", "rs", cwd=_rw)
_g("push", "-q", "origin", "HEAD:main", cwd=_rw)
_v = OW.rerun_at_main(["src/t.py"], 60, root=_rw)
check("rerun: a clean checkout whose run prints GREEN is green (control)", _v[0] == "green", _v)
_rsp.write_text("import subprocess\nsubprocess.run(['git', '-c', 'user.name=t', '-c', 'user.email=t@t', 'commit', '-q', "
                "'--allow-empty', '-m', 'moved'], check=True)\nprint('RESULT: GREEN 1 passed')\n")
_g("commit", "-q", "-am", "rs2", cwd=_rw)
_g("push", "-q", "origin", "HEAD:main", cwd=_rw)
with patch.dict(os.environ, {k: _genv[k] for k in ("GIT_CONFIG_GLOBAL", "GIT_CONFIG_NOSYSTEM")}):
    _v = OW.rerun_at_main(["src/t.py"], 60, root=_rw)
check("rerun: HEAD moving during the run is unmeasured, never green", _v[0] == "unmeasured" and "moved" in _v[1], _v)
# OPS_ALARM_FIX_LOG_LINE_NEVER_RETRIED: the ledger filing succeeds but the Conductor log cannot be written. The alarm is
# OPEN (signal_watch skips OPEN), so a later pass must retry the line once the log can be written again
_cdir = TMP / "clog_missing_dir"
_sh_rm = __import__("shutil").rmtree
_sh_rm(_cdir, ignore_errors=True)
_clog2 = _cdir / "conductor.md"
for _t in _rows:
    _t["conductor_log"] = str(_clog2)
(OW.ops_dir() / "alarms.json").unlink(missing_ok=True)
_pts = {"steve.seats_absent_min": OW.M(20.0, "min", said="seat-server absent")}
_st = OW.run_alarms(_pts, _r, NOW, known, filer_ok)
_a = _st.get("STEVE_SEATS:steve.seats_absent_min") or {}
check("log retry: filed OPEN though the Conductor log could not be written", _a.get("state") == "OPEN" and not _clog2.exists(), _a)
check("log retry: the line is kept owed on the alarm", bool(_a.get("conductor_owed")), _a)
_cdir.mkdir(parents=True)
_st = OW.run_alarms(_pts, _r, NOW + 300, known | {_a.get("item")}, filer_ok)
_a2 = _st.get("STEVE_SEATS:steve.seats_absent_min") or {}
check("log retry: a later pass delivers the line once the log is writable", _clog2.exists()
      and (_a.get("item") or "?") in _clog2.read_text() and "seat-server absent" in _clog2.read_text(), _a2)
check("log retry: and owes it no more", _a2.get("state") == "OPEN" and not _a2.get("conductor_owed"), _a2)
_st = OW.run_alarms(_pts, _r, NOW + 600, known | {_a.get("item")}, filer_ok)
check("log retry: delivered once, never twice", _clog2.exists() and _clog2.read_text().count("ops_watch ALARM") == 1)
_clog3 = TMP / "conductor_retry_filing.md"
_clog3.unlink(missing_ok=True)
for _t in _rows:
    _t["conductor_log"] = str(_clog3)
(OW.ops_dir() / "alarms.json").unlink(missing_ok=True)
_st = OW.run_alarms(_pts, _r, NOW, known, filer_bad)
_a3 = _st.get("STEVE_SEATS:steve.seats_absent_min") or {}
_st = OW.run_alarms({"steve.seats_absent_min": OW.U("probe down", "min")}, _r, NOW + 300, known, filer_ok)
_a4 = _st.get("STEVE_SEATS:steve.seats_absent_min") or {}
check("log retry: a filing that lands on a later UNMEASURED pass still tells the Conductor",
      _a3.get("state") == "PENDING" and _a4.get("state") == "OPEN" and _clog3.exists()
      and "ops_watch ALARM" in _clog3.read_text(), (_a3, _a4))
for _t in _rows:
    _t["conductor_log"] = str(_clog)
# SCOPE_ALARM_FIX_DEAD_SELFTEST_STILL_SHOUTS: a dead selftest scope is not a failed timer, a real failed unit still is
_sj, _osu, _jr = OW.systemctl_json, OW.one_shot_units, OW.journal_runs
OW.journal_runs = lambda unit: None      # hermetic: an unreadable journal excuses nothing
OW.systemctl_json = lambda *a: [{"unit": "rm-harness-11-3.scope"}, {"unit": "rm-arena-replay-x.service"}, {"unit": "rm-mirror.service"}] \
    if a[0] == "list-units" else [{"unit": "rm-mirror.timer"}]
OW.one_shot_units = lambda names: {"rm-harness-11-3.scope", "rm-arena-replay-x.service"}
try:
    _t = OW.c_timers(NOW, RULES, {})["timers.failed_units"]
    OW.one_shot_units = lambda names: set()
    _t2 = OW.c_timers(NOW, RULES, {})["timers.failed_units"]
finally:
    OW.systemctl_json, OW.one_shot_units, OW.journal_runs = _sj, _osu, _jr
check("scope: dead one-shots are not counted, the real failed timer is", _t["v"] == 1 and _t["x"]["units"] == ["rm-mirror.service"], _t)
check("scope: what was left out is said", len(_t["x"].get("one_shots")) == 2, _t)
check("scope: no transient reading, nothing is excused", _t2["v"] == 3, _t2)
_sjr = OW.subprocess.run
class _R:
    returncode, stderr = 0, ""
    def __init__(self, out): self.stdout = out
def _fake(argv, **k):
    if "list-units" in argv:
        return _R(json.dumps([{"unit": u} for u in ("rm-harness-1.scope", "rm-arena-replay-v3.service", "rm-x.service", "rm-pulse.service")]))
    if "list-timers" in argv:
        return _R(json.dumps([{"unit": "rm-x.timer"}, {"unit": "rm-pulse-health.timer"}]))
    if "show" in argv:     # rm-x is a transient timer's service: never even asked about, a failed timer whatever Transient says
        assert "rm-x.service" not in argv, argv
        return _R("Id=rm-harness-1.scope\nTransient=yes\n\nId=rm-arena-replay-v3.service\nTransient=yes\n\nId=rm-pulse.service\nTransient=no\n")
    return _sjr(argv, **k)
OW.subprocess.run = _fake
try:
    _t = OW.c_timers(NOW, RULES, {})["timers.failed_units"]
finally:
    OW.subprocess.run = _sjr
check("scope: through systemctl, transient one-shots out, a transient timer's service and a real service in",
      _t["x"]["units"] == ["rm-pulse.service", "rm-x.service"] and _t["v"] == 2, _t)

# OPS_FINDINGS_DIAGNOSE_17B4: through the real read_ledger, fold and published table: each outcome the design names moves
# the alarm, its undo moves it back, and the alarm is always the count of the table's findings with no outcome
import findings_fold as _FF
import shutil as _sh
import tempfile as _tf
sys.path.insert(0, _FF.RIMFLOW)
import model as _M
_RT = "2026-10-28T%02d:00:00Z"
_F = {"seat": "RUNNER", "event": "finding", "id": "IT_R", "type": "UNTRIAGED", "severity": "medium", "from": "IT_R/run-1@x",
      "name": "X_1", "why": "c1/r1 FAIL on h: boom", "ts": _RT % 1}
_OUTCOMES = {"spawn --from": {"event": "spawn", "seat": "BENCH", "from": "X_1", "name": "WORK_ITEM", "ts": _RT % 2},
             "a retype": dict(_F, seat="BENCH", type="TRACKED", ts=_RT % 2),
             "an item of the name": {"event": "file", "id": "X_1", "seat": "BENCH", "ts": _RT % 2}}


def _alarm(events, lines=()):
    """Fold these events, publish the table, read the alarm -> (reading, findings the table gives no outcome)."""
    _d = _tf.mkdtemp()
    _sr, _sp, _so = _M.read, _M.replay, os.environ.get("FINDINGS_FOLD_OUT")
    _M.read, _M.replay = (lambda: events), (lambda ev, **k: type("W", (), {"items": {}})())
    os.environ["FINDINGS_FOLD_OUT"] = _d
    try:
        rules = _FF.load_rules()
        t = _FF.fold(*_FF.read_ledger(rules)[:3], [], list(lines), rules, _RT % 9)
        with open(os.path.join(_d, _FF.REPORT), "w", encoding="utf-8") as f:
            f.write(_FF.render_report(t))
        return OW.untriaged_reading(events), sorted(n for n, f in t["raw"].items() if not f["outcome"])
    finally:
        _M.read, _M.replay = _sr, _sp
        _sh.rmtree(_d)
        if _so is None:
            del os.environ["FINDINGS_FOLD_OUT"]
        else:
            os.environ["FINDINGS_FOLD_OUT"] = _so


_r, _no = _alarm([_F])
check("untriaged: a finding with no outcome counts", _r["m"] == "MEASURED" and _r["v"] == 1 and _no == ["X_1"], _r)
_sig = _FF.signature(_FF.row_key("?", "c1", "r1", "boom", _FF.load_rules(), "X_1"))
_dec = {"sig": _sig, "as": "retire", "by": "FOUNDRY", "ts": _RT % 2, "why": "x"}
_undo = dict(_dec, **{"as": "undo", "ts": _RT % 3})
for _name, _ev, _ln in [(k, [_F, v], []) for k, v in _OUTCOMES.items()] + [("a decide", [_F], [_dec])]:
    _r, _no = _alarm(_ev, _ln)
    check("untriaged: %s removes the finding, same count both ways" % _name, _r["m"] == "MEASURED" and _r["v"] == 0 and not _no, _r)
    _r, _no = _alarm(_ev, _ln + [_undo])
    check("untriaged: an undo of %s restores it, same count both ways" % _name,
          _r["m"] == "MEASURED" and _r["v"] == 1 and _no == ["X_1"], (_r, _no))
# OPS_FINDINGS_DIAGNOSE_XZLM: a finding filed after today's daily judge waits for tomorrow's by design; the alarm rang
# on every such finding, every day (alarms_log 2026-11-22..24). Only a finding past one judge cycle rings.
_dfn = _FF.no_outcome
_FF.no_outcome = lambda *a: {"X_1"}
try:
    _t1 = OW.epoch(_F["ts"])
    _r = OW.untriaged_reading([_F], now=_t1 + 3 * OW.HOUR)
    check("untriaged: a finding inside one judge cycle waits, no ring", _r["m"] == "MEASURED" and _r["v"] == 0, _r)
    _r = OW.untriaged_reading([_F], now=_t1 + OW.UNTRIAGED_GRACE_S + 60)
    check("untriaged: a finding past one judge cycle rings", _r["m"] == "MEASURED" and _r["v"] == 1, _r)
    _r = OW.untriaged_reading([dict(_F, ts="garbled")], now=_t1 + 60)
    check("untriaged: a finding with no readable time counts", _r["v"] == 1, _r)
finally:
    _FF.no_outcome = _dfn
_FF.no_outcome = lambda *a: 1 / 0
try:
    check("untriaged: a bad table is UNMEASURED, never a count", OW.untriaged_reading([_F])["m"] == "UNMEASURED")
finally:
    _FF.no_outcome = _dfn
# deploy_update_age: rm-deploy-update's last good pull on pulse-deploy (PULSE_DEPLOY_UNSTICK_DIRTY_CHECKOUT)
import tempfile as _tf2
_dp = Path(_tf2.mkdtemp(prefix="dep_")); (_dp / ".git").mkdir(); _ds = _dp / ".git" / "pulse_update_last_good"
_now = time.time()
check("deploy: no checkout is UNMEASURED, not zero", OW.deploy_update_age(_now, _dp / "nope")[0] is None)
_m, _w = OW.deploy_update_age(_now, _dp)
check("deploy: a checkout with no stamp reads as never updated (alarms)", _m is not None and _m > 1000 and "absent" in _w, (_m, _w))
_ds.touch(); os.utime(_ds, (_now - 5 * 60,) * 2)
check("deploy: a stamp 5 min old reads ~5", 4.9 <= (OW.deploy_update_age(_now, _dp)[0] or -1) <= 5.1, OW.deploy_update_age(_now, _dp))
os.utime(_ds, (_now - 26 * 3600,) * 2)
_tg = [t for t in OW.load_rules()["targets"] if t["key"] == "timers.deploy_update_age_min"]
check("the deploy-stale target alarms, under two hours", len(_tg) == 1 and _tg[0]["alarm"] and _tg[0]["op"] == ">"
      and 30 <= _tg[0]["value"] <= 120, _tg)
_dsaved = {k: os.environ.get(k) for k in ("RM_PULSE_DEPLOY", "RM_OPS_WATCH_DIR")}
os.environ["RM_PULSE_DEPLOY"] = str(_dp); os.environ["RM_OPS_WATCH_DIR"] = str(_dp / "ops")
try:
    check("wired: the registered timers collector is c_timers", OW.COLLECTORS["timers"] is OW.c_timers)
    _dpt = OW.c_timers(_now, OW.load_rules(), {}).get("timers.deploy_update_age_min") or {}
    check("wired: c_timers reads the stuck stamp MEASURED ~1560 min", _dpt.get("m") == "MEASURED"
          and 1550 <= _dpt.get("v", 0) <= 1570, _dpt)
    _dg = OW.run(now=_now, rules=OW.load_rules(), filer=lambda todo, conf: {x["name"]: None for x in todo}, families=["timers"])
    check("wired: the pass raises DEPLOY_STALE on a stuck checkout",
          "DEPLOY_STALE:timers.deploy_update_age_min" in _dg["alarms"], _dg["alarms"])
finally:
    for _k, _v in _dsaved.items():
        if _v is None:
            os.environ.pop(_k, None)
        else:
            os.environ[_k] = _v
print("GREEN" if not FAILS else "RED: %d failed: %s" % (len(FAILS), ", ".join(FAILS)))
# a wildcard alarm with subject_field names its item by the reading's subject, not a random key (owner 2026-11-04)
_tg = {"name": "NIGHTLY_COP_FIX", "key": "testing.red_*", "subject_field": "subject", "subject_prefix": "SELFTEST_FIX"}
_sj = OW.red_subject(["src/RimMandrake/Utils/arena/selftest_arena_judge.py"])
_nm = OW.alarm_prefix(_tg, "NIGHTLY_RED", "testing.red_abcdef", {}, "a", {"x": {"subject": _sj}})
check("red group: the item is named by its first test", _sj == "ARENA_JUDGE" and _nm.startswith("SELFTEST_FIX_ARENA_JUDGE_"), _nm)
check("red group: a clash falls back to the key's tail",
      OW.alarm_prefix(_tg, "NIGHTLY_RED", "testing.red_zzzzzz", {"a": {"name": _nm}}, "b", {"x": {"subject": _sj}}) != _nm, "")
check("red group: a bare selftest.py takes its folder's name",
      OW.red_subject(["skills/generating-rimworld-sprites/scripts/selftest.py"]) == "GENERATING_RIMWORLD_SPRITES", "")


sys.exit(1 if FAILS else 0)
