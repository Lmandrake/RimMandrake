# Graffiti 0.1.0 pipeline readiness

Read 2026-12-04 between 11:20 PM and 11:40 PM PST at origin/main `4704ab390b`, by the BENCH helper of item
`RIMMANDRAKE_PREPARE_GRAFFITI_FOR_REPORT_CARD_PIPELINE_ONE_BUNDLE` (text only: no build, no mod test, no game). This
list covers the route from where Graffiti stands (Stage 4 and 5, the blind challenge) through the bundle's build, the
blind exit, the live plan, in-game acceptance, the walk brief and his walk. The form is Ignition's
(`design/concepts/Ignition/version/readiness.md`). The mod's own work is in `bundle_0_1_0.md`; this page reads the
pipeline that carries it.

## Verdict

**NOT READY** (2026-12-04 11:40 PM PST). Three rows read BLOCKS:

1. `RIMMANDRAKE_REVIEW_PREPARED_GRAFFITI_ADVERSARIALLY_PREDICT_FAILURES`: the Opus adversary reads these pages first.
   It BLOCKS the whole route until its probes are read (the Conductor's order in the brief of this item).
2. The judge briefs read UNTESTED, so a refusal of a blind or live judge does not send work back. It BLOCKS at the blind
   exit and at Stage 6.
3. The attack on in-game acceptance has not reported. It BLOCKS at Stage 6.

Rows 2 and 3 do not lie on the bundle's build steps 1 to 7. His card of 10:52 PM PST 2026-12-04 (Second mod → "Graffiti,
one bundled worker"; "Recommended because it uses idle capacity without touching the suspect stage") chose a build
beside the attack on Stage 6. So once row 1 clears, the reading of this page is: the bundle may build; the blind exit
waits for row 2 and the live card waits for rows 2 and 3. That reading is the Conductor's to confirm.

The smallest acts that clear the route, in order:

1. The Conductor reads the adversary's probes.
2. The Conductor makes the hold readers agree (row "Owner hold" below) and puts Graffiti on the advancing list
   (`RIMMANDRAKE_LIFT_GRAFFITI_HOLD_AND_START_ITS_BUNDLE_WHEN_PREP_LANDS`).
3. The Conductor releases its own stage 4+5 hold line in `../journal.md`.
4. The calibration run brings `blind_round` and `live_game` back to CALIBRATED.
5. `RIMMANDRAKE_READ_FOUR_GRILL_RESULTS_AGAINST_EACH_OTHER_THEN_BRING_HIM_THE_ROOT` reads before the live card opens.

## Readings in path order

| Component | Evidence in this pass | Reading |
| --- | --- | --- |
| Adversary read of this preparation | Filed 2026-12-05 06:57 UTC by the Conductor. The hold was to lift only after its probes are read; the Conductor lifted it at 11:15 PM PST on the owner's card, and the brief of this item keeps the adversary as a stop. | `RIMMANDRAKE_REVIEW_PREPARED_GRAFFITI_ADVERSARIALLY_PREDICT_FAILURES`: **BLOCKS** until its probes are read. |
| Owner hold, control store and one-mod rule | Control act ct_000630 (11:15:11 PM PST 2026-12-04, by the Conductor) lifted his hold of 2026-11-18. On this machine `mod_owner_hold.held('Graffiti')` reads None, and `mod_owner_hold.py show` lists no Graffiti hold. But `./pipe why Graffiti` reads `BLOCKED HELD BY OWNER (mod:Graffiti, 2026-11-18)`, `./pipe show` reads `OFF: stopped (kill): force kill test`, and `maturation.py next Graffiti` reads `may run: held`. All were measured at 11:40 PM PST. Graffiti is not on the advancing list: the Conductor's item adds it. | Readers disagree. Not classed: no ticket names it. Smallest act: the Conductor reads `./pipe why Graffiti` on Archmagi after the lift; if it still reads held, that reader is the defect. `RIMMANDRAKE_LIFT_GRAFFITI_HOLD_AND_START_ITS_BUNDLE_WHEN_PREP_LANDS`: on path, the Conductor's act. `RIMMANDRAKE_FIX_REPORT_CARD_STOP_IGNORES_DESIGN_PASS_ON_HELD_MOD`: NOT ON PATH (the hold is lifted). |
| Conductor hold on stage 4+5 | `../journal.md` line 112 (2026-11-18 10:22 AM PST, kind hold, "until the Wednesday 2026-11-18 token resets") has no later release. `maturation.py next Graffiti` refuses the stage exit with "a Conductor hold stands on stage 4+5". Lines 111 and 113 hold stages 3 and 6 the same way. | Not a ticket: the Conductor writes the release lines for stages 3, 4+5 and 6. |
| Bundle build (steps 1 to 7) and the DLL | `mod_built.py check Graffiti` on a probe commit of `build_state.md` reads BUILT: built 43, partial 4, no fault. The DLL's `.srchash` matches its source, and About, Defs and Patches parse. `small_list.py check` reads `ok Graffiti: tier graffiti_solo, 12 mods`. `About/About.xml` names RimWorld 1.6 only. | Looked. The four partial rows are bundle step 5 and step 4. `RIMMANDRAKE_LAUNCH_ONE_SEVEN_PROBES_AFTER_HIS_SITTING` (probe 0, the build's reference assemblies): RARE (a Graffiti call site would have to use an API that changed in 1.7; the first load on 1.7 measures it). |
| Declarations and delta reruns | No `version/exercises.json`. Each of the 32 live rows declares one file, `validation.py` or `graffiti_v1_live_proof.py`, and no C#. So one edit reruns all of them, and a C# change relates to none. This is the fault that trapped Ignition (`design/plans/2026-12-04-conductor-keeps-the-fleet-loaded.md` section 3). `declaration_check.py --mod Graffiti --recall` reads "0 of 0": there is nothing to recall. | Looked. Repaired by bundle step 2 from `read_keys_plan.md`; the publish door (`tests_name_their_part.py`) refuses a new whole entry. |
| Offline tests | Of 14 offline rows, 2 read FAIL on 2026-11-18: `T_SHIP_CHECK` (it decides no bar) and `T_MSG_COUNTERS_RESET` (its file `src/RimMandrake/Utils/selftest_graffiti_message_counters.py` does not exist on main). | Looked. `T_SHIP_CHECK` leaves the table (bundle step 2); the counter test is written in step 3. |
| Blind challenge exit (Stages 4 and 5) | `maturation.py next Graffiti`: `exit_met` is refused, because lane-1 row `L1_TRIBUTE_RIVAL_BAND` is UNSETTLED (bundle step 5). `judge_certificate` is refused: `asks_on_empty_game` has no adapter for `graffiti_v1_live_proof.py`; `red_seen` is missing for five offline deciders; `ran_on_this_build` is stale (bundle step 8). `maturation.round_scope('.', 'Graffiti')`: first version, every bar in scope. Blind cycles 1 and 2 ran in the pre-card form (2026-11-16 and 2026-11-17). | Looked. Whether the checks that the bundle replaces need a new blind cycle is the Conductor's decision (root CLAUDE.md, "A second round opens only on the Conductor's decision"). |
| Judge briefs and the fixer loop | `refusal_contract.status` reads UNTESTED for `blind_round`, `live_game`, `code_fix` and `repaired_check` at `4704ab390b`. The rows were CALIBRATED at `5cc9a93ca4` (2026-12-03). `judge_beside.py` changed after that at `a970fd0e01` (6:48 PM PST 2026-12-04) and `843fa07a65` (9:45 PM PST 2026-12-04), and the brief hash moved (`0ee7e8c698` now against the row's `5f59234e0f`). This reading holds for Ignition too. | `RIMMANDRAKE_CALIBRATE_JUDGE_BRIEFS_THEN_BUILD_IGNITION_AT_RESET` (its condition holds again): **BLOCKS** at the blind exit and the live card. It is not on bundle steps 1 to 7. |
| Live plan and live gate | `report_cards.py live-gate Graffiti` before this pass reads REFUSED on three things: no `build_state.md`, no blind completion, no `live_plan.md`. This pass writes the build state and the plan. `live_plan.py check Graffiti` reads REFUSED until the table holds the new checks: the plan names nine checks that bundle step 3 builds. | Looked. The live card waits for steps 2, 3 and 8. |
| Raids in tests | `raid_pause.py show`: PAUSED (owner, 2026-11-23: "no raid tests until we have better tools, pause them for now"). Today 5 rows carry `stages_raid`. The Opus reader found that the scripts of 7 checks stage a raid or a lord, `sc_settings` and `sc_walk` among them. | Looked. After bundle step 3 no scenario sends a raid (`live_plan.md`), so the pause stops none of them. |
| In-game acceptance (Stage 6) | Four runs attack the stage tonight: `RIMMANDRAKE_GRILL_IN_GAME_ACCEPTANCE_BLIND_ADVERSARY_FINDS_ROOT` (doing), `RIMMANDRAKE_SIMULATE_IN_GAME_ACCEPTANCE_POLICIES_REPLAY_IGNITION` (doing), the Codex review and the mutation run. Their reading is owed by `RIMMANDRAKE_READ_FOUR_GRILL_RESULTS_AGAINST_EACH_OTHER_THEN_BRING_HIM_THE_ROOT`. Ignition's other traps were read against Graffiti. Whole-file declarations: bundle step 2. The early-look rule: changed by his card tonight to "Same-day fix, no hold" (`RIMMANDRAKE_START_EARLY_LOOK_FAULT_FIX_THE_SAME_DAY_NO_HOLD`). | `RIMMANDRAKE_READ_FOUR_GRILL_RESULTS_AGAINST_EACH_OTHER_THEN_BRING_HIM_THE_ROOT`: **BLOCKS** at Stage 6. `RIMMANDRAKE_START_EARLY_LOOK_FAULT_FIX_THE_SAME_DAY_NO_HOLD`: NOT ON PATH (`plan.md` has no `Early look:` line; the Designer may add one, since Graffiti is heavy in visuals). |
| Game version and games | He ruled RimWorld 1.7 for every game; Ignition's passes on 1.6 were void (plan section 3). Graffiti supports 1.6 only and has no record of a load on 1.7. `./pipe why` reads drivers Steve1 HELD by BENCH, Steve2 FREE. ArchSmall stays on 1.6 for Ignition's visit 2 (`design/specs/2026-12-03-rimworld-1-7-move/residual_one_six_census.md`). | Looked. Bundle step 7 adds 1.7. `RIMMANDRAKE_PLAN_CUTOVER_ALL_GAMES_TO_ONE_SEVEN_HE_SEES_NO_NEED_FOR_ONE_SIX`: NOT ON PATH (a 1.7 game exists: ArchBig, Steve1, Steve2). |
| Harness hazards | `GRAFFITI_SUITE_DIAGNOSE_QUIET_KILLS`: two colonists died by a 0-damage Kill in the retired suite (2026-11-05), cause unknown. The bundle keeps it, at the live pass. `RIMMANDRAKE_FIX_HUMANLIKE_LIFESTAGE_READ_RED_ERROR_EVERY_LOAD` (biomes small list): Graffiti's list `graffiti_solo` holds no biomes mod. | `GRAFFITI_SUITE_DIAGNOSE_QUIET_KILLS`: RARE (two sightings in the retired suite, none since). `RIMMANDRAKE_FIX_HUMANLIKE_LIFESTAGE_READ_RED_ERROR_EVERY_LOAD`: NOT ON PATH. |
| Test lane on SteveDesktop | `STEVE_FILLER_MONITOR_FAIL_FINDINGS` (doing), `OPS_TESTQ_UNSTICK_ECPK_LZZW` (doing), `HARNESS_REPAIR_CAUSE_C4768CF3` (a deploy fault of a Gimme Some Slack job). Graffiti is unwired from the filler (`src/RimMandrake/Utils/testq/wired_mods.json`). | NOT ON PATH: Stage 6 runs Graffiti's scenarios through the bridge on a free game. |
| Walk brief and his walk | Graffiti has no `version/walk_stage.json`. Bundle step 10 adds the gallery grid as a station after an art judge. `LOOK_STAGE8` is his walk. | Looked. The walk brief card measures it. Only the owner passes the walk. |

Other open items read for this pass, all NOT ON PATH: `RIMMANDRAKE_NARROW_SLACK_CHECKS_TO_CSHARP_MEMBERS_TOOLTIP_RERUNS_ALL`
(another mod), `RIMMANDRAKE_BUILD_VISIT_AND_CYCLE_KITS_SEVENTEEN_COPIES_TODAY` (waits on a pick),
`RIMMANDRAKE_LIFT_INGAME_STAGE_SWITCH_WHEN_ROWS_CARRY_FIX_LANDS` (Gimme Some Slack's rows),
`RIMMANDRAKE_RUN_IGNITION_ON_ONE_SEVEN_ACROSS_THREE_GAMES` (it holds games, but a free 1.7 game remains: Steve2).
