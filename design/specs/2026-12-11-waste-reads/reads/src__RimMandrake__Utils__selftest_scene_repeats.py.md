# Whole waste read: selftest_scene_repeats.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 263.
Read all 226 lines (12,878 bytes) at origin/main `fd90477bd0be926913173a3700ccfc29075ee3af` on
2026-12-16 by detached waste worker w9 on the Work Desktop. Source SHA256:
`e0e50dbc5fbd8d00003e50dea40c3cdee8f020acb290fd5d02523f9af62b301c`; newest source commit
`5496bb2cc5a9370025fee6ec7348d1a5ea9b50ef`.

## Before the read

The file exists on origin/main. The newest clean record is `infrastructure/state/code_review/OUTSIDE_REVIEWER.jsonl:1407`,
dated 2026-12-05, before the 2026-12-11 rule date, so this read was still owed. No flag in
`infrastructure/state/code_review/flags/` names this file. The read of its subject module
(`reads/src__RimMandrake__Utils__scene_repeats.py.md`, position 237) states that it did not audit this selftest.

## Recurring caller

None on a timer. The queue records an empty timer chain. The only references are its own pipeline-test records
(`pipeline_tests.d/tests/Utils.selftest_scene_repeats.py.json`, declared inputs `scene_repeats.py`, `scene_stations.py`,
`rimflow/scene_verdicts.py` and `design/specs/2026-11-23-bridge-v2/boundary.md`, declared 0.2 s) and
`pipeline_tests.d/pipeline_files/Utils.selftest_scene_repeats.py.json`. The test therefore runs on the landing path
(`./publish`) only when a change touches one of those declared inputs. That path is the only one where a finding could be significant.

## Findings

- **Wasteful work: none significant.** The test is pure: no game, no files, no subprocess, no sleep.
  Measured here, in-process: import 0.016 s; the eight checks took 0.00003 s to 0.0012 s each (slowest:
  `copies_side_by_side_are_one_cluster_that_keeps_its_distance`, six station allocations on an 80×80 stage).
  Three whole-process runs took 0.34, 0.23 and 1.05 s wall clock (0.02 s user each); the wall time is interpreter
  start, not the test. The declared 0.2 s is close to that.
- **Growth with no bound: none.** Every object is local to one check; nothing is written to disk.
- **Dead code: polish only.** In `each_stamp_is_a_fresh_launch_of_one_plan`, the loop
  `for l, out in ((a, "o"), (b, "o"), (r, "o"))` never reads `out` (1 unused name, 3 unused string literals).
  The loop is still needed for `l`. Listed as polish, not fixed: it is not on a timer path and costs nothing measurable.
  All eight checks are listed in `CHECKS` and run; `refused` and `block` each have several callers.
- **Two deciders of one fact: none.** The test decides nothing; it reads the real allocator (`scene_stations.py`) and
  the real verdict ledger (`scene_verdicts.py`) instead of copying their rules.
- **A requirement that is gone: none found.** The cited item, the page's `## STAMP AGAIN` section
  (`design/specs/2026-11-23-bridge-v2/boundary.md:493`) and the planted-fault record
  `design/specs/2026-11-23-bridge-v2/live/stamp_again/plants.txt` all still exist.

## Tests

`python3 src/RimMandrake/Utils/selftest_scene_repeats.py` printed `8 checks passed`, rc 0, three times. No code
changed, so no after run and no fresh read is owed.

## NOT READ

The four planted faults in the docstring were not re-planted. Whether each one still turns this test red was not
measured in this read. `plants.txt` was checked only for existence. No live game was used, and none is needed for this file.
