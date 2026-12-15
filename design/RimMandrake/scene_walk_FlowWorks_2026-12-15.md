# Scene walk: FlowWorks stage-6 live checks, 2026-12-15

Line `RIMMANDRAKE_REPAIR_SHORTEN_AND_CHECK_EVERY_LIVE_TEST_OF` (seat BENCH), on the Conductor's order relaying the owner's
words of 11:14 PM PST 2026-12-14 (S20261215T071402Z-88a5). Game: ArchBig, tier `flowworks_list` (22 mods), held
23:18–02:05 PST. FlowWorks 0.2.0; 66 checks of stage 6 in `design/concepts/FlowWorks/version/test_table.json`.

How to read the table:
- **before** is the newest verdict in the visit records (`version/in_game/*/rows.jsonl`).
- **after** is this walk's verdict on the build of its commits, from this walk's runs. The **runs** count includes
  runs before a fix.
- **wall after** is the median wall time of those runs.
- **paused share** is `rm_game_paused_frac{game="ArchBig"}` averaged over each run's window (15 s points, read after
  the run). The telemetry lags at a run's end, so a run shorter than about 30 s reads UNMEASURED. A paused share near 1
  is not idle time: a check that steps the clock with `step_game_ticks` or `safe_advance` steps while the game reads
  paused. A low share marks real-time play (sc_slime 0.19: `order_pawn` walks at Normal speed).
- **wall before** and **paused share before**: the visit records hold neither the wall time nor any telemetry, so both
  read `-` (UNMEASURED) for every check. Where an old wall time was measured in this walk, the check's section below
  gives it.
- **standing save** is the saved map the check now loads before it stages its scene.
- **can it see the picture** says whether any row reads what is drawn. "State reads" means the rows read game state
  only, so a fault of the picture passes them.

