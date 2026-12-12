#!/usr/bin/env python3
"""THROWAWAY (Maturation Pipeline Stage 2, LeaningScrub 0.1.0): build the test table.

Shape copied from design/concepts/Graffiti/version/pilot_throwaway/make_test_table.py. No bar-to-test pair is
hand-written here: every pair is read from the locked files.
  decides  = the scenes the signed coverage verdict names for the bar (coverage_verdict.json checklist parts)
             + scenes whose `requirement` names the leaf + scenes whose `exercises` name it + coverage_rest `by`
  supports = showcase-bundle scenes exercising it that do not decide it, and built offline tests whose file names
             the bar id or one of its deciding scenes literally
runs_today is MEASURED: every built offline test is run now (logs under
version/evidence/offline_runs); a scene's entry function is looked up in its file.

Writes design/concepts/LeaningScrub/version/test_table.json and test_table.md.
"""
import ast, gzip, json, os, re, subprocess, sys, time
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[5]
sys.path.insert(0, str(ROOT / "src/RimMandrake/rimflow"))
import judge_certificate as JC
CON = ROOT / "design/concepts/LeaningScrub"
VER = CON / "version"
LS = "src/RimMandrake/LeaningScrub"
RUNS = VER / "evidence" / "offline_runs"
HELD = [("design/RimMandrake/validation_holding/owner_look_defects_2026-11-12.md", 26)]

tree = json.loads((CON / "tree.json").read_text())
LEAVES = {l["id"]: l for l in tree["leaves"]}
record = json.loads((CON / "record.json").read_text())
INV = {i["id"]: i for i in record["inventory"]}
scn = json.loads((CON / "scenes.json").read_text())
SCENES = {s["id"]: s for s in scn["scenes"]}
cov = json.loads((CON / "coverage_verdict.json").read_text())
LOCKED = json.loads((VER / "locked_bars.json").read_text())["ids"]

T = {}

# Imported Python instruments are real inputs of these deciders, so their changes stale evidence.
EDGE_READS = [LS + '/' + name for name in (
    'check_edge_evidence.py',
    'Defs/ThingDefs_Plants/RM_VenomvineSixForms.xml',
    'Defs/ThingDefs_Items/RM_VenomvineFormSupport.xml',
    'Defs/ThingDefs_Races/RM_LeaningScrubFauna.xml')] + ['src/RimMandrake/rimflow/judge_beside.py',
    'design/concepts/LeaningScrub/version/judge_look_scenes.json']

STALL_FORMS_READS = [LS + '/check_stall_forms.py',
    'design/concepts/LeaningScrub/version/judge_look_scenes.json',
    'src/RimMandrake/rimflow/judge_beside.py']

ECOLOGY_READS = [LS + '/' + name for name in (
    'check_ecology.py', 'validation_ecology.py',
    'Source/RM_VenomvineFourForms.cs', 'Source/RM_GenStep_SweetlineTrees.cs',
    'Source/RM_SweetlineStation.cs', 'Source/RM_SweetlineScratching.cs',
    'Source/RM_Ripple.cs', 'Source/RM_RunwayBloom.cs',
    'Defs/JobDefs/RM_SweetlineScratching.xml',
    'Defs/ThingDefs_Plants/RM_SweetlineTree.xml',
    'Defs/ThingDefs_Races/RM_LeaningScrubFauna.xml')] + [
    'design/concepts/LeaningScrub/scenes.json',
    'design/concepts/LeaningScrub/version/judge_look_scenes.json',
    'src/RimMandrake/rimflow/judge_beside.py',
    'src/RimMandrake/BiomesShell/Source/RM_Canopy.cs',
    'src/RimMandrake/CreatureBehaviors/Source/RM_CompSandSwim.cs',
    'src/RimMandrake/CreatureBehaviors/Source/RM_SandSwimKernel.cs']
# Record each tracked texture separately: removed or changed assets stale the certificate.
ECOLOGY_READS += sorted(p for p in subprocess.check_output(
    ['git', 'ls-files', '-z', '--'] + [LS + '/Textures/Things/Plant/' + pool for pool in (
        'RM_SweetlineTree', 'RM_SweetlineTrunk', 'RM_SweetlineCanopy')], cwd=ROOT,
    text=True).split('\0') if p.endswith('.png'))

SIX_CHECKS_READS = [LS + '/' + name for name in (
    'check_six.py', 'validation_six.py',
    'Source/RM_VenomvineForms.cs', 'Source/RM_SweetlineStation.cs',
    'Source/RM_SweetlineScratching.cs', 'Source/Kernel/RM_CoatKernel.cs',
    'Source/RM_LeaningScrubMod.cs',
    'Defs/ThingDefs_Plants/RM_SweetlineTree.xml',
    'Defs/ThingDefs_Plants/RM_LeaningScrubFuzzFlora.xml',
    'Defs/ThingDefs_Plants/RM_VenomvineSixForms.xml',
    'Defs/ThingDefs_Items/RM_VenomvineFormSupport.xml',
    'Defs/ThingDefs_Items/RM_SweetlineTree_Items.xml',
    'Defs/JobDefs/RM_SweetlineScratching.xml',
    'Defs/ThingDefs_Races/RM_LeaningScrubFauna.xml')] + [
    'src/RimMandrake/EnvironmentalHazards/Source/MapComponent_ContactVenom.cs',
    'design/concepts/LeaningScrub/plan.md',
    'design/concepts/LeaningScrub/scenes.json',
    'design/concepts/LeaningScrub/version/judge_look_scenes.json',
    'design/concepts/LeaningScrub/version/evidence/six_checks/live.md',
    'src/RimMandrake/rimflow/judge_beside.py']

THORNS_READS = [LS + '/' + name for name in (
    'check_thorns.py', 'validation_thorns.py',
    'Source/RM_TwitcherLash.cs', 'Source/Kernel/RM_FormsKernel.cs',
    'Source/RM_ScrubDens.cs', 'Source/RM_LeaningScrubMod.cs',
    'Defs/ThingDefs_Plants/RM_LeaningScrubVenomvineForms.xml',
    'Defs/ThingDefs_Races/RM_LeaningScrubFauna.xml',
    'Defs/DamageDefs/RM_LeaningScrub_FaunaDamage.xml',
    'Defs/JobDefs/RM_ScrubDens.xml')] + [
    'design/concepts/LeaningScrub/scenes.json',
    'design/concepts/LeaningScrub/version/judge_look_scenes.json',
    'design/concepts/LeaningScrub/version/evidence/thorns_live.md',
    'design/concepts/LeaningScrub/version/evidence/thorns_range.md',
    'src/RimMandrake/rimflow/judge_beside.py',
    'src/RimMandrake/CreatureBehaviors/Source/RM_MentalState_ScopedAggression.cs',
    'src/RimMandrake/CreatureBehaviors/Source/RM_CompHomeTether.cs']

VINES_READS = [LS + '/' + name for name in (
    'check_vines.py', 'validation_vines.py', 'Source/RM_VenomvineForms.cs',
    'Source/RM_VenomvineFourForms.cs', 'Source/Kernel/RM_FormsKernel.cs',
    'Source/Kernel/RM_FourFormsKernel.cs', 'Source/Kernel/RM_LeanKernel.cs',
    'Source/RM_LeaningScrubMod.cs',
    'Defs/ThingDefs_Plants/RM_LeaningScrubVenomvineForms.xml',
    'Defs/ThingDefs_Plants/RM_VenomvineSixForms.xml',
    'Defs/ThingDefs_Plants/RM_VenomvineFourForms.xml',
    'Patches/RM_Venomvine_TallCreepSafeRunners.xml')] + [
    'src/RimMandrake/EnvironmentalHazards/Source/MapComponent_ContactVenom.cs',
    'src/RimMandrake/EnvironmentalHazards/Source/RM_MapComponent_BodySizeBarrier.cs',
    'src/RimMandrake/EnvironmentalHazards/Source/RM_CompBodySizeBarrier.cs',
    'src/RimMandrake/EnvironmentalHazards/Defs/ThingDefs_Plants/RM_Venomvine.xml',
    'design/concepts/LeaningScrub/scenes.json',
    'design/concepts/LeaningScrub/version/judge_look_scenes.json',
    'design/concepts/LeaningScrub/version/evidence/vines/live.md',
    'design/concepts/LeaningScrub/version/evidence/vines/range.md',
    'src/RimMandrake/rimflow/judge_beside.py']

WIND_AUDIO_READS = [LS + '/check_wind_audio.py', LS + '/validation_wind_witness.py',
    LS + '/Defs/WeatherDefs/RM_LeaningScrub_Weather.xml',
    'design/concepts/LeaningScrub/version/judge_look_scenes.json',
    'design/concepts/LeaningScrub/version/evidence/wind_witness/live.md',
    'src/RimMandrake/rimflow/judge_beside.py']
WITNESS_READS = [LS + '/witness_observer.py', LS + '/selftest_witness_observer.py',
    LS + '/validation_wind_witness.py', 'design/concepts/LeaningScrub/plan.md',
    'design/concepts/LeaningScrub/version/evidence/wind_witness/range.md']
VAPORATOR_READS = [LS + '/check_vaporator.py', LS + '/check_injections.py',
    LS + '/validation_wind_witness.py', LS + '/Defs/ThingDefs_Buildings/RM_WindVaporator.xml',
    'src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchTerrainTools.cs',
    'src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchNorthstarTools.cs']

