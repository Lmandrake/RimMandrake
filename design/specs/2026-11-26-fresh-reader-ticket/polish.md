# Polish beside design/specs/2026-11-26-fresh-reader-ticket/boundary.md

- `src/RimMandrake/rimflow/selftest_fresh_reader.py:336` (`t_a_read_with_wait_never_retries_a_stopped_mod`): risk: `check_stops` only tests `mod_owner_hold.held`; `control.blocking` and `control.Unreadable` branches are untested for `Stopped` vs retry.
