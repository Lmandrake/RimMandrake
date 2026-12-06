# Graffiti 0.1.0 pipeline readiness

Read 2026-12-05 between 3:40 PM and 4:30 PM PST at origin/main `450e274dfa`, by the BENCH helper of item
`RIMMANDRAKE_PREPARE_GRAFFITI_BY_HAND_BEFORE_IT_ADVANCES` (no mod build, no deploy, no game). It replaces the reading of
2026-12-04 11:40 PM PST (item `RIMMANDRAKE_PREPARE_GRAFFITI_FOR_REPORT_CARD_PIPELINE_ONE_BUNDLE`, git holds it). The
route is from where Graffiti stands (Stages 4 and 5, blind cycle 2 ended not met) through the bundle's build
(`bundle_0_1_0.md`), the blind exit, the live plan, in-game acceptance and his walk. The mod's own work is on the bundle
page; this page reads the pipeline that carries it. The past faults read against it:
`design/specs/2026-12-05-graffiti-adversary/predictions.md` and `design/specs/2026-12-05-in-game-acceptance-grill/adversary.md`.

## Verdict

**READY** (2026-12-05 4:30 PM PST). No row below reads BLOCKS. The three BLOCKS of the Conductor's brief are cleared:

1. The judge briefs: `blind_round`, `live_game`, `code_fix` and `repaired_check` read **CALIBRATED** (paid run
   `refusal_contract.py calibrate --model blind_round,live_game,code_fix,repaired_check`, 8 of 8 planted cases as
   planted, landed `43a3329033`).
2. The tribute row `L1_TRIBUTE_RIVAL_BAND` is **settled**: `Scoffs` starts at the mod's own enemy line. Its lane-1 check
   is now a decided sweep that reads FAIL on the shipped kernel and PASS on the one-line fix. The fix is mod work in
   bundle step 5, and the page names the record that makes the cycle 2 exit read it.
3. The save guard (`Filth_Mark.ExposeData`) moved **before the counted pass** (bundle steps 4 and 5).

The one command that switches Graffiti on: `./pipe on Graffiti --why "<reason>"` (the Conductor). What happens then:
the tick launches nothing on Graffiti by itself. Blind cycle 2 ended not met, and the version's one blind round is used
(2 of 1), so the tick reads `cycle_limit` and waits (`maturation_autonomy.resolve`; checked 2026-12-05). The first run
is the Conductor's launch of one bundle worker on `bundle_0_1_0.md` (item
`RIMMANDRAKE_LIFT_GRAFFITI_HOLD_AND_START_ITS_BUNDLE_WHEN_PREP_LANDS`). When the bundle makes the cycle 2 exit read met,
the tick completes the card itself (`autocard`), and it moves to Stage 6 only with the live plan landed.

