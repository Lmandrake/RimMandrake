# The Conductor's owed list, worked line by line (2026-12-10)

Job: `RIMMANDRAKE_FIX_OWED_LIST_SITS_UNWORKED_ROUTE_OR_CLOSE_EACH` (direct line, seat BENCH). The user's words, 7:27 PM PST
2026-12-10: "You have 34 OWED ITEMS plus some?! What are you doing?! Are those in any kind of ticket queue, or are they just
sitting there waiting for me to talk to you?"

## Why the list sat

- An item of kind `owed` is its filer's own act: `list_shape.filer_owns` says "the lane shapes, bundles and launches
  nothing on it". So no program ever worked an owed line; each waited for the Conductor window. Nineteen of the 34 were
  late by 7 to 24 days.
- Eleven lines named a hold of the owner that no longer exists (`mod_owner_hold.py show` on 2026-12-10 names only
  `PyrelandsMechanics`; `FeverWood`, `Contagion`, `Stillsand`, `Cauldron` and `GelatinousSlime` are off by the Conductor's own
  `pipe off`, acts ct_000920 to ct_000923, until the lean live visit jobs land).
- The four stops and three asks read here were blind from SteveDesktop ("could not look: the lane reading could not be
  read (FileNotFoundError)": the lane reading lives on Archmagi); they were read over `ssh mandrake@archmagi-wsl`.

## Readings used (all 2026-12-10, local Pacific)

- `rimflow queue CONDUCTOR --owed --all` on SteveDesktop and on Archmagi (same 34 owed, 15 waits, 2 waiting, 4 stops, 3 asks). After the work of this run, SteveDesktop reads OWED 13 (11 actionable, 2 waiting) and YOURS BY A WAIT 12; Archmagi reads the old numbers until this commit publishes, and shows one more stop, `STEVE_LANE_MONITOR_PAUSE_FINDINGS`, which this run cleared.
- `./pipe show`, `mod_owner_hold.py show`, `list_dispatch.py status` (game work pause off, code review pause off, Claude start
  pause off), `maturation.py show <Mod>`, `list_home.py offer` (49 open list tickets that are not one mod's work).
- `design/specs/2026-12-09-owed-staleness/` (an earlier read of the same lines; its verdicts were re-checked against the
  ledger and `origin/main` before use).

## Classes

DONE = the act is done, closed with evidence. STALE = dropped with proof. WORK = a ticket that the work router takes
(the owed line is superseded by it). SHOW = a look the user owes, not staged. HIS = only the user decides. TRIGGER = waits on
a date or an event; the trigger is named on the item.

## The table

| line | class | what this run did | evidence |
|---|---|---|---|
| `RIMMANDRAKE_RELEASE_CONTAGION_JUDGE_ONE_LOOK_HIS_WORD_GIVEN` (24d) | TRIGGER | kept; trigger named | the release was done 2026-11-16 08:03 PST (ledger note by the Conductor); Contagion's Designer stage 4 exam passed 20/20 at `7db6635dfa` (2026-12-10); the judge's one look runs when `pipe on Contagion` (the Conductor's own act ct_000920); no program wakes it |
| `RIMMANDRAKE_EVAL_CRYSTALLIZE_SKILL_ONCE_AFTER_EDITS_SETTLE` (21d) | HIS | kept, blocked kind owner | waits on his word that the Crystallize skill edits are finished; his last word 2026-11-24 "No, crystallize is still being finalized right now" |
| `RIMMANDRAKE_ENACT_GPT_STREAMLINE_REVIEW_TRUST_NOT_SUSPICION` (20d) | DONE | closed | batches one and two and the ten contradictions done (note 2026-11-25); the prompt diet is done by the crystallize landings (`69b0035507`, `425ec849f11`): the four rule files read 4246 lines on 2026-12-10 against 6630 on 2026-11-21 |
| `RIMMANDRAKE_WEIGH_DROIDWORKS_SOON_SO_DROIDS_JOIN_EVERY_MOD_TEST` (18d) | TRIGGER | kept | his word of 12:58 AM PST 2026-11-24: not until the pipeline functions and a night's run files fewer tickets than a night can fix; no program reads that condition |
| `RIMMANDRAKE_ADMIT_INHABITED_TO_PIPELINE_AFTER_FOUR_MODS_NEVER_SEEN_IT` (17d) | TRIGGER | wait re-dated to 2026-12-17, trigger named | `maturation.py show`: FlowWorks, Gimme Some Slack and Pyrelands at Stage 6, Explosive Knockback at Stages 4 and 5; none has passed; `Inhabited` has no stage record |
| `RIMMANDRAKE_REVIEW_RULE_FILE_LENGTH_CEILING_HE_LEFT_OFF` (17d) | DONE | closed | counts by `wc -l`: CLAUDE.md 414, standing_rulings.md 1026, CHARTER.md 143, roles/*.md 2663; total 4246 against 6630; his card "Leave it, review later" stands |
| `RIMMANDRAKE_LAUNCH_FRONT_BACK_REDRAW_FIVE_CREATURES_HE_PICKED` (12d) | WORK | ticket `RIMMANDRAKE_REDRAW_FIVE_CREATURES_FRONT_BACK_VIEWS_HIS_PICK` supersedes it | the art hold lifted by his word of 9:52 PM PST 2026-12-01 (unwait 2026-12-02); his pick of the redraw is the ticket's end |
| `RIMMANDRAKE_RUN_LOSS_TRIAL_AFTER_RESET_HE_PICKED_WEDNESDAY` (11d) | WORK | ticket `RIMMANDRAKE_RUN_LOSS_TRIAL_C_LOSE_RESULTS_IN_SCRATCH` supersedes it | the reset of 2026-12-02 has passed; no trial-C commit exists (`git log --grep`, 2026-12-03 filter note) |
| `RIMMANDRAKE_READ_FOUNTAIN_PROOF_THEN_BRING_HIM_THE_PICKS` (10d) | DONE | closed | read and looked 2026-11-30; his reaction is recorded (OWNER note 16:14Z); picks go to `RIMMANDRAKE_BUILD_FLOWWORKS_FOUNTAIN_LOOP_ART_FOR_ZERO_TWO` |
| `RIMMANDRAKE_WRITE_SITTING_LANE_IF_SLACK_WALK_TRIAL_HOLDS` (9d) | STALE | dropped | his card "THE TRIAL HOLDS" became `fast_add.py` and `./tweak` (CLAUDE.md); `merge_2026-12-01.md:318-320` kept the sitting lane apart and no rule or tool was wanted over them |
| `RIMMANDRAKE_FOLD_OWED_RULE_TEXT_INTO_CLAUDE_AFTER_CRYSTALLIZE_LANDS` (9d) | DONE | closed | the last sentence stands in `design/RimMandrake/standing_rulings.md` line 204; the other three pages are folded or have no host (`98d53b9aa6`, `69b0035507`) |
| `RIMMANDRAKE_WATCH_FIRST_REAL_ACCOUNT_SWITCH_WARM_RESUME_OFFLINE_ONLY` (8d) | DONE | closed | the switch of 2026-12-04 18:33 PST killed two live runs with no resume: the fail reading; `efb8369bee8a` carries killed runs on cold |
| `RIMMANDRAKE_LOOK_AT_LEVEL_BADGES_AND_ACCOUNT_GRAPHS_LIVE_THEN_TELL_HIM` (8d) | SHOW | kept | both Gemini jobs are closed (`7f9529c72ea3`, MandrakeWorkflows `173ae5ed57`); the look is the Conductor's, then his |
| `RIMMANDRAKE_LOOK_AT_EXTRA_LOOK_OVERVIEWS_FOURTEEN_SHEETS_UNSEEN` (8d) | SHOW | kept | 14 sheets and `review_results.md` stand on Archmagi |
| `RIMMANDRAKE_ACT_ON_WORK_DESKTOP_AUDIT_OF_CONDUCTOR_FINDINGS` (8d) | DONE here + SHOW + HIS | the digest of sections c and d was written in this run (`design/specs/2026-12-10-audit-digest/digest.md`), the line closed; ticket `RIMMANDRAKE_GUARD_ESTIMATED_CLOCK_TIMES_IN_LEDGER_TEXT` filed (the clock-time guard is pipeline code); the goals rewrite and the standing review build are on the HIS list | the closes of the owed table were worked 2026-12-09 (sort run); `CONDUCTOR_GOALS.md` last commit 2026-11-27 still says FlowWorks advances; `conductor_audit_checks.py` does not exist on origin/main |
| `RIMMANDRAKE_COLLECT_BRITTLE_TOOL_BEHAVIOURS_FOR_ONE_CLEANUP` (8d) | WORK | three clean-up tickets filed from the record's reading of 2026-12-09 (classes 1, 2, 3); the standing rule stays in `roles/conductor.md`; item closed | `design/specs/2026-12-02-brittle-tools-cleanup/record.md` line 487 on: "Proposal for him: one clean-up item per class, in the order 1, 2, 3"; a filing needs no word of his (no one of his six acts) |
| `RIMMANDRAKE_SHOW_HIM_FANBACK_NORTH_REDRAW_AFTER_INSTALL` (7d) | SHOW | kept | revert sheet `Transient/biome_ffar/fanback_v_c_north_after_the_fact_sheet_2026-12-02.html` exists in the Archmagi seat clone (14-day shelf life: pin it before 2026-12-16) |
| `RIMMANDRAKE_SHOW_HIM_LAST_FOUR_CAPPED_FACING_SETS_CANON_BESIDE` (7d) | WORK | ticket `RIMMANDRAKE_BUILD_PICK_SHEET_CAPPED_FACING_SETS_CANON_BESIDE` supersedes it | the sheet is built by a worker; serving it to him is the Conductor's act |
| `RIMMANDRAKE_OFFER_HIM_FLIGHT_SITTING_WHEN_SCENE_REPAIR_IS_GREEN` (7d) | HIS | kept | the prerequisite landed (`f3a4b7943682`, unblock 2026-12-03); a live flight test is his act 1 |
| `RIMMANDRAKE_WEIGH_HEAD_JUDGE_REFUSED_SEVEN_SETS_FOR_POLISH` (7d) | HIS | kept, blocked kind owner | he paused the species head redraw at about 9:50 PM PST 2026-12-02 until the painted-eye and facial-animation experiments are done |
| `RIMMANDRAKE_STAGE_ALIEN_HEADS_LINEUP_IN_GAME_WHEN_INSTALLED` (7d) | HIS | kept, blocked kind owner | same pause as the line above |
| `RIMMANDRAKE_MEASURE_FIRST_KIND_BUNDLES_FOR_CAPS` (7d) | WORK (dated) | ticket `RIMMANDRAKE_READ_KIND_BUNDLE_SAMPLES_FOR_CAPS_AFTER_THREE`, wait to 2026-12-17, supersedes it | `work_bundle.py samples` on Archmagi 2026-12-10 8:33 PM PST returned `[]` (914 bundle files in the store, newest 20261129); the reading is at `design/specs/2026-12-10-kind-bundle-readings/readings_2026-12-10.md` |
| `RIMMANDRAKE_WORK_DOWN_NON_MOD_TICKETS_HE_SAID_LOTS` (7d) | DONE | closed with the count | `list_home.py offer`: 49 open list tickets that are not one mod's work on 2026-12-10 (82 and 70 on 2026-12-03, 54 on 2026-12-09); three children closed (`ebf5ab1538`, `193a694b98ac`, `2f186252220e`) |
| `RIMMANDRAKE_RETHINK_PUBLISH_CHECKS_TWO_MODELS_THEN_HIS_APPROVAL` (7d) | DONE | closed | Codex's pages shown to him at 8:41 AM PST 2026-12-03; his card "Codex only, then decide"; his orders of 2026-12-04 06:31Z and 2026-12-07 01:08Z executed (`RIMMANDRAKE_CUT_PUBLISH_GATE_TESTS_REDUNDANT_SLOW_UNSCOPED`, `RIMMANDRAKE_FIT_PUBLISH_DOOR_TO_BUDGET_WHEN_POINTER_STALE`, both done) and his yes of 2026-12-10 on the tip check (`2ab7e2d92f`) |
| `RIMMANDRAKE_SERVE_MURRIN_CATCH_SWAP_SHEET_FROM_SEAT_CLONE_FOR_HIS_KEEP_OR_REVERT` (7d) | SHOW | kept | replacing kept art is his act 2; the sheet is built with `shadow.py build murrincatch_redraw_20261202` |
| `RIMMANDRAKE_PUT_THREE_DECISIONS_ON_ONE_CARD_WHEN_HE_SAYS_READY` (7d) | STALE | dropped | none is his: (1) carried by the publish-checks line above; (2) the restart line is live (`dispatcher/journal.jsonl` 2026-12-09T09:37:23Z "quiet restart: context 274556 tokens >= 250000"); (3) `list_dispatch.py pause` reads all three pauses off |
| `RIMMANDRAKE_SHOW_MESSENGER_WINDOW_OWNER_BEFORE_FIRST_SESSION` (7d) | SHOW | kept | the build `RIMMANDRAKE_BUILD_OWNER_MESSAGE_DOOR_CONDUCTOR_BUSY_OR_OVER_CONTEXT` is done; the spec orders a look before the first live session |
| `RIMMANDRAKE_CLEAR_RESTORE_UNITS_STOP_AND_THREE_STALE_ASKS` (7d) | DONE | closed | stop cleared 5:13 PM PST 2026-12-03; the three asks are classed below |
| `RIMMANDRAKE_DESIGN_POINTER_THAT_EJECTS_A_BREAK_NOT_HOLDS_ALL` (20h) | DONE | closed | his yes 2026-12-10 07:03Z; built at `84a6b8ba92`, `2ab7e2d92f`, `3f7e3689d0` |
| `RIMMANDRAKE_READ_POINTER_EJECTION_WEEK_BAR_AFTER_SEVEN_DAYS` (18h) | WORK (dated) | ticket `RIMMANDRAKE_READ_POINTER_EJECTION_WEEK_BAR_DEC_SEVENTEEN`, wait to 2026-12-17, supersedes it | the bar is read after one week live (switched on 2026-12-10 12:29 AM PST) |
| `RIMMANDRAKE_READ_LOOK_SLOT_REPAIR_RESULT_AND_STEVEDESKTOP_DISK_ROOM` (12h) | DONE | closed | repair closed at `f74618671359`; `df /home/mandrake/rm`: 79G, 21G free, above the 12 GB floor; the live look beside a full builder is the acceptance of the lamp ticket below |
| `RIMMANDRAKE_JUDGE_GSS_WALL_LAMP_LOOKS_ON_REPAIRED_SCENE` (8h) | WORK | ticket `RIMMANDRAKE_RUN_GSS_WALL_LAMP_LOOK_BESIDE_BUILDER` (effect check on the verdict row) supersedes it | its own check read exit 1 at filing |
| `RIMMANDRAKE_ALERT_HIM_WHEN_PIPELINE_REPAIRS_END_HE_ASKED` (12d, waiting) | TRIGGER (program) | kept | told him 2026-11-29, 2026-11-30 and 2026-12-01 (TOLD HIM notes); `rm-list-effect.timer` runs `repairs_told.py` (next firing read 8:11 PM PST); date 2026-12-12 |
| `RIMMANDRAKE_BUILD_CONDUCTOR_REBUILD_STEPS_THREE_TO_SEVEN_AND_SOFT_RESTART` (6d, waiting) | WORK (dated) | ticket `RIMMANDRAKE_REMEASURE_CONDUCTOR_CONTEXT_AFTER_REBUILD_WEEK`, wait to 2026-12-12, supersedes it | steps 3, 5, soft restart at `9e9437eedfd`, `707e7987497`; 4a, 6, 7 at `5007c61dc98e`; gaps at `c012092a876`, `f16d7608ec5` |
| `SEAT_BENCH_RENAME_WORD_OUTLIVED_ITS_WORKSHOP` (wait) | STALE | dropped | step 3 not worth the touch (test 1); his word "Let's not break ourselves for name correctness"; the route recommended (a) |
| `RIMMANDRAKE_PROVE_DOONIUM_PHRIKITE_ON_THEIR_OWN_MAPS_FOREST_SAYS_ZERO` (wait and stop) | WORK | wait ended, stop cleared | the game work pause it waited for is off; the lane takes one more run |
| `MURRELITH_FLIGHT_DECIDE_SIX_COATS_ONE_WING` (wait) | TRIGGER | wait re-dated, real trigger named | no owner hold remains on FeverWood; `pipe on FeverWood` (the Conductor's own off, ct_000921) wakes it; verdict (b) stands |
| `RIMMANDRAKE_BUILD_COLDSTORAGE_SCENES_ON_THE_LIBRARY` (wait) | CONDUCTOR ONE-LINER | not done here | `fresh_reader.py read --ordered` refuses a launched run: "the order travels with the launch"; command below |
| `HARNESS_REPAIR_CAUSE_04403525` (wait and ask) | WORK, done here | fresh read run; testq job submitted; outcome check set | fresh read sealed by Codex: decision FIX, repaired at `b95aa292b2`; testq jobs `J20261211T035443Z-596804` (at `809ff99022`: passed, no cause), `J20261211T040215Z-dd1b7f` (at `b95aa292b2`: INVALID, canary red, no empty cell near the anchor, a site fault) and the rerun `J20261211T043812Z-d44b5b` (at `b95aa292b2`); the ticket closes by its check when `retest.py passed J20261211T043812Z-d44b5b` exits 0 |
| `RIMMANDRAKE_DESIGN_UTILITY_CREATURES_FIRST_TOUCH_TWO_ANIMALS` (wait) | DONE | closed | UtilityCreatures stands at Stage 6 since 2026-12-10 3:56 PM PST |
| `RIMMANDRAKE_SHOW_HIM_FOUR_DIAGONAL_FRONT_BACK_PICK_SHEETS` (wait) | HIS | kept | his act 2; four sheets in `D:\ClaudeWork\rimmandrake\showings\diagonal_front_back_20261203\` on Archmagi |
| `BIOME_ARRIVAL_LETTERS_ALL_1` (wait) | TRIGGER | wait re-dated, real trigger named | pause is off; FeverWood and Stillsand wake with `pipe on` |
| `SCALD_MECHANICS_1` (wait) | TRIGGER, decided | decision written on the item | A3 decided (a), boil barren; TerminalBiomes does not join advancing now; the fix rides its next Maturation run |
| `RIMMANDRAKE_WIDEN_BACK_VIEWS_DRAWN_NARROWER_THAN_FRONT` (wait) | HIS | kept | his act 2; the rebuild kit stands at `Transient/nsw_kept_candidates/_record/build_sheet.sh` on Archmagi |
| `RIMMANDRAKE_COUNT_CANOPY_ON_HELD_FEVER_WOOD_AND_CONTAGION` (wait) | TRIGGER | wait re-dated, real trigger named | no hold remains; `pipe on FeverWood` and `pipe on Contagion` wake it |
| `RIMMANDRAKE_REREVIEW_KEPT_MIXED_FACINGS_FLAT_ICON_SIDES` (wait) | HIS | kept | his act 2 on 3 kept sets |
| `BIOME_PAINT_ONCE_AT_THE_END_1` (wait) | TRIGGER | kept | date 2027-01-15; starts when every biome mod ships its own BiomeDef and Mod Settings |
| `BIOME_VISUAL_BEDAZZLE_PASS_1` (wait) | TRIGGER | kept | date 2027-01-15; after every biome is green-code and art-complete |
| `STEVE_FILLER_MONITOR_FAIL_FINDINGS` (wait) | TRIGGER (program) | kept | standing host; `rm-findings-judge.timer` next 7:20 AM PST 2026-12-11 triages each finding |
| `WORLD_STARS_REPAIR_STILL_SPINNING_FOR_NOBODY` (stop) | WORK | stop cleared | one more lane run; if the bundle refuses it again the row returns |
| `OPS_MATURATION_MOD_PAUSED_FYEB_TQUY` (stop) | DONE | closed | `ops_watch` cleared the alarm at 2026-12-11T01:33:47Z (maturation.paused 0) |
| `RIMMANDRAKE_FIX_LOOK_SCOPING_UNTOUCHED_PASSED_ITEMS` (stop) | WORK | stop cleared | the Conductor's reading of 2026-12-10 9:16 AM PST names the red-first case; one more run |
| `STEVE_LANE_MONITOR_PAUSE_FINDINGS` (stop that appeared during this run) | WORK | stop cleared | a standing host closed 2026-11-27 at `059be3b143` (live: once; it reopens on the next red canary); the ended run had no next act of its own; the lane takes one more run |
| `FIXTURES_FIX_REST_STILL_COMPRESSED` (ask) | NOT HIS | route re-shaped to the Conductor | waits for the integration phase, not for an act |
| `HARNESS_REPAIR_CAUSE_04403525` (ask) | WORK | see its row above | the route became an outcome check |
| `RIMMANDRAKE_CALIBRATE_DROID_WAVEFORMS_TO_REAL_SAMPLES_FIRST` (ask) | NOT HIS | route re-shaped to the Conductor | his word of 4:26 PM PST 2026-12-01 gave the work to another computer |

## SHOW list for the Conductor to give the user

Each look: the command (run from the Archmagi seat clone `~/rm/bench` unless a path says otherwise) and how long his look
takes. None is staged by this run.

1. **Level badges and account graph pages** (about 2 minutes). `python3 src/RimMandrake/Utils/open_front.py D:\ClaudeWork\rimmandrake\conductor\MATURATION_NOW.html`, then `python3 src/RimMandrake/Utils/open_front.py D:\ClaudeWork\augur\dashboard\FLEET_NOW.md`. Both Gemini jobs are closed; the Conductor looks first, then tells him what he sees.
2. **The 14 extra-look overview sheets** (about 10 minutes). `./src/RimMandrake/Utils/show.sh D:\ClaudeWork\rimmandrake\showings\extra_looks_20261202`, with `review_results.md` in the same folder; 43 of 44 looks were wired after an independent judge.
3. **FanbackV_C north redraw, new beside old** (about 3 minutes). The revert sheet is `fanback_v_c_north_after_the_fact_sheet_2026-12-02.html` in the `biome_ffar` folder under `Transient/` of the Archmagi seat clone (column I new, column M old); serve it with `src/RimMandrake/Utils/art/serve_gated.py --sheet <html> --decisions <json>` when he is at the desk. Tell him also that the Mynock shift (`2ad06461cf1a`) and the Neebray waiver (`b9647b47ee49`) are done. The file is Transient: it is gone about 2026-12-16.
4. **Murrin catch swap, new dead murrin in game beside the kept silver-fish heap** (about 5 minutes; his keep or revert is act 2). `python3 src/RimMandrake/Utils/art_eval/shadow.py build murrincatch_redraw_20261202`, then serve it with `src/RimMandrake/Utils/art/serve_gated.py`.
5. **The messenger window before its first live session** (about 3 minutes). Read `src/RimMandrake/rimflow/roles/messenger.md` with him, then install its tile: `python3 src/RimMandrake/Utils/install_wt_seat_profiles.py --only MESSENGER` (dry run; `--apply` after his look), then set `messenger.RESTART_TOKENS` from the first session's fresh context size.
6. **Four diagonal front/back sheets** (about 5 minutes; also on the HIS list). `./src/RimMandrake/Utils/show.sh D:\ClaudeWork\rimmandrake\showings\diagonal_front_back_20261203`.
7. **Tell him two counts, no look**: the four rule files hold 4246 lines against 6630 on 2026-11-21 (his card of 2026-11-21: "Leave it, review later"); 49 open list tickets are not one mod's work (82 on 2026-12-03).
8. **The audit digest** (about 5 minutes). `python3 src/RimMandrake/Utils/open_front.py design/specs/2026-12-10-audit-digest/digest.md` (path in the repo; open it from a seat clone that holds the commit of this job). One page on what the Work Desktop audit of the Conductor found, what is still true, and its standing review plan.
9. **Later, when the tickets below end**: one pick sheet per creature from `RIMMANDRAKE_REDRAW_FIVE_CREATURES_FRONT_BACK_VIEWS_HIS_PICK`, and one capped-facing-sets sheet with canon beside from `RIMMANDRAKE_BUILD_PICK_SHEET_CAPPED_FACING_SETS_CANON_BESIDE`.

## HIS list for the Conductor to give the user

1. Are the Crystallize skill edits finished, so the one skill-creator eval can run? (`RIMMANDRAKE_EVAL_CRYSTALLIZE_SKILL_ONCE_AFTER_EDITS_SETTLE`)
2. Do you want the joint flyer flight sitting (a live flight test, your act 1) now that the flight scene repair has landed? (`RIMMANDRAKE_OFFER_HIM_FLIGHT_SITTING_WHEN_SCENE_REPAIR_IS_GREEN`)
3. Are your painted-eye and facial-animation experiments done, so the species head redraw may resume and install? (`RIMMANDRAKE_WEIGH_HEAD_JUDGE_REFUSED_SEVEN_SETS_FOR_POLISH`, `RIMMANDRAKE_STAGE_ALIEN_HEADS_LINEUP_IN_GAME_WHEN_INSTALLED`)
4. On the four diagonal sheets (Iliss, CrimsonOpee back, swimming Blarth, Klorslug_j), keep your views or take the judged diagonal pair? (`RIMMANDRAKE_SHOW_HIM_FOUR_DIAGONAL_FRONT_BACK_PICK_SHEETS`, your act 2)
5. On the kept narrow-view sheet, keep the narrow back views or take the redrawn wider ones? (`RIMMANDRAKE_WIDEN_BACK_VIEWS_DRAWN_NARROWER_THAN_FRONT`, your act 2)
6. For the three kept mixed-facing sets with a flat icon side, keep or redraw? (`RIMMANDRAKE_REREVIEW_KEPT_MIXED_FACINGS_FLAT_ICON_SIDES`, your act 2)
7. For the new dead murrin beside your kept silver-fish heap, keep the swap or revert it? (`RIMMANDRAKE_SERVE_MURRIN_CATCH_SWAP_SHEET_FROM_SEAT_CLONE_FOR_HIS_KEEP_OR_REVERT`, your act 2)
8. What is your order of priority this week for `infrastructure/state/CONDUCTOR_GOALS.md`, which still says FlowWorks advances (last commit 2026-11-27)? (from `RIMMANDRAKE_ACT_ON_WORK_DESKTOP_AUDIT_OF_CONDUCTOR_FINDINGS`)
9. After reading the audit digest: build the standing review of the Conductor (a deterministic checker, an immutable audit folder and a daily Work Desktop Gemini read), yes or no? None of its three build tickets is filed.

Not asked of him: Droidworks timing (his own condition, no program reads it), the integration phase (a phase, not an act),
the droid waveform work (given to another computer by his word), the Contagion judge look (the Conductor's `pipe on Contagion`).

## One-liners that only the Conductor window can run

- Cold Storage fresh read of the landed fix `97781affb1` (refused to a launched run: the order travels with the Conductor's launch):
  `python3 src/RimMandrake/rimflow/fresh_reader.py read --fix 97781affb1 --ordered "required fix of a real failure in a mod that pipe off stops; the stop stays" src/RimStarWars/ColdStorage/coldstorage_scenes.py`,
  then `python3 src/RimMandrake/rimflow/cli.py close RIMMANDRAKE_BUILD_COLDSTORAGE_SCENES_ON_THE_LIBRARY --sha 97781affb1 --why "<the sealed read>"`.
- `./pipe on Cauldron`, `./pipe on Contagion`, `./pipe on FeverWood`, `./pipe on GelatinousSlime`, `./pipe on Stillsand` once the lean live
  visit jobs have landed (your own acts ct_000919 to ct_000923): this wakes the Contagion judge look, the Murrelith flight verdict,
  the canopy census, the arrival letters and the Scald fix.
