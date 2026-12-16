# Whole waste read: selftest_maturation_tripwires.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 274.
Read all 210 lines (11,548 bytes) at origin/main `cd58be13a29136d47bfae6ef58773d5b8fa9b33f` on
2026-12-16, by detached waste worker w4 on the Work Desktop (macOS). Source SHA256:
`52b598dd98160434a7ded3a4bc916430a0b007d655cf992e7cc2c7f1cf278216`.

## Before the read

No reads/ report covered this file. The newest clean record was
`infrastructure/state/code_review/OUTSIDE_REVIEWER.jsonl:1273` (2026-12-03), before the rule date, so the read was
owed. The file is not flagged. Its newest commit was `70e16d4fa4` (2026-11-22).

## Recurring caller

No timer or service runs this file by name (grep of `src/RimMandrake/Utils/systemd` and `infrastructure/*/`; the
queue's `timer_chain` is empty). It runs on two recurring paths: the nightly selftest run
(`tests-earn-their-place/inputs/nightly.json`: 7, 0, 2.7) and the `./publish` door when its declared input
`design/specs/2026-11-19-maturation-tripwires/boundary.md` changes (`pipeline_tests.d/tests/rimflow.selftest_maturation_tripwires.py.json`,
budget 1.5 s; `door_tests.json`: 123 runs, 0, 0, 47.1 s recorded, about 0.38 s a run). The modules under test
(`maturation.py`, `check_margin.py`, `judge_certificate.py`) have their own reads.

## Measured findings

Measured on this Mac: 3 runs, `real` 15.2 / 11.3 / 10.1 s, `user` 0.16 s, `sys` 0.12 s; all 3 rc=0,
`PASS selftest_maturation_tripwires`, 25 PASS lines. Timing each test alone: import 0.28 s, the first four tests
0.01 s together, `t_certificate_run_lists_thinnest_margins_first` 11.77 s. A cProfile run put 11.1 of its 11.2 s
in `select.poll` under 11 `subprocess.run` calls: 5 shell `python3 -c` children from `judge_certificate.run_offline`
(2.15, 0.74, 1.45, 1.10, 1.04 s) and 6 `git rev-parse --git-path` calls from `plant_record.path` (0.03 to 0.33 s).
A bare `python3 -c "print('ok')"` takes 0.6 to 4.2 s to start on this Mac.

- **Five interpreter starts in the certificate test, wall clock, listed (polish by size).** The test runs
  `certificate --run` twice (with and without margin lines) through `M.main`, so `run_offline` uses the real
  `subprocess.run`; the margin-free fixture shares one command between `t_thin` and `t_wide`, so 5 children start,
  not 6. Injecting a fake runner would save those starts, but the test exists to prove the command path and
  `CM.parse` of a real child's stdout. On Linux the whole file costs about 0.38 s a door run (recorded), so a
  saving is a fraction of that, at most once a door run when the boundary page changes. Test 1: not worth the touch.
  The 10 to 15 s here is the Mac's interpreter start (endpoint security), not the test.

## Other categories

- Growth with no bound: none. All fixtures and histories live in a `tempfile.mkdtemp` tree that `main`'s `finally`
  removes. The tree is made before `import maturation`, so an import failure leaves one empty temp folder: polish.
- Dead code: none. All 5 tests are in `main`'s list and map one to one to the 5 promises of the boundary page;
  every fixture diff (`NUM_A`, `NUM_A2`, `NUM_OTHER`, `LOGIC`, `ADDED`, `XML`) is read by a test.
- Two deciders of one fact: none. The test calls `number_only_constants`, `tripwire`, `main`, `certificate` and
  `check_margin` and compares their output; it computes no verdict itself.
- Stale requirement: none found. The tripwire note text it pins is the note the boundary promises.

## Tests

`python3 src/RimMandrake/rimflow/selftest_maturation_tripwires.py`: PASS (25 checks), before. No code changed, so no
after run and no fresh read.

## NOT READ

`maturation.py`, `check_margin.py` and `judge_certificate.py` themselves (each has its own read). The nightly
runner's real cadence and Linux wall time: only the recorded figures were read, not measured here.
