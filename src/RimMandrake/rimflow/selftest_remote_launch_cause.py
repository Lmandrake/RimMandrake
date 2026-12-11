#!/usr/bin/env python3
"""selftest_remote_launch_cause.py -- a launch that failed is booked with the line that decided it and its cause, not
only the first line of the launcher's output (maturation_dispatch.launch_said).

Item RIMMANDRAKE_REPAIR_FLOWWORKS_FORM_REFUSAL_AT_THE_RUN_TEN. On 2026-12-11 at 9:19 AM PST FlowWorks's in-game visit 5
launch on SteveDesktop failed: the host's scratch_clone wrote "No space left on device". detached_helper printed its plan
line "REMOTE: launch on stevedesktop in ..." first and the failure after it; the tick kept only the first line, so the
book entry, the form repair's brief and the voided record read "filed ...; publish: pushed; REMOTE: launch on ..." and
named no cause. The same cut hides a host's wait refusal (POOL REFUSED) from wait_refusal, so a wait became a repair run.
Fixtures only: no ledger, no launch, no state.json.

    python3 src/RimMandrake/rimflow/selftest_remote_launch_cause.py      exit 0: every check passes
"""
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
os.environ["RM_FULLTEXT_DIR"] = tempfile.mkdtemp(prefix="remote_launch_cause_")   # fulltext side files stay here
import maturation_dispatch as MD    # noqa: E402

FAILS = []
ITEM = "RIMMANDRAKE_DRIVE_X_IN_GAME_VISIT_FIVE_RUN_TWO"
PLAN = "REMOTE: launch on stevedesktop in ~/rm/runs/clones/%s.det" % ITEM
# the host's output as the attempt record of 2026-12-11 9:19 AM PST holds it (paths shortened)
ENOSPC = "\n".join([
    PLAN,
    "LAUNCH_FAILED on stevedesktop: SYNCED 286c8289d -> 3f3763d31  (0 dirty file(s) merged in place, 10 carried past git)",
    "clone failed: scratch_clone failed (exit 1): scratch_clone: FAILED: git sparse-checkout disable: error: unable to "
    "write file src/a_south.png",
    "error: unable to write file src/a_west.png",
    "error: unable to write file src/b_east.png",
    "fatal: cannot create directory at 'src/b/Wrecked': No space left on device",
    "",
    "launch: making the clone /home/mandrake/rm/runs/clones/%s.det (a checkout: minutes)" % ITEM])
POOL = "\n".join([PLAN, "SYNCED 1 -> 2", "POOL REFUSED: pool full (6 of 6 clones live)"])
OK = "\n".join([PLAN, "DETACHED rm-detached-x-1", "REMOTE on stevedesktop, record /x.json"])


def check(cond, what):
    print(("PASS " if cond else "FAIL ") + what)
    if not cond:
        FAILS.append(what)


def book(rc, out, unit):
    s = {}
    ok, item, u, text, entry = MD.launch_counted(
        {}, s, {"mod": "X", "visit": 5, "cap": 1}, 1.0, "ingame_auto", {"visit_id": "0.2.0#5", "visit": 5},
        lambda: ITEM, lambda it: (True, "filed %s" % it), lambda it: (True, "publish: pushed"),
        lambda it: (rc, out, unit))
    return ok, text, entry


def main():
    ok, text, entry = book(1, ENOSPC, None)
    failed = entry.get("failed") or ""
    check(not ok and "No space left on device" in failed and "LAUNCH_FAILED on stevedesktop" in failed,
          "a remote launch that failed on the host is booked with its deciding line and its cause (%s)" % failed[:400])
    side = failed.rpartition(" lines): ")[2]
    whole_output = None
    if os.path.isfile(side):
        with open(side, encoding="utf-8") as output:
            whole_output = output.read()
    check("\n" not in failed and whole_output == ENOSPC,
          "the booked cause stays one line and points at the exact launch output (%s)" % side)
    ok, text, entry = book(2, POOL, None)
    check(not ok and entry.get("wait") is True,
          "a host's POOL REFUSED after the plan line reads as a wait, not a form refusal (%s)" % text[:300])
    ok, text, entry = book(0, OK, "rm-detached-x-1")
    check(ok and entry.get("failed") is None and PLAN in text,
          "a remote launch that started keeps its plan line as before (%s)" % text[:200])
    check(MD.launch_said("", 3, None) == "3" and MD.launch_said("REFUSED: x", 2, None) == "REFUSED: x",
          "an empty output reads as its exit code; a one-line refusal is kept whole")
    print("%d failed" % len(FAILS))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
