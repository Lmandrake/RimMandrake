# ExplosiveKnockback 0.3.0 — in-game acceptance visit 3 (run two)

Driver: detached run RIMMANDRAKE_DRIVE_EXPLOSIVEKNOCKBACK_IN_GAME_VISIT_THREE_RUN_TWO, seat BENCH, on SteveDesktop (game Steve2 assigned).
Checks owed this visit (rerun_relation.py at 8899d5d04): sc_barrage_perf (shipped C# changed; its last row UNMEASURED; needs a game on Archmagi), sc_ied_flash_dust (no readable relation). Owed cases: map_agreement (unrun.jsonl), blind cycle 1 L1-NK1/NK2/NK3 and planted fault F8.

## Progress
- 2026-12-13 05:49 PST: claimed. game_lock query: Steve2 HELD by RUNNER (testq J20261213T134859Z-3f22ee, a ~200-check GimmeSomeSlack job, started 05:48), Steve1 HELD by a live LeaningScrub BENCH run, ArchBig HELD by the live WreckedMachines visit 1 run (pid 2464663, since 02:19), ArchSmall HELD by the live DirectSun run (pid 90840, since 00:48). Bridge take on Steve2 refused.
- 05:59 PST: Steve2 freed (the testq GSS job ended); bridge taken (BENCH). game-repair Steve2: state ok, nothing to deploy (release build). Tier explosiveknockback_visit (27 mods) swapped in (modset_builder --by ek_visit3), Steve2 relaunched, quicktest map (AridShrubland 250x250).
- 06:04 PST: sc_ied_flash_dust PASS: ten IED blasts at z 200, flat grey 0.00-0.01% (worst 0.01%), near white 40-53%; blasts 0 and 5 looked at: clean flash. z 110 of the brief's command crosses a sandstone hill with rock roof on this map (blasts 5-7), so the row moved to z 200 (90 sampled cells clear). Evidence evidence/ied_flash_dust_z200.txt.
- 06:15 PST: pipeline defect fixed (test first): rerun_relation.own_scripts skipped a check's own script when its entry is the file's own name (sc_ied_flash_dust, entry "ied_flash_dust.py"; 12 EK checks have that shape), so the relation read "no readable relation". Red: selftest_rerun_relation entry-names-its-own-file (state unreadable); green 251 of 251; rerun_relation now reads sc_ied_flash_dust untouched.

## Exit
```
ingame_rows: {sc_barrage_perf: unmeasured, sc_ied_flash_dust: pass}
strange_open: 0
savegame: none yet
exit_met: false
```