| check | before (records) | wall before s | after | runs | wall after s | paused share after | standing save | can it see the picture |
|---|---|---|---|---|---|---|---|---|
| sc_dig_and_read | PASS | - | PASS (all components) | 1 | 64 | 0.55 | calm site via --site-save calm | no (state reads) |
| sc_dig_finds | COULD NOT LOOK | - | PASS (all components) | 1 | 30 | 0.82 | calm site via --site-save calm | no (state reads) |
| sc_fill_front | PASS | - | PASS | 1 | 17 | UNMEASURED | calm site (RM_TestSite_calm_v3), staged each run | no (state reads; S.shot captures unread) |
| sc_fill_tiers | PASS | - | PASS (all components) | 1 | 22 | UNMEASURED | calm site via --site-save calm | no (state reads) |
| sc_one_surface | PASS | - | PASS | 2 | 33 | 1.00 | calm site (RM_TestSite_calm_v3), staged each run | no (state reads; S.shot captures unread) |
| sc_source_draws | PASS | - | PASS | 1 | 26 | 1.00 | calm site (RM_TestSite_calm_v3), staged each run | no (state reads; S.shot captures unread) |
| sc_source_refills | PASS | - | PASS | 1 | 24 | 1.00 | calm site (RM_TestSite_calm_v3), staged each run | no (state reads; S.shot captures unread) |
| sc_lake_endless | PASS | - | PASS | 1 | 18 | UNMEASURED | calm site (RM_TestSite_calm_v3), staged each run | no (state reads; S.shot captures unread) |
| sc_canal_fire | PASS (full v2 suite, 671 s on Steve2) | 45.9 | PASS (X10, --phases X) | 1 | 141 | 0.63 | calm site (RM_TestSite_calm_v3), staged each run | no (state reads) |
| sc_slime | PASS | 235.4 | PASS (all components) | 1 | 246 | 0.19 | calm site via --site-save calm | no (state reads) |
| sc_pawn_height | PASS | - | PASS | 1 | 200 | 1.00 | calm site (RM_TestSite_calm_v3), staged each run | no (state reads; S.shot captures unread) |
| sc_pit_reads | PASS | - | PASS (all components) | 1 | 28 | 1.00 | calm site via --site-save calm | no (state reads) |
| sc_covered_pit | PASS | - | PASS (all components) | 1 | 34 | 1.00 | calm site via --site-save calm | no (state reads) |
| sc_ways_out | PASS | 83.7 | PASS (B4 access only) | 5 | 49 | 0.93 | calm site (RM_TestSite_calm_v3), staged each run | no (state reads) |
| sc_sluice | PASS | 35.8 | PASS (all components) | 1 | 33 | 1.00 | calm site via --site-save calm | no (state reads) |
| sc_hose_look | PASS | - | PASS | 1 | 57 | 0.99 | calm site (RM_TestSite_calm_v3), staged each run | no (state reads; S.shot captures unread) |
| sc_one_network | PASS | - | PASS | 2 | 38 | 1.00 | calm site (RM_TestSite_calm_v3), staged each run | no (state reads; S.shot captures unread) |
| sc_trench_cover_pawns | PASS | - | PASS | 1 | 17 | UNMEASURED | calm site (RM_TestSite_calm_v3), staged each run | no (state reads; S.shot captures unread) |
| sc_hung_bridge | PASS | 79.1 | PASS (UNMEASURED 4/4 on the old map, 3/3 on calm undrafted) | 3 | 57 | 0.69 | calm site via --site-save calm | no (state reads) |
| sc_ice | PASS | - | PASS | 1 | 36 | 1.00 | calm site (RM_TestSite_calm_v3), staged each run | no (state reads; S.shot captures unread) |
| sc_river | could not run (table command had no verb) | 9.8 | MATCHES x3 | 2 | 13 | UNMEASURED | RM_TestSite_river_v3 via --site-save river | captures for his eye; rows are state reads |
| sc_pit_crowd | PASS | - | PASS | 1 | 19 | UNMEASURED | its own saved site | no (state reads) |
| sc_moat_walkers | PASS | - | PASS | 1 | 43 | 0.99 | calm site (RM_TestSite_calm_v3), staged each run | no (state reads; S.shot captures unread) |
| sc_hole_prison | PASS | 48.7 | PASS 8 of 9 (1 FAIL: prisoner stood mid-feed; DeliverFood branch added) | 10 | 48 | 0.98 | calm site (RM_TestSite_calm_v3), staged each run | no (state reads) |
| sc_toss_flame | PASS | - | PASS | 1 | 19 | UNMEASURED | calm site (RM_TestSite_calm_v3), staged each run | no (state reads; S.shot captures unread) |
| sc_islands_walker | PASS | - | PASS | 1 | 18 | UNMEASURED | calm site (RM_TestSite_calm_v3), staged each run | no (state reads; S.shot captures unread) |
| sc_walk_reload | PASS | - | PASS | 1 | 26 | 0.98 | calm site (RM_TestSite_calm_v3), staged each run | no (state reads; S.shot captures unread) |
| sc_walk_switch | PASS | - | PASS | 1 | 19 | 0.98 | calm site (RM_TestSite_calm_v3), staged each run | no (state reads; S.shot captures unread) |
| sc_walk_second_order | PASS | - | PASS | 1 | 15 | UNMEASURED | calm site (RM_TestSite_calm_v3), staged each run | no (state reads; S.shot captures unread) |
| sc_sprinkler_pump | PASS | - | PASS | 1 | 19 | UNMEASURED | calm site (RM_TestSite_calm_v3), staged each run | no (state reads; S.shot captures unread) |
| sc_faucet_drink | PASS | - | PASS | 1 | 15 | UNMEASURED | calm site (RM_TestSite_calm_v3), staged each run | no (state reads; S.shot captures unread) |
| LOOK_BLIND_READER | none | - | UNRUN: a look after the six scenes, no game | 0 | - | - | - | yes: it is the picture reader |
| OL_OWNER_LOOK_READS | PASS | - | UNRUN: needs evening_20261113 tier + big_pit_scene staging | 0 | - | - | UNDER_LIQUID_LAW_BIGPIT_20261112b exists; not loaded | no (law reads) |
| sc_geyser_tub | PASS | - | PASS | 1 | 17 | UNMEASURED | calm site (RM_TestSite_calm_v3), staged each run | no (state reads; S.shot captures unread) |
| sc_coating_wash | PASS | 41.5 | PASS | 1 | 42 | 0.42 | calm site (RM_TestSite_calm_v3), staged each run | no (state reads; S.shot captures unread) |
| PIT_LOOK_1114_LIVE | PASS | - | PASS 19/19 x2 | 2 | 7 | UNMEASURED | SITTING_20261114_PIT_FIXES via --save | no (readout text) |
| WATER_ONE_SURFACE_LIVE | PASS (to 2026-12-11) | - | FAIL 5/5 (ONE_SHEET read the alpha taper of 9e1f95e899 as a fault; he passed the taper at the live sitting of 2026-12-15 and the rule now reads it PASS) | 5 | 6 | UNMEASURED | FLOWWORKS_OWNER_REVIEW_VISIT13_SMALL_20261125_0957 via --save | partly: reads the drawn mesh colours (cell_draw_census), not pixels |
| LCB_LIT_CHEMFUEL_BLAST_THROWS | PASS | - | UNRUN: needs explosiveknockback_visit tier | 0 | - | - | - | no |
| sc_ladder_weight | PASS | - | no verdict: would_have_been SUCCESS x3; OVERLAY_NOT_CLEAN fixed, then quiet-reading refusals | 2 | 36 | 0.87 | FLOWWORKS_LADDER_WEIGHT_FIXTURE | no |
| sc_tank_port_first_hose | PASS | - | COULD NOT LOOK (git via wsl.exe timeout, 4/4) | 2 | 32 | 1.00 | its fixture | no |
| LIVE_SLUICE_LIFT_DRAINS_THE_FULL_SIDE | PASS | - | PASS x3 (+ plant nolift FAIL) | 3 | 9 | UNMEASURED | calm site via --site-save calm | no (state reads) |
| sc_tar_sheet_fire | PASS | - | PASS | 1 | 114 | 1.00 | calm site (RM_TestSite_calm_v3), staged each run | no (state reads) |
| sc_pipe_down_pit_wall | PASS | - | PASS | 1 | 25 | 0.50 | calm site (RM_TestSite_calm_v3), staged each run | no (state reads; S.shot captures unread) |
| sc_pool_intake_lift | PASS | - | PASS | 1 | 19 | UNMEASURED | calm site (RM_TestSite_calm_v3), staged each run | no (state reads; S.shot captures unread) |
| sc_pump_station_gain | PASS | - | PASS | 1 | 56 | 1.00 | calm site (RM_TestSite_calm_v3), staged each run | no (state reads; S.shot captures unread) |
| sc_two_liquids_one_network | PASS | - | PASS | 1 | 16 | UNMEASURED | calm site (RM_TestSite_calm_v3), staged each run | no (state reads; S.shot captures unread) |
| sc_network_panel | PASS | - | PASS | 1 | 15 | UNMEASURED | calm site (RM_TestSite_calm_v3), staged each run | no (state reads; S.shot captures unread) |
| sc_tank_gauges | PASS | - | PASS | 1 | 15 | UNMEASURED | calm site (RM_TestSite_calm_v3), staged each run | no (state reads; S.shot captures unread) |
| sc_fountain_loop | PASS | - | PASS | 1 | 24 | 0.98 | calm site (RM_TestSite_calm_v3), staged each run | no (state reads; S.shot captures unread) |
| sc_fountain_liquids | PASS | - | PASS | 1 | 39 | 0.98 | calm site (RM_TestSite_calm_v3), staged each run | no (state reads; S.shot captures unread) |
| sc_canal_film_crops | PASS | - | PASS (fill 2.0 m; FAIL 2 in 2 at 1.5 m) | 5 | 75 | 0.99 | calm site (RM_TestSite_calm_v3), staged each run | no (state reads) |
| sc_pour_spreads | PASS | - | PASS | 1 | 17 | 0.98 | calm site (RM_TestSite_calm_v3), staged each run | no (state reads; S.shot captures unread) |
| sc_swale_soaks | PASS | - | PASS | 1 | 15 | UNMEASURED | calm site (RM_TestSite_calm_v3), staged each run | no (state reads; S.shot captures unread) |
| sc_rain_fills_moat | PASS | - | PASS | 1 | 22 | UNMEASURED | calm site (RM_TestSite_calm_v3), staged each run | no (state reads; S.shot captures unread) |
| sc_dig_controls | PASS | - | PASS | 1 | 23 | 1.00 | calm site (RM_TestSite_calm_v3), staged each run | no (state reads; S.shot captures unread) |
| sc_pit_depth_look | PASS | - | PASS | 1 | 19 | UNMEASURED | calm site (RM_TestSite_calm_v3), staged each run | no (state reads; S.shot captures unread) |
| sc_wet_sluice_face | PASS | - | PASS | 1 | 15 | UNMEASURED | calm site (RM_TestSite_calm_v3), staged each run | no (state reads; S.shot captures unread) |
| sc_hidden_body_sign | PASS | - | PASS | 1 | 16 | 0.96 | calm site (RM_TestSite_calm_v3), staged each run | no (state reads; S.shot captures unread) |
| sc_drawbridge_shores | PASS | - | PASS | 1 | 26 | UNMEASURED | calm site (RM_TestSite_calm_v3), staged each run | no (state reads; S.shot captures unread) |
| sc_steel_span_pawn | PASS | - | PASS | 1 | 17 | 0.98 | calm site (RM_TestSite_calm_v3), staged each run | no (state reads; S.shot captures unread) |
| sc_reel_deployed | PASS | - | PASS | 1 | 22 | UNMEASURED | calm site (RM_TestSite_calm_v3), staged each run | no (state reads; S.shot captures unread) |
| sc_works_rebuild_turn | FAIL (tar refinery 2x4 vs defs 4x2) | - | PASS | 5 | 18 | 0.97 | calm site (RM_TestSite_calm_v3), staged each run | no (state reads) |
| sc_every_switch_off | PASS | - | PASS | 1 | 43 | 1.00 | calm site (RM_TestSite_calm_v3), staged each run | no (state reads; S.shot captures unread) |
| sc_raid_finds_its_way | FAIL file / rows UNMEASURED | - | UNMEASURED (raid pause); cast staged, live staging UNRUN | 1 | 2 | UNMEASURED | calm site (RM_TestSite_calm_v3), staged each run | capture of the cast; no reader |
| sc_water_based_damp | none | - | REFUSED FIXTURE_MISSING | 0 | - | - | FLOWWORKS_WATER_BASED_DAMP_FIXTURE (not made) | no |
| sc_bridges_walked | none | - | UNRUN (the sweep stopped before its run) | 0 | - | - | calm site (RM_TestSite_calm_v3), staged each run | no |

