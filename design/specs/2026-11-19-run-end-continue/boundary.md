# BOUNDARY: what a detached run's end does with an item it left open, Design Version 0.1.0

Code: `src/RimMandrake/rimflow/left_open_continue.py` (`plan`, `recheck`, `run`, `alarm`, `landed`, `read_states`, `no_game`, `free_games`, `game_gate`, `kick_waiting`) and
`detached_helper.owed_close` / `detached_helper.finish` / `detached_helper.restart_kill` / `detached_helper.boot_facts`
(`src/RimMandrake/rimflow/detached_helper.py`), and `maturation_dispatch.reap_dead` / `maturation_dispatch.slow_chores`
for a run that a machine restart killed.
Items: `RIMMANDRAKE_CLOSE_DETACHED_ITEM_AT_RUN_END` (its twin `RIMMANDRAKE_CLOSE_UNCLOSED_DETACHED_RUNS_THREE_IN_TWO_MINUTES`
is superseded into it) and `RIMMANDRAKE_REPAIR_CONTINUE_STEP_FLAWS_CODEX_FOUND_SEVEN`, written 2026-11-19.

Measured 2026-11-19 over the 674 run records in the detached run dir: 13 runs ended success with their item open and no
`LEFT OPEN:` note (`owed_close` set). The Conductor or a sweep closed or superseded all 13 by hand. In 6 of the 13 the
run's own result said work was left ("Not done", "Next:", two wrote `LEFT OPEN:` in the result text only). So a close
at run end, from the run's exit alone, would have closed 6 items with work left. The end therefore does not close: it
continues the run once, with one job: close the item on its published sha, or say what is left.
Each promise has a check of its name in `src/RimMandrake/rimflow/selftest_left_open_continue.py`.
The continuation's shared switch promise and test are on the [report-card boundary](../2026-12-01-stages-are-report-cards/boundary.md#promises).

## ACCEPTS (the only inputs this is built for)

