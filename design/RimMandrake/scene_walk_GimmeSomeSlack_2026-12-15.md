# GimmeSomeSlack: every stage-6 live check walked, shortened and put on a standing saved map (2026-12-15)

Run `RIMMANDRAKE_REPAIR_SHORTEN_AND_CHECK_EVERY_LIVE_TEST_OF_5`, on the user's order of 11:14 PM PST 2026-12-14 (quoted whole in
the run's brief): repair, shorten and check every live test, and move the tests to tightly controlled saved maps.
Game: ArchBig, held 02:53–04:08 PST, on the GSS small list (22 mods: GimmeSomeSlack, FlowWorks, MandrakePatches, Ignition,
LuminousPigment, HugeThings, the composed biomes, the five expansions). The calm test site was loaded before each baseline
and before each standing save was made (`test_site_saves.py load calm`).

Columns:
- **before**: the records of the 2026-12-14 sitting (`design/RimMandrake/gss_scene_sitting_2026-12-14.md`). Each check ran
  from its `GSS_SITTING_*` keeper save: a load of about 7 s, then the keeper wrapper's "scene stands" step of about 3 s,
  then the check.
- **after**: this run, on the check's standing save (`--standing` or `--load`). The wall includes the load.
- **paused**: `avg_over_time(rm_game_paused_frac[run])` from the telemetry. UNM means the run was shorter than the
  telemetry's 15 s step. The 2026-12-14 sitting recorded no paused share. A script-driven check keeps the game paused
  and advances its own clock, so 1.0 is the normal reading; a low share means the game ran unpaused (a colonist walk).
- **sees the picture**: whether the check itself decides on a picture (pixels or a judge), not only on state reads.

