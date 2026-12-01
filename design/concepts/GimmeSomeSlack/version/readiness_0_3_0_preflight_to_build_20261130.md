READY. No BLOCKS ticket is open on the path of Gimme Some Slack 0.3.0 from Preflight through the Offline build and the blind challenge to the first in-game visit. The lift is the Conductor's act: `./pipe on GimmeSomeSlack --why "readiness design/concepts/GimmeSomeSlack/version/readiness_0_3_0_preflight_to_build_20261130.md READY"` (lifts act ct_000393).

# Is the pipeline ready for Gimme Some Slack 0.3.0 to run forward (Preflight, Offline build, blind challenge, first in-game visit)?

Written 2026-11-30, 10:30 PM PST, by the detached helper of `RIMMANDRAKE_WRITE_SLACK_READINESS_LIST_BEFORE_ZERO_THREE_BUILDS`
(the Conductor's brief of 10:13 PM PST, on the owner's order of 9:53 PM PST: open 0.3.0 now). The rule is
`design/RimMandrake/standing_rulings.md` §No mod runs forward on a broken pipeline. The form follows
`design/concepts/Pyrelands/version/in_game/readiness_0_2_0_blind_to_in_game_20261128.md`. This page replaces the list of
2026-11-19 (`D:\ClaudeWork\rimmandrake\conductor\pipeline_ready_for_gimmesomeslack_20261119.md`, NOT READY, for 0.1.0
visit 2): every component that it named as BLOCKS has a fix on main (8af7715c2c, c5e3cae1fa, c7e2273f53, 4844a03c0d,
aea6ee2885, eb8ba3dda6, 8b055e3018, 50a28ed7f0, a129c569f5), and the nightly of 2026-11-30 holds none of them.

The clone was at ea188e6059e (level with origin/main when it was fetched; `git fetch` later showed only ledger commits).
Ticket states come from the ledger replay of this clone (`model.replay()`: 1,091 open items [measured]). I filtered the
open items by the words of the path in their id (113 matched) and then in their id or title (53 more), and I opened the
ones that can touch the path (10 opened with `cli.py show`). I did not open all 1,091 [guess ~10% that a ticket on the
path is not listed].

Tags: [measured] = a command, a test or a code read in this run. [guess ~N%] = not proved. Classes: BLOCKS, RARE and
NOT ON PATH, as the rule defines them.

## The path, in order

1. Now: the Preflight run (`rm-detached-bench-rimmandrake-steward-gimmesomeslack-prefl-1796105320`, item
   `RIMMANDRAKE_STEWARD_GIMMESOMESLACK_PREFLIGHT_STAGE_RUN_THREE`) is live and allowed to finish. It runs the mod's
   Preflight program (`version/preflight_throwaway.py`), writes `version/preflight.json` for 0.3.0 and advances with
   `maturation.py advance GimmeSomeSlack --to offline_build`.
2. Stage 3, Offline build: the Dispatch tick (`maturation_dispatch.py`, `decide`) launches the capped builder (cap 37.5M
   weighted tokens, stage ceiling 250M) for the bars that have no check. The builder writes the three scenes and the four
   offline deciders that Preflight names, the work items of `VERSION.json` (`work_no_bar`), and the battery art through
   `art install`. C# builds through `winbuild.py` on Windows. The certificate (`maturation.py certificate`) and its
   zero-token rerun decide the exit. The exit is a Conductor step: `maturation.py advance GimmeSomeSlack --to blind_challenge`.
3. Stages 4 and 5, the blind challenge: one round on the new and changed checks only (§Each mod version gets one blind
   round). The judge brief, the exit reader and the fresh reader of each judge fix.
4. Stage 6, in-game acceptance: the tick launches the driver on a free game (ArchBig or ArchSmall; SteveDesktop through
   its lane), `launch_mod` deploys GimmeSomeSlack and the bridge companion, the driver runs the test table's commands, the
   exit reader and the build match read the visit. The mod's small list is `version/small_list.json`.

