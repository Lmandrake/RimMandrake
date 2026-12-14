# WB-cause-RIMMANDRAKE-FIX-IGNITION-WALK-LOOK-FAULTS-BEFORE-RUN-THREE-20261214-132529

Worker: detached BENCH run, clone RIMMANDRAKE_CALIBRATE_WALK_LOOK_JUDGE_VANILLA_FAULTS_RUN_THREE.det (Archmagi). Started 2026-12-14.

## Members and class (step 1)

- RIMMANDRAKE_CALIBRATE_WALK_LOOK_JUDGE_VANILLA_FAULTS_RUN_THREE: 8 judge errors of Ignition walk look run 3
  (capture walk_look_Ignition_20261214_034912 on SteveDesktop). REAL: the walk-look judge brief did not name these
  looks. Each was checked on its tile (copies in /mnt/d/ClaudeWork/scratch/rm_runthree_tiles) and in game source:
  - soil texture repeat line (02_Plumes t33): a column step of 4.2 grey levels at px 319 of 574, against a median of 0.4.
  - windswept sand (03_Ash t44): SectionLayer_Sand blends each cell's sandGrid depth over its vertices, so a 3x3
    block draws as a soft pale patch.
  - two edges of the dawn shed shadow (06_Blast t31, t39): the shed is out of both pictures.
  - PavedTile cut to one row by the top edge of t39: the dark strip spans 3 cells (287 px), with a seam on the cell line.
  - undrafted Thin colonist Lyn (08_Foam_path t10, t11): PawnRenderUtility.CarryWeaponOpenly is false while the
    colonist is undrafted, so the game draws no sprayer.

## Groups done

- The brief now names the five looks, d15045694e. A haze, smoke, ash or soot of the station that stops in a straight
  line stays a fault. New case: t_the_brief_names_run_three_base_game_looks, red on base (2 fail) and green after.
- Fresh read (Codex gpt-6.2-sol) sealed. walk_look.py had no finding. The reader found a test gap in the crop limit
  of selftest_walk_look.py and repaired it at ae90840e7e. selftest_walk_look PASS at ae90840e7e.

## Outcome

Member closed at d15045694e. The sibling items RIMMANDRAKE_CALIBRATE_WALK_LOOK_JUDGE_VANILLA_ART_FAULTS and
RIMMANDRAKE_CALIBRATE_WALK_LOOK_JUDGE_VANILLA_FAULTS_RUN_TWO each got a note: d15045694e covers their soil-seam,
sand and shed-shadow parts.
