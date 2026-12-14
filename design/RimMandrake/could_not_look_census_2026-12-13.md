# Why live checks came back "COULD NOT LOOK": a census of the rows, 2026-12-13

You asked for a deep dive into this. The work was done on the direct line
RIMMANDRAKE_STOP_GAME_TIME_ON_READINGS_THAT_CANNOT_COUNT.

Words used below:
- **The lane**: the queue that sends test jobs to the two SteveDesktop games (Steve1, Steve2) on its own.
- **A visit**: one in-game acceptance pass of a mod version; its rows are in `version/in_game/visit_<N>/rows.jsonl`.
- **The visit's driver**: the run that holds an Archmagi or Steve game for the visit and runs its checks one by one.
- **A tier**: the exact mod list a check must run on (all five expansions plus the mods the check needs), built by
  `modset_builder.py`. A visit counts a row only when the game ran that list.
- **A modcheck chain**: a group of scenes that the older test runner, modcheck, runs on a mod list it composes itself.
- **The filler**: the part of the lane that fills an idle Steve game with guard runs (regression checks), not visit work.

## What was read

- Every `rows.jsonl` of every in-game visit of every mod (`design/concepts/*/version/in_game/visit_*/rows.jsonl`),
  read on 2026-12-13 at about 5 PM PST: 2,868 rows. 496 of them are COULD NOT LOOK. (The Conductor's count earlier the
  same day was 2,646 rows and 488 COULD NOT LOOK; rows were added since.)
- A COULD NOT LOOK row means a game ran, or tried to run, a check and got no reading that counts. A COULD NOT LOOK
  row decides nothing, so each such row is game time spent for no answer.
- The lane's own record of finished jobs (`/mnt/d/ClaudeWork/rimmandrake/testq/done/`, 2,093 jobs) for game time and
  for each job's source commit.
- The census script is `design/RimMandrake/could_not_look_census_2026-12-13.py`, run from the repo root. With no
  argument it prints the table below. With `--lane` it prints the lane numbers of this page (87 jobs and 23.4 hours,
  203 repeats, 95 of 246 reruns) from the finished-job records.

## The two big causes were the lane's own design, not the mods

1. **The lane ran checks for a visit on a mod list that no visit counts (111 rows).** For an open visit, the visit
   feed (`src/RimMandrake/Utils/testq/visit_feed.py`) sent the check's modcheck chains to a SteveDesktop game. A chain
   job loads modcheck's own mod list, which is no tier. So every row came back COULD NOT LOOK, after the game ran the
   scenes. The visit's own driver then ran the same checks again on the right list. A program already
   knew these rows could not count (it wrote the reason on each row), but it knew only after the game time was spent.
   The fault was written down on 2026-11-24 in `design/specs/2026-11-24-stage-six-checks-to-steve/polish.md` and
   nobody fixed it. Game time spent on these jobs: 87 jobs, 23.4 hours of a Steve game, 2026-11-24 to 2026-12-12.
2. **The lane ran the same check again on the same build after it could not look (203 rows).** Of the 308 lane rows
   that are not chain jobs, 203 are the same check run again on the same mod commit. The feed waited a while and then
   sent the check again, every time. The filler has had a rule against this since 2026-11-29
   (`repeat_guard.done_hold`); the visit feed did not. These 203 rows cut across the causes of the table below; they are
   not a row of it.

## What now holds (each part has a test seen red and then green)

- **A visit job is refused at submit unless it runs on a tier.** `testq.py submit` (the job schema) refuses a job that
  names a visit and selects chains, rows or an item. Only a `checks` job, which loads the check's own tier, can feed a
  visit. The worker on SteveDesktop checks the same schema, so an old queued job is refused there too. Why refuse and
  not give it the tier's list: a modcheck chain picks its own list, the job schema does not let a chain job take a
  tier, and many of these checks (Pyrelands, Graffiti) name no tier at all. The visit's driver already runs them on
  the right list.
