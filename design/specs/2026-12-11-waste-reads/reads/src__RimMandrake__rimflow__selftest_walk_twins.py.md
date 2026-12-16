# Whole waste read: selftest_walk_twins.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 283.
Read all 212 lines (10,119 bytes) at origin/main `20d0a666137bf3390a95dc716fc6471e8d08e46a` on
2026-12-16 by detached waste worker w5 on the Work Desktop (macOS). Source SHA256:
`7d5805ab5b45b7512e39c24fb7227d46c759ed68b4c44eb0e2aa24c3ddd7abe5`.

## Before the read

The newest clean record was `infrastructure/state/code_review/OUTSIDE_REVIEWER.jsonl:4189`,
2026-12-11T05:21:56Z (2026-12-10 PST), which is before the rule date, so this read was still owed. No reads/ report covered
this file. The neighbouring report `src__RimMandrake__Utils__walk_twins.py.md` covers the module under test, not
this selftest. The source's newest commit is `69f6c5ab64` (2026-12-10).

## Recurring caller

There is no timer chain: queue.json gives this file `timer_chain: []`. It runs only through `run_selftests.py`. Its pipeline
test entry (`src/RimMandrake/Utils/pipeline_tests.d/tests/rimflow.selftest_walk_twins.py.json`) declares one input,
`design/specs/2026-11-24-walk-save-start-twin/boundary.md`. `run_selftests.py` also selects a test when the test's
imports change (AST import scan). Those imports are `walk_twins`, `modcheck.reviewmap` and
`selftest_wrong_check_fixed_in_sitting` (which in turn imports `maturation`). So the file runs on a landing path, at
`./publish` and in the tests that a change touches, and never on a timer or loop path.

## Measurements

- Whole run: 42 of 42 ok, rc 0. A cold first run took 4.08 s wall, 0.09 s user. Three warm runs took 0.42, 0.44 and 0.58 s.
  The declared budget is `"seconds": 1`.
- The longest of the 14 tests took 0.050 s (`t_the_exit_refuses_it`). The 14 together took 0.21 s in process.
- Importing the fixture module `selftest_wrong_check_fixed_in_sitting` took 0.244 s cumulative (`-X importtime`),
  most of it `maturation` (0.161 s). That import is needed: the file calls `M.read_ingame_exit` and `M.ingame_brief_text`.
- Disk: every save is written under `S.TMP` (`own_dir_for_run`, removed at exit). After 4 runs, 0
  `selftest_wrong_check_*` directories were left in `$TMPDIR`.

## Findings

No finding met the method's bar. Each category, with its count or measurement:

- **Wasteful work: none.** In-process work is 0.21 s. The cold-run 4.08 s is interpreter and disk cache warm-up on the
  loaded Mac, not this file's work: user CPU was 0.09 s and warm runs took 0.42–0.58 s.
- **Growth with no bound: none.** The file writes 0 bytes outside the per-run temp root, and that root is removed at exit (measured above).
- **Dead code: none.** All 14 `t_` functions are in the `main()` list, and every helper (`rws`, `put_save`, `run`, `FakeB`,
  `keep`, `exit_of`, `says_tuned_repair`) is called. Each constant (`OLD`, `AFTER`, `START`, `ACT`, `TUNED`, `FALSE_MARKS`) is used.
- **Two deciders of one fact: none.** The file decides nothing: it asks `walk_twins`, `reviewmap.save_keeper` and
  `maturation.read_ingame_exit`.
- **A requirement that is gone: none.** The boundary page `design/specs/2026-11-24-walk-save-start-twin/boundary.md`
  exists, and the tuned-save cases follow the 2026-12-10 commits `d2b5208125` and `69f6c5ab64`.
- **Polish (listed, not fixed).** `t_a_save_that_cannot_be_read_is_said` and `t_could_not_look_exits_two` both probe
  `S.TMP/absent.rws`. The two tests overlap on one path but check different outputs (`save_why` text, `check` exit code).
  This costs under 0.02 s and is not worth the touch.

## Tests before and after

`python3 src/RimMandrake/rimflow/selftest_walk_twins.py` gave 42 of 42 ok (rc 0). The code did not change, so there is no after run.

## NOT READ

- The modules under test (`walk_twins.py`, `modcheck/reviewmap.py`, `maturation.py`) were read only where this file calls them.
- How often landings select this test was not measured. Linux timing on the bench was COULD NOT LOOK from this Mac.
