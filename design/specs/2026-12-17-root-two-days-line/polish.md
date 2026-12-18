# Polish: root disk two-days line (a record; nobody works it)

- 2026-12-17 (outside reviewer scan): `src/RimMandrake/Utils/selftest_scratch_reap_pressure_line.py` line 35 calls `tempfile.mkdtemp()` in `rules_with()` without removing the three temp folders on exit.
