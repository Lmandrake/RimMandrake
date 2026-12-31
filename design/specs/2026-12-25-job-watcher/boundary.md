# Job watcher: waste after a job has started

Code: `src/RimMandrake/rimflow/job_watch.py`.
Tests: `src/RimMandrake/rimflow/selftest_job_watch.py`. Replay of the week: `src/RimMandrake/rimflow/acceptance/job_watch_replay.py`.
Lines: `RIMMANDRAKE_JOB_WATCHER_SEES_LONG_WAITS_EMPTY_QUEUES_IDLE`, `RIMMANDRAKE_JOB_WATCHER_MOVES_A_STARVED_RUN_BY_ITSELF`.
Version 1.3.1.

One small program, `rm-job-watch.timer` on Archmagi, every 5 minutes, no model call. It looks at Archmagi itself and runs its
own `runs` verb on Guardian over ssh, so there is one switch, one record and one Conductor log. It repairs three things (a
long sleep, a stopped drawing service, a starved run) and tells the Conductor the rest.

Offline simulation: yes. Every rule is a function of records, so the replay runs the same functions over old transcripts
and queue records. Only the end of a sleep and the start of a service need a live process; the tests use a real `sleep`.

## ACCEPTS

- Transcripts of live runs on Archmagi and Guardian: HanSolo runs (`~/hansolo/runs/*/metrics`), and detached runs from their records.
- What others already decide, never decided again: `long_wait.py` (what is a long wait), `game_lock.py query` (who holds
  which game), `next_step.py`'s last tick (due steps, claims, active mods), `shared_queue.look` (a run that waits while a
  game on the other machine is free), `./acct burn-mode` (allowance that ends unused), the art daemon's folders.
- `scratch/scene_telemetry/port_<port>/`: the bridge client writes one record for each process that calls a game, with the game's
  clock at its last call. The watcher reads the newest; it makes no call of its own.
- `./pipe off family:job_watch` is the off switch.

## WHEN SOMETHING IS WASTE

