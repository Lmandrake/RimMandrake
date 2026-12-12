# ExplosiveKnockback 0.3.0 — in-game acceptance visit 1 (run three)

Driver: detached run RIMMANDRAKE_DRIVE_EXPLOSIVEKNOCKBACK_IN_GAME_VISIT_ONE_RUN_THREE on Steve2 (SteveDesktop), tier explosiveknockback_visit, proof build.

## Progress
- 2026-12-11 23:20 PST: rows.jsonl held 53 testq rows (Steve2, mod_sha 5854321d51): 44 PASS, 9 FAIL UNRESOLVED. The 9 FAILs are one shared command (knockback_runner batch calibration..shield_counter); its log shows only spared_states FAIL (sleeper moved, not in bed) and the other 9 scenes PASS. testq's read_ek_scenes judged every check on every scene of the shared command (pipeline defect, fixing).
- Steve2 deployed (game-repair ok), proof build in, tier explosiveknockback_visit loaded.
- 23:56 PST: release-build scene.py checks on Steve2 (fixture RM_Stage_ExplosiveKnockback copied from ArchBig, md5 c06a3a05): 9 of 9 PASS after two check repairs: sc_gas_chain_pawn_on_cover V_UNHURT (HARNESS, 4fb58f4776, plant shove_hurts FAIL / real PASS) and sc_settings_sweep_show_switches station off the 100-wide map (SITE, 408279bd7b, plant switches_ignored FAIL / real PASS).
- 00:26 PST: proof-build checks: map_agreement (owed) 125 of 125 after re-exporting the stale 2026-11-17 cases (HARNESS); sc_save_in_air PASS; shared batch 10 of 10 PASS after the spared_states SITE repair (921fdf38db; plant f.inBed=false FAIL, real PASS). The 9 testq UNRESOLVED rows are classed APPARATUS FAULT.
- 00:40 PST: pipeline fix 39920e52c8 (stage6_checks.read_ek_scenes: a check on a shared command reads only its own scenes; selftest red on the parent, green now, 17 of 17 mutants caught).
- 01:05 PST: sc_walk_frames PASS (21 pairs, mod-on p99 28.1 ms vs mod-off 29.3 ms, -4.1 percent). sc_barrage_perf UNMEASURED COULD NOT LOOK: the bar's machine is Archmagi; ArchBig is under the user's hold (FlowWorks 0.2.0 walk) and ArchSmall is held by a live BENCH run. On Steve2 the same command read window p99 23.7 ms (mod-off 37.6 ms), attached, not counted.
- 01:20 PST: walk save: Saves backed up to D:\ClaudeWork\rimmandrake\backups\steve2_saves_before_ek_walk_20261212T0120; Steve2 restarted so the walk is staged by a process with no settings deviation (walk_twins.py refuses a tuned save).
- 01:22 PST: walk save EK_V030_VISIT1_WALK_20261212 (Steve2 Saves): staged by a fresh game process on the proof build of 921fdf38db, tier explosiveknockback_visit, fresh AridShrubland quicktest. 21 stations: the 16 old ones (AFTER at z 12, START at z 42), the four 0.2.0 throws (AFTER z 72, START z 102, x 12-57), and station 21, new in 0.3.0 (landing_impact_survives_reload, x 72): a shell set off 2 ticks before the save, so 2 carriers are in the air in the save. Sign 13 names no fixed count. No mod_settings_field write (settings through the proof's own setter, reset to shipped before the save). walk_twins.py check: ok, 42 signs, 21 aftermath each with its START twin, not tuned. Look labels: every station "changed since your last look" (its inputs are the mod's Source and Defs, changed in 0.3.0). Script: visit_1/scripts/walk_save.py. Loaded on the release DLL: map ready, 2 carriers at load, 0 after 60 ticks, Steel 75 at 79,72 and the component at 72,79 once each, the minified tree stayed on its cell; 0 error lines in Player.log after the load line.
- 01:24 PST: fresh read of the pipeline fix 39920e52c8 complete (Codex reader): stage6_checks.py passed; selftest_stage6_checks.py repaired by the reader (817e59ae19, a mutant counts as caught only on a failing exit), published; the boundary decision withdrawn.
- 01:25 PST: build_match check names the 9 release scene.py checks for a rerun (RM_KnockbackProof.cs changed by the spared_states repair after they ran); rerunning them on the release build of 921fdf38db.
- 01:57 PST: the 9 release scene.py checks rerun on the release build of 921fdf38db: 9 of 9 PASS. sc_gas_chain_pawn_on_cover's control lane went UNLAID once more (the staged Fire died before the cloud burned; 2 of 5 control lanes this visit): scene repaired (SITE, 21f03b54d0: the fire is lit again, up to 3 times, when it dies before the cloud burns); plant shove_hurts FAIL, real PASS 10 of 10. FlowWorks, Ignition, MandrakePatches and the biome kits were redeployed to Steve2 first: origin moved them during the visit (942f64203f, Harmony finalizers in 9 mods, not EK), and scene.py refused WRONG_BUILD on the stale FlowWorks.
- 02:00 PST: the walk save copied to ArchBig's Saves (new file, md5 219fad7a matches; sign sidecar too), where he walks; ArchBig itself was not touched (his hold: pipe off game:ArchBig).

