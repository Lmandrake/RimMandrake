# Whole waste read: scene_cond.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 143.
Read all 212 lines (8,602 bytes) at origin/main `a9b932417069bf265dc71b6a8b7b8008881ce2fd` on
2026-12-16, about 09:00 PST, by detached waste worker w1 on the Work Desktop (macOS). Source SHA256:
`133f51a0cc2145b8108b69f87af26ed87d477548da377cf9840ad8bf5e482dfd`. The newest source commit was
`67f74bd8a41c25c4a271b35257fec8cd571635a0`.

## Before the read

The source matched origin/main. No `reads/` report and no clean record dated after 2026-12-11 covers this file.
The newest clean record is `infrastructure/state/code_review/BENCH.jsonl:5563` (2026-11-28). The flag at
`infrastructure/state/code_review/flags/BENCH.jsonl:270` (2026-12-03, a trailing newline passed path validation)
remains debt. This historical waste read neither clears the flag nor declares the component CLEAN. A measurement
at this sha shows that the trailing-newline fault is fixed: `bad_path("Human12", "positionInt.x\n")` returns the
refusal text, because `PATH` and `OF` are applied with `fullmatch`.

## Callers

- `scene.py` imports this module as `cond`. On each `s.run`, it calls `bad_path` once for each track,
  then `compile_until` once, `walk` and `probe_name` once over the tree, and `excused` once at the end of the run.
- `scene_hands.py` calls `walk`, `probe_name` and `ProbeTrack` when it plans a run (one time for each run).
- `scene_judge.py` calls `probe_name` for each probe and track name of a contract that it judges.
- Scene scripts under the mod folders and `scene_library_*.py` build conditions with the builders when they load.
- The queue's timer chain (`rm-clone-return.timer` → `rm-clone-return.service` → `detached_helper.py` →
  `scene.py` → `scene_cond.py`) is a static over-reach. `detached_helper.py` does not import `scene`; it
  names `scene.py` only in launch-prompt prose (line 194). `rm-clone-return.service` runs `detached_helper.py return
  --all`, which loads no scene code. No timer, landing or launch path runs this module. The module runs only inside a
  scene run, which is a live test that waits on the game for seconds to minutes.

## Measured costs

Measured with `time.perf_counter` over 20,000 repetitions on this machine, for a condition with four probes
(`value > 40`, a `gone_ok` around a `value < 0.5`, and `game.tick >= 100`):

- `compile_until`: 15.8 µs for each call; it runs one time for each scene run.
- `walk` plus `excused`: 5.8 µs for each pair.
- `bad_path`: 0.36 µs for each track.
- Import (`python3 -X importtime`): 10.2 ms cumulative, of which `conds` takes 7.2 ms; this cost is paid one time
  for each process.

These costs are at least four orders of magnitude below the bridge wait of one scene run. The tree walks are linear
in the size of the condition and keep no state. No finding is significant.

## Findings

- **Wasteful work: none significant.** `compile_until` walks the tree twice (`_has_played`, then `walk`),
  and `scene.py` walks it again for names and for `excused`. These four linear walks of a tree of a few nodes cost
  about 22 µs for each run (measured above), on no loop path. Polish only; not changed.
- **Growth with no bound: none.** The module writes no file, keeps no cache and holds no module state except
  compiled regexes and constants.
- **Dead code: none proved.** `seq`, `before` and `after` have no caller in `src/` except
  `src/RimMandrake/rimflow/selftest_scene_judge.py:92`. They are documented builders of the judge's
  `TAP_PROBES` (`src/RimMandrake/Utils/scene_contracts/judge.md:26`, `src/RimMandrake/rimflow/scene_judge.py:25`)
  and are tested. A public builder with no current contract that uses it is not dead code. Listed only.
- **Two deciders of one fact: none.** The builders are re-exported from `conds`, not copied. The probe set
  comes from `conds.PROBES`. `VALUE_PROBES` and `TICK` are each declared once and read by `scene.py` and
  `scene_hands.py`.
- **A requirement that is gone: none found.**

No code changed, so no fix test and no fresh read are owed.

## Tests

Run at this sha before the report (no code change, so before and after are the same run):

- `python3 src/RimMandrake/Utils/selftest_scene_conversion.py`: 22 of 22 checks passed.
- `python3 src/RimMandrake/Utils/selftest_flight_frames.py`: 10 checks passed.
- `python3 src/RimMandrake/rimflow/selftest_scene_judge.py`: 38 of 38 checks passed.
- `python3 src/RimMandrake/Utils/selftest_conds_dsl.py`: GREEN.
- `python3 src/RimMandrake/Utils/selftest_scene_library.py`: rc=1. Its 22 scene library checks passed. The failed
  check, `test_open_refuses_owner_hold_under_an_inherited_take`, read this machine's live control store, where a
  Temporary Stop on `game:ArchSmall` (act `ct_000035`, 2026-12-16 09:03 AM PST) changed the lock setup that the test
  expected. The failure comes from machine state and not from this module. This file does not change the failure.

## NOT READ

- Real scene runs on a live game: not run. No bridge was claimed.
- The cost of `conds.py` (7.2 ms import, the probe evaluation in the game): outside this file; not read here.
- How often scene runs happen across the fleet: not measured; no recurring caller exists to measure.
