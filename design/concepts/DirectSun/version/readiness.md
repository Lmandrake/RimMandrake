# DirectSun 0.1.0 pipeline readiness

Read 2026-12-05 between 6:05 PM and 6:50 PM PST, by the BENCH helper of item
`RIMMANDRAKE_PREPARE_DIRECTSUN_BY_HAND_SO_THAT_IT_CAN_ADVANCE` (no mod build, no deploy, no game). The route is from where
DirectSun stands (Designer, Stage 1, concept tree locked 2026-11-29 at `57ab1a2092`) through the version lock,
preflight, the bundle's build (`bundle_0_1_0.md`), the blind round, the live plan, in-game acceptance and his walk.
The past faults read against it: `design/specs/2026-12-05-in-game-acceptance-grill/adversary.md` and
`design/specs/2026-12-05-graffiti-adversary/predictions.md`.

## Verdict

**NOT READY** (2026-12-05 6:50 PM PST). One row reads BLOCKS: the blind round's judge room and the Stage 6 build
identity read only `src/RimMandrake/<Mod>`, and DirectSun has no such folder
(`RIMMANDRAKE_READ_HOMED_MOD_IN_JUDGE_ROOM_DEPLOY`). The judges of Stages 4 and 5 would see none of DirectSun's code,
and every Stage 6 look reads COULD NOT LOOK. Stages 1 to 3 have no BLOCKS.

The smallest acts that make it READY:

1. Land `RIMMANDRAKE_READ_HOMED_MOD_IN_JUDGE_ROOM_DEPLOY`: the judge room fix is written and tested
   (`homed_room.patch`, `git apply` it); `deployed_commit` and `loaded_build` read each home, red first. One run.
