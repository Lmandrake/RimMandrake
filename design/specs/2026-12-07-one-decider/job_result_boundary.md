# Job result template check and non-refusing end-step read

Design: `result_template.md`, `records_stand_alone_boundary.md`, and `tickets.md`
(`RIMMANDRAKE_BUILD_RESULT_TEMPLATE_CHECK_FOR_EVERY_JOB_END`) beside this page.

Code: `src/RimMandrake/rimflow/job_result.py` (`check_text`, `check_file`, `check_landed`, `read_text`, `read_file`,
`read_for_end`, `classify_reading`, `_end_source`, `format_evidence`, `parse_evidence`, `end_reading`, `end_faults`,
`main`), `src/RimMandrake/rimflow/whole_jobs.py` (`job_prompt`, `local_result_reading`, `result_reading`, `record_end`,
`main` `read-result`), `src/RimMandrake/rimflow/detached_helper.py` (`FOOTER`, `DIRECT_FOOTER`, `write_end_record`,
`finish`, `form_repair_plan`, `form_repair_line`, `form_repair_start`, `form_repair_carried`),
`src/RimMandrake/rimflow/result_form_repair.py` (`decide`, `line`, `brief`, `step_argv`, `kick`, `run`, `main`),
`src/RimMandrake/rimflow/control.py` (`FAMILIES` entry `result_form_repair`).
Tests: `src/RimMandrake/rimflow/selftest_job_result.py` (unit promises),
`src/RimMandrake/rimflow/selftest_accept_job_result.py` (acceptance scenarios),
`src/RimMandrake/rimflow/selftest_result_form_repair.py` (the form repair),
`src/RimMandrake/rimflow/selftest_detached_end_record.py` (detached finish `RESULT FORM`),
`src/RimMandrake/rimflow/selftest_whole_jobs.py` (remote and local `result_reading` / `read-result`).

## Accepts

- `python3 src/RimMandrake/rimflow/job_result.py check <file> [--repo <clone>]`: reads a result file against
  `result_template.md` and `src/RimMandrake/Utils/guiding_prose.py`, prints every missing or malformed line with its
  repair, and exits 1. A complete, valid file exits 0. The check also fetches origin and reads each sha of a `LANDED`
  line against `origin/main`. `--repo <clone>` names the clone, defaulting to the clone that holds `job_result.py`.
  When the only fault is a reading that could not be taken (a failed fetch or git read), `check` prints
  `NOT READ LANDED ...` and exits 3, never 0.
- `python3 src/RimMandrake/rimflow/job_result.py read <file> [--classify]`: prints the 17 template fields as one JSON
  object on stdout and exits 0. Missing or empty fields read `COULD NOT LOOK`. Repeated keys read as a JSON array of
  strings. With `--classify`, each field returns its reading class (`not-read` or `value`) and cause. `read` never
  fails on malformed, empty, binary or missing input.
- `python3 src/RimMandrake/rimflow/result_form_repair.py run --unit <unit>` and `show --unit <unit>`: `run` executes
  the `<unit>-form` step unit, resuming the run's own session once for its `RESULT` form. `show` prints the form-repair
  plan on the run's record without modifying state.
- `whole_jobs.job_prompt` and `detached_helper.FOOTER` / `DIRECT_FOOTER` tell each run to write its result in the form
  of `result_template.md`, run `job_result.py check` before ending, and expect the launcher's end check. Both detached
  footers also note that a faulty form resumes the session once, for the form only.
- `whole_jobs.record_end` and `detached_helper.write_end_record` read the job's result with `job_result` and append the
  parsed fields to the hand-off record's `evidence` (`result_fields: <json>`). Neither end step ever refuses a hand-off
  record for missing or malformed template fields.
- `job_result.end_reading` is the launcher's check of the result form at the joint. `end_reading` runs `check_text`
  with no `LANDED` fetch and refuses nothing. The line reads `RESULT FORM: OK (<where>)`,
  `RESULT FORM: <n> fault[s] (<where>): <fault heads>[ and <m> more]; repair: <command>` (singular `1 fault`; up to
  `END_FORM_FAULTS_SHOWN = 3` fault heads), or `RESULT FORM: NOT READ: <plain cause>`.
  - `detached_helper.finish` checks `Transient/RESULT.md` or `RESULT.md` in the clone, else the run's last message
    (`rep_full`). `finish` writes the line on the run record (`result_form`), on the finish steps, and on the run's end
    line in the Conductor log (`D:\ClaudeWork\rimmandrake\conductor\log.md`, written when the end reaches the
    Conductor).
  - `whole_jobs.record_end` calls `whole_jobs.result_reading(host, result_path, job_dir)`. For a remote WSL host
    (`Archmagi` or `SteveDesktop`), `result_reading` calls `whole_jobs.py read-result` on that host; for local hosts
    and Work Desktop's returned files, `result_reading` calls `whole_jobs.local_result_reading` (using
    `job_result._end_source`, `read_text`, and `end_reading` on result files only, with no last-message fallback). A
    remote read failure returns `RESULT FORM: NOT READ: <host>: <plain cause>` and empty `COULD NOT LOOK` fields
    without blocking the end. `record_end` places `result_form` and `result_fields` on `ended["handoff"]`, appends
    `result_fields` to hand-off `evidence`, and writes `{result_form}. STATUS: <status>; SUMMARY: <summary>` on the
    `NEEDS CONDUCTOR` line and hand-off record `text` (`design/RimMandrake/pipeline_joint_checks_census_2026-12-15.md`).

