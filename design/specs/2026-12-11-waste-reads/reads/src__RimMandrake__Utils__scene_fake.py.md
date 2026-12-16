# Whole waste read: scene_fake.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 208.
Read all 574 lines (32,464 bytes) at origin/main `4f52ee052da5a8edde6f7bcf0c14fe3c9271bd1d` on 2026-12-16,
by detached waste worker w2 on the Work Desktop (macOS). Source SHA256 before the repair:
`9329251ce902d554406c5182ce872786f7e9947d16702f5467c0dd19e4fd4c21`; after the repair (577 lines):
`e9014ab6b57b98c6c1a0a9e9aaec7054e68fe93b49ebeb71ded088f7cd996e87`.

## Before the read

The queue entry's older evidence is the clean record `infrastructure/state/code_review/OUTSIDE_REVIEWER.jsonl:926`
(2026-12-02), with a later flag. No `reads/` report and no clean code_review record for this path is dated after
2026-12-11, so the read was still owed. This read does not clear the flag and does not declare the file CLEAN.

## Callers

- The queue's `timer_chain` is empty: no checked-in timer reaches this file.
- The file is the fake game that these selftests import: `selftest_scene_library.py`, `selftest_scene_conversion.py`,
  `selftest_scene_needs_at_close.py`, `selftest_scene_range.py`, `selftest_scene_stage_station.py`,
  `selftest_scene_paused_reads.py`, `selftest_scene_state_reads.py`, and `bridgetools/selftest_stage_colony_holds.py`.
  `scene_world.py` names it. They run at `./publish` as pipeline tests when a landing touches the scene library. Each
  `scene_library_mutants.py` pass also runs `selftest_scene_library.py` about 45 times. These are landing and loop paths.

## Findings

- **A temp folder left behind by each process, unbounded growth, fixed.** `FakeWorld.__init__` made a
  `fake_site_watch_*` folder with `tempfile.mkdtemp` when `RM_SITE_WATCH_DIR` was not set. Nothing removed the folder.
  On 2026-12-16 the Mac temp dir held 36 of them (60 KB, 15 journal files; 34 made that day). Measured per run in an
  empty `TMPDIR`: `selftest_scene_conversion` left 3, `selftest_scene_library`, `_range` and `_stage_station` 1 each.
  Every qualifying landing adds more, and so does each mutant pass, which runs the library selftest about 45 times.
  The repair registers `shutil.rmtree(dir, ignore_errors=True)` with `atexit` beside the `mkdtemp`. The folder stays
  for the whole process, so no test reads anything different. Test: a new case in
  `selftest_scene_library_no_litter.py` builds two FakeWorlds in a child process with an empty `TMPDIR`. The case
  failed on the old code (`1 left: ['fake_site_watch_ny_qont0']`) and passed on the new code (`0 left`). After the
  repair, all four selftests above left 0.
- **Dead attribute `FakeGame.bound`, dead, fixed.** The attribute was set to `{}` and nothing reads it. A search of
  `src`, `infrastructure` and `skills` for `.bound` found only `modcheck/detectors.py`'s own, unrelated attribute.
  Removed.
- **Dead planting hook `site_maps`, dead, fixed.** `jawa/site_census` read `getattr(self, "site_maps", None)`, but no
  file sets `site_maps` (repo-wide search: 0 hits outside this file). The reply now always gives the one quiet map, as
  it already did, and drops one deepcopy for each census call.

No wasteful repeated work met the bar: `rec()` deep-copies a parsed record for each call, but replies must not share
state, so the copies are needed. No duplicate decider and no retired requirement were found. The other planting hooks
(`deny_static`, `overlay_ignored`, `capture_restores`, `kind_made`, `style_made`, `faction_made`, `area_stuck`,
`companion_deviation`, `load_windows_one_at_a_time`, `make_screen`) each have a test that sets them.

## Tests

- Before (unchanged origin/main): `selftest_scene_conversion` 22/22, `_needs_at_close`, `_range`, `_stage_station`
  7/7, `_paused_reads`, `_state_reads` and `bridgetools/selftest_stage_colony_holds.py` 11/11 all passed.
  `selftest_scene_library.py` gave rc 1, 94 ok, and 1 FAIL:
  `test_open_refuses_owner_hold_under_an_inherited_take: wrong lock setup: state HIS_HOLD, code 3, mine False`.
- After: the same results, with the same single pre-existing `selftest_scene_library` FAIL. That FAIL is the
  lock-store setup on this Mac. The repair does not cause it. Because of that FAIL, `selftest_scene_library_no_litter.py`'s
  first case also fails on this Mac before and after the repair. Its fixture-repo case and its new case both pass.

## Listed, not changed

- The pipeline test record `Utils.selftest_scene_library_no_litter.py.json` lists only `selftest_scene_library.py`
  and `selftest_own_dirs.py` as inputs. A later change to `scene_fake.py` alone therefore does not select the new case at
  the door. Adding the input changes what the publish gate runs, so it was not added here.

## Not read

- The Windows/WSL temp folders were not counted: COULD NOT LOOK from this Mac.
- The cause of the pre-existing `HIS_HOLD` FAIL was not investigated. It is outside this file.
- Old `fake_site_watch_*` folders already on disk were not deleted. Other workers on this machine share the temp dir.
