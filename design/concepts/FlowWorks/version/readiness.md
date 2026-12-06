# FlowWorks 0.2.0 pipeline readiness

Read on 2026-12-05 4:20 PM PST against `870d67e601` and later, by RIMMANDRAKE_PREPARE_FLOWWORKS_BY_HAND_BEFORE_IT_ADVANCES
(by hand, on the owner's order of 2026-12-05). This list covers the route from the locked 0.2.0 through Preflight,
the build, the blind round, live acceptance and his walk. It records the pipeline's ability to take those steps. The
mod's own build work is on `bundle_0_2_0.md`.

## Verdict

**READY** (2026-12-05 4:20 PM PST), with one BLOCKS row at the blind exit that an act inside the first run clears
(row "Certificate" below). Stage 3 does not read that row. The blind exit reads it after the last build commit, and
step 4 of `bundle_0_2_0.md` (the named full certificate pass) clears it there. If the ticket is not fixed and that
step has not run, the blind exit must not pass.

The smallest act left is the Conductor's `./pipe on FlowWorks --why "..."`. Its condition holds: Gimme Some Slack
0.3.0 passed on 2026-12-01 (`stage_record.json` stage `passed`; tag `mod/GimmeSomeSlack/v0.3.0`). The same act closes
`RIMMANDRAKE_START_FLOWWORKS_ZERO_TWO_WHEN_SLACK_ZERO_THREE_IS_DONE`. With the switch on, the tick reads the
preflight record of 0.2.0 (`maturation.read_preflight_exit`: `True, preflight routes all 18 remaining refusals to
offline build`), auto-exits Preflight to Offline build (a program act), and the next tick launches the Stage 3 builder.

## Readings in path order

| Component | Evidence in this pass | Reading |
| --- | --- | --- |
| Hold, switch and Dispatch admission | `mod_owner_hold.json`: FlowWorks not held. `./pipe why FlowWorks`: OFF by pipe, act `ct_000395` (his word: start after Slack 0.3.0). `maturation.py next FlowWorks`: exit tests passing `order, version, hold, preflight_record`. | Looked. The only stop is the switch. |
| Preflight (Stage 2) | Before this pass, `preflight.json` was for 0.1.0, so the tick read the mod blocked at Preflight with no launcher. This pass added `preflight_flowworks.py` (zero model, 12 checks) and its record for 0.2.0: 18 refusals, each routed to Stage 3 (37 certificate rows on 25 kept bars, 45 unbuilt checks). The planted run (`--plant`: a bar with no test, a dropped bar) refuses C1, C2 and C11 on Stage 1, exit 1. | Repaired. |
| Offline build card | `build_state.md` absent: `mod_built` reads NOT BUILT. The build writes it; a run that did not write the code reads it. | Looked. Expected state. |
| DLL and source | `dll_source_stamp.py check`: MATCH for `RimMandrakeFlowWorks.dll`. The DLL holds `8c74c497b50e` and `c2442e6e596f` (rebuilt at `a7f1586aaa`). | Looked. |
| Blind round scope | `maturation.round_scope('.', 'FlowWorks')`: previous 0.1.0, tag `mod/FlowWorks/v0.1.0`, 28 of 80 bars in scope, `could_not_look` None. | Looked. |
| Judge briefs | `refusal_contract.status`: `blind_round`, `live_game`, `code_fix`, `repaired_check` all CALIBRATED (measured now). `selftest_refusal_contract`, `selftest_look_judge_calibration`, `selftest_live_judge_remediation` PASS. | Looked. |
| Certificate | `judge_certificate.test_build` hashes only a test's `reads` and `file`. 38 C#-suite deciders declare only SelfTest `.cs`; 47 Python deciders declare no production code. A production C# change leaves their stamps green. Acceptance test on the ticket: red today. Today the certificate refuses 49 of 78 bars (the 24 new bars, 25 kept bars with 12 stale stamps, one test with no build, and 4 edited tests with no `red_seen`). | **BLOCKS** at the blind exit: `RIMMANDRAKE_STAMP_CERTIFICATE_WITH_PRODUCTION_CODE_NOT_ONLY_READS`. Cleared in the run by bundle step 4. |
| Rerun relation | Replay of the 70 commits since 2026-11-24 that changed shipped FlowWorks code, through `rerun_relation.relate` with the present table (`readiness_replay/replay_fixes.py`). | Looked. Cost below. |
| Live plan and live gate | `version/live_plan.md` absent. `report_cards.py live-gate` refuses (no build, no blind completion, no plan). The plan is written after the offline tests are green (bundle step 3). | Looked. Expected state. |
| Small list | `small_list.py check` on SteveDesktop: FAIL. `vanillaexpanded.vchemfuele`, `dubwise.dubsbadhygiene.lite` and `toastyman.moreritualseats` are not installed there. ArchBig and ArchSmall: UNMEASURED from this machine. | Looked on SteveDesktop. The live pass goes to a game that holds the list (bundle step 6). |
| Raid pause | `raid_pause.py show`: PAUSED. `raiders_find_their_own_way` carries `stages_raid`. | Looked. That bar stays UNRUN. |
| Report cards, dispatch and walk | `run_selftests.py --only selftest_report_cards selftest_maturation_dispatch selftest_walk_stage selftest_look_judge_calibration selftest_live_judge_remediation selftest_refusal_contract`: PASS 6/6, 2026-12-05. | Looked. |
| Games | `game_lock`: Steve1 FREE, Steve2 FREE. Archmagi games: not read from here. Stage 3 needs no game. | Looked on SteveDesktop. |

## What one typical fix sends back

Measured with the real rerun code (`rerun_relation.relate`), on the 70 commits since 2026-11-24 that changed shipped
FlowWorks code (Source except SelfTest and Replay, Defs, Patches), with the present test table on both sides
(`readiness_replay/replay_out.json`):

- Median per fix: **33 of 62 in-game checks** and **41 of 149 offline checks**.
- A C#-only fix: median 34 in-game checks. An XML-only fix: median 1 in-game check.
- 25 in-game checks come back on every C# change, because they declare no C# (the relation reads them as
  unreadable): the 11 new 0.2.0 scenes, and 14 old scenes: `LIVE_SLUICE_LIFT_DRAINS_THE_FULL_SIDE`,
  `sc_faucet_drink`, `sc_islands_walker`, `sc_ladder_weight`, `sc_lake_endless`, `sc_moat_walkers`, `sc_pit_crowd`,
  `sc_source_draws`, `sc_source_refills`, `sc_sprinkler_pump`, `sc_trench_cover_pawns`, `sc_walk_reload`,
  `sc_walk_second_order`, `sc_walk_switch`.
