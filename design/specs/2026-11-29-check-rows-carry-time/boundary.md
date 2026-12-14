# BOUNDARY: each in-game check row carries the time it was written (maturation.py `record_visit_row`, the `visit-row` command, `ingame_brief_text`, `share_lines`, `record_early_row`; testq/visit_rows.py `write`), Design Version 0.1.0

Code: `src/RimMandrake/rimflow/maturation.py`, `src/RimMandrake/Utils/testq/visit_rows.py`. Tests of the same names:
`src/RimMandrake/rimflow/selftest_check_rows_carry_time.py`. Item:
`RIMMANDRAKE_STAMP_CHECK_ROWS_WITH_TIME_STALL_READ_LIVE`.

The failure (week of 2026-11-22): FlowWorks visit 14 sat 25 h with no driver while the tick read live, and no alarm
rang. After the fact, the stall could not be told from a working visit: FlowWorks 560 of 650 rows, ExplosiveKnockback
248 of 254 and GimmeSomeSlack 1,885 of 2,287 rows had no readable time
(`design/specs/2026-11-29-one-week-of-mods/one_page.md` §5, trial A).

The question: when an in-game check row is written, does the row say when?

## ACCEPTS (the only inputs these parts are built for)

- **a-driver-row.** One run of a Stage 6 driver or a share run, given to `maturation.py visit-row <Mod> --visit N --row
  <JSON or a file> [--identity <the line build_match.py identity prints>]`. The row has `test` and `verdict`; the other
  fields are the row form of the visit brief.
- **a-lane-row.** The rows `testq/visit_rows.py rows_of` makes from a finished job of the SteveDesktop test lane.
- **an-early-row.** One run given to `maturation.py live-row` (page `design/specs/2026-11-24-live-checks-in-builder-run/boundary.md`).

## DOES NOT SURVIVE (not handled)

- **a-hand-appended-row.** A driver that appends to `rows.jsonl` with its own script, past `visit-row`, writes the time
  only if its script does. The brief names `visit-row`; nothing refuses the other path.
- **an-old-row.** Rows written before this page keep no time. They are not backfilled (the item says so).

## UNCHANGED

- Which rows count (the build match, `live_kinds.later`, `carried_rows`) reads no time. A stamp moves no verdict.
- `visit_rows.write` still writes a row of the same (job, test) once.

## PROMISES (each one is owed a test of the same name)

- **a-driver-row-carries-its-time.** `visit-row` appends the row to `version/in_game/visit_<N>/rows.jsonl` with `at`:
  the ISO time it was written, unless the row already holds a readable `at`. It also stamps `by`.
- **a-driver-row-names-an-open-visit.** `visit-row` refuses a visit number that the stage record has not opened, a row
  with no `test` or no `verdict`, and a row that is not one JSON object. A refused row writes nothing; the refusal names
  what is missing.
- **a-lane-row-carries-its-time.** Each new row that `visit_rows.write` appends holds `at`, the ISO time it was written.
- **an-early-row-carries-its-time.** Each row that `live-row` writes holds `at`.
- **a-could-not-look-row-names-its-cause.** `visit-row` and `live-row` (`maturation.no_look_cause`) write a COULD NOT
  LOOK row (its outcome, or with no outcome its verdict COULD NOT LOOK or UNMEASURED) only with its cause in `detail`, the
  one field a reader reads: an empty `detail` takes the first of reading, error, why, observed, note, spoiled_by and
  unrepaired that holds text, as "<field>: <text>"; a row with none is refused and writes nothing. Measured 2026-12-13:
  67 of 496 COULD NOT LOOK rows had an empty `detail`; 60 held their cause in another field and 7 in none.
- **the-briefs-name-the-writer-that-stamps.** The visit brief (`ingame_brief_text`) and the share brief
  (`share_lines`) tell the driver to write each row with `maturation.py visit-row`, which stamps its time.

Later lists beside this page: `polish.md`.
