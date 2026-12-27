# One hand-off form and one route for each measured fault: the design

Item `RIMMANDRAKE_DESIGN_PIPELINE_HANDOFF_ONE_FORM_ONE_PAGE`, steps 2 and 3 of the pipeline integration. Step 1 is the
measurement, `measurement.md` and `components.json` beside this page. The user reviewed this page and answered §10 on
2026-12-07. One Codex review round followed (§11). The tickets of §6 are filed.

**Design Version 0.1.1, LOCKED on 2026-12-07.** 0.1.0 was locked on 2026-12-07; the Codex round was the one review
round before that lock (0.1.0-rc.1), and its changes are corrections to 0.1.0. 0.1.1 changes only §7 steps 2 and 3:
each writer switches on its own evidence, assessed each day by a program, in place of a fixed 7-day shadow (the user's
suggestion of 2026-12-07 and the Conductor's decision, item `RIMMANDRAKE_MOVE_WRITERS_TO_HANDOFF_FORM_SINGLY`). A change
to this page after the lock is a new version (`~/dev/Lodestar/claude/rules/design-versions.md`).

Each number on this page comes from `components.json` or from the replay of §8. A sentence or table row that holds
such numbers ends with [measured]. The period of the measurement is 2026-11-22 to 2026-12-06 (Pacific). A **case** is
one ticket (or one incident); when a program wrote several lines about the same ticket, the ticket counts as one case.

The program is `src/RimMandrake/rimflow/handoff_record.py`, with its table `handoff_routes.json` beside it. Its promises
and their tests: `boundary.md` beside this page. The program is not named `handoff.py`:
`src/RimMandrake/Utils/handoff.py` is the session handoff tool, and the rimflow programs put `Utils` on their import path,
so a second `handoff.py` would load in place of the first (or the first in place of it).

## 1. The problem in five lines

- The programs of the pipeline do not tell each other what happened. Each program writes a line of free text into one
  log, `D:\ClaudeWork\rimmandrake\conductor\log.md`, and the Conductorᴸ reads that log.
- In the period, 982 lines asked for the Conductor, and 389 lines reported that another program had failed
  [measured].
- Some lines need nothing: they are about tickets that are already closed. Other lines need a program, but no program
  reads them, so the ticket waits for a hand. The longest waits are about 8 to 11 days at the median (203 h to 254 h)
  [measured].
- The repair has two parts. First, every program writes its result in one small fixed form (a **hand-off recordᴸ**).
  Second, one table (the **routerᴸ**) says which program receives each kind of record.
- The Conductor receives a record only when no program can act on it, or when the table has no row for the record's
  kind yet. The Conductor's page counts the second group as gaps in the table, so that each gap gets a row.

## 2. Words used on this page

Each new word is defined here once. The words marked ᴸ are in `LEXICON.md`.

- **Writerᴸ:** the program that writes a hand-off record. Example: `list_dispatch.py`, the ticket lane.
- **Hand-off recordᴸ:** one line of JSON in the form of §3. It says what one program finished, refused or saw.
- **Receiverᴸ:** the program (or the Conductor, or the user) that must act on a hand-off record next.
- **Routerᴸ:** one table, from a record's kind and reason to its receiver (§4), and one function that reads the table.
- **Inboxᴸ:** the hand-off records whose receiver is one program and that nobody has settled yet.
- **Settledᴸ (a record):** the receiver did the next act, or the record needs nothing more. A settled record leaves
  every inbox. The word "settled" is used only for records on this page.
- **Hand-off journalᴸ:** the one file that holds every hand-off record and every act on one:
  `D:\ClaudeWork\rimmandrake\dispatcher\handoffs.jsonl`. "The journal" on this page means this file. The Ops tick's own
  `journal.jsonl` in the same folder is another file.
- **Subject (of a record):** its ticket and its `about` together. Two clones of one ticket are two subjects.
- **Shadow writer, live writer:** a shadow writer writes records beside its old log line, and no receiver acts on its
  records. A live writer's records are delivered to their receivers, and its old line is stopped (§7).
- **Closed (a ticket):** the ticket's ledger state is `done`, `dropped` or `superseded`.

Words that the page uses from the pipeline as it is today:

- **Ticket lane:** `list_dispatch.py`. It launches the runs that work the tickets of the one list. A **tick** is one pass
  of such a program; most ticks run every few minutes.
- **Outcome check:** a command that a program runs to see if a ticket's work is done (`--effect` on `rimflow file`).
  The **outcome checker** (`list_effect.py`) closes a ticket when its check holds.
- **Route:** a ticket's written way to its end when it has no outcome check (`rimflow shape`). To **shape** a ticket
  is to give it a check or a route.
- **Work bundle:** one run that takes several tickets of one mod or one subsystem at a time (`work_bundle.py`).
- **Close-fix run:** a run that the ticket lane launches only to make `rimflow close` accept a close that it refused.
- **Guard:** a test that `rimflow close` asks for before it closes a fix that failed before ("this fix died 2 times").
- **Consult run:** one Opus run (`rm-consult`) that reads a stuck ticket's failed runs and returns theories, each with
  the observation that tests it. It changes nothing.
- **Test Pilot:** one live debugging sitting on one stuck ticket (`rimflow pilot <ID>`).
- **Operations:** the role that reads alarms and repairs machines and timers. A **fresh Operations run** is one launched
  run of that role.
- **Incident and rung:** an incident is one open alarm. Its **rungs** are the readers it goes to, in order, when nobody
  answers it in time: today the Conductor, then a fresh Operations run, then the user.
- **To void a run:** to record that a run does not count as a try, because the system failed, not the work.
- **The user's five acts:** the five acts that only the user does (CLAUDE.md §Only five acts stay with the user).
- **The one-home rule:** a ticket that touches two mods belongs to the mod whose code changes.
- **The card:** the question card of 2026-12-06 on which the user chose one shared form and one design page first.
- **Boundary page:** the page of a program's promises, each with a test of the same name (CLAUDE.md §Code is clean
  when its promises are tested).

## 3. The form

The user's card named five things that the form holds: who wrote it, which ticket, what kind of result, who receives it,
and the next act. Those are the first five fields. The other fields let the router and the receiver act without a hand.

