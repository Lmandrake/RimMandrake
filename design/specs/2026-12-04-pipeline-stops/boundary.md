# Boundary: pipeline stops per mod version, and the Conductor's measures by date range

Code: `src/RimMandrake/rimflow/pipeline_stops.py`, `src/RimMandrake/rimflow/conductor_measure.py`, and the function
`stops_text` with its column in `src/RimMandrake/Utils/maturation_now.py`. Tests: each promise has a test of its name
in `src/RimMandrake/rimflow/selftest_pipeline_stops.py`. Item:
`RIMMANDRAKE_BUILD_CONDUCTOR_REBUILD_STEPS_FOUR_A_SIX_AND_SEVEN` (step 7 of
`design/specs/2026-12-04-conductor-review/summary_and_plan.md`).

The need: the owner agreed (about 6:05 PM PST 2026-12-04) that the test of convergence is the count of pipeline stops
per mod version (`design/specs/2026-12-04-convergence-report/report.md` §What I recommend). A stop is each time the
advancing mod waited on a pipeline fault: a pause by the tick, a refused launch, a false ceiling, a rerun of checks
that no change touched, a hand act. The review's gather scripts
(`design/specs/2026-12-04-conductor-review/packet/gather_scripts.md`) were fixed to one week, so nobody could measure
again.

Offline simulation: no. Neither part is a state machine. Each reads a record or a log and counts.

## What exists

- **The stop record.** `design/concepts/<Mod>/version/pipeline_stops.json`: `mod`, `version`, `from` (the lock),
  `counted_to`, `how`, and `stops`: one row per stop with `at`, `kind`, `class` (`pipeline` or `unclassed`), `what`
  and `source` (an item id, a log line, or a row of a page). A row of class `unclassed` is a wait whose cause (mod,
  game or pipeline) the record does not say. It is listed, not counted.
- **`pipeline_stops.py count <Mod>`** prints the count and each row with its source.
- **The Maturation page** shows the count beside the mod's version on its pipeline row (`maturation_now.py`).
- **`conductor_measure.py kinds|needs|windows --since D --until D`** takes the review's measures over any range:
  Conductor log entries by kind (the review's `logparse2.py`), NEEDS CONDUCTOR lines by cause with unique items, and
  the Conductor windows (the review's `extract.py` and `win_summary.py`): count, those that reached the 400,000-token
  line, median life, inputs that he did not send against his messages, launch commands typed.

## ACCEPTS

- **a-stop-record.** A JSON object as above, written by a run that reads the ledger and the Conductor log. Rows are
  written by hand or by an agent; no program writes the record yet.
- **the-conductor-log.** `D:\ClaudeWork\rimmandrake\conductor\log.md` (or `RM_CONDUCTOR_LOG`, or `--log`): entries
  that start in one of the six forms of `FORMS`; every other line continues the entry above it.
- **the-window-transcripts.** `~/.claude/projects/-home-mandrake-rm-bench/*.jsonl` (or `--dir`): Claude Code
  transcripts. A transcript of a `claude -p` run (`promptSource` sdk) is not a window.

## DOES NOT SURVIVE (not promised)

- **a-stop-nobody-wrote.** The count reads the record. A stop that nobody wrote in it is not counted. The record of
  Ignition 0.1.0 was read from the ledger, the log and the convergence report's fault table on 2026-12-04.
- **window-figures-against-the-review.** The windows' figures use the reader `_is_human_input` of `seat_restart.py`
  (wake prompts excepted). Over the review's week they read 64 windows and 397 launch commands (the review: 64 and
  396), and 496 inputs as his against the review's hand-checked 430 messages. "Reached the 400,000-token line" is
  read from the transcript, not from the restart record (56 against the review's 54 ended by the line).

- **the-review-parts-a-person-classed.** The review's hand-classed parts are not taken again by a program: the class
  of each of his messages (`classes.py`, the gatherer's own reading), the fault list of Part E, the window quotes of
  Parts B and D, and the tokens before a window's first command and at its first reply. `conductor_measure.py` takes
  the figures that a program can count: log entries, NEEDS CONDUCTOR causes, windows, inputs and launch commands.

## PROMISES (each one is owed a test of the same name)

- **count-reads-the-record.** `reading(root, mod, version)` counts the rows of class `pipeline` and, apart, those of
  class `unclassed`. A mod with no record reads None (UNMEASURED, never 0). A record of another version than the one
  asked reads None. A record that cannot be parsed, or a row with no `source` or with another class, reads
  `could_not_look` with its cause. `count` exits 0, 3 for UNMEASURED and 2 for could not look.
- **the-page-shows-the-count.** The pipeline row of each mod on the Maturation page shows `N stops` (with `+K?` when
  K rows are unclassed) beside its version (a held or off mod rests in a short row that shows what it waits on
  instead); `stops UNMEASURED` with no record or a record of another version; `stops
  COULD NOT LOOK` when the record is bad or the reader raises. Building the page never fails on the record.
- **a-range-takes-the-log-entries-in-it.** `entries(lines, since, until)` keeps the entries with `since <= time <
  until`. A Pacific day as `--until` takes the whole day. A line in none of the forms continues the entry above it.
  A range with no entry reads 0 entries, exit 0; a log that cannot be read exits 2 with its cause.
- **needs-are-counted-by-cause-and-item.** `needs(entries)` counts NEEDS CONDUCTOR lines by cause (the first pattern
  of `CAUSES` that matches; else `other: <source>`), with the unique items of each cause.
- **windows-are-counted-in-the-range.** `windows(dir, since, until)` reads each transcript with a record in the
  range, counts only its records in the range, skips a `claude -p` transcript, counts his inputs apart from all other
  inputs (a wake prompt is not his), and counts launch commands by the review's rule (not `--dry-run`, not `--help`).
  A folder that is absent raises, and the command exits 2.

## LIMITS

None. Each command reads files once and ends.

Later lists beside this page: `polish.md` (none yet).
