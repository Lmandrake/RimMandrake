# BOUNDARY: the tick carries a stopped visit on, and the carry-on takes the stopped run's work, Design Version 0.1.0

Code: `src/RimMandrake/rimflow/maturation_dispatch.py` (the `visit_unfinished` branch of `decide_ingame`, its
`stopped` branch for a driver that ended with no record, `no_game_runs`, `last_driver`,
`carry_step`, `carry_on_act`, the `visit_last` fact of `add_ingame`, `visit_games`), `src/RimMandrake/rimflow/left_open_continue.py`
(`carry`, `before_game_rule`, `replan`, the `carry` command, the fresh header's clone line), `src/RimMandrake/rimflow/detached_helper.py`
(`continuation_restore`, `restore_continued_bundle`), `src/RimMandrake/Utils/maturation_now.py` (`runs_for_mods`) and
`src/RimMandrake/rimflow/list_dispatch.py` (the free-game take of a live check or a judge).
Line: `RIMMANDRAKE_CARRY_STOPPED_VISIT_ON_BY_TICK_RESTORE_ITS_BUNDLE`. Tests: each promise has a test of its name in
`src/RimMandrake/rimflow/selftest_carry_stopped_visit.py`.

## Why

`design/specs/2026-12-13-stage-six-pauses-records-decide/boundary.md` left `visit_unfinished` as a pause for the
Conductor: the tick on Archmagi could not tell "the host carries the stopped driver on" from "nobody carries it on". The
Conductor chose at 11:55 AM PST 2026-12-13: the tick's own launch is the continuation of the visit's last driver
(`left_open_continue` for that unit, on its host), whose own guard stops a second start. One decider of "may this unit
continue" stays where it is, and no copy of the continuation state crosses machines (two stale copies stopped work twice
on 2026-12-13: a 14-minute-old account gate row, and SteveDesktop's copy of a hold that Archmagi lifted on 2026-12-09).

The records of that day:

- **LeaningScrub visit 1.** Driver `...1797158619` on SteveDesktop was ended by the write-now stop `ct_000084`; its
  record holds `continue_plan.act` `continue` with the stop carried, and no continuation started. The Conductor
  relaunched it by hand as `...1797186343`. Its unlanded work was bundled at its clone's return and landed by hand
  (297f228386): the fresh continuation's clone stood on origin/main without it.
- **Ignition's scene port.** Run `...1797143692` returned its clone with an untracked
  `design/concepts/Ignition/version/range_rehearsal.json` (an UNRUN rehearsal, "done: nothing"); the bundle
  `20261213T071818Z-RIMMANDRAKE_PORT_IGNITION_SCENES_ONTO_QUIET_RANGE.det` on Archmagi was never restored.
- **Pyrelands visit 2.** At 11:53 AM PST the tick read "nothing is live" while `...1797190723`, a work bundle's run on
  `RIMMANDRAKE_DRIVE_PYRELANDS_IN_GAME_VISIT_TWO_LIVE_PASS`, drove the visit: `runs_for_mods` places no run the ticket
  lane or a work bundle launched. A carry-on, or any launch, could then start a second driver beside it.
- **The freed game.** At 11:34 AM PST the WreckedMachines scene-port ticket took ArchBig. The ticket lane takes a free
  game for a live check with no reading of the mod visits that wait for one.

Offline simulation: no. Each promise is a decision on records (run records, a continuation plan, the tick's reading) or
one command's answer, and the tests give those as fixtures built from the records of 2026-12-13.

## Promises

- **the-tick-carries-the-last-driver-on.** At in-game acceptance, when a visit record has no exit block, nothing is
  live, and the visit has a last driver (the newest in-game run since the visit opened, the tick's own or a hand run,
  never a share run: the run on a second free game that takes a visit's undecided checks beside its live driver,
  `design/specs/2026-11-28-visit-share-free-game/boundary.md`), the tick does not pause at `visit_unfinished`: the row reads `carry_on`, names the driver and the
  machine whose record it is (its `host`, else this machine), and the tick starts that driver's carry step. A visit with
  no driver run, or a tick with `ingame_enabled` false (the switch of every in-game launch), keeps the
  `visit_unfinished` pause.
- **the-step-answers-the-row.** The carry step's answer sets the row. `started` or `live`: `carried_on`, waiting on the
  unit it names, no Needs Conductor line. `waits`: `carry_waits`, with the step's reason (a switch, the account gate),
  no Needs Conductor line. `none` (no plan to carry on, an alarm, a run that handed its work over, a voided run), or a
  step that could not be reached or read: `visit_unfinished`, its Needs Conductor line naming the step's reason. Could
  not look is never "carried".
- **the-carry-step-follows-the-chain.** `left_open_continue.py carry --unit U` reads U's record on its own machine and
  follows `continued_by`, then any later run of the same item (a hand relaunch), to the newest run. A live newest run
  answers `live` and starts nothing.
- **the-continuation-guard-decides.** The carry step decides nothing of its own: it asks the continuation step's own
  checks (`continuation_switch`, `recheck`, the account gate of `run`) and starts the `-continue` step unit (`kick`)
  only when they would let `run` launch now. `run` checks them again at its start, and its fence (`continued_by`,
  `continue_claim`, a later run of the item) stops a second start: two carry steps in a row start one continuation.
- **a-lane-driver-of-the-visit-is-live.** Some runs are launched by the ticket lane or a work bundle. Such a run whose
  item is an in-game visit item (`IN_GAME_VISIT` or `IN_GAME_ACCEPTANCE`) naming a mod is placed on that mod by its
  item id. The tick then reads it live: no carry-on and no driver launch beside it, but a share run. Any other lane run
  stays on no mod.
- **a-continuation-restores-its-predecessor-s-bundle.** A continuation launched into a new clone (not a clone it was
  given) restores the bundle its predecessor's clone return wrote (the predecessor record's `bundle`) before the run
  starts, with `run_store.Effects.restore_bundle`; a resume into a fresh `.r` clone keeps its own session restore. The
  run's `clone_how` says what came back and what did not; a missing bundle or a failed restore is said there, and the
  bundle stays. The fresh header tells the run to read `git status` for it.
- **a-free-game-goes-first-to-a-waiting-visit.** The ticket lane takes a free game for a live check or a judge only when
  no mod's in-game visit waits for that game: the Maturation tick's last reading names each visit that is ready but for
  a game (`bridge_held` with `games_full`, or `driver_busy`). A game such a visit waits for is left to the tick, and the
  lane's row says which visit it waits behind. A reading that cannot be read leaves the lane free to take the game, and
  the row says that it could not look.
- **the-carry-step-plans-a-dead-continuation-again.** A driver's record whose plan is the landed guard's alarm with no
  `game` reading (written before `no_game` existed, `before_game_rule`) is planned again once by the carry step
  (`replan`: `plan_again` with the step's gates), and the new plan is written to the record with the old one in
  `continue_replanned`. A driver that had no game is then carried on: its step answers `waits` while no game is free
  (the row reads `carry_waits`) and starts its continuation when one is. A driver that held a game stays the alarm,
  and its plan now holds a `game` reading, so no later step plans it again. (DirectSun visit 2, 2026-12-13: the chain
  of `...1797120349` ended at continuation 1 for no free game; the tick read `visit_unfinished` from 9:25 PM PST, and
  `maturation_dispatch.py clear DirectSun` did not lift it; RIMMANDRAKE_A_VISIT_WHOSE_DRIVER_ENDED_BECAUSE_NO_GAME_WAS.)

- **a-first-driver-that-had-no-game-is-a-system-failure.** A driver that the tick launched for a visit (its
  `ingame_auto` entry, not a continuation), that ended by itself and wrote no visit record, and that
  `left_open_continue.no_game` reads as "had no game" is a system failure: it spends no trial and does not stop the
  mod. The facts give `no_game` the game the tick launched the driver on as the game free at its launch (the tick
  picks only a free game); a driver whose record names no game is not read that way, and its stop stands. The tick
  launches the visit's driver again, on the same item, once a game the driver may take is free; in between the row
  reads `bridge_held`, naming each game's holder. The ended driver goes on the new entry's `no_game_before`, never on
  `killed_before`, so it spends no kill try; the entry's launch tries stay as they were, and its spend is off the
  stage ceiling, as a void run's is (`void_units`). While the ended
  driver's return has not given its clone back the row reads `launch_retry`. A driver that took a game, or had a
  free game that no other holder took in its life, or whose games' hold history cannot be read, still stops the mod
  (`stopped`, "ended and wrote no record"), and the stop now names the reading. (ExplosiveKnockback visit 6,
  2026-12-14: driver `...1797242606` was launched on Steve3 at 2:03 AM PST; Ignition's walk look took Steve3 at
  2:05 AM PST, the driver's bridge take was refused (exit 75), and the driver ended with a `LEFT OPEN: bridge held`
  note and no visit folder. The tick read `stopped` until the Conductor voided the run by hand at 2:26 AM PST, act
  ct_001017; RIMMANDRAKE_AN_IN_GAME_VISIT_DRIVER_THAT_ENDED_BECAUSE_IT.) The other readers of "ended and wrote no
  record" do not change: a blind cycle's run and a bar-text repair run need no game, so `no_game` never reads them as
  "had no game"; `maturation_dispatch.py clear` is the Conductor's release, not a stop.

- **a-driver-the-account-end-killed-is-carried-on.** A visit's driver on another machine whose host reports a kill that
  `stop_resume` carries on there (its stub's `host_end.result`, `detached_helper.stop_resume_may_carry`;
  `host_killed_runs`) is carried on by its host's carry step: the row reads `carry_on` with that host, never `stopped`,
  and the tick launches no driver of its own. The carry step (`left_open_continue.carry`) of a killed run that
  `stop_resume` may carry follows the chain first (a resume is a later run of the item: `live`), then asks
  `stop_resume` (`carry_killed`): `resume` kicks its sweep for that unit (`started`), `park`, `wait` and `say_refused`
  answer `waits`, anything else `none`, named. A run of this machine stays the tick's to retry (`retriable`). Red on
  the base: Pyrelands visit 6's driver `...1797268204`, killed on SteveDesktop by the account end's stop at 10:22 AM
  PST 2026-12-14, read `stopped` ("ended and wrote no record") while `stop_resume` resumed it there at 10:40, and its
  carry step answered `none` ("its finish wrote no plan"). Test: `selftest_carry_stopped_visit.py`.

## What stays

- Between mod visits, the advancing list's order decides who takes a freed game (owner's card 2026-11-17, "Which mod
  gets the next run" -> "Pyrelands"; `prioritise`). This page changes only visit before ticket.
- The one-driver rule: one live driver per game, one automatic run per visit; a continuation is the same driver carried
  on, never a second automatic run.
- A driver that had no game and is launched again is the same automatic run of the visit, not a second one: the
  retry takes the ended entry's place in `ingame_auto`. A run of race losses (each relaunch losing its game to another
  holder within its life) has no count that ends it; each loss needs a real take by another holder, which the hold
  history shows.
