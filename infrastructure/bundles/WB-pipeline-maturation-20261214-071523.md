# WB-pipeline-maturation-20261214-071523 (pipeline:maturation)

Unit: rm-detached-bench-rimmandrake-fix-stage-six-brief-listing-1797232674, seat BENCH, Archmagi. Restarts: 0.

| member | class | outcome | commits | live reading |
|---|---|---|---|---|
| RIMMANDRAKE_FIX_STAGE_SIX_BRIEF_LISTING_UNTOUCHED_CHECKS | REAL (instrument fault, not the named target) | closed at 60d1170126 | 60d1170126 (fix + test), ceaf87a295 (fresh-reader repair: unbuildable brief is UNMEASURED) | UNRUN: the Maturation runner pointer f9effd8a39 predates the fix; read `overmeasure` in /mnt/d/ClaudeWork/rimmandrake/dispatcher/maturation/reading.json once `running_code` contains 60d1170126 |

Group 1 (one cause): the filed OVER (Pyrelands 0.3.0, the brief of visit 4, P_mapgen_log) was a race in
`overmeasure.observe`, not a fault of `maturation.ingame_to_run`. The Maturation tick of 2026-12-13 11:04:05 PM PST gathered
the brief in /home/mandrake/rm/dispatch at b32e303add, where e499c5b89a touched P_mapgen_log, so the brief rightly listed
it. The tick then moved the clone to 0297a83444 (after d55d28785b put the walk_build scripts in Pyrelands .hashignore), and
`observe` judged the gathered list against the relation at that HEAD. `observe` now judges the brief that `brief_now`
builds at HEAD. `overmeasure.py brief --mod Pyrelands` exits 0 at b32e303add (lists 1, touched), d55d28785b and HEAD (lists 0).

Evidence: selftest_overmeasure.py::t_brief_judged_at_its_own_commit (red with the `brief_now` call removed, green after);
fresh read sealed at /mnt/d/ClaudeWork/scratch/rimmandrake/fresh_reads/60d117012675b28d453896c90d51c05bb0fa5df2.
