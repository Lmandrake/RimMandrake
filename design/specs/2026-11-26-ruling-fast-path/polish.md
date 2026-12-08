# Polish: ruling_fast.py

- `design/specs/2026-11-26-ruling-fast-path/boundary.md:59` (LIMITS) names `time_budget.CALL_S`, while `src/RimMandrake/rimflow/ruling_fast.py` uses `time_budget.RIMFLOW_S` (for `cli.py` and `mod_owner_hold.py`) and `time_budget.PUBLISH_S` (for `./publish`).
