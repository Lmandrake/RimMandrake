# Quiet saved ranges — complete production evidence

Item: `RIMMANDRAKE_BUILD_QUIET_TEST_MAPS_SAVED_AFTER_REHEARSAL`.
Scope: Parts A and B of `design/specs/2026-12-10-lean-live-visits/design.md`.
Fleet migration is Part G and the separate item
`RIMMANDRAKE_PORT_EVERY_MOD_SCENE_TO_LIBRARY_AND_RANGE`.

## Current production evidence (2026-12-11, ArchSmall)

Both UtilityCreatures and Ignition completed full saved-range rehearsals and the
current eight-check live site proof passed on `ArchSmall`. Rehearsal measures
whether each scene instrument produces a reading and saves the quiet range; it
grants no mod acceptance verdict.

- **Ignition eight-check live site proof (`ignition-site-proof-2026-12-11.json`)**:
  `python3 src/RimMandrake/Utils/prove_quiet_range.py --game ArchSmall --mod Ignition --out /home/mandrake/rm/runs/conductor_jobs/0e5262d791754c59ac90703791703957/ignition-site-proof.json`
  returned `PASS` (8 of 8 checks true): `fire_scene_rehearsed_and_saved`,
  `time_pinned_while_ticks_run`, `temperature_pinned`, `saved_range_reloads_quiet`,
  `opening_front_is_named_site` (`SITE` naming `Fire48299`),
  `pins_do_not_cross_game_reload`, `declared_disturbance_unpins`, and
  `saved_range_has_no_forced_weather`. Both isolated proof saves
  (`RM_Range_Ignition_SITE_PROOF.rws`, SHA-256
  `0670f84d5407249c3ed7c330dbaa6c247fac0ebcdb482125200bd37242ec7ded`, and
  `RM_Range_Ignition_SITE_PROOF_PINS.rws`, SHA-256
  `2ac592dbaa7fe5f955347d2ea7f5343284305dab6cce60a6e8e61d4206f328ef`) matched
  disk after completion.
- **Ignition full 13-scenario / 27-bar rehearsal (`ignition-rehearsal-complete.json`)**:
  `python3 src/RimMandrake/Utils/range_live.py rehearse Ignition --game ArchSmall --speed Ultrafast`
  returned `COMPLETE` on fingerprint
  `654e8f00297a8e39f7a09523a5766a424709c7fc56f60c55280bac7167651e34` (5 control
  renewals, 17 of 17 clean 250-tick Normal nulls: pre-stage, pre-save,
  before-first-scene, 13 post-scene restores, and post-final-load). Saved range:
  `/mnt/d/ClaudeWork/rimmandrake/instances/b/Saves/RM_Range_Ignition.rws`
  (SHA-256 `fefcded825d692cb3a270f78f45501fd215460f968f28413f47fba33c8b23360`,
  verified on disk). `python3 src/RimMandrake/Utils/range_live.py check Ignition`
  reads `OK`.
- **UtilityCreatures full 4-scenario / 25-bar / 7-check rehearsal (`utility-rehearsal-complete.json`)**:
  `python3 src/RimMandrake/Utils/range_live.py rehearse UtilityCreatures --game ArchSmall --speed Ultrafast`
  returned `COMPLETE` on fingerprint
  `6a13dad5a52563cc258c033935134bdb109c8c32586eb52201b651bf4570ba66` (2 control
  renewals, 8 of 8 clean 250-tick Normal nulls). Saved range:
  `/mnt/d/ClaudeWork/rimmandrake/instances/b/Saves/RM_Range_UtilityCreatures.rws`
  (SHA-256 `aee1ac770acf7a333414d04c26beb032dd2c14109f61e26d0c242725e2080a79`,
  verified on disk). `python3 src/RimMandrake/Utils/range_live.py check UtilityCreatures`
  reads `OK`.

## Live defects caught during rehearsal and fixed test-first (commit `c2b81360b717`)

1. **Green-room Ancient Danger auto-pause (`src/RimMandrake/Utils/stage_map.py`)**:
   during UtilityCreatures `command_yard` at tick 39367, a green-room colonist
   on map 0 walked near an Ancient Danger and fired a `ThreatBig` letter that
   auto-paused map 1 (`automaticPauseMode=MajorThreat`). `stage_map.provision`
   now vanishes non-colonist pawns, clears hazards in disjoint 100-square chunks
   outside the colonists' box, and unfogs map 0
   (`selftest_stage_map_terrain.py::check_provision_clears_green_room_hazards_outside_colonists`,
   10 of 10 green).
2. **UtilityCreatures bay pinning and mid-scene reload (`src/RimMandrake/UtilityCreatures/range_scenes.py`)**:
   the post-load null caught an unpinned feller chopping `Plant_TreeOak28138`
   during the 250-tick null interval, and `RangeScene.reload()` re-armed range
   pins without `driver=session.id` or `calm_profile`. `stage()` now pins each
   bay cast under `jawa/pen_pin`, `read()` releases only the active bay, and
   `reload()` leaves `calm_profile` before saving and re-arms both pins and
   `calm_profile` with `driver=session.id`
   (`selftest_utilitycreatures_range.py`, 8 of 8 green).

## Offline acceptance and skills

- `src/RimMandrake/Utils/selftest_scene_range.py`: 43 of 43 green, including
  planted fire/hostile/weather null failures naming interferers, clean null pass,
  planted def fingerprint invalidation, firebreak separation, and `report_cards.py live-gate`.
- `src/RimMandrake/Utils/selftest_stage_map_terrain.py`: 10 of 10 green.
- `src/RimMandrake/UtilityCreatures/selftest_utilitycreatures_range.py`: 8 of 8 green.
- `src/RimMandrake/Ignition/selftest_ignition_range.py`: 26 of 26 green.
- Boundary page: `design/specs/2026-12-10-quiet-range/boundary.md`.
- Upgraded skills: `skills/rimbridge/SKILL.md`, `skills/rimworld-live-review/SKILL.md`,
  `skills/live-debugging-proof-harness/SKILL.md` (`.claude/skills/live-debugging-proof-harness/SKILL.md`),
  and `skills/rimworld-load-round/SKILL.md`.
- Historical diagnostics and prior stopped-run artifacts from 2026-12-10 remain
  in this folder alongside the 2026-12-11 complete records.
