# Waste and rot: `src/RimMandrake/rimflow/run_void.py`

Queue position 23, read whole: all 997 lines; origin/main `3fc7c68bac5c64c2f02978ccdbe86c496409eb5a`,
source commit `e59322951b0c481e01f5a3ba47fc68bcdb5867ad`, SHA-256
`a4e0f43005b395b0f4526369b3134a20bc5f039d5bf2f3dbfd7d3c54d176c535`.
Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`.

## Preflight

2026-12-16 01:40:29 PST: hook silent, account gate YES, origin fetched, source matched origin/main. No newer whole/
clean completion was found; BENCH flag 618 retained (newer than the queue's Dec 3 clean). Only this ticket service
and refresh timer ran. Parent owned earlier publication/fresh readers; position 21 dirty code belonged to this job.
No other ticket worker owned run_void.py. No source, ledger, flags, central queue or review status was changed.

## Recurring paths, counts and current state

`maturation_dispatch._tick` calls `sync_system` and its state readers call `sync_dispatch`; Designer state readers
call `sync_stage`. They use the standing void fold to move book entries and restore unvoided entries. `sync_system`
keeps `void_seen` so finished counted runs need no repeated system classification. A voided run that can heal is
re-read deliberately: a corrected finished record can restore its trial and release accounting.

The default record getter is `detached_helper.read_record`, which uses `maturation_read_cache.read_json`. The tick
runs within that existing read context. Slow-drive files are reused by full stat fingerprint, with fresh dictionary
copies; ext4 files deliberately bypass it after a documented memory-cost repair. Multiple record() call sites are
therefore not automatically multiple drive reads, and a new universal record cache is not proposed. Current paths'
filesystem mix, actual cache-hit share, per-tick record-read count and elapsed time are COULD NOT LOOK without an
isolated tick observation; no actual tick or system-classification probe ran here.

Read-only void-ledger snapshot: `/mnt/d/ClaudeWork/rimmandrake/dispatcher/maturation/voids.jsonl` has 33,568 bytes /
60 rows. The trailing 24 hours had 2 rows totaling 1,402 bytes by `ts`. `read/active` parse this history, but append
belongs to explicit void/unvoid acts; `sync_system` updates dispatch books, not that log on every tick. This small
manually appended history does not establish significant per-run growth waste. It preserves reversible owner
choices. Current-state projections have the separate purpose of excluding system failures without losing the
history or counting them as mod failures.

`resolve` batches the concept directory pass and deduplicates requested units. `landable` checks all requested paths
in one git status call. `void_spend` and status rendering deduplicate units across books. The hand `swap_verdict`
recovery walks history until it finds a nonvoid judge; that explicit recovery path is occasional manual work, not a
reason to add a persistent history index. No current expensive recovery case was measured.

## Contracts and outcome

Read the void-counter and resume-voided-blind-judge boundaries, relevant dispatch/record-reader context and existing
void/restore tests. Manual voids, system voids, unknown records and measured failed runs have deliberately different
accounting. Older record fields remain in explicit accepted/restoration paths; no retirement order proving those
branches dead was found. No conflicting duplicate authority was established. No significant measured waste/rot
Problem established.

Source unchanged; no broad tests, void/unvoid, healing/classification execution, record write, model, game or bridge
action ran. The byte/growth probe only read the existing ledger. Peak allocations, large-book behavior, file read
frequency and daily CPU totals are unknown. This historical whole-read evidence makes no clean-code claim and
clears no flag.
