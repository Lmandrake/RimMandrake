# The publish conflicts of 7 days, measured again after the split lists and the judge file left git

Item: `RIMMANDRAKE_MEASURE_CONFLICTS_AGAIN_THEN_RULE_ON_MERGE_LANE`. Measured on Mon 2026-11-30, 9:05 AM to 9:40 AM PST,
on SteveDesktop, which reached Archmagi over Tailscale SSH (`mandrake@archmagi-wsl`). Nothing in the pipeline was
changed. This file answers `options.md` §5.3: a merge lane for machinery, or none.

Lane ruling: none. No merge lane for machinery. The reason is in §4 below.

## 1. Method

- The `census.md` method, conflicts and push races only. A literal search of the Claude transcripts
  (`~/.claude/projects/**/*.jsonl`) changed in the window, on both machines: 2,920 files on Archmagi and 472 on
  SteveDesktop, 0 unreadable [MEASURED].
- A conflict is a tool result that holds `REFUSED: replaying <sha> onto origin/main stopped on a conflict in: <paths>`.
  A push race is a tool result that holds `REFUSED: origin kept moving`. One row is one distinct refusal text (the
  same text on both machines counts once). The count is a floor: a run that cut the `REFUSED` line is not counted.
- The time to land is the time from the refusal to the next `PUBLISHED <sha>` in the same transcript. The spend is
  the weighted tokens (`weighted_v2`, `MODEL_PRICES` of `role_launch.py`) of that transcript's turns in the same
  interval. Both are upper bounds of the cost of the conflict: the run may do other work in the interval. Both are
  also floors: a subagent's turns are in another transcript and are not counted.
- The scripts: `conflicts_remeasure_tools/` beside this file (`refusal_search.py`, `after_refusal.py`,
  `spend_between.py`). Each prints what it scanned, so a zero and a failed look stay apart.
- **The window.** 9:05 AM PST 2026-11-23 to 9:05 AM PST 2026-11-30. The split of the shared lists landed at 6:04 AM PST
  2026-11-30 (`3ec47f815d`). The judge file left git at 8:36 AM PST 2026-11-30 (`55fc2d1bb3`). So almost the whole
  window is before the change. The conflicts that the change removes are counted by their paths: a conflict is
  removed when every path that it names is `pipeline_tests.json`, `boundary_pages.json`,
  `judge_calibration.json`, or `boundary_check.py` before 1:52 PM PST 2026-11-27 (when its page table became
  `boundary_pages.json`; census table 4 classed those conflicts the same way). The 3 hours after the change are read
  directly in §3.

