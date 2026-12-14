# WB-pipeline-operations-20261214-010235 (pipeline:operations)

Unit: rm-detached-bench-ops-scratch-dirt-measure-at-start-sanf-1797210170, seat BENCH, SteveDesktop. Restarts: 0.

| member | class | outcome | commits | live reading |
|---|---|---|---|---|
| OPS_SCRATCH_DIRT_MEASURE_AT_START_SANF | REAL | fixed; close owed after the rm-clone-pack run of 2026-12-13 18:11 PST | 5438d4bb57 (fix + guard), c46f917cc8 (fresh-reader repair) | see below |

Group 1 (one cause): the ring of 2026-12-14 00:40Z was `pool_floor_margin_gb -4.57` at the cleaner's start on Archmagi, a
true reading. Root free swings 220-300 GB with the load. Used space outside the pool and scratch grew about 100 GB in 10
days (554 -> 653 GB, ops_watch series/disk.jsonl). By du on Archmagi, `/home/mandrake/rm/roles` held 158 GB:
DesignerCodex/.git 48 GB (2115 packs, 10 GB loose) and Designer/.git 29 GB (12.8 GB loose). A healthy clone holds about 12 GB.
Cause: a killed git maintenance left an empty `.git/objects/maintenance.lock` (Designer since 2026-12-05 17:28, DesignerCodex
since 2026-12-09 20:29 PST). Git never expires that lock, so the seat's own auto-gc refused silently. `clone_pack.py` swept
seat clones only for dead tmp_* files.

Fix: `clone_pack.py` `seat_upkeep` removes a seat clone's maintenance.lock held 12 h and packs a seat clone over git's
thresholds under git's own lock. Guard `src/RimMandrake/Utils/selftest_clone_pack.py` `t_stuck_seat_maintenance_unstuck`:
red before (4 fails), green after. Page: `design/specs/2026-11-27-timer-clone-packing/boundary.md` (promises
seat-clones-lose-dead-temps-only, stuck-seat-maintenance-unstuck). The fresh reader (Codex) repaired two gaps at c46f917cc8
and flagged the file: a seat clone that a unit also names is handled only as a seat, and a failed seat now exits 1.

Live, by hand on Archmagi, unit rm-sanf-gc-designers: the two dead locks were moved to /mnt/d/ClaudeWork/scratch/sanf2/,
and `git gc` ran. Designer took 9:32 and went 27.3 GB -> 11.2 GB. DesignerCodex took 12:16 and went 46.8 GB -> 11.3 GB.
rm/roles went from 158 to 106 GB (du, measured).
The cleaner start of 01:02Z already read problems [] (margin +10.26 GB).

Context after group 1: 178484 tokens (GO ON).
Evidence: /mnt/d/ClaudeWork/scratch/sanf2/ on Archmagi (du_root.txt, du_home_d3.txt, du_d1.txt, gc.log) and on SteveDesktop
(red_before.log, green_after.log, publish.log, gcwait.log).
Not covered: the rest of the root's growth (live worker clones, rm/scratch at 81 GB, rm/treecheck-kept at 53 GB) is load,
not this leak. The floor and the worker count are the Conductor's (OPS_WORKER_CLONE_POOL_RESTORE_HMOQ_PBAL, OPS_SCRATCH_DIRT_MEASURE_AT_END_YOGQ).
