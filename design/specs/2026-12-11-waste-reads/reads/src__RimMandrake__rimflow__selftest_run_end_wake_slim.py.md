# Whole waste read: selftest_run_end_wake_slim.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 290.
Read all 176 lines (9,156 bytes) at origin/main `c168b13ad690aebc157659658ea28c92bba09a0e` on
2026-12-16 by detached waste worker w10 on the Work Desktop (macOS). Source SHA256 before:
`845b2cef730ee7d1eaf2b2734d255cd978b42f8613efd055f974e0d113a017e1`; after the fix:
`133da9653871c1dcb3d9b8a959bb56b58a9b2226b0770bebe3c3803f4bbae5f2`.

## Before the read

The older clean record was `infrastructure/state/code_review/OUTSIDE_REVIEWER.jsonl:1507`
(2026-12-06). No reads/ report or clean record dated after 2026-12-11 covered this file. The queue
row is not flagged and lists no timer chain.

## Callers

No timer, service or import reaches this file. Its callers are the pipeline test runner, through
`src/RimMandrake/Utils/pipeline_tests.d/tests/rimflow.selftest_run_end_wake_slim.py.json` (inputs
`run_end_wake.py` and the 2026-11-26 boundary page; it runs at `./publish` when either input
changes), and hand runs. Twelve commits touched those inputs since 2026-11-26, so the test runs at
landings; the landing path is the only recurring path.

## Findings

- **Temp dir left behind on every run, growth with no bound, fixed.** `TMP = tempfile.mkdtemp(...)`
  was never removed. One run measured 44 files, 168 KB left under `$TMPDIR`; three such dirs from
  earlier runs today (07:04, 07:17, 11:25 PST) were on this machine at the read. The new check
  "the selftest removes its temp dir" failed on the old code (1 of 13 failed) and passes on the fix
  (`shutil.rmtree` at the end of `main`; 0 of 13 failed). The run's new dir is gone after it ends.
- **Dead compatibility shim, dead code, fixed.** `one_wake` probed `inspect.signature(RW.wait)` for
  `tx_path` to stay red-not-crashing on a parent commit without that parameter. `run_end_wake.wait`
  has carried `tx_path` since `b775fe26d9`; the probe ran once per wake (12 wakes per run) and only
  guarded a state that no longer exists. Now `tx_path` is passed directly; `inspect` is no longer
  imported. Behaviour unchanged: all 12 original checks still pass.

No duplicate decider or gone requirement found: each of the five test functions maps to one promise of
`design/specs/2026-11-23-wake-carries-result/boundary.md` §Changes only. Run time 0.15 s wall; no wait waste.

## Tests

Before: `python3 src/RimMandrake/rimflow/selftest_run_end_wake_slim.py` — ALL PASS 0 of 12.
New check on old code: FAIL 1 of 13. After: ALL PASS 0 of 13.

## NOT READ

`run_end_wake.py` itself (has its own report). Both boundary pages exist (the docstring cites
`2026-11-23-wake-carries-result`, the runner's input is `2026-11-26-wake-state-changes-only`);
which one holds §Changes only today was not checked. The pipeline runner's own
invocation of this test at `./publish` was not run here.