- **A chain-only check is the visit driver's.** The dispatch tick's reading of open visits
  (`maturation_dispatch.ingame_testq`, the `ingame_testq` block of the dispatch `reading.json`) no longer offers such a
  check to the lane. The reading lists the check in `bridge_checks`, the checks the visit's driver owes, until a row
  that counts exists. Before, 41 Pyrelands visit 2
  checks read as "waiting for the lane", and the alarm for a visit with no driver could not see them.
- **A look check is never sent to the lane.** A check named in the mod's `version/judge_look_scenes.json` needs a
  fresh judge beside the game, and a lane job starts no judge. Such a check now gets no lane block, and a submit of it
  is refused. This took 5 checks off the lane (GimmeSomeSlack 2, Graffiti 2, WreckedMachines 1).
- **A check that could not look waits for a change.** After a run that ended and could not look, the feed holds the
  check. A commit releases the check: to the mod's source folder, its validation walk page
  (`design/validation_walks/`), the test harness or the bridge companion.
  On the finished-job records there were 246 reruns after a lane COULD NOT LOOK. In 95 of them nothing the check reads
  had changed, so they would now be held. The other 151 followed a real change. 95 is fewer than the 203 above because
  here a harness or companion commit also counts as a change, and the 203 count only the mod's own commit.
- **A COULD NOT LOOK row names its cause.** `maturation.py visit-row` and `live-row` now copy the cause into `detail`
  when the writer put it in another field (reading, error, why, observed, note, spoiled_by, unrepaired), and refuse a
  row that names no cause.
- Found on the way and fixed: `testq_blocks.py check`, which a nightly selftest runs, crashed on DirectSun (a concept
  with no mod folder of its own), so the check that the lane blocks are current had not run.

## The census

"Later counted" is how many of the checks it hit have a row that counts after it in the same visit (the cause did not
stop them for good). "Still newest" is how many checks still have this as their newest row.