## DOES NOT SURVIVE

- **Form-repair resume for whole jobs.** `whole_jobs.record_end` reads and logs `RESULT FORM:` for Codex and Gemini
  whole jobs, and never resumes a whole job for a faulty form. Only `detached_helper.finish` starts `result_form_repair`.
- **A second faulty form or a missing transcript.** `result_form_repair.py` resumes a session at most once. A second
  faulty form (`form_repair_of` on the record) or an unfound session transcript is logged on the record and the
  Conductor's line and is never resumed.
- **Unreadable `guiding_prose.py` or `clarify.py`.** When the binding-language module cannot load, `check_free_text`
  reports `NOT READ` instead of silently passing; readers (`read`, `record_end`, `write_end_record`) still proceed.
- **Semantic or factual truth of free text.** `job_result.py check` verifies template shape, fixed lists,
  `origin/main` ancestry of `LANDED`, and binding language, not whether prose claims match actual code behavior.

## Switch

- `job_result.py` (`check`, `read`, `end_reading`) and the end-step readers (`whole_jobs.record_end`,
  `detached_helper.write_end_record`): none. Writers run `check` before ending; readers never refuse.
- `result_form_repair.py` (`<unit>-form` launch): `control.FAMILIES` entry `result_form_repair`. Stop every form repair
  with `./pipe off family:result_form_repair --why "<reason>"`; restore with `./pipe on family:result_form_repair`.

## LIMITS

- **`job_result.GIT_TIMEOUT_S` (`time_budget.CALL_S` = 1800 s).** Bounds each `git` call of the `LANDED` reading
  (`fetch`, `rev-parse`, `merge-base`, `log`). Danger guarded: a hung fetch or git read holds a run's end forever.
  Evidence: `src/RimMandrake/Utils/time_budget.py` class `call`. A stopped call reads `NOT READ LANDED`, never pass.
- **`job_result._fetch` ref-lock retry (3 attempts; 0.05 s, 0.10 s backoff).** Retries transient git ref-lock races
  beside a peer fetch or push under `publish-fetch.lock`. Danger guarded: a transient ref-lock race fails a valid
  `LANDED` check. Evidence: `src/RimMandrake/Utils/failure_counter_list.json` (`job_result.py::_fetch`). Exhaustion
  reads `NOT READ LANDED`.
- **`job_result.END_FORM_FAULTS_SHOWN = 3`.** Representation bound on the one-line `RESULT FORM:` summary: shows the
  first 3 fault heads and counts the rest (`and <m> more`). `end_faults` and `job_result.py check` return all faults.
- **`result_form_repair.CLAIM_S = 900` (15 min) plus `<record_path>.form.lock`.** Claim lock and TTL preventing
  overlapping `<unit>-form` steps from launching two resumes of one session. Danger guarded: duplicate resumes of one
  session. Evidence: `result_form_repair.py` (launch timeout 60 s; serialized in `af287c99fb`).
- **`result_form_repair.kick` `timeout=60` s.** Bounds `control.launch_unit` inside `detached_helper.finish`. Danger
  guarded: a hung launch holds `ExecStopPost`. Evidence: 1.3 s longest admission across 1057 runs in `control.db` (as
  `left_open_continue.kick`).
- **`result_form_repair.step_argv` `RuntimeMaxSec=10800` (3 h).** Systemd wall-time cap on the `<unit>-form` step unit
  (`time_budget` class `launch`). Danger guarded: a hung step waiting for a clone return runs forever. Evidence:
  `src/RimMandrake/Utils/time_budget.py` class `launch`.
- **One-line text cuts in `result_form_repair.py`.** `decide` clips non-success status strings to 120 characters and
  `kick` clips launch stderr/stdout to 300 characters so log lines stay one line.
- **No new spend limit.** `result_form_repair.run` carries the original run's `max_s` and `budget_usd` unchanged.

## OFFLINE SIMULATION

Offline simulation: no. `job_result.py` runs pure offline parsing, validation, and local git-fixture checks.
`result_form_repair.py` holds a small single-resume claim state on the run record (`form_repair` plus `.form.lock`),
which `src/RimMandrake/rimflow/selftest_result_form_repair.py` verifies directly offline with fake ends, fake
launchers, and forked overlapping steps. No separate simulator is needed.

## PROMISES

- **check_names_every_missing_key.** When a result file leaves out several template keys, `check` reports every missing
  key (not only the first) with its repair and exits 1.
