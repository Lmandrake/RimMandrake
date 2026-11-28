# BOUNDARY: a nightly red reruns before its fixer, and waits for a live run of its own mod (red_dispatch.py), Design Version 0.1.0

Code: `src/RimMandrake/rimflow/red_dispatch.py`. Item `RIMMANDRAKE_SKIP_NIGHTLY_ON_MOD_IN_BUILD_TWO_FOUND_NOTHING`. Each
promise has a test of its name in `src/RimMandrake/rimflow/selftest_red_dispatch_build_live.py`. The decisions that
came before this page (one attempt a red, the caps, the hold, a system death) have their checks in
`src/RimMandrake/rimflow/selftest_red_dispatch.py`; the promise `the-older-decisions-hold` runs that file.

Words: a **red** is one OPEN nightly-red alarm of the build cop and the SELFTEST_FIX_* or NIGHTLY_COP_FIX_* item that it
names. A **mod run** is a live detached run of a mod's own work (a build, a blind cycle, a visit), placed on its mod as
`maturation_now` places a run. A **rerun** is `run_selftests.py --only <the red's tests>` in red_dispatch's own clone.

## The danger

- **The failure (measured 2026-11-27, 3:29 to 3:59 AM PST).** The nightly ran Pyrelands' tests while its 0.2.0 build run
  `rm-detached-bench-rimmandrake-autobuild-pyrelands-seven-ba-1795745935` was live. Three fixers started. Two found
  their red already fixed by the build's commit `1c58ae0e15` (3:32 AM PST; one fixer started 17 minutes after that
  commit). The third changed `src/RimMandrake/Pyrelands/wind_burn_live.py` while the build run held ArchBig for that
  scene: a second writer in the mod.

## ACCEPTS (the only inputs this is built for)

- **a-red-group.** The build cop's OPEN alarm with its item and its test paths (repo-relative).
- **the-run-records.** The detached run records (`detached_helper.all_records`) with their live status.
- **the-mods.** The folders of `design/concepts` (a `_` folder is no mod).
- **a-rerun-output.** The output and exit code of `run_selftests.py --only`, and `git rev-parse` of HEAD and origin/main.

## DOES NOT SURVIVE (not promised)

- **a-run-with-no-mod-word.** A run whose launch did not record `RM_CONTROL_MOD` and whose item id names no mod is on no
  mod: a red in its mod still gets a fixer.
- **a-flaky-green.** A test that fails at random can rerun GREEN once: the item closes, and the next red night files it
  again.
- **a-lagging-clone.** When red_dispatch's clone is not at origin/main, the rerun reads unmeasured and the fixer starts as
  before.

## PROMISES (each one is owed a test of the same name)

- **a-red-green-on-rerun-starts-no-fixer-and-closes-its-item.** Before a launch, the red's tests rerun. When the rerun is
  green, no fixer starts, and the item closes with `rimflow close --no-code` that names the tests and the sha.
- **a-red-in-a-mod-with-a-live-build-run-starts-no-fixer-and-notes-the-run.** When a test of the red is in a mod that has
  a live mod run, no fixer starts and no rerun runs. One note goes on the run's item, and names the red's item and tests.
- **the-run-is-noted-once-not-once-per-tick.** Each live run gets its note once, however many ticks the red waits.
- **a-red-in-a-finished-mod-with-no-live-run-still-starts-its-fixer.** A live run of another mod does not stop the fixer.
- **the-run-ended-the-fixer-starts.** When the mod run ends and the red is still open, the next tick reruns and launches.
- **a-red-or-unmeasured-rerun-still-launches.** A rerun that reads red or unmeasured goes on to the launch, and the
  reading names its verdict.
- **unreadable-run-records-launch-nothing.** When the run records cannot be read, the red reads blind and names the cause.
- **one-rerun-a-tick.** At most one rerun runs in a tick (LIMITS). A second red waits for the next tick (`rerun_next`).
- **a-refused-close-is-not-sent-again.** A close that rimflow refuses is not sent again. The next tick launches the fixer.
- **a-dry-or-held-pass-reruns-nothing.** A dry pass, and a pass while the finished-mod hold waits, run no rerun.
- **a-red-fix-run-is-no-mods-run.** A run on a SELFTEST_FIX_* or NIGHTLY_COP_FIX_* item, a ticket-lane run and an ended
  run are no mod runs. A run is on the mod that its launch recorded, else on the mod that its item id names.
- **a-test-belongs-to-the-mod-nightly-scope-names.** A test is in a mod by `nightly_scope.mod_tests`' rule: under
  `src/<tier>/<Mod>/`, or `src/RimMandrake/Utils/selftest_<mod>.py` and `selftest_<mod>_*.py`. Other tests are in no mod.
- **a-rerun-green-needs-every-test-pass-on-origin-main.** A rerun is green only when HEAD is origin/main, it exits 0, its
  RESULT line reads GREEN, and its tally reads PASS n/n for the n tests. An UNMEASURED test, a lagging clone, another
  exit code or a hang reads unmeasured. RESULT: RED with exit 1 reads red.
- **the-older-decisions-hold.** `selftest_red_dispatch.py` passes.

## LIMITS

- `RERUN_S` 1500: the danger is a hung `run_selftests.py` that holds the tick until systemd kills the service
  (`TimeoutStartSec` 1920 s in `rm-red-dispatch.service`); a killed tick writes no state. The longest measured rerun:
  47.3 s (three Pyrelands red tests, SteveDesktop, 2026-11-28).
- `RERUNS_PER_TICK` 1: the same danger. A mod test can carry a `selftest-timeout` tag of 900 s, so two reruns in one tick
  can pass the service's 1920 s.

## Offline simulation: yes

The selftest runs the real `tick` and `decide` against fake facts, a fake clock, a fake rerun and fake rimflow acts. It
also runs the real `rerun` and `mod_runs` against a fake runner and fake run records.
