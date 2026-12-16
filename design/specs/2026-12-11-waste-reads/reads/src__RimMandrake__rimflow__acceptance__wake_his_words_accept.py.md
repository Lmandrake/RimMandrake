# Whole waste read: wake_his_words_accept.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 267.
Read all 253 lines (12,447 bytes) at origin/main `74b4dd2aae66e5b4fec7a569ec8d3f6d9c5c24b5` on 2026-12-16
by detached waste worker w1 (BENCH) on the Work Desktop. Source SHA256 before:
`febd8b8bf1ed4813b547d561fb21fdce16dce2c6989d1afad61804463e514303`; after the fix (272 lines):
`298ea40442a82de2267e4b659cd92b57559032bb251e214435a6b51e56b36768`.

## Before the read

The newest clean record was `infrastructure/state/code_review/OUTSIDE_REVIEWER.jsonl:545` (2026-12-02), before the
rule date; no `reads/` report covered the file. The queue entry has no timer chain and no flag.

## Recurring caller

No timer reaches the file. Its recurring caller is the landing path: the pipeline test record
`src/RimMandrake/Utils/pipeline_tests.d/tests/rimflow.acceptance.wake_his_words_accept.py.json` runs it at `./publish`
whenever `src/RimMandrake/rimflow/wake_words.py` or `src/RimMandrake/rimflow/seat_restart.py` changes, with a declared
cost of 4 s. `seat_restart.py` had 31 commits from 2026-12-02 to this read (`git log --since=2026-12-02`), so the cost
is paid on a landing several times a day. The file is also listed in
`design/specs/2026-12-03-publish-gate-cost/diet/tests_that_read_the_live_ledger.txt`.

## Measured findings

- **The full-wake case walked the live clone's whole git history, wasteful, fixed.** The test promises a throwaway
  clone, but `seat_restart.cmd_wake --full` ends in `handoff.wake`, and `handoff.py` takes `ROOT` and `HANDOFFS` from
  its own path. In the full case, `handoff._corpus_times` ran `git log -M --name-only --diff-filter=A` over
  this clone's history (89,549 commits). That one subprocess took 9.0 s (cProfile) and 9.62 s (timed wrapper around
  `subprocess.run`). It also printed the live seat's newest real handoff (`BENCH_HANDOFF_202612160322`) into the
  test's output. The run read live state that has no bearing on any of the test's checks. The fix points
  `handoff.ROOT`/`HANDOFFS` at the throwaway clone inside `run_wake` (one process per case, so nothing leaks).
  After the fix the same `git log` runs in the throwaway clone in 0.06 s and prints "no committed handoff for BENCH".
- **The his-words block replayed the live record, wasteful, fixed.** `said.wake_lines` read this clone's
  `infrastructure/state/said/said.jsonl` (136,412 bytes), its origin/main copy through `git cat-file`, and the
  agent-storage spool. Only the spool read needed the `waypoint machine` subprocess, which took 0.3 s to 1.18 s.
  The full output held "HIS WORDS STILL OPEN (131 ...)": 339 lines of the user's real open words. No check reads this
  block. The fix sets `RM_SAID_REPO` and `RM_SAID_SPOOL` to the throwaway clone. After the fix the block prints
  `none (rimflow said list)`, and the `waypoint` subprocess no longer starts.

Test first: the new check `the wake walks no git history of the live clone` counts each `git ... log` started with a
`cwd` inside this repo during `cmd_wake`. It failed on the old fixture
(`FAIL the wake walks no git history of the live clone (git log -M --format=@@%cI)`, full case) and passes after the fix in
all three cases.

Whole run (`/usr/bin/time -l`, machine load average 12 to 21, two runs each):
before 19.5 s to 31.5 s wall, 4.99 s to 5.29 s user CPU, about 410 MB peak RSS. After: 2.4 s to 3.4 s wall,
0.56 s user CPU, about 110 MB peak RSS.
Per case before (unloaded runs): main 1.28 s, full 10.70 s, unreadable 6.82 s. After: 1.01 s, 1.49 s, 0.48 s.
All results are on this Mac, under the other waste workers' load. No result was taken on Archmagi or SteveDesktop.

## Listed, not fixed

- **Two live reads remain, through `seat_restart.py`.** `seat_restart._wake_owed` calls `owed.wake_lines(REPO)`,
  which starts `cli.py queue CONDUCTOR --owed` on this clone's ledger (0.4 s to 0.5 s each case).
  `designer_stage.pending_turns` reaches `concept_tree.origin_shard_bytes(repo)`, which runs `git show` on the
  origin/main OWNER shard (10,856,003 bytes; 0.04 s to 0.28 s). The repo for both comes from the module's own path,
  `seat_restart.REPO`, and not from the schedule's clone. Moving them would change `seat_restart.py`, a file outside
  this read, or need more monkeypatching of the code under test. Not fixed; about 0.5 s of the remaining 1.5 s.

## Other categories

- Dead code: none. `--code`, `--mutants`, `--child`, `--mutant`, `--case` and `WAKE_ACCEPT_SHOW` each have a reader
  in `main`/`child`. `iso`, `section` and `build` each have callers.
- Two deciders, stale requirement, unbounded growth: none. The file writes only into its `tempfile.mkdtemp` folders
  and removes them. A child that crashes before `shutil.rmtree` leaves its folder; this is a rare failure (polish).

## Tests

Before: `python3 src/RimMandrake/rimflow/acceptance/wake_his_words_accept.py` rc 0, 3 cases ALL PASS.
After: rc 0, 3 cases ALL PASS, with the new check in the main and full cases. `--mutants`: ALL PASS, 6 of 6 rows
as required (3 controls green, 3 mutants caught).

## NOT READ

`seat_restart.py`, `wake_words.py`, `handoff.py`, `said.py` and `owed.py` were read only where the profile led.
Their own waste is outside this read. No `./publish` timing of the test was taken in the gate.