- 6 more checks come back on about 55 of 61 C# commits (wide declarations): `sc_pit_depth_look`,
  `WATER_ONE_SURFACE_LIVE`, `sc_tar_sheet_fire`, `sc_tank_port_first_hose`, `sc_dig_controls`,
  `LCB_LIT_CHEMFUEL_BLAST_THROWS`.
- Beyond those 31, the median fix sends back 9 checks. Bundle step 2 (declare the C# reach of the 25 scenes) is the
  cheapest cut of this cost.

## Open tickets on the path

The build tickets are on `bundle_0_2_0.md`, each read against the code of 2026-12-05. Classes of the other open
FlowWorks tickets:

- **BLOCKS**: `RIMMANDRAKE_STAMP_CERTIFICATE_WITH_PRODUCTION_CODE_NOT_ONLY_READS` (above).
- **RARE**: `TRIAL_SITE_REBUILD_FOR_FOURTEEN_MODS` (built; no 0.2.0 row stages the trial site; its offline proof
  `selftest_trial_site` stays), `RIMMANDRAKE_SETTLE_DISTURBED_LAKES_STILL_SLOSH_FIFTY_MINUTES_ON` (MandrakeModels).
- **NOT ON PATH**, out of 0.2.0 scope (`VERSION.json` `out_of_scope`): `RIMMANDRAKE_DESIGN_FLOWWORKS_WATER_WAVES_FOR_THE_NEXT_VERSION`,
  `RIMMANDRAKE_DESIGN_PIT_FLOOR_SOILS_FOR_GROWING_RIVER_MUD_IS_RICHEST`, `RIMMANDRAKE_DESIGN_NATURAL_WATER_AS_PITS_NOT_FLAT_PONDS`,
  `RIMMANDRAKE_DESIGN_MELEE_SHOVE_INTO_PIT_CONTEST_FLOWWORKS`, `RIMMANDRAKE_SHORT_DROWNED_ELECTRONICS_LIKE_RAIN_DOES`,
  `RIMMANDRAKE_ADD_LIQUID_TIDE_MARK_SURFACE_REACTION_AND_BODY_UNDER_SURFACE`, `TAR_LOOK_TUNE_THICK_AND_SLOW`,
  `LIQUID_INDUSTRY_SETPIECES_1`, `SETTINGS_KIT_BUILD_GREY_SWITCHES_AT_LAST` (no 0.2.0 bar reads greying).
- **NOT ON PATH**, raid work while raid tests are paused: `RAIDERS_TRENCH_BUILD_BREACH_AND_JUMP`,
  `WALL_SCALING_BUILD_ROPE_OVER_RAMPARTS`.
- **NOT ON PATH**, other mods: `CRACKEDLANDS_MECHANICS_BUILD_1`, `FORGE_CYCLE_MECHANICS_1`,
  `GLOWTANK_CROP_FIX_FROZEN_FRESH_MAP`, `SWB_BIOMESTEAM_MIGRATE_AS_ONE_FOLDER`, `RIMMANDRAKE_SPREAD_SHADE_GRID_RECOMPUTE_OVER_ITS_INTERVAL`,
  `RIMMANDRAKE_WEIGH_DROIDWORKS_SOON_SO_DROIDS_JOIN_EVERY_MOD_TEST`, `RIMMANDRAKE_ADMIT_INHABITED_TO_PIPELINE_AFTER_FOUR_MODS_NEVER_SEEN_IT`,
  `RIMMANDRAKE_LAUNCH_FRONT_BACK_REDRAW_FIVE_CREATURES_HE_PICKED`, `RIMMANDRAKE_APPLY_LONG_PLAY_CUTS_GRAFFITI_AND_SLACK_LOCKED`,
  `RIMMANDRAKE_SWITCH_ON_WRECKED_MACHINES_PARKED_AT_STAGE_THREE`.
- **NOT ON PATH**, Conductor work: `DIRTY_CODE_REVIEW_LOOP_CONTINUE_NOT_DONE`, `RIMMANDRAKE_LAUNCH_SCOPE_PAGES_FLOWWORKS_PYRELANDS_BEFORE_RESET`,
  `RIMMANDRAKE_READ_FOUNTAIN_PROOF_THEN_BRING_HIM_THE_PICKS`, `RIMMANDRAKE_BRING_FOUR_SCOPE_PAGES_TO_HIM_FLOWWORKS_HALF_READ`,
  `RIMMANDRAKE_ENACT_AUDIT_COLLAPSES_ON_HIS_WORD_FLOWWORKS_WAITS`, `RIMMANDRAKE_ENACT_ALL_HOLDS_OFF_AT_RESET_ONLY_IGNITION_ADVANCES`,
  `RIMMANDRAKE_ACT_ON_WORK_DESKTOP_AUDIT_OF_CONDUCTOR_FINDINGS`, `RIMMANDRAKE_CLEAR_THREE_WAKE_DEBTS_CENSUS_CLOSE_SWEEP_READ_PUSH_CHECK`.
- **The switch**: `RIMMANDRAKE_START_FLOWWORKS_ZERO_TWO_WHEN_SLACK_ZERO_THREE_IS_DONE` (its condition holds).
- Dropped in this pass, with proof: `RIMMANDRAKE_LAUNCH_FLOWWORKS_ART_NOW_SCOPE_NEXT_WITH_HIM` (his card answered,
  the art launched, scope page line 361 marks it DROPPED).

## Not measured in this pass

Gameplay; the Windows build of 0.2.0 (none exists); the small list on ArchBig and ArchSmall; the spend that Stage 3
will take (UNMEASURED).
