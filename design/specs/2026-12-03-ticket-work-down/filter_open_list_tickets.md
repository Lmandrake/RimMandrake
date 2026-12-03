# Filter of the open list tickets, oldest first (2026-12-03)

Item: `RIMMANDRAKE_FILTER_OPEN_LIST_TICKETS_OLDEST_FIRST_DROP_STALE`, on the Conductor's order.

Source: `python3 src/RimMandrake/rimflow/list_home.py offer`, read 1:37 AM PST 2026-12-03: 70 offered list tickets (the
brief's 82 was the count at 1:28 AM). Left out, as the brief says:

- live, `in_bundle` or `codex_live` in `list_dispatch.py status` (read on Archmagi over `ssh archmagi-wsl`; the lane state
  lives there, and on SteveDesktop the status reads COULD NOT LOOK): OPS_LANE_HOLDS_STARTABLE_WORK_BESIDE_IDLE_ROOM_MSKC,
  RIMMANDRAKE_FEED_DESIGNER_BARE_OLD_RULINGS_OF_ITS_SUBJECT, RIMMANDRAKE_CARRY_CONTROL_COPY_BY_GIT_TO_WORK_DESKTOP,
  RIMMANDRAKE_FIX_STORE_RESTORE_LEAVES_SWITCHES_EMPTY_HOLDS_READ_NONE, RIMMANDRAKE_CLOSE_ONE_MOD_LEAKS_THE_BLIND_READ_FOUND,
  RIMMANDRAKE_CUT_PUBLISH_WAIT_SMALL_PUBLISHES_SKIP_SLOT_RECORDS_FRESH, RIMMANDRAKE_LAND_SCAN_FIX_BRANCHES_MAC_ONLY_REDS_STOPPED;
- `RIMMANDRAKE_READ_FIX_*` (4);
- `whole_returned` in `codex_lane.py status` (Archmagi): CREATURE_FACINGS_REDRAW_ONE_PICTURE_ZOO,
  EXTRA_LOOKS_WIRE_AS_THEY_TRICKLE_IN (the others overlap the lists above);
- filed on or after 2026-12-02 PST (ledger `file` time after 2026-12-02T08:00Z), and this item and
  RIMMANDRAKE_CLOSE_RETURNED_WHOLE_ITEMS_STILL_OPEN_THIRTY_SEVEN.

That leaves 33 tickets. Filing date is the first ledger `file` event, in PST.

| ticket | filed | class | proof |
|---|---|---|---|
| LANTERNDEEPS_SHEET_ART_REDO_1 | 2026-10-05 | KEEP | built f3cbef0314a7; only A3 (L3 spawn look, eyeless creatures) owed; defs still bind the repainted paths |
| DESICCATED_LOOKALIKE_FAMILIES_1 | 2026-10-08 | CANNOT SUCCEED NOW | his 2026-10-08 gate (per-biome art final) not met: facing redraws open, head redraw paused 2026-12-02; blocked kind owner |
| FACING_CAPPED_REDRAW_STUBBORN_NORTHS | 2026-11-05 | KEEP | his 11 card answers of 2026-11-28 still to carry out; last card owed by RIMMANDRAKE_SHOW_HIM_LAST_FOUR_CAPPED_FACING_SETS_CANON_BESIDE |
| FLYERFRAMES_PROVE_JOINT_SESSION | 2026-11-05 | CANNOT SUCCEED NOW | only owner act 1 (live flight test) left; scene repair done; blocked kind owner |
| SELFTEST_FIX_REVIEW_MAP_IPJR | 2026-11-06 | DONE | fix b128a098d37 on main; ops_watch cleared NIGHTLY_RED 2026-12-02T12:22Z; closed true-reading |
| RIMMANDRAKE_CUTOVER_PILOT_MODS_TO_LEDGER_SAME_DAY | 2026-11-15 | CANNOT SUCCEED NOW | his 2026-11-29 card: behind the three pilot mods; EK 0.2.0, GSS 0.3.0, FlowWorks 0.2.0 still locked; blocked kind owner |
| RIMMANDRAKE_EVAL_CRYSTALLIZE_SKILL_ONCE_AFTER_EDITS_SETTLE | 2026-11-19 | CANNOT SUCCEED NOW | waits on his word that edits are finished; skill edited as late as ba6ca15b (2026-12-03); blocked kind owner |
| RIMMANDRAKE_SETTLE_LANE_LEFTOVERS_OF_NOV_19_SITTING | 2026-11-19 | DUPLICATE | its check fails only on RIMMANDRAKE_CUTOVER_PILOT_MODS_TO_LEDGER_SAME_DAY; superseded by it |
| RIMMANDRAKE_SORT_OLD_BUILT_ITEMS_CHECK_REVERTS_BEFORE_CLOSING_212 | 2026-11-23 | KEEP | 297 of its 355 rows still built or validated (ledger replay of now) |
| RIMMANDRAKE_HEAR_DROID_NIGHT_QUIZ_THEN_AUDITION_CLAUDE_IS_DEAF | 2026-11-25 | STALE | quiz done; approval pages replaced the audition (853f7fa3a5); his 2026-12-01 order (calibrate first, work moved off) holds it; superseded by RIMMANDRAKE_CALIBRATE_DROID_WAVEFORMS_TO_REAL_SAMPLES_FIRST |
| RIMMANDRAKE_RETURN_TO_ONE_MOD_SO_TOKENS_LAST_UNTIL_WEDNESDAY | 2026-11-29 | STALE | ran until the 2026-12-02 reset; his 9:28 AM PST 2026-12-02 ruling (only Ignition) replaced it; dropped |
| RIMMANDRAKE_DECIDE_PACE_GOVERNOR_AFTER_RESET_HAND_KEPT_THIS_WEEK | 2026-11-29 | KEEP | part 1 holds (Claude start pause off, host cap row removed f60655687b); part 2, the pace-governor decision, still open |
| RIMMANDRAKE_RUN_LOSS_TRIAL_AFTER_RESET_HE_PICKED_WEDNESDAY | 2026-11-29 | KEEP | he picked after the reset; reset passed; no trial run on main |
| RIMMANDRAKE_RUN_NIGHT_OF_NOV_THIRTY_PIPELINE_REPAIR_NO_MOD_WORK | 2026-11-30 | DONE | one-night order; its morning brief closed done at 82a01785e9 |
| RIMMANDRAKE_LIFT_FILLER_STOP_AFTER_RESET_HE_TURNED_IT_OFF | 2026-11-30 | STALE | Archmagi testq/fill.stop is absent; until line passed; filler repair done; dropped |
| RIMMANDRAKE_READ_REPORT_CARDS_PAGE_THEN_BRING_HIM_ITS_SUMMARY | 2026-12-01 | DONE | told him 3:00 AM PST 2026-12-01; he answered all questions by card the same morning |
| RIMMANDRAKE_COMPARE_FULL_SUITE_TO_CODEX_FOCUSED_CHECKS_ON_ROUTER_LANDINGS | 2026-12-01 | DEAD | its suite stopped at 182 of 2173 (log last written 1:18 PM PST 2026-12-01); door now runs delta checks; dropped |
| RIMMANDRAKE_READ_SCRATCH_AFTER_RESET_JOB_CLONES_PILE_UP | 2026-12-01 | DONE | measured 5:33 PM PST 2026-12-02 (note); the clone-return step landed at 0e7404b2c2 (job_clone_return, used by both job runners) |
| RIMMANDRAKE_RESUME_DELTA_DOOR_JOB_IF_TWO_HOUR_LIMIT_ENDS_IT | 2026-12-01 | STALE | its job's item RIMMANDRAKE_SCOPE_PUBLISH_DOOR_TO_TOUCHED_CHECKS_TWEAK_FIRST is done; no resume owed; dropped |
| RIMMANDRAKE_MERGE_TWO_EFFICIENCY_AUDITS_DO_RECOMMENDATIONS_HOLD | 2026-12-01 | DONE | the merged comparison reached him by card at 6:02 PM PST 2026-12-01; he answered all three open points |
| RIMMANDRAKE_ADD_TOUCHED_INGAME_CHECKS_TO_SLACK_PASS_JOB_AT_LAUNCH | 2026-12-01 | DONE | slack pass item done; in-game delta landed at 919195d6bf |
| RIMMANDRAKE_SLIM_FILING_CLAIM_AND_CLOSE_GATES_FORM_ONLY_REFUSALS | 2026-12-01 | KEEP | four gate parts landed (9e7016560c, eb58693532, baa9b40f62, 84424a737f); lease, quiet run ends and automatic close-fix still owed |
| RIMMANDRAKE_PROVE_SLENDER_PIPELINE_BEFORE_GAME_CONTENT_RESTARTS | 2026-12-01 | DONE | proof recorded in design/specs/2026-12-01-slender-pipeline/proof_2026-12-02.md (bd31237cfb); reds sent on (done); game content restarted on his 2026-12-02 ruling |
| RIMMANDRAKE_FOLD_OWED_RULE_TEXT_INTO_CLAUDE_AFTER_CRYSTALLIZE_LANDS | 2026-12-01 | KEEP | fresh-read rule folded (98d53b9aa6); rule-prose-tests, door-form and warm-runs pages still hold 'Rule text owed' |
| RIMMANDRAKE_READ_TICKET_SORT_PAGE_THEN_CLOSE_OR_DROP_BY_IT | 2026-12-01 | DONE | the Conductor read the sort page and acted at 8:05 PM PST 2026-12-01; its leftovers are parked today |
| RIMMANDRAKE_PACE_CODEX_JOBS_BEFORE_LINE_WEDNESDAY | 2026-12-01 | STALE | Codex refilled: 99% left (codex_lane tick, 2026-12-03); dropped |
| RIMMANDRAKE_READ_FIRST_NIGHTLY_DOOR_SWEEP_NEVER_RUN_YET | 2026-12-01 | DONE, FIXED | the sweep ran (3:00 to 3:46 AM PST 2026-12-02) and read red on 52319848d0 (selftest_art_passes_game_pause.py), but its alarm `file` was refused (RUNNER may not file); fixed in this run at b1e5c47d37: the alarm spawns from the ops alarm parent |
| RIMMANDRAKE_WATCH_FIRST_REAL_ACCOUNT_SWITCH_WARM_RESUME_OFFLINE_ONLY | 2026-12-01 | KEEP | real switches have happened; no reading of a run resumed across one is recorded |
| LIVE_RESTORE_RM_POOL_ROOM | 2026-12-01 | KEEP | the alarm reads true state: pool_room.json verdict SHORT (6 runs < 10, 18.4 GB free, floor 12 GB) |
| RIMMANDRAKE_LOOK_AT_LEVEL_BADGES_AND_ACCOUNT_GRAPHS_LIVE_THEN_TELL_HIM | 2026-12-01 | KEEP | both jobs closed and the hands-off block is gone; telling him with the page paths is still owed (the Conductor's act, no run) |
| RIMMANDRAKE_RELEASE_ART_TICKETS_HE_SAID_DO_NOT_HOLD_ART_BACK | 2026-12-01 | DONE | art passes the game pause (845162e429) and mod holds (c964f529f9); the two refused art jobs landed |
| RIMMANDRAKE_LOOK_AT_FISH_FRONT_BACK_PICKS_THEN_BRING_HIM_THE_PICKS | 2026-12-01 | DONE | looked at 12:02 AM PST, sent 2026-12-02, he answered about 1:33 PM PST 2026-12-02 |
| RIMMANDRAKE_SPLIT_STORE_MIGRATION_LAST_TWO_STEPS_TO_CODEX_AFTER_STEP_ONE | 2026-12-01 | STALE | the Gemini job landed steps 6 and 7 itself (3f71d499f3, aa8b8bc895); dropped |

## Counts

DONE 11 (one of them fixed in this run) · KEEP 10 · CANNOT SUCCEED NOW 4 · STALE 6 · DUPLICATE 1 · DEAD 1 · NOT WORTH THE TOUCH 0. Total 33.

## A fault found on the way

The nightly door sweep's alarm could never file: `publish.nightly_red_alarm` wrote `file` as the RUNNER seat, and the
ledger lets RUNNER write only verify, finding, note, spawn, raise and live (`model.RUNNER_VERBS`). The 2026-12-02 night
read one red door check, `src/RimMandrake/rimflow/selftest_art_passes_game_pause.py`, and nobody was told. The check is
still red on main (2 of 9 fail, 2026-12-03 2:1x AM PST): its fixture ledger misses the art tickets
GRAVSHIP_FACING_GAPS_REDRAW_BORROWED_SIDES and SWEETLINE_CANOPY_REDRAW_TRUNKS_THAT_EARN_IT from the onboard homes. With
the fix, the next nightly files it as RIMMANDRAKE_FIX_NIGHTLY_DOOR_C<sha>.