| check (test-table id) | verdict before | verdict after | runs today | wall before s | wall after s | paused after | standing save | sees the picture |
|---|---|---|---|---|---|---|---|---|
| sc_switch_off_ends | PASS | PASS | 6 | 6.7 (+7.1 load) | 6.1 | UNM | GSS_STAND_switch_off_ends | no: state reads |
| sc_switch_light | PASS | PASS | 7 | 6.8 (+7.0) | 7.0 | 1.0 | GSS_STAND_switch_light | no |
| sc_pole_icons_loaded | PASS | PASS | 6 | 5.6 (+7.2) | 5.7 | 1.0 | GSS_STAND_pole_icons | no |
| sc_pole_south_of_tree | UNMEASURED (shot row needs a judge) | same | 6 | 5.4 (+7.3) | 6.2 | UNM | GSS_STAND_pole_south_of_tree | the shot is taken; the judge look did not run (hold) |
| sc_no_roof_over_pole | PASS | PASS | 6 | 5.2 (+7.0) | 6.5 | 1.0 | GSS_STAND_no_roof_over_pole | no |
| sc_restyle_whole_line | PASS | PASS | 6 | 7.3 (+7.1) | 8.3 | 1.0 | GSS_STAND_restyle_whole_line | no |
| sc_look_menu_icons | UNMEASURED (shot row) | same | 6 | 7.5 (+7.1) | 7.3 | 1.0 | GSS_STAND_look_menu_icons | the icons are captured; the judge look did not run |
| sc_wall_lamp_looks | UNMEASURED (shot row) | same, 6 state rows PASS | 1 | 11.2 (+7.3) | 4.5 | 1.0 | none: builds (the placement is the claim) | judge look registered; did not run (hold) |
| sc_every_switch_off | PASS | PASS | 1 | 16.2 (+7.4) | 5.3 | UNM | none: builds (the build with every switch off is the claim) | no |
| sc_zero_four_switches_live | PASS | PASS | 1 | 9.3 (+7.4) | 4.6 | 1.0 | none: builds in three steps between switch flips | no |
| sc_fallen_wire_curve_look | UNMEASURED (FW_look_judged) | same, 7 rows PASS | 6 | 7.0 (+6.8) | 7.1 | 1.0 | GSS_STAND_fallen_wire_curve | judge look registered; did not run (hold) |
| sc_wire_jobs_live | PASS | PASS | 4 | 63.3 (+7.0) | 72 | 0.30 | GSS_STAND_wire_jobs | no |
| sc_shock_floor_live | PASS | FAIL on a shared map (SITE), PASS on its save | 12 | 33.4 (+7.2) | 7.2 | 1.0 | GSS_STAND_shock_floor | no |
| sc_zap_bodies_live | PASS | PASS | 6 | 32.9 (+8.2) | 7.3 | 1.0 | GSS_STAND_zap_bodies | no |
| sc_electrified_liquid_live | PASS | PASS | 6 | 34.2 (+7.5) | 8.5 | 1.0 | GSS_STAND_electrified_liquid | no |
| sc_ignition_wind_sway_live | not stepped (load refused by a pipe hold) | PASS 4/4 | 4 | none | 8.6 | 1.0 | GSS_STAND_ignition_wind | no |
| sc_cord_entry_pump | PASS | SUCCESS | 7 | 7.4 (+7.2) | 7.0 | 1.0 | GSS_STAND_cord_entry_pump | no |
| sc_stub_joins | PASS | PASS | 1 | 5.9 (+6.8) | 6.7 | 1.0 | GSS_OWNER_LOOK_20261116 (its own, unchanged) | no |
| P_GS1 on, P_GS2, sc_ship_ground_wire_snaps (gravship on) | PASS | PASS | 3 | 70.9 (+7.1) | 26.5 | 0.79–1.0 | GSS_STAND_gravship | no |
| P_GS1 off (gravship off) | PASS | PASS | 3 | 70.8 (+7.0) | 26.3 | 0.76–0.79 | GSS_STAND_gravship | no |
| P_GS3 (gravship off_autolink) | PASS | PASS | 2 | 104.8 (+6.9) | 26.2 | 0.64–0.79 | GSS_STAND_gravship | no |
| sc_launch_warns_snapping_wires (GS5) | PASS | UNRUN | 0 | 18.1 | none | none | none: fresh quicktest map each run | no |
| wire_clicks lone | PASS | PASS | 1 | not recorded | 7.1 | 0.91 | none: each trial builds its own poles (a 1 s build against a 7 s load) | no |
| wire_clicks severed | PASS | PASS | 1 | not recorded | 4.0 | 1.0 | none: as lone | no |
| station_048_rejoin | PASS | PASS | 1 | not recorded | 3.8 | UNM | its own save, then its build (unchanged) | no |
| close_020_stations | PASS | PASS | 1 | not recorded | 10.3 | 1.0 | builds the walk stations (unchanged) | no |
| live_wall_faces_station1_3 | SUCCESS (when a person loaded the walk save) | SUCCESS | 3 | not recorded | 6.1 | 1.0 | GSS_030_WALK_REBUILT_20261201_074844 (`--load`) | yes: pixel difference on the wall bands |
| live_cord_texture_station1 | SUCCESS (as wall faces) | SUCCESS | 3 | not recorded | 5.7 | UNM | GSS_030_WALK_REBUILT_20261201_074844 (`--load`) | yes: pixel share of the cord bands |
| sc_removal_consequence (M9b) | UNMEASURED | UNRUN | 0 | none | none | none | needs the bridge tier, without the mod | no |
| the dense proof, 177 rows (`proof_all.py --live --no-shots --skip-offline`) | 0 FAIL | 175 PASS, 2 FAIL (R3, R3b: HARNESS) -> fixed | 1 full, 5 aerial-block | 403.1 (P-FW) | 363.1 | 0.999 | the calm test site (`test_site_saves` calm), which it loads itself | no |

