# Open Ticket Sort Against Code of Now (2026-12-01)

Read-only sort of all **140** non-owed, provider-free open list tickets from `list_home.py offer` (total open list: 175; skipped 35: 27 `kind=owed`, 10 carrying a `provider`, 2 overlap) against `origin/main` (`f5e1ba961d`) and current rulings (`CLAUDE.md` §Old work is filtered before any process takes it, §Touching code has a cost). Full per-ticket table: `design/specs/2026-12-01-open-ticket-sort/sort.tsv`.

## Counts by Class

| class | total | currently offered | currently parked |
|---|---:|---:|---:|
| `KEEP` | 102 | 27 | 75 |
| `DONE` | 14 | 6 | 8 |
| `STALE` | 12 | 3 | 9 |
| `DEAD` | 4 | 2 | 2 |
| `COULD NOT LOOK` | 4 | 0 | 4 |
| `DUPLICATE` | 2 | 0 | 2 |
| `NOT WORTH THE TOUCH` | 2 | 0 | 2 |
| **Total sorted** | **140** | **38** | **102** |

## Immediate Close / Drop / Check Actions Before Reset

### DONE (14) — Close (origin/main already does it)

- `ART_TEXTURE_GAPS_FOLLOWUP_1`: All four texture gaps are installed on origin/main: RM_Braskeen and RM_Ismerrow in 6a0fa2c99a (src/RimMandrake/Miasma/Textures/Things/Plant/RM_Braskeen/, RM_Ismerrow/), KOTOR small crystal in db74c8aa40 (src/RimStarWars/Armoury/Textures/Buildings/Crystal_Formations/small_dyeable/small_dyeable_a.png), AA_Swarmling ported to RM_Chittik (src/RimMandrake/TheRot/Textures/Things/Pawn/Animal/RM_Chittik/ and src/RimUtinni/UtinniPatches/Textures/RimUtinni/UtinniPatches/Swarmling/).
- `BEER_DIAGNOSE_NON_DRUG_3200_LOG_ERRORS`: CutDrugPolicyGuard landed in 837b152d83 (src/RimMandrake/MandrakePatches/Source/CutDrugPolicyGuard/CutDrugPolicyGuard.cs, DLL rebuilt 2dd007742f), and owner card BEER_CUT_DECIDE_BARREL_STILL_BREWS_IT (closed 2026-11-14) removed ThingDef/Beer from all Cherry Picker cut lists, eliminating the cause.
- `CRYPTOFORGE_HARVEST_RETIRE_1`: Steps 1-3 and 5 plus ModsConfig removal are complete (src/RimMandrake/AssailantSalvage/Defs/ThingDefs/RUT_Ancient*.xml; 0 VQE hits left in Armoury_RangedDamage.xml and MegafaunaYield.xml); the sole cited remainder (resaving the 2026-09-12 frozen save) was retired by infrastructure/state/CANONICAL_SAVE.md:154-161.
- `OPS_SCRATCH_DIRT_MEASURE_AT_END_YOGQ` *(offered)*: Effect check src/RimMandrake/Utils/selftest_scratch_reap_preserve_enomem.py --at origin/main passes (rc 0), ops_watch cleared at 2026-12-02T00:50:32Z (disk.scratch_dirty_end now 0), and reading 1 was inside band [-inf, 6].
- `OPS_SCRATCH_DIRT_MEASURE_AT_START_SANF` *(offered)*: ops_watch cleared at 2026-12-02T01:45:51Z (disk.scratch_dirty_start now 0); Operations run rm-role-operations-1796170396 (2026-12-02T00:19:31Z) verified a single self-clearing du None sighting with 490 GB free (not worth the touch).
- `OPS_SEAT_CLONE_DIRT_RESTORE_VTLF`: Root cause fixed in fd32d9a3d2 (.gitignore for queue/*.md.tmp.* + selftest_seat_dirt check; earlier ring landed da0b29ebe6) and ops_watch cleared at 2026-12-01T21:28:20Z (disk.seat_dirt now 0).
- `REPAINT_SAVES_RETIRE_THREE_GHOST_STARTS` *(offered)*: All three clauses are done on origin/main: ASHKARR_DEV_SHIP/LANDED/FOUNDERS_2026-10-20 moved to backups on 2026-11-02 (infrastructure/state/CANONICAL_SAVE.md:170-172), world/ASHKARR_DEV_START_2026-10-20.rws replaced by world/ASHKARR_DEV_START_2026-10-21_REPAINT.rws (CANONICAL_SAVE.md:148-150), and dev-start pointer set in infrastructure/state/canon.yml:89.
- `RIMMANDRAKE_BOOK_SPEND_ON_CARD_EVERY_LAUNCH_HAS_ONE`: Built in commit 54af56af5f (Book spend on the card, check marks against acts, look slot riding, and our-fault look stop); outcome check path-lacks on design/specs/2026-12-01-stages-are-report-cards/boundary.md holds (0 occurrences).
- `RIMMANDRAKE_BUILD_JUDGE_BESIDE_LISTED_ROOM_PROGRAM_EVIDENCE` *(offered)*: Built in commits 13b98d21c1 and 60988f0cbd (src/RimMandrake/rimflow/judge_beside.py); outcome check path-lacks on design/specs/2026-12-01-stages-are-report-cards/boundary.md holds (0 occurrences).
- `RIMMANDRAKE_BUILD_JUDGE_LOOP_MOD_FIXER_NEUTRAL_CRITERION_KEYS`: Built in commit beb3b0f166 (Build judge loop, mod fixer, fair check repair, and loop stops); outcome check path-lacks on design/specs/2026-12-01-stages-are-report-cards/boundary.md holds (0 occurrences).
- `RIMMANDRAKE_EXTEND_OVERMEASURE_TO_LOOKS_RELOADS_WALK_PASS`: Built in commits 310ce048ab, 5e5cb3ee26, and 4515e0cc34 (src/RimMandrake/rimflow/overmeasure.py); outcome check path-lacks on design/specs/2026-12-01-stages-are-report-cards/boundary.md holds (0 occurrences).
- `RIMMANDRAKE_MARK_TICKET_CODEX_ONLY_CHECK_NAME_DECIDED_THE_LANE`: Built in commit 0513dd6254 (RIMMANDRAKE_BIND_PROVIDER_ORDER_ON_EVERY_STARTER_BOTH_MACHINES, closed): ledger field provider (file --provider / provider verb), start_check.py:116-131 ordered park blocking Claude, detached_helper refusal, and codex_lane.py:205,941-977 taking and rowing ordered tickets.
- `RIMMANDRAKE_READ_FIX_BESIDE_ITS_RUN_NO_TICKET_FILED` *(offered)*: Landed on origin/main in commit b5e445cb23 (slender: Seal fresh reads beside the fixing run: src/RimMandrake/rimflow/fresh_read_beside.py, selftest_fresh_read_beside.py, fresh_reader.py, new_machinery_review.py, work_bundle.py, tweak.py, fast_add.py).
- `SURFACE_HOME_MAP_HELPER_1` *(offered)*: Helper src/RimMandrake/EnvironmentalHazards/Source/RM_SurfaceHome.cs:10-35 (commit debe50ee84) skips every RM_SeabedLayer map and all five call sites (RM_BroodRansom.cs:237, RM_DuneGale.cs:823, RM_NavigatorLog.cs:101, RM_WalkingCondenser.cs:312, plus FlowWorks local copies) already use it, with a 2026-10-09 live read confirming surface Map-0 return.

### DEAD (4) — Drop (target is gone)

- `ALPHA_ANIMAL_PORTS_REHOME_1`: 4 of 5 ports landed in 818c513d9 and 3acc6123b; the sole remaining creature RM_Skorra was cut by owner card (2026-10-15) and deleted in 212582a7c3 and b266aa33f5 (0 defs in src/).
- `COLDLOAD_PROVE_DEFLOADCACHE_HALF_INSTALLED`: Target mod DefLoadCache for RimWorld 1.6 does not exist on Steam Workshop (no Workshop ID/URL; only unrelated 1.7/RLO near-misses); full-list cold load is also retired until integration phase.
- `RIMMANDRAKE_READ_FIX_422FDFE7A0_95FD6A_WITH_FRESH_EYES` *(offered)*: Sole target file src/RimMandrake/Utils/pipeline_tests.json no longer exists on disk (deleted in 3ec47f815d when split into pipeline_tests.d/; fresh_reader.py holds prints 'file no longer exists on disk').
- `RIMMANDRAKE_READ_FIX_CFB526BCE7_WITH_FRESH_EYES` *(offered)*: src/RimMandrake/rimflow/selftest_check_rows_carry_time.py is already CLEAN (a80fa0f893, 2026-12-01), and the sole remaining target src/RimMandrake/Utils/boundary_pages.json no longer exists on disk (deleted in 3ec47f815d when split into boundary_pages.d/).

### DUPLICATE (2) — Drop (twin exists)

- `JOSSUR_FLIGHT_FRAMES_1`: Twin of FLYER_TIER_FOUR_REBUILD_UNRULED_AT_SITTING: design/RimMandrake/flyer_regen_plan.json:227-240 explicitly assigns RM_Jossur to FLYER_TIER_FOUR_REBUILD_UNRULED_AT_SITTING, and its 2026-09-30 blocker (Artpipe lacks frame-sequence jobs) was replaced by flyer_gate.py/flyer_cutout.py.
- `SEABED_PER_SEA_FLOORS_1`: All four per-sea floor biomes and generators are already built on origin/main (src/RimMandrake/DivingInteraction/Defs/PlanetLayerDefs/RM_SeabedFloorBiomes.xml:11,17-75, including RM_SeabedFloor_TheChill for the deleted RUT_PropaneLake twin, commit 6039084c72); remaining live seabed proof is tracked by SEA_FLOOR_AND_CATCH_PASS_1.

### STALE (12) — Drop or re-home (replaced by later ruling or item)

- `BIOME_WORLD_SWITCH_WAVE_1`: Filed 2026-09-12 for per-biome donor-to-RUT_ tile switches; overtaken by BIOME_PAINT_ONCE_AT_THE_END_1 (owner ruling 2026-09-20: paint once at the end), BIOME_TWINS_RETIRE_TWENTY_FIVE_FROZEN (25 RUT_ twins deleted), and BIG_REPAINT_FINISH_ONCE_AND_FOR_ALL (closed 2026-11-27).
- `DONOR_DEFS_PORT_TO_OURS_1`: Filed 2026-09-20 for ~330 borrowed biome-roster donor entries (starwarsanimalcollection 160, alphaanimals 102); XML parse of all src/**/Defs/BiomeDefs/*.xml and WildAnimals_*.xml now shows 0 non-mandrake/non-Ludeon MayRequire entries, its 2026-09-23 roster files were deleted 2026-11-28, and remaining donor retirements live on dedicated tickets (VEE_MOD_RETIRE_LAST_ONE_OUT, DONOR_MUTATORS_MIGRATE_TWENTY_TWO_CAME_HOME).
- `RIMMANDRAKE_BUILD_RUN_PLAN_ONE_CALL_SCENE_AS_DATA`: Wait trigger RIMMANDRAKE_RUN_BRIDGE_EXPERIMENT_PYTHON_ACT_AGAINST_IN_GAME_ACT closed (design/specs/2026-11-23-bridge-v2/experiments/exp_a_result.md:113-120), ruling nothing asks for the full in-game scene player and shipping the one needed FlowWorks act-and-go / timed-act slice in RIMMANDRAKE_WIDEN_SLICE_INTO_RUN_UNTIL_AND_ACT_BATCH (done).
- `RIMMANDRAKE_FILE_NEW_MACHINERY_REVIEW_907198BC0D_BLIND` *(offered)*: new_machinery_review.py holds shows live_settings_guard.py, settings_source.py, and 13/16 fixture JSONs are already CLEAN (331103209f, 672957600f), 2 files (item_exam.json, stage_dispute.json) are deleted from disk, only ops_watch_rules.json changed since clean mark, and b5e445cb23 retired machinery-review tickets.
- `RIMMANDRAKE_KILL_LIVE_HOLDER_RESUME_AFTER_FIRST_SESSION`: Live kill-and-resume check of the pre-Report-Cards holder loop on ExplosiveKnockback 0.2.0 (offline twin selftest_holder_resume.py already passes); overtaken by Report Cards in-unit context reload (8e63f2812f) and Workstream Warm runs (RIMMANDRAKE_RESUME_RUN_ACROSS_ACCOUNT_SWITCH_NO_COLD_RESTART).
- `RIMMANDRAKE_MOVE_STAGES_BY_PROGRAM_REVERSES_A_WRITTEN_NEVER`: Agent-work-to-code rank 8 (program advances stages instead of stewards); superseded by Report Cards (design/specs/2026-12-01-stages-are-report-cards/design.md §14 item 1, RIMMANDRAKE_COMPLETE_CARDS_IN_ONE_RUN_STOPS_REACH_IT, and slender-pipeline report.md cutting steward runs).
- `RIMMANDRAKE_REPAIR_ONBOARDING_LAUNCH_SO_BUNDLES_FILL_MEDIAN_ONE`: Launch bug was already fixed in bd590ba35f, RIMMANDRAKE_BUNDLE_SHAPE_ROWS_BY_HOME_HOLD_HELD_NOTHING closed (e63680f61b) proving every home rule yields median 1, and bd7dd3de28 (RIMMANDRAKE_DELETE_SHAPE_AND_REREAD_RUNS_QUEUE_IS_THE_LOSS, closed 2026-12-01) replaced the separate onboarding/shape path with in-run Workshop intake.
- `RUT_FLEETFLIER_FIX_OLD_WINGS_STILL_ON` *(offered)*: Ticket asks to carry alien art onto RUT_FleetFlier, but Conductor ruling of 2026-11-29T09:03:39Z (ASK CLASSED NOT HIS) replaced that ask: delete the unspawned leftover def src/RimUtinni/UtinniPatches/Defs/ThingDefs_Races/RUT_FleetFlier.xml:78 and its FaunaNorm_Law3_Damage.xml:13859 patch (RM_TheForge_Biome.xml:249 already spawns RM_FleetFlier).
- `SUNSHADE_DEPLOY_RIDES_THE_SAME_TRUCK`: Overtaken by DirectSun admission to the Maturation Pipeline (bda9d44fc2, 2026-11-27, design/concepts/DirectSun/admission_proposal.md; 2026-11-28 POINTER note) and CLAUDE.md §One Direct Sun (stand-alone vs Baroque Biomes still undecided) + §Mods keep their own state.
- `SUNSHADE_PROVE_EVERY_TYPE_ONE_HOME` *(offered)*: Overtaken by DirectSun admission to the Maturation Pipeline (bda9d44fc2, 2026-11-27, design/concepts/DirectSun/admission_proposal.md; 2026-11-28 POINTER note) and Conductor's 2026-11-26 ruling that the refactor follows the Direct Sun build; currently unparked and wrongly offered to Workshop.
- `TREE_GRAPHICS_OWNERSHIP_1`: Part 1 target (src/RimUtinni/AshkarrFlora/, RUT_SweetlineTree) was built then dissolved into src/RimMandrake/LeaningScrub/Defs/ThingDefs_Plants/RM_SweetlineTree.xml (PLANT_TIERS_RECONCILE_MOST_ARE_BAROQUE, 2026-10-16) with 14 variants, _artsrc/sweetline_orphans_2026-09-06/ is gone, and remaining sweetline art work lives on SWEETLINE_CANOPY_REDRAW_TRUNKS_THAT_EARN_IT and SWEETLINE_TRUNK_FIX_HARD_CROP_LINES.
- `WORLDMAP_AUDIT_LIVE_CHECKS_1`: 2026-09-12 live audit of the 573/577-mod pre-repaint canonical save (CANONICAL_ASHKARR_START_2026-09-12.rws), now record-only (infrastructure/state/CANONICAL_SAVE.md:154-161) and superseded by ASHKARR_DEV_START_2026-10-21_REPAINT.rws, BIOME_PAINT_ONCE_AT_THE_END_1, and small-list development.

### NOT WORTH THE TOUCH (2) — Drop (fails Test 1)

- `REGROWTH_RECOLOR_MINEABLES_NRE_1`: Fails Test 1: IL analysis of third-party ReGrowthCore.dll proved the NRE is cosmetic-only mineable tinting (1x per full-list load, no crash/cascade), 0 anomalies exist in all 52 of our isNaturalRock defs, full-list testing is retired until v0.3.0, and diagnosing a release donor DLL requires an injected live debugger for zero gameplay harm.
- `SEAT_BENCH_RENAME_WORD_OUTLIVED_ITS_WORKSHOP`: Fails Test 1: Steps 1 and 2 are done; Step 3 (renaming BENCH keys/paths) is pure naming cleanliness with no failure or broken promise, explicitly held by owner 2026-11-03 ('Let's not break ourselves for name correctness').

### COULD NOT LOOK (4) — Check on Archmagi (code landed; Archmagi state unreadable from Work Desktop)

- `OWNER_CARDS_HARDEN_DECISION_RECEIPTS`: Code landed; card_reask.py census --days 14 returned COULD NOT LOOK on Work Desktop (missing Archmagi store cards/cards.jsonl), and the 14-day window for 2026-11-19 re-asks does not clear until 2026-12-03/04.
- `RELAPSE_DISK_FIX_DIED_TWICE`: Structural fix (579a0fb16a) and Conductor pick alarm_load_per_core=2 (5469082, src/RimMandrake/rimflow/list_dispatch.json:24) are both on origin/main, but Archmagi D:\ClaudeWork\rimmandrake\ops_watch\told.jsonl cannot be read from Work Desktop to verify 24 h without a disk reopen.
- `RIMMANDRAKE_SLIM_TICK_MEMORY_AGAIN_EVERY_TICK_AT_ONE_GIG`: Fix e8446b2b7f (ticket_preflight.py own process/cgroup) landed 2026-11-30 22:51 PST, but Archmagi /mnt/d/ClaudeWork/rimmandrake/ops_watch/tick_peak_holds.json and live launching ticks cannot be read from Work Desktop to confirm tick_peak_accept.py holds.
- `SELFTEST_FIX_REVIEW_MAP_IPJR`: Fix b128a098d37 is on origin/main and passed selftest_review_map.py on Archmagi full clone (b110d8bf9f2), waiting only for Archmagi ops_watch nightly NIGHTLY_RED clear which cannot be read from Work Desktop.

## Offered KEEP Tickets That Should Be Parked Before Reset

Nine currently offered `KEEP` tickets belong to owner-held biome mods (`mod_owner_hold.json`) or Intake and will waste Workshop runs if left offered after reset: `GRAVSHIP_FACING_GAPS_REDRAW_BORROWED_SIDES`, `KIT_ART_INSTALL_FISHED_FROM_THE_WORKERS`, `MAP_SILENCE_SINGLE_OWNER_1`, `RIMMANDRAKE_RESEAT_BRATHEK_NORTH_BATCH_ACCEPT_DROPPED_IT`, `RIMMANDRAKE_RESEAT_DRAZZIK_NORTH_THIRTEEN_PERCENT_DROP`, `RIMMANDRAKE_RESEAT_DROMMATH_NORTH_OLDEST_OF_SIXTEEN_FLAGS`, `SWEETLINE_CANOPY_REDRAW_TRUNKS_THAT_EARN_IT`, `SWEETLINE_TRUNK_FIX_HARD_CROP_LINES`, `TEMPLE_NINE_BUILD_OUR_OWN_GODS_FIRST`. Also note `RIMMANDRAKE_RESEAT_HEEMIN/MIRRIK/MURRIN/TARRUQ/VHAKK/VIZHIK_*` (6 offered `KEEP` art redraws) wait on the 2026-11-27 art pause.

## Twenty KEEP Tickets That Matter Most to the Pipeline

- `RIMMANDRAKE_SLIM_FILING_CLAIM_AND_CLOSE_GATES_FORM_ONLY_REFUSALS` — Slender Workstream Gates (in flight on SteveDesktop, 9e7016560c): cuts 853 preflights, 1,702 lease landings, and 366 filing-gate refusals per week.
- `RIMMANDRAKE_MAKE_DOOR_FORM_LINTS_REPAIR_OR_PRINT_NEVER_REFUSE` — Slender Workstream Door form (in flight on SteveDesktop): stops 304-319 of 337 weekly publish refusals from being form lints, targeting <3 min landings.
- `RIMMANDRAKE_RESUME_RUN_ACROSS_ACCOUNT_SWITCH_NO_COLD_RESTART` — Slender Workstream Warm runs (in flight on SteveDesktop): resumes sessions across account switches and LEFT OPEN notes instead of ~48 cold restarts/week.
- `OPS_RESTART_UNSTICK_BENCH_YCVY_ZEXY` — Active live ops alarm reopened 2026-12-01T23:36:57Z ('Restart request of BENCH unmatched 473 s: goodbye') with passing old selftest; threatens unattended Conductor restarts.
- `RIMMANDRAKE_MOVE_TICKET_LANE_STEERING_INTO_STORE` — Control-store migration step 1 (`list_dispatch.json`: 13 steering acts, 38 commits in 14 days); unblocks the entire 8-step store migration after the 2026-12-02 reset.
- `RIMMANDRAKE_MOVE_MOD_PIPELINE_STEERING_INTO_STORE` — Control-store migration step 2 (`maturation_dispatch.json` + advancing order): removes two-home queue drift in the Maturation Pipeline.
- `RIMMANDRAKE_MOVE_HOLDS_AND_PAUSES_INTO_STORE_ONE_HOME` — Control-store migration step 3 (`mod_owner_hold.json`, `host_work_switch.json`, `raid_pause.json`): gives owner holds one home and removes the 21-min stop-binding delay.
- `RIMMANDRAKE_PUSH_STORE_SNAPSHOT_TO_STEVEDESKTOP_STALE_STOPS` — Control-store step 4 (`control_snapshot.py`, not yet built): sends SteveDesktop one live revisioned snapshot so it stops reading stale cloned hold/dispatch files.
- `RIMMANDRAKE_MOVE_CAPS_AND_LIMITS_INTO_STORE_SECOND_GROUP` — Control-store step 5: moves run caps, stage ceilings, and bundle/retry limits out of git files (18 shape changes in 14 days).
- `RIMMANDRAKE_MOVE_SLOT_ALLOCATOR_RULES_INTO_STORE_REPLAY_EQUAL` — Control-store step 6 (`slot_rules.json`): replay-equal migration of slot allocation and `ops.disk_brake_free_gb` across Archmagi and SteveDesktop.
- `RIMMANDRAKE_MOVE_ROLE_SCHEDULE_INTO_STORE_REPLAY_EQUAL` — Control-store step 7 (`dispatcher_schedule.json`: 22 commits, 45 test readers in 14 days): replay-equal migration of role schedule and wake settings.
- `RIMMANDRAKE_MOVE_ACCOUNT_PLAN_INTO_STORE_ACCT_STAYS_UNDO_TESTED` — Control-store step 8 (`account_plan.py` / `./acct`): final store migration step with tested undo for the fleet-wide account plan.
- `RIMMANDRAKE_FILE_NEW_MACHINERY_REVIEW_824A12E448_BLIND` — Unreviewed live pipeline machinery `work_router.py` and `design/specs/2026-12-01-work-router/boundary.md` (DIRTY since clean mark; routes whole jobs).
- `RIMMANDRAKE_FILE_NEW_MACHINERY_REVIEW_BD7DD3DE28_BLIND` — Unreviewed live pipeline machinery `design/specs/2026-12-01-workshop-intake/boundary.md` and `selftest_workshop_intake.py` (never marked clean; governs post-reset Workshop intake).
- `RIMMANDRAKE_READ_FIX_BD7DD3DE28_WITH_FRESH_EYES` — Unread fix at `bd7dd3de28` to `list_shape.py` and `list_pipeline.py` (DIRTY since 2026-11-28/29), directly on the Workshop Pipeline intake path.
- `RIMMANDRAKE_READ_SMALL_ITEM_MEASUREMENTS_THEN_PICK_OF_FIVE` — Conductor decision gate on 2026-12-04 reading 7-day savings of the 5 small agent-work-to-code items to choose which of ranks 1/2/4/9 to build next.
- `RIMMANDRAKE_BUILD_ONE_LANDING_COMMAND_215_FORM_REFUSALS` — Agent-work-to-code rank 1 (est. 35M weighted tokens/week): single command for commit, publish, retry, note, and close with outcome check in path.
- `RIMMANDRAKE_BUILD_ONE_TEST_CALL_PARENT_FIX_AND_FAULT` — Agent-work-to-code rank 4 (est. 20M weighted tokens/week): single call running red-on-parent, green-on-fix, and red-on-planted-fault with build provenance.
- `RIMMANDRAKE_GATHER_ALARM_FACTS_BY_PROGRAM_MOST_END_ACKED` — Agent-work-to-code rank 9 (est. 10M weighted tokens/week): gathers ops-alarm facts in Python and answers steady-band alarms without agent runs.
- `RIMMANDRAKE_CUTOVER_PILOT_MODS_TO_LEDGER_SAME_DAY` — Cuts FlowWorks, ExplosiveKnockback, and GimmeSomeSlack over to their mod ledgers once current versions pass, retiring duplicate hand-written stores.
