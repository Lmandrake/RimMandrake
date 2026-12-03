# WB-cause-RIMMANDRAKE-RECALIBRATE-LOOK-JUDGE-BRIEFS-IGNITION-PAUSED-ON-UNTESTED-20261203-200350

State: done. 1 member, 1 closed.

- `RIMMANDRAKE_REWORD_CHART_PAUSE_NAMES_WHO_ACTS_NOT_HOLDING_FOR_USER`: REAL. Cause: the Maturation page chip came from
  a regex on the wait's words (`maturation_now.wait_reason`: owner|his answer|card), and the tick's words for a look
  that REFUSED under an UNTESTED brief said "hold no card" and "a paid run". Seen red on base 5a4c5cf557 (chip
  "waits: owner"). Fixed at 5a793a0cba91: `mod_next.may_run` carries `who` (from the tick's class or the block) and the
  tick row's `act`; `maturation_dispatch.look_stop_said` names the Conductor and the smallest act; the page leads with
  who and the act. Tests: `selftest_maturation_now.p21_a_paused_mod_names_who_acts`,
  `selftest_mod_next.t_who_acts_comes_from_the_class`, a new line of `selftest_report_cards`
  `t_a_stopped_look_is_read_by_its_cause`. Shaped with two cmd checks (HOLDS). Closed at 5a793a0cba91.
- Fresh read: not owed; the three changed code files are FLAGGED (`fresh_reader.py read --fix` says no paths need a read).
- Polish not taken: `design/specs/2026-11-23-one-failure-classifier/polish.md` line on `maturation_now.py:745` (CYCLED
  counts a killed run). `selftest_maturation_now.p9` pins `cycled == 4` with three killed runs, so the change alters what
  an existing check means; that is not polish.

Next: nothing in this bundle.
