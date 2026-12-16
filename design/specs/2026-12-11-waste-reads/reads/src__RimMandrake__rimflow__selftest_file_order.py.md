# Whole waste read: selftest_file_order.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 289.
Read all 210 lines (9,786 bytes) at origin/main `4c886f74e2fd9a91831132395f77e749cfc6f4f4` on
2026-12-16, by detached waste worker w12 on the Work Desktop (macOS). Source SHA256:
`d9994bae82908d3b97dd1229d3b73770101819cfb42502ff7bfd5d23f4d3f76d`.

## Before the read

The source's newest commit is `6e062766ec` (2026-11-30). Its SHA256 equals the one in the older clean record
`infrastructure/state/code_review/OUTSIDE_REVIEWER.jsonl:69` (2026-12-01), so that review read this exact
source. No reads/ report and no clean record dated after 2026-12-11 covers the file, so this read was owed.

## Recurring callers

The queue records an empty timer chain. No `.timer` or `.service` file names the file. Its only caller is
`./publish`, through `src/RimMandrake/Utils/pipeline_tests.d/tests/rimflow.selftest_file_order.py.json`,
which declares eight inputs (`cli.py`, `model.py`, `list_home.py`, `order_signals.py`,
`selftest_order_signals.py`, the boundary page, the filing-refusal hook and `filing_gate.py`) and 11 s.
It runs at a landing only when one of those inputs changes. The method makes a finding significant only on
a timer, landing, launch or loop path; the landing path applies, so the measured cost is recorded below.

## Measurements

- Whole run on this Mac: 9 of 9 pass, rc 0, 52.4 s wall (9.0 s user, 5.2 s sys). The manifest says 11 s;
  the Mac measurement is not comparable to the Linux seat the manifest was measured on, and the gap is not
  a finding of this file.
- Per test, timing each `subprocess.run` of the real `cli.py` (instrumented in process; no file changed):
  3 / 8 / 9 / 0 / 8 / 2 / 3 / 3 / 13 calls, 49 calls in all, about 29 s of the run. The rest of the
  52 s was module import and the replay test's in-process work.
- The six last tests are thin wrappers that call `selftest_order_signals.py`'s tests. That file has no
  pipeline_tests.d test manifest of its own (only a `pipeline_files` glob), so the tests run once per
  landing, not twice: no duplicate run.
- Temp directories: both `TMP` trees are removed in `finally`; after the run, 0 `selftest_file_order_*`
  or `selftest_order_signals_*` directories remained under `/tmp`.

## Findings

- **Wasteful work: none significant, listed.** Each `cli.py` call is a test's real act (a filing, a block, a
  refused filing) and each assertion needs that act. `t_the_order_is_the_same_as_block_and_wait_write`
  builds two ledgers with the same two predecessor filings (4 of its 8 calls), but the comparison needs
  two separate ledgers; sharing them would make the test read one ledger against itself. No fix.
- **Growth with no bound: none.** Every write goes to a per-run temp tree that is deleted.
- **Dead code: none.** Every helper (`Led.cli/ok/events/world/file`, `OTHER_FILED`, `_parked`) has a caller;
  all nine `t_` functions are in `main`'s list.
- **Two deciders of one fact: polish, listed.** The test list is written out by hand in `main` (9 names),
  while `selftest_order_signals.py` collects `t_` names from `globals()`. A new test added here but not to
  the tuple would not run. Count: 9 of 9 present today, 0 missing. Not on a cost path; no change made.
- **A requirement that is gone: none.** The six wrappers carry the comment that the page has one tests file;
  the boundary page lines 14 and 15 still say so.

## Tests

Before: `python3 src/RimMandrake/rimflow/selftest_file_order.py`: 9 of 9 pass. No code changed, so there is
no after run and no fresh read.

## NOT READ

`cli.py`, `model.py`, `list_home.py`, `order_signals.py` and `selftest_order_signals.py` were not read whole;
the cost of their calls was measured from this file only. The Linux-seat run time was not measured (no Linux
seat reached from this worker): COULD NOT LOOK.
