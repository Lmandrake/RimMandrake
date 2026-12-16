# Whole waste read: selftest_scene_mutants.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 236.
Read all 322 lines (17,543 bytes) at origin/main `9c472b7f3e2d754a85f46e14b77b29773ea79f7e` on 2026-12-16.
Source SHA256: `11cf0b93ffb6521d0afa9c664d2b625602512c2c667380d643e6d045b2a5b402` (newest source commit
`1fade91ea3f19e4493e0b44ea689df22fe445372`). The newest clean record is
`infrastructure/state/code_review/OUTSIDE_REVIEWER.jsonl:1460`, dated 2026-12-05 with the same SHA256, so it predates
the rule date. No later `reads/` report covered this file. The reports for `scene_mutants.py`, `scene_judge.py` and
`scene_compare.py` only cite its run result.

## Callers

- `./publish` and stage pipeline tests, through `src/RimMandrake/Utils/pipeline_tests.d/tests/Utils.selftest_scene_mutants.py.json`.
  The test runs only when its declared inputs change: `scene_mutants.py`, `scene_compare.py`, `rimflow/scene_verdicts.py` and
  `design/specs/2026-11-23-bridge-v2/boundary.md`. Its recorded budget is 0.3 s.
- No timer, service or import reaches it. A grep of `src` and `infrastructure` for the basename found only
  `scene_mutants.py` (a docstring mention), the two `pipeline_tests.d` records and the file itself.

## Measurements

- Wall time of three runs on the Work Desktop (macOS), `/usr/bin/time -p`: 0.81 s, 0.55 s, 0.16 s. The first two runs
  were cold. In each run rc=0 and 17 of 17 checks passed.
- cProfile of one whole run: 103,926 function calls in 0.087 s. 0.075 s of that is imports; `unittest.mock` costs
  48 ms cumulative (`-X importtime`). `t_a_kept_run_is_read_from_the_judge_verdict` takes 0.051 s, most of it that import.
- Live state: `git status --short` was empty after the runs. All writes go to `tempfile.TemporaryDirectory`.
  `run_live` is driven with `draw` patched to a live mutant and `accept` aborting. So the one `record(REPO, …)`
  branch (compiled mutants) is never reached, and the repo's verdict ledger is not written.

## Findings

- **Wasteful work:** none significant. The checks build small in-memory fixtures. No store is read twice and no
  subprocess starts per item. The 48 ms `unittest.mock` import paid at a landing is below the file's 0.3 s budget.
  Polish at most; not fixed.
- **Growth with no bound:** none. Nothing is appended outside temporary directories.
- **Dead code:** none. All 17 `t_*` functions are in `CHECKS`, and `names`, `good_list`, `trace`, `side` and `red` each
  have callers in the file.
- **Two deciders of one fact:** none. The test asserts against `scene_mutants` and `scene_verdicts` and recomputes no verdict itself.
- **A requirement that is gone:** none found. The schema `scene_trace_v1` and the boundary page
  `design/specs/2026-11-23-bridge-v2/boundary.md` are both current.

No code changed. Tests before = after: `python3 src/RimMandrake/Utils/selftest_scene_mutants.py`, 17 of 17.

## NOT READ

- `scene_mutants.py`, `scene_verdicts.py`, `scene_judge.py` and `scene.py`: these modules were read only where the test calls them (`run_live`, `_side`).
  `scene_mutants.py` has its own report.
- How often `./publish` actually runs this test (that is, how often its inputs change) was not measured.
- Linux seat timing (the publish hosts) was not measured. Only the macOS Work Desktop was.
