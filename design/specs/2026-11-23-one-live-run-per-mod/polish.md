# Polish: one live ledger run per mod

A record. Nobody takes lines from it for now.

- `live_unread` is said only on a `live` row; a held or paused row omits it.
- `stop_live` reads raw `gather`, so it misses a run that only `own_live` sees (a record that names no mod).
- The builder launch test takes the `red` kind only, not `red_seen` (one code path, one env).
- `end_ledger_runs` never books the end of a ledger run whose unit died unfinished and that no placement read; the mod
  is free (the unit is measured gone), only the book entry stays open.
- Codex review 2026-11-24, not significant in ordinary operation (same_visit_older_mod_failure, `selftest_live_kinds.py:227`): In one kind B visit, a driver records MOD FAILURE on build A, fixes it and records SUCCESS with valid mod_fix evidence on B, then rebuilds for another check and records one ENVIRONMENT FAULT on C. The changed test would pass an exit reader that reports this sequence as MOD failure even though C has only a spoiled run.
- `selftest_one_live_run_per_mod.py:379` passes a new `tempfile.mkdtemp(prefix="one_live_run_per_mod_world_")` to `own_world` without removing it in `main()`.
