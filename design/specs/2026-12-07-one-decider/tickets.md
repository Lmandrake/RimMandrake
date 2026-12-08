# The tickets of the plan: what each job builds and how each job is tested

Written by the Conductor on 2026-12-07, on the user's order: "Let's ticket it out to Gemini and get going! Please
include thoughtful testing for both acceptance and units to ensure the implementation is as we expect."

The plan is the thin design: sections 3 to 9 of `design.md` beside this page, and the step pages. This page holds
one section for each ticket. A job reads the rules for every ticket first, then its own section, then
`result_template.md`.

## Rules for every ticket

### The frame

- Build the section and nothing else. The user cut 4,936 lines from this design on 2026-12-07, because the lines
  added grants, receipts, second identities and life-cycle states that nothing needed.
- Change the present files. Add a new module only when a function has no home, and say why in the result.
- No component refuses the work of another component. When an input is incomplete, the code fills what the code
  can read, notes the gap and moves the work. A fact that cannot be read is `COULD NOT LOOK`; never a pass, never
  a zero, never a fail.
- Only a fault of the work may stop work. The stop names the fault and who repairs the fault.
- Any provider can do any job. A rule that keeps a job for one provider needs its evidence beside the rule.
- Never write a spend figure into a brief, a record that a run reads, or a resume prompt.
- Every new setting ships with the present behaviour as its default, unless the section says otherwise.

### The tests

Each ticket has two kinds of test, and both are written before the code.

1. **The acceptance test** is one file, named in the section. The acceptance test runs the real code against
   fakes (a fake clock, fake launchers, fake machines, a temporary ledger) on the scenarios of the section. Each
   scenario comes from a failure that happened here; the scenario keeps the name of that failure. The file exits
   0 when every scenario passes and 1 otherwise. The ticket's outcome check runs this file.
2. **The unit tests** decide the promises. Write each promise of the section on the boundary page, and write one
   test with the same name as the promise.

For both kinds:

- See each test red before the code exists. Record the red reading.
- For a check that guards a harm, plant the fault and see the check go red. Then give the check one correct
  case and see the check stay green.
- A test reads the files that the test names. No test reads a whole folder or the whole suite.
- A test never writes live state: no live ledger, no live control store, no real launch, no real alarm.
- Register a new test with `python3 src/RimMandrake/Utils/shared_lists.py add-test`. Register a new pipeline
  file with `add-file`, and a new page with `add-page`.
- Run only the tests of the files that the job changed:
  `python3 src/RimMandrake/Utils/run_selftests.py --only <tests>`.
- Add the scenarios of the section to `src/RimMandrake/rimflow/router_sim_cases.json` when the section touches a
  routing decision, so that the simulation keeps the new shape.

### The landing

- Land with `./publish` and explicit paths. Then one fresh read of the changed code:
  `python3 src/RimMandrake/rimflow/fresh_reader.py read --fix <sha> <changed code paths>`.
- Write the result in the form of `result_template.md`. Check the result with `job_result.py check` when that
  tool exists.
- Close the ticket with `rimflow close <ID> --sha <sha>`.
- A finding outside the section that is not significant is one line on `polish.md` beside this page.

---

## RIMMANDRAKE_BUILD_RESULT_TEMPLATE_CHECK_FOR_EVERY_JOB_END

**Why.** Each job ends with free text. The Conductor reads each end by hand to find the landed commit, the
untested parts and the way back. A program cannot read these facts.

**Outcome.** One tool, `src/RimMandrake/rimflow/job_result.py`, with two acts.
- `check <file>` reads a result file against `result_template.md`. The act prints each missing or malformed line
  with its repair, and exits 1. A complete file exits 0.
- `read <file>` returns the fields as JSON. A missing field has the value `COULD NOT LOOK`. `read` never fails on
  a malformed file.
- The prompt of a whole job (`whole_jobs.job_prompt`) and the footer of a detached run tell the run to write the
  result in this form and to run `check` before the run ends.
