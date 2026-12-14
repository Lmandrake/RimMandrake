# Pyrelands 0.3.0 in-game visit 4

Driver: RIMMANDRAKE_DRIVE_PYRELANDS_IN_GAME_VISIT_FOUR_RUN_TWO (detached run rm-detached-bench-rimmandrake-drive-pyrelands-in-game-visi-1797232571, seat BENCH), game Steve2 (SteveDesktop, instance b): not loaded.

## Why this visit ran no live check

- Visit 3 met its exit (42 of 42 PASS) and the program moved Pyrelands to Stage 7 at a58fdd1371 (2026-12-13 21:18 PST).
- At 23:03:37 PST the Dispatch tick (b32e303add) sent Pyrelands back to Stage 6 for one check, P_mapgen_log, because the walk-look fix RIMMANDRAKE_FIX_PYRELANDS_WALK_LOOK_FAULTS_BEFORE_HIS_WALK had added `src/RimMandrake/Pyrelands/walk_build.py` and its selftest under the mod folder (e499c5b89a). 42 s later d55d28785b listed both files in `src/RimMandrake/Pyrelands/.hashignore`: they never ship, and the mod hash ignores them.
- `rerun_relation.py --mod Pyrelands` now reads 42 checks, 0 touched, 42 untouched; `maturation.py next Pyrelands` reads "checks to run in visit 4: 0 (none)".
- `git diff --stat 267063746e HEAD` (visit 3's record) over `src/RimMandrake/Pyrelands`, `Ignition` and `FireEcologyHook` shows only `.hashignore`, `walk_build.py` and `selftest_pyrelands_walk_build.py`: no shipped file, def, DLL or setting changed. The build that visit 3 and visit 2 passed on is the build of now, so a game load here would only repeat visit 3.
- No row is written: no check runs, and a row of an unchanged run would be a repeat (a kind A scene is never repeated for a PASS).

## The owed cases

- Blind challenge cycle 1 (the three FIXED problems and the twelve Lane 1 UNSETTLED rows): each names checks that stand PASS in visit 2 on c30f932a62 and 00b6e2c708, a build that holds the fixes ad3a7ae21a and e0c169ec9a (both 2026-12-06, older than visit 2). The relation keeps them; none ran again, as in visit 3.
- Road back `sc_full_list_smoke` (item RIMMANDRAKE_SPEND_CODEX_ALLOWANCE_BEFORE_TUESDAY_RESET_48_LEFT): not run, for the reason visit 3 gave: no chain `full_list_smoke` exists in `northstar_plan.py` or `validation.py`, no such check is in the test table, and full-list testing is retired until the integration phase (standing_rulings.md §Mod development runs on small lists).

## Beyond the checks

Nothing explored: no map was loaded (above). Strange things: none seen in game. One pipeline fault seen outside the game: this run's pool clone was handed over with `.git/objects/info/alternates` naming another run's clone (RIMMANDRAKE_BRIDGE_REVIEW_COMPANION_PART_FIX_FALSE_SUCCESS_IN.det) instead of the store; that clone was removed at 23:20 PST and this clone read "bad object HEAD". Repaired in place (alternates to `~/rm/store.git/objects`, refs to missing objects dropped, origin main fetched, fsck clean). Pipeline fix, test first, in this run: `pool_reuse` skips a clone whose alternates name anything but the store (ec81a5312a) and records the clone it renamed and its alternates in `uses.jsonl` (f9effd8a39); fresh reads of both (Codex) found no fault in `scratch_clone.py`, and the reader closed two test gaps (d2b91cff9b, 0e6395084b). The same fault struck on 2026-12-11 (lesson `infrastructure/state/lessons/20261211T221312Z-BENCH-helper-clone-that-borrows-another-clone.md`, merged).

The exit, read on Archmagi from a throwaway clone at 0481b0edcf: exit tests passing order, version, hold, road_back_items, exit_met, build_match, unrun_run; "exit met: 42 of 42 in-game checks PASS on checked sites". Steve2's bridge was never taken: no live call was needed.

## The labelled savegame

No new walk save: nothing the walk shows changed. The walk look now rebuilds `PYRELANDS_0.3.0_WALK` from scratch with `walk_build.py` (walk_stage.json); the newest kept walk save is visit 2's, on ArchBig (on disk, 31 MB, 2026-12-13 17:09).

## Exit
```
ingame_rows: {}
strange_open: 0
savegame: C:\Users\Mandrake\AppData\LocalLow\Ludeon Studios\RimWorld by Ludeon Studios\Saves\PYRELANDS_0.3.0_VISIT2_WALK_SIGNED.rws
exit_met: true
```
