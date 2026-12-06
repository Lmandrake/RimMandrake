# DirectSun 0.1.0 pipeline readiness

Read 2026-12-05 between 6:05 PM and 6:50 PM PST, by the BENCH helper of item
`RIMMANDRAKE_PREPARE_DIRECTSUN_BY_HAND_SO_THAT_IT_CAN_ADVANCE` (no mod build, no deploy, no game). The route is from where
DirectSun stands (Designer, Stage 1, concept tree locked 2026-11-29 at `57ab1a2092`) through the version lock,
preflight, the bundle's build (`bundle_0_1_0.md`), the blind round, the live plan, in-game acceptance and his walk.
The past faults read against it: `design/specs/2026-12-05-in-game-acceptance-grill/adversary.md` and
`design/specs/2026-12-05-graffiti-adversary/predictions.md`.

## Verdict

**READY** (2026-12-05 7:54 PM PST, read again by the BENCH helper of `RIMMANDRAKE_READ_HOMED_MOD_IN_JUDGE_ROOM_DEPLOY`).
No row reads BLOCKS. The one block of the earlier reading (6:50 PM PST, NOT READY: the judge room and the Stage 6 build
identity read only `src/RimMandrake/<Mod>`) is landed at `5818453838`, with the fresh reader's repair at `dbfee00f0c`:

- The blind round's room holds DirectSun's code from its homes: measured at `dbfee00f0c`, `build_room` for DirectSun
  copies 60 files, `RM_SunHeatMath.cs` among them, and no file of Creature Behaviors outside the `only` list.
- `deployed_commit` reads each home's deployed folder: measured at `dbfee00f0c` against the Mods folders of Steve1 and
  Steve2, it returns one payload hash (`sha256:0b2668e8d0…`) on both, not COULD NOT LOOK. Solar Mirrors is not deployed
  there; its part of DirectSun is C# only, so `deployed_commit` does not read it, but `loaded_build` judges its DLL:
  install Solar Mirrors in the game that takes the live pass (the Small list row).
- The six judge rows that hash `judge_beside.py::prepare,look` read CALIBRATED (`calibrate --no-run`, 7:40 PM PST):
  `blind_round`, `live_game`, `code_fix`, `repaired_check` (rows `da3f1119b1`) and `art`, `walk_brief` (`b95e1e5f58`).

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

Measured 2026-12-05 with the real `rerun_relation.py` (this clone, with the code-home reader of `58fcbefbb1`), through
`replay/replay_directsun.py`. The 21 live scenes of `../scenes.json` and 8 offline checks are each declared in their
planned form (six hub files plus the files their keywords name), and each fix is one commit in a throwaway repository.
**One typical fix sends back 29 of 29 checks (21 live, 8 offline): the median of 11 fixes.** The 8 fixes in a hub file
(the two switch-offs, the recompute spread, the mountain layer, the light-share math, the dash, the readout and the
glare) send back 29. Three leaf fixes send back fewer: a crown file 9, the panel's light share 8, the Forge's air-heat
def 1. The reading is in `replay/reading.json`.

So every hub fix lands before the counted pass (bundle steps 2 to 4), and the fixes after a pass go as one batch.
Before this pass, `rerun_relation.py` read DirectSun as `src/RimMandrake/DirectSun` (absent). A change in
CreatureBehaviors then related to no check of DirectSun, so a whole-mod check stayed PASS after a change (measured on
the parent of `58fcbefbb1`: "a whole-mod check, and nothing under the mod changed").

## Readings in path order

