# POLISH: work bundles (one line each, no ticket; beside `boundary.md`)

- risk: in `launch_remote`, a host bundle id equal to the held placeholder's id (the same second) lets `store_write` overwrite the live record.
- Nothing writes `rec["sort_closed"]`, so an onboarding "done already" close reads `fixed` instead of `already_fixed`; both count as done.

## (fresh read, WB-pipeline-read-rimflow-20261128-232156, 2026-11-28)

- `boundary.md` DOES NOT SURVIVE: not handled: a lander that raises in `reader_step` (read as rc 4) has no test.
- `src/RimMandrake/rimflow/selftest_work_bundle.py` leaves its `TMP` and `wb-polish-` temporary folders on disk at exit (no `atexit` or `finally` cleanup).
