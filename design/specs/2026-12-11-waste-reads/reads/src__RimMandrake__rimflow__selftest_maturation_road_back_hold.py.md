# Whole waste read: selftest_maturation_road_back_hold.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 250.
Read all 263 lines (14,339 bytes) at origin/main `4d361fa0e45fbea083d8c0604ab5cde30c03ca6c` on
2026-12-16, on the Work Desktop (macOS), by detached waste worker w10. Source SHA256:
`bfeea8e094a4f2dd1a7a107ebc9d048bee66459df707d3a8589bc2629833971f`.

## Before the read

The file exists. The newest clean record is `infrastructure/state/code_review/OUTSIDE_REVIEWER.jsonl:3281`,
2026-12-06, with the same SHA256. That record is dated before 2026-12-11, so this waste read was still owed.
No reads/ report covered the file. The newest commit on the file is `b2e23e2caf`.

## Recurring caller

The file is a selftest of the promises of `design/specs/2026-11-25-road-back-holds-stage-exit/boundary.md`.
It is registered in `src/RimMandrake/Utils/pipeline_tests.d/tests/rimflow.selftest_maturation_road_back_hold.py.json`
(declared 0.5 s), so a landing (`./publish`) runs it when a change touches what it reads. A search of
`src/RimMandrake/Utils/systemd` and `infrastructure/*/` `.timer`/`.service` files found no timer that names it.
The landing is the significant path.

## Measurements

- Whole run: 25 checks, all PASS, exit 0. Wall time 9.55 s on the first (cold) run, then 1.87 s and 1.35 s;
  CPU 0.68 s; peak RSS 54.9 MB (`/usr/bin/time -l`). The cold first run is filesystem and import warm-up, not
  repeated work in this file.
- Profile (`cProfile`, 2.19 s total): 1.75 s is in 17 calls of `maturation.evaluate` through `hold_of`; of that,
  1.62 s is 49 `git` subprocess starts made by `maturation.py`, `mod_built.py` and `plant_record.py`
  (counted by wrapping `subprocess.run`: 32 `git -C rev-parse`, 15 `git rev-parse --git-path`, 1 `ls-tree`,
  1 `merge-base`). The selftest itself starts no subprocess.
- Import: `maturation` 42 ms cumulative, of which `unittest.mock` 36 ms (`python3 -X importtime`).
- `shutil.rmtree` of temp roots: 26 calls, 0.29 s cumulative.

## Findings

No finding in this file meets the method's evidence bar.

- **Wasteful work: none in this file.** Each `hold_of` call builds one temp root and calls `evaluate` once;
  each of the 17 calls checks a different case. The 49 git starts are the cost of the code under test
  (`maturation.evaluate`, which has its own whole read in the December 12 standard scan), not of this
  selftest. The temp roots are not git repositories, so these calls fail fast; a fix belongs in
  `maturation.py`/`mod_built.py` and would change what the gate reads. Listed, not fixed.
- **Polish (not significant).** `t_the_fold_runs_only_when_an_item_could_end_by_it` rebuilds the 6-event
  `verified` list that `t_closed_or_dropped_items_do_not_hold` also builds (same events, two copies in source).
  It costs microseconds; it is a duplicate fixture, not two deciders of one fact.
- **Unbounded growth: none.** All writes go under one `tempfile.mkdtemp` root that `main` removes in `finally`.
- **Dead code: none.** All seven `t_*` functions are in `main`'s list; `check`, `put`, `lines`, `ev`, `make`
  and `hold_of` each have call sites in the file.
- **Two deciders: none.** The file decides nothing; it reads `evaluate` and `ledger_ended`.
- **Stale requirement: none found.** The legacy head file case (`ledger/events.jsonl`) is still live: that file
  exists at 3,889,473 bytes, 10,890 lines, and the fold reads it.

## Tests before and after

No code changed. `python3 src/RimMandrake/rimflow/selftest_maturation_road_back_hold.py`: PASS (0 failed), 25 checks.

## NOT READ

`maturation.evaluate`, `ledger_ended`, `mod_built.py` and `plant_record.py` were not reread here; their git
subprocess count is reported only as this selftest's measured cost. The landing's real selection of this test
(how often `./publish` runs it) was not measured: COULD NOT LOOK at landing history from this clone in this read.
