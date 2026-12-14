# Pyrelands 0.3.0 in-game visit 5

Driver: RIMMANDRAKE_DRIVE_PYRELANDS_IN_GAME_VISIT_FIVE_RUN_THREE (detached run rm-detached-bench-rimmandrake-drive-pyrelands-in-game-visi-1797254281, seat BENCH), game Steve2 (SteveDesktop, instance b), tier `pyrelands` (20 mods, all five DLC), identity `evidence/identity_pyrelands.json` (mod_sha b1beb8f83b).

## What ran

- `rerun_relation.py --mod Pyrelands` named 2 of 42 checks: P_mapgen_log (a whole-mod check; files changed under the mod since visit 3) and sc_smoke_weather_chokes (Ignition `Source/Game/Air.cs` changed). The other 40 keep their PASS.
- 05:20 PST: claimed, took the Steve2 bridge. `maturation.py game-repair Pyrelands --game Steve2` state ok (deployed at 5740b44805). Steve2 was on a 37-mod list; swapped to tier `pyrelands` with `modset_builder.py --tier pyrelands --apply` and relaunched (05:33).
- 05:37-05:42 PST: `scripts/runner.sh pass_v5a` (visit 3's runner), each chain on a fresh reload of the registered site `NS_Pyrelands_site_1_417df172fdb5_v030` (tile 4326, RM_Pyrelands; Steve2's copy 30043254 bytes): `mapgen_log` (mapgen_log_clean PASS); `smoke_weather_chokes` (stage, reads, chokes outdoors, mask helps, spares roofed, puts out no fire, no error line: 7 PASS; the sky clause owed a judge).
- Sky clause: a fresh blind GPT judge (`scripts/judge_blind.py swc`; `judge_beside.py` has no readable scene contract for this mod, as `version/judge_look_scenes.json` is absent) shown only the full-smoke capture read `WEATHER: CHOKING SMOKE / CONFIDENCE: high` (`evidence/judges/swc_v5_sky.txt`).
- Site asserted after the runs: reload plus `preflight_pyrelands.py --gate B --tile 4326`: GATE B CLEAN, 5 rows (`evidence/gateB_v030.json`).
- Rows written with `scripts/rows.py` through `maturation.py visit-row`: P_mapgen_log PASS SUCCESS, sc_smoke_weather_chokes PASS SUCCESS. No FAIL, no UNMEASURED, no fix in the sitting, no check removed.
- Pipeline defect found at the exit read, fixed in this run, test first: `build_match.run_sha` stamped a row's `mod_sha` with the newest commit of the mod's own source and design files only, so the sc_smoke_weather_chokes row read b1beb8f83b although the deploy (5740b44805) carried Ignition's newer `Air.cs` (a7bd2998a2, 05:05), which the check declares; the relation then ordered the run again. `run_sha` now also covers every path a check of the test table declares (`selftest_build_match.py` t_row_sha_holds_another_mods_file_a_check_reads: red on the parent, green on the fix). The same run's row was written again as `swc_v5_deploy_sha` with the identity read at the run and `mod_sha` 5740b44805 (no new run; the verdict and evidence are unchanged).
- 06:05 PST another run fixed the Ignition item this visit filed (751f6e2753, Breathing.cs), which sc_smoke_weather_chokes declares, so the exit read ordered it again. The lane refused it (`testq.py submit --checks`: "no program reads a verdict of this check"), so at 06:20 this run took Steve2 again: game-repair at 4e3ebdd8bd (state ok), tier pyrelands, `runner.sh pass_v5b` (swc_v5r2): 7 PASS, and a fresh blind judge read the sky `CHOKING SMOKE`, high confidence (`evidence/judges/swc_v5r2_sky.txt`). Masked M now carries no RM_EyeSting at any read: the fix holds live. Site reloaded, gate B CLEAN (`evidence/gateB_v030_r2.json`). Row swc_v5r2 PASS SUCCESS, mod_sha 4e3ebdd8bd. Steve2 released 06:40 PST, left up on the pyrelands tier.
- Bridge released 05:50 PST; Steve2 left up on the pyrelands tier, healthy.

## The owed cases

- Blind challenge cycle 1, the three FIXED problems (RIMMANDRAKE_ADD_PYRE_SWITCH_FOR_THREE_WEATHERS, RIMMANDRAKE_FIX_PYRE_FRONT_LINE_READS_IGNITION_BEARING, RIMMANDRAKE_PIN_PYRE_THREE_SKIES_WRITTEN_WEIGHT) and the twelve Lane 1 UNSETTLED rows: each names checks that stand PASS in visit 2 on a build that holds the fixes ad3a7ae21a and e0c169ec9a; the relation keeps them (untouched), so none ran again, as in visits 3 and 4. NK_SMOKE_CHOKES ran again here with sc_smoke_weather_chokes: PASS.
- Polish RIMMANDRAKE_NOTE_PYRE_WARNING_DIRECTION_UNCHECKED_OFFLINE: none needed (its scene sc_burn_comes_from_upwind stands PASS).
- Road back `sc_full_list_smoke` (item RIMMANDRAKE_SPEND_CODEX_ALLOWANCE_BEFORE_TUESDAY_RESET_48_LEFT): not run. No chain `full_list_smoke` exists in `northstar_plan.py` or `validation.py` and no such check is in the test table (grep counts 0, 0, 0 at this visit), and full-list testing is retired until the integration phase (standing_rulings.md §Mod development runs on small lists); as visits 3 and 4 found.

## Beyond the checks

Captures looked at: `screenshots/swc_clear_before_v5.jpg`, `swc_smoke_full_v5r2.jpg`, `swc_smoke_full_v5.jpg`, `swc_smoke_end_v5.jpg` (originals `D:\ClaudeWork\rimmandrake\instances\b\Screenshots\swc_*_179725*.png`), and two wide looks of the site `screenshots/pyre_v5_look_*.jpg`. Strange things: 5. Four are explained in `strange.jsonl`: the fire-start marks of a script-lit spark line, R's old gunshot scar, the support colonists fighting the fire, and the harness overlay. One is filed, and fixed by another run during the visit: a sealed vacsuit helmet gives no eye protection in Ignition's Breathing.cs ReadGear (Ignition's fault, not Pyrelands'; filed RIMMANDRAKE_SHIELD_IGNITION_EYES_UNDER_SEALED_HELMET with its acceptance test; Ignition 0.2.0 is at his walk and its walk-look fixers were committing to Ignition this morning).

## The labelled savegame

No new walk save from this visit: the walk save is rebuilt from scratch at his walk by `walk_stage.py` (`version/walk_stage.json`: `walk_build.py` builds `PYRELANDS_0.3.0_WALK` on any game host). The newest built copy of `PYRELANDS_0.3.0_WALK` is on SteveDesktop's Steve2 (28758358 bytes, 2026-12-14 01:57), not where he walks; the newest walk save on ArchBig, where he walks, is visit 2's (31121679 bytes, 2026-12-13 17:09), cited below as visit 4 cited it.

## Exit
```
ingame_rows: {P_mapgen_log: pass, sc_smoke_weather_chokes: pass}
strange_open: 0
savegame: C:\Users\Mandrake\AppData\LocalLow\Ludeon Studios\RimWorld by Ludeon Studios\Saves\PYRELANDS_0.3.0_VISIT2_WALK_SIGNED.rws
exit_met: true
```
