# DirectSun: journal

This is the mod's memory for the Maturation Pipeline (`design/specs/2026-11-13-maturation-pipeline.md` §5, "The steward and the journal").
The top part, **the mod as it stands**, is rewritten at every stage change and stays under two screens. The
**history** below it is only ever added to.

DirectSun entered the pipeline at intake on the owner's card of 2026-11-27 9:25 PM PST: "I'd like it to remain as part
of Direct Sun, as an addition to the obvious shade induced by hard walls. We should also add shadows cast by
mountain-covered squares that are much larger than short walls would, so you get a feel for said mountain on the map
depending on the sun angle. Very cool! So Tree Shade + Direct sun + mountain shade should all receive this design
attention now to bring it to a full modern design with tests, etc." (item
RIMMANDRAKE_ADMIT_DIRECT_SUN_WITH_TREE_AND_MOUNTAIN_SHADE). His words ask for design attention; they start no build.

## The mod as it stands

- **Waiting on:** RIMMANDRAKE_REBUILD_DIRECTSUN_WALK_SAVE_AND_VERIFY_LOOK_READY (game-only: deploy f6dedce024, re-run touched Stage 6 checks, rebuild walk save and confirm walk_look READY once the 2026-12-14 game-work pause lifts)
- **Stage now:** Stage 6, in-game acceptance, since 2026-12-15 5:21 PM PST (`version/stage_record.json`).
- **Mod:** no shipping folder of its own. The code is in `src/RimMandrake/CreatureBehaviors` (a member of
  `mandrake.rm.biomes`, namespace `RimMandrake.CreatureBehaviors`); the shade-gear defs in
  `src/RimMandrake/EnvironmentalHazards`; the air-heat defs in TheForge, TerminalBiomes and Greentide.
- **Design Version:** 0.1.0, open (`version/VERSION.json`). No locked design. The proposed vision and bars:
  `admission_proposal.md` (a proposal for the Designer and the owner, not a lock).
- **Open question he named (2026-11-26):** merged into Baroque Biomes, or stand-alone. Recorded, not answered.
- **Design input:** `old-designs:design/RimMandrake/unified_direct_sun_heat_2026-10-19.md`,
  `old-designs:design/RimMandrake/tree_shade_model_2026-10-19.md`, `old-designs:design/RimMandrake/sun_and_shade_modularity_2026-10-19.md`,
  `design/RimMandrake/shadecraft_lessons_design_2026-10-31.md` (written before the pipeline; input, not settled).
- **Designer item:** RIMMANDRAKE_ADMIT_DIRECT_SUN_WITH_TREE_AND_MOUNTAIN_SHADE.
- **Next:** the Conductor brings the questions to the owner; then the move from intake to the Designer.

## History

### 2026-11-27 9:57 PM PST, admitted to ideas waiting (Intake) (by BENCH)

- 2026-11-27, BENCH: seeded at intake. Measured the same day: 24 core C# files (5812 lines) in Creature Behaviors;
  `selftest_sun_heat.py` 65/65, `selftest_direct_sun.py`, `selftest_tree_crowns.py` and `selftest_shade_lessons.py`
  ALL PASS, `selftest_planet_fixed_sun.py` 72/72; mountain shade has no design and no code (rock casts the lee of a
  wall, height 1). Detail: `admission_proposal.md` §What exists.

### 2026-11-27 10:12 PM PST, stage change: ideas waiting (Intake) to Designer (Stage 1) (by CONDUCTOR)

- Why: his order of 9:25 PM PST 2026-11-27: design attention now for Direct Sun with tree shade and mountain shade; admission page design/concepts/DirectSun/admission_proposal.md (bda9d44fc2); hand act folded into RIMMANDRAKE_BUILD_DESIGN_ONLY_SWITCH_DESIGNER_STOPS_WITH_BUILDS
- Checks passed: order, by, version, hold, intake_closed.
- Was, "Stage now": - **Stage now:** Intake, ideas waiting, since 2026-11-27 9:57 PM PST.
- Was, "Waiting on": - **Waiting on:** the Conductor, who reads `admission_proposal.md` and brings its two questions to the owner; its readiness list (none written yet) and its switch, which is OFF (`./pipe off DirectSun`).
- Record: `version/stage_record.json`.

