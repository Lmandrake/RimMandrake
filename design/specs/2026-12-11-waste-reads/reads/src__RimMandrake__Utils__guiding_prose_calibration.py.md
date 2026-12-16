# Whole waste read: guiding_prose_calibration.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 144.
Read all 118 lines (8,450 bytes) at origin/main `a9b932417069bf265dc71b6a8b7b8008881ce2fd` on
2026-12-16, by detached waste worker w10 on the Work Desktop (macOS). Source SHA256:
`080733818d185be0a1d0b1edc3e4ac0e461fc7c26e7f973d11b987866827c7e1`.

## Before the read

The source matched origin/main; its newest commit is `c50021a29a2e4718c93aeb1a329ba86888b21e01`.
The newest clean record is `infrastructure/state/code_review/OUTSIDE_REVIEWER.jsonl:1398` (2026-12-06,
at the same SHA256), which is before the 2026-12-11 rule date, so this read was owed. No reads/ report
covered the file. Not flagged.

## Callers

- `guiding_prose.py calibrate` (`calibrate()`, line 874) imports this module lazily, inside the function.
- `refusal_contract.py calibrate --model guiding_prose_reader` runs it as the `model_check` of
  `infrastructure/state/judge_calibration/guiding_prose_reader.json` (spends one Opus call per case).
- `selftest_guiding_prose_calibration.py` (offline, scripted `ask`).

The queue's timer chain (`rm-clone-return.timer` -> `detached_helper.py` -> `guiding_prose.py` -> this
file) is a static-import chain only. Measured: `import guiding_prose` leaves `guiding_prose_calibration`
out of `sys.modules`; `detached_helper.py` calls only `before_launch`/`after_launch`; no timer, service or
script in `src/` or `infrastructure/` names `calibrate --model guiding_prose_reader` or
`guiding_prose.py calibrate`. The file runs only on a manual calibration order, so no finding here can be
significant under `code_review.md` §Waste and rot.

## Findings

No significant finding; no fix.

- **Wasteful work:** none found. Each of the 18 cases makes one `read_faults` call (one model call); the
  glossary is read once per run (0.9 ms measured) and sentence splitting of all 18 cases takes 0.6 ms
  (59 sentences). Six worker threads over 18 cases of about 6 s each; nothing repeats.
- **Growth with no bound:** none. `$RM_CALIBRATION_RESULTS` is overwritten whole per run (18 rows at most).
- **Dead code:** none. `_dropped` from `read_faults` is unused by design (a planted case judges faults
  kept, not dropped); one tuple unpack, no work.
- **Two deciders of one fact:** none. `names()` is the one whole-word matcher; the pass/refuse verdict
  over the rows is decided once, by `refusal_contract.judge_cases`, not here (`main` returns 0 always,
  correctly leaving the verdict to the caller).
- **A requirement that is gone:** none. The brief, glossary and registry row this file reads all exist.

## Tests

`python3 src/RimMandrake/Utils/selftest_guiding_prose_calibration.py`: `PASS: 0 failure(s)`, 0.12 s.
No code changed, so no after-run and no fresh read.

## NOT READ

The real model calibration (`refusal_contract.py calibrate --model guiding_prose_reader`) was not run: it
spends 18 Opus calls and measures judgment quality, not waste. `guiding_prose.read_faults` and the reader
brief were not re-read; they belong to their own queue positions.