| case | it is waste from the time when | what the program does |
|---|---|---|
| SLEEP | one command has sat for 10 minutes and its own text sleeps for 10 minutes or more outside a loop; it does not wait for a game that another job holds | ends the sleep; the run lives on |
| SLEEP AGAIN | the run starts the same sleep again after the watcher ended it | leaves it, tells once |
| WAIT | a run that holds a game has waited more than half of its last hour on its own work (`long_wait.py`'s line), and now sits in one command for 10 minutes or more | writes one quiet row per session (NOTED), with the game days and the last sign of work, and wakes nobody; the state screen (`wake_screen.py`) shows the running ones |
| GAME DAYS | a WAIT, and one stretch of the game's clock in that command is longer than 3.5 game days | tells once per session of the run |
| WAIT HANGS | a WAIT, and for 15 minutes the command's output, the game's log, the count of game steps and the game's clock, as the run's calls read it, have not changed, and no process of the command that lasts from one look to the next has used 1% of a core | tells once per command, unless the command's own limit ends it before the next look |
| ART QUEUE EMPTY | nothing waits or draws, and the feeder timer does not run, for 10 minutes | tells once per empty time |
| ART QUEUE STOPPED | pictures wait and the drawing service has been off for 10 minutes | starts it, unless a switch or a hold covers it |
| GUARDIAN DRAWS NOTHING | pictures wait and Guardian's drawing service `rm-art-away` has been off for 10 minutes; or it runs, and Archmagi has drawn 60 pictures alone | starts it; the second is told |
| ACCOUNT | an account resets within the burn window and at least the burn floor of its week would end unused (`account_plan.numbers.burn_mode`) | tells once per reset |
| STARVED RUN | `shared_queue.look` names a run that starves while a game on the other machine is free | moves it (`shared_queue.py move RUN --to GAME --apply`, in a unit of its own), and writes one quiet MOVED row |
| MOVE FAILED | the unit of a move ended, and its output does not say MOVED | tells once, with the move's own cause; that wait is not tried again |
| GAME TAKEN | another job took the game between the look and the move, and the run was not touched | one quiet row; the next free game is tried |
| STILL STARVED | 20 minutes after a move, the run still waits the same wait | tells once; it is not moved again |
| STEP NOT TAKEN | the next step of an active mod has been due for 30 minutes and did not start | tells once per step |
| CLAIM SILENT | the claim on an active mod's step is 3 hours old and the shared HanSolo git records show no work for 3 hours | tells once per claim |
| TORN RECORDS | a file that several programs append to holds a line that is no whole record: a write covered another one | tells once per new loss, with the count and the repair (`design/specs/2026-12-25-shared-append/boundary.md`) |
| BLIND | one of these looks could not be made for 30 minutes | tells once |

## PROMISES

- **a_long_sleep_ends_and_the_run_lives.** The watcher ends only the `sleep` process of that one command. The command's next part
  runs, and the run reads in that command's own output what was ended and that it must project from a short
  measurement. A HanSolo run also gets the line in its `inbox/`.
- **a_damaged_state_file_does_not_stop_the_watch.** Its count of waits starts again and its readable cases stay. Each state file is on the
  disk before it takes the place of the old one.
- **an_unsure_sleep_is_never_ended.** With no matching process, or more than one, nothing is ended and the Conductor is told. A sleep
  that runs below `game_lock.py run` holds a game for its run, so it is never ended. When the sleep's whole length has passed, the
  command's next part works, and that is no case.
- **a_call_whose_answer_was_lost_is_closed.** A later message of the same thread (the main one, or one subagent) closes each Bash
  call of an earlier message, because the model writes it only after each call has its answer. Calls of one message stay open side
  by side, and one thread closes nothing of another. Evidence: on 2026-12-27 a full disk lost one answer, and GAME DAYS was told
  of a command that had ended 55 minutes before. In 120 transcripts with 8,480 calls no answer came after a later message, and
  the rule closed two calls, both of that full disk.
- **a_wait_for_another_jobs_game_passes.** A wait that `long_wait.LOCK_WAIT` marks is no case.
- **a_wait_on_a_held_game_is_named_once.** One row per session, however long it goes on. A run whose turn has
  ended while its script works in the game is no case: that is how a scripted check should be waited for.
- **the_five_waits_of_december_26_replay.** Of the five WAIT lines that the Conductor read on 2026-12-26 none calls. The longest
  played the two days that a review's brief orders.
- **the_ordered_days_of_play_wake_nobody.** Three days of play in one stretch are a quiet row. More than 3.5 days are told.
- **a_game_that_plays_by_its_speed_is_alive.** A script that plays by `rimworld/set_time_speed` steps nothing. The game's clock in the
  run's own calls is its sign of work. A frozen game, a loop that asks a paused game, and a dead script beside a running game still ring.
- **only_the_days_of_this_command_count.** The game time is `long_wait.py`'s own count of the steps of the game (one file per bridge
  port). A stretch is one run of the clock with no load and no set clock between; the longest one counts, so short scenes in a row
  are not added up. What passed before the watcher first saw the command is left out, so the number is at least what passed.
  Of a game that no step moved, the clock is counted. A clock that goes back, or faster than the game can play (600 ticks a second), was loaded or set: a new stretch.
- **an_unread_wait_is_never_called.** No step counted and no clock read since the command began, or an output or a log that was not found: the quiet
  row says that it could not be read. The watcher never guesses that days pass or that a command hangs.
- **a_wait_that_hangs_is_told_once.** A command that is silent but steps the game does not hang (one of the five printed nothing for
  18 minutes). A run that ends its own command has acted, and there is no case.
- **a_quiet_wait_wakes_nobody.** A wait that was quiet first is still told when it turns into one of the two bad kinds.
- **the_signs_of_a_live_command_are_read.** The output is each file that a command of the run holds open for writing, a script in the
  background included. A `mktemp` file is left out: `rb.sh` makes a new one at each call, so a loop of calls that hangs would look alive.
  A command of the run is what runs below the run's own process: a shell above it is another's.
- **a_silent_worker_is_alive.** A command whose processes work is no hang, though it prints nothing and no file that the look
  catches has changed. The sign is the processor time that each process used itself (`/proc/<pid>/stat`, no reaped child),
  over the processes that stood at both looks. The floor is `WORK_CORE`, with the readings beside it. Evidence: on
  2026-12-31 a deploy that copied some 30 files a second to a 9p drive was told as a hang; `write_bytes` does not grow there.
