# Ignition journal

## The mod as it stands

- **Stage now:** Stage 8, his live walk, since 2026-12-11 12:54 PM PST (`version/stage_record.json`).
- **Version:** 0.1.0, first version under Evidence-for-Ask.
- **Bars:** See [the player sheet](sheet.md) and [the test table](version/test_table.md).
- **Open questions for him:** None. The December scope is his ruling. The record names the delegated root,
  flagship, ash implementation, local fire weather and the black-ground retreat decision.
- **Waiting on:** not yet written for this stage; the steward writes it (the earlier line is in the history entry of 2026-12-11 12:54 PM PST).

## History

### 2026-12-01 11:36 PM PST Designer pass

The scope came from OWNER:1796194902478540565. The Conductor's Evidence-for-Ask record is
CONDUCTOR:1796195129590678276. The ember model and proof suite were read at the upstream continuous-physics
revision. The local RimWorld 1.6 decompile gave the vanilla BlindSmoke shot and target rules.

The first Read gate required a structured result. Rimflow also required note text in addition to the authority
and reason. The validated north-star root stays at the draft walk path for this lock. The builder wires the live walk separately. The two cold readers passed the full exam. The removed red-sun leaf caused the control miss.

The first coverage reader repaired specific missing controls and pass readings in the proof scenes. The ordered
table also needed the live escape interaction, a real tier token and the per-bar runnable flag. The coverage
record refused the first reader's extra citations outside its input set. The repaired scenes reopened Write.
The exam-retake tool carried the Reader answers because the examined tree and sheet did not change. The fresh
coverage look takes an independent Codex result through the coverage gate's existing runner interface. The
ordinary launcher transports that look through Opus. The gate itself owns the signature. The repaired coverage set tests the distinct wind, gas, heat and escape cases
against their own matched controls. The locked bars keep their original words.
The coverage stop after the second refusal was released for one look. That independent look verified the
dry nonfuel direct-order foil and the tile-ground item draw while sand still covers a cache. The calibrated
gate signed the unchanged tree and sheet, and the launcher accepted Lock.

### Conductor interventions

- The black-ground retreat preference is in under Evidence-for-Ask. A cooled scar is eligible only while
  the actual route and air are safe. The owner can strike this choice.
- The ember warning and player fire-history marks stay outside the lock. The lethal exposure warning remains.
- The first fire weather is the visible convective column and bounded inflow. The following version list
  holds the wider weather work and the original menu rows.
- CONDUCTOR INTERVENED (stage 6, 2026-12-11 7:00 AM PST, kind decision): Ignition passes the Blind challenge on the Conductor's decision (Troubleshooter, 2026-12-11). Evidence: the blind look refused each_effect_once five times in five hours (1:47, 2:31, 3:24, 4:27 and 5:42 AM PST) on blind spots of the offline census selftest_handoff_census.py, each fixed, each followed by a new one, and the pipeline stopped the sixth as a circle. The census reads PASS now (8 of 8 rows) and its planted fault was replayed red on the file of now. The bar is an experience in the game (each blast's smoke shows once) and its live check sc_each_effect_once decides it at In-game acceptance: a thing that only a later stage can decide never holds an earlier stage back. The census stays as a guard; a further blind spot that no tenant mod uses is polish. lost: a doubled effect that the census misses and that the live scene does not stage is seen only at the walk. undo: maturation.py advance Ignition --to blind_challenge with a decision that names the miss. Source: maturation.py advance by BENCH, cycle 1.

### 2026-12-01 11:56 PM PST, version change: UNMEASURED to 0.1.0 (by RUNNER)

- Why: the program reads the locked Design Version
- The UNMEASURED record (at Designer (Stage 1)) is kept as `version/stage_record_UNMEASURED.json`.
- Was, "Stage now": - **Stage now:** Stage 1 Designer. The design lock is the exit.
- Record: `version/stage_record.json`.

### 2026-12-02 5:41 PM PST, stage change: Preflight (Stage 2) to Offline build (Stage 3) (by RUNNER)