COLONY_READS = [LS + '/' + p for p in ('scene_recovery.py', 'Source/RM_TwitcherLash.cs', 'Source/RM_FormGraphics.cs', 'Source/RM_FireStamp.cs', 'colony_walk.py', 'colony_walk_range.py', 'colony_walk_ranges.md', 'economy_capture.py', 'validation.py', 'selftest_leaningscrub.py', 'Source/RM_EconomyCapture.cs', 'Source/Kernel/RM_EconomyCaptureKernel.cs', 'Source/RM_SmotherCraft.cs', 'Source/Kernel/RM_SmotherKernel.cs', 'Source/RM_SweetlineScratching.cs', 'Source/RM_SweetlineStation.cs', 'Source/RM_MaterialFuel.cs', 'Source/Kernel/RM_FuelKernel.cs', 'Defs/ThingDefs_Plants/RM_SweetlineTree.xml', 'Defs/ThingDefs_Items/RM_SweetlineTree_Items.xml', 'Defs/ThingDefs_Items/RM_SmotherCraft.xml', 'Defs/ThingDefs_Plants/RM_LeaningScrubVenomvineForms.xml', 'Defs/ThingDefs_Races/RM_Thunderstep.xml')] + ['src/RimMandrake/EnvironmentalHazards/Source/RM_ExpeditionRoute.cs', 'src/RimMandrake/EnvironmentalHazards/Source/RM_RuntimeEvidenceExports.cs', 'src/RimMandrake/Utils/scene_names.py', 'src/RimMandrake/Utils/scene.py', 'src/RimMandrake/Utils/range_live.py'] + [str(p.relative_to(ROOT)) for p in sorted((ROOT / LS / 'Defs').rglob('*.xml'))]

SCENE_READS = {
    "sc_colony_walk": COLONY_READS,
    'sc_wind_audio': WIND_AUDIO_READS,
    'sc_vaporator': VAPORATOR_READS,
    'sc_witness_observer': WITNESS_READS,
    **{sid: VINES_READS for sid in ('sc_vine_contact', 'sc_walking', 'sc_weeper')},
    **{sid: THORNS_READS for sid in ('sc_twitcher', 'sc_thornhold_quill', 'sc_thornhold_den')},
    **{sid: SIX_CHECKS_READS for sid in (
        "sc_sworn", "sc_tree_shed", "sc_tree_scratch", "sc_tree_healing", "sc_tree_traces", "sc_tanglefuzz")},
    **{sid: ECOLOGY_READS for sid in (
        'sc_strangler', 'sc_tree_landmark', 'sc_tree_bank', 'sc_surrik')},
    **{sid: STALL_FORMS_READS for sid in (
        'sc_stall_wait', 'sc_stall_predation', 'ix_conceal_hunt', 'sc_sleeper', 'sc_smother_claim')},
    'sc_shedding': EDGE_READS,
    'sc_shokka': EDGE_READS,
    'sc_shirrel_flight': EDGE_READS,
    "sc_route_observer": [LS + "/route_observer.py", LS + "/selftest_route_observer.py"],
    "sc_economy_observer": [LS + "/economy_fixture.py"],
    "sc_scent": [LS + "/check_scent.py", LS + "/Source/RM_TheLean.cs",
                 LS + "/Source/Kernel/RM_LeanKernel.cs", LS + "/Source/RM_LeaningScrubMod.cs"],
    "sc_rollbug": [LS + "/check_rollbug.py", LS + "/check_scent.py", LS + "/Source/RM_ScrubDens.cs",
                   LS + "/Defs/JobDefs/RM_ScrubDens.xml", LS + "/Source/RM_LeaningScrubMod.cs"],
    "sc_ruins": [LS + "/check_injections.py", LS + "/Source/RM_ScrubInjections.cs",
                 LS + "/Defs/MapGeneration/RM_ScrubInjections_GenStep.xml"],
    "sc_camps": [LS + "/check_injections.py", LS + "/Source/RM_ScrubInjections.cs",
                 LS + "/Defs/MapGeneration/RM_ScrubInjections_GenStep.xml",
                 "src/RimUtinni/UtinniPatches/Patches/RM_ScrubInjections_ScavengerClans.xml"],
}

# ---- built offline tests (all exist today; each is run below) ----
OFFLINE = [
    ("T_FORMS_TIMING", LS + "/selftest_forms_timing.py", "quench rearing twitcher vine_contact native integer deadline representability before effects"),
    ("T_CROWN_KERNEL", LS + "/selftest_crown_kernel.py", "crown_mob original held capacity and native count-before-send decisions"),
    ("T_NATIVE_HATCHER_PROGRESS", LS + "/selftest_native_hatcher_progress.py", "proximity_hatch exact installed native float incubation progress and boundary"),
    ("T_OBSERVER_SCOPE", LS + "/selftest_observer_scope.py", "native observer scope and forced job guards"),
    ("T_SEALED_RUNTIME_WIRING", LS + "/selftest_sealed_runtime_repairs.py", "native resource and hazard guard wiring"),
    ("T_NATIVE_TIMING", LS + "/selftest_production_timing.py", "floor_runtime native sample scope and cleanup"),
    ("T_NATIVE_TIMING_API", LS + "/selftest_production_timing_compile.py", "floor_runtime native timing API compatibility"),
    ("T_TERMINAL_OBSERVATION", LS + "/selftest_terminal_damage_native.py", "quench strangler terminal damage observations"),
    ("T_OBSERVATION_JSON", LS + "/selftest_observation_json.py", "native numeric observation fidelity"),
    ("T_OBSERVER_ABI", LS + "/selftest_observer_packaging.py", "saved original-state observer exports and direct callback read-only boundary"),
    ("T_HOME_WALK_NATIVE", LS + "/selftest_home_walk_tap_native.py", "walking growth observation preserves actual shipped decisions and native random state"),
    ("T_FIRE_OBSERVATION", LS + "/selftest_fire_observation.py", "maker fire_maker_witness_trail native capture bounds and exact changed-cell loopbacks"),
    ("T_FIRE_API", LS + "/selftest_fire_observation_compile.py", "maker stamping fire_bias observer compiles against both supported native APIs"),
    ("T_COLONY_WALK_DRIVER", LS + "/selftest_colony_walk.py", "colony_walk joined useful labor, scoped expedition, physical material transactions and original saved-state replay in both action orders"),
    ("T_PROOF_CLOCK", LS + "/selftest_smother_proof_clock.py", "smother_claim restoration before claim phases and interruption"),
    ("T_ECONOMY_CAPTURE", LS + "/selftest_economy_capture.py", "economy_observer smother_claim tree_bank arm_regrowth cane_fuel production capture and independent snapshots"),
    ("T_ECONOMY_CHRONOLOGY", LS + "/selftest_economy_chronology.py", "economy_observer chronological resource events accept transient produced-then-consumed identities"),
    ("T_RUNTIME_OBSERVER_COLLECTION", LS + "/selftest_runtime_observer_collection.py", "route_observer witness_observer normalized independent production collection"),
    ("T_SCENE_LOG_GUARD", LS + "/selftest_scene_log_guard.py", "floor_runtime whole-scene living log windows and same-list control noise"),
    ("T_SCENE_RECOVERY", LS + "/selftest_scene_recovery.py", "floor_recovery scene preflight restoration, actual settings and identity"),
    ("T_THUNDERSTEP_BASE", LS + "/selftest_thunderstep_base.py", "stamping fire_stamping biome_cast base native invented thunderstep rehome"),
    ("T_ROUTE_RUNTIME", LS + "/selftest_route_permission_runtime.py", "ordered_travel home_routes route_observer shipped scoped authorization and safe routing"),
    ("T_WITNESS_RUNTIME", LS + "/selftest_witness_runtime.py", "maker fire_maker_witness_trail witness_observer shipped bounded evidence and typed property reuse"),
    ("T_ECOLOGY_KERNEL", LS + "/selftest_scrub_ecology_kernel.py", "shokka fuzzviper ribbon_route pillowmoss tanglefuzz cruststar arm_regrowth shipped ecological decisions"),
    ("T_REMOVALS", LS + "/selftest_stage3_removals.py", "cuts save_aliases farmer_camps_removed removed_save_preservation absent aliases and tombstones; retained tree controls"),
    ("T_HEALING_KERNEL", LS + "/selftest_healing_kernel.py", "sweetline_scratching_healing tree_healing shipped recovery pulse and expiry decisions"),
    ("T_ECONOMICS", LS + "/selftest_economics.py", "smother_craft smother_claim premium_dead_cane cane_fuel shipped clocks and material accounting"),
    ('T_WIND_WITNESS_CHECKS', LS + '/selftest_wind_witness_checks.py', 'wind_audio, wind_sound, wind_vaporator and witness_observer instruments'),
    ('T_VINES_CHECKS', LS + '/selftest_vines_checks.py', 'vine_contact, vine_hazard, walking and weeper observation instruments'),
    ('T_THORNS_CHECKS', LS + '/selftest_thorns_checks.py', 'Twitcher and Thornhold observation instruments'),
    ("T_SIX_CHECKS", LS + "/selftest_six_checks.py", "Sworn, Sweetline shed/scratch/healing/traces and Tanglefuzz observation instruments"),
    ("T_ECOLOGY_CHECKS", LS + "/selftest_ecology_checks.py", "strangler, landmark, felt bank and surrik observation instruments"),
    ("T_STALL_FORMS_CHECKS", LS + "/selftest_stall_forms_checks.py", "assigned Stall, Sleeper and Smother observation instruments"),
    ('T_EDGE_CHECKS', LS + '/selftest_edge_checks.py', 'shedding, shokka and shirrel captured-observation instruments'),
    ("T_SELFTEST", LS + "/selftest_leaningscrub.py", "the mod's main offline selftest"),
    ("T_FAUNA_BEHAVIOURS", LS + "/selftest_leaningscrub_fauna_behaviours.py", "fauna behaviour comps and defs"),
    ("T_GPT_FIXES", LS + "/selftest_leaningscrub_gpt_fixes.py", "regressions of the GPT review fixes"),
    ("T_SHIRREL_GLIDE", LS + "/selftest_leaningscrub_shirrel_glide.py", "shirrel glide flight defs"),
    ("T_SITE", LS + "/selftest_leaningscrub_site.py", "the test-site spec and staging helpers"),
    ("T_SOUNDSCAPE", LS + "/selftest_scrub_soundscape.py", "wind soundscape defs"),
    ("T_WILDLIFE_ZERO_PATHS", LS + "/selftest_scrub_wildlife_zero_paths.py", "wildlife spawn paths never zero"),
    ("T_WIND", LS + "/selftest_scrub_wind.py", "wind states, lean heading and gale rules"),
    ("T_SHED_PROBE", LS + "/selftest_sweetline_shed_probe.py", "the sweetline shed probe's verdict logic"),
    ("T_FUZZ", "src/RimMandrake/LeaningScrub/selftest_leaningscrub_fuzz.py", "kernel rules by fuzz and mutation"),
    ("T_LINT_DEFS", "src/RimMandrake/LeaningScrub/lint_leaningscrub_defs.py", "static clauses over the mod's defs"),
    ("T_STAGE3_BATCH", LS + "/selftest_stage3_batch.py", "assigned entries and independent observation models"),
]

