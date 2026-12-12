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
