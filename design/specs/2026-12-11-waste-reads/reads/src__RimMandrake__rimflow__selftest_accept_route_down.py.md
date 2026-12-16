# Whole waste read: selftest_accept_route_down.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 240.
Read all 405 lines (16,804 bytes) at origin/main `be997507d82740a0f225c670521ccbb1b54c1f8a` on 2026-12-16
by detached waste worker w3 on the Work Desktop (macOS). Source SHA256 before the fix:
`dd871e5308f938ad6c9ed6631947ab3f1e9909ad1bd0ee94cf20a97f0b090575`; after the fix:
`5ff925663b39dfacb659110eeb5268c5ec45b8ef9db67b22d72ffce7b1fe0a14`.

## Before the read

The older clean record is `infrastructure/state/code_review/OUTSIDE_REVIEWER.jsonl:3667` (2026-12-08); no reads/
report and no later clean record covered this file. The file is not flagged. The newest source commit was
`07e118429f` (2026-12-07).

## Recurring callers

The queue records no timer chain. The file is a pipeline test
(`src/RimMandrake/Utils/pipeline_tests.d/tests/rimflow.selftest_accept_route_down.py.json`, declared 30 s), so its
recurring path is the landing path: `./publish` runs it whenever one of its six declared inputs (control.py,
control_settings.py, gemini_lane.py, codex_lane.py, work_router.py, refusal_contract.py) changes. Those are
high-churn pipeline files, so this is a landing-path cost. The run count per day was NOT MEASURED.

## Findings

- **The `stale_lease` scenario folded the checkout's real ledger, wasteful, fixed.** Its final
  `reconcile_routed` call reaches `whole_jobs.record_end` → `handoff_record.ledger_state`, which replays the whole
  ledger to learn the state of the fictional ticket `RIMMANDRAKE_STALE_LEASE`. The test set its own control store,
  refusal dir, job dir and hand-off journal but not `RIMFLOW_LEDGER`, so the fold read this clone's ledger:
  21 files, 120,384 lines, 119,234 events applied (cProfile). Measured before: `stale_lease` alone 1.54 s wall,
  the whole test 1.43–1.53 s user CPU over three runs. After: each scenario gets an empty `ledger/events.jsonl` of
  its own under the temporary root (`RIMFLOW_LEDGER`); the whole test takes 0.25 s user CPU, one temporary ledger
  file read. The cost grew with the real ledger, so it was also unbounded growth on the landing path. It also made
  the test's outcome depend on live state (a real ticket with that id would change the hand-off), which the
  docstring promises never happens ("Never touches live state").
  New guard `ledger_reads_stay_in_temp` (a spy on `model._read_one`) fails on the old code with
  "parsed 21 ledger file(s) outside the temporary root" and passes on the new.

No dead code, second decider or retired requirement met the method's evidence bar. The 110-ticket scenario
(0.84 s, 111 `work_router.plan` calls, 565 control-store connects) is the scenario's own subject, not waste.
Temporary directories are removed in `main`'s `finally` (0 left after runs, measured).

## Tests

Before: `python3 src/RimMandrake/rimflow/selftest_accept_route_down.py` → 6 of 6 passed (three runs).
After: 7 of 7 passed (three runs). The six behaviour scenarios are unchanged; only their ledger binding changed.

## NOT READ

The six production modules the test exercises were not audited here (each has its own queue entry). The daily
landing-path run count was not measured. Wall-clock figures are noisy on a loaded machine; the CPU and event counts
are the measurement.
