# Whole waste read: selftest_lock_commit_is_landed.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 292.
Read all 178 lines (8,978 bytes) at origin/main `4c12ee362009713c2ee45514a2a1d7215d36334c` on 2026-12-16
(Work Desktop, macOS, detached worker w5). Source SHA256 before: `ccbab2646cbe5b2cb16549e4c590e42789d0d1319d4c5af171afd2232b31e416`;
after the fix: `0f759ef2bccd272e43adf3c857ed3a81c935f7351f28a15ee96ec49b4e297535` (181 lines).

## Before the read

The newest clean record was `infrastructure/state/code_review/OUTSIDE_REVIEWER.jsonl` (2026-12-02, cleanCount 2).
The flag of 2026-11-27 was unflagged on 2026-11-28 as a test gap. No reads/ report and no clean record dated after
2026-12-11 covered the file. The source's newest commit was `bf6c282cdc` (2026-11-27).

## Recurring caller

The queue gives no timer chain for this file. The file runs on two recurring paths. The first is the selective tests
at `./publish`, a landing: `src/RimMandrake/Utils/pipeline_tests.d/tests/rimflow.selftest_lock_commit_is_landed.py.json`
declares `maturation.py`, `maturation_autonomy.py` and the boundary page as inputs, so the test runs on each landing
that touches maturation.py. The second is the nightly: `design/specs/2026-12-11-tests-earn-their-place/inputs/nightly.json`
records 7 runs, 0 failures and 9.1 s. Its declared budget is `"seconds": 2`.

## Findings

- **A fresh origin and clone for each locked file, wasteful, fixed.** `t_a_lock_over_unlanded_locked_files_is_refused`
  called `clone_with_landed_concept` once for each of the 8 locked files other than tree.json. Each call ran
  `git init --bare`, `git clone`, a commit and a push. The file as a whole made 13 clones and 12 bare inits.
  On this Mac a local clone of an empty bare repo took 1.6–5.5 s (a `GIT_TRACE` run put 1.5 s of that in starting
  `git-upload-pack` under load), so the clones held most of the wall time. The loop now uses one clone. Before each
  file it runs `git reset --hard <landed sha>` and `git clean -fdx`, so each file still starts from a clean landed
  tree with exactly one unlanded commit above origin/main.
  Measured with a `subprocess.run` counter (`scratch/w292/prof.py`; load average 30–50, which makes the seconds noisy):
  clones 13 → 6, bare inits 12 → 5, subprocess calls 347 → 314, subprocess seconds 89.7 → 18.0. Wall time with
  `/usr/bin/time` was 96.5 s before and 11.4–23.0 s after. The old file run in the same minute took 15.4 s, so the
  seconds depend on load; the counts do not.
  Output: the same 11 PASS lines, in the same order, before and after.
  The test still finds its planted fault. `scratch/w292/plant.py` makes the lock compare tree.json only, and the
  changed test still FAILs, naming all 8 missed files (`sheet.md`, `scenes.json`, `floor.json`, `exam.json`,
  `record.json`, `plan.md`, `stage.json`, `coverage_verdict.json`). The fresh read of 50b17bd053 used this fault.

## Other categories

- Dead code: `del landed_sha` at the end of `t_lock_bars_says_when_the_lock_commit_is_not_in_the_clone` only
  silences an unused name. This is polish with no cost, so it was left alone.
- Unbounded growth: none. Every store is in a temp folder that `main` removes.
- Duplicate decider and stale requirement: none. `LOCK_PINNED` is read from maturation.py, not copied. The three
  promises are still on `design/specs/2026-11-27-lock-commit-is-landed/boundary.md`.
- `timeout=1800` on each git call guards against a hung git; the read changed no limit.

## Tests

`python3 src/RimMandrake/rimflow/selftest_lock_commit_is_landed.py`: PASS (0 failed) before and after.
For a test file, the count check is the profile counter above. The planted-fault run shows that the test still detects
what it guards.

## NOT READ

maturation.py and maturation_autonomy.py were not read in full. This read covers only the test file and the
`_landed_lock_commit` lines (maturation_autonomy.py:950–975) that the test exercises. The measurements were not
repeated on the Linux machines.
