# One hand-off form and one route for each measured fault: the design

Item `RIMMANDRAKE_DESIGN_PIPELINE_HANDOFF_ONE_FORM_ONE_PAGE`, steps 2 and 3 of the pipeline integration. Step 1 is the
measurement, `measurement.md` and `components.json` beside this page. This page designs. It changes no code and files no
ticket. The user reviews this page once. Then the tickets in §6 are filed and built.

Design Version of this design: 0.1.0.

Each number on this page comes from `components.json`. A sentence or table row that holds such numbers ends with
[measured]. The period of the measurement is 2026-11-22 to 2026-12-06 (Pacific). A **case** is one ticket (or one
incident); when a program wrote several lines about the same ticket, the ticket counts as one case.

## 1. The problem in five lines

- The programs of the pipeline do not tell each other what happened. Each program writes a line of free text into one
  log, `D:\ClaudeWork\rimmandrake\conductor\log.md`, and the Conductor reads that log.
- In the period, 982 lines asked for the Conductor, and 389 lines reported that another program had failed
  [measured].
- Some lines need nothing: they are about tickets that are already closed. Other lines need a program, but no program
  reads them, so the ticket waits for a hand. The longest waits are about 8 to 11 days at the median (203 h to 254 h)
  [measured].
- The repair has two parts. First, every program writes its result in one small fixed form (a **hand-off record**).
  Second, one table (the **router**) says which program receives each kind of record.
- The Conductor receives a record only when no program can act on it, or when the table has no row for the record's
  kind yet. The Conductor's page counts the second group as gaps in the table, so that each gap gets a row.

## 2. Words used on this page

Each new word is defined here once.

- **Writer:** the program that writes a hand-off record. Example: `list_dispatch.py`, the ticket lane.
- **Hand-off record:** one line of JSON in the form of §3. It says what one program finished, refused or saw.
- **Receiver:** the program (or the Conductor, or the user) that must act on a hand-off record next.
- **Router:** one table, from a record's kind and reason to its receiver (§4), and one function that reads the table.
- **Inbox:** the hand-off records whose receiver is one program and that nobody has settled yet.
- **Settled (a record):** the receiver did the next act, or the record needs nothing more. A settled record leaves
  every inbox. The word "settled" is used only for records on this page.
- **Closed (a ticket):** the ticket's ledger state is `done`, `dropped` or `superseded`.
- **Journal:** the one file that holds every hand-off record: `D:\ClaudeWork\rimmandrake\dispatcher\handoffs.jsonl`.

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
| `writer` | the program whose result it is | a program's file name without `.py`, from the writer list in §7 (for example `list_effect`) |
| `ticket` | the ticket that the record is about | an item ID, or `none` |
| `kind` | what kind of result | one name from the kind list: the `kind` names of `log_outputs` in `components.json` (the twenty below are among them). A new kind is added to the list with its router row |
| `to` | the receiver | a program from the receiver column of §4 (`list_dispatch`, `list_effect`, `work_router`, `run_end_class`, `detached_helper`, `seat_restart`, `Operations`, or the writer itself), or `Conductor`, `owner` or `nobody`. The router fills this field; the writer does not choose it |
| `next_act` | the next act of the receiver | one command line, or one sentence when no command exists |
| `outcome` | the shape of the result | `done`, `refused`, `failed`, `alarm` or `info` |
| `reason` | why the writer could not finish the work itself | one class from the reason list below, or `-` when `outcome` is `done` or `info` |
| `about` | the subject when `ticket` is `none` | `incident:<id>`, `run:<unit>`, `clone:<path>`, `seat:<SEAT>`, `mod:<Mod>`, `branch:<name>` |
| `ticket_state` | the ledger state of the ticket, read by the writer just before it wrote the record | `open` (any state that is not closed), `done`, `dropped`, `superseded`, or `none` |
| `try` | which try this is on the ticket for this reason | 1, 2, 3 ... The router fills it: the count of earlier records in the journal with the same `ticket` and `reason`, settled ones included, plus 1 |
| `repeats` | how many times the writer wrote the same unsettled record again | 0, 1, 2 ... The router fills it (§4, "one record for each case") |
| `at` | the time of writing | UTC, ISO form |
| `evidence` | where to read more | one path or one ID |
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
becomes. The receiver in each row is the receiver after the repair (§4).