- The end step (`whole_jobs.record_end` and `detached_helper.write_end_record`) reads the result with `read` and
  puts the fields in the hand-off record as evidence. The end step never refuses a record for a missing field.

- Added 2026-12-07 on the user's ruling (`result_template.md` §The words of a result): `check` also reads the
  words. A field with a fixed set of values that holds another value is named with the allowed values. The free
  text of each line goes through `guiding_prose.py check`, and each fault is printed with its repair. `read`
  takes `COULD NOT LOOK` and `NOT READ: <cause>` as the same class and keeps the cause.

**Acceptance test.** `src/RimMandrake/rimflow/selftest_accept_job_result.py`. Scenarios:
- `coined_status_value_is_named`: `FRESH READ: looked fine` fails `check`, and the output gives the two allowed
  starts.
- `pronoun_without_subject_is_named`: `IF IT BREAKS: it fails there` fails `check` with the repair of the
  language check.
- `not_read_keeps_its_cause`: `read` of `LANDED: NOT READ: the clone is behind origin` gives the class not-read
  and the cause.
- `complete_result_passes`: a file with every key passes `check`.
- `missing_untested_line_is_named`: a file with no `UNTESTED` line fails `check`, and the output names the key
  and gives the repair.
- `green_without_red_is_named`: an `ACCEPTANCE` line with no red reading fails `check`.
- `free_text_end_still_routes`: the real end step gets a result of plain prose. The hand-off record is written,
  its fields read `COULD NOT LOOK`, and the record goes to the same receiver as before.
- `status_outside_the_three_is_named`: `STATUS: MOSTLY DONE` fails `check`.

**Promises and unit tests.** `check_names_every_missing_key`; `check_accepts_none_as_a_value`;
`read_never_raises_on_bad_input`; `read_marks_absent_field_could_not_look`; `end_step_never_refuses_on_template`;
`repeated_key_reads_as_a_list`.

**Files.** New: `job_result.py`, its selftests, a boundary page `job_result_boundary.md` beside this page.
Changed: `whole_jobs.py` (`job_prompt`, `record_end`), `detached_helper.py` (the footer, `write_end_record`).

**Switch.** None. `check` is run by the writer and stops nothing.

---

## RIMMANDRAKE_ROUTE_WHOLE_BUNDLE_ONCE_NOT_EACH_MEMBER

**Why.** A work bundle is one worker that takes all ready tickets of one system
(`design/specs/2026-11-24-work-bundles/design.md`). Step 1 asks the router ticket by ticket, before
`work_bundle.group`, and forms no bundle whose members got different routes. So the router can split one system
across providers, and bundles shrink toward single tickets.

**Outcome.** With `router.binds` on, the lane groups the ready tickets into bundles first, by the present rule.
The lane then asks the router once for each bundle. The router gives one route to the whole bundle.
- The bundle takes the strictest need of its members: a member that needs the bridge makes the bundle need the
  bridge; a member with a provider order makes the bundle take that provider.
- Two members with different provider orders are not put in one bundle. This is the one case that splits.
- A member that the lane holds (`list_dispatch.lane_hold`) is left out of the bundle and waits with its reason.
- With `router.binds` off, nothing changes.

**Acceptance test.** `src/RimMandrake/rimflow/selftest_accept_bundle_route.py`. Scenarios:
- `one_home_five_tickets_one_start`: five ready tickets of one home, setting on, give one start with five members.
- `sizes_match_the_unbound_lane`: on the same ready set, the bundle sizes with the setting on equal the sizes
  with the setting off.
- `two_orders_split_in_two`: three tickets ordered to Gemini and two ordered to Codex give two bundles.
- `held_member_waits_alone`: one member with an open Work Desktop take is left out; the other four start.
- `order_rulings`: a bundle is not started on a ticket that another provider already holds (the failure
  `order-rulings` of `design/specs/2026-12-01-work-router/tripped_us.md`).
- `unreadable_plan_falls_back`: the plan raises an error; the lane uses its own rule for that pass.

