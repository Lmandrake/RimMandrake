# Whole waste read: selftest_conversion_owed.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 246.
Read all 311 lines (15,735 bytes) at origin/main `6992b38c32095fcfb628e5172515a03adbce3957` on
2026-12-16 on the Work Desktop (macOS), by detached waste worker w9. Source SHA256:
`8a2e12976bd1a2a217e19ed76dc69ff60f0d9969fca58aac9d02c39f3a1fda86`.

## Before the read

The file exists. The old record is the flag at `infrastructure/state/code_review/flags/BENCH.jsonl:69`
(2026-11-27): a fresh reader found that `t_real_list_is_readable` passed a hand-made `{mod: Pyrelands}` while the
real `stage.json` names `RimMandrake/Pyrelands`. The current source reads the real `design/concepts/Pyrelands/stage.json`
(lines 178-181) and checks the reading against the real `VERSION.json`, so the flagged hole is closed in the code read
here; this waste read does not clear the flag. No `reads/` report and no clean record after 2026-12-11 covered the file.
The newest commit on the file is `bb47bbfbb7c6a78e569625c15eef19c81a61951f` (2026-12-08).

## Callers

The queue records no timer chain for this file. The callers are:

- `./publish`, through `src/RimMandrake/Utils/pipeline_tests.d/tests/rimflow.selftest_conversion_owed.py.json`
  (budget 0.5 s; no `inputs` glob). This is a landing path.
- The nightly, through the same record.
- `boundary_check.py`, through `src/RimMandrake/Utils/boundary_pages.d/2026-11-21-guiding-principles.boundary.md.json`.
- No Python module imports it (`grep -rln selftest_conversion_owed --include=*.py src`: only the file itself).

## Findings

- **Wall time, none significant.** Three full runs: 0.59 s, 0.54 s, 0.57 s wall at load average 21-27, rc 0 each,
  47 `ok` lines, 0 FAIL. At or near the 0.5 s record budget under heavy load; the time is interpreter start plus the
  `designer_stage` import, not test work.
- **Repeated directory scans, polish (listed, not fixed).** `t_every_engine_row_has_a_reader` calls
  `engine_rows_unread` three times (once on the real list, twice on the planted list at lines 240-241, the second
  only to print the `got` value), and each call runs `read_by_a_concept`, which lists `design/concepts` (51 entries)
  and opens each `stage.json`. Measured: 3 calls, 3.9 ms per `engine_rows_unread` call, so about 4 ms of the run is the
  one redundant call. Not worth the touch.
- **Temp-dir growth: none.** One `mkdtemp` at import, removed in `main`'s `finally` and on the unknown-test exit.
  Measured: 0 `selftest_conversion_owed_*` folders in `$TMPDIR` after three runs. An import without `main` (as in this
  audit's probe) leaves the folder; no caller does that.
- **Live-state writes: none.** Fixtures write only under the temp top; real-repo tests only read
  (`conversion_list.md`, `stage.json`, `VERSION.json`, rule texts).
- **Dead code, two deciders, retired requirement: none found.** All 7 `t_` functions are in `main`'s tuple; every
  helper (`check`, `write`, `concept`, `st`, `packet_text`, `read_by_a_concept`, `engine_rows_unread`) is used.
  `t_rule_texts_corrected` pins phrases in seven rule files; `design/specs/2026-12-01-rule-prose-tests/one_page.md`
  already ruled on its root-prose pins, and the census `design/RimMandrake/rule_enforcement_census_2026-12-14/gpcrs.md`
  (gpcrs-04, gpcrs-12) already lists the missing `inputs` glob, so an edit to only `GUIDING_PRINCIPLES.md` selects no
  run of this test at `./publish`. That is a scoping gap owned by that census, not waste in this file.

## Tests

No code changed, so before and after are the same runs:
`python3 src/RimMandrake/rimflow/selftest_conversion_owed.py` -> `selftest_conversion_owed: PASS`, rc 0, 47 `ok` lines (three runs).

## NOT READ

The module under test (`designer_stage.py`) and the rule texts the test reads were not read; they have their own
queue entries or are outside the code queue. Run time under `./publish` on the Linux seats was not measured
(COULD NOT LOOK from the Mac).
