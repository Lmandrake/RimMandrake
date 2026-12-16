# Whole waste read: time_budget.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 172.
Read all 66 lines (4,375 bytes) at origin/main `431925a77f33bd0f8291e7ba0bacb40c9f848600` on
2026-12-16, by detached waste worker w11 on the Work Desktop (macOS). Source SHA256:
`ed09af50a7f29cf0242281de2832818995f1e9f1077f42827633c70cb8c1cba2`.

## Before the read

No reads/ report for this file existed (the adjacent `time_budget_lint.py` report covers the lint, not this
module). The newest clean record was `infrastructure/state/code_review/OUTSIDE_REVIEWER.jsonl:4175`,
2026-12-11T04:59:56Z (UTC), which is 2026-12-10 in America/Los_Angeles and so before the rule date; the
read was owed. The source matched that record's sha256. Newest source commit: `f268587894`.

## What the file is

A data-only module: one constant `FACTOR`, a dict `CLASSES` of seven budget classes (seconds, longest
measured run, danger, evidence, record text), and seven `*_S` aliases read from `CLASSES`. No functions, no
I/O, no imports.

## Recurring callers

Queue timer chain: `rm-clone-return.timer` → `rm-clone-return.service` → `detached_helper.py`
(line 3548 imports it for two `timeout=time_budget.CALL_S` git calls) → this module. Repo-wide, 141 Python
files name `time_budget`; alias readers by grep: `CALL_S` 97 files, `PUBLISH_S` 10, `JUDGE_S` 8,
`BRIDGE_CALL_S` 6, `RIMFLOW_S` 5, `LAUNCH_S` 4, `DEPLOY_S` 1. `CLASSES` and `FACTOR` are read by
`time_budget_lint.py` (the `./publish` door check), `selftest_time_budget_lint.py`,
`selftest_rimbridge_call_limit.py` and `selftest_filing_gate.py`.

## Findings

None significant, on any of the five kinds:

- **Wasteful work.** The only work is building one 7-entry dict at import. Measured: `python3 -X importtime`
  0.0021 s for the first import (cold, includes bytecode load); 63.5 µs per re-execution (best of 5 × 200
  `importlib.reload`). Python caches the module, so each caller process pays this once. Not worth a touch.
- **Growth with no bound.** None: fixed literal data, nothing appended.
- **Dead code.** None: every alias has at least one reader (counts above); every class field is read by
  `time_budget_lint.py` (`s`, `longest_s`, `danger`) or is human provenance (`evidence`, `record`).
- **Two deciders of one fact.** None: the seven `*_S` aliases are derived from `CLASSES`, not separate
  numbers.
- **A requirement that is gone.** None found. Polish, not changed: the `publish` record says each door check
  "then had a deadline of 180 s"; whether that deadline still exists was NOT READ, and the text is dated
  provenance, not a decider.

Fixed: none. Listed: none.

## Tests

`python3 src/RimMandrake/Utils/selftest_time_budget_lint.py`: rc=0, `RESULT: PASS` (before; no change made,
so no after run).

## NOT READ

Whether each class's `longest_s` is still the longest real run today (that is a measurement of the callers'
work, not of this file; the Mac has no systemd or journal to read it here: COULD NOT LOOK). The 141 caller
files themselves.
