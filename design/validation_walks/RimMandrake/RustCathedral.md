# RimMandrake: the Rust Cathedral — validation walk
subject: src/RimMandrake/RustCathedral  (packageId `mandrake.rm.rustcathedral`)
deps: `sarg.alphabiomes` (floor and world icon pixels), `mandrake.rm.creaturebehaviors` (roach eat-cleanable node)
list: biomes tier; when folded into mandrake.rm.biomes it is active under the composed name 'RimMandrake: Baroque Biomes' (reads here are by def name, Harmony id and settings type)
status-hint: RUST_CATHEDRAL_FIRST_SCRIPT_1 — mechanoid plateau biome plus the absorbed Hum and Walls kits and the roaches; first script drafted, never run live

Sources: `src/RimMandrake/RustCathedral/About/About.xml` description, `Defs/**`, `Source/RustCathedral/RM_RustCathedralMod.cs`, `Source/Hum/*`, `Source/Walls/*`, item `RUST_CATHEDRAL_MECHANICS_1`.

## must be true
- The Worn Bit: a lone worker adds nothing and two do; band 2 stops the work; completion leaves one drill head, one active quest and one yard of the refurbisher faction. → worn_bit.stage1_lone_worker_two_workers_band_stop_quest_yard
- The Worn Bit: delivering the head starts the set timer; attacking the yard ends the quest with the head lost. → worn_bit.yard_timer_and_attack_ends_quest
- The Worn Bit: with any one part missing the restoration refuses, naming it. → worn_bit.restoration_refuses_naming_the_missing_item
- The Worn Bit, keep: player faction, no mechanitor state, stops digging after 5 days unserviced, never hostile; the dig area counts down and a sacred cell records sacrilege. → worn_bit.keep_branch, worn_bit.kept_dig_counts_down_and_sacred_cell_recorded_free_bore_plate_only
- The Worn Bit, free: no faction, no dig gizmo, plain plate only. → worn_bit.free_branch
- Every def the mod ships (biome, terrain, gen steps, bolts, roaches, eel, walls, attitude def, hum sounds, coolant hediff, drill-response incident) loads and resolves; a bogus name reads notFound. → defs_resolve.every_shipped_def_resolves, defs_resolve.namespaced_attitude_def_resolves
- Every Mod Settings field of the three settings classes (own, Hum, Walls) round-trips through the bridge and the absorbed fields are Scribed by the one registered settings class. → settings_roundtrip.settings_probe_finds_fields_in_all_three_classes
- `RM_RustCathedral` has animalDensity > 0 so its roster (roach, mecharat, living bolt) can spawn at all. → biome_wiring.animal_density_positive_and_deep_read_succeeds
- The biome carries its roster, the coolant-eel fish type and the two forced rock types. → biome_wiring.roster_fish_and_rock_rows_present
- The biome has NO wild plants (ruled zero, frozen sheet ban 7, never a gap). → biome_wiring.wild_plants_stay_empty_ruled_zero
- The two wall scatter steps are on the shared map generator so a generated Cathedral map lays its wall tiers. → biome_wiring.wall_scatter_steps_on_map_common_base
- The hum attitude def targets this biome with four thresholds (five bands). → hum_attitude.attitude_def_targets_this_biome
- The deep-scan live pattern metal gate, the watched-bolt hooks, the eel catch hook and the infestation replacement are installed as Harmony patches. → harmony_gates.CompDeepScanner_ChooseLumpThingDef_patched_by_rustcathedralwalls, harmony_gates.Pawn_Kill_patched_by_rustcathedralhum, harmony_gates.WaterBodyTracker_Notify_Fished_patched_by_rustcathedralhum, harmony_gates.IncidentWorker_DeepDrillInfestation_CanFireNowSub_patched_by_rustcathedralhum
- The roach cleans only while `roachCleaningEnabled` is on: its think tree wraps the eat-cleanable node in the toggle node. → roach_gate.think_tree_carries_cleaning_toggle_node
- Bolts dance with the hum and freeze first at the worst band. → UNCOVERED: needs a generated Cathedral map or a bolt plus an attitude read tool, and game time (map_mechanics.bolts_dance_and_freeze_with_the_hum records UNMEASURED)
- Killing a bolt irritates the hum silently. → UNCOVERED: no tool reads the attitude value
- Coolant eel catches carry a consequence. → UNCOVERED: needs a fishing job on a generated map
- The deep-drill response replaces the vanilla infestation. → UNCOVERED: fire_incident dry-run cannot give an honest read
- Deck plate, dead smartsteel and the sacred wall are laid at mapgen. → UNCOVERED: no row reads the wall scatter of a generated map yet (`live_site.py --biome RM_RustCathedral` makes the map)
- While a line-cycle rolls, the hum shows one band lower in bands 1 to 3 and the worst band stays; with its switch off nothing rolls, and switching it off mid-roll gives the band back. → base_finish.line_cycle_lowers_bands_one_to_three_by_one_and_leaves_the_worst, base_finish.line_cycle_off_never_rolls_and_leaves_the_band, base_finish.line_cycle_switched_off_mid_roll_gives_the_band_back
- Dried-out strays lie within 8 cells of the edge of a fresh Cathedral map, none of them alive; with the switch off there are none. → base_finish.strays_lie_dried_out_at_the_edge_and_none_lives, base_finish.strays_off_leaves_no_strays
- Living coolant eels are in the canals of a fresh Cathedral map and stay on water; with the switch off there are none. → base_finish.eels_live_in_the_canals_and_stay_on_water, base_finish.eels_off_leaves_no_eels
- Droid commentary stays silent with `commentaryEnabled` off, falls back to the any-stage pool with `stageKeyedCommentaryEnabled` off (shipped default), fires each stage's pool (0 WARY through 3 REVEALED) on band transitions with `stageKeyedCommentaryEnabled` on, and respects the 12-hour cooldown. → commentary_pools.commentary_off_stays_silent_on_band_transition, commentary_pools.stage_keyed_off_uses_any_stage_pool, commentary_pools.stage_keyed_on_fires_each_stage_pool, commentary_pools.commentary_cooldown_suppresses_immediate_repeat
- Stage-to-hum baseline: stage 0 (WARY) flattens the displayed hum band to 0 while raw band stays untouched and dark flip returns immediately to WARY-flat; stage 1 (TOLERATED) widens the displayed hum band and recovers irritation faster than WARY; stage baseline state survives save and load. → stage_hum_bridge.wary_stage_flattens_display_band_and_dark_flip_returns_to_flat, stage_hum_bridge.tolerated_stage_widens_band_range_and_accelerates_recovery, stage_hum_bridge.stage_baseline_survives_save_and_load
- The hum drains Forsaken goodwill at the worst band. → UNCOVERED: needs hours of game time and a faction relation
- Roaches seek filth to eat. → UNCOVERED: needs a spawned roach, filth and ticks; wiring is read in roach_gate

