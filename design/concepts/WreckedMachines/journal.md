# WreckedMachines: journal

This is the mod's memory for the Maturation Pipeline (`design/specs/2026-11-13-maturation-pipeline.md` §5, "The steward and the journal").
The top part, **the mod as it stands**, is rewritten at every stage change and stays under two screens. The
**history** below it is only ever added to.

WreckedMachines entered the pipeline as the all-Fable experiment: one mod built start to finish on Fable 5.2. He chose
it on 2026-11-19 about 8:35 AM PST (item RIMMANDRAKE_ADMIT_WRECKED_MACHINES_FABLE_GENERIC_FIRST): "Ok, Wrecked Machines
it is. It has a generic possible implementation and then the Utinni-specific weaving it into the god-ship concept.
First decision would be whether we even bother with the generic version. I suspect it's a good, strong concept save for
the much larger lift in terms of art generation, but we're pretty good at that. Then the Utinni specialization would
bring in the holy aspects of repairing the work. Could even be extended to ship components and things. Needs a LOT of
work using our modern Design passes of course, we didn't have anything like that before." He gave the go on
2026-11-26 2:33 PM PST (item RIMMANDRAKE_READY_PIPELINE_FOR_WRECKED_MACHINES_HE_HOLDS_GO): "I authorize you to do an all
fable experiment on wrecked machines. We can afford it. Let's see how it goes. Gather all those tickets together as a
bundle, design run for it to clarify and put needed bars and tests, then let's see how fable 5.2 does. Hopefully
beautifully. Of course it should intelligently subagent fanout as needed."

## The mod as it stands

- **Waiting on:** his next scope decision
- **Stage now:** Version passed on his word, since 2026-12-13 3:23 PM PST (`version/stage_record.json`).
- **Mod:** `src/RimMandrake/WreckedMachines` (mandrake.rm.wreckedmachines, namespace RimMandrake.WreckedMachines,
  prefix RM_), the generic RimMandrake tier. The Utinni layer and ship parts are later work.
- **Design Version:** 0.1.0, locked on 2026-11-27 by the pipeline (`version/VERSION.json`). Its 30 bars are in
  `version/locked_bars.json`, and `version/bars.md` pins the locked files.
- **Model:** every builder role on Fable 5.2 (`pipe model WreckedMachines fable`); a Fable builder may start subagents
  (Sonnet or Opus, never Fable). Judges and the in-game driver keep their own models.
- **Design input:** `design/specs/2026-11-26-wrecked-machines-fable/tickets_bundle.md` (the 10 open tickets, read
  against the code). The old `DESIGN.md`, `MACHINES.md`, `V2.md` and the north-star walk are input, not settled.
- **Small list:** `version/small_list.json`, tier `wreckedmachines_solo`.
- **Next:** the blind challenge (Stages 4 and 5). Every part of `DESIGN.md` "Not built yet" is built; the scenes that read
  those parts have not run in the game on this build. The live plan is `version/live_plan.md`.

## History

### 2026-11-26, admitted at intake, then moved to the Designer on his go (by BENCH)

- Readiness: `D:\ClaudeWork\rimmandrake\conductor\readiness_wreckedmachines_20261126.md` reads READY for the design
  stage and NOT READY for the build and in-game stages (the check count waits for the locked design).
- Seeded at intake, advanced to the Designer on his words, `designer_stage.py init` on the item
  RIMMANDRAKE_ADMIT_WRECKED_MACHINES_FABLE_GENERIC_FIRST.

### 2026-11-26 4:58 PM PST, stage change: ideas waiting (Intake) to Designer (Stage 1) (by BENCH)

