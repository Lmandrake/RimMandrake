# Whole waste read: selftest_quiet_self_close.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 286.
Read all 223 lines (9,916 bytes) at origin/main `64d8d9e8faf4afa1a9fd44fbb0d8868395c82f2a` on 2026-12-16,
by detached waste worker w11 on the Work Desktop (macOS). Source SHA256 before:
`1e07671a1566d2e0666e964b4558c61d9bbe2165b9d66b013bd5f85309b91061`; after the repair: `4f5b5c0aba107b11587e3e63123e983bc74238da75cc68e973c08035a6a1c59e`.

## Before the read

The only clean record was `infrastructure/state/code_review/OUTSIDE_REVIEWER.jsonl:1504`, 2026-12-05, before the
rule date; no `reads/` report covered the file. The file is not flagged. The newest source commit was
`7c92968887` (2026-12-03).

## Recurring caller and measured findings

The queue records no timer chain. The recurring caller is the landing: `./publish` runs this selftest through
`src/RimMandrake/Utils/pipeline_tests.d/tests/rimflow.selftest_quiet_self_close.py.json` whenever one of its eight
declared inputs changes (`detached_helper.py`, `cli.py`, `maturation.py` among them, all often changed). No import
of this file exists elsewhere.

- **Whole live-ledger replay in a selftest, wasteful, fixed.** `end()` drives `detached_helper.finish`, whose
  failure case (`t_a_failure_still_reports`) writes a hand-off end record through `handoff_record.shadow_write` with
  the default `state_of=ledger_state`. That replays the whole live ledger to class the made-up id `SOME_ITEM`.
  Measured by cProfile on this clone: one `model.replay` of 119,311 events (`infrastructure/state/ledger/events`,
  63 MB) took 3.25 s of a 4.09 s profiled run. `SOME_ITEM` occurs 0 times in the live ledger (`grep -rhF`), so the
  real reader answered None; `end()` now passes `shadow_write` a `state_of` seam that answers None, and every
  outcome is kept. The test also stops depending on live ledger content. Wall time of the whole selftest: 1.86 s,
  9.03 s and 12.00 s before (the slow two under load from parallel workers); 0.50 s, 0.53 s and 0.86 s after; user
  CPU 1.28–1.45 s before, 0.18–0.22 s after. New check `t_an_end_reads_no_live_ledger` counts `model.read` calls
  during a failed end: 1 on the old code (FAIL), 0 on the new (PASS).

## Tests before and after

`python3 src/RimMandrake/rimflow/selftest_quiet_self_close.py`: 14 of 14 before; with the new check 14 of 15 on
the old code, 15 of 15 after the repair. `run_selftests.py --only` on the file: GREEN.

## Other categories and unknowns

Dead code: none found; every `t_` function is collected by `main`, and each helper (`arm`, `pending`, `log_count`,
`runner`, `steve_acceptance`) has a caller. Duplicate decider and stale requirement: none; the file's tests check
current promises of `design/specs/2026-12-01-slender-pipeline/gates/boundary.md`. Unbounded growth: none; the file
writes only into a temporary folder that `main` removes. Two source-text checks (`RH._ENDS_PY` substring and the
`maturation.py` clause) read a whole 9,335-line file once each, measured cost not separated from import; polish.
NOT READ: the modules under test (`detached_helper.py`, `handoff_record.py`, `run_end_wake.py`, `run_host.py`,
`cli.py`) beyond the call path the profile showed. The registry's `seconds: 6` hint was not changed.
