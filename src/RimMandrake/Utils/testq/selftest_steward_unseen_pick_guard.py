#!/usr/bin/env python3
"""selftest_steward_unseen_pick_guard.py - the class guard of OPS_STEVE_UNSTICK_UNCLAIMED_ETBS_JTIY: a pick that the
filler's last pass did not see is no failed fill, so the steward raises no unclaimed incident for it at once.

The instance: the ops alarm STEVE_INCIDENT_UNCLAIMED rang twice on 2026-11-27 (31.5 min at 12:39Z, 31.7 min at 16:14Z).
Both readings were the steward incidents STEVE_LANE_UNSTICK_IDLE_UNOWNED_IDLEEMPTY_YVBFTB and _HBVIWH. Both read "fill
would queue Pyrelands/FlowWorks: ... but nothing is pending (the fill failed?)". In both, the filler pass of that tick
had seen no owed work, the steward's forecast minutes later in the same tick saw a pick, and the next tick queued it.
The steward called the race a fault at once, and the unclaimed incident aged past 30 min before the next proof.
The fix is ce3daded9b (testq.fill_once writes fill_seen.json; steward.unseen_pick_due).

The class: any pick the filler had no pass to see is a fault only after a grace, never at once. A pick the filler chose
and did not queue, and a mod with no filler record, stay a fault at once.

    python3 selftest_steward_unseen_pick_guard.py              the code of this checkout (green on the fix)
    python3 selftest_steward_unseen_pick_guard.py --at <rev>   the steward, testq and schema of <rev>, replayed on the
                                                               same instance (red at ce3daded9b^, the code of the alarm)

The test reads no symbol that the fix added, so the code before the fix fails a check instead of crashing.
"""
import argparse
import os
import shutil
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", "..", ".."))
REL = "src/RimMandrake/Utils/testq"
sys.path.insert(0, os.path.dirname(HERE))
import time_budget  # noqa: E402
FAILS = []


def check(ok, msg):
    print(("ok    " if ok else "FAIL  ") + msg)
    if not ok:
        FAILS.append(msg)


def lay_out(rev, tmp):
    """-> the testq folder of `rev`, laid out under `tmp` beside links to the rest of this checkout's src/RimMandrake, so
    the steward's own paths (HERE/../../rimflow, src/RimMandrake/contracts, T.REPO) resolve as they do in a checkout."""
    root = os.path.join(tmp, "tree")
    utils = os.path.join(root, "src", "RimMandrake", "Utils")
    os.makedirs(os.path.join(utils, "testq"))
    for name in os.listdir(os.path.join(REPO, "src", "RimMandrake", "Utils")):
        if name != "testq":
            os.symlink(os.path.join(REPO, "src", "RimMandrake", "Utils", name), os.path.join(utils, name))
    for name in os.listdir(os.path.join(REPO, "src", "RimMandrake")):      # rimflow, contracts and the rest
        if name != "Utils":
            os.symlink(os.path.join(REPO, "src", "RimMandrake", name), os.path.join(root, "src", "RimMandrake", name))
    arc = subprocess.run(["git", "-C", REPO, "archive", "--format=tar", rev, REL], capture_output=True, timeout=time_budget.CALL_S)
    if arc.returncode:
        print("COULD NOT LOOK: git archive %s %s: %s" % (rev, REL, arc.stderr.decode(errors="replace").strip()))
        sys.exit(2)
    subprocess.run(["tar", "-x", "-C", root], input=arc.stdout, check=True, timeout=time_budget.CALL_S)
    return os.path.join(root, REL)


