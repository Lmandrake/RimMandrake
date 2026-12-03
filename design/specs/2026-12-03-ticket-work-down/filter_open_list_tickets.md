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
