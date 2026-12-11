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


Continuation 2 (run rm-detached-bench-rimmandrake-drive-pyrelands-in-game-visi-1796937741, 2026-12-10 13:25-19:00 PST,
ArchSmall; ArchBig was held by another run):

- 13:45 PST: SITE repairs offline, test first (34dcb78552): burn_line walls the site's colonists into R6_SHELTER (sealed steel
  room on PAD_SLEEP, a fire pad, on a firebreak, stocked); fire_catches shelters them east of the corridors' band and clears
  the best pawn-free corridor's ruins cell by cell. Its _offsite change was taken back out (c57ae3ce87): _offsite runs inside
  _comp, so build_match read it as touching all 30 checks (polish.md records the fix for after the visit). Fresh reads of
  cd3b06db02, 8494cfe127, b976f869bd and 34dcb78552 done, each with its reader's repair landed.
- 14:20 PST: sc_flamefang_venom. venom_c2 and its plant read RESTART again: a probe showed jawa/colonists_every_map lists
  corpses, so an earlier patient's corpse read as a colonist off the map. The wait-out now takes the earlier rows' patients
  off the map first (c335543060). Same sitting: planted venom_c3_plant FAIL (venom still present at the tenth read), real
  venom_c3 PASS (every row).
- 14:55-16:57 PST: sc_fire_catches_and_runs. Staging holds now (clean row 70), but no real run reached its verdict:
  captures at the map edge (x = -1, fixed 541fd6ea69; then the edge zoom 8.3 px/cell), and an unread downed pawn. The planted
  run reached its verdict and FAILed only on 'fire on a cell no carry reached' (Ignition's edge backs upwind by design) while
  its head clause saturates (pace 0.25 already reaches the corridor's end): the check is wrong for 0.3.0's fire, not repaired
  here (row fcr_c5: unrepaired, owner this item).
- 15:29-18:45 PST: sc_burn_line_walks. burn_line_c2 (colonists sheltered) read the share FAIL: 0.81 of the open ground by
  day 1. One-day probes, one change each (scripts/flood_probe.py, evidence/flood_*.json): moving fire off 0.09; Ignition
  wind off 0.55 by half a day; firePace 0.25 0.23 and growing; weather unlocked, and unlocked + the decider's roll: still
  Clear, 0.95-0.97; storyteller Cassandra/Peaceful + the roll: ash drift, ash fall, fires 1,069 -> 2, 0.127 at the day. Cause:
  the site's Tutor storyteller makes ChooseNextWeather return Clear (TutorSystem.TutorialMode), so the biome's own end of a
  big fire (black rain x15 while a large fire burns) never came. Scene repaired (4b41da3c82): the share's wind-on days run on
  the biome's weather; the wind-off control keeps the held Clear and must flood. Same sitting: planted burn_line_c3_plant
  (held Clear) share FAIL 0.96; real burn_line_c3 PASS (0.473 at most; control 0.86), hourly watch PASS, fresh GPT judge on
  the captures YES. A map-gap experiment on Ignition's kernel model (scripts/flood_gap_model.py) is kept as the record of a
  route not taken.
- 17:00 PST: sc_burn_comes_from_upwind and sc_one_ash_one_smoke_harm on their own 17-mod tier (fixture v030t17 built on that
  list, gate B CLEAN; the 20-mod fixture refuses that list): both PASS.

Continuation 3 (rm-detached-bench-rimmandrake-drive-pyrelands-in-game-visi-1796958337, ArchBig; ArchSmall was taken by
FlowWorks' visit 3):

- 19:10-19:25 PST: sc_fire_catches_and_runs rebuilt on Ignition's edge kernel and 0.3.0's restated bar (record.json: no
  0.1.0 comparison, no never-a-flood clause), b15e667749: one pass at Ignition's shipped pace; rows: the spark at hour 1, a
  front by hour 24, the burn runs downwind (head >= 2 x the upwind backing, read at the last hour whose backing is short of
  the upwind edge; Ignition's TravelTicks gives about 6 at the scene's strength 4, a windless fire about 1), a scorched
  trail, every fire one Ignition lit; the share kept as a manifest reading. Captures at PPC_FLOOR 10 (the game stops zooming
  out near 8.3 px per cell, fcr_c4); wild animals cleared from the spark to the east edge (fcr_c5). Selftest 118 checks,
  red on the parent.
- 19:28: ArchBig on tier pyrelands (20 mods, all five DLC; it sat on a 312-mod list), deploy verdict ok. The load logs 52
  UtinniPatches 'Patch operation ... failed' errors (filed RIMMANDRAKE_GUARD_UTINNI_XENOTYPE_PATCHES_WHEN_RACES_ABSENT).
- 19:34-20:01: planted PYRE_PLANT_FCR_VANILLA_FIRE fcr_c6_plant FAIL (head 11 vs backing 10 at hour 4); real fcr_c6, fcr_c7,
  fcr_c8 every state component PASS (head 55 vs backing 9 at hour 2; the head at the corridor's end at hour 10). Fresh judges
  split on c6 (YES) and c7 (NO) over three frames (the last taken after the head left the map): capture set repaired
  (969a5bbb06, every 2 hours); c8's fresh judge YES (high). c6 and c7 classed APPARATUS FAULT (HARNESS); fcr_c5 classed
  APPARATUS FAULT (SITE). Kind B x_of_y [2, 3] needed: 1 SUCCESS (fcr_c8); fcr_c9 owed.
- 20:08: 7b06bfa920 (RIMMANDRAKE_FIX_CHECKS_DECIDE_ON_BARE_NUMBER_HAIRLINE_PASSES) changed validation.py's module setup, so
  build_match names 27 checks to run again; all 27 rerun on ArchBig's fixture (runner tag rerun_c3): 25 PASS at once,
  sc_three_skies PASS on cinder_c3b (cinder_c3 met the 60 s advance limit), fresh blind judges on dome_c3, regrow_c3,
  cinder_c3b all right (high). fcr_c9 SUCCESS with a fresh judge YES on the reader-repaired, end-blind prompt (5e9ccb629c):
  sc_fire_catches_and_runs 2 of 2 valid runs. Fresh reads of 541fd6ea69 (finding withdrawn), 4b41da3c82 (reader repair
  dd3c8ecedb), 969a5bbb06 (reader repair 5e9ccb629c) done.
- 21:00-21:46: MOD fault found and fixed. sc_firehawk_rewards' toggle-off half had no carry in 4 of 5 runs. Experiments, one
  change each: hawk east of its fire (no carry), letter left on (no carry), state reads (sortie charged, fuel pick found),
  job sequence (RM_FireHawkCarryEmber at +60, Flee by +420). Cause: vanilla JobGiver_AnimalFlee ->
  FleeUtility.FleeLargeFireJob(pawn, 60, 10, 24): a wild animal flees 60 fires within 20 cells; on 0.3.0's Ignition fire any
  real Burn holds hundreds, so a wild fire-hawk fled the blaze it should carry ahead of (bar firehawk_lights_ahead). New check
  sc_firehawk_amid_blaze (400 lit fires, one wild hawk 6 cells off): blaze_red FAIL on the unfixed build (Flee at +60 beside
  188 fires). Fix b12c073d0d: RM_FireHawkKernel.SkipsLargeFireFlee + Patch_FireHawkHoldsTheBlaze (a fire-hawk with its spread
  on skips only the large-fire flee); fuzz green on the fix, red on the parent kernel. Deployed to ArchBig: blaze_green PASS
  (carried at +180, no Flee). letter_c3 and letter_c3b classed MOD FAILURE (fixed). Fresh read of b12c073d0d running.
- 21:52: the fixed DLL moves every check: full pass of 42 on b12c073d0d (runner tag pass_f1), then the 17-mod tier pair
  (fixture v030t17 copied to ArchBig's Saves), the visual judges, and the walk savegame staged again on the fixed build.

Continuation 4 (rm-detached-bench-rimmandrake-drive-pyrelands-in-game-visi-1796976024, 2026-12-11 00:00-05:00 PST, ArchBig):

- 00:10 PST: the burn_line flood read. Vanilla 1.7 WeatherDecider under a large fire (FireWatcher.LargeFireDangerPresent,
  fireDanger > 90) only quarters the current weather and weights rain x15 at the next roll: black rain is ~1 roll in 3, never in
  the first 8 days after settling (VeryBad), and a black rain that comes is quartered too (2,500-6,000 -> 625-1,500 ticks).
- 00:45 PST: MOD fix b60237c605 (the Burn's own rain): MapComponent_PyrelandsBurnRain counts a large fire's ticks under a dry,
  unforced sky and draws black rain at burnRainHours (shipped 3); Patch_RainOutlastsBurn keeps rain falling its own duration
  while the fire burns; biome trait burnMakesRain; switch burnRainEnabled ("A big fire brings black rain", 1-24 h slider).
  Fuzz family eco red on the parent (kernel absent), green on the fix; settings sweep and settings screens green. The check now
  hands back a dry sky (the decider re-rolled until dry): the worst case. Red on the parent: burn_line_f1 (0.804). Fresh read
  sealed 4 TEST GAPs, reader repair d3b6b9e011 (selftest_pyrelands_burn_rain.py).
- Probes (scripts/burnrain_probe.py, douse_probe.py, Transient front_try): the mechanic works: a lightning Burn grew to 3,357
  fires, black rain was drawn after 3 h of large fire, every fire out within ~1 h, +0.12 of the open ground (burnrain_s3).
  The game runs ~40 ticks/s at 3,900-4,700 fires under black rain, ash storm or clear alike: the douse is not slow.
- Scene and harness repairs (c7ace8ef84), each from a run: g1 SITE (the rain drawn in burn_line_present's 1,351-fire burn put
  out the walk's front: the walk now holds Clear by a lock and waits WeatherManager's 4,000-tick blend out), g2 SITE (the lock
  ends on the next tick; the roll ticks past it), g3 HARNESS (list_things(Fire) cap 2,000 -> FIRE_LIST_LIMIT 20,000), g3/g4
  HARNESS (a 2,000-tick trial chunk at ~40 ticks/s passed the bridge server's 60 s operation limit -> 300-tick chunks on both
  wait paths), g5 HARNESS (the mod's own letter 'The burn is coming' riding with a wild mantis's downing -> the burn shield
  accepts that letter only). selftest_pyrelands_round6_parts 100 green.
- 02:05 PST: pipeline fault fixed 77620cee2f: 72db3c89784 (FlowWorks visit 4) put RM_DATA_ROOT/p in the agent shells' WSLENV;
  on Archmagi the WSL shell does not set it, and that entry erases python.exe's inherited Windows value, so every python.exe
  tool died RmDataRootUnset. rmpaths now reads the user's Windows environment (HKCU) when both names are empty; fresh read
  sealed with reader repair 8c00779b48 (REG_EXPAND_SZ expanded).
- g6 (repaired scene, shipped 3 h): burn_line_present, burn_line_walks_hourly and burn_line_off_control PASS; burned share FAIL
  0.948 by day 1, classed SITE: the walk's 8 hours ran under the lock this continuation added, holding off the Burn's rain the
  share's bar claims (a second Burn arrived mid-walk: 7,123 fires). g7 (experiment knobs PYRE_EXP_BURN_NATURAL_WALK=1,
  PYRE_EXP_BURN_RAIN_HOURS=8: the walk on the biome's own weather): walk PASS, share FAIL 0.577 by day 1, 0.730 by day 4.
- fcr_f2 classed APPARATUS FAULT (HARNESS, judge noise): the same six frames to two fresh judges read YES twice
  (judges/fcr_f2_rep1.txt high, fcr_f2_rep2.txt medium).

### The open question for the Conductor (sc_burn_line_walks)

At Ignition's 0.3.0 pace a Burn's front grows to ~4,000 fires within 7 hours and one 8-hour Burn burns ~0.44 of the open
plantable ground (g7). The bar asks for both "8 hourly captures show grass fire moving across the map" and "never most of the
map (at most half) at any day end" over four days. Readings [measured]:

| the Burn's rain after | the 8-hour walk | worst day-end share |
|---|---|---|
| never (b12c073d0d, burn_line_f1) | not watched under natural weather | 0.804 FAIL |
| 3 h (shipped, b60237c605; probe s3) | a front is rained out at ~4 h: the walk's later hours read no fire [guess ~85%] | a lightning Burn +0.12 |
| 8 h (g7, experiment) | PASS | 0.730 FAIL |
| the walk's 8-hour lock (g6) | PASS | 0.948 FAIL |

No shipped hours value meets both clauses on this map. Either the bar's walk length or its share limit moves (a looser bar is
the Conductor's act), or Ignition's lateral spread is slowed (Ignition's bar, another mod). Nothing else here waits on it except
what depends on the final DLL: the build_match reruns (40 named on b60237c605), the third fire_catches run and the walk save.

## Result [measured]

On the fixed build b12c073d0d (ArchBig; tier pyrelands 20 mods, and the 17-mod tier for sc_burn_comes_from_upwind and
sc_one_ash_one_smoke_harm; all five DLC): 40 of 42 stage-6 checks stand PASS in their newest row, and build_match counts all
42 rows on this build. Open: sc_burn_line_walks FAIL (burn_line_f1, class MOD: a dry sky at the share's hand-back, the Burn
burned 0.80 of the open ground by day 3; start 0.22, wind-off flood 0.90). sc_fire_catches_and_runs UNMEASURED: every state
row of fcr_f1 and fcr_f2 PASS, but the blind judge split (fcr_f1 YES, fcr_f2 NO; over the visit 4 YES, 2 NO on near-identical
state), fcr_f2 UNRESOLVED. New check sc_firehawk_amid_blaze (bar firehawk_lights_ahead) PASS, red on the unfixed build. MOD
fix in the sitting: b12c073d0d (a fire-hawk skips vanilla's large-fire flee), fresh read with reader repair ec8c87a7c1. The
walk save is refused as tuned (a rule of 2026-12-10 21:13: staged by a process whose scenes had set settings).

## Open, for the continuation (LEFT OPEN)

Superseded by continuation 4 (above): the burn fix is b60237c605; fcr_f2 is classed. What stays open: the Conductor's call on
sc_burn_line_walks (the table above), then, on the final build: build_match's reruns, one more fire_catches run (kind B, 2 of
3), the walk save in a fresh process, and polish.md's held fixes. The notes below are continuation 3's, kept as written.

- sc_burn_line_walks (MOD, owner this item): on 0.3.0's Ignition pace a Burn floods the map when the sky stays dry.
  Vanilla's WeatherDecider only cuts the current weather to a quarter of its duration while LargeFireDangerPresent and
  weights rain x15 at the next roll; burn_line_c3 passed on a black-rain roll at once, burn_line_f1 failed on a cinderfall
  roll, burn_line_c3_plant (held Clear) flooded to 0.96 on the build before the hawk fix. Fix: end a Burn before it floods
  under a dry sky (a Pyrelands weather response to LargeFireDangerPresent), test first (the share with the hand-back roll
  forced dry reads FAIL now), redeploy, rerun what build_match names, a fresh read. burn_line_present and
  burn_line_walks_hourly also read UNMEASURED on a flooded map: list_things(Fire) truncates at 2,000 fires (HARNESS).
- sc_fire_catches_and_runs: class fcr_f2 (UNRESOLVED: judge NO on a state PASS). Tell judge noise from a visual flaw: give
  fresh judges the same frames again (a judge's repeat agreement on the same captures), or judge the hour-6 frame alone; the
  bar's words are "a single burning spot becomes a downwind front". Then one more run on the build (kind B, 2 of 3).
- The walk save: restart the game (a fresh process), stage the walk before any scene sets a setting (northstar_site's
  reload settle sets fireClockEnabled: load the fixture without it, or settle by another route), save under a new name, and
  name it in the Exit block; after the burn fix, since its burn stations show the Burn.
- After the visit is decided: land polish.md's two held harness fixes (_offsite by mapIndex and living rows; play_zoom clamp).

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
ingame_rows: {sc_burn_line_walks: unmeasured, sc_ash_watered: pass, sc_burn_compounds: pass, sc_grass_regreens: pass, sc_scorchfruit: pass, sc_populations: pass, sc_ruins: pass, sc_firehawk: pass, sc_furnace: pass, sc_ashwallow: pass, sc_ullai: pass, sc_three_skies: pass, sc_no_rain: pass, sc_reload_keeps_the_burn: pass, sc_fire_sense: pass, sc_sand_shovel: pass, sc_rite_hook_alone: pass, sc_heat_dome: pass, sc_fire_dusts_ash: pass, sc_flamefang_venom: pass, sc_foreign_arrivals: pass, sc_firehawk_rewards: pass, P_startup_and_def_wiring: pass, P_mapgen_log: pass, P_grass_cover: pass, P_animal_census: pass, P_ambient_ash_drift: pass, P_scorchfruit_produces: pass, P_scorchfruit_spoils: pass, P_furnace_room: pass, P_ashfall_weather_accumulation: pass, P_ashfall_drifts: pass, P_blackrain: pass, firehawk_first_sighting_letter: pass, firehawk_crestfeather_yield: pass, sc_fire_catches_and_runs: unmeasured, sc_roofed_grass_declines: pass, sc_smoke_weather_chokes: pass, sc_grass_seen_under_ash: pass, sc_burn_comes_from_upwind: pass, sc_one_ash_one_smoke_harm: pass, sc_firehawk_amid_blaze: pass}
strange_open: 0
savegame: C:\Users\Mandrake\AppData\LocalLow\Ludeon Studios\RimWorld by Ludeon Studios\Saves\PYRELANDS_0.3.0_VISIT1_WALK_SIGNED.rws
exit_met: false
```
