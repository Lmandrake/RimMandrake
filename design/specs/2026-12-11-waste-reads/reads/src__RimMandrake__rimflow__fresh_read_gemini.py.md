# Whole waste read: fresh_read_gemini.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 88.
Read all 320 lines (18,622 bytes) at origin/main `86df0558092db78dadbb93205bab1d4d0b176112` on
2026-12-16 by detached waste worker w1 on the Work Desktop. Source SHA256 before the repair:
`cbf652759feb70df6094e8a79a2c3fb61a81878e7ddb72dec34fbb6d51ab6ac6`; after:
`ec56c6b6f51e575b8259d49e81848c5c73bc65cd1804a8b4774088acfd23fb2a` (319 lines).

## Before the read

The newest clean record was `infrastructure/state/code_review/OUTSIDE_REVIEWER.jsonl:3957`, 2026-12-09.
The flag at `infrastructure/state/code_review/flags/UNSEATED.jsonl:18` (2026-12-09) remains debt;
this historical waste read neither clears that flag nor declares the component CLEAN. No reads/ report
for this file existed. The source's newest commit was `82eabe572c` (2026-12-14).

## Callers

- The queue's static timer chain is `rm-clone-return.timer` (hourly, SteveDesktop) -> `rm-clone-return.service`
  -> `detached_helper.py return --all` -> `fresh_read_beside.py` -> this module. `fresh_read_beside.py` imports this
  module only inside `read_gemini` (line 691) and the Gemini repair (line 837), so the hourly timer's run
  loads it only if it reaches a Gemini read. Whether it does was not measured (no systemd here).
- The recurring callers are launches and landings: `fresh_reader.py read` (line 356), `fresh_read_claude.py`
  (imports `verdict_of` and `contract_lines`), and the tweak and fast-add paths through `fresh_read_beside`'s
  sealed read and repair. Each read makes one agy call (local) or one ssh call; each repair makes one agy or ssh
  call, plus `git apply --numstat` twice, one `git apply`, at most one `git status` and one `git apply --3way`,
  and one `./publish` on the patch-back path. Counted in the source.

## Findings

- **Dead import and dead constant, dead, fixed.** `import shutil` and `MARKS = (...)` had no reader. An AST
  scan of the module found zero loads of either name. A repo search found no `G.MARKS` or `gemini.MARKS`;
  each other `MARKS` in the repo belongs to another module. `MARKS` lost its last reader when `9df214e5ec`
  replaced `split_remote`'s marker search with anchored regexes. Both lines are deleted.
  `test_every_import_and_module_constant_of_the_gemini_reader_is_read` failed on the old code with
  `['shutil', 'MARKS'] != []` and passes on the repair.
- **One list written out twice, polish, fixed with the touch.** The seven caller run and session variables
  that a repair drops (`RM_ROLE_UNIT` ... `CODEX_THREAD_ID`) were written out in full in both `land_patch`
  and `repair_with_gemini`: 2 copies. They are now one module constant, `CALLER_VARS`, read by both
  functions. `test_the_caller_variables_a_repair_drops_are_listed_once` failed with `2 != 1` and passes now.
  `fresh_read_beside.py:617` keeps its own list for the Codex resume, and that list omits `CODEX_THREAD_ID`
  on purpose because it sets that variable. This read does not count that list as a duplicate decider.
- **Two `git apply --numstat` calls per landing, listed, not changed.** `patch_paths` runs
  `--numstat` forward and reverse (2 subprocess starts) so that it gets both the old and the new path of a
  rename. Measured in a scratch repo with one rename, one delete and one add:
  forward printed `w y z`, reverse printed `x y w`. Only the reverse run names the rename source `x`.
  One call cannot answer, so this is not waste. The cost is one extra start for each Gemini patch-back landing.

No wasted-work finding was found on a loop or timer path. No store is read or appended here, so this file
has no growth-with-no-bound finding. No stale-requirement finding met the evidence bar.

## Tests before and after

- `python3 src/RimMandrake/Utils/selftest_fresh_reader_gemini_route.py`: before, 44 tests OK (28.0 s);
  after, 46 tests OK (25.6 s), the 2 new `NoDeadCode` tests included.
- `python3 src/RimMandrake/Utils/selftest_reviewer_not_author.py`: ALL PASS (8), before and after.
- Import cost, `python3 -X importtime -c "import fresh_read_gemini"`: 62,185 us cumulative, 972 us self
  (before the repair; nearly all of the cost is in the imports of `fresh_read_beside` and `judge_beside`).

## NOT READ

- Whether `rm-clone-return.timer` ever reaches a Gemini read: COULD NOT LOOK. The timer runs on SteveDesktop
  under systemd; this read ran on macOS.
- The live agy and ssh calls and their wall time were not exercised. No model was launched.
- `agy_transport.py`, `fresh_read_beside.py` and `judge_beside.py` were not read whole; each has its own queue entry.