## The checks that were FAIL, UNMEASURED, unrunnable or changed

**sc_works_rebuild_turn.** FAIL in the records: the scene's own copy of the approved footprints still had
`RM_TarRefinery` at 2×4. The owner's art of ac87b57633 (2026-12-12) made it 4×2 in the defs and the spec. Class SCENE.
The scene now reads the approved specs from `RM_WorksFootprintMath.cs` (one source). PASS 5/5, 17–20 s.

**sc_raid_finds_its_way.** The rows read UNMEASURED and the file read FAIL, after 21 s of work, while raid tests are
paused. It now stops in 2 s with the pause's words (HARNESS). The scene staged none of the cast its docstring names.
It now stages the cast with no raid call (`--stage-only`, `_raid_stage`): the moat ring round the island, the drawbridge
lowered with its winch, a hostile downed in the drain pit and a covered trench. Each piece is read back as a
`RAID_STAGE_*` row and the whole cast is captured. The live run of the staging is UNRUN because no game was free:
`python.exe src/RimMandrake/FlowWorks/northstar/concept_scenes.py --scene scene_raid_finds_its_way --stage-only --out <json>`.

**sc_canal_fire.** The table ran the whole validation_v2 suite: 671 s on Steve2 on 2026-12-14, 376 s here (17,593
ticks). The suite's E6 row read FAIL there and UNMEASURED here. The check's claim is X10 alone. It now runs
`--phases X` on the calm site: PASS, 141 s, 4,710 ticks. Saving: about 235 s a run. The driver
`validation_v2_live` now loads the calm site instead of a fresh quicktest map.

