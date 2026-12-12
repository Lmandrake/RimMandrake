#!/usr/bin/env python3
"""ops_watch.c_queues checks, standalone (OPS_QUEUES_READING_RESTORE_HQXV): a crash elsewhere in
selftest_ops_watch.py must not hide them. Fixture-only: temp dirs, no real queue is read."""
import atexit
import json
import os
import shutil
import sys
import tempfile as _tf
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
_TMP = Path(_tf.mkdtemp(prefix="selftest_ops_watch_queues_"))
atexit.register(shutil.rmtree, _TMP, True)
os.environ["RM_OPS_WATCH_DIR"] = str(_TMP / "ops")
(_TMP / "codex_home").mkdir(parents=True, exist_ok=True)
(_TMP / "codex_home" / "auth.json").write_text('{"tokens": {"access_token": "x"}}', encoding="utf-8")
(_TMP / "door_log").mkdir(parents=True, exist_ok=True)
os.environ["CODEX_HOME"] = str(_TMP / "codex_home")
os.environ["GPT_DOOR_LOG_DIR"] = str(_TMP / "door_log")
import ops_watch as OW  # noqa: E402

FAILS = []


def check(name, cond, detail=""):
    print(("PASS " if cond else "FAIL ") + name + ("" if cond else "  %s" % (detail,)))
    if not cond:
        FAILS.append(name)


# queues stalled (QUEUE_ORPHAN_WEDGE_1): pending > 0 with only a stale orphan in active/ is a stall, calm idle or not
_qd = _TMP / "qs"; _qd.mkdir(); _qn = time.time()
for _x in ("pending", "active", "done", "failed"):
    (_qd / _x).mkdir()
_qr = {"queues": [{"name": "q", "pending": str(_qd / "pending"), "active": str(_qd / "active"),
                   "progress": [str(_qd / "done"), str(_qd / "failed")], "paused_file": str(_qd / "paused.json")}]}
def _qs(): return OW.c_queues(_qn, _qr, {})["queues.q.stalled_min"]
check("queues: nothing pending reads 0", _qs()["v"] == 0.0 and _qs()["m"] == "MEASURED")
(_qd / "pending" / "a.json").write_text("{}"); (_qd / "active" / "orph.json").write_text("{}")
for _f in (_qd / "pending" / "a.json", _qd / "active" / "orph.json"):
    os.utime(_f, (_qn - 3600, _qn - 3600))
check("queues: pending plus a 1 h stale orphan reads ~60 min stalled", 59 <= _qs()["v"] <= 61, _qs())
os.utime(_qd / "active" / "orph.json", (_qn - 60, _qn - 60))
check("queues: a heartbeating active job is movement", _qs()["v"] <= 1.1, _qs())
os.utime(_qd / "active" / "orph.json", (_qn - 3600, _qn - 3600))
(_qd / "done" / "fin.json").write_text("{}")
os.utime(_qd / "done" / "fin.json", (_qn - 60, _qn - 60))
check("queues: a recent finish in progress/ is movement", _qs()["v"] <= 1.1, _qs())
(_qd / "done" / "fin.json").unlink()
os.utime(_qd / "done", (_qn - 3600, _qn - 3600))
(_qd / "paused.json").write_text("{}")
check("queues: a paused queue reads 0", _qs()["v"] == 0.0, _qs())
(_qd / "paused.json").unlink()
_qr["queues"][0]["resumed_file"] = str(_qd / "lane_resumed.json")
check("queues: a resumed_file that was never written changes nothing", 59 <= _qs()["v"] <= 61, _qs())
(_qd / "lane_resumed.json").write_text("{}")
os.utime(_qd / "lane_resumed.json", (_qn - 120, _qn - 120))
check("queues: the end of a pause is movement, the paused span is no stall (OPS_TESTQ_UNSTICK_ECPK: 844 min)", _qs()["v"] <= 2.1, _qs())
os.utime(_qd / "lane_resumed.json", (_qn - 1800, _qn - 1800))
check("queues: a queue still not moving after its pause ended is a stall from then", 29 <= _qs()["v"] <= 31, _qs())
(_qd / "lane_resumed.json").unlink()
# OPS_QUEUES_READING_RESTORE_HQXV: claim a job after listing pending but before its stat.
_claimed = _qd / "pending" / "claimed_meanwhile.json"
_claimed.write_text("{}")
_q_listdir = os.listdir