## the walk
Run `src/RimMandrake/RustCathedral/validation.py` (static: `python3 validation.py`); live via the modcheck suite on a tier that loads `mandrake.rm.biomes` (or the standalone mod). Reads are by def name, so the composed name does not matter.

## north star
state: DRAFT
validated-hash:

### the experience  (OWNER'S WORDS)
"A maze built by minds you'll never meet, still guarded by their machines. Salvage paradise with a temper."
(chosen by the owner from drafted options, by question card, 2026-10-20)

No owner north-star bars are drafted for this mod yet.

## anti-guessing notes
RULED OUT: "a zero-tile biome is a defect" — the planet is painted once at the end (BIOME_PAINT_ONCE_AT_THE_END_1); no check reads a tile count.
RULED OUT: "empty wildPlants is a gap" — ruled zero (frozen sheet hard ban 7, roster flora_purged); biome_wiring guards that it stays empty.
RULED OUT: "the roaches belong to the hum mechanics" — owner 2026-09-07: leave them out for now; the roach gate reads only the cleaning toggle.
RULED OUT: "a second GetSettings<T>() persists the absorbed kits" — Verse.Mod caches one instance (RUSTCATHEDRAL_SETTINGS_DOUBLE_READ_BUG_1); static_checks asserts every absorbed field is Scribed by the one registered class.
