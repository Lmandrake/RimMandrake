#!/usr/bin/env python3
"""selftest_shared_queue.py (RimMandrake side): runs HanSolo's harness/selftest_shared_queue.py and reads one PASS line
per promise of design/specs/2026-12-22-shared-game-queue/boundary.md.

The code and its real tests live in HanSolo (harness/shared_queue.py, harness/selftest_shared_queue.py), because the
mover moves HanSolo runs; this file exists so boundary_check.py can read the promise names here. It needs Linux /proc,
tmux, rsync and a HanSolo clone ($HANSOLO_ROOT, else ~/hansolo): run it on Archmagi or Guardian.

    python3 design/specs/2026-12-22-shared-game-queue/selftest_shared_queue.py

Exit 0: every promise PASSed there. 1: a promise FAILed or had no line. 2: COULD NOT LOOK (no HanSolo clone, no /proc):
never read as a pass.
"""

import os
import subprocess
import sys

HANSOLO = os.path.expanduser(os.environ.get("HANSOLO_ROOT") or "~/hansolo")
TESTS = os.path.join(HANSOLO, "harness", "selftest_shared_queue.py")
_OUT = {}


def _lines():
    if "out" not in _OUT:
        p = subprocess.run([sys.executable, TESTS], cwd=HANSOLO, capture_output=True, text=True, timeout=1800)
        _OUT["out"] = p.stdout + p.stderr
    return _OUT["out"]


def _passed(name):
    out = _lines()
    if ("PASS %s " % name) not in out:
        detail = next(
            (ln for ln in out.splitlines() if ln.startswith("FAIL %s" % name)), "no line for it")
        raise AssertionError("HanSolo's %s did not PASS: %s" % (name, detail))


def t_look_reads_both_machines_own_queues():
    _passed("t_look_reads_both_machines_own_queues")


def t_a_machine_that_cannot_be_reached_reads_could_not_look_and_moves_nothing():
    _passed("t_a_machine_that_cannot_be_reached_reads_could_not_look_and_moves_nothing")


def t_a_starved_run_is_a_hansolo_waiter_past_one_full_wait():
    _passed("t_a_starved_run_is_a_hansolo_waiter_past_one_full_wait")


def t_a_free_game_with_a_waiter_of_its_own_machine_is_not_offered():
    _passed("t_a_free_game_with_a_waiter_of_its_own_machine_is_not_offered")


def t_a_run_that_holds_a_game_is_never_moved():
    _passed("t_a_run_that_holds_a_game_is_never_moved")


def t_move_without_apply_writes_nothing():
    _passed("t_move_without_apply_writes_nothing")


def t_move_keeps_the_target_game_for_the_moved_run():
    _passed("t_move_keeps_the_target_game_for_the_moved_run")


def t_the_moved_run_stands_first_in_the_target_queue():
    _passed("t_the_moved_run_stands_first_in_the_target_queue")


def t_move_stops_the_source_loop_and_hands_the_run_over():
    _passed("t_move_stops_the_source_loop_and_hands_the_run_over")


def t_the_run_folder_arrives_whole_on_the_target():
    _passed("t_the_run_folder_arrives_whole_on_the_target")


def t_a_move_that_fails_before_the_copy_leaves_the_source_as_it_was():
    _passed("t_a_move_that_fails_before_the_copy_leaves_the_source_as_it_was")


def t_a_move_cut_from_outside_ends_with_the_run_on_the_target():
    _passed("t_a_move_cut_from_outside_ends_with_the_run_on_the_target")


def t_tick_moves_at_most_one_run_per_call():
    _passed("t_tick_moves_at_most_one_run_per_call")


def t_a_closed_target_machine_takes_no_move():
    _passed("t_a_closed_target_machine_takes_no_move")


def t_the_source_stop_file_never_enters_the_commit_that_reaches_the_target():
    _passed("t_the_source_stop_file_never_enters_the_commit_that_reaches_the_target")


def t_the_target_account_is_chosen_before_the_source_stops():
    _passed("t_the_target_account_is_chosen_before_the_source_stops")


def t_a_target_with_no_account_that_can_run_it_takes_no_move():
    _passed("t_a_target_with_no_account_that_can_run_it_takes_no_move")