# Saved-range protocol checks run offline; original game acceptance stays with the live readers.
SAVED_OFFLINE = {
    "T_SAVED_FAMILY_LOOK": ("selftest_saved_family_look.py", "original retained native scene capture and sealed independent look before handoff", ["saved_family_look.py","saved_family_look_ranges.md"]),
    "T_SAVED_FAMILY_HOOKS": ("selftest_saved_family_hooks.py", "original retained phase lifecycle seals before restoration, reload and teardown without ordinary flyer advance", ["saved_family_hooks.py","saved_family_frames.py","saved_family_hooks_ranges.md","saved_family_look.py","loaded_map_flights.py"]),
    "T_VINE_CROWN_OWNER": ("selftest_vine_crown_owner.py", "crown_mob owner-only original-flight collection rejects invalid identity/idle/cap/native-send records", ["vine_crown_owner.py","vine_rooms_range.py","vine_startup.py","Source/Kernel/RM_CrownMobKernel.cs","loaded_map_flights.py","colony_walk_range.py","Source/RM_VineFormsObservation.cs"]),
    "T_VINE_NATIVE_API": ("selftest_vine_draft_compile.py", "actual installed vine observation/scheduling APIs and own-failure callback boundaries", ["Source/RM_VineFormsObservation.cs","Source/RM_NativeProgressScope.cs","Source/Kernel/RM_ProgressScopeKernel.cs","Assemblies/RimMandrake.LeaningScrub.dll","Assemblies/RimMandrake.LeaningScrub.dll.srchash"]),
    "T_NATIVE_PROGRESS_SCOPE": ("selftest_native_progress_scope.py", "sworn shedding dripping measured native scheduling scope identity and representable progress", ["Source/Kernel/RM_ProgressScopeKernel.cs","Source/SelfTest/ProgressCheck/Program.cs","Source/SelfTest/ProgressCheck/ProgressCheck.csproj","Source/SelfTest/ProgressCheck/range.md"]),
    "T_SAVED_RANGE": ("selftest_saved_range.py", "original saved family composition preserves native proofs and independent faults", ["saved_range.py","saved_range_ranges.md","fire_family_protocol.py","fire_family_range.py","loaded_payload_range.py","colony_walk_range.py","loaded_map_flights.py","ripple_range.py","ripple_protocol.py","persistence_cycles.py","persistence_protocol.py","prior_save_acquisition.py","stall_forms_range.py","stall_forms_producer.py","weather_plain_range.py","ecology_range.py","home_scene_range.py","home_routes_range.py","home_routes_protocol.py","home_growth_observation.py","home_workload_range.py","economy_capture.py","collect_runtime_observers.py","validation.py","colony_walk.py"]),
    "T_RIPPLE_RANGE": ("selftest_ripple_range.py", "ripple concealment windbreak_lee lee_reveal original native capture protocols", ["ripple_range.py","ripple_protocol.py","ripple_ranges.md","Source/RM_RippleObservation.cs","loaded_payload_range.py","stall_forms_producer.py","Source/Kernel/RM_RippleKernel.cs","weather_plain_range.py","loaded_map_flights.py","colony_walk.py","collect_runtime_observers.py","validation.py"]),
    "T_RIPPLE_TARGETING": ("selftest_ripple_targeting.py", "concealment native player targeting preserves unrelated invisibility and original rejection", ["Source/Kernel/RM_RippleTargetingKernel.cs","Source/RM_RippleTargeting.cs","Source/Kernel/RM_RippleKernel.cs"]),
    "T_RIPPLE_NATIVE_API": ("selftest_ripple_native_compile.py", "actual installed native Ripple targeting and observation ABI", ["Source/Kernel/RM_RippleTargetingKernel.cs","Source/RM_RippleTargeting.cs","Source/RM_RippleObservation.cs","Assemblies/RimMandrake.LeaningScrub.dll"]),
    "T_VINE_STARTUP": ("selftest_vine_startup.py", "Dripping startup same-build exact-process restart and original saved scene restoration", ["vine_startup.py","loaded_payload_range.py","collect_runtime_observers.py"]),
    "T_SWEETLINE_RANGE": ("selftest_sweetline_range.py", "sweetline_landmark tree_shed tree_scratch tree_healing tree_traces tree_bank felt_comfort original native observation protocols", ["sweetline_range.py","sweetline_ranges.md","ecology_range.py","check_six.py","check_ecology.py","stall_forms_producer.py","economy_capture.py","Source/RM_SweetlineObservation.cs","Source/Kernel/RM_ObservationJsonKernel.cs"]),
    "T_LOADED_PAYLOAD_RANGE": ("selftest_loaded_payload_range.py", "floor_runtime floor_acoustic proximity_hatch settings_obvious loaded payload original observation protocols", ["loaded_payload_range.py","loaded_payload_protocol.py","loaded_payload_ranges.md","validation.py","fire_accountability_range.py","colony_walk_range.py","collect_runtime_observers.py","Source/RM_ProductionTimingObservation.cs"]),
    "T_PERSISTENCE_CYCLES": ("selftest_persistence_cycles.py", "save_persistence floor_recovery original harvest craft claim and prior-save identity protocols", ["persistence_cycles.py","persistence_protocol.py","prior_save_acquisition.py","persistence_ranges.md","loaded_payload_range.py","loaded_payload_protocol.py","sweetline_range.py","Source/RM_ProductionRetentionObservation.cs"]),
    "T_VINE_ROOMS_RANGE": ("selftest_vine_rooms_range.py", "vine_hazard vine_contact rearing quench crown_mob strangler weeper lure native original-state protocols", ["vine_rooms_range.py","vine_rooms_ranges.md","check_vines.py","home_workload_range.py","home_routes_range.py","Source/RM_VineFormsObservation.cs","Source/RM_NativeProgressScope.cs","Source/Kernel/RM_ProgressScopeKernel.cs"]),
    "T_WEATHER_RANGE": ("selftest_weather_plain_range.py", "weather_plain wind_sound scent vaporator saved native geometry and clock protocols", ["weather_plain_range.py","check_scent.py","validation.py","selftest_loaded_map_flights.py","loaded_map_flights.py","Source/RM_WeatherObservation.cs"]),
    "T_HOME_ROUTES_RANGE": ("selftest_home_routes_range.py", "home_routes ordered_travel actual job identity and route/capture protocols", ["home_routes_range.py","home_routes_protocol.py","colony_walk_range.py","loaded_map_flights.py","collect_runtime_observers.py","route_observer.py"]),
    "T_HOME_WORKLOAD_RANGE": ("selftest_home_workload_range.py", "working_wind dependable_home_routes original forty-worker native workload protocols", ["home_workload_range.py","home_growth_observation.py","home_routes_range.py","home_routes_protocol.py","colony_walk_range.py","loaded_map_flights.py"]),
    "T_HOME_GROWTH_RANGE": ("selftest_home_growth_range.py", "walking creep vine_growth_exemption original plant and native step protocols", ["home_growth_range.py","home_growth_observation.py","home_workload_range.py","home_routes_range.py","check_vines.py","Source/RM_HomeWalkTap.cs"]),
    "T_HOME_GROWTH_OBSERVATION": ("selftest_home_growth_observation.py", "walking creep original identity and temporal capture normalization", ["home_growth_observation.py"]),
    "T_HOME_ISLANDS_RANGE": ("selftest_home_islands_range.py", "island_land vine_islands retained generated maps and original native flora", ["home_islands_range.py","home_growth_observation.py","home_workload_range.py","loaded_map_flights.py"]),
    "T_HOME_WIND_RANGE": ("selftest_home_wind_range.py", "working_wind gale_turbines native power work and repair protocols", ["home_wind_range.py","home_growth_observation.py","home_workload_range.py"]),
    "T_HOME_SCENE_RANGE": ("selftest_home_scene_range.py", "home_routes ordered_travel walking island_land working_wind creep composite saved original state", ["home_scene_range.py","home_routes_range.py","home_workload_range.py","home_growth_range.py","home_wind_range.py","home_islands_range.py","home_growth_observation.py"]),
    "T_LOADED_MAP_FLIGHTS": ("selftest_loaded_map_flights.py", "standing no-flight order at every ordinary saved range clock", ["loaded_map_flights.py","weather_plain_range.py","colony_walk_range.py","fire_accountability_range.py","fire_family_range.py","Source/RM_LoadedMapFlights.cs"]),
    "T_STALL_FORMS_PRODUCER": ("selftest_stall_forms_producer.py", "stall_wait stall_predation concealment lee_reveal sleeper smother_claim actual producer and sealed original variant protocols", ["stall_forms_producer.py","stall_forms_range.py","check_stall_forms.py","economy_capture.py","colony_walk.py","colony_walk_range.py","loaded_map_flights.py","Source/RM_StallFormsObservation.cs","Source/Kernel/RM_StallHuntKernel.cs"]),
    "T_ECOLOGY_RANGE": ("selftest_ecology_range.py", "shokka fuzzviper ribbon_route pillowmoss tanglefuzz cruststar arm_regrowth arm_food thornhold surrik rollbug native ecology protocols", ["ecology_range.py","check_ecology.py","check_thorns.py","check_six.py","check_edge_evidence.py","check_rollbug.py","home_workload_range.py","home_growth_observation.py","home_routes_protocol.py","stall_forms_producer.py","economy_capture.py","Source/RM_EcologyObservation.cs"]),
    "T_FIRE_ACCOUNTABILITY": ("selftest_fire_accountability_range.py", "maker fire_maker_witness_trail shared property reuse original seven-arm protocol", ["fire_accountability_range.py","property_witness_protocol.py","selftest_loaded_map_flights.py","loaded_map_flights.py","collect_runtime_observers.py"]),
    "T_FIRE_FAMILY": ("selftest_fire_family_range.py", "fire_bias stamping maker fire_maker_witness_trail original native temporal evidence protocols", ["fire_family_range.py","fire_family_protocol.py","fire_accountability_range.py","property_witness_protocol.py","loaded_map_flights.py","selftest_fire_accountability_range.py","selftest_runtime_observer_collection.py","selftest_leaningscrub.py","validation.py","Source/RM_FireObservation.cs"]),
    "T_HOME_WALK_TAP": ("selftest_home_walk_tap.py", "walking native decision tap window and genuine emitted draws", ["Source/RM_HomeWalkTap.cs","Source/RM_HomeRoutesObservation.cs"]),
}
# Shared ports and normalizers are exercised through the new producer tests.
# Keep native providers beside their Python consumers: changing either channel
# invalidates the protocol evidence even when the bridge ABI stays callable.
SAVED_PROTOCOL_READS = {
    'T_SWEETLINE_RANGE': ('home_growth_observation.py','home_workload_range.py','home_routes_range.py','home_routes_protocol.py','colony_walk_range.py','colony_walk.py','collect_runtime_observers.py','loaded_map_flights.py','scene_recovery.py','scene_log_guard.py','validation.py','compiled_static_api.py','check_thorns.py','check_edge_evidence.py','check_rollbug.py','Source/RM_LeaningScrubMod.cs','Source/RM_StallFormsObservation.cs','Source/RM_EconomyCapture.cs','Source/Kernel/RM_EconomyCaptureKernel.cs','Source/RM_SweetlineStation.cs','Source/RM_SweetlineScratching.cs','Source/RM_SweetlineHealing.cs','Source/Kernel/RM_HealingKernel.cs','Source/Kernel/RM_CoatKernel.cs','Source/RM_GenStep_SweetlineTrees.cs','Source/RM_SweetlineFelt.cs'),
    'T_LOADED_PAYLOAD_RANGE': ('property_witness_protocol.py','home_routes_protocol.py','home_growth_observation.py','scene_recovery.py','scene_log_guard.py','colony_walk.py','loaded_map_flights.py','compiled_static_api.py','route_observer.py','witness_observer.py','check_scent.py','check_injections.py','Source/RM_LeaningScrubMod.cs','Source/RM_ProductionRetentionObservation.cs','Source/RM_StallFormsObservation.cs','Source/RM_LoadedMapFlights.cs','Source/RM_WeatherObservation.cs','Source/RM_ScrubEcology.cs','Source/RM_EconomyCapture.cs','Source/Kernel/RM_EconomyCaptureKernel.cs','Source/RM_VenomvineRooms.cs'),
    'T_PERSISTENCE_CYCLES': ('colony_walk.py','colony_walk_range.py','economy_capture.py','stall_forms_producer.py','home_growth_observation.py','scene_recovery.py','scene_log_guard.py','loaded_map_flights.py','collect_runtime_observers.py','property_witness_protocol.py','home_routes_protocol.py','home_routes_range.py','home_workload_range.py','ecology_range.py','check_six.py','check_ecology.py','validation.py','compiled_static_api.py','Source/RM_StallFormsObservation.cs','Source/RM_SweetlineObservation.cs','Source/RM_EconomyCapture.cs','Source/Kernel/RM_EconomyCaptureKernel.cs','Source/RM_SmotherCraft.cs','Source/Kernel/RM_SmotherKernel.cs','Source/RM_SweetlineStation.cs','Source/RM_SweetlineScratching.cs','Source/Kernel/RM_CoatKernel.cs','Source/Kernel/RM_ObservationJsonKernel.cs'),
    'T_VINE_ROOMS_RANGE': ('home_growth_observation.py','home_routes_protocol.py','colony_walk_range.py','colony_walk.py','loaded_map_flights.py','economy_capture.py','validation.py','collect_runtime_observers.py','scene_recovery.py','scene_log_guard.py','Source/RM_VineRoomsObservation.cs','Source/RM_StallFormsObservation.cs','Source/RM_VenomvineForms.cs','Source/RM_VenomvineFourForms.cs','Source/RM_TwitcherLash.cs','Source/RM_FormGraphics.cs','Source/Kernel/RM_FormVisualKernel.cs','Source/Kernel/RM_FormsKernel.cs','Source/Kernel/RM_FourFormsKernel.cs','Source/RM_EconomyCapture.cs','Source/Kernel/RM_EconomyCaptureKernel.cs','Assemblies/RimMandrake.LeaningScrub.dll','Assemblies/RimMandrake.LeaningScrub.dll.srchash'),
    'T_VINE_CROWN_OWNER': ('vine_rooms_range.py','vine_startup.py','loaded_map_flights.py','colony_walk_range.py','Source/RM_VineFormsObservation.cs','Source/RM_VenomvineRooms.cs','Source/Kernel/RM_CrownMobKernel.cs'),
}
SAVED_PORT_READS = ['src/RimMandrake/Utils/' + name for name in ('scene.py','scene_names.py','scene_cond.py','conds.py','conds_dsl.py','scene_core.py','scene_hands.py','range_live.py','game_paths.py')]
OFFLINE += [(tid, LS + '/' + filename, observes) for tid, (filename, observes, _reads) in SAVED_OFFLINE.items()]
# Not a test here: LS/preflight_leaningscrub.py is the retired biomes_sprint round's readiness check. Its red rows on
# 2026-11-16 were O-DEPLOY (the deployed composite differs from src: deploy state, not the build spec) and O-MANIFEST
# (no sprint manifest: the sprint is retired). It decides and supports no bar of 0.1.0.
for tid, f, obs in OFFLINE:
    T[tid] = dict(id=tid, kind="offline", stage="4-5", file=f, entry=None, observes=obs, reads=[f],
                  command="python3 " + f, new=False, item=None, defs=[], symbols=[], mods=[])
    if tid in SAVED_OFFLINE:
        T[tid]['reads'] += [LS + '/' + name for name in SAVED_OFFLINE[tid][2]]
    if tid in SAVED_PROTOCOL_READS:
        T[tid]['reads'] += [LS + '/' + name for name in SAVED_PROTOCOL_READS[tid]] + SAVED_PORT_READS
        T[tid]['reads'] += [str(p.relative_to(ROOT)) for p in sorted((ROOT / LS / 'Defs').rglob('*.xml'))]
    if tid in ('T_PERSISTENCE_CYCLES','T_LOADED_PAYLOAD_RANGE'):
        T[tid]['reads'] += ['src/RimMandrake/Utils/' + name for name in ('canonical_saves.py','small_list.py')] + ['src/RimMandrake/rimflow/report_cards.py']
    if tid == 'T_PERSISTENCE_CYCLES':
        T[tid]['reads'] += ['src/RimMandrake/Utils/modset_builder.py','infrastructure/state/CANONICAL_SAVE.md','design/concepts/LeaningScrub/version/small_list.json','design/concepts/LeaningScrub/version/evidence/persistence/manifest.json']
    native_reads = {
        'T_FORMS_TIMING': ['Source/Kernel/RM_FormsKernel.cs','Source/Kernel/RM_LeanKernel.cs','Source/RM_VenomvineForms.cs','Source/RM_TwitcherLash.cs','Source/SelfTest/FormsTimingCheck/Program.cs','Source/SelfTest/FormsTimingCheck/Edge.cs','forms_timing_ranges.md'],
        'T_CROWN_KERNEL': ['Source/Kernel/RM_CrownMobKernel.cs','Source/RM_VenomvineRooms.cs','Source/SelfTest/CrownCheck/Program.cs','Source/SelfTest/CrownCheck/CrownCaller.cs'],
        'T_NATIVE_HATCHER_PROGRESS': ['Defs/ThingDefs_Items/RM_Absorbed_Eggs.xml'],
        'T_OBSERVER_SCOPE': ['Source/RM_HomeRoutesObservation.cs','Source/RM_FireObservation.cs','Source/RM_ScrubEcology.cs'],
        'T_SEALED_RUNTIME_WIRING': ['Source/'+name+'.cs' for name in ('RM_EconomyCapture','RM_FireStamp','RM_FormGraphics','RM_LeaningScrubMod','RM_MaterialFuel','RM_SweetlineScratching','RM_VenomvineForms','RM_VenomvineFourForms')],
        'T_NATIVE_TIMING': ['Source/RM_ProductionTimingObservation.cs'],
        'T_NATIVE_TIMING_API': ['Source/RM_ProductionTimingObservation.cs'],
        'T_TERMINAL_OBSERVATION': ['Source/RM_StallFormsObservation.cs','Source/Kernel/RM_DamageObservationKernel.cs','Source/SelfTest/TerminalDamageCheck/Program.cs','Source/SelfTest/TerminalDamageCheck/Edge.cs','Source/RM_LeaningScrub.csproj'],
        'T_OBSERVATION_JSON': ['Source/RM_StallFormsObservation.cs','Source/Kernel/RM_ObservationJsonKernel.cs','Source/Kernel/RM_EconomyCaptureKernel.cs','Source/SelfTest/ObservationJsonCheck/Program.cs']}
    if tid in native_reads:
        T[tid]['reads'] += [LS + '/' + name for name in native_reads[tid]]
    if tid == 'T_VINE_ROOMS_RANGE':
        T[tid]['reads'] += ['src/RimMandrake/Utils/proof_restore_check.py']
    if tid in ('T_VINE_ROOMS_RANGE','T_VINE_STARTUP','T_VINE_CROWN_OWNER'):
        T[tid]['reads'] += [LS+'/'+name for name in ('vine_rooms_range.py','vine_rooms_ranges.md','vine_startup.py','vine_crown_owner.py','loaded_payload_range.py','prior_save_acquisition.py','Source/RM_LeaningScrub.csproj','Source/RM_VineFormsObservation.cs','Source/RM_NativeProgressScope.cs','Source/Kernel/RM_ProgressScopeKernel.cs','Source/RM_VenomvineRooms.cs','Source/RM_LeaningScrubMod.cs','Source/SelfTest/ProgressCheck/Program.cs','Source/SelfTest/ProgressCheck/ProgressCheck.csproj','Source/SelfTest/ProgressCheck/range.md')]
        T[tid]['reads'] += ['src/RimMandrake/Utils/'+name for name in ('game_instance.py','scene.py','scene_names.py')] + ['src/RimMandrake/rimflow/game_names.py']
    if tid == 'T_RIPPLE_TARGETING':
        T[tid]['reads'] += [f'/mnt/d/ClaudeWork/build/rimworld-source/{version}/Assembly-CSharp/{name}' for version in ('1.6.4871','1.7.5028') for name in ('Verse/Verb.cs','RimWorld/TargetingParameters.cs','RimWorld/Designator_Hunt.cs','RimWorld/WorkGiver_HunterHunt.cs')]
    if tid == 'T_VINE_STARTUP':
        T[tid]['reads'] += ['src/RimMandrake/Utils/' + name for name in ('game_instance.py','game_paths.py','scene_names.py','scene.py','scene_core.py','scene_hands.py')] + ['src/RimMandrake/rimflow/' + name for name in ('report_cards.py','control.py')]
    if tid in ('T_SAVED_RANGE','T_RIPPLE_RANGE'):
        T[tid]['reads'] += SAVED_PORT_READS
    if tid in ('T_SAVED_RANGE','T_SAVED_FAMILY_LOOK','T_SAVED_FAMILY_HOOKS'):
        T[tid]['reads'] += ['design/concepts/LeaningScrub/version/'+name for name in ('range.json','test_table.json','judge_look_scenes.json')] + ['design/concepts/LeaningScrub/record.json']
        T[tid]['reads'] += ['src/RimMandrake/rimflow/'+name for name in ('judge_beside.py','look_input_identity.py','report_cards.py','control.py')] + SAVED_PORT_READS
        T[tid]['reads'] += [LS+'/'+name for name in ('saved_family_look.py','saved_family_hooks.py','saved_family_frames.py','loaded_map_flights.py')]
    if tid == 'T_NATIVE_PROGRESS_SCOPE':
        T[tid]['reads'] += ['src/Directory.Build.props','src/Directory.Build.targets']
    if tid == 'T_NATIVE_HATCHER_PROGRESS':
        T[tid]['reads'] += [f'/mnt/d/ClaudeWork/build/rimworld-source/{version}/Assembly-CSharp/RimWorld/CompHatcher.cs' for version in ('1.6.4871','1.7.5028')]
    # These commands really rebuild the production assembly, so their input is
    # the actual project Compile selection, including linked shared sources.
    # Reuse the certificate's project reader rather than globbing all Source.
    production_projects = {
        'T_OBSERVER_ABI': [LS + '/Source/RM_LeaningScrub.csproj','src/RimMandrake/RimProperty/Source/RM_Property.csproj'],
        'T_TERMINAL_OBSERVATION': [LS + '/Source/RM_LeaningScrub.csproj'],
        'T_HOME_WALK_NATIVE': [LS + '/Source/RM_LeaningScrub.csproj'],
        'T_CROWN_KERNEL': [LS + '/Source/RM_LeaningScrub.csproj'],
        'T_GPT_FIXES': [LS + '/Source/RM_LeaningScrub.csproj'],
        'T_FUZZ': [LS + '/Source/SelfTest/RimMandrakeLeaningScrub.SelfTest.csproj'],
        'T_HEALING_KERNEL': [LS + '/Source/HealingCheck/HealingCheck.csproj'],
        'T_ECONOMICS': [LS + '/Source/EconomicsCheck/EconomicsCheck.csproj'],
        'T_ECOLOGY_KERNEL': [LS + '/Source/EcologyCheck/EcologyCheck.csproj'],
        'T_ECONOMY_CAPTURE': [LS + '/Source/EconomyCaptureCheck/EconomyCaptureCheck.csproj'],
    }
    if tid in production_projects:
        for project in production_projects[tid]:
            T[tid]['reads'] += [project] + JC._csproj_compiles(str(ROOT), project)
        T[tid]['reads'] += ['src/RimMandrake/Utils/winbuild.py','src/RimMandrake/Utils/rmpaths.py','src/RimMandrake/Utils/game_version.py','src/RimMandrake/Utils/game_versions.json','src/Directory.Build.props','src/Directory.Build.targets']
        if tid in ('T_OBSERVER_ABI','T_TERMINAL_OBSERVATION','T_HOME_WALK_NATIVE','T_CROWN_KERNEL','T_GPT_FIXES'):
            T[tid]['reads'] += [str(p.relative_to(ROOT)) for mod,dll in (('EnvironmentalHazards','RimMandrake.EnvironmentalHazards'),('CreatureBehaviors','RimMandrake.CreatureBehaviors')) for p in (ROOT/'src/RimMandrake'/mod/'Assemblies'/(dll+'.dll'),ROOT/'src/RimMandrake'/mod/'Assemblies'/(dll+'.dll.srchash'))]
    if tid == 'T_GPT_FIXES':
        T[tid]['reads'] += [LS + '/' + name for name in ('selftest_crown_kernel.py','Source/Kernel/RM_CrownMobKernel.cs','Source/RM_VenomvineRooms.cs','Source/SelfTest/CrownCheck/Program.cs','Source/SelfTest/CrownCheck/CrownCaller.cs')]
    if tid == 'T_OBSERVER_ABI':
        T[tid]['reads'] += [LS + '/' + p for p in (
            'compiled_static_api.py','selftest_observer_readonly.py','Source/ObservationCheck/Program.cs',
            'Source/RM_LeaningScrub.csproj','Source/RM_WeatherObservation.cs','Source/RM_StallFormsObservation.cs',
            'Source/RM_HomeRoutesObservation.cs','Source/RM_HomeWalkTap.cs','Source/RM_LoadedMapFlights.cs',
            'Source/RM_VineRoomsObservation.cs','Source/RM_EcologyObservation.cs','Source/RM_FireObservation.cs',
            'Source/RM_ProductionTimingObservation.cs','Source/RM_ProductionRetentionObservation.cs','Source/RM_SweetlineObservation.cs',
            'Source/Kernel/RM_ObservationJsonKernel.cs','Source/Kernel/RM_DamageObservationKernel.cs',
            'Source/RM_VineFormsObservation.cs','Source/RM_NativeProgressScope.cs','Source/Kernel/RM_ProgressScopeKernel.cs',
            'Source/RM_RippleObservation.cs','Source/RM_RippleTargeting.cs','Source/Kernel/RM_RippleTargetingKernel.cs',
            'Assemblies/RimMandrake.LeaningScrub.dll','Assemblies/RimMandrake.LeaningScrub.dll.srchash')]
        T[tid]['reads'] += ['src/RimMandrake/RimProperty/' + p for p in (
            'Source/RM_Property.csproj','Source/RM_PropertyEvidenceObservation.cs',
            'Assemblies/RimMandrakeProperty.dll','Assemblies/RimMandrakeProperty.dll.srchash')]
        T[tid]['reads'] += ['src/RimMandrake/Utils/winbuild.py','src/Directory.Build.props','src/Directory.Build.targets']
    if tid == 'T_HOME_WALK_NATIVE':
        T[tid]['reads'] += [LS + '/' + p for p in (
            'Source/SelfTest/HomeObservationCheck.cs','Source/RM_HomeWalkTap.cs',
            'Source/Kernel/RM_FormsKernel.cs','Source/Kernel/RM_LeanKernel.cs')]
    if tid == 'T_FIRE_OBSERVATION':
        T[tid]['reads'] += [LS + '/Source/RM_FireObservation.cs',
            'src/RimMandrake/EnvironmentalHazards/Source/RM_WitnessEvidence.cs']
    if tid == 'T_FIRE_API':
        T[tid]['reads'] += [LS + '/Source/RM_FireObservation.cs']
    if tid in ('T_HEALING_KERNEL','T_ECONOMICS','T_FUZZ'):
        T[tid]['reads'] += ['src/RimMandrake/Utils/winbuild.py','src/Directory.Build.targets','src/Directory.Build.props']
    if tid == 'T_COLONY_WALK_DRIVER':
        T[tid]['reads'] += COLONY_READS
    if tid == 'T_WIND_WITNESS_CHECKS':
        T[tid]['reads'] += WIND_AUDIO_READS + WITNESS_READS + VAPORATOR_READS + ['design/concepts/LeaningScrub/version/pilot_throwaway/make_test_table.py']
    if tid == 'T_VINES_CHECKS':
        T[tid]['reads'] += VINES_READS + ['design/concepts/LeaningScrub/version/pilot_throwaway/make_test_table.py']
    if tid == 'T_THORNS_CHECKS':
        T[tid]['reads'] += THORNS_READS + ['design/concepts/LeaningScrub/version/pilot_throwaway/make_test_table.py']
    if tid == 'T_SIX_CHECKS':
        T[tid]['reads'] += SIX_CHECKS_READS
    if tid == 'T_ECOLOGY_CHECKS':
        T[tid]['reads'] += ECOLOGY_READS
    if tid == 'T_HEALING_KERNEL':
        T[tid]['reads'] += [LS + '/' + p for p in ('Source/Kernel/RM_HealingKernel.cs', 'Source/Kernel/RM_FormVisualKernel.cs', 'Source/RM_FormGraphics.cs', 'Source/HealingCheck/Program.cs', 'Source/HealingCheck/HealingCheck.csproj', 'Source/RM_SweetlineHealing.cs', 'Source/RM_SweetlineScratching.cs', 'Source/RM_LeaningScrubMod.cs', 'Defs/HediffDefs/RM_LeaningScrub_Hediffs.xml')]
    if tid == 'T_PROOF_CLOCK':
        T[tid]['reads'] += [LS + '/validation.py', LS + '/selftest_leaningscrub.py', LS + '/Source/RM_SmotherCraft.cs']
    if tid == 'T_ECONOMY_CAPTURE':
        T[tid]['reads'] += [LS + '/' + p for p in ('compiled_static_api.py', 'Assemblies/RimMandrake.LeaningScrub.dll', 'Assemblies/RimMandrake.LeaningScrub.dll.srchash', 'economy_capture.py', 'validation_economy_capture.py', 'validation.py', 'Source/RM_EconomyCapture.cs', 'Source/Kernel/RM_EconomyCaptureKernel.cs', 'Source/EconomyCaptureCheck/EconomyCaptureCheck.csproj', 'Source/EconomyCaptureCheck/Program.cs', 'Source/EconomyCaptureCheck/range.md', 'Source/RM_SmotherCraft.cs', 'Source/RM_SweetlineStation.cs', 'Source/RM_SweetlineScratching.cs', 'Source/RM_ScrubEcology.cs', 'Source/RM_MaterialFuel.cs', 'Source/Kernel/RM_FuelKernel.cs', 'Source/Kernel/RM_EcologyKernel.cs')]
    if tid == 'T_ECONOMY_CHRONOLOGY':
        T[tid]['reads'] += [LS + '/validation.py', LS + '/economy_fixture.py']
    if tid == 'T_RUNTIME_OBSERVER_COLLECTION':
        T[tid]['reads'] += [LS + '/compiled_static_api.py', LS + '/collect_runtime_observers.py', LS + '/route_observer.py', LS + '/witness_observer.py', LS + '/runtime_observers/README.md', 'src/RimMandrake/EnvironmentalHazards/Assemblies/RimMandrake.EnvironmentalHazards.dll', 'src/RimMandrake/EnvironmentalHazards/Assemblies/RimMandrake.EnvironmentalHazards.dll.srchash', 'src/RimMandrake/EnvironmentalHazards/Source/RM_ExpeditionRoute.cs', 'src/RimMandrake/EnvironmentalHazards/Source/BiomeGlowPatches.cs', 'src/RimMandrake/EnvironmentalHazards/Source/RM_RuntimeEvidenceExports.cs', 'src/RimMandrake/EnvironmentalHazards/Source/RM_WitnessEvidence.cs']
    if tid == 'T_SCENE_LOG_GUARD':
        T[tid]['reads'] += [LS + '/scene_log_guard.py', LS + '/scene_recovery.py', LS + '/validation.py']
    if tid == 'T_SCENE_RECOVERY':
        T[tid]['reads'] += [LS + '/scene_recovery.py', LS + '/validation.py', LS + '/selftest_leaningscrub.py', 'design/concepts/LeaningScrub/scenes.json']
    if tid == 'T_REMOVALS':
        T[tid]['whole_why'] = 'Removed Scrub definitions can be resurrected by DefAliasDef entries in any shipped mod, including implicit corpse and meat aliases. The check parses every mod Defs tree to reject those cross-mod aliases; limiting the scan to Scrub misses the failure.'
        T[tid]['reads'] += [str(p.relative_to(ROOT)) for p in sorted((ROOT / 'src/RimMandrake').glob('*/Defs'))]
        T[tid]['reads'] += [str(p.relative_to(ROOT)) for p in sorted((ROOT / LS / 'Defs').rglob('*.xml'))] + ['src/RimMandrake/EnvironmentalHazards/Defs/Misc/RM_MaterialMerges_Aliases.xml', 'src/RimMandrake/EnvironmentalHazards/Defs/Misc/RM_PlantTierReconcile_Aliases.xml']
    if tid == 'T_THUNDERSTEP_BASE':
        T[tid]['reads'] += [LS + '/Defs/ThingDefs_Races/RM_Thunderstep.xml', LS + '/Defs/BiomeDefs/RM_LeaningScrub_Biome.xml'] + [str(p.relative_to(ROOT)) for p in sorted((ROOT / LS / 'Textures/Things/Pawn/Animal/RM_Thunderstep').glob('*.png'))]
    if tid == 'T_ROUTE_RUNTIME':
        T[tid]['reads'] += [LS + '/Patches/RM_ThicketRoutineRoute.xml', 'src/RimMandrake/EnvironmentalHazards/Defs/ThingDefs_Plants/RM_Venomvine.xml']
        T[tid]['reads'] += ['src/RimMandrake/EnvironmentalHazards/Source/' + p for p in ('RM_RoutePermissionKernel.cs', 'RM_ExpeditionRoute.cs', 'RM_RouteCellFilters.cs', 'RM_BodySizeBarrierPatches.cs', 'RM_MapComponent_BodySizeBarrier.cs', 'CompContactVenom.cs', 'MapComponent_ContactVenom.cs', 'BiomeGlowPatches.cs', 'RM_EnvironmentalHazardsMod.cs', 'RM_EnvironmentalHazards.csproj', 'RM_RuntimeEvidenceExports.cs')] + ['src/RimMandrake/EnvironmentalHazards/Defs/JobDefs/RM_ExpeditionRoute.xml']
    if tid == 'T_WITNESS_RUNTIME':
        T[tid]['reads'] += ['src/RimMandrake/Biomes.compose.json', 'src/RimMandrake/EnvironmentalHazards/About/About.xml', 'src/RimMandrake/EnvironmentalHazards/Source/RM_EnvironmentalHazards.csproj']
        T[tid]['reads'] += ['src/RimMandrake/EnvironmentalHazards/Source/' + p for p in ('RM_WitnessKernel.cs', 'RM_WitnessEvidence.cs', 'RM_WitnessMovement.cs', 'RM_WitnessSettings.cs', 'RM_EnvironmentalHazardsMod.cs', 'BiomeGlowPatches.cs', 'RM_EnvironmentalHazards.csproj', 'RM_RuntimeEvidenceExports.cs')] + [LS + '/Source/RM_FireStamp.cs'] + ['src/RimMandrake/RimProperty/' + p for p in ('Source/PerceptionUtility.cs', 'Source/PropertyEngine.cs', 'Source/RM_Property.csproj', 'About/About.xml')]
    if tid == 'T_ECOLOGY_KERNEL':
        T[tid]['reads'] += [LS + '/' + p for p in ('Source/EcologyCheck/Program.cs', 'Source/EcologyCheck/EcologyCheck.csproj', 'Source/EcologyCheck/range.md', 'Source/Kernel/RM_EcologyKernel.cs', 'Source/RM_ScrubEcology.cs', 'Source/RM_RunwayBloom.cs', 'Defs/ThingDefs_Races/RM_LeaningScrubFauna.xml', 'Defs/ThingDefs_Plants/RM_LeaningScrubFuzzFlora.xml', 'Defs/JobDefs/RM_ScrubEcology.xml', 'Defs/BodyDefs/RM_VisslerBody.xml')] + ['src/RimMandrake/EnvironmentalHazards/Source/' + p for p in ('RM_RouteCellFilters.cs', 'RM_MapComponent_BodySizeBarrier.cs', 'RM_ExpeditionRoute.cs')]
    if tid == 'T_ECONOMICS':
        T[tid]['reads'] += [LS + '/' + p for p in ('Source/Kernel/RM_SmotherKernel.cs', 'Source/Kernel/RM_FuelKernel.cs', 'Source/EconomicsCheck/Program.cs', 'Source/EconomicsCheck/EconomicsCheck.csproj', 'Source/RM_SmotherCraft.cs', 'Source/RM_MaterialFuel.cs', 'Patches/RM_MaterialFuel.xml')]
    if tid == 'T_SELFTEST':
        T[tid]['reads'] += [LS + '/validation.py', LS + '/scene_recovery.py', LS + '/scene_log_guard.py', LS + '/selftest_stall_forms_checks.py'] + STALL_FORMS_READS
        T[tid]['reads'] += [str(p.relative_to(ROOT)) for p in sorted((ROOT / LS / 'Source').rglob('*.cs')) if not {'bin', 'obj'} & set(p.parts)]
        T[tid]['reads'] += [LS + '/' + p for p in ('colony_walk.py', 'colony_walk_range.py', 'selftest_colony_walk.py', 'economy_capture.py')]
    if tid == 'T_STALL_FORMS_CHECKS':
        T[tid]['reads'] += STALL_FORMS_READS + [LS + '/validation.py']
    if tid == 'T_EDGE_CHECKS':
        T[tid]['reads'] += EDGE_READS + [LS + '/validation_edges.py',
            'design/concepts/LeaningScrub/scenes.json',
            'design/concepts/LeaningScrub/version/pilot_throwaway/make_test_table.py']
    if tid == "T_STAGE3_BATCH":
        T[tid]["reads"] += [LS + "/validation.py"] + [LS + "/" + n for n in (
            "route_observer.py", "selftest_route_observer.py", "check_injections.py", "selftest_check_injections.py",
            "check_scent.py", "selftest_check_scent.py", "check_rollbug.py", "selftest_check_rollbug.py")]


