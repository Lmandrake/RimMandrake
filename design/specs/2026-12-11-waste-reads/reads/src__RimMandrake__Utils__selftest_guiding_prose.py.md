# Whole waste read: selftest_guiding_prose.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 204.
Read all 685 lines (42,076 bytes) at origin/main `69a0b05839243a019b3ded2e500c5c0fbef44d69` on 2026-12-16,
by detached waste worker w4 on the Work Desktop (macOS). Source SHA256 before the repair:
`79558f94323d7d73a4c33793ca6923197728fe0fdd04f536ee3f33f0f1ac2c57`; after the repair (690 lines):
`9f841dbdf8bcb4661a74c41f3e1e864e58f9b3f04261d47120c916b4200280ad`.
The queue recorded 610 lines and 38,056 bytes; the file grew after the queue snapshot (waste read 29, commit `589329b055`, added two tests).

## Before the read

The queue entry's older evidence is the flag `infrastructure/state/code_review/flags/OUTSIDE_REVIEWER.jsonl:1`
(2026-12-01). No clean code_review record for this path and no `reads/` report for it is dated after 2026-12-11,
so the read was still owed. This read does not clear the flag and does not declare the file CLEAN.

## Callers

- The queue's `timer_chain` is empty: no checked-in timer reaches this file.
- It runs at `./publish` as a pipeline test (`src/RimMandrake/Utils/pipeline_tests.d/tests/Utils.selftest_guiding_prose.py.json`)
  when a landing touches one of its declared inputs (`guiding_prose*`, `publish.py`, `detached_helper.py`,
  `rule_doc_lint.py`, `LEXICON.md`). That is a landing path, so a finding here is significant only in its per-landing cost.
- It is named in `selftest_publish_red_case_names.py` and in three `time_budgets.json` keys. No module imports it.

## Findings

- **Temp folders left behind on every run, growth with no bound, fixed.** Each run made three folders with
  `tempfile.mkdtemp` (`gprose_world_*`, `rm-selftest-gprose-*`, `gp-tree-*`) and never removed them. The Mac temp dir
  held 15 such folders before a baseline run and 18 after it: 3 per run, 36 KB in the newest set (`du -sk`: 4 + 32 + 0).
  On a landing machine every qualifying `./publish` adds three more. Repair: the three folders are removed at process exit
  (`atexit` + `shutil.rmtree`). The ledger, run records and recorded rows that the tests read stay in the same folders
  for the whole run, so no case reads anything different. Acceptance probe (`probe.sh`, run with its own empty `TMPDIR`):
  on the old code `leftover_dirs=3`, probe exit 1; on the new code `leftover_dirs=0`, probe exit 0.
- **Dead store, polish, fixed.** `t_a_publish_with_faults_still_lands` set `n = len(G.rows())` and never read `n`
  (one extra full read of the run rows per run). Removed.
- **Redundant import, polish, fixed.** `t_an_item_exists_only_when_filed` re-imported `tempfile` that the module already imports. Removed.
- **Declared seconds far below the measured run, listed.** The pipeline test record declares `"seconds": 8`; the whole
  file ran 38.5 s (before) and 41.2 s (after) wall on this Mac. Per-test timing: `t_the_recheck_sees_a_dead_check` 21.1 s,
  `t_a_publish_with_faults_still_lands` 16.7 s, `t_a_broken_check_stops_nothing` 7.3 s; the other 22 tests total under 2.1 s.
  The three slow tests start real `publish.py` and recheck child processes, which their promises require. The declared
  figure is used for scheduling the publish gate, so changing it changes what a check reads: not changed here. The Windows/WSL
  run time was not measured, so whether 8 s is wrong there is COULD NOT LOOK.

No duplicate decider, retired requirement or other dead code met the evidence bar.

## Tests

- Before (unchanged origin/main): `python3 src/RimMandrake/Utils/selftest_guiding_prose.py` rc 0, `PASS: 0 failure(s)`, 158 `ok` lines, 38.5 s.
- After: rc 0, `PASS: 0 failure(s)`, 158 `ok` lines, 41.2 s (inside run-to-run noise of a loaded machine).
- The acceptance probe failed on the old file and passed on the new file, as above.

## NOT READ

- The modules under test (`guiding_prose.py`, `publish.py`, `detached_helper.py`, `rule_doc_lint.py`) were not re-read;
  `guiding_prose.py` has its own report (position 29).
- How often the test runs at `./publish` per day was not measured, so daily leaked bytes are not claimed.
- Run time on the Linux landing machines: COULD NOT LOOK from this Mac.