def t_the_arrived_run_reads_as_the_newest_copy():
    _passed("t_the_arrived_run_reads_as_the_newest_copy")


def t_a_move_ends_with_the_run_alive_on_the_target():
    _passed("t_a_move_ends_with_the_run_alive_on_the_target")


def t_a_start_that_fails_on_the_target_brings_the_run_back():
    _passed("t_a_start_that_fails_on_the_target_brings_the_run_back")


def t_a_run_that_runs_nowhere_rings_the_conductor_once():
    _passed("t_a_run_that_runs_nowhere_rings_the_conductor_once")


def t_a_run_whose_start_cannot_be_read_is_never_started_twice():
    _passed("t_a_run_whose_start_cannot_be_read_is_never_started_twice")


def t_the_run_works_on_while_its_folder_is_copied():
    _passed("t_the_run_works_on_while_its_folder_is_copied")


def t_a_control_file_of_the_first_copy_never_reaches_the_target():
    _passed("t_a_control_file_of_the_first_copy_never_reaches_the_target")


def t_a_slow_copy_is_never_cut_by_the_clock():
    _passed("t_a_slow_copy_is_never_cut_by_the_clock")


def t_a_copy_whose_link_went_silent_ends_and_the_run_works_on():
    _passed("t_a_copy_whose_link_went_silent_ends_and_the_run_works_on")


def t_the_copy_goes_through_the_fast_door_in_both_directions():
    _passed("t_the_copy_goes_through_the_fast_door_in_both_directions")


def t_a_fast_door_that_fails_leaves_the_slow_one():
    _passed("t_a_fast_door_that_fails_leaves_the_slow_one")


def t_a_run_that_got_its_game_during_the_copy_is_not_stopped():
    _passed("t_a_run_that_got_its_game_during_the_copy_is_not_stopped")


def main():
    if not os.path.isfile(TESTS) or not os.path.isdir("/proc/self"):
        print("COULD NOT LOOK: %s needs a HanSolo clone with %s and Linux /proc (run it on Archmagi or Guardian)"
              % (os.path.basename(__file__), TESTS))
        return 2
    bad = 0
    for t in (t_look_reads_both_machines_own_queues,
              t_a_machine_that_cannot_be_reached_reads_could_not_look_and_moves_nothing,
              t_a_starved_run_is_a_hansolo_waiter_past_one_full_wait,
              t_a_free_game_with_a_waiter_of_its_own_machine_is_not_offered,
              t_a_run_that_holds_a_game_is_never_moved,
              t_move_without_apply_writes_nothing,
              t_move_keeps_the_target_game_for_the_moved_run,
              t_the_moved_run_stands_first_in_the_target_queue,
              t_move_stops_the_source_loop_and_hands_the_run_over,
              t_the_run_folder_arrives_whole_on_the_target,
              t_a_move_that_fails_before_the_copy_leaves_the_source_as_it_was,
              t_a_move_cut_from_outside_ends_with_the_run_on_the_target,
              t_tick_moves_at_most_one_run_per_call,
              t_a_closed_target_machine_takes_no_move,
              t_the_source_stop_file_never_enters_the_commit_that_reaches_the_target,
              t_the_target_account_is_chosen_before_the_source_stops,
              t_a_target_with_no_account_that_can_run_it_takes_no_move,
              t_the_arrived_run_reads_as_the_newest_copy,
              t_a_move_ends_with_the_run_alive_on_the_target,
              t_a_start_that_fails_on_the_target_brings_the_run_back,
              t_a_run_that_runs_nowhere_rings_the_conductor_once,
              t_a_run_whose_start_cannot_be_read_is_never_started_twice,
              t_the_run_works_on_while_its_folder_is_copied,
              t_a_control_file_of_the_first_copy_never_reaches_the_target,
              t_a_slow_copy_is_never_cut_by_the_clock,
              t_a_copy_whose_link_went_silent_ends_and_the_run_works_on,
              t_the_copy_goes_through_the_fast_door_in_both_directions,
              t_a_fast_door_that_fails_leaves_the_slow_one,
              t_a_run_that_got_its_game_during_the_copy_is_not_stopped):
        try:
            t()
            print("PASS", t.__name__)
        except AssertionError as e:
            bad += 1
            print("FAIL", t.__name__, e)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
