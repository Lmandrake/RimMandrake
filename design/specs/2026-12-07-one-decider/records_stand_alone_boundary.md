# Pipeline component records stand alone

Design: `design/RimMandrake/standing_rulings.md` §A record that a pipeline component writes stands alone,
`design/specs/2026-12-07-one-decider/result_template.md`, and item
`RIMMANDRAKE_PUT_COMPONENT_RECORDS_THROUGH_BINDING_LANGUAGE_CHECK`.

Code: `src/RimMandrake/rimflow/job_result.py` (`not_read`, `plain_cause`, `classify_reading`, `classify_fields`,
`is_not_read`, `not_read_cause`, `check_free_text`, `check_enum`, `check_not_read_text`, `check_record`,
`check_handoff_record`, `check_end_record`, `check_status_line`, `check_wait_reason`, `check_text`, `read_text`,
`main`), `src/RimMandrake/rimflow/handoff_record.py` (`check_record`, `write`, `main`),
`src/RimMandrake/rimflow/detached_helper.py` (`end_raw`, `write_end_record`),
`src/RimMandrake/rimflow/whole_jobs.py` (`record_end`, `job_prompt`),
`src/RimMandrake/rimflow/gemini_lane.py` (`desktop_read`),
`src/RimMandrake/rimflow/gemini_worker.py` (`build_whole_job_prompt`),
`src/RimMandrake/rimflow/cli.py` (`cmd_wait`).
Tests: `src/RimMandrake/rimflow/selftest_records_stand_alone.py` (unit promises),
`src/RimMandrake/rimflow/selftest_accept_records_stand_alone.py` (acceptance scenarios).

Offline simulation: no. These checks are pure offline validators and record formatters over in-memory strings, dicts,
and temporary files; no state machine simulation is needed.

## ACCEPTS

- `python3 src/RimMandrake/rimflow/job_result.py check <file>`: checks a `RESULT.md` or `DONE.md` file for template
  completeness, fixed-list values, `NOT READ: <plain cause>` formatting, and binding language (`guiding_prose.py`) on
  free text. Exits 1 with repairs on any fault; exits 0 when valid.
- `python3 src/RimMandrake/rimflow/job_result.py check-record --kind <handoff|end|status_line|wait_reason> --json <obj>`:
  checks a pipeline component record at its writer for fixed-list values, `NOT READ: <plain cause>` formatting, and
  binding language (`guiding_prose.py`) on free text. Exits 1 with repairs on any fault; exits 0 when valid.
- `python3 src/RimMandrake/rimflow/handoff_record.py check --json <record>`: runs the same writer check on a hand-off
  record against `handoff_routes.json`.
- `python3 src/RimMandrake/rimflow/job_result.py read <file> [--classify]`: reads a result file without ever refusing;
  `--classify` returns each field's reading class (`not-read` for both `NOT READ: <cause>` and legacy `COULD NOT LOOK`,
  preserving the cause).

## DOES NOT SURVIVE

- An environment where `src/RimMandrake/Utils/guiding_prose.py` or `clarify.py` cannot be imported: writer checks report
  `NOT READ: binding-language check could not run (<cause>)` rather than silently passing; readers still proceed without
  refusing.
- Semantic or factual correctness of free text (whether a claimed commit SHA truly fixes a bug): the binding-language
  check validates standalone legibility, fixed-list membership, and plain failed-reading phrasing, not semantic truth.

## Switch

None. Writer checks run at the writer and return repairs; readers never refuse a record for a language fault.

## LIMITS

None. No wall-time cap, spend limit, or size limit is added.

## PROMISES

- **fixed_list_field_rejects_coined_value.** For each record kind (`result`, `done`, `handoff`, `end`, `status_line`,
  `wait_reason`), a templated field with a fixed set of values fails the writer check when given a coined value outside
  its list, and the error names the field and its allowed values.
- **free_text_passes_guiding_prose_at_writer.** Free text in each record kind passes through
  `src/RimMandrake/Utils/guiding_prose.py` at the writer check; a bare pronoun, `should`, or retired name returns a
  fault with `guiding_prose.py`'s repair, while standalone plain text stays green.
- **failed_reading_writes_not_read_with_plain_cause.** `job_result.not_read` formats failed readings as
  `NOT READ: <plain cause>` and rewrites raw git errors (`fatal: path '...' does not exist in 'origin/main'`) into plain
  git/repository words; writer checks reject empty `NOT READ:` and legacy `COULD NOT LOOK` in new records.
- **readers_treat_not_read_and_could_not_look_as_same_class.** `job_result.classify_reading` treats both
  `NOT READ: <cause>` and legacy `COULD NOT LOOK` (bare or with a cause) as class `not-read` while keeping the cause.
- **no_reader_refuses_for_language_fault.** Readers (`job_result.read_text`, `job_result.read_file`,
  `job_result.read_for_end`, `handoff_record.write`, `handoff_record.read_events`, `handoff_record.inbox`,
  `detached_helper.write_end_record`, `whole_jobs.record_end`, `left_open_continue.end_facts`, `cli.cmd_wait`) never
  refuse a record for a language fault or legacy `COULD NOT LOOK`; language faults are noted without blocking work.
- **work_desktop_receipt_not_read_names_plain_git_cause.** `gemini_lane.desktop_read` reports an unpublished receipt
  (`fatal: path '...' does not exist in 'origin/main'`) or failed `git fetch` as `NOT READ: <plain cause>` with plain
  git/repository wording (no `COULD NOT LOOK` and no `fatal: path`), passing `check_status_line`.
- **end_records_stand_alone_without_pronoun_or_could_not_look.** `detached_helper.end_raw` writes `run last words`
  (no bare pronoun `its`) and `NOT READ: <plain cause>` for missing ticket/closer/final-message readings;
  `whole_jobs.record_end` writes `NOT READ: <plain cause>` for unmeasured outcome checks; both pass `check_end_record`.
- **done_md_prompts_and_writer_check_enforce_template.** `whole_jobs.job_prompt` and
  `gemini_worker.build_whole_job_prompt` tell Gemini jobs to write `DONE.md` in `result_template.md` form and run
  `job_result.py check` before ending, and `job_result.py check` enforces fixed lists, `NOT READ: <plain cause>`, and
  binding language on `DONE.md`.
