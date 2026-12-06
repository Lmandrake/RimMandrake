# WreckedMachines 0.1.0: the one bundle for the builder

Written 2026-12-05 by the BENCH helper of `RIMMANDRAKE_PREPARE_WRECKEDMACHINES_BY_HAND_BEFORE_IT_ADVANCES`, on the
owner's order of 2026-12-05 ("The older the ticket the more work is required to update the ticket to modern compliance.
DO NOT USE PIPELINE THRASHING to incrementally improve a bad or outdated ticket."). Each ticket below was read against
the code of `origin/main` on 2026-12-05. The pipeline readiness of the route is in `readiness.md` beside this page.

One worker takes this page: the builder's Stage 3 run that `./pipe on WreckedMachines` starts. The run holds the version
from its first build card until its cards are complete or it meets a real stop (`CLAUDE.md` §A stage is a report card).
It does not end for a stage.

## Where the mod stands

- Stage: Offline build (Stage 3) since 2026-11-27 5:35 AM PST. Parked OFF by pipe since act ct_000300 (2026-11-27 4:43
  PM PST), so that FlowWorks could advance alone.
- `mod_built.py check WreckedMachines` reads NOT BUILT on `build_state.md`: 10 rows `not built` or `partial` with a part
  that is not built. `build_state.md` was written by this run, which did not write the code. It has no fault of form.
- `judge_certificate` reads OK after this run (four red proofs recorded again, the offline deciders rerun on this build).
- `live_plan.py check WreckedMachines` reads OK: three scenarios decide the 30 locked bars (`live_plan.md`).

## The steps, in order

Each step is test first: a check red on the parent, then the change, then the check green. Make every change of steps
1 to 5 before the live pass. Each edit inside `src/RimMandrake/WreckedMachines` makes every live check stale again
(`readiness.md`, row "Declarations and delta reruns"), so do not run a live check between two of these steps.

1. **Placement** (`plan.md` order step 5, rule `R_placement`; rows `plan_placement`, `wreck_is_found`,
   `inv_wreck_found_in_world`, `inv_ancient_component_source`, and the placement parts of `whole_journey`,
   `last_repair_needs_component`, `switch_gives_machine_back`, `inv_mod_settings`). Wrecks and the Ancient Component in
   ruin rooms, the rare reachable wreck on ordinary maps, and the two placement switches (`placeInRuins`,
   `placeOnOrdinaryMaps`). Build the proof methods `Placement` and `InRuinRoom`, which answer "REFUSED not built yet"
   today. Build `PlantLighterWrecked` (the control row of `sc_three_looks_rows`) in the same pass.
2. **No hand-outs** (`plan.md` order step 6; rows `plan_no_handouts`, `only_by_repair`). Keep a working power cell, a
   working emanator and an Ancient Component out of the reward, loot and trader generators while their lines are on. The
   bridge read that `sc_no_handouts` needs exists: `jawa/thing_set_sample`.
3. **The smaller rows**: a Refurbished machine taken apart refunds no Ancient Component (rule `R_destroyable`); the
   Kludged autofarmer works at the Kludged ratio (it has no processor comp, so the speed postfix does not reach it); who
   may lift a wreck is data on the def (rule `R_lift`); the Ancient Component draws a picture of its own (`art install`
   only, judged by an art judge); the scene `scene_old_save` in `validation.py` (check `C_old_save`).
4. **His early look of 2026-11-30** (`early_look.json`; row `early_look_faults`). `early_look.py` reads it as one open
   fault, and the next counted in-game pass waits for `early_look.py resolve WreckedMachines --sha <sha> --why "..."`.
   Read against the code on 2026-12-05:
   - "Repaired isn't what one of the levels is supposed to be called": fixed. No label says "repaired". The defName
     `RM_WM_Distillation_Repaired` is labelled "refurbished distillation module", and `sc_text_names_no_setting` decides
     the words.
   - "We need Refurbished as well as Pristine for the Archotech battery and Psychic Emitter": the Refurbished defs of the
     power cell and the emanator exist and draw the base game's picture, as rule `R_whole_picture` allows. If "Pristine"
     means the base game's original must be obtainable, that is a change of design, not a fault of 0.1.0. Ask the
     Designer to class it. Do not build it here.
   - "The Psychic Emitter is upside down": open. Our Wrecked and Kludged pictures show the twin dishes on top and the
     A-frame legs below, drawn off-centre to the left. Read offline on 2026-12-05 against the base game's picture
     (`PsychicEmanator.png` of the texture extraction under the agent storage root, `scratch/vanilla_tex/ludeon.rimworld.core/`;
     the extraction is not flipped: its `Alpaca_east.png` stands upright): the base picture also has the dishes on top and
     the legs below, so our two files have the base game's orientation. Every emanator def has `rotatable` false
     (`RM_WM_EmanatorBase`), so no placement turns the picture. The cause is neither the file nor a rotation. Compare the
     drawn pictures in the game at the first in-game visit (`sc_cell_and_emanator`), and fix what is drawn or write why it is
     right.
   - "The Smelter art should be redone": `RIMMANDRAKE_INSTALL_APPROVED_SMELTER_ART_COLD_BASES_LAYERS_KEPT` (step 5).
5. **The approved smelter art** (`RIMMANDRAKE_INSTALL_APPROVED_SMELTER_ART_COLD_BASES_LAYERS_KEPT`). Install the cold
   picture of each grade through `art install`. The fire animation (his card of 2026-12-01: "Row 2: gutter and surge")
   needs code of version 0.2.0 and stays out of 0.1.0. Art runs on its own schedule, so the art lane can do this step
   before the builder starts. It must land before the counted in-game pass, because the textures are inside the folder
   that every live check reads.
