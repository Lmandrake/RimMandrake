# UtilityCreatures: journal

This is the mod's memory for the Maturation Pipeline (`design/specs/2026-11-13-maturation-pipeline.md` §5, "The steward and the journal").
The top part, **the mod as it stands**, is rewritten at every stage change and stays under two screens. The
**history** below it is only ever added to.

Utility creatures entered the pipeline at intake from the Pre-Design Concepts store. The owner picked the concept to
flesh out on his card of 9:25 PM PST 2026-11-27 (OWNER:1795844069039574736), and two design-talk passes followed by card
the same night. The store rule makes a picked concept a mod at the intake (`design/pre_design_concepts/README.md`).
Admission does not move it past intake.

## The mod as it stands

- **Waiting on:** his next scope decision
- **Stage now:** Version passed on his word, since 2026-12-11 2:04 PM PST (`version/stage_record.json`).
- **Mod:** `src/RimMandrake/UtilityCreatures` (`mandrake.rm.utilitycreatures`, namespace `RimMandrake.UtilityCreatures`, prefix `RM_`; built, `mod_built.py check UtilityCreatures` BUILT: built 31, partial 2 for custom species art/names awaiting species design sittings).
- **Design Version:** 0.1.0, locked on 2026-12-06 (`version/VERSION.json`, 28 locked bars in `version/locked_bars.json`).
- **Design input:** `design/pre_design_concepts/utility_creatures.md` (his words, both design-talk passes, word for
  word); `plan.md`, `tree.json`, `record.json`, `scenes.json`.
- **Stage 6 visits:** visit 1 (`version/in_game/visit_1/SUMMARY.md`) passed 7 of 7 checks on `018ba695082` with 0 open strange items and all 7 visit-1 mod fixes reviewed `sound` (`fix_reviews.jsonl`); visit 2 opened on 2026-12-10 to re-run the 7 checks on the updated build after `25744f9cf32`, `0b5df79429d`, and `43ca46b63eb`.
- **Next:** once live item `RIMMANDRAKE_READ_UTILITYCREATURES_BUILD_STATE_THEN_JUDGE_WALK_LOOK` closes and the `Offline build` card auto-completes from the green certificate, Stage 6 visit 2 runs the 7 checks on the current build.

## History

### 2026-11-28 9:48 PM PST, admitted to ideas waiting (Intake) (by BENCH)

- BENCH, item RIMMANDRAKE_FLESH_OUT_UTILITY_CREATURES_AND_SHARED_SPOTS_HIS_PICK: seeded at intake. Measured the same
  day: no mod folder (`src/RimMandrake/UtilityCreatures` absent). Settled by his cards: animals only (droids go to the
  droid mod), no shovel, the animal digs by itself and training directs it, one click one job, three meta-rules for its
  own digging, each species specified with him, first version two animals (dig and cut).

### 2026-12-05 4:56 PM PST, Designer stage 1 waits on him (by BENCH)

- BENCH, item RIMMANDRAKE_DESIGN_UTILITY_CREATURES_FIRST_TOUCH_TWO_ANIMALS: pressed the Designer (`role_launch.py
  run-now --role Designer`). Stage 0 took three launches: two died at `./sync`'s `git fetch` timeout (void_system), the
  third ended done. Stage 1 sent turn 1 (`turn_01.md`). Readiness list written (`version/readiness.md`).

### 2026-12-06 5:57 AM PST, stage change: ideas waiting (Intake) to Designer (Stage 1) (by RUNNER)

- Why: the Designer ran on this mod and its Design Version is locked; the admission move was not recorded: the program reads the locked Design Version
- Checks passed: order, by, version, hold, intake_closed.
- Program exit: True
- Was, "Stage now": - **Stage now:** Intake, ideas waiting, since 2026-11-28 9:48 PM PST.
- Was, "Waiting on": - **Waiting on:** his answers to the Designer's turn 2 (two asks: approve the redrafted root claim; what one command covers, an area or one target; `turn_02.md`). He answered turn 1 at 5:21 PM PST 2026-12-05: two new species, the digger digs pits outside home and mines rock, each nature runs both ways (the feller replants, the digger fills pits back), control by penning. Stage 1 `waiting_owner` again. Readiness: `version/readiness.md` (NOT READY for a build: the design is not locked; no BLOCKS on the Designer's path).
- Record: `version/stage_record.json`.

### 2026-12-06 5:57 AM PST, stage change: Designer (Stage 1) to Preflight (Stage 2) (by RUNNER)

- Why: the program reads the locked Design Version
- Checks passed: order, by, version, hold, locked.
- Program exit: True
- Was, "Stage now": - **Stage now:** Stage 1, the Designer, since 2026-12-06 5:57 AM PST (`version/stage_record.json`).
- Was, "Waiting on": - **Waiting on:** not yet written for this stage; the steward writes it (the earlier line is in the history entry of 2026-12-06 5:57 AM PST).
- Record: `version/stage_record.json`.

