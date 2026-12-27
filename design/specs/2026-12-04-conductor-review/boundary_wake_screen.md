# Boundary: the Conductor's wake screen and small judgment records, Design Version 0.1.0

Item RIMMANDRAKE_BUILD_CONDUCTOR_REBUILD_STEPS_THREE_TO_SEVEN_AND_SOFT_RESTART, step 5 of `summary_and_plan.md`. His
card answer of about 9:17 AM PST 2026-12-04: "Small records during the work", with a wake screen made by a program.

Code: `src/RimMandrake/rimflow/conductor_record.py` and `src/RimMandrake/rimflow/wake_screen.py` (all of each), and
`_wake_records` in `src/RimMandrake/rimflow/seat_restart.py` (the records in the compact wake). The
block engine keeps its promises on `design/specs/2026-11-23-wake-carries-result/boundary.md`.

## ACCEPTS

- **a-record.** `conductor_record.py add --decision --reason [--not-read] [--next] [--item]`. The records file is
  `RM_CONDUCTOR_RECORDS`, else `<agent storage root>/rimmandrake/conductor/records.jsonl`.
- **a-ledger.** The shards `BENCH.jsonl` and `OWNER.jsonl` of this clone's ledger (`RM_CONDUCTOR_LEDGER_DIR`: a
  selftest's own folder).
- **a-source.** A function with no argument that returns text, a list of lines, an empty answer or None: records, owed
  (`rimflow queue CONDUCTOR --owed`), incidents (`incident.py` told.jsonl), runs (`now.live_runs`), locks, accounts,
  pipe (`run_end_wake.default_readers`), answer (`answer_first.report()`, today's line).
- **the-door.** `owner_door.unread_with_torn()`, read only.

## DOES NOT SURVIVE (not promised)

- **his-messages-typed-in-the-old-window.** The typed messages stay in `seat_restart.py wake`, which the wake prompt runs first. The
  screen does not copy them.
- **a-program-note-that-looks-like-a-decision.** A program that writes on the Conductor's shard with no role_unit is
  told apart only by its reason (`MACHINE_WHY`: detached_helper.py's clone return and launch notes, the findings
  judge). A new program reason that is not on that list shows among the records until it is added.
- **two-writers-at-one-instant.** Two records appended at one instant can interleave on a disk that does not keep
  small appends whole. A torn line is counted and named, never guessed at.

## PROMISES (each one is owed a check of the same name)

- **record-takes-the-clock-time.** A record holds the decision, the reason, the not-read part, the next act and the time of the command's clock, in Pacific.
- **record-refuses-without-decision-or-reason.** A record with no decision or no reason is refused and writes nothing.
- **long-field-is-kept-whole-and-cut-where-shown.** The store keeps a field whole. The list shows the first `FIELD_N`
  characters of a longer field and names the command that prints it whole (`conductor_record.py list -n <N> --full`).
- **ledger-decisions-are-records.** Part 5 of RIMMANDRAKE_FINISH_CONDUCTOR_REBUILD_MISSING_PARTS_CARD_FREEZE_DIGEST_QUIET
  (on 2026-12-05 the window wrote no record: the record command was written only in the instructions that a window reads at a restart). Each decision of the Conductor window that reaches the ledger is a record with no hand step: an event with
  no role_unit on the BENCH shard, or on the OWNER shard with ranBy BENCH, that carries a reason or his words. The `[ledger]` record is shown with its reason and his words, marked `[ledger]`, merged with the hand records newest first. A launched run's
  event, a lease, claim, start, seat or release event, a program's note and a bad line are not records. A ledger
  folder that cannot be read says COULD NOT LOOK beside the hand records. A call that names its own records file
  reads no ledger unless asked.
- **newest-first-counts-older-and-torn.** The screen shows the five newest records, newest first, counts the older
  ones with the command that lists them, and names a torn line.
- **screen-size-holds-however-much-a-source-says.** The block of source lines below the owner-door words is at most `SCREEN_LINES` lines of at most `LINE_N`
  characters. Each cut source names the command that prints it whole.
- **four-answers.** A source that raises reads `COULD NOT LOOK (<cause>)`; None reads `COULD NOT LOOK (it returned no
  reading)`; an empty source reads `none (looked)`; an answer is shown.
- **compact-wake-carries-the-newest-records.** The compact wake is `seat_restart.py wake --seat CONDUCTOR`. The prompt of every
  fresh window runs the compact wake. The compact wake shows the five newest records after his words and before the owed counts. Each record is cut at `WAKE_RECORD_N` with the command that prints it whole, and the command of the whole wake screen, inside
  `WAKE_BYTES`. `seat_restart.py wake --full` prints the same block of records. No record reads `none (looked)`.
- **solo-reads-the-runs-needs.** The screen lines marked `solo` report the runs of HanSolo, the builder of the mods. The `solo` source reads only
  the run folders under `~/hansolo/runs`. The `solo` lines show the line of `~/hansolo/harness/next_step.py`. The
  `solo` lines name the runs that write now, and the DONE and STOP files of the last day. A run that waited over half of its
  last hour is named with what it waited for, from its `metrics/waiting.json` of the last 30 minutes. A long wait on a held game that `job_watch.py` told nobody is
  shown with its game days and its last sign of work, from the watcher's look of the last 30 minutes. The `solo` lines also name
  the walk requests and the questions for the user. No runs folder reads `COULD NOT LOOK`.
- **solo-unreadable-entry-never-hides-the-other-runs.** The time of a run folder's entry is the entry's own time, so a
  link with no target reads like any entry. A run folder that cannot be read has its own `run <name>: COULD NOT LOOK`
  line. That line follows the other `solo` lines. Every other run is still shown.
- **door-words-are-whole.** The screen shows the unread words of the user from the owner door (`owner_door.py`)
  byte for byte, never cut. No unread word says so. An owner door that cannot be read says `COULD NOT LOOK`.

## LIMITS

- `SCREEN_LINES` (the sum of the per-source counts in `CAPS`, plus the header) and `LINE_N` 200: the size of one
  screen, the page's own requirement ("It is one screen"). A cut ends no work: it names the command that prints all.
- `WAKE_RECORD_N` 400 per record line in the compact wake: the compact wake's byte budget (`WAKE_BYTES`). The cut says so.
- `LEDGER_TAIL` 1 MiB read from the end of each shard: a cut of what is read, not a limit that ends work. The five
  newest decisions are in it.
- `FIELD_N` 600 per record field where it is shown: the list stays small for the window's context. The store has no cut:
  a cut at write lost a window's next-steps list on 2026-12-12.
- `DEADLINE_S` 45 s: a hang guard, as `now.py`. Danger: a hung source holds the wake.

## LIFE CYCLES

- **during the work:** a ledger act of the window (a filing, a close, a note, his words) is a record already; a
  decision that no ledger act holds → `conductor_record.py add ...` (about a second) → one line in the records file.
- **a wake:** `seat_restart.py wake --seat CONDUCTOR` (his window messages) → `wake_screen.py` → the unread words from the owner door, then one line or more
  for each source.
