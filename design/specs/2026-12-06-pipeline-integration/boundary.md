# Boundary: the hand-off record, its journal and its router

Code: `src/RimMandrake/rimflow/handoff_record.py` and its table `src/RimMandrake/rimflow/handoff_routes.json`. Tests: each
promise has a test of its name in `src/RimMandrake/rimflow/selftest_handoff_record.py`; the replay promise is the
command `handoff_record.py replay --check`. Design: `design.md` beside this page (Design Version 0.1.1, locked
2026-12-07; 0.1.1 changes §7 steps 2 and 3). The writer switch promises have tests of their names in
`selftest_handoff_record.py` and `selftest_handoff_record_writers.py` (items
`RIMMANDRAKE_BUILD_HANDOFF_FORM_ONE_WRITER_ONE_TABLE`, `RIMMANDRAKE_MOVE_WRITERS_TO_HANDOFF_FORM_SINGLY`). Item `RIMMANDRAKE_BUILD_HANDOFF_FORM_ONE_WRITER_ONE_TABLE`.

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
  the rules of `measure.py`. For `census` and `assess`: the Conductor log since each writer's own start.
- **a-writer-state-file-of-its-own.** `handoff_writers.json` beside the journal (or `RM_HANDOFF_WRITERS`), written only
  by `set_writer` and `assess`, or absent (no switch yet).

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

- **a-torn-writer-state-file.** A writer state file that does not parse is read as no switch: each writer has the
  table's start state (its old lines stay, shadow records are not delivered) until the file is repaired. A message
  says so on stderr; `assess` stops with COULD NOT LOOK (exit 3).

## LIMITS

- **switch_rule.events (3) and switch_rule.rare_after_days (3).** Danger and evidence beside the numbers in
  `handoff_routes.json` and `design.md` §7 step 3: a shadow call on one branch only would switch on one lucky event;
  a wrong switch is caught by the next assessment.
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
  a `clone:`, a `branch:` or a `role:`.
- **a-role-alarm-on-a-closed-ticket-still-reaches-the-conductor.** A Dispatcher escalation of kind `role:<Name>:...` has
  the subject `role:<Name>`. A role runs on after its ledger ticket closes (2026-12-26: the ticket of Operations was
  closed, so each alarm that Operations was down went to `nobody` for 25 hours).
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
  matching old lines to the text of records and of their repeats. `census --check` holds only when each writer reads
  `form`, `cutover` or `none` and is live (a silent writer still in shadow has not moved).
- **the-census-counts-each-writer-from-its-own-start.** A line or record from before the writer's start (its
  `writers_since`, or its last switch) is not counted; `--days` only cuts the count shorter.
- **a-writer-with-enough-events-switches-and-one-unmatched-holds-only-it.** `assess --apply` switches a shadow writer
  with `switch_rule.events` events and no fault, and holds a writer with a fault, writing one record that names it;
  no other writer is held.
- **a-held-writer-starts-its-own-repair.** A hold files the writer's repair ticket (a note when its ticket is open;
  the next number after a close) with the check `assess --writer <writer> --check`, which exits 1 while the writer is
  held and 0 when it is not; the hold's record then names the ticket and routes to nobody. A hold whose ticket cannot be
  filed routes its record to the Conductor. A test never files on the real ledger.
- **a-rare-writer-and-a-silent-writer-switch-after-three-days.** After `rare_after_days` of shadow, a writer with at
  least one event and no fault switches; a writer with none switches only when the replay holds for it.
- **a-live-writer-whose-record-fails-goes-back-to-shadow.** A live writer with an old line and no record, a record that
  routes to a gap, or a record settled `refused:` goes back to shadow, its count starting again; `writer <w> shadow`
  does the same by hand.
- **the-daily-assessment-run-twice-changes-nothing-the-second-time.** A second `assess --apply` with nothing new
  writes no record and leaves the writer state file as it was.
- **a-switch-is-data-and-delivers-only-what-it-wrote-live.** `live()` and `old_line_owed()` read the writer state file;
  a live writer's old line is owed only for a record to the Conductor or the user, or one that was not written; `inbox`
  delivers only records written after the writer switched to live.
- **a-machine-failure-with-no-ticket-goes-to-the-conductor.** A no-tool or launch-failed record with no ticket (row
  `elsewhere-no-ticket`) routes to the Conductor: the work router's act moves a ticket, and has none to move. The same
  record with a ticket still routes `elsewhere`, to the work router.
