# Ignition 0.1.0, in-game acceptance visit 3 (ArchBig)

Driver: item RIMMANDRAKE_DRIVE_IGNITION_IN_GAME_ACCEPTANCE_VISIT_THREE, 2026-12-05, 4:05 to about 6:15 AM PST.
Game: ArchBig, RimWorld 1.7.5028 rev893 (both games were updated from 1.6 before this visit). Mod list: the Ignition
small list `mods__mandrake_rm_ignition__mandrake_rm_biomes__ray1203_simplecamerasetting__void_charactereditor`
(17 mods, all five DLC). Deployed mod source d51d4b67e6e (the batch fix 726c61104f4 and its reader repair 3665499ad73),
mod hash sha256:05248e3b; game-repair: nothing to deploy.

## Why every scenario ran

`build_match.py check --mod Ignition` read 17 of 17 to run: the game build changed (1.6.4871 -> 1.7.5028) and the smoke
files changed (batch fix).

## What ran

| scenario | checks (rows PASS) | outcome |
|---|---|---|
| dn_turning_wind | sc_turning_wind 33/33 | SUCCESS |
| dn_fire_edge | sc_fire_edge 28/28 | SUCCESS |
| dn_embers | sc_embers 19/19 | SUCCESS |
| dn_fire_weather | sc_fire_weather 25/25 | SUCCESS |
| dn_red_sun | sc_red_sun 11/11 | SUCCESS |
| dn_steady_works | sc_hot_wall 24/24, sc_fan 28/28, sc_fire_orders 27/27, sc_blast 18/18 | SUCCESS |
| dn_steady_front | sc_black 18/18 | SUCCESS |
| dn_turn_north | sc_plumes 23/23, sc_ash 38/38, sc_whole_fire 26/26 | SUCCESS |
| dn_calm_air (04:54) | sc_cover 26/26, sc_breathing 33/34, sc_shelter 19/19, sc_shimmer 27/27 | MOD FAILURE, classed SITE |
| sc_settings (05:12, last: it taints the process) | sc_settings 16/16 | SUCCESS |
| dn_calm_air (05:21, restarted ArchBig, scene at bc6367fed8d) | sc_cover 26/26, sc_breathing 35/35, sc_shelter 19/19, sc_shimmer 27/27 | SUCCESS |

All 17 stage-6 checks: PASS [measured]. Run folders: `D:\ClaudeWork\rimmandrake\scratch\scene_runs\20261205T04*` and
`20261205T05*`; every row names its own folder.

### The one failure, and its repair (the mod did not change)

