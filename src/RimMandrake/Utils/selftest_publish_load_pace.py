#!/usr/bin/env python3
"""The outcome check of RIMMANDRAKE_PACE_PUBLISH_CHECKS_BY_MACHINE_LOAD_READ_37: ./publish's checks and the Codex lane
read the machine's load line. It runs the promises of that item from their pages' own tests files:

  design/specs/2026-11-24-treecheck-slots/boundary.md   selftest_treecheck_slots.py (the check line reads the load)
  design/specs/2026-11-27-codex-lane/boundary.md        selftest_codex_lane.py (the lane starts nothing over the line)

Every test uses a fake load reading; none reads this machine's load. exit 0 all green, 1 a red.
"""
import os
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
RIMFLOW = os.path.join(os.path.dirname(HERE), "rimflow")
for _p in (HERE, RIMFLOW):
    if _p not in sys.path:
        sys.path.insert(0, _p)

LOAD_TESTS = ("t_checks_wait_while_the_machine_is_over_its_line", "t_a_publish_always_moves_over_the_line",
              "t_under_the_line_the_count_bound_alone_holds",
              "t_a_load_that_cannot_be_read_is_said_and_the_checks_go_on", "t_the_checks_read_the_machine_line")


def main():
    reds = []
    import selftest_treecheck_slots as T
    for name in LOAD_TESTS:
        t = getattr(T, name, None)
        if t is None:
            T.check(False, "%s: no such test in selftest_treecheck_slots.py" % name)
            continue
        tmp = tempfile.mkdtemp(prefix=name[2:20] + "-", dir=T.BASE)
        try:
            t(tmp)
        except Exception as e:  # noqa: BLE001 - a crash of one test is a red of that promise, named
            T.check(False, "%s crashed: %r" % (name, e))
        os.environ["PUBLISH_RM_ROOT"] = T.BASE
    reds += T.FAILS
    import selftest_codex_lane as C
    t = getattr(C, "t_the_lane_starts_nothing_over_the_machine_line", None)
    try:
        if t is None:
            raise AssertionError("no such test in selftest_codex_lane.py")
        t()
        print("ok   the lane starts nothing over the machine line")
    except Exception as e:  # noqa: BLE001
        print("FAIL the lane starts nothing over the machine line: %s: %s" % (type(e).__name__, e))
        reds.append("codex lane")
    finally:
        shutil.rmtree(C._TMP, ignore_errors=True)
    print("%s: %d red" % ("RED" if reds else "GREEN", len(reds)))
    return 1 if reds else 0


if __name__ == "__main__":
    sys.exit(main())
