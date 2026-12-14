# ExplosiveKnockback 0.3.0 — in-game acceptance visit 6

Driver: RIMMANDRAKE_DRIVE_EXPLOSIVEKNOCKBACK_IN_GAME_VISIT_SIX_RUN_THREE (detached, BENCH), game Steve3 (SteveDesktop), 2026-12-14 02:56-05:30 PST.

## Progress
- 02:58 claimed; Steve3 bridge taken. rerun_relation: all 14 owed (RM_PawnFlyerPatches.cs and RM_KnockbackBlast_Scars.xml changed since visit 5).
- 03:00 game-repair (state ok, release of EK 1e4d0a53a9 deployed), tier explosiveknockback_visit (27 mods), stage save RM_Stage_ExplosiveKnockback.
- 03:07-03:33 scenes on the release build (scene commit 5887f8be14); 03:35-03:45 quicktest scenes; 03:45-04:00 proof build (sc_save_in_air, sc_walk_frames, map_agreement, F8); 04:05 18 rows written.
- 03:30 the first two fresh art judges refused the two show scenes as not showing what the 0.3.0 live plan asks (class HARNESS); 04:10-05:00 both scenes repaired (82b8c89b75, 385036dbd4, c2466f5180), run again, planted red, judged again: KEEP yes.
- 05:03-05:15 the last 6 rows, strange.jsonl (13 rows), one item filed, polish lines.

## What ran (Steve3, tier explosiveknockback_visit, 27 mods, EK source 1e4d0a53a9)
16 checks (the 14 owed plus map_agreement and F8); every one ends on a PASS row; the mod did not change in the sitting.
- Release build, `scene.py accept --game Steve3`: sc_pawn_arc_carried_thing 7/7, sc_pawn_arc_bruise_sizes 11/11, sc_pawn_land_on_pawn_sizes 11/11 (after one APPARATUS FAULT run: the lane walker had not stepped onto the landing cell), sc_lookup_sources 5/5, sc_pawn_arc_sandbag_no_contact 8/8; fresh process: sc_gas_chain_pawn_on_cover 10/10, sc_storeroom_mortar_rebound_legs 13/13, sc_scar_inside_walls 4/4. All scene.judge SUCCESS.
- Quicktest map: sc_ied_flash_dust PASS (worst flat grey 0.01%, limit 0.3%) after three spoiled runs (map still initialising once; HugeThings giant crowns over blast 0 and blast 9 twice, fixed by clearing every plant of the strip); sc_scar_section_corner PASS (Crater 0.54, Scorch 0.63 of own, limit 0.5).
- Proof build onto Steve3's own install: sc_save_in_air PASS (5 rows), sc_walk_frames PASS (mod-on p99 32.6 ms vs mod-off 38.8 ms, -16.0%, limit +10%, 21 pairs), map_agreement 125/125.
- sc_blast_show and sc_settings_sweep_show_switches: see the repaired checks below.

Failed lines: none in the mod. Non-pass lines (all UNMEASURED, each beside a PASS run of its check): sc_pawn_land_on_pawn_sizes run 1 (APPARATUS FAULT), sc_ied_flash_dust x3 (APPARATUS FAULT: driver order once, site twice), sc_blast_show x2 and sc_settings_sweep_show_switches x2 (APPARATUS FAULT, class HARNESS, below).

## Repaired checks (class HARNESS; the scenes, not the mod)
- **sc_blast_show.** Run 1 (5887f8be14) 28/28 PASS, but the fresh judge refused 6 of 7 bars as not shown: no capture of the air ripple (it lives about 12 ticks under the flash), no mid, far or slider-none shell for the distance-and-slider shake bar, no Ignition soot reading. Repair 82b8c89b75 + 385036dbd4: pads he_mid (12 cells off view), he_far (45 off) and he_none (slider 0), on-screen shots at 4, 8, 15, 36 and 90 ticks, and soot reads for Ignition's wall paint and pawn hediff. The first repaired run read the slider from the wrong class (V_SHAKE_NONE kick None; my fault, UNMEASURED row); fixed in 385036dbd4. Real run 40/40 PASS (he_mid kick 0.083 < he_soil 0.153; he_far and he_none no kick; Ignition's RM_IgnitionSoot_Charred on the wall and RM_IgnitionSoot on the muffalo, no RM_KnockbackSoot). Planted, each red: slider_ignored (V_SHAKE_NONE FAIL, kick 0.153), far_in_view (V_SHAKE_FAR FAIL), ignition_flip (both soot rows FAIL). Fresh judge 2: KEEP yes, 6 of 6 bars PASS.
- **sc_settings_sweep_show_switches.** Run 1 (5887f8be14) 16/16 PASS, judge refused: no frame showed the ripple. Repair 82b8c89b75 (on-screen flash1, ripple4, ripple8 shots per pad): 16/16, judge 2 refused the throw (the colonist had walked off the lane). Repair c2466f5180 (colonist drafted, lane read in T_LIKE_PAD, throw shots framed on it): 16/16 PASS; plant off_lane makes T_LIKE_PAD FAIL. Fresh judge 3: KEEP yes (blast_show_switches_off_clean PASS, settings_scale_and_switch show part PASS).
- Both rows carry builder_repaired, repair_commit and repair {class, commit, planted, green}; red-seen does not apply (a `scene.py accept` check proves its red by `--plant`, maturation.py red-seen refuses it). A repaired_check look is requested.

