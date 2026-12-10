# Polish beside design/specs/2026-11-24-run-on-steve/boundary.md

- `src/RimMandrake/rimflow/control.py` (`remote_stop`): treats `rc == 0` with empty stdout/stderr as `done` (`(the host said nothing)`) instead of `COULD NOT LOOK`, unlike `host_stops`.
