#!/usr/bin/env python3
"""Acceptance check for RIMMANDRAKE_ROUTE_QUIET_SCAN_TO_WORK_DESKTOP_GEMINI_NOT_SONNET.

Verifies:
1. quiet_scan.py launch_argv names no model (no --model, no sonnet/opus/fable/haiku).
2. quiet_scan.py exports door_files_doc and Archmagi yields to a ready Work Desktop Gemini worker.
3. work_desktop_door.sh serves quiet-files in quiet_scan order and honors enabled/pauses/errors.
4. gemini_worker.py fetches quiet-files through the door when idle, reviews with roles/code_review.md,
   runs a blind fresh read beside any code fix, and marks clean files via code_review_status.py.
"""
import os
import shutil
import sys
import tempfile
from pathlib import Path

os.environ.setdefault("RM_UNDER_SELFTEST", "1")
HERE = Path(__file__).resolve().parent
RIMFLOW = HERE.parent
UTILS = RIMFLOW.parent / "Utils"
for _p in (str(RIMFLOW), str(UTILS)):
    if _p not in sys.path:
        sys.path.insert(0, _p)


def main():
    import selftest_quiet_scan as SQS
    import selftest_work_desktop_door as SWD
    import selftest_gemini_worker as SGW

    SQS.t_the_run_names_no_model_and_knows_the_method()
    print("PASS quiet_scan names no model")
    SQS.t_work_desktop_door_gets_the_file_list_and_archmagi_yields_to_it()
    print("PASS quiet_scan door_files_doc and Work Desktop yield")

    tmp = Path(tempfile.mkdtemp(prefix="accept_quiet_door_"))
    try:
        SWD.FAILS.clear()
        SWD.t_quiet_files_lists_the_quiet_scans_candidates(tmp)
        if SWD.FAILS:
            raise AssertionError("work_desktop_door quiet-files failed: %r" % (SWD.FAILS,))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print("PASS work_desktop_door quiet-files")

    SGW.t_quiet_scan_files_from_door_are_read_and_marked_clean_when_idle()
    print("PASS gemini_worker reads quiet scan files through door and marks clean")
    print("ALL PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
