# Whole waste read: selftest_account_end.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 202.
Read all 782 lines (42,165 bytes) at origin/main `37c6cfa9d3ab29b84dfb6ac2dbec5407e9f26032` on 2026-12-16,
Work Desktop (macOS), detached waste worker w8. Source SHA256 before the repair:
`eb48b7fa18592067a13afb1a4be136d27e56702dff6bd967c04fe57b49f447c6`; after:
`ff2ceb6cfe4d442d64a3285b83fcbe0f0659f3bac7ecf1fe8a1733e5f675a73e`.

## Before the read

The newest clean record was `infrastructure/state/code_review/OUTSIDE_REVIEWER.jsonl:1445`, dated 2026-12-05,
which is before the rule date. No `reads/` report covered this file. The source's newest commit was `5438f4ede6`.

## Callers

- `./publish` runs this selftest at a landing whose change touches its declared inputs
  (`src/RimMandrake/Utils/pipeline_tests.d/tests/Utils.selftest_account_end.py.json`: `account_end*.py`,
  `account_actuator.py`, `account_plan.py`, the plan seed, `left_open_continue.py`, the boundary page).
- `src/RimMandrake/Utils/account_end_mutants.py` runs it 51 times per pass (one control run and 50 plants, four at a time).
- No timer runs it directly. This file reaches a landing path, so findings on it count.

## Findings

- **Scratch directory never removed, growth with no bound, fixed.** Each run made
  `tempfile.mkdtemp(prefix="selftest_account_end_")` in the system temp dir and never removed it. Measured on this
  machine: 105 such directories, 36,404 KB in `$TMPDIR`, the oldest dated 2026-12-15 21:38. One run leaves about
  348 KB (a fresh `TMPDIR` after one run). `account_end_mutants.py` removed its own copy tree, but the selftest's
  directory was made outside that tree, so one mutants pass leaves 51 directories (~17 MB).
  Repair: an `atexit` hook removes the directory when the run is green and keeps it when the run is red, printing
  `scratch kept: <path>` for the diagnosis. `account_end_mutants.py` also sets `TMPDIR` to its own copy tree for each
  child, so a red plant's kept directory goes with the tree.
  Acceptance probe (fresh `TMPDIR`, one run, count `selftest_account_end_*` left behind): `left=1` on the old code,
  `left=0` on the new. A planted red run (`FAILS.append`) kept 1 directory and printed its path.
  Mutants pass after the repair: `account_end_mutants: PASS (50 of 50 caught, control green)`, and the count of
  `selftest_account_end_*`/`account_end_mutant_*` in `$TMPDIR` stayed at 105 before and after (0 new).
- **Declared run time is wrong, and the wait is subprocess spawns, listed.** The manifest declares `"seconds": 2`.
  Measured: 70.9 s wall and 0.74 s user CPU at load ~20, then 10.0 s at load ~17. A profile of the two slowest tests showed
  2.74 s of 3.10 s spent in `select.poll`, which is waiting on child processes. A full run makes 140 spawns of the fake
  `claude-account` shell script: 118 `--json`, 15 `use`, 3 `fleet-stop`, 2 `fleet-start`.
  An in-process fake would remove these spawns, but then the test would no longer exercise the real subprocess path
  of `account_actuator`. That changes what the check reads, so this read lists the finding and makes no change.
  `publish.py:1684` reads `seconds` only for the early-form class, so the wrong number has no measured effect on
  landing order. The manifest number was not changed.

No dead-code, duplicate-decider or retired-requirement finding met the method's evidence bar. All 25 test functions
are called from `main`. Every test helper (`D`, `decide_on`, `tick`, `Fake`, `R`, `m`) has callers.

## Tests

- `python3 src/RimMandrake/Utils/selftest_account_end.py`: PASS with 162 `ok` lines both before and after the repair.
- `python3 src/RimMandrake/Utils/account_end_mutants.py` after the repair: PASS, 50 of 50 caught, control green
  (615.9 s wall at load ~17–20).

## NOT READ

- Whether `./publish` on Archmagi or SteveDesktop leaves the same directories in its own temp dir: COULD NOT LOOK from
  the Mac. The repair removes them on every platform.
- The modules under test (`account_end.py`, `account_actuator.py`, `account_plan.py`): out of scope here.
  `account_end.py` has its own report.
- How often the selftest actually ran at landings: not measured. The 105-directory count is one machine's measurement
  over about 11 hours, and the mutants runs are included in it.
