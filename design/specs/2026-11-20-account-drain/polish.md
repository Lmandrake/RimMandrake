# Polish: the account drain (`account_actuator.py`), beside `boundary.md`

- `src/RimMandrake/Utils/selftest_account_actuator_drain.py` (a-pull-switch-waits-for-live-runs, "while the poll runs the notice still refuses a new launch"): the check reads `in_poll[1:]`, so the first poll of the pull is never read. On the real code that first notice already reads soft with drain true (measured 2026-11-29: 25 polls, all soft/drain), so `in_poll` whole would pass and would also see a first pass that writes no drain notice.
