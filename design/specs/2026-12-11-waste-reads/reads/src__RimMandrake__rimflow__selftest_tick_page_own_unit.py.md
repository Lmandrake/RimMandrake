# Whole waste read: selftest_tick_page_own_unit.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 281.
Read all 227 lines (10,257 bytes) at origin/main `dec59d316025daa14c8ac30738ae9c0a692c6f0d` on
2026-12-16 on the Work Desktop (macOS). Source SHA256:
`804097ae303363040fe10c7de28e9299ab89f53015b0c87a1f8972f227b661b2`.

## Before the read

No reads/ report covered this file. The older record is the flag at
`infrastructure/state/code_review/flags/OUTSIDE_REVIEWER.jsonl:17` (2026-12-03), whose repair is commit
`88183cff5e` (the source's newest commit). The 2026-12-05 clean records name the pipeline_tests.d registration
JSON files, not this source, so they do not settle this read. This read neither clears the flag nor declares the file CLEAN.

## Recurring callers

The queue records no timer chain. The file is a registered pipeline test
(`src/RimMandrake/Utils/pipeline_tests.d/tests/rimflow.selftest_tick_page_own_unit.py.json`, recorded 2.3 s), so its
recurring caller is `./publish` when a change touches what it reads (a landing path). Its page is
`design/specs/2026-11-23-tick-page-own-unit/boundary.md`. The `--real` mode is run only by hand.

## Measured findings

- **Run cost on the landing path, not significant.** `/usr/bin/time -l` of the default run: 3.33 s wall, 0.86 s user,
  peak RSS 216 MB; 9 of 9 checks ok. The two in-process ticks account for the 1.0 s `decide_and_execute` line; importing
  `maturation_dispatch` took 0.11 s. Nothing to cut without dropping a promise's test.
- **Ledger digest reads the whole ledger twice, not significant.** `_ledger_digest` reads every file in
  `infrastructure/state/ledger/events/` before and after the run: 20 files, 66 MB each pass, 132,290,406 bytes for both
  passes in 0.119 s measured. This guards the named harm (a test writing the real ledger); listed, no fix.
- **Duplicate helper, polish.** `_ledger_digest` is byte-identical (body hash `4510a479…`) in three tests:
  this file, `selftest_idle_upkeep_cadence.py` and `selftest_rerun_relation.py`. It decides no shared fact; moving it to a
  shared module is polish and was not done.

No dead code (every function is called from `main` or a test), no growth with no bound (the temp dir is removed in
`finally`), and no retired requirement: the three unit files the test reads exist under `src/RimMandrake/Utils/systemd/`.

## Tests before and after

No code changed. `python3 src/RimMandrake/rimflow/selftest_tick_page_own_unit.py`: rc 0, 0 of 9 checks failed.

## NOT READ

`--real` (real-size tick under a 600M cgroup): COULD NOT LOOK on macOS, `systemd-run` is absent; the test itself reports
it UNMEASURED. `maturation_dispatch.py` beyond the call shapes this test uses. Whether the systemd units are enabled on
Archmagi: not measured.