Do **not** open a third blind cycle (`maturation.py advance Graffiti --to blind_challenge --conductor-decision`): the
cycle 2 exit can turn met from its own files (step 5's record), and a new cycle repeats the work.

## What one fix sends back

Measured 2026-12-05 with the real `rerun_relation.py` at `43a3329033`, through the adversary's replay
(`design/specs/2026-12-05-graffiti-adversary/replay/replay_graffiti.py`, the 31 live checks of `read_keys_plan.md` in
their planned form, each fix one commit in a throwaway clone): **one typical fix sends back 31 of 31 checks, all 5
scenarios** (median of 10). 7 of 10 fixes are in a hub file (`Filth_Mark`, `GraffitiSocial`, `RM_GraffitiKernel`) and
send back 31; the 3 leaf fixes (the answer job giver, the breach pick, the pressure clock) send back 2 or 3 checks in 1
or 2 scenarios. The figure is the adversary's of 3:00 AM, unchanged. Before bundle step 2 a C# change relates to no live
check, so every live check reruns. So: every hub fix lands before the counted pass (bundle step 5 says so), and the fixes
after a pass go as one batch.

## Readings in path order

| Component | Evidence in this pass | Reading |
| --- | --- | --- |
| Holds and switch | `./pipe why Graffiti`: OFF by pipe (act ct_000633), design text only, ends when this page reads READY. The Conductor's journal holds of 2026-11-18 on stages 3, 4+5 and 6 have release lines (2026-12-05 10:05 AM PST, `../journal.md` lines 114 to 116); `maturation.py next Graffiti` reads the `hold` exit test passing. `mod_owner_hold`: not held. The advancing-list rule ended on 2026-12-05 (the Conductor's brief). | Looked. Smallest act: `./pipe on Graffiti`. `RIMMANDRAKE_LIFT_GRAFFITI_HOLD_AND_START_ITS_BUNDLE_WHEN_PREP_LANDS`: on path, the Conductor's launch. `OPS_MATURATION_MOD_PAUSED_FYEB_TQUY`: NOT ON PATH (an alarm row; it may ring while the tick reads `cycle_limit`). |
| What the tick launches at `pipe on` | The adversary left this UNMEASURED. `maturation_dispatch.py next` cannot forecast past a live run. Code read: `maturation_autonomy.resolve` turns a blind `exit_not_met` with `blind_cycles_total` at its limit (2 used, limit 1) into `cycle_limit`, no launch. `maturation.py next`: "launch: none". | Looked. No second writer beside the bundle worker. |
| Bundle build (steps 1 to 7) and the DLL | `report_cards.py show`: Offline build complete, `mod_built` BUILT at `b33d035521` (built 43, partial 4). `small_list.py check`: `ok Graffiti: tier graffiti_solo, 12 mods`. The 7 Harmony targets exist in 1.7 (read 2026-12-05 by the adversary). | Looked. The DLL's build against the 1.7 assemblies (step 7) is UNMEASURED. `RIMMANDRAKE_LAUNCH_ONE_SEVEN_PROBES_AFTER_HIS_SITTING`: RARE. `RIMMANDRAKE_PLAN_CUTOVER_ALL_GAMES_TO_ONE_SEVEN_HE_SEES_NO_NEED_FOR_ONE_SIX` (doing): NOT ON PATH (1.7 games exist). |
| Declarations and reruns | Today each live row declares `validation.py` or `graffiti_v1_live_proof.py` and no C#; step 2 re-keys them by `read_keys_plan.md` (types first, `reads`; each scene module keeps a modcheck `suite`). Measured above. | Looked. The cost is the order of the work, not a defect. Batch harness edits as hub fixes (the split of `validation.py` makes shared helpers hubs too: adversary, UNMEASURED). |
| Offline tests | 14 offline rows. `T_MSG_COUNTERS_RESET` reads a file that does not exist (step 3 writes it). `T_SHIP_CHECK` decides no bar (step 2 removes it). On SteveDesktop 2026-12-05: `T_SETTINGS_SCREENS`, `T_UGLINESS_OFFLINE`, `T_WEATHER_OFFLINE` exit 0; `T_SIGIL_COVERAGE` and `T_RAID_TAG_BUILT_WALL_ONLY` read UNMEASURED (no Ideology Defs, no def dump on this machine). | Looked. Run those two on Archmagi. |
| Blind cycle 2 exit (Stages 4 and 5) | `maturation.read_exit` today: the judge's `exit_met false` and `L1_TRIBUTE_RIVAL_BAND`. Repaired in this pass: (a) the lane-1 tribute row is a decided sweep in `blind_challenge/cycle_2/lane1/BlindLane1.cs`: FAIL on the shipped kernel (-29 to -15 take no reaction), PASS with `Scoffs` at `<= EnemyOpinion` (only that row moved; `run_lane1.py` now also finds the machine-wide dotnet); (b) the cycle's two FIXED faults were test repairs (`dad3e902ac` changed only the two selftests in `tests_edited.json`), now classed `against: check` with their plants named in `fixes.jsonl`, so they owe no reader. Simulated with the tribute row PASS: the only reason left is the judge's false, which a FIXED mod Problem with one sound fresh review clears (`read_exit`, lines 4440 to 4470). Without (b), the exit would also have asked for a reader of two test edits. | Looked. Bundle step 5 writes the tribute fix's record (faults row, fixes row with its unit, lane-1 rerun, one fresh reader in `lane2/fix_reviews.jsonl`). No ticket. |
| Blind exit certificate | `maturation.py next Graffiti` after this pass: red_seen is left only for `T_SIGIL_COVERAGE` and `T_RAID_TAG_BUILT_WALL_ONLY` (`T_SETTINGS_SCREENS`, `T_UGLINESS_OFFLINE`, `T_WEATHER_OFFLINE` recorded in `version/evidence/red_seen.json` this pass, each red under a cycle-2 planted fault); ran_on_this_build for 4 offline tests (step 5 changes what they read, so they run after it); `asks_on_empty_game` for `sc_spree_wall`, `sc_beauty_pair` and the 7 checks of `graffiti_v1_live_proof.py` (steps 2 and 8). | Looked. All named in bundle step 8. |
| Judge briefs and the fixer loop | `refusal_contract.py calibrate --no-run` after the paid run: `blind_round`, `live_game`, `code_fix`, `repaired_check` CALIBRATED. The rows hash the text that `judge_beside.py` `prepare` and `look` reach; edits there reset them three times between 2026-12-03 and 2026-12-05 (`ccc83c00f2`, then `a970fd0e01`, `843fa07a65`, `ba57b1886b`). The Graffiti coverage judge's signature of 2026-11-15 is FLAGGED (signed under an unproven brief), not voided. | Looked. Prediction: an edit of `judge_beside.py` before the tribute fix's reader or Stage 6 resets the four rows, and a refusal then sends nothing back. Read `refusal_contract.py calibrate --no-run` before those steps; recalibrate if they read UNTESTED. The coverage flag is NOT ON PATH (Stage 3 is past). |
| Live plan and live gate | `live_plan.py check Graffiti` and `report_cards.py live-gate Graffiti` refuse by naming exactly the checks that bundle step 3 builds (`sc_fight_giver`, `sc_reread_clock`, `sc_mood_returns_to_zero`, `sc_exit_tag_held_pawn`, `sc_pressure_points_read`, `sc_visit_orders`, `sc_marks_survive_reload`, `sc_breach_pick_read`, offline `sc_message_counts`). | Looked. As planned. |
| Raids in tests | `raid_pause.py`: PAUSED. After step 3 no scenario sends a raid (`live_plan.md`). | Looked. Read the table against the pause after the build. |
| Early look | `plan.md` now carries `Early look: 0.1.0` (marked this pass by `early_look.py mark`): half the bars are pictures. His card of 2026-12-04: a fault he names starts its fix the same day, no hold. | Looked. Closes the adversary's UNMEASURED "a picture fault reaches his walk after every row is green". |
| In-game acceptance (Stage 6) | The grill's root causes (`adversary.md` Part 3) against Graffiti: the fix reads and every hub fix come before the counted pass (bundle steps 4, 5, 8); the early look is marked; the batch-fix gate holds the pass only on the mod's own visit tickets (adversary, SAFE); Graffiti's game-side code exists and ran live before (first contact is not under certificate rules). `RIMMANDRAKE_GRILL_IN_GAME_ACCEPTANCE_BLIND_ADVERSARY_FINDS_ROOT` and `RIMMANDRAKE_SIMULATE_IN_GAME_ACCEPTANCE_POLICIES_REPLAY_IGNITION` are done. | `RIMMANDRAKE_READ_FOUR_GRILL_RESULTS_AGAINST_EACH_OTHER_THEN_BRING_HIM_THE_ROOT` (proposed): NOT ON PATH as a block. It is the Conductor's reading and a possible redesign of the stage, days ahead of Graffiti's Stage 6; when it lands, read this row again. |
| Game version and games | Graffiti names 1.6 only; step 7 adds 1.7. Steve1 and Steve2 FREE (`game_lock.py query all`, 4:04 PM PST). | Looked. |
| Harness hazards | `GRAFFITI_SUITE_DIAGNOSE_QUIET_KILLS` (two 0-damage kills in the retired suite, 2026-11-05). `RIMMANDRAKE_FIX_HUMANLIKE_LIFESTAGE_READ_RED_ERROR_EVERY_LOAD`: done. | `GRAFFITI_SUITE_DIAGNOSE_QUIET_KILLS`: RARE. |
| Test lane on SteveDesktop | `STEVE_FILLER_MONITOR_FAIL_FINDINGS` (doing). Graffiti is not wired to the filler. | NOT ON PATH. |
| Walk brief and his walk | No `walk_stage.json`; bundle step 10 adds the gallery grid after an art judge. Only the owner passes the walk. | Looked. |

## The tickets of Graffiti

Read 2026-12-05 against the ledger: the 21 drops of the night of 2026-12-04 are in the ledger, and no Graffiti ticket was
filed since (`ledger/events`, every event after 07:30 UTC that names Graffiti). The kept tickets stay on
`bundle_0_1_0.md` for one worker. Changed in this pass: `RIMMANDRAKE_SETTLE_TRIBUTE_RIVAL_BAND_NEW_IN_CYCLE_TWO` is
settled (its fix and its test are known: step 5); `RIMMANDRAKE_PROVE_GRAFFITI_MARKS_RELOAD_AFTER_IDEO_LOST` gains the
guard before the counted pass (steps 4 and 5).
