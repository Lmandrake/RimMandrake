# Quiet ranges and scene rehearsals, version 0.1.0

Item: RIMMANDRAKE_BUILD_QUIET_TEST_MAPS_SAVED_AFTER_REHEARSAL.
Design: ../2026-12-10-lean-live-visits/design.md, Parts A and B.
Code: `src/RimMandrake/Utils/scene_range.py`, `src/RimMandrake/Utils/range_live.py`,
`src/RimMandrake/Utils/prove_quiet_range.py`, `src/RimMandrake/Utils/stage_map.py` and
`src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchRangeTools.cs`.
Gate: `src/RimMandrake/rimflow/report_cards.py`.
Tests: `src/RimMandrake/Utils/selftest_scene_range.py`.

Offline simulation: yes for the layout, null comparison, fingerprints and record reader;
no for a real save, the null interval or scene staging. A fake driver proves the Python
protocol, never an observation of RimWorld.

## Promises

- **test_null_names_interferers**: a clean, complete census passes. Fire, hostile,
  downed pawn, new thing, error and weather changes fail with the interferer named,
  including a fire present before the interval. Missing readings never pass.
- **test_fire_bays_are_separated**: bays have a stone wall and nonflammable floor;
  fire, smoke and explosion bays stand apart with a firebreak. Quiet bays cluster.
- **test_fingerprint_changes**: mod-list, def, scene code, plan or layout changes
  invalidate the range. The rebuild happens before loading the old save.
- **test_rehearsal_records_each_bar**: every scene stages and runs, records each bar
  separately and records its wall time; rehearsal makes no acceptance verdict.
  Missing readings prevent a complete record. The staged range is saved before acts
  and restored afterwards, so a visit has no staging act to repeat.
- **test_failed_null_never_runs_scene**: a dirty null interval prevents scene acts
  and prevents a successful range record. Every load gets a new null interval.
- **test_gate_requires_current_saved_rehearsals**: live-gate opens only when every
  scenario has a complete rehearsal on the current saved range. UNRUN names its
  exact command and never opens the gate. Unreadable records never open the gate.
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
  The gate reads the newer of this machine's record and that summary. The save's hash is
  checked where the save is; on the other machine, the visit checks it before loading.

Additional regression tests: **test_report_cards_reads_rehearsal** exercises the
actual report-card entry point; **test_saved_range_is_not_staged_again** checks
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

No feature switch: the live-gate reader is active. Revert the implementation commit
if the reader wrongly holds a complete rehearsal. Never replace UNRUN with SUCCESS.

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
- **test_settings_read_uses_saved_state_and_localizes_all_off_error**: a failing
  setting observation affects that setting's bar and preserves the other readings.

**test_visit_uses_saved_stages_only** in the range selftest checks the visit path.
`range_live.py visit <Mod> --game <game> [--scene <scenario>]` reads the saved bays
only after live-gate opens. A stale range returns the rehearsal command.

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

`check_large_empty_map_uses_complete_disjoint_chunks` checks the stage clear and
terrain paint on large ranges. The 464-square clear exceeded the bridge await;
each chunk uses the measured 100-square operation, without holes or overlaps.

The stage generator supplies the SDK's `_rimBridgeTimeoutMs=600000` argument:
the 464-square range needed 150 seconds, beyond the SDK's one-minute default.
The live range make validates the longer operation. The hang guard still bounds
a generation that never returns. The SDK mechanism is defined in
[RimBridgeServer's annotated tool provider](https://github.com/pardeike/RimBridgeServer/blob/main/Source/AnnotatedExtensionCapabilityProvider.cs).

**test_loaded_mod_list_is_measured_and_invalidates_reuse** checks the actual loaded
package order before range reuse. An extra loaded mod rebuilds the range before
loading the previous save. An unread list or a pending restart refuses; the gate
requires the measured list in the record. The declared small list remains a source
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
checks green-room quieting during stage setup: non-colonist pawns are vanished and
disjoint 100-square clears plus unfog remove Ancient Dangers outside the colonists'
box so map 0 cannot fire a `ThreatBig` auto-pause during a map 1 scene.

**test_reload_rearms_range_pins_and_quiet_profile_with_driver** and
**test_read_releases_only_staged_bay_pawns_from_wait** in
`src/RimMandrake/UtilityCreatures/selftest_utilitycreatures_range.py` check that
staged bay casts wait under `jawa/pen_pin` across null intervals and other bays'
runs, only the active bay is released for `read`, and a mid-scene reload leaves
`calm_profile` before saving and re-arms both range pins and `calm_profile` with
the open session's driver id.
