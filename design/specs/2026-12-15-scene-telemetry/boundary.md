# BOUNDARY: scene telemetry and the three fast-diagnosis rules, Design Version 0.1.0

Line `RIMMANDRAKE_BUILD_THE_THREE_FAST_DIAGNOSIS_RULES_INTO_THE`; the hunger reading: line
`RIMMANDRAKE_SCENE_TELEMETRY_READS_NO_HUNGER_NEED_LEVELS_OF`; the scene library's call of it: line
`RIMMANDRAKE_SCENES_THAT_STAGE_PAWNS_CALL_CHECK_NEEDS_HUNGER`.

Code: the files of this list
- `src/RimMandrake/Utils/scene_telemetry.py` (the record, the printed fault lines, the program's fault reading);
- the one hook in `src/RimMandrake/Utils/rimbridge_client.py` (`RimBridge.call`);
- the needs read at a scene's close: `Session._read_needs` and `Session.close` in `src/RimMandrake/Utils/scene.py`, and
  the cast ids that `stage` in `src/RimMandrake/Utils/scene_names.py` keeps on the session (`_pawns`);
- `src/RimMandrake/Utils/scene_range.py` and `src/RimMandrake/Utils/range_live.py` (rules 1 to 3 in the range rehearsal);
- `src/RimMandrake/Utils/modcheck/suite.py` (independent rows) and `src/RimMandrake/Utils/modcheck/first_fault_census.py`
  (how many scenes stop at their first fault);
- `src/RimMandrake/rimflow/judge_beside.py` (the record in the live look's packet, and the `fault_source` field);
- `src/RimMandrake/Utils/split_read.py` and `split_runs`/`error_components` in `src/RimMandrake/Utils/scene_modcheck.py`
  (a range scene read in steps), and the readers that use them: `src/RimMandrake/CreatureBehaviors/direct_sun_range_scenes.py`,
  `src/RimMandrake/WreckedMachines/range_scenes.py`, `src/RimMandrake/UtilityCreatures/range_scenes.py`,
  `src/RimMandrake/LeaningScrub/saved_range.py`, `home_scene_range.py`, `weather_plain_range.py` and `sweetline_range.py`
  of LeaningScrub;
- the row wrapper `_comp` and `_independent` of `src/RimMandrake/Pyrelands/validation.py` (independent rows there).

Tests: `src/RimMandrake/Utils/selftest_scene_telemetry.py`, `src/RimMandrake/Utils/selftest_range_fast_diagnosis.py`,
`src/RimMandrake/Utils/modcheck/selftest_suite_independent_rows.py`, `src/RimMandrake/rimflow/selftest_judge_fault_source.py`,
`src/RimMandrake/Utils/selftest_split_read.py`, `src/RimMandrake/Pyrelands/selftest_pyrelands_comp_independent.py`,
`src/RimMandrake/Utils/selftest_scene_needs_at_close.py`.
Each promise below is one test `t_<name>` in one of them.

## Why

The user's question of 7:29 AM PST 2026-12-15 (S20261215T152933Z-8527) asked whether telemetry is woven into the testers
and the judge, so that a tester can diagnose and the judge can tell a test fault from a mod fault. Measured on the
four walks of that night (`design/RimMandrake/scene_walk_*_2026-12-15.md`) and on the code before this page:

| fact a diagnosis needs | held by a scene record before | reached the judge before |
|---|---|---|
| wall time of each step (load, stage, wait, read, capture) | no. One split per process (`bridge_split.jsonl`), not per step or scene; the range record holds one wall per scene | no |
| game ticks advanced and the game speed in each step | partly: `scene.py` receipts hold the tick before and after each name, the range and modcheck hold neither | the tick at the look's start only |
| time spent paused under the tester's own polling | no. `rm_game_paused_frac` reads 0.96 to 1.00 under the bridge (lesson 20261215T101324Z) | no |
| pause state at each read | no | no |
| the staged things found at their cells before the test acts | no program read; each scene reads its own | no (the scene fingerprint only) |
| unexpected pawns, raids, hostiles, mental breaks on the map | in the machine's `site_watch` journal, not in the scene's record; in the range's null readings | yes: `evidence.site`, one reading at the look's start |
| hunger | no reading anywhere (the site census holds no needs) | no |
| new errors in Player.log during the scene | in the range's null census only | no |
| the build sha and the mod list in the game | `scene.py` receipts; the range record | yes: `loaded_build`, `mod_list_hash` |
| each bridge call that failed or timed out | in the machine's `bridge_calls.jsonl` (1 to 6 hours kept), not in the scene's record | no |
| the first fault's reason at the moment it happens | no. The range prints its faults with the record at the end (64 to 153 minutes a pass on LeaningScrub) | no |

Cases in the walks where a tester could not tell a test fault from a mod fault, or could not look:
- FlowWorks `sc_tank_port_first_hose`: COULD NOT LOOK 4 of 4 (a git read through `wsl.exe` timed out). No record named the failed call.
- FlowWorks `sc_ladder_weight`: verdict withheld by refusals ("TPS lifecycle has not entered this game", "storyteller not held").
- FlowWorks `sc_hung_bridge`: UNMEASURED 4 of 4 and 3 of 3; the cause (pawns of earlier runs on the arrival squares; an
  undrafted pawn that walked off) was found by hand. A staged-things read would have named it.
- FlowWorks `sc_hole_prison`: one FAIL; the prisoner stood up mid-feed (SCENE), found by hand.
- FlowWorks `sc_canal_film_crops`: FAIL 2 of 2; four theories and experiments to class it SCENE.
- FlowWorks `sc_raid_finds_its_way`: rows UNMEASURED and the file FAIL after 21 s of work.
- GimmeSomeSlack `sc_shock_floor_live`: FAIL on a shared map; the cause (another scene's floors on the map) was SITE.
- GimmeSomeSlack R3 and R3b: FAIL 4 of 4; the cause (Ignition calm air) was SITE, found by four theories.
- GimmeSomeSlack wall faces and cord texture: UNRESOLVED when run after another scene (the map was not loaded).
- DirectSun `sc_panels_in_shade`, `sc_creature_lee_moves`: UNMEASURED on loaded runs (an Infestation replayed from the
  save, and a Game Over); `sc_sun_by_height` FAIL 1 in 9 (the map's heat); `sc_air_heat_not_cooled` FAIL 1 (the
  colonist walked into the sun); `sc_crown_disc_and_felling` FAIL (a leafless tree).
- DirectSun: the paused share cannot show waste under the bridge, so no run measured its own waiting.
- WreckedMachines: three bars UNMEASURED because one call passed the bridge's 60 s window; the record did not say so.

## The record

One JSON file per scene run, written by the program at the end of the run (never by a model), in
`<data root>/scratch/scene_telemetry/port_<port>/<started>_<pid>_<n>.json`. A run is the window between
`scene_telemetry.begin(scene)` and `scene_telemetry.end()`; a process that calls the bridge without `begin` is one run,
named by `RM_SCENE_TELEMETRY_SCENE` or by its script and arguments. Fields:
- `scene`, `script`, `argv`, `game`, `port`, `pid`, `started`, `ended`, `wall_s`;
- `commit` (the repo's HEAD, read from `.git` files with no git process), `mods` (the loaded list's session hash and
  package ids, from a `rimworld/get_mod_configuration_status` reply in the run, else one read of it after the run's first
  call that is not a load; `RM_SCENE_TELEMETRY_MODS=0` turns the read off);
- `steps`: for each kind (load, stage, wait, read, capture, other): calls, wall seconds, ticks advanced;
- `ticks`: first and last tick seen and the ticks advanced; `speeds`: each speed set, with its time;
- `paused_polling_s`: wall seconds that the game stood paused while the tester read or slept (no clock call in
  flight); `running_s`; `unknown_pause_s`; `reads_by_pause`: reads while paused, running, unknown;
- `calls_failed`: each call that failed, timed out, was lost or answered `success: false`, with its reason;
- `staged`: each staged thing that a `check_staged` read looked for, found or missing at its cell;
- `site`: the `site_watch` journal of the run's window, judged (breaches with their tick and cell);
- `hunger`: the newest food and mood reading of each pawn whose needs the run read: `check_needs(call, pawns)` reads
  each staged pawn with `jawa/pawn_need action=list` and `jawa/pawn_break_thresholds`, and every `jawa/pawn_need` or
  `jawa/pawn_break_thresholds` reply through the client's funnel is read too. Each pawn: Food (`starving` at level 0,
  Need_Food's Starving), mood and its own minor break line (`breaking` under it), or `gone` when the game has no pawn
  of that id (dead or vanished: `No pawn matching`); `starving[]`, `breaking[]`, `unread[]`.
  UNREAD when no pawn's needs were read. A scene on the scene library calls `check_needs` at its close for every pawn
  that its `s.stage` made or took; a script that drives the bridge itself calls it, or reads no hunger;
- `log_errors`: the new error lines of Player.log in the window (count and the first ten);
- `faults`: each fault printed during the run, in order, with class and reason; `first_fault`;
- `reading`: the program's fault reading: `TEST FAULT` (with its kind: staging, instrument, harness, timing, site; a
  starving or breaking pawn is site),
  `NO TEST FAULT SEEN`, or `CANNOT TELL` with the facts that could not be read; and the facts it stands on.

## PROMISES (each one is owed a check of the same name)

Telemetry (`selftest_scene_telemetry.py`):
- **each-call-lands-in-its-step.** A load, a clock call, a capture, a read and a changing call are counted in their
  step with their wall time; a clock reply's `tickFrom`/`tickTo` gives the ticks advanced.
- **paused-polling-time-is-measured.** Wall time between calls while the last known pause state is paused is
  `paused_polling_s`; time inside a clock call is not.
- **reads-carry-their-pause-state.**
- **a-failed-call-is-printed-at-once-and-recorded.** An exception, a timeout and a `success: false` reply each print
  one line to stderr before the next call, and land in `calls_failed`.
- **a-fault-is-printed-at-once-with-its-reason.** `fault()` prints its class and reason at once; the first is `first_fault`.
- **a-missing-staged-thing-is-a-staging-fault.** `check_staged` reads the things at the staged cells with one call; a thing
  not found prints a STAGING fault and the reading reads TEST FAULT (staging).
- **the-reading-tells-staging-from-mod.** A run with a staged thing missing reads TEST FAULT; the same run with every
  staged thing found and a failed claim reads NO TEST FAULT SEEN; a run whose site journal or log could not be read
  reads CANNOT TELL with the missing fact named.
- **a-starving-or-breaking-pawn-is-a-site-fault.** A pawn whose newest reading has Food at 0, or mood under its own
  minor break line, reads TEST FAULT (site) with the fact `hunger:starving:<pawn>` or `hunger:breaking:<pawn>`, and
  prints one HUNGER line when it turns so. A fed pawn above its line reads NO TEST FAULT SEEN; an animal with no break
  line is no unread fact. A `check_needs` read that fails reads CANNOT TELL with `hunger: <pawn>` named. The newest
  reading decides, so a colonist the calm fed (`site_calm`: a list, then a set) reads fed. A run that read no pawn's
  needs keeps `hunger` UNREAD and that alone never makes CANNOT TELL: a scene with no staged pawn needs no hunger fact.

Scene library (`selftest_scene_needs_at_close.py`, the real `scene.open`, `s.stage` and `s.close` on the fake game):
- **a-scene-that-stages-a-pawn-reads-its-hunger.** `s.close()` reads the food and mood of each pawn that `s.stage` made
  or took (one `jawa/pawn_need` list and one `jawa/pawn_break_thresholds` read a pawn) into the open telemetry run,
  before its put-back closes the socket and cleans the stations, so a scene script calls nothing. A starving staged pawn
  reads TEST FAULT (site), one under its minor break line too, and a fed cast no hunger fact. A pawn gone from the game
  at the close is no unread fact and is not asked for its break line. A close that could not reach the game (the run's
  cancel or the pause failed) sends no needs read (each would wait the call limit) and each staged pawn is UNREAD with
  that reason, so the reading is CANNOT TELL. With no telemetry run open (a fake bridge with no funnel) no read is sent.
- **the-mod-list-is-read-once-per-run.** One `rimworld/get_mod_configuration_status` read per run, never right after a
  load (a call during a load can wait the whole call limit), and none when the run already read it.
- **the-record-is-written-by-the-program-once-per-run.** `end()` writes one file; a process with no call writes none.
- **the-player-log-is-searched-once-per-process.** The Player.log candidates are searched until one is found, then
  that path serves every later run of the process.
- **the-hook-never-raises.** A telemetry fault never breaks a bridge call.
- **the-store-is-bounded.** A port folder keeps its newest 400 records. Danger: a record per scene run with no bound
  fills the data disk (about 4 KB a record; 10 runs a minute in a dense proof).
- **a-selftest-writes-no-record-to-the-default-store.**

Range rehearsal (`selftest_range_fast_diagnosis.py`):
- **each-range-fault-prints-as-it-happens.** `_record_fault` prints the fault's scene, phase, class and reason at once.
- **each-phase-prints-a-step-line.** Staging and reading each scene print a start line and an end line with its time.
- **a-refusal-carries-its-cause-reading.** A stage or read fault carries the census taken at the fault (interferers,
  downed pawns, errors) and the scene's own failure text; a census that cannot be read says so.
- **a-full-pass-after-faults-needs-a-probe.** `range_live.py rehearse <Mod>` (a full pass) refuses when the last full
  record lists scene faults and no `--scene` probe of each such scene was recorded after it, with the probe commands
  as its path to pass; `--unprobed-ok "<why>"` passes and the why is recorded. Danger: a fix proven only by the next
  full pass took 185 to 440 minutes (LeaningScrub, 2026-12-13/14).

Suite (`selftest_suite_independent_rows.py`):
- **an-independent-row-is-scored-after-a-failed-row.** `t.component(name, independent=True)` runs and is scored PASS or
  FAIL after an earlier row FAILED; a row without it stays UNMEASURED with `spoiled_by` naming the failed row.
- **an-independent-row-stays-unmeasured-after-a-harness-fault.** After a harness error, a surprise or an UNMEASURED row
  the game's state is not known, so every later row stays UNMEASURED.
- **a-forwarding-wrapper-counts-and-a-kept-flag-does-not.** `first_fault_census.py` counts a row opened through a
  `@contextmanager` wrapper of the same file (Pyrelands' `_comp(t, name, **kw)`), and counts its `independent=True`
  only when the wrapper hands it to `t.component` (FeverWood's `_comp(t, name, independent=False, **kw)` keeps it, so
  its rows still stop). Danger: the census read 413 chains where 679 stop, and 181 rows as continuing that do not.

Pyrelands rows (`selftest_pyrelands_comp_independent.py`):
- **an-independent-row-after-a-fail-gets-its-pre-row-work.** After an earlier row's valid FAIL, an independent row's
  vitals read, food top-up, heat guard and damage check run, and its own UNMEASURED reason is kept.
- **a-death-stops-independent-rows.** A row in which a colonist died (RESTART) latches the chain as `unknown`: no
  independent row and no `_independent(t)` row sends a call on the dead colony.

Range reads in steps (`selftest_split_read.py`). A scene module that reads in `split_read.Split` steps declares
`SPLIT_READ` (a reason, or `{scene: reason}`), which the census reads:
- **a-step-that-raises-is-its-own.** A step that raises returns no reading and the next step runs; a later step names
  the error it began after, a fresh step names none.
- **a-poisoning-fault-still-stops.** `scene_range.Poisoned`, an error whose text starts `SITE:` and a cancel still end
  the scene: nothing on the range can be read after them.
- **a-site-stop-keeps-the-finished-steps.** A Split made with `keep_on_site=True` (LeaningScrub's runway_ecology) ends
  the scene at an error whose text starts `SITE:` without raising it: no later step runs, the error is the scene's read
  error (one SITE fault), and the readings of the steps that finished before it stand. Danger it guards: one SITE
  breach 3.5 hours into runway_ecology (Steve1, 2026-12-15) discarded every ecology and ripple reading already made,
  and with them the cause of each UNMEASURED arm.
- **an-unread-bar-carries-its-error.** The bar of a raised step is UNMEASURED with the error as `read_error`, never FAIL;
  a bar of a later step keeps its own value and names the error under `read_after_error`.
- **a-step-error-is-a-rehearsal-fault.** `scene_range.rehearse` records each step's error as one read fault with its
  cause reading, and the scene is not COMPLETE.
- **each-split-reader-loses-only-the-raised-steps-bars.** With a raise planted in one step: DirectSun and WreckedMachines
  read run by run (the raising run goes home too); UtilityCreatures keeps the claims recorded before the error;
  LeaningScrub reads runway_ecology part by part, home_routes_expedition part by part from its save loaded back,
  weather_plain group by group and sweetline_economy family by family.
- **the-census-reads-split-declarations.** A scene counts as split only when its module declares `SPLIT_READ` with a
  reason, the shared core's, or a dict that names the scene, or re-exports the `read` of a module that does (or that
  the census's `KNOWN_SPLIT` names: Ignition's core, whose mod is switched off); an empty reason or a dict without the
  scene stays whole.

Judge (`selftest_judge_fault_source.py`):
- **the-live-packet-carries-the-telemetry-record.** The live look's evidence holds the newest record of the scene's
  game that ended before the look started, with how it was matched.
- **a-live-refusal-names-its-fault-source.** Every refusal of a `live_game` look carries `fault_source`: `MOD FAULT`,
  `TEST FAULT` (with `test_fault_kind`: staging, instrument, harness, timing) or `CANNOT TELL` (with `missing_fact`).
- **a-mod-fault-against-a-test-fault-reading-names-the-fact.** When the program's reading is TEST FAULT, a `MOD FAULT`
  refusal must name in `fault_source_why` the fact of the reading that it overrules.
- **a-test-fault-spends-no-trial.** A REFUSE whose refusals are all TEST FAULT starts no mod fix; it is recorded for
  the instrument's repair (`instrument_repair`).

## The cost

Measured 2026-12-15 on Archmagi: `note` costs 1.0 to 2.5 microseconds a call (WSL python, 100 and 2,332 calls) and
`end` about 0.02 s against the real 20 MB site journal of port 5174; the one mod-list read is a live call of median
16 ms (p90 30 ms, 65 calls in `bridge_calls.jsonl`); `begin` reads the Player.log size, 7 ms on `/mnt/c` (the
candidate search, 43 ms, runs once a process). About 0.05 s a scene run: under 1% of a 6 s GimmeSomeSlack scene.
`selftest_range_maps.py` (118 scene runs, fake game): 13.7 s against 11.0 to 16.1 s before this page; the telemetry
share is 0.9 s of it (cProfile). Before the search ran once, it was 5.5 s of it.
The same under Windows python on a live game was not measured (every game was held).

## DOES NOT SURVIVE (not promised)

- A process killed without its exit handlers writes no record of its open run.
- A scene that drives the game from another process (a relay, `wsl.exe`) is recorded by the process that holds the socket.
- A record of SteveDesktop's game stays on SteveDesktop's data root; a look from Archmagi reads it there only through
  the same path on a shared disk. Otherwise the packet says `telemetry: none found` and the judge may answer CANNOT TELL.
- The ticks of a step whose replies carry no tick are UNREAD, not 0.
- The needs are read once, at the scene's close: a pawn that starved or broke and was fed or calmed again before the
  close reads fed; a pawn that starved to death reads `gone`. A pawn that a scene spawned through `s.raw` or `s.act`,
  not `s.stage`, is not read. The 173 scripts under `src/` that call `jawa/spawn_pawn` without the scene library
  (counted 2026-12-15) read no hunger unless they call `check_needs` themselves.

## Offline simulation: yes or no, and why

Yes. The record is a pure function of the calls, their replies, their times, the site journal and the log lines; the
selftests feed all of them by hand. The live cost per scene was measured once on a game (the line's result).