### 2026-12-05 7:58 PM PST, stage change: Designer (Stage 1) to Preflight (Stage 2) (by RUNNER)

- Why: the program reads the locked Design Version
- Checks passed: order, by, version, hold, locked.
- Program exit: True
- Was, "Stage now": - **Stage now:** Stage 1, the Designer, since 2026-11-27 10:12 PM PST (`version/stage_record.json`).
- Was, "Waiting on": - **Waiting on:** not yet written for this stage; the steward writes it (the earlier line is in the history entry of 2026-11-27 10:12 PM PST).
- Record: `version/stage_record.json`.

### 2026-12-05 9:19 PM PST, stage change: Preflight (Stage 2) to Offline build (Stage 3) (by RUNNER)

- Why: preflight routes all 25 remaining refusals to offline build
- Checks passed: order, by, version, hold, preflight_record.
- Program exit: True
- Was, "Stage now": - **Stage now:** Stage 2, preflight, since 2026-12-05 7:58 PM PST (`version/stage_record.json`).
- Was, "Waiting on": - **Waiting on:** not yet written for this stage; the steward writes it (the earlier line is in the history entry of 2026-12-05 7:58 PM PST).
- Record: `version/stage_record.json`.

### 2026-12-05 10:25 PM PST, offline build batch 1 (RIMMANDRAKE_AUTOBUILD_DIRECTSUN_THIRTYONE_BARS_LEFT, BENCH helper)

- Built bundle step 2 (the settings hub, one change): `decoyShadeEnabled` and `smokeHazeEffectsEnabled` off as shipped
  with labels that say so; the decoy tarp leaves the build menu while its row is off (`RM_DecoyTarpBuildMenu` in
  `RM_FalseShade.cs`); rows `mountainShadeEnabled` and `shadeTakesLightEnabled` (rule `R_new_rows`, default on; the
  mountain layer and the light share of steps 4 and 5 read them). The three tuning rows wait for steps 4 and 5. DLL rebuilt.
- New C# cases `C_settings_defaults` and `C_no_condition_lengthens`, each red on the parent and on a planted fault
  (`version/evidence/red_seen.json`, with `T_SUN_HEAT`, `C_cast_length` and `C_no_biome_input` of the edited Program.cs).
- New `src/RimMandrake/CreatureBehaviors/live_direct_sun_scenes.py`: a modcheck suite with five scenes
  (cover at two heights, settings each off, forest floor, animals dash, colonist shade path), not run in a game yet;
  its smoke selftest `selftest_live_direct_sun_scenes.py` (a toy world, 12 planted faults caught, no PASS on an empty game).
- Bars not runnable: 30 before, 16 after (`maturation.py next DirectSun`).

### 2026-12-06 1:15 AM PST, offline build batch 2 (RIMMANDRAKE_AUTOBUILD_DIRECTSUN_SEVENTEEN_BARS_LEFT, Gemini)

- Landed the stopped run's offline mountain-shade and light-share work (`RM_MountainShadeMath.cs`, `RM_LightSharePatches.cs`,
  `RM_MapComponent_ShadeGrid.cs`, `RM_CreatureBehaviorsMod.cs` tuning rows, `C_mountain_fake_map`, `C_band_rebuild_equal`,
  `C_light_share`) and completed the remaining DirectSun 0.1.0 C# work:
  - mountain band drawing in the shared rendered-shadow layer (`RM_MountainShade.StampBandShadow` + `RM_ShadeOverlay.cs`,
    `DrawnShadowCells` / `CrownShadowReport` `bandBuilt`/`bandDrawn`, max-joined under `renderedCrownShadows`);
  - spread shade-grid periodic recompute (`RM_ShadeSweepKernel` 64-slice double-buffered sweep, settings-change trigger);
  - weather-scaled sun-dash gating (`RM_ShadeHop.cs` `OpenSunExposure`/`OpenSunIsHot` + `RM_DashMath.NeedsShadeInSun`);
  - natural-sand glare gating across sunlit maps (`RM_GlareBlind.cs` checks `sandGlareEnabled`, `GlareFloorAt`, default `RM_GlareBlind`).