**Promises and unit tests.** `bundle_is_asked_once`; `bundle_takes_strictest_need`;
`different_orders_never_share_a_bundle`; `held_member_is_left_out_with_its_reason`;
`unbound_lane_is_unchanged`.

**Files.** `list_dispatch.py` (`_decide` and the grouping), `work_router.py` (`plan`), `work_bundle.py` only if
the grouping needs a new argument. The work router's boundary page.

**Switch.** `router.binds`, which stays off. The Conductor switches it on after this ticket.

**Live reading owed in the result.** A dry reading with the setting forced on in the test process only: the
bundle sizes of the ready tickets of now, with the setting on and off, side by side.

---

## RIMMANDRAKE_ENFORCE_CLIMB_ROUTE_IN_CLAUDE_LANE

**Why.** The climb for stuck Codex and Gemini jobs (`climb_boundary.md`) hands a ticket back to the Claude lane
with the route of the next step. The Claude lane gets that route only as text in the hand-back reason. So the
lane does not start the model and the effort that the climb chose, and can start a route that was tried.

**Outcome.** The Claude lane and the router read the job's `routes_tried` and the route of the climb.
- A ticket that climbed starts on the route that the climb named: that model and that effort.
- No route in `routes_tried` is started again for that ticket.
- When the named route is closed (an account at its line, a machine over its load line), the ticket waits with
  that reason. The lane does not pick a lower route.
- A ticket with no climb record starts as it does today.

**Acceptance test.** `src/RimMandrake/rimflow/selftest_accept_climb_route.py`. Scenarios:
- `gemini_failed_claude_takes_named_model`: a Gemini job fails its check and climbs to a Claude route on rung 2.
  The Claude lane starts that model at that effort.
- `tried_route_is_not_started_again`: a ticket with two tried routes never starts on either.
- `closed_route_waits_with_reason`: the named account is at its line; the ticket waits and names the account.
- `no_climb_record_is_unchanged`: a plain ticket starts as before.
- `repeat_refusal`: the same refused input is not sent a third time (the failure `repeat-refusal` of
  `tripped_us.md`).

**Promises and unit tests.** `lane_starts_the_route_of_the_climb`; `tried_route_is_never_repeated`;
`closed_named_route_is_a_wait_not_a_downgrade`; `ticket_without_climb_is_unchanged`.

**Files.** `list_dispatch.py`, `work_router.py`, `effort.py` (read only, unless a lookup is missing),
`climb_boundary.md`.

**Switch.** The present `"climb"` key in the `codex_lane` block of `list_dispatch.json`.

---

## RIMMANDRAKE_MARK_ROUTE_DOWN_ONCE_WITH_ONE_ALARM

**Why.** 110 Gemini jobs were voided one at a time over several days, because the `agy` program was not found.
No program marked the route as down and no alarm rang (`design.md` section 1).

**Outcome.** A route is a machine, a harness and an account. A route has a mark in the control store:
down, with its cause, its time and the probe that reopens it.
- The first start that fails for a reason of the route sets the mark. The reasons: the program of the harness is
  absent; the sign-in of the account is absent; the start canary of the harness is not refused.
- A failed check of the work never sets the mark.
- One alarm rings for the route, through the present alarm path. A second failure on a marked route rings nothing.
- The router's plan gives no row to a marked route. A ticket with no provider order goes to another route. A
  ticket ordered to the marked provider waits and shows the cause.
- The probe is one cheap command for each harness (the program answers its version; the sign-in file is there).
  A timed pass runs the probe of each marked route. When the probe passes, the mark is cleared and the alarm
  closes. The clearing is recorded.
- A run that started and gives no sign of life is `unknown`. Its claim stays. One alarm rings for that run.
  Silence alone never kills a run and never starts a second run.

**Acceptance test.** `src/RimMandrake/rimflow/selftest_accept_route_down.py`. Scenarios:
- `hundred_and_ten_missing_program`: 110 ready tickets with no order and a missing `agy` program give one mark,
  one alarm and no second failed start on that route. The tickets start on other routes.
