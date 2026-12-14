# WB-pipeline-operations-20261214-010235 (pipeline:operations)

Unit: rm-detached-bench-ops-scratch-dirt-measure-at-start-sanf-1797210170, seat BENCH, SteveDesktop. Restarts: 0.

| member | class | outcome | commits | live reading |
|---|---|---|---|---|
| OPS_SCRATCH_DIRT_MEASURE_AT_START_SANF | REAL | fixed, landed; LEFT OPEN with a dated wait: the timers run the verified pointer's code (3cafa258ba), and the pointer must pass 5c0f819c6f | 5438d4bb57 + c46f917cc8 (seat clones), 5c0f819c6f + 65e924a379 (one decider) | by hand: rm/roles 158 -> 106 GB; new clone_pack plan on the real seat clones: no failure, exit 0 |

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

Group 2 (same alarm): the 18:00 PST start rang again (`pool_floor_margin_gb -3.09`), on load alone: the live worker
clones ate the 52 GB within the hour. One dip under the floor at 00:40Z rang three alarms: SCRATCH_DIRTY_START,
CLONE_POOL_BREACH (00:41Z) and SCRATCH_DIRTY_END (00:55Z), each raising a fixer. ops_watch `disk.pool_breach`
(scratch_clone `breach`: count over the cap, margin under 0, an unreadable pool) is read live each pass, so the cleaner's
two pool lines were a second decider of one fact. Fix 5c0f819c6f: in `judge_sanity` they are readings. Guard
`selftest_scratch_reap_sanity_dangers.py` `pool_belongs_to_pool_breach`: `--at 5c0f819c6f^` exit 1 (6 fails), green at
HEAD. The fresh reader skipped `scratch_reap.py`, which is flagged, and filled two test gaps at 65e924a379.
Live: `/home/mandrake/rm/dispatch` runs the verified pointer's code (`verified_pointer.py show`). At 02:14Z the pointer was
3cafa258ba, held by new reds at 74df0a76d2a0 that are not this bundle's (lint_def_existence.py,
selftest_any_provider_launch_kinds.py, selftest_one_live_run_per_mod.py, selftest_tick_names.py). Their revert does
not apply cleanly. Until the pointer passes 5c0f819c6f, the cleaner on the old code rings at each start where the
margin is under 0.
Evidence: /mnt/d/ClaudeWork/scratch/sanf2/ on Archmagi (du_root.txt, du_home_d3.txt, du_d1.txt, gc.log) and on SteveDesktop
(red_before.log, green_after.log, publish.log, gcwait.log).
Not covered: the rest of the root's growth (live worker clones, rm/scratch at 81 GB, rm/treecheck-kept at 53 GB) is load,
not this leak. The floor and the worker count are the Conductor's (OPS_WORKER_CLONE_POOL_RESTORE_HMOQ_PBAL, OPS_SCRATCH_DIRT_MEASURE_AT_END_YOGQ).