- Registered `RM_MountainShadeMath.cs` and `RM_LightSharePatches.cs` in `code_home.json` and `replay/replay_directsun.py`.
- Rebuilt `RimMandrake.CreatureBehaviors.dll` and `.srchash` (0 warnings, 0 errors); `selftest_sun_heat.py` 71/71 passed;
  all 12 offline deciders certified and seen red (`version/evidence/red_seen.json`, `maturation.py certificate DirectSun --run` OK).
- Completed all 14 remaining live scene chains in `live_direct_sun_scenes.py` (19 chains total) and extended
  `selftest_live_direct_sun_scenes.py` (85/85 PASS, 18/18 planted faults caught, 0 PASS on an empty game).
- Drafted and filled `version/live_plan.md` (5 dense scenarios covering all 37 locked bars and 22 stage-6 checks).
- Bars not runnable: 16 before, 0 non-walk bars after (36/37 runnable; only `inv_drawn_crown_shadow` has stage-8 owner look `sc_greatbole_review`).
- Owed next (independent acts): fresh census for `version/build_state.md` (`mod_built.py`), fresh code read (`fresh_reader.py`),
  Conductor confirmation of stage-8 walk bar `inv_drawn_crown_shadow`, and the Stage 6 live pass on a free game.

### 2026-12-10 4:07 AM PST, stage change: Offline build (Stage 3) to Blind challenge, tests first (Stages 4 and 5) (by BENCH)

- Why: steward run RIMMANDRAKE_CONFIRM_DIRECTSUN_OFFLINE_BUILD_HAND_STEPS: only hand step walk_bars_confirmed was left; read and holds
- Checks passed: order, by, version, hold, every_bar_has_a_check_that_runs, walk_bars_confirmed, game_side_build, mod_built, table_version, one_round, judge_certificate.
- Steward confirms: inv_drawn_crown_shadow: read its deciders in version/test_table.json. sc_mountain_band_drawn: scene entry in scenes.json (kind acceptance, staged_by script, with its foil 'Drawn shadows on the ground' off); entry point live_direct_sun_scenes.py::scene_mountain_band_drawn exists, compiles, raises no MISSING TOOL; the bridge reads it calls (RM_ShadeOverlay.DrawnShadowCells, CrownShadowReport with bandDrawn) exist in RM_ShadeOverlay.cs; its script item RIMMANDRAKE_SCRIPT_DIRECT_SUN_SCENES_EACH_WITH_ITS_FOIL is done; it is runnable, UNRUN, owed to Stage 6. Support T_TREE_CROWNS rerun now: ALL PASS rc 0, its planted drawn_shadow fault caught. sc_greatbole_review is the owner's stage-8 look (hold owner_review, save CROWN_SHADOW_GREATBOLE_REVIEW). Verdict: holds; only his look waits.
- Blind cycle 1 of this visit (1 in all).
- Was, "Stage now": - **Stage now:** Stage 3, offline build, since 2026-12-05 9:19 PM PST (`version/stage_record.json`).
- Was, "Waiting on": - **Waiting on:** not yet written for this stage; the steward writes it (the earlier line is in the history entry of 2026-12-05 9:19 PM PST).
- Record: `version/stage_record.json`.

### 2026-12-11, two blind-round bar texts repaired on the Conductor's act

- Authority: `CONDUCTOR:1797021683346636513`, per-ruling `CONDUCTOR_AUTHORITY_DECIDE_NO_ASKING_MOM`, on `RIMMANDRAKE_REPAIR_TWO_DIRECTSUN_BARS_THE_JUDGE_CLASSED_FLAWED`; the Conductor's decision, not the user's word. No bar is loosened.
- Evidence: the last rows of `version/judge_looks/verdicts.jsonl` (2026-12-11T20:29:51Z), `LOOK-DirectSun-blind_round-1-9c9562`, BAR FLAWED on `inv_settings` and `inv_shade_haze`, CALIBRATED.
- `inv_settings` now names the rows that ship in Mod Settings, each default, and that each switch turns off and on; it has a mountain-shade row and the decoy and smoke-haze rows ship off. `inv_shade_haze` now says smoke and haze do not make a cast shadow longer, as `one_rule_every_map` says. The haze row stays off; the haze code stays until the user rules on removing it (`RM_ShadeHaze.cs`, `RM_MapComponent_ShadeGrid.cs`).
- `tree.json` is not touched: its `one_rule_every_map` intent still calls the haze "recommended for retirement", a sentence that is no bar, and a change to `tree.json` would void the Stage 4 exam frozen against the tree.
- Lost: nothing in the game. Undo: revert the repair commit and re-pin.

