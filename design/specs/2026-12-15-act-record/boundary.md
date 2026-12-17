# The act record of a headless role run, read at the run's end

Line: `RIMMANDRAKE_JOINT_CHECKS_CENSUS_GAPS_3_AND_4_NOTHING_READS` (gaps 3 and 4 of
`design/RimMandrake/pipeline_joint_checks_census_2026-12-15.md`). Before this page, no program read what the
Conductor's scheduled check wrote to the Conductor log. No program read what an Operations alarm run did with each
alarm that it was given. A run that reported nothing, or that left an alarm with no answer, read as `done`.

Code: `src/RimMandrake/rimflow/act_record.py` (`kind_for`, `prompt_lines`, `check_conductor`, `check_alarms`,
`launch_marks`, `read_log_since`, `check_run`); `src/RimMandrake/rimflow/role_launch.py` (`decide_roles` puts the form
in the launch message and `act_kind` on the launch act; `act_record_reading` and `act_record_alarm` in
`_supervise_one`; `resume_record` and `resume_due` carry `act_kind`, `log_at` and `seen`);
`src/RimMandrake/rimflow/dispatcher.py` (`execute` writes `act_kind` and `log_at` on the run record;
`conductor_log_path`; `role_obs` gives the path). Routes: `src/RimMandrake/rimflow/alarm_routes.json`
(`role:*:act_record`, `role:*:act_record_unread`, both `program`).
Role texts: `src/RimMandrake/rimflow/roles/conductor_cards/scheduled_check.md` (f) and (g);
`src/RimMandrake/rimflow/roles/operations.md` §Alarm runs.
Test: `src/RimMandrake/rimflow/selftest_act_record.py`.

Offline simulation: yes. The checks are pure functions of the run's final message, the alarm keys on its run
record and the bytes of the Conductor log appended after its launch. The selftest drives `decide_roles`,
`supervise_roles`, `resume_due` and `dispatcher.execute` with fake observers and temp files. No live game or model run
is needed to decide any promise below.

## Accepts

- The launch of the Conductor's scheduled check (role `Conductor`, a slot mode, a slot key; a run-now is not checked)
  and the launch of an Operations alarm run (mode `alarm`) carry `act_kind` on the launch act and the run record. The
  launch message ends with the exact form of the `ACT RECORD` block, with the run's unit name or its alarm keys, and
  says that a program reads it at the run's end.
- For a scheduled check, `dispatcher.execute` records the Conductor log's size at the launch (`log_at`). A resumed run
  carries the first launch's `log_at`, `act_kind` and `seen`.
- When a run with `act_kind` ends `done`, `role_launch` reads its record and writes one reading on the run record
  (`act_record`) and at the end of the run's `role_done` line (`ACT RECORD: <reading>`). The reading is one of:
  - `OK`;
  - `FAULT: <each fault>`, which raises `role:<role>:act_record` with a RAISE FIRST line in the Conductor log;
  - `UNREAD: <cause>`, which raises `role:<role>:act_record_unread` as a note.
- A scheduled check reads FAULT when its final message has no `ACT RECORD` block, or the block lacks one of the five
  parts with a state of READ, MISSING or UNMEASURED. It also reads FAULT when `decided` or `started` is empty or
  `needs_conductor` is not a number, or when no line appended to the Conductor log since `log_at` names the run's unit
  (or its first unit, for a resume). It also reads FAULT when the count of `NEEDS CONDUCTOR` lines that name its unit
  differs from `needs_conductor`, or when an item id in `started` is in none of those lines. A line counts as a
  `NEEDS CONDUCTOR` line only when the marker stands at its head: after the stamp (if any), with only separators and
  the run's unit (bare or in brackets) before it. A mention of the marker in the line's prose is not counted.
- An alarm run reads FAULT when it has no `ACT RECORD` block or an alarm given to it has no line. It also reads FAULT
  when a line names an alarm that the run was not given, when one alarm has two lines, or when `read`, `decided` or
  `started` is empty. It also reads FAULT when `decided` starts with none of FIXED, FILED, NOTED, NOT REAL or NOT WORTH
  THE TOUCH, when FIXED names neither a sha nor an item id (a fix by a ledger or control act, such as a fold or an
  ack, makes no commit and names the item it acted on), when FILED names no item id, or when NOT WORTH THE TOUCH names something started.
  The `@worse<n>` suffix of a key is the same alarm.

## Switch

None. The check refuses nothing, stops no run and starts no run. A run without `act_kind` (every other role and mode,
and every run recorded before this change) is not read.

## LIMITS

None added. The end check reads only the bytes appended to the Conductor log after `log_at` (one seek), so its cost
does not grow with the log.

## PROMISES

- **a_planted_empty_or_contradictory_scheduled_check_record_reads_fault.** Each planted case of the scheduled-check
  record reads FAULT: no block, an empty block, no log line naming the run, three `NEEDS CONDUCTOR` claimed against
  one, a `started` id absent from the run's log lines, a part left out, a coined state, an empty `decided`, and a
  non-number count. A complete record that agrees with its log lines reads OK.
- **a_planted_empty_or_contradictory_alarm_record_reads_fault.** Each planted case of the alarm-run record reads FAULT:
  no block, no alarm line, an alarm left out, an alarm not given, two lines for one alarm, FILED with no id, FIXED with
  neither a sha nor an item id, NOT WORTH THE TOUCH with an item started, a coined decision, and an empty `read`. One complete line per
  given alarm reads OK, and so does FIXED that names the item a fix with no commit acted on.
- **another_writers_lines_are_not_the_runs.** A `NEEDS CONDUCTOR` line of another writer in the same window is not
  counted. Lines that name a resumed run's first unit are counted as the run's own.
- **a_prose_mention_of_the_marker_is_not_a_marker_line.** A run's line that says "No NEEDS CONDUCTOR line" in its
  prose is not counted (measured 2026-12-17: the substring count raised a false `role:Conductor:act_record` alarm).
  Each head form the Conductor's runs write (`- <local stamp> <unit>: NEEDS CONDUCTOR:`, `<UTC stamp> — NEEDS
  CONDUCTOR [<unit>]`, `<local stamp> <unit> — NEEDS CONDUCTOR:`, and a line with no stamp) counts once beside a prose
  mention.
- **a_blind_log_reads_unread_never_ok.** A log that did not read at the launch, or that is shorter than its launch
  offset, reads UNREAD.
- **the_end_of_a_run_writes_the_reading_and_raises_a_fault.** `supervise_roles` writes `act_record` on a finished run
  with `act_kind` and puts the reading at the end of its `role_done` line. A FAULT raises `role:<role>:act_record`
  with `conductor_log` and `raise_first`. A run without `act_kind` gets no reading.
- **the_launch_says_the_check_will_run.** `decide_roles` gives an alarm run and a scheduled check `act_kind` and a launch
  message with the form, which names the alarm keys or the unit. `dispatcher.execute` writes `act_kind` and `log_at`
  on the run record, and `resume_due` carries them through a resume.