### 2026-12-06 7:37 AM PST, stage change: Preflight (Stage 2) to Offline build (Stage 3) (by RUNNER)

- Why: preflight routes all 13 remaining refusals to offline build
- Checks passed: order, by, version, hold, preflight_record.
- Program exit: True
- Was, "Stage now": - **Stage now:** Stage 2, preflight, since 2026-12-06 5:57 AM PST (`version/stage_record.json`).
- Was, "Waiting on": - **Waiting on:** not yet written for this stage; the steward writes it (the earlier line is in the history entry of 2026-12-06 5:57 AM PST).
- Record: `version/stage_record.json`.

### 2026-12-06 2:15 PM PST, Offline build (Stage 3) mod, DLL, offline kernels and checks built (by BENCH)

- BENCH, item RIMMANDRAKE_AUTOBUILD_UTILITYCREATURES_THIRTY_BARS_LEFT_RUN_TWO: built `src/RimMandrake/UtilityCreatures` (`About/About.xml`, working species `RM_UtilityDigger` and `RM_UtilityFeller` with placeholder art awaiting species sittings, `RM_Train_DigPit` and `RM_Train_ClearTrees`, `RM_UtilityWorkSpeed`, JobDefs, `Animal_PreWander` ThinkTreeDef, Verse-free offline kernels in `Source/Kernel/`, game-side comp/designator/job drivers/signs/Mod Settings/proof surface, `Assemblies/RimMandrakeUtilityCreatures.dll` + `.srchash`), all 6 offline selftests with `red-seen` proofs, `validation.py` (`sc_command_yard`, `sc_left_to_nature`, `sc_whole_season`, `st_settings_page`), `small_list.json` (`utilitycreatures_list`), updated `version/test_table.json` (not-runnable bars 28 -> 0), fresh build census, mutation census, and live plan.

### 2026-12-06 2:49 PM PST, stage change: Offline build (Stage 3) to Blind challenge, tests first (Stages 4 and 5) (by RUNNER)

- Why: Offline build complete: every exit test passes
- Checks passed: order, by, version, hold, every_bar_has_a_check_that_runs, game_side_build, mod_built, table_version, one_round, judge_certificate.
- Steward confirms: the program's reading of the exit on 3db2a4bbf4c9: every exit test passes
- Card: offline_build
- Card by: program
- Card commit: 3db2a4bbf4c9adb6347f669de5404216ec35cca6
- Blind cycle 1 of this visit (1 in all).
- Was, "Stage now": - **Stage now:** Stage 3, offline build, since 2026-12-06 7:37 AM PST (`version/stage_record.json`).
- Was, "Waiting on": - **Waiting on:** not yet written for this stage; the steward writes it (the earlier line is in the history entry of 2026-12-06 7:37 AM PST).
- Record: `version/stage_record.json`.

### 2026-12-06 6:32 PM PST, stage change: Blind challenge, tests first (Stages 4 and 5) to In-game acceptance (Stage 6) (by CONDUCTOR)

- Why: Conductor's call under his ruling of 6:30 PM PST 2026-12-06: a thing that a later test phase decides never holds a stage back
- Checks passed: order, by, version, hold, steward_confirms, exit_met, judge_certificate.
- Steward confirms: Conductor read blind cycle 1 (run rm-detached-bench-rimmandrake-judge-utilitycreatures-blind-1796601813): one mod Problem fixed test first; the one open Problem is a repair of three live scenes that only a game can show, item RIMMANDRAKE_SHOW_UTILITYCREATURES_SCENE_REPAIRS_BOTH_WAYS_LIVE, owed at the first in-game visit
- Owner said: OWNER:1796610713485254902
- Was, "Stage now": - **Stage now:** Stages 4 and 5, the blind challenge (tests first), since 2026-12-06 2:49 PM PST (`version/stage_record.json`).
- Was, "Waiting on": - **Waiting on:** not yet written for this stage; the steward writes it (the earlier line is in the history entry of 2026-12-06 2:49 PM PST).
- Record: `version/stage_record.json`.

### 2026-12-10 3:56 PM PST, stage change: In-game acceptance (Stage 6) to In-game acceptance (Stage 6) (by BENCH)

- Why: Steward run RIMMANDRAKE_ROUTE_UTILITYCREATURES_VISIT_ONE_FAILURES_BACK: visit 1 passed 7/7 Stage-6 checks on 018ba695082 with 0 open strange items and all 7 visit-1 mod fixes reviewed sound in fix_reviews.jsonl; no mod-wrong or unrepaired check remains from visit 1, so no road-back ticket is filed. Later commits 25744f9cf32, 0b5df79429d and 43ca46b63eb changed validation.py and mod Source/Defs/DLL so build_match requires re-running all 7 Stage-6 checks on the new build; opening Stage 6 visit 2 and refreshed offline red-seen and certificate (24/24 bars OK).
- Checks passed: order, by, version, hold.
- Was, "Stage now": - **Stage now:** Stage 6, in-game acceptance, since 2026-12-06 6:32 PM PST (`version/stage_record.json`).
- Was, "Waiting on": - **Waiting on:** not yet written for this stage; the steward writes it (the earlier line is in the history entry of 2026-12-06 6:32 PM PST).
- Record: `version/stage_record.json`.