- **a-finished-run-record.** A record in the detached run dir with `status` finished, `result`, `item`, `at`, `seat`,
  `model`, `out` (claude's result JSON) and, for a continuation, `continued_from` / `continue_kind`.
- **an-item-read.** `read_item`'s `{state, wait_until, needs, notes}` from the run's clone, or None when it cannot be read.
  A note that a run wrote holds that run's unit in `role_unit`.
- **a-boot-reading.** `detached_helper.boot_facts`: this machine's boot time (`btime` in `/proc/stat`) and the last
  journal entry of the boot before it (`journalctl --list-boots`), each None with its reason when it cannot be read.
- **lane-reads.** `read_states` per lane ticket: `{id: {"state", "wait_until"}}`; a bare state string is read as a
  state with no wait (records planned before this page).

## DOES NOT SURVIVE (not promised)

- **a-lane-in-a-table.** A lane brief that lists its tickets in a table, not as backticked bullets, names no lane
  (`lane_tickets_of` reads bullets only).
- **a-ledger-behind-origin.** The step's recheck reads the ledger of the clone the step runs from. A close published
  on origin/main that this clone has not pulled is not seen, and the run's own `relaunched` and launch checks stay the
  only other guards.

- **a-commit-that-does-not-name-its-item.** `landed` counts only commits whose subject names the run's item or its
  chain's first item. A run that publishes its work under other subjects reads as having landed nothing, and its next
  continuation is the alarm.
- **a-free-game-lost-to-a-pipe-hold.** `no_game` reads lock takes only. A game that was free at a continuation's launch
  and was then closed by his pipe hold (`pipe off game:<g>`), not taken, reads as a game the run had: it stays the
  alarm.
- **a-game-of-another-machine.** A run whose record names another machine's game cannot read that game here: its
  continuation step reads "could not be read" (a named no), and `no_game` keeps the alarm.
- **a-long-segment-that-publishes-nothing.** A continuation that works for its whole life without one publish (a
  long live pass, all of it unpublished) reads as having landed nothing, and its next continuation is the alarm.

- **a-work-bundle-run-that-a-stop-ended.** A work bundle's restart (work_bundle.loc_plan) reads every void as a no,
  a stop's void included: a bundle that a stop order ended is restarted by hand.
- **a-restart-on-another-host.** A run on another host (its record holds `host`, as SteveDesktop's do) that its
  machine's restart killed is not read as a restart kill here: this machine's boot says nothing of that host.
- **a-stop-finish-with-no-journal.** A run whose own finish ran during the machine's stop (its end lies before the
  boot) is a restart kill only when the journal holds the previous boot's last entry; with no such entry it plans none,
  and the why names the missing reading.
- **a-switch-wait-older-than-the-lookback.** A run that waits for its stop's switch is read by the timed pass only
  while its record is inside stop_resume's lookback (`LAUNCH_LOOKBACK_S`); a switch left on longer leaves the run
  waiting, and nothing starts it.

- **a-hand-off-said-in-other-words.** Only a note that opens with one of the forms of `HANDOFF_RX` hands the rest
  over. A note that says so in other words, later in its text, or only in the run's result text is read as before, and
  the run can be continued.
- **a-hand-off-on-a-work-bundle-run.** A work bundle's run follows the bundle's rule, which reads no hand-off note.
- **a-hand-off-on-a-host-with-no-conductor-log.** On a host with no Conductor log (SteveDesktop) no run starts and the
  line that says why is not written; the run's finish step says that the line was not written.
- **a-no-live-rule-in-other-words.** Only a brief that holds `maturation.NO_LIVE_MARK` (the opening words of
  `maturation.FIXER_LIVE_RULE`) forbids a live test here. A brief that forbids one in other words, and an item read
  with no `needs` (a read made before the field), are continued as before.

## PROMISES (each one is owed a check of the same name)

- **a-run-that-ended-its-own-work-starts-no-continuation.** A run that ended success, its item open, whose last note on
  the item opens by handing the rest to the Conductor or the owner, starts no continuation, and no alarm. The Conductor
  log gets one line that says why no run started. The forms (`HANDOFF_RX`): `LEFT FOR THE CONDUCTOR` or `LEFT FOR THE
  OWNER` (also `LEFT OPEN FOR`), and `LEFT OPEN:` followed at once by words such as "only the Conductor's close is
  left", "the rest is the owner's", "the one part is the Conductor's act" or "waits for the owner's act". The run's last
  note is the newest note that holds its unit, written since it began; the program's own run-end note is not counted.
  A run that did not end success (it was interrupted), a run with another open lane ticket, a context reload and a
  refused set-down that the run did not resolve are continued as before.
  Measured 2026-12-04: runs `...1796390058` and `...1796394895` wrote `LEFT FOR THE CONDUCTOR:` and exited 0, and both
  were continued as `owed`.
- **an-offline-fixer-whose-item-needs-the-game-starts-no-continuation.** A run that ended success, its item open
  with a `LEFT OPEN:` note, whose brief forbids a live test (it holds `maturation.NO_LIVE_MARK`: the offline
  road-back fixer's brief, and every continuation of it) and whose item now needs the game (its ledger `needs` is
  in `maturation.LIVE_NEEDS`), starts no continuation. The why names the item, its need and the Maturation tick:
  the rest is Stage 6 work, which the tick gives to a run that holds a game (a holder or a Test Pilot sitting).
  The offline fixer's brief (`maturation_autonomy.offline_close`) tells it to end exactly so. A live brief, an item
  that needs no game, a run that said nothing (owed), a context reload, another open lane ticket, a refused
  set-down and a run the spend watchdog stopped are continued as before.
  Measured 2026-12-11: the road-back fixer `...1797034227` on RIMMANDRAKE_PRUNE_JELLY_FROM_OLD_DRUG_POLICIES ended so,
  and was continued one effort step up as `...1797037100` with the same brief, which could not run the one live
  criterion left, while the Maturation tick already held the mod's road back. Over both machines' run records, 2
  continuations of a brief that holds the mark were found: this one, and one work-bundle restart on Archmagi, which
  follows the bundle's rule and is not changed here.
- **the-first-line-of-a-relaunch-brief-says-what-the-record-shows.** The first line of every relaunch brief, a blind
  role's included, says what the record of the previous run shows: was interrupted, was stopped, ended with work left,
  or ended with its item still open and nothing said. A run that exited 0 is never called interrupted. The line never
  says why a run was stopped.
- **an-owed-run-is-continued-to-close-or-say.** A run that ended success, its item open, no `LEFT OPEN:` note since it
  began, no hand-off (above) and no open lane ticket, gets ONE continuation on its item. Its header says the item was left open with
  nothing said, and asks for a close on the published sha or a `LEFT OPEN:` note. The record of the new run carries
  `continue_kind` `owed`.
- **an-owed-continuation-that-ends-owed-again-is-an-alarm.** A continuation of kind `owed` that itself ends owed is
  the `DETACHED_CONTINUE_LIMIT_REACHED` alarm, and nothing launches.
- **a-left-open-in-the-result-counts-as-the-note.** A run whose result text holds a line or a sentence that starts `LEFT OPEN:`
  (after optional `*` or `_` emphasis) is read as if it wrote that note: `owed_close` returns "" for it, and the
  continuation header quotes that paragraph, to the next blank line, with every sentence that states spend, tokens, a
  budget or an account level taken out. A mention of `LEFT OPEN:` inside a sentence ("no `LEFT OPEN:` note") is not a
  note: the run is owed, and gets the owed-close brief, not the carry-on brief.
- **a-late-remark-keeps-the-report.** When the run's result JSON is a later turn (`result_index` 1 or more: a
  background task ended after the report and the run said one more line), the run's report is the final text of each
  of its last `result_index + 1` turns, read from the session transcript (`<CLAUDE_CONFIG_DIR or ~/.claude>/projects/
  <clone path, non-alphanumerics as ->/<session_id>.jsonl`), oldest first. The `LEFT OPEN:` read and the ended line
  both read that report. A one-turn result is read as before. A transcript it cannot read leaves the last result,
  with a line that names the report `UNMEASURED` and why.
