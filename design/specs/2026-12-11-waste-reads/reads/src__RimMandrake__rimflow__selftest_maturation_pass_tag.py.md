# Whole waste read: selftest_maturation_pass_tag.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 234.
Read all 363 lines (18,426 bytes) at origin/main `7795ff70aa908c6d73646fc93a04cdbb17819c45` on
2026-12-16 by detached waste worker w8 on the Work Desktop (macOS). Source SHA256 before the read:
`8303c8424c1e3d63c917bd12305e3cb5525f88c75648f18b0a8a7ef75834d6d1`; after the repair (389 lines):
`623b9c4c696911ec4c2c6a9b6fbdd64c0926368cbe5b6046b0cd934c9a653e8b`.

## Before the read

The file existed on origin/main. The only clean record was `infrastructure/state/code_review/OUTSIDE_REVIEWER.jsonl:445`,
2026-12-02, before the rule date; no `reads/` report or later clean record covered it. The file is not flagged.

## Callers

`queue.json` records an empty timer chain. The file is a selftest: it runs at `./publish` through
`src/RimMandrake/Utils/pipeline_tests.d/tests/rimflow.selftest_maturation_pass_tag.py.json` (its declared input is
`design/specs/2026-11-20-maturation-pass-tag/boundary.md`; recorded `seconds` 1.4) and in the nightly.
`design/specs/2026-12-11-tests-earn-their-place/tests.tsv:133` records 120 door runs and 7 nightly runs,
median 7.15 s. A landing path therefore runs it whenever the boundary page changes, so a
finding here is significant on the landing path.

## Findings

- **Repeated fixture construction, wasteful, fixed.** `fixture()` built each fixture clone from nothing: git init
  of a bare origin, git init of the clone, remote add, add, commit, push. That is 6 git starts per fixture, and the suite
  builds 27 fixtures (one per test case; 8 in `t_owner_pass_from_every_stage`, 9 in `t_owner_pass_week_replay`).
  The fixture is now built once per run as a template, and every call copies the template's two folders with
  `shutil.copytree` and runs one `git remote set-url`. Measured with a `subprocess.run` counter over the whole suite
  (`prof.py` in the worker's scratch folder): git starts fell from 422 to 293 (162 fixture starts became 6 + 27 + the
  new test's own reads), and git child CPU fell from 14.3 s to 9.9 s. The new
  `t_fixture_is_copied_from_one_template` read 6 git starts per second fixture on the old `fixture()` (FAIL) and 1 on
  the new one (PASS). The same test checks that the copy points at its own origin, is level with it and is clean.
  Wall-clock time was not compared: the machine's load average was 19 to 30 during every run, and the two
  unchanged-file runs took 103 s and 137 s for the same work, so wall time on this machine is noise, not a measurement.
- No dead code, duplicate decider, retired requirement or unbounded growth was found. Every test is in `main()`'s
  list. The fixture's temp folder is removed at the end of the run. The `GIT_ENV` save and restore is needed because the
  module also runs inside a shared test runner.

The remaining time is in `maturation.py` itself (`tag_pass` and its `ls-remote` calls), which the test exercises
on purpose. A change there changes what the check reads, and this read does not make it.

## Tests

`python3 src/RimMandrake/rimflow/selftest_maturation_pass_tag.py` before: rc 0, 10 tests, 0 checks failed (44 PASS
lines), twice. After: rc 0, 11 tests, 0 checks failed (46 PASS lines).

## NOT READ

The `maturation.py` functions under test were read only where the profile pointed (`tag_pass`, `_remote_tag`, `_g`).
The door's wall-clock saving is not measured (see the load note above), and a Linux `./publish` run of the repaired file is not observed.