| Component | Evidence in this pass | Reading |
| --- | --- | --- |
| Holds and switch | `./pipe why DirectSun`: OFF by pipe (act ct_000303, 2026-11-28), design text only, until this page reads READY. This page reads READY since 7:54 PM PST: the switch is now the Conductor's act. Not in the owner-hold list (`mod_owner_hold.py show`). Stillsand, Contagion and Fever Wood are held; no step stages their content. The advancing list still gates the mod: read 2026-12-05 9:02 PM PST, `maturation.py next DirectSun` reads NOT ADVANCING (`mod_pipeline.advancing` names Pyrelands, ExplosiveKnockback, FlowWorks, GimmeSomeSlack, Graffiti and Contagion), so the record stays at Preflight with every exit test passing. Adding DirectSun is the owner's or the Conductor's act (`./pipe set mod_pipeline.advancing`). | Looked. `RIMMANDRAKE_SWITCH_ON_DIRECTSUN_WHEN_READINESS_READS_READY`: on path, the Conductor's act. |
| Where the code is | DirectSun has no mod folder. Before this pass `mod_built.py` read "the mod has no source folder", `game_build`, `run_diff`, `rerun_relation.py` and `small_list.py` read nothing. Repaired: `../code_home.json` names the seven homes and their `only` lists, and those five readers read it (`58fcbefbb1`, `6dcb9844d2`; tests red then green in `selftest_mod_built.py`, `selftest_stage_three_needs_runtime.py`, `selftest_rerun_relation.py`, `selftest_walk_small_list.py`). `mod_built.py check DirectSun` now reads NOT BUILT with 3 faults (`locked_bars.json`, `test_table.json`, `build_state.md` absent), no DLL fault; `game_build`: built, all 7 homes. | Looked. Prediction: a new file outside `only` is outside the mod. The bundle's first rule says so. |
| Version lock (Stage 1 exit) | `maturation.py next DirectSun`: `locked` refused only because the switch is off; `VERSION.json` state open. | Looked. The tick does it at `pipe on`. |
| Preflight (Stage 2) | No `preflight.json`, no `test_table.json`, no `locked_bars.json`. No program writes a preflight for every mod; each mod had a throwaway. | Looked. The Conductor's launch (above). Not a ticket: it is the stage's own hand step today. |
| Small list | `version/small_list.json` written this pass (tier with biomes, Solar Mirrors, FlowWorks, Luminous Pigment, the camera mod and Character Editor). `small_list.py check --mod DirectSun` on SteveDesktop: FAIL "missing mandrake_rm_solarmirrors" (not installed in this machine's game); 0 faults with Solar Mirrors simulated as installed. | Looked. Install Solar Mirrors in the game that takes the live pass (bundle step 9). |
| Bundle build (Stage 3) | `report_cards.py show DirectSun`: Offline build open (the 3 faults above). The plan's new work is not built (mountain layer, light share, readouts, rows). 5 KEEP tickets on `bundle_0_1_0.md`. CreatureBehaviors names 1.6 only. Steve1 and Steve2 FREE (`game_lock.py query all`, 6:44 PM PST). | Looked. The builder's work. |
| Offline tests | No test table yet. The plan's offline harness (real code against a fake game) does not exist; bundle step 1 builds it first. | UNMEASURED: nothing to run. |
| Declarations and reruns | Measured above: 29 of 29. | Looked. The cost is the order of the work, not a defect. |
| Judge briefs | `refusal_contract.py calibrate --no-run` (7:40 PM PST): `blind_round`, `live_game`, `code_fix`, `repaired_check`, `art`, `walk_brief` CALIBRATED, recalibrated at `5818453838` (the landing that moved their hash). | Looked. Any edit that `judge_beside.py::prepare,look` reaches resets these rows: read `calibrate --no-run` before Stage 4 and Stage 6. |
| Blind round (Stages 4 and 5) | `build_room` and `expand_after_lane_one` copy the paths that `../code_home.json` names (`5818453838`; `selftest_report_cards.py` `t_the_room_holds_the_code_of_a_homed_mod`, red then green). The blind brief names DirectSun's kernels, settings and defs in its homes (`selftest_blind_one_round.py`). | Looked. |
| Live plan and live gate | No `live_plan.md`. Bundle step 7 writes it after the scenes (step 6). | Looked. As planned. |
| Raids in tests | `raid_pause.py`: paused. No DirectSun scene stages a raid (`../scenes.json`). | Looked. |
| Early look | `../plan.md` now carries `Early look: 0.1.0` (`early_look.py mark`, this pass): the drawn band, the overlay and the readouts are pictures. | Looked. |
| In-game acceptance (Stage 6) | `deployed_commit` reads each home's deployed folder, an `only` home on its named files (`t_the_deployed_payload_of_a_homed_mod_is_read_home_by_home`); measured on Steve1 and Steve2: a payload hash. `loaded_build.loaded` judges the DLLs of each home with a C# project in its package (`selftest_loaded_receipt.py`); `build_match.source_sha`, `maturation._src_dirs` and `maturation_rescue.read_nudges` read the homes. Against the grill's root causes (`adversary.md` Part 3): hub fixes come before the counted pass (bundle steps 2 to 4); the early look is marked; the shade grid's freeze (`RIMMANDRAKE_SPREAD_SHADE_GRID_RECOMPUTE_OVER_ITS_INTERVAL`) is fixed before the pass, not found by it. | Looked. A member file that the compose rewrites (a MayRequire of a folded mod) would read as differing; DirectSun's files hold none. |
| Shade grid freeze | `RM_MapComponent_ShadeGrid.Recompute` still recomputes the whole map in one tick (read 2026-12-05). 76.5 and 82.5 ms max call measured 2026-12-03. | Mod work, bundle step 3. Not a pipeline ticket. |
| Walk brief and his walk | No `walk_stage.json`. L2 of `DIRECT_SUN_LIVE_VERIFY_ANGLE_NOT_BIOME` is his tuning sitting. Only he passes the walk. | NOT ON PATH as a block. |
| Where Direct Sun ships | His open question. `SUNSHADE_MIGRATE_MOVE_NOT_CHANGE` stays blocked on his decision, and now also waits until 0.1.0 passes. | NOT ON PATH. |

## The tickets of DirectSun

48 open items match Direct Sun, the shade grid, the dash or SunAndShade (read 2026-12-05 with `model.replay`). Each is
sorted on `bundle_0_1_0.md`: 5 KEEP for the bundle's one worker, 0 DROP, and the rest NOT ON PATH or not DirectSun
work. Changed in this pass: the dash ticket's home is `mod:DirectSun` (it was `mod:Contagion`), and it is blocked on
the switch like the other kept tickets; the scenes ticket notes 17 missing entry points (16 at filing).
