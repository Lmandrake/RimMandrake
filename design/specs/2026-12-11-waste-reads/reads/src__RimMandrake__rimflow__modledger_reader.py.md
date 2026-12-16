# Waste and rot: `src/RimMandrake/rimflow/modledger_reader.py`

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 94 of [queue.json](../queue.json).
Read all 276 lines (17,383 bytes) at origin/main `3984527b46c2dd99a9041d0f7e3d85ba1c317ad7` on 2026-12-16
around 08:15 PST, on the Work Desktop (macOS). Source commit `c50021a29a2e4718c93aeb1a329ba86888b21e01`, SHA-256
`427b2b9887b7842343f257026c49cb6ee74ba9ce3d0926b32d17fe39999f49e8`.

## Before the read

The file exists. The newest clean record is `infrastructure/state/code_review/OUTSIDE_REVIEWER.jsonl:1417`
(2026-12-05). That record's sha256 equals the current source, so the code has not changed since that review.
No `reads/` report or clean record dated after 2026-12-11 covered this file. This audit wrote no clean or flag record.

## Callers and reachability

The queue's timer chain ends `maturation.py` → `modledger_backfill.py` → this module. `maturation.py:2223`
imports `modledger_backfill` inside its function for `sync_bars` after a `lock_bars` write. `modledger_backfill.py:33`
imports this module at the top. **`sync_bars` and `_sync_write` call no function of this module** (searched for `R.` in
`sync_bars`). The timer path therefore pays only the import. Measured with `python3 -X importtime`: 4.3 ms self,
29.5 ms cumulative (mostly `subprocess` and `concurrent.futures`), once per lock-bars process, not per tick.

All other callers are on the manual miner. `modledger_backfill.py` `run` / `plan` uses `record_text`, `keep_text`,
`owner_text`, `current_text`, `rec_hash` and `QUARANTINE_RE`, and `modledger_backfill.py:1985-2001` calls
`read_tickets` four times (reading, owner, keep, current). `modledger_sample.py` names it in prose only. Three selftests
stand a fake in `CALL`. A search of `.service`, `.timer`, `.py` and `.sh` files found no recurring caller of
`modledger_backfill.py run`. The docstring's documented use is manual.

## Findings

No significant waste or rot finding. The method counts a finding as significant only on a timer, landing, launch or
loop path, and the timer path only imports this module.

- **The whole readings file is rewritten after every batch, polish (listed, not fixed).** `read_tickets` serializes and
  replaces the whole `modledger_readings/<Mod>.json` after each finished batch, on purpose: the docstring says that
  an interrupted run keeps what it paid for. Measured: the largest store, `FlowWorks.json` (501,235 bytes,
  425 tickets), takes 4.7 ms per `json.dumps`. The three committed stores hold 863,178 bytes in total. Each write is
  much smaller than the `claude -p` batch call (the code's comment records a longest call of 49 s). The writes run
  only on the manual miner.
- **The currency reader calls the model twice per batch (`PASSES = {"current": 2}`), by design, not a finding.**
  The comment names the danger with evidence (EK 125, an answer of `[]` and then `[1]` on one question). A repeated
  call with a named danger is a guard, not waste. Changing it would change what the check reads, so it is not small.
- Dead code, duplicate deciders, retired requirements: none found. Each of the four `*_SYSTEM` prompts, each
  `*_text` builder and `FIELD_VERSION` has a live reader in `modledger_backfill.py`. `rec_hash` is the one decider
  of the "already read" fact for both modules.

## Tests

The source is unchanged, so the before and after results are the same run:
`selftest_modledger_backfill.py`, `selftest_modledger_round4.py` and `selftest_modledger_round5.py`: `0 failures` each.
`selftest_effort_ladder.py`: `RED: 1 failed`. The failing case is the tile-lines case (`UnknownModel ... ANTHROPIC_DEFAULT_FABLE_MODEL
is unset`). This is an environment fault on this Mac, not caused by this file. The same case's check of this file,
"with --effort taken out, modledger_reader.py is red", passed.

## NOT READ

- The cost of a real `claude -p` batch and the real spend per run: not measured, because no model was launched.
- How often a person runs the manual miner, and how fast the readings stores grow: not measured. Unknown is not zero.
- Answer quality of the four prompts: not judged.
