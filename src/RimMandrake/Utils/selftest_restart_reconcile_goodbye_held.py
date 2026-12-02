#!/usr/bin/env python3
"""selftest_restart_reconcile_goodbye_held: a goodbye that the Dispatcher took and is still holding is not an outage.

Item OPS_RESTART_UNSTICK_BENCH_YCVY_ZEXY (third outage). Page: design/specs/2026-11-27-restart-alarm-reads-progress/boundary.md.

The instance (Archmagi, 2026-12-01): BENCH's goodbye was taken at 23:29:13Z as "DEFERRED (only the kill waits)": a
helper was alive, then a ledger shard was unpublished, and the Dispatcher journalled restart_hold every few seconds and
a held restart_kill at 23:32:37Z, a hold at 23:35:39Z, the real kill at 23:38:26Z, the relaunch at 23:40:39Z and
restart_verified at 23:49:28Z. join() read the goodbye as "never patient" and alarmed at 473 s (23:36:57Z), 8 minutes
before the restart finished by itself. testdata/restart_goodbye_deferred_2026-12-01.jsonl is the real BENCH restart_
rows of that journal (the kill's argv cut). The replay runs the real join at every beat (60 s) up to the verify.

Class guard: red on the parent (an incident at 23:36:57Z or the first beat after), green on the fix; `--code <sha>`
runs the alarm committed at <sha>. Planted cases stay due: a goodbye only in the transcript, a goodbye the window
cancelled (the 2026-11-01 peer-message cancels), a goodbye taken with no hold and no kill, and a held goodbye past
restart_reconcile_held_s.
"""
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

FIXTURE_ROOT = Path(__file__).resolve().parents[1] / "rimflow/fixtures/settings"
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "rimflow"))
TMP = Path(tempfile.mkdtemp(prefix="selftest_restart_reconcile_goodbye_held_"))
os.environ["RM_OPS_WATCH_DIR"] = str(TMP / "ops")
os.environ["RM_DISPATCHER_STATE"] = str(TMP / "disp")
os.environ["CLAUDE_CONFIG_DIR"] = str(TMP / "claude")
import ops_watch as OW  # noqa: E402


def _alarm_module(argv):
    if "--code" not in argv:
        import restart_reconcile
        return restart_reconcile
    import importlib.util
    sha = argv[argv.index("--code") + 1]
    src = subprocess.run(["git", "show", "%s:src/RimMandrake/Utils/restart_reconcile.py" % sha], cwd=str(HERE),
                         capture_output=True, check=True, timeout=60, stdin=subprocess.DEVNULL).stdout
    p = TMP / "restart_reconcile.py"
    p.write_bytes(src)
    spec = importlib.util.spec_from_file_location("restart_reconcile", str(p))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    mod.RULES, mod.SCHEDULE = FIXTURE_ROOT / "Utils/ops_watch_rules.json", FIXTURE_ROOT / "rimflow/dispatcher_schedule.json"
    print("  the alarm under test: restart_reconcile.py at %s" % sha)
    return mod


RR = _alarm_module(sys.argv[1:])
FAILS = []
SHIPPED = json.loads((FIXTURE_ROOT / "rimflow/dispatcher_schedule.json").read_text(encoding="utf-8"))
PINNED = dict(SHIPPED, restart_reconcile_s=600, restart_reconcile_held_s=3900, restart_reconcile_hold_fresh_s=480,
              restart_reconcile_pass_s=120, restart_reconcile_slack_s=60, restart_reconcile_lookback_s=86400)
LIM = RR.limits(PINNED)
FIRE = LIM["restart_reconcile_s"] - LIM["restart_reconcile_pass_s"] - LIM["restart_reconcile_slack_s"]
JOURNAL = [json.loads(x) for x in (HERE / "testdata/restart_goodbye_deferred_2026-12-01.jsonl").read_text(encoding="utf-8").splitlines()]
REQ = next(r for r in JOURNAL if r["do"] == "restart_request")
T0 = REQ["req_ts"]
VERIFIED = OW.epoch(next(r for r in JOURNAL if r["do"] == "restart_verified")["at"])


def check(ok, name):
    print("  %s %s" % ("ok  " if ok else "FAIL", name))
    if not ok:
        FAILS.append(name)


# ---- the instance, beat by beat, until the verify
first_due = None
beat = T0 + 60
while beat < VERIFIED:
    seen = [r for r in JOURNAL if OW.epoch(r["at"]) <= beat]
    if RR.join([], seen, beat, LIM, T0 - 1000) and first_due is None:
        first_due = beat
    beat += 60
check(first_due is None, "instance: no incident from the goodbye (23:29:13Z) to the verify (23:49:28Z)%s" % (
    "" if first_due is None else "; first one at +%d s" % (first_due - T0)))

# ---- planted: the goodbye is still no excuse for silence
rq = {"at": OW.iso(T0), "do": "restart_request", "seat": "BENCH", "req_ts": T0, "result": "request taken",
      "why": "DEFERRED (only the kill waits) by BENCH: goodbye"}
hold = lambda t: {"at": OW.iso(t), "do": "restart_hold", "seat": "BENCH"}  # noqa: E731
check(not RR.join([], [rq, hold(T0 + 400)], T0 + FIRE + 30, LIM, T0 - 1),
      "control: a deferred goodbye with a fresh hold waits")
check(RR.join([], [rq, hold(T0 + 400)], T0 + LIM["restart_reconcile_held_s"], LIM, T0 - 1),
      "planted: a held goodbye still alarms at restart_reconcile_held_s")
cx = {"at": OW.iso(T0 + 300), "do": "restart_cancel", "seat": "BENCH"}
check(RR.join([], [rq, hold(T0 + 400), cx], T0 + FIRE + 30, LIM, T0 - 1),
      "planted: a goodbye cancelled by its window alarms at the fire time (2026-11-01)")
early_cancel = dict(cx, at=OW.iso(T0 + 60))
check(RR.join([], [rq, early_cancel], T0 + 120, LIM, T0 - 1),
      "planted: a cancelled deferred goodbye alarms on the next pass even before the ordinary fire time")
taken_file = [{"seat": "BENCH", "ts": T0, "source": "done", "reason": "goodbye", "held": True}]
check(not RR.join(taken_file, [], T0 + FIRE, LIM, T0 - 1),
      "control: a deferred goodbye taken into a request file waits without a journal row")
check(RR.join(taken_file, [], T0 + LIM["restart_reconcile_held_s"], LIM, T0 - 1),
      "planted: a deferred goodbye taken into a request file still alarms at the held bound")
plain = dict(rq, why="requested by BENCH: goodbye")
check(RR.join([], [plain], T0 + FIRE + 30, LIM, T0 - 1), "planted: a goodbye taken with no hold and no kill alarms at the fire time")
tx = [{"seat": "BENCH", "ts": T0, "source": "transcript", "reason": "goodbye", "held": False}]
check(RR.join(tx, [hold(T0 + 400)], T0 + FIRE + 30, LIM, T0 - 1),
      "planted: a goodbye only in the transcript (no request anywhere) alarms at the fire time, a hold of the seat or not")

print("\nPASS: 0 failure(s)" if not FAILS else "\nFAIL: %d failure(s): %s" % (len(FAILS), FAILS))
sys.exit(1 if FAILS else 0)
