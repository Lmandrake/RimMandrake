#!/usr/bin/env python3
"""Every tracked production reader of a setting is a program that stops on a missing or unreadable setting
(design/specs/2026-11-29-one-control-store/boundary.md, every-act-is-a-program and no-reader-falls-back-to-a-default, on
the real tree; the checks themselves are tested on planted sources in selftest_control_settings.py).

    python3 src/RimMandrake/rimflow/selftest_settings_legacy_readers.py      exit 0: no fault; 1: names each reader
"""
import os
from pathlib import Path
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ["RM_CONTROL_UNSEEDED"] = "1"
import control as C  # noqa: E402
import control_settings as S  # noqa: E402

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
    print("PASS" if not faults else "FAILED")
    return 1 if faults else 0


if __name__ == "__main__":
    sys.exit(main())
