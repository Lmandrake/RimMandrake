# BOUNDARY: the judge calibration registry, one file per family, free rows generated where read

Code: the calibration part of `src/RimMandrake/rimflow/refusal_contract.py` (`load_calibration`, `status`,
`free_status`, `free_key`, `run_check`, `calibrate`). Tests: `src/RimMandrake/rimflow/selftest_judge_calibration.py`
(one `t_` test per promise, with the promise's name) and `src/RimMandrake/rimflow/selftest_calibration_rows_current.py`
(the production free families at the door). Item: RIMMANDRAKE_STOP_COMMITTING_GENERATED_JUDGE_CALIBRATION_FILE.

The reason: the single file `infrastructure/state/judge_calibration.json` held the generated rows of the two free
families. Every edit of `maturation.py` or `evidence_gate.py` had to rerun `calibrate` and commit the file. Measured:
179 commits of the file in 14 days (`maturation_advance` changed in 132, `evidence_gate` in 104), 21 conflicts and
19 red stale-file checks in 7 days (`design/specs/2026-11-29-one-control-store/census.md` tables 2 and 4).

Offline simulation: no. The registry is a small deterministic reader. The tests run the real code on a temp folder.

## ACCEPTS

- A registry folder (`infrastructure/state/judge_calibration/`, or a folder that `RM_JUDGE_CALIBRATION` names). Each
  `<family>.json` file holds one row. A file name that starts with `_` or `.` is not a family.
- A single JSON file `{"families": {...}}` that `RM_JUDGE_CALIBRATION` names (the tests' form). It keeps recorded
  statuses, and `calibrate` writes it back whole, as before.
- A free check that writes its case results to `$RM_CALIBRATION_RESULTS` (`judge_cases`).

## DOES NOT SURVIVE

- A free check whose result depends on a file that is neither in its brief nor named in its command. The cache key
  does not see that file, so a cached status can outlive a change to it. `selftest_calibration_rows_current.py` runs
  each production free check with no cache at every door run that touches the brief.
- Two processes that miss the cache at the same time. Both run the check (about 1 s each), and the last write wins.
  Both write the same result.

## PROMISES

- **the-committed-registry-is-one-file-per-family.** The registry in git is the folder. Each model_check family's
  file holds its brief, hash, status and seed cases: the record of a paid run. Each free_check family's file holds
  its definition only, never `status`, `hash`, `last_run`, `was` or `reset_at`. The single file
  `infrastructure/state/judge_calibration.json` is not in git, and `.gitignore` names it.
- **a-free-family-is-generated-where-read.** `status()` of a free family with no recorded status runs its free check
  and judges the results by the row (`judge_cases`). The result is cached under the refusal store, keyed by the hash
  of the brief, the bytes of each file that the check command names, and the row's judging fields. A second read at
  the same key runs nothing. An edit of the brief or of the check runs the check again. A model family keeps its
  recorded status across a brief edit (`stale` reads True), else UNTESTED when unrecorded.
- **calibrate-writes-no-generated-row.** `calibrate` on a folder runs each free check fresh and shows its status, but
  writes no free family's file. It writes a model family's file only when that row changed (a run that gave a verdict, or a `--model` run;
  an edited brief resets nothing, `design/specs/2026-12-07-keep-judge-authority/boundary.md`). `calibrate --no-run` writes nothing.
- **a-free-check-never-runs-inside-itself.** A free check's process carries its family in `RM_CALIBRATION_GENERATING`.
  Inside that process, a cache miss for that family reads UNTESTED and runs nothing, so a check that reads its own
  family's status cannot fork without end.

## LIMITS

- A free check's deadline is the row's `timeout_s`, default 600 s. It guards against a hung check process. The longest
  measured run is about 1 s (2026-11-30, load 13).
