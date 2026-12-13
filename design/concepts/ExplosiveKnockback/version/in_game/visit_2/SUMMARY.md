# ExplosiveKnockback 0.3.0 — in-game acceptance visit 2 (run five)

Driver: detached run RIMMANDRAKE_DRIVE_EXPLOSIVEKNOCKBACK_IN_GAME_VISIT_TWO_RUN_FIVE on Steve2 (SteveDesktop).
Checks owed this visit (rerun_relation.py): sc_barrage_perf (C# changed; its last row was UNMEASURED), sc_blast_show (art_judge_brief.md changed).

## Progress
- 2026-12-13 00:05 PST: bridge Steve2 taken (BENCH). The unit's WSL_INTEROP (/run/WSL/1_interop -> 2_interop) is dead: every .exe call fails "Invalid argument"; run on a live socket (/run/WSL/597_interop). ArchBig and ArchSmall both held by live BENCH runs (WreckedMachines visit 1; DirectSun Test Pilot).
- 00:17 PST: Steve2 deployed (game-repair ok), tier explosiveknockback_visit (27 mods) loaded. sc_blast_show program rows 27 of 27 PASS (release build; captures D:\RimTest\data\scratch\scene_runs\20261213T001340_scene_blast_show_Steve2_38248); art judge look next.
- 00:40 PST: art judge (fresh, rm-judge) on the 16 sc_blast_show captures: KEEP no. blast_show_crater_scar REFUSED: he_tile_scar and anti_soil_scar are cut by straight lines on map-section edges (x=51, x=102, z=34). Other bars PASS (evidence/art_judge_sc_blast_show.md).
- 00:50 PST: diagnosed live on Steve2 (probes in D:\ClaudeWork\rimmandrake\scratch\ek_scar_*): a freshly spawned 20-wide crater or scorch at a section's top-right cell is drawn only inside its own section; past its east and north lines nothing. Class MOD (the scar defs draw in the section map mesh, MapMeshOnly).
- 00:55 PST: sc_barrage_perf on ArchSmall: deploy, proof build and the 27-mod list in; the runner stopped "map too small" (no map loaded); between my two scripts ArchSmall's lock went to a WreckedMachines deploy. ArchBig held by the WreckedMachines visit all along.
- 01:05 PST: red: proof/scar_section_corner.py FAIL on the parent (own 25.6 / 9.0, the three quadrants past the lines 0.0-0.8; evidence/scar_section_corner_red.txt); T_SCAR_DRAW_OFFLINE red on the parent (12 of 12 MapMeshOnly). Fix cd60f4e342: the 12 scar defs RealtimeOnly. Redeploying Steve2.
- 01:00 PST: after the fix (deploy c1dc964b3d): scar_section_corner PASS (crater own 15.9 vs 16.6/14.3/21.0; scorch own 21.6 vs 26.6/24.8/23.1). sc_blast_show site repair c1dc964b3d (clear the jungle canopy, CANOPY 12 cells; planted show_off: 20 FAIL rows). sc_blast_show real run 20261213T005906: 27 of 27 PASS, scars whole.
- 01:10 PST: art judge 2 (fresh) on run 20261213T005906: crater_scar PASS (fix confirmed); blast_show_fire_and_flash REFUSED: ied_soil_fire is 43% flat light grey over the flash.
- 01:25 PST: diagnosed live on Steve2: the grey is in the game's own screen too (not the capture); IED blasts read grey in 2 of 6 at cells where shells read 0 of 6. Cause: a destroyed building (the IED) throws vanilla's white DustPuffThick (alpha-blended, MoteOverhead), drawn over our additive flash on the same layer. Class MOD. Red: T_FLASH_LAYER_OFFLINE (3 of 3 light flecks on MoteOverhead) and proof/ied_flash_dust.py FAIL (worst 8.15% of 10 blasts; evidence/ied_flash_dust_red.txt). Fix 25eb28e4c2: flash, fireball and sparks on layer Gas. Redeploying Steve2.
- 01:28 PST: the pipeline defect (dead WSL interop in units) was already fixed upstream by another run (877d38a85f, b25857dff7); this run's duplicate edit was dropped.
- 01:33 PST: Steve2 on 25eb28e4c2 (identity mod_hash sha256:fad9e6b5...). sc_blast_show run 20261213T013319: 27 of 27 PASS, 0.0% flat grey on all 8 fire frames. sc_ied_flash_dust green: worst 0.01% of 10 IED blasts (evidence/ied_flash_dust_green.txt).
- 01:40 PST: art judge 3 (fresh): fire_and_flash PASS (the flash fix shown); blast_show_crater_scar REFUSED: the scorch's pale ash fringe (Scorch_1: lightest 1% at L 189) reads lighter than soil and stone, not "a dark ragged rim". Class MOD. Red: T_SCORCH_RIM_OFFLINE 18 of 18. Fix 40363143ed: the 6 scorch defs multiply their art by color (102,102,102).
- 01:50 PST: Steve2 on 40363143ed (mod_hash sha256:2cd9b7f9...). sc_blast_show run 20261213T014950: 27 of 27 PASS; scar_section_corner PASS again (crater weakest 0.93, scorch 0.70 of own); sc_ied_flash_dust UNDECIDED (9 blasts at most 0.01%, one 0.74%), decided PASS by the look of judge 4 (the 0.74% is a grey ground patch still there after the blast).
- 01:57 PST: art judge 4 (fresh): crater_scar PASS (dark ragged rims), scales PASS, smoke and soot PASS, EMP and water PASS; fire_and_flash REFUSED again: ied_soil_fire (the scene's first blast, tick 1) has about 50 of 81 cells of hard cell-square flat grey (28.7%). Cell squares are not the dust puffs of the first finding. Not reproduced away from the scene (0.0% in 19 of 20 IED blasts), by painting the pad just before the blast (0 of 6), nor in one probe scene run with a shot before the blast (0.0%). Seen in 3 of 6 scene runs. Cause not found: hunt opened (note on the item; hunt_open.py could not reach the Conductor log from SteveDesktop).
- 02:03 PST: sc_barrage_perf UNMEASURED, COULD NOT LOOK: ArchBig (WreckedMachines visit 1) and ArchSmall (DirectSun rehearsal) held by live BENCH runs at every check (00:55, 01:30, 01:36, 01:53 PST).

## Mod fixes made in this sitting (the steward run is their fresh reader)
- cd60f4e342: the 12 scar defs drawerType RealtimeOnly (scars were cut at 17x17 map-section lines). Red: T_SCAR_DRAW_OFFLINE 12 of 12; sc_scar_section_corner FAIL (own 25.6 / 9.0, past the lines 0.0-0.8). Green: both PASS.
- 25eb28e4c2: the flash, fireball and spark flecks on layer Gas, above the game's building dust (DustPuffThick, MoteOverhead) that drew flat grey over the flash. Red: T_FLASH_LAYER_OFFLINE 3 of 3; sc_ied_flash_dust FAIL worst 8.15%. Green: PASS worst 0.01%. The first-pad cell squares of the hunt remain.
- 40363143ed: the 6 scorch defs color (102,102,102). Red: T_SCORCH_RIM_OFFLINE 18 of 18. Green: PASS; judge 4 passes the scar bar.
- Site repair c1dc964b3d (SITE): scene_blast_show clears the jungle canopy round the station; planted show_off read 20 FAIL rows, the real run 27 of 27 PASS.

## Walk save
No new walk save was written in this visit. The visit 1 save EK_V030_VISIT1_WALK_20261212 stands: the three fixes are def changes (scar drawer, fleck layers, scorch colour), and a save holds only the def names, so the save shows them when loaded on the new build. Its stations are all labelled "changed since your last look" (visit 1). Nothing new was staged on any game's Saves folder in this visit.

## Exit
ingame_rows: {sc_barrage_perf: unmeasured, sc_blast_show: fail, sc_scar_section_corner: pass, sc_ied_flash_dust: pass}
strange_open: 0
savegame: C:\Users\Mandrake\AppData\LocalLow\Ludeon Studios\RimWorld by Ludeon Studios\Saves\EK_V030_VISIT1_WALK_20261212.rws
exit_met: false

sc_scar_section_corner and sc_ied_flash_dust are new checks of this visit; their newest rows (40363143ed) read PASS, and the mod fix each guards is on the rows of their red runs and of the sc_blast_show rows (cd60f4e342, 25eb28e4c2). exit_met false: sc_blast_show's newest row is UNRESOLVED (judge 4 refused fire_and_flash on the first pad's grey cell squares; hunt open), and sc_barrage_perf is unmeasured (no Archmagi game free). Strange things: 18 lines in strange.jsonl, each explained, or filed as the hunt note or as polish candidates in version/polish.md.