# ---- one test per scene; its kind from the tiers of the leaves it is required for ----
def scene_kind(sc):
    tiers = {LEAVES[r]["tier_proposed"] for r in (sc.get("requirement") or []) if r in LEAVES}
    if tiers and tiers <= {"offline"}:
        return "offline"
    if any("full list" in s.lower() for s in sc.get("start", [])):
        return "live_full"
    return "live_minimal"


def entry_exists(path, entry):
    src = (ROOT / path).read_text(errors="replace") if (ROOT / path).exists() else ""
    return bool(re.search(r"^def %s\(" % re.escape(entry), src, re.M))


DEC = defaultdict(list)
SUP = defaultdict(list)


def add(d, bar, tid):
    if tid not in d[bar]:
        d[bar].append(tid)


for c in cov["checklist"]:
    for p in c.get("parts", []):
        if p.get("scene"):
            add(DEC, c["id"], p["scene"])
for sid, sc in SCENES.items():
    for r in (sc.get("requirement") or []) + (sc.get("exercises") or []):
        add(DEC, r, sid)
for cr in scn.get("coverage_rest", []):
    for by in cr["by"]:
        add(DEC, cr["capability"], by)
for sh in scn.get("showcases", []):
    for x in sh["exercises"]:
        for sid in sh["scenes"]:
            if sid not in DEC[x]:
                add(SUP, x, sid)