| field | what it holds | allowed values |
|---|---|---|
| `writer` | the program whose result it is | a name from the writer list of `handoff_routes.json` (for example `list_effect`, `rimflow_close`, `Operations`) |
| `ticket` | the ticket that the record is about | an item ID, or `none` |
| `kind` | what kind of result | one name from the kind list of `handoff_routes.json`: the kind names of `measure.py`'s rules (the twenty below are among them), and each kind added since with its router row |
| `to` | the receiver | a receiver of `handoff_routes.json` (`list_dispatch`, `list_effect`, `work_router`, `run_end_class`, `detached_helper`, `seat_restart`, `Operations`, `Conductor`, `owner`, `nobody`), or the writer itself. The router fills this field; the writer does not choose it |
| `next_act` | the next act of the receiver | the router's act for the row, then the writer's own words (one command line, or one sentence when no command exists) |
| `outcome` | the shape of the result | `done`, `refused`, `failed`, `alarm` or `info` |
| `reason` | why the writer could not finish the work itself | one class from the reason list below. `-` when `outcome` is `done`, `info` or `alarm` with no failure; `refused` and `failed` always name a class |
| `about` | the subject beside the ticket, or the subject when `ticket` is `none` | `incident:<id>`, `run:<unit>`, `clone:<path>`, `seat:<SEAT>`, `mod:<Mod>`, `branch:<name>` |
| `ticket_state` | the ledger state of the ticket, read by the writer just before it wrote the record | `open` (any state that is not closed), `done`, `dropped`, `superseded`, or `none`. When the writer leaves it out, `write` reads it from the ledger |
| `try` | which try this is on the subject for this reason, in this work episode | 1, 2, 3 ... The router fills it (§4, "Try") |
| `repeats` | how many times the writer wrote the same unsettled record again | 0, 1, 2 ... The router fills it (§4, "one record for each case") |
| `key` | the record's own name | twelve hex characters, unique in the journal. `write` returns it, `inbox` shows it, and `settle` takes only a key |
| `at` | the time of writing | UTC, ISO form |
| `evidence` | where to read more | one path or one ID. A run is written `run:<unit>`: the router counts tries by it |
| `text` | the old log line, whole | free text. This field is kept only until the writer has moved to the form (§7) |

**The reason list.** The first six classes are the classes that `filing_gate.py` already uses for `--not-now`. The
other classes name the failures that the measurement saw.

| reason | meaning |
|---|---|
| `fix-unknown` | the work was tried and the fix is still not known |
| `no-tool` | the run did not have the tool, the machine, the game or the access |
| `owner-act` | the next act is one of the user's five acts, or the user's hold |
| `files-held` | another live run holds the files |
| `independent` | a run that did not make the work must judge it |
| `other-mod` | the work belongs to another mod |
| `other-unit` | the work is not about the unit of the bundle that refused it (the same mod, another unit) |
| `next-version` | the work belongs to a later Design Version of its mod |
| `held` | a standing hold or pause stops the work: the game work pause, the raid pause, the full-list phase, a mod hold |
| `already-closed` | the ticket was already closed when the writer wrote |
| `no-check` | the ticket has no outcome check and no route |
| `close-refused` | `rimflow close` refused although the outcome check holds; `next_act` holds the refusal's own repair |
| `launch-failed` | the launch did not start |
| `killed-by-stop` | the user's or the Conductor's `pipe stop` killed the run |
| `killed-system` | the run was killed and the cause was not the work (`failure_class.py` class `void_system`) |
| `no-result` | the run ended and no program could read its result |
| `clone-kept` | the run's clone could not be returned to the pool |
| `unacked` | an alarm was not answered within its time |

