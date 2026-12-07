# Live plan: ExplosiveKnockback 0.3.0

The smallest set of dense scenarios that decides every locked bar, written after the build and the offline tests are complete and before any live test (`CLAUDE.md` §The test is built with the item; the live tests come last). One scenario stages one place or batch where many bars act on one small-list session (`design/concepts/ExplosiveKnockback/version/small_list.json`, tier `explosiveknockback_visit`). No scenario stages a raid. Write each PASS and FAIL reading before the run.

version: 0.3.0

## Scenarios

| scenario | runs | bars | PASS reads | FAIL reads |
|---|---|---|---|---|
| `pawn_flight_and_obstacles` | sc_mortar_throw, sc_over_sandbags, sc_pawn_arc, sc_pawn_arc_carried_thing, sc_spared, sc_mass_and_power, sc_recovery, sc_wall_stop, sc_pawn_hits_pawn, sc_pawn_arc_bruise_sizes, sc_pawn_land_on_pawn_sizes, sc_pawn_arc_sandbag_no_contact, sc_door_water, sc_shield | people_thrown_three_cells, inv_hook, pawn_flight_arc, inv_pawn_flyer, carried_thing_own_arc, the_spared, inv_who_is_spared, inv_pit_floor_goods_stay, inv_big_corpse_spared, heavier_flies_less, inv_creature_mass_limit, inv_blast_power_damage, recovery_immunity, inv_recovery, wall_stops_dead, pawn_hits_pawn_stops, collision_bruise_by_size, no_impact_without_contact, doors_and_deep_water_stop, shield_belt_holds, inv_shield | All pawn-throw, arc, carried-thing own-arc, spared-state (heavy creature, in-pit, carrying-pawn, in-bed, flying, heavy corpse, pit-floor stack/corpse), mass-and-power scaling, recovery immunity, wall/door/deep-water/pawn stops, size-scaled collision and land-on-pawn bruises, sandbag no-contact, and shield-belt rows read PASS on tier `explosiveknockback_visit` with 0 new Player.log errors. | Any row reads FAIL or UNMEASURED, a spared pawn/corpse/pit-floor stack moves, a carried stack stays glued to the flyer or duplicates, a pawn behind an uncrossed sandbag takes impact, a wall/door/water/shield stop misses its journal reason or bruise/damage rule, or any new Player.log error fires. |
| `goods_storage_and_weapons` | sc_storeroom_mortar, sc_storeroom_mortar_rebound_legs, sc_goods_obstacles, sc_killed_thrown, sc_all_fly_no_cap, sc_open_storage, sc_closed_containers, sc_heavy_knock, sc_blast_kinds, sc_only_explosions, sc_lookup, sc_lookup_sources | goods_arc_spin_rebound, no_teleport, inv_items_teleport, inv_goods_fly, rebound_goes_shorter, inv_killed_corpse, every_good_moves, inv_caps, inv_too_weak_skip, open_shelf_scatters, inv_shelf_skip, closed_container_holds, inv_closed_guard, inv_container_shove, heavy_stack_knocks, inv_heavy_knock, every_harmful_blast_throws, inv_which_blasts, only_explosions_throw, per_weapon_tuning, inv_weapon_ext_fields | All goods wild-flight, shorter-rebound-legs (`V_SHORTER`, `V_RESTS`), goods obstacles (door rebound, sandbag hop, deep-water stop), killed-corpse throw without despawn-spawn teleport, uncapped all-fly (`>40` throws, 0 `cap_` skips), open-shelf scatter, closed-container protection and container shove, heavy-stack blunt/stagger vs light cloth pass-through, blast-kind strengths (Bomb 100%, Flame 50%, harmless 0%, unpatched harmful 100%), melee/bullet no-throw, and weapon/projectile/damageDef lookup precedence rows read PASS with 0 new Player.log errors. | Any row reads FAIL or UNMEASURED, any good or corpse despawns and respawns at another cell, a `cap_` skip fires, a rebound leg does not shorten or fails to rest, closed-container contents scatter, an open shelf holds goods, melee/bullet logs a knockback request, or lookup source order disagrees with the extension hierarchy. |
| `pits_hoses_and_gas` | sc_gas_chain, sc_gas_chain_pawn_on_cover, sc_cauldron_gas, sc_cover_breaks, sc_pit_fall, sc_pit_enemy, sc_pit_fetch, sc_no_careless_fall, sc_hose_drop | gas_goes_clump_by_clump, no_teleport, inv_items_teleport, inv_gas_chain, gas_shoves_pawn_on_pit_cover, our_gases_burn, inv_gas_tags, blast_breaks_pit_cover, inv_pits_receive, thrown_into_pit_falls, pit_goods_fetched, inv_pit_floor_haul, no_careless_fall, hose_drops_at_takeoff, inv_hose_drop | All FlowWorks and Cauldron interaction rows read PASS: gas bursts fire clump-by-clump in distance order (goods shove <=2 cells, colonist on intact cover shoved 1 cell without breaking cover), tagged gas sources match census, blasts break pit covers and drop riders/goods into open pits with throw-journaled descents, colonists walk around pits without careless falls, hauler fetches pit-floor stack and corpse via lowered ladder while raised-ladder control stays put, and a thrown hose carrier drops its connected hose at takeoff. | Any row reads FAIL or UNMEASURED, gas bursts all at once or breaks a pit cover or fails to shove a cover pawn, a careless walk descends a pit, pit-floor haul fails or escapes a raised-ladder control pit, a thrown carrier keeps the hose in flight or disconnects it, or any new Player.log error fires. |
| `blast_show_and_handoff` | sc_blast_show | every_harmful_blast_throws, blast_show_fire_and_flash, blast_show_screen_shake, blast_show_air_ripple, blast_show_crater_scar, blast_show_scales_with_damage, blast_smoke_and_soot_are_ignitions | Grenade, mortar and antigrain-class blasts on soil and stone read PASS on fire/flash, distance-and-damage scaled camera shake (and 0 shake at slider none), air ripple ring, crater/scorch scar lifecycle and cleaning, and damage scaling, with art-judge keep on captures; with Ignition absent ExplosiveKnockback emits zero smoke or soot (handoff to Ignition 0.2.0 holds) and 0 new Player.log errors fire. | Any show element is missing, flat across damage sizes, fails art-judge review, or ExplosiveKnockback emits its own smoke or soot flecks/filth/hediffs, or any new Player.log error fires. |
| `settings_and_switches` | sc_settings_off, sc_settings_sweep, sc_settings_sweep_show_switches | people_thrown_three_cells, settings_scale_and_switch, inv_settings, inv_mass_limit_skip, blast_show_switches_off_clean | Master-off produces 0 requests and 0 launches; every settings-sweep toggle and slider alters only its own outcome (strength, caps, creature/item/corpse/downed/animal/mech switches, mass limit, closed guard, container shove, heavy knock, flying goods, gas chain, fire-half, unpatched harmful default 100%) and restores cleanly; each kept blast-show switch turns off cleanly without altering knockback throw distances, with 0 new Player.log errors. | Any switch leaks into another lane, fails to restore after the scene, leaves knockback active when master is off, alters throw cells when a show switch is toggled, or triggers any new Player.log error. |
| `save_reload_in_air` | sc_save_in_air | walk_storeroom_raid, landing_impact_survives_reload | Mid-flight save 2 ticks after blast and two fresh reloads agree with the live arm at save tick + 10: every staged good is counted once with no duplication or loss (`SA_EACH_ONCE`, `SA_LANDED`), airborne flights continue and land with their exact counts, and saved `landingImpactFactor` survives reload (a zero-impact throw stays zero-bruise after reload) with 0 new Player.log errors. | Any staged thing duplicates, vanishes or changes count across reload, airborne flights drop on load, `landingImpactFactor` resets to default on reload, or any new Player.log error fires. |
| `frame_budget_and_probe` | sc_frame_probe_check, sc_barrage_perf, sc_walk_frames | frame_time_probe, barrage_frame_budget, inv_perf_all_fly, walk_storeroom_raid | Frame-probe self-check records one row per frame with in-air counts and detects the >=100 ms sleep spike; barrage p99 inside the 0.9-8.25 s window is <=50 ms (and full-list baseline 21.7 ms + session delta <=50 ms); 21-pair interleaved walk-colony frame arms (`--frames-only`, no raid) both read MEASURED with mod-on p99 within 10% of mod-off p99 and 0 new Player.log errors. | Frame probe drops rows or misses the sleep spike, barrage p99 exceeds 50 ms, either walk frame arm reads UNMEASURED, mod-on p99 exceeds mod-off p99 by more than 10%, or any new Player.log error fires. |