- `ordered_ticket_waits_with_cause`: a ticket ordered to Gemini waits and shows "agy program not found".
- `failed_work_check_sets_no_mark`: a job whose outcome check fails leaves the route open.
- `probe_passes_route_reopens`: the program returns; the next probe clears the mark, and a waiting ticket starts.
- `silent_run_keeps_its_claim`: a run with no sign of life is `unknown`, keeps its claim and rings one alarm.
- `stale_lease`: no second start while the first machine has not confirmed the end (the failure `stale-lease`).

**Promises and unit tests.** `first_route_failure_sets_one_mark`; `marked_route_rings_one_alarm`;
`work_failure_never_marks_a_route`; `plan_skips_a_marked_route`; `probe_clears_the_mark`;
`silence_never_kills_and_never_doubles`.

**Files.** `codex_lane.py`, `gemini_lane.py` (the start failure paths), `work_router.py` (`plan` reads the marks),
`control.py` (the marks), the present alarm tool. A boundary page `route_down_boundary.md` beside this page.

**Switch.** A setting `router.route_marks` in the control store, shipped ON. Off: the lanes behave as today.

**Limit to write beside its danger.** The spacing of the probe. Danger: a probe on each tick is load on a
machine that is already in trouble.

---

## RIMMANDRAKE_JOURNAL_EVERY_START_WITH_ITS_OUTCOME

**Why.** The user, 2026-12-07: "A journal of everything that happened in terms of model task and performance so
we can grow our ladder and possibly ban some models from some roles if needed." Today no record joins a start to
its model and to its outcome across the three harnesses.

**Outcome.** One line in the route journal for each start, and the same line completed at the end.
- At the start: the job, its kind, the machine, the harness, the model, the effort, the account, the unit, why
  the route was chosen, and the step of the climb.
- At the end: the outcome (landed at first start, landed after a climb, failed, killed by the system, left
  open, unknown), the cause, the landed sha and the usage. Usage that cannot be read is `UNMEASURED`.
- A job that three providers tried has three lines.
- A command `python3 src/RimMandrake/rimflow/route_journal.py card [--days N]` prints counts by kind and by
  provider and model: started, landed at first start, landed after a climb, failed, killed by the system, waiting.
- A cell with fewer than 20 ended jobs shows counts and no rate.
- Where two providers got different kinds of work, the card says that the better provider is unknown.
- The journal is a record. No program refuses, holds or routes on the journal.

**Acceptance test.** `src/RimMandrake/rimflow/selftest_accept_route_journal.py`. Scenarios:
- `three_providers_three_lines`: a job fails on Gemini, fails on Codex and lands on Claude. The journal has three
  lines, each with its own model, cause and outcome.
- `system_kill_is_not_a_model_failure`: a run that the system killed counts under "killed by the system".
- `thin_cell_shows_no_rate`: a cell with 7 ended jobs shows counts only.
- `unreadable_usage_is_unmeasured`: a Gemini run with no usage record reads `UNMEASURED`, never 0.
- `end_without_start_line_is_kept`: an end record with no start line still gives a journal line, marked as such.
- `hand_launch_is_in_the_journal`: a hand launch by the Conductor has its line.

**Promises and unit tests.** `every_start_writes_one_line`; `every_end_completes_its_line`;
`system_fault_is_never_counted_against_a_model`; `card_gives_no_rate_under_twenty`;
`missing_usage_reads_unmeasured`; `journal_never_gates`.

**Files.** New or present `route_journal.py` (the work router already keeps a route journal: extend that one),
`detached_helper.py`, `whole_jobs.py`, `codex_lane.py` (the start and the end call the journal). A boundary page
`route_journal_boundary.md` beside this page.

**Switch.** None. A write that fails is noted and never stops a start or an end.

---

## RIMMANDRAKE_ROUTER_NAMES_MODEL_AND_EFFORT_STEP_TWO