**A real example for each of the twenty kinds.** The kinds are the twenty kinds of `measurement.md` (the table "The
twenty output kinds"). Each example is a real line from the Conductor log, shortened, and the record that the line
becomes. The receiver in each row is the receiver after the repair (§4). `selftest_handoff_record.py`
(`each_example_of_section_3_routes_as_written`) routes each of the twenty through the real table and reads this column.

The writer column names the program whose result it is. That program writes the record after the move. Today, in
four rows, another program writes the line: the Ops dispatcher tick (`dispatcher.py`) writes rows 15 to 17 and 19 for
the incident ladder and the seat restart, and the Dispatch tick writes row 20 for `maturation_rescue.py`. In row 2, the
measurement names the run end step; the code that writes the line is the return step in `detached_helper.py`.

| # | kind (its line, shortened) | writer | ticket or about | outcome, reason | to | next act |
|---|---|---|---|---|---|---|
| 1 | bundle refused or stopped: `WORK BUNDLE: ... RIMMANDRAKE_WRITE_REVIEW_BRIEF_CALIBRATE_ON_THIRTY_FIVE_CLAIMS refused: REFUSED BY BUNDLE: the fix is unknown after a real attempt` | `work_bundle` | `RIMMANDRAKE_WRITE_REVIEW_BRIEF_CALIBRATE_ON_THIRTY_FIVE_CLAIMS` | refused, `fix-unknown` | `list_dispatch` | launch one work run of its own on Opus, with the bundle's notes |
| 2 | clone kept, not returned: `... RIMMANDRAKE_DRIVE_PYRELANDS_IN_GAME_ACCEPTANCE_VISIT_FOUR: clone ... KEPT ... its bundle or its removal failed` | `detached_helper` (return step) | the item; about `clone:<path>` | failed, `clone-kept` | `detached_helper` sweep | return the clone again; at the third try, the record goes to Operations |
| 3 | run ended: killed by a pipe stop: `... RIMMANDRAKE_UNBLOCK_FLOWWORKS_MOAT_RAID_TWELVE_STEWARD_RUNS_SPENT ...: killed by pipe stop --kill` | `detached_helper` | `RIMMANDRAKE_UNBLOCK_FLOWWORKS_MOAT_RAID_TWELVE_STEWARD_RUNS_SPENT` | failed, `killed-by-stop` | `list_dispatch` | void the run; launch again when the stop is lifted |
| 4 | shape run ended, still no check and no route: `RIMMANDRAKE_SORT_OLD_BUILT_ITEMS_CHECK_REVERTS_BEFORE_CLOSING_212 ... Shape run ... ended and the item still has neither` | `list_dispatch` | `RIMMANDRAKE_SORT_OLD_BUILT_ITEMS_CHECK_REVERTS_BEFORE_CLOSING_212` | failed, `fix-unknown` | `list_dispatch` | the `fix-unknown` route by try (§5.5): a run that ended unshaped is a failed try, not a new `no-check` |
| 5 | run ended: outcome unknown (no exit read): `... RIMMANDRAKE_BUILD_LOAD_CROSSING_ACT_REBINDS_ALIASES ... on stevedesktop: unknown (- -)` | `detached_helper` | `RIMMANDRAKE_BUILD_LOAD_CROSSING_ACT_REBINDS_ALIASES` | failed, `no-result` | `run_end_class` | read the remote end from `host_end.result` in the run record |
| 6 | check holds, close refused, "nothing to publish": `RIMMANDRAKE_WRITE_LIST_PIPELINE_GOAL_INTO_SAME_FILE_AGAIN ... is already done` | `list_effect` | `RIMMANDRAKE_WRITE_LIST_PIPELINE_GOAL_INTO_SAME_FILE_AGAIN` | refused, `already-closed` | `nobody` | none. (When the ticket is not closed, the same kind takes reason `close-refused` and the route of row 9.) |
| 7 | run ended with no LEFT OPEN note, check fails: `RIMMANDRAKE_REWRITE_TOOL_TRAPS_KEEP_EVERY_MEASUREMENT ... ended with no LEFT OPEN` | `list_dispatch` | `RIMMANDRAKE_REWRITE_TOOL_TRAPS_KEEP_EVERY_MEASUREMENT` | failed, `fix-unknown` | `list_dispatch` | one work run of its own on Opus, with the first run's notes |
| 8 | job ended: done: `OPS_RESTART_UNSTICK_BENCH_YCVY_ZEXY on SteveDesktop: done ... the outcome check already holds` | `whole_jobs` | `OPS_RESTART_UNSTICK_BENCH_YCVY_ZEXY` | done, `-` | `list_effect` (or `nobody` if the ticket is closed) | run the outcome check and close the ticket when it holds; a ticket with no check gets a `no-check` record |
| 9 | check holds, close refused: owed criterion: `RIMMANDRAKE_SHRINK_STEVEDESKTOP_CLONES_FOUR_FILL_ITS_EIGHTY_GIG ... guard this fix died 2 time(s)` | `list_effect` | `RIMMANDRAKE_SHRINK_STEVEDESKTOP_CLONES_FOUR_FILL_ITS_EIGHTY_GIG` | refused, `close-refused` | `list_dispatch` | one close-fix run whose brief is the refusal's own repair, `rimflow guard ...` |
| 10 | work runs ended, check still fails: `RIMMANDRAKE_SLIM_TICK_MEMORY_PAGE_BUILD_HITS_ONE_GIG_TICK_TOOK_FIVE_MIN ... 2 Work runs ... ended and the check still fails` | `list_dispatch` | that item | failed, `fix-unknown` (try 2) | `list_dispatch` | one consult run that reads both runs' notes |
| 11 | no outcome check and no route: `CANON_DRAIN_1: ... neither an outcome check nor a route \| not recovered: 2 launches in a row never started` | `list_dispatch` | `CANON_DRAIN_1` | refused, `launch-failed` | `work_router` | give the ticket another machine. (This line shows why the reason matters: the kind says "no check", but the real block was a launch. A ticket of this kind whose only fault is the missing check takes reason `no-check`, §5.5.) |
| 12 | close-fix run ended, close still refused: `OPS_WRAPUP_DRAIN_DEBRIS_PILES_UP_OCTB ... rimflow close still refuses (a guard)` | `list_dispatch` | `OPS_WRAPUP_DRAIN_DEBRIS_PILES_UP_OCTB` | refused, `close-refused` | `Conductor` | read the guard's refusal and its repair (no program has a second repair). The kind decides the route, whatever the try |
| 13 | run ended: killed, cause unknown, no result: `... TREE_GRAPHICS_OWNERSHIP_1 ...: killed: unknown (- -), 12499 s` | `detached_helper` | `TREE_GRAPHICS_OWNERSHIP_1` | failed, `killed-system` | `list_dispatch` | void the run (`maturation_dispatch.py void`), launch once again |
| 14 | a run long on one check: `LONG ON ONE CHECK: ... RIMMANDRAKE_CLASS_SEVEN_THIRST_FAILS_SITE_FULL_OF_PATIENTS ... 60 min on check T_SHEET` | `maturation_dispatch` | `RIMMANDRAKE_CLASS_SEVEN_THIRST_FAILS_SITE_FULL_OF_PATIENTS` | alarm, `-` | `Conductor` | decide: defer, replace with a cheaper test, or let it run |
| 15 | incident unacked, disk: `INCIDENT work_belt-20261122081203 (distressed, rung 1, Conductor): disk.seat_dirt` | `incident` | about `incident:work_belt-20261122081203` | alarm, `unacked` | `Operations` | a fresh Operations run reads it and writes its plan (§5.6) |
| 16 | incident unacked, maturation: `INCIDENT maturation-20261121225203 ...: maturation.clone_behind_min, ...` | `incident` | about `incident:maturation-20261121225203` | alarm, `unacked` | `Operations` | as row 15 |
| 17 | incident unacked, timers: `INCIDENT timers-20261120004117 ...: timers.failed_units` | `incident` | about `incident:timers-20261120004117` | alarm, `unacked` | `Operations` | as row 15 |
| 18 | outside-review branch not landed: `outside-review/RIMMANDRAKE_READ_FIX_552D79ED50_WITH_FRESH_EYES ... is not landed` | `outside_review_lander` | the item; about `branch:<name>` | refused, `independent` | `list_dispatch` | one reader run: run the changed test on the real code and on a planted fault, then land or refuse |
| 19 | seat restart held: background command running: `restart:BENCH:held_first ... background command(s) running: pid 1996094 ...` | `seat_restart` | `none`; about `seat:BENCH` | refused, `files-held` | `seat_restart` | wait for the command to end, then restart; tell nobody |
| 20 | rescue proposed: `RESCUE PROPOSED: Pyrelands — C3 same bar refused two rounds running ...` | `maturation_rescue` | `none`; about `mod:Pyrelands` | alarm, `-` | `Conductor` | read it, then launch a Fable Rescue or decline it |

Rows 12, 14 and 20 still go to the Conductor. For each, no program can make the decision today. Row 19 names no item;
the record names the seat, so its wait can be measured after the repair.

## 4. The router

The router is one table, `src/RimMandrake/rimflow/handoff_routes.json`, and one function, `handoff_record.route(record)`.
The function reads the table from the top. The first row that matches the record gives `to` and the start of
`next_act`. For that reason, each narrow row (a third try, a kind with its own route) comes before the general row of
the same reason. A record that matches no row goes to the Conductor, and the Conductor's page counts it as a gap in the
table.

Rules that come before the table:

- **A closed ticket goes to nobody.** When `ticket_state` is `done`, `dropped` or `superseded`, `to` is `nobody`. The
  record is kept in the journal. Nobody is told. (This is the repair of §5.1.) One exception: a record whose `about` is
  a resource that outlives the ticket (`clone:`, `branch:` or `role:`) is routed by the table. A kept clone holds disk
  after its ticket closes, and a role runs on after its ledger ticket closes.
- **One record for each case.** When a writer writes a record with the same subject (ticket and `about`), `kind` and
  `reason` as a record that is not settled yet, the router adds one to that record's `repeats` and writes no new
  record. Nobody is told again. The repeat's evidence and next act replace the record's old ones, so a refusal whose
  repair changed shows the new repair. In the period, the outside-review lander wrote 49 lines about 5 cases
  [measured]. A record that comes after the earlier record was settled is a new record.
- **Try.** `try` is 1 plus the number of distinct earlier attempts on the same subject for the same reason, in this work
  episode. An attempt is a run (`evidence` `run:<unit>`), so two reports of one run are one try; a record with no run is
  an attempt of its own. A work episode starts after the subject's last record that was written on a closed ticket or
  with `outcome: done`. `rimflow close` writes one `outcome: done` record for each close (§5.3), so a ticket that is
  closed and opened again starts again at try 1.
- **Who settles.** A record is settled by its receiver, or by the Conductor, and only by its key. A receiver reads its
  inbox at its own tick, under its tick lock: one reader acts on one inbox at a time. It settles each record in the
  same tick in which it does the act.

**The table** (first match wins; the file is the authority, and this copy shows its order):

| row | match | receiver | the receiver's act | inbox limit |
|---|---|---|---|---|
| `operations-refused` | writer `Operations`, outcome `refused` | `Conductor` | read the incident and the Operations run's notes: Operations could not act | 24 h |
| `done-open-ticket` | outcome `done`, open ticket | `nobody` | none: `list_effect` and the ticket lane read the ticket's check on their own tick (changed 2026-12-08: no program reads a `list_effect` inbox) | — |
| `words-for-the-conductor` | kinds: a hand-written ask, repairs-told, the Work Desktop door's messages | `Conductor` | read it: a message written for the Conductor | — |
| `words-for-the-user` | kinds: a stop that is his, an account that needs his ruling, a role that waits on him, a login deadline, a dead login | `owner` | show it on the user's review page; the Conductor reviews the page first | none |
| `done-or-info` | outcome `done` or `info` | `nobody` | none (the journal keeps it) | — |
| `close-fix-failed` | kinds "close-fix run ended, close still refused" (three) | `Conductor` | read the refusal and the close-fix run's notes; repair the gate or the ticket | — |
| `fix-unknown-pilot` | `fix-unknown`, try 3 or more | `list_dispatch` | `rimflow pilot <ID>` (the Test Pilot) | 24 h |
| `fix-unknown-consult` | `fix-unknown`, try 2 | `list_dispatch` | one consult run that reads the earlier runs' notes | 24 h |
| `fix-unknown-first` | `fix-unknown` | `list_dispatch` | one work run of its own on Opus; its brief holds the earlier run's notes | 24 h |
| `elsewhere` | `no-tool` or `launch-failed` | `work_router` | give the ticket another machine, provider or game | 24 h |
| `files-held-ticket` | `files-held`, with a ticket | `list_dispatch` | launch again when the run that holds the files ends | none |
| `files-held-self` | `files-held` | the writer itself | wait until the other run ends, then try again; nobody is told | none |
| `owner-act-ticket` | `owner-act`, with a ticket | `list_dispatch` | a dated wait on the ticket that names the act; the ticket shows on the user's review page | 24 h |
| `owner-act` | `owner-act` | `owner` | show it on the user's review page; the Conductor reviews the page first | none |
| `held` | `held` | `list_dispatch` | block the ticket on the hold that it names; it is offered again when the hold lifts; nobody is told | 24 h |
| `next-version` | `next-version` | `list_dispatch` | put the ticket on its mod's next-version list and block it until that version opens; nobody is told | 24 h |
| `other-mod` | `other-mod` | `list_dispatch` | move the ticket to the mod whose code changes (the one-home rule), then offer it again | 24 h |
| `other-unit` | `other-unit` | `list_dispatch` | offer the ticket on its own, outside the bundle that refused it | 24 h |
| `independent` | `independent` | `list_dispatch` | one run that did not make the work reads it | 24 h |
| `no-check` | `no-check` | `list_dispatch` | one work run that shapes the ticket (`rimflow shape`) and then does the work | 24 h |
| `close-refused-first` | `close-refused` | `list_dispatch` | one close-fix run whose brief is the refusal's own repair | 24 h |
| `killed-by-stop` | `killed-by-stop` | `list_dispatch` | void the run; launch again when `pipe on` lifts the stop | none |
| `killed-system` | `killed-system` | `list_dispatch` | void the run (no try is spent); launch once again | 24 h |
| `no-result` | `no-result` | `run_end_class` | read the result again from every place a result can be (`result`, `host_end.result`) | 24 h |
| `clone-kept-third` | `clone-kept`, try 3 or more | `Operations` | a fresh Operations run returns the clone or names what holds it | 24 h |
| `clone-kept` | `clone-kept` | `detached_helper` (its sweep) | return the clone again at the next sweep | 24 h |
| `unacked` | `unacked` (an incident) | `Operations` | a fresh Operations run reads the incident and writes its plan | 24 h |
| `already-closed` | `already-closed` | `nobody` | none | — |
| `decisions` | kinds "a run long on one check" and "rescue proposed" | `Conductor` | a decision that no program makes today | — |

Two rows of the page before the review are gone. "An alarm with a program answer in `alarm_routes.json`" is gone: an
alarm that a program answers never becomes an incident there, so no record reaches the router for it. "A record past its
inbox limit" is gone as a row: a row cannot match it, because the record's own row always matches first. The limit is a
rule outside the table (below).

**The limit for a record in an inbox.** The danger: a record stays forever in the inbox of a program that has stopped.
The evidence: tickets waited 200 h and more at the median with no program reading them (rows 1, 2, 4, 5 of the
measurement) [measured]. The limit: 10 times the receiver's longest measured tick or run. Until that is measured, the
limit is 24 h (`inbox_limit_h` in the table). A row whose act is a wait (a pipe stop, a holder, the user) has no limit.
A record past its limit stays in its own inbox, marked late, so the receiver acts on it when it is repaired. The
Conductor's inbox then holds one entry for each late receiver ("the receiver did not act on N records; repair that
program"), never one entry for each record. No timer is needed: `handoff_record.py inbox Conductor` computes the late
entries when the Conductor's page is built.

**The journal.** The journal is append-only JSON lines. It holds three events: `record` (a new record, all its fields,
with `key` and the row that routed it), `repeat` (the same unsettled case written again, with its newer evidence, act
and text) and `settle` (the key, who settled it, the act, the time). The state of a record is the replay of its events.
Each write and settle holds an exclusive lock on `handoffs.jsonl.lock`, so the read that finds an unsettled twin and the
append that follows are one step. A line that does not parse is "could not look", never a skipped record.

**Where a program reads its inbox.** Each receiver reads its inbox at its own tick: `handoff_record.py inbox <program>`.
It settles a record with `handoff_record.py settle <key> --by <program> --act "<what it did>"`. Only the records of
live writers are delivered (§7). The Conductor's page is generated from the records with `to: Conductor` that are not
settled, and the late entries, by one rule.

## 5. One route for each measured fault

Each route says what happens today, what happens after the repair, and the check that shows the repair. "Today" means
the code on origin/main when this page was written. Two faults already have a part repaired since the period began. The
route says so. Each "Replay" line is a check of `handoff_record.py replay --check` (§8), and it holds on 2026-12-07
[measured].

### 5.1 Messages about tickets that are already closed

- **Measured:** 72 messages in the period: 39 tickets (cases) whose "job ended: done" line came after the ticket was
  closed, 28 outcome checker lines that reported a close that the checker itself had made, and 5 tickets (cases) whose
  "nothing to publish" refusal came after the ticket was closed [measured]. Each one cost the Conductor a read, and
  nothing else.
- **Today:** `whole_jobs.py` writes "job ended: done" for each job, also when the ticket is closed. `list_effect.py`
  tells the Conductor about a close that worked. Since 2026-11-24, `list_effect.py` reads "is already done" as a close,
  not as a refusal (commit `b8d87fe51b8`). The other two writers do not read the ticket's state.
- **After:** each writer reads the ticket's state just before it writes, and puts it in `ticket_state`. The router sends
  a record about a closed ticket to `nobody`, unless its subject is a clone, a branch or a role (§4). The outcome checker writes
  a close that worked as `outcome: done`, so the router sends it to `nobody` too.
- **Check:** Replay: of the 91 Conductor-bound lines about a ticket that was closed when the line was written, 0 make a
  record to the Conductor [measured]. (The replay counts 91, not 72: it reads every Conductor-bound line, §8, and it
  counts a ticket as open again after a file, raise, claim, start or reclaim.) Live: in the 14 days after the move, the
  Conductor's page shows 0 records whose `ticket_state` is closed.

### 5.2 Tickets that a work bundle refused, which no program takes

- **Measured:** 40 lines, 39 tickets, 23 still waiting at the end of the period, median wait 212.2 h [measured].
- **Today:** the work bundle writes a `REFUSED BY BUNDLE:` note on the ticket. The ticket lane then stops the ticket
  and writes "read the refusal, then act on its reason" for the Conductor (`list_dispatch.py`, the `bundle_refused`
  branch). No program reads the reason.
- **What the reasons were.** The replay read the reason from each refusal's words. Of 42 tickets that a bundle refused
  (the bundle's own lines and the ticket lane's copies of them), 24 were next-version work, 7 had a fix that was not
  known, 6 were held by a standing pause or hold, 4 were not about the bundle's unit, 4 lacked a tool, and 1 had a
  launch that did not start [measured]. So most refusals need a wait, not a new run. The reasons `next-version`,
  `held` and `other-unit` were added for this.
- **After:** the bundle writes its refusal as a record with a `reason` from the reason list. It uses the classes that
  `filing_gate.py` uses for `--not-now` and the three classes above, so a bundle cannot refuse without a class. The
  ticket lane writes no line of its own for a bundle's refusal: one fact, one writer. The router sends the ticket on by
  its reason (§4): a work run of its own on Opus, then a consult run, then the Test Pilot for `fix-unknown`; a block until
  the next version opens for `next-version`; a block on the hold for `held`; the work router for `no-tool`; and so on.
  The ticket lane no longer stops on a bundle refusal.
- **Check:** Replay: each of the 42 refused tickets gets a program receiver, and 0 go to the Conductor [measured]. Live:
  in the 14 days after the move, no ticket that a bundle refused waits more than the inbox limit with no run, no wait and
  no block.

### 5.3 A close refused although the outcome check passed

- **Measured:** 95 lines over 41 items [measured]. Three main kinds: "nothing to publish" (36 lines, 29 items), an
  owed criterion (24 lines, 10 items), and a close-fix run that ended while the close still refused for a guard (18
  lines, 8 items). Of the 29 "nothing to publish" items, only 5 were closed when the line was written; 16 were closed
  later by a program [measured]. So "nothing to publish" is mostly a real refusal, not a closed ticket. The close-fix
  runs did not make the close accept in 30 lines [measured].
- **Today:** `rimflow close` keeps no record of a refusal (the measurement could not count them where the tool prints
  them). `list_effect.py` and the ticket lane read the refusal's text and match it to a table of causes
  (`CLOSE_CAUSES`). The ticket lane launches one close-fix run (since 2026-11-28). When that run fails, the Conductor is
  told.
- **After:** `rimflow close` becomes a writer (`rimflow_close`). Each refusal writes a record with reason
  `close-refused` and `next_act` set to the refusal's own repair. (The standing ruling "A refusal carries its path to
  pass" already requires the repair in the refusal.) Each close that works writes one `outcome: done` record, kind
  "ticket closed": it goes to `nobody`, and it starts a new work episode for `try` (§4). A refusal on a closed ticket
  goes to `nobody` (§5.1). Every other refusal takes the route `close-refused-first`: one close-fix run whose brief is the
  repair. When the repair needs a guard test shown failing (`rimflow guard`), the brief says that one act and nothing
  else. A later refusal with another cause is a new case and gets its own close-fix run. Only the record "close-fix run
  ended, close still refused" goes to the Conductor, with both the refusal and the run's notes.
- **Check:** a selftest feeds each cause of `CLOSE_CAUSES` to `rimflow close` on a test ledger and reads a record with
  a non-empty `next_act` for each. Replay: of the 41 items, the 10 that go to the Conductor are exactly the 10 items
  whose close-fix run already failed [measured]. Live: over 14 days, the count of "close refused, check holds" records
  that go to the Conductor is lower than the period's 18 lines of row 12 [measured].

### 5.4 Kept clones that nobody returns

- **Measured:** 17 lines, 13 tickets (cases), 8 tickets still open at the end, median wait 253.63 h [measured]. The last line of
  this kind was on 2026-11-26. The wait counts until the first ledger act on the ticket, not until the clone was returned:
  the time to return a clone is NOT MEASURED.
- **Today:** the return step writes "clone KEPT" to the Conductor log. The sweep of `detached_helper.py` tries again to
  return each clone whose record has no `returned` time. Nobody is told when the sweep fails again, and no program
  counts the failures.
- **After:** the return step writes a record with reason `clone-kept` and `about: clone:<path>`. The record's subject is
  the clone, so two clones of one ticket are two records, and a closed ticket does not silence it (§4). The sweep is its
  receiver. The sweep settles the record at each try. When the try fails, the sweep writes a new record, so `try` counts
  the returns. At the third failed return, the record goes to Operations, with the failure text of each try. The
  `disk.pool_breach` alarm stays as it is.
- **Check:** a selftest with a fake eviction that fails three times reads three records, the third with `try` 3 and
  `to: Operations`. Live: `handoff_record.py inbox detached_helper` holds no `clone-kept` record older than the inbox
  limit, and the run records hold no finished run with no `returned` time older than the limit. (No replay check: the
  log holds no record of the sweep's failed returns, so a replay cannot count them.)

### 5.5 Tickets filed with no check and no route

- **Measured:** 64 lines: 60 "no outcome check and no route" on 21 tickets (median wait 5.06 h) and 4 "shape run
  ended, still no check" on 4 tickets (median wait 218.67 h, 3 still open) [measured].
- **Today:** since 2026-12-01, the work run shapes a ticket in the same run (commit `bd7dd3de286`). The ticket lane
  still writes "no program can close it; it has neither an outcome check nor a route" when a ticket has neither, and
  the Conductor is told. Most of these lines are not about the shape: their words end "not recovered: ..." and name the
  real block. In the period that was most often a run that ended with no LEFT OPEN note, or launches that never started
  (`CANON_DRAIN_1`).
- **After:** the ticket lane writes a record with the real reason. A ticket with no check gets reason `no-check`, and
  its receiver is the ticket lane itself: one work run whose first act is `rimflow shape`, then the work. When the
  reason is a failed launch, the receiver is the work router (§4). When the run ends with no shape and no close, the
  next record has reason `fix-unknown` and takes the route by try of §5.2 (example 4): a run that ended unshaped is a
  failed try, so the route cannot loop on `no-check`. At filing, `rimflow file` with no `--effect` and no route files the
  ticket (a missing check is a fault of form) and writes a `no-check` record, so the ticket lane takes it at its next
  tick.
- **Check:** Replay: of the 24 tickets of these lines, 0 go to the Conductor [measured]. A selftest files a ticket with no
  `--effect` on a test ledger and reads one `no-check` record to `list_dispatch`. Live: in 14 days, no ticket waits with
  no check, no route and no run longer than the inbox limit.

### 5.6 Alarms that wait for a hand to acknowledge them

- **Measured:** 261 incident escalations reached the Conductor. Seat BENCH (the Conductor's seat) acknowledged 124
  incidents and seat OWNER 5 [measured]. The measurement counts these as hand acts, and that count is an ESTIMATE: a
  timer that calls `rimflow` with no run unit also reads as a hand. The median time from the escalation to the
  acknowledgement was under 0.1 h [measured]. So the cost is the act itself, not the wait.
- **Today:** the incident ladder (`incident.py`, the policy in `alarm_routes.json`) puts each new incident at rung 1,
  the Conductor (`chain: Conductor, Operations:fresh, owner`). After 30 minutes with no acknowledgement
  (`ack_within_min`), the dispatcher tick writes "INCIDENT ... RAISE FIRST: An incident is unacked", and a hand types
  `rimflow ack <id> --plan "..."`. Five repeat alarms already have a program answer (`alarm_routes.json`, a route with a
  band and a runbook line). The open item `RIMMANDRAKE_GATHER_ALARM_FACTS_BY_PROGRAM_MOST_END_ACKED` holds a related
  idea: a program gathers an alarm's facts and answers the steady ones.
- **After:** an incident's first reader is a fresh Operations run, not the Conductor (the user's answer 1, §10). The
  run's own end record (writer `Operations`, kind "incident read", with its plan and its trigger line) is the
  acknowledgement. No one types `ack`. The incident clerk then watches the trigger line, as it does today. An incident
  whose readings are back in the normal range before the first run closes with no record to anyone. The Conductor
  receives an incident only when the Operations run ends with `outcome: refused` (row `operations-refused`, whatever the
  reason), or when the incident reaches the user's rung.
- **Check:** a selftest of the ladder: a new incident gives one Operations run and no Conductor record; a run end with
  a plan acknowledges the incident; a run end with `refused` gives one Conductor record. Live: over 14 days, the count of
  `rimflow ack` events by a hand falls from the period's 129 [measured] to the count of incidents where Operations
  refused. (A timer's `ack` also counts in the period's 129, so the live count reads hand acts by run unit.)

## 6. The build order, as tickets

Each ticket is filed in the rimflow ledger with the name of this table. Each name passed `rimflow namecheck`. A check
whose file does not exist yet is written `sh -c 'test -f <file> && <command> || exit 1'`; once the file exists, the
check is the plain command, so that "could not look" (exit 3) is not read as "fails".

| order | ticket | what it builds | acceptance test |
|---|---|---|---|
| 1 | `RIMMANDRAKE_BUILD_HANDOFF_FORM_ONE_WRITER_ONE_TABLE` | `handoff_record.py` (`write`, `route`, `inbox`, `settle`, `census`, `replay`), `handoff_routes.json`, the journal, and the boundary page `design/specs/2026-12-06-pipeline-integration/boundary.md` | `cmd:python3 src/RimMandrake/rimflow/selftest_handoff_record.py`: a record with a missing field is repaired or refused by name; a closed ticket routes to `nobody` (a kept clone does not); a repeat of an unsettled record adds to `repeats` and carries the newest repair; a record after a settled one gets the next `try`; a narrow row comes before its general row; every `reason` in the list has a row in the table; each example of §3 routes as written |
| 2 | `RIMMANDRAKE_REPLAY_MEASURED_TWO_WEEKS_THROUGH_HANDOFF_ROUTER` | the replay of §8 | `cmd:python3 src/RimMandrake/rimflow/handoff_record.py replay --check`: it reads the period's Conductor-bound lines, routes each through the real `write` and `route`, and exits 0 only when the replay checks of §5 hold |
| 3 | `RIMMANDRAKE_DROP_MESSAGES_ABOUT_TICKETS_ALREADY_SETTLED` | §5.1: `whole_jobs.py` and `list_effect.py` write records with `ticket_state` | `cmd:python3 src/RimMandrake/rimflow/selftest_handoff_record_settled.py`: a job end on a closed ticket gives no Conductor record; a close that the outcome checker made gives no Conductor record; a "nothing to publish" refusal on a closed ticket gives no Conductor record |
| 4 | `RIMMANDRAKE_ROUTE_BUNDLE_REFUSALS_BY_THEIR_REFUSAL_CLASS` | §5.2: the work bundle writes a refusal record with a class; the ticket lane takes it from its inbox | `cmd:python3 src/RimMandrake/rimflow/selftest_handoff_record_bundle.py`: a `fix-unknown` refusal gives one work run of its own (try 1), then one consult run (try 2); an `owner-act` refusal gives a dated wait; a `next-version` refusal gives a block and no run |
| 5 | `RIMMANDRAKE_ROUTE_CLOSE_REFUSALS_TO_THE_REPAIR_THEY_NAME` | §5.3: `rimflow close` writes a record for each refusal and each close | `cmd:python3 src/RimMandrake/rimflow/selftest_handoff_record_close.py`: each cause of `CLOSE_CAUSES` gives a record with a non-empty `next_act`; a close gives one `done` record |
| 6 | `RIMMANDRAKE_SHAPE_UNSHAPED_TICKETS_AT_FILING_NOT_AT_CONDUCTOR` | §5.5 | `cmd:python3 src/RimMandrake/rimflow/selftest_handoff_record_shape.py`: a ticket filed with no check gives one `no-check` record to `list_dispatch` |
| 7 | `RIMMANDRAKE_RETURN_KEPT_CLONES_BY_SWEEP_NOT_BY_HAND` | §5.4 | `cmd:python3 src/RimMandrake/rimflow/selftest_handoff_record_clone.py`: three failed returns give three records, the third with `try` 3 and `to: Operations` |
| 8 | `RIMMANDRAKE_ACK_INCIDENTS_BY_THEIR_PROGRAM_NOT_BY_HAND` | §5.6 | `cmd:python3 src/RimMandrake/rimflow/selftest_handoff_record_incident.py`: a new incident gives an Operations run and no Conductor record; a refused run gives one |
| 9 | `RIMMANDRAKE_MOVE_WRITERS_TO_HANDOFF_FORM_SINGLY` | §7, the other writers | `cmd:python3 src/RimMandrake/rimflow/handoff_record.py census --check`: every writer of §7 reads `form`, `cutover` or `none`, and is live |
| 10 | `RIMMANDRAKE_RETIRE_OLD_CONDUCTOR_LINES_AFTER_LAST_WRITER_MOVES` | stop the old log lines; `run_end_wake.py` and the Conductor's page read the journal; `conductor_reads_journal` becomes true | `cmd:python3 src/RimMandrake/rimflow/handoff_record.py census --check --retired`: every writer reads `form` or `none`: no old line is left |

Ticket 1 comes first, because every other ticket uses it. Ticket 2 comes second, because it tells whether the router
gives the counts of §5 before any writer changes. Tickets 3 to 8 can then be built in any order; the order above puts
the cheapest repair first, as the card recommended. Tickets 3 to 8 each move their own writers, so ticket 9 moves only
the writers that are left.

## 7. The migration

Table 1 of `measurement.md` has 22 rows: the components that write lines to the Conductor log. Two rows are the
Conductor window and its headless runs: those lines are the Conductor's own acts, not results. The other 20 rows are
the writers that move. Some rows hold more than one file, so the writer list of `handoff_routes.json` names more than 20
writers. One row, the hand-written ask, is not a program.

**One writer at a time.** For each writer:

1. **Shadow.** The writer calls `handoff_record.write(...)` beside its old log line. The record's `text` field holds the
   old line, whole. The writer is `shadow` in the writer list, so no receiver acts on its records: the old line still
   goes to the Conductor log, and the Conductor still acts on it. Nothing that reads the log changes. One actor acts on
   each fact.
2. **Census, from each writer's own start.** `handoff_record.py census` compares each old line of the writer with the
   records. The count starts at the writer's own shadow start (`writers_since` in the table, or the time of its last
   switch), never at a fixed window: lines that the writer wrote before it shadowed are not evidence for or against
   it. An old line is matched when a record, or a repeat of a record, carries its text. It reads `old` (lines with no
   record), `partial` (some lines with no record), `both` (each line has its record), `cutover` (old lines only beside
   records to the Conductor or the user) or `form` (records only). A `NEEDS CONDUCTOR (<writer>)` line in a wording that
   `measure.py` does not know counts for the writer that its tag names.
3. **Switch, on the writer's own evidence, each day.** `handoff_record.py assess --apply` runs once a day (in
   `rm-close-check.service`, before the close check) and assesses each writer alone:
   - **Basic function** is: each old line since the start has its record, each record names a receiver that the table
     holds (no `gap`), and no receiver refused a record (it settled it with an act that starts `refused:`).
   - A shadow writer with **3 events** (records and repeats since its start) and no fault switches to `live`. Danger
     that the count guards: a writer whose shadow call sits on one branch of its code would switch on one lucky event,
     and then drop the old line of a branch that writes no record. A wrong switch costs little (a record that the
     table cannot route still goes to the Conductor, and the next assessment puts a failing writer back).
   - A writer with fewer events switches after **3 days** of shadow if none is unmatched. A writer with no event in 3
     days switches on the replay of §8 alone: the replay's checks hold and it routed none of the writer's measured lines
     to a gap.
   - **One fault holds only that writer.** It holds no other writer. The assessment that sees the fault starts the
     repair: it files one repair ticket for the writer (`RIMMANDRAKE_REPAIR_HANDOFF_WRITER_HELD_<WRITER>`, then `_2`,
     `_3` after a close; a held writer whose ticket is open gets a note), with the check `handoff_record.py assess
     --writer <writer> --check`. The list lane works the ticket, and list_effect closes it when the writer is no longer
     held. The assessment writes one record that names the fault and the ticket (`writer held in shadow, repair
     filed`, to nobody: the ticket carries the work), and writes it again only when the faults change. When the ticket
     cannot be filed, the record is `writer held in shadow`, to the Conductor by the bridge. The repair is in the
     writer's code or rules, or a router row; then `handoff_record.py writer <writer> shadow --why "repaired at <sha>"`
     starts the writer's count again, and the check holds.
   - The numbers are data: `switch_rule` in `handoff_routes.json`.

   **The switch is data, not a code commit.** The table's `writers` gives each writer its start state; each switch
   since is in `handoff_writers.json` beside the journal, and that file wins. Each writer writes its record first and
   its old line only while `handoff_record.old_line_owed(record)` is true: when the record could not be written, when the
   writer is not live, or when the record goes to the Conductor or the user (their readers move to the journal only
   with ticket 10). A receiver gets only the records that a writer wrote while it was live. Each switch and each hold
   writes one hand-off record (writer `handoff_assess`); the Conductor is not a step of the switch.

   **Back to shadow.** `handoff_record.py writer <writer> shadow --why "…"` is the one command. The assessment does it
   itself when a live writer's records **fail**: an old line since its live start that has no record (its record write
   failed), a record that routes to a `gap`, or a record that its receiver settled with an act that starts `refused:`.
   The back-to-shadow record goes to the Conductor by the bridge.

   **The relay of run ends.** A live launcher writes no `DETACHED RUN ENDED` line for a record that a program takes, so
   `run_host.relay_ends` reads the journal beside the log; else it would write the same end of a SteveDesktop run, and
   post its wake, at every beat.
