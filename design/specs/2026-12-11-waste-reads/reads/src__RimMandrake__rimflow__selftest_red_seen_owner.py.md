# Whole waste read: selftest_red_seen_owner.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 261.
Read all 239 lines (12,921 bytes) at origin/main `c0e0f8f933f232b7f9f6b999a300819089605b6a` on 2026-12-16
by a detached waste worker on the Work Desktop (macOS). Source SHA256:
`0fc463e5dea049fac729c4e78870ebc42ddef3880fbec352a8fea3bd45802038`.

## Before the read

The source matched origin/main; its newest commit is `c205c8e1de` (2026-12-02). The newest review records are
`infrastructure/state/code_review/flags/OUTSIDE_REVIEWER.jsonl:11` (2026-12-03, the queue's old read) and a clean
record in `infrastructure/state/code_review/OUTSIDE_REVIEWER.jsonl` dated 2026-12-06. Both are before the 2026-12-11
rule date, so neither settles this read. No `reads/` report existed for this file.

## Recurring caller

The queue records an empty timer chain. The one recurring caller is the landing: the file is in
`pipeline_tests.d/pipeline_files` and `pipeline_tests.d/tests/rimflow.selftest_red_seen_owner.py.json` (declared input
`design/specs/2026-11-20-red-seen-owner/boundary.md`, budget 0.3 s), so `./publish` runs it when the page changes.
A repo-wide search found no other importer or script reference. It is the `tests` file named by
`src/RimMandrake/Utils/boundary_pages.d/2026-11-20-red-seen-owner.boundary.md.json`.

## Measurements

- Whole run, three times (`/usr/bin/time -l`): rc 0, `PASS selftest_red_seen_owner: 11 tests` each time; 1.01 s,
  2.31 s and 3.05 s wall, 0.14–0.15 s user+sys, about 44 MB maximum resident. The machine's load average was about 21.
- Import (`python3 -X importtime`): about 0.24 s total, of which `maturation_dispatch` is 55 ms cumulative. The
  modules under test are imported once.
- Per test (wall): ten tests take 0.000–0.061 s. `t_the_certificate_row_carries_the_proof_time` takes 1.95 s wall
  and 0.27 s under cProfile. All of that time is one subprocess, `git rev-parse --git-path rm_red_seen_plant.json`,
  started by `plant_record.path` inside `judge_certificate.certify`, which is the code under test. A
  subprocess count over the test found exactly 1 start. A bare `git rev-parse --git-path` took 0.01–0.12 s outside the
  test, so the difference is load on the machine, not repeated work.

## Findings

- **Wasteful work: none significant.** Each fixture is built once per test. Each store (the temp `state.json`, the temp
  test table and evidence files) is read once. The one subprocess belongs to the code under test and is needed by
  the promise that test checks (the certificate row that `certify` writes). The test cannot skip it without
  changing what it checks.
- **Unbounded growth: none.** All writes go under one `tempfile.mkdtemp` directory, which `main` removes in a `finally`.
  `RM_MATURATION_DISPATCH_DIR` and `RM_DISPATCHER_STATE` point into that directory before the modules are imported.
  A count of `red_seen_owner_*` temp dirs was 2 before a run and 2 after (the two were left by this read's own
  profiling, which bypassed `main`; they were deleted).
- **Dead code: none.** All 11 `t_` functions are in `main`'s list (a sorted diff of definitions against the list
  matched). `cert_proved` and `PR_ISO` have callers. `REC_V` is used by `t_warm_editor_is_resumed`.
- **Two deciders of one fact: none.** The file decides nothing itself. `PR_ISO` formats an ISO time for fixtures only.
- **A requirement that is gone: none found.** The tested names (`cert_red_decide`, `cert_launch`, `_clear`,
  `run_void.ONE_BOOKS`/`FOLLOW_LAUNCH`, `judge_certificate.certify`) all exist at the read sha, and each test passes.
- Polish, not changed: `t_clear_lifts_the_red_seen_stop` prints the CLEARED line and the `HAND_NOTE` text of
  `maturation_dispatch._clear` to the selftest's stdout. This is noise in the landing log, not a cost.
  The 0.3 s declared budget is below the measured wall time on a loaded machine. The budget is a declaration in
  `pipeline_tests.d`, not this file, so this read did not change it.

## Tests

Before: `python3 src/RimMandrake/rimflow/selftest_red_seen_owner.py` passed (11 tests), three runs. No code changed,
so there is no after run.

## NOT READ

The modules under test (`maturation_dispatch.py`, `judge_certificate.py`, `plant_record.py`, `run_void.py`,
`probe_result.py`) were read only where the profile led. Linux-only behaviour (systemd, /proc) is not exercised by
this file and was not needed. The landing's real frequency of running this test was not measured.