- sc_breathing `weather_distress` read FAIL (wu's dose 0). wu was read on its start cell (16, 15), 8 cells east of its
  weather cell (8, 14), at the comparison; the bank's smoke stood at its cell (0.319). The scene gated u, m, g, ou and gu
  on their cells, never wu. Class SITE (outcome APPARATUS FAULT).
- Repair bc6367fed8d: staged row `staged_weather_held` (wu on (8, 14), that cell's smoke over 0.013) gates
  `weather_distress`; plant `weather_no_dose`. Planted readings: the plant reads FAIL; the 04:54 run re-decided reads
  INVALID (not FAIL); red-seen T_SCENE_DECISIONS under `red_seen_weather_dose.patch`. Real reading: the 05:21 run on a
  restarted ArchBig, wu on (8, 14), dose 0.046, 35/35. Why the first wu never walked is unknown (no log line names it;
  pawns are generated anew each run).

## Owed cases

- **F1_fire_edge_bare_break**: no in-game check can see the inert plant (replaced by F1b and F1c); a bare break holding
  is decided live by sc_fire_edge, 28/28 PASS on this build.
- **F8_smoke_off_ignored_settings_suite**: sc_settings sees it (its `smoke_off` row); 16/16 PASS on this build.
- **Lane 1 `cover` UNSETTLED**: sc_cover decides it live, 26/26 PASS (twice).
- **sc_air_and_escape** (unrun.jsonl): removed from the test table at aa666b93; sc_black and sc_whole_fire decide its
  rows. No row is owed.

## Pipeline defect fixed in this run

- RIMMANDRAKE_RUN_WALK_REBUILD_ON_NAMED_GAME_NOT_PINNED: walk_stage.py ran walk_stage.json's rebuild step on its
  pinned `--game ArchSmall` while the walk was staged on ArchBig (NO_GAME). Fix cfa07d48cede (on_game; promise
  a-rebuild-runs-on-the-named-game; test red before, green after); its fresh reader added a CLI-level test 2e7ea6fc0b9.

## The walk save

`C:\Users\Mandrake\AppData\LocalLow\Ludeon Studios\RimWorld by Ludeon Studios\Saves\IGNITION_0.1.0_WALK_REBUILT_20261205_054836.rws`
on ArchBig (rebuilt on this build by walk_stage.py; 4 stations captured; tick 13923). ArchBig's Saves folder was backed
up first (`D:\ClaudeWork\backups\archbig_saves_20261205_ign_v3`). walk_stage reads NOT READY for one reason that is not
Ignition's: EnvironmentalHazards' gnaw job throws on wild Krannocks under 1.7 (filed
RIMMANDRAKE_FIX_KRANNOCK_GNAW_JOB_NRE_ON_ONE_SEVEN), so the save is not yet renamed to IGNITION_0.1.0_WALK_LABELLED and
no look cells were recorded.

## The fresh judge's look

Not run: `judge_beside.py look Ignition live_game --scene sc_plumes_big_fire` refused at its mod-built gate
(build_state.md older than 3665499ad7). The page must be read by a run that did not write the batch fix; this session
wrote it. Filed RIMMANDRAKE_READ_IGNITION_BUILD_STATE_SINCE_BATCH_FIX. The plumes bar is decided by sc_plumes (23/23).

## Strange things

Six rows in `strange.jsonl`: two filed (the Krannock exception; the build_state read), four explained (the apparel
faction log lines from staging, the wu staging, the walk rebuild game, the 1.7 game build).

## What the reader says

At 6:05 AM PST one reason was left: "in-game check sc_breathing: the scene verdict ledger reads NO VALID RUN". Measured
cause (continuation, 2026-12-05): `read_ingame_exit` gave `SV.exit_veto` the rows' `mod_sha` (d51d4b67e6e) as the build,
so the passing rerun (scene_runs `scn_58632f67ec3d:run_c77c6e794b`, build bc6367fed8d) read OTHER BUILD (the change
touches sc_breathing.py: the SITE repair itself) and only the classed 04:54 run (`scn_066f63b4d58a:run_b18ab84dae`,
APPARATUS FAULT) stood. Fixed test first: `maturation.ledger_build` reads a row that carries `repair` at its repair commit
(promise exit-reads-a-repaired-scene-at-its-repair-commit, `selftest_scene_verdicts.py`, red on the parent with this exact
reason, green on the fix). Four rows of the 04:54 run were corrected in place (`corrected` on each): the driver's row
script had written the scenario's MOD FAILURE on every member.

## Exit

```
ingame_rows: {sc_turning_wind: pass, sc_fire_edge: pass, sc_embers: pass, sc_fire_weather: pass, sc_fire_orders: pass, sc_hot_wall: pass, sc_plumes: pass, sc_shelter: pass, sc_breathing: pass, sc_cover: pass, sc_fan: pass, sc_blast: pass, sc_ash: pass, sc_black: pass, sc_red_sun: pass, sc_shimmer: pass, sc_settings: pass}
strange_open: 0
savegame: C:\Users\Mandrake\AppData\LocalLow\Ludeon Studios\RimWorld by Ludeon Studios\Saves\IGNITION_0.1.0_WALK_REBUILT_20261205_054836.rws
exit_met: false
```
