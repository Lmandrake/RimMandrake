#!/usr/bin/env python3
"""The census of this tree: no tracked production Python file reads a migrated setting from its old file
(design/specs/2026-11-29-one-control-store/boundary.md, a-migrated-key-leaves-its-file-in-the-same-commit, on the
real tree). The census code itself is tested on fixtures in selftest_control_settings.py.

A background row of pipeline_tests.d (item RIMMANDRAKE_CUT_PUBLISH_GATE_TESTS_REDUNDANT_SLOW_UNSCOPED): the census
reads every tracked .py (77 s), so at the door each added or changed module selected it. The refresh at the tip runs
it and rings on a red.

    python3 src/RimMandrake/rimflow/selftest_settings_legacy_readers.py      exit 0: no legacy reader; 1: names each
"""
import os
import sys
from concurrent.futures import ProcessPoolExecutor

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ["RM_CONTROL_UNSEEDED"] = "1"
import control as C  # noqa: E402
import control_settings as S  # noqa: E402

STEPS = ("ticket-lane-steering", "mod-pipeline-steering", "holds-and-pauses", "caps-and-limits", "slot-allocator",
         "role-schedule", "account-plan")


def step_readers(step, root, tracked):
    return step, list(S._legacy_readers(root, tracked, [d for d in S.DECLARATIONS.values() if d.step == step]))


def main():
    root = C.REPO
    from pathlib import Path
    root = Path(root)
    tracked = S._tracked(root)
    bad = 0
    with ProcessPoolExecutor(max_workers=min(len(STEPS), os.cpu_count() or 1)) as ex:
        for step, legacy in ex.map(step_readers, STEPS, [root] * len(STEPS), [tracked] * len(STEPS)):
            print("%s %s: %d legacy readers%s" % ("ok  " if not legacy else "FAIL", step, len(legacy),
                                                  "".join("\n      " + str(x) for x in legacy)))
            bad += bool(legacy)
    print("PASS" if not bad else "FAILED %d steps" % bad)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