4. **Retire.** Ticket 10 moves the last readers of the log (`run_end_wake.py`, `conductor_measure.py`, the Conductor's
   page) to the journal and sets `conductor_reads_journal` to true. Then the old lines stop, and the census reads `form`.

**The bridge.** A live writer that has no old line (`rimflow close`, §5.3; Operations, §5.6) still reaches the
Conductor before ticket 10: while `conductor_reads_journal` is false, `write` puts each of its records to the Conductor
as one `NEEDS CONDUCTOR (handoff <writer>)` line in the Conductor log.

**The order of the writers.** Each writer switches alone, on its own evidence (step 3). The shadow calls went in by
the measured cost of their kinds, largest first: the work bundle (`work_bundle.py`),
the ticket lane (`list_dispatch.py`), the launcher and its return step (`detached_helper.py`, `run_end_class.py`), the
outcome checker (`list_effect.py`), the job runner (`whole_jobs.py`), the incident ladder and the Ops dispatcher tick
(`incident.py`, `dispatcher.py`), the Dispatch tick (`maturation_dispatch.py`, `maturation_rescue.py`), the
outside-review lander (`outside_review_lander.py`), and then the small writers of Table 1 (the left-open
continuation, the publish watchdog, `ops_watch.py`, `account_plan.py`, `pager.py`, `overmeasure.py`, `red_dispatch.py`,
the Work Desktop door, repairs-told, and the hand-written ask). The seat restart (`seat_restart.py`) moves with the Ops
dispatcher tick, because the tick writes its lines. A hand-written ask gets the form through one command,
`handoff_record.py write`. `rimflow close` and Operations are new writers (§5.3, §5.6) and have no old line.