- **a-lane-ticket-under-a-running-wait-is-skipped.** A lane hand-off goes to the first open lane ticket whose own dated
  wait is not still running; when every open lane ticket waits, nothing launches and the why names the wait.
- **the-step-rereads-the-target-before-launch.** The continuation step reads its target's state and wait again just
  before it launches. A target now closed, or now under a running wait, launches nothing; a target it cannot read is a
  named no, never a launch.
- **launch-checks-are-skipped-only-for-the-same-item.** The step passes `skip_launch_checks` only when its target is
  the run's own item; a hand-off to another lane ticket runs that ticket's launch checks.
- **a-brief-that-only-mentions-a-lane-names-no-lane.** A brief is a lane brief only when its first heading line (the
  first line that starts with `#`) starts with the word Lane (`# Lane watchers: ...`, `# Lane 3 meters: ...`). A brief
  that only uses the word elsewhere ("the ticket lane", "until your lane 1 is recorded", "the SteveDesktop test lane")
  names no lane, whatever ids it bullets, so a run whose own item closed is not continued on one of them.
- **an-open-lane-item-is-its-own-target.** A lane run whose own item is still open is continued on that item, with the
  open lane tickets listed in the header.
- **a-continuation-that-landed-is-continued-without-a-count.** A continuation that ended with work left and landed a
  work commit on origin/main is continued again, whatever the number of continuations before it. A work commit lies
  between the run's start and its end, names the run's item (or its chain's first item) in its subject, and touches a
  file outside the ledger (`infrastructure/state/ledger/`, `items/`, `queue/`).
- **a-continuation-that-landed-nothing-is-an-alarm.** A continuation that landed no work commit is not continued again:
  the `DETACHED_CONTINUE_LIMIT_REACHED` alarm goes in the Conductor log and nothing launches. A landing that could not
  be read is the same alarm, its why naming it UNMEASURED. A chain's first run is not a continuation and is continued
  once whatever it landed. A stuck continuation climbs the effort ladder instead (the ladder's own end is the
  Conductor), and a context reload is never held by this guard.
- **a-continuation-that-had-no-game-is-not-landed-nothing.** An in-game run (its item names `IN_GAME_VISIT` or
  `IN_GAME_ACCEPTANCE`: a visit's driver or share) needs a game for its work. A continuation of one that landed no work
  commit is not the alarm when it had no game in its whole life (`no_game`): the hold history of every game it may take
  (`driver_lock.holds`) holds no take of its own in its life (its `role_unit` or its clone; a take that names no run may
  be its own), and no game was free for it: its launch read none free (`continue_games_free`), or each game it read
  free was taken by another holder before it ended, or it was launched before that reading existed. It is continued,
  and its continuation step waits for a free game. A continuation that took a game, or had a free game that no other
  holder took, and landed nothing stays the alarm; so does one whose hold history cannot be read. The alarm's plan
  carries that reading in `game`. (2026-12-13: DirectSun's continuation 1, `...1797217044`, started at 6:57 PM PST with
  ArchBig and ArchSmall both held, wrote "Rehearsal 9 did not run", landed nothing, and the alarm closed the visit's
  chain; the tick then read `visit_unfinished` until the Conductor's hand.)
- **an-in-game-continuation-starts-only-when-a-game-is-free.** The continuation step (`recheck`, last) of an in-game
  run on its own item launches only when a game it may take is free (`free_games`: the game its record or launch names,
  else every game of this machine; free by `game_lock.query`, not kept for another mod's visit, this machine not
  closed). It records the free games on the new run (`continue_games_free`). With none free it writes `continue_waits`
  on `game` and launches nothing; the tick's carry step (`carry`, which answers `waits`) or the account plan's timed
  pass (`kick_waiting`, which kicks it only when a game is free) starts it later. A reading it could not make is a
  named no (no launch, no wait). A run that is not in-game reads no game.
- **a-later-driver-of-the-same-visit-stops-the-continuation.** The continuation step (`recheck`, through
  `relaunched`) of a visit's driver (an in-game run that is not a share run, `_IN_GAME_VISIT_<N>_SHARE`) launches
  nothing when a driver of the same mod's visit (`RM_CONTROL_MOD`) was launched after the run began under another item
  (the Dispatch step's next `RUN_<N>`): one visit takes one driver. Its why names that unit, as for a later run of the
  run's own item. A later share run of the visit, or a later driver of another mod, does not stop it. (2026-12-14:
  Pyrelands visit 6, `RUN_FOUR` drove the visit on Steve3 from 9:13 AM PST, and `RUN_THREE`'s continuation launched at
  9:50 with Steve2 kept for it.)
- **an-alarm-whose-log-write-failed-is-retried.** When the Conductor-log write fails, the record does not get
  `continue_alarm`, so the next pass raises the alarm again; the step's answer is `alarm_failed`, with the cause.
- **the-run-end-note-carries-no-spend-sentence.** `finish`'s item note quotes the run's result text with every spend
  sentence taken out (`spend_talk.strip`); a resumed or continued run reads that note.
- **the-alarm-honours-the-run-root.** `alarm` reads and writes the record, and journals, under the `root` that `run`
  was given.
- The choice between a resume and a fresh start (context size, progress record) has its own page:
  `design/specs/2026-11-21-live-sitting-context-burn/boundary.md`.
- **a-run-stopped-at-an-easy-spot-with-a-left-open-note-is-continued.** A run that a writing stop order
  (`pipe stop --at-easy-spot` or `--write-now`) ended, its item open with a `LEFT OPEN:` note, is planned a
  continuation: the stop's void spends its trial and does not bar the carry-on (control.carry_stop). Its header says
  only that the run was stopped, never why.
- **a-stop-that-ends-the-work-is-never-continued.** A stop with `--end` (control.stop `then="end"`) leaves the run
  void: nothing is planned. An unknown `then` is refused.
- **a-hand-void-beside-a-stop-still-bars-the-carry-on.** A run that also carries a void that is not a writing stop's
  (`pipe void`, or a dispatch-books void by hand with no control act) is never continued.
- **a-stopped-run-waits-for-the-account-gate-as-a-new-run.** The continuation of a stopped run passes the account
  gate only as a NEW run would: while the account drains, the step writes `continue_waits` and launches nothing, and
  the timed pass (`kick_waiting`) starts it at the first pass after the switch, once.
- **a-stopped-run-waits-for-its-stop-switch-to-lift.** A stop on a scope (`pipe stop item:X`) leaves its switch on:
  the step waits and the timed pass starts nothing until the switch is lifted (`pipe on`); the next pass then starts
  the continuation.
- **a-bundle-restart-line-claims-no-daily-limit.** The Conductor line of a launched continuation (`continued_line`)
  names no daily count. A continuation's line names its number and its guard ("continuation N; the next one starts
  only if this one lands a work commit"); a work bundle's restart names its restart and its guard ("restart N of work
  bundle X; a bundle has no daily limit, its guard is progress"). The FlowWorks bundle WB-mod-FlowWorks-20261126-113858
  logged "5 of at most 3 today", a limit it did not have.
- **a-blind-role-never-resumes.** A run whose role is to read without the maker's context starts fresh, every time: a
  blind judge (stage `blind_challenge`, or an item named BLIND with a judge's verb), a fresh or second reader, an
  examiner, a challenger, a coverage judge, or any brief that declares itself a judge, reviewer or reader. The why
  names the role. (Owner, 2026-11-20: "blind judges and others don't inherit the builder's context, or anywhere else
  the whole point was NOT to inherit the context.")

- **a-run-a-machine-restart-killed-is-continued-fresh.** A run with no result JSON, launched before this machine's
  boot, whose finish ran only after the boot (or at the machine's stop: its end lies at most `SHUTDOWN_S` before the
  last journal entry of the previous boot) and whose item is still open, is continued ONCE on its item, FRESH: its
  header says that a machine restart killed the run, and lists the work commits that the run landed (`landed`), or
  says that it landed none, or that the look failed. The gates (void, hold, pause, `pipe off`, a dated wait or block on
  the item) still bind. Its record carries `continue_kind` `restart`. A continuation that a restart killed is not held
  to the landed guard: it did not end, it was ended. Measured 2026-12-04: Archmagi's WSL stopped at 4:29 AM PST and
  killed the Ignition builder; `plan --again` answered "killed runs are never continued", and the Conductor relaunched
  by hand at 4:41 AM PST (RIMMANDRAKE_CONTINUE_RUNS_KILLED_BY_MACHINE_RESTART_NOT_LEFT_DEAD).
- **a-kill-that-was-not-a-restart-plans-none.** A run killed by `pipe stop --kill` (its result names the stop), by the
  spend watchdog (its result JSON is a cap stop, and its launch did not opt in), a voided run, and a run killed in the
  same boot as its launch, plan none.
- **a-restart-killed-run-whose-item-closed-plans-none.** A run that a restart killed, whose item is now done, dropped
  or superseded, plans none.
- **an-unreadable-boot-is-a-named-no.** When the boot time cannot be read, a killed run plans none, and the why names
  the boot reading that failed.
- **finish-continues-a-restart-killed-run.** `finish` of a run launched before the boot, whose unit died with its
  finish never run, reads the item from the run's clone, writes the restart into the item note, and plans and kicks
  the continuation (`at_finish`).
- **the-tick-finishes-a-restart-killed-run-at-once.** A dead run launched before the boot cannot have its own finish
  still running (that finish died with the machine). So `maturation_dispatch.reap_dead` finishes it without the
  `DEAD_WAIT_S` wait, and `slow_chores` finishes it at the first tick that sees it dead, not at the next `CHORES_S`
  pass. Measured 2026-12-04: boot 4:30:50 AM PST, first tick 4:34:04 AM PST; the chore pass that would have finished
  the Ignition builder ran at 4:47:10 AM PST, 16 min 20 s after the boot.
- **the-continuation-carries-the-machine-settings.** The kick's own unit (`kick_argv`) carries each machine setting
  that its process holds (`detached_helper.MACHINE_ENV`, through `machine_setenv`), because the continuation's launch
  passes the kick's environment to the continuation's unit. Evidence: on SteveDesktop, 2026-12-10, a resumed run
  launched without `RM_TREECHECK_KEPT_ROOT` published from two new 5.7 GB check trees in `~/rm/treecheck-kept` on the
  80 GB work disk, and `rm-pool-room` read SHORT (`LIVE_RESTORE_RM_POOL_ROOM`).

## LIMITS

- No count of continuations. The count of three a day (`MAX_PER_DAY`) is removed: in all its life it fired twice,
  both on 2026-12-03 on the Ignition builder, whose three segments before each refusal had landed 16, 31 and 26 work
  commits; no builder ran for 3 h 17 min after the first refusal. Its stated evidence, "the 2026-11-18 relaunch loop",
  was a run relaunched by hand, not a loop.
- The guard instead is the danger's own sign (`landed`): a continuation that landed no work commit on origin/main is
  not continued again. Danger: a run that ends the same way each time relaunches for ever, and each start is a full
  session. Evidence, measured 2026-12-03 over the 62 finished continuations on Archmagi outside work bundles: 30
  landed no work commit naming their item, and two chains (`ATTRIBUTE_MANUAL_SWITCH`, `REDRAW_STEPPED_PIT`) ran two
  such continuations in a row. Under this guard the second of each would not have started.
- The two git calls of `landed` (fetch, log) have a deadline of 120 s each: a hang guard (class call), not a speed bar.

- `SHUTDOWN_S` (300 s) is a reading window, not a limit that ends work: a finish that ran at most this long before the
  previous boot's last journal entry ran during the machine's stop. Danger it guards: a run killed by another cause
  minutes before an unrelated stop would read as a restart kill. A systemd stop waits at most 90 s per unit
  (`DefaultTimeoutStopSec`), so a finish during the stop lies well inside the window.
- `boot_facts`' journal read has a deadline of 40 s: a hang guard (class call), not a speed bar; 10 times the fleet's
  longest real call run of 4 s (`time_budget_lint.py`); measured 0.14 s on Archmagi, 2026-12-04.

- The resume threshold `RESUME_WHOLE_MAX_TOKENS`: `design/specs/2026-11-21-live-sitting-context-burn/boundary.md` LIMITS.

Later lists beside this page: `polish.md`.
