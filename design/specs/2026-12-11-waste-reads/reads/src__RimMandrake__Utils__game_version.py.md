# Whole waste read: game_version.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 62.
Read all 574 lines (28,102 bytes) at origin/main `c6d34a1e7bca4fe198dec0af49db678ed988c1ba` on 2026-12-16,
on the Work Desktop (macOS), by detached waste worker w9. Source SHA256:
`563f04a9f29e92f0d84352919e6180d3e20db87c4f6db59b7a3b5ffe6cb87f8a` (unchanged: the fix below did not land).

## Before the read

The queue's older record is the flag `infrastructure/state/code_review/flags/BENCH.jsonl:282` (2026-12-04).
No clean record and no `reads/` report for this file is dated after 2026-12-11, so the read was owed.
The source's newest commit was `c111c27973` (2026-12-14).

## Recurring callers

- **Timer (ops_watch, metronome sense phase, about one beat a minute):** `ops_watch.c_disk` ->
  `rimworld_version_reading` -> `gamever_json`: in process `GV.check()` and `GV.workshop_check()` for this
  machine, and over ssh `game_version.py check --json` on each lane host (`ops_watch.py:2587`).
- **Launches and copies:** `game_instance.py:1249` (`refusal` before a launch), `game_instance.py:319-322`
  (`expected_for`, `refusal` before a copy), `bridgetools/build.py:134`, `log_route.py:85`.
- **Landing / list writes:** `modlist_swap.py:237` and `modset_builder.py:2307` (`list_refusal_here`),
  `testq/companion_stage.py:122` (`games_reading`).
- The queue's static chain: `rm-clone-return.timer` -> `detached_helper.py` -> `game_instance.py` -> this file.

## Measured findings

- **`check --defer`, dead, listed (fix made and tested, landing refused from the Mac).** `main()` accepted a hidden `--defer` flag "from an older ops_watch; no effect".
  `git log -S--defer` shows `f9273a6550` (2026-12-03) removed `--defer` from `GAMEVER_REMOTE` and from
  `workshop_check(..., defer=True)` in ops_watch.py. `git grep -- --defer origin/main` finds no other caller
  in any source, unit, timer or script (only art.py's unrelated `--defer-redo-jobs`). The flag is deleted.
  New test `t_check_takes_no_retired_defer_flag` failed on the old code (rc 2 from a missing game, empty stderr:
  the flag was accepted) and passed on the new (argparse `unrecognized arguments: --defer`).
  The fix is one deleted line, `game_version.py:529`, plus that test in `selftest_game_version_guard.py`.
  `./publish` from this Mac refused it: `selftest_game_version_guard.py` is red on macOS on origin/main too, and
  its case `t_a_list_that_lost_the_version_is_not_written` prints the last 600 characters of a child's report. That
  cut starts inside a random temp path (`0000gq/T/publish_check_<random>/full_lost_<random>/`), which
  `publish.red_signature`'s `TMP_RX` cannot blank without its `/var/folders` prefix, so the same pre-existing
  red reads as "new in this change" on every Mac run. Any change that triggers this selftest cannot land from
  the Mac. Land the deletion from a Linux clone, where the selftest is green.

## Measured, not a finding

- **Workshop check per beat.** A synthetic Workshop of 1,268 folders (Archmagi's count in the docstring), one game,
  23 active Workshop mods, run in process: cold 173.4 ms with 1,268 `_about` reads; warm 1.8 ms and 1.4 ms with
  0 `_about` reads; `measured()` read once per call; cache file 79,953 bytes, rewritten only when something
  changed. The cache does its job; no waste found.
- **`game_versions.json` read once per game.** `check()` calls `exceptions()` once per row (2 reads for 2 games,
  counted), and `workshop_check` reads the same file again in `measured()`. The file is 2,856 bytes; each read is a
  local JSON parse well under a millisecond. Polish, not changed.
- **`storage_root()` runs Lodestar's helper in a subprocess** each time it is called with
  `RM_GAME_BACKUPS_ROOT` unset (110-200 ms, 3 timed runs on this Mac; an in-process `agent_storage.root()` takes
  0.2 ms warm). On the beat path it is called once per `workshop_check` (through `_cache_path`), and in `refusal`
  only when a game is already off its version. rmpaths.py already caches the same answer on disk. One subprocess
  per beat is under the method's significance line; listed as polish: `storage_root` could call
  `rmpaths.rm_data_root()`'s parent or import `agent_storage` in process. Not changed: it would change which
  helper decides the root (a second decider question for the next extender of the page).

## Other categories

- No growth with no bound: the only file written is the Workshop cache, which is replaced whole and pruned of
  folders Steam removed (lines 439-441).
- No duplicate decider found: `expected_for`, `row` and `list_refusal` all use `exceptions()` and `expected()`.
- Stale requirement checked: the docstring's 1.6 history (lines 5-7) is provenance of the guard, and
  `RimWorldReferenceVersion` still reads 1.6 in `src/Directory.Build.props:43`, so the reference path is live.
  `BACKUP_GLOB` copies are still named by the props file's MSBuild error text. No finding.

## Tests before and after (in the unlanded working copy)

`python3 src/RimMandrake/Utils/selftest_game_version_guard.py`: before the fix 90 ok, 8 FAIL (7 + the new test),
then a crash at `os.listdir("/proc")` in `fake_two_games.World.close` (cleanup, after every test ran); after 91 ok, 7 FAIL, the same crash. The 7 FAILs and the crash are
pre-existing on unchanged origin/main on macOS (no `/proc`, no Windows install, a fake `powershell.exe` the Mac
cannot run, no RimWorld Data folder); they do not touch `--defer`.
`python3 src/RimMandrake/Utils/selftest_full_list_lost_refused.py`: 1 FAIL before and after, the same
`WrongRimWorldData` (no RimWorld Data folder on this Mac): pre-existing.

## NOT READ

- The ssh reading on the lane hosts and Archmagi's real Workshop: COULD NOT LOOK from this Mac
  (`archmagi-wsl` does not resolve here). The warm-cache figures above are synthetic, not Archmagi's.
- The beat's real wall time for `rimworld_version_reading`: COULD NOT LOOK (no ops_watch store on this Mac).
- The full selftest on Linux: not run here; its Linux-only cases are UNMEASURED by this read.
