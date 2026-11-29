# WB-pipeline-read-utils-20261129-090110: state

Done (1 of 1 members):
- `RIMMANDRAKE_READ_FIX_76F36027B0_WITH_FRESH_EYES`: REAL, fixed at 0d49990d9a57, closed at 2715c782019f.
  Fresh read of `src/RimMandrake/Utils/account_actuator.py` against the account-drain and account-end pages. One
  Problem (a-pull-switch-waits-for-live-runs): before a poll, the pass rewrote a waiting pull's notice without `drain`.
  That restarted `pull_drain_max_s` at every polling pass, and launches passed `drain_refusal` while the poll ran. Fix:
  `pull_waits()`, and the notice keeps `drain` through the poll. The new check in
  `selftest_account_actuator_drain.py` failed before the fix and passes after it. The file is FLAGGED (no third read).
Next: nothing. Live pass: none needed. The change is offline actuator logic, the timer's next pass runs it.