### Conductor interventions

- CONDUCTOR INTERVENED (stage 6, 2026-12-11 4:15 PM PST, kind decision): DirectSun 0.1.0 blind challenge: every bar with an offline check has a sealed blind PASS on the build (look a45fa4 PASS 21 of 21 at 8e774e6bc0; look 387495 passed 13 and refused inv_settings; its repair 641db93e0fab seen red then green; look ed13e9 PASS 15 of 15, loop validated). The 14 clauses left (look 99b9e4, LATER STAGE, no refusal) have only live scenes or his walk as their checks, and a thing that only a later stage decides never holds an earlier stage back. lost: no cycle_1 record folder exists, because judge_beside writes one only on PASS or POLISH. undo: maturation.py advance DirectSun --to blind_challenge. Source: maturation.py advance by BENCH, cycle 1.

### 2026-12-11 4:15 PM PST, stage change: Blind challenge, tests first (Stages 4 and 5) to In-game acceptance (Stage 6) (by BENCH)

- Why: DirectSun 0.1.0 blind challenge: every bar with an offline check has a sealed blind PASS on the build (look a45fa4 PASS 21 of 21 at 8e774e6bc0; look 387495 passed 13 and refused inv_settings; its repair 641db93e0fab seen red then green; look ed13e9 PASS 15 of 15, loop validated). The 14 clauses left (look 99b9e4, LATER STAGE, no refusal) have only live scenes or his walk as their checks, and a thing that only a later stage decides never holds an earlier stage back. lost: no cycle_1 record folder exists, because judge_beside writes one only on PASS or POLISH. undo: maturation.py advance DirectSun --to blind_challenge
- Checks passed: order, by, version, hold, steward_confirms, exit_met, judge_certificate.
- Steward confirms: the Conductor read design/concepts/DirectSun/version/judge_looks/verdicts.jsonl: unit rm-card-look-directsun-1-1b68e5696219 loop validated (looks 387495, ed13e9 PASS); unit rm-card-look-directsun-1-fdd6e5639d1d look 99b9e4 LATER STAGE with no refusal
- Conductor decision: DirectSun 0.1.0 blind challenge: every bar with an offline check has a sealed blind PASS on the build (look a45fa4 PASS 21 of 21 at 8e774e6bc0; look 387495 passed 13 and refused inv_settings; its repair 641db93e0fab seen red then green; look ed13e9 PASS 15 of 15, loop validated). The 14 clauses left (look 99b9e4, LATER STAGE, no refusal) have only live scenes or his walk as their checks, and a thing that only a later stage decides never holds an earlier stage back. lost: no cycle_1 record folder exists, because judge_beside writes one only on PASS or POLISH. undo: maturation.py advance DirectSun --to blind_challenge
- Owner said: per-ruling RIMMANDRAKE_ENACT_CONDUCTOR_MAY_DO_ALL_BUT_FIVE_ACTS: DirectSun 0.1.0 blind challenge: every bar with an offline check has a sealed blind PASS on the build (look a45fa4 PASS 21 of 21 at 8e774e6bc0; look 387495 passed 13 and refused inv_settings; its repair 641db93e0fab seen red then green; look ed13e9 PASS 15 of 15, loop validated). The 14 clauses left (look 99b9e4, LATER STAGE, no refusal) have only live scenes or his walk as their checks, and a thing that only a later stage decides never holds an earlier stage back. lost: no cycle_1 record folder exists, because judge_beside writes one only on PASS or POLISH. undo: maturation.py advance DirectSun --to blind_challenge
- Was, "Stage now": - **Stage now:** Stages 4 and 5, the blind challenge (tests first), since 2026-12-10 4:07 AM PST (`version/stage_record.json`).
- Was, "Waiting on": - **Waiting on:** not yet written for this stage; the steward writes it (the earlier line is in the history entry of 2026-12-10 4:07 AM PST).
- Record: `version/stage_record.json`.