**sc_canal_film_crops.** FAIL 2 in 2 at first. Four theories were written before the experiments:
- T1, the MOD: refuted.
- T2, the SITE: refuted.
- T3, the HARNESS: refuted.
- T4, the SCENE: confirmed. The 1.5 m fill in a 4-notch canal started exactly on the film's reach line (`RM_FilmMath`,
  5cf5a121c5 of 2026-12-12), and one day's draw put it outside the reach line.

The fill is now 2.0 m. PASS 5/5, 73–84 s (it was 152 s). The planted `film_off` reads FAIL. Run film_1 also met SITE
noise: the calm site's `RM_Protosolpuga` turned hostile (GovernorStop).

**sc_ways_out.** The table ran all seven B4 generators (11,000 ticks, with a dehydration ride) for the five access rows
it claims. It now runs `--b4 access --site calm`: PASS 5/5, 46–65 s, 1,030 ticks. The old form took 77 s with the same 5
rows PASS.

**sc_hung_bridge.** It read UNMEASURED 4 in 4 on the map left by earlier runs: their drafted pawns stood on the arrival
squares of the one-wide trench (HARNESS). On the calm site it read UNMEASURED 3 in 3: pawn b was spawned undrafted and
walked off on its own jobs during pawn a's 900-tick order. Run alone, pawn b arrives in 605 ticks. The `Bite` hediffs
are spawn noise. Fixes: `--site-save calm`, and pawn b is drafted before pawn a's order. PASS 3/3, 57–62 s. About 25 s
of each run is still the two `order_pawn` waits at Normal speed.

