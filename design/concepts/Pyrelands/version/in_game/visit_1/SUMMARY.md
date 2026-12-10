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

## Result [measured]

35 of 42 stage-6 checks stand PASS in their newest row (ArchBig, tier pyrelands, 20 mods, all five DLC). 7 do not: sc_scorchfruit,
sc_ashwallow, sc_fire_walks_with_wind (UNRESOLVED), sc_burn_line_walks, sc_fire_catches_and_runs, sc_roofed_grass_declines (scene
repairs owed), sc_flamefang_venom (HARNESS, unrepaired). No walk savegame yet; the build match counts nothing until it exists.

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

## Open, for the continuation (LEFT OPEN)

- sc_scorchfruit (UNRESOLVED): 0 pods in the burned pad; a probe shows the roll works (40 pods, the map cap, by +2,000 ticks) while the fire runs far past the pad and re-burns them. Tell scene (pad firebreak vs Ignition's carry) from mod (flood) apart.
- sc_fire_walks_with_wind (UNRESOLVED, decides no bar): 598 fires vs a line of 60, more sideways spread with wind than without; check written for 0.3.0, never green on it.
- sc_ashwallow (UNRESOLVED, 2 calm-site sightings): Ignition's Breathing.ReadGear reads breath protection only when p.apparel != null, so no animal is shielded; RM_Burrowed grants none; a burn also gets under the dome. Two-mod fix (Ignition reads ToxicEnvironmentResistance for every pawn; RM_Burrowed offsets it).
- sc_burn_line_walks: burned_share RESTART: the four-day front reaches the site's colonists; scene must keep them out of the burn. Hourly captures' judge owed.
- sc_fire_catches_and_runs: the rebuilt registered site has no spark corridor clear of pawns and ruins (19 rows, 0 clean).
- sc_roofed_grass_declines: 138 fires in the scene on the rebuilt registered site; find and hold the source.
- sc_flamefang_venom: venom_wait_out's advance exceeds the client's 60 s twice on a calm site.
- strange: judge_cli NO on pyre_blackrain_reads, pyre_cinderfall_distinct, pyre_ruins_scorched (not yet explained).
- The labelled walk savegame (stations, START/AFTER twins, look labels) is not built.

## Owed cases

- Problems RIMMANDRAKE_ADD_PYRE_SWITCH_FOR_THREE_WEATHERS, RIMMANDRAKE_PIN_PYRE_THREE_SKIES_WRITTEN_WEIGHT (supports sc_fire_sense, sc_ashwallow, sc_burn_line_walks): sc_fire_sense PASS on this build; sc_ashwallow and sc_burn_line_walks open above.
- Problem RIMMANDRAKE_FIX_PYRE_FRONT_LINE_READS_IGNITION_BEARING: sc_burn_line_walks burn_line_walks_hourly PASS by state; its row is open (burned share).
- Lane 1 rows: populations, ruins, weather live, grass under ash, burn from upwind, one ash one lung, hawk letter live, ash field live: PASS rows on this build. Walk season: sc_reload_keeps_the_burn and sc_fire_sense PASS (the walk itself is his). Fire catches, burn clock declared: open with sc_fire_catches_and_runs and sc_burn_line_walks.
- unrun.jsonl sc_full_list_smoke: not run: full-list testing is retired until the integration phase (standing_rulings.md §Mod development runs on small lists) and the check is not in the 0.3.0 table.

## Exit
```
ingame_rows: {sc_burn_line_walks: unmeasured, sc_fire_walks_with_wind: unmeasured, sc_ash_watered: pass, sc_burn_compounds: pass, sc_grass_regreens: pass, sc_scorchfruit: unmeasured, sc_populations: pass, sc_ruins: pass, sc_firehawk: pass, sc_furnace: pass, sc_ashwallow: unmeasured, sc_ullai: pass, sc_three_skies: pass, sc_no_rain: pass, sc_reload_keeps_the_burn: pass, sc_fire_sense: pass, sc_sand_shovel: pass, sc_rite_hook_alone: pass, sc_heat_dome: pass, sc_fire_dusts_ash: pass, sc_flamefang_venom: unmeasured, sc_foreign_arrivals: pass, sc_firehawk_rewards: pass, P_startup_and_def_wiring: pass, P_mapgen_log: pass, P_grass_cover: pass, P_animal_census: pass, P_ambient_ash_drift: pass, P_scorchfruit_produces: pass, P_scorchfruit_spoils: pass, P_furnace_room: pass, P_ashfall_weather_accumulation: pass, P_ashfall_drifts: pass, P_blackrain: pass, firehawk_first_sighting_letter: pass, firehawk_crestfeather_yield: pass, sc_fire_catches_and_runs: unmeasured, sc_roofed_grass_declines: unmeasured, sc_smoke_weather_chokes: pass, sc_grass_seen_under_ash: pass, sc_burn_comes_from_upwind: pass, sc_one_ash_one_smoke_harm: pass}
strange_open: 1
savegame: C:\Users\Mandrake\AppData\LocalLow\Ludeon Studios\RimWorld by Ludeon Studios\Saves\PYRELANDS_0.3.0_VISIT1_WALK_SIGNED.rws
exit_met: false
```
