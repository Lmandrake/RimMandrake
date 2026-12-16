# Whole waste read: coverage_calibration.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 37.
Read all 587 lines (40,700 bytes) at origin/main `8db6ce42e256d0950716f68268c51fbf8e72a617` on
2026-12-16, about 07:00 PST, by detached waste worker w9 on the Work Desktop (macOS). Source SHA256:
`b4c0903a0c5f38aeaf2718a31d4da2b108094ab9107e18d1729f62d7e39269e6`.

## Before the read

`git pull --rebase origin main` succeeded and the file exists. No report in `reads/` covered it. The newest clean
record is `infrastructure/state/code_review/OUTSIDE_REVIEWER.jsonl:1245` (2026-12-02). The later flag
`infrastructure/state/code_review/flags/BENCH.jsonl:463` (2026-12-06) remains debt: this read neither clears it nor
declares the file CLEAN.

## Callers: the queue's timer chain does not reach this file

The queue lists the chain `rm-clone-return.timer` → `detached_helper.py` → `guiding_prose.py` → `role_models.py` →
this file. The last link is false. `role_models.py:107` names `"coverage_calibration.py"` only inside a calibration
string (`_GATE % "coverage_calibration.py"`) and never imports it. Measured: `python3 -X importtime -c "import role_models"`
shows 0 lines for `coverage_calibration`. A repo-wide grep finds no import outside the two selftests
(`selftest_coverage_calibration.py`, `selftest_judge_card_answers.py`).

The only runtime caller is the `model_check` argv of `infrastructure/state/judge_calibration/coverage_judge.json:427`
(`python3 src/RimMandrake/rimflow/coverage_calibration.py run`). `refusal_contract.calibrate` runs that argv only for a
family named in `--model` (`refusal_contract.py:1043`). A grep of `src/RimMandrake/Utils/systemd`,
`infrastructure/stevedesktop` and `infrastructure/archmagi` finds no `.service`, `.timer` or `.sh` that passes
`calibrate --model`. The file's docstring agrees: "it runs only from `refusal_contract.py calibrate --model coverage_judge`,
never on a schedule." So no timer, landing, launch or store loop reaches it. Under `code_review.md` §Waste and rot
§Where it counts, a waste finding here can be polish only.

## Measurements

- `stage <dir>` (the free part, no model): 0.61 s wall time, 35.2 MB max RSS (`/usr/bin/time -l`). It writes 12 cases.
- `_stage_pyrelands`: 9 `git show` subprocesses, one for each file in `PYRELANDS_FILES`, 0.34 s in total (calls counted
  by wrapping `subprocess.run`). A single `git cat-file --batch` could answer all 9 files with one process. This is polish:
  the path runs by hand only, and the saving is under 0.3 s on a run that pays for 12 or more Opus judges.
- `run`: COULD NOT LOOK. A run starts one Opus judge for each of the 12 cases, plus a reader for each refusal, and so
  spends. Nobody authorised that spend for this read.

## Findings

- **Wasteful work: none significant.** The polish items, all on the manual path:
  - the 9 separate `git show` calls above;
  - `judge` renders the concept entries twice for a case that refuses: once with `CJ.entry_texts(d)` in `_before`
    (line 452), and again with `CJ.entries(d)` for the reader's criterion texts (line 515). This is 2 renderings
    where 1 would do, found by counting in the source;
  - `json.load(open(...))` at line 450 leaves the file handle for the garbage collector to close.
- **Growth with no bound: none.** The file appends to no store. `run` overwrites `$RM_CALIBRATION_RESULTS`, and staging
  writes to a `TemporaryDirectory` that it then removes (the before-tree is `rmtree`d in a `finally` block).
- **Dead code: none found.** A grep finds a reader for every module-level name: `planted` (`selftest_judge_card_answers.py:241`
  and the registry row), `outcome`/`route_of`/`ROUTE`/`stage`/`judge` (the two selftests), `CASE_BUDGET_USD*`/
  `CASE_TIMEOUT_S` (`judge`), and `PYRELANDS_LOOK8_AT` (`_stage_pyrelands`, the registry note). `main`'s `stage` verb
  is documented in the docstring.
- **Two deciders of one fact: listed, not a Problem.** `route_of` (line 354) decides "criteria" by matching
  `("flawed", "unattainable")` on its own. `coverage_judge.py:2294-2299` decides `criteria_suspect` with the same literal.
  The two are meant to agree, since calibration must route as production routes (docstring, owner card 2026-11-16). No
  input was found where they differ. The two rules are not identical, though: production also counts carried gaps
  and contract refusal records. Merging them would change what the calibration check reads, so it is not a small fix.
  The pair is listed for the coverage judge's next extension.
- **A requirement that is gone: none.** `PYRELANDS_LOOK8_AT` pins a historical commit on purpose (a replay case, cited
  in the registry). The Pyrelands hold does not reach it: the case reads git history and writes only to a temp tree.

## Tests

No code changed. Before this read, at `8db6ce42e2`: `python3 src/RimMandrake/rimflow/selftest_coverage_calibration.py`
returned rc 0 and PASS; `python3 src/RimMandrake/rimflow/selftest_judge_card_answers.py` returned rc 0 and
"PASS: 0 failure(s)". There is no after run, because nothing changed. No fresh read is owed.

## NOT READ

- The `run` path's model spend and wall time: COULD NOT LOOK (it spends; it was not run).
- `coverage_judge.py` internals: only the lines cited above were read, to check the shared routing rule.
- Whether the BENCH flag at `flags/BENCH.jsonl:463` is still justified: this was not reviewed.
