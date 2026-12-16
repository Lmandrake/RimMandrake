# Whole waste read: selftest_detached_wake.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 255.
Read all 240 lines (13,724 bytes) at origin/main `c33cf4f6245afa58c3e3989f3d69ef4ff9807a05` on
2026-12-16, by detached waste worker w12 on the Work Desktop (macOS). Source SHA256 before:
`c8c83aa92e453a4f484036dd18dbb9bad556c681c247732b20bb3d133226162d`; after the repair:
`b0f2098e04e8deec74b5456fcdeb49ecac7b509a23d94b128a0793bfc8a3014d`.

## Before the read

The file existed at origin/main. Its newest clean record was `infrastructure/state/code_review/BENCH.jsonl:5960`,
dated 2026-12-05, which is before the rule date, so this read was still owed. No `reads/` report covered it.
The 2026-12-03 flag at `infrastructure/state/code_review/flags/OUTSIDE_REVIEWER.jsonl:22` was unflagged on
2026-12-05 (`flags/BENCH.jsonl:415`). This read does not change that flag record.

## Recurring caller

This file is a selftest. It is not imported. Its recurring caller is the landing path: `./publish` runs it when a
change touches what it reads, through `src/RimMandrake/Utils/pipeline_tests.d/tests/rimflow.selftest_detached_wake.py.json`
(the time budget there is 5 s). It covers `detached_helper.py` and `run_end_wake.py`, and both are edited often.
No timer runs it directly.

## Measured findings

- **Replays the checkout's whole ledger to answer about an item that does not exist, wasteful, fixed.** Each
  `DH.finish` of a run end that is not a success writes a hand-off shadow record (`detached_helper.py::_shadow_run_end_line`,
  then `handoff_record.shadow_write`). That record asks `ledger_state("SOME_ITEM_TO_BUILD")`, and with no test ledger
  bound, `model.read()` folds the checkout's real ledger: `events.jsonl` (3.8 MB) plus every shard
  (`events/`, 64.6 MB total). Measured with cProfile: 2 calls of `ledger_state` took 5.86 s cumulative of 8.77 s
  profiled (238,520 events applied). A count of `model._read_one` gave **42 live ledger file reads** in one run.
  `/usr/bin/time -l` gave **6.09 s wall and 257 MB peak RSS**, which is over the test's own 5 s budget.
  The fixed item is in no ledger, so an empty ledger of the test's own (`RIMFLOW_LEDGER` under `TMP`) gives the
  same answer (None, so the record falls back to `about`). The process also restores the variable on exit.
  The new check `the-checkout-ledger-is-not-replayed` failed on the old code ("42 live file read(s)", FAIL 22/23) and
  passes on the repair (0 reads). After the repair the run took **3.87 s wall**. The 22 old lines printed the same
  (diffed with the temp names masked out).
  The 22 old lines also stay correct as the checkout's ledger grows, because they no longer depend on it.

## Listed, not fixed

- **A fixed 2 s wait in the HANDOFF READY case, polish.** `hook_main` with `RW.MAX_WAIT_S = 2` and a hold waits for
  its whole window. That is 37 sleeps of 0.05 s (counted by wrapping `time.sleep`), about 1.85 s of the 3.87 s that
  remain. The wait is the subject of the check (a hold keeps the line for the whole wait). Making it shorter shortens
  a clock the check reads, so this read does not change it. The value is recorded in `time_budgets.json`.
- Imports cost 0.77 s (`-X importtime`, the sum of self times). Most of this is `detached_helper`'s import graph
  (`whole_jobs`, `list_dispatch`, `maturation_dispatch`). Changing that graph is outside this file.

## Other categories

- Dead code: none found. `ok_env` inside `main` duplicates the module-level `OK_ENV`. Both are reached, so
  this is polish only and was not changed.
- Two deciders, a requirement that is gone: none found. The LIVE HALF line in the docstring is still the ticket's
  unrun owner check, and that ticket is closed in `items/closed/`.
- Growth with no bound: the file writes only under its own `tempfile.mkdtemp`, and it removes that folder on exit
  (0 leaked `selftest_detached_wake_*` folders after the runs).

## Tests

Before: `python3 src/RimMandrake/rimflow/selftest_detached_wake.py` PASS 22/22, 6.09 s.
After: PASS 23/23, 3.87 s. The new check run against the old fixture: FAIL 22/23 (42 live reads).

## NOT READ

- `detached_helper.py`, `run_end_wake.py`, `handoff_record.py` and `model.py` were read only along the call paths
  above. Each one owes its own read.
- How many `./publish` landings per day run this test: NOT MEASURED, so no daily saving is claimed.
- There are no systemd units on this macOS machine. Timer reachability was taken from the queue record, not observed.
