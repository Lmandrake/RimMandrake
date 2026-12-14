# Pyrelands 0.3.0 in-game visit 3

Driver: RIMMANDRAKE_DRIVE_PYRELANDS_IN_GAME_VISIT_THREE_RUN_TWO (detached run rm-detached-bench-rimmandrake-drive-pyrelands-in-game-visi-1797221419, seat BENCH), game Steve2 (SteveDesktop, instance b), tier `pyrelands` (20 mods, all five DLC), identity `evidence/identity_pyrelands.json`.

## What ran

`rerun_relation.py --mod Pyrelands` named 3 checks to run again (the change since visit 2 is harness-only: `validation.py`'s scorch-fruit harvester pin 00b6e2c708 and its selftest 0240b26ec6); the other 39 keep their visit 2 PASS.

- 20:12 PST: claimed, took the Steve2 bridge. 20:17 `maturation.py game-repair Pyrelands --game Steve2` state ok (deployed at a6df88cb5d). 20:19 swapped Steve2 to tier `pyrelands` with `modset_builder.py` and relaunched.
- 20:24-20:34 PST: `scripts/runner.sh pass_v3a` (visit 2's runner, pointed at Steve2 and this folder), each chain on a fresh reload of the registered site `NS_Pyrelands_site_1_417df172fdb5_v030` (tile 4326, RM_Pyrelands): `mapgen_log` (mapgen_log_clean PASS), `furnace_warmth` (furnacebeast_warmth PASS), `roofed_grass_declines` (7 of 7 components PASS: stage, uneven wither, 1 HP dies next long tick, dead grass cut by a colonist, uneven crumble, captures lit, no error line).
- 20:36 PST: a fresh blind GPT judge (`scripts/judge_blind.py rgd rgd_v3`; shuffled letters, key kept apart) named the three roofed-grass captures FRESH B / WILTING C / DEAD A, all right, confidence high (`evidence/judges/rgd_v3.txt`). `judge_beside.py` was not used: this mod has no `version/judge_look_scenes.json`, so it has no readable scene contract for a program verdict.
- 20:40 PST: site asserted: reload plus `preflight_pyrelands.py --gate B --tile 4326`: GATE B CLEAN, 5 rows (`evidence/gateB_v030.json`).
- Rows: 3, written by `scripts/rows.py` through `maturation.py visit-row` (spec `scripts/rows_spec.json`). No FAIL, no UNMEASURED, no fix in the sitting, no check repaired or removed, no item filed.

- 20:45-21:00 PST: `maturation.py next Pyrelands` refused "in-game check sc_burn_line_walks reads nothing (left out) in the block". Pipeline defect, fixed test-first: the Test Pilot's early row of 2026-12-12 22:10 (stamped before_visit 3) sits under visit 2's later PASS; `read_ingame_exit` read that PASS as newest (carried_newer) but carried only untouched checks into the block's claim. Red: `selftest_batch_fix.py` an-older-early-row-never-asks-the-next-visits-block-to-list-the-check FAIL; green after the fix (22 of 22), neighbouring exit-reader selftests green. The relation's "sc_roofed_grass_declines (no readable relation)" was a missing declaration: the chain lives in `roofed_grass_live.py`, which its test-table `reads` did not name; added (relation now 42 of 42 untouched).

- 20:52 PST: published 267063746e (the record, the exit-reader fix, its test and page line, the table's reads). Steve2 bridge released, game left up on the pyrelands tier (healthy). Fresh reader of the fix (`fresh_reader.py read --fix 267063746e`, Codex): maturation.py no finding; one TEST GAP in an older test of selftest_batch_fix.py (an owed fresh read must block the pass tag), repaired by the reader at b5dc8f8a4c.
- 21:10 PST: `maturation.py next Pyrelands` on Archmagi (`~/rm/bench`, where the walk build is read): exit tests passing order, version, hold, road_back_items, exit_met, build_match, unrun_run; "exit met: 42 of 42 in-game checks PASS on checked sites; strange things all explained or filed"; only steward_confirms refused (the Conductor's act). `~/rm/dispatch` still reads the old refusal until the verified pointer passes 267063746e (it runs the pointer's code under a newer HEAD, by design).

Captures looked at: `screenshots/rgd_*_v3.jpg` (originals `D:\ClaudeWork\rimmandrake\instances\b\Screenshots\rgd_*_179722*.png`). Strange things: 4, each explained in `strange.jsonl` (the fixture's retired shrubland giant at load, vanilla load warnings, the tier's startup config noise, the harness's deviation overlay on a probe capture).

## The owed cases

- Blind challenge cycle 1 (the three FIXED problems and the twelve Lane 1 UNSETTLED rows): each names checks that stand PASS in visit 2 on a build that holds the fixes (ad3a7ae21a, e0c169ec9a are older than visit 2's c30f932a62); the relation keeps them, so none ran again here.
- Road back `sc_full_list_smoke` (item RIMMANDRAKE_SPEND_CODEX_ALLOWANCE_BEFORE_TUESDAY_RESET_48_LEFT): not run. No chain `full_list_smoke` exists in `northstar_plan.py` or `validation.py`, no such check is in the test table, and full-list testing is retired until the integration phase (standing_rulings.md §Mod development runs on small lists); `maturation.py next` already reads `unrun_run` passing.

## The labelled savegame

No new walk save: nothing the walk shows changed (the change since visit 2 is the harness's validation.py and a selftest; the deployed DLLs and defs are visit 2's). The walk save stays visit 2's, on ArchBig.

## Exit
```
ingame_rows: {sc_furnace: pass, P_mapgen_log: pass, sc_roofed_grass_declines: pass}
strange_open: 0
savegame: C:\Users\Mandrake\AppData\LocalLow\Ludeon Studios\RimWorld by Ludeon Studios\Saves\PYRELANDS_0.3.0_VISIT2_WALK_SIGNED.rws
exit_met: true
```
