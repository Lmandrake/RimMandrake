# WB-pipeline-game-version-20261215-070014 (pipeline:game_version)

Unit: rm-detached-bench-ops-rimworld-version-off-restore-wzoj-1797318031, seat BENCH, SteveDesktop. Restarts: 0.

| member | class | outcome | commits | live reading |
|---|---|---|---|---|
| OPS_RIMWORLD_VERSION_OFF_RESTORE_WZOJ | REAL (true reading) | closed at c111c27973 | c111c27973 (guard), 7d9c3c120f (fresh-reader test repair) | ops_watch disk.rimworld_version_off MEASURED 0 at 2026-12-15T07:01:46Z and 07:12:42Z |

Group 1 (one cause): at 2026-12-15T06:37:42Z one hand `modset_builder.py --restore-full` from the Conductor's seat clone
(`bench`, Archmagi `list_writes.a.jsonl`) wrote the 1.6-era `ModsConfig.FULL.LATEST.xml` (79 Workshop mods with no 1.7)
onto ArchBig, a minute after the owner said "ok, release this scene". The version alarm rang 79 at 06:38:55Z. A
`--tier gimmesomeslack --apply` at 06:53Z cleared it. No writer of FULL.LATEST asked the version guard, and
`game_instance` launches do not check lost Workshop mods. Now `game_version.list_refusal` (workshop_check on the
candidate list for the game it is written onto) refuses `modset_builder.py --restore-full` and `modlist_swap.py
--restore --apply` unless `--despite-lost "<why>"` is given. On Archmagi against the real FULL.LATEST, the decider refuses
for ArchBig and ArchSmall and names the same 79 mods. MINIMAL is allowed. The owner ruled 2026-11-24 that the full list
is no longer needed (RIMMANDRAKE_STAGE_SLACK_WALK_SMALL_LIST_ARCHSMALL_NO_FULL_LIST).

Evidence: /mnt/d/ClaudeWork/rimmandrake/scratch/wzoj_selftests.log (15 of 15 PASS), wzoj_publish.log, wzoj_fresh.log;
fresh read /mnt/d/ClaudeWork/scratch/rimmandrake/fresh_reads/c111c279739e8b411e77c9d233c275c66ffd1c26 (TEST GAP, repaired 7d9c3c120f).
Not covered: a list written by hand or by RimSort, outside these two tools, is not refused; the standing reading still rings it.
