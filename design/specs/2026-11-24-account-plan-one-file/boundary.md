# BOUNDARY: the account plan as one file, commanded in one line, Design Version 0.1.0

Code: `src/RimMandrake/Utils/account_plan.py` (the plan file, the decision, the forecast, Burn Mode, the measures, the
gate, the notice of each machine, the commands, the timed pass), `src/RimMandrake/Utils/account_plan_machines.py` (the
ssh transport to another machine), `src/RimMandrake/Utils/account_limits.py` (`./acct limits`), `acct` (the one-line door), `src/RimMandrake/Utils/account_plan.seed.json` (the
first plan: what `./acct init` writes). The act of the
pass is `src/RimMandrake/Utils/account_actuator.py` (pages: `design/specs/2026-11-20-account-drain/boundary.md` and
`design/specs/2026-11-24-account-end/boundary.md`).
Readers: `src/RimMandrake/rimflow/detached_helper.py` (`drain_refusal`, the launcher's gate),
`src/RimMandrake/Utils/codex_advice.py` (Codex's door), `src/RimMandrake/Utils/slot_allocator.py` (Burn Mode, the pool,
the Codex advice line), `src/RimMandrake/Utils/ops_watch.py` (the fleet runway), `src/RimMandrake/rimflow/account_pick.py`
(the priority).
Design: `design.md` beside this page. Item: `RIMMANDRAKE_DESIGN_ACCOUNT_PLAN_ONE_FILE_COMMANDED_IN_ONE_LINE`.
Each promise has a check of its name in `src/RimMandrake/Utils/selftest_account_plan.py`. The planted faults:
`src/RimMandrake/Utils/account_plan_mutants.py`.
The guards against a double switch (a commanded switch whose arm lands late stays commanded; a 1 h cooldown on a
rescue that is not urgent; no automatic entry into a `when` window in its last hour, while an explicit `--now` enters
with a note and the plan leaves at the window's end; a thin target or one on an expiring temporary line is skipped
only when another target is healthier) are checked in `src/RimMandrake/Utils/selftest_account_plan_double_switch.py`
(`--grid` sweeps 1,440 scenarios).

## ACCEPTS (the only inputs this is built for)

- **the-plan-file.** `plan.json` of schema 1 in `$RM_ACCOUNT_PLAN_DIR` (default
  `~/.local/state/rimmandrake/account_plan`), written only by this tool. A step's leave line is one number, `entry-N`,
  or a line schedule that changes through the account's week (its promises:
  `design/specs/2026-11-27-account-line-schedule/boundary.md`); every reader takes it from `line_of_step`.
- **the-meter.** `account_usage.read_now()` rows, the MEASURED lines of its `series.jsonl`, `read_codex_points()` and
  `read_genai_status()`. No other reader of a level.
  A machine that polls no meters (SteveDesktop) reads a peer's `latest.json` over ssh (conf `readings_from`), keeping the peer's
  own times so age and STALE stay honest; tested by `selftest_account_usage_peer_readings.py`.
