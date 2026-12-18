# BOUNDARY: a selftest runner removes the run caches that killed runs left, Design Version 0.1.0

Code: `RUN_CACHE_LEAK_AGE_S`, `pid_alive`, `sweep_dead_run_caches` and `run_cache.__enter__` in
`src/RimMandrake/Utils/run_selftests.py`. Line: `RIMMANDRAKE_CENSUS_WHAT_HOLDS_THE_ARCHMAGI_ROOT_DISK_FLAG`, written Thu
2026-12-17. Each promise has a test of its name in `src/RimMandrake/Utils/selftest_run_cache_sweep.py`.

## Why

`run_cache` removes its `run-cache-<pid>` dir under `~/.local/state/rm-selftests` only when its run ends normally. On
2026-12-17 that folder held 180 such dirs, 19 GB of the Archmagi root disk, the oldest from 2026-10-08. The pid of
each was dead. No reaper looked in that folder.

## The design

- An outer runner (one with no `RM_SELFTEST_CACHE_DIR` yet), after it makes its own dir, removes each
  `run-cache-<pid>` dir whose pid does not run and in which nothing changed for `RUN_CACHE_LEAK_AGE_S`.
- A nested runner sweeps nothing. Any error on a dir leaves that dir.

## The danger the limits guard

- **RUN_CACHE_LEAK_AGE_S = 24 h.** It guards a runner in another pid namespace, whose pid this `/proc` does not show,
  that still writes its cache. 24 h is the scratch reap's TTL for the same doubt.

## ACCEPTS (the only inputs this is built for)

- **a-state-dir-of-run-caches.** `STATE_DIR` with `run-cache-<pid>` dirs and the runner's other records beside them.

## DOES NOT SURVIVE (not promised)

- **a-cache-read-after-its-run.** A test that reads another run's cache after that run ended. Nothing of ours does.

## PROMISES (each one is owed a test of the same name)

- **a-dead-old-cache-goes.** A dir whose pid is dead and in which nothing changed for the line is removed, and its bytes
  are counted.
- **a-live-young-or-own-cache-stays.** A dir whose pid runs, a young dir, a dir with a young file inside, and the
  runner's own dir stay.
- **only-run-cache-dirs-are-judged.** A dir that is not `run-cache-<pid>` is never removed.
- **the-outer-runner-sweeps-at-start.** `run_cache` sweeps when it makes its own dir, and a nested runner sweeps
  nothing.

## Offline simulation: yes

A temp state dir and a stand-in pid test drive every case.