- **check_accepts_none_as_a_value.** Keys with nothing to say (`LANDED`, `SWITCH`, `LIVE`, `NOT SEEN LIVE`, `UNTESTED`,
  `DIFFERENT FROM THE TICKET`, `UNIT`, `STAYS GREEN`, `PROMISE PAGE`, `CHANGED`, `IF IT BREAKS`) accept the literal
  value `none` and stay green. `NEXT: none` is accepted when `STATUS` is `DONE` and rejected when `STATUS` is
  `LEFT OPEN` or `BLOCKED`. `ACCEPTANCE: none` is accepted when `STATUS` is `LEFT OPEN` or `BLOCKED` and rejected when
  `STATUS` is `DONE`. `RESULT`, `STATUS`, `SUMMARY`, and `FRESH READ` (`NEVER_NONE_KEYS`) never accept `none`.
- **read_never_raises_on_bad_input.** `read_file` and `read_text` never raise on missing paths, directories, binary
  garbage, empty input, malformed JSON, non-string values or plain prose. `job_result.py read` always exits 0 with
  valid JSON containing all 17 keys.
- **read_marks_absent_field_could_not_look.** Every template key absent from the input (or present with an empty value)
  reads as `"COULD NOT LOOK"` in the dict/JSON returned by `read`, never `None`, empty string, `0`, pass or fail.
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
  (`design/RimMandrake/pipeline_joint_checks_census_2026-12-15.md`). A detached run ends by itself (`success (...)`,
  not a spend stop, not a machine restart) and reads `RESULT FORM: <n> fault(s)`. `detached_helper.finish` then writes
  the `form_repair` plan (with the whole fault list from `end_faults`) on the record and starts `<unit>-form` (family
  `result_form_repair`, so `./pipe off family:result_form_repair` stops every repair). The step
  (`result_form_repair.py run`) serializes overlapping claims with a non-blocking `flock` on `<record_path>.form.lock`
  and `CLAIM_S`. The step resumes the run's own session once with the fault list, the REPAIR command and the rule
  "form only", and a second step changes nothing. The resumed run (`form_repair_of` on its record) starts no
  continuation; when the resumed run's form is faulty again, one `FORM REPAIR` line on the Conductor's log says so and
  nothing is resumed. An OK form, a form NOT READ, a failed, killed or spend-stopped run and a run that a left-open
  continuation carries on are not resumed. A step that finds no transcript resumes nothing and says why on the record
  and the Conductor's line (`selftest_result_form_repair.py`, all cases; red on the code before the change: 19
  failures). Enforced by: `src/RimMandrake/rimflow/selftest_result_form_repair.py`
  (`src/RimMandrake/Utils/pipeline_tests.d/tests/rimflow.selftest_result_form_repair.py.json`).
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
- **quoted_could_not_look_in_free_text_is_not_a_failed_reading.** On the 13 reading-bearing keys
  (`NOT_READ_ALLOWED_KEYS`), `check` refuses `COULD NOT LOOK` only when a field value starts with those words
  (`CNL_LEAD_RX`). On those keys, a quoted tool output, test name, or field name containing `COULD NOT LOOK` inside a
  sentence stays green. (Real records: jobs `7c57c9dc`, `1928df96`, and `f72e86c7`.) `SUMMARY` still passes through
  `check_not_read_text`, which rejects `COULD NOT LOOK` anywhere in `SUMMARY`.
- **landed_sha_absent_from_origin_main_fails.** A `LANDED` sha that is not an ancestor of `origin/main` after a fetch
  (a commit that never landed, or no such commit in the clone) fails `check` with one line that names the sha and the
  repair: land the change with `./publish` and write the sha that `./publish` printed, or write `LANDED: none`.
- **landed_sha_ejected_on_origin_main_fails.** A later commit on `origin/main` can take a `LANDED` sha back. Such a
  commit is a tip-check eject with the trailer `Tip-check-ejects: <sha>`, or a `git revert` with `This reverts commit
  <sha>`. When no later commit takes that revert back again, `check` fails with one line that names the sha, the
  revert and the way back (`./publish --restore-ejected <revert sha>` for a tip-check eject; revert the revert,
  repair, publish). (Real record: worker rm-detached-bench-rimmandrake-the-nightly-selftest-sweep-n-1797247713 wrote
  `LANDED: 741694b0c1` after revert 902ff36df3 ejected it, 2026-12-14.)
- **restored_eject_reads_landed.** A revert that a later commit on `origin/main` reverts again (`This reverts commit
  <revert sha>`) or restores (`Publish-restores-ejection: <revert sha>`) no longer takes the sha back; the `LANDED`
  sha stays green. A chain of reverts is read to its end.
- **failed_fetch_reads_could_not_look.** When the fetch of origin fails, or git cannot read the clone, `check` prints
  `NOT READ LANDED <sha>: <plain cause>` and never `OK`; with no other fault the exit code is 3.