2. In the same sitting, recalibrate the four judge briefs that the edit resets:
   `python3 src/RimMandrake/rimflow/refusal_contract.py calibrate --model blind_round,live_game,code_fix,repaired_check`
   (paid; Graffiti's prep ran the same call). Then `calibrate --no-run` reads CALIBRATED for the four.

The Conductor may instead switch DirectSun on now for Stages 1 to 3 only. The block is at Stage 4, after the bundle's
build, and the fix can land while the build runs. That is the Conductor's call, not this page's.

The one command that switches DirectSun on: `./pipe on DirectSun --why "<reason>"` (the Conductor).

What happens then (read from the code and `maturation.py next DirectSun`, 2026-12-05):

- The tick locks Design Version 0.1.0 (`maturation_autonomy.autolock_and_land`, one landing). Today the lock is refused
  only because the switch is off.
- The designer exit moves the mod to Preflight (Stage 2). The exit tests `order`, `version` and `hold` pass today.
- At Stage 2 the tick launches nothing. With no `version/preflight.json` it reads `blocked`, and the mod is listed for
  the Conductor (no steward launches since `6a6e084d37`). **The first run is the Conductor's preflight launch**: one run
  that does `python3 src/RimMandrake/rimflow/maturation.py lock-bars DirectSun`, writes `version/test_table.json` (each row
  declares its parts in the form of `replay/replay_directsun.py` `KEYS`, never the mod), and writes
  `version/preflight.json` by a throwaway program, as `design/concepts/Graffiti/version/pilot_throwaway/` did. Each
  refusal routed to Stage 3 lets the exit pass (`maturation.read_preflight_exit`).
- At Stage 3 the tick launches the builder on `bundle_0_1_0.md`. One worker holds the version from step 1 to step 8.

## What one fix sends back

Measured 2026-12-05 with the real `rerun_relation.py` (this clone, with the code-home reader of `cd6c3ba6d3`), through
`replay/replay_directsun.py`. The 21 live scenes of `../scenes.json` and 8 offline checks are each declared in their
planned form (six hub files plus the files their keywords name), and each fix is one commit in a throwaway repository.
**One typical fix sends back 29 of 29 checks (21 live, 8 offline): the median of 11 fixes.** The 8 fixes in a hub file
(the two switch-offs, the recompute spread, the mountain layer, the light-share math, the dash, the readout and the
glare) send back 29. Three leaf fixes send back fewer: a crown file 9, the panel's light share 8, the Forge's air-heat
def 1. The reading is in `replay/reading.json`.

So every hub fix lands before the counted pass (bundle steps 2 to 4), and the fixes after a pass go as one batch.
Before this pass, `rerun_relation.py` read DirectSun as `src/RimMandrake/DirectSun` (absent). A change in
CreatureBehaviors then related to no check of DirectSun, so a whole-mod check stayed PASS after a change (measured on
the parent of `cd6c3ba6d3`: "a whole-mod check, and nothing under the mod changed").

## Readings in path order

| Component | Evidence in this pass | Reading |
| --- | --- | --- |
| Holds and switch | `./pipe why DirectSun`: OFF by pipe (act ct_000303, 2026-11-28), design text only, until this page reads READY. The reason still holds: this page reads NOT READY. Not in the owner-hold list (`mod_owner_hold.py show`). Stillsand, Contagion and Fever Wood are held; no step stages their content. The advancing-list rule ended 2026-12-05. | Looked. `RIMMANDRAKE_SWITCH_ON_DIRECTSUN_WHEN_READINESS_READS_READY`: on path, the Conductor's act. |
| Where the code is | DirectSun has no mod folder. Before this pass `mod_built.py` read "the mod has no source folder", `game_build`, `run_diff`, `rerun_relation.py` and `small_list.py` read nothing. Repaired: `../code_home.json` names the seven homes and their `only` lists, and those five readers read it (`cd6c3ba6d3`, `2be3edefaf`; tests red then green in `selftest_mod_built.py`, `selftest_stage_three_needs_runtime.py`, `selftest_rerun_relation.py`, `selftest_walk_small_list.py`). `mod_built.py check DirectSun` now reads NOT BUILT with 3 faults (`locked_bars.json`, `test_table.json`, `build_state.md` absent), no DLL fault; `game_build`: built, all 7 homes. | Looked. Prediction: a new file outside `only` is outside the mod. The bundle's first rule says so. |
| Version lock (Stage 1 exit) | `maturation.py next DirectSun`: `locked` refused only because the switch is off; `VERSION.json` state open. | Looked. The tick does it at `pipe on`. |
| Preflight (Stage 2) | No `preflight.json`, no `test_table.json`, no `locked_bars.json`. No program writes a preflight for every mod; each mod had a throwaway. | Looked. The Conductor's launch (above). Not a ticket: it is the stage's own hand step today. |
| Small list | `version/small_list.json` written this pass (tier with biomes, Solar Mirrors, FlowWorks, Luminous Pigment, the camera mod and Character Editor). `small_list.py check --mod DirectSun` on SteveDesktop: FAIL "missing mandrake_rm_solarmirrors" (not installed in this machine's game); 0 faults with Solar Mirrors simulated as installed. | Looked. Install Solar Mirrors in the game that takes the live pass (bundle step 9). |
| Bundle build (Stage 3) | `report_cards.py show DirectSun`: Offline build open (the 3 faults above). The plan's new work is not built (mountain layer, light share, readouts, rows). 5 KEEP tickets on `bundle_0_1_0.md`. CreatureBehaviors names 1.6 only. Steve1 and Steve2 FREE (`game_lock.py query all`, 6:44 PM PST). | Looked. The builder's work. |
| Offline tests | No test table yet. The plan's offline harness (real code against a fake game) does not exist; bundle step 1 builds it first. | UNMEASURED: nothing to run. |
| Declarations and reruns | Measured above: 29 of 29. | Looked. The cost is the order of the work, not a defect. |
| Judge briefs | `refusal_contract.py calibrate --no-run` (6:44 PM PST): `blind_round`, `live_game`, `code_fix`, `repaired_check`, `coverage_judge` CALIBRATED. This pass first changed `judge_beside.py` and moved the four rows' hash from `e69450e7b229` to `c6a178bf335e` (UNTESTED). It reverted that change (`5a0f0fc001`) so that Graffiti's judges stay calibrated. | Looked. Any edit that `judge_beside.py::prepare,look` reaches resets the four rows: read `calibrate --no-run` before Stage 4 and Stage 6. |
| Blind round (Stages 4 and 5) | `judge_beside.build_room` (step 2) and `expand_after_lane_one` copy only `src/RimMandrake/<Mod>`; the blind round builds its room there (`judge_beside.py` about line 2058). For DirectSun the room holds no code. | **BLOCKS**: `RIMMANDRAKE_READ_HOMED_MOD_IN_JUDGE_ROOM_DEPLOY`. |
| Live plan and live gate | No `live_plan.md`. Bundle step 7 writes it after the scenes (step 6). | Looked. As planned. |
| Raids in tests | `raid_pause.py`: paused. No DirectSun scene stages a raid (`../scenes.json`). | Looked. |
| Early look | `../plan.md` now carries `Early look: 0.1.0` (`early_look.py mark`, this pass): the drawn band, the overlay and the readouts are pictures. | Looked. |
| In-game acceptance (Stage 6) | `judge_beside.deployed_commit('.', 'DirectSun', 'HEAD', ...)` raises `CouldNotLook: the commit has no deployed payload for DirectSun` (measured). `loaded_build.loaded`, `build_match._mod_src_dir`, `maturation._src_dir` and `maturation_rescue.read_nudges` also read one folder. Against the grill's root causes (`adversary.md` Part 3): hub fixes come before the counted pass (bundle steps 2 to 4); the early look is marked; the shade grid's freeze (`RIMMANDRAKE_SPREAD_SHADE_GRID_RECOMPUTE_OVER_ITS_INTERVAL`) is fixed before the pass, not found by it. | **BLOCKS**: the same ticket. |
| Shade grid freeze | `RM_MapComponent_ShadeGrid.Recompute` still recomputes the whole map in one tick (read 2026-12-05). 76.5 and 82.5 ms max call measured 2026-12-03. | Mod work, bundle step 3. Not a pipeline ticket. |
| Walk brief and his walk | No `walk_stage.json`. L2 of `DIRECT_SUN_LIVE_VERIFY_ANGLE_NOT_BIOME` is his tuning sitting. Only he passes the walk. | NOT ON PATH as a block. |
| Where Direct Sun ships | His open question. `SUNSHADE_MIGRATE_MOVE_NOT_CHANGE` stays blocked on his decision, and now also waits until 0.1.0 passes. | NOT ON PATH. |

## The tickets of DirectSun

48 open items match Direct Sun, the shade grid, the dash or SunAndShade (read 2026-12-05 with `model.replay`). Each is
sorted on `bundle_0_1_0.md`: 5 KEEP for the bundle's one worker, 0 DROP, and the rest NOT ON PATH or not DirectSun
work. Changed in this pass: the dash ticket's home is `mod:DirectSun` (it was `mod:Contagion`), and it is blocked on
the switch like the other kept tickets; the scenes ticket notes 17 missing entry points (16 at filing).