**A writer on SteveDesktop.** SteveDesktop has no Conductor log. A run on SteveDesktop writes its record in its run
record, and the run end step on Archmagi copies the record into the journal.

## 8. Offline simulation: yes

- **Yes.** The repair is a table and a function, and the measurement already holds two weeks of real inputs.
- **What it covers:** `handoff_record.py replay` reads every line of the period that went to the Conductor or the user,
  with the rules of `measure.py`, and leaves out the Conductor's own notes. That is 1,239 lines [measured], not only
  the 982 asking lines: the bundle refusals and the kept clones are written as `WORK BUNDLE:` and `DETACHED RUN ENDED:`
  lines, not as asks. Each line becomes a record: its writer, kind and outcome from the line's rule, its reason from its
  kind (and, for a bundle refusal or a "no check" line, from its words), and the ticket's ledger state at the line's
  time. Each record goes through the real `write` and `route`, into a scratch journal. Before each line, the replay
  settles each open record whose ticket (or incident) shows a ledger act after the record, and it writes the `done`
  record of each ledger close (§5.3).
- **The result** [measured, 2026-12-07]: 1,239 lines make 575 records; 664 lines are repeats of an unsettled record.
  The records go to: `list_dispatch` 190, Operations 112, `nobody` 104, the Conductor 90, `list_effect` 38,
  `work_router` 25, `seat_restart` 5, `owner` 5, `detached_helper` 4, `run_end_class` 2. Before the repair, all 1,239
  lines went to the Conductor or the user. Of the 90 records to the Conductor: 30 are gaps in the table (12 alarm kinds
  with no row yet, for example "Ops alarm worse" and "role over its expected day"), 23 are the decisions of row
  `decisions`, 21 are failed close-fix runs, and 16 are messages written for the Conductor.
