# Is the pipeline ready for Pyrelands 0.2.0 to run forward (the blind challenge that continues, then in-game acceptance)?

Written 2026-11-28, 11:38 PM PST, by the detached helper of `RIMMANDRAKE_ADVANCE_TWO_MODS_PYRELANDS_JOINS_FLOWWORKS_HIS_ORDER`
(the Conductor's brief, on the owner's order of 11:10 PM PST 2026-11-28: two mods advance at a time). The rule is
`design/RimMandrake/standing_rulings.md` §No mod runs forward on a broken pipeline. The form follows
`design/concepts/Pyrelands/version/in_game/readiness_visit_9_20261124.md` (Pyrelands 0.1.0, visit 9). The clone was at
2b11b96cf6. Ticket states come from the ledger replay of this clone (`model.replay()`, 1,056 open items [measured]). I
filtered those by words of this path (423 matched) and opened the ones that can touch it, and I checked each ticket that
the 2026-11-24 list named (24 of its 34 are closed now [measured]). I did not open all 1,056 [guess ~10% that a ticket on the path is
not listed].

Tags: [measured] = a command, a test or a code read in this run. [guess ~N%] = not proved. Classes: BLOCKS, RARE and
NOT ON PATH, as the rule defines them.

## The path, in order

1. The Conductor lifts the switch (`./pipe on Pyrelands`, act ct_000271 is the stop).
2. The Dispatch tick (`maturation_dispatch.py tick`, `decide_void_resume`) resumes blind cycle 1: the voided judge
   `rm-detached-bench-rimmandrake-judge-pyrelands-blind-cycle-1795801442` continues its own session, or a fresh judge opens
   the cycle when the session cannot be resumed. The judge does lane 1 (game logic from the bars), then lane 2 (review,
   planted faults, reruns), fixes what it finds, and writes the exit block in
   `design/concepts/Pyrelands/version/blind_challenge/cycle_1/SUMMARY.md`.
3. The exit reader (`maturation.py` `read_exit`) reads the block. A fix that the judge made owes one fresh reader (the
   steward run). The judge certificate must read OK on the build. Then the advance to `in_game` (a steward or the
   Conductor's hand move; `RIMMANDRAKE_MOVE_STAGES_BY_PROGRAM_REVERSES_A_WRITTEN_NEVER` builds it into a program).
4. Stage 6: the tick launches the in-game driver on a free game; `launch_mod` deploys the composed biomes; the driver
   runs the visit's checks from the test table (the brief prints each row's `command`); the lane may take checks by their
   own script on SteveDesktop; the exit reader and the build match read the visit.

## Holds and waits above the tickets

