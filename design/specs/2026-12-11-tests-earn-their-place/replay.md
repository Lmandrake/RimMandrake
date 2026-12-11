# Which tests earn their place at each tip-check landing

Study of 2026-12-11 (Conductor's question, 6:20 AM PST: can the self-testing shrink by removing tests that have not earned their keep?). Read-only: no test, no selection code and no limit changed. The Conductor decides the rule; this page gives the numbers. Every number is [measured] from the records below unless a line says [guess]. Made again by `design/specs/2026-12-11-tests-earn-their-place/replay.py` (last section).

## The answer in six lines

1. Of 526 tests in the record, 453 never went red on the tip check (159 of 279 hours); 73 went red at least once (120 hours). The record holds 83 real reds (a test that enters `new_reds`: red again alone, not red on main before) of 52 tests, at 706 landings.
2. EVER RED keeps 60 of 83 real reds at their landing and cuts the tip check's hours from 278 to 156 (44%). It leaves 23 first-ever reds to the nightly (list below).
3. RED IN 30 DAYS and EVER RED are the same rule on this record: it holds 6.9 days of history, so no red is older than 30 days. The 30-day window cannot be told from EVER RED here.
4. NARROW READS cuts to 72 hours but leaves 34 of 83 real reds to the nightly: a red usually comes from a file that the test reads through a shared module or a folder, which this rule drops.
5. Own rule EVER RED OR CHEAP (a test also runs when its median is 5 s or less): 74 of 83 real reds kept, 172 hours. The cheap tests cost little wherever they run, and they hold 14 of the 23 first-ever reds that EVER RED leaves out.
6. The hours sit in the tests that have gone red: the 73 tests with a red used 120 of 279 hours, so a history rule keeps most of the time. NOW leaves no red to the nightly. Among the other rules, the ones that no other rule beats on both hours and reds left are: NARROW READS (74% saved, 34 left); NARROW OR CHEAP (67% saved, 23 left); NARROW OR RED IN 3 DAYS OR CHEAP (39% saved, 9 left); NARROW OR RED IN 3 DAYS (44% saved, 19 left).

## The records (what each covers)

| record | where | covers | size | state |
|---|---|---|---|---|
| tip check's record (`record.jsonl`) | `~/rm/tip-check/record.jsonl` (Archmagi; SteveDesktop holds a pulled copy at the same path) | 2026-12-04 15:43 UTC to 2026-12-11 14:00 UTC (the replay cuts at the last row that the brief measured) | 1255 rows, 526 tests, 90597 check runs, 279 hours; 112 new-red lines | read |
| tip check's journal (`rm-tip-check.service`, user journal on Archmagi) | `journalctl --user -u rm-tip-check.service` | 2026-12-04 07:43 PST to 2026-12-11 06:30 PST | 1586 pass lines (tip, pointer, selected, ran, green, red, seconds) | read; gives each landing's base and the real selected count |
| door's timing record (`publish_door.jsonl`) | `/mnt/d/ClaudeWork/logs/rimmandrake/` on Archmagi and on SteveDesktop | 2026-12-03 06:16 UTC to 2026-12-11 14:17 UTC | 9362 publishes, 135844 check runs, 1195 red check rows in a REFUSED publish | read (0 lines unparsed) |
| nightly's record (`nightly_record.jsonl`) | `~/rm/test-budgets/` on Archmagi (SteveDesktop has no such folder: it runs no nightly) | 2026-12-05 12:00 UTC to 2026-12-11 11:50 UTC | 20 lines (7 full sweeps of 400 or more tests), 6053 test runs, 37 FAIL | read; starts 2026-12-05 |
| door-reads store | `~/rm/door-reads/` on Archmagi | the files that each pipeline test opened in its newest green runs (7,771 records, 502 tests) | current state, no history | read; used only by NARROW READS |
| refresh reds | `~/rm/door-reads-refresh/state.json` on Archmagi | the reds of the latest refresh | current state, no history | COULD NOT LOOK for any red of an earlier day |
| tip check's ejections | `~/rm/tip-check/ejections.jsonl` on Archmagi | 2026-12-10 | 2 lines (both `selftest_proof_restore_check.py`) | read; not used |
| analysis pages | `design/specs/2026-12-04-test-time-budgets/boundary.md`, `design/specs/2026-12-04-publish-testing-review/analysis.md` | 2026-12-04 to 2026-12-06 | prose with the numbers of that day (309 of 385 checks never red, 54 hours) | read; their numbers are older than this record and not mixed in |

## How the replay works

- A **landing** is one tip of the tip check's record: the range from the pointer to that tip, read at one pass. There are 706 landings: mod 60, other 343, pipeline 303.
  `pipeline` = the range edits a file in `pipeline_files`; `mod` = it edits no pipeline file and edits a mod folder; `other` = the rest (records, design pages, state). The base of each landing is the pointer before its first pass (the journal); the changed paths are `git diff --name-only base tip`.
- **NOW** at a landing = the checks that ran at that tip (the record) plus the checks that the pass carried green from the tip before it on the same base (`tip_check._pass` carries them and does not run them again). Every other rule is a **filter** of NOW: a rule never selects a test that NOW did not select.
- A rule at a landing reads only the history before the landing's first record row: the tip check's reds (`rc` not 0 and not None), the door's reds in a REFUSED publish, and the nightly's FAIL lines.
- A **real red** is a test that enters `new_reds` of a landing's rows and was not in the landing before it (a red that holds the pointer over several landings counts once, at its first). There are 83: 136 (landing, test) pairs fall into 83 such runs of landings. A red is charged to the landing of its pass, not to one commit. Second reading: the journal's `NEW red` count, taken as the most of any pass at each tip and summed over the same landings, is 121 (it counts a held red at every tip).
- **Seconds of one run, 3 at a time**: the recorded seconds of each selected test at that landing (a carried test: its seconds at the landing that ran it), placed longest first on the least-loaded of 3 workers; the longest worker is the wall time. Check-hours = the sum of those seconds over all landings.
- **door_first** and the row of a test are read from `HEAD` (the rows of now); a test whose file, or whose pipeline row, the change edits always runs.
- **NARROW READS** = NOW, and a test stays selected only when the change edits (a) the test file or its row, or (b) a file that the test opened by its own name in its newest green runs (the door-reads store: a repo file whose folder the test never listed), or (c) an exact file named in the row's `inputs`; a file that 20 or more tests open (278 files: the shared modules) never selects a test. A test with no record in the store keeps NOW's answer (34 of the 526 tests).
- **EVER RED OR CHEAP** (own rule) = EVER RED, plus a test whose median seconds before the landing are at most 5 s, or that has no history. The other own rules join two of the above with OR.

## NOW against the record

| measure | replay | record | difference |
|---|---|---|---|
| landings whose NOW count equals the journal's `selected` (92 of them selected nothing: they edit only ledger shards and a review log) | 671 of 706 | the journal | 35 landings differ; the difference is at most 145 checks (median 0, 90th percentile 0); 22 landings differ by more than 5 |
| selected at a pipeline landing (median / 90th / worst) | 272 / 414 / 472 | the brief: 261 to 438 of 498 | the replay's worst landing is 472 |
| check-hours of all landings | 278.3 h | 279.1 h (the record, every run and every retry) | 0.3% |
| wall hours of the passes | 93.1 h at 3 at a time | 103.9 h (the journal's `in N s`, all passes of those tips) | the real passes ran 2.7 at a time (record hours divided by journal hours); the replay's 3 is the brief's number |

The replay's NOW row matches the record: the checks equal the journal's in 671 of 706 landings, and the hours equal the record's within 0.3%.

## The rules

Selected checks and the seconds of one tip-check run on that selection, at a landing: median / 90th percentile / worst.

| rule | class | landings | selected | seconds of one run, 3 at a time |
|---|---|---|---|---|
| NOW | pipeline | 303 | 272 / 414 / 472 | 840 / 1136 / 1504 |
| NOW | mod | 60 | 112 / 142 / 305 | 466 / 708 / 1153 |
| NOW | other | 343 | 18 / 106 / 155 | 46 / 462 / 865 |
| EVER RED | pipeline | 303 | 90 / 128 / 172 | 463 / 621 / 1078 |
| EVER RED | mod | 60 | 52 / 67 / 96 | 235 / 413 / 656 |
| EVER RED | other | 343 | 6 / 52 / 69 | 14 / 268 / 553 |
| RED IN 30 DAYS | pipeline | 303 | 90 / 128 / 172 | 463 / 621 / 1078 |
| RED IN 30 DAYS | mod | 60 | 52 / 67 / 96 | 235 / 413 / 656 |
| RED IN 30 DAYS | other | 343 | 6 / 52 / 69 | 14 / 268 / 553 |
| RED IN 3 DAYS | pipeline | 303 | 61 / 92 / 110 | 307 / 578 / 808 |
| RED IN 3 DAYS | mod | 60 | 31 / 59 / 70 | 202 / 387 / 468 |
| RED IN 3 DAYS | other | 343 | 3 / 48 / 66 | 12 / 228 / 500 |
| NARROW READS | pipeline | 303 | 61 / 113 / 195 | 218 / 424 / 884 |
| NARROW READS | mod | 60 | 32 / 50 / 77 | 117 / 212 / 317 |
| NARROW READS | other | 343 | 3 / 21 / 63 | 4 / 99 / 228 |
| NARROW OR EVER RED | pipeline | 303 | 125 / 174 / 256 | 550 / 769 / 1273 |
| NARROW OR EVER RED | mod | 60 | 71 / 94 / 140 | 296 / 494 / 782 |
| NARROW OR EVER RED | other | 343 | 12 / 62 / 99 | 44 / 295 / 565 |
| EVER RED OR CHEAP | pipeline | 303 | 215 / 348 / 407 | 518 / 697 / 1147 |
| EVER RED OR CHEAP | mod | 60 | 76 / 102 / 240 | 259 / 444 / 727 |
| EVER RED OR CHEAP | other | 343 | 10 / 72 / 104 | 15 / 279 / 553 |
| NARROW OR CHEAP | pipeline | 303 | 186 / 313 / 401 | 281 / 511 / 960 |
| NARROW OR CHEAP | mod | 60 | 64 / 80 / 219 | 142 / 245 / 709 |
| NARROW OR CHEAP | other | 343 | 10 / 48 / 87 | 14 / 102 / 228 |
| NARROW OR RED IN 3 DAYS OR CHEAP | pipeline | 303 | 220 / 336 / 418 | 491 / 751 / 1085 |
| NARROW OR RED IN 3 DAYS OR CHEAP | mod | 60 | 81 / 109 / 239 | 286 / 478 / 714 |
| NARROW OR RED IN 3 DAYS OR CHEAP | other | 343 | 13 / 73 / 115 | 36 / 267 / 583 |
| NARROW OR RED IN 3 DAYS | pipeline | 303 | 99 / 150 / 224 | 441 / 685 / 1007 |
| NARROW OR RED IN 3 DAYS | mod | 60 | 58 / 87 / 103 | 269 / 433 / 618 |
| NARROW OR RED IN 3 DAYS | other | 343 | 10 / 55 / 89 | 36 / 260 / 565 |

Totals over the 706 landings, and the real reds (83):

| rule | check-hours | saved against NOW | wall-hours, 3 at a time | real reds run at their landing | left to the nightly | how a kept red was kept |
|---|---|---|---|---|---|---|
| NOW | 278.3 | 0% | 93.1 | 83 of 83 | 0 | - |
| EVER RED | 155.6 | 44% | 52.2 | 60 of 83 | 23 | door_first 3, edited 12, red before 45 |
| RED IN 30 DAYS | 155.6 | 44% | 52.2 | 60 of 83 | 23 | door_first 3, edited 12, red before 45 |
| RED IN 3 DAYS | 119.2 | 57% | 40.0 | 53 of 83 | 30 | door_first 3, edited 12, red before 38 |
| NARROW READS | 72.0 | 74% | 24.7 | 49 of 83 | 34 | edited 12, narrow read 27, narrow read unavailable 10 |
| NARROW OR EVER RED | 185.0 | 34% | 62.1 | 67 of 83 | 16 | door_first 3, edited 12, narrow read 7, red before 45 |
| EVER RED OR CHEAP | 171.7 | 38% | 57.6 | 74 of 83 | 9 | cheap 14, door_first 3, edited 12, red before 45 |
| NARROW OR CHEAP | 91.4 | 67% | 30.9 | 60 of 83 | 23 | cheap 11, edited 12, narrow read 27, narrow read unavailable 10 |
| NARROW OR RED IN 3 DAYS OR CHEAP | 171.1 | 39% | 57.3 | 74 of 83 | 9 | cheap 10, door_first 3, edited 12, narrow read 10, narrow read unavailable 1, red before 38 |
| NARROW OR RED IN 3 DAYS | 156.2 | 44% | 52.4 | 64 of 83 | 19 | door_first 3, edited 12, narrow read 10, narrow read unavailable 1, red before 38 |

NOW, EVER RED, RED IN 30 DAYS and NARROW READS are the four rules of the brief; the others are own rules (RED IN 3 DAYS and the OR rules). The kept reds say why: *edited* = the change edits the test; *red before* = the test had an earlier red; *door_first* = its row says so; *narrow read* = the change edits a file that it names, *narrow read unavailable* = the test has no reads record or the changed paths are unknown, and *cheap* = the test's prior median is at most 5 s or it has no prior completed run.

## The real reds that each rule leaves to the nightly

Each line: the test, the landing's time and tip. `first red` = the test has no earlier red in any record. One line per real red.

### EVER RED (23)

- `Utils/selftest_publish_job.py`, 2026-12-04 16:32 UTC, bf05cc8fbc (first red)
- `Utils/selftest_publish_small_lane.py`, 2026-12-04 16:32 UTC, bf05cc8fbc (first red)
- `rimflow/selftest_true_reading_ring.py`, 2026-12-05 01:06 UTC, 9b620b5430 (first red)
- `rimflow/selftest_conductor_cards.py`, 2026-12-05 19:49 UTC, f6c2a3adf9 (first red)
- `rimflow/selftest_lane_sweep.py`, 2026-12-05 22:30 UTC, 75d61407c9 (first red)
- `rimflow/selftest_judge_card_answers.py`, 2026-12-06 01:28 UTC, 86b5f0cbe8 (first red)
- `rimflow/selftest_mod_owner_hold.py`, 2026-12-06 11:48 UTC, 44361652dc (first red)
- `rimflow/selftest_scene_size.py`, 2026-12-06 15:26 UTC, 42be1ce5d8 (first red)
- `rimflow/selftest_router_sim.py`, 2026-12-07 21:57 UTC, ecd6466c62 (first red)
- `rimflow/selftest_run_peek.py`, 2026-12-07 22:25 UTC, 058f039205 (first red)
- `rimflow/selftest_detached_end_record.py`, 2026-12-08 08:28 UTC, bc10608f25 (first red)
- `rimflow/selftest_filing_gate.py`, 2026-12-08 08:28 UTC, bc10608f25 (first red)
- `rimflow/selftest_report_cards.py`, 2026-12-10 00:58 UTC, 41ef11743f (first red)
- `rimflow/selftest_ticket_lane_advancing_list.py`, 2026-12-10 01:49 UTC, 6f7a3771d7 (first red)
- `rimflow/selftest_designer_mend.py`, 2026-12-10 05:08 UTC, 7594f401f6 (first red)
- `Utils/selftest_steve_visit_feed.py`, 2026-12-10 16:49 UTC, b848ae23c8 (first red)
- `rimflow/selftest_accept_route_down.py`, 2026-12-10 18:43 UTC, 1505ea3923 (first red)
- `rimflow/selftest_whole_jobs.py`, 2026-12-10 18:43 UTC, 1505ea3923 (first red)
- `rimflow/selftest_failure_class.py`, 2026-12-10 20:09 UTC, 6a0f12ef74 (first red)
- `rimflow/selftest_scene_judge.py`, 2026-12-10 20:09 UTC, 6a0f12ef74 (first red)
- `rimflow/acceptance/lint_reads_dispatch_trio_breaks_accept.py`, 2026-12-10 21:14 UTC, 0df6aacd17 (first red)
- `rimflow/selftest_build_match.py`, 2026-12-10 23:26 UTC, 476deec5ff (first red)
- `rimflow/selftest_exit_reasons_shown.py`, 2026-12-11 09:09 UTC, ff272a1f1d (first red)

### RED IN 30 DAYS (23)

The same 23 reds as EVER RED (no red here is older than 30 days).

### RED IN 3 DAYS (30)

- `Utils/selftest_publish_job.py`, 2026-12-04 16:32 UTC, bf05cc8fbc (first red)
- `Utils/selftest_publish_small_lane.py`, 2026-12-04 16:32 UTC, bf05cc8fbc (first red)
- `rimflow/selftest_true_reading_ring.py`, 2026-12-05 01:06 UTC, 9b620b5430 (first red)
- `rimflow/selftest_conductor_cards.py`, 2026-12-05 19:49 UTC, f6c2a3adf9 (first red)
- `rimflow/selftest_lane_sweep.py`, 2026-12-05 22:30 UTC, 75d61407c9 (first red)
- `rimflow/selftest_judge_card_answers.py`, 2026-12-06 01:28 UTC, 86b5f0cbe8 (first red)
- `rimflow/selftest_mod_owner_hold.py`, 2026-12-06 11:48 UTC, 44361652dc (first red)
- `rimflow/selftest_scene_size.py`, 2026-12-06 15:26 UTC, 42be1ce5d8 (first red)
- `Utils/selftest_guiding_prose.py`, 2026-12-07 05:00 UTC, c110442ded (red before in: door)
- `rimflow/selftest_router_sim.py`, 2026-12-07 21:57 UTC, ecd6466c62 (first red)
- `rimflow/selftest_run_peek.py`, 2026-12-07 22:25 UTC, 058f039205 (first red)
- `rimflow/selftest_detached_end_record.py`, 2026-12-08 08:28 UTC, bc10608f25 (first red)
- `rimflow/selftest_filing_gate.py`, 2026-12-08 08:28 UTC, bc10608f25 (first red)
- `rimflow/selftest_work_starters_census.py`, 2026-12-09 14:48 UTC, bf924e4eda (red before in: door, tip)
- `rimflow/selftest_report_cards.py`, 2026-12-10 00:58 UTC, 41ef11743f (first red)
- `rimflow/selftest_ticket_lane_advancing_list.py`, 2026-12-10 01:49 UTC, 6f7a3771d7 (first red)
- `rimflow/selftest_tick_names.py`, 2026-12-10 03:57 UTC, 03486f5b2f (red before in: door)
- `rimflow/selftest_designer_mend.py`, 2026-12-10 05:08 UTC, 7594f401f6 (first red)
- `rimflow/selftest_item_packet.py`, 2026-12-10 05:08 UTC, 7594f401f6 (red before in: door)
- `Utils/selftest_steve_visit_feed.py`, 2026-12-10 16:49 UTC, b848ae23c8 (first red)
- `rimflow/selftest_accept_route_down.py`, 2026-12-10 18:43 UTC, 1505ea3923 (first red)
- `rimflow/selftest_whole_jobs.py`, 2026-12-10 18:43 UTC, 1505ea3923 (first red)
- `rimflow/selftest_failure_class.py`, 2026-12-10 20:09 UTC, 6a0f12ef74 (first red)
- `rimflow/selftest_scene_judge.py`, 2026-12-10 20:09 UTC, 6a0f12ef74 (first red)
- `Utils/selftest_static_game_state.py`, 2026-12-10 21:14 UTC, 0df6aacd17 (red before in: door)
- `rimflow/acceptance/lint_reads_dispatch_trio_breaks_accept.py`, 2026-12-10 21:14 UTC, 0df6aacd17 (first red)
- `rimflow/selftest_tick_game_only_exit.py`, 2026-12-10 22:41 UTC, cf55d39bfc (red before in: door)
- `rimflow/selftest_build_match.py`, 2026-12-10 23:26 UTC, 476deec5ff (first red)
- `rimflow/selftest_maturation.py`, 2026-12-11 00:50 UTC, ec0ed785fe (red before in: door)
- `rimflow/selftest_exit_reasons_shown.py`, 2026-12-11 09:09 UTC, ff272a1f1d (first red)

### NARROW READS (34)

- `Utils/selftest_publish_job.py`, 2026-12-04 16:32 UTC, bf05cc8fbc (first red)
- `Utils/selftest_publish_small_lane.py`, 2026-12-04 16:32 UTC, bf05cc8fbc (first red)
- `rimflow/selftest_true_reading_ring.py`, 2026-12-05 01:06 UTC, 9b620b5430 (first red)
- `Utils/selftest_game_version_guard.py`, 2026-12-05 02:47 UTC, 7fd2807b31 (red before in: door)
- `rimflow/selftest_conductor_cards.py`, 2026-12-05 19:49 UTC, f6c2a3adf9 (first red)
- `rimflow/selftest_control_settings.py`, 2026-12-05 22:30 UTC, 75d61407c9 (red before in: door)
- `rimflow/selftest_lane_sweep.py`, 2026-12-05 22:30 UTC, 75d61407c9 (first red)
- `rimflow/selftest_work_starters_census.py`, 2026-12-06 02:33 UTC, 4e4dacba9f (red before in: door)
- `rimflow/selftest_game_lock.py`, 2026-12-06 05:21 UTC, 344c06379e (red before in: door)
- `rimflow/selftest_control.py`, 2026-12-06 09:22 UTC, 20cfa704e1 (red before in: door, tip)
- `rimflow/selftest_mod_owner_hold.py`, 2026-12-06 11:48 UTC, 44361652dc (first red)
- `rimflow/selftest_launch_wait_and_deploy.py`, 2026-12-06 17:46 UTC, ef1da9ad6c (red before in: door)
- `rimflow/selftest_control.py`, 2026-12-06 21:27 UTC, cd9e959a30 (red before in: door, tip)
- `Utils/selftest_guiding_prose.py`, 2026-12-07 05:00 UTC, c110442ded (red before in: door)
- `rimflow/selftest_router_sim.py`, 2026-12-07 21:57 UTC, ecd6466c62 (first red)
- `rimflow/selftest_run_peek.py`, 2026-12-07 22:25 UTC, 058f039205 (first red)
- `rimflow/selftest_conductor_cards.py`, 2026-12-07 23:40 UTC, 3185c3eebb (red before in: door, tip)
- `rimflow/selftest_detached_end_record.py`, 2026-12-08 08:28 UTC, bc10608f25 (first red)
- `rimflow/selftest_filing_gate.py`, 2026-12-08 08:28 UTC, bc10608f25 (first red)
- `rimflow/selftest_game_lock.py`, 2026-12-08 19:55 UTC, 40b6c225df (red before in: door, tip)
- `rimflow/selftest_pipeline_control.py`, 2026-12-08 23:03 UTC, a79da69385 (red before in: door, tip)
- `rimflow/selftest_work_starters_census.py`, 2026-12-09 14:48 UTC, bf924e4eda (red before in: door, tip)
- `rimflow/selftest_control.py`, 2026-12-09 15:42 UTC, abc7f69a5b (red before in: door, tip)
- `rimflow/selftest_ticket_lane_advancing_list.py`, 2026-12-10 01:49 UTC, 6f7a3771d7 (first red)
- `rimflow/selftest_control.py`, 2026-12-10 03:39 UTC, 06a2aa26f0 (red before in: door, tip)
- `rimflow/selftest_work_starters_census.py`, 2026-12-10 03:39 UTC, 06a2aa26f0 (red before in: door, tip)
- `rimflow/selftest_tick_names.py`, 2026-12-10 03:57 UTC, 03486f5b2f (red before in: door)
- `rimflow/selftest_accept_route_down.py`, 2026-12-10 18:43 UTC, 1505ea3923 (first red)
- `rimflow/selftest_list_dispatch.py`, 2026-12-10 18:43 UTC, 1505ea3923 (red before in: door)
- `rimflow/selftest_whole_jobs.py`, 2026-12-10 18:43 UTC, 1505ea3923 (first red)
- `rimflow/selftest_failure_class.py`, 2026-12-10 20:09 UTC, 6a0f12ef74 (first red)
- `rimflow/selftest_scene_judge.py`, 2026-12-10 20:09 UTC, 6a0f12ef74 (first red)
- `rimflow/selftest_work_starters_census.py`, 2026-12-10 21:14 UTC, 0df6aacd17 (red before in: door, tip)
- `rimflow/selftest_exit_reasons_shown.py`, 2026-12-11 09:09 UTC, ff272a1f1d (first red)

### NARROW OR EVER RED (16)

- `Utils/selftest_publish_job.py`, 2026-12-04 16:32 UTC, bf05cc8fbc (first red)
- `Utils/selftest_publish_small_lane.py`, 2026-12-04 16:32 UTC, bf05cc8fbc (first red)
- `rimflow/selftest_true_reading_ring.py`, 2026-12-05 01:06 UTC, 9b620b5430 (first red)
- `rimflow/selftest_conductor_cards.py`, 2026-12-05 19:49 UTC, f6c2a3adf9 (first red)
- `rimflow/selftest_lane_sweep.py`, 2026-12-05 22:30 UTC, 75d61407c9 (first red)
- `rimflow/selftest_mod_owner_hold.py`, 2026-12-06 11:48 UTC, 44361652dc (first red)
- `rimflow/selftest_router_sim.py`, 2026-12-07 21:57 UTC, ecd6466c62 (first red)
- `rimflow/selftest_run_peek.py`, 2026-12-07 22:25 UTC, 058f039205 (first red)
- `rimflow/selftest_detached_end_record.py`, 2026-12-08 08:28 UTC, bc10608f25 (first red)
- `rimflow/selftest_filing_gate.py`, 2026-12-08 08:28 UTC, bc10608f25 (first red)
- `rimflow/selftest_ticket_lane_advancing_list.py`, 2026-12-10 01:49 UTC, 6f7a3771d7 (first red)
- `rimflow/selftest_accept_route_down.py`, 2026-12-10 18:43 UTC, 1505ea3923 (first red)
- `rimflow/selftest_whole_jobs.py`, 2026-12-10 18:43 UTC, 1505ea3923 (first red)
- `rimflow/selftest_failure_class.py`, 2026-12-10 20:09 UTC, 6a0f12ef74 (first red)
- `rimflow/selftest_scene_judge.py`, 2026-12-10 20:09 UTC, 6a0f12ef74 (first red)
- `rimflow/selftest_exit_reasons_shown.py`, 2026-12-11 09:09 UTC, ff272a1f1d (first red)

### EVER RED OR CHEAP (9)

- `Utils/selftest_publish_small_lane.py`, 2026-12-04 16:32 UTC, bf05cc8fbc (first red)
- `rimflow/selftest_lane_sweep.py`, 2026-12-05 22:30 UTC, 75d61407c9 (first red)
- `rimflow/selftest_mod_owner_hold.py`, 2026-12-06 11:48 UTC, 44361652dc (first red)
- `rimflow/selftest_router_sim.py`, 2026-12-07 21:57 UTC, ecd6466c62 (first red)
- `rimflow/selftest_detached_end_record.py`, 2026-12-08 08:28 UTC, bc10608f25 (first red)
- `rimflow/selftest_filing_gate.py`, 2026-12-08 08:28 UTC, bc10608f25 (first red)
- `rimflow/selftest_report_cards.py`, 2026-12-10 00:58 UTC, 41ef11743f (first red)
- `Utils/selftest_steve_visit_feed.py`, 2026-12-10 16:49 UTC, b848ae23c8 (first red)
- `rimflow/selftest_build_match.py`, 2026-12-10 23:26 UTC, 476deec5ff (first red)

### NARROW OR CHEAP (23)

- `Utils/selftest_publish_small_lane.py`, 2026-12-04 16:32 UTC, bf05cc8fbc (first red)
- `Utils/selftest_game_version_guard.py`, 2026-12-05 02:47 UTC, 7fd2807b31 (red before in: door)
- `rimflow/selftest_control_settings.py`, 2026-12-05 22:30 UTC, 75d61407c9 (red before in: door)
- `rimflow/selftest_lane_sweep.py`, 2026-12-05 22:30 UTC, 75d61407c9 (first red)
- `rimflow/selftest_work_starters_census.py`, 2026-12-06 02:33 UTC, 4e4dacba9f (red before in: door)
- `rimflow/selftest_game_lock.py`, 2026-12-06 05:21 UTC, 344c06379e (red before in: door)
- `rimflow/selftest_control.py`, 2026-12-06 09:22 UTC, 20cfa704e1 (red before in: door, tip)
- `rimflow/selftest_mod_owner_hold.py`, 2026-12-06 11:48 UTC, 44361652dc (first red)
- `rimflow/selftest_launch_wait_and_deploy.py`, 2026-12-06 17:46 UTC, ef1da9ad6c (red before in: door)
- `rimflow/selftest_control.py`, 2026-12-06 21:27 UTC, cd9e959a30 (red before in: door, tip)
- `Utils/selftest_guiding_prose.py`, 2026-12-07 05:00 UTC, c110442ded (red before in: door)
- `rimflow/selftest_router_sim.py`, 2026-12-07 21:57 UTC, ecd6466c62 (first red)
- `rimflow/selftest_detached_end_record.py`, 2026-12-08 08:28 UTC, bc10608f25 (first red)
- `rimflow/selftest_filing_gate.py`, 2026-12-08 08:28 UTC, bc10608f25 (first red)
- `rimflow/selftest_game_lock.py`, 2026-12-08 19:55 UTC, 40b6c225df (red before in: door, tip)
- `rimflow/selftest_pipeline_control.py`, 2026-12-08 23:03 UTC, a79da69385 (red before in: door, tip)
- `rimflow/selftest_work_starters_census.py`, 2026-12-09 14:48 UTC, bf924e4eda (red before in: door, tip)
- `rimflow/selftest_control.py`, 2026-12-09 15:42 UTC, abc7f69a5b (red before in: door, tip)
- `rimflow/selftest_control.py`, 2026-12-10 03:39 UTC, 06a2aa26f0 (red before in: door, tip)
- `rimflow/selftest_work_starters_census.py`, 2026-12-10 03:39 UTC, 06a2aa26f0 (red before in: door, tip)
- `rimflow/selftest_tick_names.py`, 2026-12-10 03:57 UTC, 03486f5b2f (red before in: door)
- `rimflow/selftest_list_dispatch.py`, 2026-12-10 18:43 UTC, 1505ea3923 (red before in: door)
- `rimflow/selftest_work_starters_census.py`, 2026-12-10 21:14 UTC, 0df6aacd17 (red before in: door, tip)

### NARROW OR RED IN 3 DAYS OR CHEAP (9)

- `Utils/selftest_publish_small_lane.py`, 2026-12-04 16:32 UTC, bf05cc8fbc (first red)
- `rimflow/selftest_lane_sweep.py`, 2026-12-05 22:30 UTC, 75d61407c9 (first red)
- `rimflow/selftest_mod_owner_hold.py`, 2026-12-06 11:48 UTC, 44361652dc (first red)
- `Utils/selftest_guiding_prose.py`, 2026-12-07 05:00 UTC, c110442ded (red before in: door)
- `rimflow/selftest_router_sim.py`, 2026-12-07 21:57 UTC, ecd6466c62 (first red)
- `rimflow/selftest_detached_end_record.py`, 2026-12-08 08:28 UTC, bc10608f25 (first red)
- `rimflow/selftest_filing_gate.py`, 2026-12-08 08:28 UTC, bc10608f25 (first red)
- `rimflow/selftest_work_starters_census.py`, 2026-12-09 14:48 UTC, bf924e4eda (red before in: door, tip)
- `rimflow/selftest_tick_names.py`, 2026-12-10 03:57 UTC, 03486f5b2f (red before in: door)

### NARROW OR RED IN 3 DAYS (19)

- `Utils/selftest_publish_job.py`, 2026-12-04 16:32 UTC, bf05cc8fbc (first red)
- `Utils/selftest_publish_small_lane.py`, 2026-12-04 16:32 UTC, bf05cc8fbc (first red)
- `rimflow/selftest_true_reading_ring.py`, 2026-12-05 01:06 UTC, 9b620b5430 (first red)
- `rimflow/selftest_conductor_cards.py`, 2026-12-05 19:49 UTC, f6c2a3adf9 (first red)
- `rimflow/selftest_lane_sweep.py`, 2026-12-05 22:30 UTC, 75d61407c9 (first red)
- `rimflow/selftest_mod_owner_hold.py`, 2026-12-06 11:48 UTC, 44361652dc (first red)
- `Utils/selftest_guiding_prose.py`, 2026-12-07 05:00 UTC, c110442ded (red before in: door)
- `rimflow/selftest_router_sim.py`, 2026-12-07 21:57 UTC, ecd6466c62 (first red)
- `rimflow/selftest_run_peek.py`, 2026-12-07 22:25 UTC, 058f039205 (first red)
- `rimflow/selftest_detached_end_record.py`, 2026-12-08 08:28 UTC, bc10608f25 (first red)
- `rimflow/selftest_filing_gate.py`, 2026-12-08 08:28 UTC, bc10608f25 (first red)
- `rimflow/selftest_work_starters_census.py`, 2026-12-09 14:48 UTC, bf924e4eda (red before in: door, tip)
- `rimflow/selftest_ticket_lane_advancing_list.py`, 2026-12-10 01:49 UTC, 6f7a3771d7 (first red)
- `rimflow/selftest_tick_names.py`, 2026-12-10 03:57 UTC, 03486f5b2f (red before in: door)
- `rimflow/selftest_accept_route_down.py`, 2026-12-10 18:43 UTC, 1505ea3923 (first red)
- `rimflow/selftest_whole_jobs.py`, 2026-12-10 18:43 UTC, 1505ea3923 (first red)
- `rimflow/selftest_failure_class.py`, 2026-12-10 20:09 UTC, 6a0f12ef74 (first red)
- `rimflow/selftest_scene_judge.py`, 2026-12-10 20:09 UTC, 6a0f12ef74 (first red)
- `rimflow/selftest_exit_reasons_shown.py`, 2026-12-11 09:09 UTC, ff272a1f1d (first red)

## Door note

The door selects with the same functions, so a rule that cuts the tip check can cut the door too. The replay does not replay the door. One number: of 615 red checks in REFUSED publishes (one per publish and test), 500 were of a test with an earlier red in a record and 115 were first reds [measured]. EVER RED would have left those 115 to the tip check or the nightly.

## Tests that name no danger

Rule of `CLAUDE.md` §No limit without the danger it guards: a test states the harm it guards and the evidence that the harm happened. A text heuristic read the first 90 lines of each test file and its row: *harm* = a harm word (danger, harm, guard, regression, incident, defect, bug, breaks, refuses, loses...) or a `door_first` or `background` line in the row; *evidence* = a dated incident, a ticket id, a commit hash, "measured" or "instance". [guess ~60%: a text match, not a reading; a judge reads the list before any test goes.]

- Tests of the record whose file was read: 524 (2 files not found at HEAD: `rimflow/selftest_decider_contracts.py`, `rimflow/selftest_decider_check_runner.py`).
- Name a harm and cite evidence: 299. Name a harm only: 17. Cite an item or a date only (no harm word): 191. **Name neither: 17** (the list below).
- The two middle groups are in `tests.tsv` (column `danger_text`): harm only = `harm_no_evidence`, item or date only = `evidence_no_harm`.

| test | runs | tip reds | real reds | door runs | door red rows in refused publishes | nightly runs | nightly FAIL | tip-check hours |
|---|---|---|---|---|---|---|---|---|
| `rimflow/selftest_entrypoint_inventory.py` | 456 | 0 | 0 | 1717 | 0 | 6 | 0 | 1.60 |
| `rimflow/scene_size_tree_check.py` | 381 | 1 | 0 | 1870 | 0 | 7 | 0 | 0.18 |
| `Utils/art/selftest_standin_shadowed.py` | 154 | 0 | 0 | 282 | 0 | 7 | 0 | 0.12 |
| `Utils/modcheck/selftest_launch_gate.py` | 295 | 0 | 0 | 1024 | 4 | 7 | 0 | 0.10 |
| `rimflow/selftest_easy_spot_stop_reaches_run.py` | 91 | 0 | 0 | 148 | 0 | 7 | 0 | 0.09 |
| `rimflow/selftest_seat_restart_send_again.py` | 196 | 0 | 0 | 103 | 0 | 7 | 0 | 0.06 |
| `rimflow/selftest_wake_reads_once.py` | 165 | 0 | 0 | 70 | 0 | 7 | 0 | 0.05 |
| `Ignition/selftest_ignition_range.py` | 23 | 0 | 0 | 25 | 0 | 1 | 0 | 0.01 |
| `Utils/selftest_scene_range.py` | 31 | 0 | 0 | 59 | 0 | 1 | 0 | 0.01 |
| `UtilityCreatures/selftest_utilitycreatures_range.py` | 30 | 0 | 0 | 33 | 0 | 1 | 0 | 0.01 |
| `Utils/selftest_publish_one_setting_selects_few.py` | 109 | 0 | 0 | 249 | 7 | 7 | 0 | 0.01 |
| `Utils/selftest_scene_identity_ignores_ledger.py` | 18 | 0 | 0 | 37 | 0 | 7 | 0 | 0.01 |
| `Utils/selftest_finish.py` | 54 | 0 | 0 | 45 | 0 | 7 | 0 | 0.01 |
| `rimflow/selftest_scene_judge.py` | 18 | 2 | 1 | 32 | 0 | 7 | 0 | 0.01 |
| `rimflow/acceptance/step3b_stage_view_accept.py` | 48 | 0 | 0 | 45 | 0 | 7 | 0 | 0.00 |
| `Utils/selftest_walk_order.py` | 8 | 0 | 0 | 6 | 0 | 1 | 0 | 0.00 |
| `rimflow/acceptance/step4_shape_accept.py` | 14 | 0 | 0 | 9 | 0 | 7 | 0 | 0.00 |

For comparison, **374 of 526 tests never went red in any record** (tip check, door refusal, nightly) and used 99 of 279 tip-check hours; 13 of them state no harm and no evidence by the heuristic.

## What I could not measure

**The door.** The replay covers the tip check only; the door's own selection per publish is in its record, but a replay of the door needs the rule inside the door's budget fit. **History before 2026-12-03/04.** The record holds 6.9 days; RED IN 30 DAYS cannot be told from EVER RED, and a test that went red only before 12-04 reads as never red (COULD NOT LOOK: the refresh reds and the nightly keep only their newest state or start on 12-05). **Reads of the past.** NARROW READS uses the door-reads store of 2026-12-11 and `door_first` rows of `HEAD` for every landing, so it looks forward in time and its row is optimistic; the store keeps only the newest green trees of each test and has no history. **The culprit commit.** A real red is charged to the landing of its pass; a range of several commits does not say which commit caused it (the tip check's break search is not in the record). **Carried checks** are rebuilt from the previous landing on the same base; 35 of 706 landings differ from the journal's `selected` (see NOW against the record). **The nightly's catches.** The nightly's record starts 2026-12-05 and holds 37 FAIL lines; the replay does not test what the nightly would have caught of the reds that a rule leaves to it. **Danger and evidence** are a text match; a first-ever red cannot be predicted by any history rule, and no rule here uses a test's danger statement as the reason to keep it. **Seconds** are the recorded seconds at the landing and move with machine load (the record's seconds include contention at 3 to 6 at a time).

## Faults on the path

None with a known fix met. [measured] One reading to know: the journal's `selected` counts the checks that a pass carries; the tip check's record lists only the checks that ran, so the record alone under-counts the selection of a landing after a held red (630 landings equal before the carry is added back, 671 after; 92 landings ran nothing).

## Make the table again

```
python3 design/specs/2026-12-11-tests-earn-their-place/replay.py replay --inputs design/specs/2026-12-11-tests-earn-their-place/inputs --repo . --record <tip-check record.jsonl> --out design/specs/2026-12-11-tests-earn-their-place
```
`inputs/` holds the compact records (`passes.jsonl` from the journal, `door_tests.json` and `door_refused_reds.jsonl` from the door's logs, `nightly.json`, `reads.json.gz` from the door-reads store); `replay.py extract` and `extract-reads` make them from the raw records. The record is read from the path given (default `~/rm/tip-check/record.jsonl`), cut at `--until` (default: the last row of the brief). `tests.tsv` holds every test's numbers.
