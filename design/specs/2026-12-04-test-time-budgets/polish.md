# Polish: test-time-budgets


- `src/RimMandrake/Utils/tip_check.py` `_pass`: a check the deadline cut (`deadline_cut`) is retried alone, one per run, and the run then ends with most of `TIP_BUDGET_S` unused; on 2026-12-07 06:21-07:00 PST six such retries took six runs (35-148 s each, about 3-4 min apart) before the pass went on. risk: running the remaining retries one after another in the same run, each alone and with no deadline, can hold the verifier lock past the budget when several retries are slow, which the refresh then waits for.
