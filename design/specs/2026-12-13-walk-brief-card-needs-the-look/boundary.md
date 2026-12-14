# BOUNDARY: the Walk brief card stages the walk and needs a fresh judge's look READY before his walk

Line: `RIMMANDRAKE_GATE_HIS_WALK_ON_STAGED_WALK_AND_JUDGED_LOOK`. The look itself (tiles, crops, the judge, the verdict):
`design/specs/2026-12-13-walk-needs-a-judged-look/boundary.md`, whose last section says how Gimme Some Slack stood at
`his_walk` with no look.

The Conductor's decision of 2026-12-13: the pre_human report card stages the walk and needs this look READY before the
mod reads `his_walk`. Gain: a mod never stands at `his_walk` with a fault that a look sees, and its faults go back to
its builder a day earlier. Cost: the card becomes a live act (one game for each staging) and one judge look for each
build that arrives (about 3.4 million weighted tokens for the nine stations of Gimme Some Slack).

Code: `src/RimMandrake/rimflow/maturation.py` (`walk_look_build`, `walk_look_read`, the exit clause `walk_look`),
`src/RimMandrake/rimflow/maturation_autonomy.py` (`walk_look_route`, the act `autowalklook`, `walk_looks_first`),
`src/RimMandrake/rimflow/maturation_dispatch.py` (`walk_look_unit`, `walk_look_state`, `walk_look_worker`, the commands
`walk-look-unit`, `walk-look-start` and `walk-look-state`; the tick calls `walk_looks_first` before its launches),
`src/RimMandrake/Utils/walk_stage.py` (`--keep-guard`). Tests: `src/RimMandrake/rimflow/selftest_walk_look_gate.py`
(one `t_` test per promise below, with its name).

Offline simulation: yes. The selftest drives the record reader, the exit clause, the tick's routes and the unit's worker
with a git fixture, a fake walk_stage process and a fake game picker: no game, no model. What only a live staging shows
is named at the end of this section.

## ACCEPTS

- **a-look-record.** `design/concepts/<Mod>/version/walk_brief/walk_look_arrival_<N>.json`, N the record's
  `pre_human_arrivals`: `state` (READY, NOT READY or COULD NOT LOOK), `lines` (each fault with its tile, or the staging
  fault), `why`, `build`, `sha`, `game`, `captures`, `at`. Only the walk-look unit writes it.
- **a-build.** The hash of the git blobs, at one commit, of the mod's shippable files (`deploy_custom_mods.shippable`
  under `src/RimMandrake/<Mod>/`), its `version/walk_stage.json`, its `version/small_list.json`, and any mod-local
  staging script named in `version/walk_stage.json`'s `rebuild.steps` (`run` or `args` under the mod's code homes or
  `design/concepts/<Mod>/`). A change to a note, a selftest, an unbuilt C# source, or a shared runner outside the mod
  is not a new build.

## DOES NOT SURVIVE (not handled)

- **a-fault-only-a-joint-walk-shows.** The look stages each mod alone; a fault that only two mods on one map show is
  seen at the joint walk's own staging, which prints READY only after its own look.
- **a-game-taken-mid-look.** A game taken by the user between the unit's pick and its lock makes the unit's result a
  wait; a game taken after the lock is the user's own act on a staging in progress.

## PROMISES (each one is owed a test of the same name)

- **the-walk-needs-a-ready-look-on-the-build-of-now.** The move from `pre_human` to `his_walk` has the clause
  `walk_look`: met only when this arrival's look record reads READY and its build is the build of HEAD. An absent or
  unreadable record, NOT READY, COULD NOT LOOK, another build, or a build that cannot be read is not met; the refusal
  names the record and the command that writes it.
- **a-changed-rebuild-script-is-a-new-build.** `walk_look_build` includes each mod-local rebuild script named in
  `version/walk_stage.json`'s `rebuild.steps` (`run`, or an `args` path under the mod's code homes or
  `design/concepts/<Mod>/`). Editing that script changes the build hash, so a staging-only fix triggers a fresh walk
  look instead of looping as `fix_unlanded`. A change to a shared runner outside the mod (such as
  `src/RimMandrake/Utils/scene.py`) or an unrelated non-shippable file does not change `walk_look_build`.
- **open-lines-refuse-nothing.** Neither the clause nor the tick reads a station's OPEN line: a READY record on the build
  of now passes whatever OPEN lines the stations carry (OPEN also holds his picks and questions).