- **What it does not cover:** whether a receiving program then does its act well. An Opus work run can still fail. That
  is shown only by the live checks of §5, over 14 days. It also cannot count what the log never held: the sweep's
  failed returns of a clone (§5.4), the settles of receivers that do not exist yet, and the inbox limit. These are
  tested in `selftest_handoff_record.py` with written histories, not by the replay.
- **The copy problem does not arise:** the replay runs the real `write` and `route` code. It copies no logic. The
  reason it reads from an old line is the replay's own table (`REASON_BY_KIND`, `REASON_BY_TEXT`): a writer that has
  moved writes its reason itself.

## 9. What this page does not cover

- Kinds that the measurement did not see, and the kinds of Table 1 outside the twenty: they get a row in the router
  table when their writer moves (§7), and no repair of their own. The replay names the 12 alarm kinds that are gaps
  today (§8).
- The inputs of most programs. The measurement could not read them (NOT LOOKED). This page routes outputs only.
- Whether a receiving program's act succeeds. That is each program's own work.
- `rimflow close` refusals before this design. The tool kept no record, so the full count before the repair stays
  NOT LOOKED.
- The work router (`design/specs/2026-12-01-work-router/`): this page sends it records. It does not change how it
  picks a machine.

## 10. The user's answers (2026-12-07, 12:51 AM PST)