## Matrix

| bar | decided by |
|---|---|
| inv_kernel | offline: T_KERNEL, offline: T_FUZZ |
| inv_hook | pawn_flight_and_obstacles |
| inv_pawn_flyer | pawn_flight_and_obstacles |
| inv_which_blasts | goods_storage_and_weapons |
| inv_items_teleport | goods_storage_and_weapons, pits_hoses_and_gas |
| inv_shelf_skip | goods_storage_and_weapons |
| inv_who_is_spared | pawn_flight_and_obstacles |
| inv_shield | pawn_flight_and_obstacles |
| inv_recovery | pawn_flight_and_obstacles |
| inv_caps | goods_storage_and_weapons |
| inv_settings | settings_and_switches |
| inv_pits_receive | pits_hoses_and_gas |
| inv_pit_floor_haul | pits_hoses_and_gas |
| inv_hose_drop | pits_hoses_and_gas |
| inv_proof_scenes | offline: T_SCRIPT, offline: T_PROOFGATE, offline: T_RESTORE |
| inv_gas_chain | pits_hoses_and_gas |
| inv_goods_fly | goods_storage_and_weapons |
| inv_closed_guard | goods_storage_and_weapons |
| inv_container_shove | goods_storage_and_weapons |
| inv_heavy_knock | goods_storage_and_weapons |
| inv_gas_tags | pits_hoses_and_gas |
| inv_perf_all_fly | frame_budget_and_probe |
| inv_weapon_ext_fields | goods_storage_and_weapons |
| inv_killed_corpse | goods_storage_and_weapons |
| inv_pit_floor_goods_stay | pawn_flight_and_obstacles |
| inv_big_corpse_spared | pawn_flight_and_obstacles |
| inv_mass_limit_skip | settings_and_switches |
| inv_too_weak_skip | goods_storage_and_weapons |
| inv_creature_mass_limit | pawn_flight_and_obstacles |
| inv_blast_power_damage | pawn_flight_and_obstacles |
| carried_thing_own_arc | pawn_flight_and_obstacles |
| collision_bruise_by_size | pawn_flight_and_obstacles |
| blast_show_fire_and_flash | blast_show_and_handoff |
| blast_show_screen_shake | blast_show_and_handoff |
| blast_show_air_ripple | blast_show_and_handoff |
| blast_show_crater_scar | blast_show_and_handoff |
| blast_show_scales_with_damage | blast_show_and_handoff |
| blast_show_switches_off_clean | settings_and_switches |
| gas_shoves_pawn_on_pit_cover | pits_hoses_and_gas |
| no_impact_without_contact | pawn_flight_and_obstacles |
| rebound_goes_shorter | goods_storage_and_weapons |
| landing_impact_survives_reload | save_reload_in_air |
| blast_smoke_and_soot_are_ignitions | blast_show_and_handoff |
| people_thrown_three_cells | pawn_flight_and_obstacles, settings_and_switches |
| pawn_flight_arc | pawn_flight_and_obstacles |
| the_spared | pawn_flight_and_obstacles |
| heavier_flies_less | pawn_flight_and_obstacles |
| recovery_immunity | pawn_flight_and_obstacles |
| hose_drops_at_takeoff | pits_hoses_and_gas |
| wall_stops_dead | pawn_flight_and_obstacles |
| pawn_hits_pawn_stops | pawn_flight_and_obstacles |
| doors_and_deep_water_stop | pawn_flight_and_obstacles |
| shield_belt_holds | pawn_flight_and_obstacles |
| goods_arc_spin_rebound | goods_storage_and_weapons |
| every_good_moves | goods_storage_and_weapons |
| open_shelf_scatters | goods_storage_and_weapons |
| closed_container_holds | goods_storage_and_weapons |
| heavy_stack_knocks | goods_storage_and_weapons |
| every_harmful_blast_throws | goods_storage_and_weapons, blast_show_and_handoff |
| only_explosions_throw | goods_storage_and_weapons |
| per_weapon_tuning | goods_storage_and_weapons |
| gas_goes_clump_by_clump | pits_hoses_and_gas |
| our_gases_burn | pits_hoses_and_gas |
| blast_breaks_pit_cover | pits_hoses_and_gas |
| thrown_into_pit_falls | pits_hoses_and_gas |
| pit_goods_fetched | pits_hoses_and_gas |
| no_teleport | goods_storage_and_weapons, pits_hoses_and_gas |
| no_careless_fall | pits_hoses_and_gas |
| settings_scale_and_switch | settings_and_switches |
| barrage_frame_budget | frame_budget_and_probe |
| frame_time_probe | frame_budget_and_probe |
| walk_storeroom_raid | save_reload_in_air, frame_budget_and_probe |

## Why 7 scenarios and not fewer

- `pawn_flight_and_obstacles`, `goods_storage_and_weapons`, and `pits_hoses_and_gas` partition the 35 single-load physics, storage, weapon-lookup, FlowWorks pit/hose, and Cauldron gas checks into three dense batches on the single `explosiveknockback_visit` tier (matching the `knockback_runner.py` and `scene.py` harnesses without cross-lane contamination).
- `blast_show_and_handoff` stages dedicated visual captures for art-judge review and checks the 0.3.0 smoke/soot handoff to Ignition.
- `settings_and_switches` toggles every mod setting (including master-off and blast-show switches) in isolation so flipped switches cannot spoil other scenarios.
- `save_reload_in_air` saves mid-flight and reloads twice to verify persistence of flights and `landingImpactFactor`.
- `frame_budget_and_probe` runs real-time frame timing (`barrage_perf` and 21 interleaved mod-on/mod-off pairs of `walk_storeroom_raid --frames-only`, no raid) in isolation so no other staged scene perturbs frame p99.
- `inv_kernel` and `inv_proof_scenes` are decided wholly offline (`T_KERNEL`, `T_FUZZ`, `T_SCRIPT`, `T_PROOFGATE`, `T_RESTORE`).