## Holds and waits above the tickets

| What | State | Whose act |
|---|---|---|
| His holds | GimmeSomeSlack is not in `mod_owner_hold.json` (the held list holds the six biome mods and `PyrelandsMechanics`) [measured: read of `holds`] | none |
| Switch | OFF by ct_000393 (2026-11-30 10:12 PM PST) until this list exists [measured: `./pipe why GimmeSomeSlack`]. The live Preflight run is untouched by it | the Conductor: `./pipe on GimmeSomeSlack --why "..."` with this page's path; item `RIMMANDRAKE_LIFT_SLACK_SWITCH_WHEN_READINESS_LIST_READS_READY` |
| Advancing list | GimmeSomeSlack is in `advancing` of `maturation_dispatch.json`, with Pyrelands, ExplosiveKnockback, FlowWorks, Graffiti and Contagion; the owner holds Graffiti and Contagion, so the pipeline runs none of them [measured: file read]. How many mods run at one time is the Conductor's rule, not a ticket | the Conductor |
| Lane game work pause and code review pause | both on [measured: `list_dispatch.json`]. They hold Workshop tickets, not Maturation stages. The two fresh-reader tickets of the cord fix (below) wait under the code review pause until the reset on 2026-12-02 | none for this path |
| Ceiling | 0.3.0 has no spend row yet (`stage_record.json` `spend: []`) [measured]; builder cap 37.5M, stage ceiling 250M, blind cap 50M, in-game cap 75M [measured: `maturation_dispatch.json`] | none |
| Games | ArchBig FREE, ArchSmall FREE [measured: `game_lock.py query all`]. No visit is near: Stage 6 comes after Stages 3, 4 and 5 | none now |
| Account | not read in this run (the launch reads the account gate itself and waits on a hold) | the account plan |

## Components and open tickets

