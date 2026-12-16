# Whole waste read: selftest_maturation_dispatch_reads.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 327.
Read all 127 lines at origin/main `77452f262a11e1a09582ccf7668de8ab7e8d3775` on 2026-12-16 (Work Desktop,
macOS). Source SHA256: `426419015e3ddb1c9abecdc6a8c416e66ff330900bb302752caba718b664c60e`. Newest commit
touching the file: `f7401b8d8782d2c14b17edf2f2354f0b42020118`. No earlier reads/ report covered this file.

## Recurring caller

The light pass named "pipeline test run at the publish door". Confirmed:
`src/RimMandrake/Utils/pipeline_tests.d/tests/rimflow.selftest_maturation_dispatch_reads.py.json` lists it
(`"seconds": 0.2`), so `land_door.py` runs it at `./publish` when a change touches its declared reads
(`maturation_dispatch.py`). No timer, service or hook runs it. `boundary_check.py` reads it by `ast.parse`
only (no import, no run). Other hits are records (`door_tests.json`, `tests.tsv`, `queue.json`, sibling
reports, standard-scan findings), not callers.

## Measurements

- Whole run, 3 times (`/usr/bin/time -p`): real 0.44 s, 0.31 s, 0.25 s; all `PASS`, rc 0.
- `import maturation_dispatch` alone (12,144 lines): real 0.12 s; `-X importtime` cumulative 100.6 ms.
  This is most of the run and is the cost of the module under test, not of this file.
- `--only t_clone_age_counts_from_heads_last_move`: 0.43 s; the other tests alone: 0.14 s. That test starts
  5 `git` processes per run (init, commit, update-ref, and two `merge-base` calls through `clone_head`,
  one against a missing repo). Each is needed to prove the could-not-look and can-see readings of
  `clone_head`; a fake would no longer test the git probe.
- Whole-store reads: 0. The file writes only under its own `tempfile.mkdtemp` folder and removes it.

## Findings

- **Wall clock at the door: not significant, listed.** About 0.3 s per touched landing, against a door
  budget of 0.2 s in the manifest (the measured run is over the manifest figure by about 0.1 s on this
  machine; `door_tests.json` records 48.7 for a different unit and machine). No fix: the time is the
  import of the module under test and the real-git probe.
- **Repeated work across files, polish.** `check()` and `write()` repeat verbatim in six sibling
  `selftest_*_reads.py` files (already named by
  `infrastructure/agents/outside_review/bridge_code_review_2026-12-13/fable/tables/py_identical_functions.csv`
  and the read of `selftest_maturation_reads.py`). Not touched: a shared helper adds an import for 12 lines.
- **Dead code: none.** Every name (`HERE`, `TMP`, `FAILS`, `check`, `write`, `raises`, the four `t_*` tests,
  `main`, `MD`) is read. `import subprocess` sits inside one test (polish only).
- **Growth with no bound: none.** `FAILS` is per run; the temp folder is removed at the end of `main`.
- **Two deciders of one fact / requirement gone: none.** Each test maps to one promise of
  `design/specs/2026-11-19-maturation-dispatch-reads/boundary.md`, and every function it calls
  (`read_state`, `_ts`, `arrivals`, `end_ledger_runs`, `clone_reading`, `clone_head`, `_head_sha`) still
  exists in `maturation_dispatch.py`.

## Tests

- Before: `python3 src/RimMandrake/rimflow/selftest_maturation_dispatch_reads.py` → `PASS
  selftest_maturation_dispatch_reads`, rc 0 (3 runs).
- No code change, so no after-run and no fresh read.

## NOT READ

- `maturation_dispatch.py` beyond the seven functions this test calls.
- The six sibling selftests that share `check`/`write`.
- Linux timings (the door also runs on the seat machines): COULD NOT LOOK from macOS.
