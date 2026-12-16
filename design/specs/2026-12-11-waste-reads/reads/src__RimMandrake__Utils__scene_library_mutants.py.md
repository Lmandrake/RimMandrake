# Whole waste read: scene_library_mutants.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 257.
Read all 141 lines (13,551 bytes) at origin/main `fcc275f03242312b3515f7d6f4c5c45cae688625` on
2026-12-16 between 10:40 and 10:56 AM PST, by detached waste worker w11 on the Work Desktop (macOS, 16 cores).
Source SHA256: `8d1d171a9472f8b4ed80a91740cd7f976f4cd17ef1664b5b9256b19429b7b145`.

## Before the read

The source matched origin/main; its newest commit is `032ba02020bb857ece34f62777d2ec42eb0802d4`. The newest
clean record is `infrastructure/state/code_review/OUTSIDE_REVIEWER.jsonl:1429` (2026-12-05, same SHA256),
dated before the rule date, so this read was still owed. No `reads/` report named this file.

## Recurring caller

The file is a mutation harness for `selftest_scene_library.py`: a clean copy, then 48 plants, each on a copy of
`scene*.py`, 8 at a time. Its row `src/RimMandrake/Utils/pipeline_tests.d/tests/Utils.scene_library_mutants.py.json`
is a `background` row (`publish.py:2338`): `./publish` selects it only when the harness or its row changes, and
`door_reads_refresh.py run` (timer `rm-door-reads-refresh.timer`, every 5 minutes, SteveDesktop ops deploy) runs it
once per new tip whose pass reaches it. So the cost counts on a timer path, once per refreshed tip, not every firing.
No module imports it.

## Measured findings

- **Each plant runs the whole selftest, wasteful, listed (not fixed).** `one()` (line 112) runs all 95 checks of
  `selftest_scene_library.py` for each plant, but the verdict needs only whether the named test (`plant[4]`) is
  red: a red elsewhere gives WRONG TEST, which already fails the harness. Measured on this Mac: a whole selftest
  copy takes 20.7 s; the harness's 48 plants took 304.9 s wall at 8 workers (all 48 RED). Running each plant's
  named test alone sums to 60.2 s of test time over the 48 plants (33 distinct named tests take 20.2 s together,
  measured one process each in `s.run([fn])`, all 33 green on the clean copy), against about 48 x 20 s = 990 s of
  test time now: about a sixteenth of the work per refresh pass. Not fixed: the fix changes what the check reads
  (a plant that turns only another test red would read GREEN instead of WRONG TEST; the harness still exits 1),
  so by the worker brief it is not a small fix. Smallest change seen: give
  `selftest_scene_library.py` a `--only <name>` entry and have `one()` call it, keeping a whole clean run;
  the owner of the harness decides whether WRONG TEST detection may be dropped.
- **Tree copy per plant, polish.** `copy_tree` copies or symlinks the 1,665 entries of `Utils/` for each of 49 runs:
  0.47 s each (mean of 5), about 23 s of a 305 s run. Below the selftest cost; polish.

No dead code, duplicate decider or stale requirement found: all 48 plants are found exactly once in the current
sources (48 of 48 RED), and `_clean`, `one`, `copy_tree` and `main` each have one caller.
No growth: the harness writes only temporary folders, removed on exit.

## Tests

No code changed, so no before/after. The harness itself, run here at origin/main: clean copy RED (20.7 s), so
`main()` exits 1 before planting. The red is pre-existing and the same as in the reads of `scene_fake.py`,
`scene_core.py` and `scene_hands.py`: `test_open_refuses_owner_hold_under_an_inherited_take: wrong lock setup:
state HIS_HOLD, code 3, mine False` (the test reads this machine's live control store; 94 of 95 checks pass).
The 48 plants were then run directly through `one()`: 48 of 48 RED.

## NOT READ

- The harness's cost on SteveDesktop, the machine whose timer runs it: COULD NOT LOOK from the Mac
  (the row's recorded 127 s median is from Archmagi, 2026-12-03/04).
- How many refresh passes per day reach this row: not measured, so no daily seconds are claimed.
