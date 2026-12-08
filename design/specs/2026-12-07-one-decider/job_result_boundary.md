# BOUNDARY: every job checks its own result against the result template, and the end step reads the fields without ever refusing, Design Version 0.1.0

Item `RIMMANDRAKE_BUILD_RESULT_TEMPLATE_CHECK_FOR_EVERY_JOB_END`. Design: `design/specs/2026-12-07-one-decider/result_template.md` and `design/specs/2026-12-07-one-decider/tickets.md` beside this page.

Code: `src/RimMandrake/rimflow/job_result.py`, `src/RimMandrake/rimflow/whole_jobs.py`, `src/RimMandrake/rimflow/detached_helper.py`.
Tests: `src/RimMandrake/rimflow/selftest_job_result.py` (unit promises), `src/RimMandrake/rimflow/selftest_accept_job_result.py` (acceptance scenarios).

## ACCEPTS

- **check.** `python3 src/RimMandrake/rimflow/job_result.py check <file>` reads a result file against the 17 keys of `result_template.md`. A complete, well-formed file exits 0. Each missing or malformed line is printed with its repair, and the command exits 1.
- **read.** `python3 src/RimMandrake/rimflow/job_result.py read <file>` prints the 17 template fields as a JSON object and exits 0. A missing or unreadable file, binary garbage, empty file or plain prose never raises and never fails: each absent field reads `COULD NOT LOOK`.
- **prompts-and-footer.** `whole_jobs.job_prompt` and `detached_helper.FOOTER` (and `DIRECT_FOOTER`) tell the run to write its result in the form of `result_template.md` and run `job_result.py check` before the run ends.
- **end-steps.** `whole_jobs.record_end` and `detached_helper.write_end_record` read the run's result with `job_result.read_file` and append the fields to the hand-off record's `evidence` (`result_fields: <json>`). They never refuse a hand-off record for a missing or malformed template field, and never change the record's receiver.

## DOES NOT SURVIVE (not promised)

- **enforcing-template-at-end.** Neither `whole_jobs.record_end` nor `detached_helper.write_end_record` refuses, voids or re-routes a run whose result lacks template keys. A fault in the template is a fault of form: the writer checks its own output; readers never refuse.
- **semantic-verification-of-claims.** `job_result.py check` verifies the structure of each line (present keys, valid `STATUS` value, RED reading on `ACCEPTANCE`, required `|`-separated fields). It does not run the cited test commands or check git history for the cited commit SHAs.
- **live-run-execution.** No test launches a real Codex, Gemini or Claude job.

## PROMISES (each one is owed a check)

- **check_names_every_missing_key.** When a result file omits one or more of the 17 template keys, `check` exits 1 and its output names every missing key along with its repair line.
- **check_accepts_none_as_a_value.** A key with nothing to say accepts `none` as its value (such as `LANDED: none`, `SWITCH: none`, `LIVE: none`, `NOT SEEN LIVE: none`, `UNTESTED: none`, `DIFFERENT FROM THE TICKET: none`, `NEXT: none`, `UNIT: none`, `STAYS GREEN: none`, `PROMISE PAGE: none`, `CHANGED: none`, `FRESH READ: none`, `IF IT BREAKS: none`, `ACCEPTANCE: none`), while `RESULT`, `STATUS` and `SUMMARY` still require real values.
- **read_never_raises_on_bad_input.** `read_file` and `read_text` never raise on a missing path, directory path, `None`, empty text, plain prose, malformed JSON or invalid UTF-8 bytes; the CLI `read` command exits 0 and prints valid JSON on stdout.
- **read_marks_absent_field_could_not_look.** Every template key absent from the input (or with an empty value) reads `"COULD NOT LOOK"` in the returned dict and JSON, never `None`, `""`, or `0`.
- **end_step_never_refuses_on_template.** Both `whole_jobs.record_end` and `detached_helper.write_end_record` write the hand-off record with `result_fields` in its `evidence` even when the result file is plain prose, malformed, or absent; missing fields read `"COULD NOT LOOK"`, no exception is raised, and the record routes to the same receiver as before.
- **repeated_key_reads_as_a_list.** A template key that appears once reads as a string; a template key that appears on two or more lines reads as a list of strings in order of appearance.

## LIMITS

- No limit is added. `check` is run by the writer and stops nothing; `read` never fails.

## Offline simulation: yes

The unit test (`selftest_job_result.py`) and acceptance test (`selftest_accept_job_result.py`) run the real `job_result.py`, `whole_jobs.record_end`, `whole_jobs.job_prompt`, `detached_helper.write_end_record` and `detached_helper.finish` against temporary files, a temporary hand-off journal and a temporary Conductor log. They copy no logic and touch no live state.