1. **May an incident go first to an Operations run instead of to the Conductor?** (§5.6.) The user's answer: "Yes, an
   incident may go first to Operations."
2. **May a ticket that needs one of your five acts go to your review page instead of through the Conductor?** (§4,
   reason `owner-act`.) The user's answer: "Yes, something that needs the owner may go to his review page rather than
   Conductor." A record with a ticket goes to the ticket lane, which puts the dated wait; the ticket then shows on the
   review page. A record with no ticket goes to `owner`. The Conductor reviews the page before the user sees it.
3. **Is one Opus run, then one consult run, then the Test Pilot the right order for a ticket whose fix is unknown?**
   (§4.) The user's answer: "Yes, that is the right order."

## 11. What the Codex review changed

One Codex round read this page and `measurement.md` (2026-12-07). It returned 24 findings with concrete cases. Each was
judged by the significance rule of `src/RimMandrake/rimflow/roles/code_review.md`: a finding counts only with a concrete
case. The answer is kept outside the repo; this list says what each finding did to the page.

**Taken:**

- A closed ticket silenced its kept clone: the closed-ticket rule now spares a record about a clone or a branch.
- Two clones of one ticket were one case: the subject is now the ticket and `about` together.
- A repeat dropped a refusal whose repair had changed: a repeat now carries its newest evidence and act.
- During the migration, the old line and the new record could both start an act: a writer is `shadow` until its
  cutover, and no receiver acts on a shadow writer's records.