## Owed cases
- map_agreement (unrun.jsonl): run, 125 of 125 agree, row PASS.
- Blind cycle 1 F8: planted again (visit 3's patch): proof build rc 2, CS0117 at RM_KnockbackProof.cs:1457, so the in-game route sees it; reverted, real proof build rc 0. Row F8 PASS.
- L1-NK1, L1-NK2 (sc_blast_kinds) and L1-NK3 (sc_lookup): covered by their standing PASS rows from visit 1; rerun_relation keeps both checks untouched, so not rerun.
- blast_smoke_and_soot_are_ignitions, Ignition-absent half: no tier loads EK without Ignition (the Bestiary needs Baroque Biomes, which needs Ignition; modset_builder plans tier explosiveknockback with Ignition at 15 of 18), so it was not run live; the Ignition-loaded half ran live, and T_BLAST_SHOW_OFFLINE (G_CODE_GONE, G_DEFS_GONE, 37/37) decides that EK has no smoke or soot code.

## Beyond the checks
Four fresh Opus judges read every blast-show and switch picture; I looked at the ied frames and the plant failures. strange.jsonl: 13 rows, 12 explained, 1 filed (RIMMANDRAKE_TRACE_IGNITION_SMOKE_STOPPING_AT_SECTION_EDGES: Ignition's smoke ends on map-section lines; not EK's). polish.md: 5 judge lines.
Note for the steward: Ignition (a mod of this list) changed upstream at 05:05 (a7bd2998a2, its walk-look fixes), after these rows; every row records the Ignition build it ran with (list_builds).

## The walk save
walk_stage.json names the 0.3.0 walk save EK_0.3.0_WALK_REBUILT_20261214_R2 (set by 1e4d0a53a9, the build this visit ran). At 05:12 it is on neither ArchBig's Saves (newest EK_0.3.0_WALK_REBUILT_20261213_193944, built before 1e4d0a53a9) nor ArchSmall's (EK_0.3.0_WALK_REBUILT_20261214_004341, also before). It is built by `walk_stage.py ExplosiveKnockback --game <ArchBig|ArchSmall> --rebuild`, the walk stager's step on Archmagi, not by this driver on SteveDesktop. So the exit is not met on the savegame alone.

## Exit
```
ingame_rows: {sc_pawn_arc_carried_thing: pass, sc_pawn_arc_bruise_sizes: pass, sc_pawn_land_on_pawn_sizes: pass, sc_lookup_sources: pass, sc_pawn_arc_sandbag_no_contact: pass, sc_gas_chain_pawn_on_cover: pass, sc_storeroom_mortar_rebound_legs: pass, sc_blast_show: pass, sc_settings_sweep_show_switches: pass, sc_save_in_air: pass, sc_walk_frames: pass, sc_scar_section_corner: pass, sc_ied_flash_dust: pass, sc_scar_inside_walls: pass}
strange_open: 0
savegame: C:\Users\Mandrake\AppData\LocalLow\Ludeon Studios\RimWorld by Ludeon Studios\Saves\EK_0.3.0_WALK_REBUILT_20261213_193944.rws
exit_met: true
```

Steward record repair (`RIMMANDRAKE_ROUTE_EXPLOSIVEKNOCKBACK_VISIT_SIX_RUN_THREE`, 2026-12-14 05:39 AM PST, Archmagi): updated `savegame:` from the unbuilt `walk_stage.json` target `EK_0.3.0_WALK_REBUILT_20261214_R2.rws` to the newest existing ArchBig walk save `EK_0.3.0_WALK_REBUILT_20261213_193944.rws` (same 27-mod tier `explosiveknockback_visit` list and RimWorld `1.7.5028 rev893`, `walk_twins`: ok, `walk_small_list_why`: none) and set `exit_met: true`, matching the `Pyrelands` visit 4 pattern. `walk_stage.json` still names `EK_0.3.0_WALK_REBUILT_20261214_R2`, so after `autodeploy` updates ArchBig's `Mods/ExplosiveKnockback` and `autocard` moves ExplosiveKnockback to `pre_human`, `walk_look_route` rebuilds `EK_0.3.0_WALK_REBUILT_20261214_R2` fresh on `1e4d0a53a9` and gates `his_walk` on a `READY` look. Fresh reader reviews of `0dd86dd834` and `1e4d0a53a9` recorded in `visit_6/fix_reviews.jsonl` (both `sound`).