- **no-walk-config-starts-its-build.** At `pre_human`, a walk config that `walk_stage.py` cannot read (absent or wrong)
  gets one steward run (kind `walk_config`) that writes it; the row never reads `blocked` for the Conductor
  (ExplosiveKnockback, 2026-12-13).
- **the-tick-stages-and-looks-on-a-free-game.** At `pre_human` with the earlier cards complete, a readable config and no
  READY record on the build of now, the tick starts the walk-look unit on a free game (`maturation_dispatch.pick_game`):
  `walk_stage.py <Mod> --game <g> --keep-guard`, then it lands the record. While the unit runs the row is `live`.
- **a-walk-look-may-take-a-stevedesktop-game.** The walk look's games are the visit's: this machine's `game_instances`
  first, then `host_games` (SteveDesktop's), a host game whose machine the host work switch or the machine close refuses
  given as `only` (`maturation_dispatch.host_switch_refusal`). On a SteveDesktop game the unit starts on that machine
  (`walk-look-start` over its door, in its seat clone after `./sync`), and the tick reads the unit's state and result
  there (`walk-look-state`). The record lands from there, so the tick reads it as it reads a record of this machine
  (2026-12-13 8:08 PM PST: three walk looks waited 91 to 110 min for ArchBig or ArchSmall while Steve2 read FREE).
- **the-unit-reaches-windows.** The unit gets a working WSL interop socket (`detached_helper.unit_interop`) and the
  Windows dirs on its PATH (`detached_helper.unit_path`): `walk_stage.py` runs `python.exe` for each bridge phase, and the
  tick's own service has neither (its PATH is `~/.local/bin:/usr/local/bin:/usr/bin:/bin`, read 2026-12-13).
- **the-unit-carries-the-machine-settings.** The unit carries the machine's own settings
  (`detached_helper.machine_setenv`: its clone pool's disk, its game paths), as a detached run does. Without them the
  first unit on Steve2 took its clone on SteveDesktop's full disk and ended `POOL REFUSED` (4.44 GB free, 2026-12-13
  9:05 PM PST).
- **a-wait-refusal-on-the-walk-look-retries.** When `walk_look_worker` hits a wait refusal (`AUT.wait_refusal`, including
  `POOL REFUSED: disk floor:`), it writes `state="wait"` (an unreadable floor config still writes `state="fail"`). When
  `_walk_look_unit_holds` reads an ended non-ok unit whose text matches `wait_refusal` (as from a remote host before
  sync), it drops the steward entry and `walk_look_unit` and sets `launch_wait`. When `maturation_autonomy.resolve` sees
  an existing `autowalklook` steward entry whose `failed` text matches `wait_refusal`, it retries the act instead of
  emitting `launch_failed`, while a non-wait failure (`COULD NOT LOOK`) still reads `launch_failed`.
- **a-push-race-refusal-on-the-walk-look-retries.** A `land.sh` push-race exhaustion (`REFUSED: push rejected <N> times:
  origin keeps moving`) matches `maturation_autonomy.transient`, so `maturation_autonomy.resolve` retries an existing
  `autowalklook` steward entry whose `failed` text carries that refusal (under `launch_tries`) instead of emitting
  `launch_failed` and opening a form repair run (Ignition, 2026-12-13 22:40 PST,
  `RIMMANDRAKE_REPAIR_IGNITION_FORM_REFUSAL_AT_THE_RUN_TWELVE`). A `land.sh` refusal with origin unmoved (`REFUSED: push
  rejected <N> times without origin moving` or `REFUSED: push failed`) does not match `transient` and still reads
  `launch_failed`.
- **a-walk-look-takes-a-freed-game-first.** Before the tick starts its launches, each walk look it owes (`his_walk`
  first) picks its game; a free game that this tick gave a row of a mod at an earlier stage goes to the walk look, and
  that row reads `launch_wait` with the walk look named, so the next tick places it again (2026-12-13 7:52 PM PST: the
  tick gave ArchBig to a LeaningScrub share at Stage 6 while three walk looks at `his_walk` waited). A game a running
  unit holds is never taken, and two walk looks never pick one game.
- **a-walk-look-never-takes-the-game-of-a-live-driver.** A walk look never picks the game of a live in-game driver,
  lock taken or not: the games a walk look may not pick come from `maturation_dispatch.game_drivers`, the one reading
  of "which game does a running unit sit on" that the in-game launch uses too (live drivers as `place_drivers` placed
  them, running deploy units, running walk-look units), and the tick hands its placed facts to the walk look
  (`cfg["_facts"]`). A driver that is no longer live holds no game. (2026-12-14 2:05 AM PST: the ExplosiveKnockback
  visit 6 driver, launched on Steve3 by the tick of 2:03 AM, was still making its clone; the next tick started
  Ignition's walk look on Steve3, the driver's bridge take was refused with exit 75, and the driver ended with 0 of 14
  checks run.)
- **a-visit-never-takes-the-game-of-a-starting-walk-look.** The mirror: an in-game launch (a visit, a share or their
  deploy) never picks the game of a running walk-look unit, lock taken or not, by the same `game_drivers`; a walk-look
  unit that ended holds no game. Before this, the in-game launch counted live drivers and deploy units only, so a
  walk-look unit that had started and not locked yet left its game open to the launch.
- **no-free-game-is-a-wait.** With no free game, or a unit whose game was taken before its lock (exit 75), the row
  reads `launch_wait` with each game's reason, and the next tick tries again: never `blocked`, `launch_failed`, `owner`
  or a spent try.
- **a-not-ready-look-sends-its-faults-to-the-builder.** A NOT READY record on the build of now gives one steward run
  (kind `walk_look_faults`) whose brief names each fault line, the record and the capture folder; the stage does not
  move. A fix changes the build, so the next tick looks again. A COULD NOT LOOK record on the build of now is the act's
  failure: tried again only when its text is transient, else the row reads `launch_failed` with its why.
- **no-second-look-while-the-fix-run-of-the-look-is-live.** A NOT READY record of a build that is not the build of now
  starts no look while the fix run of that record (its `walk_look_faults` steward entry, keyed on the record's build
  and lines) is live: its unit among the mod's live units, or a whole job live or queued by its item or unit. The row
  reads `live` on that run, or `launch_wait` when the live runs cannot be read. A commit that is not the fix also
  changes the build, and a look then can only find the same faults (FlowWorks, 2026-12-13 10:15 PM PST: a second look
  on Steve2 on build 13792a4b, changed only by another run's walk-config commit 31416c8227, while the fix run
  `rm-gemini-job-eebdd40b…` of the first look ran). A fix run that ended with no change of the build starts no look:
  the record is NOT READY on the build of now, so the row is the faults' steward key (see the next promise).
- **a-fix-run-that-landed-no-fix-is-run-again-not-looked-at.** A fix run of a NOT READY look that ended with no
  landed fix starts no look: its launch failed, its whole job ended with a runner error, a void or a kill or never
  started, or the build of now is still the look's build (no commit changed the mod). The row is the fix run of the
  look's own build again (`fix_unlanded`); the gate runs it again under `launch_tries` and then reads it
  `steward_spent`, the cause in the line, for the Conductor. Danger of the bound: a fix run that fails the same way
  spends a run each tick. Evidence: FlowWorks, 2026-12-14: the fix run of the look of 6:51 AM (123 defects) ended at
  7:48 AM on "[Errno 7] Argument list too long: agy"; an art commit of another ticket (8b907e5859) had changed the
  build, and the tick started a look of it on Steve3 at 7:56 AM. Not covered: a fix run that returned done and
  committed nothing while another ticket changed the build reads as landed. Test:
  `selftest_walk_look_gate.py::t_a_fix_run_that_landed_no_fix_is_run_again_not_looked_at`.
- **an-unfixed-look-gets-its-fix-run-before-a-new-look.** A NOT READY look whose build is no longer the build of now,
  and whose fix run was never booked (no unit, item or landing in its `walk_look_faults` steward entry), gets that fix
  run, keyed on the look's own build; the tick starts no look. A look runs 30 to 40 minutes and commits of other
  tickets land on the mod meanwhile, so the record's build is often not the build of now when the look ends. Evidence:
  Ignition, 2026-12-14: the look of 5:34 AM read NOT READY (17 defects) at 6:10 AM, two commits had landed during it,
  and the tick started a new look on Steve3 at 6:11 AM with no fix run, while FlowWorks stood 42 min in the queue for a
  game. Test: `selftest_walk_look_gate.py::t_an_unfixed_look_gets_its_fix_run_before_a_new_look`.
- **a-failed-look-is-tried-again-on-changed-pipeline-code.** The act's booking names the pipeline code the tick ran
  (`code`, the rimflow tree of `maturation_dispatch.pipeline_code`). A look that failed (COULD NOT LOOK or a failed
  start) is the act again, never `launch_failed` and so never a form repair run, once the tick's code differs from the
  booked code, under `launch_tries`: the rule `_retriable` applies to every failed launch. This reads "the code
  changed since", not "the code holds this fault's fix": a fix outside `src/RimMandrake/rimflow` (walk_stage.py) is
  not seen by it (Ignition, 2026-12-13: two Gemini repair runs and about 65 min on the fault "no python.exe on PATH",
  which b9fae97bfb had fixed in rimflow).
- **a-ready-look-completes-the-card.** With a READY record on the build of now, the tick completes the Walk brief card
  and moves the mod to `his_walk` (`autocard`), as before this page.
- **a-mod-at-his-walk-is-owed-the-look-first.** At `his_walk` with no READY record on the build of now, the row is the
  look's act or its fault steward, never the owner's walk, and the stage never moves back (Ignition, FlowWorks and
  GimmeSomeSlack stood there on 2026-12-13 with no look). With a READY record the row reads `owner` as before.
- **the-unit-lands-what-it-saw.** The worker writes the record from `walk_look.json` of its capture folder (READY only
  when `walk_stage.py` exits 0 and the look reads READY), a NOT READY line of a staging step that failed before the look
  (a staging fault is the builder's), or COULD NOT LOOK (exit 2 or anything else), with the build of the commit it
  staged, and lands it; exit 75 lands nothing and reads `wait`. The record keeps the look's defects with `named_by`,
  its passes' states and the last look's defects it still names (`maturation_dispatch.WALK_LOOK_KEEP`), and its
  landing's subject states them (`walk_look_subject`), never a line count.
- **a-multiline-staging-fault-still-lands-not-ready.** When `walk_stage.py` exits 1 after printing a `NOT READY` verdict
  whose reason spans multiple lines (such as a RimWorld `SaveableFromNode` stack trace), `walk_look_worker` joins from
  the last `NOT READY ` line onward into one line and `walk_look_record` collapses newlines in direct `NOT READY` input
  so the record lands `NOT READY` with the full fault line for the builder instead of `COULD NOT LOOK` with only the
  last trace line; an exit 1 crash with no `NOT READY ` line and an exit 2 multi-line `NOT READY` still land
  `COULD NOT LOOK`.
- **walk-look-clone-cleans-its-side-effects.** `walk_look_worker` cleans `walk_stage.py` rebuild side effects
  (`design/concepts/<Mod>/version/scene_runs.jsonl` and `design/concepts/<Mod>/look_cells/*`) before `land.sh` and on
  exit (plus any unlanded `version/walk_brief/walk_look_arrival_<N>.json` when landing fails), and when `take_clone`
  fails `./sync` on dirty or untracked files overlapping upstream, heals the clone and retries once only if there are no
  unlanded local commits and every dirty or untracked file is one of that mod's walk-look side effects; unrelated dirty
  files, another mod's files, and unlanded local commits are kept and the refusal stands (Ignition, 2026-12-14,
  `RIMMANDRAKE_REPAIR_IGNITION_FORM_REFUSAL_AT_THE_RUN_THIRTEEN`).
- **the-pipeline-staging-keeps-the-guard.** `walk_stage.py --keep-guard` prints READY with `guard kept on` and leaves
  the launch guard on: the walk is not offered to him yet.

## What a live staging must still show (untested here)

The unit end to end on a real game: `python3 src/RimMandrake/rimflow/maturation_dispatch.py walk-look-unit <Mod> --game
<ArchBig|ArchSmall> --seat BENCH --unit <name>` stages the walk, runs the judge, lands
`version/walk_brief/walk_look_arrival_<N>.json` and leaves the launch guard on; `walk_stage.py <Mod> --game <g>
--keep-guard` alone shows the READY line with `guard kept on`.
On a SteveDesktop game, the start that the tick runs there over its door: `ssh mandrake@stevedesktop-wsl 'cd ~/rm/bench &&
./sync && python3 src/RimMandrake/rimflow/maturation_dispatch.py walk-look-start <Mod> --game Steve2 --seat BENCH'`; the
tick then reads `walk-look-state <Mod> --unit <unit>` there. The tiles and `walk_look.md` stay on that machine (the
record's `captures` and `game` name it).