The writer column names the program whose result it is. That program writes the record after the move. Today, in
four rows, another program writes the line: the Ops dispatcher tick (`dispatcher.py`) writes rows 15 to 17 and 19 for
the incident ladder and the seat restart, and the Dispatch tick writes row 20 for `maturation_rescue.py`. In row 2, the
measurement names the run end step; the code that writes the line is the return step in `detached_helper.py`.

| # | kind (its line, shortened) | writer | ticket or about | outcome, reason | to | next act |
|---|---|---|---|---|---|---|
| 1 | bundle refused or stopped: `WORK BUNDLE: ... RIMMANDRAKE_WRITE_REVIEW_BRIEF_CALIBRATE_ON_THIRTY_FIVE_CLAIMS refused: REFUSED BY BUNDLE: the fix is unknown after a real attempt` | `work_bundle` | `RIMMANDRAKE_WRITE_REVIEW_BRIEF_CALIBRATE_ON_THIRTY_FIVE_CLAIMS` | refused, `fix-unknown` | `list_dispatch` | launch one work run of its own on Opus, with the bundle's notes |
| 2 | clone kept, not returned: `... RIMMANDRAKE_DRIVE_PYRELANDS_IN_GAME_ACCEPTANCE_VISIT_FOUR: clone ... KEPT ... its bundle or its removal failed` | `detached_helper` (return step) | the item; about `clone:<path>` | failed, `clone-kept` | `detached_helper` sweep | return the clone again; after the third failure, the record goes to Operations |
| 3 | run ended: killed by a pipe stop: `... RIMMANDRAKE_UNBLOCK_FLOWWORKS_MOAT_RAID_TWELVE_STEWARD_RUNS_SPENT ...: killed by pipe stop --kill` | `detached_helper` | `RIMMANDRAKE_UNBLOCK_FLOWWORKS_MOAT_RAID_TWELVE_STEWARD_RUNS_SPENT` | failed, `killed-by-stop` | `list_dispatch` | void the run; launch again when the stop is lifted |
| 4 | shape run ended, still no check and no route: `RIMMANDRAKE_SORT_OLD_BUILT_ITEMS_CHECK_REVERTS_BEFORE_CLOSING_212 ... Shape run ... ended and the item still has neither` | `list_dispatch` | `RIMMANDRAKE_SORT_OLD_BUILT_ITEMS_CHECK_REVERTS_BEFORE_CLOSING_212` | failed, `no-check` | `list_dispatch` | one Opus work run that shapes the ticket and does the work (§5.5) |
| 5 | run ended: outcome unknown (no exit read): `... RIMMANDRAKE_BUILD_LOAD_CROSSING_ACT_REBINDS_ALIASES ... on stevedesktop: unknown (- -)` | `detached_helper` | `RIMMANDRAKE_BUILD_LOAD_CROSSING_ACT_REBINDS_ALIASES` | failed, `no-result` | `run_end_class` | read the remote end from `host_end.result` in the run record |
| 6 | check holds, close refused, "nothing to publish": `RIMMANDRAKE_WRITE_LIST_PIPELINE_GOAL_INTO_SAME_FILE_AGAIN ... is already done` | `list_effect` | `RIMMANDRAKE_WRITE_LIST_PIPELINE_GOAL_INTO_SAME_FILE_AGAIN` | refused, `already-closed` | `nobody` | none. (When the ticket is not closed, the same kind takes reason `close-refused` and the route of row 9.) |
| 7 | run ended with no LEFT OPEN note, check fails: `RIMMANDRAKE_REWRITE_TOOL_TRAPS_KEEP_EVERY_MEASUREMENT ... ended with no LEFT OPEN` | `list_dispatch` | `RIMMANDRAKE_REWRITE_TOOL_TRAPS_KEEP_EVERY_MEASUREMENT` | failed, `fix-unknown` | `list_dispatch` | one work run of its own on Opus, with the first run's notes |
| 8 | job ended: done: `OPS_RESTART_UNSTICK_BENCH_YCVY_ZEXY on SteveDesktop: done ... the outcome check already holds` | `whole_jobs` | `OPS_RESTART_UNSTICK_BENCH_YCVY_ZEXY` | done, `-` | `list_effect` (or `nobody` if the ticket is closed) | close the ticket on its outcome check |
| 9 | check holds, close refused: owed criterion: `RIMMANDRAKE_SHRINK_STEVEDESKTOP_CLONES_FOUR_FILL_ITS_EIGHTY_GIG ... guard this fix died 2 time(s)` | `list_effect` | `RIMMANDRAKE_SHRINK_STEVEDESKTOP_CLONES_FOUR_FILL_ITS_EIGHTY_GIG` | refused, `close-refused` | `list_dispatch` | one close-fix run whose brief is the refusal's own repair, `rimflow guard ...` |
| 10 | work runs ended, check still fails: `RIMMANDRAKE_SLIM_TICK_MEMORY_PAGE_BUILD_HITS_ONE_GIG_TICK_TOOK_FIVE_MIN ... 2 Work runs ... ended and the check still fails` | `list_dispatch` | that item | failed, `fix-unknown` (try 2) | `list_dispatch` | one consult run that reads both runs' notes |
| 11 | no outcome check and no route: `CANON_DRAIN_1: ... neither an outcome check nor a route \| not recovered: 2 launches in a row never started` | `list_dispatch` | `CANON_DRAIN_1` | refused, `launch-failed` | `work_router` | give the ticket another machine. (This line shows why the reason matters: the kind says "no check", but the real block was a launch. A ticket of this kind whose only fault is the missing check takes reason `no-check`, §5.5.) |
| 12 | close-fix run ended, close still refused: `OPS_WRAPUP_DRAIN_DEBRIS_PILES_UP_OCTB ... rimflow close still refuses (a guard)` | `list_dispatch` | `OPS_WRAPUP_DRAIN_DEBRIS_PILES_UP_OCTB` | refused, `close-refused` | `Conductor` | read the guard's refusal and its repair (no program has a second repair) |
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

