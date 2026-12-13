#!/usr/bin/env python3
"""The census of this tree: no tracked production Python file reads a migrated setting from its old file
(design/specs/2026-11-29-one-control-store/boundary.md, a-migrated-key-leaves-its-file-in-the-same-commit, on the
real tree). The census code itself is tested on fixtures in selftest_control_settings.py.

A background row of pipeline_tests.d (item RIMMANDRAKE_CUT_PUBLISH_GATE_TESTS_REDUNDANT_SLOW_UNSCOPED): the census
reads every tracked .py (about 80 s), so at the door each added or changed module selected it. The refresh at the tip
runs it and rings on a red. One process: a pool of seven broke under six parallel copies (a worker killed, 2026-12-04),
and the refresh runs in a slice with a memory limit.

    python3 src/RimMandrake/rimflow/selftest_settings_legacy_readers.py      exit 0: no legacy reader; 1: names each
"""
import os
from pathlib import Path
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ["RM_CONTROL_UNSEEDED"] = "1"
import control as C  # noqa: E402
import control_settings as S  # noqa: E402

STEPS = ("ticket-lane-steering", "mod-pipeline-steering", "holds-and-pauses", "caps-and-limits", "slot-allocator",
         "role-schedule", "account-plan", "gemini-first", "claude-for-mod-builds", "mod-build-provider",
         "mod-steward-provider", "mod-blind-provider", "mod-in-game-provider", "local-generation-park", "router-binds", "router-route-marks", "role-caps",
         "lane-flags")


def step_readers(step, root, tracked):
    return step, list(S._legacy_readers(root, tracked, [d for d in S.DECLARATIONS.values() if d.step == step]))


def reader_checks(root):
    """-> a line for each fault of a tracked setting reader of this tree: one that calls a model or reads a rule from
    prose (every-act-is-a-program), or one that goes on with a value after SettingMissing or SettingUnreadable
    (no-reader-falls-back-to-a-default). The checks are those of selftest_control_settings.py, which tests them on
    planted sources at the door; here they read every reader that setting_readers finds (moved out of that test:
    the scan made every publish select it; item RIMMANDRAKE_CUT_PUBLISH_GATE_TESTS_REDUNDANT_SLOW_UNSCOPED)."""
    import selftest_control_settings as T
    readers = list(S.setting_readers(root))
    bad = [] if readers else ["no migrated setting reader was found: the census cannot see"]
    for path in readers:
        for name, check in (("calls a model or reads prose", lambda p=path: T.deterministic(T.reader_nodes(root / p))),
                            ("falls back to a default", lambda p=path: T.no_fallback(T.accesses(root / p)))):
            try:
                check()
            except AssertionError as e:
                bad.append("%s %s: %s" % (path, name, str(e)[:300]))
    return readers, bad


def main():
    root = Path(C.REPO)
    readers, faults = reader_checks(root)
    print("%s setting readers: %d read, %d faults%s" % ("ok  " if not faults else "FAIL", len(readers), len(faults),
                                                       "".join("\n      " + x for x in faults)))
    tracked = S._tracked(root)
    bad = bool(faults)
    for step in STEPS:
        _step, legacy = step_readers(step, root, tracked)
        print("%s %s: %d legacy readers%s" % ("ok  " if not legacy else "FAIL", step, len(legacy),
                                              "".join("\n      " + str(x) for x in legacy)))
        bad += bool(legacy)
    print("PASS" if not bad else "FAILED %d checks" % bad)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
