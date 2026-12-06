# Polish: preflight own unit

- `src/RimMandrake/rimflow/selftest_preflight_unit.py:23-25,170`: `tempfile.mkdtemp` directories (`preflight_unit_disp_`, `preflight_unit_sdir_`, `preflight_unit_ctrl_`, `preflight_unit_db_`) are not removed on exit.