The router is one table, `src/RimMandrake/rimflow/handoff_routes.json`, and one function, `handoff.route(record)`. The
function reads the table from the top. The first row that matches the record gives `to` and the start of `next_act`.
For that reason, each narrow row (a third try, a run that already failed) comes before the general row of the same
reason. A record that matches no row goes to the Conductor, and the Conductor's page counts it as a gap in the table.

Two rules come before the table:

- **A closed ticket goes to nobody.** When `ticket_state` is `done`, `dropped` or `superseded`, `to` is `nobody`. The
  record is kept in the journal. Nobody is told. (This is the repair of §5.1.)
- **One record for each case.** When a writer writes a record with the same `ticket` (or `about`), `kind` and `reason`
  as a record that is not settled yet, the router adds one to that record's `repeats` and writes no new record. Nobody is
  told again. In the period, the outside-review lander wrote 49 lines about 5 cases [measured]. A record that comes
  after the earlier record was settled is a new record, and its `try` is one higher. The routes by try below read `try`.

| reason or kind (first match wins) | receiver | the receiver's act |
|---|---|---|
| `outcome: done`, open ticket with an outcome check | `list_effect` | run the check; close the ticket when it holds |
| `outcome: done` with no ticket, or `outcome: info` | `nobody` | none (the journal keeps it) |
| `fix-unknown`, try 3 or more, or the fault needs live observation | `list_dispatch` | `rimflow pilot <ID>` (the Test Pilot) |
| `fix-unknown`, try 2 | `list_dispatch` | one consult run |
| `fix-unknown`, try 1 | `list_dispatch` | one work run of its own on Opus; its brief holds the earlier run's notes |
| `no-tool` or `launch-failed` | `work_router` | give the ticket another machine, provider or game |
| `files-held` | the writer itself | wait until the other run ends, then try again; nobody is told |
| `owner-act` | `owner` | a dated wait on the ticket that names the act; the record shows on the user's review page |
| `other-mod` | `list_dispatch` | move the ticket to the mod whose code changes (the one-home rule), then offer it again |
| `independent` | `list_dispatch` | one run that did not make the work reads it |
| `no-check` | `list_dispatch` | one work run that shapes the ticket and then does the work |
| `close-refused`, try 2 or more (the close-fix run did not help) | `Conductor` | read the refusal and the close-fix run's notes; repair the gate or the ticket |
| `close-refused`, try 1 | `list_dispatch` | one close-fix run whose brief is the refusal's own repair (`next_act`) |
| `killed-by-stop` | `list_dispatch` | void the run; launch again when `pipe on` lifts the stop |
| `killed-system` | `list_dispatch` | void the run (no try is spent); launch once again |
| `no-result` | `run_end_class` | read the result again from every place a result can be (`result`, `host_end.result`) |
| `clone-kept`, try 3 or more | `Operations` | a fresh Operations run returns the clone or names what holds it |
| `clone-kept`, try 1 or 2 | `detached_helper` (its sweep) | return the clone again at the next sweep |
| `unacked` (an incident) | `Operations` | a fresh Operations run reads the incident and writes its plan |
| `outcome: alarm` with a program answer in `alarm_routes.json` | that program | the answer that `alarm_routes.json` already names |
| kinds "a run long on one check" and "rescue proposed" | `Conductor` | a decision that no program makes today |
| a record that stays in a program's inbox past its limit | `Conductor` | the receiving program did not act: repair that program |

