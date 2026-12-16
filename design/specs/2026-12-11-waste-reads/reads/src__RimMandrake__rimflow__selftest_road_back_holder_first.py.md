# Whole waste read: selftest_road_back_holder_first.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 277.
Read all 212 lines (10,863 bytes) at origin/main `40657c6038446f6a51e0149ba8ace74d57da9967` on
2026-12-16 by detached waste worker w3 on the Work Desktop (macOS). Source SHA256 before the repair:
`f6ea0eb66c2b864260956532c01af6d88f4f253536ff136fe67dbb7e8321998c`; after: `1d5dc2b5a0c23da88d77816e261829ecafd8bb03436abf598873a52188f42df9`.

## Before the read

The newest clean record was `infrastructure/state/code_review/BENCH.jsonl` at 2026-12-05T09:20:24Z,
before the 2026-12-11 rule date; no reads/ report covered the file, so the read was owed. The file has
no flag (flag 2026-12-03, unflag 2026-12-05).

## Recurring callers

The queue records an empty timer chain. The file is a pipeline test
(`src/RimMandrake/Utils/pipeline_tests.d/tests/rimflow.selftest_road_back_holder_first.py.json`, recorded 0.3 s)
and appears in the nightly and door test lists (`design/specs/2026-12-11-tests-earn-their-place/inputs/`),
so it runs at `./publish` when its declared reads change and in the nightly. Those are the landing and loop paths.
It was already listed in `design/specs/2026-12-03-publish-gate-cost/diet/tests_that_read_the_live_ledger.txt`.

## Measured findings

- **Whole live ledger replayed for four made-up ids, wasteful, fixed.** `holders()` gave
  `maturation_dispatch.pilot_holders` no `cannot_start` seam, so `maturation_autonomy.cannot_start_reader`
  called `ledger_items()` → `model.replay(model.read())`: it opened all 20 ledger shards (67 MB on this clone)
  in `t_pilot_holder_goes_first`. An audit hook counted 48 file reads per run before and 27 after; the
  ledger shard reads went from 20 to 0. Timed by test, `t_pilot_holder_goes_first` took 1.928 s of the run;
  every other test took 0.016 s or less. Whole-run wall time: 1.64, 1.71 and 1.86 s before; 0.35, 0.56 and 1.30 s after
  (the first new-code run was a 7.81 s cold start and is not counted). The four ids `RIMMANDRAKE_FIX_FLOWWORKS_*`
  appear 0 times in the live ledger, so the real reader gave None for each: the stub `cannot_start: lambda iid: None`
  keeps every outcome. The test also stops depending on live ledger content: before the repair a live item with one
  of these ids and a dated wait would have turned the test red on correct code.
  New test `t_holder_tests_read_no_live_ledger` failed on the old code (`got: 1` ledger read) and passes on the new.

## Other categories

No dead code, duplicate decider or retired requirement met the evidence bar. The temporary folder is made at import
and removed in `main`'s `finally`; 0 `holder_first_*` folders were left after a run. The run reads the real
`design/concepts/FlowWorks/version/polish.md` (3 opens) and `roles/builder.md` (2 opens) through
`work_bundle.holder_note` and `maturation.FRESH_JUDGE`; these are small text reads and are polish, listed, not fixed.
The test writes 0 files outside its temporary folder and starts 0 subprocesses (audit hook).

## Tests

Before: `python3 src/RimMandrake/rimflow/selftest_road_back_holder_first.py` PASS 9 tests. With the new test and
the old seam: 1 of 10 red. After: PASS 10 tests.

## NOT READ

The modules under test (`maturation_dispatch.py`, `maturation_autonomy.py`, `work_bundle.py`, `model.py`) were
read only at the call sites named above. Timing on a Linux host and at an actual `./publish`: NOT MEASURED here.
The pipeline_tests record's `seconds: 0.3` was not rewritten; its producer owns it.