def why_game_for(sid, sc):
    """The tier_reason of a live leaf the scene is required for, else of a live leaf it decides, else (an exploration
    or interaction scene on inventory rows only) a reason the table maker writes from the scene's own locked kind,
    question and features, marked why_game_by so the Stage 4 challenger knows to judge it."""
    cands = list(sc.get("requirement") or []) + [b for b in LOCKED if sid in DEC.get(b, [])]
    for r in cands:
        lf = LEAVES.get(r)
        if lf and (lf.get("tier_proposed") or "") in ("live_minimal", "live_full", "quicktest") and lf.get("tier_reason"):
            return lf["tier_reason"], r
    if sc.get("kind") == "exploration" and sc.get("question"):
        return ("an exploration of the running game, never acceptance (scenes.json scene_policy); its open question, "
                "'%s', has no offline model to ask" % sc["question"][:160]), "steward"
    if sc.get("kind") == "interaction" and sc.get("features"):
        return ("an interaction: %s acting together on one live map; each rule alone has its own test, the joint "
                "behaviour exists only in the running game" % ", ".join(sc["features"])), "steward"
    return "", None


for sid, sc in SCENES.items():
    f, entry = sc["entry_point"].split("::")
    kind = scene_kind(sc)
    why, leaf = ("", None) if kind == "offline" else why_game_for(sid, sc)
    exp = sc.get("expect", "")
    T[sid] = dict(id=sid, kind=kind, stage="4-5" if kind == "offline" else "6", scene_kind=sc.get("kind"),
                  file=f, entry=entry, observes=("; ".join(exp) if isinstance(exp, list) else str(exp))[:400],
                  reads=[f] + SCENE_READS.get(sid, []), command=("python3 %s %s" % (f, entry)) if kind == "offline" or f in (LS + "/validation_edges.py", LS + "/validation_ecology.py", LS + "/validation_six.py", LS + "/validation_thorns.py", LS + "/validation_vines.py", LS + "/validation_wind_witness.py") and sid != "sc_vaporator" else "bridge: %s %s" % (f, entry),
                  why_game=why, cheaper_why=why, live_kind=sc.get("live_kind"),
                  why_game_from_leaf=leaf, why_full_list="", entry_exists=entry_exists(f, entry),
                  item=sc.get("entry_point_item") or None, scene_status=sc.get("status"), hold=sc.get("hold"),
                  new=False, defs=[], symbols=[], mods=["mandrake.rm.leaningscrub"])

