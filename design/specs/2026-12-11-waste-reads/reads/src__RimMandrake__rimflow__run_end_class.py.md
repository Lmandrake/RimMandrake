# Whole waste read: run_end_class.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 133.
Read all 212 lines at origin/main `bd34973ccfb83f5f2591659f26c40b59bb90c028` on 2026-12-16 (Work Desktop, macOS, detached worker w3).
Source SHA256: `9f7441cfe8722e8b2d62cf23916bfac8f040448b7c65b2776ed287cd0eabe50d` (unchanged: no fix).

## Before the read

The file existed. No `reads/` report covered it. The newest code-review record of this path is the flag in
`infrastructure/state/code_review/flags/BENCH.jsonl` (2026-12-05, typographic apostrophe); the outside reviewer's
clean records of 2026-12-06 cover the file's pipeline-test manifests, not a waste read. This read neither clears the
flag nor declares the component CLEAN.

## Recurring callers

No timer, loop or launch path calls this module repeatedly. Each caller calls it once for each run end:

- `detached_helper._class_end` (the finish of each detached run) -> `facts_of_finish`, `note_end`.
- `detached_helper` clone return (line ~1650) -> `note_end`.
- `whole_jobs.record_end` (the end of each Codex or Gemini job, skipped when the handoff was `already`) -> `note_end`.
- `run_host._class_relayed` (each relayed SteveDesktop end, inside `relay_ends` on its timer) -> `note_end`, once for
  each new end, not for each timer firing.
- `run_end_class.py report` and `design/specs/2026-12-06-pipeline-integration/measure.py` (`read_run_end`) read the
  side file by hand. They are not on a timer.

## Measurements

These were measured on this Mac with a scripted end of 2,400 characters of last message, 2,000 repeats, and a temporary file:

- `classify`: 211 us for each end. `note_end` (classify, plus one append): 240 us for each end. A row is 185 bytes.
- `report` over 2,000 rows: 10.6 ms.

The cost is a fraction of a millisecond for each run end. `remeasure_week.md` counted 712 ends in its week window,
which is about 0.17 s of work in a week. This is not significant on any path.

## Findings

- **Wasteful work: none.** The regexes are compiled once at import. `classify` runs four searches over the last message
  of one end, once. `note_end` imports `conductor_log_guard` only when no file is given. That is a cached module lookup.
- **Growth with no bound: listed, not fixed.** `run_end_classes.jsonl` is append-only and nothing trims it. The rate is
  about 712 rows a week (`remeasure_week.md` window C). At 185 to about 400 bytes a row, that is about 0.13 to 0.3 MB a
  week. Only `report` and `measure.py` read the whole file, and both are run by hand. The live file is
  `/mnt/d/ClaudeWork/rimmandrake/dispatcher/run_end_classes.jsonl` on Archmagi: COULD NOT LOOK from this Mac (no
  /mnt/d here), so its size is unmeasured. This read invents no age limit: the method forbids one, and the growth
  reaches no recurring path.
- **A requirement that is gone: listed, not fixed (Conductor's decision, not a small fix).** The side file was built
  for "a silent week" (step 4 of `design/specs/2026-12-04-conductor-review/summary_and_plan.md`). That week is complete.
  The Conductor decided on 2026-12-12 (`remeasure_week.md`) to keep both delivery rules and that
  "`run_end_class.py` and `detached_helper.finish` stay as they are". The rows still feed `measure.py` and the
  relayed `end_class` on the record. The module stays by that decision. Its continued writing is a cost of about
  240 us an end, and that is not waste by this method.
- **Dead code: none.** Each top-level name has a caller. `path` and `_success` are used inside the file. `facts_of_finish`,
  `classify`, `note_end`, `report` and `_bound` have callers outside the file or in `main` (`git grep -w`).
- **Two deciders of one fact: none met the bar.** `detached_helper.self_closed` and `classify` both read "ended
  success and closed its own item". `self_closed` decides delivery. `classify` records a class beside the delivery,
  and it reads more words (for the owner, not live). The boundary page wants them separate so that the week could
  compare them. This is by design, not a second decider of one fact.

## Tests

`python3 src/RimMandrake/rimflow/selftest_run_end_class.py`: ALL PASS before. No code changed, so there was no run after.

## Not read

The live side file's size and its daily rate on Archmagi: COULD NOT LOOK (no /mnt/d on macOS). The callers' own cost
around the call was not read here, for example `run_end_wake.report_of` in `_class_end`, which belongs to that file's read.
