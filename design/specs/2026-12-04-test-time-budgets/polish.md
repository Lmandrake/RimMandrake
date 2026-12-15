# Polish: test-time-budgets

- `src/RimMandrake/Utils/systemd/rm-tip-check.service`: update stale header comment on line 3 (`TIP_BUDGET_S (600 s)` -> `7860 s`) and line 29 (`gives back its full checks after POINTER_FRESH_S` -> door keeps its budget under `door_keeps_its_budget_when_the_pointer_is_stale`).
- `src/RimMandrake/Utils/selftest_game_version_guard.py`: `t_companion_probe_uses_a_net10_sdk` patches `subprocess.run` without forwarding non-`dotnet` calls; risk: with `RM_DATA_ROOT` unset and no `~/.cache/rimmandrake/rmpaths_root.json`, `import winbuild` calls `agent_storage.py` through that mock and fails with `RmDataRootUnset: ... NETSDK1045`.