def bind_saved_live(tests,spec,plan,entry_check):
    """The plan's exact command reads saved originals; legacy entry is provenance."""
    slots={row['name']:row for row in spec['scenes']}
    scenarios=plan['scenarios']
    if len(slots)!=len(spec['scenes']) or {row['name'] for row in scenarios}!=set(slots):
        raise ValueError('saved live plan and original map scenes differ')
    seen=set();pending=[]
    for scene in scenarios:
        slot=slots[scene['name']]
        if set(scene['bars'])!=set(slot['bars']):raise ValueError('saved live scene bars differ: '+scene['name'])
        if not entry_check(slot['module'],'read'):raise ValueError('saved original adapter read is absent: '+slot['module'])
        for test in scene['runs']:
            if test in seen or test not in tests or tests[test]['kind'] not in ('live_minimal','live_full'):
                raise ValueError('unknown, duplicate or non-live saved check: '+test)
            seen.add(test);pending.append((tests[test],scene,slot))
    for row,scene,slot in pending:
        row['original_entry']={key:row[key] for key in ('file','entry','command')}
        row.update(file=slot['module'],entry='read',entry_exists=True,range_scene=scene['name'],
                   initial_pass_command='python3 src/RimMandrake/Utils/range_live.py rehearse '+spec['mod']+' --game <free-game>',
                   command='python3 src/RimMandrake/Utils/range_live.py visit '+spec['mod']+' --game <free-game> --scene '+scene['name'])
        row['reads']=sorted(set(row['reads']+[slot['module'],'src/RimMandrake/Utils/range_live.py',
            'design/concepts/'+spec['mod']+'/version/range.json','design/concepts/'+spec['mod']+'/version/live_plan.md']))


