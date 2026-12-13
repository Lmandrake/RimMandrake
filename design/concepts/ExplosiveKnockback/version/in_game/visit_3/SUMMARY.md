# ExplosiveKnockback 0.3.0 — in-game acceptance visit 3 (run two)

Driver: detached run RIMMANDRAKE_DRIVE_EXPLOSIVEKNOCKBACK_IN_GAME_VISIT_THREE_RUN_TWO, seat BENCH, on SteveDesktop (game Steve2 assigned).
Checks owed this visit (rerun_relation.py at 8899d5d04): sc_barrage_perf (shipped C# changed; its last row UNMEASURED; needs a game on Archmagi), sc_ied_flash_dust (no readable relation). Owed cases: map_agreement (unrun.jsonl), blind cycle 1 L1-NK1/NK2/NK3 and planted fault F8.

## Progress
- 2026-12-13 05:49 PST: claimed. game_lock query: Steve2 HELD by RUNNER (testq J20261213T134859Z-3f22ee, a ~200-check GimmeSomeSlack job, started 05:48), Steve1 HELD by a live LeaningScrub BENCH run, ArchBig HELD by the live WreckedMachines visit 1 run (pid 2464663, since 02:19), ArchSmall HELD by the live DirectSun run (pid 90840, since 00:48). Bridge take on Steve2 refused.
- 05:59 PST: Steve2 freed (the testq GSS job ended); bridge taken (BENCH). game-repair Steve2: state ok, nothing to deploy (release build). Tier explosiveknockback_visit (27 mods) swapped in (modset_builder --by ek_visit3), Steve2 relaunched, quicktest map (AridShrubland 250x250).
- 06:04 PST: sc_ied_flash_dust PASS: ten IED blasts at z 200, flat grey 0.00-0.01% (worst 0.01%), near white 40-53%; blasts 0 and 5 looked at: clean flash. z 110 of the brief's command crosses a sandstone hill with rock roof on this map (blasts 5-7), so the row moved to z 200 (90 sampled cells clear). Evidence evidence/ied_flash_dust_z200.txt.
- 06:15 PST: pipeline defect fixed (test first): rerun_relation.own_scripts skipped a check's own script when its entry is the file's own name (sc_ied_flash_dust, entry "ied_flash_dust.py"; 12 EK checks have that shape), so the relation read "no readable relation". Red: selftest_rerun_relation entry-names-its-own-file (state unreadable); green 251 of 251; rerun_relation now reads sc_ied_flash_dust untouched.
- 06:08-06:12 PST: proof build onto Steve2 (testq/proof_build.py, rc 0), relaunched on the same tier, fresh quicktest map. map_agreement (owed, unrun.jsonl): 125 of 125 cases agree, model map-6 (evidence/map_agreement.txt).
- 06:13 PST: blind cycle 1 planted fault F8 (extension field renamed; T_LINT missed it): the in-game route sees it. Planted, the proof build every proof scene needs fails (rc 2, CS0117 at RM_KnockbackProof.cs:1457); real build rc 0. Source restored byte-identical. Row F8.
- 06:16 PST: look beyond the checks: frames of the second map (ek_v3_iedrow_*.png, D:\ClaudeWork\rimmandrake\instances\b\Screenshots). Two strange things, both explained (strange.jsonl): JawaBench's 'OVERLAY settings' stamp (54 settings touched, all put back, none differs from default) and the map's own ground. Steve2 released 06:17 PST.
- 06:20 PST: fresh read of 681e6accfb (Codex reader): TEST GAP on the new selftest case (a helper sibling edit could wrongly rerun); the reader repaired the test itself (0482f501d9, published); selftest_rerun_relation 255 of 255 green.

## Owed cases
- map_agreement (unrun.jsonl, RIMMANDRAKE_RESCUE_KNOCKBACK_PAST_CEILING_CYCLE_SIX): PASS, 125 of 125.
- Blind cycle 1 F8: the in-game route sees it (proof build compile fails on the plant); row F8 PASS.
- L1-NK1 and L1-NK2 (bars inv_which_blasts; check sc_blast_kinds): covered by sc_blast_kinds' PASS row of visit 1 (5854321d51; Flame 50%, Bomb 100%, frag 100%, a modded explosion's strength read from the journal). rerun_relation reads sc_blast_kinds untouched since, so the PASS stands.
- L1-NK3 (bar inv_weapon_ext_fields; check sc_lookup): the game reads a projectile extension's fields: sc_lookup PASS in visit 1 (5854321d51), untouched since; inv_weapon_ext_fields reads PASS. The arrest tool's and siege ram's own defs are KineticArms' (src/RimMandrake/KineticArms/Defs), which declares against this mod's extension contract (CLAUDE.md, a need that crosses two mods); whether those defs set impactFactor 0 and massLimitOverride 216 is KineticArms' check, not this visit's.

## Exit
```
ingame_rows: {sc_barrage_perf: unmeasured, sc_ied_flash_dust: pass}
strange_open: 0
savegame: none yet
exit_met: false
```
