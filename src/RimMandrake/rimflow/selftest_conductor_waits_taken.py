#!/usr/bin/env python3
"""selftest_conductor_waits_taken.py - the tests of design/specs/2026-11-29-conductor-waits-taken-by-run/boundary.md.

Each t_ function is one promise of that page, by name. Each one runs the case of the same name where it lives:
selftest_list_dispatch.py (the take row and its brief), selftest_owed_view.py (the matcher, the WINDOW ACT: note, the
take check) and selftest_reconcile_check_decides.py (reconcile.assess). Offline. Seen red on the base.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
for _p in (HERE, os.path.dirname(HERE)):
    if _p not in sys.path:
        sys.path.insert(0, _p)
sys.dont_write_bytecode = True


def _ld(name):
    import selftest_list_dispatch as LDT     # its chk() collects failures in FAILS instead of raising
    before = len(LDT.FAILS)
    getattr(LDT, name)()
    assert len(LDT.FAILS) == before, "; ".join(LDT.FAILS[before:])


def _ov(name):
    import selftest_owed_view as OVT
    getattr(OVT, name)()


def t_a_passed_wait_that_names_the_conductor_gets_one_take_run():
    _ld("t_a_passed_wait_that_names_the_conductor_gets_one_take_run")


def t_a_window_act_note_keeps_the_wait_for_the_window():
    _ld("t_a_window_act_note_keeps_the_wait_for_the_window")
    _ov("t_a_window_act_note_keeps_the_wait_for_the_window")


def t_a_negated_mention_is_not_a_conductor_wait():
    _ov("t_a_negated_mention_is_not_a_conductor_wait")


def t_the_take_brief_carries_evidence_for_ask():
    _ld("t_the_take_brief_carries_evidence_for_ask")


def t_take_check_reads_red_on_a_passed_conductor_wait():
    _ov("t_take_check_reads_red_on_a_passed_conductor_wait")


def t_an_item_with_a_check_is_never_offered_as_reconcile():
    import selftest_reconcile_check_decides as RCT
    RCT.t_an_item_with_a_check_is_never_offered_as_reconcile()


def main():
    failed = 0
    for t in (t_a_passed_wait_that_names_the_conductor_gets_one_take_run,
              t_a_window_act_note_keeps_the_wait_for_the_window, t_a_negated_mention_is_not_a_conductor_wait,
              t_the_take_brief_carries_evidence_for_ask, t_take_check_reads_red_on_a_passed_conductor_wait,
              t_an_item_with_a_check_is_never_offered_as_reconcile):
        try:
            t()
            print("PASS", t.__name__)
        except Exception as e:  # noqa: BLE001
            failed += 1
            print("FAIL", t.__name__, "%s: %s" % (type(e).__name__, str(e)[:400]))
    print("selftest_conductor_waits_taken: %s" % ("PASS" if not failed else "FAIL (%d)" % failed))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
