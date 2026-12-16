# BOUNDARY: a nightly red reruns before its fixer, and waits for a live run of its own mod (red_dispatch.py), Design Version 0.1.0

Code: `src/RimMandrake/rimflow/red_dispatch.py`. Item `RIMMANDRAKE_SKIP_NIGHTLY_ON_MOD_IN_BUILD_TWO_FOUND_NOTHING`. Each
promise has a test of its name in `src/RimMandrake/rimflow/selftest_red_dispatch_build_live.py`. The decisions that
came before this page (one attempt a red, the caps, the hold, a system death) have their checks in
`src/RimMandrake/rimflow/selftest_red_dispatch.py`; the promise `the-older-decisions-hold` runs that file.
The red fixer's shared switch promise and test are on the [report-card boundary](../2026-12-01-stages-are-report-cards/boundary.md#promises).

Words: a **red** is one OPEN nightly-red alarm of the build cop and the SELFTEST_FIX_* or NIGHTLY_COP_FIX_* item that it
names. A **mod run** is a live detached run of a mod's own work (a build, a blind cycle, a visit), placed on its mod as
`maturation_now` places a run. A **rerun** is `run_selftests.py --only <the red's tests>` in red_dispatch's own clone.

## The danger

- **The failure (measured 2026-11-27, 3:29 to 3:59 AM PST).** The nightly ran Pyrelands' tests while its 0.2.0 build run
  `rm-detached-bench-rimmandrake-autobuild-pyrelands-seven-ba-1795745935` was live. Three fixers started. Two found
  their red already fixed by the build's commit `1c58ae0e15` (3:32 AM PST; one fixer started 17 minutes after that
  commit). The third changed `src/RimMandrake/Pyrelands/wind_burn_live.py` while the build run held ArchBig for that
  scene: a second writer in the mod.

- **The failure (measured 2026-11-30, 12:39Z to 13:08Z).** The Dispatcher launched the Operations alarm run
  `rm-role-operations-1796042361` on 8 nightly-red alarms. Its run record named only the first alarm's item. The run
  fixed and closed `SELFTEST_FIX_SCENARIOS_MAP_JJBZ` at 12:56Z in its role clone, and its ledger reached origin at
  13:01Z. At 13:00Z red_dispatch saw the item open with no detached run on it and launched an Opus fixer (452 s, no code
  changed). Item `RIMMANDRAKE_CLAIM_ALARM_AT_ONCE_LANE_FIXED_IT_TWICE`.

## ACCEPTS (the only inputs this is built for)

- **a-red-group.** The build cop's OPEN alarm with its item and its test paths (repo-relative).
- **the-run-records.** The detached run records (`detached_helper.all_records`) with their live status.
- **the-mods.** The folders of `design/concepts` (a `_` folder is no mod).
- **the-role-registry.** The Dispatcher's `runs.json` beside its `state.json` (`dispatcher.save`): the role runs still
  `running`. An alarm run's record carries `seen`, every alarm item its launch covered (`role_launch` → `dispatcher.execute`).
- **a-rerun-output.** The output and exit code of `run_selftests.py --only`, and `git rev-parse` of HEAD and origin/main.

## DOES NOT SURVIVE (not promised)

- **a-run-with-no-mod-word.** A run whose launch did not record `RM_CONTROL_MOD` and whose item id names no mod is on no
  mod: a red in its mod still gets a fixer.
- **a-flaky-green.** A test that fails at random can rerun GREEN once: the item closes, and the next red night files it
  again.
- **a-lagging-clone.** When red_dispatch's clone is not at origin/main, the rerun reads unmeasured and the fixer starts as
  before.

- **a-bundle-on-another-machine.** red_dispatch reads the work bundle store of its own machine. A bundle that another
  machine launched is not seen.
- **a-role-run-on-another-machine.** red_dispatch reads the `runs.json` of its own machine. A role run that another
  machine's Dispatcher launched is not seen.
