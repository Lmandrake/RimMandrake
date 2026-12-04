# BOUNDARY: a run's clone at its return and its reuse, Design Version 0.1.0

Code: `detached_helper.reap_leftovers` and its call in `detached_helper.return_clone`, and
`detached_helper.land_borrowed_transcripts`
(`src/RimMandrake/rimflow/detached_helper.py`); the marker scan is `role_launch.scan_marked`; the hourly clock is
`src/RimMandrake/Utils/systemd/rm-clone-return.service` and `src/RimMandrake/Utils/systemd/rm-clone-return.timer`; SteveDesktop's own copy of the hourly clock is
`infrastructure/stevedesktop/clone_return/install.sh`, `infrastructure/stevedesktop/clone_return/rm-clone-return.service`
and `infrastructure/stevedesktop/clone_return/rm-clone-return.timer`. Item:
`RIMMANDRAKE_REAP_SELFTEST_CHILD_ENDED_RUN_LEFT_HOLDING_CLONE`, written 2026-11-19. Twice on 2026-11-18 (5:18 PM and
6:55 PM PST) a detached run ended while a selftest it started (`run_selftests.py --_harness-child`,
`selftest_second_game_mutants.py`) still ran. `run_selftests.py` puts each test in its own scope in `rm-harness.slice`,
outside the run's cgroup, so finish's `stop_scope` did not reach it; the return step then kept the clone ("a process
is working in it") and the next launch on the item was refused until a person killed the child. Every process of a
run inherits `RM_ROLE_UNIT=<unit>` from its unit, whatever cgroup it lands in. The run's brief already says that a
command still running when the run ends is killed. Each promise has a test of its name in
`src/RimMandrake/rimflow/selftest_detached_reap.py`.

## ACCEPTS (the only inputs this is built for)

- **a-finished-run-record.** A record with `status` finished, `unit`, `at` and a pool clone it owns (`owns_clone`).
- **a-dead-run-record.** A record with `status` launching or running, `unit` and `at`, whose unit this machine reads
  inactive, failed or not found (`detached_helper.unit_reading` "dead"), and a pool clone it owns.
- **a-finished-run-in-a-borrowed-clone.** A record with `status` finished whose clone the helper does not own (given with
  `--clone`, or any other path): `owns_clone` is false.
- **marked-processes.** Processes of this uid whose environ holds `RM_ROLE_UNIT=<unit>` exactly.

## DOES NOT SURVIVE (not promised)

- **a-child-that-cleared-its-environment.** A process started with an empty or rewritten environment carries no
  marker; it is not reaped, and the clone is kept as before when its cwd is inside.
- **a-windows-process.** A Windows process the run started (python.exe, RimWorld) is not in /proc and is not touched.

## PROMISES (each one is owed a test of the same name)

- **a-leftover-child-is-ended-and-the-clone-returned.** A finished run whose marked child still runs with its cwd in
  the clone: the return step ends the child (TERM, then KILL) and gives the clone back; its steps name the pids.
- **a-return-that-never-ran-is-swept.** The return is a run's last ExecStopPost, and systemd skips it when an earlier
  stop step passes TimeoutStopSec (3 times on 2026-11-27 and 2026-11-28; one clone stood stranded until
  disk.pool_breach rang). The hourly clock `rm-clone-return` runs `detached_helper.py return --all` from the dispatch
  deploy: each finished run with no `returned` stamp whose pool clone still stands, and that ended an hour ago or more,
  gets the same return step (leftovers bundled first).
- **a-run-whose-finish-never-ran-is-swept.** A dead run (a-dead-run-record) that started an hour ago or more, whose
  pool clone still stands, is finished by `return --all` (`detached_helper.py finish --unit`, the same step as
  `maturation_dispatch.reap_run`'s), then returned as a finished run is. A unit systemd cannot read is said as could not
  look and left; a run on another host is its host's; a finish that does not record the run finished keeps the clone,
  is said, and the sweep exits 1. SteveDesktop, which launches its own runs and has no dispatch deploy, runs its own
  copy of the clock (`infrastructure/stevedesktop/clone_return/`). Seen 2026-11-28: a SteveDesktop clone stood 31 h,
  its record `running` and its unit gone.
- **the-runs-own-stop-step-is-waited-for-never-killed.** A marked process in the run's own service cgroup
  (`.../<unit>.service`) is one of its stop steps, such as the end receipt `control.py ended`. The return step waits for
  it and does not signal it, so the receipt lands and the control store does not keep the run `started`. A stop step that
  outlives the wait (TimeoutStopSec and 30 s more) is ended as a leftover.
- **an-unmarked-process-in-the-clone-keeps-it.** A process in the clone that does not carry the run's marker is never
  signalled, and the clone is kept with "a process is working in it".
- **another-units-marker-is-not-this-runs.** A process marked with another unit (a prefix of this unit's name or one
  that starts with it) is never signalled.
- **a-blind-scan-kills-nothing.** When the marker scan is blind, nothing is signalled, the step says the scan was blind
  and why, and the busy check decides as before.

- **a-child-of-another-users-process-does-not-blind-the-scan.** `scan_marked_live` rules out a same-uid process with
  an unreadable environ whose parent (above pid 1) runs as another effective uid: it was forked by another user's
  program and never inherited a run's marker. Tailscale SSH's `tailscaled be-child ssh` under a root `tailscaled` is one
  (measured 2026-11-27: errno 13; it blinded 11 of 90 scans, and 7 publishes went red on
  `a-leftover-child-is-ended-and-the-clone-returned`). A same-uid parent, or one that cannot be read, still makes the
  scan blind.

- **a-borrowed-clones-transcripts-land-and-the-clone-stays.** For a-finished-run-in-a-borrowed-clone, the return step
  lands the clone's new or changed `conversations/*.md` on origin/main with `conversations_land.py --apply` and
  `LAND_SYNC=0`: land.sh builds the commit in a temporary index from origin/main and does not run seat_sync, so the
  clone's HEAD, index, files and stash stay as they are for any other run that works in it. The clone is not returned,
  bundled or deleted, and no other step runs (no shard publish, no `./sync`). A borrowed clone that a process works in,
  or that another live run holds, gets no step at all. Seen 2026-12-04: six transcripts of the Ignition builder stayed
  untracked in a clone given with `--clone`, and disk.pool_breach rang for a stranded clone after an idle hour
  (RIMMANDRAKE_LAND_TRANSCRIPTS_OF_BORROWED_CLONE_RUNS_AT_END).

- **a-reused-det-clone-takes-the-seat-identity.** `take_clone` on a standing `<ITEM>.det` clone gives it the seat clone's
  repo-local `user.email` (`scratch_clone.set_identity`), as a newly made clone gets
  (`RIMMANDRAKE_SET_HELPER_CLONE_NOREPLY_GMAIL_SLIPS_ONTO_PUBLIC`: RimMandrake is public).
- **role-launch-scan-rules-out-zombies.** `role_launch.scan_marked` rules out a process whose `/proc/<pid>/stat` state
  is `Z` (a zombie: its environ is never readable and it runs nothing) or that exited, as it rules out another uid's.
  A same-uid live process whose environ cannot be read, or whose state cannot be read, still makes the scan blind
  (`RIMMANDRAKE_SKIP_ZOMBIES_IN_MARKER_SCAN_ONE_DEFUNCT_BLINDS`: one `[python3] <defunct>` blinded every scan,
  2026-11-19).

Later lists beside this page: `polish.md`, `next_version.md`.