- **the-replay-checks-hold.** `handoff_record.py replay --check` exits 0 only when the replay checks of `design.md` §5
  hold (tested by the command itself, ticket `RIMMANDRAKE_REPLAY_MEASURED_TWO_WEEKS_THROUGH_HANDOFF_ROUTER`).
- **shadow-write-records-or-skips-safely.** `shadow_write` normalises epoch/ISO times, falls back to `about` when a
  named ticket is absent from the ledger, skips silently when a test points at the real journal, and never raises to
  break its caller.

## WRITER SWITCHES (`selftest_handoff_record_writers.py`)

Each promise below exercises the §7 writer call sites across the pipeline and has a test of its name in
`src/RimMandrake/rimflow/selftest_handoff_record_writers.py`.

- **a-line-that-measure-leaves-unclassified-counts-by-its-tag.** A `NEEDS CONDUCTOR (<writer>)` line that `measure.py`
  does not classify counts for that writer in `census` and `assess` (not in `replay`).
- **a-live-writer-writes-no-old-line-off-the-conductor.** Each §7 writer site writes its record first and its old line
  only while `old_line_owed` (the `_live` tests of `selftest_handoff_record_writers.py`).
- **relay-ends-reads-the-journal-for-a-run-end-with-no-old-line.** `run_host.relay_ends` counts a run end that the
  journal holds as already written (its `_live` test).
- **a-relayed-run-end-carries-the-hosts-own-record.** `run_host._ENDS_PY` gives each host run end the host's own
  hand-off record (`END_FIELDS`), and `relay_ends` copies it into this journal beside the relayed line: the host's kind,
  outcome, reason and ticket state, the relayed line as its text, settled at once (the host's receiver acts there), so
  the census matches the line (`t_relay_copies_the_hosts_end_record_and_the_census_matches_it`,
  `t_host_ends_script_carries_the_hosts_end_record`).
- **a-lane-look-line-is-the-lane-looks-not-hands.** Each `NEEDS CONDUCTOR` line of `run_alive`'s lane look (a local
  hang, a local unowned freeze, a relayed one) carries a record of the writer `run_alive` with the line's text, and
  `measure.py` classes the line `lane look (run_alive.py)`, so the census counts it for `run_alive` and never for the
  writer `hand` (`t_run_alive_lane_lines_shadow_and_match_census`; page `design/specs/2026-11-23-run-alive/boundary.md`).
- **a-run-end-that-names-a-clone-return-is-still-a-run-end.** `detached_helper._shadow_run_end_line` takes a line for a
  clone return only in `clone_return_text`'s own shape; a killed run whose words say "once its clone is returned" keeps
  its record (`t_detached_helper_run_ends_and_clone_kept_match_census`).

## END OF A DETACHED RUN (`selftest_detached_end_record.py`; item `RIMMANDRAKE_FIND_WHY_THE_END_OF_A_DETACHED_RUN_STILL`)

Why the writer wrote almost nothing (measured 2026-12-07): `detached_helper.finish` wrote a record only through
`conductor_line`, which parsed the text of the log line. That parser returned no record for every `success` line and every
`clone returned` line, and a run that closed its own ticket never reached `conductor_line`. Only failure text and a kept
clone reached the journal. The wake was not tied to the record's receiver. The end step now builds the record from the
facts it holds (`end_raw`, `end_kind` in `detached_helper.py`): the exit status, who ended the run (the system, the spend
stop, a person, the run itself), the ticket's state and its closer, the landed commit (the close event's sha), what the
clone still holds that is not on origin/main, a LEFT OPEN note, and each filing refusal (exit 6) left unanswered. The run's
last words are evidence only. Each promise has a test of its name in `selftest_detached_end_record.py`.

- **a-run-end-that-closed-its-ticket-files-a-record-and-tells-nobody.** The record names the commit and the closer, routes
  to `nobody`, and writes no log line and no wake.
- **a-clone-with-unlanded-work-is-named-in-the-record.** The evidence names the clone, its commits ahead and its changed
  files (a ledger shard that finish publishes is not unlanded work). The clone return step acts on the clone.