- Why: his go of 2026-11-26 2:33 PM PST on RIMMANDRAKE_READY_PIPELINE_FOR_WRECKED_MACHINES_HE_HOLDS_GO; first-touch item RIMMANDRAKE_ADMIT_WRECKED_MACHINES_FABLE_GENERIC_FIRST; readiness D:\ClaudeWork\rimmandrake\conductor\readiness_wreckedmachines_20261126.md READY for the design stage
- Checks passed: order, by, version, hold, intake_closed.
- Owner said: I authorize you to do an all fable experiment on wrecked machines. We can afford it. Let's see how it goes. Gather all those tickets together as a bundle, design run for it to clarify and put needed bars and tests, then let's see how fable 5.2 does. Hopefully beautifully. Of course it should intelligently subagent fanout as needed.
- Was, "Stage now": - **Stage now:** Intake, ideas waiting, since 2026-11-26 5:00 PM PST (admitted the same afternoon; see history).
- Was, "Waiting on": - **Waiting on:** the Designer's first-touch run (`role_launch.py run-now --role Designer --concept design/concepts/WreckedMachines`); nothing waits on him.
- Record: `version/stage_record.json`.

### 2026-11-27 4:54 AM PST, stage change: Designer (Stage 1) to Preflight (Stage 2) (by BENCH)

