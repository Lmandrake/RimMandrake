# WB-cause-RIMMANDRAKE-KEEP-ROLE-NOTES-ON-ONE-LIVE-ITEM-20261205-101508

Worker: detached run rm-detached-bench-live-restore-rm-list-dispatch-1796465723 (SteveDesktop). All groups done.

| item | class | outcome |
|---|---|---|
| LIVE_RESTORE_RM_LIST_DISPATCH | REAL (tool fault), fixed by another run | already done at launch (the sweep read "running again" 10:18Z); the claim was refused (closed item) |

Cause (measured): the Archmagi list tick waits for each SteveDesktop launch. On SteveDesktop, `scratch_clone.py clone`
runs `pool_reuse`, which ran `clone_unpushed(strict=True)` on the idle pool clone
`RIMMANDRAKE_RUN_IGNITION_ON_ONE_SEVEN_ACROSS_THREE_GAMES.steve`. That clone holds 131 tags fetched from origin
(`archive/*`), so `cherry_on_origin` ran one `git cherry` for each tag: 1128 s. Each launch took about 20 min (unit
names at +117, +1217, +2320, +3485 and +4677 s in the 00:35 PST tick), and the tick ran for 1 h 38 min.

Fix: 2bc3f9e33c (RIMMANDRAKE_PACE_ARCHMAGI_LIST_PIPELINE_ON_PIPELINE_ITEMS_TODAY, landed 03:03 PST, while this run
built its own fix). A strict reading walks branches and HEAD, not tags. On the `.steve` clone: 1055.8 s before, 0.2 s on
that code. The first Archmagi tick on the fix (03:15 PST) ran for 1 min 7 s, and reading.json was fresh at 03:16 PST.

This run's fix (an origin-held tag is excluded in strict and non-strict walks) was red on a planted fault and green on
the fix. It was not landed: it duplicates 2bc3f9e33c for the failure that happened. The non-strict remainder is one
`risk:` line in design/specs/2026-11-22-clone-pool-disk-floor/polish.md.