**The limit for a record in an inbox.** The danger: a record stays forever in the inbox of a program that has stopped.
The evidence: tickets waited 200 h and more at the median with no program reading them (rows 1, 2, 4, 5 of the
measurement) [measured]. The limit: 10 times the receiver's longest measured tick or run. Until that is measured, the
limit is 24 h. When the limit stops a record, the record goes to the Conductor with the words "the receiver did not act".

**Where a program reads its inbox.** Each receiver reads its inbox at its own tick: `handoff.py inbox <program>`. It
settles a record with `handoff.py settle <key> --by <program> --act "<what it did>"`. The Conductor's page is generated
from the records with `to: Conductor` that are not settled, by one rule.

## 5. One route for each measured fault

Each route says what happens today, what happens after the repair, and the check that shows the repair. "Today" means
the code on origin/main when this page was written. Two faults already have a part repaired since the period began. The
route says so.

### 5.1 Messages about tickets that are already closed

- **Measured:** 72 messages in the period: 39 tickets (cases) whose "job ended: done" line came after the ticket was
  closed, 28 outcome checker lines that reported a close that the checker itself had made, and 5 tickets (cases) whose
  "nothing to publish" refusal came after the ticket was closed [measured]. Each one cost the Conductor a read, and
  nothing else.
- **Today:** `whole_jobs.py` writes "job ended: done" for each job, also when the ticket is closed. `list_effect.py`
  tells the Conductor about a close that worked. Since 2026-11-24, `list_effect.py` reads "is already done" as a close,
  not as a refusal (commit `b8d87fe51b8`). The other two writers do not read the ticket's state.
- **After:** each writer reads the ticket's state just before it writes, and puts it in `ticket_state`. The router sends
  a record about a closed ticket to `nobody`. The outcome checker writes a close that worked as `outcome: done`, so
  the router sends it to `nobody` too.
- **Check:** `handoff.py replay` over the period (§8) sends 0 of the 72 records to the Conductor. Live: in the 14 days
  after the move, the Conductor's page shows 0 records whose `ticket_state` is closed.

### 5.2 Tickets that a work bundle refused, which no program takes

- **Measured:** 40 lines, 39 tickets, 23 still waiting at the end of the period, median wait 212.2 h [measured].
- **Today:** the work bundle writes a `REFUSED BY BUNDLE:` note on the ticket. The ticket lane then stops the ticket
  and writes "read the refusal, then act on its reason" for the Conductor (`list_dispatch.py`, the `bundle_refused`
  branch). No program reads the reason.
- **After:** the bundle writes its refusal as a record with a `reason` from the reason list. It uses the same classes
  that `filing_gate.py` uses for `--not-now`, so a bundle cannot refuse without a class. The router sends the ticket on
  by its reason (§4): a work run of its own on Opus, then a consult run, then the Test Pilot for `fix-unknown`; the work router for
  `no-tool`; a dated wait for `owner-act`; and so on. The ticket lane no longer stops on a bundle refusal.
- **Check:** replay: each of the 39 refused tickets gets a program receiver, and 0 go to the Conductor. Live: in the 14
  days after the move, no ticket that a bundle refused waits more than the inbox limit with no run and no wait.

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
- **After:** `rimflow close` becomes a writer. Each refusal writes a record with reason `close-refused` and `next_act`
  set to the refusal's own repair. (The standing ruling "A refusal carries its path to pass" already requires the
  repair in the refusal.) A refusal on a closed ticket goes to `nobody` (§5.1): 5 of the 29 items [measured]. Every
  other refusal, the other 24 "nothing to publish" items included, takes reason `close-refused`. The close-fix run gets
  the repair as its brief. When the repair needs a guard test shown failing (`rimflow guard`), the brief says that one act and nothing
  else. Only when the close-fix run ends and the close still refuses does the Conductor receive it, with both the
  refusal and the run's notes.
