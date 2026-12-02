#!/usr/bin/env python3
"""selftest_calibration_rows_current.py - the PRODUCTION calibration rows a free check can re-earn read CALIBRATED now
(RIMMANDRAKE_RECHECK_ADVANCE_CALIBRATION_TEST_PASSES_WITHOUT_ROW).

Only a CALIBRATED brief's refusal counts (refusal_contract.advisory). A free_check family's status is generated where
it is read (refusal_contract.status runs its free check, cached by the hash of its brief and its check;
RIMMANDRAKE_STOP_COMMITTING_GENERATED_JUDGE_CALIBRATION_FILE): no committed row can go stale. This test reads the
registry the pipeline reads (RC.calibration_path(), RM_JUDGE_CALIBRATION honoured) and the generator, not a cache: it
points the refusal store at an empty temp folder, so each free family's check runs now. It fails when a REQUIRED family
has no row, or a free family reads anything but CALIBRATED from its check now, or a free family's file carries a
generated field (status, hash, last_run) that would make status() read the record instead of the check.
selftest_maturation.py --submit builds its own registry, so it cannot catch a planted case that comes out wrong under
the real brief; this test can. It names the REQUIRED briefs' .py files below, and they are pipeline_files, so
./publish's door runs it on every change to them (src/RimMandrake/Utils/pipeline_tests.d/). A model_check family
spends to recalibrate and is not held here.

Every FAIL line carries a key: the current hash of the REQUIRED briefs, its digits spelt as letters. The door re-runs
a red test on the base commit and waves it through when the FAIL lines match there, with runs of 4+ digits blanked;
the key survives that blanking, so a brief edit on top of a red the base already had is a new red.

Fix a red: the free check named in the FAIL line came out wrong under the current brief; run it, read which planted
case came out the other way, and fix the brief or the check. Nothing is committed for the fix but the fix. Writes
only a temp folder. No model, no network."""
import os
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import refusal_contract as RC  # noqa: E402

# family -> brief files its row must include, named as paths so the door's input reader (publish.door_inputs)
# ties this test to them
REQUIRED = {
    "maturation_advance": ("src/RimMandrake/rimflow/maturation.py",),
    "evidence_gate": ("src/RimMandrake/rimflow/evidence_gate.py",),
}
FIX = "run the family's free_check, read which planted case came out the other way, and fix the brief or the check"
FAILS = []
DIGITS_AS_LETTERS = str.maketrans("0123456789", "ghijklmnop")


def key(files):
    """-> the briefs' current hash with no digits, so publish._norm (4+ digits -> N) cannot blank it."""
    return RC.brief_hash(list(files), RC.calibration_root()).translate(DIGITS_AS_LETTERS)


def check(name, ok, got="", files=()):
    print("%s %s%s" % ("ok  " if ok else "FAIL", name, "" if ok else "  got: %s [key %s]" % (
        got, key(files or [f for b in sorted(REQUIRED.items()) for f in b[1]]))))
    if not ok:
        FAILS.append(name)


def main():
    path = RC.calibration_path()
    if not os.path.exists(path):
        check("the calibration registry is readable", False, "%s does not exist; %s" % (path, FIX))
        return 1
    fams = RC.load_calibration(path)["families"]
    if not fams:
        check("the calibration registry holds families", False, "%s: unparseable or empty; %s" % (path, FIX))
        return 1
    for fam, brief in sorted(REQUIRED.items()):
        row = fams.get(fam)
        check("%s has a row in the registry" % fam, isinstance(row, dict), "no row in %s; %s" % (path, FIX), brief)
        if isinstance(row, dict):
            check("%s's row's brief includes %s" % (fam, ", ".join(brief)),
                  set(brief) <= set(row.get("brief") or ()), "%r" % (row.get("brief"),), brief)
            check("%s's row has a free_check" % fam, bool(row.get("free_check")), "%r" % (row.get("free_check"),),
                  brief)
    store = tempfile.mkdtemp(prefix="calibration_rows_current_")
    was = os.environ.get("RM_REFUSAL_DIR")
    os.environ["RM_REFUSAL_DIR"] = store        # no cache: each free check runs now
    try:
        for fam, row in sorted(fams.items()):
            if not isinstance(row, dict) or not row.get("free_check"):
                continue
            files = row.get("brief") or [fam]
            if os.path.isdir(path):
                recorded = sorted({"status", "hash", "last_run"} & row.keys())
                check("%s's file carries no generated field" % fam, not recorded,
                      "%s in %s; delete them: its status is generated where read" % (", ".join(recorded), path), files)
                if recorded:
                    # Judge the underlying check even when the registry still has an obsolete stamp.
                    st, last = RC.free_status(fam, row)
                else:
                    st = RC.status(fam)
                    last = RC.free_status(fam, row, run=False)[1]
            else:
                st = RC.status(fam)
                last = RC.free_status(fam, row, run=False)[1] if RC.generated(row) else row.get("last_run") or {}
            check("%s reads CALIBRATED from its free check now" % fam, st == "CALIBRATED",
                  "%s (%s); check %s; %s" % (st, last.get("cases") or last.get("out") or "no reading",
                                             " ".join(row["free_check"]), FIX), files)
    finally:
        if was is None:
            os.environ.pop("RM_REFUSAL_DIR", None)
        else:
            os.environ["RM_REFUSAL_DIR"] = was
        shutil.rmtree(store, ignore_errors=True)
    print("ALL PASS" if not FAILS else "%d FAILED: %s" % (len(FAILS), ", ".join(FAILS)))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
