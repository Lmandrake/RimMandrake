# Boundary: the Conductor's wake screen and small judgment records, Design Version 0.1.0

Item RIMMANDRAKE_BUILD_CONDUCTOR_REBUILD_STEPS_THREE_TO_SEVEN_AND_SOFT_RESTART, step 5 of `summary_and_plan.md`. His
card answer of about 9:17 AM PST 2026-12-04: "Small records during the work", with a wake screen made by a program.

Code: `src/RimMandrake/rimflow/conductor_record.py` and `src/RimMandrake/rimflow/wake_screen.py` (all of each), and
`_wake_records` in `src/RimMandrake/rimflow/seat_restart.py` (the records in the compact wake). The
block engine keeps its promises on `design/specs/2026-11-23-wake-carries-result/boundary.md`.

## ACCEPTS

- **a-record.** `conductor_record.py add --decision --reason [--not-read] [--next] [--item]`. The records file is
  `RM_CONDUCTOR_RECORDS`, else `<agent storage root>/rimmandrake/conductor/records.jsonl`.
- **a-source.** A function with no argument that returns text, a list of lines, an empty answer or None: records, owed
  (`rimflow queue CONDUCTOR --owed`), incidents (`incident.py` told.jsonl), runs (`now.live_runs`), locks, accounts,
  pipe (`run_end_wake.default_readers`), answer (`answer_first.report()`, today's line).
- **the-door.** `owner_door.unread_with_torn()`, read only.

## DOES NOT SURVIVE (not promised)

- **his-messages-typed-in-the-old-window.** They stay in `seat_restart.py wake`, which the wake prompt runs first. The
  screen does not copy them.
- **two-writers-at-one-instant.** Two records appended at one instant can interleave on a disk that does not keep
  small appends whole. A torn line is counted and named, never guessed at.

## PROMISES (each one is owed a check of the same name)

- **record-takes-the-clock-time.** A record holds the four parts and the time of the command's clock, in Pacific.
- **record-refuses-without-decision-or-reason.** A record with no decision or no reason is refused and writes nothing.
- **long-field-is-cut-and-says-so.** A field over `FIELD_N` is cut, and the cut says so in the record.
- **newest-first-counts-older-and-torn.** The screen shows the five newest records, newest first, counts the older
  ones with the command that lists them, and names a torn line.
- **screen-size-holds-however-much-a-source-says.** The state block is at most `SCREEN_LINES` lines of at most `LINE_N`
  characters. Each cut source names the command that prints it whole.
- **four-answers.** A source that raises reads `COULD NOT LOOK (<cause>)`; None reads `COULD NOT LOOK (it returned no
  reading)`; an empty source reads `none (looked)`; an answer is shown.
- **compact-wake-carries-the-newest-records.** The compact wake (`seat_restart.py wake --seat CONDUCTOR`, which the
  prompt of every fresh window runs) shows the five newest records after his words and before the owed counts, each
  cut at `WAKE_RECORD_N` with the command that prints it whole, and the command of the whole wake screen, inside
  `WAKE_BYTES`. No record reads `none (looked)`.
- **door-words-are-whole.** His unread door words are shown byte for byte, never cut. None unread says so. A door that
  cannot be read says `COULD NOT LOOK`.

## LIMITS

- `SCREEN_LINES` (the sum of the per-source counts in `CAPS`, plus the header) and `LINE_N` 200: the size of one
  screen, the page's own requirement ("It is one screen"). A cut ends no work: it names the command that prints all.
- `WAKE_RECORD_N` 400 per record line in the compact wake: the compact wake's byte budget (`WAKE_BYTES`). The cut says so.
- `FIELD_N` 600 per record field: a record is small by design. The cut says so.
- `DEADLINE_S` 45 s: a hang guard, as `now.py`. Danger: a hung source holds the wake.

## LIFE CYCLES

- **during the work:** a decision → `conductor_record.py add ...` (about a second) → one line in the records file.
- **a wake:** `seat_restart.py wake --seat CONDUCTOR` (his window messages) → `wake_screen.py` → door words, then the
  state block.
