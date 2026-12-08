# Polish: one decider


- `src/RimMandrake/rimflow/job_result.py` (`check_text`, `_check_value`): omit `(or \`<key>: none\` ...)` from the `MISSING` / empty-value repair hints for `ACCEPTANCE` when `STATUS` is `DONE` and for `NEXT` when `STATUS` is `LEFT OPEN` or `BLOCKED`, since `_check_value` rejects `none` in those states.
