# WB-pipeline-read-other-20261213-205820 (pipeline:read-other)

Unit: rm-detached-bench-rimmandrake-read-visit-fix-b63ce3f3e8-be-1797195523, seat BENCH, SteveDesktop. Restarts: 0.

| member | class | outcome | commits | live reading |
|---|---|---|---|---|
| RIMMANDRAKE_READ_VISIT_FIX_B63CE3F3E8_BESIDE_VISIT | REAL (a fresh read owed) | closed | 52b11929aa (review record + census), 767fcde43b (visit 4 fix_reviews.jsonl) | `visit_fix_reads.py holds ExplosiveKnockback 4 b63ce3f3e8` reads SOUND (was OWED) |

Group 1: one fresh read of RM_KnockbackShow.cs, RM_KnockbackShowPlan.cs and SelfTestShow/Program.cs at their present bytes
(no diff read). Nothing significant: the wall cut (ScarClassInside, ScarReach, BehindDistance) follows the game's own
ExplosionCellsToHit sight rule. RM_KnockbackShowPlan.cs and Program.cs marked READ-CLEAN; RM_KnockbackShow.cs stays FLAGGED
(flag of 2026-12-06 on older bytes; nobody reviews it again). selftest_explosiveknockback_blast_show.py 37/37 PASS and
selftest_explosiveknockback_settings_sweep.py PASS on a full-shape clone. build_state.md gained the b63ce3f3e8 read;
mod_built check reads BUILT at 52b11929aa.

Context after group 1: about 150000 tokens (GO ON).
Not covered offline: BehindDistance itself (Verse map code); the test table decides it live with sc_scar_inside_walls
(`python.exe src\RimMandrake\Utils\scene.py accept src\RimMandrake\ExplosiveKnockback\proof\scene_scar_inside_walls.py`).
