# Polish: `live_line.check` run-in-flight and on-demand runs

- `src/RimMandrake/rimflow/live_line.py`: not handled: if `_systemctl_show(svc, "SubState", runner)` fails (returns `""` or `"error ..."`) while `Result` and `ExecMainStartTimestamp` succeed in the same `check()` call, `_on_demand_run` (`live_line.py:382`) does not reject empty or `"error ..."` `SubState` values and could treat an in-flight run as finished.
