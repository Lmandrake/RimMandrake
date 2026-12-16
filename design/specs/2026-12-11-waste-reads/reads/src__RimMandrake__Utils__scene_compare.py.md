# Whole waste read: scene_compare.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 79.
Read all 398 lines (21,529 bytes) at origin/main `91ed770e5655108fa5b6981e3120a0af4cc97507` on
2026-12-16. Source SHA256 before: `ef55193a4def035f0f0b082f8d22bfe23c5ae8a5ae2b57629da7f01d244bdb2f`;
after the repair below: `e5ebd4ddbb7d56a6193f8b379a7c491daec128cae9ffda113fa1d8d548ee10a7`.

## Before the read

No `reads/` report covered this file. The newest clean record was
`infrastructure/state/code_review/OUTSIDE_REVIEWER.jsonl` (2026-12-05), before the rule date. The flag of
2026-12-15 in `infrastructure/state/code_review/flags/BENCH.jsonl` (sha `ef55193a…`, "a lock refusal erased a
valid STEP comparison") remains debt; this historical waste read neither clears it nor declares the file CLEAN.
The file's newest commit was `92337ca368`.

## Callers

- `scene.py compare` (`scene.py:1818`), run by hand on a Windows driver (`python.exe`). The queue's static timer chain
  (`rm-clone-return.timer` → `detached_helper.py` → `scene.py` → this file) is an import reach only: `scene.py`
  imports this module only inside the `compare` verb. No timer or service runs `scene.py compare`
  (grep of `src/RimMandrake/Utils/systemd` and `infrastructure` found none).
- `scene_speed_pair.py::compare_runs` calls `compare` once per run pair of a speed-pair visit (`range_live.py`).
- `scene_mutants.py` calls `_open` and `timeline` for each both-ways run.
- `rand_trace.py` imports it as `sc`.
- The one recurring loop inside the file is `run_live`'s sample loop: 1 arming run + `n` × arms (21 runs by default).

## Findings

- **Two deciders of the save identity, duplicate-decider, fixed.** `run_live::_one` hashed the save file a second
  time through its own `_save_sha`, although `scene.open` had already hashed it on load (`Session._fixture_sha`,
  stored as `Session.fixture`). The two deciders differ on a POSIX driver: `_fixture_sha` maps the bridge's Windows
  save folder with `game_paths.win_to_wsl`, `_save_sha` opened the Windows path as is and returned None, so
  `refuse` would turn every sample `NOT_ONE_SAVE`. On a Windows driver both read the same file at the same moment,
  so the value is unchanged there; the 21 recorded samples of
  `design/specs/2026-11-23-bridge-v2/experiments/play_vs_step_result_samples.jsonl` all carry one sha
  (`767681e80d68…`). Count: 2 whole-file hashes of the save per run before, 1 after (one per session load; 22
  instead of 44 in a default 21-run compare). Save size: COULD NOT LOOK (the fixture lives on the Windows
  machines; this read ran on the Mac). `_save_sha` now returns `Session.fixture["sha256"]`, falling back to
  `Session._fixture_sha` for a session that did not load the named save.
  `t_save_identity_is_the_sessions_one_reading` failed on the old module (`AssertionError: None`, POSIX-style
  Windows folder) and passes on the new one, with zero file opens and no second bridge `list_saves`.
- **Repeated timeline work in `judge_arms`, wasteful, polish.** Each `compare` rebuilds both timelines and both
  `trace_fault` checks, and the reference timeline is rebuilt for every arm sample; the own-runs repeatability
  pairs are all-pairs. Measured with call counters on the two recorded sample files: 21 samples → 123
  `timeline`, 59 `compare`, 123 `trace_fault`, 0.007 s; 7 samples (2,416 rows) → 25/11/25, 0.004 s; one compare of
  two 345-row traces 0.29 ms. Paid on a by-hand command after minutes of live runs: not significant, no fix.

No other finding met the evidence bar. Growth: the comparison store is keyed by a 16-hex key id (4 entries in
`play_vs_step_comparisons.json`) and the samples file is truncated at each run's start, so neither grows
unbounded. Dead code: `hashlib`, `os`, `time` and every function have a reachable use (grep). The 5 s retry
sleep in `one` is in `live_wait_lint_baseline.json` and `failure_counter_list.json` with its reason; the lint
reports new 0.

## Tests

Before: `python3 src/RimMandrake/Utils/selftest_scene_compare.py` 10 checks passed. After: 11 checks passed.
`selftest_scene_speed_pair.py` PASS, `selftest_scene_mutants.py` 17 of 17, `live_wait_lint.py check` PASS,
before and after.

## NOT READ

`scene.py`, `scene_hands.py`, `scene_speed_pair.py`, `scene_mutants.py` and `rand_trace.py` were read only at
the lines that call or are called by this module. No live `scene.py compare` ran (no game on the Mac); the fix's
live behaviour on a Windows driver is untested beyond the offline case. The save file's size and hash time are
COULD NOT LOOK.
