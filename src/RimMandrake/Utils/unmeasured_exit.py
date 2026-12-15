"""unmeasured_exit.py - the one way a check says "I could not look": the phrase and the exit status, read in one place.

A check that could not take its reading (a toolchain this machine lacks, a game that is not up) prints UNMEASURED_PHRASE
and exits UNMEASURED_RC. The selftest runner (run_selftests.classify), the door, the nightly door and the tip check
(publish._run_tree_checks) read that pair as UNMEASURED: never a pass, never a red. The tip check holds its verified
pointer while a check of its pass reads UNMEASURED (design/specs/2026-12-04-test-time-budgets/boundary.md,
tip_check_holds_the_pointer_on_a_check_that_could_not_look).

Danger guarded: exit 0 after COULD NOT LOOK read green. On 2026-12-15 selftest_game_version_guard.py could not build
its net10.0 probe on SteveDesktop, exited 0, and read green at 0cea7c3b9cb2 and 5d2167e2c818, where Archmagi read the
real CS1061 break (design/specs/2026-12-15-tip-check-on-stevedesktop/trial.md).

Both halves are needed: an exit status alone also comes from a crash or another tool, and the phrase alone is printed by
children that go on to fail. 75 is sysexits EX_TEMPFAIL ("try again later"); Python itself never exits 75.
"""

# The children print this verbatim; grep it before changing this string.
UNMEASURED_PHRASE = "UNMEASURED, not a pass or a fail"
UNMEASURED_RC = 75


def could_not_look(rc, out):
    """True when a finished check said it could not look: exit UNMEASURED_RC and the phrase in its output."""
    return rc == UNMEASURED_RC and UNMEASURED_PHRASE in (out or "")
