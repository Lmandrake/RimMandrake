# Whole waste read: selftest_scene_library.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 190.
Read all 1,894 lines (107,733 bytes) at origin/main `f517287f5db655e784d440aaccc2d2f9d24105b4` on
2026-12-16, on the Work Desktop (macOS), by detached waste worker w2. Source SHA256 before:
`fc34cd457342adb1f0099c543b0c963234428b677d0319e59226297e85fde3d0`; after the repair (1,911 lines):
`dfdef5bd8e8718f09c290bd462410e92e15b4c1bdafc71575b7c62dfcb2d78c3`.

## Before the read

The queue entry cites the flag at `infrastructure/state/code_review/flags/BENCH.jsonl:109` (2026-11-28); the
newest record on the file is the flag at line 394 (2026-12-05). No `reads/` report and no clean record dated after
2026-12-11 covered this file. This read does not clear the flag.

## Callers

No timer chain (queue.json: `timer_chain: []`). Recurring callers, each a landing or loop path:
- `./publish` runs it when a `scene*` input changes (`pipeline_tests.d/tests/Utils.selftest_scene_library.py.json`).
- `scene_library_mutants.py` runs a copy of it once clean and once per plant: 49 runs (48 plants), 8 at a time;
  its own record gives 127 s median at the door.
- `selftest_game_watcher.py` and `selftest_stage_check.py` import it for helpers (`world`, `refused`,
  `t_a_humanlike_cast_is_the_fixed_cast`).

Measured whole run on the Work Desktop: 18.4 s wall, 3.3 s user, 245 MB max RSS (`/usr/bin/time -l`). In-process
per-test timing (94 tests, 11.4 s summed) put four tests over 1.7 s:
`test_row_scenes_hand_their_rows_to_the_judge` 2.2 s, `t_a_thing_may_be_staged_unowned` 2.1 s,
`t_wsl_reaches_the_bridge_through_a_relay` 1.8 s, `test_accept_refuses_a_dirty_tree_and_an_older_layer` 1.8 s.

## Findings

- **The repo-wide row lint read every tracked Python file, wasteful, fixed.** `test_row_scenes_hand_their_rows_to_the_judge`
  listed all tracked non-selftest `.py` files (4,384 files, 66,357,114 bytes) and opened and decoded each one to find
  80 that name `judge` and print rows. Its own first filter needs the word `judge`. One `git grep -l -F judge` (0.36–0.48 s)
  now lists the 1,056 files (34,846,176 bytes) that can match. The 80 candidate files and the lint's answer are the same
  before and after (checked on this tree). Measured lint time over three runs: 2.54/2.89/3.03 s before,
  1.67/2.25/2.08 s after. The cost is paid on every `./publish` that selects this test and on each of the
  mutant harness's 49 runs. New test `t_the_row_lint_reads_only_files_that_name_the_judge`: with the old listing
  it FAILS (`the lint would read ['s/judged.py', 's/plain.py']`); with the new listing it PASSES.
- **Dead duplicate constant, polish, fixed.** `STAGE_SAVE = "RM_Stage_quicktest"` (old line 1148) was overwritten at
  module load by `STAGE_SAVE = "RM_Stage_ArchSmall_settlement"` (old line 1351) before any test ran, so
  `_station_worlds` always used the second value. `grep -rn STAGE_SAVE` finds no other reader. The dead first
  assignment is deleted. Behaviour is unchanged.
- **`t_a_thing_may_be_staged_unowned`, listed, not fixed.** 1.9 s of its 2.0 s is `game_defs.read_ours`, which parses
  3,082 repo XML def files (cProfile) through `scene_names._refuse_cut`. This test reaches that cost through the library
  under test. A fix belongs in `game_defs.py`/`scene_names.py` and would change what the check reads, so this read
  leaves it as it is.
- **`test_accept_refuses_a_dirty_tree_and_an_older_layer`, listed.** It makes 65 `git` subprocess starts (4.0 of
  4.2 s under cProfile). Most of them are `scene.check_accept`'s own `git status`/`ls-files` reads, which the test
  exists to exercise. No local fix that keeps the check's reads.
- **`t_wsl_reaches_the_bridge_through_a_relay`, listed.** It runs `selftest_bridge_relay.py`'s whole platform test set
  in-process (1.5 s in `select`), and `./publish` also runs that file as its own test
  (`Utils.selftest_bridge_relay.py.json`, inputs `scene_world.py`, `judge_beside.py`, `scene_core.py`). The two runs
  overlap only when a landing touches both input sets. The work done twice is not measured per landing. Removing the
  call would change what this test's mutants can see, so it stays.
- The `seconds: 0.5` in `Utils.selftest_scene_library.py.json` differs from the 18.4 s measured here. Listed only.

- **A FAIL line that ./publish cannot compare, polish, fixed.** `test_open_refuses_owner_hold_under_an_inherited_take`
  printed its whole lock-query dict (pid, temp path, clock). On the Mac the whole-tree publish refused this landing:
  it read the shared macOS red as `new in this change`, because `red_signature` keys the full line. The message now
  prints only state, code and mine. The two macOS runs printed the same line. Lesson filed.
  The new line still differs from origin/main's old dict line, so this one landing could not be compared either.
  It landed with `RM_PUBLISH_SKIP_PIPELINE_CHECKS` set to that evidence (commit trailer `Door-skipped`). Tree checks ran.
  The selftest was run by hand on the change: 22/22 and 72/73, with only this pre-existing macOS red.

No unbounded growth: `_tree` fixtures go under one run-owned dir (`selftest_own_dirs.own_dir_for_run`). No duplicate
decider, and no retired requirement was found that a quoted retirement line proves.

## Tests before and after

`python3 src/RimMandrake/Utils/selftest_scene_library.py` before: 22 of 22 ticket checks, 71 of 72 others; after: 22 of 22,
72 of 73. The one red both times is `test_open_refuses_owner_hold_under_an_inherited_take` (`wrong lock setup`:
`holder process pid … gone`, `state HIS_HOLD`). It is pre-existing on unchanged origin/main on macOS. The cause is a
holder start time that reads `None` with no `/proc` (outside_reviewer_log notes the same fault). It is not caused by this change.
`python3 src/RimMandrake/Utils/selftest_game_watcher.py` (an importer): 12 checks passed after.

## NOT READ

`scene_library_mutants.py` was not run on the Mac (it is pre-existing red here, outside_reviewer_log 1818). Its 49-run
saving is computed from the per-run measurement, not measured. The Windows/WSL timings are COULD NOT LOOK from this
machine. The pages under `scene_contracts/` and the library modules were read only where a test reached them.
