# Ignition 0.1.0, in-game acceptance visit 1 (ArchSmall)

Driver: rm-detached-bench-rimmandrake-drive-ignition-in-game-accep-1796403543, item
RIMMANDRAKE_DRIVE_IGNITION_IN_GAME_ACCEPTANCE_VISIT_ONE, 2026-12-04, 9:00 to about 11:00 AM PST. The mod did not change
in this visit.

## Why this visit ran every scenario

The brief counted 0 checks to run (17 carried PASS rows). The exit reader refused 15 of them: the scene verdict ledger
read ZERO, because the morning pass's runs named build shas that origin/main never held (local commits that a landing
replayed under new hashes). So each of the 10 scenarios ran once more, on a published commit.

Pipeline repairs made first (none touches the mod):
- afca7982: `scene.py accept` refuses UNPUBLISHED when origin/main does not hold the starting commit. Test
  `t_unpublished_start_is_refused`: red before the fix, green after.
- afca7982: 13 early rows of 2026-12-03 19:09 PST restamped `before_visit` 2 -> 1. They were stamped while the
  early-look grid key made visit_1 read as driven; da189f22 fixed the stamp code, not the rows. Before the restamp they
  outranked every later row, and sc_breathing read a stale FAIL.
- ee6c8e11: `game_defs.read_ours` walks our source through an extended-length path under Windows (below).

## What ran

All 10 scenarios of the dense live plan ran once on ArchSmall (RimWorld 1.6.4871 rev590). They used the Ignition small
list (tier `mods__mandrake_rm_ignition__mandrake_rm_biomes__ray1203_simplecamerasetting__void_charactereditor`, 17
mods) and Ignition mod hash sha256:1482cb86. Each run started from a published commit (be21f0e4, af0b047e), and the
judge read SUCCESS every time [measured]:

| scenario | checks (rows PASS) |
|---|---|
| dn_turning_wind | sc_turning_wind 33/33 |
| dn_fire_edge | sc_fire_edge 28/28 |
| dn_embers | sc_embers 19/19 |
| dn_fire_weather | sc_fire_weather 25/25 |
| dn_red_sun | sc_red_sun 11/11 |
| dn_steady_works | sc_hot_wall 24/24, sc_fan 28/28, sc_fire_orders 27/27, sc_blast 18/18 |
| dn_steady_front | sc_black 18/18 |
| dn_turn_north | sc_plumes 23/23, sc_ash 38/38, sc_whole_fire 24/24 |
| dn_calm_air | sc_cover 26/26, sc_breathing 34/34, sc_shelter 19/19, sc_shimmer 27/27 |
| sc_settings | sc_settings 16/16 |

The run folders are `D:\ClaudeWork\rimmandrake\scratch\scene_runs\20261204T09*` and `20261204T10*`, and every row names
its own folder. 18 rows are in `rows.jsonl`: the 17 stage-6 checks, plus sc_whole_fire (a walk bar, owed from the road
back).

### Failures and repairs in the sitting

- The first dn_turning_wind run read COULD NOT LOOK (APPARATUS FAULT, class HARNESS). Under python.exe,
  `game_defs.read_ours` walked a RimStarWars Armoury def whose path is 268 characters from this clone, which is past the
  Windows path limit. The fix at ee6c8e11 walks through an extended-length path (`long_path`). Test
  `t_our_source_reads_past_the_windows_path_limit` was red before the fix and green after. On the real tree under
  python.exe the read gave ERR before the fix and 9493 defs after. The run was repeated: SUCCESS 33/33.
- sc_settings: the test table's command (`python3 validation.py --scene sc_settings`) cannot reach the bridge from WSL.
  The run used `python.exe scene.py accept .../sc_settings.py`, as every earlier run did. Recorded as a polish line on
  `make_test_table.py`.

## Owed cases

- **F1_fire_edge_bare_break**: the in-game check would not have seen it, and no test could. The blind challenge itself
  found the plant inert (`lane2/planted_results.jsonl`: Plan() returns early for a bare target, so bare cells never
  link). It was replaced by F1b and F1c. The behaviour it aimed at, a bare break holding, is decided live by
  sc_fire_edge (28/28 PASS on this build).
- **F8_smoke_off_ignored_settings_suite**: the in-game check sees it. sc_settings' `smoke_off` row reads head-height
  smoke with every switch off. The live plant `all_off_but_smokeAndVentilationEnabled` gives the same in-game result
  as F8 (smoke is made although the switch says off): `smoke_off` FAIL (smoke 0.05 to 0.18 round the fire) and every
  other row PASS. Run folder `20261204T102322_sc_settings_ArchSmall_22420`. The real build reads PASS (0.0).
- **Lane 1 `cover` UNSETTLED** (no offline kernel for smoke line-of-sight): sc_cover decides it live, 26/26 PASS in
  dn_calm_air on this build.
- **sc_whole_fire** (unrun.jsonl): ran in dn_turn_north, 24/24 PASS; its row is in rows.jsonl.
- **sc_air_and_escape** (unrun.jsonl): removed from the test table at aa666b93. Each of its rows repeated a decision of
  sc_black or sc_whole_fire (live_plan.md). No row is owed.

## His early look (5:42 AM PST 2026-12-04)

His look ran on ArchBig under RimWorld 1.7 (our mods are for 1.6) and at dawn. This visit measured on 1.6. About 800
ticks into the walk save, the whole map's sky reads 98 percent red (skyRedness 0.98, palDensity 0.99). Cause:
`RM_SkyKernel.PallDensity` takes the densest radius-6 disc anywhere on the map, and `RednessScale` is 0.25, so one local
bank saturates the whole sky. The smoke then takes the tint and shows as an orange glow ring round the fire, not as a
grey plume (`screenshots/whole_fire_red_sky_tick1403.png`). That fits all three of his points: everything red, smoke
pale or missing, a plume shrinking as a circle. Filed as RIMMANDRAKE_TAME_IGNITION_RED_SKY_SO_SMOKE_READS_GREY. It is a
look call for his walk (theme and UI), and the right answer, map-wide or light-path redness, is a design choice. The
hover word ("smokey") went to the next-version list.

## The walk save

`D:\ClaudeWork\rimmandrake\instances\b\Saves\IGNITION_0.1.0_WALK_LABELLED.rws` holds the dn_turn_north stations (whole
fire, plumes, ash) at tick 603, with three sign books and the grid key `grid_key.md`. walk_twins: 3 signs, 0 aftermath.
Look cells are recorded in `design/concepts/Ignition/look_cells/`. Builder:
`src/RimMandrake/Ignition/northstar/walk_turn_north.py`, which walk_stage.json's rebuild step now names; the old step
passed `--save` to validation.py, which does not take it. The Saves folder was backed up first, to the agent store
`backups/archsmall_saves_20261204_ign_v1`.

## Exit
```
ingame_rows: {sc_turning_wind: pass, sc_fire_edge: pass, sc_embers: pass, sc_fire_weather: pass, sc_red_sun: pass, sc_hot_wall: pass, sc_fan: pass, sc_fire_orders: pass, sc_blast: pass, sc_black: pass, sc_plumes: pass, sc_ash: pass, sc_cover: pass, sc_breathing: pass, sc_shelter: pass, sc_shimmer: pass, sc_settings: pass}
strange_open: 0
savegame: D:\ClaudeWork\rimmandrake\instances\b\Saves\IGNITION_0.1.0_WALK_LABELLED.rws
exit_met: true
```
