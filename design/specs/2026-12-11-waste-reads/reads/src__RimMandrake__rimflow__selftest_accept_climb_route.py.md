# Whole waste read: selftest_accept_climb_route.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 222.
Read all 536 lines (22,956 bytes) at origin/main `534bbae5480322870e00b10505d9fbeacfc8356f` on 2026-12-16
by detached waste worker w3 on the Work Desktop (macOS). Source SHA256 before:
`7ca26d074add9fbba2683bb9458be1345f9d361b0cf30a7c66f44654f2d3401d`; after the repair (563 lines):
`7bd92f7f6217cdf6b37608f44c37fa9c4197a430c17ac83977bbeb95c3acba28`.

## Before the read

The source matched origin/main. Its newest commit was `b466bb3c40` (2026-12-07,
`RIMMANDRAKE_ENFORCE_CLIMB_ROUTE_IN_CLAUDE_LANE`). The newest clean record was
`infrastructure/state/code_review/OUTSIDE_REVIEWER.jsonl:3694`, dated 2026-12-07, so this read was still owed.
No `reads/` report covered the file.

## Recurring caller

This file is an acceptance test. It has no timer. It runs at each landing whose change touches one of its six declared inputs
(`src/RimMandrake/Utils/pipeline_tests.d/tests/rimflow.selftest_accept_climb_route.py.json`: `list_dispatch.py`,
`work_router.py`, `effort.py`, `codex_lane.py`, `left_open_continue.py`, `whole_jobs.py`). The measured door count
was 109 runs between 2026-12-03 and 2026-12-11, with a median of 3.27 s
(`design/specs/2026-12-11-tests-earn-their-place/tests.tsv:242`, `inputs/door_tests.json`). The landing path counts
as a significant caller.

## Measured finding

- **Whole replay of the live ledger, wasteful, fixed.** In `gemini_failed_claude_takes_named_model`, the real
  `codex_lane.settle_and_climb` reaches `whole_jobs.record_end`, which calls `handoff_record.ledger_state` for the
  fake ticket. The test set no `RIMFLOW_LEDGER`, so the call read and replayed the checkout's whole ledger
  (21 files, 63 MB, 109,470 lines) to learn that `RIMMANDRAKE_CLIMB_TEST_RUNG2` does not exist. cProfile measured
  3.13 s of the 3.78 s `main()` in `ledger_state`, 1.92 s of it in `model.replay`.
  The test had a second fault. It read live state, so a live item of the same name would have changed its
  hand-off record. The repair binds a throwaway ledger (`RIMFLOW_LEDGER` under the test's temp folder) before the
  imports, as other `selftest_accept_*` files do.
  The new scenario `reads_no_live_ledger` wraps `model.ledger_files`, which runs on every read before
  `tick_scope`'s parse cache answers. A first version wrapped `_read_one`, but the cache hid the read, so that
  version passed on the old code and was discarded. Against the old file the new scenario fails with
  `read 21 file(s) of the live ledger`. Against the repair it passes.
  Measured with `/usr/bin/time -l` over three paired runs: the old file took 3.14, 2.39 and 2.24 s with a peak RSS of
  259–267 MB, and the new file took 0.60, 1.27 and 0.60 s with a peak RSS of 59–61 MB. At 109 door runs in
  8 days, the saving is about 2 s per landing run [measured per run; landing count from the dated record].

## Polish (test-only, no recurring cost)

- `import effort as EF` (line 30 of the original) is never used: `grep -c 'EF\.'` returns 0. It is a dead import.
  Left in place, because `effort.py` is a declared input and the import costs only module load.
- `_Harness.plan_rows` and `_Harness.needs` collect rows that no assertion reads (2 and 3 occurrences:
  definition, append and nothing else). Left in place as debugging aids.

## Tests before and after

`python3 src/RimMandrake/rimflow/selftest_accept_climb_route.py`: 5 of 5 passed before. After the repair, 6 of 6
passed, including the new `reads_no_live_ledger`. The old file failed the new scenario when the scenario was put
into it, and the repaired file passed it. No assertion of the five existing scenarios changed.

## Other categories and unknowns

No unbounded-growth, duplicate-decider or stale-requirement finding met the evidence bar. The test writes only under
its `mkdtemp` folder and removes that folder in `main`'s `finally`. A test run that imports the module without
calling `main` leaves that folder behind, which is a rare case and was not measured.
NOT READ: the six input modules themselves. Each has its own queue entry.
Linux timing was not measured on the Desktop seat or on Archmagi (COULD NOT LOOK from macOS).
The door-run count is from the 2026-12-11 record and is not a fresh measurement.
