# Sort of the Conductor's owed lines, 2026-12-09

Item: RIMMANDRAKE_SORT_CONDUCTOR_OWED_LINES_CLOSE_WHAT_STATE_PROVES. Read at 4:05 PM PST 2026-12-09 by
`rimflow queue CONDUCTOR --owed --all`: **40 owed (38 actionable, 2 waiting), oldest 23 days; 21 more lines wait on a date**.
Result: **9 closed, 31 kept.** Each close names a sha, a ledger event or a reading taken now. No hold, pause or mod switch was
touched; no worker was started.
Age = days since filed. Class: CLOSE / KEEP (a KEEP line names its next act and who does it).

## The table

| line | age | decision | evidence or next act |
|---|---|---|---|
| RIMMANDRAKE_RECORD_PYRELANDS_WALK_TWO_HIS_FINDINGS_LIVE | 9d | CLOSE | His verdict OWNER:1796003982675770562 (pass); walk result note 2026-11-30T02:08Z; tag `mod/Pyrelands/v0.2.0` read now (41099ad74a) |
| RIMMANDRAKE_BRING_CONTROL_STORE_OPTIONS_AFTER_WALK_ONE_TRUTH | 9d | CLOSE | His card answered 2026-12-08T17:45:08Z (steering numbers only; his own timing rules; the briefs rule); `design/specs/2026-12-08-steering-numbers/` exists |
| RIMMANDRAKE_PREFER_CODEX_GEMINI_NEAR_CLAUDE_RESET_WORK_SURVIVES | 7d | CLOSE | 4c6aead363 (ancestor of HEAD) adds the 1-hour planned-switch rule; `selftest_work_router.py` read now: "39 promises passed" |
| RIMMANDRAKE_UNDO_DOOR_LOAD_STOPGAP_WHEN_QUEUE_DRAINS | 7d | CLOSE | `./pipe settings ticket_lane.machine_load_per_core` reads 1.0 now, the put-back value its note names |
| RIMMANDRAKE_DIAGNOSE_WHY_CUT_DEF_AND_UNBUILT_MOD_REACHED_LIVE_TESTS | 6d | CLOSE | ff65786465 (role rule, peek, pause); both fix tickets closed (a6182ba367, 6cbef8d0bf); `list_dispatch.py status`: Claude start pause off |
| RIMMANDRAKE_DECIDE_PACE_GOVERNOR_AFTER_RESET_HAND_KEPT_THIS_WEEK | 10d | CLOSE | Part 1 holds (pause off, SteveDesktop row gone f60655687b); part 2 answered: `./acct status` read now shows the account plan (rev 31) holding new starts by line and schedule |
| RIMMANDRAKE_BRING_IGNITION_EXPLORATION_TO_HIM_THEN_NARROW_TOGETHER | 9d | CLOSE | `design/pre_design_concepts/ignition.md` holds "Settled by him on 2026-11-30" and "…2026-12-01"; his five rulings carried at 0398ae24dc |
| RIMMANDRAKE_LAUNCH_SCOPE_PAGES_FLOWWORKS_PYRELANDS_BEFORE_RESET | 9d | CLOSE | FlowWorks 0.2.0 page opened on his answer (f5fdfdc5cc); Pyrelands 0.3.0 page locked on OWNER:1796542563365057517 (80df866d0f) |
| RIMMANDRAKE_DEFINE_THE_STANDING_IN_STANDING_RULIN_NOT_FOUND | 4d | CLOSE | fa6415ece4b replaced the term; grep of CLAUDE.md, design/ and agents/ finds it only in audit records |
| CREATURE_FACINGS_REDRAW_ONE_PICTURE_ZOO | ask | KEEP (his) | His act 2 (kept art): keep or release Tarnn/Hesuun sides, pick for Oovanam; wait to 2026-12-12. `ASK HIS` note written |
| RIMMANDRAKE_SHOW_HIM_FOUR_DIAGONAL_FRONT_BACK_PICK_SHEETS | 6d | KEEP (his) | His act 2; no "His pick:" line, no OWNER answer. Conductor offers the four sheets at the desk. `ASK HIS` note written |
| FIXTURES_FIX_REST_STILL_COMPRESSED | ask | KEEP | Owner block: needs a full-list run after he opens the integration phase (≈0.3.0); asks him nothing now |
| HARNESS_REPAIR_CAUSE_04403525 | <1d | KEEP | Fix landed 809ff99022; fresh read and testq re-run wait on his Pyrelands pause (12-07). Conductor lifts it or relaunches `--ordered-fix`; wait to 2026-12-12 |
| RIMMANDRAKE_CALIBRATE_DROID_WAVEFORMS_TO_REAL_SAMPLES_FIRST | 7d | KEEP | His word of 2026-12-01: work went to another computer; sleeps on his word. Conductor classes its ask NOT HIS |
| RIMMANDRAKE_RELEASE_CONTAGION_JUDGE_ONE_LOOK_HIS_WORD_GIVEN | 23d | KEEP | Blocked on his Contagion hold (still HELD BY OWNER in `./pipe show`); on the lift the Designer re-runs stage 4 |
| RIMMANDRAKE_EVAL_CRYSTALLIZE_SKILL_ONCE_AFTER_EDITS_SETTLE | 20d | KEEP | Waits on his word that the Crystallize edits are finished; he stopped crystallization as "in flux" on 2026-12-08 |
| RIMMANDRAKE_ENACT_GPT_STREAMLINE_REVIEW_TRUST_NOT_SUSPICION | 18d | KEEP | Only the prompt diet is left, waiting on his rule-file-length ruling (next line); then send the diet to the Workshop Pipeline or close |
| RIMMANDRAKE_REVIEW_RULE_FILE_LENGTH_CEILING_HE_LEFT_OFF | 15d | KEEP (his) | Counts read now: CLAUDE.md 414, standing_rulings 1026, CHARTER 143, roles/*.md 2663 = 4246 (6630 on 2026-11-21). Conductor brings him the counts |
| RIMMANDRAKE_WEIGH_DROIDWORKS_SOON_SO_DROIDS_JOIN_EVERY_MOD_TEST | 16d | KEEP | His word 2026-11-24: not now, until a night's run files fewer tickets than a night fixes |
| RIMMANDRAKE_ADMIT_INHABITED_TO_PIPELINE_AFTER_FOUR_MODS_NEVER_SEEN_IT | 15d | KEEP | Waits on in-game acceptance of FlowWorks, Explosive Knockback, Gimme Some Slack, Pyrelands; no later event on the line records any of them as passed; `./pipe show` has three of them OFF and FlowWorks ON |
| RIMMANDRAKE_LAUNCH_FRONT_BACK_REDRAW_FIVE_CREATURES_HE_PICKED | 11d | KEEP | Its condition lifted (art hold off, unwait 2026-12-02). Conductor launches the one art run (a worker: not started here) |
| RIMMANDRAKE_RUN_LOSS_TRIAL_AFTER_RESET_HE_PICKED_WEDNESDAY | 9d | KEEP | Trial C is still not run (study 3dc5c162 names it "not run"). Conductor launches it when an account has room |
| RIMMANDRAKE_READ_FOUNTAIN_PROOF_THEN_BRING_HIM_THE_PICKS | 9d | KEEP | Read and looked at; his first reaction ("cartoonish") is recorded; the picks are not yet brought. Conductor brings the repainted previews as cards |
| RIMMANDRAKE_WRITE_SITTING_LANE_IF_SLACK_WALK_TRIAL_HOLDS | 8d | KEEP | No Slack 0.3.0 verdict found; `pipe off GimmeSomeSlack` stands. Next: his verdict, then the lane rule |
| RIMMANDRAKE_FOLD_OWED_RULE_TEXT_INTO_CLAUDE_AFTER_CRYSTALLIZE_LANDS | 7d | KEEP, narrowed | Only the warm-runs sentence is unfolded; the rest is in CLAUDE.md or has no host after 69b0035507. Next: Conductor adds it when doc work resumes |
| RIMMANDRAKE_WATCH_FIRST_REAL_ACCOUNT_SWITCH_WARM_RESUME_OFFLINE_ONLY | 7d | KEEP | No ledger event records a resume across a real switch. Next: read one live run's session id before and after the next switch |
| RIMMANDRAKE_LOOK_AT_LEVEL_BADGES_AND_ACCOUNT_GRAPHS_LIVE_THEN_TELL_HIM | 7d | KEEP | Both jobs closed; badge block gone. Left: the Conductor looks at the live pages and tells him |
| RIMMANDRAKE_LOOK_AT_EXTRA_LOOK_OVERVIEWS_FOURTEEN_SHEETS_UNSEEN | 7d | KEEP | A look that no program can do: the Conductor reads the 14 sheets and tells him |
| RIMMANDRAKE_ACT_ON_WORK_DESKTOP_AUDIT_OF_CONDUCTOR_FINDINGS | 7d | KEEP | (2) is this run; (3) CONDUCTOR_GOALS.md untouched since 2026-11-27; (5) no clock-time guard in rimflow |
| RIMMANDRAKE_COLLECT_BRITTLE_TOOL_BEHAVIOURS_FOR_ONE_CLEANUP | 6d | KEEP | Standing record; proposal written 2026-12-09; waits on his word to file three clean-ups; wait to 2026-12-16 |
| RIMMANDRAKE_SHOW_HIM_FANBACK_NORTH_REDRAW_AFTER_INSTALL | 6d | KEEP | Conductor shows one picture; revert sheet path in its text |
| RIMMANDRAKE_SHOW_HIM_LAST_FOUR_CAPPED_FACING_SETS_CANON_BESIDE | 6d | KEEP (his) | Pick sheet with canon beside; his act 2 on the pick |
| RIMMANDRAKE_OFFER_HIM_FLIGHT_SITTING_WHEN_SCENE_REPAIR_IS_GREEN | 6d | KEEP (his) | Repair landed f3a4b7943682; the sitting is his live flight test: offered, never imposed |
| RIMMANDRAKE_WEIGH_HEAD_JUDGE_REFUSED_SEVEN_SETS_FOR_POLISH | 6d | KEEP | Blocked on his pause of the head redraw (2026-12-02) |
| RIMMANDRAKE_STAGE_ALIEN_HEADS_LINEUP_IN_GAME_WHEN_INSTALLED | 6d | KEEP | Same pause; nothing installs yet |
| RIMMANDRAKE_MEASURE_FIRST_KIND_BUNDLES_FOR_CAPS | 6d | KEEP | `work_bundle.py samples` reads `[]` now: no readings to measure |
| RIMMANDRAKE_WORK_DOWN_NON_MOD_TICKETS_HE_SAID_LOTS | 6d | KEEP | Standing order; this sort is its pass; owed count 40 → 31 |
| RIMMANDRAKE_RETHINK_PUBLISH_CHECKS_TWO_MODELS_THEN_HIS_APPROVAL | 6d | KEEP | His card 2026-12-03: Codex only, then he decides; Conductor brings Codex's two pages; the 2026-12-07 livelock evidence is on the item |
| RIMMANDRAKE_SERVE_MURRIN_CATCH_SWAP_SHEET_FROM_SEAT_CLONE_FOR_HIS_KEEP_OR_REVERT | 6d | KEEP (his) | Keep or revert of kept art: his act 2 |
| RIMMANDRAKE_PUT_THREE_DECISIONS_ON_ONE_CARD_WHEN_HE_SAYS_READY | 6d | KEEP | When he says ready; counts must be measured again just before |
| RIMMANDRAKE_SHOW_MESSENGER_WINDOW_OWNER_BEFORE_FIRST_SESSION | 6d | KEEP | No later event on the line records the show |
| RIMMANDRAKE_CLEAR_RESTORE_UNITS_STOP_AND_THREE_STALE_ASKS | 5d | KEEP, narrowed | Stop cleared; one ask (droid waveforms) left to class NOT HIS |
| RIMMANDRAKE_LIFT_PAUSE_ON_ALL_PIPELINE_MODS_TOMORROW_MORNING | <1d | KEEP | A pause lift: run rm-detached-bench-rimmandrake-reread-readiness-lists… decides which mods read READY; wait to 23:30Z today |

The two WAITING lines (ALERT_HIM_WHEN_PIPELINE_REPAIRS_END_HE_ASKED, BUILD_CONDUCTOR_REBUILD_STEPS_THREE_TO_SEVEN) are kept: each
has a program or a successor item that closes it. The 21 lines under "yours by a wait" were read and kept; each already names who
acts next and when (lines past their date: SEAT_BENCH_RENAME step 3 is held by his word of 2026-11-03; the others wait on a hold lift).

## List for the user (lines that need his look, pick, word or one of his six acts)

1. Kept art (act 2): four diagonal front/back sheets; Tarnn, Hesuun and Oovanam facings; last four capped facing sets; Murrin catch swap.
2. A live flight sitting (act 1) for the joint flyer test, when he is ready.
3. Rule-file length ceiling: three counts to put before him.
4. His word: Crystallize edits finished; Slack 0.3.0 verdict; clean-up proposal of the brittle tools; the publish-checks second report.
5. Holds only he or the Conductor lifts: Contagion, FeverWood, Pyrelands pause, species-head pause.

## What goes stale, and what could close it

- The class that goes stale most: a line "owed after X" whose X is an event (a reset, a run that ended, a walk) that happens with no mark on the line; 9 of 40 had already been done by a commit or his answer and nobody closed them.
- A program could close it: give every owed line a machine-readable done-when at filing (item closed, `path-has`, a ledger event), which `rm-list-effect.timer` evaluates as it does for `repairs_told.py`.
- A second program: a daily pass that names each owed line's predecessor item and flags the line when that item is closed.