- **Check:** a selftest feeds each cause of `CLOSE_CAUSES` to `rimflow close` on a test ledger and reads a record with
  a non-empty `next_act` for each. Replay: of the 41 items, only the items where a close-fix run already failed go to
  the Conductor. Live: over 14 days, the count of "close refused, check holds" records that go to the Conductor is
  lower than the period's 18 lines of row 12 [measured].

### 5.4 Kept clones that nobody returns

- **Measured:** 17 lines, 13 tickets (cases), 8 tickets still open at the end, median wait 253.63 h [measured]. The last line of
  this kind was on 2026-11-26. The wait counts until the first ledger act on the ticket, not until the clone was returned:
  the time to return a clone is NOT MEASURED.
- **Today:** the return step writes "clone KEPT" to the Conductor log. The sweep of `detached_helper.py` tries again to
  return each clone whose record has no `returned` time. Nobody is told when the sweep fails again, and no program
  counts the failures.
- **After:** the return step writes a record with reason `clone-kept` and `about: clone:<path>`. The sweep is its
  receiver. The sweep settles the record at each try. When the try fails, the sweep writes a new record, so `try`
  counts the returns. After the third failed return, the record goes to Operations, with the failure text of each try. The `disk.pool_breach` alarm stays as it is.
- **Check:** a selftest with a fake eviction that fails three times reads three records, the last with `try` 3 and
  `to: Operations`. Live: `handoff.py inbox detached_helper` holds no `clone-kept` record older than the inbox limit, and the
  run records hold no finished run with no `returned` time older than the limit.

### 5.5 Tickets filed with no check and no route

- **Measured:** 64 lines: 60 "no outcome check and no route" on 21 tickets (median wait 5.06 h) and 4 "shape run
  ended, still no check" on 4 tickets (median wait 218.67 h, 3 still open) [measured].
- **Today:** since 2026-12-01, the work run shapes a ticket in the same run (commit `bd7dd3de286`). The ticket lane
  still writes "no program can close it; it has neither an outcome check nor a route" when a ticket has neither, and
  the Conductor is told. Some of these lines are not about the shape: the example `CANON_DRAIN_1` had two launches that
  never started.
- **After:** the ticket lane writes a record with the real reason. A ticket with no check gets reason `no-check`, and
  its receiver is the ticket lane itself: one work run whose first act is `rimflow shape`, then the work. When the
  reason is a failed launch, the receiver is the work router (§4). When that run ends with no shape and no close, the
  next record has reason `fix-unknown` and takes the route of §5.2. At filing, `rimflow file` with no `--effect` and no
  route files the ticket (a missing check is a fault of form) and writes a `no-check` record, so the ticket lane takes
  it at its next tick.
- **Check:** replay: of the 21 + 4 tickets, 0 go to the Conductor. A selftest files a ticket with no `--effect` on a
  test ledger and reads one `no-check` record to `list_dispatch`. Live: in 14 days, no ticket waits with no check, no
  route and no run longer than the inbox limit.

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
- **After:** an incident's first reader is a fresh Operations run, not the Conductor. The run's own end record (kind
  "incident read", with its plan and its trigger line) is the acknowledgement. No one types `ack`. The incident clerk
  then watches the trigger line, as it does today. An incident whose readings are back in the normal range before the
  first run closes with no record to anyone. The Conductor receives an incident only when the Operations run ends with
  `outcome: refused` (it could not act), or when the incident reaches the user's rung.
- **Check:** a selftest of the ladder: a new incident gives one Operations run and no Conductor record; a run end with
  a plan acknowledges the incident; a run end with `refused` gives one Conductor record. Live: over 14 days, the count of
  `rimflow ack` events by a hand falls from the period's 129 [measured] to the count of incidents where Operations
  refused. (A timer's `ack` also counts in the period's 129, so the live count reads hand acts by run unit.)

## 6. The build order, as tickets

None of these tickets is filed yet. Each name passed `rimflow namecheck`. Each acceptance test fails today, because the
files it names do not exist yet.

