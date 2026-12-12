# DirectSun 0.1.0 in-game acceptance, visit 1 (Steve2)

Driver: detached run RIMMANDRAKE_DRIVE_DIRECTSUN_IN_GAME_ACCEPTANCE_VISIT_ONE, seat BENCH, game Steve2 (SteveDesktop).

## Progress
- 17:05 PST: item claimed, Steve2 bridge taken; next: game-repair (deploy) on Steve2.
- 17:21 PST: small list repaired (33d38e7b1f), build_match homed-mod fix tested (unpublished); running scenes on Steve2.
- 17:29 PST: angle PASS x3, crowns FAIL, sun_by_height UNMEASURED (empty reads); running 16 scenes.
- 17:51 PST: harness repairs published e6c09873f1 (tile columns), 70ca338be9 (fresh maps, felt temp, hediffs); 15 pass rows written; re-running all scenes.
- 18:21 PST: rerun A: creature_lee PASS, cover high PASS; diagnosed mountain staging (rock not cleared, edge inside massif, destroy_batch params), heatstroke wait undrafted. Running rerun B.
- 18:37 PST: repair batch ac01153a27 published; re-running all chains (run 3).
- 19:01 PST: 35 earlier runs rowed (51 rows). Harness 9fda8e2615 + 5f63f480ed (advance puts the current map back; red/green selftest). Run 4: mined PASS all 4; re-running all scenes on 5f63f480ed.
- 19:29 PST: run 5 on 5f63f480ed: PASS cover, mountain_bulk (both with a planted FAIL), animals_dash, creature_lee. 75 rows. Fix: map_at names test settlements (the naming dialog paused the clock and moved the view).
- 20:18 PST: harness 38d12d9144. PASS counted with planted FAIL: sun_by_height (zenith 30), crowns (--keep-tree), cover, mountain_bulk. The rows cite Transient/ds_planted.py; its copy is visit_1/planted.py. Open: lee awning, panels, sand_glare, readouts, colonist drafted path, forest 18%, band_drawn camera, crops/settings glow grid, camp rice rates, band_takes interaction, tick_cost all_off, mined (repair not shown red).

## State at the end of this run (2026-12-11 21:08 PST)

Game Steve2 on the 20-mod DirectSun tier (Weather Suite pair added, 33d38e7b1f); identity mod_hash sha256:7916776b, build 1.7.5028 rev893. 98 rows.

Counted PASS (8): sun_by_height, cover_at_two_heights, mountain_bulk_and_height, crown_disc_and_felling (each with a planted FAIL in its row), animals_dash, creature_lee_moves, air_heat_not_cooled, sun_stands_still (scene code unchanged but the shared map and advance helpers; the in-run foil is the red side).

PASS but not counted (repair not shown red; their planted switch reads UNMEASURED by design): mountain_mined_and_unroofed, band_takes_heat_and_light, C_tick_cost, same_numbers_every_biome (L1a tightened by the fresh reader, a7ce7f4131).

Open, UNRESOLVED (not traced to a cause): lee_of_solids (the awning's up-sun cell reads shade), panels_in_shade (band == part output), sand_glare (lee exposure 1.00 on sand and paving), readouts_name_cause (mast reads 'shade tent', moving reads ''), forest_floor (18 % crown shade), colonist_shade_path (the drafted colonist leaves the line 25 %), settings_each_off (the mountain row's part is not read on the camp's built massif).
Open, SITE (dark map at local night; strange row 4, explained): crops_in_shade, whole_mountain_camp. COULD NOT LOOK: mountain_band_drawn (camera state unreadable).

Harness repairs (all published, selftest red on the parent where a selftest case exists): map drop and reuse, tile columns, felt and hediff reads, held colonists, whole-map rock clear, built massifs, cool-air and Cold Snap controls, advance keeps the current map, test settlements named, growth-rate parse, glow through jawa/glow_at, daylight tile choice, tuple-keyed result write, crowns wait 95 ticks and --fresh-map, angle find_site. Fresh read of the scene files: 7840b60903, repaired by the reader in a7ce7f4131. build_match homed-mod fix: 76701c1f77.

Owed by the next run: red-seen records for every live decider of live_direct_sun_scenes.py, live_direct_sun_angle.py and live_tree_crowns.py (red-seen refuses a fault in the test; each needs a planted mod fault, a DLL build and a live run); the labelled walk savegame on ArchBig or ArchSmall; the open checks above.

## Exit
ingame_rows: {C_tick_cost: unmeasured, sc_air_heat_not_cooled: pass, sc_animals_dash: pass, sc_band_takes_heat_and_light: unmeasured, sc_colonist_shade_path: unmeasured, sc_cover_at_two_heights: pass, sc_creature_lee_moves: pass, sc_crops_in_shade: unmeasured, sc_crown_disc_and_felling: pass, sc_forest_floor: unmeasured, sc_lee_of_solids: unmeasured, sc_mountain_band_drawn: unmeasured, sc_mountain_bulk_and_height: pass, sc_mountain_mined_and_unroofed: unmeasured, sc_panels_in_shade: unmeasured, sc_readouts_name_cause: unmeasured, sc_same_numbers_every_biome: unmeasured, sc_sand_glare: unmeasured, sc_settings_each_off: unmeasured, sc_sun_by_height: pass, sc_sun_stands_still: pass, sc_whole_mountain_camp: unmeasured}
strange_open: 0
savegame: none (owed; the walk save belongs on ArchBig or ArchSmall and the exit is not met)
exit_met: false
