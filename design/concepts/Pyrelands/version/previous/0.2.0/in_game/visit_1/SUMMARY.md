# Pyrelands 0.2.0, Stage 6 visit 1 (ArchSmall)

Driver: detached BENCH helper, item RIMMANDRAKE_DRIVE_PYRELANDS_IN_GAME_ACCEPTANCE_VISIT_ONE, 2026-11-29 03:23 to 13:40 PST.
Game: ArchSmall, tier `pyrelands` (19 mods, all five DLC). Walk build: Pyrelands at 720a3efbce, composed folder mod hash
3e98ad7e. Sites: my fixture NS_Pyrelands_site_1_417df172fdb5_v020v1small (tile 190, gate B CLEAN) and the registered site
NS_Pyrelands_site_1_417df172fdb5_visit5 (tile 1496) that the four 0.2.0 scenes load themselves.

## Result [measured]

42 of 42 stage-6 checks PASS in their last row, and the build match counts all 42 on the walk build. P_gate left the table
(below). fire_catches (kind B, 2 of 3): 2 SUCCESS of 2 valid opportunities on the walk build (heads 85 vs 46 and 45),
each blind-judged a walking line. Every visual clause has a blind GPT reading in `evidence/judges/`.

## Two mod faults, fixed in the sitting (each: test red on the parent, green on the fix, the checks it touches run again)

| fault | cause | fix | red / green |
|---|---|---|---|
| grass not drawn under deep ash (the 2026-11-16 defect, bar grass_still_seen_under_ash) | MovingDunes, composed into the same package, stamps hideAtSnowOrSandDepth 0.55 on every plant def left at vanilla's 99999; 9df96a1a4f had left both grasses there (live get_defs: 0.55) | e9c73fc708: both grasses state 9999 | selftest_pyrelands_grass_hide_depth red/green; live deep pair judged FAIL at 0.748 and 0.589 on the parent, PASS at 0.584 and 0.647 on the fix |
| fire-hawk 'GotoWander ... curToilIndex=1 but only has 0 toils' error in long play | the carry-ember driver ended its job from the take toil's pre-init action; vanilla then reads the cleared toils (jawa/job_trace caught the stack) | 720a3efbce: the check moves to the toil's initAction | selftest_pyrelands_preinit_endjob red/green; scripts/hawk_burnt_source.py 2 out-of-range reads on the parent, 0 on the fix; roofed grass on the fix with the trace armed: 0 |

Fresh readers filed: RIMMANDRAKE_READ_FIX_E9C73FC708_WITH_FRESH_EYES, RIMMANDRAKE_READ_FIX_720A3EFBCE_WITH_FRESH_EYES. Both new
offline checks are deciders in the test table (T_GRASS_HIDE_DEPTH_OFFLINE, T_PREINIT_ENDJOB_OFFLINE), red-seen recorded.

## Wrong checks and scenes, repaired, each seen FAIL on a plant and PASS on the real build

