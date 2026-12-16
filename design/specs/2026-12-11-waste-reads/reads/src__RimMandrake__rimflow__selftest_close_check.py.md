# Whole waste read: selftest_close_check.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 268.
Read all 247 lines (12,369 bytes) at origin/main `d381a7780b2f91eefc42d0e0ed772fd996e83467` on
2026-12-16 11:01 PST, by detached waste worker w4 on the Work Desktop (macOS). Source SHA256:
`0ae61b1aa1a56f42c84d7d139cf987bb1bc61f3651878056656bdbec0d99a73c`.

## Before the read

No reads/ report covered this file. The newest clean record was
`infrastructure/state/code_review/OUTSIDE_REVIEWER.jsonl:1412` (2026-12-05, same sha256 as now), before the rule
date, so the read was owed. The file is not flagged. Its newest commit was `76e3385a3f` (2026-12-02).

## Recurring caller

No timer or service runs this file by name (grep of `src/RimMandrake/Utils/systemd` and `infrastructure/*/`).
It runs on two recurring paths: the nightly selftest run (`tests-earn-their-place/inputs/nightly.json`: 7 runs,
0 fails, 1.4 s recorded) and the `./publish` door when its declared input changes
(`pipeline_tests.d/tests/rimflow.selftest_close_check.py.json`: input `design/specs/2026-11-23-close-check/boundary.md`,
budget 1 s; `door_tests.json`: 1 run, 0.3 s). The module under test, `close_check.py`, has its own read
(position 112, `reads/src__RimMandrake__rimflow__close_check.py.md`).

## Measured findings

Measured on this Mac: 3 runs, `real` 5.2 s, `user` 0.20 s, `sys` 0.37 s; ALL PASS, 36 checks.
A cProfile run put 4.1 of 4.6 s in waiting on 48 git subprocesses: 14 fixture `git` calls (1.8 s; 4 commits 1.5 s),
12 `CC.Commits(...)` constructions (one `git rev-list` each, 1.5 s), 11 `files` and 4 `item_files` calls.
Git spawns on macOS cost about 0.1 s each here, against the 1.4 s that the nightly records on Linux.

- **A new `Commits` per `check` call, wasteful, listed (polish by size).** `check()` builds `CC.Commits(X["repo"])`
  on every call: 12 `git rev-list` runs on a repo that does not change after setup. One shared `Commits` would save
  11 spawns, about 1.4 s on this Mac and a fraction of the 1.4 s nightly figure on Linux, once a day. The
  `files` cache inside `Commits` would then also be shared across tests, which weakens test independence.
  Test 1: not worth the touch.
- **Fixture built with 14 git calls, polish.** The 4 commits need `add` and `commit` per path. A `git fast-import`
  fixture would need fewer spawns but read worse. Not worth the touch.

## Other categories

- Growth with no bound: none. Everything lives in a `tempfile.mkdtemp` tree that `finally` removes.
- Dead code: none. All 10 tests are in `main`'s list, and they map one to one to the 10 promises of
  `design/specs/2026-11-23-close-check/boundary.md`. Every fixture commit (`good`, `ledger`, `mixed`, `NAMED_ITEM`)
  is read by a test. The `RM_CLOSE_CHECK_SRC` path hook serves the mutation run that the boundary records.
- Two deciders of one fact: none. The test calls the module's own `check`, `window_start` and `main` with fakes,
  and does not compute verdicts again.
- Stale requirement: none. `NOW` is fixed (2026-11-24), so the `fresh` cases do not age. The 60 s git timeout is
  registered in `time_budgets.json:1383`.

## Tests

`python3 src/RimMandrake/rimflow/selftest_close_check.py`: ALL PASS (36 ok), before. No code changed, so no after
run and no fresh read.

## NOT READ

`close_check.py` itself (it has its own read). The nightly runner's real cadence and Linux wall time: only the
recorded 1.4 s was read, not measured here.
