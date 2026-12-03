# WB-cause-RIMMANDRAKE-CLOSE-SWITCH-REQUEST-ONCE-MET-OLD-ONE-REFIRED-20261203-192022

System: cause:RIMMANDRAKE_CLOSE_SWITCH_REQUEST_ONCE_MET_OLD_ONE_REFIRED (home pipeline:account-plan). Worker: detached
BENCH run, 2026-12-03.

| member | class | outcome | commits |
|---|---|---|---|
| RIMMANDRAKE_STOP_ACCOUNT_PLAN_DOUBLE_SWITCH_FIVE_SEQUENCES_SIM_FOUND | ALREADY FIXED (F1 to F5 and the ORDER 18 ruling were on main), plus one REAL test gap | closed | b49086de67, 616ec44621, reader repair 783c8e42e9 |

The test gap: `selftest_account_plan_double_switch.py --grid` printed its count of unasked double switches and always
exited 0, so the acceptance test could not go red. Now it exits 1. Red: `RESCUE_COOLDOWN_S` planted at 0 gave exit 1
(6 unasked). Green on main: exit 0. The `RESCUE_COOLDOWN_S` comment said 62 such doubles; it now states the 6 measured
today.

Fresh reader (sealed, b49086de67): FIX. The grid counted the replay of an already-met request as an operator command.
The reader repaired the count and flagged the file (783c8e42e9). On 783c8e42e9 the grid reads 0 unasked of 169 doubles
in 1,440 scenarios, exit 0, in 574 s.

Evidence: /mnt/d/ClaudeWork/rimmandrake/scratch/acct_dsw_1796325800/ (grid_real.log, grid_planted.log, grid3.log).
No live pass: the account plan's change is offline and test-only, and the plan runs live on its own timer, unchanged.

State: all members have an outcome. Bundle done.