- **a-run-that-exits-with-an-error-goes-to-the-work-lane-not-the-conductor.** `failed` with a reason from the status; the
  Conductor is not told while a program has the record.
- **a-run-left-open-goes-to-its-continuation-not-the-conductor.** Kind `run ended: work set down (LEFT OPEN)` to `nobody`
  (`left_open_continue` plans the one continuation in the same step and writes its own records).
- **a-system-kill-goes-to-the-void-lane.** A timeout, a signal or a machine restart is `killed-system`; a pipe stop is
  `killed-by-stop`; the evidence says who ended the run.
- **a-spend-stop-is-told-apart-from-a-failure.** Kind `a stopped run resumed or parked`.
- **an-end-with-no-final-message-still-gets-a-correct-record.** With no result file or unparsable prose the facts alone
  give the record; the words field says `NOT READ: no final message was written`. Words in the last message (`LEFT OPEN`, `OWED`) change nothing.
- **a-filing-refusal-left-unanswered-reaches-the-conductor-by-the-table.** Reason `filing-refused`, no program, so the
  Conductor; the old line stays for a record to the Conductor.
- **a-direct-line-end-reaches-the-conductor.** Kind `direct line run ended`.
- **each-run-end-log-line-matches-its-record-in-the-daily-assessment.** Every old line written by `finish` uses the
  same text as its one hand-off record, including a killed direct run, an unanswered filing refusal and a failed run
  in shadow. The structured facts stay in `evidence`; the census matches the line and assessment does not hold the
  writer for a missing record. A line without a matching record still fails the census.
- **a-ticket-that-could-not-be-read-is-could-not-look-and-still-routed.** Reason `no-result`, to `run_end_class`.
- **a-record-the-form-would-refuse-is-repaired-and-written.** The end step checks the form first; a refused record is
  written as an end whose outcome is unknown, with the refusal named. A run end is never dropped.
- **switching-the-writer-back-to-shadow-brings-the-old-line-and-wake-back.** The way back: `handoff_record.py writer
  detached_helper shadow --why "<why>"`. The old line (one week) is written for every end again, as before.
- **a-run-end-is-written-once.** One record for one run (`once_per_run`).

## CLONE RETURN BUNDLES (`selftest_clone_return.py`; item `RIMMANDRAKE_QUIET_CLONE_RETURN_NOTICE_WITH_NOTHING_LEFT`)

When `detached_helper.return_clone` creates a bundle (`run_store.Effects.bundle_clone`), `run_store.inspect_bundle` reads
the bundle before the step decides whether to alert the Conductor, and `detached_helper.clone_return_handoff` writes one
hand-off record in the form (`once_per_run`). Each promise below has a test of its name in `selftest_clone_return.py`;
the end-to-end scenarios are in `selftest_accept_clone_return.py`. Switching `detached_helper` back to `shadow`
(`handoff_record.py writer detached_helper shadow --why "<why>"`) brings the old Conductor log line back.

- **empty-bundle-writes-no-conductor-line.** A bundle whose `diff.patch` and `real.patch` are both empty (including a
  bundle that holds only `ignored.tar`) writes a `clone returned clean` record that `handoff_routes.json`
  (`clone-returned-clean`) routes to `nobody`; when `detached_helper` is live, no Conductor log line, no bogus leftovers
  ledger note, and no wake are written.
- **unlanded-work-is-never-quiet.** A bundle with non-empty `diff.patch`, `real.patch`, `index.patch`, `deleted`,
  `real_untracked.tar`, `commits.bundle`, or other non-noise work writes one `clone returned, leftovers bundled` record
  with the patch/artifact paths and the changed files, routed to `Conductor` (`clone-returned-leftovers`, even when the
  ticket is closed), writes one Conductor log line, and is not dropped by `run_end_wake._log_take` when the same unit
  has a simultaneous pending run-end wake.
- **unreadable-bundle-is-never-quiet.** A bundle path that is missing, unreadable, or holds an unreadable patch or
  corrupt tar file writes one `clone returned, leftovers bundled` alarm record marked `COULD NOT LOOK` with the cause,
  routed to `Conductor`, and reaches the Conductor log and wake.

The kept-clone return lifecycle has its own page at `clone-return/boundary.md`.
Work bundle refusals have their own page at `bundle-refusals/boundary.md`.

Later lists beside this page: `polish.md`; `next_version.md` (none yet).