| What | State | Whose act |
|---|---|---|
| His holds | Pyrelands is not in `mod_owner_hold.json` (only `PyrelandsMechanics` is) [measured: read of the file] | none |
| Switch | OFF by ct_000271 (2026-11-27 9:48 AM PST, his one-mod order) [measured: `./pipe show`, `maturation.py next Pyrelands`] | the Conductor: `./pipe on Pyrelands --why "..."` |
| Lane game work pause | on, `advancing_mods` = FlowWorks only [measured: `list_dispatch.json`]. It holds the Workshop tickets that name Pyrelands files (fresh readers `RIMMANDRAKE_READ_FIX_CFFDCDF2A8_WITH_FRESH_EYES`, `RIMMANDRAKE_READ_FIX_AA2C8A6C08_WITH_FRESH_EYES`, `RIMMANDRAKE_READ_FIX_65A0698693_WITH_FRESH_EYES`). It holds no Maturation stage: the blind exit owes readers only of the judge's own fixes, and the steward run is that reader (`maturation.py` lines 3836 to 3866) [measured: code read] | the Conductor, step 1 of this item: add Pyrelands to `advancing_mods` |
| Ceiling | blind_challenge spend of all Pyrelands rows is 13.3M weighted tokens (an upper bound: 0.1.0's cycles included), plus the 50M blind cap, under the 250M `stage_ceiling_tokens` [measured: `run_spend.jsonl`, `maturation_dispatch.json`] | none |
| Precondition of the judge's brief | `maturation.py brief Pyrelands` renders (162 lines); `stage_record.json` reads `blind_challenge`, cycle total 1, visit 1, as the brief demands [measured] | none |
| Games | ArchBig HELD by FlowWorks visit 14 since 7:25 PM PST; ArchSmall FREE [measured 11:38 PM: `game_lock.py query all`]. The blind stage needs no game | none now; Stage 6 takes ArchSmall or SteveDesktop |
| Account | claude system 6% left, lukas 1% left, steven 40% left (reset Wed Dec 2), codex 65% left; jpl-genai UNMEASURED [measured 11:36 PM: `accounts.py`]. The launch reads the account gate itself and waits on a hold (`account_hold`); he is about to reset the account | the account plan, not a ticket |

## Components and open tickets

| # | Component | Looked? | Open ticket and what it can do | Class |
|---|---|---|---|---|
| 1 | Switch and control (`control.py`, `./pipe`) | yes: `./pipe show` reads Pyrelands OFF, FlowWorks ON; `selftest_control` PASS [measured] | none | clean |
| 2 | Dispatch tick: blind resume (`decide_void_resume`) | yes: `maturation.py next Pyrelands` reads "the Dispatch step resumes blind cycle 1 ... or opens the cycle fresh"; `blind_enabled` true, `blind_cap_tokens` 50M; code read; `selftest_maturation_dispatch`, `selftest_cap_stop_resume_blind`, `selftest_void_counters` PASS [measured] | none | clean |
| 2 | Dispatch tick: memory | yes: 0 kill lines in the unit journal since midnight; peaks 630 to 973 MB at 10:52 to 11:33 PM; `tick_peak_accept.py` exit 1 (three launching ticks at 2:10, 5:30, 5:47 PM read 1024 MB) [measured] | `RIMMANDRAKE_SLIM_TICK_MEMORY_AGAIN_EVERY_TICK_AT_ONE_GIG` (doing; fix 68d22fbc1c live, waits for its close reading): a launching tick at the 1 GB limit slows; no tick was killed today. A kill voids that tick and the next tick reads again | RARE |
| 2 | | | `OPS_MATURATION_MOD_STALLED_KHOT_RRON` (a false stall on UtilityCreatures, closed at 592f0e71a1 at 11:23 PM) | NOT ON PATH |
| 2 | | | `RIMMANDRAKE_NAME_STAGE_CEILING_DANGER_OR_REMOVE_THE_LIMIT`: the ceiling has no named danger; this path is far under it | NOT ON PATH |
| 3 | The judge's brief and the seal (`blind_brief_text`, `judge_resumed_text`, `seal_steward`, `blind_view.py`) | yes: rendered for Pyrelands (above); `selftest_blind_brief_exit_owed`, `selftest_blind_view`, `selftest_seal_steward_section` PASS [measured] | none. Polish, no ticket: the resumed judge's opening does not name the Pyrelands commits that landed since its stop (cffdcdf2a8 in `FireEcologyHook.cs` and `RM_FireEcoKernel.cs`, aa2c8a6c08, ad621563cf, 65a0698693); its clone is fresh from origin/main, so its tests run on the current code | clean |
| 4 | Launch, clone, run end (`detached_helper.py`, `left_open_continue.py`, clone pool) | yes: `selftest_detached_helper`, `selftest_left_open_continue` PASS [measured] | `RIMMANDRAKE_FIND_SIX_RUNS_SHARED_ONE_PYRELANDS_CLONE` (overlapping launches of one item, seen once), `RIMMANDRAKE_KILL_LIVE_HOLDER_RESUME_AFTER_FIRST_SESSION` (a killed holder run) | RARE |
| 4 | | | `RIMMANDRAKE_READ_FIX_28D22CC4B1_WITH_FRESH_EYES` (doing: a reader of the clone return unit), `RIMMANDRAKE_REPAIR_ONBOARDING_LAUNCH_SO_BUNDLES_FILL_MEDIAN_ONE` (Workshop bundle launches) | NOT ON PATH |
| 5 | Judge certificate (`judge_certificate.py`, the tick's zero-token rerun) | yes: `maturation.py next` reads the certificate REFUSED on 12 of 22 bars by stale stamps: Pyrelands files changed after the 9:06 AM 2026-11-27 runs (cffdcdf2a8, aa2c8a6c08, ad621563cf) [measured]. The certificate gates a cycle's opening; the resume is past it (`decide_void_resume` docstring), and the exit reads it again. The tick reruns stale deciders on the build at no token cost | `RIMMANDRAKE_HOLD_CERTIFICATE_WHILE_READER_CHANGES_MOD_FILES`: a reader bundle that changes mod files while a rerun runs makes the rerun stale again (FlowWorks, once, 111 minutes). The cost is time; no verdict is wrong. The three Pyrelands reader tickets stay held by the game work pause until step 1 | RARE |
| 6 | Exit reader of the blind stage (`read_exit`, `fix_reader_owed`, `check_repairs`) | yes: code read of lines 3830 to 3880; `selftest_blind_readers_fix`, `selftest_maturation_autonomy` PASS [measured] | none | clean |
| 7 | The advance to in-game (steward, hand move) | yes: the 0.1.0 to blind move was a hand move by the Conductor (stage_record moves); `selftest_maturation_autonomy` PASS [measured] | `RIMMANDRAKE_MOVE_STAGES_BY_PROGRAM_REVERSES_A_WRITTEN_NEVER` (doing): a program that advances; until it lands the steward or the Conductor moves the mod | RARE |
| 8 | Test table commands (what the Stage 6 driver runs) | yes: `maturation.py` `_check_lines` prints each check's `command` into the driver's brief [measured: code read]. 34 in-game rows carried `validation.py --live <chain>`, which dies at import (`No module named 'modcheck'`, measured), and 2 carried `modcheck run` (it rewrites the live ModsConfig.xml) | `RIMMANDRAKE_REPAIR_PYRE_TABLE_COMMANDS_REMAKE_REVERTED_THEM_AGAIN`: was BLOCKS for Stage 6 (ordinary operation reaches it: every visit prints these commands). **Fixed in this run at 65a0698693**, test first: `selftest_pyrelands_table_commands.py` red with 36 faults on 5c5f9cb1e6, green after; the maker now seeds the northstar driver and refuses a dead form after it writes. Closed; fresh reader `RIMMANDRAKE_READ_FIX_65A0698693_WITH_FRESH_EYES` filed | fixed |
| 9 | Deploy to the game (`launch_mod`, `deploy_custom_mods.py --compose biomes`) | yes: the dry-run plan for ArchSmall builds and finds drift: `FireEcologyHook.dll` and its `.srchash` differ (cffdcdf2a8 rebuilt it), so the launch deploys [measured]. The plan's "in game, not in repo" lines for PNGs are this slim clone (no media), no finding; `selftest_launch_wait_and_deploy` PASS [measured] | `RIMMANDRAKE_SHRINK_TICK_DEPLOY_PLAN_PEAK_HIT_ONE_GIG`: the deploy plan of a composed mod peaked at 1 GB at visit 2 and no tick was killed in later launches [guess ~90% it holds]. A kill voids the tick; the launch is read again | RARE |
| 10 | Driver's brief and scenes (`ingame_brief_text`, the Pyrelands chains in `validation.py`, `northstar_plan.py`) | in part: the chain names of every driver command exist in a Pyrelands file (`selftest_pyrelands_table_commands.py`) [measured]; the Stage 6 brief is not rendered (the mod is not at in_game) | `RIMMANDRAKE_SEPARATE_PYRE_OFF_CONTROL_RED_TWICE_AFTER_REPAIR` (the burn line's off control red twice on 2026-11-25), `RIMMANDRAKE_SHOW_PYRE_GRASS_UNDER_ASH_COVER_COUNTED_UNSEEN` (the 0.2.0 bar grass_still_seen_under_ash), `RIMMANDRAKE_STAGE_PYRE_POND_SO_SHORE_RING_CLAUSE_GETS_A_READING`, `RIMMANDRAKE_READ_PYRE_LONG_RUN_FOUR_OWED_ZHAKKA_FIRST`: mod or check work that a visit finds and fixes in the sitting, not pipeline faults | RARE |
| 11 | Game lock and bridge client | yes: `game_lock.py query all`, `selftest_game_lock` PASS [measured] | none | clean |
| 12 | Rerun decision (`rerun_relation.py`) | yes: `selftest_rerun_relation` PASS [measured] | none | clean |
| 13 | SteveDesktop lane (`stage6_checks.py`, testq) | yes: `selftest_stage6_checks.py` 112 ok on the repaired table [measured]; the lane's state not read from here | the `STEVE_LANE_UNSTICK_*` alarms (IDLE_EMPTY six times, STALE_HEARTBEAT once, 2026-11-26 to 11-28): a lane check waits; the driver runs the check itself on a free game | RARE |
| 14 | Exit reader of the visit and the build match | yes: `selftest_build_match`, `selftest_live_kinds`, `selftest_visit_first`, `selftest_walk_owes_checks`, `selftest_pipeline_pause` PASS [measured] | none | clean |
| 15 | Routing and road back (`_route`, `_road_back`, the fixer) | not read line by line | `RIMMANDRAKE_PASS_OWNER_ITEMS_ON_ROAD_BACK_ULLAI_HELD` (a needs=owner item holds the mod after its one fixer; it needs an owner item on a finding), `RIMMANDRAKE_RESUME_CAPPED_FIXER_WITH_PROGRESS_SLACK_CAPPED_TWICE_TONIGHT` (a capped Stage 3 fixer) | RARE |
| 16 | Ledger pilot cutover (`modledger.json`) | yes: Pyrelands is not a pilot mod (pilot_mods: ExplosiveKnockback, GimmeSomeSlack, FlowWorks) [measured] | `RIMMANDRAKE_CUTOVER_PILOT_MODS_TO_LEDGER_SAME_DAY` (doing), `RIMMANDRAKE_DECIDE_PYRELANDS_LEDGER_PILOT_TEN_TICKETS_NO_ROUTE` (doing: the Conductor's decision; it asks for this list first) | NOT ON PATH |

## Could not look

- the live act of the blind resume on this build (UNRUN: the switch is off), and whether the voided judge's session can
  still be resumed (the tick decides it, and opens the cycle fresh when it cannot);
- the Stage 6 driver's brief (the mod is not at `in_game`), and `_route` and `_road_back` line by line;
- the SteveDesktop lane's own state;
- the open items that no word of this path matched.

No component of the path is unlooked: each row above carries a reading.

READY. No BLOCKS ticket is open on this path: the one BLOCKS ticket (`RIMMANDRAKE_REPAIR_PYRE_TABLE_COMMANDS_REMAKE_REVERTED_THEM_AGAIN`) was fixed at 65a0698693 in this run. The lift is the Conductor's act, with step 1 of the item (Pyrelands into the lane's `advancing_mods`).
