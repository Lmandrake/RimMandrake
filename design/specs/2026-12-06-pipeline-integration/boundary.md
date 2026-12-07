# Boundary: the hand-off record, its journal and its router

Code: `src/RimMandrake/rimflow/handoff_record.py` and its table `src/RimMandrake/rimflow/handoff_routes.json`. Tests: each
promise has a test of its name in `src/RimMandrake/rimflow/selftest_handoff_record.py`; the replay promise is the
command `handoff_record.py replay --check`. Design: `design.md` beside this page (Design Version 0.1.0, locked
2026-12-07). Item `RIMMANDRAKE_BUILD_HANDOFF_FORM_ONE_WRITER_ONE_TABLE`.

The failure it repairs: the programs of the pipeline write their results as free text to the Conductor's log, and no
program reads them, so tickets wait for a hand (`measurement.md`: 982 asking lines in two weeks; medians of 200 h and
more for four kinds) [measured].

Offline simulation: yes (`design.md` §8). The replay runs the real `write` and `route` over the two measured weeks.

## ACCEPTS (the only inputs this is built for)

- **a-record-from-a-listed-writer.** A record whose `writer` is in the writer list of the table and whose `kind` is in
  its kind list, with an `outcome` of the form, and a `ticket` or an `about` (`design.md` §3).
- **a-journal-of-its-own-events.** A journal that only this program wrote: one JSON event per line (`record`, `repeat`,
  `settle`), or no journal yet.
- **the-table-in-the-repo.** `handoff_routes.json` as it is committed: `reasons`, `kinds`, `writers` (each `shadow` or
  `live`), `receivers`, `rows`, `inbox_limit_h`, `conductor_reads_journal`.
- **the-measured-period.** For `replay`: the Conductor log, the ledger and the incident store of Archmagi, read with
  the rules of `measure.py`. For `census`: the Conductor log of the last days.

## DOES NOT SURVIVE (not promised)

- **a-stale-closed-snapshot.** A record copied from SteveDesktop after a delay, about a ticket that was closed when the
  record was written and reopened before the copy, goes to `nobody` (Codex finding F2: two events in the copy delay).
- **a-hand-edited-journal.** A journal line that does not parse is read as COULD NOT LOOK (exit 3); the program does not
  repair it.
- **a-lock-on-a-filesystem-without-flock.** The journal lock is `fcntl.flock` on `handoffs.jsonl.lock`. Two machines
  that write one journal over a share are not serialised; SteveDesktop writes its record into its run record instead
  (`design.md` §7).
- **an-old-line-that-names-no-subject.** In `replay`, an old line with no item, incident, seat, mod or clone gets the
  subject `run:<writer>`, so its lines of one kind fold into one case while it is unsettled.

## LIMITS

- **inbox_limit_h (24 h).** Danger: a record stays forever in the inbox of a program that has stopped. Evidence:
  tickets waited 200 h and more at the median with no program reading them (`measurement.md`, the twenty kinds, rows 1,
  2, 4, 5) [measured]. 24 h until the receivers' longest tick or run is measured; then 10 times that. A row whose act is
  a wait (`limit_h: null`) has no limit.

## LIFE CYCLES (a record)

- written (`record`) → repeated (`repeat`, any number of times, while unsettled) → settled (`settle`, once).
- written → late (past its limit, unsettled): it stays in its own inbox, and the Conductor's inbox holds one entry for
  its receiver. A late record is settled like any other.
- A `ticket closed` result settles earlier pending close refusals for the same ticket (close hand-off boundary).
- A settled record never changes again. A later write of the same case is a new record with a new key.

## PROMISES (each one is owed a test of the same name)

- **a-missing-field-is-repaired-or-refused-by-name.** `write` repairs what a program can (a missing `ticket_state` is read
  from the ledger; a bad `at` becomes the time of writing; a `to`, `try` or `repeats` from the writer is ignored) and
  refuses the rest with the field's name and what it takes: a missing writer, kind or outcome, a `failed` or `refused`
  record with no reason, an unknown reason, neither ticket nor about. An alarm with no reason is written with `-`.
- **a-closed-ticket-routes-to-nobody.** A record whose `ticket_state` is closed goes to `nobody`, unless its `about` is
  a `clone:` or a `branch:`.
- **a-repeat-of-an-unsettled-record-adds-to-repeats.** A record with the subject, kind and reason of an unsettled record
  adds one to its `repeats`, writes no new record, and its newer evidence and act replace the old ones.
- **two-subjects-are-two-cases.** Two records of one ticket with two different `about` values are two records.
- **a-record-after-a-settled-one-gets-the-next-try.** After a record is settled, the next record of the same subject and
  reason has the next `try`, and the rows by try route it (work run, consult run, Test Pilot).
- **try-starts-again-after-a-close.** After a `done` record (or a record on a closed ticket), `try` counts from 1.
- **two-reports-of-one-run-are-one-try.** Two records whose evidence names the same `run:<unit>` have the same `try`.
- **a-key-is-unique-and-settle-takes-only-a-key.** Each record has its own key; settling an old record does not settle a
  newer one of the same case; `settle` refuses a case where a key is due.
- **only-the-receiver-or-the-conductor-settles.** `settle` by another program is refused, with the receiver named.
  The clone return step can also settle its own failure once it gives the clone back. See `clone-return/boundary.md`.
- **a-narrow-row-comes-before-its-general-row.** No row is reached after a row that matches every record it matches.
- **every-reason-in-the-list-has-a-row.** Each reason of the reason list is routed by a row, not as a gap.
- **the-table-is-whole.** Row ids are unique; each row's receiver, kinds, reasons and writers are in their lists; each
  writer is `shadow` or `live`.
- **each-example-of-section-3-routes-as-written.** Each of the twenty examples of `design.md` §3 routes to the receiver
  that the page names; a third kept-clone try goes to Operations; an Operations refusal goes to the Conductor.
- **a-shadow-writer-delivers-nothing.** `inbox` holds only the records of live writers.
- **a-late-record-gives-one-conductor-entry-per-receiver.** Records past their limit stay in their own inbox, marked
  late; the Conductor's inbox holds one entry for each late receiver with the count; a record whose row has no limit is
  never late; nothing is late before its limit.
- **the-bridge-writes-a-conductor-line.** A new record to the Conductor from a live writer with no old line is written as
  one line to the Conductor log while `conductor_reads_journal` is false; a shadow writer's record is not.
- **a-test-never-writes-the-live-journal.** A test process that names the live journal is refused (`test_process.py`).
- **a-line-that-does-not-parse-is-could-not-look.** A journal line that does not parse raises COULD NOT LOOK; an absent
  journal reads as empty.
- **the-census-reads-each-writer.** `census` reads `none`, `old`, `partial`, `both`, `cutover` or `form` for each writer,
  matching old lines to the text of records and of their repeats.
- **the-replay-checks-hold.** `handoff_record.py replay --check` exits 0 only when the replay checks of `design.md` §5
  hold (tested by the command itself, ticket `RIMMANDRAKE_REPLAY_MEASURED_TWO_WEEKS_THROUGH_HANDOFF_ROUTER`).
- **shadow-write-records-or-skips-safely.** `shadow_write` normalises epoch/ISO times, falls back to `about` when a
  named ticket is absent from the ledger, skips silently when a test points at the real journal, and never raises to
  break its caller.

The kept-clone return lifecycle has its own page at `clone-return/boundary.md`.
Work bundle refusals have their own page at `bundle-refusals/boundary.md`.

Later lists beside this page: `polish.md`; `next_version.md` (none yet).
