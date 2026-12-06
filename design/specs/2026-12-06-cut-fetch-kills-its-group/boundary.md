# BOUNDARY: a fetch that the beat cuts leaves nothing running, and a clone too far behind catches up outside the beat, Design Version 0.1.0

Code: `src/RimMandrake/rimflow/role_launch.py` (`judge_sync`, `catch_up_fetch`, the catch-up branch of
`level_idle_clone`) and `src/RimMandrake/Utils/seat_sync.py` (`_run_group`, which `Git.run` and `Git.ok` use).
Item `LIVE_RESTORE_DISPATCHER_4D3A102C`, written 2026-12-06. Each promise has a test of its name in
`src/RimMandrake/rimflow/selftest_cut_fetch.py`.

Why (measured on Archmagi, 2026-12-06 00:29Z): the Dispatcher's `last_ok_tick` was 00:00:55Z, and the live sweep rang
at 17 min. The beat (`rm-metronome.service`, MemoryMax 1G) had run 10 min at its 1 GB cap with 2.6 GB of swap. The Designer
role clone (`~/rm/roles/Designer`) had `origin/main` at 291b57d69b (2026-12-01 23:54 PST), so its fetch was about
52,000 objects (240 MB). Each beat fetched the clone twice: `judge_sync` (45 s timeout) and `level_idle_clone`'s
`./sync` (`seat_sync`, 300 s per git call; its `role:Designer:clone_level` alarm at 00:19:35Z shows the timeout). A
timeout killed `git fetch` only. Its `index-pack` child lived on in the beat's cgroup (two orphans with PPid 268 and
360 MB and 510 MB RSS), and 34 partial packs (2.8 GB) had piled up since 01:04 PST on 2026-12-05. A fetch of that size
cannot finish in the beat: in its own unit, its `index-pack` peaked at 1.8 GB.

## ACCEPTS (the only inputs this is built for)

- **a-git-clone-with-an-origin.** A clone with a remote `origin` that has a branch `main`, fetched by a process that
  runs on Linux.

## DOES NOT SURVIVE (not handled)

- **a-caller-killed-from-outside.** A SIGKILL of the Python process itself (the beat's own unit stop, or an outer
  `subprocess.run` timeout of `seat_sync.py`) runs no cleanup. The git group then ends with its unit (`KillMode=control-group`).
- **a-machine-without-systemd-run.** The catch-up is not started. The line says so, and the next sync tries the fetch again.

## PROMISES (each one is owed a test of the same name)

- **a-cut-judge-fetch-kills-its-group.** `judge_sync` runs each fetch in a session of its own. A fetch past its timeout,
  or one cut by an exception in the caller, is killed with its whole process group, so no git child of it stays
  alive. `judge_sync` returns near the timeout, and its note says that the group was killed.
- **a-cut-judge-fetch-catches-up-outside-the-beat.** The note of a fetch past its timeout carries the line of
  `catch_up_fetch` for that clone.
- **a-cut-seat-sync-git-kills-its-group.** Each git call of `seat_sync.Git` (`run`, `ok`) runs in a session of its
  own. A call past `GIT_TIMEOUT_S`, or one cut by an exception, is killed with its whole process group and re-raises.
  An ordinary call returns its output and exit code as before.
- **a-timed-out-level-sync-catches-up.** When `level_idle_clone`'s `./sync` fails with a timeout, the tick starts
  `catch_up_fetch` for that clone, and the `clone_level` alarm names the catch-up's line. A sync that fails for another
  reason starts no catch-up.
- **one-catch-up-unit-per-clone.** `catch_up_fetch` starts `git -C <clone> fetch -q origin main` in a transient user
  unit (`systemd-run --user --collect`), named from the clone's real path. So a second start while one runs is refused
  by systemd and is said as "already running". It never raises. A machine with no `systemd-run` reads "not started".
- **catch-up-failure-keeps-command-output.** When `systemd-run` fails to start the fetch for another reason, the
  note names its exit code and keeps the complete diagnostic text from stdout and stderr. Leading and trailing
  whitespace may be removed.

## LIMITS

- `catch_up_fetch`'s 60 s on `systemd-run`: a hang guard (a hung `systemd-run` would hold the beat). The longest start
  is 0.023 s (3 starts on Archmagi, 2026-12-06).
- `judge_sync`'s 45 s and `seat_sync`'s 300 s are unchanged. A clone that cannot fetch in them now catches up outside
  the beat.

## Offline simulation

Yes. The real code runs against a local bare origin whose `uploadpack` starts a grandchild that never answers. This is
the shape of a cut fetch whose `index-pack` outlives `git fetch`. `systemd-run` is a fake runner.
