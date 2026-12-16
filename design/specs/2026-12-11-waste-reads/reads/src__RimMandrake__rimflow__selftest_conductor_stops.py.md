# Whole waste read: selftest_conductor_stops.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 249.
Read all 242 lines (14,728 bytes) at origin/main `4d361fa0e45fbea083d8c0604ab5cde30c03ca6c` on
2026-12-16 on the Work Desktop (macOS), by detached waste worker w2. Source SHA256 read:
`509b3870b986f1e6ee43c28f9adc6331cb8e6b033b5960514cd1d7f5bb21f991`; after the fix: `43b0ea25eb27efb74e1e894e6074bb34a9345788049610f6d799c568d5b18ae2`.
Newest source commit before the read: `73c3cea929260c461c1255a4ded7104a7331bf96`.

## Before the read

The file exists. The old clean record is `infrastructure/state/code_review/OUTSIDE_REVIEWER.jsonl:1471`
(2026-12-05). The flag at `infrastructure/state/code_review/flags/BENCH.jsonl:64` was unflagged at line 331
(2026-12-04). No `reads/` report and no clean record after 2026-12-11 covered this file
(`reads/src__RimMandrake__rimflow__conductor_stops.py.md` covers the module under test, not this selftest).

## Callers

- `./publish`, through `src/RimMandrake/Utils/pipeline_tests.d/tests/rimflow.selftest_conductor_stops.py.json`
  (budget 1 s; input: `design/specs/2026-11-26-conductor-stops/boundary.md`). A landing path, run only when that input changes.
- The nightly (`design/specs/2026-12-11-tests-earn-their-place/inputs/nightly.json` lists it).
- `boundary_check.py`, through `src/RimMandrake/Utils/boundary_pages.d/2026-11-26-conductor-stops.boundary.md.json`.
- No Python module imports it (`grep -rn selftest_conductor_stops --include=*.py`: only `conductor_stops.py`'s docstring).
- No timer or service names it (`grep` over `src/RimMandrake/Utils/systemd` and `infrastructure/*/`: none).

## Findings

- **Temp folders left on each run, unbounded-growth, fixed.** `concepts()` made each fixture with a bare
  `tempfile.mkdtemp(prefix="cs_concepts_")` and nothing removed it. Measured: `$TMPDIR` held 8 `cs_concepts_*`
  folders before one full run and 10 after (2 per run, 8 KB each by `du -sk`). The git fixture (`cs_git_`) was
  already removed in its `finally`. Fix: `main` makes one top (`selftest_conductor_stops_*`), every fixture is made
  under it, and `main` removes it in `finally`. New test `t_fixtures_stay_under_one_top` failed on the old code
  (`main made no temp top (None)`) and passes on the new; after the fix two full runs left the matching count
  unchanged (16 before, 16 after; the 16 are earlier runs' leftovers and other workers', not deleted here).
  Each run's cost is small (16 KB); the fix is local and touches no check's reads.
- **Wall time over the record's 1 s budget, polish (listed).** Three full runs before the fix: 1.81 s, 0.82 s,
  1.66 s at load average 16-21; after: 1.32 s, 0.70 s. Per test (one run): `t_the_sort_is_one_line` 2.49 s,
  every other test under 0.08 s. That test makes 8 `git` subprocess starts for its fixture repo plus the module's
  own `git rev-parse`/`git show` calls; each start is part of the promise (an unpushed commit retries `./publish`).
  Import of `model` and `conductor_stops` costs about 13 ms (`-X importtime`). No redundant work found.
- **Live-state writes: none.** Every concepts root and git repo is a temp fixture; `sort` gets a fake `runner`, so
  no real `./publish` runs. `t_each_limit_names_its_danger` reads `conductor_stops.py` source text only.
- **Dead code, two deciders, retired requirement: none found.** All 7 original `t_` functions are run by `main` and
  each names a promise of the page; helpers `CS`, `reading`, `concepts`, `iso` and `LANE` are all used.
  `t_each_limit_names_its_danger` pins comment wording above two constants; it guards a named harm (a limit with no
  danger) and is green. The unused `item=` argument the tests pass to `sort` is the module's finding (read 99).

## Tests

Before: `python3 src/RimMandrake/rimflow/selftest_conductor_stops.py` → `ALL PASS (7)`, rc 0 (three runs).
The old file with only the new test added → `FAILED 1 of 8`. After: `ALL PASS (8)`, rc 0 (two runs).

## NOT READ

- The module under test (`conductor_stops.py`, read at position 99), `owed.py`, `model.py`, `owner_queue.py`.
- How often the nightly and `./publish` actually run this test (no systemd on this Mac): COULD NOT LOOK.
  So the folders left per day on the Linux hosts are not measured; only the per-run count (2) is.