def _listdir_then_claim(path):
    names = _q_listdir(path)
    if path == _claimed.parent and _claimed.name in names:
        active = _claimed.rename(_qd / "active" / _claimed.name)
        os.utime(active, (_qn, _qn))
    return names


os.listdir = _listdir_then_claim
try:
    _qv = OW.c_queues(_qn, _qr, {})
finally:
    os.listdir = _q_listdir
_stall = _qv["queues.q.stalled_min"]
check("queues: a job claimed between listing and stat is movement and the queue stays measured",
      _qv["queues.blind"]["v"] == 0 and _qv["queues.q.pending"]["v"] == 1
      and _stall["m"] == "MEASURED" and _stall["v"] < 20.0, _qv)
_qr["queues"][0]["pending"] = str(_qd / "nope")
check("queues: an unlistable queue is blind, not 0", OW.c_queues(_qn, _qr, {})["queues.blind"]["v"] == 1
      and OW.c_queues(_qn, _qr, {})["queues.q.stalled_min"]["m"] == "UNMEASURED")
_qr["queues"][0]["armed_file"] = str(_qd / "not_armed")
_qoff = OW.c_queues(_qn, _qr, {})
check("queues: a switched-off queue (armed_file absent) reads 0 even when its dirs are absent",
      _qoff["queues.blind"]["v"] == 0 and _qoff["queues.q.stalled_min"]["v"] == 0.0
      and _qoff["queues.q.stalled_min"]["m"] == "MEASURED", _qoff)
_qr["queues"][0].pop("armed_file")
# a testq job that its queueing door refuses now (his hold, the one-mod rule, the host switch) waits by design in
# pending and is never a stall (OPS_TESTQ_UNSTICK_ECPK_LZZW, 2026-12-04: a Gimme Some Slack guard job queued 2 s before
# the mod left the advancing list rang QUEUE_STALLED at 23 min). The fixture door stands in for testq.pending_refusals.
_td = _TMP / "tq"
for _x in ("pending", "running", "done"):
    (_td / _x).mkdir(parents=True)
_tr = {"queues": [{"name": "t", "reader": "testq", "pending": str(_td / "pending"), "active": str(_td / "running"),
                   "progress": [str(_td / "done")]}]}
def _ts(): return OW.c_queues(_qn, _tr, {})["queues.t.stalled_min"]
(_td / "pending" / "J1.json").write_text(json.dumps({"id": "J1", "mod": "Held"}))
os.utime(_td / "pending" / "J1.json", (_qn - 3600, _qn - 3600))
for _x in ("running", "done"):
    os.utime(_td / _x, (_qn - 7200, _qn - 7200))
_asked = []
OW.TESTQ_DOOR = lambda jobs: (_asked.append(sorted(j["id"] for j in jobs))
                              or {j["id"]: "not advancing" for j in jobs if j.get("mod") == "Held"})
check("queues/testq: a pending job its door refuses now reads 0, not a stall", _ts()["v"] == 0.0
      and _ts()["m"] == "MEASURED" and _asked and _asked[-1] == ["J1"], (_ts(), _asked))
(_td / "pending" / "J2.json").write_text(json.dumps({"id": "J2", "mod": "Free"}))
os.utime(_td / "pending" / "J2.json", (_qn - 1800, _qn - 1800))
check("queues/testq: a job beside it that the door lets through still stalls from its own start",
      29 <= (_ts()["v"] or 0) <= 31, _ts())
(_td / "pending" / "J2.json").unlink()
def _door_down(jobs):
    raise OSError("control store unreadable")
OW.TESTQ_DOOR = _door_down
check("queues/testq: a door that cannot be asked counts every pending job (rings, never a calm 0)",
      59 <= (_ts()["v"] or 0) <= 61, _ts())