**sc_hole_prison.** 1 FAIL in 6 runs: the second prisoner stood up from the forced downing mid-feed and ate nothing
(SCENE). A prisoner that stands mid-feed is now fed by DeliverFood. PASS on the 3 runs after the fix, 41–52 s. The new
branch itself has not yet triggered live (about 1 run in 6).

**sc_river.** It could not run as written: the table command had no verb or scene, so argparse refused it. It is now
`go R1 --site-save river --pace 0`. Pace 1 took 19 s and pace 0 takes 12–13 s, with R1.a/b/c MATCHES in all three runs.

**PIT_LOOK_1114_LIVE.** It reads fixed squares of `SITTING_20261114_PIT_FIXES` but never loaded that save. It now takes
`--save` (`walk_save.py`: it loads with the mod header ignored, because the save records 7 mods outside the list, and
closes 7 stacked VEF faction dialogs). 19/19 PASS twice, 7 s with the load.

**WATER_ONE_SURFACE_LIVE.** It takes `--save` the same way (9 dialogs closed). After the drain, its 4 s sleep at Normal
speed became 240 ticks of `safe_advance`, the same 240 ticks; the verdicts were the same twice. ONE_SHEET_PER_WET_SQUARE
reads **FAIL 5/5**, deterministic: mixed-colour triangles on station 6 (0.08–0.19 of a square) and station 22's corner
(0.74). The other three rules PASS. Cause: 9e1f95e899 (2026-12-14, the walk-look fix for St 26/28) made drowned wall
pieces taper the sheet's alpha by depth. The capture shows one blue sheet with a lighter band on the north face and no
stacked layer. He looked at stations 6 and 22 at the live sitting of 2026-12-15 and said "Looks right.", so the check was
wrong and the taper is right: ONE_SHEET_PER_WET_SQUARE now passes one sheet whose alpha grades by depth and still fails a
second sheet draw, a second flat tone, a graded part of another colour and a sheet stacked over the square.

**LIVE_SLUICE_LIFT_DRAINS_THE_FULL_SIDE.** It ran on whatever map was current, here the walk save, among its stations.
It now uses `--site-save calm`: PASS 3/3, 8–9 s. The planted `nolift` reads FAIL.

