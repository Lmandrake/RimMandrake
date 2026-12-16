# Waste and rot: `src/RimMandrake/rimflow/modledger_backfill.py`

Queue position 4 of [queue.json](../queue.json), read whole: 2,332 lines at origin/main `18ee0a9b7b`;
source commit `437771d63c5a7bee5e84886785ec3c14820e1cf1`, SHA-256
`54b1f88c60d12d594f3192bea02edea77bd9aab8f6162188cc33b0bf223fa73c`.
Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`.

## Before the read

2026-12-16 00:59:28 PST: the stop hook printed no order; origin/main was fetched; the source matched origin/main.
The only clean evidence found was `infrastructure/state/code_review/OUTSIDE_REVIEWER.jsonl:1230`,
2026-12-03. No later whole-read record settled this debt. The running jobs besides this ticket were
`RIMMANDRAKE_KEEP_A_STANDING_LIST_OF_USEFUL_WORK_FOR_ALLOWANCE` and
`RIMMANDRAKE_CALIBRATE_WALK_LOOK_JUDGE_PEBBLES_UNDER_SMOKE`; neither prompt named the file, and both clones were
clean. No flag or clean-review record was written by this audit.

## Reachability and counted work

`maturation.py:2225` calls `sync_bars` after a `lock_bars` write. The standalone documented commands are
`run`, `compare` and `bars`. A search across pipeline source, `.service` and `.timer` files found no recurring
caller of the full historical miner (`run` / `plan`). The timer-reachable import is not proof that each mining
branch runs on every tick.

`sync_bars` reads the mod ledger before the reconciliation and again after `_sync_write` to verify the actual
result. Appends may write between those reads; a single initial snapshot cannot decide the final result. Each
created append is followed by view generation at most once through the `finally` block. The callee's own store
costs belong to the next queued source, `modledger.py`; this read does not pretend to have measured them.

The full historical miner reads the ledger shards in `item_titles`, `ticket_events` and `bulk_shas`, and owner
shards in `fleet_words` and its owner-decision pass. Its per-ticket `other_mods_code` can call `ticket_events`
again. These source shapes are manual mining work; no timer, landing, launch or store loop was found that calls
this complete miner, so they do not establish a recurring waste Problem under the review method.
`run(..., read=True)` invokes `plan` five times, with one model-reader pass writing new readings between each
pair; those plans do not operate on unchanged inputs. No model call was made by this audit.

The module's memoized dictionaries live within one CLI process. `run` reads supported old records for its
explicit migration command; no ruling retiring that command or its accepted record formats was found. Similar
filters are not reported as duplicate deciders without a concrete input on which their answers conflict.
No measured waste or rot Problem was established in this whole read. Runtime cost and daily growth were not
measured; unknown is not zero.

## Checks

`python3 src/RimMandrake/rimflow/selftest_modledger_backfill.py`: `0 failures` on the unchanged source.
`selftest_modledger_version_bars.py` later read `0 failures` during validation of the adjacent modledger repair.
Source unchanged; this report is a historical whole-read record, not a new clean-code verdict.