OW.TESTQ_DOOR = None
# the lane HELD by live drivers (steward.json state HELD, fault false, fresh): a pending job waits by design (2026-12-12
# 23 min QUEUE_STALLED: Steve1 and Steve2 both held by BENCH visit guards, the visit's own canary pending)
OW.TESTQ_DOOR = lambda jobs: {}
_sj = _td / "steward.json"
_sj.write_text(json.dumps({"state": "HELD", "fault": False, "written": _qn - 60}))
check("queues/testq: a lane the steward reads HELD (no fault, fresh) is no stall", _ts()["v"] == 0.0, _ts())
_sj.write_text(json.dumps({"state": "HELD", "fault": False, "written": _qn - 900}))
check("queues/testq: a stale HELD reading counts the pending job (rings)", 59 <= (_ts()["v"] or 0) <= 61, _ts())
_sj.write_text(json.dumps({"state": "HELD", "fault": True, "written": _qn - 60}))
check("queues/testq: a HELD reading with a fault counts the pending job", 59 <= (_ts()["v"] or 0) <= 61, _ts())
_sj.write_text("{not json")
check("queues/testq: an unreadable steward file counts the pending job", 59 <= (_ts()["v"] or 0) <= 61, _ts())
# the lane left a clean HELD 6 min ago (2026-12-12 19:59Z: a 6 min ssh blip to SteveDesktop rang QUEUE_STALLED at 256.8
# min, the held canary counted from its 15:48Z file time): the stall counts from the moment the hold ended, not before
_sl = _td / "steward.jsonl"
def _iso(t): return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(t))
def _ev(frm, to, fault, t): return json.dumps({"event": "state", "from": frm, "state": to, "fault": fault, "ts": _iso(t)})
_sj.write_text(json.dumps({"state": "UNREACHABLE", "fault": True, "written": _qn - 30}))
_sl.write_text("\n".join([_ev("IDLE_EMPTY", "HELD", False, _qn - 5000), '{"event": "retired_publish"}',
                          _ev("HELD", "UNREACHABLE", True, _qn - 360)]) + "\n")
check("queues/testq: a lane that left a clean HELD stalls from the hold's end, not the job's start",
      5 <= (_ts()["v"] or 0) <= 7, _ts())
_sl.write_text("\n".join([_ev("IDLE_EMPTY", "HELD", True, _qn - 5000), _ev("HELD", "UNREACHABLE", True, _qn - 360)]) + "\n")
check("queues/testq: a HELD that carried a fault was no wait by design: the job counts from its start",
      59 <= (_ts()["v"] or 0) <= 61, _ts())
_sl.write_text(_ev("HELD", "UNREACHABLE", True, _qn - 360) + "\n")
check("queues/testq: a hold end whose entry into HELD is not in the log counts the job from its start (rings)",
      59 <= (_ts()["v"] or 0) <= 61, _ts())
_sl.write_text("{torn\n")
check("queues/testq: a torn steward log counts the job from its start (rings)", 59 <= (_ts()["v"] or 0) <= 61, _ts())
_sl.unlink()
_sj.unlink()
OW.TESTQ_DOOR = None
_path0 = list(sys.path)
_door = getattr(OW, "testq_door", lambda: None)()
check("queues/testq: the real door is testq.pending_refusals", getattr(_door, "__name__", "") == "pending_refusals", _door)
check("queues/testq: asking the real door leaves our import path first (testq's repeat_guard.py shadows no other)",
      sys.path[:len(_path0)] == _path0 and str(HERE / "testq") in sys.path, sys.path[:4])
OW.TESTQ_DOOR = lambda jobs: {}     # no later fixture asks the live control store
_live_q = json.loads((HERE.parent / "rimflow/fixtures/settings/Utils/ops_watch_rules.json")
                     .read_text(encoding="utf-8"))["queues"]
check("queues/testq: the fixture testq queue is read by the door-aware reader",
      [q.get("reader") for q in _live_q if q["name"] == "testq"] == ["testq"], [q for q in _live_q if q["name"] == "testq"])
check("queues/testq: the fixture testq queue reads the lane resume marker",
      [q.get("resumed_file") for q in _live_q if q["name"] == "testq"]
      == ["/mnt/d/ClaudeWork/rimmandrake/testq/lane_resumed.json"])
_rl = OW.load_rules()
check("queues: artpipe is wired with one fixed alarm id", any(t["key"] == "queues.artpipe.stalled_min" and t["alarm"]
      and t["name"] == "OPS_ARTPIPE_UNSTICK" for t in _rl["targets"]))

# every class of every queues.* metric in the real ranges block has its fixture (selftest_ops_ranges excludes queues.*
# from its count and delegates here; OPS_RANGES_FIXTURE_REPAIR_FOUR_CLASSES_SHORT). The real rules, the queue dirs
# swapped for fixtures under the same names, so a new queue or class in the rules without a fixture here goes red.
import copy  # noqa: E402
_cr = copy.deepcopy(_rl)
_cd = _TMP / "qc"; _cd.mkdir()
_cr["queues"] = []
for _q in _rl["queues"]:
    _b = _cd / _q["name"]
    for _x in ("pending", "active", "done"):
        (_b / _x).mkdir(parents=True)
    _cr["queues"].append({"name": _q["name"], "pending": str(_b / "pending"), "active": str(_b / "active"),
                          "progress": [str(_b / "done")], "paused_file": str(_b / "paused.json")})