### 2026-12-11 7:02 AM PST, stage change: In-game acceptance (Stage 6) to In-game acceptance (Stage 6) (by BENCH)

- Why: visit 2 exit not met: sc_command_yard's UNRESOLVED run classed MOD FAILURE from the closed hunt RIMMANDRAKE_CATCH_UTILITYCREATURES_COMMAND_DROP_BY_JOB_LOG (cause caught by job log, fixed test first at ef3d0f37f1, reader repair 26186bf537, scene fallback 645343d8b4); the fix changed the shipped C# so all 7 checks re-run on the new build in visit 3; no offline line is open, so no road back to offline_build
- Checks passed: order, by, version, hold.
- Steward confirms: read visit_2/SUMMARY.md and rows.jsonl: 6 of 7 PASS on 43ca46b63eb, sc_command_yard UNRESOLVED; classed MOD FAILURE on the hunt's evidence; the fix's selftests T_COMMAND_OVER_FORCED_WAIT and T_DIG_STANDS_BESIDE rc 0 on HEAD 46423fd6 and red-seen recorded; verdict: re-run every check on the fixed build
- Was, "Stage now": - **Stage now:** Stage 6, in-game acceptance, since 2026-12-10 3:56 PM PST (`version/stage_record.json`).
- Was, "Waiting on": - **Waiting on:** Stage 6 visit 2 live re-run of the 7 Stage-6 checks on the current build after live item RIMMANDRAKE_READ_UTILITYCREATURES_BUILD_STATE_THEN_JUDGE_WALK_LOOK closes and the Offline build card auto-completes.
- Record: `version/stage_record.json`.

### 2026-12-11 9:48 AM PST, stage change: In-game acceptance (Stage 6) to Walk brief (Stage 7) (by RUNNER)

- Why: In-game acceptance complete: in-game visit 3: exit met (7 of 7 in-game checks PASS on checked sites; strange things all explained or filed; savegame D:\ClaudeWork\rimmandrake\instances\b\Saves\UtilityCreatures_0.1.0_walk_v6.rws)
- Checks passed: order, by, version, hold, steward_confirms, exit_met, build_match, unrun_run.
- Steward confirms: the program's reading of the exit on 4572c8906988: in-game visit 3: exit met (7 of 7 in-game checks PASS on checked sites; strange things all explained or filed; savegame D:\ClaudeWork\rimmandrake\instances\b\Saves\UtilityCreatures_0.1.0_walk_v6.rws)
- Card: in_game
- Card by: program
- Card commit: 4572c8906988679886ca53a224a6bcff5cdcf103
- Was, "Stage now": - **Stage now:** Stage 6, in-game acceptance, since 2026-12-11 7:02 AM PST (`version/stage_record.json`).
- Was, "Waiting on": - **Waiting on:** not yet written for this stage; the steward writes it (the earlier line is in the history entry of 2026-12-11 7:02 AM PST).
- Record: `version/stage_record.json`.

### 2026-12-11 10:41 AM PST, stage change: Walk brief (Stage 7) to His live walk (Stage 8) (by RUNNER)

- Why: Walk brief complete: the walk configuration and earlier cards can be read
- Checks passed: order, by, version, hold, walk_checks_stand, walk_brief, walk_stage, walk_items_closed.
- Steward confirms: the program's reading of the exit on a50812467b93: the walk configuration and earlier cards can be read
- Card: pre_human
- Card by: program
- Card commit: a50812467b93bc40710bbeed095809ea1c8786b7
- Was, "Stage now": - **Stage now:** Stage 7, the walk brief, since 2026-12-11 9:48 AM PST (`version/stage_record.json`).
- Was, "Waiting on": - **Waiting on:** not yet written for this stage; the steward writes it (the earlier line is in the history entry of 2026-12-11 9:48 AM PST).
- Record: `version/stage_record.json`.

### 2026-12-11 2:04 PM PST, stage change: His live walk (Stage 8) to Version passed (Passed) (by CONDUCTOR)

- Why: His pass of this version
- Checks passed: .
- Owner said: Station 7 mod options look good. Station 5+6: excellent! Unless there's anything else to look at, full pass, and done with walk.
- Pass note: design/concepts/UtilityCreatures/version/passes/0.1.0.json
- Was, "Stage now": - **Stage now:** Stage 8, his live walk, since 2026-12-11 10:41 AM PST (`version/stage_record.json`).
- Was, "Waiting on": - **Waiting on:** not yet written for this stage; the steward writes it (the earlier line is in the history entry of 2026-12-11 10:41 AM PST).
- Record: `version/stage_record.json`.
