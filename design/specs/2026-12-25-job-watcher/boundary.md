# Job watcher: waste after a job has started

Code: `src/RimMandrake/rimflow/job_watch.py`.
Tests: `src/RimMandrake/rimflow/selftest_job_watch.py`. Replay of the week: `src/RimMandrake/rimflow/acceptance/job_watch_replay.py`.
Line: `RIMMANDRAKE_JOB_WATCHER_SEES_LONG_WAITS_EMPTY_QUEUES_IDLE`. Version 1.0.0.

One small program, `rm-job-watch.timer` on Archmagi, every 5 minutes, no model call. It looks at Archmagi itself and runs its
own `runs` verb on Guardian over ssh, so there is one switch, one record and one Conductor log. It repairs two things and
tells the Conductor the rest.

Offline simulation: yes. Every rule is a function of records, so the replay runs the same functions over old transcripts
and queue records. Only the end of a sleep and the start of a service need a live process; the tests use a real `sleep`.

## ACCEPTS

- Transcripts of live runs on Archmagi and Guardian: HanSolo runs (`~/hansolo/runs/*/metrics`), and detached runs from their records.
- What others already decide, never decided again: `long_wait.py` (what is a long wait), `game_lock.py query` (who holds
  which game), `next_step.py`'s last tick (due steps, claims, active mods), `shared_queue.look` (a run that waits while a
  game on the other machine is free), `./acct demand` (allowance that ends unused), the art daemon's folders.
- `./pipe off family:job_watch` is the off switch.

## WHEN SOMETHING IS WASTE

| case | it is waste from the time when | what the program does |
|---|---|---|
| SLEEP | one command has sat for 10 minutes and its own text sleeps for 10 minutes or more outside a loop; it does not wait for a game that another job holds | ends the sleep; the run lives on |
| SLEEP AGAIN | the run starts the same sleep again after the watcher ended it | leaves it, tells once |
| WAIT | a run that holds a game has waited more than half of its last hour on its own work (`long_wait.py`'s line), and now sits in one command for 10 minutes or more | tells once per session of the run |
| ART QUEUE EMPTY | nothing waits or draws, and the feeder timer does not run, for 10 minutes | tells once per empty time |
| ART QUEUE STOPPED | pictures wait and the drawing service has been off for 10 minutes | starts it, unless a switch or a hold covers it |
| ACCOUNT | an account resets within the burn window and at least the burn floor of its week would end unused (`account_plan.numbers.burn_mode`) | tells once per reset |
| FREE GAME | `shared_queue.look` names a run that starves while a game is free | tells once per wait |
| STEP NOT TAKEN | the next step of an active mod has been due for 30 minutes and did not start | tells once per step |
| CLAIM SILENT | the claim on an active mod's step is 3 hours old and the shared HanSolo git records show no work for 3 hours | tells once per claim |
| BLIND | one of these looks could not be made for 30 minutes | tells once |

## PROMISES

- **a_long_sleep_ends_and_the_run_lives.** The watcher ends only the `sleep` process of that one command. The command's next part
  runs, and the run reads in that command's own output what was ended and that it must project from a short
  measurement. A HanSolo run also gets the line in its `inbox/`.
- **an_unsure_sleep_is_never_ended.** With no matching process, or more than one, nothing is ended and the Conductor is told. When the sleep's whole length has passed, the
  command's next part works, and that is no case.
- **a_wait_for_another_jobs_game_passes.** A wait that `long_wait.LOCK_WAIT` marks is no case.
- **a_wait_on_a_held_game_is_named_once.** One line per session, however long it goes on. A run whose turn has
  ended while its script works in the game is no case: that is how a scripted check should be waited for.
- **an_empty_art_queue_names_its_stopped_feeder.** The line says since when, and when the feeder comes back.
- **a_dead_art_daemon_starts_again.** Never while `./pipe` or a recorded hold stops it.
- **quota_near_its_reset_is_named.** A meter that cannot be read is no case; it is never read as zero.
- **a_step_or_claim_left_standing_is_named.** Mods off the active list are no case. A claim's line says "no sign in the shared records", never "nobody works".
- **each_case_is_told_once.** The record of cases is the memory: a case in it is never told again.
- **a_blind_look_is_said.** A look that failed is written as COULD NOT LOOK in the reading; the other looks go on.
- **monolith_is_never_reached.** No command of a tick names Monolith. Its claims are read from the git records on Archmagi only.
- **the_switch_stops_every_act.** While the switch is off, a tick looks at nothing, ends nothing and tells nothing.
- **hand_starts_are_recorded.** Each start by hand is one row, with whether the ledger held its ticket for 20 minutes or
  more before the start (then a program could have started it).
- **a_person_reads_the_record.** `cases.md` shows each case: time, run, kind, what was done, was it right.
- **the_week_replays.** The three cases of 2026-12-25 are each named within 15 minutes of the time when they became waste.

NEVER: stop, restart or move a run; start a job; touch a game; change an account line; lift a stop or a hold; write to the user.

## LIMITS

Each number ends no run. 10 minutes for a sleep is `long_wait.BLIND_SLEEP_S`. A sleep below it is never cut, so a run can
always wait in shorter steps. 3 hours for a claim: a fix pass by hand takes one to three hours, and a shorter line would name work that goes on.

## LEFT OUT

- A general paused timer: `timers_guard.py` already alarms when a timer is off and nothing will start it again. Its `pause` keeps
  no reason, so no program can know that the reason is over; `hold --until` keeps one and ends by itself.
- A loop that waits on its run's own script is told (WAIT), never ended: a script that checks the game looks the same from outside
  as one that lets game years pass. `long_wait.py` refuses the second kind at its start.
- Runs of the test lane and of Codex: `run_alive.py` looks at them.

## REPLAY

The week to 2026-12-25 is replayed with `job_watch_replay.py`; its counts follow with the first live reading.