- **a-role-run-that-ended-before-its-ledger-landed.** Once the Dispatcher marks the run done, the item is open on origin
  until the run's ledger lands. A tick in that gap can still launch a fixer.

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
- **unreadable-run-records-launch-nothing.** When the run records cannot be read (the folder, or any one record that
  cannot be parsed), the red reads blind and names the cause.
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
- **a-red-in-a-mod-the-game-work-pause-holds-starts-no-fixer.** While the owner's game work pause is on
  (control store `ticket_lane.game_work_pause.*`), a red whose tests are in a mod outside its advancing list reads `game_paused`
  and gets no rerun and no fixer: the fix is that mod's game work. A red of pipeline machinery and a red of an advancing
  mod go on. A pause that cannot be read holds a mod's red and says so. Read through the ticket lane's reader and rule
  (`list_dispatch._game_pause_setting`, `game_work`). Found by the work starters census
  (`RIMMANDRAKE_CENSUS_WORK_STARTERS_EACH_READS_WHAT_BINDS_IT`): the nightly set holds ExplosiveKnockback and
  GimmeSomeSlack, which do not advance.
- **the-older-decisions-hold.** `selftest_red_dispatch.py` passes.
- **a-red-that-a-live-role-run-works-starts-no-fixer.** When the role registry shows a running role run whose `seen` or
  item names the red's item, no fixer starts and no rerun runs; the row reads `role_live` and names the run. The test
  drives the real `role_launch.decide_roles` and `dispatcher.execute` for an Operations alarm run on two items.
- **the-role-run-ended-the-fixer-starts.** When that run is no longer running, the next ticks rerun and launch. A run
  record without `seen` holds only its own item (the planted fault: the second item's fixer launches).
- **a-role-run-past-its-longest-run-holds-nothing.** A record still `running` past its `run_max_s` plus
  `ROLE_STALE_GRACE_S` holds no red.
- **an-unreadable-role-registry-launches-nothing.** A `runs.json` that cannot be read reads blind and names the cause. No
  `runs.json` is no role run.
- **a-red-that-a-live-work-bundle-holds-starts-no-fixer.** When a work bundle of this machine's store
  (`work_bundle.all_bundles`) is launching, live or restarting and lists the red's item among its members, no fixer
  starts and no rerun runs; the row reads `bundle` and names the bundle and its run. The bundle claims only its lead, so
  its other members read `proposed` on the ledger: on 2026-12-14 at 14:27Z bundle
  `WB-cause-RIMMANDRAKE-KEEP-ROLE-NOTES-ON-ONE-LIVE-ITEM-20261214-142720` held six reds, and red_dispatch started three
  more fixers on three of them between 14:27:33Z and 14:47Z; two landed the same fix as the bundle's run. This is how
  red_dispatch reads the bundles in its own sort (`design/specs/2026-11-24-work-bundles/boundary.md`,
  a-hand-launch-and-a-bundle-never-take-one-ticket). A bundle that ended holds nothing: its fixers start.
- **an-unreadable-bundle-store-launches-nothing.** A bundle store that cannot be read reads blind and names the cause.

- **gather-reads-run-records-once.** One gather shares one detached-record reading between red ownership and mod
  ownership; the recorded facts stay identical, a torn record still reads blind, and the next gather reads afresh.
  `selftest_red_dispatch_build_live.py::t_gather_reads_run_records_once` checks saved real projected records.

## LIMITS

- `RERUN_S` 1500: the danger is a hung `run_selftests.py` that holds the tick until systemd kills the service
  (`TimeoutStartSec` 1920 s in `rm-red-dispatch.service`); a killed tick writes no state. The longest measured rerun:
  47.3 s (three Pyrelands red tests, SteveDesktop, 2026-11-28).
- `RERUNS_PER_TICK` 1: the same danger. A mod test can carry a `selftest-timeout` tag of 900 s, so two reruns in one tick
  can pass the service's 1920 s.

- `ROLE_STALE_GRACE_S` 1800: the danger is a Dispatcher that stopped saving, so `runs.json` says `running` for ever and
  every red that its run names waits for ever. The Dispatcher stops a role run at its `run_max_s`; a record past that
  age plus this grace is stale.

## Offline simulation: yes

The selftest runs the real `tick` and `decide` against fake facts, a fake clock, a fake rerun and fake rimflow acts. It
also runs the real `rerun` and `mod_runs` against a fake runner and fake run records.
