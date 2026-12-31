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
(_TMP / "ops").mkdir()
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
# a queue held on purpose by the account plan is no stall (incident queues-20261230230137: 16 codex pictures waited under
# Codex's leave line, the daemon said so, and the alarm rang)
_hd = _TMP / "held"
for _x in ("pending", "active", "done"):
    (_hd / _x).mkdir(parents=True)
_hr = {"queues": [{"name": "h", "pending": str(_hd / "pending"), "active": str(_hd / "active"),
                   "progress": [str(_hd / "done")], "hold": "codex_art"}]}
for _x in ("active", "done"):
    os.utime(_hd / _x, (_qn - 7200, _qn - 7200))


def _hjob(name, channel):
    f = _hd / "pending" / name
    f.write_text(json.dumps({"channel": channel} if channel else {}))
    os.utime(f, (_qn - 3600, _qn - 3600))
    return f


def _hs(why, now=_qn):
    real = OW.QUEUE_HOLDS["codex_art"]
    OW.QUEUE_HOLDS["codex_art"] = why if callable(why) else lambda q, now: why
    try:
        return OW.c_queues(now, _hr, {})["queues.h.stalled_min"]
    finally:
        OW.QUEUE_HOLDS["codex_art"] = real


def _hbroke(q, now):
    raise RuntimeError("no plan")


_hjob("a.json", "codex")
_hjob("b.json", None)
check("queues hold: with no hold the waiting pictures are a stall", 59 <= _hs("")["v"] <= 61, _hs(""))
check("queues hold: a hold that cannot be read excuses nothing", 59 <= _hs(_hbroke)["v"] <= 61, _hs(_hbroke))
_hv = _hs("codex at its line")
check("queues hold: codex jobs under Codex's leave line are no stall, and the point says why",
      _hv["v"] == 0.0 and _hv["m"] == "MEASURED" and "codex at its line" in json.dumps(_hv), _hv)
check("queues hold: the held span is no stall when the hold ends", _hs("", _qn + 300)["v"] == 5.0, _hs("", _qn + 300))
check("queues hold: a queue that stays still after its hold ended is a stall from then",
      _hs("", _qn + 1800)["v"] == 30.0, _hs("", _qn + 1800))
_hjob("g.json", "gemini")
check("queues hold: a job that Codex does not draw is still a stall under the hold",
      59 <= _hs("codex at its line")["v"] <= 61, _hs("codex at its line"))
# art:vanilla (artpipe/vanilla_hold.py): a repaint that waits for the user's word is no stall, and hides none
sys.path.append(str(HERE / "artpipe"))
import vanilla_hold as _VH  # noqa: E402
for _f in (_hd / "pending").iterdir():
    _f.unlink()
(_TMP / "ops" / "queue_hold_seen.json").unlink(missing_ok=True)
_hjob("vrp_0001_bench.json", "codex")
_vh_real, _VH.why = _VH.why, lambda: "held for the talk"
_hv = _hs("")
check("queues vanilla: a held repaint is no stall, and the point says why", _hv["v"] == 0.0 and _hv["m"] == "MEASURED" and "held for the talk" in json.dumps(_hv), _hv)
_hjob("wish_lamp.json", "codex")
check("queues vanilla: a picture of our own that waits beside it is still a stall", 59 <= _hs("")["v"] <= 61, _hs(""))
(_hd / "pending" / "wish_lamp.json").unlink()
_VH.why = lambda: None
check("queues vanilla: the held span is no stall when the hold is lifted", _hs("", _qn + 300)["v"] == 5.0, _hs("", _qn + 300))
_VH.why = _vh_real
(_TMP / "ops" / "queue_hold_seen.json").unlink(missing_ok=True)
(_hd / "pending" / "vrp_0001_bench.json").unlink()
_hjob("g.json", "gemini"); _hjob("a.json", "codex")
check("queues hold: the artpipe entry names the hold",
      [q.get("hold") for q in OW.load_rules()["queues"] if q["name"] == "artpipe"] == ["codex_art"])
import codex_advice as _CA  # noqa: E402
_ca_real = _CA.advice
try:
    for _st, _want in (("LINE", True), ("STOP", True), ("OK", False), ("UNMEASURED", False)):
        _asked = {}
        _CA.advice = lambda _st=_st, **k: (_asked.update(k), {"state": _st, "why": "the plan's line"})[1]
        check("queues hold: the plan's answer %s %s" % (_st, "holds" if _want else "holds nothing"),
              bool(OW.codex_art_hold(_hr["queues"][0], _qn)) is _want and _asked.get("kind") == "art" and _asked.get("door") == "image", _asked)
    # the daemon's own meter gate (incident queues-20261231080800: the plan let Codex run to 0% left, the daemon refuses
    # new pictures from 99% used until the reset, 9 pictures waited, and the alarm rang)
    _CA.advice = lambda **k: {"state": "OK", "why": ""}
    (_hd / "pending" / "g.json").unlink()
    (_hd / "status").mkdir()

    def _beat(age=30, **codex):
        (_hd / "status" / "heartbeat.json").write_text(json.dumps({"updated_at": _qn - age, "codex": dict(
            {"admission_blocked": True, "refuse_new": False, "stop_all": False, "hard_stop": False, "sleep_until": None,
             "reason": "weekly 99% refuse"}, **codex)}))
        (_TMP / "ops" / "queue_hold_seen.json").unlink(missing_ok=True)
        return OW.c_queues(_qn, _hr, {})["queues.h.stalled_min"]

    _b = _beat(refuse_new=True)
    check("queues hold: pictures the daemon refuses at its weekly meter gate are no stall, and the point says why",
          _b["v"] == 0.0 and _b["m"] == "MEASURED" and "weekly 99% refuse" in json.dumps(_b), _b)
    check("queues hold: the daemon's weekly stop holds too", _beat(stop_all=True)["v"] == 0.0)
    check("queues hold: the five-hour sleep holds until its end", _beat(sleep_until=_qn + 600)["v"] == 0.0)
    for _nm, _kw in (("a gate past its reset", {"refuse_new": True, "admission_blocked": False}),
                     ("a throttle hard stop", {"refuse_new": True, "hard_stop": True}),
                     ("a heartbeat that stopped", {"refuse_new": True, "age": 3600})):
        _b = _beat(**_kw)
        check("queues hold: %s excuses nothing" % _nm, 59 <= _b["v"] <= 61, _b)
    (_hd / "status" / "heartbeat.json").unlink()
    _b = OW.c_queues(_qn, _hr, {})["queues.h.stalled_min"]
    check("queues hold: no heartbeat file excuses nothing", 59 <= _b["v"] <= 61, _b)
finally:
    _CA.advice = _ca_real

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
_alarms = [t for t in _rlq["targets"] if t["key"].startswith("queues.") and t.get("alarm")]
_ids = {t["key"]: t["name"] for t in _alarms}
_qnames = [q["name"] for q in _rlq["queues"]]
check("queues: every wired queue has exactly one fixed-id alarm target and a range",
      all(_ids.get("queues.%s.stalled_min" % n) for n in _qnames)
      and all(("queues.%s.stalled_min" % n) in _rlq["ranges"] for n in _qnames)
      and len(_alarms) == len(_ids) and len(set(_ids.values())) == len(_ids)
      and "queues.blind" in _ids, (_qnames, _alarms))
# census (QUEUE_STALL_ALARM_FINISH_THE_STRAGGLERS): the claim/lease queues are exactly these; a new one joins the census here
_CENSUS = {"artpipe"}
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
