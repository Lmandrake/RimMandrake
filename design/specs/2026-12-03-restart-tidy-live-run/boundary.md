# BOUNDARY: the restart tidy and a clone that a live detached run holds, Design Version 0.1.0

Code: `src/RimMandrake/rimflow/seat_restart.py` (`detached_run_in`, `seat_clones`, `_clone_tidy`).
Test: `src/RimMandrake/rimflow/selftest_restart_tidy_live_run.py`.

A seat window's restart does not kill a detached run: the run is its own `rm-detached-*.service`. Work in the clone
that such a run sits in is work in progress, not work that the restart leaves behind.

Evidence: alarm `restart:BENCH:clone_unlanded` of 2026-12-03T23:39Z (incident `seats-20261203134730`) named the clone
of a live detached builder while that builder's `./publish` ran. The incident of 2026-12-01 (`seats-20261201191928`)
also read clones of live jobs.

## ACCEPTS

- The clones under `<scratch>/<SEAT>/`, and `/proc/<pid>/cwd` and `/proc/<pid>/cgroup` of this machine.

## PROMISES

- **live-detached-run-does-not-ring.** A clone with unlanded work that a process of a detached run sits in raises no
  `clone_unlanded` alarm. The restart record still names the clone and its work, so the wake reads it.
- **every-other-unlanded-clone-rings.** A clone with unlanded work rings when no process sits in it, when only a
  process outside a detached run sits in it (a window's own helper dies with the window), and when the clone reads
  unreadable. The alarm names the clones that ring and no others.

## DOES NOT SURVIVE

- A detached run that ends after the tidy read it, and leaves work in a clone that its return step does not touch
  (a clone given with `--clone`), rings at the seat's next restart, not at this one. Nothing deletes the clone.
- An outside job that runs in no unit of `RUN_UNITS` (`rm-detached-*`, `rm-codex-lane-*`, `rm-codex-job-*`,
  `rm-gemini-job-*`, `rm-gemini-outside-reviewer-*`) still rings. A codex-lane worker counts as a live run (incident
  `seats-20261207052342`). So do a whole job and the Gemini outside reviewer (incident `seats-20261207194315`: both
  rang while live and landed minutes later). A new worker unit family joins `RUN_UNITS`.
- A `/proc` entry that cannot be read counts as no process there, so the clone rings.