- Why: the Design Version 0.1.0 is locked (the pipeline's lock of 2026-11-27, Evidence-for-Ask ruling) and its 30 bars are recorded in version/locked_bars.json; steward run on RIMMANDRAKE_ADVANCE_WRECKEDMACHINES_LOCKED_VERSION_TO_PREFLIGHT
- Checks passed: order, by, version, hold, locked.
- Steward confirms: read: stage.json status locked at stage 5; coverage_verdict.json verdict covered, signed, CALIBRATED, gaps none (judge rm-coverage-judge-1795781593); exam.json 20 of 20 with 2 Readers; VERSION.json state locked 0.1.0, bars_total 30; lock-bars recorded 30 ids at lock commit 063eb68488. Verdict: the Designer's exit is met
- Owner said: per-ruling CONDUCTOR_AUTHORITY_DECIDE_NO_ASKING_MOM: the Design Version 0.1.0 is locked (the pipeline's lock of 2026-11-27, Evidence-for-Ask ruling) and its 30 bars are recorded in version/locked_bars.json; steward run on RIMMANDRAKE_ADVANCE_WRECKEDMACHINES_LOCKED_VERSION_TO_PREFLIGHT
- Was, "Stage now": - **Stage now:** Stage 1, the Designer, since 2026-11-26 4:58 PM PST (`version/stage_record.json`).
- Was, "Waiting on": - **Waiting on:** not yet written for this stage; the steward writes it (the earlier line is in the history entry of 2026-11-26 4:58 PM PST).
- Record: `version/stage_record.json`.

### 2026-11-27 4:50 AM PST, the lock commit in `version/VERSION.json` corrected, and the bars recorded (by BENCH)

- What changed: `locked_from_commit` was `b53e34d70527cdd6ab1d8c37c74716851708ddc1`. It is now
  `063eb68488bc5cccc3dd2671617fff0a731a591c`. No bar, no locked file and no other field of the lock changed.
- Why: `b53e34d705` was the HEAD of the dispatch clone at the lock, a ledger commit that never reached origin/main under
  that sha. No other clone holds it, so `maturation.py lock-bars WreckedMachines` refused ("tree.json at b53e34d705...
  cannot be read"). `063eb68488` is the parent of `b53e34d705` and is on origin/main.
- Why the meaning is the same: each of the 9 locked files (`tree.json`, `sheet.md`, `scenes.json`, `floor.json`,
  `exam.json`, `record.json`, `plan.md`, `stage.json`, `coverage_verdict.json`) has the same git blob at `b53e34d705`
  (read in `/home/mandrake/rm/dispatch`) and at `063eb68488`. The blobs are in `version/bars.md`.
- The cause is fixed in the pipeline at commit `50b17bd053` (page
  `design/specs/2026-11-27-lock-commit-is-landed/boundary.md`): the pipeline's lock now names a commit that origin/main
  holds.
- `maturation.py lock-bars` then recorded 30 bars in `version/locked_bars.json` and wrote `version/bars.md`.

### 2026-11-27 5:36 AM PST, Preflight (Stage 2) run: the test table made, the record reads refuse with 3 refusals, all build work (by BENCH)

- Steward run on RIMMANDRAKE_STEWARD_WRECKEDMACHINES_PREFLIGHT_STAGE. No locked file changed; `version/bars.md` needs no
  re-pin (check C12 of the preflight compares the 8 bar files with their pins: all equal).
- **The test table** (`version/test_table.json`, read view `version/test_table.md`) is made by
  `version/pilot_throwaway/make_test_table.py`, with no model. It holds the 30 locked bars and 48 tests: 7 built offline
  tests, 26 in-game scenes with their entry written, 10 tests specified for Stage 3, 4 explorations and his walk.
  - Each bar-to-test pair comes from the locked files by one of ten rules, written in the table (`pairs_from`). The
    signed coverage verdict is a delta round, and its checklist holds only what it read again. So rule R1 also reads the
    full round (`coverage_verdict.json` at git `89b10e6f1a`).
  - The steward wrote three kinds of text, and the table marks each for the Stage 4 challenger: `why_game` of each
    in-game scene (quoted from `plan.md`, "offline simulation" and "risks"), `cheaper_why` of 17 scenes, and the
    proposed files of the specified tests.
  - The scene size check (`src/RimMandrake/rimflow/scene_size.py`) refused 12 in-game scenes at the first publish: 8 for
    their span, 9 for their count of clauses, 5 of them for both. Each now carries its `cheaper_why`, as do the 5 scenes
    that the steward had named before. The spans are sums of wait ceilings: each long wait ends at the reading it waits
    for, so the real play is not measured before the build. Three of the 12 are state reads with no clock.
  - Each built offline test was run. 6 are green. `sc_text_names_no_setting` is red: the read finds the setting's words
    in the mod's texts as built.
- **Delegated call (evidence-for-ask).** The bars `inv_wealth_exclusion` and `inv_turret_line` have scope `later` and no
  scene. The table decides them with one specified offline test, `T_LATER_STAYS_OUT`: 0.1.0 ships neither of them
  half-built. Pyrelands decides its two cut bars the same way (`T_CUT_STAYS_CUT`). The other choice is his card to take
  the two ids out of the locked bars; no recorded evidence speaks for it.
- **The preflight record** (`version/preflight.json`) is written by `version/pilot_throwaway/preflight_wreckedmachines.py`
  in 14 s: 19 checks, 17 pass, verdict refuse, 3 refusals. Each refusal is build work on a sound bar:
  - `sc_text_names_no_setting` is red today. It decides `no_setting_named`, `levels_told_apart` and
    `inv_distillation_module`. `plan.md` ("Changed") gives the fix to the build: "The setting words leave every text".
  - `sc_study_without_research_reinvented` and `sc_cannery_tier` each name a tier of their own that
    `src/RimMandrake/Utils/modset_builder.py` does not define. The scenes are written; Stage 3 defines the two tiers.
  - 10 deciding or supporting tests are specified and not built (`stage3_build_list` in the table). The spec counts
    these as Stage 3 work, not as refusals.
- **The preflight was seen to refuse.** `version/pilot_throwaway/plant_preflight_faults.py` plants 29 faults in copies of
  the table: each one is refused by the check that guards it. A changed `plan.md` was refused by C12 and then restored.
- 15 of the 30 bars have every deciding check runnable today. The other 15 wait on the build work above.
- Not judged here: whether each `why_game` is true, and whether a cheaper test could decide a bar. Those questions are
  the Stage 4 challenger's (spec, Stage 2, "On the cheapest stage that can decide it").

### 2026-11-27 5:35 AM PST, stage change: Preflight (Stage 2) to Offline build (Stage 3) (by BENCH)

- Why: Preflight (Stage 2) ran: version/preflight.json reads refuse with 3 refusals, each of them build work on a sound bar, none a fault of the spec; the test table holds the 30 locked bars; steward run on RIMMANDRAKE_STEWARD_WRECKEDMACHINES_PREFLIGHT_STAGE
- Checks passed: order, by, version, hold, preflight_record, steward_confirms.
- Steward confirms: read: version/preflight.json (program pilot_throwaway/preflight_wreckedmachines.py, 19 checks, 17 pass, verdict refuse, 3 refusals) and version/test_table.json (30 locked bars, 48 tests, 15 bars runnable today). Each remaining refusal is unbuilt behaviour or an unbuilt check part, not a spec fault: (1) C6 sc_text_names_no_setting is red today because the built mod's texts still hold the setting's words, an unbuilt behaviour that plan.md gives to the build ('The setting words leave every text'); (2) and (3) C10b the tiers of sc_study_without_research_reinvented and sc_cannery_tier are not defined in modset_builder.TIERS, an unbuilt part of two checks whose scene entries are written. Ten more tests are specified and not built (stage3_build_list), which the spec counts as Stage 3 work. The 13 checks of real files, defs, mods, bridge tools, items, pins, stages, kinds and held statements pass; the preflight refused 29 of 29 planted faults. Verdict: the Stage 2 exit is met for the spec; the refusals go to the offline build
- Owner said: per-ruling CONDUCTOR_AUTHORITY_DECIDE_NO_ASKING_MOM: Preflight (Stage 2) ran: version/preflight.json reads refuse with 3 refusals, each of them build work on a sound bar, none a fault of the spec; the test table holds the 30 locked bars; steward run on RIMMANDRAKE_STEWARD_WRECKEDMACHINES_PREFLIGHT_STAGE
- Was, "Stage now": - **Stage now:** Stage 2, preflight, since 2026-11-27 4:54 AM PST (`version/stage_record.json`).
- Was, "Waiting on": - **Waiting on:** the Preflight run (Stage 2), which the Dispatch tick launches; nothing waits on him
- Record: `version/stage_record.json`.

### 2026-11-27 7:40 AM PST, Offline build (Stage 3), first run: 15 bars not runnable to 7; the mechanism compiled and not yet run in the game (by BENCH)

- Run on RIMMANDRAKE_AUTOBUILD_WRECKEDMACHINES_FIFTEEN_BARS_LEFT, stopped by the account line; its `LEFT OPEN:` note holds the
  exact state and the next steps. Last code sha `bc2612d8ac`.
- **Checks built.** Green, each seen red on a planted fault: `T_DISTILLATION_LOADS`, `T_REPAIR_STATE_WALK` (8 rows, 416 states
  by 16 events on 2 machines and 4000 random strings; 17 of 17 faults planted in the kernel went red), `T_LATER_STAYS_OUT`,
  `T_NEIGHBOUR_NAMES`, `T_LEVEL_NUMBERS`, `T_ONBOARDING_TABLE_OFFLINE`. Red first, by design: `T_ONBOARDED_SET` and
  `T_ONBOARDING_COMPLETE` (3 of 20 lines on the table; pictures and the judge's records owed) and `T_FORGE_GATES_GONE` (the
  forge is not onboarded). The two scene tiers are defined. `sc_old_save` is not written.
- **Build.** `src/RimMandrake/WreckedMachines/DESIGN.md` is the build's contract. The repair record and its transitions are in
  the Verse-free kernel. The C# of the repair on the machine, the study toggle and its work giver, the process and speed
  sync, `machineLines` in Mod Settings and the proof type compile; none of it has run in the game. The smelter, the power cell
  and the emanator are on the onboarding table in the new shape; 17 machines are stamped and staged under
  `Source/onboarding_staged`, to land when their pictures pass the judge.
- **A check that was wrong.** The text scene's Star Wars name list read one word, `None`, from `biome_rulings.md`; it now
  reads the canon library (244 names) and was seen to fail on a planted name. Its label read missed a lower-case "repaired".
- **Neighbours.** The Armoury no longer names the deleted `RM_WM_AutomatedSmelter_Repaired` (same landing, rule
  `R_neighbour_names`). Cold Storage's and the Cuisine mod's names are kept as they read them.
- **Not tested, with the reason.** No in-game check ran: ArchBig was taken and the mod deployed at 7:35 AM PST, and the account
  line came before the first load. The offline model: the repair state machine has its generator (the walk); the mod's other
  decisions (study, placement, pictures) are the game's own machinery and are read live.

### 2026-11-27 10:00 AM PST, Offline build (Stage 3), second run: 17 of 20 lines on the table, first live load clean, stopped by an order (by BENCH)

- Run on RIMMANDRAKE_AUTOBUILD_WRECKEDMACHINES_SEVEN_BARS_LEFT, stopped at an easy spot by the order of 9:48 AM PST (one advancing
  mod; Wrecked Machines off). Its `LEFT OPEN:` note holds the exact state. Last code sha is in that note.
- **Lines.** 14 more machines landed, each with 8 pictures of its own that an art judge that did not make them kept (records in
  `version/evidence/art/`): autoloom, masonry saw, drill, cannery, mincer, alloy forge, crematorium, distillery, assembler,
  neutroamine synthesizer, biofuel refinery, conveyor oven, machining bay, ammunition press. The smelter's kept pictures got
  their record. The forge's old gates left with its line (`T_FORGE_GATES_GONE` green). Bars not runnable: 7 before, 7 now: both
  onboarding tests stay red until the granulator, the fish farm and the autofarmer land and the two carried machines draw
  pictures of their own.
- **In the game.** First load on ArchBig, tier `wreckedmachines_solo`: one config error (a Kludged process named bare where the
  donor needs another mod), fixed in the stamp with a new row in `T_ONBOARDING_TABLE_OFFLINE`; clean after. The scenes
  `sc_repair_cancelled`, `sc_component_gate` and `sc_uninstall_during_repair` pass (rows in `version/in_game/early_rows.jsonl`)
  after repairs to the scenes, none to the mod: a build on a fresh map wiped the floor under a staged machine; a scene inherited
  the research another scene finished; a control was read too late; three fixed waits.
- **Tools.** `Source/facing.py`, `judge_packet.py`, `install_pictures.py`; the fitter corrects a picture drawn 5 to 12% out of
  proportion. `onboard.py check` finds the judge's records through its temporary copy. The test lane counts a mod the Dispatch
  tick advances by discovery as live.
- **Known and open.** A mod fault in `RM_ProcessLists.cs` (a neighbour's process that is also on the donor is dropped from the
  Kludged level); the scenes not yet run; the picture check counts stray pixels of a donor (the granulator's east facing).

### 2026-11-27 3:05 PM PST, Offline build (Stage 3), third run: 20 of 20 lines, the Stage 3 exit reached, six more scenes pass in the game (by BENCH)

- Run on RIMMANDRAKE_AUTOBUILD_WRECKEDMACHINES_SEVEN_BARS_LEFT_RUN_TWO. Bars not runnable: 7 before, 0 after. `maturation.py
  next` reads every exit test passing; the certificate reads OK (15 bars' offline deciders green and seen red).
- **Lines and pictures.** The granulator, the autofarmer and the fish farm landed: 20 of 20. The power cell's and the emanator's
  Wrecked and Kludged levels draw pictures of their own. Every picture was kept by an art judge that did not make it
  (`version/evidence/art`). The art judge refused the emanator at the base game's 128 px (rule D2), so the two carried machines'
  pictures are fitted at twice the base game's canvas from their 1408 px drawings.
- **Mod faults fixed, each test first.** A Kludged level dropped a neighbour's process that the donor also has (the Armoury's
  durasteel): the two process-list rules moved into the kernel, read by the fuzz family `process`. The Kludged fish farm had no
  process list at all (the stamp removed the element): the factory framework's config check threw at the first load;
  `T_ONBOARDING_TABLE_OFFLINE` has the row `list_exists`.
- **In the game** (ArchBig, tier `wreckedmachines_solo`, now 22 mods: the six Vanilla Expanded mods that the lines name with
  MayRequire). The 20 lines load with no error. Pass on a fresh map: `sc_every_machine_onboarded`, `sc_menu_and_research`,
  `sc_levels_do_their_work`, `sc_levels_under_settings`, `sc_cell_and_emanator`, `sc_forge_plasteel`. Fails: `sc_switch_machine_off`,
  on the placement step that is not built. Every other non-pass was a fault of a scene's staging or of a test tool, repaired in
  `validation.py` and in the bridge (`jawa/processor_fill` takes `runs`).
- **Not explained.** One run of `sc_levels_do_their_work`: the Refurbished smelter stood at 100% and gave no product. Its row is
  UNRESOLVED.
- **Not built, by the park order.** Placement, the stop of the base game's hand-outs, the Refurbished take-apart, the autofarmer's
  Kludged speed, who may lift a wreck as data, `sc_old_save` (`DESIGN.md` "Not built yet").
- **Tools.** A donor's small detached pieces are left out of the picture reference. The offline model: the process-list decision
  has its generator (6000 situations); the repair state machine had its walk; the mod's other decisions are the game's own
  machinery and are read live.

### 2026-12-05 10:16 PM PST, Offline build (Stage 3): the last unbuilt part built, every exit test passes (by BENCH)

- **Census.** A run that did not write the code read 41e410d334 (the autofarmer step, the inventory-pickup lift patches, the
  take-apart inheritance) into `version/build_state.md` (98da61b7b89). `mod_built` reads BUILT.
- **Built.** `PlantLighterWrecked`, the control row of `sc_three_looks_rows`: the first Kludged machine of a line draws its
  line's Wrecked picture in a lighter shade (eeadfc5f0e). Its scene has not run in the game.
- **Certificate.** Red proof of `sc_text_names_no_setting` recorded again on its current file; `certificate --run` reran the
  stale deciders; the certificate to the blind challenge reads OK (15 bars). Bars not runnable: 0 before, 0 after.
- **Tool.** The mod's throwaway table maker would have deleted hand-kept entries of `version/test_table.json` (the whole
  `T_TAKE_APART_NO_COMPONENT`, three reads of `T_KERNEL_FUZZ`, three of `sc_old_save`); it now refuses and names them. The table
  on disk stays the record, stamped by `certificate --run`.

### 2026-12-05 10:30 PM PST, stage change: Offline build (Stage 3) to Blind challenge, tests first (Stages 4 and 5) (by RUNNER)

- Why: Offline build complete: every exit test passes, read beside the live builder run rm-detached-bench-rimmandrake-autobuild-wreckedmachines-on-1796536771, which goes on
- Checks passed: order, by, version, hold, every_bar_has_a_check_that_runs, game_side_build, mod_built, table_version, one_round, judge_certificate.
- Steward confirms: the program's reading of the exit on f148e372d734: every exit test passes, read beside the live builder run rm-detached-bench-rimmandrake-autobuild-wreckedmachines-on-1796536771, which goes on
- Card: offline_build
- Card by: program
- Card commit: f148e372d734f17b89e42ecce88587b9815733ff
- Blind cycle 1 of this visit (1 in all).
- Was, "Stage now": - **Stage now:** Stage 3, offline build, since 2026-11-27 5:35 AM PST (`version/stage_record.json`).
- Was, "Waiting on": - **Waiting on:** nothing: every Stage 3 exit test passes (2026-12-05 10:16 PM PST); the Conductor or the tick moves the stage
- Record: `version/stage_record.json`.

### 2026-12-10, three blind-round bar texts repaired on the Conductor's act

- Authority: `CONDUCTOR:1796913835462511749`, per-ruling `RIMMANDRAKE_ENACT_CONDUCTOR_MAY_DO_ALL_BUT_FIVE_ACTS`, on `RIMMANDRAKE_REPAIR_WRECKEDMACHINES_BARS_THAT_CONTRADICT_OTHERS`; the Conductor's decision, not the user's word. The inventory lines describe the build before this design; the design bars state version 0.1.0. No bar is loosened.
- Evidence: the last record of `version/judge_looks/verdicts.jsonl`, `LOOK-WreckedMachines-blind_round-1-2a0c3b`, BAR FLAWED, CALIBRATED. Its planted faults P1, P3, P5 and P9 were caught; the checks stand unchanged.
- `levels_of_function` ("A Wrecked machine does no work") stands. The kernel gives a Wrecked power producer 0 W (`ScaledPowerOutput` takes the grade; fuzz case first, red then green), and `inv_power_cell_line` loses "still trickles a faint current". The mod's About text lost the same claim. The wreck def already had no power comp, so the game never gave a wreck current: only the kernel's arithmetic did.
- `tree.json` is not touched: its `levels_of_function` intent still says "In the built mod the power-cell wreck gives a faint current and the Refurbished smelter lacks one of the smelter's jobs", a statement of the build as the design found it; a change to `tree.json` would void the Stage 4 exam, which is frozen against the tree, for a sentence that is no bar.
- `inv_smelter_line`: "five recipes" becomes "every recipe of the machine"; the Architect-menu claim is deleted. `inv_distillation_module`: no ship in its text, top repaired grade named Refurbished.
- Lost: the faint current of a wrecked power cell in the game. Undo: revert the repair commit, rebuild and re-pin.

### 2026-12-11, the text of two inventory bars restated after the blind judge classed `inv_smelter_line` BAR FLAWED

- Authority: the Conductor's brief, per-ruling `CONDUCTOR_AUTHORITY_DECIDE_NO_ASKING_MOM`, item `RIMMANDRAKE_WRECKEDMACHINES_0_1_0_REPAIR_THE_TEXT_OF_INV`; the Conductor's decision, not the user's word. Evidence: the judge loop of 2026-12-12 in `version/judge_looks/verdicts.jsonl` (cause `circle`).
- Measured against the files, all three claims of the judge hold: the smelter wreck def carries `CompProperties_CompAnalyzableUnlockResearch` (`canStudyInPlace` true) and `CompProperties_WreckedMachine`; `Defs/MachineLines` holds 18 files, 20 lines; the Refurbished smelter's `graphicData` is `.../Repaired/AutomatedSmelter`, and `WreckedMachines_PristineSmelterArt.xml` points the Original at `.../Pristine/AutomatedSmelter`.
- `inv_smelter_line` and `inv_more_factory_machines` now state what the player sees, as in `record.json`; `build_state.md` row `inv_smelter_line` follows. Locked pin: `version/bars.md`.
- Left alone: `no_setting_named`. The neutral fixer's four wording doubts (what a story setting is, what a mark is, ship/faction/god as names or as things, which surfaces a player reads) are answered in the bar's own `meant` (story setting defined; the base game's words excluded) and `range` (surfaces and word list), and its checks (`sc_text_names_no_setting`) are green; a change of `says` is a change of `tree.json`, which voids the Stage 4 exam.

### 2026-12-11, the text of `inv_grade_changed_signal` restated after the blind judge classed it BAR FLAWED

- Authority: the Conductor's brief, per-ruling `CONDUCTOR_AUTHORITY_DECIDE_NO_ASKING_MOM`, item `RIMMANDRAKE_RESTATE_WRECKEDMACHINES_FLAWED_BAR_TEXT`; the Conductor's decision, not the user's word. No word of the user names the signal (`owner_rulings.py --grep WreckedMachines` and `--grep signal`); the bar's source stays the Conductor's call `d_utinni_separate` (`CONDUCTOR:1795106994878118341`).
- Evidence: the sealed look `LOOK-WreckedMachines-blind_round-1-aec803` in `version/judge_looks/verdicts.jsonl`. Measured against the files, the judge's claim holds: `Source/RM_MachineRepair.cs` declares `LevelChangedSignal = "RM_WM_LevelChanged"` and sends it through `Find.SignalManager` in the swap with the arguments `SUBJECT`, `FROM` and `TO`; `version/build_state.md` already read the bar as built.
- Changed: `record.json` `what` loses "Not built." and says what a listener receives (one signal on each change of grade, naming the machine and its grade before and after); `impl` becomes present with `impl_evidence`, and `search_scope` no longer reads "none". `build_state.md` row `inv_grade_changed_signal` follows. Locked pin: `version/bars.md`. No check, number, scope or code moved.
- Undo: revert the repair commit and re-pin `record.json` in `version/bars.md` (`maturation.py certificate WreckedMachines --run`).

### 2026-12-11 8:35 PM PST, stage change: Blind challenge, tests first (Stages 4 and 5) to In-game acceptance (Stage 6) (by RUNNER)

- Why: Blind challenge complete: blind cycle 1: exit met (the block says exit_met true and every file check agrees (7 offline bars, 8 deciders rerun PASS); lane-1 not_kernel UNSETTLED row(s) deferred to Stage 6, owed there: inv_alloy_forge_gates, inv_ancient_component, inv_ancient_component_source, inv_grade_changed_signal, inv_study_the_wreck, inv_wreck_found_in_world, last_repair_needs_component, switch_gives_machine_back)
- Checks passed: order, by, version, hold, steward_confirms, exit_met, judge_certificate.
- Steward confirms: the program's reading of the exit on 444730d0aa15: blind cycle 1: exit met (the block says exit_met true and every file check agrees (7 offline bars, 8 deciders rerun PASS); lane-1 not_kernel UNSETTLED row(s) deferred to Stage 6, owed there: inv_alloy_forge_gates, inv_ancient_component, inv_ancient_component_source, inv_grade_changed_signal, inv_study_the_wreck, inv_wreck_found_in_world, last_repair_needs_component, switch_gives_machine_back)
- Card: blind_challenge
- Card by: program
- Card commit: 444730d0aa158cf9ad79307ffd030cc6922fd5d5
- Was, "Stage now": - **Stage now:** Stages 4 and 5, the blind challenge (tests first), since 2026-12-05 10:30 PM PST (`version/stage_record.json`).
- Was, "Waiting on": - **Waiting on:** not yet written for this stage; the steward writes it (the earlier line is in the history entry of 2026-12-05 10:30 PM PST).
- Record: `version/stage_record.json`.

### 2026-12-13 12:39 PM PST, stage change: In-game acceptance (Stage 6) to Walk brief (Stage 7) (by RUNNER)

- Why: In-game acceptance complete: in-game visit 1: exit met (27 of 27 in-game checks PASS on checked sites; repaired in the sitting and shown both ways: sc_repair_on_machine, sc_whole_journey, sc_whole_second_order; strange things all explained or filed; savegame C:\Users\Mandrake\AppData\LocalLow\Ludeon Studios\RimWorld by Ludeon Studios\Saves\WRECKEDMACHINES_0.1.0_WALK_REBUILT_20261213_111405.rws)
- Checks passed: order, by, version, hold, steward_confirms, exit_met, build_match, unrun_run.
- Steward confirms: the program's reading of the exit on 1ea51a459a51: in-game visit 1: exit met (27 of 27 in-game checks PASS on checked sites; repaired in the sitting and shown both ways: sc_repair_on_machine, sc_whole_journey, sc_whole_second_order; strange things all explained or filed; savegame C:\Users\Mandrake\AppData\LocalLow\Ludeon Studios\RimWorld by Ludeon Studios\Saves\WRECKEDMACHINES_0.1.0_WALK_REBUILT_20261213_111405.rws)
- Card: in_game
- Card by: program
- Card commit: 1ea51a459a5195d2ac694cf8004c50efdfc4d197
- Was, "Stage now": - **Stage now:** Stage 6, in-game acceptance, since 2026-12-11 8:35 PM PST (`version/stage_record.json`).
- Was, "Waiting on": - **Waiting on:** not yet written for this stage; the steward writes it (the earlier line is in the history entry of 2026-12-11 8:35 PM PST).
- Record: `version/stage_record.json`.

### 2026-12-13 12:54 PM PST, stage change: Walk brief (Stage 7) to His live walk (Stage 8) (by RUNNER)

- Why: Walk brief complete: the walk configuration and earlier cards can be read
- Checks passed: order, by, version, hold, walk_checks_stand, walk_brief, walk_stage, walk_items_closed.
- Steward confirms: the program's reading of the exit on 40ccf94659eb: the walk configuration and earlier cards can be read
- Card: pre_human
- Card by: program
- Card commit: 40ccf94659eb6d044393d9bd305bf08cfb7d101e
- Was, "Stage now": - **Stage now:** Stage 7, the walk brief, since 2026-12-13 12:39 PM PST (`version/stage_record.json`).
- Was, "Waiting on": - **Waiting on:** not yet written for this stage; the steward writes it (the earlier line is in the history entry of 2026-12-13 12:39 PM PST).
- Record: `version/stage_record.json`.

### 2026-12-13 3:23 PM PST, stage change: His live walk (Stage 8) to Version passed (Passed) (by CONDUCTOR)

- Why: His pass of this version
- Checks passed: .
- Owner said: OWNER:1797204171928281588
- Pass note: design/concepts/WreckedMachines/version/passes/0.1.0.json
- Was, "Stage now": - **Stage now:** Stage 8, his live walk, since 2026-12-13 12:54 PM PST (`version/stage_record.json`).
- Was, "Waiting on": - **Waiting on:** not yet written for this stage; the steward writes it (the earlier line is in the history entry of 2026-12-13 12:54 PM PST).
- Record: `version/stage_record.json`.