| order | ticket | what it builds | acceptance test |
|---|---|---|---|
| 1 | `RIMMANDRAKE_BUILD_HANDOFF_FORM_ONE_WRITER_ONE_TABLE` | `handoff.py` (`write`, `route`, `inbox`, `settle`, `census`, `replay`), `handoff_routes.json`, the journal, and the boundary page `design/specs/2026-12-06-pipeline-integration/boundary.md` | `cmd:python3 src/RimMandrake/rimflow/selftest_handoff.py`: a record with a missing field is repaired or refused by name; a closed ticket routes to `nobody`; a repeat of an unsettled record adds to `repeats`; a record after a settled one gets the next `try`; a narrow row comes before its general row; every `reason` in the list has a row in the table |
| 2 | `RIMMANDRAKE_REPLAY_MEASURED_TWO_WEEKS_THROUGH_HANDOFF_ROUTER` | the replay of §8 | `cmd:python3 src/RimMandrake/rimflow/handoff.py replay --check`: it reads the period's lines, routes each through the real `handoff.route`, and exits 0 only when the counts of §5's replay checks hold |
| 3 | `RIMMANDRAKE_DROP_MESSAGES_ABOUT_TICKETS_ALREADY_SETTLED` | §5.1: `whole_jobs.py` and `list_effect.py` write records with `ticket_state` | `cmd:python3 src/RimMandrake/rimflow/selftest_handoff_settled.py`: a job end on a closed ticket gives no Conductor record; a close that the outcome checker made gives no Conductor record; a "nothing to publish" refusal on a closed ticket gives no Conductor record |
| 4 | `RIMMANDRAKE_ROUTE_BUNDLE_REFUSALS_BY_THEIR_REFUSAL_CLASS` | §5.2: the work bundle writes a refusal record with a class; the ticket lane takes it from its inbox | `cmd:python3 src/RimMandrake/rimflow/selftest_handoff_bundle.py`: a `fix-unknown` refusal gives one work run of its own (try 1), then one consult run (try 2); an `owner-act` refusal gives a dated wait |
| 5 | `RIMMANDRAKE_ROUTE_CLOSE_REFUSALS_TO_THE_REPAIR_THEY_NAME` | §5.3: `rimflow close` writes a record for each refusal | `cmd:python3 src/RimMandrake/rimflow/selftest_handoff_close.py`: each cause of `CLOSE_CAUSES` gives a record with a non-empty `next_act` |
| 6 | `RIMMANDRAKE_SHAPE_UNSHAPED_TICKETS_AT_FILING_NOT_AT_CONDUCTOR` | §5.5 | `cmd:python3 src/RimMandrake/rimflow/selftest_handoff_shape.py`: a ticket filed with no check gives one `no-check` record to `list_dispatch` |
| 7 | `RIMMANDRAKE_RETURN_KEPT_CLONES_BY_SWEEP_NOT_BY_HAND` | §5.4 | `cmd:python3 src/RimMandrake/rimflow/selftest_handoff_clone.py`: three failed returns give one record, count 3, to Operations |
| 8 | `RIMMANDRAKE_ACK_INCIDENTS_BY_THEIR_PROGRAM_NOT_BY_HAND` | §5.6 | `cmd:python3 src/RimMandrake/rimflow/selftest_handoff_incident.py`: a new incident gives an Operations run and no Conductor record; a refused run gives one |
| 9 | `RIMMANDRAKE_MOVE_WRITERS_TO_HANDOFF_FORM_SINGLY` | §7, the other writers | `cmd:python3 src/RimMandrake/rimflow/handoff.py census --check`: every writer of §7 reads `form` |
| 10 | `RIMMANDRAKE_RETIRE_OLD_CONDUCTOR_LINES_AFTER_LAST_WRITER_MOVES` | stop the old log lines; `run_end_wake.py` and the Conductor's page read the journal | `cmd:python3 src/RimMandrake/rimflow/handoff.py census --check --retired`: no writer writes an old line for a record whose `to` is not the Conductor |

Ticket 1 comes first, because every other ticket uses it. Ticket 2 comes second, because it tells whether the router
gives the counts of §5 before any writer changes. Tickets 3 to 8 can then be built in any order; the order above puts
the cheapest repair first, as the card recommended. Tickets 3 to 8 each move their own writers, so ticket 9 moves only
the writers that are left.