6. **The polish lines** of `polish.md` that name a file that this bundle changes. The line on
   `WreckedMachinesMod.cs` (the two ratio sliders can make Kludged as fast as Refurbished) names a file that step 1
   changes, so step 1 takes it.
7. **Then the cards**: the Offline build card (`mod_built.py check` BUILT, `maturation.py certificate WreckedMachines
   --run` OK), the blind round of the version (Stages 4 and 5; every check is new in a first version), then the live pass
   by `live_plan.md`, on a RimWorld 1.6 game (`readiness.md`, row "Game version and games").
8. **In the live pass**: `RIMMANDRAKE_HUNT_REFURBISHED_SMELTER_STALL_ONE_SILENT_STOP_SEEN` is a kind C hunt (one silent
   stop of a Refurbished smelter seen on 2026-11-29). Keep its trace running while `sc_levels_do_their_work` runs. A hunt
   is never part of the acceptance tests.

## Tickets read for this bundle

| ticket | read against the code of 2026-12-05 | act |
|---|---|---|
| `RIMMANDRAKE_REPAIR_WRECKED_MACHINES_ONBOARD_SELFTEST_MODULE_GONE` | `Source/selftest_onboard.py` crashed with `ModuleNotFoundError: selftest_wm_onboarding_table`. Commit `76761dccfc` (2026-12-02) imported that module by name, and `onboard.py` loads the file by path, so its folder is not on `sys.path`. | Fixed by this run, test first (CRASH before, GREEN after). Closed with the sha. |
| `RIMMANDRAKE_AUTOBUILD_WRECKEDMACHINES_SEVEN_BARS_LEFT` | Its work (the checks of the bars that were not runnable) was done by its RUN_TWO, ending at `0afa13994b` on 2026-11-27: the count of bars that are not runnable is 0. A relaunch would read stale. | Closed: done. |
| `RIMMANDRAKE_STAGE_WRECKED_MACHINES_FIRST_LOOK_ONLY_ONE_BUILD_EVER_PLAYED` | He looked on 2026-11-30, and his words are in `early_look.json` (`1c774075f6`). Its last note names "his walk pass" as still owed; that is wrong, because his walk comes after Stage 6 and is not this ticket's work. | Closed: done. The faults go to step 4. |
| `WM_PLASTEEL_RESTORE_FIX_FORGE_FORGETS` | The plasteel switch that failed live is gone, as `plan.md` ordered. `T_FORGE_GATES_GONE` is green. | Dropped: its target is gone. |
| `SALVAGE_RULE_PROVE_ON_A_REAL_FURNACE` | No bar of 0.1.0 asks for a live proof of the salvage rule. `T_SALVAGE_RULE` decides `inv_one_salvage_rule` offline, and rule `R_riders` keeps the rule unchanged in 0.1.0. | Dropped: no bar reads it (test 1 of §Touching code has a cost). |
| `RIMMANDRAKE_ADMIT_WRECKED_MACHINES_FABLE_GENERIC_FIRST` | The mod is admitted: it stands in the Maturation Pipeline at Stage 3 of Design Version 0.1.0 (`stage_record.json`), and its bars are locked. | Closed: done. |
| `RIMMANDRAKE_HUNT_REFURBISHED_SMELTER_STALL_ONE_SILENT_STOP_SEEN` | Kind C hunt, blocked until the mod runs again. | Kept: step 8. |
| `RIMMANDRAKE_INSTALL_APPROVED_SMELTER_ART_COLD_BASES_LAYERS_KEPT` | The cold pictures are approved and not installed. | Kept: step 5. |
| `RIMMANDRAKE_SWITCH_ON_WRECKED_MACHINES_PARKED_AT_STAGE_THREE` | The Conductor's act. | Not this bundle's: the switch that starts it. |
| `RIMMANDRAKE_DESIGN_UTINNI_HOLY_REPAIR_AFTER_GENERIC`, `RIMMANDRAKE_EXTEND_WRECK_REPAIR_TO_SHIP_PARTS_NEXT_VERSION` | Design of a later version or another tier. | Not this bundle's. |
| `RIMMANDRAKE_JUDGE_WRECK_ROSTER_ON_FRESH_MAP_PLAY_ZOOM`, `RIMMANDRAKE_REPAIR_THREE_CONTENT_REDS_WITHOUT_WRECKED_MACHINES` | The map-scatter wrecks of another mod (FASCINATING_WORLD_JUNK_1), and reds of a full suite without this mod. | Not this bundle's. |
| Older items that name the mod (`WRECKED_DISTILLATION_MODULE_1`, `RAKATAN_ARCHOTECH_MACHINES_1`, `SHIP_ALLOY_FORGE_1`, `STASIS_LOCKER_BUILD_ANCIENT_COMPLEX_LOOT`, `BATTLEFIELD_CAPTURE_BUILD_REDEPLOY`, `THEFT_HAULER_WIDEN_MINIFY_GONE`, `SALVAGE_WRECKAGE_EVERYWHERE_1`, `ABYSS_LIGHTFALL_BROOD_WRECK_1`) | Each one is the work of another mod or of a later design. The distillation module's working form moves to FlowWorks; 0.1.0 reads only its text. | Not this bundle's. |