- A record to the Conductor from a writer with no old line (`rimflow close`) reached nobody before ticket 10: the
  bridge writes it to the Conductor log.
- Two reads of one inbox could start two runs: one reader acts on one inbox at a time, under its tick lock, and it
  settles in the tick in which it acts.
- The inbox-limit row could never match, and a pipe stop would have sent every waiting record to the Conductor: the
  limit is a rule outside the table, a row whose act is a wait has no limit, and the Conductor gets one entry for each
  late receiver.
- A run (the work bundle) cannot be the receiver of its own `files-held` record: with a ticket, the ticket lane takes
  it. A record for the user with a ticket goes to the ticket lane, which owns the wait.
- `try` never started again: it now counts in a work episode, which a close ends, and `rimflow close` writes the
  `done` record that ends it.
- Two reports of one run counted as two tries: a try is a run.
- The record had no name: each record has a unique `key`, and `settle` takes only a key. The journal holds three
  events (record, repeat, settle), under one lock.
- Example 12 did not route to the Conductor at try 1: the kind "close-fix run ended" has its own row.
- An Operations refusal was sent to the work router: the row `operations-refused` comes before every reason row.
- Example 4 looped on `no-check`: a run that ended unshaped writes `fix-unknown`.
- A successful job on an open ticket with no check fell through to the Conductor: `done` on any open ticket goes to the
  outcome checker.
- Examples 14 and 20 broke the form: an alarm may have reason `-`.
- The census compared whole lines and could not see a repeat's line: a repeat keeps its text, and the census matches
  it.
- Ticket 9 asked for `form` while §7 keeps the Conductor's old lines until ticket 10: ticket 9 now accepts `cutover`.
- The replay claimed counts that the log cannot show (the sweep's retries): §8 now names what the replay cannot count.
- Ticket 7's test asked for one record with count 3: it now asks for three records, the third with try 3.

**Refused, with the reason:**

- A closed-state snapshot could be stale when SteveDesktop copies a record later and the ticket reopened in between.
  That needs two events (a wrong close and a reopen within the copy delay). It is a rare failure: one line on the
  boundary page's DOES NOT SURVIVE.
- "A simpler design: typed results in each program's own queue." The measurement shows the faults are between
  programs (for example, 23 bundle-refused tickets had no program to take them [measured]), and the user's card chose
  one shared form. The simpler design gives up the one census and the one Conductor page.
- The findings with no concrete case (the omitted files, a corrupt journal, two writes in one instant) are lines on
  `polish.md`.

**Found while the review was merged (not by Codex):**

- The name `handoff.py` was taken (the top of this page).
- 24 of the 42 bundle-refused tickets were next-version work [measured]: the old table would have sent each to an Opus
  run. The reasons `next-version`, `held` and `other-unit` were added.
- The replay's input was the 982 asking lines; the bundle refusals and the kept clones are not asking lines. It is now
  every Conductor-bound line (§8).
- The row "close-refused, try 2 or more, to the Conductor" sent 6 items to the Conductor whose second refusal had another
  cause and no close-fix run had failed [measured, the first replay]. The row is gone: only a failed close-fix run goes
  to the Conductor.
