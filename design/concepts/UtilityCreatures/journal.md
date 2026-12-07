# UtilityCreatures: journal

This is the mod's memory for the Maturation Pipeline (`design/specs/2026-11-13-maturation-pipeline.md` §5, "The steward and the journal").
The top part, **the mod as it stands**, is rewritten at every stage change and stays under two screens. The
**history** below it is only ever added to.

Utility creatures entered the pipeline at intake from the Pre-Design Concepts store. The owner picked the concept to
flesh out on his card of 9:25 PM PST 2026-11-27 (OWNER:1795844069039574736), and two design-talk passes followed by card
the same night. The store rule makes a picked concept a mod at the intake (`design/pre_design_concepts/README.md`).
Admission does not move it past intake.

## The mod as it stands

- **Waiting on:** not yet written for this stage; the steward writes it (the earlier line is in the history entry of 2026-12-06 6:32 PM PST).
- **Stage now:** Stage 6, in-game acceptance, since 2026-12-06 6:32 PM PST (`version/stage_record.json`).
- **Mod:** `src/RimMandrake/UtilityCreatures` (proposed: mandrake.rm.utilitycreatures, namespace
  RimMandrake.UtilityCreatures, prefix RM_). The folder does not exist yet.
- **Design Version:** 0.1.0, open (`version/VERSION.json`). No locked design. His answers so far and the open points:
  `admission_proposal.md`.
- **Design input:** `design/pre_design_concepts/utility_creatures.md` (his words, both design-talk passes, word for
  word); the dry walk `design/concepts/_dry_walk/UtilityCreatures/` (a stand-in's answers, input only).
- **First-touch Designer item:** RIMMANDRAKE_DESIGN_UTILITY_CREATURES_FIRST_TOUCH_TWO_ANIMALS.
- **Next:** on his recorded answer to turn 2, a new Designer press runs stage 2 (the edge: which meta-rule the digger
  follows, the feller's own behaviour, the ordered dig's result, the form of training).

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