**Why.** Step 1 makes the lanes start what the router chose, but the lane's `pick_model` still names the model
of a Claude run, and each Gemini start takes one default model. The user dispatches model and effort by hand.

**Outcome.** With `router.binds` on, each plan row carries the model and the effort, and the lanes start them.
- The router reads models, rungs and efforts only from `effort.py`.
- The first choice keeps today's result: the plan row for a ticket names the model that `pick_model` names
  today, and the default effort of that model in `effort.py`. This ticket moves the decision; this ticket does
  not change the decision.
- A climb route (`routes_tried`) is honoured before the first choice.
- A reserved job takes its provider: only Codex makes graphics; a job that listens to audio goes to Gemini. The
  reservation is read from the control store with its evidence, and a refusal prints the reservation.
- A model name that `effort.py` does not know: print the valid names, skip that route, start nothing on a guess.

**Acceptance test.** `src/RimMandrake/rimflow/selftest_accept_router_model.py`. Scenarios:
- `same_model_as_pick_model_today`: for each case of the present `pick_model` tests, the plan row names the same
  model.
- `gemini_row_carries_model_and_effort`: a Gemini row names a model and an effort, and the send uses both.
- `art_goes_to_codex_only`: an art ticket gets a Codex route, or waits for Codex. No other provider takes it.
- `unknown_model_starts_nothing`: a row with an unknown model name is skipped and the valid names are printed.
- `order_router`: a ticket ordered to Codex is never started by a Claude starter (the failure `order-router`).

**Promises and unit tests.** `plan_row_names_model_and_effort`; `first_choice_equals_pick_model`;
`reservation_is_read_with_its_evidence`; `unknown_model_is_never_guessed`; `climb_route_beats_first_choice`.

**Files.** `work_router.py`, `list_dispatch.py`, `gemini_lane.py`, `codex_lane.py`, `effort.py`. The work
router's boundary page.

**Switch.** `router.binds`. With the setting off, `pick_model` decides as today.

---

## RIMMANDRAKE_ROUTE_MOD_RUNS_JUDGES_HAND_LAUNCHES_STEP_THREE

**Why.** The router binds only the ticket lanes. The mod pipeline picks its builder from one setting
(`mod_pipeline.build_provider` in `maturation_dispatch.py`). Judges, the fresh reader, a fast add and the
Conductor's hand launches each pick by their own rule.

**Outcome.** With `router.binds` on, these starts ask the router for a route: a mod stage run
(`maturation_dispatch.py`), a judge and a fresh reader (`judge_beside.py`, `fresh_reader.py`), the worker of a
fast add (`fast_add.py`), and a hand launch (`detached_helper.py launch`).
- **One route for one mod version run.** The router chooses when the builder run of a mod version starts. The
  run keeps that route through every report card. No card, stage or resume asks the router again. A fresh
  session of the same run after a full context keeps the route.
- A blind boundary stays: a judge or a reader gets a route whose run did not make the work. The router never
  gives the maker's own session to the judge.
- A hand launch that names a model keeps that model. The router adds the machine and the account, and writes the
  journal line. The router never overrides the Conductor's stated choice.
- A pin stays a pin: a game, a machine or a session that the start names is kept. A pinned start with no open
  route waits with its reason.
- For a mod version run, a climb takes the first step only: a higher effort on the same run. A fresh run on
  another provider or model needs the Conductor's decision, because that step throws away the run's context.
- The user's holds, `./pipe` stops, the game lock and the account lines bind as today.

**Acceptance test.** `src/RimMandrake/rimflow/selftest_accept_step_three.py`. Scenarios:
- `one_version_one_route`: a mod version run passes three report cards and one resume. The router was asked once.
- `judge_is_never_the_maker`: the route of the judge has another session than the builder.
- `hand_launch_keeps_its_model`: a launch with `--model opus` runs Opus; the journal has its line.
- `pinned_game_is_kept`: a start pinned to ArchSmall is never moved to ArchBig.
- `held_mod_starts_nothing`: a mod with an owner hold gets no route and shows the hold.
- `mod_run_climb_stops_at_effort`: a failed check on a mod version run raises the effort and starts no fresh run.
- `setting_off_is_today`: with the setting off, each of these starts picks as today.