| check | class | cause | plant (FAIL) |
|---|---|---|---|
| P_furnace_room | SITE | marble outcrop: the rock-roof collapse queue holed the new room; _open_ground + 5-tick settle | furnaceThermalEnabled off |
| sc_firehawk far rows | SITE | the fixed plot refused grass; _open_ground | PYRE_PLANT_FARHAWK_NO_SEEK |
| sc_fire_sense roster row | HARNESS | asked 0.1.0's biome coupling; 0.2.0's gate leaves the biome out (474c9d6807) | PYRE_PLANT_ROSTER_GATES (0.1.0's coupling) |
| sc_scorchfruit | SITE | site colonists walked to the lit pad; off-burn rect on a geyser | PYRE_PLANT_OFFBURN_TOGGLE_IGNORED, _SCORCHFRUIT_UNBURNED |
| sc_flamefang_venom | SITE | the doctor's random Medicine skill gave a near-zero tend | PYRE_PLANT_VENOM_TEND_WRONG_PATIENT |
| sc_heat_dome | SITE | the standing capture missed the surfaced ashwallow | the first run's empty frame |
| sc_burn_line_walks off-control | SITE | sparks in flight landed after the extinguish (jawa/fire_journal: Spark.Impact) | PYRE_PLANT_BURNLINE_TOGGLE_IGNORED (43 fires) |
| sc_firefoam_sprayer | SITE | a harvester whose backstory disables Plants | PYRE_PLANT_RING_GAP |
| sc_fire_catches_and_runs | SITE | a planted corridor still a firebreak; wild animals in the corridors | PYRE_PLANT_FCR_SHIPPED_AT_MIN (45 vs 46) |
| the four 0.2.0 scenes | APPARATUS (runner) | my runner loaded my fixture; the scenes load the registered site | (runner only) |

## Apparatus fault of my own

scripts/scorch_burn_probe.py left the five isolation switches off at ~05:13 (mod settings are global); found by gate A 3.3 at
08:15, restored, every run it touched classed APPARATUS and run again; lesson filed.

## Removed

P_gate (decided no bar): 0.2.0's gate has no ShellPresent/ShellOn, so it read UNMEASURED on Steve2, Steve1 and ArchSmall.
Record in polish.md; gate_live_proof.py stays (record.json cites it) with a retired note.

## New bridge instruments (generic, built test-first live)

jawa/fire_journal (80f925d17b): who made each Fire. jawa/job_trace (fab6bdea91): the moment a driver reads a toil it does
not have, with the stack. Both lazy, HOOKS.md rows, tool_schemas refreshed.

## Owed cases

- Problem RIMMANDRAKE_CATCH_PYRE_SWITCH_LABEL_NAMING_BIOME_DECIDERS_GREEN: sc_fire_sense, sc_ashwallow, sc_burn_line_walks PASS on the walk build; in game the biome's roster toggle off leaves the fire-sense gate on (the fixed behaviour).
- Problem RIMMANDRAKE_CATCH_PYRE_BONUSAT_SKIPS_SWITCH_SWEEP_GREEN: sc_fire_sense PASS; P_gate cannot read 0.2.0's gate and left the table.
- PF_CALLER_RAIN_WATERS_UNDER_ROOF: sc_burn_compounds keeps pad A roofed and dry while black rain waters B; a fault that waters under the roof makes A grow like B and the "wet fresh out-grows dry fresh" row FAIL [guess ~80%; not run as a plant].
- PF_CALLER_BONUS_SWITCH_IGNORED: sc_burn_compounds reads ProbeCell with freshBurnBonusEnabled off once (wet fresh must then equal wet old): it would see it [guess ~85%; not run].
- PF_DIG_IGNORES_SWITCH: no in-game check reads the dig switch (sc_sand_shovel digs with it on): it would not have been seen [guess ~70%].
- Lane 1 not_kernel rows (the 42 listed): settled by their scenes' rows on this build, all PASS.
- The UNRUN list (unrun.jsonl): every named check has a row on this build; sc_walk and sc_full_list_smoke are not in the 0.2.0 table.
- The six earlier rows nobody classed (early_rows.jsonl): classed (five COULD NOT LOOK: 0.1.0 takes and planted readings; one ENVIRONMENT FAULT with its spoiled_by).
- Oversized scenes: cheaper_why written for P_scorchfruit_spoils (not rerun; a PASS row of this visit stands, ArchBig) and sc_three_skies.

## The labelled savegame

`D:\ClaudeWork\rimmandrake\instances\b\Saves\PYRELANDS_0.2.0_VISIT1_WALK_SIGNED.rws` (ArchSmall, small list): 8 signed
stations, every cell labelled new since his last look (look_cells/PYRELANDS_0.2.0_VISIT1_WALK_SIGNED.json), the roofed-grass
station with its START twin (walk_twins check ok), 16 creature pens, Cassandra Peaceful. Smoke companion:
`D:\ClaudeWork\rimmandrake\instances\b\Saves\PYRELANDS_0.2.0_VISIT1_WALK_SIGNED_SMOKE.rws`. Staged on the e9c73fc708 build;
the walk build since adds 720a3efbce (the fire-hawk fix), which changes no station. Every capture looked at
(evidence/walk/*.jpg; PNG originals in D:\ClaudeWork\rimmandrake\showings\pyre020_visit1_walk). ArchSmall's Saves were
backed up first: D:\ClaudeWork\backups\rimmandrake\archsmall_saves_before_pyre020_visit1_20261129T1002.

## Limits

- Visual clauses are one blind GPT reading each (this run starts no subagents).
- The walk save was staged before 720a3efbce; its stations hold no fire-hawk carry.

## Progress
- 03:27 PST: precondition `in_game 0.2.0` holds; item claimed; ArchSmall bridge taken. SteveDesktop lane rows (P_firefoam_aim PASS, P_gate UNMEASURED, four chain rows COULD NOT LOOK as off-tier) already in rows.jsonl.
- 03:46 PST: ArchSmall on tier pyrelands (19 mods), companion deployed (--gm), UtinniPatches drift deployed (RUT_FleetFlier.xml) and restarted; gate A CLEAN; fresh site NS_Pyrelands_site_1_417df172fdb5_v020v1small (tile 190), gate B CLEAN. Batch 1 (short chains) running via scripts/runner.sh.
- 04:34 PST: batch 1 (28 short chains + 2 scripts) done: all PASS but firehawk far-hawk rows (2 FAIL), furnace_room (FAIL), fire_sense_roster_toggle_off (FAIL), scorchfruit_fire_born (UNMEASURED: a site colonist burned, governor stop), P_gate (UNMEASURED: getters gone in 0.2.0).
- 05:05 PST: three wrong checks repaired, each red on its plant and green on the real build: furnace_room (SITE: marble outcrop's rock-roof collapse queue holed the new room; _open_ground + 5-tick settle), firehawk far plot (SITE: unfertile fixed plot; _open_ground), fire_sense roster row (HARNESS: 0.2.0's gate leaves the biome toggle out, check inverted).
- 05:50 PST: scorchfruit: first run's burn traced (APPARATUS: after plant_census's day a site colonist took GoSwimming to the lit pad's edge; probe evidence/scorch_burn_probe_after_census.json); site colonists now drafted through the burn; off-burn control moved off a SteamGeyser (SITE). Real run all PASS; offburn and unburned plants each FAIL. P_gate: getters gone in 0.2.0 (HARNESS, no bar needs it).
- 07:25 PST: fire_catches stage repaired (SITE, f0e290da47); fire_catches 3 and 4 SUCCESS (heads 87, 85 vs 46; blind GPT judge YES both). Smoke, roofed grass, grass-under-ash light pair PASS with judges; grass-under-ash deep pair FAIL by the judge (no grass drawn at median depth 0.75): diagnosing. Venom tended-vs-untended FAIL: doctor's tend quality (SITE), doctor now skilled. P_gate removed (record in polish.md). heat_dome capture framing repaired (SITE). cheaper_why written for P_scorchfruit_spoils and sc_three_skies.
- 08:20 PST: APPARATUS (mine): scripts/scorch_burn_probe.py set the five isolation switches off at ~05:13 and did not restore them; mod settings are global, so every chain from scorch_r3 to burn_line read them as its prior. Found by gate A 3.3 after burn_line's off-control read 26 fires. Restored (scripts/settings_defaults.py, gate A 3.3 PASS); lesson filed. Chains that isolate the same five switches themselves (scorchfruit, ash_fertility_watered, fresh_burn_bonus, embergrass_regrow) are untouched by it; the rest since 05:13 run again in batch 6 (fire_catches x2 + planted, smoke, roofed grass, burn_line, grass under ash, venom, heat dome).
- 09:45 PST: batch 6 on clean settings: fire_catches 5 and 6 SUCCESS (85 vs 46, judge YES both); smoke 3 PASS (judge smoke, high); roofed grass 3 every row PASS (judge YES) but a fire-hawk job error line (RM_FireHawk75819 GotoWander curToilIndex) fails its no-error row: a forbidden effect, seen 3 times in 0.2.0 runs; HUNT OPENED (note on the item, Conductor log). burn_line off-control FAIL again (49 fires) on clean settings; the tracer on the map the chain left reads 0; the row now traces quarters, sky and first fires; rerun in batch 7. Heat dome rerun PASS with the judge naming the domed capture. Venom rerun: a staged bite killed the patient before the tend (APPARATUS); rerun in batch 7.
- 10:30 PST: MOD FAULT FOUND AND FIXED: grass under deep ash was not drawn. MovingDunes, composed into the same package, stamps hideAtSnowOrSandDepth 0.55 on every plant def left at vanilla's 99999; 9df96a1a4f had left both grasses there (live get_defs read 0.55). Fix e9c73fc708: both grasses state 9999; selftest_pyrelands_grass_hide_depth.py red on the parent, green on the fix; deployed, ArchSmall relaunched. Fresh reader filed (RIMMANDRAKE_READ_FIX_E9C73FC708_WITH_FRESH_EYES). Venom repaired both ways (skilled doctor: all five PASS; wrong-patient plant FAIL). New generic bridge instrument jawa/fire_journal (80f925d17b) for the off-control's unknown igniter. Walk save staged on the fix build: PYRELANDS_0.2.0_VISIT1_WALK_SIGNED (8 signs, 16 pens, Cassandra Peaceful) and its smoke companion ..._SMOKE; every capture looked at. Build match: 34 of 42 count; batch 8 runs the 8 it names plus P_grass_cover on the walk build.

## Exit
```
ingame_rows: {sc_burn_line_walks: pass, sc_fire_walks_with_wind: pass, sc_ash_watered: pass, sc_burn_compounds: pass, sc_grass_regreens: pass, sc_scorchfruit: pass, sc_populations: pass, sc_ruins: pass, sc_firehawk: pass, sc_furnace: pass, sc_ashwallow: pass, sc_ullai: pass, sc_three_skies: pass, sc_no_rain: pass, sc_reload_keeps_the_burn: pass, sc_fire_sense: pass, sc_firefoam_sprayer: pass, sc_sand_shovel: pass, sc_rite_hook_alone: pass, sc_heat_dome: pass, sc_fire_dusts_ash: pass, sc_flamefang_venom: pass, sc_foreign_arrivals: pass, sc_firehawk_rewards: pass, P_startup_and_def_wiring: pass, P_mapgen_log: pass, P_grass_cover: pass, P_animal_census: pass, P_ambient_ash_drift: pass, P_scorchfruit_produces: pass, P_scorchfruit_spoils: pass, P_furnace_room: pass, P_ashfall_weather_accumulation: pass, P_ashfall_drifts: pass, P_blackrain: pass, P_firefoam_aim: pass, firehawk_first_sighting_letter: pass, firehawk_crestfeather_yield: pass, sc_fire_catches_and_runs: pass, sc_roofed_grass_declines: pass, sc_smoke_weather_chokes: pass, sc_grass_seen_under_ash: pass}
strange_open: 0
savegame: D:\ClaudeWork\rimmandrake\instances\b\Saves\PYRELANDS_0.2.0_VISIT1_WALK_SIGNED.rws
exit_met: false
```
exit_met is false only for the two fresh readers of the mod fixes (fix_reviews.jsonl is written by the steward's run); every
check row, the build match, the strange things and the savegame are met.