**Calibration against the census.** In the census window (6:15 PM PST 2026-11-22 to 6:15 PM PST 2026-11-29), this
search finds 90 conflicts on Archmagi, against the census's 101. 7 census rows have no match here, and 5 of the 7 had
no readable path in the census either. The search also finds 22 conflicts and 5 push races on SteveDesktop in that
window, which the census did not search (its 2,774 files were Archmagi's). So the census's 101 conflicts and 22
push races were a floor of about 112 and 24.

## 2. The conflicts of 7 days

117 conflicts and 21 push races [MEASURED, a floor]. 93 conflicts were seen on Archmagi, 24 on SteveDesktop.

| class (paths left after the change) | conflicts | time to land, minutes: median, 75th percentile, most | spend, million weighted tokens: median, sum |
|---|---|---|---|
| removed by the split lists and the judge file | 37 | 10, 18, 135 | 0.07, 4.0 |
| code only | 46 | 16, 57, 165 | 0.12, 9.0 |
| a generated file or a shared append file left | 14 | 5, 15, 87 | 0.06, 3.6 |
| text only | 11 | 11, 20, 46 | 0.07, 0.8 |
| mixed | 9 | 18, 23, 26 | 0.11, 1.4 |
| **all** | **117** | median 12 | **19.0** |

- The 37 removed: `judge_calibration.json` in 18, the page table of `boundary_check.py` in 11, `pipeline_tests.json`
  in 7, `boundary_pages.json` in 4.
- Left: 80 conflicts a week, 14.9 million weighted tokens a week. One conflict costs about 0.1 million and about a
  quarter of an hour. 116 of the 117 transcripts show a later `PUBLISHED` line.
- The 46 code-only conflicts name 38 distinct files. `lane_sweep.py` is in 11 of them; no other file is in more
  than 4.
- The 14 generated or shared files left: `design/concepts/FlowWorks/version/polish.md` 5, the FlowWorks DLL pair
  (with another path, so the door's own DLL rule did not take it) and the ledger views of a mod.
- On a conflict the door keeps the commit on HEAD, and the run merges it by hand (`publish.py`, the replay).

## 3. After the change

| span (PST, 2026-11-30) | conflicts | what they name |
|---|---|---|
| 6:04 AM to 8:36 AM (after the split) | 3 | 2 on `boundary_pages.json` and `pipeline_tests.json` at 7:07 and 7:12 AM: clones whose base still held the old list files (the migration itself, once); 1 on two lesson files at 6:41 AM |
| 8:36 AM to 9:05 AM (after both) | 0 | |

3 hours are too short to stand as a week. They show no new kind of conflict.

## 4. Lane ruling

Lane ruling: none. Reasons:

1. **A lane does not remove the conflicts that are left.** 46 of the 80 are code only: two runs changed the same code.
   A lane serialises the landing, but someone still merges the two changes. A lane gives that merge to a run that
   knows less than the author (`options.md` §5.3, pushback). Today the author merges, in a median of 16 minutes.
2. **The cost does not pay.** The conflicts left cost 14.9 million weighted tokens a week; the code-only part costs
   9.0 million. A real lane costs 8 to 28 million to build [ESTIMATE, `options.md` §5.3], and then a run for each merge
   that it takes. It would also put a wait in front of each of the 73 to 178 commits a day that change machinery
   (census.md), to remove about 11 conflicts a day.
3. **The push races are cheap.** 21 in 7 days. The door says that nothing is wrong with the commit and the run publishes
   again.
4. **The cheaper fixes are the ones of §5.3 and they are done.** The split lists and the judge file removed 37 of the
   117 (32%), 4.0 million a week.

The question opens again when one week of conflicts costs more than the low estimate of a lane (8 million weighted
tokens) in code-only conflicts, by the same scripts. Nothing watches for this; whoever next measures the door
reads it.

## 5. Found on the way

- The census searched one machine. Its 101 conflicts and 22 push races are a floor of about 112 and 24 (§1).
  `census.md` now says so.
- SteveDesktop has its own control store. On 2026-11-30 at 9:05 AM PST,
  `~/.local/state/rimmandrake/control/control.db` on SteveDesktop held 316 runs (310 detached, 6 left-open
  continues), all with host SteveDesktop, admitted from 4:38 PM PST 2026-11-24, and 13 acts by
  `mandrake@SteveDesktop`. Archmagi's store held 2,069 runs, all with host Archmagi, and none of SteveDesktop's
  (this run's own unit is not in it) [MEASURED]. So the census line "a run that works on SteveDesktop is admitted on
  Archmagi first" is false for the detached runs that SteveDesktop launches itself. `census.md` and `options.md` now
  say so.
- SteveDesktop can reach Archmagi today: `ssh mandrake@archmagi-wsl` (Tailscale SSH) answered every call of this run. The
  refusal that `02m-remeasure.md` measured is of the Windows host `archmagi` (publickey refused, seen again today).
  `02m-remeasure.md`, `01-design.md` and `options.md` now say so.

## 6. One row per conflict

| when (PST) | seen on | class | paths | minutes to land | spend, million |
|---|---|---|---|---|---|
| 11-23 10:05 | Archmagi | mixed | src/RimMandrake/rimflow/live_retired.txt, src/RimMandrake/rimflow/selftest_retired_era_gone.py | 3 | 0.10 |
| 11-23 10:42 | Archmagi | mixed | design/concepts/FlowWorks/version/in_game/testpilot_20261123/PROGRESS.md, src/RimMandrake/FlowWorks/Assemblies/RimMandrakeFlowWorks.dll, src/RimMandrake/FlowWor | 12 | 0.09 |
| 11-23 11:07 | Archmagi | text only | design/concepts/FlowWorks/version/in_game/testpilot_20261123/PROGRESS.md | 3 | 0.16 |
| 11-23 16:42 | Archmagi | removed by the split and the judge file | src/RimMandrake/Utils/boundary_check.py | 0 | 0.04 |
| 11-23 17:14 | Archmagi | mixed | design/specs/2026-11-23-steve-two-games-lane/boundary.md, infrastructure/stevedesktop/worker.py, src/RimMandrake/Utils/testq/selftest_testq_steve2.py | 2 | 0.06 |
| 11-23 17:47 | Archmagi | generated file or shared list left | design/concepts/FlowWorks/version/polish.md, src/RimMandrake/FlowWorks/Assemblies/RimMandrakeFlowWorks.dll, src/RimMandrake/FlowWorks/Assemblies/RimMandrakeFlow | 2 | 0.05 |
| 11-23 18:28 | Archmagi | generated file or shared list left | design/concepts/ExplosiveKnockback/ledger/views/closed_0.1.0.md, design/concepts/ExplosiveKnockback/ledger/views/history.md, design/concepts/ExplosiveKnockback/ | 1 | 0.03 |
| 11-23 21:44 | Archmagi | removed by the split and the judge file | src/RimMandrake/Utils/boundary_check.py | 12 | 0.06 |
| 11-23 21:49 | Archmagi | removed by the split and the judge file | src/RimMandrake/Utils/boundary_check.py | 4 | 0.07 |
| 11-23 21:58 | Archmagi | removed by the split and the judge file | src/RimMandrake/Utils/pipeline_tests.json | 18 | 0.05 |
| 11-23 22:42 | Archmagi | removed by the split and the judge file | src/RimMandrake/Utils/pipeline_tests.json | 13 | 0.14 |
| 11-24 00:06 | Archmagi | removed by the split and the judge file | src/RimMandrake/Utils/pipeline_tests.json | 18 | 0.03 |
| 11-24 02:52 | Archmagi | generated file or shared list left | design/concepts/FlowWorks/version/polish.md | 1 | 0.06 |
| 11-24 04:19 | Archmagi | code only | src/RimMandrake/Utils/selftest_static_call_args_core.py, src/RimMandrake/bridgetools/StaticCallArgsSelfTest/Program.cs | 2 | 0.08 |
| 11-24 04:40 | Archmagi | generated file or shared list left | design/concepts/GimmeSomeSlack/version/in_game/visit_3/rows.jsonl | 6 | 0.03 |
| 11-24 09:14 | Archmagi | code only | design/concepts/GimmeSomeSlack/version/small_list.json, infrastructure/state/judge_calibration.json, src/RimMandrake/Utils/boundary_check.py | 10 | 0.13 |
| 11-24 09:19 | Archmagi | removed by the split and the judge file | infrastructure/state/judge_calibration.json | 17 | 0.06 |
| 11-24 09:27 | Archmagi | removed by the split and the judge file | infrastructure/state/judge_calibration.json | 9 | 0.02 |
| 11-24 09:48 | Archmagi | removed by the split and the judge file | infrastructure/state/judge_calibration.json | 6 | 0.03 |
| 11-24 10:04 | Archmagi | removed by the split and the judge file | src/RimMandrake/Utils/boundary_check.py | 8 | 0.05 |
| 11-24 10:56 | Archmagi | generated file or shared list left | design/concepts/GimmeSomeSlack/journal.md | 4 | 0.06 |
| 11-24 11:08 | Archmagi | generated file or shared list left | design/concepts/FlowWorks/version/polish.md | 7 | 0.03 |
| 11-24 13:54 | Archmagi | removed by the split and the judge file | infrastructure/state/judge_calibration.json | 7 | 0.05 |
| 11-24 15:08 | Archmagi | removed by the split and the judge file | src/RimMandrake/Utils/boundary_check.py | 9 | 0.42 |
| 11-24 15:57 | Archmagi | removed by the split and the judge file | infrastructure/state/judge_calibration.json | 0 | 0.02 |
| 11-24 15:58 | Archmagi | text only | design/specs/2026-11-24-fleet-now-stevedesktop/boundary.md | 10 | 0.02 |
| 11-24 16:54 | Archmagi | code only | design/concepts/ExplosiveKnockback/version/previous/0.1.0/in_game/visit_5/scripts/selftest_batch_shared.py | 0 | 0.01 |
| 11-24 17:34 | Archmagi | removed by the split and the judge file | infrastructure/state/judge_calibration.json | 9 | 0.05 |
| 11-24 18:03 | Archmagi | text only | design/specs/2026-11-23-bridge-v2/boundary.md | 11 | 0.07 |
| 11-24 18:19 | SteveDesktop | mixed | design/specs/2026-11-24-run-on-steve/boundary.md, src/RimMandrake/rimflow/run_host.py | 4 | 0.17 |
| 11-24 19:01 | Archmagi | code only | infrastructure/state/judge_calibration.json, src/RimMandrake/rimflow/detached_helper.py, src/RimMandrake/rimflow/list_dispatch.py | 20 | 0.17 |
| 11-24 19:19 | SteveDesktop | code only | src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchSceneTickCore.cs | 83 | 0.47 |
| 11-24 20:02 | Archmagi | removed by the split and the judge file | src/RimMandrake/Utils/boundary_check.py | 19 | 0.14 |
| 11-24 21:36 | SteveDesktop | code only | src/RimMandrake/rimflow/selftest_bench_word_prose.py | 12 | 0.04 |
| 11-24 21:38 | SteveDesktop | code only | src/RimMandrake/rimflow/selftest_bench_word_prose.py | 10 | 0.05 |
| 11-24 22:10 | SteveDesktop | code only | src/RimMandrake/rimflow/selftest_bench_word_prose.py | 11 | 0.17 |
| 11-24 22:24 | Archmagi | code only | src/RimMandrake/rimflow/selftest_live_where_run.py | 7 | 0.08 |
| 11-25 00:32 | SteveDesktop | mixed | design/specs/2026-11-23-bridge-v2/boundary.md, src/RimMandrake/Utils/boundary_check.py, src/RimMandrake/Utils/scene_hands.py | 25 | 0.11 |
| 11-25 01:03 | Archmagi | code only | src/RimMandrake/Utils/northstar_driver/tool_schemas.json | 2 | 0.16 |
| 11-25 01:12 | SteveDesktop | code only | src/RimMandrake/Utils/northstar_driver/tool_schemas.json | 11 | 0.17 |
| 11-25 01:33 | SteveDesktop | code only | src/RimMandrake/Utils/northstar_driver/tool_schemas.json | 12 | 0.39 |
| 11-25 01:49 | SteveDesktop | text only | design/specs/2026-11-23-bridge-v2/boundary.md | 46 | 0.15 |
| 11-25 01:58 | SteveDesktop | code only | src/RimMandrake/rimflow/selftest_bench_word_prose.py | 60 | 0.19 |
| 11-25 02:15 | SteveDesktop | text only | src/RimMandrake/bridgetools/HOOKS.md | 19 | 0.03 |
| 11-25 02:22 | SteveDesktop | code only | src/RimMandrake/Utils/publish.py, src/RimMandrake/rimflow/selftest_game_lock_windows_python.py | 36 | 0.12 |
| 11-25 03:14 | Archmagi | mixed | design/specs/2026-11-21-one-game-lock/boundary.md, src/RimMandrake/rimflow/game_lock.py | 18 | 0.35 |
| 11-25 03:37 | Archmagi | text only | design/specs/2026-11-23-bridge-v2/boundary.md | 2 | 0.08 |
| 11-25 03:44 | Archmagi | generated file or shared list left | design/concepts/ExplosiveKnockback/version/in_game/early_rows.jsonl | 1 | 0.10 |
| 11-25 11:11 | Archmagi | removed by the split and the judge file | infrastructure/state/judge_calibration.json | 9 | 0.07 |
| 11-25 11:47 | Archmagi | removed by the split and the judge file | infrastructure/state/judge_calibration.json | 10 | 0.07 |
| 11-25 12:14 | Archmagi | removed by the split and the judge file | infrastructure/state/judge_calibration.json | 36 | 0.19 |
| 11-25 12:23 | Archmagi | code only | src/RimMandrake/rimflow/selftest_work_bundle.py | 27 | 0.09 |
| 11-25 12:25 | Archmagi | removed by the split and the judge file | infrastructure/state/judge_calibration.json | 25 | 0.08 |
| 11-25 13:03 | Archmagi | generated file or shared list left | src/RimMandrake/Utils/could_not_look_allowlist.json | 9 | 0.13 |
| 11-25 13:31 | Archmagi | code only | src/RimMandrake/rimflow/work_bundle.py | 8 | 0.12 |
| 11-26 00:45 | Archmagi | code only | src/RimMandrake/Utils/selftest_guiding_prose.py | 16 | 0.03 |
| 11-26 01:00 | Archmagi | text only | infrastructure/state/judge_calibration.json, src/RimMandrake/rimflow/roles/walk_brief.md | 18 | 0.13 |
| 11-26 01:09 | Archmagi | removed by the split and the judge file | infrastructure/state/judge_calibration.json | 9 | 0.07 |
| 11-26 01:40 | SteveDesktop | removed by the split and the judge file | infrastructure/state/judge_calibration.json | 9 | 0.07 |
| 11-26 02:00 | SteveDesktop | code only | src/RimMandrake/rimflow/login_watch.py | 13 | 0.10 |
| 11-26 04:58 | Archmagi | code only | src/RimMandrake/rimflow/list_dispatch.py | none seen | UNMEASURED |
| 11-26 09:45 | Archmagi | removed by the split and the judge file | src/RimMandrake/Utils/boundary_check.py | 14 | 0.10 |
| 11-26 11:14 | Archmagi | code only | src/RimMandrake/rimflow/list_effect.py | 26 | 0.05 |
| 11-26 11:29 | Archmagi | code only | infrastructure/stevedesktop/selftest_steve_worker_tier.py, infrastructure/stevedesktop/worker.py | 9 | 0.15 |
| 11-26 11:43 | SteveDesktop | removed by the split and the judge file | src/RimMandrake/Utils/boundary_check.py | 12 | 0.10 |
| 11-26 12:07 | Archmagi | generated file or shared list left | src/RimMandrake/CreatureBehaviors/Assemblies/RimMandrake.CreatureBehaviors.dll, src/RimMandrake/CreatureBehaviors/Assemblies/RimMandrake.CreatureBehaviors.dll.s | 15 | 0.29 |
| 11-26 13:41 | Archmagi | removed by the split and the judge file | src/RimMandrake/Utils/boundary_check.py | 135 | 0.58 |
| 11-26 16:40 | Archmagi | removed by the split and the judge file | infrastructure/state/judge_calibration.json | 62 | 0.12 |
| 11-26 17:57 | Archmagi | removed by the split and the judge file | infrastructure/state/judge_calibration.json | 11 | 0.23 |
| 11-26 20:05 | Archmagi | removed by the split and the judge file | src/RimMandrake/Utils/boundary_check.py | 10 | 0.11 |
| 11-27 00:23 | SteveDesktop | code only | src/RimMandrake/rimflow/fresh_reader.py, src/RimMandrake/rimflow/selftest_fresh_reader.py | 21 | 0.15 |
| 11-27 00:34 | SteveDesktop | code only | src/RimMandrake/rimflow/fresh_reader.py, src/RimMandrake/rimflow/selftest_fresh_reader.py | 3 | 0.08 |
| 11-27 00:37 | Archmagi | generated file or shared list left | design/concepts/FlowWorks/version/polish.md | 87 | 0.47 |
| 11-27 01:45 | Archmagi | code only | src/RimMandrake/rimflow/selftest_game_lock.py | 29 | 0.84 |
| 11-27 08:26 | Archmagi | generated file or shared list left | design/concepts/FlowWorks/version/polish.md | 2 | 0.05 |
| 11-27 09:19 | Archmagi | generated file or shared list left | design/concepts/Pyrelands/version/polish.md | 1 | 0.05 |
| 11-27 13:26 | Archmagi | generated file or shared list left | design/specs/2026-11-23-list-dispatch/polish.md | 71 | 2.17 |
| 11-27 13:34 | Archmagi | removed by the split and the judge file | src/RimMandrake/Utils/boundary_check.py, src/RimMandrake/Utils/pipeline_tests.json | 6 | 0.25 |
| 11-27 13:57 | Archmagi | code only | src/RimMandrake/Utils/maturation_now.py | 40 | 1.15 |
| 11-27 14:47 | Archmagi | code only | src/RimMandrake/Utils/boundary_check.py, src/RimMandrake/Utils/testq/steve_lane_sweep.py | 165 | 0.31 |
| 11-27 14:48 | SteveDesktop | code only | src/RimMandrake/Utils/testq/steve_lane_sweep.py | 57 | 0.17 |
| 11-27 15:01 | Archmagi | code only | src/RimMandrake/rimflow/selftest_left_open_continue.py | 1 | 0.16 |
| 11-27 15:17 | Archmagi | code only | src/RimMandrake/rimflow/lane_sweep.py | 140 | 0.08 |
| 11-27 15:28 | Archmagi | code only | src/RimMandrake/rimflow/lane_sweep.py | 62 | 0.03 |
| 11-27 15:30 | SteveDesktop | code only | src/RimMandrake/rimflow/lane_sweep.py | 15 | 0.01 |
| 11-27 15:39 | Archmagi | code only | src/RimMandrake/rimflow/lane_sweep.py | 163 | 0.09 |
| 11-27 15:40 | Archmagi | code only | src/RimMandrake/rimflow/lane_sweep.py | 67 | 0.03 |
| 11-27 15:43 | Archmagi | code only | src/RimMandrake/rimflow/lane_sweep.py | 65 | 0.06 |
| 11-27 15:45 | Archmagi | code only | src/RimMandrake/rimflow/lane_sweep.py | 2 | 0.03 |
| 11-27 16:01 | Archmagi | code only | src/RimMandrake/rimflow/lane_sweep.py | 163 | 0.08 |
| 11-27 16:22 | Archmagi | code only | src/RimMandrake/rimflow/lane_sweep.py | 70 | 0.06 |
| 11-27 17:47 | Archmagi | code only | src/RimMandrake/Utils/selftest_scratch_reap_folder_time.py | 92 | 0.86 |
| 11-27 17:57 | Archmagi | text only | design/specs/2026-11-26-slow-actions/one_page.md | 25 | 0.02 |
| 11-27 18:59 | Archmagi | code only | src/RimMandrake/Utils/scratch_reap.py | 21 | 0.08 |
| 11-27 19:35 | Archmagi | removed by the split and the judge file | infrastructure/state/judge_calibration.json | 12 | 0.11 |
| 11-27 22:28 | Archmagi | text only | infrastructure/state/items/RIMMANDRAKE_REVERT_KNOCKBACK_HAUL_WALKBACK_HE_LIKES_THE_SCATTER.md | 8 | 0.05 |
| 11-28 12:50 | Archmagi | mixed | design/concepts/FlowWorks/version/evidence/red_seen.json, src/RimMandrake/FlowWorks/Assemblies/RimMandrakeFlowWorks.dll, src/RimMandrake/FlowWorks/Assemblies/Ri | 18 | 0.39 |
| 11-28 15:50 | Archmagi | text only | design/specs/2026-11-28-visit-first/boundary.md | 14 | 0.11 |
| 11-29 03:01 | SteveDesktop | removed by the split and the judge file | infrastructure/state/judge_calibration.json | 23 | 0.07 |
| 11-29 03:27 | SteveDesktop | removed by the split and the judge file | src/RimMandrake/Utils/pipeline_tests.json | 35 | 0.06 |
| 11-29 04:54 | Archmagi | code only | src/RimMandrake/FlowWorks/Source/SelfTest/VV/ShippedMatrixProbe.cs | 2 | 0.06 |
| 11-29 05:55 | Archmagi | removed by the split and the judge file | infrastructure/state/judge_calibration.json | 1 | 0.04 |
| 11-29 05:59 | Archmagi | code only | src/RimMandrake/Utils/family_clean.py, src/RimMandrake/Utils/selftest_family_clean.py | 4 | 0.13 |
| 11-29 06:32 | SteveDesktop | text only | design/specs/2026-11-29-stage-host/boundary.md | 1 | 0.05 |
| 11-29 06:47 | Archmagi | removed by the split and the judge file | infrastructure/state/judge_calibration.json, src/RimMandrake/Utils/pipeline_tests.json | 10 | 0.11 |
| 11-29 17:15 | Archmagi | code only | src/RimMandrake/rimflow/list_dispatch.json | 14 | 0.69 |
| 11-29 18:23 | Archmagi | code only | src/RimMandrake/Utils/guiding_prose.py, src/RimMandrake/Utils/selftest_guiding_prose.py | 4 | 0.48 |
| 11-30 01:14 | Archmagi | removed by the split and the judge file | src/RimMandrake/Utils/boundary_pages.json | 4 | 0.09 |
| 11-30 01:23 | Archmagi | removed by the split and the judge file | src/RimMandrake/Utils/boundary_pages.json | 17 | 0.07 |
| 11-30 02:56 | Archmagi | mixed | design/specs/2026-11-29-one-control-store/boundary.md, src/RimMandrake/Utils/pipeline_tests.json, src/RimMandrake/rimflow/control_settings.py, src/RimMandrake/r | 26 | 0.03 |
| 11-30 03:24 | SteveDesktop | code only | src/RimMandrake/Utils/selftest_treecheck_slots.py | 24 | 0.18 |
| 11-30 04:08 | SteveDesktop | code only | src/RimMandrake/rimflow/codex_lane.py | 11 | 0.11 |
| 11-30 04:25 | Archmagi | mixed | design/specs/2026-11-27-codex-lane/boundary.md, src/RimMandrake/rimflow/selftest_codex_lane.py | 23 | 0.11 |
| 11-30 04:38 | Archmagi | code only | src/RimMandrake/rimflow/machine_line.py | 24 | 0.34 |
| 11-30 06:41 | Archmagi | generated file or shared list left | infrastructure/state/lessons/20261126T083914Z-BENCH-adding-file-pipeline-files-src-rimmandrake.md, infrastructure/state/lessons/20261128T185615Z-BENCH-if-you-ad | 23 | 0.09 |
| 11-30 07:07 | Archmagi | removed by the split and the judge file | src/RimMandrake/Utils/boundary_pages.json | 22 | 0.14 |
| 11-30 07:12 | Archmagi | removed by the split and the judge file | src/RimMandrake/Utils/boundary_pages.json, src/RimMandrake/Utils/pipeline_tests.json | 1 | 0.09 |
