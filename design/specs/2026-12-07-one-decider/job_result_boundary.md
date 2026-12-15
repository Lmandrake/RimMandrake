# Job result template check and non-refusing end-step read

Design: `result_template.md` and `tickets.md` (`RIMMANDRAKE_BUILD_RESULT_TEMPLATE_CHECK_FOR_EVERY_JOB_END`) beside this page.

Code: `src/RimMandrake/rimflow/job_result.py` (`check_text`, `check_file`, `read_text`, `read_file`, `read_for_end`,
`format_evidence`, `parse_evidence`, `end_reading`, `end_faults`, `main`), `src/RimMandrake/rimflow/whole_jobs.py`
(`job_prompt`, `record_end`), `src/RimMandrake/rimflow/detached_helper.py` (`FOOTER`, `DIRECT_FOOTER`,
`write_end_record`, `finish`, `form_repair_plan`, `form_repair_line`, `form_repair_start`, `form_repair_carried`),
`src/RimMandrake/rimflow/result_form_repair.py` (`decide`, `line`, `brief`, `step_argv`, `kick`, `run`, `main`).
Tests: `src/RimMandrake/rimflow/selftest_job_result.py` (unit promises), `src/RimMandrake/rimflow/selftest_accept_job_result.py` (acceptance scenarios), `src/RimMandrake/rimflow/selftest_result_form_repair.py` (the form repair).

## Accepts

- `python3 src/RimMandrake/rimflow/job_result.py check <file>`: reads a result file against `result_template.md`, prints
  every missing or malformed line with its repair, and exits 1; exits 0 when the file is complete and valid. The check
  also fetches origin and reads each sha of a `LANDED` line against origin/main (`--repo <clone>` names the clone;
  the default is the clone that holds `job_result.py`). When the only fault is a reading that could not be taken
  (a failed fetch), the check prints `NOT READ LANDED ...` and exits 3, never 0.
- `python3 src/RimMandrake/rimflow/job_result.py read <file>`: prints the 17 template fields as one JSON object on stdout
  and exits 0. Missing fields have the value `COULD NOT LOOK`. Repeated keys have a JSON array of strings. Never fails
  on malformed, empty, binary or missing input.
- `whole_jobs.job_prompt` and `detached_helper.FOOTER` / `DIRECT_FOOTER` tell each run to write its result in the form
  of `result_template.md` and to run `job_result.py check` before ending.
- `whole_jobs.record_end` and `detached_helper.write_end_record` read the job's result with `job_result` and append the
  parsed fields to the hand-off record's `evidence` (`result_fields: <json>`). Neither end step ever refuses a hand-off
  record for missing or malformed template fields.