**Promises and unit tests.** `mod_version_run_asks_the_router_once`; `resume_keeps_the_route`;
`judge_route_is_blind_to_the_maker`; `stated_model_of_a_hand_launch_is_kept`; `pin_is_never_moved`;
`mod_run_climb_is_effort_only`; `holds_and_stops_bind`.

**Files.** `maturation_dispatch.py`, `judge_beside.py`, `fresh_reader.py`, `fast_add.py`, `detached_helper.py`,
`work_router.py`. A step page `step3_every_start_asks_the_router.md` beside this page, written first.

**Switch.** `router.binds`.

---

## RIMMANDRAKE_TWEAK_READERS_OBEY_ACCOUNT_PLAN_ANY_PROVIDER

**Why.** The blind review of a Tweak calls Codex or Gemini directly. The two readers are written into the code
(`tweak.py`, `review`), and the code does not read the account plan. On 2026-12-07 Codex was under its leave
line; a Tweak would have crossed the line or failed.

**Outcome.** The reader of a Tweak is any provider that did not make the change and that the account plan
allows now (`./acct can-use <provider>`).
- The order of preference stays in one list in `tweak.py`. The first allowed provider that is not the maker
  reads.
- When no provider is allowed, the Tweak says so, names each provider with its reason, and does not land. The
  message gives the command to run when a provider is open.
- A second read after a repair takes a provider that made neither the change nor the repair, when one is
  allowed.
- The Tweak stays outside the router. A Tweak asks for no route.

**Acceptance test.** `src/RimMandrake/rimflow/selftest_accept_tweak_readers.py`. Scenarios:
- `codex_under_line_gemini_reads`: Codex is under its line; Gemini reads; no Codex call is made.
- `maker_never_reads_its_own_change`: a change made by Gemini is read by another provider.
- `no_provider_open_names_each_reason`: all readers closed; the Tweak does not land and prints each reason.
- `claude_can_read`: with Codex and Gemini closed and Claude open, a Claude reader reads.
- `receipt_names_the_reader`: the receipt of the Tweak names the provider that read.

**Promises and unit tests.** `reader_is_never_the_maker`; `reader_respects_the_account_plan`;
`closed_readers_are_named_with_reasons`; `receipt_records_the_reader`.

**Files.** `src/RimMandrake/rimflow/tweak.py`, its selftests, `design/specs/2026-12-01-tweak-process/boundary.md`.

**Switch.** None.

---

## RIMMANDRAKE_SHOW_ACCOUNT_PLAN_THE_WAITING_WORK

**Why.** The user, 2026-12-07: "We need a very smart account manager who is informed by the work but not
controlled by the work, so they know the demand side of accounts as well as the supply side." Today the account
plan decides with no reading of the work that waits. One failure: no ready ticket meant no meter reading for
about 7.5 hours (`probe-empty` in `tripped_us.md`).

**Outcome.** One reading, the demand line, written by a timed pass and printed by `./acct demand`.
- For each waiting job: the reason, the age, and the event that ends the wait.
- For each account: the count of waiting jobs that only this account can take, and the allowance that expires
  unused at the present rate before the reset.
- `./acct status` shows two lines from the reading: the waiting work for each account, and the allowance about
  to expire.
- The account plan reads the demand line and changes nothing by itself. A switch or a line change stays the
  Conductor's or the user's act.
- A stale meter asks for a new reading also when no job is ready.

**Acceptance test.** `src/RimMandrake/rimflow/selftest_accept_demand_line.py`. Scenarios:
- `probe_empty`: no ready ticket and a meter reading 3 hours old; a new reading is asked for.
- `seven_jobs_wait_for_one_account`: seven jobs wait for Codex above its line; the line shows 7 for Codex.
- `allowance_about_to_expire_is_shown`: an account with 40 points left and 10 hours to its reset, at 1 point an
  hour, shows 30 points that expire unused.
