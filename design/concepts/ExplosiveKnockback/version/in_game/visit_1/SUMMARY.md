# ExplosiveKnockback 0.3.0 — in-game acceptance visit 1 (run three)

Driver: detached run RIMMANDRAKE_DRIVE_EXPLOSIVEKNOCKBACK_IN_GAME_VISIT_ONE_RUN_THREE on Steve2 (SteveDesktop), tier explosiveknockback_visit, proof build.

## Progress
- 2026-12-11 23:20 PST: rows.jsonl held 53 testq rows (Steve2, mod_sha 5854321d51): 44 PASS, 9 FAIL UNRESOLVED. The 9 FAILs are one shared command (knockback_runner batch calibration..shield_counter); its log shows only spared_states FAIL (sleeper moved, not in bed) and the other 9 scenes PASS. testq's read_ek_scenes judged every check on every scene of the shared command (pipeline defect, fixing).
- Steve2 deployed (game-repair ok), proof build in, tier explosiveknockback_visit loaded.
- 23:56 PST: release-build scene.py checks on Steve2 (fixture RM_Stage_ExplosiveKnockback copied from ArchBig, md5 c06a3a05): 9 of 9 PASS after two check repairs: sc_gas_chain_pawn_on_cover V_UNHURT (HARNESS, 4fb58f4776, plant shove_hurts FAIL / real PASS) and sc_settings_sweep_show_switches station off the 100-wide map (SITE, 408279bd7b, plant switches_ignored FAIL / real PASS).
- 00:26 PST: proof-build checks: map_agreement (owed) 125 of 125 after re-exporting the stale 2026-11-17 cases (HARNESS); sc_save_in_air PASS; shared batch 10 of 10 PASS after the spared_states SITE repair (921fdf38db; plant f.inBed=false FAIL, real PASS). The 9 testq UNRESOLVED rows are classed APPARATUS FAULT.
