# Test time budgets: the door, the tip check and the nightly

Item `RIMMANDRAKE_BUILD_TEST_TIME_BUDGETS_DOOR_120_SECONDS_NIGHTLY_ONE_HOUR`. The evidence and the five-step proposal:
`design/specs/2026-12-04-publish-testing-review/analysis.md` §5 and §6. The owner's words of 2026-12-04: "120 second
limit on door testing, I believe you call it, yes. But there should be a limit to the nightly testing too. No checks
that don't earn their keep. So that one should max at 1 hour." His card of the same day, "How should pipeline code
land?": Land first, pointer guards.

Code: `src/RimMandrake/Utils/test_budget.py` (the record, the fit, the setting), `src/RimMandrake/Utils/verified_pointer.py`
(the last-verified pointer and the runner clone), `src/RimMandrake/Utils/pointer_pull.py` (another machine's copy of the
pointer), `src/RimMandrake/Utils/tip_check.py` (the tip check), `src/RimMandrake/Utils/tip_eject.py` (the tip check's
ejection of a break: the revert, its landing, the ejection setting and record), the budget parts
of `src/RimMandrake/Utils/publish.py` (`door_checks`, `_run_tree_checks`, `_take_lane`), `src/RimMandrake/Utils/treecheck_slots.py`
(`Gate.take` deadline), `src/RimMandrake/Utils/run_selftests.py` (the nightly), `src/RimMandrake/Utils/nightly_room.py`
(the nightly's yield to the machine line), `src/RimMandrake/Utils/nightly_scope.py`
(`run --remainder`, and the hand-down of the machine line), `src/RimMandrake/Utils/known_reds.py` (the weekly remainder route), the weekly parts of
`src/RimMandrake/Utils/ops_watch.py` (`nightly_news`, `red_groups`, `RerunGate`), `src/RimMandrake/rimflow/red_dispatch.py`
(`night_details`), `src/RimMandrake/Utils/seat_sync.py` (the
runner clone's sync), and the units `rm-tip-check.{service,timer}`, `rm-selftests-weekly.{service,timer}` and, on SteveDesktop,
`stevedesktop/rm-verified-pointer.{service,timer}`.
Tests: `src/RimMandrake/Utils/selftest_test_budgets.py`.

## What each part accepts

- **The door** accepts a publish, as today: a candidate commit and its changed paths. It selects its checks as today
  (`tree_selection`, `selected_pipeline`). The budget then decides which of the selected checks run now.
- **The tip check** accepts origin/main. Its input is the range from the last-verified pointer to the newest tip.
- **The nightly** accepts the tests that `nightly_scope.tests_for` names and every door check (`nightly_door_checks`), as
  today. The budget then decides which run tonight.
- **The record** accepts three logs: the door's timing record (`door_timing.log_path`), the tip check's record
  (`<RM_ROOT>/tip-check/record.jsonl`) and the nightly's record (`<RM_ROOT>/test-budgets/nightly_record.jsonl`). A line
  that cannot be parsed is skipped and counted. A missing log reads as no record, never as zero catches.

## The record rule

A check holds a place inside a budget by its record: real catches per second of cost.

- **A catch** is a red that stopped or turned back work:
  - at the door, a red check of a publish whose result is REFUSED. When a refused publish has several red checks, each
    gets an equal share of one catch. A red in a publish that landed is noise (a standing or chance red), not a catch;
  - at the tip check, a confirmed new red (red again alone, and not red on main before);
  - at the nightly, a FAIL of a test that passed on the night before.
- **The cost** of a check is its median seconds over its recorded runs.
- **The score** is `(catches + 1) / (runs + 1) / median_seconds`. The `+ 1` gives a check with no record a trial place
  near the top, so a new check is not starved. A check with many green runs sinks.
- **The order**: a check whose own file the change edits goes first, and so does a selected tree check whose row
  names `door_first` (the danger its class guard keeps off main). Then, at the door, the rest by median seconds,
  shortest first (door_fits_the_shortest_first); at the tip check and the nightly, the rest by score, highest first.
- **The fit**: checks are taken in order while the estimated wall time still fits the budget. The estimate places each
  check on the least-loaded of the workers that the machine's check line lets run now (`test_budget.workers_now`: the
  door's pool of six, less when `treecheck_slots.checks_n` or the load cap `treecheck_slots.load_cap` allows fewer;
  one when the load cannot be read), by its median seconds. A check with no record uses the median of all recorded
  checks. A check that does not fit is left out, and the fit goes on to smaller checks.

## Promises

- **door_fits_its_budget.** While the budget is on, the door runs only the selected checks that the fit keeps inside
  the time left before its deadline, on the workers free now (the fit). Every left-out check is printed and written to
  the door's timing record (`deferred`). The tip check reads the same range after landing.
- **door_fits_the_shortest_first.** Design 0.2.0, part 4. While the budget is on, the door's fit takes the edited
  checks and the `door_first` guards first, as before, then the rest by median seconds, shortest first
  (`test_budget.SHORTEST`), so the door runs the most selected checks inside its time. The tip check and the nightly
  keep the score order (`test_budget.SCORE`). Evidence: 48% of the check-runs that the door selected were deferred
  (26,164 of 54,363, 72 hours to 2026-12-09); a simulation over 544 publishes with deferrals ran 26% of the deferred
  check-runs in the same check-seconds with this order.
- **door_runs_the_checks_near_the_change_first.** While the budget is on, a selected check is NEAR the change when its
  row's `inputs` names a changed path literally (no glob), or its own file imports or names a changed `.py` file one
  step away (`run_selftests._direct_deps`; never the import graph's longer paths, a recorded read or a glob)
  (`test_budget.near_the_change`). A near check earns its place at the landing (`earns_a_place`: "near the change") and
  the door's fit takes it after the edited checks and the guards and before the shortest-first rest. The budget is
  unchanged: the rule adds no time to the door, it changes which selected checks fill it. The door prints the near
  checks and notes them `near` in its timing record. The tip check and the nightly pass no near set. Evidence
  (RIMMANDRAKE_FIX_PUBLISH_DOOR_LETS_BREAKS_LAND_POINTER_STALLS_AN_HOUR, 2026-12-13): the doors of 74df0a76d2 (405
  selected, 41 ran) and c7e479e279 deferred or left to the nightly `selftest_any_provider_launch_kinds.py`,
  `selftest_one_live_run_per_mod.py` and `selftest_range_maps.py`, each near its change, and each went red on main and
  held the verified pointer. A replay of those doors with this rule (their recorded changed paths, selection and check
  time, the record of 2026-12-13) runs `selftest_any_provider_launch_kinds.py` and `selftest_range_maps.py`. A near
  check that does not fit the time left is still deferred: `selftest_one_live_run_per_mod.py` (2 s; the door of
  74df0a76d2 had 19 s on six workers, and its 8 edited checks took 86 s of that first), `selftest_tick_names.py` (20 s)
  and `selftest_work_bundle.py` (16 s; 7 s of check time). Running every near check past the budget, as an edited check
  runs, would have caught all five; over 1,620 budgeted publishes of 2026-12-12 and 2026-12-13 it adds no time to 71%,
  and 19 s on average, 62 s at the 90th percentile and 359 s at most (wall on six workers), past the 120 s door limit.
  The rule's own reading of the near set takes 0.3 s for 585 rows.
- **door_counts_from_the_publish_start.** The door's deadline is the publish's start (the door's timing record, `_t0`)
  plus `DOOR_BUDGET_S`, less the landing's reserve: the 90th percentile (nearest rank) of the landing tail of the last
  `TAIL_SAMPLE` landed publishes (`total_s - checks_end_s`; the publish writes `checks_end_s` when its door checks end),
  or `DOOR_TAIL_S` with no record. So a small publish ends inside `DOOR_BUDGET_S` from start to PUBLISHED, unless its
  landing is slower than its record (a push race).
- **a_budgeted_check_starts_only_if_it_can_finish.** Under a deadline (door, tip check, nightly door checks), a check
  whose recorded median seconds no longer fit the time left is deferred before it starts, and again after it takes a
  check slot. It reads as deferred (unmeasured), never refused. A check with no record uses the median of all recorded
  checks.
- **door_runs_a_class_guard_first.** While the budget is on, a selected check whose row names `door_first` (a tree check
  in `publish_tree_checks.json`, or a pipeline test in `pipeline_tests.d/tests/`) goes into the fit with the checks the change edits, ahead of the score
  order. A cheap class guard with a long green record scores low and was deferred: the door of 14b3ec8ae8 deferred the
  3 s live-settings lint, and a live `dispatcher_schedule.json` read landed and rang the tip check
  (RIMMANDRAKE_FIX_TIP_CHECK_RED_4C81A81B, its third ring). The doors of 23dd9d8e45, b163cfdc1f and 36e09b0e89 deferred three
  form checks that are pipeline tests (`boundary_check.py`, `selftest_no_bare_cuts.py`, `selftest_failure_counter_lint.py`)
  with 170 to 294 others, and the three reds held the last-verified marker. `door_first` holds the danger the guard keeps off main, never `true`.
- **door_never_defers_an_edited_check.** While the budget is on, a selected check whose own file the change edits is
  never deferred and never cut: it runs with no deadline (`publish.NEVER_DEFERRED` on a copy of its row), in the fit
  or, when it does not fit the budget, beside it, and its red refuses the publish as any red does. A check that fits is
  marked too: the door of a1a53b031d2e kept the edited selftest_test_budgets.py in its fit and its run-time deadline
  still deferred it ("the budget ended") behind a check-slot wait. A door
  that selects an edited pipeline test also waits for its independent tree with no deadline (`publish.lane_deadline`),
  so the edited check is not deferred with the whole door: on 2026-12-09 three of 39 SteveDesktop publishes that
  selected a pipeline test found no tree within the budget and ran no check at all (none of 95 on Archmagi). Every
  other check keeps the budget; an edited whole-tree check whose door finds no tree is still deferred. Instance: the door of 00d8599edd (2026-12-09 4:21 PM PST) edited
  selftest_control_settings.py and selftest_settings_legacy_readers.py, deferred both with 339 others, and both went
  red on main and held the pointer (RIMMANDRAKE_RESCUE_STUCK_VERIFIED_POINTER_BEFORE_PIPELINE_FLAILS). The rule is
  narrow on evidence: every rimflow test reads 550 to 565 files (`door_inputs`), so "never defer a check that reads a
  changed file" would have run 250 to 370 checks at each of that evening's doors; and a check that imports a changed
  module directly was 91 checks at 14b3ec8ae8 and 124 at 00d8599edd. The edited-file rule, measured over the 199
  commits of 3e43d6b3bf0a..cc612119a386: 24 commits (12%) edit a selected check, a median of 1 check each (most 8); the
  longest such check per commit has a median of 4.8 s, 90th percentile 83.5 s, most 126 s (tip record medians). Such a
  check goes first in the fit, so a door passes its 120 s only when the check outlasts it, or when it waits for a check
  slot that other publishes hold: it waits with no deadline, as the comparison of a red on the base commit does. `door_first` (door_runs_a_class_guard_first) does not
  generalise to this: it orders a check first in the fit and still lets the fit defer it, except for a cheap guard
  (door_never_defers_a_cheap_class_guard).
- **door_never_defers_a_cheap_class_guard.** While the budget is on, a selected `door_first` guard whose median is
  `test_budget.CHEAP_S` or less, and that the fit leaves out, runs anyway with no deadline (`publish.NEVER_DEFERRED`), as
  an edited check does, and its red refuses the publish. A dearer guard keeps the fit. Instance: the door of 7f4bb05f72
  (2026-12-12 4:51 AM PST) began with 0 s left for checks, because the landing reserve (145 s, the 90th percentile of
  the last 50 tails) passed the 120 s budget; it deferred `tests_name_their_part.py` and the live-settings lint
  (`door_first`) with 40 others, and a test row naming a whole folder landed and rang the tip check
  (RIMMANDRAKE_FIX_TIP_CHECK_RED_C17EA340, its second ring). While the reserve passes the budget, ordering a guard first
  runs nothing. The cost is bounded by CHEAP_S for each guard: of the three `door_first` rows, `tests_name_their_part.py`
  (median 0.5 s) and `boundary_check.py` (3.3 s) run past a spent budget, and the live-settings lint (median 23 s)
  keeps the fit (SteveDesktop record, 2026-12-12). Test: `selftest_test_budgets.py t_door_never_defers_a_cheap_class_guard`.
- **door_skips_red_on_main.** While the budget is on, a check that is red on main (a refresh red, or a red that the tip
  check recorded) does not run at the door. It runs on the tip check.
- **door_never_waits_for_a_slot.** While the budget is on, a publish never takes the wide tree-check slot. A wait for an
  independent tree or for a check slot that reaches the end of the budget ends: the checks that did not start are
  deferred, and the publish lands.
- **door_cuts_a_check_at_the_budget.** While the budget is on, a check still running at the end of the budget is ended. It
  reads UNMEASURED, not refused (as an ended check reads today), and the tip check runs it.
- **a_red_at_the_door_still_refuses.** A check that ran inside the budget and is red after the change still refuses the
  publish, as today (the comparison on the base commit runs past the budget: a red is rare, 777 of 25,518 runs).
- **door_keeps_its_budget_when_the_pointer_is_stale.** The budget is on whenever the one setting is on. When the
  pointer does not guard (no pointer, a tip check reading older than `POINTER_FRESH_S` or one that could not look, or no
  runner clone synced to the pointer within `POINTER_FRESH_S`), the door says so in its budget line and still fits its
  time. The owner, 2026-12-06: "Less tests within time > too many tests." Before this, the stale case ran the full door:
  60 publishes of 2026-12-05/06 (UTC) with a median of 546 s and a worst of 3,576 s, every one for "no runner clone
  synced to the pointer within 3600 s". A deferred check waits for the tip check, which reads every range from the
  pointer; the deadman promise on `rm-tip-check.timer` (`reading.json`, max_age 2h) rings when the tip check dies.
- **one_setting_restores_today.** `python3 src/RimMandrake/Utils/test_budget.py off` writes the one setting
  (`<RM_ROOT>/test-budgets/setting.json`, `{"on": false}`). Then the door, the tip check's pointer guard and the nightly
  behave as before this page. `on` and `show` do the rest. A setting that cannot be read reads as off.
- **tip_check_fits_its_budget.** The tip check fits its pass on the workers free now (the fit), and starts no check
  that cannot finish by its deadline (a_budgeted_check_starts_only_if_it_can_finish). A check red in the pass is run
  again alone in the same run, past the budget (tip_check_confirms_every_red_of_a_pass). Only the confirmations, the
  reading at the pointer's own commit, the break search, the alarm and the ticket of a new red run past the budget.
  Before this, a pass of 326 checks took 719 s against 600 s (2026-12-06 19:03 PST): four checks cut at the deadline
  and two reds confirmed past it.
- **tip_check_drains_a_large_cut_set_in_budget.** When `state.deadline_cut` holds checks, a tip check run gives one
  cut check its full attempt alone (no deadline), then fits the remaining open checks into what is left of
  `TIP_BUDGET_S` on the verifier workers as an ordinary run does (if the lone attempt exhausts the budget, no second
  check starts past it). Only a check that started and was cut by the deadline (recorded by `door_timing` with
  `rc=None`), or a red check whose solo confirmation was cut at `CHECK_CAP_S`, joins `deadline_cut`; checks
  deferred before starting never join it. Incident: on 2026-12-08 02:08 PST, 166 checks sat in `deadline_cut` and
  each run ran 1 check alone for hours, holding the pointer 160 commits behind origin/main
  (`RIMMANDRAKE_FIX_TIP_CHECK_DRAINS_DEADLINE_CUT_ONE_PER_RUN`).
- **tip_check_moves_the_pointer_on_green.** The tip check selects, on the newest tip, the checks that the range
  from the pointer to that tip touches (the door's own selection, which EVER RED OR CHEAP filters at both places
  since 2026-12-11: `design/specs/2026-12-11-tests-earn-their-place/boundary.md`). It runs them in record order inside
  `TIP_BUDGET_S`. When no check fits what is left of the budget, the first check runs alone past it, so a check
  longer than the budget cannot hold the pass for good. When every selected check of the pass has run green, or red only where it was already red on main,
  the pointer moves to that tip. A pass that the budget cuts goes on at the next run, on the same tip, while that tip is
  on origin/main.
- **tip_check_red_holds_the_pointer.** A check red on the tip, red again alone, not red on main before, and green at
  the pointer's own commit (tip_check_holds_no_pointer_for_a_red_with_no_break), that the tip check does not eject
  (tip_check_ejects_a_break and its fall backs), holds the pointer where it is. The tip check then raises the alarm (`tip:red:<test>` through `incident.signal`), files or notes
  the one fix ticket of that check (a fixed name per check, `RIMMANDRAKE_FIX_TIP_CHECK_RED_<hash>`; a closed ticket
  is reopened first, `rimflow live --result broken`, because a note on a done item reaches no worker), and offers the
  revert: the commits of the range that touch the check or its inputs, as one `git revert --no-edit <sha>...` line in
  the alarm, the ticket and the reading; the alarm's text says why the red was not ejected.
- **tip_check_holds_the_pointer_on_a_check_that_could_not_look.** A check that could not take its reading prints the
  unmeasured phrase and exits `unmeasured_exit.UNMEASURED_RC` (75); both halves are needed, and the one decider is
  `unmeasured_exit.could_not_look`. The door and the nightly door read it UNMEASURED, not refused; the selftest runner
  reads it UNMEASURED; the budget record counts it as no red. In the tip check it is never done and never red: the pointer
  stays, with no alarm and no ticket. A pass whose only open checks could not look is finished, so the next run takes the
  newest tip, and the pointer moves only when each such check reads. Danger: exit 0 after COULD NOT LOOK read green on
  SteveDesktop at `0cea7c3b9cb2` and `5d2167e2c818`, where Archmagi read the CS1061 break of the companion
  (`selftest_game_version_guard.py`, `design/specs/2026-12-15-tip-check-on-stevedesktop/trial.md`). On Archmagi, in a
  transient unit with the tip check's PATH, that check read `0 could not look` on 2026-12-15, so it holds no pointer
  there. Tests: `selftest_test_budgets.py` (`t_a_check_that_could_not_look_is_unmeasured_at_the_door`,
  `t_tip_check_holds_the_pointer_on_a_check_that_could_not_look`), `selftest_unmeasured_exit.py`,
  `selftest_run_selftests.py`.
- **tip_check_confirms_every_red_of_a_pass.** A run confirms each red of its pass alone in the same run, with no
  deadline (each confirmation is bounded by `CHECK_CAP_S`, as a check alone is), and settles each: red on main, no
  break, or a new red. Cause: a confirmation bound by the deadline declared one new red per run; three reds on one tip
  took three runs (2026-12-09, 7:49 PM to 8:53 PM PST). The reds that went red that day have medians of 1 to 123 s.
- **tip_check_holds_no_pointer_for_a_red_with_no_break.** When a new red is confirmed and a pointer exists, the same run
  runs the check alone on a checkout of the pointer's own commit. Red there too: no commit of the range caused the red
  (the cause is the test, the machine or an outside state such as a meter, a clock or a live setting). The check is
  recorded red on main with the cause class `no-break` (state `no_break`, reading `no_break`), its one fix ticket is
  filed as for a red already red on main (tip_check_red_on_main_files_its_fix_ticket, the ticket text names the cause
  class), no alarm is raised, and the pointer is not held for it. Green at the pointer, or a reading that could not
  tell: a new red, as before. Instance: on 2026-12-09 `selftest_designer_mend.py` read the live Codex meter and went red
  when Codex had no quota left, and the pointer was held for it.
- **tip_check_reads_a_landed_fix_first.** A new red holds the pointer on a pinned pass
  (tip_check_moves_the_pointer_on_green), and a later commit of `tip..newest` selects that check (the door's own
  selection); or a check was cut at the deadline and the later commit edits the check's own file. Then the next run first runs
  that check alone on the newest tip. Green there ends the pinned pass: the pass takes the newest tip, with the check
  counted green and the greens of the old tip carried as tip_check_carries_green_checks_while_red_holds_pointer says, and
  the pointer moves by the ordinary rule. Red there, or a later range that does not select it: the pinned pass goes on.
  Cause: a pass pinned on an old tip ended before the tip check read a fix that landed after that tip (2026-12-09).
  A deadline-cut check needs the same route: on 2026-12-10 the Stop-hold fixture's clone return scanned live borrower
  roots and was repeatedly cut on the pinned pass. The offline fixture verifies that a landed repair can end that pin.
  A broad input selection alone does not promote a cut pass: unrelated factory traffic otherwise keeps retiring
  its saved progress. The cut check gets its ordinary full attempt on the pinned tip instead.
  An unresolved alarm also keeps the fix-first route after a partial repair promotes the pass and clears `new_reds`;
  an alarm already classified red on main does not promote the pass. On 2026-12-10 a declaration repair promoted the
  live pass while the build-match alarm remained, and the later build-match fixture repair still needed this route.
  A completed pass that leaves a new red also reads a landed fix before resuming its saved fallback target.
- **tip_check_ejects_a_break.** Design 0.2.0, part 1 (`design/specs/2026-12-09-pointer-ejects-a-break/design.md`). A
  new red (red on the tip, red again alone, not red on main before, green at the pointer's own commit) has its break
  searched: the first commit of the check's suspects in `pointer..tip` at which the check reads red, its parent green
  (the search of tip_check_moves_the_pointer_to_the_commit_before_a_break). When the check's earlier ejection's revert
  is in the range, the search starts after that revert. The tip check then reverts that one commit on origin/main by
  itself: one revert commit made by plumbing on the tip, with no working tree (a temporary index, `git apply --cached
  --3way` of the reversed change). Its subject names the reverted commit, the red check and the first line of the red
  output; its body names the item and the way back; its last line is the trailer `Tip-check-ejects: <sha>`. The
  records under `infrastructure/state/` (the ledger, item prose, queue) are never reverted: a revert leaves them as
  the tip holds them. The revert is tested (tip_check_ejects_only_a_clean_green_revert), then landed by the door's way
  of landing: under the machine's push lock (`publish.push_lock`), fetch; when origin moved past the tested tip, the
  revert's change is replayed onto the new tip (a replay that does not apply is not landed); push to `main` with the
  clone's push hooks, never forced; a lost race retries, up to `publish.MAX_TRIES`. Reds whose break is the same commit
  are ejected by one revert. The tip check then reopens the item of the reverted commit: the item whose close (or
  build) names that sha; else the item that the commit subject names; else the one fix ticket of the check, as today.
  A closed item takes `rimflow live --result broken` first, then the note (a note on a done item reaches no worker).
  The note gives the red output, the revert's sha and the way back: revert the revert, repair, publish. Each ejection
  writes one Conductor log line (`TIP CHECK EJECT:` the commit, its item, the check, the revert's sha) and one line in
  `<RM_ROOT>/tip-check/ejections.jsonl`; the reading's `ejected` names them, and the journal's summary line counts
  them. An ejected red raises no alarm and starts no rescue. It keeps the pointer off its tip; the next run takes the
  newest tip, which holds the revert, the ejected check runs on every pass until it reads green, and the pointer moves
  by the ordinary rule. Nothing is lost: the commit stays in history. A selftest pushes a revert only to a fixture's
  local origin. Cause: one break held every later commit, and each repair that landed after it, for a median of 88
  minutes (25 holds, 2026-12-05 to 12-09; 313 to 710 minutes a day).
- **tip_check_ejects_only_a_clean_green_revert.** Before the revert lands, the tip check runs, on the reverted tree
  (the revert on the tip), the red checks and each check that the reverted paths select (the door's own selection),
  with no deadline; a red there is run again alone. All must read green, or red only where red on main before or red
  on the tip for another new red. The fall back is the hold of before, whole (tip_check_red_holds_the_pointer: the
  alarm, the fix ticket, tip_check_rescues_a_held_pointer_at_once, the move to the commit before the break), in each
  case: the search finds no single break; the revert does not apply cleanly (on the tip, or replayed onto a moved
  origin/main); the reverted tree is not green; the break is a revert that the tip check made
  (tip_check_never_reverts_its_own_revert); the same change was ejected for the same check inside 24 hours
  (tip_check_ejects_a_commit_once_a_day); the push is refused; the ejection setting is off (one_setting_restores_the_hold).
  The reading's `not_ejected` names the cause per check.
- **tip_check_never_reverts_its_own_revert.** A break whose message carries the trailer `Tip-check-ejects:` is a
  revert that the tip check made. It is never reverted: the red falls back to the hold. Danger guarded: two runs that
  undo each other without end.
- **tip_check_ejects_a_commit_once_a_day.** A change that the tip check ejected for a check is not ejected again for
  the same check inside `tip_eject.ONCE_S` (24 hours): the same change is the same sha, or the same stable patch id
  (`git patch-id --stable`; a revert of the revert, or a cherry-pick, lands the same change under a new sha). The second
  red falls back to the hold, and one Conductor log line (`TIP CHECK EJECT REFUSED:`) names both commits. A record line
  whose time cannot be read counts as inside the 24 hours. Danger guarded: a worker that lands the same break again in a
  loop.
- **one_setting_restores_the_hold.** The ejection has its own setting, a second setting beside the one of
  one_setting_restores_today: `python3 src/RimMandrake/Utils/tip_eject.py off` writes
  `<RM_ROOT>/tip-check/eject.json` (`{"on": false}`), and a new red then holds the pointer as before the design (the
  hold, the alarm, the fix ticket, the rescue). `on` and `show` (the setting and the ejections of the last 24 hours) do
  the rest. No setting written reads on; a setting that cannot be read reads off. `test_budget.py off` does not touch it.
- **tip_check_does_not_reopen_for_stale_tip.** When a pinned multi-run pass sees a red at `tip` and that check's fix
  ticket is already closed (`REOPEN_STATES`) at a commit (`model.current_sha`) strictly after `tip` (resolved via
  `git rev-parse` and `git merge-base --is-ancestor`, so short 12-character closing SHAs compare cleanly), the tip
  check still holds the pointer at the base commit (never moving it to the red pinned commit), but skips the
  ejection search and revert, keeps no alarm to clear on the closed ticket, and skips signaling
  `incident.signal`, skips reopening (`live --result broken`) and noting the closed ticket, and skips launching a
  rescue unit for it. A red at the closing commit itself, at any commit after it, or on a ticket with no closing commit
  SHA fails safe and still reopens. Incident: on 2026-12-09 `RIMMANDRAKE_FIX_TIP_CHECK_RED_B55B68BB` closed at
  `55d87e21cece` (20:22 PST), and four minutes later a pinned pass finishing `03486f5b2f0a` (an ancestor of
  `55d87e21cece`) saw the pre-fix failure and reopened the ticket as outage 3.
- **tip_check_red_on_main_files_its_fix_ticket.** A check red on the tip, red again alone, and already red on main (the
  tip check's own `reds_on_main`, the door read refresh's reds, or the first pass with no pointer) holds no pointer and
  raises no alarm, but the tip check still files or notes its one fix ticket (`ticket()`, the same ticket as a new
  red), once, with the check's failing lines, and keeps the check in the state's `alarmed` list so that it runs on
  every pass until it reads green and the clear reading is written. Cause: `selftest_start_check.py` was red on main
  from 2026-12-08 03:37Z, known red, and no ticket existed for it (the ledger held none named
  `RIMMANDRAKE_FIX_TIP_CHECK_RED_2D9055ED`).
- **tip_check_alarm_carries_a_reason_without_fail_lines.** The reason that an alarm, a fix ticket or a note of the tip
  check gives for a red check is the check's FAIL lines (`publish.red_reading`). When the check prints no FAIL line (a
  guard that prints `REFUSED`, a crash), the reason is `no FAIL line; it ended:` and the check's last non-empty lines
  (`red_text()`), never `no FAIL line` alone. Cause: from 2026-12-04 to 2026-12-11, 8 rings on 6 tip-check items gave
  only `no FAIL line` (`tests_name_their_part.py` printed `REFUSED` lines), so each reader ran the check again to learn
  why.
- **tip_check_clears_its_alarm_on_green.** When a check whose fix ticket the tip check filed reads green on a later
  tip, the tip check writes the clear reading on that ticket once. Such a check runs on every pass until it reads green,
  whether or not the range touches it. The clear reading is a RUNNER note that starts `ops_watch: cleared at`
  (rimflow `model.CLEARED_NOTE`), so the ticket can close `--ring-class true-reading`.
- **tip_check_runs_under_the_door_bypass.** The door's bypass (`publish.door_bypass`: the `RM_PUBLISH_SKIP_*`
  variables or the host file, on the owner's order of 2026-12-04 8:13 AM PST) skips the door's checks only. The tip
  check selects and runs the range's checks under it. `RM_PUBLISH_MEASURE_PAST_BYPASS=<reason>` makes one publish run
  its checks past the bypass, to measure the door; it only ever runs more checks, never fewer.
- **tip_check_starts_the_pointer.** With no pointer yet, the first finished pass sets it to its tip, and every red of
  that pass is recorded as red on main (no baseline exists to call it new).
- **verifiers_do_not_overlap_on_shared_lock.** `tip_check.py` and `door_reads_refresh.py` both take `<RM_ROOT>/verifier.lock`
  before running checks, so at most one verifier runs in `rm-verifier.slice` at a time. A refresh that finds it held
  exits 0 with `stopped: "another verifier holds the lock"`. A tip check that finds it held waits for it, up to
  `door_reads_refresh.TIP_WAIT_S`; the refresh gives it the lock before its next batch (`give_way`). A tip check whose
  wait ends unanswered exits 0 with the same `stopped`. The budget `TIP_BUDGET_S` starts when the tip check holds the lock.
- **verifier_caps_its_worker_pool.** `publish._run_tree_checks` accepts `max_workers`, and `tip_check.py` caps both its
  fit and its check pool at `min(workers_now(), VERIFIER_MAX_WORKERS)` (3), so a verifier in `rm-verifier.slice`
  (`CPUQuota=400%`) does not spawn 6+6=12 concurrent checks and CFS-throttle `/proc/loadavg`.
- **tip_check_carries_green_checks_while_red_holds_pointer.** While a new red holds the pointer, moving to a newer tip
  under the same pointer carries forward checks that passed on the previous tip and are untouched by `prev_tip..tip`
  (never carrying `alarmed`, `new_reds`, or `reds_on_main`), so a single red does not re-run ~328 already-green checks
  on every unrelated commit.
- **tip_check_moves_the_pointer_to_the_commit_before_a_break.** One break must not hold back the verified commits
  before it. When a pass on the tip holds new reds and the pointer exists, the tip check looks for the break of each new
  red: the first commit of `pointer..tip` (first parent) at which the check reads red. The suspects are the commits of
  the range that touch the check, its imports or its declared inputs (the revert offer's commits), oldest first; the
  search is a binary search over them, one probe per step, each probe the check alone on a checkout of the suspect.
  The target is the parent of the earliest break. The tip check then runs, at the target, every check that
  `pointer..target` selects under the same EVER RED OR CHEAP rule as the tip pass (recording deferred checks for
  the nightly), every alarmed check and every new red, excluding nightly-only tree checks and the checks carried from the tip: green on
  the tip and not selected by `target..tip` (never an alarmed check, a new red or a red on main). When every one of them
  reads green, or red only where it was red on main before, the pointer moves to the target, and the tip pass goes on
  from it. A new red at the target is searched the same way and the target steps back to the commit before its break.
  The pointer stays, and the reading's `fallback` says why, when no suspect reads red, when the break is the first
  commit after the pointer, or when a check is red at the target and its break cannot be found. The target's checks
  fit the run's budget; those that do not fit run first at the next run (state `fallback`), before the tip pass. One
  search per pointer and set of new reds: a later run with the same pointer and the same new reds does not search
  again. Incident: on 2026-12-09 the pointer sat at 3e43d6b3bf0a from 4:10 PM to 7:03 PM PST while
  selftest_tests_read_no_live_settings, selftest_settings_legacy_readers, selftest_control_settings, selftest_report_cards
  and selftest_ticket_lane_advancing_list went red in turn; every new tip brought a new red, so the dispatcher clone ran
  4:10 PM code for three hours (RIMMANDRAKE_RESCUE_STUCK_VERIFIED_POINTER_BEFORE_PIPELINE_FLAILS).
- **tip_check_discards_a_fallback_without_held_reds.** Before resuming a saved fallback target, the tip check
  discards it when none of its reds still holds the pointer: each red left `state.new_reds`, read green on the
  newest tip in the fix-first reading, or is already known red on main. The current pass then uses the remaining
  budget for its selected checks. A fallback with at least one recorded red still held keeps its place before the
  pass, even when another recorded red was repaired. Offline simulation: yes, saved fallback state
  and a fixture clock decide whether an obsolete target consumes the pass's budget. Incident: on Archmagi,
  `state.new_reds` and `reds_on_main` were empty, but a fallback for repaired checks still spent the run on old
  commits; the 2026-12-10 13:28 PST reading ran one of 469 selected checks after printing zero seconds left.
- **tip_check_rescues_a_held_pointer_at_once.** When a new red holds the pointer, the same pass starts the fix run of
  that red's fix ticket, with no wait for a lane pick: once per new red and pointer it lifts a stop on the ticket
  (`list_dispatch.py clear`) and raises it to the head of the line (`rimflow raise`); on every reading it starts the
  Workshop Pipeline's run-now on the ticket (`list_dispatch.py tick --apply --only <ticket>`) in its own transient
  user unit launched through `control.launch_unit` (`family: list_dispatch`, `item: <ticket>`, `reuse_name: True`,
  unit `rm-tip-rescue-<hash>`), and does not wait for it. So `pipe off` (`all`, `family:list_dispatch`, `item:<ticket>`)
  and a live rescue unit refuse before `systemd-run` runs, and the run-now keeps every gate of the lane (a live run,
  the slots, a hold, a `pipe off`) and goes to Claude (list_dispatch's run-now rule); a raised ticket that the run-now
  cannot place goes first at the lane's next full tick, where every provider can take it. Each
  reading also writes one line to the Conductor log (`TIP CHECK RESCUE:`), with the pointer's sha and age, the red, its
  ticket, what the start did, and the danger the line guards: the dispatcher and the runner clones run the pointer's
  code, so every repair that needs a later commit waits until the pointer passes it. A second reading with the pointer
  still held writes the line again with the new age. A selftest, or a clone that does not hold the door, starts
  nothing and writes nothing. Incident: on 2026-12-09 RIMMANDRAKE_FIX_TIP_CHECK_RED_29EC5267 (selftest_control_settings)
  was reopened at 5:15 PM PST and no fix run started on it before the check read green at 7:01 PM.
- **runner_clone_runs_verified_code.** A runner clone (one marked by `verified_pointer.py mark <clone>`, the clone that
  the timers and the launchers run from) holds the newest data and the pointer's code. After each sync, every `.py` and
  `.sh` path under `src/`, `.claude/` and `infrastructure/githooks/` that differs from the pointer takes the pointer's
  bytes. A path that HEAD deleted and the pointer holds is written back. A path that HEAD added after the pointer stays
  absent until verified. A non-file at a code path, or one that a hand changed during the sync itself, is left alone,
  and the overlay says so.
- **runner_clone_hides_unverified_added_code.** A pipeline code path added after the last-verified pointer (`pmode ==
  000000` in `pointer..HEAD`) is tracked in `rm-verified-overlay.json` with `p: null`. The overlay keeps that path
  absent on disk across syncs and follow-up edits without writing that path during `seat_sync`. `verified_pointer.laid_paths`
  includes that path, so `ops_clocks.deploy_dirty` does not flag that path. `give_back` or a pointer advance past that
  path restores the file cleanly. A hand-kept caller importing an overlay-removed module is still refused by
  `Overlay.check_or_refuse`. Incident: on 2026-12-09 `b153d2b1d47` added `fresh_read_gemini.py` calling three new
  functions in `fresh_read_beside.py`. The old overlay left the unverified file beside the pointer's `fresh_read_beside.py`
  and refused every `/home/mandrake/rm/dispatch` sync on Archmagi and SteveDesktop (`OPS_STEVE_RUNNER_SYNC_RESTORE_AAED`).
- **runner_show_names_overlaid_paths.** `verified_pointer.py show [clone]` reads each runner clone's
  `rm-verified-overlay.json` (`describe_overlay`) and prints every overlaid path by name, marking newly-added files
  held out of the working tree as `(held absent)` and paths whose working bytes differ as `(working tree differs)`.
  A runner clone with zero overlaid paths prints `overlaid (<clone>): none`; an unreadable overlay record or missing
  clone prints `COULD NOT LOOK` with its cause, never `none`. Incident: on 2026-12-09 at 3:05 PM PST two overlaid files
  read as plain dirt in `git status` and were restored to `HEAD` by mistake because `verified_pointer show` printed
  only the count (`RIMMANDRAKE_FIX_POINTER_OVERLAY_NEW_FILE_STALLS_DISPATCH_CLONE`).
- **runner_code_ref_reads_overlay_pointer.** `verified_pointer.running_code_ref(repo)` returns a `probe_result.Answer`:
  `value(pointer)` when a runner clone (`rm.runsVerified=true`) holds overlaid code (or an unupdated overlay `head`)
  behind `HEAD`, `value("HEAD")` when the clone is not a runner clone, has no overlay, has `HEAD` at or behind
  `pointer`, or has zero overlaid paths at a matching `head`, and `could_not_look(cause)` when a runner clone's overlay
  is unreadable, corrupt, missing its pointer commit, or diverged from `HEAD`. Callers checking whether a landed commit
  runs on disk (`deadman_check.deployed_fix`, `ops_watch.code_holds`) compare against this ref rather than `HEAD`.
- **runner_clone_leaves_mod_code_at_head.** A mod's own folder is the mod's build, not the pipeline's code. The overlay
  leaves at HEAD's bytes every path under `src/RimMandrake/<Folder>/` whose folder name starts with a capital letter
  (except `Utils`), and every path under `src/` outside `src/RimMandrake/`. So a mod's certificate reads the same in
  the runner clone as in every other clone. A clone laid by an older rule gives such a path back to HEAD at its next
  sync. Incident: on 2026-12-06 the dispatch clone held FlowWorks's selftests at the pointer's bytes, its certificate
  refused 43 of 78 bars as stale stamps that a clean clone certified, and the zero-token rerun could not clear them
  (RIMMANDRAKE_REPAIR_FLOWWORKS_FORM_REFUSAL_AT_THE_RUN_EIGHT).
- **runner_clone_parks_a_hand_path.** A runner clone has no hands. Before each sync or lay plans the overlay, each
  tracked code path (or held rules file) whose bytes are no commit's (not HEAD's, the target's or the pointer's, nor
  the overlay's own) is copied to `.git/rm-dirty-parked-hand-*/` and takes HEAD's bytes, with a line that names the
  paths and the park, and `parked` in `runners.json`. So the clone always runs one commit's code. A dry run parks
  nothing. `give_back` (unmark) still leaves a hand's bytes as they are. To run a fix in a runner clone, publish it.
  Incident: on 2026-12-05 from 22:32 to 23:47 PST a hand's `form_fault.py` without `landing` stayed in the dispatch
  clone while `maturation_dispatch.py` moved on to call it, and every dispatch tick died
  (RIMMANDRAKE_REPAIR_RUNNER_HAND_PATH_FROZE_TICK).
  `ops_clocks.py check` does not count a path that holds the
  overlay's bytes as a local edit of the deploy (`verified_pointer.laid_paths`); a hand edit still counts.
- **overlay_imports_grep_reads_only_python_callers.** The overlay compatibility search reads only pipeline Python
  callers that enter its decision, in bounded literal path batches. Mod assets, other non-Python files and selftests
  are not searched. Compatible and incompatible caller decisions stay the same. Test:
  `src/RimMandrake/Utils/selftest_verified_pointer_overlay.py`.
- **collect_import_refs_skips_unbound_expressions.** The overlay import reader walks no expression children when
  the scope has no bound repository module alias: such an expression adds no module attribute reference. Direct
  and nested imports still name their required exports, and expressions in scopes with aliases retain the guard
  and shadowing rules. Test: `src/RimMandrake/Utils/selftest_verified_pointer_overlay.py`.
- **runner_overlay_refuses_incompatible_imports.** Before `verified_pointer` lays an overlay (and before `seat_sync` or
  `publish._move_branch` advances HEAD under an overlay), `Overlay.check_or_refuse` parses the resulting pipeline Python
  files and checks that every import and module attribute access (`from m import f` and `m.f`) involving an overlaid or
  overlay-removed file resolves against the post-overlay module's exports. If laying the overlay would drop a function or
  attribute a caller uses, delete an imported module, or break parsing of an imported module, the overlay is refused
  (`OverlayRefused`, CLI exit 1) with no files overwritten, `runners.json` records `ok: false` with the refusal, and
  `incident.signal` raises `verified_pointer:overlay_incompatible` naming both files. A dry-run sync raises no alarm.
  Incident: on 2026-12-05 10:32 to 11:47 PM PST the Dispatcher clone ran an old `form_fault.py` beside a new
  `maturation_dispatch.py` and every Maturation tick died on `AttributeError: form_fault.landing` for 75 minutes
  (`RIMMANDRAKE_VERIFIED_POINTER_PY_OVERLAY_REFUSE_TO_LAY_AN`).
- **runner_publish_keeps_verified_code.** Every branch move in `publish.py` (`rebase`, `_carry_landed_repair`,
  `_end_on_main`) takes the clone's sync lock (`rm-seat-sync.lock`) and, in a runner clone, parks any hand code paths,
  plans the verified overlay, passes `overlay.protected` to `seat_sync.reset_merging`, and applies the overlay record
  after the move. So a ledger publish in the dispatch clone (via `testq/ingest.py` -> `publish.rebase`) never 3-way
  merges a later upstream hunk onto overlaid pointer bytes (creating code bytes of no commit), never overwrites a
  newly-changed code path with unverified HEAD bytes, and never races a concurrent `seat_sync.py`. Incident: 8
  `rm-dirty-parked-hand` events in `/home/mandrake/rm/dispatch` on 2026-12-06
  (RIMMANDRAKE_FIND_WRITER_OF_NO_COMMIT_BYTES_IN_DISPATCH_RUNNER).
- **runner_displaced_move_keeps_overlay_recorded.** When `seat_sync` or `publish._move_branch` moves `HEAD` to its
  target under `overlay.protected` and then raises `Refused` (for example `seat_sync._check_displaced` pinning a
  concurrent commit to `refs/rm-rescued/<sha>`), `overlay.apply()` still runs while `HEAD == target`, recording every
  newly-protected code path in `rm-verified-overlay.json`, while the refusal itself still stands and exits non-zero. A
  refusal before `HEAD` moves leaves `rm-verified-overlay.json` untouched. Incident: on 2026-12-09 06:51-06:53 AM PST
  on Archmagi, displaced ledger commits `6a2d4325ac` and `d454c938a8` aborted `seat_sync` after moving `HEAD` past
  `bf924e4eda`, skipping `overlay.apply()` so `rm-verified-overlay.json` missed 4 newly-protected files and
  `restore_stale` exposed unverified code (`OPS_DISPATCH_CLONE_BEHIND_UNSTICK_YUYW`).
- **runner_reset_worktree_rolls_back_on_mixed_reset_failure.** In `seat_sync._reset_worktree` under
  `overlay.protected`, transient `.git/index.lock` or ref-lock contention on `read-tree`, `reset --mixed`, or
  `update-index` is retried so brief concurrent git locks complete the branch move. If `reset --mixed` still refuses
  before `HEAD` moves to `target`, `_reset_worktree` rolls back every non-protected, non-carried path that
  `read-tree -m -u` added, modified, or deleted (restoring both `.git/index` and the working tree to `head`), while
  leaving `overlay.protected` paths at their verified pointer bytes, carried union shards to `reset_merging`'s own
  inode-preserving rollback, and unrelated dirty edits untouched, so a later sync moves level instead of wedging on a
  third version in the index. `seat_sync` also serializes `git fetch` on `publish-fetch.lock` and retries transient
  `incorrect old value provided` / `cannot lock ref` races. Incident: on 2026-12-09 23:11:53 PST on Archmagi,
  `read-tree -m -u` wrote `d56dcaeba2`'s files (`design.md`, `acts.jsonl`, `snapshot.json`, `OWNER.jsonl`,
  `UNSEATED.jsonl`) into `.git/index` and the worktree while `reset --mixed` failed under `HEAD` `70648074da`, wedging
  `/home/mandrake/rm/dispatch` 73 commits behind (`OPS_DISPATCH_CLONE_BEHIND_UNSTICK_YUYW`).
- **runner_clone_holds_rules_with_their_code.** A rules file named in `verified_pointer.RULES_OF` (today
  `ops_watch_rules.json`, read by `ops_watch.py`) takes the pointer's bytes while its code is held back, so old code
  never reads new rules. A change of the rules alone stays the newest. Such a file holds no pause and no hold.
- **runner_sync_is_one_command.** `verified_pointer.py sync <clone>` runs `seat_sync.py` on a marked clone, so
  `land.sh` and the tick keep the overlay. The
  units that pulled the runner clone with `git pull --ff-only` run this command instead.
- **runner_sync_refusal_records_not_ok.** When `seat_sync.py` exits non-zero inside `verified_pointer.sync`,
  `runners.json` records `ok: false` with the exit code (`rc`), timestamp (`synced_at`) and refusal line (`why`), so
  `guarding` and `ops_watch` see the failure instead of stale `ok: true`; a subsequent passing sync restores `ok: true`
  and clears `why`.
- **a_runner_read_never_sees_head_bytes_during_sync.** With the pointer fixed, a reader sees the pointer's files
  throughout sync, including when origin changes, deletes or re-adds a held file. Data and the branch still advance.
  A pointer change applies verified file changes after the Git update, using atomic replacement for each file.
  A sync with an existing overlay refuses if the pointer is unavailable or an upstream file/directory change
  makes it impossible to keep the held paths.
- **pointer_pull_copies_the_project_pointer.** One tip check runs for the project, on Archmagi. Another machine
  (SteveDesktop) reads its pointer: `pointer_pull.py run --from archmagi-wsl --runner <clone>` (unit
  `rm-verified-pointer`, SteveDesktop only, every 5 minutes) copies `pointer.json`, `reading.json`, `state.json` and
  `record.jsonl` from the source's `<RM_ROOT>/tip-check/` over batch-mode ssh, never `runners.json`: each machine records
  its own runner clone, and the guard needs one of its own synced to the pointer. A source that cannot be read, a
  missing or unparsable pointer or reading copies nothing; an absent `state.json` or `record.jsonl` is skipped. A good
  copy writes `<RM_ROOT>/tip-check/pulled.json`. The sync of the runner clone runs after the copy, whether or not the copy
  worked. So a dead source or a dead unit lets the copy age, and the door of that machine keeps its budget and reports
  that the pointer does not guard (`door_keeps_its_budget_when_the_pointer_is_stale`).
- **nightly_fits_one_hour.** While the one setting is on (the nightly does not wait for the pointer), the nightly runs
  the checks that the fit keeps inside its hour, door checks and mod tests in one order. The hour counts from the
  runner's start (`run_selftests._T0`) and keeps `NIGHTLY_TAIL_S` for what runs after the checks. The door checks fit on
  the workers free now (`workers_now`), then the mod tests on the runner's own pool: a test is kept while the door
  part's wall plus the mod part's wall fits. A door check that cannot finish does not start
  (a_budgeted_check_starts_only_if_it_can_finish). A test not started when the hour ends is left out. The left-out list
  is written to `<RM_ROOT>/test-budgets/nightly_left_out.json`. Before this, the fit on six workers kept all 448 door
  checks and 378 mod tests on 2026-12-06 while the check line ran one at a time; 295 mod tests never started, and the
  unit ran 3,660 s.
- **nightly_yields_to_the_machine_line.** The nightly (and the weekly remainder pass, which runs the same runner) keeps
  one check of its own running always, so it moves. It starts a second or later check, a door check or a mod test, only
  while the machine load (`machine_line.read_local`: the larger of the 1 and 5 minute averages) plus the room of one
  launch (`ticket_lane.load_per_run`) is under the launch line (`machine_line.line_of`: `ticket_lane.machine_load_per_core`
  times the cores). So a launch of mod work still fits beside the sweep. The two numbers are read from the control store
  by `nightly_scope.run`, which is no test process, and handed to the runner in `RM_NIGHTLY_LINE`: the runner is a test
  process, and its own settings reads get the frozen fixture (1.0 per core; the first hand sweep of 2026-12-14 held at a
  line of 14 while the store said 17.5). A load or a line that cannot be read is said once in the log, and the sweep
  runs on its own bound. A hold and its end are said at most once a `nightly_room.SAY_S`. A door check that waits for room past the hour is deferred like
  any check the hour left out, and goes to the weekly remainder pass. Before this, on 2026-12-14 at 3:30 AM PST, the sweep ran six
  checks at once in `rm-harness.slice` and used 7.1 of Archmagi's 13.3 busy CPUs in one minute (cgroup `cpu.stat`); the
  machine load stayed over its line of 17.5 from 3:06 AM, and the Gemini fix runs of GimmeSomeSlack and Pyrelands read
  `whole_job_queued` for about an hour. The unit's own `CPU:` line (about 3 to 4 min) counts only the runner: each
  test runs in its own `rm-harness-<pid>-<n>.scope` and each door check in `rm-door-checks.slice`, outside the unit.
- **left_out_goes_to_the_weekly_pass.** The weekly remainder pass (`nightly_scope.py run --remainder` ->
  `run_selftests.py --nightly --remainder`, unit `rm-selftests-weekly`, Sunday 05:00) runs only the latest left-out list
  on the same clean origin/main clone the nightly uses (`/home/mandrake/rm/nightly`), with no budget, logging to BENCH's
  `Transient/selftests_weekly.{log,last}`. The unit logs the runner's exit code and exits 0 like `rm-selftests-nightly`,
  so a red test pass is test news routed to the build cop, not a failed systemd unit. No check is retired by this page:
  a retirement is a decision on one check, with its evidence.
- **weekly_reds_route_to_build_cop.** `known_reds.measure` reads complete weekly remainder passes from
  `Transient/selftests_weekly.log` (section header `=== <UTC> weekly remainder`) whenever the newest complete pass is at
  most `MAX_WEEKLY_AGE_H` old. An absent or stale weekly log contributes no reds and never blinds the nightly. A weekly
  red whose test file was deleted from the clone, or whose test passed in a newer nightly (`selftests_nightly.last`), is
  cured and owes no group. Remaining unparked weekly reds merge into the build cop (`testing.red_<x>`, item, and
  `selftest.red_fix_deadline_h` deadline from the first red pass of their streak) using error lines from
  `Transient/selftests_weekly.last`; if an unparked weekly-only red's `.last` is unread (missing, older than the pass,
  or lacking `RESULT:`), `detail_read` is `False` so alarms hold. Each weekly group carries its pass timestamp as
  `seen_at` (`night` on its ops_watch point), so `stale_for_close` compares against the weekly pass rather than a later
  nightly, and `RerunGate` preserves weekly `green`/`gone` proofs across the week's nightly transitions (invalidating on
  the next weekly pass) and excludes proven-green tests from `testing.nightly_reds_overdue`. `red_dispatch.night_details`
  merges `Transient/selftests_weekly.last` behind `Transient/selftests_nightly.last` (newer mtime wins per test), so
  fixer briefs for weekly reds carry their failure lines.
- **maturation_page_shows_door_time.** The page `maturation_now.py` writes (MATURATION_NOW.md and .html) carries one line,
  `test_budget.door_time_line`: the count, median, 90th percentile (nearest rank) and worst `total_s` of the publishes whose
  `budget` starts `on` in the door's timing record (`door_log_path`), with `DOOR_BUDGET_S` beside them, and the `seconds` of
  the tip check's last reading (`tip-check/reading.json` under `rm_root()`) with `TIP_BUDGET_S` beside it. A source that
  cannot be read (log missing or unreadable, reading missing, unreadable or with no number) prints `COULD NOT LOOK` and
  its cause for that part, never 0. A log that reads with no publish under the budget says so in words: that is a count of
  zero, measured. No path and no budget is written into the page code: both come from this module.
- **record_counts_catches_not_noise.** A red in a publish that landed adds a run and no catch. A red of a refused
  publish adds a catch. A confirmed new red at the tip adds a catch. A nightly FAIL after a PASS adds a catch.

## Limits

- **`door_reads_refresh.TIP_WAIT_S` = 610 s** (its own number, no longer `TIP_BUDGET_S`), the longest a tip check waits for a held `verifier.lock`.
  Danger: a refresh batch that hangs keeps the waiting tip check and its unit up until the unit's timeout kills it and
  the unit reads failed. Ends no work: the tip check exits 0, and its next run waits again. Evidence: a refresh batch
  takes 61 s on average (1588 s for 26 batches, 2026-12-07 05:52 to 06:19 PST); 10 times that.
- **DOOR_BUDGET_S = 120** (the owner's number, 2026-12-04). Danger: a publish that waits. Evidence: the wide publishes of
  2026-12-04 took a median of 616 s and up to 2,008 s; the median slot wait was 94 s and the worst 1,683 s; 309 of 385
  checks never went red in 17,534 runs and used 54 hours (analysis.md §2, §3).
- **TIP_BUDGET_S = 7860** (the Conductor as Troubleshooter, 2026-12-11; it was 600). Danger: a tip check that never ends
  holds the verifier lock and the pointer. Evidence for the change: the pointer moves only when every selected check of
  the pinned tip has run, so a run that ended at 600 s moved nothing; on 2026-12-11 each landing that touched pipeline
  files selected 261 to 438 checks and took two or three runs (second runs: 13 checks in 425 s, 12 in 570 s, 41 in
  579 s, 44 in 597 s), 25 to 60 minutes a landing. The longest single run was 786 s (254 checks); the budget is ten times that. The
  unit's `TimeoutStartSec` is 10800 s, above the budget, the lock wait and the sync together.
- **NIGHTLY_BUDGET_S = 3600** (the owner's number). Danger: a nightly that never ends, and holds the machine into the
  working day. Evidence: the mod sweep alone took 3,902.9 s on 2026-11-30; the whole nightly took about 48 minutes on
  2026-12-04 (03:00 to 03:48 PST, `Transient/selftests_nightly.log` in the seat clone).
- **`nightly_room.READ_S` = 15 s, `POLL_S` = 5 s, `SAY_S` = 300 s.** Ends no work: a reading of the machine stands for
  READ_S, a waiting door-check thread looks again after POLL_S, and a held sweep says so at most every SAY_S.
- **POINTER_FRESH_S = 3600.** Ends no work: it decides only whether the door's budget line says the pointer guards.
  Evidence: the tip check normally has a 600 s budget and starts again 120 s after it ends. An hour allows several
  runs at that pace, but fewer if a check runs alone past the budget. The tick syncs the runner clone at each applying
  tick (minutes).
- **DOOR_TAIL_S = 30, TAIL_SAMPLE = 50.** A reserve inside the door's time, not a limit: it ends no work. Danger: a
  publish whose checks end at its deadline and whose landing then runs past the door's time. Evidence: 612 publishes of
  2026-12-06 (UTC) that ran no check (commit, fetch, land, push): median 23 s, 90th percentile 47 s. The measured tail
  replaces it as soon as landed publishes record `checks_end_s`.
- **NIGHTLY_TAIL_S = 120.** A reserve inside the hour. Danger: the nightly passes its hour by its start and its end
  (3,637 s on 2026-12-05 and 3,660 s on 2026-12-06, `rm-selftests-nightly.service`, against 3,600 s). Twice the worst
  measured overrun.
- **MAX_WEEKLY_AGE_H = 192** (`known_reds.py`, 8 days: 7 days between Sunday `rm-selftests-weekly` runs plus 24 h margin,
  beside `MAX_NIGHT_AGE_H = 30`). Danger: too short drops weekly reds before the next Sunday pass; unbounded lets a
  stopped weekly timer hold stale reds forever. Evidence: `rm-selftests-weekly.timer` fires every 168 h (Sun 05:00 PST,
  169 h across fall-back DST) and its first run took 2,323.8 s on 2026-12-06 with 7 of 295 failing
  (RIMMANDRAKE_ROUTE_WEEKLY_REMAINDER_REDS_TO_BUILD_COP).
- **The tip check's tree is one more kept tree** (`rm-treecheck-tip`, about 5.4 GB on Archmagi, as the refresh's tree).
  Danger: disk, under the disk floor (`slot_allocator.ops.disk_brake_free_gb`).
- **pointer_pull.SSH_S = 60** per read. Danger: a hung ssh (the source asleep, a half-open link) holds the unit, so the
  runner clone is not synced. Evidence: a read took 0.27 s to 0.33 s from SteveDesktop (four reads, 2026-12-04). It ends only that copy: the
  local copy ages, and the guard falls back by itself.
- **The workers of the fit** are the door's own pool (`_run_tree_checks`, `max_workers=6`), less what the check line
  allows now (`workers_now`). They are an estimate, not a limit: the deadline is what ends work.
- **VERIFIER_MAX_WORKERS = 3** (`tip_check.py`, `door_reads_refresh.py`). Danger: 12 concurrent selftests (6 in
  `tip_check` + 6 in `door_reads_refresh`, both bypassing `check_slot` via `RM_PUBLISH_CHECK_SLOT_HELD=rm-verifier.slice`)
  inside `rm-verifier.slice` (`CPUQuota=400%`, `MemoryMax=8G`) throttled the slice 85.5% while overlapping (47.0%
  lifetime, 258,402 s throttled, 4.27M `MemoryMax` hits) and parked 8–14 throttled runnable tasks in `/proc/loadavg`
  while 18–55% of CPU was idle (`design/specs/2026-12-06-archmagi-load/measurement.md`). Evidence: each selftest spawns
  ~1–1.5 runnable tasks, so one verifier at a time with 3 concurrent checks fills 4 cores without CFS throttling or 8 GiB
  memory thrashing.

- **The confirmations of a pass's reds and the reading at the pointer's own commit run past the budget**
  (tip_check_confirms_every_red_of_a_pass, tip_check_holds_no_pointer_for_a_red_with_no_break). Danger of a bound
  here: one new red declared per run, so three reds on one tip took three runs (2026-12-09, 7:49 PM to 8:53 PM PST)
  while the pointer was held. Each is one check alone under `CHECK_CAP_S`; the reds of 2026-12-09 have medians of 1 to
  123 s.
- **`tip_eject.ONCE_S` = 24 hours** (tip_check_ejects_a_commit_once_a_day). Danger: a worker that lands the same break
  again in a loop, ejected and landed again without end. Ends no work: past it the red is held, not ejected. Evidence:
  the design's rule (2026-12-09); a fix forward takes about 30 minutes, so a loop would eject about 48 times a day.
- **The reverted tree's checks and the ejection's landing run past the budget** (tip_check_ejects_a_break). Danger of a
  bound here: a revert cut by the deadline is not landed, and the pointer is held for the median of 88 minutes that
  the design measured. The checks are the red checks and the ones the reverted paths select, under `CHECK_CAP_S` each,
  on at most `VERIFIER_MAX_WORKERS`; the landing retries up to `publish.MAX_TRIES`, as the door does.
- **The break search's probes run past the budget** (tip_check_moves_the_pointer_to_the_commit_before_a_break), as
  the alarm of a new red does. Danger of a bound here: a search cut by the deadline starts again at the next run and
  never ends, so the pointer stays held behind one break. The search is bounded by its own shape: at most
  ceil(log2(suspects + 1)) probes per new red, each one check alone under `CHECK_CAP_S`. Measured for the five reds of
  2026-12-09 over the whole range 3e43d6b3bf0a..cc612119a386 (199 commits): 1 to 21 suspects each (at most 5 probes),
  and 0.6 s to 156 s per run of each check (record.jsonl), so the worst search held the verifier about 13 minutes past
  the budget; the door read refresh waits that long for the verifier lock.

## What this page does not survive

- A check whose real seconds are far above its record overruns its place. The deadline ends it, and it reads
  UNMEASURED; the tip check runs it.
- A bad change sits on main until the tip check reads it (the card's cost). The runner clone keeps its code off it.
- A helper's own clone starts from the newest main, not from the pointer: a run builds on main, and its landing replays
  on the newest tip. The code that starts runs and counts spend is the runner clone's.
- A hand edit in a runner clone of an overlaid path is not given back and not overlaid; the sync says so each time.
- `ops_watch.rerun_at_main` reruns a red group in the runner clone only when its working tree is origin/main's code.
  While an overlay is laid it reads unmeasured, and the group files as before.
- A run of a fixture repo, or a door run inside a selftest (`RM_UNDER_SELFTEST`), never reads the machine's budget.
- SteveDesktop has no tip check of its own. It reads Archmagi's through `rm-verified-pointer`
  (pointer_pull_copies_the_project_pointer), and its marked runner clone is `/home/mandrake/rm/dispatch`. While
  Archmagi is down or unreachable, SteveDesktop's door keeps its budget, and its deferred checks wait for Archmagi's
  tip check.
- The fit reads the check line once, at its start. Other publishes that take check slots after it make the real
  concurrency lower than the fit's; the deadline then defers or cuts the rest.

- Design 0.2.0's own limits: a break that two commits cause only together is ejected by its later commit, and the
  earlier commit stays. A brittle test can eject a correct commit; the commit lands again with the repair of the test
  (the door would have refused the same commit had it run that test). A revert that conflicts with later work is not
  forced: the hold takes over. A revert lands on the tip that was tested plus what landed since (as a publish lands on
  what landed after its checks); the checks after the replay are the next pass's.

## Offline simulation: yes

The fit, the record and the setting are pure functions of their logs, tested on fixture logs. The door budget is
tested with the door's real code on local Git fixtures, with fake checks that sleep, and a deadline of a few seconds.
The tip check and the runner overlay are tested on local Git fixtures with a fake origin, real `git`, and the real
`seat_sync.py`. The nightly fit is tested on a fixture list with recorded seconds. What the simulation does not cover:
the real seconds of real checks on a loaded machine, which only the door's timing record measures.