| cause | rows | mods | last seen | checks hit, later counted, still newest | what was done |
|---|---|---|---|---|---|
| Lane ran a visit check as a modcheck chain, on no tier's list | 111 | Pyrelands 69, WreckedMachines 24, FlowWorks 18 | 2026-12-12 | 111, 72, 39 | Fixed: refused at submit; the reading gives these checks to the visit's driver. |
| Check needs a judge's look; no judge ran | 80 | GimmeSomeSlack 71, Graffiti 5, WreckedMachines 2, FlowWorks 1, Pyrelands 1 | 2026-12-13 | 13, 8, 4 | Fixed for the 5 checks the judge-look files name. GimmeSomeSlack `sc_look_menu_icons` and `sc_pole_south_of_tree` (27 rows) are in no judge-look file, so the lane still takes them; the new wait-for-a-change stops their repeats. The 16 rows by drivers are right and stay: they say the look is owed, and a judge decides it beside the game. |
| FlowWorks staging: a game tool refused the scene's call (screenshot timed out 31, companion refused undeclared arguments 20, destroy_batch never removes pawns 15, 1 other) | 67 | FlowWorks 67 | 2026-12-11 | 13, 13, 0 | Stopped. 271d320d4c (2026-12-07) repaired the scenes' bridge calls (the undeclared arguments and destroy_batch). The 31 screenshot timeouts, on Steve1 2026-12-07, stopped after that day; no commit found names their fix, and 9e77f13f2b only makes a later timeout say why. The last row (2026-12-11) is a different fault: `set_work_priority` refused because Mining is off for that pawn; one row, the check counted later. |
| FlowWorks staging check did not pass ("rows not all PASS") | 34 | FlowWorks 34 | 2026-12-09 | 16, 16, 0 | Already repaired: the same staging faults seen through the scene's own assert; every check counted later. |
| Site not usable (hostiles on the map, map not fresh, site hold refused) | 28 | GimmeSomeSlack 13, Pyrelands 13, FlowWorks 2 | 2026-12-12 | 17, 16, 1 | Stays: this is the site check doing its job (a dirty site would give a false verdict). Its repeats on an unchanged build are now held. |
| One part of a multi-part proof read UNMEASURED (for example the multilink one-frame read, 8 runs on one build) | 25 | GimmeSomeSlack 20, FlowWorks 5 | 2026-12-12 | 7, 7, 0 | Already repaired (every check counted later). The repeats on one build are what the new hold stops. |
| GimmeSomeSlack gravship staging refused (keep-wires setting scenes) | 24 | GimmeSomeSlack 24 | 2026-12-10 | 3, 3, 0 | Already repaired: no row since 2026-12-10; every check counted later. |
| The proof wrote no row of the check's name | 22 | GimmeSomeSlack 22 | 2026-12-12 | 5, 5, 0 | Already repaired: every check counted later. |
| A modal dialog stopped the clock (a faction dialog stayed open) | 14 | Pyrelands 14 | 2026-12-07 | 6, 6, 0 | Stopped after 2026-12-07; every check counted later. No commit found names the fix for the lane's Pyrelands site. |
| No Player.log where the check looked on SteveDesktop | 14 | Pyrelands 14 | 2026-12-10 | 1, 1, 0 | Already repaired: the check counted later; no row since 2026-12-10. |
| DirectSun reading unreadable (camera state, glow grid, rice rates) | 10 | DirectSun 10 | 2026-12-11 | 3, 0, 1 | Stays with DirectSun's own line: these rows were classed and sent back for repair on 2026-12-11 (2597d82657); visit 2 has no rows yet. |
| A FlowWorks proof that reads no game state (its pass says nothing) | 10 | FlowWorks 10 | 2026-12-07 | 5, 5, 0 | Right, and stays as history: the driver classed the proof as unable to decide; every check counted later by another run. |
| A proof class missing from the game's DLL (`RM_FirefoamAimProof`) | 9 | Pyrelands 9 | 2026-12-07 | 1, 0, 1 | Stays as history: the check `P_firefoam_aim` is not in Pyrelands' current test table. Its 9 runs were on one build, which the new hold stops. |
| The run was damaged mid-way (a colonist downed, a colony off the map, an earlier part failed) | 9 | Pyrelands 9 | 2026-12-11 | 9, 3, 1 | Stays: the harness correctly refused to read a damaged run. |
| Row with no cause in any field | 7 | FlowWorks 7 | 2026-12-10 | 4, 4, 0 | Fixed: a COULD NOT LOOK row with no cause is now refused. (60 more rows had an empty `detail` but a cause in another field; the writer now copies it in.) |
| Causes under 8 rows each (a safe_advance stop or timeout 7, no tick ran 4, check removed 3, no Archmagi game free 2, a test pawn lost 2, screenshot timeout 2, a save missing 2, stopped by its driver 2, WSL receipt timeout 1, other 7) | 32 | several | 2026-12-13 | - | Not worked one by one (under the 8-row line). |

Each row fits one cause only: the first rule of the census script that its cause text matches. "Lane" rows are
written by `testq/visit_rows.py`; the rest by a visit's driver.

## What is still open

- The visit feed (`visit_feed.py`), the Steve idle alarm (`steve.idle_with_takeable_min` in `ops_watch.py`) and the
  tick sweep (`tick_sweep.py`) read only chain checks before. All three now read the checks that run on their tier,
  because the dispatch reading offers no chain check to the lane any more.
- Two GimmeSomeSlack look checks (`sc_look_menu_icons`, `sc_pole_south_of_tree`) need a judge-look entry with capture
  rects before the lane leaves them alone; written in `design/specs/2026-11-24-stage-six-checks-to-steve/polish.md`.
- None of this is seen live yet. The first live readings are the next visit job the feed sends, and the next dispatch
  reading after the dispatch clone (`/home/mandrake/rm/dispatch`) pulls this commit.