- Why: preflight routes all 1 remaining refusals to offline build
- Checks passed: order, by, version, hold, preflight_record.
- Program exit: True
- Was, "Stage now": - **Stage now:** Stage 2, preflight, since 2026-12-01 11:56 PM PST (`version/stage_record.json`).
- Was, "Waiting on": - **Waiting on:** [Pipeline readiness](version/readiness.md). Build and game readings are owed on later cards.
- Record: `version/stage_record.json`.

### 2026-12-02 6:37 PM PST, stage change: Offline build (Stage 3) to Blind challenge, tests first (Stages 4 and 5) (by RUNNER)

- Why: Offline build complete: every exit test passes, read beside the live builder run rm-detached-bench-rimmandrake-autobuild-ignition-eighteen-1796262163, which goes on
- Checks passed: order, by, version, hold, every_bar_has_a_check_that_runs, table_version, one_round, judge_certificate.
- Steward confirms: the program's reading of the exit on 88a1be1b8027: every exit test passes, read beside the live builder run rm-detached-bench-rimmandrake-autobuild-ignition-eighteen-1796262163, which goes on
- Card: offline_build
- Card by: program
- Card commit: 88a1be1b80279d4c09fec2a3a9e5be6a54202ad9
- Blind cycle 1 of this visit (1 in all).
- Was, "Stage now": - **Stage now:** Stage 3, offline build, since 2026-12-02 5:41 PM PST (`version/stage_record.json`).
- Was, "Waiting on": - **Waiting on:** not yet written for this stage; the steward writes it (the earlier line is in the history entry of 2026-12-02 5:41 PM PST).
- Record: `version/stage_record.json`.

### 2026-12-02 7:20 PM PST, Stage 3 checks built (by BENCH, RIMMANDRAKE_AUTOBUILD_IGNITION_EIGHTEEN_BARS_LEFT)

- Built: one scene-library module per scenes.json scene (`src/RimMandrake/Ignition/scenes/sc_*.py`, 19), each a live
  `collect()` and a pure `decide()`; the names they read are on `version/runtime_surface.md` (made from `scenes/surface.py`
  and the four `surface_ext_*.py`). `validation.py --scene <id>` runs a module through `scene.py accept`.
- Offline proof: `T_SCENE_DECISIONS` (`selftest_ignition_scenes.py`): 19 scenes, 469 rows, 149 planted wrong games; green
  on a good game, FAIL with the mod loaded and its runtime absent, nothing decided blind, every plant FAIL, and a station
  frame check at a non-zero corner. Red seen on a planted fault (`version/evidence/red_seen.json`).