def t_an_already_imported_testq_stops_the_run_before_it_writes():
    """A harness that imports steward (so testq) first leaves QHOME on ITS environment's queue, not the temp one:
    main() then overwrites and deletes fill_seen.json in that queue."""
    if os.environ.get("RM_UNSEEN_PICK_SELFTEST_CHILD"):
        return
    with tempfile.TemporaryDirectory(prefix="rf_unseen_decoy_") as decoy:
        kept = os.path.join(decoy, "fill_seen.json")
        sentinel = '{"sentinel": true}\n'
        with open(kept, "w", encoding="utf-8") as f:
            f.write(sentinel)
        code = ("import sys; sys.path.insert(0, %r); import testq, selftest_steward_unseen_pick_guard as ST; "
                "sys.exit(ST.main())" % HERE)
        r = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=time_budget.CALL_S,
                           env=dict(os.environ, TESTQ_QUEUE=decoy, RM_UNSEEN_PICK_SELFTEST_CHILD="1"))
        unchanged = os.path.exists(kept) and open(kept, encoding="utf-8").read() == sentinel
        check(unchanged and r.returncode != 0 and "not the temp one" in r.stderr,
              "testq imported first: the run stops and the other queue keeps fill_seen.json (rc %s, unchanged %s)"
              % (r.returncode, unchanged))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--at", help="replay the instance on the testq code of this git rev")
    a = ap.parse_args()
    tmp = tempfile.mkdtemp(prefix="rf_unseen_pick_")
    try:
        code = lay_out(a.at, tmp) if a.at else HERE
        queue, items = os.path.join(tmp, "queue"), os.path.join(tmp, "items")
        led = os.path.join(tmp, "ledger", "events.jsonl")
        for d in (queue, items, os.path.dirname(led), os.path.join(tmp, "pulse"), os.path.join(tmp, "ops")):
            os.makedirs(d, exist_ok=True)
        open(led, "w").close()
        for k in ("RIMFLOW_SEAT", "CLAUDE_PROJECT_DIR", "TESTQ_FILL_MODS"):
            os.environ.pop(k, None)
        os.environ.update(TESTQ_QUEUE=queue, RIMFLOW_LEDGER=led, RIMFLOW_ITEMS=items, TESTQ_INGEST_PUSH="0",
                          RM_PULSE_STATE=os.path.join(tmp, "pulse"), RM_OPS_WATCH_DIR=os.path.join(tmp, "ops"))
        sys.path.insert(0, code)
        import schema as S
        import testq as T
        if os.path.realpath(T.QHOME) != os.path.realpath(queue):        # everything below writes and deletes in T.QHOME: stop before touching it
            raise SystemExit("selftest stopped: testq was imported first and its queue %s is not the temp one" % T.QHOME)
        import steward as W
        if not a.at:
            t_an_already_imported_testq_stops_the_run_before_it_writes()
        check(os.path.dirname(os.path.abspath(W.__file__)) == os.path.abspath(code),
              "the steward under test is the one of %s: %s" % (a.at or "this checkout", W.__file__))
        W.tick_timer_state = lambda: "active"      # the real ones ask this machine's systemd
        W.tick_run_start = lambda: W.NOT_RUNNING
        W.boot_epoch = lambda: None                # this machine's boot: a fresh one would excuse a stale case
        T.ensure_dirs()
        now = time.time()
        T.fill_plan = lambda *a, **k: {"verdict": "pick", "pick": ["toggle_river_steam"],
                                       "text": "would queue toggle_river_steam"}

        # the instance: the filler's pass a minute ago saw no owed work; the steward's forecast now sees a pick
        S.dump({"Mock": {"verdict": "exhausted", "epoch": now - 60, "at": W.iso(now - 60)}}, T.q("fill_seen.json"))
        ls = W.lane_state(now, ["Mock"])
        check(ls["state"] == "IDLE_EMPTY" and ls["reason"].startswith("fill would queue"),
              "the instance is the IDLE_EMPTY pick of 2026-11-27: %s %s" % (ls["state"], ls["reason"][:120]))
        check(ls["fault_at"] is not None and ls["fault_at"] > now,
              "a pick the filler's last pass did not see is no fault at once: fault_at=%s now=%.0f (%s)"
              % (ls["fault_at"], now, ls["reason"][:160]))

        # the rest of the class: what stays a fault at once
        S.dump({"Mock": {"verdict": "pick", "epoch": now - 60, "at": W.iso(now - 60)}}, T.q("fill_seen.json"))
        ls = W.lane_state(now, ["Mock"])
        check(ls["fault_at"] == 0, "a pick the filler chose and did not queue is a fault at once: %s" % ls["fault_at"])
        os.remove(T.q("fill_seen.json"))
        ls = W.lane_state(now, ["Mock"])
        check(ls["fault_at"] == 0, "a pick with no filler record is a fault at once: %s" % ls["fault_at"])
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print("ALL PASS" if not FAILS else "%d FAILED" % len(FAILS))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
