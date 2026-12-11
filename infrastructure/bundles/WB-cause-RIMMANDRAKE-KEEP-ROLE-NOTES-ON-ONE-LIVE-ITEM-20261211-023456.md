# WB-cause-RIMMANDRAKE-KEEP-ROLE-NOTES-ON-ONE-LIVE-ITEM-20261211-023456

State: done. 4 members, 4 closed --ring-class true-reading; all ALREADY FIXED by landed work; each check runs green on origin/main 1b360eaa4778.

- `RIMMANDRAKE_FIX_TIP_CHECK_RED_06AFF897` (selftest_boundary_check.py): the ring at 7e9fb99fcb36 was a true reading.
  1c2d2d1051 put `t_`-prefixed promises on design/specs/2026-12-01-conductor-jobs/boundary.md. 7209a24b7d cleared it.
  ops_watch read it clear at cf55d39bfce5. Close: true-reading.
- `RIMMANDRAKE_FIX_TIP_CHECK_RED_7D85C131` (selftest_tick_game_only_exit.py): KeyError 'stevedesktop', a fixture
  that read the host. 8c5d376c0a cleared it. ops_watch read it clear at 4c67736eade8. Close: true-reading.
- `RIMMANDRAKE_FIX_TIP_CHECK_RED_C17EA340` (tests_name_their_part.py check): a WreckedMachines test-table row named a
  whole unit. c717393dd4 cleared it. ops_watch read it clear at 28677c59a9ed. Close: true-reading.
- `RIMMANDRAKE_FIX_TIP_CHECK_RED_6C79AACE` (selftest_dispatch_two_games.py): a test that read the host after
  13141f5501. 13d8ac0778 cleared it. ops_watch read it clear at b87491ed2289. Close: true-reading.
- A fault with no ticket, fixed in this run: the C17EA340 alarm said only "no FAIL line" (8 rings on 6 items from
  2026-12-04 to 2026-12-11). tip_check.red_text() now gives a check's last lines when it prints no FAIL line. Test
  t_tip_check_alarm_carries_a_reason_without_fail_lines: red on a planted fault, green on the fix.

Landed: a680e20ded92 (tip_check.red_text), f11061f6fa6e (whole-unit list pruned, 55 entries). Fresh read: none owed (both code files FLAGGED, kind older).

Next: nothing in this bundle.