_cms = {k: m for k, m in OW.ranges_of(_cr).items() if k.startswith("queues.")}


def _classes():
    pts = OW.c_queues(_qn, _cr, {})
    OW.stamp_ranges(pts, _cr)
    return {k: pts.get(k, {}).get("class") for k in _cms}


_seen = set()
_calm = _classes()
check("queues classes: every queue idle and listable reads sane on every queues.* metric",
      all(c == "sane" for c in _calm.values()), _calm)
_seen |= {(k, c) for k, c in _calm.items()}
for _q in _cr["queues"]:
    _p = Path(_q["pending"]) / "stuck.json"; _p.write_text("{}")
    os.utime(_p, (_qn - 3600, _qn - 3600))
_stuck = _classes()
_sk = ["queues.%s.stalled_min" % q["name"] for q in _cr["queues"]]
check("queues classes: a pending job stalled 1 h reads distressed on its queue's stalled_min",
      all(_stuck.get(k) == "distressed" for k in _sk) and _stuck.get("queues.blind") == "sane", _stuck)
_seen |= {(k, c) for k, c in _stuck.items()}
_cr["queues"][0]["pending"] = str(_cd / "nope")
_blind = _classes()
check("queues classes: an unlistable queue reads distressed on queues.blind", _blind.get("queues.blind") == "distressed",
      _blind)
_seen |= {(k, c) for k, c in _blind.items()}
_every = {(k, c) for k, m in _cms.items() for c in m["classes"]}
check("queues classes: every class of every queues.* metric had its fixture", _every <= _seen and len(_every) > 0,
      sorted(_every - _seen))
_rlq = OW.load_rules()
# the stragglers (QUEUE_STALL_ALARM_FINISH_THE_STRAGGLERS): every claim/lease queue is a rules entry read by a named reader
check("queues: an unknown reader is blind, not 0", OW.c_queues(_qn, {"queues": [{"name": "z", "reader": "nope"}]}, {})
      ["queues.blind"]["v"] == 1)
_ids = {t["key"]: t["name"] for t in _rlq["targets"] if t["key"].startswith("queues.") and t.get("alarm")}
_qnames = [q["name"] for q in _rlq["queues"]]
check("queues: every wired queue has exactly one fixed-id alarm target and a range",
      all(_ids.get("queues.%s.stalled_min" % n) for n in _qnames)
      and all(("queues.%s.stalled_min" % n) in _rlq["ranges"] for n in _qnames)
      and len(set(_ids.values())) == len(_ids) and "queues.blind" in _ids, (_qnames, _ids))
# census (QUEUE_STALL_ALARM_FINISH_THE_STRAGGLERS): the claim/lease queues are exactly these; a new one joins the census here
_CENSUS = {"artpipe", "testq",
           "designer"}   # DESIGNER_STALL_MONITOR_READY_AND_FORGOTTEN: ready concepts wait on a run-now launch
check("queues: the wired set is exactly the claim/lease census (none dropped, none unaccounted)",
      set(_qnames) == _CENSUS and len(_qnames) == len(_CENSUS), sorted(set(_qnames) ^ _CENSUS))
# Fleet Watch is not a queue: the owner retired it 2026-11-04, so no queue or alarm target may name it
_own = HERE.parents[2] / "infrastructure" / "state" / "ledger" / "events" / "OWNER.jsonl"
_ret = [json.loads(_l) for _l in _own.read_text(encoding="utf-8").splitlines()
        if "FLEETWATCH_CODE_RETIRE_NOBODY_WAS_WATCHING" in _l] if _own.exists() else []
check("queues/fleet: the owner's retirement of Fleet Watch is on the ledger",
      any(e.get("id") == "FLEETWATCH_CODE_RETIRE_NOBODY_WAS_WATCHING" and e.get("seat") == "OWNER"
          and "Retire FleetWatch" in (e.get("ownerSaid") or "") for e in _ret), (str(_own), len(_ret)))
check("queues/fleet: no queue entry or queues.* target names the retired Fleet Watch",
      not any("fleet" in json.dumps(q).lower() for q in _rlq["queues"])
      and not any("fleet" in t["key"].lower() for t in _rlq["targets"] if t["key"].startswith("queues.")), _qnames)
shutil.rmtree(_TMP, ignore_errors=True)
print("GREEN" if not FAILS else "RED: %d failed: %s" % (len(FAILS), ", ".join(FAILS)))
sys.exit(1 if FAILS else 0)
