# Ignition 0.1.0, in-game acceptance visit 2 (ArchSmall)

Driver: item RIMMANDRAKE_DRIVE_IGNITION_IN_GAME_ACCEPTANCE_VISIT_TWO, 2026-12-04, 3:12 PM to about 5:35 PM PST. The mod's
shipped code (Source, Defs) did not change in this visit: every row names mod source c3c3acddd83, Ignition hash
sha256:e6504f22.

## Why this visit ran every scenario

`build_match.py check --mod Ignition` (3:15 PM PST) read 17 of 17 checks to run: each test-table entry changed since
0cff8e86 (c3c3acdd narrowed the declared reads), and the mod changed (b7f57b81 ash eligibility; c98c4c4f, cc57935b,
878e9d09 the sky).

## What ran

The 10 scenarios of the dense live plan, once each, on ArchSmall (RimWorld 1.6.4871, Version.txt rev590), the Ignition
small list `mods__mandrake_rm_ignition__mandrake_rm_biomes__ray1203_simplecamerasetting__void_charactereditor` (17 mods,
all five DLC). The deploy matched the repo (`game-repair`: nothing to deploy). Run folders:
`D:\ClaudeWork\rimmandrake\scratch\scene_runs\20261204T1518*` to `20261204T1644*`; every row names its own folder.

| scenario | checks (rows PASS) | outcome |
|---|---|---|
| dn_turning_wind | sc_turning_wind 33/33 | SUCCESS |
| dn_fire_edge | sc_fire_edge 28/28 | SUCCESS |
| dn_embers | sc_embers 19/19 | SUCCESS |
| dn_fire_weather | sc_fire_weather 25/25 | SUCCESS |
| dn_red_sun | sc_red_sun 11/11 | SUCCESS |
| dn_steady_works | sc_hot_wall 24/24, sc_fan 28/28, sc_fire_orders 27/27, sc_blast 18/18 | SUCCESS |
| dn_steady_front | sc_black 18/18 | SUCCESS |
| dn_turn_north (first run) | sc_plumes 23/23, sc_ash 38/38, sc_whole_fire 23/24 | judge MOD FAILURE, classed SITE |
| dn_turn_north (after the repair, 4032ad37) | sc_plumes 23/23, sc_ash 38/38, sc_whole_fire 24/24 | SUCCESS, but TUNED (after sc_settings in the same process): counts for no bar |
| dn_turn_north (restarted ArchSmall, 3e3f9a33) | sc_plumes 23/23, sc_ash 38/38, sc_whole_fire 24/24 | SUCCESS, untainted: these rows count |
| dn_turn_north (17:47, scenes at e83b823d with the fresh reader's fix 7dae0914) | sc_whole_fire 25/25 | SUCCESS, stamped EXPLORED (the walk build ran in that process): counts for no bar |
| dn_turn_north (restarted ArchSmall, 18:04, e83b823d) | sc_plumes 23/23, sc_ash 38/38, sc_whole_fire 25/25 | SUCCESS, untainted: the last rows |
| dn_calm_air | sc_cover 26/26, sc_breathing 34/34, sc_shelter 19/19, sc_shimmer 27/27 | SUCCESS |
| sc_settings | sc_settings 16/16 | SUCCESS |

All 17 stage-6 checks: PASS [measured].

### The one failure, and its repair (the mod did not change)

- sc_whole_fire (the walk bar, stage 8) `mound_marks_payload` read FAIL: the marked steel stack at station (35, 17)
  stayed loose. Class SITE: the scene's OutsideHome fixture at (14, 11) covered x -6..34, so the stack stood in the home
  area, and since b7f57b81 ash keeps Moving Dunes' sand eligibility (nothing in the home area is buried; trap
  ash-burial-keeps-sand-eligibility). The mod did what plan.md says.
- Repair 4032ad37: OutsideHome at (19, 14) holds the 40 x 30 station whole. New offline check
  `AshPayloadOutsideHomeTests` in T_SCENE_DECISIONS: every scene's PAY cell lies under its OutsideHome rect. Red before
  the move (rc 1, `sc_whole_fire PAY (35, 17)`), green after (rc 0); red-seen recorded with
  `red_seen_payload_home.patch`.
- Planted reading: the pre-repair run of this sitting (payload in the home area) read FAIL; real reading: the rerun at
  4032ad37 read 24/24, mound_marks_payload `[[RM_Dunes_BuriedCache100751], [Steel73664], [], 73664]`. Both on the row's
  `repair`. The first run is classed APPARATUS FAULT in `scene_runs.jsonl` (scene_verdicts.py class).
- That rerun followed sc_settings in the same game process, and a JawaBench settings overlay taints the whole process: its
  receipt read TUNED. ArchSmall was restarted (5:13 PM PST) and dn_turn_north ran once more, clean
  (`20261204T171508`, 85/85). Its rows count. Lesson filed.

- The fresh reader of 4032ad37 found a gap that predates it: a refused sweep order could still pass
  `sweep_recovers_payload` if the ash uncovered the stack by itself. It fixed this at 7dae0914 (staged row
  `staged_sweep_started` plus a regression test) and flagged sc_whole_fire.py. T_SCENE_DECISIONS red-seen was recorded
  again after that edit. The clean 18:04 run read `staged_sweep_started` PASS: the sweep really starts.
- A 17:58 try was refused partway (GAME_RUNNING: something unpaused the game; no ledger line, cause unknown); the next
  try ran clean.

## Owed cases