- `demand_never_switches`: with heavy demand on one account, the plan revision does not change.
- `unreadable_meter_reads_could_not_look`: a missing meter gives `COULD NOT LOOK`, never 0 points.

**Promises and unit tests.** `demand_line_lists_each_wait_with_its_end_event`;
`expiring_allowance_is_computed_from_rate_and_reset`; `demand_never_changes_the_plan`;
`stale_meter_is_refreshed_without_ready_work`; `missing_meter_is_could_not_look`.

**Files.** A new `demand_line.py`, the account plan tool behind `./acct` (one new act and two status lines),
`work_router.py` (read only: the waits). A boundary page `demand_line_boundary.md` beside this page.

**Switch.** None. The reading changes nothing.

---

## RIMMANDRAKE_CLEAR_BLOCK_ON_FINISHED_TICKET_BY_PROGRAM

**Why.** A block on a ticket that was already finished held a chain of work for 16 hours (`closed-dependency` in
`tripped_us.md`). Four tickets had no next step for 31 to 39 hours (`lost-next-step`).

**Outcome.** A pass of the ticket lane reads each block and each wait against the present state.
- A ticket blocked on an item that is closed at the level the block asks for is unblocked by the program, with
  one note that names the closed item.
- A ticket blocked on an item that was dropped goes to the Conductor as one hand-off record: the work may be dead.
- A ticket that waits and names no event that ends the wait is shown on the lane's status as "no end event",
  with its age. The pass files nothing and refuses nothing for it.

**Acceptance test.** `src/RimMandrake/rimflow/selftest_accept_closed_dependency.py`. Scenarios:
- `closed_dependency`: a ticket blocked on a closed item is ready on the next pass.
- `block_until_validated_is_respected`: a block that asks for `validated` stays while the item is only `built`.
- `dropped_dependency_goes_to_conductor`: one record, and the ticket stays blocked.
- `lost_next_step`: a waiting ticket with no end event is listed with its age.
- `premature_dependent`: a ticket filed with its block is never taken before the block is read (the failure
  `premature-dependent`).

**Promises and unit tests.** `block_on_closed_item_is_cleared`; `block_level_is_respected`;
`dropped_dependency_is_handed_to_the_conductor`; `wait_without_end_event_is_shown`.

**Files.** `list_dispatch.py`, the block and wait code of `rimflow` (`cli.py`), `handoff_routes.json` (one row).

**Switch.** None.

---

## RIMMANDRAKE_QUIET_CLONE_RETURN_NOTICE_WITH_NOTHING_LEFT

**Why.** Each end of a detached run reaches the Conductor twice: once as the run's end, and once as a
"clone returned, leftovers bundled" line in the Conductor log. On 2026-12-07 four such lines came in three
hours, and each bundle held two empty patch files. Each line cost the Conductor a look.

**Outcome.** The clone-return step writes a hand-off record in the form, with the facts of the bundle.
- A bundle whose `diff.patch` and `real.patch` are both empty is routed to nobody: no log line and no wake.
- A bundle with unlanded work reaches the Conductor once, with the paths of the patch files and the list of the
  changed files.
- A bundle that could not be read reaches the Conductor, marked `COULD NOT LOOK`.

**Acceptance test.** `src/RimMandrake/rimflow/selftest_accept_clone_return.py`. Scenarios:
- `empty_patches_are_quiet`: no Conductor log line and no wake.
- `unlanded_work_reaches_the_conductor_once`: one record, with the changed files.
- `unreadable_bundle_is_not_quiet`: the record reaches the Conductor and says `COULD NOT LOOK`.
- `ignored_files_alone_are_quiet`: a bundle that holds only ignored files is quiet.

**Promises and unit tests.** `empty_bundle_writes_no_conductor_line`; `unlanded_work_is_never_quiet`;
`unreadable_bundle_is_never_quiet`.

