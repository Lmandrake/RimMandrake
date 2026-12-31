# Polish beside design/specs/2026-11-24-run-on-steve/boundary.md

- `src/RimMandrake/rimflow/control.py` (`remote_stop`): treats `rc == 0` with empty stdout/stderr as `done` (`(the host said nothing)`) instead of `COULD NOT LOOK`, unlike `host_stops`.
- `boundary.md` (remote-launch-runs-origin-main) and the `run_host.in_bench` docstring still name
  `work_bundle.remote_argv` and `t_both_remote_launchers_share_the_sync`; `work_bundle.py` left main with the retired
  pipelines.