- `job_result.end_reading` is the launcher's check of the result form at the joint: `detached_helper.finish` and
  `whole_jobs.record_end` run the same `check_text` on the result file (else the run's last message) and write one
  line, `RESULT FORM: OK (<where>)`, `RESULT FORM: <n> faults (<where>): <fault heads>; repair: <command>` or
  `RESULT FORM: NOT READ: <plain cause>`, on the run record (`result_form`), the finish steps and the run's end line in
  the Conductor log (`D:\ClaudeWork\rimmandrake\conductor\log.md`, written when the end reaches the Conductor). `end_reading` refuses nothing and runs no `LANDED` fetch. The footers tell each run that this check runs at its end
  (`design/RimMandrake/pipeline_joint_checks_census_2026-12-15.md`).

## Switch

None. `check` is run by the job that writes the result, before the job ends and stops nothing; the readers (`read`, `record_end`,
`write_end_record`) never refuse.

## LIMITS

The git calls of the `LANDED` reading (fetch, rev-parse, merge-base, log) each stop at `time_budget.CALL_S`. Danger
guarded: a hung fetch holds a run's end forever. A stopped call reads `NOT READ`, never pass. No other wall-time cap,
spend limit or size limit is added here.

## PROMISES

- **check_names_every_missing_key.** When a result file leaves out several template keys, `check` reports every missing
  key (not only the first) with its repair and exits 1.
- **check_accepts_none_as_a_value.** A key with nothing to say (`LANDED`, `SWITCH`, `LIVE`, `NOT SEEN LIVE`, `UNTESTED`,
  `DIFFERENT FROM THE TICKET`, `NEXT`, `UNIT`, `STAYS GREEN`, `PROMISE PAGE`, `CHANGED`, `IF IT BREAKS`) accepts the
  literal value `none` and stays green.
- **read_never_raises_on_bad_input.** `read_file` and `read_text` never raise on missing paths, directories, binary
  garbage, empty input, malformed JSON, non-string values or plain prose, and `job_result.py read` always exits 0 with
  valid JSON containing all 17 keys.
- **read_marks_absent_field_could_not_look.** Every template key absent from the input (or present with an empty value)
  reads as `"COULD NOT LOOK"` in the dict/JSON returned by `read` — never `None`, empty string, `0`, pass or fail.
- **end_step_never_refuses_on_template.** Both `whole_jobs.record_end` and `detached_helper.write_end_record` write the
  hand-off record with the parsed `result_fields` in `evidence` even when the result is plain prose, malformed or
  missing, and route to the same receiver as before.
- **end_step_checks_the_result_form.** At a run's end the launcher reads the result form with `end_reading`: a
  complete result reads `RESULT FORM: OK`, a planted coined `STATUS` reads one fault with the repair command, a run with
  no template line anywhere reads `RESULT FORM: NOT READ`, never OK, and a broken check reads NOT READ and never raises.
  The detached finish puts the line on the record, the steps and the Conductor line, and still writes the end record
  (`selftest_job_result.py::t_end_step_checks_the_result_form`,
  `selftest_detached_end_record.py::t_the_end_step_checks_the_result_form_and_says_it`).
- **a_faulty_result_form_resumes_the_run_once_for_form_only.** The Conductor's decision on census gap 6
  (`design/RimMandrake/pipeline_joint_checks_census_2026-12-15.md`). When the detached finish reads `RESULT FORM: <n>
  fault(s)` for a run that ended by itself (`success (...)`, not a spend stop, not a machine restart), it writes the
  plan (`form_repair`, with the whole fault list from `end_faults`) on the record and starts the step unit
  `<unit>-form` (family `result_form_repair`, so `pipe off family:result_form_repair` stops it). The step
  (`result_form_repair.py run`) resumes the run's own session once with the fault list, the REPAIR command and the
  rule "form only", and a second step changes nothing. The resumed run (`form_repair_of` on its record) starts no
  continuation; when its form is faulty again, one `FORM REPAIR` line on the Conductor's log says so and nothing is
  resumed. An OK form, a form NOT READ, a failed, killed or spend-stopped run and a run that a left-open continuation
  carries on are not resumed. A step that finds no transcript resumes nothing and says why on the record and the
  Conductor's line (`selftest_result_form_repair.py`, all cases; red on the code before the change: 19 failures).
  Enforced by: `selftest_result_form_repair.py` (`pipeline_tests.d`).
- **repeated_key_reads_as_a_list.** A template key that appears on multiple lines (such as `UNIT`, `CHANGED`,
  `IF IT BREAKS`, `NEXT`) reads as a list of strings in order of appearance, while a key appearing once reads as a
  string.
- **check_rejects_coined_fixed_list_values.** A fixed-set field (`STATUS`, `RED FIRST`, `FRESH READ`) given a coined
  value fails `check`, and the output names the field and its allowed values or starts.
- **check_runs_guiding_prose_on_free_text.** Free text in template lines goes through
  `src/RimMandrake/Utils/guiding_prose.py`; a pronoun without a subject, `should`, or retired name fails `check` with
  the language check's repair.
- **read_classifies_not_read_and_could_not_look_equally.** `read` and `classify_reading` treat `COULD NOT LOOK` and
  `NOT READ: <cause>` as the same `not-read` class and keep the cause.
- **green_reading_may_carry_a_parenthetical_note.** A `GREEN at <sha>` reading followed by one parenthetical note, such
  as `(1.103 s)`, is a green reading with a git sha. A bare word after the sha, such as `unknown`, is still no reading.
  (Real record: job `51f76076`, 2026-12-07 18:54 PST.)
- **quoted_could_not_look_in_free_text_is_not_a_failed_reading.** `check` refuses the old words `COULD NOT LOOK` only
  when a field value starts with them. A tool output, a test name or a field name that contains the words inside a
  sentence is no failed reading and stays green. (Real records: jobs `7c57c9dc`, `1928df96` and `f72e86c7`.)
- **landed_sha_absent_from_origin_main_fails.** A `LANDED` sha that is not an ancestor of origin/main after a fetch
  (a commit that never landed, or no such commit in the clone) fails `check` with one line that names the sha and the
  repair: land the change with `./publish` and write the sha that `./publish` printed, or write `LANDED: none`.
- **landed_sha_ejected_on_origin_main_fails.** A later commit on origin/main can take a `LANDED` sha back. Such a
  commit is a tip-check eject with the trailer `Tip-check-ejects: <sha>`, or a `git revert` with `This reverts commit
  <sha>`. When no later commit takes that revert back again, `check` fails with one line that names the sha, the
  revert and the way back (`./publish --restore-ejected <revert sha>` for a tip-check eject; revert the revert,
  repair, publish). (Real record: worker rm-detached-bench-rimmandrake-the-nightly-selftest-sweep-n-1797247713 wrote
  `LANDED: 741694b0c1` after revert 902ff36df3 ejected it, 2026-12-14.)
- **restored_eject_reads_landed.** A revert that a later commit on origin/main reverts again (`This reverts commit
  <revert sha>`) or restores (`Publish-restores-ejection: <revert sha>`) no longer takes the sha back; the `LANDED`
  sha stays green. A chain of reverts is read to its end.
- **failed_fetch_reads_could_not_look.** When the fetch of origin fails, or git cannot read the clone, `check` prints
  `NOT READ LANDED <sha>: <plain cause>` and never `OK`; with no other fault the exit code is 3.