- **a_poller_that_does_nothing_is_still_told.** A loop's checks are new processes each time, so their processor time never
  counts, however much a check costs. Written bytes and write calls are no sign: a loop that pipes `ps` writes more than a slow worker.
- **unread_processor_time_is_not_no_work.** A process of the command that could not be read makes the quiet row say so, and
  nothing is told as hung. The first reading of a command compares with nothing: its silence is counted from there.
- **an_empty_art_queue_names_its_stopped_feeder.** The line says since when, and when the feeder comes back.
- **a_dead_art_daemon_starts_again.** Never while `./pipe` or a recorded hold stops it.
- **a_dead_away_service_starts_again.** On Guardian, over ssh, never under a `./pipe` stop. A Guardian that does not answer hides
  nothing about the daemon on Archmagi.
- **a_guardian_that_draws_nothing_is_named.** Its service runs, but no picture comes from it.
- **quota_near_its_reset_is_named.** A meter that cannot be read is no case; it is never read as zero.
- **a_step_or_claim_left_standing_is_named.** Mods off the active list are no case. A claim's line says "no sign in the shared records", never "nobody works".
- **a_lost_record_is_named.** Each tick reads only what came after the last one. Of the art registry, the line also names the command
  that writes the lost events again.
- **each_case_is_told_once.** The record of cases is the memory: a case in it is never told again.
- **a_blind_look_is_said.** A look that failed is written as COULD NOT LOOK in the reading; the other looks go on.
- **a_starved_run_is_moved_once.** The move runs in a transient unit (`rm-job-watch-move-<run>-<time>`), started through
  `control.launch_unit`, so the tick ends at once. It has no time limit (`shared_queue.py` asks for none; each of its own calls
  has one), and `KillMode=process`, so a tmux server that `start_run.sh` starts outlives it. `moves.json` keeps one record for the
  run until the wait that caused the move is over. Each move writes its output to `job_watch/moves/`.
- **one_move_for_a_game_at_a_time.** While a move is under way, neither its run nor its game gets a second one.
- **no_run_is_moved_onto_a_held_game.** Only `shared_queue.look` says which game is free: his OWNER hold, a `./pipe` stop, a kept
  game, a waiter and a closed machine all take a game out, and its `move` asks again before it acts.
- **a_failed_move_rings_with_its_cause.** A move that cannot start counts as failed. A move that was refused before any act,
  for a wait that is over, is a quiet row.
- **a_game_taken_before_the_move_is_tried_again_and_wakes_nobody.** `shared_queue.py` says so before it stops the run; the record
  of that move goes, and the next free game gets a move.
- **a_run_still_starved_20_minutes_after_its_move_rings.** The same wait is told by its `since`, which the kept place of a
  moved run carries.
- **monolith_is_never_reached.** No command of a tick names Monolith. Its claims are read from the git records on Archmagi only.
- **the_switch_stops_every_act.** While the switch is off, a tick looks at nothing, ends nothing and tells nothing.
- **hand_starts_are_recorded.** Each start by hand is one row, with whether the ledger held its ticket for 20 minutes or
  more before the start (then a program could have started it).
- **a_person_reads_the_record.** `cases.md` shows each case: time, run, kind, what was done, was it right.
- **the_week_replays.** The three cases of 2026-12-25 are each named within 15 minutes of the time when they became waste.

NEVER: stop or restart a run, or move one by any way but `shared_queue.py move` of a starved run; start a job; touch a game;
change an account line; lift a stop or a hold; write to the user.

## LIMITS

Each number ends no run. 20 minutes after a move: a game is kept for the moved run, so it needs a few minutes to claim it.
10 minutes for a sleep is `long_wait.BLIND_SLEEP_S`. A sleep below it is never cut, so a run can
always wait in shorter steps. 
3.5 game days: the danger is a run that holds a game and plays on for days that a projection gives; `long_wait.py` refuses it only at 10.
The brief of a review orders two or three days ("longer is projected, never played"), and half a day stages them.
The first line, one day, told six commands from 2026-12-26 7:14 PM to 12-27 6:10 AM PST, and its replay told a seventh. Read in their
transcripts and logs:

| run | whole length in days | what it was | waste? |
|---|---|---|---|
| IgnitionReview003 | 2.5 | the two days of play of the brief | no |
| ExpertOffers | 3.0 | bar 6, whose sheet orders "one stretch of three days" live; 7 minutes | no |
| IgnitionReview004 | 3.0 | three days on the Pyrelands, as ordered | no |
| ExpertOffersReview009 | 8.0 | the same bar 6; 2.4 days at the call, and nothing new came after the first day | yes, the last five days |
| IgnitionReview005 | 3.0 | the three-day meal watch, as ordered | no |
| FactionsReview008 | none | the command had ended; its answer was lost (repaired) | no |
| SharedBiomeEngineReview005 | 1.5 at the call | 233 switches, each with its own ticks, and the play | no |

The one waste went past three days, and at 1.8 minutes a day the look after the call (1:40 AM) would have found it over 3.5. The record shows
no waste between 1 and 3 days, so no second rule is needed there. 15 minutes
for a hang: a shorter silence is a load or a build. 3 hours for a claim: a fix pass by hand takes one to three hours, and a shorter line would name work that goes on.

## LEFT OUT

- A general paused timer: `timers_guard.py` already alarms when a timer is off and nothing will start it again. Its
  `pause --why` keeps the reason as words for a person; no program can know from the words that the reason is over, so the
  art queue's line shows them. `hold --until` ends by itself.
- A loop that waits on its run's own script is never ended, only told or noted.
- A worker that is only a shell loop of short programs (a `cp` for each file) has no process that lasts: its work reads as a
  loop's checks do, so its output or its files must speak. One long process that waits and also works above the floor in each
  look (a server beside a dead script) hides the hang.
- Whether a short measurement would give the result: no program can know it from the records. The GAME DAYS line asks it.
- One long process that plays by the game's speed and prints nothing writes its record only at its end: until then it looks like a hang.
  HanSolo's `rb.sh` makes one process for each call, so its scripts are seen.
- Another job that reads the same game beside a dead script hides the hang while the game runs on. The lock keeps other jobs out of a held game.
- Runs of the test lane and of Codex: `run_alive.py` looks at them.

## REPLAY

The week to 2026-12-25 5 PM PST, looked at every 5 minutes with `job_watch_replay.py`: 1017 sessions on the two machines.

| kind | cases in the week | what would have happened |
|---|---|---|
| SLEEP | 69 (47 in HanSolo runs, 22 in detached runs) | the sleep ends |
| SLEEP AGAIN | 2 | one line |
| WAIT | 48, HanSolo runs only (no history shows which detached run held a game) | one line |

The three cases of 2026-12-25, all PST:

- The art queue was empty from Dec 24 1:17 PM. It is named at 1:30 PM, 13 minutes later. The person found it a day later.
- Contagion is named as WAIT at 12:10 PM; its sleeps end at 1:10, 1:55, 2:20, 2:50 and 3:05 PM.
- Expert Offers is named as WAIT at 1:25, 3:30 and about 7:20 AM; its sleeps end at 11:15 AM, 12:00, 12:35 and 1:00 PM.

Ten cases were taken by a seeded random draw, five SLEEP and five WAIT, and read in their transcripts:

- SLEEP: 0 of 5 false. Each run slept on a script or helper that it had started itself. In two of them the script had already
  finished or finished within a minute while the sleep went on for up to 9 more minutes.
- WAIT: 3 of 5 false. A script of real checks ran for 13, 19 and 24 minutes (ShipStory, LanternDeepsReview004, Bestiary).
  The two right ones sat for 30 and 38 minutes: a street watched hour by hour until its script's own time limit, and the same
  walk repeated ten times with one result.

Since version 1.1.0 such a wait is a quiet row, and only GAME DAYS and WAIT HANGS call. The week was not replayed
with them, because no history of the count of game steps is kept.

So WAIT was the weak kind: 48 lines a week, and about half of them may be needless (a sample of five, so a rough share).
It only tells; it ends nothing. In the sample, a line of 30 minutes in one command separates right from false. Five
cases are too few to move the line; the live record decides it.
