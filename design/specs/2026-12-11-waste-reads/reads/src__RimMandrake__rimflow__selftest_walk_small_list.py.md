# Whole waste read: selftest_walk_small_list.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 231.
Read all 366 lines (19,096 bytes) at origin/main `c86c2278da38d411553796d9204b834883710dd4` on
2026-12-16, on the Work Desktop (macOS), by detached waste worker w2. Source SHA256:
`b82af24cd36f23753b0096d95a4d67a3cf50d4ff0c18eb817adf65eb99d28454`.

## Before the read

The file exists at origin/main; its newest commit is `2171a3db0a` (2026-12-06). The newest clean records are
`infrastructure/state/code_review/OUTSIDE_REVIEWER.jsonl` (cleanCount 2, 2026-12-06), before the rule date, so this
read was still owed. No reads/ report for this file existed. The queue entry has no timer chain and no flag.

## Callers

- A landing: `./publish` runs it when its declared input changes
  (`src/RimMandrake/Utils/pipeline_tests.d/tests/rimflow.selftest_walk_small_list.py.json`: input
  `design/specs/2026-11-24-full-list-walk-not-per-mod/boundary.md`, budget 2 s).
- The selftest timers (`rm-selftests-nightly`, `rm-selftests-weekly`, `rm-selftests-nightly-catchup`) through
  `run_selftests.py`, when the nightly scope holds it. Whether the nightly scope selects it today was not measured.
- No module imports it.

## Measurements

- Three runs of `/usr/bin/time -l python3 src/RimMandrake/rimflow/selftest_walk_small_list.py`: exit 0,
  `0 of 55 checks failed` each time; wall 1.74 s, 2.73 s, 0.76 s; user+sys 0.38–0.40 s; peak RSS 44–49 MB.
- cProfile of one run (1.51 s): 1.20 s is the single test `t_an_unknown_patch_encoding_is_could_not_look`, which runs
  the real `small_list.main(["check", ...])`. Its `with_our_names` imports `modset_builder` for the first time, and
  that import resolves `game_paths.GAME_DATA` (`game_data()`, 0.54 s measured alone here, read once per process).
  The remaining 23 tests together take about 0.04 s; imports of `maturation` and its graph take about 0.1 s.
- No subprocess is started (`grep subprocess`: no line). Temp trees are removed at exit (none left in `/tmp`).
- Dead tests: all 24 `t_*` functions defined are called from `main()` (`comm` of the two lists: empty).

## Findings

- **Wasteful work: none significant.** The one heavy step is the module under test resolving the game's Data
  folder once, on a path the test exists to exercise (a real `main`). It costs about 0.5–1.2 s per run on a timer or
  landing path whose budget is 2 s. Stubbing `GAME_DATA` would change what the check exercises, so no change; polish.
- **Growth with no bound: none.** The test writes only temp trees, removed by `atexit`.
- **Dead code: one remnant, polish.** Line 295 guards `hasattr(SL, "mod_needs")`, a red-before branch from the fix
  that added `small_list.mod_needs`; the function now exists, so the `None` branch is never reached. One line, no cost.
- **Two deciders: none.** The test calls the deciders in `small_list`, `maturation`, `build_match` and
  `maturation_autonomy`; it does not compute any of their facts itself.
- **A requirement that is gone: none found.** The WSL `/mnt/d` spelling (line 215) is still served by
  `build_match.walk_letter`; the 2026-11-25 Character Editor ruling (line 122) is still in force.

No fix was made. Tests before = after: `0 of 55 checks failed`.

## NOT READ

- `small_list.py`, `modset_builder.py`, `game_paths.py`, `maturation.py`, `maturation_autonomy.py`,
  `build_match.py`, `game_lock.py` internals beyond what the profile showed (`small_list.py` has its own read).
- Run cadence on the timers and the wall time on the Linux/WSL hosts that run the nightly: COULD NOT LOOK here
  (macOS; no systemd).