Seconds saved on one pass of the checks above `[measured]`:
- shock_floor 26 s, zap_bodies 26 s, electrified_liquid 26 s: the colonists are saved already parked, so the 25 s walk is gone.
- The three gravship flights 167 s (246.5 s to 79.0 s): the pre-launch ship is loaded, not authored on a fresh quicktest map.
- Each standing-save check skips the keeper wrapper (about 7 s load plus 3 s "scene stands") and pays one load of about 1 s
  plus the 251-tick settle: about 6 s on each of the ten small scenes.
- About 300 s a pass in all. The dense proof is 40 s shorter than the P-FW record, but this run did not change the dense
  proof's speed; the difference is the day's list and load.

Where the time still goes `[measured]`:
- **wire_jobs (72 s):** 45 s are four `jawa/order_pawn` calls in which the colonist does the link, unlink and retract jobs.
  That is the claim, so it stays.
- **The dense proof:** 137.6 s of its 363 s are bridge calls (2,332 `jawa/mod_settings_fields` AerialProbe round trips,
  30 s; 296 `jawa/safe_advance`, 46 s). About 225 s pass outside bridge calls, inside the blocks: the aerial block alone
  is 60–70 s wall against 25 s of calls.
- The time outside the calls lives in the shared runner (`validation_core.Bridge`, `proof_all`'s block harness). This
  run handed it to the run that reviews the shared runner code, `RIMMANDRAKE_DEEP_CHECK_OF_LIVE_TEST_CODE_FOR_WASTED_TIME`.
- The ~115 sleeps and long advances in the GSS test files add about 60 s of fixed sleeps over all files. Each one gives a
  frame after a camera move, or waits a documented sweep. None was removed on a guess.

Pauses removed: `_park_colonists` walked the colonists of the previous map before every `--standing` load (25 s), and walked
them only part-way on a fresh map. That walk is now inside the scene's stage, so it runs only when the scene is built. The
proof's save litter is pruned. Nothing else was removed: each remaining wait reads state that only a frame or a sweep makes.

## The checks that failed, read UNMEASURED or changed

### sc_shock_floor_live: FAIL on a shared map (cause SITE), PASS on its own save
- Reading: `SF1_unpowered_floor_harmless` read FAIL in the baseline walk: total 8 shock-floor cells, 4 live with the switch open.
- Theories:
  - H1 (SITE): `ST6_zero_four_switches_live`, run just before on the same map, leaves 4 RM_ShockFloor on a bare battery
    (`validation.py _st6_shock_floor`), and the probe counts live cells map-wide.
  - H2 (MOD): the open switch does not cut the floor's power.
- Five runs on a freshly loaded calm map: total 4, live 0, PASS 5/5. H1 confirmed, H2 refuted.
- The standing save removes the cause: each check loads its own map.
- On the standing save, a second fault showed: `SF1_live_floor_sparks` read FAIL twice (live 0 of 4, 2 ticks after the load).
  The cause is a code read: `RM_MapComponent_Aerial` fills its shock-floor, fallen-wire and liquid caches only on a grid
  change or its 250-tick sweep. A built scene gets the grid change at once; a loaded one waits up to 250 ticks.
- Repair (HARNESS): `standing.begin` advances 251 ticks after every load (`SETTLE_TICKS`; selftest red at 2, green at 251).
  After it: PASS 5/5 rows on every run.
- The mod's own lag (up to about 4 s of a dead floor after a load) fails test 1. It is one polish line, with no change.

### R3_sway_proxy and R3b_sway_looks_each_draw (dense proof): FAIL 4 of 4 runs (cause HARNESS), fixed
- Reading: `swayReason` cpu, `swayDraws` 0, vanilla wind 0.04–0.17.
- Theories:
  - R1 (HARNESS): the camera is off the spans. Refuted: `spanDraws` 2.
  - R2 (SITE): the window is not rendering. Refuted: the same frames drew the spans.
  - R3 (MOD): the mod draws no sway. Refuted by R4.
  - R4 (SITE): Ignition is on this list, and its wind law reads calm (`ignitionwind`: available, calm, vx=vz=0), so the span
    rests by design. Confirmed.
- The rows knew only the vanilla wind. The 2026-12-14 records had PASS on lists without Ignition.
- Repair: R3 accepts Ignition calm as it accepts "no wind"; R3b reads UNMEASURED/SITE under Ignition calm, as under no wind.
  Both rows now carry `spanDraws` and the Ignition read.
- After: in calm air R3 PASS and R3b UNMEASURED; with Ignition wind blowing, the aerial block read 37/37 PASS, sway drawn.

### live_wall_faces_station1_3 and live_cord_texture_station1: UNRESOLVED when run after another scene, fixed
- Both checks capture fixed rects of the 0.3.0 walk save, and neither loaded it. Run after another scene, wall faces read
  UNRESOLVED (diffs 4.45 and 11.43).
- With `--load` each check loads the walk save. Wall faces read SUCCESS twice (7.84 and 19.42, the same both runs);
  cord texture read SUCCESS twice.

### The picture rows that a judge decides (pole_south_of_tree, look_menu_icons, wall_lamp_looks, fallen_wire_curve_look)
- These rows stay UNMEASURED, as in the records: their scripts take the shot and leave the verdict to a judge.
- `judge_beside.py look GimmeSomeSlack live_game --scene sc_fallen_wire_curve_look` was refused by the user's hold:
  `card_look` is OFF, act ct_001040, "no new Claude start by a program until tonight's debugging sorts live testing out".
- Commands for when the hold lifts. Stage the scene first:
  - `python.exe -u src/RimMandrake/GimmeSomeSlack/validation_aerial.py --fallen-curve --standing`, then
    `python3 src/RimMandrake/rimflow/judge_beside.py look GimmeSomeSlack live_game --sha <published> --scene sc_fallen_wire_curve_look --restage "<that command>"`.
  - The same for `sc_wall_lamp_looks` (stage: `validation.py --scene scene_wall_lamp_looks`).

### sc_launch_warns_snapping_wires (GS5) and sc_removal_consequence (M9b): UNRUN
- GS5 starts a fresh quicktest map on every run. This run made no new maps, so GS5 has no standing save yet.
  Command: `python3 src/RimMandrake/GimmeSomeSlack/northstar/gravship_scene.py launch_warning`.
- M9b needs the bridge tier without the mod, which means a list swap and a relaunch. It was not run.
  Command: `python.exe src/RimMandrake/GimmeSomeSlack/validation_aerial.py --removal-check <save>` on that tier.

## The standing saves
- Each scene's standing save is the calm test site plus the scene's stage, saved by its own command with `--make-standing`
  (`northstar/standing.py`). For the gravship, `gravship_scene.py on --make-standing`.
- Each save reads HOLDS against `design/concepts/GimmeSomeSlack/version/keeper_contracts.json`
  (`keeper_check.py file <rws> --mod GimmeSomeSlack`): cast, stages, and quiet.
- Each is adopted in `design/concepts/GimmeSomeSlack/version/range_saves.json`, with a gzip copy in
  `design/concepts/GimmeSomeSlack/version/range_saves/`.
- Every check ran on its save at least twice with the same verdict. The test-table commands carry `--standing` or `--load`.
- A save that is missing on a game reads UNMEASURED/SITE, never a pass. To make it again, load calm and run the command with
  `--make-standing`.
- The gravship save also needs its sidecar (`scratch/gss_standing/GSS_STAND_gravship.json`, on the data root of the machine
  that made it). Without the sidecar the flight reads UNMEASURED, not a pass.

## Not seen
- The two judge looks, GS5 and M9b (above).
- The standing saves on any game other than ArchBig.
- The make path after the fresh reader's repair a15cd624d4, which refuses a save the game declined. Its selftest covers it;
  the four live reruns after the repair used saves made before it.