- **F1_fire_edge_bare_break**: no in-game check could see it. The blind challenge found the plant inert (Plan() returns
  early for a bare target) and replaced it with F1b and F1c; the behaviour, a bare break holding, is decided live by
  sc_fire_edge, 28/28 PASS on this build (rows bare_* and break rows).
- **F8_smoke_off_ignored_settings_suite**: sc_settings sees it. Its `smoke_off` row reads head-height smoke with every
  switch off; visit 1's live plant `all_off_but_smokeAndVentilationEnabled` read FAIL on that row only. This build: 16/16
  PASS.
- **Lane 1 `cover` UNSETTLED** (no offline kernel for smoke line of sight): sc_cover decides it live, 26/26 PASS.
- **sc_air_and_escape** (unrun.jsonl): removed from the test table at aa666b93; sc_black and sc_whole_fire decide its
  rows. No row is owed.
- **sc_red_sun** (unrun.jsonl, the sky change of c98c4c4f): 11/11 PASS in dn_red_sun, and again in the walk build run.
  Captures looked at: the thick pall reddens the view; the clear sample reads grey-brown.

## His early look (findings that move no stage)

- "Everything is quite red": the map-wide red from a local bank was fixed at c98c4c4f (the sky follows the pall's cover
  of the map). In this visit's dn_turn_north captures the sky stays its own colour while the fire burns.
- "I don't see any smoke at all ... very pale and difficult to see": still seen. The bank over a big grass fire reads as
  an orange glow (the per-cell ground glow, cc57935b), and the downwind plume is faint at capture zoom though the probes
  read smoke. Filed for a fresh judge or his walk: RIMMANDRAKE_SHOW_IGNITION_PLUME_GREY_DOWNWIND_NOT_GLOW.
- "shrink into a circle" instead of "diffuse out and sparsify": visit 1 traced it to the red sky; not re-observed here
  (no capture covers a dying plume at play zoom). His walk at station 2 shows it.
- The hover word ("smokey"): on the next-version list (`version/next_version/README.md`).

## The fresh judge beside the game

Not run. `judge_beside.py look Ignition live_game` cannot reach a game on Archmagi: under WSL python3 it ends NO_GAME (rc
2), under python.exe it stops on `import fcntl` (rc 1). Filed: RIMMANDRAKE_ROUTE_LIVE_LOOK_TO_BRIDGE_FROM_WSL. On the way,
two records were brought up to date: `judge_look_scenes.json` captures now name the walk save's station rects
(149e9135), and `build_state.md` was read against the sky change by this run, which did not write it (e8318eb7; mod_built
read NOT BUILT on the stale page).

## The walk save

`D:\ClaudeWork\rimmandrake\instances\b\Saves\IGNITION_0.1.0_WALK_LABELLED.rws` on ArchSmall: the stations of dn_turn_north
(Whole fire, Plumes, Ash) and the new Red sky station, tick 603, four sign books, grid key `grid_key.md`. Built on the restarted, untainted process (stamps EXPLORED, tainted false); the first build of 4:44 PM PST was TUNED and was deleted. walk_twins: 4
signs, 0 aftermath. Look cells recorded. The Saves folder was backed up first (agent store
`backups/archsmall_saves_20261204_ign_v2`); visit 1's never-walked labelled save was renamed
`IGNITION_0.1.0_WALK_LABELLED_visit1.rws`. `walk_stage.json` lists the Red sky station.

## Strange things

Eight rows in `strange.jsonl`: two filed (the plume look; the live look route), six explained (Version.txt rev590 vs the
log's rev591; a waitalive job name reused by this driver; game-repair under waitalive refused by the run's own lock; the
save rename; the settings overlay that tainted the process; one GAME_RUNNING refusal).

## Progress log

- 3:16 PM PST: bridge of ArchSmall taken (gen 590). ArchSmall stopped; deploy matched; launched (99 s).
- 3:22 to 4:21 PM PST: the 10 scenarios (table above).
- 4:38 PM PST: rows written; sc_whole_fire SITE repair published (4032ad37) and rerun.
- 4:46 PM PST: walk map built; 4:55 PM PST labelled save kept.
- 5:00 PM PST: fresh judge refused (route), items filed.
- 5:13 PM PST: ArchSmall restarted (the TUNED taint); 5:22 PM PST clean dn_turn_north rows; 5:30 PM PST walk save rebuilt and labelled.

## What the exit reader says (`maturation.py next Ignition`, 5:23 PM PST)

One reason is left, of substance and not this run's: the visit-1 mod fix 0187fe65 was fixed by its reader at b7f57b81,
and b7f57b81 owes one fresh validator, a run that made neither fix, writing `fix_reviews.jsonl`. The brief gives that read
to the steward run that reads this visit; this run does not write that file. So `exit_met` reads false for that read
alone: every check row, the build match, the strange things and the savegame are met.

## Exit
```
ingame_rows: {sc_turning_wind: pass, sc_fire_edge: pass, sc_embers: pass, sc_fire_weather: pass, sc_red_sun: pass, sc_hot_wall: pass, sc_fan: pass, sc_fire_orders: pass, sc_blast: pass, sc_black: pass, sc_plumes: pass, sc_ash: pass, sc_cover: pass, sc_breathing: pass, sc_shelter: pass, sc_shimmer: pass, sc_settings: pass}
strange_open: 0
savegame: D:\ClaudeWork\rimmandrake\instances\b\Saves\IGNITION_0.1.0_WALK_LABELLED.rws
exit_met: false
```
