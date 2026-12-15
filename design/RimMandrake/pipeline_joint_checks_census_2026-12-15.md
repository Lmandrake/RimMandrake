# Pipeline joint checks census, 2026-12-15: a Python check before and after each module

Line `RIMMANDRAKE_CENSUS_WHICH_PIPELINE_COMPONENTS_HAVE_A_PYTHON`, on the user's order of 2026-12-15 (quoted whole in the
commit message of this page). Read from the code at `d0b0754843`. The planted-fault rows that a test can call without a
game are in `src/RimMandrake/rimflow/selftest_joint_checks_red.py`, which `./publish` now runs when a checker file changes (`pipeline_tests.d`): run it to see this table's red
column again. Every "red on a plant" cell below is a run made in this sitting, never a claim. A cell that names a
selftest names the planted case inside it. That selftest passed in this sitting.

## The table: one row per module that an LLM runs

Before = a program reads the module's input before the module starts. After = a program reads what the module wrote
after it ends. Told = the text the LLM reads says that the after-check will run on its output.

| # | module (launcher) | before: program on its input | after: program on its output | red on a plant (this sitting) | told |
|---|---|---|---|---|---|
| 1 | Designer passes: write, exam, lock, cleanse, dialogue (`designer_stage.py open` / `close`) | `designer_stage.py open` refuses or gives the stage packet; `launch_checks` gate preview `designer_open` | `designer_stage.py close` → `result_errors` validates `result.json`; the stage advances only on a clean result | yes: `selftest_designer_stage.py::t_a_refused_start_leaves_no_stage_entry` | yes: `designer.md`, `designer_write.md`, `designer_exam.md` name `designer_stage.py check` |
| 2 | Coverage judge, Stage 5 (`coverage_judge.py run`) | stage 5 with the exam passed; gate preview `coverage_judge status --would-judge` | `--json-schema` on the call; `missing_rows`; `contract_errors`; a covered verdict with an unchecked row never signs | yes: harness row `coverage_judge.missing_rows`; `selftest_coverage_judge.py` "the schema refuses an answer with no checklist" | yes: the schema is in the call itself |
| 3 | Offline builder, Stage 3 (tick → `detached_helper.py launch`) | Preflight exit (`preflight.py run`); tick gates (pause, owner hold, journal hold, account gate); `launch_checks.run` | `report_cards` Offline build card exit; `mod_built`; `judge_certificate` before any judge; **new: `job_result.end_reading`** on its RESULT | yes: `selftest_preflight.py::t_a_table_missing_runnable_flags_routes_to_stage_two`, `selftest_mod_built.py::t_a_page_older_than_the_code_is_stale`, harness rows `end_reading` | yes: `builder.md` (certificate, live gate, live plan, `live-row`); footer now names the RESULT FORM check |
| 4 | Blind challenge judge, Stages 4-5 (`judge_beside.py` blind_round) | `judge_certificate`; `validate_request`; `refuse_if_malformed_stopped`; judge-loop preflight (judged build = deployed build) | `validate_verdict`; `normalize_and_classify_verdict` with `refusal_grounds`; a second malformed answer stops the judge kind (`judge_malformed_stop`) | yes: harness rows "a verdict of None", "a REFUSE with a refusal that names nothing", "a free-text field in the look request"; `selftest_judge_malformed_alert.py::t_a_second_malformed_verdict_writes_one_conductor_line_at_once`; `selftest_judge_loop_preflight.py::t_a_deployed_file_that_is_not_the_judged_build_is_a_wrong_build`; harness rows "a bare PASS with no passed entries", "a POLISH that passes one bar of two", "a sealed bare PASS settles every bar of the scope", "a passed entry with no evidence path", "a REFUSE whose passed entry names no evidence path" (gaps 1 and 2, closed) | yes: `JUDGE_INSTRUCTIONS` names the grounds rule, the site reading, the eye-grant check, the form check and the stop after two malformed answers (gap 5, closed; `selftest_look_judge_calibration.py::t_the_judge_brief_says_a_program_checks_its_form_and_a_second_malformed_answer_stops_it`) |
| 5 | Live pass, Stage 6 (builder on a game; `scene.py`, `maturation.py live-row`) | `report_cards.py live-gate`; `live_plan.py check`; `game_lock.py claim` | `scene_judge.site_gate` (the quiet reading); `scene_verdicts`; `live_kinds`; `build_match` at the Stage 6 exit | yes: harness row `live_card_gate`; `selftest_live_plan_gate.py::t_live_row_refuses_a_run_the_gate_refuses`; `selftest_scene_verdicts.py::t_a_planted_run_counts_for_nothing`; `selftest_live_kinds.py::t_unknown_outcome_refused` | yes: `builder.md` |
| 6 | Live look judge beside the game (`judge_beside.py` live look) | `validate_request`; `look_input_identity`; the malformed stop; the site must read quiet before the judge starts | `validate_verdict`; `picture_look_valid` | yes: as row 4 | yes: as row 4 |
| 7 | Walk brief writer, Stage 7 (`roles/walk_brief.md`) | `report_cards` (every earlier card complete); the Stage 6 exit (`build_match`) | `maturation.py::read_walk_brief` and its four `walk_brief_*_why` readers refuse `advance --to his_walk` | yes: `selftest_maturation.py` plants a brief by an evidence writer, a brief with no `written_by`, a brief cut before "What I noticed" | **now yes** (this run named the reader in `walk_brief.md`) |
| 8 | Walk look, fresh judge of the walk stations (`walk_look.py judge`) | `judge_malformed_stop.open_stops` | `read_answer` (station once, CLEAN or FAULT, checked list, each fault names its own picture); `decide` (READY only with every verdict and no fault) | yes: harness row `walk_look.read_answer`; `selftest_walk_look.py::t_ready_only_with_every_verdict_and_no_fault` | **now yes** (this run added it to `walk_look.BRIEF`) |
| 9 | Fresh reader of a fix (`fresh_reader.py read`, `fresh_read_beside.py`) | `published_sha` (the sha must be on origin); a reader session that made the fix is refused | `normalize_verdict` (a decision per path; FIX and TEST GAP carry a case and a repair); `read_answer`; `verify_published_flags` | yes: harness row `fresh_read_beside.normalize_verdict` | **now yes** (this run added it to `fresh_read_beside.BRIEF`) |
| 10 | Set-down judge (`set_down_judge.py`) | `filing_gate.py` word check first | `set_down_judge.parse` | yes: harness row; `selftest_filing_gate.py::t_a_helper_work_ticket_with_no_evidence_is_refused` | **now yes** (`set_down_judge.md`) |
| 11 | Criteria fixer (`refusal_contract.py repair`) | `fixer_prompt` sends only the clause, its source line, the refusals, the evidence and the calibration; an owner bar never reaches it | `refusal_contract.diffguard` classes the change from the text | yes **after this run's fix**: a dropped trailing bound ("5 m/s or more") read `replace` and passed before; now `loosen`, refused | yes: `criteria_fixer.md` names `diffguard` |
| 12 | Test Pilot (`rimflow pilot` → `detached_helper.py launch`) | `testpilot_route` (three non-pass runs) | end record form (`handoff_record.normalise`); **new: `end_reading`** | yes: `selftest_testpilot_route.py::t_an_unmeasured_run_is_in_no_pilot_streak`; harness rows `end_reading` | **now yes** (footer) |
| 13 | Detached and direct-line helpers: fixers, stewards, rescues (`detached_helper.py launch`) | `guiding_prose.before_launch` (Conductor and owner launches); `launch_checks.run`; account gate; clone integrity | end record form; **new: `end_reading`** (before: the RESULT check was the run's own act only) | yes: harness rows `end_reading`, `check_brief`, `launch_checks.run` | **now yes** (both footers) |
| 14 | Codex and Gemini whole jobs (`run_codex_job.py`, `gemini_worker.py`, `whole_jobs.record_end`) | router room; the job packet | **new: `end_reading`** in `record_end` | yes: harness rows `end_reading` | **now yes** (`whole_jobs.job_prompt`) |
| 15 | Workshop ticket lane workers (`list_dispatch.py`, Codex lane) | `filing_gate.py` at filing; `list_dispatch` gate | `list_effect` outcome checks (`check_once`); the Codex lane lands only a passing result | yes: `selftest_list_effect.py` (13 planted cases) | yes: the job prompt carries `Outcome check:` |
| 16 | Fast add worker (`fast_add.py`) | `fast_add.py open` refuses a held mod | `fast_add.py status`: five records | yes: `selftest_fast_add.py::t_open_refuses_a_held_mod_and_names_the_lift` | yes: `fast_add.md` |
| 17 | Outside reviewer, on the Mac (`outside_reviewer_keeper.py`) | the keeper's job kinds | `outside_review_lander.py` lands records-only branches; a branch that changes code waits for a reader | partly: `selftest_outside_review_lander.py` passed; its extracted case is a pause case, not a planted fault | partly: `outside_reviewer.md` |
| 18 | Conductor scheduled check (`role_launch.py`, `conductor_cards/scheduled_check.md`) | partly: `after_ready`, caps, the digest pre-step; nothing reads the form of the trigger | **now yes (gap 3, closed)**: `act_record.check_conductor` reads the run's `ACT RECORD` against the Conductor-log lines that name its unit, appended since its launch (`log_at`); `act_record` on the run record, `role:Conductor:act_record` on a FAULT | yes: harness row "a record that claims a NEEDS CONDUCTOR line its log lines lack"; `selftest_act_record.py::t_a_planted_empty_or_contradictory_scheduled_check_record_reads_fault` (10 plants) | **now yes**: the launch message gives the form and names the check; `scheduled_check.md` (f) and (g) |
| 19 | Operations runs (`role_launch.py`, `operations.md`) | alarms read only from a MEASURED reading | **alarm runs now yes (gap 4, closed)**: `act_record.check_alarms` reads one record line per alarm the run was given (`seen`); scheduled, economy and incident runs: none | yes: harness row "an alarm given to the run with no line in its record"; `selftest_act_record.py::t_a_planted_empty_or_contradictory_alarm_record_reads_fault` (10 plants) | **now yes** for alarm runs: the launch message and `operations.md` §Alarm runs |

Programs between two modules (no LLM): Preflight (`preflight.py run`, Designer → offline build), the certificate
(`judge_certificate`, offline build → blind challenge), the live gate (`report_cards.py live-gate` with `live_plan.py
check`, blind challenge → live pass), the build match (`build_match.py check`, live pass → walk brief), the walk-brief
reader (`read_walk_brief`, walk brief → his walk) and the walk look's READY (`walk_stage.py`). Each one refuses on a
planted fault in its selftest above (`selftest_preflight.py`, `selftest_certificate_stamps_production.py`,
`selftest_live_gate.py`, `selftest_live_plan_gate.py`, `selftest_build_match.py`, `selftest_maturation.py`,
`selftest_walk_look.py`: 21 of 21 PASS, plus `selftest_maturation.py` ALL PASS, in this sitting).

## Counts

- Modules that an LLM runs: 19.
- A program check before: 18 of 19 (row 18 is partly: schedule gates, no form check of its trigger).
- A program check after: 19 of 19 (row 19 for alarm runs only). Before this run 14 of 19: rows 12, 13 and 14 had only
  the run's own `job_result.py check`, which the run may skip. Rows 18 and 19 had none until the direct line of gaps 3
  and 4 (below).
- Checks seen red on a planted fault in this sitting: 11 distinct checks in `selftest_joint_checks_red.py` (13 rows,
  13 of 13 red on the plant, green on the good input), and 22 selftests with planted cases passing. One check was
  green on its plant and is fixed (row 11). Two plants stayed green (gaps 1 and 2); the direct line
  `RIMMANDRAKE_JUDGE_BESIDE_PY_THREE_GAPS_OF_THE_JOINT_CHECKS` closed both, and the harness now has 18 rows, 18 of 18 red
  on the plant and green on the good input, and no GAP row.
- The harness's own mutation: with `job_result.end_reading` and `set_down_judge.parse` replaced by always-pass
  stubs, `selftest_joint_checks_red.py` exits 1 with 3 rows FAIL.
- Role texts that say the after-check will run: 16 of 19 yes, 3 partly (rows 18 and 19 since the direct line of gaps
  3 and 4). This run added the line to 7 texts:
  the two `detached_helper` footers, `whole_jobs.job_prompt`, `fresh_read_beside.BRIEF`, `walk_look.BRIEF`,
  `set_down_judge.md` and `walk_brief.md`.

## Each requirement of a role text, by class

The census of 2026-12-14 classed all 1,639 requirements of the rule files and role texts, one row each
(`design/RimMandrake/rule_enforcement_census_2026-12-14.md` and its folder: ENFORCED 411, PARTLY 490, UNENFORCED 437,
JUDGMENT 207, DUP 94). This page does not class them again. Its three classes map to the classes of 2026-12-14:
a program checks it (ENFORCED); a program could check it and none does (PARTLY and UNENFORCED, each row with the check
to write in its `repair` column, ranked in `ranked.md`); only an LLM can decide it (JUDGMENT).

For the third class, a program can check a record of the act. The user's own example, "you read the telemetry and
neutralized appropriate test-threatening influences", already has this form in the live pass. `scene.py` keeps the
quiet reading of the site (`site.json`: QUIET, BREACH with each interferer named and placed, or UNREAD). Then
`scene_judge.site_gate` turns a BREACH into ENVIRONMENT FAULT (no trial spent) and a missing reading into COULD NOT
LOOK. The judge's packet carries the same reading (`evidence.site`), and `JUDGE_INSTRUCTIONS` tells the judge that
the program refused a look whose site was not quiet. The same form fits the other JUDGMENT rows:

| LLM-only requirement | the record the module writes | the program that checks the record |
|---|---|---|
| a judge reads the evidence before it passes a bar | each passed entry names its evidence paths | `validate_verdict` refuses a passed entry with no evidence path (gap 2) |
| a builder reads the state file or the unit once before it classes the tickets | the RESULT `CHANGED` and `DIFFERENT FROM THE TICKET` lines | `end_reading` checks the lines are present; a read record per run does not exist (ranked row builder-19 of 2026-12-14, size L) |
| a set-down claims only what the run did | `claims` with `seen` and `where` | `set_down_judge` checks `where` against the transcript digest |
| a fixer classes a criteria change honestly | `class` and `why` | `diffguard` classes again from the text alone and refuses an undeclared loosen |
| the Conductor's scheduled check reports what it found | 3 to 5 log lines with a local time and its unit; the `ACT RECORD` (read, decided, started, needs_conductor) | `act_record.check_conductor` at the run's end (gap 3, closed) |
| an Operations alarm run answers each alarm it was given | one `alarm:` line per alarm (read, decided, started) | `act_record.check_alarms` at the run's end (gap 4, closed) |

## Fixed in this run

- **The end step checks the result form.** `job_result.end_reading` runs the template check that every detached,
  Codex and Gemini run is told to run. `detached_helper.finish` and `whole_jobs.record_end` call it at the joint, and
  the one `RESULT FORM:` line goes on the run record, the finish steps and the Conductor's line. `end_reading` refuses nothing:
  the template page's rule "no reader refuses" stands. Red first: `selftest_detached_end_record.py` 3 FAIL and
  `selftest_job_result.py` 1 FAIL on the unchanged code; both ALL PASS after. Promise
  `end_step_checks_the_result_form` on `design/specs/2026-12-07-one-decider/job_result_boundary.md`.
- **The criteria-fixer guard reads every bound form.** `refusal_contract.classify` read only a leading bound ("at
  least 5"). A dropped "5 m/s or more", a raised "under 4" and a changed number with no bound word all read `replace`,
  so the guard passed an undeclared loosen. `classify` now reads trailing and comparative bounds. A number that leaves the
  clause outside any bound reads `loosen` (its direction is not read). Red first: four new cases in
  `selftest_criteria_fixer.py` FAIL on the unchanged code, PASS after. `selftest_criteria_fixer.py` had no row in `pipeline_tests.d`;
  it has one now.
- **Seven texts now tell the LLM which check will run** (the Counts section names them).
- **A PASS names each bar it passes, with its evidence** (gaps 1, 2 and 5, the direct line
  `RIMMANDRAKE_JUDGE_BESIDE_PY_THREE_GAPS_OF_THE_JOINT_CHECKS`). `judge_beside._validate_non_refusal_verdict` refuses a
  PASS or POLISH that names no bar and one that leaves a bar of the scope neither passed nor in `later_stage`; it reads
  each passed clause against the criterion set and each evidence path against the inputs, as for the other classes.
  `passed_evidence_errors` refuses a passed entry with no evidence path in every verdict class when the judge was given
  inputs. `card_looks_complete` settles only the bars a look names in `passed`: a sealed bare PASS settles none.
  `JUDGE_INSTRUCTIONS` says that a program checks the form, that a malformed answer is asked once more, and that a
  second malformed answer stops the judge kind until the Conductor lifts the stop. Red first: 5 rows of
  `selftest_joint_checks_red.py` and 4 checks of `selftest_look_judge_calibration.py` FAIL on the unchanged code; all
  PASS after. Of 78 sealed PASS or POLISH looks under `design/concepts/*/version/judge_looks/verdicts.jsonl`, none was
  bare and none had a passed entry with no evidence (measured 2026-12-15), so no sealed card changes.
- **A faulty RESULT form is resumed once, for the form only** (gap 6, the Conductor's decision; the direct line
  `RIMMANDRAKE_BUILD_THE_CONDUCTOR_S_DECISION_ON_CENSUS_GAP_6`). `detached_helper.finish` asks
  `result_form_repair.decide`; a run that ended by itself with `RESULT FORM: <n> fault(s)` has its own session resumed
  once by the step unit `<unit>-form` with the fault list and the REPAIR command, and a second faulty form is logged
  on the Conductor's line and not resumed. Red first: `selftest_result_form_repair.py` 19 FAIL on the unchanged code,
  ALL PASS after. Promise `a_faulty_result_form_resumes_the_run_once_for_form_only` on
  `design/specs/2026-12-07-one-decider/job_result_boundary.md`. Codex and Gemini whole jobs (`whole_jobs.record_end`)
  still only read the form.
- **A test of this table at `./publish`:** `selftest_joint_checks_red.py`, registered in `pipeline_tests.d` with inputs on every checker file that it calls.

Gaps 3 and 4 are closed by the direct line `RIMMANDRAKE_JOINT_CHECKS_CENSUS_GAPS_3_AND_4_NOTHING_READS`
(`act_record.py`, page `design/specs/2026-12-15-act-record/boundary.md`): the run's final message ends with an
`ACT RECORD`, and `role_launch` reads it when the run ends `done`. The reading `OK`, `FAULT: …` or `UNREAD: …` goes on the run
record and its `role_done` line. A FAULT raises `role:<role>:act_record` with a RAISE FIRST line in the Conductor log.
The harness now has 20 rows, 20 of 20 red on the plant and green on the good input.

## Gaps left, ranked by harm

| rank | gap | harm | what it needs | size |
|---|---|---|---|---|
| 7 | `gemini_worker.py`'s own prompt (line 2766) tells the worker to run `job_result.py check` on DONE.md but does not say the launcher runs it too | a Gemini worker does not know the check runs downstream | one sentence in that prompt | S |
| 8 | The outside reviewer (row 17) has no planted-fault case for the lander's path class | a code branch could land as records-only unseen | a `selftest_outside_review_lander.py` case: a branch that touches `src/` waits | S |

Workers are live in `judge_beside.py`, `scene.py`, `scene_range.py` and `range_live.py`. This run read them and
changed none of them. Gaps 1, 2 and 5 were in `judge_beside.py`; a later direct line closed them (above). `scene.py` takes the quiet reading (`site.json`, at the
session's close) that `scene_judge.site_gate` checks; `scene.py` also checks each scene's declared interferers
(`site_watch.check_declared`) before it stages. `range_live.py` refuses a live verb through `report_cards.live_gate`
(row 5). No new gap was found in `scene.py`, `scene_range.py` or `range_live.py` in this read.