## 7. The migration

Table 1 of `measurement.md` has 22 rows: the components that write lines to the Conductor log. Two rows are the
Conductor window and its headless runs: those lines are the Conductor's own acts, not results. The other 20 rows are
the writers that move. Some rows hold more than one file, so the list below names more than 20 files. One row, the
hand-written ask, is not a program.

**One writer at a time.** For each writer:

1. The writer calls `handoff.write(...)` beside its old log line. The record's `text` field holds the old line, whole.
   The old line still goes to the Conductor log. Nothing that reads the log changes.
2. `handoff.py census` compares, for 7 days, each old line of the writer with the records. It reads `old` (lines with
   no record), `both` (each line has its record) or `form` (records only).
3. When the census reads `both` for 7 days, the writer stops its old line for each record whose `to` is not the
   Conductor. Records with `to: Conductor` still write the old line until ticket 10.
4. Ticket 10 moves the last readers of the log (`run_end_wake.py`, `conductor_measure.py`, the Conductor's page) to the
   journal. Then the old lines stop.

**The order of the writers.** By the measured cost of their kinds, largest first: the work bundle (`work_bundle.py`),
the ticket lane (`list_dispatch.py`), the launcher and its return step (`detached_helper.py`, `run_end_class.py`), the
outcome checker (`list_effect.py`), the job runner (`whole_jobs.py`), the incident ladder and the Ops dispatcher tick
(`incident.py`, `dispatcher.py`), the Dispatch tick (`maturation_dispatch.py`, `maturation_rescue.py`), the
outside-review lander (`outside_review_lander.py`), and then the small writers of Table 1 (the left-open
continuation, the publish watchdog, `ops_watch.py`, `account_plan.py`, `pager.py`, `overmeasure.py`, `red_dispatch.py`,
the Work Desktop door, repairs-told, and the hand-written ask). The seat restart (`seat_restart.py`) moves with the Ops
dispatcher tick, because the tick writes its lines. A hand-written ask gets the form through one command,
`handoff.py write`. `rimflow close` is a new writer (§5.3) and has no old line.

**A writer on SteveDesktop.** SteveDesktop has no Conductor log. A run on SteveDesktop writes its record in its run
record, and the run end step on Archmagi copies the record into the journal.

## 8. Offline simulation: yes

- **Yes.** The repair is a table and a function, and the measurement already holds two weeks of real inputs.
- **What it covers:** `handoff.py replay` turns each of the period's 982 asking lines into a record by the rules of
  `measure.py`, reads the ticket's ledger state at the line's time, and routes each record through the real
  `handoff.route` and the real `handoff_routes.json`. It counts the records that go to the Conductor, to each program
  and to nobody, before and after. A fake clock runs the inbox limit.
- **What it does not cover:** whether a receiving program then does its act well. An Opus work run can still fail. That
  is shown only by the live checks of §5, over 14 days.
- **The copy problem does not arise:** the replay runs the real router code. It copies no logic.

## 9. What this page does not cover

- Kinds that the measurement did not see, and the kinds of Table 1 outside the twenty: they get a row in the router
  table when their writer moves (§7), and no repair of their own.
- The inputs of most programs. The measurement could not read them (NOT LOOKED). This page routes outputs only.
- Whether a receiving program's act succeeds. That is each program's own work.
- `rimflow close` refusals before this design. The tool kept no record, so the full count before the repair stays
  NOT LOOKED.
- The work router (`design/specs/2026-12-01-work-router/`): this page sends it records. It does not change how it
  picks a machine.

## 10. Open questions for the user

1. **May an incident go first to an Operations run instead of to the Conductor?** (§5.6.) Today the policy puts the
   Conductor at rung 1. Recommendation: yes. Seat BENCH acknowledged 124 incidents in two weeks, at a median of under
   0.1 h after the escalation [measured]. Whether each one needed a decision was not measured; an Operations run that
   cannot act still sends the incident to the Conductor.
2. **May a ticket that needs one of your five acts go to your review page instead of through the Conductor?** (§4,
   reason `owner-act`.) Recommendation: yes. The Conductor reviews the page before you see it, as today.
3. **Is one Opus run, then one consult run, then the Test Pilot the right order for a ticket whose fix is unknown?**
   (§4.) Recommendation: yes. Each step is a run that already exists today; the order spends the cheapest first.