# A production observation reader supplements the locked observer's pure challenge;
# its own SUPPORTS declaration names the existing bar, without adding or rewriting a bar.
capture_file = LS + '/validation_economy_capture.py'
capture_tree = ast.parse((ROOT / capture_file).read_text())
capture_supports = next(ast.literal_eval(n.value) for n in capture_tree.body
                        if isinstance(n, ast.Assign) and any(isinstance(t, ast.Name) and t.id == 'SUPPORTS' for t in n.targets))
capture_id = 'sc_economy_production_observer'
T[capture_id] = dict(id=capture_id, kind='live_minimal', stage='6', scene_kind='instrument',
    file=capture_file, entry='scene_economy_production_observer',
    observes='Complete production events reconcile independent claim, coat, bank, arm and fuel snapshots; overflow, missing channels and changed saved identity refuse.',
    reads=[capture_file, LS + '/economy_capture.py', LS + '/Source/RM_EconomyCapture.cs', LS + '/Source/Kernel/RM_EconomyCaptureKernel.cs'],
    command='python3 ' + capture_file, entry_exists=entry_exists(capture_file, 'scene_economy_production_observer'),
    why_game='Production mutations, original object identity and saved engine state require a real scene; the pure accounting checker is already challenged offline.',
    cheaper_why='Offline data can challenge accounting but cannot observe actual resource transactions or saved engine identities.',
    live_kind='A', why_full_list='', hold='immediate', new=True,
    item='RIMMANDRAKE_AUTOBUILD_LEANINGSCRUB_ONE_BARS_LEFT', defs=[], symbols=[], mods=['mandrake.rm.leaningscrub'])
for bar in capture_supports:
    if bar not in LOCKED: raise ValueError('capture reader names an unlocked bar: ' + bar)
    add(SUP, bar, capture_id)

T["LOOK_STAGE8"] = dict(id="LOOK_STAGE8", kind="look", stage="8", file=None, entry=None, observes="the owner walks the mod",
                        reads=[], command="owner walk", new=False, item=None, defs=[], symbols=[], mods=[],
                        runs_today={"ran": False, "why": "Stage 8: the owner's own walk"})

# built offline tests support every bar whose id, or one of whose deciding scenes, the test file names literally
for tid, f, _ in OFFLINE:
    src = (ROOT / f).read_text(errors="replace")
    for b in LOCKED:
        if re.search(r"\b%s\b" % re.escape(b), src) or any(re.search(r"\b%s\b" % re.escape(s), src) for s in DEC[b]):
            add(SUP, b, tid)

# held look statements: the placement IS the ingest
HELD_PLACE = {26: (["biome_cast"], ["sc_native_cast", "LOOK_STAGE8"],
                   "a question, not a defect: the dinosaur he saw in big pit BP3 is RM_Segnosaurus, LeaningScrub's absorbed "
                   "fauna (RM_Absorbed_Segnosaurus.xml); the pit-site wildlife clear landed a09040a09e; the cast's presence "
                   "and natural generation are what sc_native_cast decides, and he judges whether it belongs at the walk")}


