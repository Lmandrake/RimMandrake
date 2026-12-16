# Whole waste read: set_down_judge.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 125.
Read all 208 lines (10,934 bytes) at origin/main `8dba90f29ed02006bab6c690122e6c7fa6dda6e7` on 2026-12-16
by detached waste worker w9 on the Work Desktop. Source SHA256 before the read:
`732b984365c1e688e5aa5f22466d6b661e386a41717f0c69e40bf6b984b790da`.

## Before the read

The file existed on origin/main; its newest commit was `60174be71d`. The only older review record is the flag at
`infrastructure/state/code_review/flags/BENCH.jsonl:547` (2026-12-07). No clean record or reads/ report for
this path is dated after 2026-12-11, so the read was owed. This historical waste read does not clear the flag
or declare the component CLEAN.

## Recurring caller

The queue's static timer chain: `rm-clone-return.timer` → `rm-clone-return.service` → `detached_helper.py` →
`cli.py` → this module. The live caller is `cli.py::_set_down_judge`, which passes `door_judge` to
`filing_gate` as `judge_fn`. The judge runs only when a helper run files a set-down through `rimflow file`, and
`wanted()` is on. That is one model call per set-down filing, not one per timer firing. `binding()` runs once per
filing through `cli.py::_set_down_binds`.

## Findings

- **Dead code, fixed.** `earlier_refusals(unit, state_dir, iid)` was a one-line wrapper over
  `filing_gate.refusals_of`. `git grep -n earlier_refusals` found 1 caller in code, `selftest_filing_gate.py:1150`.
  The door itself calls `refusals_of` directly (`filing_gate.py:435`). The function, and its two body lines, are
  deleted. The test now calls `FG.refusals_of`, the same thing the door reads, and still passes
  (`the earlier refusals of this unit and id`). The rule census row
  `design/RimMandrake/rule_enforcement_census_2026-12-14/misc.md` misc-255 named the wrapper as the enforcing
  code; it now names `filing_gate.py::refusals_of`. The calibration hash covers only
  `judge_argv,ask_model,digest,build_prompt,parse,judge` (`design/specs/2026-12-07-keep-judge-authority/boundary.md`).
  `refusal_contract.status('set_down_judge')` read CALIBRATED before and after the edit.
- **Wasteful work: none significant, measured.** `digest` reads the transcript once through
  `harness_transcript.entries` and joins it once. On the largest local Claude transcript (51.7 MB, 883 entries),
  `digest` took 0.07 s and produced 79,766 characters. The whole process took 0.21 s wall time with a 32.7 MB
  maximum resident set (`/usr/bin/time -l`). `build_prompt` reads the 1 brief file once per call. `ask_model`
  starts 1 subprocess per judgment. `judge_argv` reads the role store once per call.
- **Growth with no bound: none in this file.** This module appends to no file. The per-unit record
  `<state>/set_down_judge/<unit>.jsonl` belongs to `filing_gate.py` and is covered in that file's report.
- **Two deciders of one fact: none found.** `transcript_of_this_run` delegates to `harness_transcript.find`, and
  `wanted` delegates harness detection to `harness_transcript.harness_of`.
- **A requirement that is gone: none found.** The module docstring's history and the agy reader (`4aed93d7de`)
  serve live harnesses.
- **Polish.** `ask_model` passes `stdin=None` beside `input=`, which is the default and does nothing. `judge()`
  has a fallback for a missing transcript that `door_judge` already covers, but `judge` is also called directly by
  the calibration and the tests, so the fallback stays. No change was made for either.

## Tests

`python3 src/RimMandrake/rimflow/selftest_filing_gate.py`: before the edit, 320 PASS and 3 FAIL. After the edit,
320 PASS and the same 3 FAIL. The 3 FAILs are pre-existing on unchanged origin/main and do not touch this module:
`facts carries the live role run with the detached ones`, and the two `through cli.py` inherited-unit cases (exit 6
from the words gate). A dead-code deletion has no fail-before test; the evidence is the empty `git grep`.

## NOT READ

The live timer firings and the count of set-downs filed per day: COULD NOT LOOK on macOS (no systemd here). A real
model call was not made. `harness_transcript.py`, `filing_gate.py` and `cli.py` were read only where this module calls them.