- **the-live-account.** `account_live` (the switcher's status), and the switcher's own `log.jsonl` for past switches.
- **the-live-runs.** The live `rm-detached-*` units, or None when systemd cannot be read.
- **the-actuator.** `account_actuator.check` and `account_end.py`. Its notice (`notice.json`, built by
  `account_actuator.notice_of`) is what each machine's launch gate and hooks read.
- **another-machine.** A machine that the plan lists (`./acct machine add <name> --ssh <ssh name>`): reachable by ssh
  with no password, with the switcher (`claude-account --json status`) and the folder
  `/mnt/d/ClaudeWork/rimmandrake/switching_plan`.
- **a-command-line.** One `./acct` command, from the owner, the Conductor or a program.

## DOES NOT SURVIVE (not promised)

- **a-hand-edit-of-the-plan-file.** A plan that a hand edit broke is refused at the next read. Each pass then runs on
  the last revision that the history accepted, and says so; a command refuses. The repair is `./acct undo`.
- **accounts-of-unequal-size.** The week ahead counts one point of each Claude account as the same work.
- **a-burn-that-changes.** The week ahead uses one burn rate (the last 24 h). A forecast is not a promise of the week.
- **a-small-rescue-on-a-fleet-that-is-never-idle.** A rescue worth less than a switch plus `rescue.drain_h` hours of
  burn waits for a pass with no live run. On a fleet that always has one, those points are erased, and the status
  line said so each pass. Measured 2026-11-18 to 11-24: 11.5% of passes had no live run; the longest stretch with one
  was 50.8 h.
- **a-run-that-outlives-the-rescue-drain.** After `rescue.drain_h` hours of drain the switch goes, and it stops the
  runs that are still live (the actuator's rule of 2026-11-20). 95 of 100 runs end inside 2 h. The same bound ends
  a drain at the line of an account with no emergency step (an_account_end_drain_ends_at_its_bound): such a run is
  stopped, and the account goes under its line by the burn of those hours.
- **many-accounts.** The week ahead tries each account that can take over at each finish. It is built for the three
  Claude accounts of today; with more than about five it gets slow.
- **a-switch-that-neither-log-names.** A switch made by copying credentials by hand, outside `claude-account`.
- **a-lost-history-file.** Undo then has nothing to read, and answers NONE.
- **a-run-on-another-machine-deaf-past-its-stop-deadline.** A run on a listed machine that is still live
  `machine_bound_s` after its save order gets `pipe stop --write-now` there. A run that makes no tool call inside the
  stop's deadline (`control.WRITE_NOW_DEADLINE_S`) is killed by the stop's escalation, or closed by the switch. A
  killed run is not carried on (`left_open_continue` never continues a killed run); its PROGRESS notes stay on its
  item. On 2026-11-26 the waiting run made one tool call each 55 min.
- **a-listed-machine-whose-code-lacks-the-acts.** The save order, the stop and the kick run on that machine with its own
  code (`~/rm/bench`). A clone there without `control.order_runs`, `control.stop` or `left_open_continue.kick_waiting`
  answers no `REMOTE_STEP` line: the order and the stop are tried again each pass, and the machine is not switched while
  no stop is written. The pass's line says so (`probe_machine` reads it).
- **a-machine-that-the-plan-does-not-list.** It has no notice and no gate from here. It is as it was before.
- **the-deciding-machine-off.** While this machine is off or its pass is dead, each listed machine refuses new runs
  (could not look) from 20 min after its last notice, until a notice arrives.
- **clocks-that-differ-by-minutes.** A listed machine reads the age of its notice by its own clock.
- **a-plan-file-on-two-machines.** One machine holds the plan file. A second plan file on a listed machine makes that
  machine decide for itself.

## PROMISES (each one is owed a check of the same name)

### The decision

- **live_account_stays_until_its_own_line.** With the live account above its line and no step condition that ends
  it, the decision is never a switch because of the step order, whatever the order and the other levels. The live
  account is finished at its line, not at its warning line.
- **the_account_burns_to_its_line.** Between the warning line and the line, with or without a live run and with
  another account that can take over, the decision is no switch and no stop and refuses no start; it carries
  `warning`, and the actuator warns each live run (save a note, publish, keep working). At the line it switches.
- **order_only_answers_which_account_is_next.** When the live account is finished and the burn is unknown, the next
  account is the first in step order that can take over. A change of order with the live account unfinished changes
  no act.
- **no_start_is_refused_for_a_preference.** New runs are refused only at the live account's own line (a drain that
  waits for its runs), when its level cannot be confirmed near its warning line (below), or during a qualifying
  rescue drain (see `a_rescue_switch_waits_for_no_live_run` for its threshold and bound). A small rescue, a request,
  a reset that is near and the warning zone all read `normal`.
- **a_rescue_switch_needs_points_worth_a_switch.** The live account is left before its line only when the week ahead
  of that switch costs less than the week ahead of staying by at least `switch_cost_pts`, each switch counted.
- **a_rescue_switch_waits_for_no_live_run.** With a run live (unreadable runs count as live), a rescue is a switch
  only when it betters the week ahead by `switch_cost_pts` plus the work that a wait of `rescue.drain_h` hours delays
  (the burn rate times those hours). The actuator then refuses new starts while the live runs finish, for at most
  `rescue.drain_h` hours, and the reason line says so. A smaller rescue reads `normal`, refuses no start, and names the
  points and the command that goes at once. With `rescue.drain_h` null, a rescue goes only with no run live.
- **an_account_end_drain_ends_at_its_bound.** On an account with no emergency step (a line over
  `account_end.emergency_max_line`), a drain off the live account that still has live runs (or runs that cannot be
  read) `rescue.drain_h` hours after it began ends: the switch, or the stop when no account can take over, goes then
  and stops those runs. The drain began at its save order (at the line), or, for a drain with no save order (an account
  past its window), at the `since` of its drain notice. With `rescue.drain_h` null the drain waits for its runs. An account with an emergency step keeps
  its own end (the emergency order at `emergency_pct`). Found by the sweep (`design/specs/2026-11-25-account-plan-sweep/`).
- **a_rescue_drain_in_flight_goes_on.** A drain that the actuator has started for a rescue goes on while the rescue
  still betters the week ahead by `switch_cost_pts`. It ends when the rescue is worth less than a switch.
- **an_unknown_burn_never_causes_a_switch.** With no measured burn rate there is no rescue switch, and the next
  account is by step order.
- **a_hand_switch_is_respected.** When the last switch in the switcher's log was not this tool's, no rescue switch
  leaves that account. Nor when that switch is the one that a `switch` command asked for. A pin does the same until
  its end.
- **the_reason_is_one_checkable_line.** Each decision carries one line with the live account, its level and line,
  the next account, and the erased points and switches of the choice taken and of the best other choice.
- **the_forecast_is_the_pick.** `forecast` and the decision call the same function: the first target of the week
  ahead is the account that the decision keeps or switches to.
- **a_held_account_drains_by_its_own_burn_in_the_week_ahead.** A Claude account that the plan holds at a 100% line
  now (outside the fleet's accounts) is drained in the week ahead at its own MEASURED burn over
  `forecast.burn_window_h` (`held_burn_h`), until its first reset, whatever account the fleet is on. The runs that
  hold it keep spending. Danger: on 2026-12-20 `forecast` read 53 points erased at a held account's reset, while that
  account's own runway read 0.87, so it would be empty before the reset.
- **no_marker_decides.** With the same plan and readings, the decision is the same whatever marker files exist. Only
  an act in flight changes an act: a `pending` marker under 40 min old (a switcher call), a `failed` one, and the
  actuator's notice of a rescue drain (`a_rescue_drain_in_flight_goes_on`).
- **an_account_left_at_its_line_is_no_target.** An account at or under its entry line (its step's `warn` leeway
  counted) is never a switch target that the plan picks. An explicit `switch A --now` is obeyed down to A's leave
  line, and its reason line carries a thin-runway note (Conductor ORDER 18, 2026-12-02). An account whose step has ended (`until` true) is a target only where the live
  account is at its own line and no other account can take over.
- **a_refilled_account_is_a_target_at_once.** The same account, read above its entry line after its reset, is a
  target at the next pass, with no command.
- **an_unread_account_is_no_reason_to_stop_the_fleet.** At its line with no account readable after a poll, the live
  account holds the fleet (soft, unread, drain: no new start) instead of stopping it while an unread account last read
  above its entry line; the emergency line still stops, and accounts last read under their lines still stop it
  (2026-12-21 08:00:48 PST on Archmagi [measured]: lukas at 53% read ESTIMATE and the stop closed every window).
- **a_stopped_fleet_switches_when_an_account_refills.** A fleet stopped on an account that it does not start again
  (the level is inside its warning zone plus `entry_margin_pct`) is finished there once another account can take over
  (a reset refilled it): the decision is the switch to it, behind the same fresh-reading guard as every switch. Found by
  the sweep (`design/specs/2026-11-25-account-plan-sweep/`).
- **a_failed_switch_off_an_account_above_its_line_stops_nothing.** A switch that failed off an account that no step uses
  now and that is above its line is tried again; neither the decision nor the actuator's brake stops the fleet for it.
  The brake (a stop, and the switch tried again from the stopped fleet) stays for an account at or under its line.
  Found by the sweep.
- **unknown_never_gives_permission.** A `when` condition that is unknown keeps its step not alive; an `until`
  condition that is unknown does not end a step; a level that is not MEASURED and fresh makes no account a target.
- **a_level_not_confirmed_near_the_line_refuses_starts.** Within `fresh.near_pct` of its warning line, a level that is
  still older than `fresh.max_age_min` after a poll reads `soft`: nobody can say that the account is above its line.
  Far from the line an old reading refuses nothing.
- **a_level_near_the_line_is_read_before_it_goes_old.** Within `fresh.near_pct` of its warning line, the pass reads the
  level again when the reading would be older than `fresh.max_age_min` at the next pass (one beat of the timer,
  `account_actuator.PASS_BEAT_S`). So between two passes the level stays confirmed, and `status` and the gate read no
  SOFT for an old reading. A full reset since the last pass is read at the next pass. Far from the line a reading of
  the same age is not read again. Found 2026-11-29 12:10 AM PST: the pass saw a reading 5 min old, did not poll, and
  `status` read SOFT at 12:12 AM PST.
- **a_soft_unread_level_is_polled_at_each_pass.** A pass whose poll gave no fresh reading leaves SOFT, and the next
  pass, one beat later, polls again. The poll gap of the actuator far from the account's end is one beat less one
  repeat (`PASS_BEAT_S - REPEAT_S`), never more than `fresh.max_age_min`. The SOFT reason names the last poll and the
  next pass.
- **a_level_not_read_is_no_pending_switch.** A `soft` decision only because the live level is not read (its reset has
  passed and no reading came since, or a stale reading near its warning line after a poll) is no pending switch. Its
  notice reads `switch_pending` false and says that no new run starts until the level is read and that live runs go
  on; on another machine it still refuses a new run, with the same words. A notice of a real drain, or of a switch due
  before its poll, reads `switch_pending` true. The checkpoint hook (`.claude/hooks/switch_checkpoint_signal.py`) tells
  a run or a window that a switch is pending only on a notice that reads it. On another machine a last level at
  its line that is not read now is no level at the line: its notice carries no save order (found by the sweep, with no
  account readable and the account's last reading at its 2% wait floor).
- **an_account_outside_the_plan_is_left_alone.** When the live account is no account of the plan, the decision is
  `normal`: no switch, no stop, no refusal. The reason names the repair. An account of the plan that no step uses now
  (Steve's account past its window) is left when its live runs end.
- **the_last_account_waits_at_its_wait_floor.** With no account that can take over, the live account's line is the
  wait floor, and the decision at that line is the actuator's stop.
- **a_protected_line_can_keep_a_named_window_alive.** A Claude step with `keep_window` holds its protected line for
  new runs when no account can take over without fleet-stopping the named window: at or under its line and above
  `account_end.emergency_pct`, `decide` returns `soft` with `drain`, `account_end`, `under`, and `keep_window`,
  `new_run_gate` refuses new and carried runs, `account_actuator` writes `notice.json` with `switch_pending` false
  (so `switch_checkpoint_signal.py` does not signal the window), sends save orders to live detached runs, and makes no
  `fleet-stop` call. Near `account_end.emergency_pct` (`near_emergency`: at or under its warning line plus
  `fresh.near_pct`) `switch_pending` turns true, so the kept window is told to publish and hand off before the stop
  at `emergency_pct` closes it. At or under `account_end.emergency_pct` (or a blind reading), `decide` returns `stop` and
  `account_actuator` calls `fleet-stop`. When another account can take over, the normal switch runs. A meter step or
  an empty `keep_window` is refused.

### The plan file and the commands

- **one_file_binds_at_the_next_read.** A write changes the next decision of another process with no commit, publish
  or pull, and the decision reads no number from a skill or a constant in the code.
- **a_step_that_is_not_alive_says_so.** A write that adds a step which gives no rule now (its reset is not measured,
  its `when` is false or unknown, now is outside its life) is done, and its first line says NOT ALIVE NOW with the
  cause.
- **a_bad_write_keeps_the_old_plan.** A write that fails validation exits 3, names its repair, and leaves the file
  byte for byte as it was.
- **two_writers_lose_no_change.** Two writes at once both land, or one is refused by name; neither is lost in silence.
- **every_write_has_an_undo.** Each write prints its undo, and that undo restores the plan as it was before.
- **a_write_is_never_refused_for_a_missing_flag.** A write with no `--why` and no owner flag is done, and its history
  line says that no reason was given. `--owner-said` records his words as typed.
- **every_step_flag_changes_its_field_or_is_refused.** `step set` takes each field as a flag (`--ends "2026-12-24
  21:00"`) or as `field=value`, and an empty value clears the field. A flag or a word that `step add`, `set`, `rm` or
  `move` does not use, a field given twice, and a time given as `until` (a condition) are refused by name with the
  repair, and nothing is written. `line --when` with no life, and `--for` with `--until`, are refused in the same way.
- **a_write_that_changes_nothing_says_no_change.** A write whose plan equals the plan that stands prints NO CHANGE with
  the standing revision, makes no revision and no history line, and exits 0.
- **a_hold_needs_an_end_and_ends_by_itself.** A hold with no end is refused with the repair; after its end a pass acts
  again with no command.
- **a_request_is_done_by_the_switchers_log.** `switch A` is decided once: after the switcher's log shows a switch to A
  written after the request, the request causes no further switch. An ended request causes none.
- **whatif_writes_nothing.** `whatif` shows the decision and the week ahead of the changed copy and leaves the plan
  file, the history and the published files as they were.
- **the_four_answers_stay_apart.** A level that could not be read prints UNMEASURED with its cause and makes the
  command exit 2 where the answer needs it; a measured zero prints 0 and exits 0; nothing to list exits 5 with NONE;
  a write that broke exits 4.
- **every_account_is_listed_as_left.** `status` and `readings` have one line for system, lukas, steven, codex and
  jpl-genai: what is left, the reset in Pacific time, the age; never what is used; an absent one says so. A Claude
  line also gives each per-model weekly meter of the account (`Fable week N% left, resets ...`), UNMEASURED by name
  when its window reset since the reading or the account's reading is not MEASURED and fresh (owner 2026-12-19).
- **status_reads_no_slow_source.** `status`, `next`, `plan`, `readings`, `forecast` and `whatif` run no poll, no model
  and no Codex reader, and answer in under a second on a full plan.
- **the_tool_never_touches_a_credential.** The code opens no credential file and calls the switcher only for `status`
  (and, in `tick`, through the actuator).

### The gate, the machines and the readers

- **can_use_is_the_one_answer_for_a_new_run.** `./acct can-use` (no account: the live account of this machine) is the
  one question that a launcher asks. NO when the account is not live here; when the actuator's fresh notice refuses (a
  stop, a drain); when the decision that the last pass published for this plan revision refuses new runs. With no
  such pass inside 20 min the plan decides at once on the last readings. The warning zone is yes. An unknown live
  account is exit 2, and on the deciding machine a launcher then refuses nothing. The launcher's refusal carries the
  mark `ACCOUNT GATE`, which the pipeline reads as a wait and no fault.
- **a_carried_run_goes_until_the_line.** A continuation of a live run, or a resume of its session, passes a drain that
  is no account end, by the notice and by the published decision. At the line and under a stop it is refused.
- **each_machine_on_the_account_gets_its_decision.** Each timed pass (a hold too) asks each listed machine
  which account it is on, decides for that account with the same readings and rules, and writes the result there as
  its notice: nothing refused, the warning text, or no new run (at the line: save and publish). An account that could
  not be read is could not look and no new run. `status` has one line for each machine.
- **a_machine_at_its_end_is_switched_when_its_runs_end.** A machine whose notice says its account is at its end is
  switched by the pass to the plan's next account (`claude-account use NEXT --confirm NAME` over ssh), when it lists
  no live helper run, or after the stop of a run that does not end (a_machine_at_its_end_stops_a_run_that_does_not_end);
  runs that cannot be read switch nothing and the pass says so. A switch that went is
  not asked again for `SWITCH_RETRY_S` (30 min); a switch that failed is asked again at the next pass
  (`SWITCH_QUICK_TRIES`, 1), and after a second failure in a row it waits `SWITCH_RETRY_S`, because each try closes every
  Claude window there. A machine whose account no step uses now (Steve's account past its
  window) is at its end too, above its line: its notice drains, and it is switched the same way when its runs end. Any
  other machine above its line, and a machine whose level is not read, is never switched.
- **a_machine_at_its_end_orders_its_runs_to_save.** At the end of its account, with runs live, each live run of a listed
  machine (its control store's detached and role runs, and the units that it lists) gets the save order of the line once
  (`control.order_runs` there, mode at_easy_spot, the words of `account_end.save_text` and the bound). A run that ends
  in time is not stopped: the switch waits for it, then goes. Runs that could not be read get no order, no stop and no
  switch, and the line says COULD NOT LOOK. A machine whose account is not at its end gets no order, no stop and no
  switch. Each pass whose notice to a machine refuses nothing runs `stop_resume.kick` and
  `left_open_continue.kick_waiting` there, so a run that a stop killed there and a continuation that waited for that
  machine's switch start (no timer on a listed machine runs them).
- **a_machine_at_its_end_stops_a_run_that_does_not_end.** A run still live `machine_bound_s` after the save order
  (`rescue.drain_h`, at least ten times `save_need_min`; 0 at the emergency step of an account with one) gets `pipe stop
  UNIT --write-now` on its machine: its trial is voided, its hook says the order, the stop kills it at its deadline,
  and a run that saved a LEFT OPEN note is carried on by `left_open_continue`. The switch goes when the runs end, or
  `stop_grace_s()` after the stop (the pause `pause_max_s` at the emergency step), once. A stop that did not reach the
  machine is tried again at each pass, and nothing is switched while no stop is written. The machine's record keeps the
  order, the stop and the switch, and `status` prints the pass's last step on the machine's line. The case of
  2026-11-26 (steven at its 52% line from 3:13 AM PST, one run that waited, the hand switch at 7:10 AM) is stopped at
  5:13 AM and switched at 5:23 AM.
- **a_push_that_fails_leaves_the_pass_whole.** A machine that cannot be reached is said by name in the pass's log; the
  pass and the other machines go on; a notice that did not arrive is not kept as that machine's last.
- **a_failed_switch_of_another_machine_is_asked_again_at_the_next_pass.** The case of 2026-12-14: the pass's switch of
  SteveDesktop at 10:25 AM PST failed ("could not stop Claude pids"), and the pass of 10:30 said "not asked again yet";
  SteveDesktop stayed on the finished account with no run and three games without a driver until a hand switch at
  10:34, which went at once. Red: one switch asked in 10 min. Green: the pass of 10:30 asks again, and once the machine
  is on the account it was switched to, its notice refuses nothing.
- **a_switch_is_recorded_only_after_its_login_is_read_back.** After the pass's switch of another machine,
  `account_plan_machines.machine_readback` reads that machine's login and route, and `account_plan.switch_record` writes
  "switched to X" only when the login read back is X. A switch that moved only the route says "route set to X" and
  names the login that stays; a read-back that failed says NOT READ BACK; a read-back with neither on X is a failed
  switch, asked again. Red (2026-12-21, 14:00 PST): the record and `./acct status` said "switched to lukas" for
  SteveDesktop while its login and both Fleet windows stayed on system at 1% left.
- **the_fleet_windows_leave_an_account_at_its_end_line.** When the last switch of another machine moved only its route
  and the login read back there stays on an account at its end line (machine_notice's `account_end` for that login),
  `account_plan.fleet_step` moves the Fleet windows too, which start with no route and run on the login: the
  switcher's `use` verb there (`account_plan_machines.fleet_machine`, stdin /dev/null), drained first as a switch at
  the line (save order, write-now stop at `machine_bound_s`), and recorded as the switch only when the login reads back
  on the new account; a move whose login stays old is a failed switch, asked again. A route-only switch off an account
  above its line moves no window (the user's ruling of 2026-12-20 against whole-machine switches). The Conductor's
  decision of 2026-12-21; red: on 2026-12-21 from 14:00 PST SteveDesktop's route was on lukas while its login and both
  Fleet windows stayed on system at 1% left for about 3 h, and no pass moved them.
- **status_on_a_following_machine_says_its_notice.** On a machine that follows another (`follows.json` beside its
  notice), `./acct status` prints the launch gate's answer from that notice as its NOW line; its own decision from its
  own readings follows as a HERE line that says it is not the plan's decision. Red (2026-12-14, 10:35 AM PST):
  SteveDesktop's status read "NOW   STOP: no account can take over (...); steven at ?% is finished" while its notice
  refused nothing.
- **a_following_machine_that_cannot_look_refuses.** A machine that got a notice from the deciding machine starts no
  new run when that notice is missing, unreadable, older than 20 min or stamped more than 5 min ahead, and says COULD NOT LOOK with the name of the
  deciding machine. A machine that follows nothing and holds no plan refuses nothing.
- **readers_take_the_rules_through_one_door.** The allocator's pool (`pool_pace`), the fleet runway (`ops_watch`, on
  `week_ahead`) and the Dispatcher's priority (`rules_now`) read the rules of the timed pass (`plan_in_force`): the plan
  file, or while it is refused the last revision that the history accepted; each says which. None reads a rule file
  of its own.
- **the_allocator_raises_its_pace_to_the_target_burn.** `slot_allocator.py` reads `burn_mode.json` and raises its pace to
  `target_burn_pct_h` while Burn Mode is on for its burn account and `raise_ok` is true; never past it, never from a
  record older than 20 min, and it says why when it does not raise.
- **codex_door_asks_the_plan.** `codex_advice.gate` (every direct Codex caller) refuses a job, exit 4, when the plan
  answers NO for Codex, required or not; a plan or meter that cannot be read is COULD NOT LOOK and the job is sent.

- **status_and_help_are_the_operators_page.** `./acct status` prints the end of the live account with the numbers and
  names in force: the warning zone, the line, the emergency percent, the next account (only one that can take over
  now; else that the fleet stops and which reset is first), each listed machine on the same account with its hand
  switch, and the hand commands. `./acct --help` shows each command an operator types, what the timed pass does by
  itself, and what to do when it looks wrong; it states no percent and no account name. The skill
  `skills/rimflow-operations` sends the operator to those two and holds no rule of its own.
- **plan_lists_no_step_that_has_ended.** `./acct plan` lists no step whose life is over (its calendar end, or the first reset
  of the account after the step's `from`, `Env.first_reset_after`, at or before now) and names those steps on one ENDED line.
  Case: the plan listed `codex.T29` with no mark after the reset that ended it, and Operations read it as in force in 8 alarm
  notes of 2026-12-11 to 2026-12-13 (`design/RimMandrake/codex_week_spent_2026-12-12.md` section 2). A reset that is not
  measured ends no step.
- **the_pass_takes_ended_steps_out_of_the_plan.** A pass that is not a dry run writes the plan once without its ended steps, as
  one change of the history that `./acct undo` takes back; with nothing ended it writes nothing.
- **the_pass_reads_an_unknown_account_again.** After its own work each timed pass runs `account_usage.py poll --unknown`: an
  account whose level or reset time is unknown (not reported, or its window has reset since the reading) is read again, at least
  4 minutes after its last reading and with no model call, until the answer comes. With nothing unknown nothing is read.
- **limits_name_each_limit_in_force.** `./acct limits` (`account_limits.py`; `--json` for the Ops screen) names each limit on
  what we may spend of each account: what it is, who set it and when (from `history.jsonl`; an undo sets nothing), its end, and
  OLD when it has no end or is older than 7 days. It reads the leave lines, the emergency percent over the floor, the holds and
  pins, and the `all` switches of the control store. A Claude account whose runs stop at the emergency percent, or at the floor
  where that is higher, says so. An account with none reads `no limit`. It writes nothing.
- **limits_show_each_refusal_of_the_gate.** For each kind of work (`control.JOB_KINDS`) that the gate refuses on an account now
  (`meter_answer`, `can_use`), a limit names that kind (`refuses`) and has the words of a sign (`sign`: ART ONLY, PAUSED AT RES).
  A refusal that no known limit explains is a limit with the gate's own words, so a rule of a new kind shows by itself.
  `./acct limits --check` asks the real gate for each kind on the live accounts and exits 1 with each refusal that is not shown.
  Case: on 2026-12-30 Gemini's audio reserve stood in a step's `why`; the gate did not read it, and the screen drew no sign.
- **limits_say_where_each_account_is_live.** `live` names the account that new runs start on, for each machine; a machine whose
  account or whose notice cannot be read says why. The machines' own limits: `design/specs/2026-12-30-machine-limits/boundary.md`.
- **a_share_is_kept_for_kinds_of_work_by_a_field.** A meter account's step may carry `reserve_for` (`audio`, or `art,audio`): a job of
  such a kind goes at and under the step's line until the account is empty, and every other kind stops at the line. The job's door
  decides its kind (`codex_art_only.kind_of`), so a question that its caller names audio is none. A temporary line keeps the field.
  The gate and `./acct limits` read this one field. A step's `why` is a note that no gate reads: a `why` that begins `for <kind>` is
  refused with the command that sets the field. A Claude step takes no such field, because a Claude account's gate asks no kind.
- **a_field_that_a_reader_does_not_know_blinds_no_gate.** A copy of the code that is older than a field of a step reads the plan by
  the fields that it knows. Over the line a job goes; at or under it the job stops, and the answer names the field and says that a
  current `./acct` may let more through. No other account changes. Such a copy writes no plan: the refusal sends the writer to a
  clone that is level with main. A kind in `reserve_for` that the copy does not know is no fault. The contract of a new field of a
  step: it may only let more through than a reader without it does; what narrows is a stop (`./pipe off`), which every copy reads.
  The test asks for a case of each new field and compares both readers over every kind and level.
  Case: `reserve_for` came into the plan on 2026-12-30, and each frozen tool copy answered COULD NOT LOOK for every account.
- **a_limit_that_cannot_be_read_is_said.** A store that cannot be read is named for each account that it speaks of, the exit is
  2, and none of these accounts reads `no limit`.
- **readings_say_when_a_run_saves.** Each Claude line of `./acct readings` ends with `save at N%`: the warning percent of the
  plan's floor, whatever leave line the account has, and always over the emergency percent. HanSolo (`harness/account_watch.py`) reads it and holds no percent of its own.

### Burn Mode and the measures

- **burn_mode_enters_on_measured_allowance_at_risk.** `on` needs a measured level, reset and burn, the reset inside
  the window, and points at risk at or over the minimum. An unknown burn reads `unmeasured`, never `on`.
- **burn_mode_never_counts_under_a_leave_line.** The target burn is computed on the points above the leave line in
  force. Codex at 30% with a 25% line and no reset day has 5 usable points, not 30.
- **burn_mode_does_not_raise_on_a_loaded_machine.** Over the load number, `raise_ok` is false and the reason names the
  load.
- **burn_mode_ends_at_the_reset.** After the reset passes, the state is `off` with no command.
- **the_reset_day_rule_is_plan_data.** Inside the reset-day hours, Codex's line is 0 and a Claude account's line is
  its floor, for the listed pools on a flat step with no calendar-only deadline. Steven's account keeps its line.
- **measured_short_window_exhaustion_refuses_a_new_run.** Claude at a measured 0% in an active 5-hour window
  cannot start another run before that window resets, even when the week has room. The follower notice carries
  that expiry. This admission check issues no save order, drains no account and leaves existing runs alone.
- **a_dated_line_overrides_the_default_reset_day_line.** An active line with a calendar deadline keeps its
  explicit value until it expires. Steps bounded by reset keep the reset-day rule. On Dec 1 revision 10, that means 3% through 23:59 even after system enters reset day.
- **measures_count_erased_points_and_switches.** `measures` gives, per account and week, the points above the line at
  the reset from the reader's series, and the switches of the week from the switcher's log, and the live runs at each
  switch that this plan decided, from its own log (a pass whose runs could not be read is counted apart). A week with
  no reading before its reset reads UNMEASURED, not 0.

### The actuator, driven by tick

- **tick_drives_the_actuator.** `tick` makes the switch that the decision names through `account_actuator.check`
  (arm, use, disarm), and the account-end sequence is the actuator's: the warning at the warning line, the steps
  at the line, the live level read again each `poll_min`, and an account confirmed by a fresh reading beats a stop. An account left only because no step uses
  it now, above its line, waits for a fresh reading of the next account; the fleet is not stopped for that.
- **the_pass_always_has_rules.** `./acct pass` is what the timer runs; this plan decides. With a plan file that is
  refused, the pass runs on the last revision that `history.jsonl` accepted and logs `do: fallback` with the cause.
  With a plan that is missing or unreadable, or refused with no accepted history, the pass runs on the machine-safety
  brake floors in the code (`design/specs/2026-11-29-one-control-store/boundary.md`,
  `account-plan-machine-safety-brake-floors`): no new run starts and no blind switch is made; it logs `safety_brake`.
  The pass never takes a plan from `account_plan.seed.json`. There is no engine switch, and the key of the retired one (`driver`) is dropped at the next write.
- **a_dry_pass_acts_on_nothing.** `tick --dry-run` calls no switcher verb but `status`, writes no notice, no marker,
  no Burn Mode and no published decision, and logs its pick.
- **a_hold_makes_the_pass_passive.** While a hold stands (or a hand-made HOLD file), `tick` calls no switcher verb.
- **the_act_is_the_actuators.** The drain, the orders and the pause are `account_actuator` and `account_end` code;
  `account_plan.py` defines none of them. No old engine is left (`switching_plan.py` and its rule file were deleted
  2026-11-27, after the plan's second switch, the first clean on both machines).

### The census (each row is one command)

- **census_lent_account_window_and_leave_line.** Row 1.
- **census_fixed_priority_order.** Row 2: `order` sets which account is next.
- **census_set_floor_and_leave_line.** Row 3.
- **census_hold_with_why_and_end.** Rows 4 and 8.
- **census_one_week_allowance_ends_at_reset.** Row 5.
- **census_leave_line_relative_to_entry_level.** Row 6.
- **census_pin_account_now_plan_does_not_fight.** Row 7.
- **census_temporary_order_and_line_until_reset.** Row 9.
- **census_line_by_time_of_day.** Row 10.
- **census_switch_now_when_no_run_is_live.** Rows 11, 12 and 16.
- **census_use_until_pct_then_next.** Row 13.
- **census_reorder_and_lower_line_until_reset.** Row 15.
- **census_no_rule_lives_in_prose.** Row 17: the plan has no evening share, and `plan` prints that as data.
- **census_set_warn_and_emergency_numbers.** Row 18.
- **census_refill_is_seen_from_the_meter_no_marker.** Row 19.
- **census_codex_leave_line_in_the_same_plan.** Row 20.
- **status_shows_pool_pace_not_sets_it.** Row 21: the tool prints the burn and the target and calls no allocator write.

### Today's faults, 2026-11-24 (each is a check)

- **fault_stale_marker_kept_a_refilled_account_out.** Same check as `a_refilled_account_is_a_target_at_once`, with
  the 11-21 marker file present.
- **fault_forecast_disagreed_with_the_pick.** Same check as `the_forecast_is_the_pick`, with marker files present.
- **fault_preference_switch_drained_at_eighteen_percent.** lukas live at 18%, steven first in the order at 97%, runs
  live: the decision is `normal`, no notice refuses a start.
- **fault_plan_change_needed_edit_publish_pull.** One command changes the order; the next decision of a process in
  another working directory follows it.
- **fault_hand_hold_six_seconds_before_a_pass.** `hold` and `whatif` answer in under a second, and a hold written while
  a pass runs is seen before the pass acts.
- **fault_stop_and_undo_crossed.** A `switch` request and its `undo` leave one plan, one history line each, and no act
  that follows a withdrawn request.
- **fault_met_request_never_refires.** A request to A while A is live (no switch logged), then a newer request to B:
  the pass switches to B, and no later pass switches back to A. A newer request ends each older request, a request
  seen met is recorded closed, and a logged switch to or from its account since its start meets it.

## LIMITS (each number is in the plan file; `./acct set numbers.<key>=<value>` changes it)

- `floor_pct` = 1, `last_account_floor_pct` = 2, and the fourteen `account_end` numbers, `fresh`, `stale_min`:
  machine-safety brakes, carried from the old engine's rule file into the first plan. Danger and evidence:
  `design/specs/2026-11-24-account-end/boundary.md` LIMITS.
- `entry_margin_pct` = 2. Danger: a switch that lands on an account inside its own warning zone, and is warned at
  once. Evidence: the old plan's `soft_margin_pct`, his card of 2026-10-28 ("Soft line, then hard stop").
- `switch_cost_pts` = 3: what one switch is worth, in points of a week. Not a limit: a weight. Danger of a low one:
  a switch for a point or two, and every window restarts. Evidence: 2026-11-18, one hand switch with 9 live runs cost
  4.73M weighted tokens in missed caches; a point of a week in weighted tokens is UNMEASURED, so 3 is a delegated
  choice, shown in every reason line and changed by one command.
- `rescue.drain_h` = 2: the longest that a rescue refuses new starts while live runs finish, and the measure of the
  work that such a wait delays. Danger without it: on a fleet that is never idle, a reset erases allowance that a
  switch would have used (modelled over 2026-11-10 to 11-24 with no idle moment: 43 points of Steve's account;
  measured: a stretch of 50.8 h with a run always live). Danger of a long one: starts refused for hours behind one
  run. Evidence for 2 h: 724 detached runs measured 2026-11-20 ran p50 24 min, p95 122 min. `null` turns the drain
  off: then a rescue goes only at a pass with no live run, and no start is ever refused for one. This number goes
  against the letter of "new runs are refused only at the warning line" (the brief of 2026-11-24) and with "allowance
  that a reset would erase is a reason to act, weighed against the cost of a switch"; the Conductor is told.
- `forecast.burn_window_h` = 24, `forecast.step_min` = 30. Not limits: the forecast's sample. Danger of a short
  window: one busy hour read as the week's rate.
- `burn_mode.window_h` = 24. His words: "on the day of an account reset".
- `burn_mode.min_at_risk_pts` = 5. Danger: Burn Mode on for a point that one run spends anyway. Evidence: the meter
  reads whole points, and a burn rate from 45 min of readings is good to about 2 points over a day.
- `burn_mode.max_load_per_core` = 1.5. Danger: an overloaded machine makes tests flaky. Evidence: 2026-11-24, load 41
  to 64 on 14 cores (2.9 to 4.6 a core) with flaky tests; 1.5 is half the lowest such reading, a delegated choice.
- `request_default_h` = 24, `hold` (no default: an end is asked). Danger: a request or a brake that outlives its
  reason (census rows 4, 5, 8).
- `PASS_BEAT_S` = 300 (`account_actuator.py`) is the beat of `account-plan.timer` (`OnCalendar=*:0/5`). It is no
  limit: it is how far ahead the pass reads freshness. The poll gap far from the end, `PASS_BEAT_S - REPEAT_S` = 240 s,
  guards one danger: a poll at each 60-s repeat of one pass. A poll runs `claude -p /usage` once per account (no model
  call), and the pass of 2026-11-29 12:05 AM PST that polled took 45 s and a 3.4 GB memory peak. Evidence that the
  gap may be no longer: two timed passes are 300 s apart, and a 360-s gap let a pass after a poll skip its own poll.
- The pass deadlines (600 s a switcher call, 420 s a poll, the 40-min `pending` marker) are the actuator's hang
  guards and stay in its code.

- `NOTICE_FRESH_S` = 20 min (`account_plan.py`), `BURN_MODE_FRESH_S` = 20 min (`slot_allocator.py`): how old a record of
  the timed pass may be. Danger of none: a record that outlived its pass (the timer stopped) holds every launch, or
  raises the pace for a reset that has passed. Evidence: the pass writes each 5 min, so 20 min is four missed passes;
  a stopped engine's HOLD file held launches on 2026-11-05. On a listed machine the same age is the line for could
  not look.
- `SSH_DEADLINE_S` = 120 s and `ACCOUNT_DEADLINE_S` = 180 s (`account_plan_machines.py`): hang guards on the two ssh
  calls of the pass for each listed machine. Danger: a hung ssh holds the pass and the next pass waits on its lock.
  Measured 2026-11-24 on stevedesktop-wsl: three pushes took 0.3 to 0.6 s; four reads of that machine's account took
  4.0 to 16.8 s. A read that is cut is could not look, and that machine then gets a notice that refuses new runs.

- `machine_bound_s` (`account_plan.py`): from the save order to the write-now stop of a run on a listed machine,
  `rescue.drain_h` (2 h), never under ten times `save_need_min` (10 min: 100 min). Danger: a listed machine that refuses
  every launch while one run waits (2026-11-26: over 3 h, five tickets with 3 to 6 refused launches each). Measured need:
  17 of 19 save orders heard on 2026-11-24 ended p50 5.0, p90 9.5, max 13.8 min after the order. The same bound as this
  machine's own drain at an account with no emergency step.
- `stop_grace_s()` = twice `control.WRITE_NOW_DEADLINE_S` (300 s, the kill deadline of `pipe stop --write-now`, which
  the stop on the other machine uses): the wait from the stop to the switch. Danger: a run that the stop did not end
  keeps the machine on an ended account; the switch then closes it. Evidence: 3 of 15 write-now stops reached their run
  and were escalated, longest 599 s (control.db, 14 days to 2026-11-24).
- The remote acts of the pass (`remote_step`: order, stop, kick, probe) use `SSH_DEADLINE_S`, a hang guard. Measured
  2026-11-26 on stevedesktop-wsl: a probe took 1.9 s.

Later lists beside this page: `polish.md`.