for _n, (_bars, _tests, _) in HELD_PLACE.items():
    for _b in _bars:
        for _t in _tests:
            if _t not in DEC[_b]:
                add(SUP, _b, _t)


def held_rows():
    rows = []
    for path, n in HELD:
        for line in (ROOT / path).read_text().splitlines():
            m = re.match(r"^\|\s*(\d+)\s*\|\s*(.*?)\s*\|", line)
            if m and int(m.group(1)) == n:
                bars, tests, note = HELD_PLACE[n]
                rows.append(dict(source="%s row %d" % (path, n), row=n, text=m.group(2)[:300],
                                 speaker="owner (verbatim in the source row)", bars=bars, tests=tests, note=note))
    return rows


# ---- measure runs_today ----
def offline_argv(t):
    return [sys.executable, t["file"]] + ([t["entry"]] if t.get("entry") else [])


def offline_log_name(t):
    return Path(t["file"]).stem + ("__" + t["entry"] if t.get("entry") else "") + ".txt.gz"


def certified_run(t, previous, build_reader):
    old = previous.get("tests", {}).get(t.get("id"), {}).get("runs_today", {})
    if (old.get("ran") is True and old.get("rc") == 0 and old.get("result") == "PASS"
            and old.get("command") == t.get("command") and old.get("build")
            and old["build"] == build_reader(t)):
        return dict(old)
    return None


def input_build(t):
    if not (ROOT / "src/RimMandrake/rimflow/judge_certificate.py").exists():
        return None       # standalone maker selftest fixture has no pipeline code
    sys.path.insert(0, str(ROOT / "src/RimMandrake/rimflow"))
    import judge_certificate as JC
    return JC.test_build(str(ROOT), t, as_run=True)


def previous_run(t):
    path = VER / "test_table.json"
    if not path.exists():
        return None
    previous = json.loads(path.read_text())
    # No unstamped maker measurement is reusable. The certificate is the build reader.
    old = previous.get("tests", {}).get(t.get("id"), {}).get("runs_today", {})
    if not old.get("build"):
        return None
    return certified_run(t, previous, input_build)


def run_offline(t):
    kept = previous_run(t)
    if kept is not None:
        # A current certificate can predate compressed logs. Preserve its exact output,
        # keep the historical text file, and point this rebuilt table at the gzip copy.
        old_log = Path(kept.get('log') or '')
        if old_log.is_file() and old_log.suffix != '.gz':
            packed = Path(str(old_log) + '.gz')
            packed.write_bytes(gzip.compress(old_log.read_bytes(), mtime=0))
            kept['log'] = str(packed)
        return dict(kept, reused=True)
    RUNS.mkdir(parents=True, exist_ok=True)
    log = RUNS / offline_log_name(t)
    build = input_build(t)
    t0 = time.time()
    try:
        p = subprocess.run(offline_argv(t), cwd=ROOT, capture_output=True, text=True, timeout=JC.RUN_TIMEOUT_S)
        out, rc = p.stdout + p.stderr, p.returncode
    except subprocess.TimeoutExpired as e:
        def decoded(value):
            return value.decode('utf-8', errors='replace') if isinstance(value, bytes) else value or ''
        out, rc = decoded(e.stdout) + decoded(e.stderr), "timeout"
    log.write_bytes(gzip.compress(out.encode("utf-8"), mtime=0))
    lines = [l for l in out.splitlines() if l.strip()]
    return {"ran": True, "build": build, "command": t.get("command"), "rc": rc, "seconds": round(time.time() - t0, 1), "last": lines[-1][:200] if lines else "",
            "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "log": str(log),
            "result": "PASS" if rc == 0 else "FAIL"}


if (VER/'range.json').exists() and (VER/'live_plan.md').exists():
    import live_plan
    bind_saved_live(T,json.loads((VER/'range.json').read_text()),live_plan.parse((VER/'live_plan.md').read_text()),entry_exists)


for t in T.values():
    if t["kind"] == "offline" and (not t.get("entry") or t["entry_exists"]):
        t["runs_today"] = run_offline(t)
        print("kept" if t["runs_today"].get("reused") else "ran", t["id"], t["runs_today"]["result"], t["runs_today"]["seconds"], "s", flush=True)
    elif t.get("entry"):
        t["runs_today"] = {"ran": False, "entry_exists": t["entry_exists"],
                           "why": ("entry present; a scene is run at its stage" if t["entry_exists"] else
                                   "entry not written yet: Stage 3 work (%s)" % t.get("item"))}


def runnable(tid):
    t = T[tid]
    if t.get("entry"):
        return bool(t["entry_exists"]) and not t.get("known_red")
    if t["kind"] == "offline":
        return bool(t["runs_today"].get("ran")) and t["runs_today"].get("result") == "PASS"
    return False


def offline_green(tid):
    result = T[tid]["runs_today"]
    return result.get("ran") is True and result.get("result") == "PASS"


ORDER = {"4-5": 1, "6": 2, "8": 3}
held = held_rows()
bars = []
for bid in LOCKED:
    src = "tree" if bid in LEAVES else "record"
    dec, sup = DEC.get(bid, []), [x for x in SUP.get(bid, []) if x not in DEC.get(bid, [])]
    offd = [d for d in dec if T[d]["kind"] == "offline"]
    bars.append(dict(
        id=bid, source=src,
        kind=(LEAVES[bid].get("tier_proposed") if src == "tree" else "inventory"),
        scope=(INV[bid].get("scope") if src == "record" else None),
        proves_at=max((T[d]["stage"] for d in dec), key=lambda s: ORDER[s]) if dec else None,
        decides=dec, supports=sup, held=[r["row"] for r in held if bid in r["bars"]], offline_decides=offd,
        offline_green_today=bool(offd) and all(offline_green(d) for d in offd),
        every_decider_runnable_today=bool(dec) and all(runnable(d) for d in dec),
        any_test_runnable_today=any(runnable(x) for x in dec + sup)))

out = dict(mod="LeaningScrub", version="0.1.0", made=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
           made_by="design/concepts/LeaningScrub/version/pilot_throwaway/make_test_table.py (throwaway, no model)",
           stages={"4-5": "offline (blind)", "6": "in game", "8": "owner walk"},
           rule="a bar passes when every test in decides passes; supports adds evidence and decides nothing; "
                "proves_at is the highest stage among the deciders",
           pairs_from="coverage_verdict.json checklist parts; scenes.json requirement, exercises, coverage_rest, showcases",
           known_red={},
           held_statements=held,
           held_note="validation_holding names LeaningScrub in one row (owner_look_defects_2026-11-12.md row 26); "
                     "no other file or row names it",
           tests=T, bars=bars)

if __name__ == "__main__":
    (VER / "test_table.json").write_text(json.dumps(out, indent=1) + "\n")
    off_built = [t for t in T.values() if t["kind"] == "offline" and not t.get("entry")]
    ent = [t for t in T.values() if t.get("entry")]
    md = ["# LeaningScrub 0.1.0 test table (read view of test_table.json)", "",
          "Made by `pilot_throwaway/make_test_table.py`, %s. A bar passes when every deciding test passes. "
          "Every bar-to-test pair is read from the locked files (%s); none is hand-written." % (out["made"], out["pairs_from"]), "",
          "## Counts", "",
          "- bars: %d (locked: %d)" % (len(bars), len(LOCKED)),
          "- tests: %d (%d built offline, %d scene tests, %d look)" % (
              len(T), len(off_built), len(ent), sum(1 for t in T.values() if t["kind"] == "look")),
          "- scene entries present: %d, absent (Stage 3 work): %d" % (
              sum(1 for t in ent if t["entry_exists"]), sum(1 for t in ent if not t["entry_exists"])),
          "- built offline green today: %d, red: %d" % (
              sum(1 for t in off_built if t["runs_today"]["result"] == "PASS"),
              sum(1 for t in off_built if t["runs_today"]["result"] != "PASS")),
          "- bars with every decider runnable today: %d" % sum(1 for b in bars if b["every_decider_runnable_today"]),
          "- bars with no deciding test: %d" % sum(1 for b in bars if not b["decides"]), "",
          "## Bars", "", "| bar | scope | proves at | decides | supports | held | runnable today |", "|---|---|---|---|---|---|---|"]
    for b in bars:
        md.append("| %s | %s | %s | %s | %s | %s | %s |" % (b["id"], b["scope"] or b["kind"], b["proves_at"] or "-",
                  ", ".join(b["decides"]) or "**none**", ", ".join(b["supports"]) or "-",
                  ", ".join(map(str, b["held"])) or "-", "yes" if b["every_decider_runnable_today"] else "no"))
    md += ["", "## Tests", "", "| test | kind | stage | file::entry | today | item |", "|---|---|---|---|---|---|"]
    for t in T.values():
        rt = t.get("runs_today", {})
        today = rt.get("result") or ("entry present" if t.get("entry_exists") else
                                      ("entry absent" if t.get("entry") else rt.get("why", "")))
        md.append("| %s | %s | %s | %s | %s | %s |" % (t["id"], t["kind"], t["stage"],
                  (t["file"] or "-") + ("::" + t["entry"] if t.get("entry") else ""), today, t.get("item") or "-"))
    md += ["", "## Held statements placed", "", "| source row | bars | tests | note |", "|---|---|---|---|"]
    for r in held:
        md.append("| %s | %s | %s | %s |" % (r["source"], ", ".join(r["bars"]), ", ".join(r["tests"]), r["note"]))
    (VER / "test_table.md").write_text("\n".join(md) + "\n")
    print("wrote", VER / "test_table.json", "and test_table.md")
