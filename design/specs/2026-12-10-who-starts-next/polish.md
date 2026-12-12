# Later list: polish for waiting starts ranked by what each holds up

One line per claim, beside `boundary.md`.

- `src/RimMandrake/rimflow/waiting_starts.py` (`_thaw_before_forget`) and `src/RimMandrake/rimflow/selftest_waiting_starts.py` (`t_journal_preserves_success_alias_after_freeze`): `_thaw_before_forget` picks `systemctl` when `path is None` even when `RM_WAITING_STARTS_STATE` redirects to a temp file, so `t_journal_preserves_success_alias_after_freeze` calls `W.systemctl('thaw', 'rm-review', None)` and avoids `subprocess.run` only because `machine` is unset; risk: a test fixture that sets `machine` under `RM_WAITING_STARTS_STATE` would invoke live `systemctl --user thaw`.