- Bars not runnable: 18 before, 0 after (`make_test_table.py`, now the table's `made_by`).
- In-game: all 19 scenes UNRUN (`version/in_game/unrun.jsonl`). Steve1 and Steve2 were free, but no game can load Ignition:
  the mod has no game-side build yet (no DLL, none of the runtime surface), so `scene.open` would refuse MOD_NOT_LOADED. The
  runtime is item RIMMANDRAKE_BUILD_IGNITION_FIRST_VERSION_FIRE_AND_AIR; each scene runs, red first, once that build loads.

### 2026-12-03 6:01 PM PST, stage change: Blind challenge, tests first (Stages 4 and 5) to In-game acceptance (Stage 6) (by RUNNER)

- Why: Blind challenge complete: blind cycle 1: exit met (the block says exit_met true and every file check agrees (0 offline bars, 0 deciders rerun PASS); lane-1 not_kernel UNSETTLED row(s) deferred to Stage 6, owed there: cover)
- Checks passed: order, by, version, hold, steward_confirms, exit_met, judge_certificate.
- Steward confirms: the program's reading of the exit on ae5e668ed5b2: blind cycle 1: exit met (the block says exit_met true and every file check agrees (0 offline bars, 0 deciders rerun PASS); lane-1 not_kernel UNSETTLED row(s) deferred to Stage 6, owed there: cover)
- Card: blind_challenge
- Card by: program
- Card commit: ae5e668ed5b2713d8d59f50c3b4e7eea5fdc9c23
- Was, "Stage now": - **Stage now:** Stages 4 and 5, the blind challenge (tests first), since 2026-12-02 6:37 PM PST (`version/stage_record.json`).
- Was, "Waiting on": - **Waiting on:** not yet written for this stage; the steward writes it (the earlier line is in the history entry of 2026-12-02 6:37 PM PST).
- Record: `version/stage_record.json`.

### 2026-12-04 12:54 PM PST, stage change: In-game acceptance (Stage 6) to In-game acceptance (Stage 6) (by BENCH)

- Why: steward of visit 1: the fresh read of 0187fe656ed found it broke plan.md §Scope (ash dropped Moving Dunes' sand eligibility) and fixed it at b7f57b81 (mod + sc_ash staging, test first); 5a451250d20 and d762a805314 read sound (9c7a32cc). The build changed, so build_match reads all 17 checks to run again on b7f57b81: game-only work, the next visit. No mod-wrong line is left unfixed; no bar is undecided offline. A new fresh reader validates b7f57b81.
- Checks passed: order, by, version, hold.
- Steward confirms: read visit_1/SUMMARY.md, rows.jsonl and the three mod fixes: 17/17 checks PASS on 1894db0e/0cff8e86; fixes 5a451250 and d762a805 sound (red at parent, green at fix); 0187fe65 unsound against the locked plan, fixed by this run at b7f57b81 (selftest_ignition 9/9, scenes 18/18, red-seen T_KERNEL_AND_CENSUS); judge-the-judge: the not-met reasons were RECORD GAP (fix readers owed), now written
- Was, "Stage now": - **Stage now:** Stage 6, in-game acceptance, since 2026-12-03 6:01 PM PST (`version/stage_record.json`).
- Was, "Waiting on": - **Waiting on:** not yet written for this stage; the steward writes it (the earlier line is in the history entry of 2026-12-03 6:01 PM PST).
- Record: `version/stage_record.json`.

### 2026-12-05 2:50 AM PST, stage change: In-game acceptance (Stage 6) to In-game acceptance (Stage 6) (by BENCH)

- Why: steward of visit 2 (run two): all 17 stage-6 checks read PASS on visit 2 (c3c3acdd) and its last rows; fix_readers_owed is empty (b7f57b81 read sound); no undecided bar, no hunt, no shortfall, strange_open 0. The one reason left is build_match: the smoke six-fault repair (36736be2, 213e8382, ed6db5c3, 416cb7c0; item RIMMANDRAKE_FIX_IGNITION_SMOKE_SIX_FAULTS_BEFORE_HIS_SECOND_LOOK) changed Air.cs, RM_IgnitionMapComponent.cs, SmokePaint.cs and RM_SmokePaint.cs after the walk build 745c3e1d, so all 17 checks must run again on the new build. Re-runs only, game-only: the next visit (in_game -> in_game). No mod-wrong line, no wrong check: nothing filed. The open set (early look fault 1, RIMMANDRAKE_SHOW_IGNITION_PLUME_GREY_DOWNWIND_NOT_GLOW) holds the next counted pass until his second look (RIMMANDRAKE_STAGE_IGNITION_MIDDAY_SAVE_FOR_HIS_SECOND_LOOK: before any counted pass).
- Checks passed: order, by, version, hold.
- Steward confirms: read maturation.py next Ignition at 8b2b338d: visit 2 exit not_met for 17 build-match re-runs only (rows all PASS, class none); judge-the-judge: all 17 reasons are REAL MISS of kind rerun-not-done caused by a later build, no RECORD GAP, no CRITERION FLAW; the one removed offline assertion since 745c3e1d (GameRulesTests 'a dense bank paints at full strength') encoded the 'flat pink sheet' fault the repair targets and is replaced by per-material bounded/monotonic, never-solid and thins-downwind asserts: not a weakening. Verdict: re-run visit.
- Was, "Stage now": - **Stage now:** Stage 6, in-game acceptance, since 2026-12-04 12:54 PM PST (`version/stage_record.json`).
- Was, "Waiting on": - **Waiting on:** not yet written for this stage; the steward writes it (the earlier line is in the history entry of 2026-12-04 12:54 PM PST).
- Record: `version/stage_record.json`.

### 2026-12-05 8:00 AM PST, stage change: In-game acceptance (Stage 6) to Walk brief (Stage 7) (by RUNNER)

- Why: In-game acceptance complete: in-game visit 3: exit met (17 of 17 in-game checks PASS on checked sites; repaired in the sitting and shown both ways: sc_breathing; strange things all explained or filed; savegame C:\Users\Mandrake\AppData\LocalLow\Ludeon Studios\RimWorld by Ludeon Studios\Saves\IGNITION_0.1.0_WALK_LABELLED.rws)
- Checks passed: order, by, version, hold, steward_confirms, exit_met, build_match, unrun_run.
- Steward confirms: the program's reading of the exit on 2676a3a4561d: in-game visit 3: exit met (17 of 17 in-game checks PASS on checked sites; repaired in the sitting and shown both ways: sc_breathing; strange things all explained or filed; savegame C:\Users\Mandrake\AppData\LocalLow\Ludeon Studios\RimWorld by Ludeon Studios\Saves\IGNITION_0.1.0_WALK_LABELLED.rws)
- Card: in_game
- Card by: program
- Card commit: 2676a3a4561dadfdf74deb2e4581ca7675b8ccde
- Was, "Stage now": - **Stage now:** Stage 6, in-game acceptance, since 2026-12-05 2:50 AM PST (`version/stage_record.json`).
- Was, "Waiting on": - **Waiting on:** not yet written for this stage; the steward writes it (the earlier line is in the history entry of 2026-12-05 2:50 AM PST).
- Record: `version/stage_record.json`.

### 2026-12-05 8:01 AM PST, stage change: Walk brief (Stage 7) to His live walk (Stage 8) (by RUNNER)

- Why: Walk brief complete: the walk configuration and earlier cards can be read
- Checks passed: order, by, version, hold, walk_checks_stand, walk_brief, walk_stage, walk_items_closed.
- Steward confirms: the program's reading of the exit on 1ab94651cb56: the walk configuration and earlier cards can be read
- Card: pre_human
- Card by: program
- Card commit: 1ab94651cb563d4e1e410472984b27fcf4076fd8
- Was, "Stage now": - **Stage now:** Stage 7, the walk brief, since 2026-12-05 8:00 AM PST (`version/stage_record.json`).
- Was, "Waiting on": - **Waiting on:** not yet written for this stage; the steward writes it (the earlier line is in the history entry of 2026-12-05 8:00 AM PST).
- Record: `version/stage_record.json`.

### 2026-12-05 11:10 AM PST, stage change: His live walk (Stage 8) to Version passed (Passed) (by BENCH)

- Why: His pass of this version
- Checks passed: .
- Owner said: Ignition walk. Ok, I've given you a lot of negative feedback, but you really outdid yourself here. 1-3 looks superb, pass. 4: red of the sky light approved. I couldn't figure out what you meant by the water, I didn't see anything useful there, but that might be ok. I like this level of red for now. Moving on to walk 2
- Pass note: design/concepts/Ignition/version/passes/0.1.0.json
- Was, "Stage now": - **Stage now:** Stage 8, his live walk, since 2026-12-05 8:01 AM PST (`version/stage_record.json`).
- Was, "Waiting on": - **Waiting on:** not yet written for this stage; the steward writes it (the earlier line is in the history entry of 2026-12-05 8:01 AM PST).
- Record: `version/stage_record.json`.

### 2026-12-06 12:44 AM PST, version change: 0.1.0 to 0.2.0 (by BENCH)

- Why: Ignition 0.2.0 opened on his scope card OWNER:1796542554096423798 (Move-in, storm and hot walls; two-part build per CONDUCTOR:1796544563754106035)
- The 0.1.0 record (at Version passed (Passed)) is kept as `version/stage_record_0.1.0.json`.
- Its numbered evidence (6 cycle, visit and arrival paths) is set aside in `version/previous/0.1.0`: `version/blind_challenge/cycle_1`, `version/in_game/early_rows.jsonl`, `version/in_game/visit_1`, `version/in_game/visit_2`, `version/in_game/visit_3`, `version/walk_brief/arrival_1.md`.
- Was, "Stage now": - **Stage now:** Version passed on his word, since 2026-12-05 11:10 AM PST (`version/stage_record.json`).
- Record: `version/stage_record.json`.

### 2026-12-06 2:04 AM PST, stage change: Preflight (Stage 2) to Offline build (Stage 3) (by RUNNER)

- Why: preflight routes all 16 remaining refusals to offline build
- Checks passed: order, by, version, hold, preflight_record.
- Program exit: True
- Was, "Stage now": - **Stage now:** Stage 2, preflight, since 2026-12-06 12:44 AM PST (`version/stage_record.json`).
- Was, "Waiting on": - **Waiting on:** his next scope decision
- Record: `version/stage_record.json`.

### 2026-12-06 2:31 AM PST, Stage 3 checks built for 5 of the 9 new bars (by BENCH, RIMMANDRAKE_AUTOBUILD_IGNITION_TEN_BARS_LEFT)

- blast_show_soot_on_things, blast_show_soot_on_pawns: new kernel RM_SootKernel (which things and floors a blast soots,
  charred near the centre and smudged at the edge; walls and shut doors on the side that faced the blast; RM_SootBook gives
  back the paint each had, and a colonist's removal or repaint clears it; pawn soot spans, washing in rain or water). Game
  side Game/Soot.cs; HediffDef RM_IgnitionSoot (a look only) drawn with vanilla's firefoam overlays tinted soot-black (no
  new art); ColorDefs RM_IgnitionSoot_Charred and _Smudged. Decider T_SOOT_ON_THINGS/PAWNS_OFFLINE (`--only soot`), red
  first (no suite), 11/11 green; the zero-harm case reads the shipped HediffDef.
- blast_show_smoke: RM_BlastSmokeShow plans a rising, non-spinning puff column, dark at the root and grey above, leaning
  downwind outdoors only, gone within 40 s (Explosive Knockback 0.2.0's walked look); drawn as vanilla Smoke flecks
  beneath the flyers' layer. Blast smoke's painted opacity is capped at 0.5 (RM_SmokePaint.MaxAlphaOf) so a thing thrown
  through it stays readable. Decider T_BLAST_SHOW_SMOKE_OFFLINE (`--only blast_show`), 6/6 over 15,360 cases.
- ash_storm: RM_AshStormKernel: a map-wide ash fall in a hard wind (Ignition's Gust level) lofts four times the ash and
  draws downwind sheets; a weather declares its ash through the new DefModExtension RM_IgnitionWeatherAsh (Pyrelands' Ash
  fall declares it at Pyrelands 0.3.0). Repair found by the test: a fall lofted from one fixed point per block laid
  stripes in a steady wind; it now lofts from a point that moves each step. Decider T_ASH_STORM_OFFLINE (`--only
  ash_storm`), 7/7.
- each_effect_once: selftest_handoff_census.py, red today by design (Explosive Knockback 0.3.0 and Pyrelands 0.3.0 remove
  their producers; this pass removes Mandrake Patches' "Set fire to" and Environmental Hazards' column); its own cases
  (`--selftest`) go red and green both ways.
- New switches Soot and Ash storm (plain on/off, default on). Remade runtime_surface.md (5 paint-cost names missing since
  2026-12-04). Test-table reads corrected for the soot and census rows (bookkeeping; no bar changed).

### 2026-12-06 3:42 AM PST, Stage 3 offline build completed for remaining 4 bars + 2 in-pass removals (by BENCH, RIMMANDRAKE_AUTOBUILD_IGNITION_TEN_BARS_LEFT)

- each_effect_once (in-pass removals, `dbb3ca19ed56`): removed EnvironmentalHazards `RM_MapComponent_ThresholdSmokeColumn` (and its 2 call sites in `RM_CompTimedTerrainBurn.cs`) and MandrakePatches `LightOrder` (`Source/LightOrder`, `Scenario/LightOrder`, `RM_Patches_JobDefs.xml`, settings, tests). Handoff census `T_HANDOFF_CENSUS_OFFLINE` moved 0/8 -> 2/8 (remaining 6 rows close in Explosive Knockback 0.3.0 and Pyrelands 0.3.0).
- foam_path_through_fire: built `RM_FoamPathKernel`, `Game/FoamPath.cs`, `Defs/ThingDefs/RM_Ignition_Sprayer.xml` (copied approved sprayer & splash PNGs, shield-belt note in description), plain switch `foamPathEnabled`, offline decider `T_FOAM_PATH_GATE_OFFLINE` (`FoamPathTests.cs`, 4/4 incl. 256-state gate with sleeping carrier skipped and mid-aim auto-warmup cancellation), and live scene `sc_foam_path_through_fire` (`dn_fire_rules`).
- fire_sense: built `RM_FireSenseKernel`, `Game/FireSense.cs` (wander/walk avoidance, step-away-from-fire including crawler & 2-cell upwind approach, meal before fire duty on any map by physical conditions), defs/patch (`RM_IgnitionStepAwayFromFire`, `RM_IgnitionEatBeforeFireDuty`, `Patches/RM_Ignition_StepAwayFromFire.xml`), plain switches `fireSenseEnabled` and `mealBeforeFireDutyEnabled`, offline decider `T_FIRE_SENSE_OFFLINE` (`FireSenseTests.cs`, 5/5), and live scene `sc_fire_sense` (`dn_fire_rules`).
- incoming_fire_from_upwind: built `RM_MovingFireKernel` (upwind edge chooser, blocked waits, calm + declared prevailing bearing, `FirePace` slider), `RM_IgnitionBiomeWind` & `RM_IgnitionWeatherSmoke` DefModExtensions, `RM_IgnitionIncomingFire` public API, plain switch `incomingFiresEnabled` + `firePace` slider, offline decider `T_INCOMING_FIRE_UPWIND_OFFLINE` (`IncomingFireTests.cs`, 5/5 over 72 wind angles), and live scene `sc_incoming_fire_upwind` (folded into `dn_turn_north`).
- fire_start_mark: built `RM_BurnRecordKernel`, `Game/FireStartMark.cs`, `Defs/ThingDefs/RM_Ignition_FireStartMark.xml` (selectable scorched mark at large fire origin, all 5 cause categories, reload survival, scar fade), plain switch `fireStartMarkEnabled`, offline decider `T_FIRE_START_MARK_OFFLINE` (`FireStartMarkTests.cs`, 4/4), and live scene `sc_fire_start_mark` (`dn_fire_rules`).
- Recorded `red-seen` proofs for all 4 new offline deciders and 6 stale/edited deciders; updated `live_plan.md` to 0.2.0 (27 bars across 13 dense scenarios), `exercises.json`, `scenes.json`, `runtime_surface.md`, and `test_table.json` (not-runnable bars 5 -> 1: only `each_effect_once`).

### 2026-12-06 11:14 AM PST, stage change: Offline build (Stage 3) to Blind challenge, tests first (Stages 4 and 5) (by RUNNER)

- Why: Offline build complete: every exit test passes, read beside the live builder run rm-detached-bench-rimmandrake-triage-ignition-builder-reso-1796583788, which goes on
- Checks passed: order, by, version, hold, every_bar_has_a_check_that_runs, game_side_build, mod_built, table_version, one_round, judge_certificate.
- Steward confirms: the program's reading of the exit on 4c197119aed1: every exit test passes, read beside the live builder run rm-detached-bench-rimmandrake-triage-ignition-builder-reso-1796583788, which goes on
- Card: offline_build
- Card by: program
- Card commit: 4c197119aed10b76068d0522218986be5dc87ad3
- Blind cycle 1 of this visit (1 in all).
- Was, "Stage now": - **Stage now:** Stage 3, offline build, since 2026-12-06 2:04 AM PST (`version/stage_record.json`).
- Was, "Waiting on": - **Waiting on:** not yet written for this stage; the steward writes it (the earlier line is in the history entry of 2026-12-06 2:04 AM PST).
- Record: `version/stage_record.json`.

### 2026-12-11 7:00 AM PST, stage change: Blind challenge, tests first (Stages 4 and 5) to In-game acceptance (Stage 6) (by BENCH)

- Why: delegated: advancing a mod past a stage gate when the evidence says pass; the blind look ended STOPPED as a circle on one offline census
- Checks passed: order, by, version, hold, steward_confirms, exit_met, judge_certificate.
- Steward confirms: the Conductor read rm-card-look-ignition-1-3d7db7154d42: ended STOPPED as a circle on each_effect_once at 2026-12-11T14:18:57Z after five REFUSE verdicts on the census alone; no other bar was refused
- Conductor decision: Ignition passes the Blind challenge on the Conductor's decision (Troubleshooter, 2026-12-11). Evidence: the blind look refused each_effect_once five times in five hours (1:47, 2:31, 3:24, 4:27 and 5:42 AM PST) on blind spots of the offline census selftest_handoff_census.py, each fixed, each followed by a new one, and the pipeline stopped the sixth as a circle. The census reads PASS now (8 of 8 rows) and its planted fault was replayed red on the file of now. The bar is an experience in the game (each blast's smoke shows once) and its live check sc_each_effect_once decides it at In-game acceptance: a thing that only a later stage can decide never holds an earlier stage back. The census stays as a guard; a further blind spot that no tenant mod uses is polish. lost: a doubled effect that the census misses and that the live scene does not stage is seen only at the walk. undo: maturation.py advance Ignition --to blind_challenge with a decision that names the miss.
- Was, "Stage now": - **Stage now:** Stages 4 and 5, the blind challenge (tests first), since 2026-12-06 11:14 AM PST (`version/stage_record.json`).
- Was, "Waiting on": - **Waiting on:** not yet written for this stage; the steward writes it (the earlier line is in the history entry of 2026-12-06 11:14 AM PST).
- Record: `version/stage_record.json`.

### 2026-12-11 11:51 AM PST, stage change: In-game acceptance (Stage 6) to Walk brief (Stage 7) (by RUNNER)

- Why: In-game acceptance complete: in-game visit 1: exit met (23 of 23 in-game checks PASS on checked sites; repaired in the sitting and shown both ways: sc_ash_storm, sc_blast, sc_fan; strange things all explained or filed; savegame C:\Users\Mandrake\AppData\LocalLow\Ludeon Studios\RimWorld by Ludeon Studios\Saves\IGNITION_0.2.0_VISIT1_WALK_SIGNED.rws)
- Checks passed: order, by, version, hold, steward_confirms, exit_met, build_match, unrun_run.
- Steward confirms: the program's reading of the exit on 7d44f797bfd0: in-game visit 1: exit met (23 of 23 in-game checks PASS on checked sites; repaired in the sitting and shown both ways: sc_ash_storm, sc_blast, sc_fan; strange things all explained or filed; savegame C:\Users\Mandrake\AppData\LocalLow\Ludeon Studios\RimWorld by Ludeon Studios\Saves\IGNITION_0.2.0_VISIT1_WALK_SIGNED.rws)
- Card: in_game
- Card by: program
- Card commit: 7d44f797bfd093e25eb6b3b5c2c70af800084fde
- Was, "Stage now": - **Stage now:** Stage 6, in-game acceptance, since 2026-12-11 7:00 AM PST (`version/stage_record.json`).
- Was, "Waiting on": - **Waiting on:** not yet written for this stage; the steward writes it (the earlier line is in the history entry of 2026-12-11 7:00 AM PST).
- Record: `version/stage_record.json`.

### 2026-12-11 12:54 PM PST, stage change: Walk brief (Stage 7) to His live walk (Stage 8) (by RUNNER)

- Why: Walk brief complete: the walk configuration and earlier cards can be read
- Checks passed: order, by, version, hold, walk_checks_stand, walk_brief, walk_stage, walk_items_closed.
- Steward confirms: the program's reading of the exit on ca7b1123a89f: the walk configuration and earlier cards can be read
- Card: pre_human
- Card by: program
- Card commit: ca7b1123a89fce80e0147d84272e1811e4f96fb1
- Was, "Stage now": - **Stage now:** Stage 7, the walk brief, since 2026-12-11 11:51 AM PST (`version/stage_record.json`).
- Was, "Waiting on": - **Waiting on:** not yet written for this stage; the steward writes it (the earlier line is in the history entry of 2026-12-11 11:51 AM PST).
- Record: `version/stage_record.json`.
