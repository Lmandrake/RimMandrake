# Whole waste read: selftest_order_signals.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 252.
Read all 274 lines (14,296 bytes) at origin/main `837e747b995a74ebff6f93d8cb81a02de3aa8163` on
2026-12-16 by detached waste worker w7 on the Work Desktop (macOS). Source SHA256:
`1567b248042cc9117fdea434fa95cca97b48599a315ca65fd0eeb26e36591766`.

## Before the read

The source matched origin/main. Its only commit is `6e062766ec` (the item
RIMMANDRAKE_ASK_ORDER_AT_FILING_WHEN_FACTS_SUSPECT_ONE). The only review record is
`infrastructure/state/code_review/OUTSIDE_REVIEWER.jsonl:70` (clean, 2026-11-30), and its sha256 equals the
current source. No flag names the file. No reads/ report and no clean record after 2026-12-11 covered it.

## Callers

- The queue records no timer chain (`timer_chain: []`) for this file.
- `selftest_file_order.py` imports this file and runs its six tests. That file is the registered pipeline test of
  the page (`pipeline_tests.d/tests/rimflow.selftest_file_order.py.json`, recorded 11 s), so these tests run at
  `./publish` when a declared input changes. This file is one of those inputs.
- `run_selftests.py` finds this file by its `selftest*.py` name when a person runs the full sweep. The nightly
  service runs `nightly_scope.py run`, which takes finished-mod tests only, and rimflow belongs to no mod. So this
  file is not on the nightly path [measured: read of `nightly_scope.py` docstring and the two service ExecStart lines].
- Nothing in code calls it on a loop or a launch path.

## Measured cost

- Standalone: 6 of 6 PASS, 31.05 s and 35.00 s wall, 5.5 s user CPU (two runs).
- Through `selftest_file_order.py`: 9 of 9 PASS, 36.20 s wall.
- Subprocesses per test (counted by wrapping `subprocess.run`): 13, 3, 8, 3, 2, 0, 29 in total, about 1.1 s to 2.5 s
  each. Each one is one real `cli.py` or Stop hook call against a throwaway ledger, which is what the page's promises
  ask for. The pure replay test uses no subprocess and takes under 0.1 s.
- Temp dirs: `main` removes `TMP`, and `selftest_file_order.py` removes `OS.TMP`. After the runs, zero
  `selftest_order_signals_*` dirs were left in `$TMPDIR` [measured].

## Findings

No significant finding, and no code change.

- **Wasteful work:** none significant. Most of the wall time is cli.py start-up in 29 subprocesses. Each subprocess
  proves a promise through the real cli or hook. To make fewer calls, a test would have to call functions in-process,
  and then it would no longer read what the page promises. This is polish at most, and it is off the timer path.
- **Growth with no bound:** none. Every write goes to a throwaway dir that is removed at the end.
- **Dead code:** none. All six tests are reached from `main` and from `selftest_file_order.py`. `OPEN_PARENT` is
  used three times.
- **Two deciders of one fact:** none in this file. Listing the six tests twice in `selftest_file_order.py` is that
  file's design (one tests file per page), and its comment says so.
- **A requirement that is gone:** none. The page `design/specs/2026-11-30-file-carries-its-order/boundary.md` and
  its item still stand. The Stop hook, `filing_gate.py` and `order_signals.py` still name this file as their test.

## Tests

Before and after (no code changed): `python3 src/RimMandrake/rimflow/selftest_order_signals.py` gave 6 of 6 PASS;
`python3 src/RimMandrake/rimflow/selftest_file_order.py` gave 9 of 9 PASS.

## NOT READ

- Whether `./publish` runs this test more often than it needs to: COULD NOT LOOK. Landing counts are not measured.
- The cost of the timing under the parallel pool of `run_selftests.py`: not measured. Only standalone runs were timed.
