# Whole waste read: selftest_scene_stage_station.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 287.
Read all 177 lines (9,833 bytes) at origin/main `5f2d580712726aa9eb190f451acff07583b29be9` on 2026-12-16
(Work Desktop, macOS, detached worker w9). Source SHA256 before: `59d3c9eb20064bb12eb1b73f5babbbd5234c7ad73c99347ce6394e0067b2a3e9`.

## Before the read

The older read is `infrastructure/state/code_review/OUTSIDE_REVIEWER.jsonl:1461` (2026-12-05, clean). No reads/ report
and no clean record after 2026-12-11 covered this file. The queue entry has no timer chain and no flag.

## Callers

The file is a selftest. Its recurring callers are the selftest runners: `run_selftests.py` under
`rm-selftests-nightly.timer`, `rm-selftests-nightly-catchup.timer` and `rm-selftests-weekly.timer`. It also runs at
`./publish` when a change touches `src/RimMandrake/Utils/scene*` or the scene-library boundary page
(`pipeline_tests.d/tests/Utils.selftest_scene_stage_station.py.json`). Each of the 58 `scene*` files and folders is
an input that triggers it. Nothing imports it.

## Findings

- **The check reads an input it does not declare, wasteful, fixed.** Each `s.stage` call asks `game_defs.in_game`
  (through `scene_names._refuse_cut`) for each cast kind and thing. When the cut list does not cut the defName, `ask`
  then calls `defined`, which calls `read_ours(src)` once per process. `read_ours` walks every Defs and Patches XML
  under `src/`: 2,944 files and 9,536 defNames, measured at 1.98 to 3.49 s wall and 1.01 to 1.10 s CPU over three
  runs. Only a CUT verdict refuses, and `ask` decides CUT from the cut list before it reads the source. So the source
  read cannot change any result of this test. The read also makes the test depend on mod content that its
  `inputs` record does not name. cProfile put 5.97 s of the first check's 6.14 s in this read (machine load average
  35 on 16 cores). Fix: `world()` installs a `game_defs` accessor whose source tree does not exist, so `ours()`
  returns empty and the cut list and def index are still read. New check `a_world_reads_no_mod_source_for_its_cut_checks`
  failed on the old code (`the fake world read our mod source: [.../src]`) and passes now. Whole run, in-process
  and on the same loaded machine: old 5.97 s wall / 2.12 s CPU, new 2.18 s wall / 1.60 s CPU.
- No dead code, duplicate decider, unbounded growth or retired requirement found. The seven checks each map to a
  promise of `design/specs/2026-11-23-scene-library/boundary.md` §Stations. `scene_fake.FakeWorld` already removes
  its temporary site-watch folder at exit (waste read 208). The telemetry store is off for a script named `selftest*`.

## Tests

Before (unchanged origin/main): `python3 src/RimMandrake/Utils/selftest_scene_stage_station.py`: 7 checks passed.
After: 8 checks passed (three runs, 2.16 to 2.85 s wall). `run_selftests.py --only selftest_scene_stage_station`: GREEN.

## NOT READ

- The other scene selftests that open a fake world (`selftest_scene_library.py`, 62 `scene.open` calls;
  `selftest_scene_conversion.py`, `selftest_scene_range.py`, `selftest_scene_compare.py`,
  `selftest_scene_lock_with_owner.py`, `selftest_scene_needs_at_close.py`) were not measured. They may pay the same
  source read once per process. `selftest_scene_conversion.py` tests CUT_DEF, which needs the cut list but not our
  source. Each is its own queue entry.
- Linux and Windows timings: COULD NOT LOOK (macOS only). The `game_defs.py` docstring says one source read costs about
  25 s from Windows python.exe over the WSL share. That figure was not measured here.
- `game_defs.py` and `scene_names.py` themselves: outside this read.