**The extension chains** (sc_dig_and_read, sc_dig_finds, sc_fill_tiers, sc_pit_reads, sc_slime, sc_covered_pit,
sc_sluice). All are green on `--site-save calm`, and the table now names it. The records had sc_dig_finds at COULD NOT
LOOK; it now reads PASS. sc_slime spends 211 of its 246 s in `order_pawn` walks at Normal speed. A fast-forward rewrite
took 188 s, and the watch flagged the RM_LiquidCoat coating as an unexpected injury. Reverted; the measurement is a
lesson.

**sc_tar_sheet_fire.** PASS, 114 s. About 90 s of it is 6,000 ticks at one tick a frame (arm A). No tickburst adoption
record exists, and the fire race is random, so no cut was made without paired runs.

**Nine table commands** carried `$(date +…)` out paths. The runners pass argv, so argparse refused them (rc 2). They now
use `<out.json>`.

**sc_ladder_weight, sc_tank_port_first_hose, sc_water_based_damp** (the `scene.py accept` checks):
- Every accept read OVERLAY_NOT_CLEAN, on a fresh process too. Cause: `deviation-journal.jsonl` held 1067 PUT BACK rows
  left by legacy settings writes and their restores. All 210 targets read back at their first value, and the rows made
  every later process unclean. Fixed in the bridge companion (02c44df513, test first): a standalone set and its restore
  settle the journal. Proven live: a set wrote 178 bytes, and its restore removed the file.
- After that fix, sc_ladder_weight read `would_have_been SUCCESS` 3 times. Its verdict was still withheld by the new
  quiet reading: right after the fixture load the bridge refused with "TPS lifecycle has not entered this game", and on
  a later try the storyteller read "not held".
- sc_tank_port_first_hose read COULD NOT LOOK 4/4: `scene.py`'s git read through `wsl.exe` timed out
  (0x8007274c).
- sc_water_based_damp's fixture save does not exist.
- These faults are in `scene.py`, which this brief kept closed. They are filed as lessons
  (`infrastructure/state/lessons/20261215T1011*`).

**Not run:**
- OL_OWNER_LOOK_READS needs the evening_20261113 tier and a big-pit staging.
- LCB_LIT_CHEMFUEL_BLAST_THROWS needs the explosiveknockback_visit tier.
- LOOK_BLIND_READER is a look after the six scenes.
- sc_bridges_walked: the sweep stopped before its run.

## Standing saved maps

Every check this walk touched now loads a saved map before it stages:
- the calm site `RM_TestSite_calm_v3`: the concept scenes, the extension chains, sc_ways_out, sc_hung_bridge, the sluice
  check and the v2 driver;
- the river site: sc_river;
- its named walk save: PIT_LOOK and WATER_ONE_SURFACE;
- its fixture: the three `scene.py` checks.

No check now builds on a blank quicktest plot or on the map the last run left. The scene's own stage is still built on
the loaded site each run, in seconds. A per-scene standing save of the stage itself, in the pattern of the GSS
`keeper_contracts.json` and `northstar/standing.py`, was not made for FlowWorks: no FlowWorks stage takes long enough to
pay for a keeper contract, and the saving on the slow checks is in their clocks, not their staging. Each save is proven by
loading it and running a check on it at least twice with the same verdict: the calm site took over 60 runs of the
concept scenes and the chains, the river site took 3, PIT_LOOK's save took 2 and WATER_ONE_SURFACE's save took 5. The
proof is per save, not per check. Each check that shows `runs` 1 in the table ran once on its save in this walk. Its
second run on the same save is owed.

## The picture

Only WATER_ONE_SURFACE_LIVE reads anything drawn: it reads mesh colours through `cell_draw_census`, not pixels. The
river walk and the concept scenes take captures, but no row reads them. Every other check passes whatever the screen
shows. No fresh judge looked beside the game during this walk: the sitting ended with every game held by other walks.
His look of 2026-12-15 closed the picture question of WATER_ONE_SURFACE above.
