# Quiet ranges and scene rehearsals, version 0.1.0

Item: RIMMANDRAKE_BUILD_QUIET_TEST_MAPS_SAVED_AFTER_REHEARSAL.
Design: ../2026-12-10-lean-live-visits/design.md, Parts A and B.
Code: `src/RimMandrake/Utils/scene_range.py`, `src/RimMandrake/Utils/range_live.py`,
`src/RimMandrake/Utils/range_saves.py`, `src/RimMandrake/Utils/save_scan.py`,
`src/RimMandrake/Utils/prove_quiet_range.py`, `src/RimMandrake/Utils/stage_map.py` and
`src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchRangeTools.cs`,
`design/specs/2026-12-10-quiet-range/boundary.md`.
Gate: `src/RimMandrake/rimflow/report_cards.py`.
Tests: `src/RimMandrake/Utils/selftest_scene_range.py`, `src/RimMandrake/Utils/selftest_range_saves.py`.

Offline simulation: yes for the layout, null comparison, fingerprints and record reader;
no for a real save, the null interval or scene staging. A fake driver proves the Python
protocol, never an observation of RimWorld.

## Promises

- **test_null_names_interferers**: a clean, complete census passes. Fire, hostile,
  downed pawn, new thing, error and weather changes fail with the interferer named,
  including a fire present before the interval. Missing readings never pass.
- **test_declared_churn_is_recorded_never_an_interferer**: a range may declare `churn`, a
  thing group (Filth or Plant) on all maps or on the generated auxiliary maps only, each with
  its why. A new or removed thing of a declared group is listed in the null's `churn` and does
  not decide the null; every other new or removed thing is still an interferer. A malformed
  declaration refuses. **test_auxiliary_churn_counts_only_on_generated_maps** (map slots): an
  auxiliary-only group leaves the staged primary maps strict.
- **test_held_settings_are_on_through_every_null_and_off_for_every_read**: a range may declare
  `hold_settings` (type, field, value, why): mod behaviour that acts on a staged cast while
  nobody reads it. The hold is on for staging, every null interval and every save, and is lifted
  to the values from before the hold for every scene read, in rehearsals and visits.
  **test_driver_hold_reads_back_and_lift_gives_the_first_value_back**: each write is read back,
  a write that does not read back is SITE, and the driver's close gives the first values back.
  **test_a_stage_that_reloads_gets_the_hold_back_before_the_next_tick**: a load closes the bridge
  session and the bridge puts the driver's settings back, so the hold is written again after each
  stage, before any later stage, null interval or save.
  **test_the_hold_is_written_again_before_every_null_advance**: the multi-map driver closes the
  session on each map switch, so the driver writes the hold again just before each null's ticks.
- **test_fire_bays_are_separated**: bays have a stone wall and nonflammable floor;
  fire, smoke and explosion bays stand apart with a firebreak. Quiet bays cluster.
- **test_the_save_stands_through_code_def_and_plan_changes**: a mod-list, def, scene code, plan or layout change moves
  the fingerprint, so the readings are taken again; a standing save is loaded, never rebuilt, for it (Standing saves,
  below). Only a range with no standing save builds a map.
