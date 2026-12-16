# Whole waste read: acceptance/list_shape_mutants.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 285.
Read all 146 lines (9,938 bytes) at origin/main `33418d635dab57104aa024f04ccda7624bcfdae9` on 2026-12-16, by detached waste worker w7 on the
Work Desktop (macOS). Source SHA256: `14318888c24714cecda6563bf302608125216b6d9667face647a720168f6ec4d`.
No code changed.

## Before the read

The file existed at origin/main; its newest commit was `3ae4480847` (outside-review anchor repair).
The newest clean record was `infrastructure/state/code_review/BENCH.jsonl:5629`, 2026-11-28, before the rule date.
The file carries a later flag, `infrastructure/state/code_review/flags/OUTSIDE_REVIEWER.jsonl:45` (2026-12-06,
same sha256 as read); a flag alone does not settle this read, and this read does not clear it.
No report under `reads/` covered this file; the `selftest_list_shape.py` report (position 196) only ran it.

## Callers

None recurring. queue.json: `timer_chain: []`. A repo-wide search for `list_shape_mutants` under `src/` and
`infrastructure/*/` finds only its `pipeline_files` glob record; no `pipeline_tests.d/tests/` record runs it, so
`./publish` does not run it, and no import, timer, service or script references it. Its one caller is a person
or agent running the documented command by hand.

## Measurements

- One control or mutant step runs `selftest_list_shape.py` (12 s, rc 0, ALL PASS, measured here) and
  `acceptance/step4_shape_accept.py` (under 1 s, `PASS 12/12`). A full pass is 1 control + up to 35 mutants,
  each two subprocesses; position 196 measured the whole run at 8 min 6 s.
- Anchor count against current origin/main, by loading `MUTANTS` and counting each anchor in its target:
  25 of 35 anchors match once; 10 match zero times (9 in `list_dispatch.py`: "a large Shape run counts as a Work
  run", "a dead Shape run is launched again", "a route is ignored", "a route beside a failing check is ignored",
  "a due item never leaves a refused or heavy adoption", "a LEFT OPEN note on an unshaped item buys no next run",
  "a passed wait holds a due item", "a passed wait launches Work", "a stop says a check None fails"; 1 in
  `roles/list_shape.md`: "the brief loses the fooled_by question"). A NOT APPLIED mutant starts no subprocess, so
  the rot costs no compute.

## Findings

- **A requirement that is gone (anchor rot), listed, not fixed.** The 10 absent anchors make the documented
  command exit 1 (`25 of 35 mutants caught`) with the selftest and the shape lane unchanged: the instrument reads
  red on correct code, and 10 planted faults are no longer tested. Not significant under §Waste and rot (no
  timer, landing, launch or loop path), and re-anchoring 10 mutants changes what the check reads, so it is not a
  small fix for this read. Third occurrence of this drift (`bbc412458d`, `4b61411e45`, `3ae4480847`).
- **Polish.** `run()`'s filter `startswith("FAIL ") or startswith("FAIL  ")`: the second test is implied by
  the first (count: 1 redundant clause). Not fixed.
- Wasteful work: none. Each mutant runs both scripts once; the acceptance script's result is display-only but
  costs under 1 s per mutant.
- Growth with no bound: none. Files are restored per mutant and in `finally`, and the restore is proven by sha256;
  `__pycache__` is removed once and `PYTHONDONTWRITEBYTECODE=1` stops new caches.
- Dead code, two deciders of one fact: none found.

## Tests before and after

No change, so one reading: `selftest_list_shape.py` ALL PASS rc 0; `step4_shape_accept.py` PASS 12/12 rc 0.
The full mutant run was not repeated here (position 196 ran it on this source: control green, 25 of 35, rc 1).

## NOT READ

`list_shape.py`, `list_dispatch.py`, `model.py`, `cli.py` and `roles/list_shape.md` (only anchor counts were
taken). Whether the 10 rotted mutants' faults are still caught by the selftest after re-anchoring: not measured.
The in-place mutation's effect on another process reading the same clone during a run: not measured.