### 2026-12-11 10:37 PM PST, stage change: In-game acceptance (Stage 6) to In-game acceptance (Stage 6) (by BENCH)

- Why: delegated: steward of visit 1. Every open line needs the live game: 9 checks repaired offline (toy world 85/85, parent red) that a game must show both ways (owner RIMMANDRAKE_SHOW_DIRECTSUN_REPAIRED_SCENES_BOTH_WAYS_LIVE), sc_mountain_band_drawn spoiled, the walk build read and the savegame. No mod line goes back: the one mod fault (mast lee read 'shade tent') is fixed at b85e76511b with red/green and a sealed fresh read.
- Checks passed: order, by, version, hold.
- Steward confirms: Read visit_1 SUMMARY.md, rows.jsonl (94 rows) and evidence: 25 UNRESOLVED rows classed APPARATUS FAULT on evidence; 5 counted repairs completed (class, commit, plant; planted logs read FAIL); 11 open lines classed HARNESS/SITE and repaired at 96466010b1 and 2d946b01bd, 2 of them needless and removed (c5bd94d172); mod fix b85e76511b with fresh reads sealed (reader fixes cb63f38e6d, f5de2254ef, 367fe9c160). Verdict: game-only, next visit.
- Was, "Stage now": - **Stage now:** Stage 6, in-game acceptance, since 2026-12-11 4:15 PM PST (`version/stage_record.json`).
- Was, "Waiting on": - **Waiting on:** not yet written for this stage; the steward writes it (the earlier line is in the history entry of 2026-12-11 4:15 PM PST).
- Record: `version/stage_record.json`.

### 2026-12-15 5:21 PM PST, stage change: In-game acceptance (Stage 6) to In-game acceptance (Stage 6) (by BENCH)

- Why: delegated: steward of visit 2. All 19 Stage 6 checks read PASS on 1a7f384038 (strange_open 0, fix_readers_owed 0, undecided_bars 0), and exit_met stayed false only because walk_stage.py --rebuild read NOT READY (19 defects) before account-end stop ct_001189 ended the driver. Every offline-fixable mod layering, drawn-shade, staging, and certificate fault is fixed test-first at 4c022e535617 + fresh-reader repair f6dedce024 (sealed at /mnt/d/ClaudeWork/scratch/rimmandrake/fresh_reads/4c022e535617a0ea214023bb06d46f2587308c41; all 24 offline bars certified OK). Only game-only Stage 6 work remains (deploy, re-run touched checks, walk_stage.py --rebuild + walk_look READY), filed as RIMMANDRAKE_REBUILD_DIRECTSUN_WALK_SAVE_AND_VERIFY_LOOK_READY (--needs game-up).
- Checks passed: order, by, version, hold.
- Steward confirms: Read visit_2/SUMMARY.md, rows.jsonl (38 rows: pass 1 17 PASS + 2 HARNESS repaired test-first at 99dd359e57 and 1e93353205; pass 2 19/19 PASS on 1a7f384038), walk_look.md (/mnt/d/ClaudeWork/rimmandrake/showings/walk_stage_DirectSun_20261215_162223/walk_look.md, NOT READY 19 defects), and captures D1/D2/D4/D5. Fixed offline-testable faults at 4c022e535617 + fresh-reader repair f6dedce024 (all 24 offline bars certified OK). Verdict: game-only, advance to in_game visit 3 on RIMMANDRAKE_REBUILD_DIRECTSUN_WALK_SAVE_AND_VERIFY_LOOK_READY.
- Was, "Stage now": - **Stage now:** Stage 6, in-game acceptance, since 2026-12-11 10:37 PM PST (`version/stage_record.json`).
- Was, "Waiting on": - **Waiting on:** not yet written for this stage; the steward writes it (the earlier line is in the history entry of 2026-12-11 10:37 PM PST).
- Record: `version/stage_record.json`.