One pass finds every fault (the Conductor's order of 2026-12-13: test everything, then repair them all at once):
- **test_one_rehearsal_records_every_staging_fault_and_goes_on**: a scene whose staging, clear census, read or
  restore fails is recorded in `fault_list` (id, phase, scene, class, class basis, independent, after) and the
  rehearsal goes on: every scene stages though an earlier one faulted, the staged range is saved, every staged scene
  is read, and the whole list is in the record, in the committed summary and printed one line each
  (`range_live.fault_lines`). A scene whose staging faulted is not read. The record is never COMPLETE and never a
  whole-range fixture while a fault stands. Selected visits attribute null faults by scene as specified below. The class is the
  fault's first word (SITE:, MOD:, HARNESS:); a fault that names none is HARNESS by default (`class_basis: default`):
  staging and reading code is the harness's until a repair shows otherwise.
- **test_a_staging_fault_that_poisons_stops_and_says_so**: the one stop is a fault that poisons what follows: after a
  staging fault the census of the range must still be read (the game answers and every range map is there), a restore
  must load the saved range, and the save must be made; otherwise the rehearsal stops with `stopped` naming the phase
  and the cause (`poisoned: true`). A range that is not quiet before any staging also stops: each bay staged on it
  would stand in the interferer.
- **test_a_fault_that_leaves_an_interferer_makes_the_next_fault_dependent**: how the rehearsal knows a fault is
  independent: each bay is its own walled rect with a firebreak (or its own map slot), and each phase starts from a
  census. A fault is independent when the census at the start of its phase shows no fire, hostile, downed pawn, new
  error or declared interferer; a phase that starts on such leavings records its faults `after` the earlier ones. A
  read starts from a fresh load of the saved range, so a read fault is independent unless the null after that load read
  dirty. The repair run repairs the independent faults at once and reads each dependent one again after them.
- **test_rehearsal_records_each_bar**: every scene stages and runs, records each bar
  separately and records its wall time; rehearsal makes no acceptance verdict.
  Missing readings prevent a complete record. The staged range is saved before acts
  and restored afterwards, so a visit has no staging act to repeat.
- **test_rehearsal_continues_after_unread_scene**: An unread or missing bar, a
  malformed return or a scene instrument exception records that scene's fault
  and wall time. After a successful baseline restore and clean null, the pass
  reads every later scenario once. The final record remains INCOMPLETE with all
  faults; successful later scenarios never hide an earlier unread reading.
- **test_rehearsal_stops_only_on_a_fault_that_poisons**: a restore whose load fails stops the pass before any later
  scene, with `stopped.poisoned`; a restored original remains the prerequisite for continuation. A read that raises
  SITE is recorded and the next scene is read from a fresh load of the saved range. Cancellation still propagates
  after the restoration attempt.
- **test_failed_null_never_runs_scene**: a dirty null interval prevents scene acts
  and prevents a successful range record. Every load gets a new null interval.
- **test_gate_requires_current_saved_rehearsals**: the default saved-range gate and
  a whole-range acceptance require every scenario's complete rehearsal on the current
  saved range. Visits require the saved fixtures and original scenario attempts; selected visits read the
  fingerprints and null attribution of their selected scenes. A PASS early row for one explicit check reads its actual deciding
  bars, including all scenes those bars exercise; an unrelated unread bar leaves
  the global rehearsal INCOMPLETE. That row still requires every original scenario
  attempt, current saved identity and every null affecting the selected scenes, as declared in
  `../2026-12-12-range-check-acceptance/boundary.md`. UNRUN and unreadable original
  fixtures never satisfy either gate. Game authorization precedes rehearsal.
- **test_interferer_refuses_before_stage**: scene.open checks a declared list before
  the scene stages, without clearing an interferer. An unknown interferer refuses.
- **test_absent_range_names_the_port**: a mod with a live plan and no `range.json`,
  or a `range.json` whose adapter module is absent, refuses with the port as its
  path to pass (`roles/builder.md`, the range and the rehearsal), never a bare
  `rehearse` command that cannot pass.
- **test_unrelated_mod_xml_keeps_the_range_current**: the fingerprint hashes the def XML
  and source stamps of the local mods that the range loads (the mod, its small list's
  tier and `also`, each scene's `needs_mods`), never every mod under `src/`. A def edit in
  a mod that the range never loads leaves the range current.
- **test_gate_reads_a_rehearsal_made_on_the_other_machine**: each write of the main record
  also writes its gate summary (under 20 KB) to
  `design/concepts/<Mod>/version/range_rehearsal.json`, which the rehearsing run publishes.
  The saved-range gate reads the newer of this machine's record and that summary. The save's hash is
  checked where the save is; on the other machine, the visit checks it before loading.

Additional regression tests: **test_report_cards_reads_rehearsal** exercises the
actual report-card acceptance entry point; **test_saved_range_is_not_staged_again** checks
reuse; **test_open_checks_interferers_before_calm** checks the open phase;
**test_wsl_scene_connect_uses_relay** checks the platform connection.
The live command `prove_quiet_range.py --game <game> --mod Ignition --out <file>`
checks pinned absolute time while simulation ticks run.
The command also checks temperature pins, declared disturbances, save/load,
a fire-scene rehearsal and the opening-front plant. Getter pins are scoped to the Game and
expire after the driver's fault-guard interval; release runs in finally.

## Inputs and records

`design/concepts/<Mod>/version/range.json` declares scene disturbance, bay size,
interferers, module, entry points and def inputs. No mod has a second range builder.
Each module supplies `stage(session, bay)` and `read(session, staged)` returning a
mapping of bar ids to readings. A reading carries a value and evidence; FAIL is a
valid rehearsal reading, while UNMEASURED is not.
The range reader also hashes the mod's small list, locked bars, live plan, manifest,
scene modules and their repo imports. The def census contributes its own hash.
Full range records are under the agent storage root `scratch/scene_ranges/<Mod>/` of the
game's machine; the gate summary beside `range.json` carries the gate's fields to the other machine.
A record is published atomically after the game confirms the save. On a failed
rehearsal the record is incomplete. An old successful record cannot mask a new fault.
Unread rows do not stop a safe pass: each is retained while later scenarios run
on the same restored originals. Every scene's restoration/null and the final
save/load proof still run. A broken restore or SITE proof stops unsafe work.

No feature switch: the authorization and saved-range readers are active. Revert the
implementation commit if a reader misreads its build/card/plan or saved-range evidence. Never replace UNRUN with SUCCESS.

## Utility Creatures adapter

Code: `src/RimMandrake/UtilityCreatures/validation.py` and
`src/RimMandrake/UtilityCreatures/range_scenes.py`.
Tests: `src/RimMandrake/UtilityCreatures/selftest_utilitycreatures_range.py`.

- **test_manifest_and_independent_observations_match_live_plan**: four bays cover
  the seven check ids and each live-plan bar with its own observation.
- **test_real_stages_place_their_cast_without_running_the_simulation**: staging
  creates the cast inside the bay without advancing the clock.
- **test_stage_state_survives_json_and_read_never_calls_stage**: saved state
  reconstructs each reader without placing the initial cast again.
- **test_command_yard_waits_in_game**: the saved command yard waits for the roper and training Wait, with in-game conditions rather than 5- or 20-tick bridge polls. The short wait starts with protected colony and ready animals; long command work retains 250-tick advances and their needs protection. The natural rope window remains 6,000 ticks, the prioritized fallback 3,000, the training pause window 4,000 and command completion guard 120,000. Offline scripted state transitions retain both pause claims with two condition runs and no 5- or 20-tick polls; five real visits compare the rope-wait and training-pause readings before claiming live equivalence.
- **test_condition_wait_keeps_limit_and_unread_distinct**: a condition run reaching its tick limit returns its final pawn state for the existing UNMEASURED or FAIL reading; an unread or failed run raises CouldNotAsk.
- **test_settings_read_uses_saved_state_and_localizes_all_off_error**: a failing
  setting observation affects that setting's bar and preserves the other readings.

**test_visit_uses_saved_stages_only** in the range selftest checks the visit path.
`range_live.py visit <Mod> --game <game> [--scene <scenario>]` reads the saved bays
only after live-gate opens and current saved-range proof is complete. A stale range returns the rehearsal command.

Live integration regressions in the range selftest:
**test_snapshot_reads_recorded_weather_shape**,
**test_null_clock_uses_the_open_sessions_runner**,
**test_wsl_reads_the_games_trace_folder**, **test_wsl_hashes_the_saved_range_file**,
**test_null_log_excludes_startup_but_names_new_errors**, and
**test_wall_plan_closes_every_bay_cell**.
The null comparison also reports a thing removed during the interval.

**test_save_excludes_the_forced_weather_control** checks that a save excludes
the temporary forced-weather condition. The driver re-arms quiet settings after
saving, with the game paused throughout.

**test_need_reader_releases_only_its_own_bay** checks that a need-reading
scene releases its actors' needs while other bays keep frozen needs.
The selftest runner discovers every RangeTests method before the adapter cases.

**test_many_bays_do_not_require_a_square_of_their_total_width** checks compact
packing. A strip of nine fire bays would force the square map builder to reserve
mostly empty cells. Packed bays retain their firebreak gaps across rows.

**test_legacy_clock_uses_the_open_scene_session** in the Utility Creatures
adapter tests checks the legacy harness clock through the shared session runner.
The legacy safe-advance tool refuses an open scene session.

**test_rehearsal_step_clock_does_not_leak_into_visits** checks the optional
`rehearse --speed Step` clock. Rehearsal asks whether the instrument produces
readings, with no mod verdict. Step avoids real-time waiting where physics ticks
decide readability. Frame-dependent readings can remain UNMEASURED.
Null intervals and actual visits retain the Normal clock.

**test_daylight_setup_reads_the_actual_map_hour** checks local daylight before staging.
**test_saved_range_loads_in_daylight** checks that the save takes the time pin off, sets the real clock to local
noon, then saves: a pin answers the hour of its arm while staging runs the real clock, and a range saved past midnight
loaded with its cast asleep. **test_each_stage_holds_its_new_cast** checks that the quiet profile is armed again after
each bay's stage, so that the needs of the cast staged there are held through the later stages.
**test_save_names_the_colony** checks that the save names the player faction and every player settlement
(`jawa/name_colony`) before it saves, and that a naming that fails stops the save: at 4.3 game days an unnamed faction
opens the naming dialog, which moves the camera to the green room's map and pauses the game, so every later read lists
the wrong map.
**test_a_module_loaded_by_path_is_a_range_input** checks that a module that a scene loads with
`spec_from_file_location(name, path)` is an input of the range fingerprint: an edited chain file never reuses an old
saved range.
Missing clock observations stop setup. The disposable bare map alone gets a
declared clock discontinuity; the rehearsal and null clocks still simulate ticks.
Ignition fingerprints include the dynamically loaded Explosive Knockback handoff guard.

## Ignition production adapter

`src/RimMandrake/Ignition/scenes/range_scenes.py` stages all 13 live-plan scenarios
and retains 27 separate bar readings. Existing member collectors expose stage and
read phases. Active fixtures and fires start only in the read phase; other bays'
actors wait at saved positions. Replay uses saved origins and the shared clock.
`src/RimMandrake/Ignition/selftest_ignition_range.py` checks manifest coverage,
station fit, deferred sources, saved cast activation, missing captures, invalid
opportunities and replay without staging. The retired Explosive Knockback smoke
counter needs a measured release DLL identity and the existing no-emitter guard;
missing or mismatched identity and a planted emitter remain UNMEASURED. A real
Ignition smoke absence remains FAIL.

`selftest_stage_map_terrain.py::check_generation_timeout_recovers_only_a_confirmed_map`
checks a late map generation: the caller reads the exact tile before invoking the
idempotent finalizer. An absent tile stops setup. Map size is checked before any
emptying, and failed finalization never becomes a saved stage.

`selftest_stage_map_terrain.py::check_stage_leaves_a_tile_under_a_standing_storm`
checks the stage's tile: after generation the make reads the class of each game
condition on the new map from the live def. A tile under a lightning storm
(`RimWorld.GameCondition_Flashstorm`, which a mod's standing front registers again
at every load) is dropped, and the make takes a tile far off, at most eight tiles.
Conditions or a class that cannot be read stop the make with exit 2. Danger: each
strike leaves fire and filth, so the null run reads SITE and a scene can lose its
cast (DirectSun, ArchSmall, 2026-12-13, tile 90022: nine Filth_Ash in a 250-tick
null run). `check_make_records_the_proof_of_a_storm_free_tile` checks that the
stage record names the classes checked, and
**test_empty_stage_with_no_proof_of_a_storm_free_tile_is_not_reused** checks that
the range makes an empty stage again when its record lacks that proof.

`selftest_stage_map_terrain.py::check_stage_sky_is_settled_clear_before_the_empty`
checks the stage's sky: when it rains or snows on the new map, the make forces
Clear, runs the clock until the sky reads dry and 500 ticks more, takes its
weather lock off (the lock expires on the next tick), and only then empties the
map. A clear, dry sky costs no tick. Danger: the range forces Clear at the start
of its null run, and a mod answers the end of a rain once (ExplosiveGrowth
scatters `RM_Filth_RainPuddle`), so on a stage saved under rain the null run
reads SITE on the range's own act (DirectSun, ArchSmall, 2026-12-13, tile 24694:
seventeen puddles in the null window).

`check_large_empty_map_uses_complete_disjoint_chunks` checks the stage clear and
terrain paint on large ranges. The 464-square clear exceeded the bridge await;
each chunk uses the measured 100-square operation, without holes or overlaps.

The stage generator supplies the SDK's `_rimBridgeTimeoutMs=1800000` argument (over ten times the longest
measured generation): the 464-square range needed 150 seconds, beyond the SDK's one-minute default.
The live range make validates the longer operation. The hang guard still bounds
a generation that never returns. The SDK mechanism is defined in
[RimBridgeServer's annotated tool provider](https://github.com/pardeike/RimBridgeServer/blob/main/Source/AnnotatedExtensionCapabilityProvider.cs).

**test_loaded_mod_list_is_measured_and_invalidates_reuse** checks the actual loaded
package order before range reuse. For a visit or a diagnostic, an extra loaded mod makes the saved record stale; the
standing save itself is rebuilt for the list only when a mod the save records is not loaded (reason `mod_list`, Standing
saves). An unread list or a pending restart refuses; the gate requires the measured list in the record. The declared small list remains a source
input, and a joint rehearsal records the dependency-complete list it actually used.

**test_empty_fixture_reuse_requires_a_real_save_and_room** checks reuse of a
registered settlement base. An absent save, corrupt record or undersized base
requires a new map. Rehearsal still rebuilds the range, clears the base and stages
every bay after source changes; it need not generate another world tile. Scene
open retains the canonical-save refusal, and the driver checks actual dimensions
before clearing the loaded map.

**test_large_build_roof_calls_fit_and_unarmed_cleanup_preserves_errors** checks
roof setup on the full range and cleanup before quiet is armed. Roof calls fit
the tool's cell bound. An unarmed calm profile needs no leave call, so cleanup
cannot replace a setup fault with a second refusal.

**test_mech_cast_wait_is_measured_when_pen_pin_skips_it** in the Ignition adapter
checks a mech cast member. The pen tool selects animals and humanlikes. A skipped
cast member instead receives an ordered Wait with zero ticks advanced; its job
and saved position are read back before staging can complete.

**test_fast_rehearsal_clock_is_explicit_and_cannot_drive_a_visit** checks the
library's faster PLAY arms as rehearsal clocks. The record names the selected
speed. Rehearsal measures the instrument and writes no mod acceptance verdict;
a visit and each null interval retain Normal. The interface rejects an alternate
clock on a visit before loading the range.

**test_wsl_capture_metadata_is_written_beside_the_image** checks the write boundary
for a Windows picture path in a WSL run. Metadata lands beside the captured image,
rather than in a filename containing backslashes in the clone's working folder.

The site proof keeps its initial rehearsal save and its later clock-probe save
under separate names. **test_site_proof_save_is_isolated_and_checks_fire_result**
also checks that the initial rehearsal save is written once, so both reported
save hashes can still be checked against their files.

**test_long_scene_renews_pins_and_expired_pins_never_pass** checks active scene
calls past the original pin lease. The driver renews halfway through the actual
lease the bridge grants, retaining the pinned absolute tick, and also renews the
quiet profile without resetting needs. An already expired control refuses; a
new arm cannot hide the expiry. The session call and clock wrappers are restored
on exit. Rehearsal records the count of successful control renewals.

`selftest_stage_map_terrain.py::check_provision_clears_green_room_hazards_outside_colonists`
checks green-room quieting during stage setup. Non-colonist pawns are vanished.
Disjoint 100-square clears plus unfog remove Ancient Dangers outside the colonists'
box. Map 0 cannot then fire a `ThreatBig` auto-pause during a map 1 scene.

**test_reload_rearms_range_pins_and_quiet_profile_with_driver** and
**test_read_releases_only_staged_bay_pawns_from_wait** in
`src/RimMandrake/UtilityCreatures/selftest_utilitycreatures_range.py` check cast waiting and reload controls.
Staged casts wait under `jawa/pen_pin` across null intervals and other bays' runs.
Only the active bay is released for `read`. A mid-scene reload leaves `calm_profile`
before saving, then re-arms range pins and `calm_profile` with the open session's driver id.

## Modcheck chains on the range

Code: `src/RimMandrake/Utils/scene_modcheck.py`. Tests: `src/RimMandrake/Utils/selftest_scene_modcheck.py`.
A modcheck chain stages, acts and reads in one function. A chain that calls `START_MARK(t, sid)` where its staging
ends splits into the range's two halves without a rewrite. The stage half runs the chain live up to the mark and
records each bay write (`REPLAYED`) with its answer. The read half runs the chain again on the loaded range: before
the mark each bay write is answered from the record and never sent; every other call (reads, research, Mod Settings)
is live, because another bay's staging or the settings file changed them since. After the mark every call is live.

- **test_stage_records_bay_writes_and_stops_at_the_mark**: the stage half records the bay writes in order, at the
  chain's anchor, and sends nothing after the mark.
- **test_read_replays_bay_writes_and_sends_the_rest_live**: the read half sends no bay write that the stage made,
  sends research live, acts after the mark, and plays `wait_ticks` and `jawa/safe_advance` on the session clock.
- **test_diverged_replay_is_unmeasured_never_fail**: a read whose bay write differs from the record ends the run
  UNMEASURED.
- **test_refused_call_is_unmeasured_never_fail**: a call that the session refuses or breaks ends the component
  UNMEASURED, never FAIL.
- **test_stopped_clock_is_unmeasured**: a clock that stops short ends the component UNMEASURED.
- **test_recorded_advance_is_one_run_with_its_tracks**: `advance_recorded(ticks, probes)` plays the ticks in one
  `s.run` that records each named probe, and returns `advance`'s answer with the run's rows of those probes only; a
  run that stops short reads `success` false. Danger guarded: a watch that stops the clock each N ticks to read (a
  DirectSun herd watch was 167 runs of about 18 calls each, the game paused about 81% of the wall time).
- **test_spoiled_is_not_failed**: a run's FAIL decides it; a later UNMEASURED is `spoiled_by` that FAIL. A bar joins
  its deciding runs: any FAIL, else any UNMEASURED, else PASS.
- **test_save_then_load_in_a_scene_rearms_the_range**: a save then a load inside a chain leaves the quiet profile
  before the save and loads through the session, then re-arms the range pins and the quiet profile.
- **test_packed_sub_bays_do_not_overlap**: the sub-bays of a scene's runs never overlap and fit the scene's size.
- **test_staged_cast_is_confined_to_its_run** and **test_read_confines_its_run_and_sends_no_staged_confinement**:
  with `confine_to`, the run's allowed area (`RUN_AREA`) is painted to its sub-bay before its stage and before its
  read, and each player pawn that the chain spawns live is bound to it; a binding that does not read back ends the run
  UNMEASURED. On a shared range a free colonist otherwise takes another run's work.
- **test_read_closes_a_pausing_window_it_left_open**: after each read, every window that pauses the game and is not a
  debug window is closed and named in the read's `windows_closed`; an unread window list is named COULD NOT LOOK. A
  research-finished letter left open by one run stalled every later run of the range.

**test_long_stage_renews_pins** in `selftest_scene_range.py`: a stage that outlasts the pin lease renews the range pins
as a read does, and a stage whose pins expired refuses. A range of many bays (WreckedMachines, 2026-12-11) stages for
longer than one lease; without the renewal the next bay's interferer census read SITE.

**test_a_scenes_own_save_and_reload_is_not_an_expired_quiet_profile** in `selftest_scene_range.py`, with
**test_a_scene_save_marks_the_quiet_profile_down_until_its_reload_arms_it** in `selftest_scene_modcheck.py`: the adapter
takes the quiet profile down for a scene's own save, and its reload arms the pins and the profile again. For that
stretch the session carries the save's name (`range_quiet_down`). While the name is up the driver renews nothing; the
due renewal runs at the first call after the reload. A scene that ends with the name still up reads SITE, and a profile
that is down with no name up still reads `quiet profile expired`. Danger guarded: a renewal that fell due between the
save and the reload read the adapter's own leave as an expiry and threw the rehearsal away (DirectSun, ArchSmall,
2026-12-13: the camp's fourth save at 10:37:47, the fault 4 s later).

## Wrecked Machines adapter

Code: `src/RimMandrake/WreckedMachines/range_scenes.py`. Tests: `src/RimMandrake/WreckedMachines/selftest_wm_range.py`.
Each scene of the live plan is one bay; each run of the scene has its own square sub-bay with its chain's anchor at
the centre. A bar's reading joins the scene's runs that decide it (`test_table.json` `bars[].decides`). A run whose
start loads a save that the range does not make (a save of play, a save made before the mod) stages nothing and loads
that save in its read; the scene's restore puts the range back. A run that needs a mod list without a mod that the
range loads is not read here; its bars' evidence names the list. World maps that a run generates are dropped before
the next run.

- **test_scenes_and_bars_equal_the_live_plan_and_range_json**: the adapter, `range.json` and the live plan name the
  same scenes, runs and bars, and each bay's size is the adapter's packing.
- **test_every_run_is_a_chain_with_a_start_mark**: each run is a chain of `validation.py` that marks its start.
- **test_sub_bays_fit_the_bay_and_anchor_inside**: each sub-bay lies inside its bay, its anchor at the centre.
- **test_read_never_calls_stage_and_sends_no_staged_bay_write**: `read` never calls `stage`, every marked run
  recorded a bay write, and the read sends none of them; each bar of the scene has a reading.
- **test_world_map_runs_start_off_the_range_and_drop_only_their_maps**: a run that generates world maps places its
  start in its read; the placement runs start on the green room (their start counts this mod's things on the current
  map), and after each run the maps it made are dropped and the range map is current again.
- The stage resets research before the save (asserted in the read test): research is not the bay's, and a staged
  finish left a knowledge key of a project that Cherry Picker cut, which logged a load error on each restore.
- **test_other_list_run_is_not_read_here_and_says_where**: the run on another list is skipped in the stage and in
  the read, and its bars' evidence names the list.
- **test_each_run_works_in_its_own_sub_bay**: each run (but a run whose start is placed in its read) paints its
  sub-bay as the run's area in its stage and in its read, and binds each colonist it stages.
- **test_a_downed_pawn_is_named_not_cast**: a downed or dead pawn in a sub-bay is named in the run's `not_cast` and
  is not pinned.
- Chain staging in `validation.py`, tested here: **test_colonist_takes_the_work_of_its_scenes** (a staged colonist
  has Construction on, and Research on only as the run's researcher; a colonist unable to take the work stands aside
  drafted and another is made, at most `COLONIST_TRIES`, then the run is UNMEASURED);
  **test_take_apart_machines_stand_apart** (sc_no_handouts packs every machine by its footprint, none overlapping);
  **test_a_build_that_destroys_a_placed_thing_fails_the_staging**; **test_each_start_clears_the_study_records** (a
  start resets the study records through `jawa/study_record action=reset_all`, as it resets research: a finished
  project force-completes the study of what it requires).
- **test_every_staged_write_lies_in_its_sub_bay**: on a fake game with the twenty machine lines, every placing write of
  a staged run (build, spawn, floor, colonist) lies in the run's own sub-bay; the test names the runs it must see build.
- **test_research_letter_is_closed_only_when_the_project_finished**: a study run's wait closes the research-finished
  letter (the player's OK) only when the clock stopped with the project finished; any other stop stays UNMEASURED.
- Each bar's evidence names the pausing windows that its runs left open (`windows_closed_after`).

## Direct Sun adapter

Code: `src/RimMandrake/CreatureBehaviors/direct_sun_range_scenes.py`; the chains are in
`src/RimMandrake/CreatureBehaviors/live_direct_sun_scenes.py`. Tests: `src/RimMandrake/CreatureBehaviors/selftest_direct_sun_range.py`;
the chains run on the toy world of `src/RimMandrake/CreatureBehaviors/selftest_live_direct_sun_scenes.py`.
Every run of Direct Sun places its start in its read: each run makes its own map on a world tile chosen for its sun's
elevation (the bars read how heat and shade change with E), and a saved range is one map with one E. A scene's bay is a
token square; the range gives these runs the session, the quiet profile, the null intervals and the restore. The three
checks that ran as scripts (`live_direct_sun_angle.py` still_sun_row and air_heat_row, `live_tree_crowns.py`) run here as
chains of the same reads; the test table's script commands still run them outside the range.
Offline simulation: yes for the plan match, the tile guard, the plant and the read order; no for any Direct Sun reading.

- **test_scenes_and_bars_equal_the_live_plan_and_range_json**: the adapter, `range.json`, the live plan and the test
  table's live checks name the same scenes, runs and bars.
- **test_every_run_is_a_registered_chain_that_never_marks**: each run is a chain of the scenes file, and no chain marks a
  start (a mark would replay a staging that the range never saved).
- **test_stage_places_nothing** and **test_read_never_calls_stage_and_keeps_the_range_tiles**: the stage makes no call;
  each run reads with `S.KEEP_TILES` set to the tiles of the maps loaded before it, and after it the maps it made are
  dropped and the range map is current.
- **test_a_run_never_takes_or_drops_a_kept_tile**: a run's tile search never picks, and its map drop never drops, the
  range's map or the green room. Danger: a run on the range's tile drops the saved range under the other scenes.
- **test_plant_turns_its_row_off_for_its_run_only_and_names_it** and **test_keep_tree_plant_and_bad_words**:
  `DIRECTSUN_PLANT="<run>:<settings row>"` turns that row off for that run only, puts it back, and names the plant in the
  evidence of each bar that the run decides; a word that is not `<run>:<row>` is refused. Danger: a planted reading
  taken for the real build, or a plant that silently did not happen shown as the FAIL side of a both-ways pair.

## Ordered permission and saved-range acceptance

Game permission and evidence acceptance answer different questions. `report_cards.live_gate`
authorizes rehearsal after the mod reads BUILT, the Offline build and Blind challenge
cards are complete, and the dense live plan is landed. A rehearsal cannot precede that
permission. A production visit additionally needs `range_live.read_gate` to read the
current COMPLETE saved range, including every planned scene/bar. The same saved-range
requirement applies when `maturation.py live-row` records an early PASS row.
Authorized non-pass runs remain recordable when their rehearsal leaves the range
incomplete. A failed rehearsal records its failure without creating acceptance evidence.

Code: `report_cards.py` (`live_gate`, `acceptance_gate`), `range_live.py` and
`maturation.py` (`live-row`). Tests: `src/RimMandrake/Utils/selftest_live_range_order.py`.
Offline simulation: yes; planted cards and range records prove call ordering without
a bridge or a game. The planted records do not certify a saved RimWorld scene.

- **test_game_permission_does_not_require_a_rehearsal**: BUILT, completed cards (the
  Offline build card includes the offline stage check, `../2026-12-13-offline-stage-check/boundary.md`) and
  a landed plan authorize the game even when no range has yet been rehearsed. Missing
  build/card/plan evidence still refuses. Danger: requiring game-produced evidence
  before granting game permission creates an unresolvable ordering cycle.
- **test_rehearsal_obeys_game_permission_before_bridge**: a refused or unread game
  gate stops rehearsal and its diagnostic fire probe before reading the running
  mod list, opening the bridge or staging. Danger: a rehearsal otherwise uses the game beside an unfinished build.
- **test_visit_requires_current_complete_saved_range**: authorization alone does not
  permit a visit. The saved-range reader must report OK before any game read, even
  when local reuse keys would appear current. UNRUN, incomplete, stale, mismatched
  scene/bar and unread records refuse with their repair path. Danger: replaying an
  incomplete or wrong saved scene gives an acceptance result for untested inputs.
- **test_early_rows_wait_for_complete_saved_range**: the default PASS `live-row` gate
  requires authorization and the current COMPLETE saved range. A refused saved range
  writes no early acceptance row. Danger: rehearsal permission could otherwise be
  mistaken for acceptance evidence. Existing Stage 6 row identity and outcome checks
  and the opened-visit rule are unchanged.
- **test_authorized_nonpass_rows_record_with_incomplete_range**: authorized FAIL
  and UNMEASURED rows append their actual outcome and build identity without reading
  saved-range acceptance. Danger: requiring a complete range would erase evidence of
  apparatus failures that prevent rehearsal completion.
- **test_every_row_verdict_requires_readable_game_authorization**: closed or unread
  authorization refuses every verdict before saved-range acceptance or row writing.
  Danger: allowing failure records must not authorize premature game use.
- **test_mixed_case_pass_still_requires_complete_saved_range**: case-insensitive
  PASS keeps the complete-range requirement. Danger: lowercase text could otherwise
  bypass an acceptance guard while the row validator still recognizes PASS.

## Scene gates and saved cast (2026-12-14)

Accepts: complete or incomplete rehearsal records, explicit scene selections, and the original map identities.
Offline simulation: yes; recorded null cuts and scripted drivers decide attribution, freshness and generator calls.
Evidence: `design/RimMandrake/leaningscrub_rehearsal_study_2026-12-14.md`: r50 dirtied map 2 and r51b map 3.
Evidence against: eight of 66 roots crossed scenes; a passing scene gate does not prove absence of such coupling.

## PROMISES

- **test_recorded_nulls_gate_only_the_owning_scene**: r50 refuses home_routes_expedition, r51b refuses vine_rooms,
  and six other scenes remain FIXTURE_READY. r49 game-wide errors, unlocated faults and map 0 refuse all scenes.
  Shared-map faults belong to the bay containing their position; outside or ambiguous positions refuse all.
- **test_scene_fingerprints_follow_imports**: a scene module or its repository imports stale only its readers;
  shared range code stales every scene. The global fingerprint remains available for whole-range acceptance.
- **test_scene_rehearsal_stages_only_selected_maps**: --scene builds, stages and saves only that scene's maps;
  the diagnostic record does not replace the production rehearsal.
- **test_saved_cast_rehearsal_calls_no_generators**: a current saved cast is loaded and rebound without staging
  or pawn/animal generation. New casts are healed, apparel locked, wildlife cleared on every range map before
  saving; records say whether staging generated a cast. A stale cast requires a new fixture.

Life cycles: build and stage once, settle the cast, save, load and read; a later current rehearsal loads the saved
cast. A selected visit checks every recorded null for effects on its scenes before acting and after each reload.
Does not survive: lost maps, unavailable save bytes on the game host, or an unread census; those refuse.

## Standing saves (2026-12-14)

The user's order of 2026-12-14, 3:25 PM PST, in part: "Maps should ONLY be modified after creation when there's a
reason to do so: a detected failure requires regeneration, new content has been added that would affect placement,
etc. Adding new stations doesn't replace a savegame, it adds the new content to the existing save."

Code: `src/RimMandrake/Utils/range_saves.py` (the closed list, the manifest, `saves`, `adopt`, `copy`, `scan`, `reason`),
`src/RimMandrake/Utils/save_scan.py` (the quiet scan), `scene_range.py` (`standing`, `stable_layout`,
`restaged_bays`, `prepare`, `rehearse`), `range_live.py` (`bay_fingerprints`, `standing_reason`, `main`, the driver's
`clear_bay` and `add_bay`), `src/RimMandrake/rimflow/report_cards.py` (`live_gate`).
Tests: `src/RimMandrake/Utils/selftest_range_saves.py`; `selftest_scene_range.py`
(test_the_save_stands_through_code_def_and_plan_changes); `src/RimMandrake/rimflow/selftest_live_plan_gate.py`
(t_a_fast_add_row_waits_only_for_the_plan).
Offline simulation: yes for the closed list, the stable layout, the bay restage order, the manifest, the gate and the
scan of a save file (the scan reads the saved bytes, with no game); no for a load, a null run, a bay clear or a stage,
which the fake driver only orders.

The manifest `design/concepts/<Mod>/version/range_saves.json` is the one record of which saves stand for a mod: save
name, path, game and machine that made it, build (the clone's commit), bays (name, place name, landmark, rect, the save
revision that last staged it), made, last null, last scan, copies, and one change per change (revision, reason,
evidence, what, who, at). A rehearsal record is the record of one run: an UNRUN or broken run never takes the save. The
full record of the run that made the standing save is kept beside the run records (`scratch/scene_ranges/<Mod>/
standing.json` on the game's machine), and the next rehearsal starts from it.

The closed list (`range_saves.REASONS`): `load_failed` (the save fails to load or logs a load error), `interferer` (its
null run or quiet scan names an interferer), `placement` (a change moves the place of a bay that exists, named, or a new
bay has no room on the saved map), `mod_list` (a mod the save records is not loaded). Nothing else rebuilds a standing
save: not a fingerprint, a def census, the plan, a scene's code, the shared harness or an offline stage check fault.

- **test_rebuild_only_for_a_reason_of_the_closed_list**: `rebuild_reason` returns a reason of the list or None, and every
  other fact is None; a change record names a reason of the list or a change (`first_make`, `adopted`, `bay_added`,
  `bay_restaged`) and nothing else.
- **test_a_standing_save_that_fails_to_load_or_reads_dirty_names_its_reason**: a load that raises stops the run with
  `SITE: load_failed:`, a dirty null on the loaded save with `SITE: interferer:`; `record_rehearsal` writes that reason
  as `pending` on the save, and the next rehearsal rebuilds and records the reason.
- **test_a_changed_scene_restages_only_its_own_bay**: a scene whose bay fingerprint changed (its range.json row, module,
  scene inputs and their imports outside `Utils` and `bridgetools`) has its bay emptied inside the wall and staged again
  into the loaded save; every other bay keeps its saved cast and revision. A change of the shared harness stages no bay.
  A bay that owns auxiliary maps is not restaged in place (not built): its saved cast is kept and the run records a
  HARNESS fault.
- **test_a_new_scene_is_placed_beside_the_saved_bays**: a new scene's bay is put in free room beside the saved bays,
  firebreaks kept, and its wall built into the loaded save; no saved bay moves. A saved bay whose size, map or firebreak
  changed, or a new bay with no room, is `placement`, naming the bay. A legacy record without bay rects takes today's
  packing of its staged scenes as their places.
- **test_each_change_writes_a_record**: first make, restage, added bay and rebuild each append a change with evidence,
  what, who and time; a dirty null before the save makes no standing save.
- **test_manifest_lists_bays_with_place_and_landmark** and **test_adopt_records_a_sitting_save_and_keeps_it_for_people**:
  a save made outside the range (a sitting's keeper save) is adopted with its hash, game, bays and change.
- **test_every_adopt_keeps_the_committed_gzip_in_the_mod_folder_by_default**: every adopt (`adopt` and `adopt-sitting`)
  keeps a gzip in `<version>/range_saves/` when it is under 50 MB (danger: GitHub refuses large blobs, and each stays in
  every clone); a gzip at the limit is not written and `durable_note` says why. His words of 2026-12-21 (1:07 PM PST):
  "You're keeping all these prepared savegames with the mods themselves so that if we return to them we start from
  here, right?" A save adopted again with the same bytes and no copy gets its copy then.
- **test_copy_writes_the_committed_gzip_of_a_save_that_lacks_it**: `copy <Mod>` writes the committed gzip of each
  standing save that lacks it (a save on Archmagi is fetched over ssh and checked against its hash first), and keeps
  each standing save in two places on Archmagi and records both: the mod's durable home
  (`rmpaths.rm_str('range_saves', <Mod>)` read on Archmagi, outside every clone) and ArchBig's saves folder, where the
  user loads it. A different file of the same name in ArchBig's folder is never overwritten: the copy is named
  `<save>_STANDING`. Each copy is read back and its sha256 must equal the manifest's, or the copy raises.
  A save marked pending is not copied: it waits for its rebuild. `adopt --native <path>` records the save's path on
  its own game's machine when `--file` is a local copy, and `scan <Mod> --save <S> --file <copy> --record` scans that
  copy and records against the manifest row (the hash must match).
- **test_copy_skips_a_save_of_archmagi_whose_file_no_longer_matches_and_places_nothing**: before `copy <Mod>` places
  a save of Archmagi anywhere, it reads the source file's sha256 there; a missing or rewritten file is SKIPPED with its
  hash, and no copy is made under the standing name (seen 2026-12-21: RM_Range_DirectSun was rewritten on ArchSmall).
- `adopt-sitting <Mod> --game <Game> --why "<the staging run>"` adopts every START save that a sitting staged for the
  mod in that game's saves folder (`SITTING_<Mod>_*.rws`, not `_AFTER`), with its scene (the name after `__`, or
  from `_sc_`) as its bay, and records a quiet scan of each; a save with an interferer is marked pending at once.
  Test: `selftest_range_saves.py::test_adopt_sitting_takes_each_start_save_with_its_scene_and_records_its_scan`.
- `restage <Mod> --file <rws> --game <Game> --evidence "<how it was staged again>"` records a pending save staged again
  under its own name: the pending reason of the closed list becomes the change (with its evidence and the new), the row
  takes the new bytes and the next revision, the pending mark is lifted, and the new quiet scan alone decides whether it
  stands (an interferer marks it pending again). It refuses a save with no pending reason, a missing file, and a file
  with the bytes on record. Test: `selftest_range_saves.py::test_restage_rebuilds_a_pending_sitting_save_for_its_reason_and_scans_it_again`.
- **test_a_bay_declares_its_own_cast_inside_its_rect**: a scene save holds its scene's own cast (the fire its blast lit,
  the enemy or creatures it stages). A bay may declare a cast, a list of {klass, why}. The quiet scan holds a finding of
  a declared class inside that bay's rect: the finding is counted, names the declaration, and is no interferer. The same
  class outside the rect, another class, a declaration with no why, or a bay with no rect excuses nothing.
- **test_cast_declares_a_bays_own_cast_on_the_bytes_on_record_and_scans_again**: `range_saves.py cast <Mod> --save
  --file --rect x,z,w,h --cast klass=why... --evidence` writes the rect and cast into the save's bay. It records the change
  under the pending reason, then scans the bytes on record again, and that scan alone decides whether the save stands. It
  refuses other bytes, a class outside fire, hostile, downed, manhunter, predator and wild_animal, a cast with no why, and
  a save of several bays with no `--bay`.
- **test_saves_lists_every_mod_under_development**: `python3 src/RimMandrake/Utils/range_saves.py saves` prints each mod
  under development (a live plan and a stage record that does not read passed) with its saves, or NONE and the REPAIR
  that makes one.
- **test_gate_refuses_a_mod_under_development_with_no_standing_save**: `report_cards.live_gate` (and
  `report_cards.py live-gate`) refuses a live scene read of such a mod with that REPAIR. `range_live.py rehearse` (it
  makes the save) and `plant-fire` (it probes the range) pass `makes_save`. A mod whose every save has a pending reason
  is refused with the rehearse that rebuilds it.
- **test_main_keeps_the_standing_save**: `range_live.py rehearse` loads the standing save after a fingerprint, def and
  list change; copies it to another game of the same machine; refuses bytes that differ from the record (a change with
  no record) before opening the game, with `--rebuild <reason> --evidence "<seen>"` as the REPAIR; rebuilds for
  `mod_list`, for a reason a person gives, and for a pending reason.
- **test_quiet_scan_counts_each_class_with_a_place** and **test_a_save_that_cannot_be_read_could_not_look**: the scan
  counts hostile, raid (a hostile lord), manhunter, predator, wild animal, fire, downed, needs (food under the hungry
  line, rest under the tired line or recreation at zero within the horizon, one game day by default), mood (under the
  minor break line), weather, game condition, pending incident, storyteller and pinned cast (a pawn under a Wait of at
  least a game day: the range's pen pin holds a staged pawn so, and it is no wild animal or hostile of the map), each finding with its place (the bay, or
  the map cell and the nearest bay) and the mitigation our skills name. Needs, mood, weather, the incident queue, the
  storyteller and the pinned cast are counted as held: the quiet profile the range arms on every load holds them, so they are no
  interferer for a range; a sitting that runs the clock with no quiet profile meets them. An unreadable file is COULD
  NOT LOOK, never zero. The rates are RimWorld 1.7's (`Need_Food.BaseFoodFallPerTick`, `Need_Rest.BaseRestFallPerTick`,
  `JoyTunings.BaseFallPerInterval`); predators come from the def XML of the game and its mods, inheritance resolved.

The nine faults that refused the UtilityCreatures control run on 2026-12-14 (`control_rerun_utilitycreatures_2026-12-14.md`,
the offline stage check of `UtilityCreatures/validation.py`): none is a reason of the closed list. `cast_random`
(validation.py:151, a pawn spawned by kind with no fixed cast, so its backstory, traits and age are drawn at random) is a reason to keep a save, not to make one again: a standing save fixes the
draw. `tool_arg_unknown` (:486, `rimworld/screenshot_cell_rect` given `outputDirectory`, which it does not take) is a real
fault of the capture code: it costs a picture, and it does not touch a save that stands. The seven `def_cut_literal` faults (birch, poplar and pine, cut by the ship Cherry Picker list) are a real
fault of the scene's test list; a save that holds those trees and loads with no error stands. So the offline stage check
holds staging, and none of the nine refuses a standing save.

Life cycle: the first rehearsal builds and saves; each later rehearsal loads the standing save, stages only new and
changed bays, saves again and bumps the revision; a reason of the closed list (seen by a run, a scan or a person) makes
the next rehearsal rebuild. Does not survive: a save whose bytes differ from its record (refused until a person names a
reason or puts it back), and a save on the other machine (rehearse there).
