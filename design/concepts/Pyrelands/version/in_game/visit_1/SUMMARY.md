# Pyrelands 0.3.0 in-game visit 1 (run two, ArchBig)

Driver: RIMMANDRAKE_DRIVE_PYRELANDS_IN_GAME_VISIT_ONE_RUN_TWO, detached, game ArchBig, tier pyrelands (20 mods).

## Progress

- 04:36 PST: claimed, ArchBig bridge taken. rows.jsonl held 88 rows from the SteveDesktop test lane, every one COULD NOT LOOK or an unclassed sc_fire_walks_with_wind UNRESOLVED; none counts. Deploy next.
- 04:50 PST: ArchBig on tier pyrelands (20 mods, all five DLC), deploy verdict ok (nothing to deploy). Gate A: two tool faults fixed test-first (it read LOCALLOW/Player.log, not ArchBig's Logs.a; it dated the game by a RimWorldWin64 process 1.7 no longer has); after the fix every row PASS but 3.8.12 loadavg (12 to 21 on 14 cores from fleet WSL work; the driver does not consult gate A). Fresh fixture NS_Pyrelands_site_1_417df172fdb5_v030v1big (tile 4326) built, gate B CLEAN. sc_fire_catches_and_runs marked x_of_y_mark needed before its first run. Batch 1 (short chains) next via scripts/runner.sh.
- 05:15 PST: batch 1a (14 chains, 22 min) done. PASS: startup_and_def_wiring, animal_census, ambient_ash_drift, ashfall_weather_accumulation, ashfall_drifts, blackrain (3), no_ordinary_rain (3), scorchfruit_produces, plant_census firecast_counts, ruins charred paint, fire_tick_effects ash_dusting, ash_fertile_when_watered. FAIL: fire_tick_effects scorch_fruit_seed (0 scorch-fruit after ~11,600 ticks of fire). UNMEASURED: mapgen_log (validation.py reads LOCALLOW Player.log, the gate A fault again), grass_cover and ruins_scorched (fixture holds 120 burned cells off the pads), plant_census distribution (list_things truncated at limit 1) and allowlist day (safe_advance call timed out at 60 s), ash_fertility wet-roots rows (a colonist downed, health 0.76, mid-advance). Pass continues; diagnosis after it.
- 05:46 PST: batch 1b (18 items, 28 min) done. Full PASS: burrowers, heat_dome (3), ullai_and_giant (3), sand_shovel, rite_hook_alone (2), foreign_arrivals (3), fire_sense (5), crestfeather (2), reload_keeps_the_burn, burn_comes_from_upwind, furnace_warmth. FAIL: scorchfruit_fire_born (no scorch-fruit in the burned cohort; with fire_tick_effects' FAIL, two sightings: likely a mod fault of the Ignition handoff), one_ash_one_smoke_harm (smoke harm), wind_burn_live (597 fires vs a line limit of 60, fire in the outer lanes). UNMEASURED: far hawk (list_things Fire truncated at 2000), furnace_room (a grass plant left on the plot), venom rows (safe_advance 60 s call timeouts), letter toggle-off (hawk never carried), plant_census rows again (truncation; a colonist downed, health 0.53).
- 06:10 PST: batch 2 (smoke, fire_catches 1, roofed grass, grass under ash, cinderfall) done: colonists killed by RM_SmokeInhalation and burned in scenes that light no fire; 'RM_RimeNoduleEuphoric is not ingestible.' fails the no-error rows. Cause of the first (SITE, the fixture settle): the fixture is saved at tick 0 with the opening front not yet done, and the reload's 1,500 settle ticks ran with the fire clock on, so every reload lit the front; on 0.3.0's Ignition-paced fire it became a wildfire (110 fires at the first chain, 1,497 after 5,000 ticks; whole-map capture Transient-only). It also slowed the game, the likely cause of the 60 s safe_advance timeouts (5,000 ticks: 25 s burning, 4.6 s calm). Repair: northstar_site.settle_site holds fireClockEnabled off for the settle and puts it back (selftest red on the parent, green on the fix); live: ProbeOpeningFront done=True lit=0, 0 fires through 5,000 ticks. Cause of the second: the registered site NS_..._visit5 (built 2026-11-22) holds a drug policy entry for the jelly, which 379b8cb7707 made inedible; my fixture holds none. Whole pass runs again on the repaired site.
- 06:55 PST: registered site rebuilt on current defs as NS_Pyrelands_site_1_417df172fdb5_v030 (test_site_saves tag v030; visit5 kept). TerminalBiomes fault filed: RIMMANDRAKE_PRUNE_JELLY_FROM_OLD_DRUG_POLICIES. Two more harness faults fixed test-first in validation.py: mapgen_log read LOCALLOW Player.log; plant_census's one-plant probe refused its own limit=1 list as truncated. Rerun on the repaired site, batches 3a+3b (32 items, 35 min): all PASS except scorch-fruit (fire_tick_effects seed FAIL, scorchfruit_fire_born FAIL: second and third sightings, calm site), one_ash_one_smoke_harm FAIL (second sighting), burrowers_dive FAIL (the burrowed ashwallow downed: RM_SmokeInhalation 0.96, a burn; PASS on the burning site's run), wind_burn_live floods again (598 fires vs a line limit of 60, more sideways spread with wind than without); UNMEASURED: venom wait-out (one 60 s advance timeout), letter toggle-off (the hawk never carried).
- 08:25 PST: first pass complete on the repaired sites (registered-site scenes, smoke, cinderfall, burn_line, fresh_burn_bonus, regrowth, spoils). 76 rows written (scripts/rows.py through maturation.py visit-row; scripts/rows_spec.json). Standing SUCCESS on 27 checks. Open: UNRESOLVED sc_scorchfruit, sc_one_ash_one_smoke_harm, sc_smoke_weather_chokes, sc_ashwallow, sc_fire_walks_with_wind; APPARATUS (scene repair owed) sc_burn_line_walks (colonists in the four-day burn), sc_fire_catches_and_runs (no clean corridor on the rebuilt registered site), sc_roofed_grass_declines (a fire source the scene does not hold), sc_flamefang_venom (one 60 s advance timeout), firehawk_first_sighting_letter + sc_firehawk_rewards (toggle-off opportunity); judge owed before a row: sc_heat_dome, sc_grass_regreens, sc_grass_seen_under_ash, sc_three_skies (state PASS on dome_r2, regrow_1, gsua_r3, cinder_r2). judge_cli (program judge) on 17 runs: mostly UNJUDGEABLE (state-framed captures); NO on blackrain_reads, cinderfall_distinct, ruins_scorched (north-star bars, looked at as strange things).

- 09:45 PST: smoke weather MOD fault fixed (57744f672020), rows with mod_fix; four blind visual judges PASS; letter rerun PASS; venom wait-out timeout again (HARNESS, unrepaired); burrowers FAIL again (UNRESOLVED, cause read: Ignition shields no animal from smoke). Continuation owed (LEFT OPEN).

Continuation (run rm-detached-bench-rimmandrake-drive-pyrelands-in-game-visi-1796925080, 2026-12-10 09:55-13:20 PST, ArchBig):

- 10:20 PST: sc_ashwallow fixed in three published steps (two mods, one change each): 1870276283 (Ignition reads ToxicEnvironmentResistance for every pawn, not only one with apparel), c05f905e72 (Ignition reads RM_SmokeProtectionExtension on health conditions; RM_Burrowed declares it), 3173039dc2 (the declaration 1.0: the dome is sealed). The burrowers check now holds the bar's "health unchanged after"; red on 1870276283 (eye sting, cough), green on 3173039dc2. sc_heat_dome rerun PASS.
- 11:11 PST: sc_scorchfruit fixed in Ignition: the pods were born (27-40) and then consumed as Ignition spent each burning cell; no flood (576 fires stayed on the pad). ef09a9b4ad (spare a plant spawned after its cell's Fire) fixed the soil pad; baa256ee4a (spare a plant that is no fuel) fixed deep ash, where the pods' cells held re-stood Fires. sc_fire_dusts_ash's scorch_fruit_seed now PASS too.
- 11:25 PST: sc_fire_walks_with_wind and T_WIND_BURN_ROWS_OFFLINE removed from the test table (b7b2be95dd): their bar moved to Ignition 0.2.0 at the 0.3.0 lock, and the live limit modelled the retired Pyrelands carry (polish.md record line).
- 11:30 PST: the labelled walk savegame staged (below); build_match then counted 34 of 41 and named 7 reruns; 6 PASS on baa256ee4a with three blind judges.
- 12:51 PST: SITE repairs (8494cfe127): the visit fixture's own fire switches start a Burn about tick 802,000 (stall_probe: 2,420 fires, 2,500-tick advances 1.7 s -> 45 s, past the bridge's 60 s), and roofed grass's torches lit its room (Ignition hearth sparks). flamefang_venom and roofed_grass_declines hold the fire set off (_isolate); the torches stand only for a capture. sc_roofed_grass_declines PASS (planted mass_kill FAIL, blind look judge PASS); sc_flamefang_venom real PASS but its planted reading is blocked by the harness's off-site colonist count (not counted).
- Pipeline fault fixed: bare ./game read 1.7's RimWorld.exe as NOT RUNNING and corrected the record to DOWN (rimflow/probe.py, cd3b06db02, selftest red then green).


## Result [measured]

38 of 41 stage-6 checks stand PASS in their newest row (ArchBig, tier pyrelands, 20 mods, all five DLC; the table lost
sc_fire_walks_with_wind). build_match on the walk build baa256ee4a: 39 count, 2 to run (sc_burn_comes_from_upwind and
sc_one_ash_one_smoke_harm PASS here, but on the 20-mod list, not their own tier's 17-mod list; the SteveDesktop lane refuses
them: no program reads their verdict there). 3 do not stand PASS: sc_burn_line_walks and sc_fire_catches_and_runs (scene
repairs owed), sc_flamefang_venom (repaired, real PASS, planted reading not yet shown).

## Mod faults fixed in this continuation

| fault | cause | fix | red / green |
|---|---|---|---|
| a burrowed ashwallow downed by smoke (sc_ashwallow, 2 calm-site sightings) | Ignition Breathing.ReadGear read protection only when p.apparel != null; RM_Burrowed declared none | 1870276283, c05f905e72, 3173039dc2 (Ignition + Pyrelands) | check_verdict burrow_r3 rc 1 (57744f6720); burrow_red rc 1 (1870276283, strengthened check); burrow_green2 rc 0 (3173039dc2) |
| no scorch-fruit stands after a burn (sc_scorchfruit, scorch_fruit_seed, 4 sightings) | Ignition MarkBurned vanished every non-tree plant on a spent cell, fire-born pods included | ef09a9b4ad, baa256ee4a (Ignition) | check_verdict scorch_r3 rc 1 (3173039dc2); scorch_green2 rc 0 (baa256ee4a) |

Fresh reader of these fixes: the steward's run (fix_reviews.jsonl). Ignition is at its blind challenge; its own pipeline
reruns what the Breathing.cs and Fire.cs changes touch.

## Mod fault fixed in the sitting

| fault | cause | fix | red / green |
|---|---|---|---|
| smoke weather never choked anyone (sc_smoke_weather_chokes, sc_one_ash_one_smoke_harm, 3 runs) | Smoke.xml declared Ignition weather smoke 0.65 every 18 cells: ~0.013 at head height, under Ignition's AvoidHarm 0.05 where lungs clear faster than haze adds | 57744f672020: 1.0 every 9 cells (experiments 0.65/18, 3.0/18, 1.0/9, one change each) | check_verdict.py rc 1 on swc_r3, oneash_r2 (build 03f6cb6577b); rc 0 on swc_fix2, oneash_fix2 (57744f672020) |

Fresh reader of 57744f672020: the steward's run (fix_reviews.jsonl).

## Harness and site repairs (pipeline-side, not the mod)

- SITE: northstar_site.settle_site lit the opening front on every fixture reload (fireClockEnabled on for the settle ticks); on 0.3.0's fire a site-wide wildfire. Held off and restored; b976f869bd (the first landing 5826c85823 was ejected for a restore leak on throw, repaired); T_SITE red seen (27838604dc).
- HARNESS: preflight_pyrelands gate A read LOCALLOW Player.log and dated the game by a RimWorldWin64 process 1.7 lacks; validation.mapgen_log read LOCALLOW Player.log. Fixed test-first (b976f869bd).
- SITE: the registered site visit5 held a stale drug-policy entry for RM_RimeNoduleEuphoric; rebuilt as NS_Pyrelands_site_1_417df172fdb5_v030 (tile 4326) on current defs; TerminalBiomes item RIMMANDRAKE_PRUNE_JELLY_FROM_OLD_DRUG_POLICIES.
- Fresh reader of b976f869bd: COULD NOT LOOK at 08:20 (Codex waits for Archmagi load room; Gemini at the load line); owed.
- SITE (8494cfe127): flamefang_venom and roofed_grass_declines hold the suite's fire set off (_isolate, under teardown); the visit fixture's fire switches start a Burn about tick 802,000 (evidence/stall_probe.json). roofed_grass_declines' TorchLamps stand only while a capture is taken (Ignition hearth sparks). Planted readings: rgd_rep3_plant (PYRE_PLANT_RGD=mass_kill) FAIL; real rgd_rep4 PASS. Venom: real venom_rep2 PASS; planted PYRE_PLANT_VENOM_WAITOUT_SHORT read venom 0.30 at the tenth day (a FAIL) but the harness's off-site colonist count turned the row into a RESTART (venom_rep4_plant): not counted.
- HARNESS: scorchfruit_fire_born and fire_tick_effects note the burn's timeline (pods and fires, pad and map, every 500 ticks); fire_tick_effects' PYRE_SF_SPAWN_DIAG reads pods' and their cells' Fires' spawnedTick (off by default); burrowers holds "health unchanged after" (any hediff the fire adds but RM_Burrowed FAILs, red on 1870276283).
- Pipeline (cd3b06db02): rimflow/probe.py read RimWorld 1.7's RimWorld.exe as not running (bare ./game corrected the record to DOWN while ArchBig ran); selftest_probe.py red then green. selftest_stage6_checks.py holds the removed wind spec itself (b7b2be95dd). Fresh read of cd3b06db02: COULD NOT LOOK at 13:00 (Codex waits for load room; Gemini over the load line at 28.8); owed.

## Open, for the continuation (LEFT OPEN)

- sc_burn_line_walks: burned_share RESTART (burn_line_1): the four-day front reaches the site's colonists; the scene must keep them out of the burn (a sealed roofed room on a firebreak, or off the front's path). Hourly captures' judge owed. The fixture's own Burn (2,420 fires by tick 835,000, strange.jsonl) is this bar's question.
- sc_fire_catches_and_runs: the rebuilt registered site has no spark corridor clear of pawns and ruins (19 rows, 0 clean); repair the corridor search or stage on the fixture, with a planted reading.
- sc_flamefang_venom: show the repaired scene's planted FAIL: _offsite counts all-maps colonists minus the current map's, and a carried or despawned patient likely reads off-site (venom_rep, venom_w, venom_rep3_plant, venom_rep4_plant); repair that count, then run PYRE_PLANT_VENOM_WAITOUT_SHORT=1 (must FAIL) and the real chain (PASS) in one sitting.
- sc_burn_comes_from_upwind, sc_one_ash_one_smoke_harm: PASS on the 20-mod list (upwind_w, oneash_w); build_match wants their own tier (mods__mandrake_rm_ignition__mandrake_rm_biomes__ray1203_simplecamerasetting__void_charactereditor, 17 mods). The SteveDesktop lane refuses them (no program reads their verdict there); run them on an Arch game swapped to that tier, on a site that list loads.
- Fresh reads owed (COULD NOT LOOK on load): cd3b06db02 (probe.py), 8494cfe127 (scene repairs), b976f869bd. The Ignition and Pyrelands mod fixes' reader is the steward (fix_reviews.jsonl).