**Files.** The clone-return step (`detached_helper.py` and the return tool it calls), `handoff_routes.json`,
`run_end_wake.py`. The boundary page of the hand-off record
(`design/specs/2026-12-06-pipeline-integration/boundary.md`).

**Switch.** The present writer switch: `handoff_record.py writer detached_helper shadow --why "<why>"` brings
the old line back.

---

## RIMMANDRAKE_ADAPT_ROUTER_SIMULATION_TO_NEW_SHAPES

**Why.** The user, 2026-12-07: "Adapt our simulation capability to conform to the new shapes and behaviors so we
can do optimization and evaluation without waiting forever." The simulation (`router_sim.py`, 56 cases in
`router_sim_cases.json`, design `design/specs/2026-12-01-router-simulator/`) was built for the router in shadow.
Since 2026-12-07 the system has new shapes: the lanes can be bound to the plan (`router.binds`), the plan and the
lane share one hold function (`list_dispatch.lane_hold`), each run end is a hand-off record made from facts, and
a stuck Codex or Gemini job climbs.

**Outcome.** The simulation runs the real code of these shapes against a fake clock, fake machines, fake meters
and fake launchers, and answers a question about a day of work in seconds.
- The simulator can set `router.binds` on and off for a run.
- The simulator's `finish` makes a real hand-off record through the real end code, and the record is routed by
  the real table. The simulated Conductor counts the records that reach it.
- A simulated run can end with each outcome of the end record: landed, clone with unlanded work, failed check,
  left open, killed by the system, no end record.
- A failed check starts the real climb. The simulation records each route tried.
- One command, `python3 src/RimMandrake/rimflow/router_sim.py day <cases or a recorded day> [--set key=value]`,
  prints the readings below for a simulated day. `--set` changes one setting (for example `router.binds=true`,
  or a load line) so that two settings can be compared.
- The readings: jobs started, landed at first start, landed after a climb, failed, waiting with each reason;
  the hours each machine and each account sat unused while a job that could use them waited; the count of records that
  reached the Conductor; the count of duplicate starts (must be 0).
- Where the simulation copies logic instead of running the real code, the result names the copy. Each copy is
  checked against one live reading, and the check is in the selftest.
- The simulation never starts a real run, never writes the live ledger or control store, and never rings an alarm.

**Acceptance test.** `src/RimMandrake/rimflow/selftest_accept_router_sim_shapes.py`. Scenarios:
- `all_present_cases_still_pass`: the 56 present cases pass with the setting off.
- `bound_day_has_no_duplicate_start`: a day with the setting on has 0 duplicate starts and 0 disagreement between
  the plan and the starts.
- `stuck_gemini_job_climbs_in_the_sim`: a Gemini job with a failed check ends on another route; the record of
  each route is there.
- `finished_work_wakes_nobody`: a landed and closed job sends no record to the simulated Conductor.
- `two_settings_compare`: the `day` command with `--set router.binds=true` and with `false` prints two sets of
  readings that differ where the cases say they must.
- `sim_writes_no_live_state`: after a run, the live ledger, the control store and the Conductor log are unchanged.
- `copy_matches_live_reading`: each named copy of logic gives the result of the real code on one recorded case.

**Promises and unit tests.** `sim_runs_the_real_plan_and_lane_code`; `sim_end_is_a_real_handoff_record`;
`sim_climb_is_the_real_ladder`; `day_command_prints_idle_and_waiting`; `sim_never_touches_live_state`;
`each_copy_of_logic_is_named_and_checked`.

**Files.** `router_sim.py`, `router_sim_cases.json`, `selftest_router_sim.py`, and the boundary page in
`design/specs/2026-12-01-router-simulator/`. Read only: `work_router.py`, `list_dispatch.py`, `codex_lane.py`,
`whole_jobs.py`, `detached_helper.py`, `handoff_record.py`.

**Switch.** None. The simulation is a tool.

**Later tickets keep it current.** Each ticket of this page that touches a routing decision adds its scenarios to
`router_sim_cases.json` (the rules for every ticket).
