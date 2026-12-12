# BOUNDARY: Step 3 — mod stage runs, judges, fresh readers, fast adds and hand launches ask the router

Item `RIMMANDRAKE_ROUTE_MOD_RUNS_JUDGES_HAND_LAUNCHES_STEP_THREE`. Design: `design.md` sections 3 to 7 and `tickets.md`
section `RIMMANDRAKE_ROUTE_MOD_RUNS_JUDGES_HAND_LAUNCHES_STEP_THREE` beside this page.

Code: `src/RimMandrake/rimflow/work_router.py` (`route_start`, `_route_offer`, `canonical_game`, `game_host`,
`router_binds_on`), `src/RimMandrake/rimflow/maturation_dispatch.py` (`router_binds_on`, `version_route_for`,
`climb_mod_version_run`, `decide`, `decide_blind`, `decide_ingame`, `execute`, `launch_stage`, `launch_card_look`),
`src/RimMandrake/rimflow/judge_beside.py` (`route_judge_look`, `judge_launch_spec`, `look`),
`src/RimMandrake/rimflow/judge_remote.py` (`run`, `main`),
`src/RimMandrake/rimflow/fresh_reader.py` (`route_fresh_read`, `read_published`),
`src/RimMandrake/rimflow/fast_add.py` (`route_fast_add`, `launch_argv`, `open_fast_add`),
`src/RimMandrake/rimflow/detached_helper.py` (`route_hand_launch`, `main`, `_journal_detached_start`).
Tests: `src/RimMandrake/rimflow/selftest_step_three.py`, `src/RimMandrake/rimflow/selftest_judge_remote.py`, `src/RimMandrake/rimflow/selftest_accept_step_three.py`.

## ACCEPTS

- **Switch (`router.binds`)**: controlled by `router.binds` in the control store (`./pipe settings`). With `router.binds`
  off or unreadable, every start picks by today's rules and reads no router route.
- **Mod stage runs (`maturation_dispatch.py`)**: with `router.binds` on, a new mod version run asks the router once
  through `version_route_for` (`work_router.route_start`). That chosen route (`provider`, `machine`, `model`, `effort`,
  `account`, optional `game` pin) is stored on `st["mods"][mod]["version_route"]` keyed by `(mod, version)` and kept
  across every report card, stage transition, context-full reload and resume.
- **Judges and fresh readers (`judge_beside.py`, `fresh_reader.py`)**: with `router.binds` on, each judge look and
  fresh read asks the router with `blind_judge=True` and the maker's session id(s) (`maker_session`). The router never
  returns any maker session on the route, and refuses any pinned session that belongs to the maker.
- **Fast add workers (`fast_add.py`)**: with `router.binds` on, `open_fast_add` asks the router (`route_fast_add`) for
  the worker route and forwards the routed model, effort, machine, account and game pin without double-routing.
- **Hand launches (`detached_helper.py launch`)**: with `router.binds` on, a hand launch asks the router
  (`route_hand_launch`). When `--model` is stated, the router keeps that exact model, adds the open machine and account,
  and the start records one line in `route_journal.py`. Program launches that already carry a router decision
  (`RM_ROUTER_DECIDED=1`) do not ask the router again.
- **Pins**: any named `game`, `machine`, or `session` pin stays fixed. A start pinned to `ArchSmall` is never moved to
  `ArchBig`; a start pinned to a closed machine waits with that machine's reason.
- **Mod version run climb (`climb_mod_version_run`)**: on a work failure signature (such as a failed check), a mod
  version run climbs step 1 only — raising effort on the same run (`effort.effort_next`). Once at top effort, it stops
  and asks the Conductor rather than starting a fresh run on another provider or model that would discard context.
- **Holds, stops, game lock and account lines**: owner holds (`mod_owner_hold`), `./pipe` stops (`control.blocked`),
  game locks (`game_lock`), and account leave lines bind on every routed start.

## DOES NOT SURVIVE (not promised)

- **Automatic cross-provider or cross-model climb of a mod version run.** Throwing away a live mod version run's
  context for a fresh run on another provider or model stays a Conductor decision.
- **Switching `router.binds` on globally.** The switch stays at its control-store value; turning it on or off is a
  Conductor or user act.

## PROMISES

- **a_beside_look_uses_the_builders_slot.** A mod judge beside a live Claude builder on the same mod and machine
  rides that builder's slot, as `report_cards.admit_look_slot` promises, even when `free_slots` is zero. The run
  projection keeps the launch's `RM_CONTROL_MOD` and `RM_CONTROL_STAGE`: an offline-build run or in-game driver
  supplies the slot. Ended, unreadable, read-only, ticket-lane, other-mod and other-machine runs supply no slot.
  Machine load, account line and gate, Claude pause, route marks, holds, stops and stale readings still bind.
  A judge with no live builder and a non-judge hand launch still need a free slot.
  `selftest_step_three.py::t_a_beside_look_uses_the_builders_slot` exercises the judge's actual router door with
  projected run records, including the zero-slot admission and each remaining stop. This prevents a builder holding
  a staged game forever while waiting for a judge that incorrectly needs another run slot.
