# BOUNDARY: a launch that raises after its record exists, Design Version 0.1.0

Code: `detached_helper.raised_launch`, the `try` of `detached_helper._launch_locked` after `reserve_record`, and `detached_helper.unit_reading` with `live_status` on it, in
`src/RimMandrake/rimflow/detached_helper.py`. Item: `RIMMANDRAKE_REAP_DEAD_LANE_RUN_HOLDS_CLONE_AND_ITEM`. Each
promise has a test of its name in `src/RimMandrake/rimflow/selftest_detached_helper.py`.

Why: at 2:05 AM PST 2026-11-28 the launch of `rm-detached-bench-rimmandrake-read-fix-8f9257b859-with-fre-1795860231`
raised after it wrote its record and its brief files, and before control admitted the unit (control.db has no row
for the unit). The lane's row kept only the first 300 characters of the traceback. The record stayed `launching` with
no unit and held its pool clone and its ticket for 52 minutes.

## ACCEPTS (the only inputs this is built for)

- **an-exception-after-the-record.** Any `Exception` raised in `_launch_locked` after `reserve_record`: in the brief files, the account
  warning, the control launch (`control.launch_unit`), or the record's last writes. `launch_unit`'s own `OSError` and
  `SubprocessError` keep their own branches inside it.
- **systemd's reading of the unit.** `role_launch.unit_state`: inactive, failed or not found is no unit; "unknown" is
  could not look.

## DOES NOT SURVIVE (not promised)

- **a-launch-process-that-is-killed.** A SIGKILL (the OOM killer, a cgroup kill) or a `KeyboardInterrupt` runs no
  Python handler: the record stays `launching`. The lane's dead-run chore (`list_dispatch.reap_dead_lane_runs`,
  `design/specs/2026-11-23-list-dispatch/boundary.md`) and the Maturation tick's `slow_chores` end such a record.
- **an-exception-before-the-record.** Before `reserve_record` there is no record to leave behind; the exception leaves
  `launch` as before.

## PROMISES (each one is owed a test of the same name)

- **a-launch-that-raises-records-its-cause-and-holds-no-clone.** An exception after the record exists never leaves
  `launch`. `raised_launch` asks systemd for the unit. No unit: the record reads `launch_failed`, its `why` holds the
  exception's type, its words and its last frames, and the record holds no clone (`clone_holders`), so the lane
  offers the ticket again and counts the launch as never started. A unit up: the record reads `running`. systemd
  cannot be read: the record stays `launching` and the launch says LAUNCH UNCONFIRMED; the dead-run chore resolves it.
  A record that its finish already wrote keeps what the finish wrote.