| # | Component | Looked? | Open ticket and what it can do | Class |
|---|---|---|---|---|
| 1 | Switch and control (`control.py`, `./pipe`) | yes: `./pipe why GimmeSomeSlack` reads OFF by ct_000393, the ledger reads `ALL ON` rev 396; `selftest_control` PASS [measured] | none | clean |
| 2 | Preflight program and its move (`preflight_throwaway.py`, `maturation.py gate --to offline_build`) | yes: `gate --to offline_build` refuses one clause only, `preflight_record` ("version/preflight.json: for version 0.2.0"), and says it would pass once a Preflight run for 0.3.0 writes the file [measured]. `maturation.py next` reads `steward_confirms` refused on a verdict of 3 refusals that all return to Stage 3 (three new scenes unbuilt, four new offline deciders not run, a stale T_GATE row) [measured]. The live steward's own notes say it repaired two faults of the Preflight program in its run: a `KeyError runs_today` crash on `T_CORD_ENTERS_HOLE_OFFLINE`, and `inventory_evidence_exists` refusing real refs (commit shas, `path (symbol)`), each red on a plant and green on the real input [read from the item's PROGRESS note] | none filed: the live run is the fixer and has not landed its repairs at my read. That landing is the one thing here that I could not look at (its clone). If it ends without landing them, `preflight_record` never reads 0.3.0 and the mod stays at Preflight: the tick reads that as a stuck stage, and the steward's `LEFT OPEN:` note would say it | clean, with the landing named under "Could not look" |
| 3 | The ledger of the mod (`ledger/`, `modledger.py`, `ledger_stage_move`) | yes, see known point 1 below: the ledger's stage row reads `passed` and the record reads `preflight`; `modledger.py lint --mod GimmeSomeSlack` reads 0 findings; `selftest_stage_move_ledger`, `selftest_modledger`, `selftest_modledger_version_bars`, `selftest_modledger_reduce_late_version` PASS [measured] | `RIMMANDRAKE_TRACE_REMINE_NEAR_TWIN_WRITTEN_WITHOUT_ITS_REASON` (a re-mine of 2026-11-19 wrote a near-twin finding): a wording fault of one ledger line, no stage reads it | NOT ON PATH |
| 4 | Dispatch tick: the Stage 3 launch (`decide`, `ceiling_gate`, `autonomy_book`, the progress test) | yes: `maturation.py brief GimmeSomeSlack` renders the Stage 3 brief (76 lines) and the test table reads (268 rows), so the tick's `ids is None` stop does not apply [measured]; `selftest_maturation_dispatch`, `selftest_maturation_autonomy`, `selftest_cap_stop_resume_blind`, `selftest_void_counters` PASS [measured] | `RIMMANDRAKE_RESUME_CAPPED_FIXER_WITH_PROGRESS_SLACK_CAPPED_TWICE_TONIGHT`: a Stage 3 builder cap stop is read as an end. It happened twice to this mod on 2026-11-23 with a cap of about 3.75M; the cap is 37.5M now and the tick has a progress test for a stopped builder, so a stop needs a job ten times the old one. The cost of a stop is one triage run; no verdict is wrong and no trial is lost | RARE |
| 4 | | | `RIMMANDRAKE_SLIM_TICK_MEMORY_AGAIN_EVERY_TICK_AT_ONE_GIG` (doing: a launching tick at its 1 GB limit slows; a kill voids that tick and the next tick reads again), `RIMMANDRAKE_MOVE_CAPS_AND_LIMITS_INTO_STORE_SECOND_GROUP` (doing: the stage ceiling and caps move into the control store; a half move could read a cap wrong, `selftest_maturation_dispatch` PASS on main now) | RARE |
| 5 | Detached launch, clone, run end (`detached_helper.py`, `left_open_continue.py`) | yes: `selftest_detached_helper`, `selftest_left_open_continue` PASS [measured] | `RIMMANDRAKE_STOP_LANE_SECOND_RUN_ON_ITEM_LIVE_ON_OTHER_HOST` (doing, seen once 2026-11-30: the ticket lane on SteveDesktop started a second run on an item that had a live run on Archmagi; 6 minutes of duplicate work), `RIMMANDRAKE_KILL_LIVE_HOLDER_RESUME_AFTER_FIRST_SESSION` (doing: a killed holder run). The Stage 3 builder is launched by the tick, not by the lane, so the first does not reach it; it can reach a Workshop ticket on a GimmeSomeSlack file [guess ~75%] | RARE |
| 5 | | | `RIMMANDRAKE_REPAIR_ONBOARDING_LAUNCH_SO_BUNDLES_FILL_MEDIAN_ONE`, `RIMMANDRAKE_BUILD_ONE_LANDING_COMMAND_215_FORM_REFUSALS`, `RIMMANDRAKE_FILE_NEW_MACHINERY_REVIEW_*` (22 blind-review tickets of other machinery): Workshop bundles and reviews, no stage | NOT ON PATH |
| 6 | The build: C# and Windows (`winbuild.py`, the shared sources `_Shared/StylePicker`, `SettingsKit`, `SlackGeometry`, `HarmonyResilience`) | in part: `winbuild.py GimmeSomeSlack --dry-run` stages `RimMandrake_GimmeSomeSlack.csproj` and its four shared folders to `D:\ClaudeWork\rimmandrake\build\GimmeSomeSlack` [measured]. The brief forbids a build, so no compile ran. `selftest_gimmesomeslack.py` and `selftest_gss_statics_census.py` PASS [measured] | none | clean, build UNRUN |
| 7 | The certificate and the exit of Stage 3 (`certificate`, `cert_rerun_decide`, `red-seen`) | yes: `maturation.py certificate GimmeSomeSlack` (read-only) refuses 40 of 41 bars of the build: stale or unstamped deciders on the new build, and `cord_enters_pipe_device_at_corner` has a deciding test (`T_CORE`) with no red proof of its current file [measured]. The tick reruns stale deciders on the new build at no token cost, and `red-seen` records the plant. `T_GATE`, `T_CORD_ENTERS_HOLE_OFFLINE`, `T_CORD_ENTRY_CENSUS`, `T_FALLEN_CURVE_OFFLINE` and `T_LAUNCH_WARNING_OFFLINE` read green [measured]. This is the mod's own Stage 3 work (`VERSION.json` `caveats` names the red-seen), not a pipeline fault | none | clean |
| 8 | Blind challenge: judge brief, seal, exit reader, fresh reader of a judge fix (`blind_brief_text`, `read_exit`, `fix_reader_owed`) | in part: `selftest_blind_brief_exit_owed`, `selftest_blind_readers_fix`, `selftest_cap_stop_resume_blind` PASS [measured]. The judge brief of 0.3.0 is not rendered (the mod is at Preflight) | none | clean |
| 9 | Road back and routing (`_route`, `_road_back`, the fixer) | not read line by line | `RIMMANDRAKE_PASS_OWNER_ITEMS_ON_ROAD_BACK_ULLAI_HELD` (a needs=owner item holds the mod after its one fixer; the 0.3.0 battery art pass may name a picture of his kept set, which is his act), `RIMMANDRAKE_ENACT_INVENTION_WHEN_BARS_CONFLICT_GRADIENT_TOO_EASY` (a builder that oscillates between conflicting bars) | RARE |
| 10 | Deploy to the game (`launch_mod`, `deploy_custom_mods.py`, `game-repair`) | yes: the dry-run plan for ArchSmall reads "Everything in sync" for GimmeSomeSlack (401 files, 163 held) [measured]; `selftest_launch_wait_and_deploy` PASS [measured]. The deploy of the Stage 3 build comes at Stage 6 | none | clean |
| 11 | The bridge companion (`companion_current`, `bridgetools/build.py`, the tool census) | yes: `companion_current` reads ArchSmall FRESH (source hash 61f5912d813d) and ArchBig STALE (f335b66a580f vs the job's 61f5912d813d) [measured]. A visit on ArchBig refuses until `build.py --gm --apply --instance` runs, and the tick's `_companion_cmd` runs it; a visit on ArchSmall needs nothing. `selftest_batch_reads` PASS [measured] | none | clean |
| 12 | Game lock and the driver of the visit | yes: `game_lock.py query all` and `selftest_game_lock` PASS [measured] | none | clean |
| 13 | Stage 6: the test table's commands, the exit reader, the build match | yes: `selftest_build_match`, `selftest_live_kinds`, `selftest_visit_first`, `selftest_walk_owes_checks`, `selftest_pipeline_pause` PASS [measured]. The rows of this mod that name the bar `walk_scavenger_base` are `live_minimal`, `support_only` rows (for example `P_S7_save_load_styles`, command `proof_all.py --live`); none is a full-list week of play [measured: `test_table.json`] | none | clean |
| 14 | `rerun_relation.py` (only the checks that a change touches run again) | yes: `selftest_rerun_relation` PASS [measured] | none | clean |
| 15 | SteveDesktop lane (`stage6_checks.py`, testq) | the lane's state is not read from here | the `STEVE_LANE_UNSTICK_*` alarms (a lane check waits; the driver runs the check itself on a free game). `RIMMANDRAKE_STOP_LANE_SECOND_RUN_ON_ITEM_LIVE_ON_OTHER_HOST` is in row 5 | RARE |
| 16 | Fresh readers of the cord fix (`RIMMANDRAKE_READ_FIX_AC9D96BF60_WITH_FRESH_EYES`, `RIMMANDRAKE_READ_FIX_B1C4092B41_WITH_FRESH_EYES`: GimmeSomeSlack C# files that 0.3.0 will change again) | yes: both are `proposed`, held by the code review pause until 2026-12-02 12:00 PM PST [measured: `list_dispatch.json`]. No stage exit reads them: the exits owe a reader only of a judge's own fix. A Stage 3 change to the same files owes its own reader in its own run | none | RARE |
| 17 | Mixed-mod item `RIMMANDRAKE_DECLARE_CORD_ENTRY_SLACK_NAMES_NO_FLOWWORKS_DEVICE` (doing; the cord-entry fix is inside 0.3.0's bar `cord_enters_pipe_device_at_corner`) | read: it is the mod's work and the first use of the mixed-mod rule; it is not a pipeline fault | none | NOT ON PATH |
| 18 | Ledger pilot (`modledger.json` `pilot_mods`: ExplosiveKnockback, GimmeSomeSlack, FlowWorks) | yes: GimmeSomeSlack is a pilot mod; `modledger.py lint` reads 0 findings [measured]. `RIMMANDRAKE_CUTOVER_PILOT_MODS_TO_LEDGER_SAME_DAY` is not among the tickets that matched the path | none | clean |

## The three known points

1. **The mod ledger's check reads 6 of 7.** [measured] The ledger view (`ledger/views/state.json`, rebuilt by
   `modledger.py views --mod GimmeSomeSlack`; the rebuild changes no tracked file) reads "version 0.3.0 · stage passed",
   and the stage record reads `preflight`. The cause: `next-version` appended `version.open 0.3.0` to the ledger
   (2026-12-01 06:06:45Z) but no `stage.accepted` for the move into Preflight; the ledger's last `stage.accepted` is
   `his_walk -> passed` of 0.2.0. `ledger_stage_move` (`maturation.py` line 1350) appends one `stage.accepted` with
   `from` set to the record's current stage at each `advance`, so the first move after Preflight (`preflight ->
   offline_build`) writes the row and the two agree again. The same happened at 0.2.0 and the mod went on to pass.
   `selftest_stage_move_ledger` PASS. No program that decides a launch or an exit reads the ledger's stage row [guess
   ~85%: not every reader of `modledger.state` was traced]. **RARE, not BLOCKS.** The repair is the first advance.
2. **The nightly selftest had 8 reds on 2026-11-30** (incident `testing-20261130121148`; the 8 `NIGHTLY_RED` alarms are
   that one incident). Each item is `done` in the ledger with a published fix. I ran the 8 selftests on this clone at
   ea188e6059e: 7 PASS, 1 CRASH, 0 FAIL [measured].

   | Item | Selftest | On this path? | Fix | Reading now |
   |---|---|---|---|---|
   | `SELFTEST_FIX_GSS_STATICS_CENSUS_BMSN` | `GimmeSomeSlack/selftest_gss_statics_census.py` | yes: it reads the static fields of the mod's C# (Stage 3 builds new C# and a new static would turn it red; a hook `CordBuilder.DrawTrace` was unlisted) | 31bd03bce5 | PASS |
   | `SELFTEST_FIX_BATCH_READS_KKOK` | `FlowWorks/northstar/selftest_batch_reads.py` | yes, the companion: it counts the `[Tool(...)]` declarations of the bridge companion that the in-game visit builds | 9d404ea10b | PASS |
   | `SELFTEST_FIX_STATION_PORT_LIVE_CONNECTS_UOAZ` | `FlowWorks/northstar/selftest_station_port_live_connects.py` | no: FlowWorks station port (the test fake lacked `jawa/mod_settings_fields`) | f942cc2c26 | PASS |
   | `SELFTEST_FIX_SCENARIOS_MAP_JJBZ` | `FlowWorks/northstar/selftest_scenarios_map.py` | no: the same cause in the mock bridge (it is the shared mock that scene tests of any mod use [guess ~60%]) | 91318e5bc5 | PASS |
   | `SELFTEST_FIX_WALK_MAP_GIUV` | `FlowWorks/northstar/selftest_walk_map.py` | no: the walk map of FlowWorks; the walk comes after Stage 6 | e5efdbdf3d | PASS |
   | `SELFTEST_FIX_EXPLOSIVEKNOCKBACK_PROOFGATE_NTQJ` | `selftest_explosiveknockback_proofgate` | no: another mod's proof gate | e51741d598 | PASS |
   | `SELFTEST_FIX_PYRELANDS_ROUND6_PARTS_MYGF` | `Pyrelands/selftest_pyrelands_round6_parts.py` | no: another mod | e1d7f30232 | PASS |
   | `SELFTEST_FIX_SPIKE_FLOAT32_PARITY_WRFS` | `FlowWorks/Tools/selftest_spike_float32_parity.py` | no: FlowWorks art tool | 6ec60e0844 | CRASH here: `FileNotFoundError` on `RM_Spikes_a.png`. This clone is slim (no media), so this is no finding; the item closed on its own run at 6ec60e0844 (ALL OK, 11 ok). COULD NOT LOOK on a full clone |

   Two of the 8 lie on the path and both are green on main. The incident waits for the next nightly to clear
   [measured: Operations note of 2026-12-01 03:33Z]. **No BLOCKS.**
3. **`RIMMANDRAKE_APPLY_LONG_PLAY_CUTS_GRAFFITI_AND_SLACK_LOCKED` names the bar `walk_scavenger_base`.** [measured] The
   bar is a locked leaf of 0.3.0 (`locked_bars.json`, `tree.json` line 672), `leaf_kind` walk, tier `live_full`, and its
   words ask for a week of full-list play with a raid. `check_long_play_bars.py` reads FAIL 3 of 30 (the ticket's
   acceptance asks for 2 of 30, Graffiti's two bars and this one). The ticket is `ready`, parked with a dated wait until
   2026-12-13, and its last run did not apply the cut: an edit of `tree.json` voids the Cold Reader exam on both mods and
   moves the coverage signature. Does the bar reach the path? No program reads `check_long_play_bars.py` (a grep of
   `src` and `design/specs` finds only the script itself and the ticket) [measured]. The test table decides the bar with
   `live_minimal` support rows, and the bar is a walk leaf, so its verdict is his walk (Stage 8), after the first visit.
   The one way it reaches the path: a Stage 3 builder or a blind judge reads "about a week, full list, raid" and builds a
   long scene, against §Season-long play is play testing and the raid pause. **RARE.** The Conductor's decision named in
   `RIMMANDRAKE_LIFT_SLACK_SWITCH_WHEN_READINESS_LIST_READS_READY` (cut it while 0.3.0 is at Preflight) is open: if the cut
   is applied now, Stage 3's brief reads the new words, and the Cold Reader exam of the mod needs a retake. I did not
   edit `tree.json`: that is the Conductor's decision, and the edit has the cost that the ticket measured.

## Could not look

- the landing of the live steward run's repairs to the Preflight program (its clone; the run is in flight): until they land
  on main, `preflight_record` keeps refusing the move;
- a compile of the mod (`winbuild.py` ran with `--dry-run` only; the brief forbids a build);
- the judge brief of Stage 4 and the driver brief of Stage 6 for 0.3.0 (the mod is not at those stages);
- `_route` and `_road_back` line by line, and the SteveDesktop lane's state;
- the account level (the launch reads the account gate itself);
- `selftest_spike_float32_parity` on a full clone (this clone has no media);
- the open items that no word of this path matched.

No component of the path is without a reading: each row above carries one, and rows 2, 6, 8, 9 and 15 name the part
that was not read.

## Verdict

READY. No BLOCKS ticket is open on this path, and no BLOCKS ticket was found that needed a fix in this run. The
RARE tickets are those of rows 4, 5, 9, 15 and 16 and of known point 3, each listed and not fixed. The Conductor's lift is
`./pipe on GimmeSomeSlack --why "readiness design/concepts/GimmeSomeSlack/version/readiness_0_3_0_preflight_to_build_20261130.md READY"`.
When the live steward run ends, check that its Preflight repairs landed (the one thing in "Could not look" that can hold
the first move).