- **a_judge_look_moves_off_a_loaded_machine.** A mod judge look (every look kind, a blind cycle look included, but not a pipeline
  calibration) prefers the machine that holds its evidence: the game's machine for a look at a game, else the machine
  that runs `judge_beside.py`. When the router's reading of that machine is over its load line, and only then, the
  look runs on the other machine when that machine is open on its own account, gate, pause, slots, marks and load
  line. Any other stop of the preferred machine (account line, gate, Claude pause, route mark, stale reading) stops
  the look as before and never moves it; an owner hold, a `./pipe` stop and a held game stop it before any machine is
  read. When both machines are over their load line the look waits and the wait names each load reading. The load
  line of each machine is unchanged. A look that starts on the other machine reads the live evidence, the loaded
  and deployed build, the room and the game lock on the preferred machine first, then `judge_remote.py` copies the
  room to the other machine, starts the judge there, and copies the judge's transcript back; the blindness checks,
  the verdict and its seal stay on the preferred machine, so `judge_beside.py show` and `maturation.py next` read it
  where they always did. The judge gets the same room, packet and cold start as a local judge; a prepared fork stays
  local, so a look that moves starts cold. `selftest_step_three.py::t_a_judge_look_moves_off_a_loaded_machine` and
  `selftest_judge_remote.py` exercise the router door, the remote start with a fake ssh, and a sealed verdict.
  This prevents a builder from holding a staged game for hours on a wait for one light judge process.
  A blind cycle look is not pinned to its own machine (its room is built from the commit alone, and the judge's test reruns
  run in a copy of it), and the tick asks the same room question (`judge_beside.look_route`) before it makes a pool clone
  or starts the loop's unit: a wait launches nothing and the wait with its reason goes on the mod's line. A loop that
  ends `wait` with no look is a stopped launch (`maturation_dispatch.stopped_launch`) and counts as no look in the visit's
  count (`./pipe`, the tick). This prevents the five loops of Ignition, 2026-12-10, each a clone on a closed Archmagi that
  judged nothing while SteveDesktop had room. `selftest_judge_loop_launch_room.py` decides it.
- **mod_version_run_asks_the_router_once.** With `router.binds` on, starting a mod version run asks the router once and
  stores the route for `(mod, version)`. Subsequent report cards and stages of that same version run reuse the stored
  route and never call the router again.
- **resume_keeps_the_route.** Resuming a mod version run (or rotating into a fresh session after a full context for the
  same version run) keeps the stored route (provider, model, effort, machine, account) and does not call the router
  again.
- **judge_route_is_blind_to_the_maker.** A judge (`judge_beside.py`) or fresh reader (`fresh_reader.py`) asks the
  router with the maker's session id(s) excluded; the router never returns the maker's session and refuses any request
  whose session pin matches a maker session.
- **fresh_reader_routes_its_prepared_codex_reader.** A fresh read requests Codex and the model of its prepared
  reader; when that route is closed or its call cannot look, it requests Gemini and the model of its agy reader
  (`2026-12-01-fresh-read-beside-run/boundary.md` §Provider; `selftest_fresh_reader_gemini_route.py`). A Claude-only start pause leaves an available Codex reader open. A closed Codex account, an owner hold or
  a pipe stop still refuses the read. A route for another provider or model cannot authorize a Codex read.
  `selftest_step_three.py::t_fresh_reader_routes_its_prepared_codex_reader` calls the acceptance case.
  The acceptance case checks the paused and open cases,
  the closed Codex account, and a mismatched route.
- **stated_model_of_a_hand_launch_is_kept.** A hand launch (`detached_helper.py launch`) that names `--model` (such as
  `--model opus`) keeps that stated model; the router never overrides it to another model or provider, adds the open
  machine and account, and records the start in `route_journal.py`.
- **pin_is_never_moved.** A start pinned to a game (such as `ArchSmall`), a machine, or a session keeps that exact pin.
  If the pinned game or machine is busy, held, stopped or closed, the start waits with that reason.
  The router never moves the start to another game (such as `ArchBig`) or another machine.
- **despite_load_passes_the_load_line_only.** A hand launch that gives `--despite-load WHY` (not a program's launch)
  sends `despite_load` to the router, and the router opens a Claude machine that stands closed for its measured load
  line alone, as `despite_off` passes a control off; the route's reason names the pass. A disk floor, an unreadable
  load and a class start line under the machine's line still close it. `hand_load_hold` keeps WHY and the reading and
  writes the ledger note. `selftest_step_three.py::t_despite_load_passes_the_load_line_only`.
- **mod_run_climb_is_effort_only.** When a check fails on a mod version run, `climb_mod_version_run` raises effort
  one step on the same model (`effort.effort_next`). The version run continues; no fresh run starts. Once at top effort, it hands off to
  the Conductor instead of starting a fresh run on another provider or model.
- **holds_and_stops_bind.** An owner hold (`mod_owner_hold`), a `./pipe` stop (`control.blocked`), a game lock, or an
  account at its leave line blocks the start and returns its exact reason; no route is granted and nothing starts.
  A start that carries an ordered fix (`ordered_fix`: the WHY string of `--ordered-fix` or `fresh_reader.py read
  --ordered`, or the order that `fresh_read_beside.check_stops` resolved for a launched run) is not refused as held by
  a `pipe off <Mod>` row: the `./pipe` stop check decides it with the order (`control.ordered_fix_passes`). His owner
  hold and an unreadable store still refuse it. `selftest_step_three.py::t_ordered_fix_passes_a_pipe_off_never_his_hold`
  and `selftest_fresh_read_beside.py::test_the_order_check_stops_resolved_reaches_the_router`.

## LIMITS

- **Mod-run climb depth = 1 step kind (effort only).** Danger: escalating a mod version run to a fresh run on another
  provider or model throws away accumulated version context without the Conductor's decision.

## Offline simulation: yes

`selftest_step_three.py` and `selftest_accept_step_three.py` run the real router and launch code.
The code under test is `work_router.py`, `maturation_dispatch.py`, `judge_beside.py`, `fresh_reader.py`, `fast_add.py` and `detached_helper.py`.
The tests use fake clocks, snapshots, launchers, control/hold/game-lock doors and temporary state folders/journals. No live
ledger, control store, route journal, systemd unit or game is touched.