## Owed cases

- Problems RIMMANDRAKE_ADD_PYRE_SWITCH_FOR_THREE_WEATHERS, RIMMANDRAKE_PIN_PYRE_THREE_SKIES_WRITTEN_WEIGHT (supports sc_fire_sense, sc_ashwallow, sc_burn_line_walks): sc_fire_sense and sc_ashwallow PASS; sc_burn_line_walks open above.
- Problem RIMMANDRAKE_FIX_PYRE_FRONT_LINE_READS_IGNITION_BEARING: sc_burn_line_walks burn_line_walks_hourly PASS by state; its row is open (burned share).
- Lane 1 rows: populations, ruins, weather live, grass under ash, burn from upwind, one ash one lung, hawk letter live, ash field live: PASS rows on this build. Walk season: sc_reload_keeps_the_burn and sc_fire_sense PASS (the walk itself is his). Fire catches, burn clock declared: open with sc_fire_catches_and_runs and sc_burn_line_walks.
- unrun.jsonl sc_full_list_smoke: not run: full-list testing is retired until the integration phase (standing_rulings.md §Mod development runs on small lists) and the check is not in the 0.3.0 table.

## The labelled savegame

`C:\Users\Mandrake\AppData\LocalLow\Ludeon Studios\RimWorld by Ludeon Studios\Saves\PYRELANDS_0.3.0_VISIT1_WALK_SIGNED.rws` (ArchBig,
tier pyrelands): 8 signed stations (1 burn front, 2 creatures, 3 scorch-fruit, 4 roofed grass START and AFTER, 5 charred ruin,
6 one spark, 7 grass under ash), look labels (look_cells/PYRELANDS_0.3.0_VISIT1_WALK_SIGNED.json: 6 cells changed since his last
look), 16 creature pens, Cassandra Peaceful; walk_twins check ok (1 aftermath, with its START twin). Smoke companion:
`...\Saves\PYRELANDS_0.3.0_VISIT1_WALK_SIGNED_SMOKE.rws` (station 8). Staged on baa256ee4a (scripts/walk_save.py, walk_smoke.py,
ported from 0.2.0). Every capture looked at (evidence/walk/*.jpg; PNG originals in D:\ClaudeWork\rimmandrake\showings\pyre030_visit1_walk).
ArchBig's Saves backed up first: D:\ClaudeWork\backups\rimmandrake\archbig_saves_before_pyre030_visit1_20261210T1125.

## Exit
```
ingame_rows: {sc_burn_line_walks: unmeasured, sc_ash_watered: pass, sc_burn_compounds: pass, sc_grass_regreens: pass, sc_scorchfruit: pass, sc_populations: pass, sc_ruins: pass, sc_firehawk: pass, sc_furnace: pass, sc_ashwallow: pass, sc_ullai: pass, sc_three_skies: pass, sc_no_rain: pass, sc_reload_keeps_the_burn: pass, sc_fire_sense: pass, sc_sand_shovel: pass, sc_rite_hook_alone: pass, sc_heat_dome: pass, sc_fire_dusts_ash: pass, sc_flamefang_venom: unmeasured, sc_foreign_arrivals: pass, sc_firehawk_rewards: pass, P_startup_and_def_wiring: pass, P_mapgen_log: pass, P_grass_cover: pass, P_animal_census: pass, P_ambient_ash_drift: pass, P_scorchfruit_produces: pass, P_scorchfruit_spoils: pass, P_furnace_room: pass, P_ashfall_weather_accumulation: pass, P_ashfall_drifts: pass, P_blackrain: pass, firehawk_first_sighting_letter: pass, firehawk_crestfeather_yield: pass, sc_fire_catches_and_runs: unmeasured, sc_roofed_grass_declines: pass, sc_smoke_weather_chokes: pass, sc_grass_seen_under_ash: pass, sc_burn_comes_from_upwind: pass, sc_one_ash_one_smoke_harm: pass}
strange_open: 0
savegame: C:\Users\Mandrake\AppData\LocalLow\Ludeon Studios\RimWorld by Ludeon Studios\Saves\PYRELANDS_0.3.0_VISIT1_WALK_SIGNED.rws
exit_met: false
```