## Owed cases
- map_agreement (unrun.jsonl, the road back): 125 of 125 PASS after re-exporting the stale 2026-11-17 case file (HARNESS; red reading 114 of 115 on the old file).
- Blind cycle 1: L1-NK1 and L1-NK2 are decided by sc_blast_kinds (testq PASS row of this visit); L1-NK3 by sc_lookup (testq PASS row); F8 owes no live case.

## Classes of the non-PASS rows
- 9 testq FAIL rows of the shared knockback_runner command: APPARATUS FAULT (the reader judged every check on every scene; pipeline fix 39920e52c8, fresh read done, reader's repair 817e59ae19). spared_states itself: SITE (the scene re-pinned the bed too early; 921fdf38db).
- sc_gas_chain_pawn_on_cover: HARNESS (V_UNHURT allowed set lacked Ignition's smoke hediffs; 4fb58f4776), then SITE twice (the staged fire went out; 21f03b54d0).
- sc_settings_sweep_show_switches: SITE (station off the 100-wide stage map; 408279bd7b).
- map_agreement: HARNESS (stale case file).
- sc_barrage_perf: COULD NOT LOOK (the bar's machine is Archmagi; no Archmagi game was free all visit: ArchBig under his hold, ArchSmall held by a live BENCH run). The Steve2 reading is on the row, not counted.
- No mod-wrong line; no mod fix in the sitting (every repair was a scene, a check or a proof-build site).

## Walk build
build_match.py check (02:00 PST): 65 checks read, 1 to run (sc_barrage_perf), and the walk build WAIT: it is read on Archmagi, where he walks; ArchBig's EK copy is under his hold and was not deployed or read from here.

## Exit
```
ingame_rows: {sc_mortar_throw: pass, sc_over_sandbags: pass, sc_pawn_arc: pass, sc_spared: pass, sc_mass_and_power: pass, sc_recovery: pass, sc_hose_drop: pass, sc_settings_off: pass, sc_settings_sweep: pass, sc_wall_stop: pass, sc_pawn_hits_pawn: pass, sc_door_water: pass, sc_shield: pass, sc_storeroom_mortar: pass, sc_all_fly_no_cap: pass, sc_open_storage: pass, sc_closed_containers: pass, sc_heavy_knock: pass, sc_blast_kinds: pass, sc_only_explosions: pass, sc_lookup: pass, sc_gas_chain: pass, sc_cauldron_gas: pass, sc_cover_breaks: pass, sc_pit_fall: pass, sc_pit_enemy: pass, sc_no_careless_fall: pass, sc_pit_fetch: pass, sc_frame_probe_check: pass, sc_barrage_perf: unmeasured, sc_gas_shove_into_pit: pass, sc_killed_thrown: pass, sc_goods_obstacles: pass, P_heavy_skip: pass, P_emp_no_throw: pass, P_fire_half: pass, P_harmful_unpatched: pass, P_items: pass, P_shelf: pass, P_in_pit_skip: pass, P_no_cross: pass, P_corpse_into_pit: pass, P_body_override: pass, P_impact_factor: pass, P_lookup_zero_wins: pass, P_goods_fly_midair: pass, P_goods_fly_lands: pass, P_goods_fly_wall: pass, P_goods_fly_rebound: pass, P_goods_fly_off: pass, P_container_thrown: pass, P_land_no_bump: pass, P_land_no_bump_pit: pass, P_gas_clumps: pass, sc_pawn_arc_carried_thing: pass, sc_pawn_arc_bruise_sizes: pass, sc_pawn_land_on_pawn_sizes: pass, sc_lookup_sources: pass, sc_pawn_arc_sandbag_no_contact: pass, sc_gas_chain_pawn_on_cover: pass, sc_storeroom_mortar_rebound_legs: pass, sc_blast_show: pass, sc_settings_sweep_show_switches: pass, sc_save_in_air: pass, sc_walk_frames: pass}
strange_open: 0
savegame: C:\Users\Mandrake\AppData\LocalLow\Ludeon Studios\RimWorld by Ludeon Studios\Saves\EK_V030_VISIT1_WALK_20261212.rws
exit_met: false
```
Also on Steve2: D:\ClaudeWork\rimmandrake\instances\b\Saves\EK_V030_VISIT1_WALK_20261212.rws. exit_met false: sc_barrage_perf is unmeasured (no Archmagi game free) and the walk build is unread on Archmagi.
