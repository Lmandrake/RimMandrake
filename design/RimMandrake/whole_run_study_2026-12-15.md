# Whole live-test runs studied for wasted time, 2026-12-15

Line `RIMMANDRAKE_STUDY_WHOLE_LIVE_TEST_RUNS_FOR_WASTED_TIME_AND`, seat BENCH, on the Conductor's brief from the user's
words of 11:04 PM PST 2026-12-14: "That five hour run is a RIPE candidate for a test study to reduce wasted time,
waiting, in game advancement that could be replaced by simpler testing, etc. I think we need to do that for ALL the
mods."

Status: complete. The five-hour run was still running when this was written; its Part 1 numbers stop at 10:56:45 PM.

Each number says MEASURED (with its source), COUNT (read in the source code), GUESS, or `unknown`. A missing record is
"could not look", never a zero. Times are PST. Nothing in this run changed a test or a verdict.

Builds on: `live_test_time_2026-12-14.md` (where a visit's wall goes, by bucket), `waste_scan_2026-12-14.md`
(thrown-away and repeated work), `live_test_waste_review_2026-12-14.md` (the live-test code read for waits; the
`live_wait_lint.py` publish check). This page studies whole RUNS as they happened, and for each live check whether the
game clock is needed at all.

## Ranked changes, across all mods

Ranked by the largest seconds figure in the row (per visit of the mod, except where the row says per rehearsal). Rows
overlap (rank 1 with ranks 2 and 9; rank 8 with rank 9), so the figures do not add. "Moves a verdict" says whether the
cheaper test could read differently from today's; the proof reading is what would show it does not. Rank 8 is already
on main; the rest are proposals (this run changed no test and no verdict).

| rank | change | where | seconds saved | moves a verdict? | the reading that proves the cheaper test agrees |
|---|---|---|---|---|---|
| 1 | Play long-clock scenes at the fastest speed once their comparison agrees | UtilityCreatures `left_to_nature`, `whole_season`, `command_yard`; every mod still at speed 1 (Ignition, LeaningScrub, Pyrelands) | per visit, UC: about 5,650 (`left_to_nature`, GUESS: 373,000 ticks at 60/s against 553 s MEASURED), 1,523 (`whole_season`, MEASURED 1,685 against 162), 569 (`command_yard` clock, MEASURED 636 against 67). Ignition played 5,317 s of clock at speed 1 in one run (MEASURED) | yes, if the game's logic depends on frames or on chance; that is the comparison's question | one run at speed 1 and one at the fastest speed with the same random state (`s.run(rand=...)`), traces identical tick by tick (`scene.py compare`), then every claim equal |
| 2 | Raise the nature frequency for the acts' existence claims (about 35,000 ticks instead of 373,000) | UtilityCreatures `left_to_nature`, `whole_season` | per visit, about 3,600 at speed 1, about 320 at Ultrafast (GUESS) | yes: the act mix may change; `T_RATE_READING` keeps its two-day window at the shipped frequency | every staged act kind seen at both settings on 3 runs, the same "no change outside the pen" |
| 3 | Read the first rise of study and research progress, or its rate, instead of playing the quarter days to completion, where the bar's words allow | WreckedMachines `sc_second_study`, `sc_forge_plasteel`, `sc_levels_do_their_work`, `sc_carry_wreck_home` | per rehearsal, up to 3,240: one rehearsal played 178 runs of 15,000 ticks (44 game days) in 3,240 s of clock at Ultrafast, about 820 ticks/s (MEASURED, `20261214T030556`); the readers' per-check GUESSes add to about 300 | yes where the bar says "over days" (a bar change is the Conductor's) | on one rehearsal, the completion tick from the first quarter-day's rate equals the live completion within one step |
| 4 | Keep a rehearsal's readings when only its last site check fails on churn the scenes made (grass that sprouted; a mote and a log of a felled tree) | `scene_range.py` site check at restore; each mod's `range.json` churn | per thrown-away rehearsal, 1,486 to 1,923 (MEASURED twice in Part 1) | no: the claims were already read | the declared churn names exactly the things the failing records' SITE faults name, and a rehearsal with it saves |
| 5 | Skip the 4,200-tick weather settle where the claim reads a weather-keyed function (about 24 settles) | LeaningScrub `weather_plain`, `home_wind` | per visit, about 1,680 (GUESS) | only if the value depends on the lerp | the reading at +0 and +4,200 ticks agrees on each weather (0.1 degree; the same weight) |
| 6 | Read the rot onset from the def instead of waiting up to 270,000 ticks | Pyrelands `P_scorchfruit_spoils` | per visit, about 1,320 (GUESS from a source comment of 2026-10-12, not re-measured) | no, if the def read equals the live onset | the def's rot days equal the live rot-onset tick in one 250-tick sample around it |
| 7 | Settle once per weather and stop positive arms at the first flee; stop trials at arrival; read the wind bearing from geometry | LeaningScrub `sc_scent`, `sc_hollow`, `sc_wind_plain` | per visit, about 630, 580 and 490 (GUESS each) | no, if the outcome at the stop equals the full window's | per-arm flee yes/no and per-trial pass/block equal on 3 cohorts; a planted wrong bearing fails |
| 8 | Drive every scene from main: the 0.3 s before each run's first status read, and a 0.48 s gap per run (GUESS: the game-health process list), are gone since `e8713f865e` | the scene library (`scene.py` `_wait`, `scene_world.py` `game_health`); every scene-library visit | per visit, about 470 for `command_yard` (196 + 267 MEASURED of a 705 s Ultrafast visit; 186 GUESS + 284 MEASURED of a 1,289 s speed-1 visit); about 0.78 x the runs of a visit elsewhere (GUESS: about 540 for a DirectSun forest visit of 690 runs, about 840 for a WreckedMachines rehearsal of 1,074 runs, MEASURED count `20261214T030556`) | no: the game is paused between runs | one visit before and after on the same save: identical traces and claims; wall down by about 0.78 s per run |
| 9 | One `s.run` until the in-game condition (`pawn.job` probe, or the command's own state) instead of about 490 polls of 5 and 20 ticks | UtilityCreatures `command_yard` (`validation.py` 1028 to 1041 and `finish`) | per visit, about 490 on the old code (MEASURED per-run cost x COUNT of runs), about 120 after rank 8 (GUESS) | no: the game checks the condition every tick, finer than a 5-tick poll | rope-wait and training-pause readings equal on 5 visits |
| 10 | Batch the 17 quiet settings rows into one rebuild; read the still sun at four clock values by a time jump | DirectSun `sc_settings_each_off`, `sc_sun_stands_still` | per visit, about 216 and 150 (GUESS) | no, if each row's reading after the shared rebuild equals its own | batched and one-at-a-time runs read the same per-row values; sun elevation equal within 0.01 |

The five-hour compare runs on a clone at `1d862df236`, which still pays rank 8's two waits in every run. So the time
each Ultrafast visit takes there, and the seconds per visit that the compare will record as the saving of the fast
speed, both carry about 0.78 s per run that main no longer pays: they are not the times a visit takes on main.

Smaller, per visit (GUESS unless marked): FlowWorks `sc_pawn_height` (cap 12,100 ticks to about 400) about 178 s, can
move a verdict (it reads sink every tick on a walk); WreckedMachines `sc_forge_plasteel` about 150 s; GimmeSomeSlack: merge
the two gravship flights about 72 s (MEASURED 71.0 and 72.3 s a flight; can move a verdict), batch `jawa/mod_settings_fields`
40.9 s (MEASURED; cannot); Graffiti `sc_tribute_memorial` about 40 s. For GimmeSomeSlack, ExplosiveKnockback's Python
scenes and Graffiti the readers found that calls and map making, not ticks, are the cost: a whole GimmeSomeSlack
`proof_all` is 323.6 s with 41.6 s of clock (MEASURED); a Graffiti chain is 69 to 95 s of map and setup with or without
ticks (MEASURED).

Per run, not per visit (MEASURED): judge looks that wait for the machine's load line (FlowWorks' costliest run, 15,228 s;
UtilityCreatures' run `read-utilitycreatures-build-1796932473`, 7,889 s of look retry loops), owned by the judge loop's
start checks; waits for a game (ExplosiveKnockback's costliest run 6,523 s; WreckedMachines' between about 4,300 and
37,060 s, Part 2), the first-come queue `game_lock.py wait`
landed 12-14 5:06 PM (`3b16ee8ca5`); a wrapper script that goes on after a failed step (Part 1, 248 s).

**How the 603 live checks fall.** (a) offline, no game: 19 (6 of them UtilityCreatures checks that are already offline
selftests listed at stage 6). (b) in game, no clock: 209. (c) in game, a short advance: 317. (d) today's advance is
needed: 58. 218 checks destroy and rebuild their site on a saved map that already holds it (GimmeSomeSlack 164,
ExplosiveKnockback 54); for 45 checks, whether the site is rebuilt is unknown.

## Part 1: the five-hour run

**The run.** Unit `rm-detached-bench-rimmandrake-compare-live-scenes-at-speed-1797299122` (line
`RIMMANDRAKE_COMPARE_LIVE_SCENES_AT_SPEED_1_AND_AT_THE`), Sonnet, started 5:45:51 PM on SteveDesktop, driving ArchSmall
on Archmagi through ssh from a helper clone `/home/mandrake/rm/scratch/UNKNOWN/SCENE_SPEED` at `1d862df236`. Its
question: do UtilityCreatures' four range scenes read the same at Ultrafast as at speed 1? Its plan: build the standing
save (`range_live.py rehearse`), then `scene_speed.py compare --n 5`: each scene 5 times at each speed, 40 visits, each a
process of its own. It was still running when this page was written (read, never stopped).

**Sources (all MEASURED).** Its transcript (`310f18a1-15cd-4c1c-a441-dc07eb7c2c7a.jsonl` on SteveDesktop); the split
record `D:\ClaudeWork\rimmandrake\scratch\bridge_split.jsonl` (one row per bridge client process, game `b` =
ArchSmall); the per-call log `bridge_calls.jsonl` and `.1` (21:54 to now only); the scene traces
`D:\ClaudeWork\rimmandrake\scratch\scene_runs\20261214T18*..T22*_script_ArchSmall_*\trace_*.jsonl` (one file per
`s.run`: speed, start and end tick, start and end monotonic second); `scene_speed/rehearse.out`, `rehearse2.out`.

### Timeline, 5:45:51 PM to 10:56:45 PM (18,654 s, the run as it stood when the user named it)

| # | phase | wall s | game clock running | game held, paused under our calls | loads, restarts | wait for game or lock | outcome |
|---|---|---|---|---|---|---|---|
| 1 | 5:45:51 read code, fix 9 faults of UC's live gate (test code), publish twice | 727 | 0 | 0 | 0 | 0 | landed |
| 2 | 5:57:58 helper clone on Archmagi, `game-repair` deploy, small-list tier, launch ArchSmall | 241 | 0 | 0 | 137 | 0 | game up |
| 3 | 6:01:59 rehearsal 1 at speed 1 (first make of the standing save) | 2,939 | 2,230 (490 runs, 133,567 ticks) | 699 | 9 | 0 | INCOMPLETE: `left_to_nature` staging HARNESS fault (Cypress cannot grow on Soil) |
| 4 | 6:51 fix the tree kind, publish | 241 | 0 | 0 | 0 | 0 | landed |
| 5 | 6:55:00 rehearsal 2 at Ultrafast | 1,486 | 358 (918 runs, 272,453 ticks) | 1,122 | 6 | 0 | all four scenes read; no save: SITE fault, a new `Plant_Grass` |
| 6 | 7:19:57 `run_all.sh` went on into the compare after the failed rehearsal; killed | 248 | 192 (41 runs) | 54 | 2 | 0 | thrown away |
| 7 | 7:24 dead session and armed calm profile cleared; churn declared and published; rehearsal 3 refused at once (rc=2) | 117 | 0 | 6 | 1 | 0 | lesson filed |
| 8 | 7:26:02 rehearsal 3 at Ultrafast | 1,923 | 566 (1,166 runs, 452,533 ticks) | 1,351 | 6 | 0 | all four scenes read; no save: SITE fault at restore, a new `Mote_Text` and `WoodLog` |
| 9 | 7:58 settings reads, range.json copied | 65 | 0 | 0 | 0 | 0 | |
| 10 | 7:59:10 rehearsal 4 at Ultrafast, under `game_lock.py run` | 1,968 | 629 (1,239 runs, 507,998 ticks) | 1,333 | 6 | 0 (taken at once) | COMPLETE: standing save `RM_Range_UtilityCreatures` written |
| 11 | 8:32:07 compare, `command_yard` visits 1 to 8 (speed 1 and Ultrafast alternating) | 8,619 | 2,791 | 5,812 | 16 | 0 | no verdict yet (a scene's verdict is written after its 10th visit) |
| | **all** (the rows; about 80 s more lies in short gaps between processes) | **18,654** | **6,766 (36%)** | **10,375 (56%)** | **183 (1%)** | **0** | |

Outside any game process: 1,467 s (phases 1, 2, 4, 9 and the gaps between processes). Of it, deploy and launch are
137 s (in the loads column); the other 1,330 s are four publishes (505 s, some of them while a game process also ran),
reading and fixing test code, and the model's own turns (837 s over the whole transcript, `time_split.py`, partly while
a game process ran). UNREAD: none of the wall; the
split of the "paused" column into its parts is MEASURED for two visits only (below) and carried to the rest as a GUESS.

**One visit, call by call (MEASURED, `bridge_calls.jsonl`).**

| visit | wall s | `s.run` calls | ticks | game clock s | 0.3 s first-status wait | gap between two `jawa/static_call` (GUESS: the per-run game-health process list) | 15 to 17 bridge calls per run | rest |
|---|---|---|---|---|---|---|---|---|
| `command_yard`, Ultrafast, 10:45 PM | 705 | 619 (292 of 5 ticks, 200 of 20, 122 of 250, 5 others) | 38,261 | 67 | 196 (median 0.302 s each) | 267 (median 0.481 s each) | 114 | 61 |
| `command_yard`, speed 1, 10:23 PM | 1,289 | 621 | 37,536 | 636 | about 186 (GUESS: 621 x 0.30) | 284 (median 0.488 s each) | 164 | the rest polls a running clock |

The first wait is fixed on main by `e8713f865e` (8:39 PM, 7 minutes after the compare started on the older clone):
`FIRST_POLL_S = 0.02`. The second is most likely (GUESS: same place in the run, same order of size) the per-run
PowerShell process list that the same commit reads once while the game reads healthy (`game_watcher.read_known`; 0.82 s
per run on DirectSun's herd watch). The compare's
40 visits keep paying them: about 0.78 s of every `s.run`, 66% of an Ultrafast `command_yard` visit.

**What the rest of the compare will take (GUESS from MEASURED parts).** `command_yard`: 2 visits left, about 2,000 s.
`left_to_nature`: about 373,000 ticks per visit (MEASURED in rehearsal 4); at speed 1 (60 ticks/s, MEASURED) that is
about 6,200 s of clock per visit if it runs to its cap (it stops earlier when every awaited act is seen after its
two-day window, at least 120,000 ticks = 2,000 s), x5, plus 5 x 553 s at Ultrafast. `whole_season`: 5 x 1,685 s at speed
1 and 5 x 162 s at Ultrafast (MEASURED in the rehearsals). `settings_page`: about 10 x 10 s. Left: about 25,000 to
46,000 s (7 to 13 hours) after 11 PM. The "five-hour run" is on course for 12 to 18 hours.

### The three questions

**1. How much of the wall time was needed to answer its question?** At most 3,420 s of game clock (18% of 18,654 s): the
standing save's one complete make (629 s of clock) and the compare's clock so far (2,791 s). With the bridge calls and
loads around that clock, about 5,200 s (28%, GUESS). Not needed: the three failed rehearsals and the killed compare
(6,596 s, 35%, MEASURED); in the complete make and the compare, the per-run waits that main no longer has (6,825 runs x
about 0.78 s = about 5,320 s, 29%, GUESS from the two measured visits' medians). The rest, about 1,540 s (8%), is setup,
publishes and the model's turns. By 10:56 PM no scene had a verdict.

**2. The cheapest design that answers the same question.** Speed cannot change a reading taken while the game is paused
at an exact tick (every `s.run` ends paused at its tick, `scene.py` `_play`) unless the game's own logic depends on frames
or on chance. So: (a) run on main (the two per-run waits gone): a `command_yard` visit about 820 s at speed 1 and about
240 s at Ultrafast (GUESS: MEASURED visit minus MEASURED waits); (b) run each scene once at speed 1 and once at Ultrafast
with the speed-1 run's random state (`s.run(rand=...)`, scene.py; needs the RunUntil hand) and compare the traces tick
by tick (`scene.py compare`, `scene_compare.py`): identical traces are AGREE, else the first tick where they part names
the cause; five runs a side only for a claim that is chance by design and only if the pinned pair parts; (c) order the
scenes by what they decide per second: `command_yard` (most steps) and `whole_season` (most clock per claim) first.
Cost: one speed-1 pass of the four scenes, 4,200 to 8,400 s of clock (the range is `left_to_nature`'s 120,000 to 373,000
ticks), one Ultrafast pass about 770 s, the save once: about 1.7 to 2.9 hours against 12 to 18 (GUESS). The Direct Sun
sitting's measure points the same way: one scene alone took 37 s against 19 minutes through `range_live.py rehearse`.

**3. Which waits were ours?**
- The fixed 0.3 s before each run's first status read: about 2,830 s in the window (GUESS: 9,440 runs x 0.30, of
  which 3,854 runs in the failed rehearsals; MEASURED 196 s in one visit). Fixed on main, not in the clone the compare runs.
- The 0.48 s gap between two `jawa/static_call` in each run (GUESS: the game-health process list): about 4,530 s
  (GUESS: 9,440 x 0.48; MEASURED 267 s in one visit). Fixed on main if the GUESS holds; not in the clone.
- 15 to 17 bridge calls around each run (MEASURED: 10,392 calls for 619 runs): two `run_until` (start, status), two
  `site_census`, two `quiet_site`, `list_pawns`, `get_game_info`, three bridge-status reads, two `session`, two
  `static_call`: 114 to 164 s per visit (MEASURED). `d78fb555d3` removes one status read.
- Three whole rehearsals made again (6,348 s, MEASURED). Not a rebuild of a map a standing save held: every make was the
  first (`range_saves.json`: `first_make`, "no standing save of this mod"). Two of the three had read all four scenes
  and were thrown away by a SITE fault on churn the scenes made themselves (grass that sprouted; a mote and a log from a
  felled tree), found only at the end of the rehearsal.
- A wrapper: `run_all.sh` ran the compare after the rehearsal failed (no stop on its exit code): 248 s, then about 2
  minutes to clear the dead session.
- The model's own polling (15 calls of about 110 s between 6:01 and 6:29, then waits of 25 to 55 minutes): turns and
  tokens, not wall (the game ran meanwhile).
- The null runs before and after each visit play at speed 1 whatever the visit's speed (2 runs, 500 ticks, about 8 s
  per visit, MEASURED): `range_scenes.py` `RangeScene.call` sends `jawa/safe_advance` to `session.run(..., speed="Normal")`.
  Small, but the fast arm is not wholly fast.

## Part 2: per mod

### How each mod's costliest run was chosen and split

The run list is `live_test_time_2026-12-14/runs.json` (176 live-testing runs of the 7 days to 2026-12-14 4 PM). Each
run's transcript was split by `live_test_time_2026-12-14/time_split.py` (`whole_run_study_2026-12-15/per_run.py`); the
costliest is the one with the most wall in game-facing buckets (live calls, ad-hoc drivers, waits for a game, game
start and stop, judge looks). Where the scene library ran, its traces give the game clock (MEASURED,
`whole_run_study_2026-12-15/scene_runs_clock.py`: one trace per `s.run`, counted when its folder starts inside one of the
run's own tool calls on the run's game). "UNREAD" is a live call whose output printed no split; it is never put in a
bucket by guess. Wall is the run's own time; a session resumed later (gap over 15 minutes with no call open) is left out.

| mod | costliest run (unit tail) | dates | run wall s | game clock (traces) | UNREAD live | wait for a game | loads, restarts, deploys | model thinking | other work |
|---|---|---|---|---|---|---|---|---|---|
| DirectSun | `drive-directsun-in-game-visi-1797120349` | 12-12 4:06 PM to 12-14 11:51 AM | 44,951 | 16,273 (13,135 runs, 4.50 M ticks, 97% at Superfast) | 41,326 (the clock is inside it) | 11 | 616 | 1,240 | 1,754 |
| ExplosiveKnockback | `drive-explosiveknockback-in-1797169684` | 12-13 5:48 to 8:43 AM | 10,497 | could not look (no trace in its calls) | 244 | 6,523 (62%) | 637 | 1,324 | 1,589 |
| FlowWorks | `write-and-stage-flowworks-wa-1796984626` | 12-11 2:24 to 8:02 AM | 20,297 | could not look | 2,268 | 0 | 312 | 1,342 | 16,252 (judge looks 15,228) |
| GimmeSomeSlack | `drive-gimmesomeslack-in-game-1797082582` | 12-12 5:37 to 11:05 AM | 19,712 | could not look (proof route, no traces) | 2,361 | 288 | 922 | 1,819 | 14,280 (ad-hoc batch drivers 4,615, judge looks 4,573, records 3,780) |
| Graffiti | `trace-graffiti-crimson-smear-1797043216` | 12-11 6:41 to 7:01 PM | 1,168 | could not look | 48 | 0 | 50 | 521 | 548 |
| Ignition | `drive-ignition-in-game-visit-1797002261` | 12-11 7:19 to 11:04 AM | 13,495 | 5,317 (1,910 runs, 315,406 ticks, all at speed 1) | 2,805 | 33 | 902 | 1,407 | 8,143 (ad-hoc batch drivers 5,682) |
| LeaningScrub | `drive-leaningscrub-in-game-a-1797158619` | 12-13 2:44 to 10:06 AM | 26,538 | 1,241 (246 runs, 71,750 ticks, all at speed 1) | 21,993 (83%; the clock is inside it) | 142 | 998 | 2,627 | 717 |
| Pyrelands | `drive-pyrelands-in-game-visi-1796937741` | 12-10 1:26 to 7:04 PM | 20,303 | could not look (validation route, no traces) | 14,124 (70%) | 0 | 648 | 1,871 | 3,384 |
| UtilityCreatures | `drive-utilitycreatures-in-ga-1796891664` | 12-10 0:36 to 4:25 AM | 13,788 | could not look (before the range) | 5,894 | 55 | 763 | 3,657 | 3,411 |
| WreckedMachines | `port-wreckedmachines-scenes-1797188418` | 12-13 11:01 AM to 12-14 9:45 AM | 81,838 | 36,992 to 69,732 (36,992: the 6 rehearsals whose records name this run's item, 5,438 runs, 16.56 M ticks, all but 16,390 ticks at Ultrafast; 69,732: every trace on its games inside its calls) | 207 | 74,052 as classed (see below) | 85 | 2,402 | 5,092 |

All columns MEASURED (transcript buckets, `timelines.json`; trace sums, `clock_by_run.json`) unless marked. The buckets
are the transcript's; the clock column is a separate measurement that lies inside the UNREAD, wait or other column.

### What each run did with its hours

- **DirectSun.** 16 calls of 1,174 to 4,827 s between 12-13 11:27 PM and 12-14 11:51 AM, nearly all whole-range
  rehearsals at Superfast. The game clock was 16,273 s, 36% of the run. In the one hour the per-call log holds (its
  10:49 to 11:51 AM rehearsal), 1,845 of 3,736 s (49%) were 1.17 s gaps between scene steps (`live_test_time_2026-12-14.md`
  M3): the same per-run waits as in Part 1, fixed on main by `e8713f865e`. Whole-range reruns on unchanged scenes (waste
  scan finding 1) are repaired since 12-13 and 12-14 (`c7e479e279`, per-scene fingerprints, standing saves).
- **ExplosiveKnockback.** 6,523 s of its 10,497 were three polls for a free game (a hand-made `wait_game.py`): the run
  existed to wait. Its next costliest run (`1797187586`, 10,967 s) played 481 s of game clock (29,578 ticks, 4% of the
  run) and spent 2,511 s on deploys, loads and restarts.
- **FlowWorks.** 15,228 of 20,297 s (75%) were judge looks: two loops of 6,676 s and 7,457 s that waited for
  `judge_beside.py look FlowWorks` to end, the judge itself waiting for the machine's load line. The game was not the
  cost.
- **GimmeSomeSlack.** The game work hid in ad-hoc batch scripts under `waitalive.py` (4,615 s) and in judge looks
  (4,573 s). One whole `proof_all` run is 323.6 s, of which the game clock is 41.6 s and calls outside the bridge 209.3 s
  (MEASURED by the reader, `in_game/visit_2/evidence/proof_all_gss_tier.log`): calls, not ticks, are its cost.
- **Graffiti.** Little live work this week (2 runs, 0.5 run-hours). Each scene chain of visit 2 took 69 to 95 s of map
  making and setup, even the chain that advances no tick (MEASURED by the reader from the pass-file stamps).
- **Ignition.** 5,317 s of game clock at speed 1 (39% of the run), inside batch scripts (`ign_v1_batch.sh`, 5,682 s)
  and live calls (2,805 s).
- **LeaningScrub.** 21,993 s of live calls for 1,241 s of game clock (5%): rehearsals 36 to 43, each 500 s or so, each
  ending at its first fault (waste scan finding 1, repaired `c7e479e279` at 5:36 PM that day). Staging and fault-finding,
  not the clock, were the cost.
- **Pyrelands.** 14,124 s of live calls through the validation route with no split printed: could not look inside. Its
  next run (`stage-every-live-scene-of-fl-1797290252`, 19,150 s) spent 8,669 s waiting on a batch script's `ALLDONE`
  and 1,965 s starting and stopping games.
- **UtilityCreatures.** Before the range existed: 5,894 s of live calls (no split), 3,657 s of the model's own turns
  (27%). The five-hour run of Part 1 is now UtilityCreatures' costliest live run.
- **WreckedMachines.** The classifier put 74,052 s in "wait for a game" because the run's wrapper retried a held game
  and then rehearsed. The traces whose records name this run's item hold 36,992 s of its own game clock in that time;
  every trace on its games inside its calls holds 69,732 s (some may be another run's: the wrapper waited while others
  held the game). So the true wait was between about 4,300 and 37,060 s (`game_lock.py wait`, a first-come queue,
  landed 12-14 5:06 PM, `3b16ee8ca5`). One rehearsal (`20261214T030556`) played 178 runs of 15,000 ticks (quarter days
  of study, research and caravan travel: 44 game days) in 3,240 s of clock at Ultrafast, about 820 ticks/s (MEASURED).

### Every stage-6 live check, by the cheapest test that still decides it

603 checks in ten mods (the `tests` of each `design/concepts/<Mod>/version/test_table.json` whose `stage` is `6`).
Five reading helpers (Sonnet, read only) classed each one from its code and records by the brief
`whole_run_study_2026-12-15/BRIEF.md`; their full rows (ticks with basis, the cheaper test, the reading that would
prove it agrees, source lines) are `whole_run_study_2026-12-15/<Mod>.json`. This run normalized one field: a scene on a
fresh map, or on a save that holds no site, is not "destroys and rebuilds its site on a saved map that holds it"
(Graffiti's 30 and ExplosiveKnockback's 14 Python scenes; the readers' notes are kept in the rows).

(a) offline, no game; (b) in game, no clock; (c) in game, a short advance; (d) today's advance is needed.

| mod | checks | (a) | (b) | (c) | (d) | destroys and rebuilds its site on a saved map that holds it |
|---|---|---|---|---|---|---|
| DirectSun | 18 | 0 | 2 | 12 | 4 | 0 yes, 0 unknown |
| ExplosiveKnockback | 68 | 0 | 1 | 63 | 4 | 54 yes, 0 unknown |
| FlowWorks | 66 | 1 | 24 | 33 | 8 | 0 yes, 13 unknown |
| GimmeSomeSlack | 234 | 3 | 141 | 89 | 1 | 164 yes, 29 unknown |
| Graffiti | 30 | 0 | 10 | 20 | 0 | 0 yes, 0 unknown |
| Ignition | 23 | 0 | 0 | 17 | 6 | 0 yes, 0 unknown |
| LeaningScrub | 80 | 7 | 10 | 41 | 22 | 0 yes, 1 unknown |
| Pyrelands | 42 | 2 | 10 | 25 | 5 | 0 yes, 0 unknown |
| UtilityCreatures | 13 | 6 | 1 | 4 | 2 | 0 yes, 0 unknown |
| WreckedMachines | 29 | 0 | 10 | 13 | 6 | 0 yes, 2 unknown |
| **all** | **603** | **19** | **209** | **317** | **58** | |


#### DirectSun

| check | what it reads | ticks today | cheapest | ticks it needs, or why | saves s per visit | site rebuilt on a saved map |
|---|---|---|---|---|---|---|
| `sc_mountain_bulk_and_height` | Mountain band is longer than ridge's and longer on the low-sun tile; band cell names the mountain; colonist i… | 2070 (COUNT) | (c) | 2070: Needs the shade grid rebuilt once after the wall/outcrop is built (the mod rebuilds on a 2000-tick cycle + 64… | - | no |
| `sc_mountain_band_drawn` | Drawn band cells equal the grid's band cells within the soft edge on every map, longer on the lower-E tile. | 10 (COUNT) | (b) | Layer cells and grid cells are both read from the loaded map; the two 5-tick steps only let the foil row take… | - | no |
| `sc_crops_in_shade` | Shaded crop rows grow slower than sun rows of the same crop but never stop; lamp rows grow as sun rows. | 6140 (COUNT) | (c) | 2070: Growth RATE is a read after the grid is current (one 2070 rebuild); the extra 2,000-tick advance at line 2243… | 18 (GUESS) | no |
| `sc_panels_in_shade` | Panel in the band makes less power than the panel in sun; partly shaded panel is in between. | 4140 (COUNT) | (c) | 2070: A panel's output is read once the grid is current; the second 2070 serves the foil row (control), which is an… | - | no |
| `sc_band_takes_heat_and_light` | Drawn band covers the half that loses light, and a colonist on that half reads no offset. | 4140 (COUNT) | (c) | 2070: One grid rebuild after build; the second serves the foil. | - | no |
| `sc_readouts_name_cause` | Overlay cells equal shadegrid_read; each readout names its cause in plain words; gizmo follows SunOffsetFor. | 4020 (COUNT) | (c) | 2160: A readout is read at the moving-shadow refresh (90 ticks) after one grid rebuild; the harrok does not have to… | 30 (GUESS) | no |
| `sc_whole_mountain_camp` | On every tile colonists in sun feel it, those in band/lee/tent/crown are spared; band rice ripens later; pane… | 15200 (COUNT) | (d) | An integrated camp read: the grid wait, a growing rice crop read at local noon and a herd that must dash on t… | 20 (GUESS) | no |
| `sc_sun_by_height` | Open colonist offset = 55 x sin E at three suns (including cold map); felt-temperature gap equals it; roofed… | 39400 (COUNT) | (d) | The cold map needs the air under 0 C; vanilla Cold Snap lerps -20 C in over 12,000 ticks and no bridge call t… | 75 (GUESS) | no |
| `sc_cover_at_two_heights` | Roof colonist reads no offset; tent and parasol colonists read far less than open; the colonist who walked ou… | 10200 (COUNT) | (c) | 4460: Per tile one grid rebuild plus the short walk out of the tent; the parasol foil (row off) is the planted-cont… | 25 (GUESS) | no |
| `sc_lee_of_solids` | Every lee points the same way, longer on the lower sun; mast lee longer than wall's; rock equals wall; coloni… | 6210 (COUNT) | (c) | 4140: Two maps (high, low) each need one grid rebuild; lee length is a read. | 6 (GUESS) | no |
| `sc_creature_lee_moves` | Shaded cells move with the harrok along the shadow direction; the cells it left read open. | 2160 (COUNT) | (c) | 450: A moving shadow refreshes every 60 ticks: 90 ticks after each move is the whole wait; the walk is only to mov… | 30 (GUESS) | no |
| `sc_colonist_shade_path` | Undrafted colonist walks the shaded route; drafted colonist walks straight. | 8100 (COUNT) | (c) | 2900: The claim is the cells walked: needs the walk time only (colonist ~13 ticks per cell), plus one grid rebuild. | 60 (GUESS) | no |
| `sc_sand_glare` | Bare colonist on sand gains glare; goggles and paving give none; shaded sand reads little exposure, shaded pa… | 13710 (COUNT) | (c) | Glare severity >0.01 on sand with controls read at the same instant: stop when the sand colonist crosses 0.01… | 40 (GUESS) | no |
| `sc_crown_disc_and_felling` | Crown disc lies down-sun by height x cot E and reads the tree's canopy; disc goes within 60 ticks of felling. | 4700 (COUNT) | (c) | 4700: Planting asks no recompute, so the 2070 grid rebuild is needed; felling clears in 95 ticks. Today is the chea… | - | no |
| `sc_animals_dash` | Animals rest in shade, pause at its edge and dash to the next patch on two hot maps; under the gentle sun non… | 28300 (COUNT) | (d) | Two arms are negative (foil with shadeHopEnabled off; gentle sun) and need the window to show no dash; live_s… | 30 (GUESS) | no |
| `sc_sun_stands_still` | Elevation, bearing and glow read the same at every hour; world-view sun points at the substellar point; termi… | 60000 (COUNT) | (b) | The sun is a function of the world tile only (RM_PlanetSunGeometry FixedSun), not of play; reading E and glow… | 150 (GUESS) | no |
| `sc_air_heat_not_cooled` | Air heat on makes the air hotter; shade lowers only the sun's part so a shaded colonist still feels the hot a… | 5100 (COUNT) | (c) | 2740: The condition applies at the hourly sync (tick%2500==41); with Apply called directly the on arm needs ~120 ti… | 15 (GUESS) | no |
| `sc_settings_each_off` | Each row removes only its own part, at the moment its label names; every row off plays a day with no sun heat… | 126000 (COUNT) | (d) | The bar words 'plays a day' (60,000 ticks); each row is read one rebuild (2,070) after it moves because its l… | 216 (GUESS) | no |

#### ExplosiveKnockback

| check | what it reads | ticks today | cheapest | ticks it needs, or why | saves s per visit | site rebuilt on a saved map |
|---|---|---|---|---|---|---|
| `sc_mortar_throw` | A colonist beside a 2.9-cell blast lands 3 cells out along the ray, alive and stunned. | 300 (COUNT) | (c) | 60: Needs the blast, the flight and the landing; flight is 17 to 26 ticks for a pawn (MEASURED arcTicks=17 in des… | 1.2 (GUESS) | yes |
| `sc_over_sandbags` | Two colonists behind sandbags still land 3 cells out, past the line, on standable ground. | 300 (COUNT) | (c) | 60: Blast plus one flight and landing; flight is 17 to 26 ticks for a pawn (MEASURED arcTicks=17 in design/concep… | 1.2 (GUESS) | yes |
| `sc_pawn_arc` | Mid-flight the colonist is unspawned and held by the knockback flyer, drawn on an arc. | 900 (COUNT) | (c) | 40: Mid-path sample is taken inside the 17-tick arc and the landing follows; flight is 17 to 26 ticks for a pawn… | 4.3 (GUESS) | yes |
| `sc_spared` | Heavy, pitted, carrying, bedded and other spared pawns stay put; the journal names each skip reason. | 300 (COUNT) | (c) | 30: Skip lines are journaled when the blast damages the cell (damage starts the tick after DoExplosion, COUNT RM_… | 1.4 (GUESS) | yes |
| `sc_mass_and_power` | Four animal mass bands, plain and doubled, are thrown along their ray by the cells the mass rule gives. | 300 (COUNT) | (c) | 60: Four lanes, each one flight and landing; flight is 17 to 26 ticks for a pawn (MEASURED arcTicks=17 in design/… | 1.2 (GUESS) | yes |
| `sc_recovery` | A second blast inside stun plus the recovery window is skipped as immune; the stamp survives a reload. | 300 (COUNT) | (c) | 60: Today a ProofSchedule fires the second blast at stagedTick+250 (COUNT RM_KnockbackProof.cs:1487-1500) inside… | 1.2 (GUESS) | yes |
| `sc_hose_drop` | A hose-carrying colonist is thrown; the hose end drops on the takeoff cell, still connected. | 300 (COUNT) | (c) | 60: Two lanes (on and off), each one flight plus the drop at launch; flight is 17 to 26 ticks for a pawn (MEASURE… | 1.2 (GUESS) | yes |
| `sc_settings_off` | With the knockback switch off, a blast gives no request and no launch line; the colonist stays. | 300 (COUNT) | (c) | 30: Negative claim: a launch would start within 18 ticks of the blast, so 30 ticks shows none. | 1.4 (GUESS) | yes |
| `sc_settings_sweep` | Each of nineteen settings changes only its own outcome; the last lane shows everything restored. | 300 (COUNT) | (c) | 60: 19 lanes, each a blast and one flight or skip; flight is 17 to 26 ticks for a pawn (MEASURED arcTicks=17 in d… | 22.8 (GUESS) | yes |
| `sc_wall_stop` | A thrown colonist lands on the cell before the wall; journal stop Wall, impact damage above 0. | 300 (COUNT) | (c) | 60: One flight into a wall; flight is 17 to 26 ticks for a pawn (MEASURED arcTicks=17 in design/concepts/Explosiv… | 1.2 (GUESS) | yes |
| `sc_pawn_hits_pawn` | A thrown colonist lands on the cell before a standing pawn; journal stop Pawn, impact damage above 0. | 300 (COUNT) | (c) | 60: One flight; flight is 17 to 26 ticks for a pawn (MEASURED arcTicks=17 in design/concepts/ExplosiveKnockback/v… | 1.2 (GUESS) | yes |
| `sc_door_water` | The colonist lands before a door (stop Door, impact above 0); a water lane lands as drowned or wet. | 300 (COUNT) | (c) | 60: One flight per lane; flight is 17 to 26 ticks for a pawn (MEASURED arcTicks=17 in design/concepts/ExplosiveKn… | 1.2 (GUESS) | yes |
| `sc_shield` | A shielded colonist stays put; journal skip reason shield and the energy drop is larger than plain. | 300 (COUNT) | (c) | 30: Skip reason and shield energy are written at the blast; 30 ticks shows no flight started. | 1.4 (GUESS) | yes |
| `sc_storeroom_mortar` | Thrown goods rise above zero mid-path and rotate; at least one rebounds off a wall. | 300 (COUNT) | (c) | 90: Rebound legs of 6 to 18 ticks each, three legs at most (COUNT RM_ThingFlyer_Knockback.cs:211); sc_storeroom_m… | 1.1 (GUESS) | yes |
| `sc_all_fly_no_cap` | One 5.9-cell blast reaches all 10 colonists and 80 Steel stacks, no cap, read from its journal. | 300 (COUNT) | (c) | 10: Everything is reached in one tick and the verdict reads only the journal (COUNT RM_KnockbackProof.cs:1331 com… | 1.4 (GUESS) | yes |
| `sc_open_storage` | Every good on open furniture moves; the journal has no in_storage skip. | 300 (COUNT) | (c) | 40: Goods flights are 6 to 18 ticks; flight is 17 to 26 ticks for a pawn (MEASURED arcTicks=17 in design/concepts… | 1.3 (GUESS) | yes |
| `sc_closed_containers` | Weapon lockers and the tagged panel keep their contents; the panel goods stay on its cell. | 300 (COUNT) | (c) | 60: Negative claim read against the control lane that does move in under 20 ticks; 60 ticks is three times the fl… | 1.2 (GUESS) | yes |
| `sc_heavy_knock` | A steel stack knocks a colonist for 2 to 5 blunt and a stagger; the stack stops on the cell. | 300 (COUNT) | (c) | 60: One goods flight and a hit; flight is 17 to 26 ticks for a pawn (MEASURED arcTicks=17 in design/concepts/Expl… | 1.2 (GUESS) | yes |
| `sc_blast_kinds` | A Flame blast pushes at exactly 50 percent strength and a Bomb-swapped blast at 100, per the journal. | 300 (COUNT) | (c) | 5: The strength percent is a request-line field written when the blast damages the cell (next tick); the offline… | 1.5 (GUESS) | yes |
| `sc_only_explosions` | Melee and bullet damage produce no knockback request and no movement. | 300 (COUNT) | (c) | 30: Negative claim; a flight would start within 18 ticks. | 1.4 (GUESS) | yes |
| `sc_lookup` | A Bomb blast fired by a bullet def with its own extension throws by that extension (force 2.5, cap 8). | 300 (COUNT) | (c) | 60: One flight at the extension's cap; flight is 17 to 26 ticks for a pawn (MEASURED arcTicks=17 in design/concep… | 1.2 (GUESS) | yes |
| `sc_gas_chain` | Gas bursts fire on many ticks, one per clump cell, ordered by distance from the lit edge; goods fly. | 300 (COUNT) | (c) | 120: Verdict needs at least 3 bursts on at least 2 ticks and the pawn cooldown gaps (COUNT RM_KnockbackProof.cs:19… | 0.9 (GUESS) | yes |
| `sc_cauldron_gas` | Each tagged gas source yields clump bursts, the Cauldron vent gas among them, in the census. | 300 (COUNT) | (c) | 60: Census is a count of bursts per source: GUESS 60, as chain start; check by proof reading. | 1.2 (GUESS) | yes |
| `sc_cover_breaks` | First and second pit covers are destroyed, one descent each; a gas burst follows. | 300 (COUNT) | (c) | 60: Two descents after landings; flight is 17 to 26 ticks for a pawn (MEASURED arcTicks=17 in design/concepts/Exp… | 1.2 (GUESS) | yes |
| `sc_pit_fall` | The colonist and a stack each land in the first pit cell, one descent each. | 300 (COUNT) | (c) | 60: One flight and fall per thing; flight is 17 to 26 ticks for a pawn (MEASURED arcTicks=17 in design/concepts/E… | 1.2 (GUESS) | yes |
| `sc_pit_enemy` | The raider and a stack each land in the first pit cell, one descent each. | 300 (COUNT) | (c) | 60: One flight and fall; flight is 17 to 26 ticks for a pawn (MEASURED arcTicks=17 in design/concepts/ExplosiveKn… | 1.2 (GUESS) | yes |
| `sc_no_careless_fall` | Two ordered colonists path round the pits and arrive; no descent. | 2000 (COUNT) | (c) | 600: Real pathing round pits. Arrival time is not recorded (the run printed only PASS, a@(30,0,10) b@(30,0,15), de… | 2.8 (MEASURED) | yes |
| `sc_pit_fetch` | A hauler fetches a stack and a corpse out of a lowered-ladder pit to storage; the raised-ladder control stays. | 5000 (COUNT) | (d) | Real hauler job and ladder route across a map. MEASURED in the old after-fix run: still hauling at tick 5682… | - | yes |
| `sc_frame_probe_check` | One frame row per frame, rows per second near the frame rate; a sleeping frame is flagged. | 0 (COUNT) | (d) | Frame timing needs real rendered frames at wall speed, not ticks; --ticks 0 and the scene runs unpaused. | - | yes |
| `sc_barrage_perf` | The 99th-percentile frame in the barrage-and-gas-chain window (0.9 to 8.25 s) is at most 50 ms. | 0 (COUNT) | (d) | A frame-time percentile is the claim; it needs real frames over a wall-clock window of 8.25 s, tick-count is… | - | yes |
| `sc_gas_shove_into_pit` | A one-cell gas shove puts the colonist into the open pit, one descent, no blast injuries. | 300 (COUNT) | (c) | 60: A one-cell shove is shorter than a blast flight; descent on landing. Two lanes. | 1.2 (GUESS) | yes |
| `sc_killed_thrown` | At least one colonist is killed by the blast, and every kill was thrown first. | 300 (COUNT) | (c) | 60: The C# traces spin for 200 ticks after staging (COUNT RM_KnockbackProof.cs:1219 ProofSchedule); the thrown st… | 1.2 (GUESS) | yes |
| `sc_goods_obstacles` | Goods thrown at a door, sandbags and pit rebound or stop as set: lane D keeps about 0.7 speed. | 600 (COUNT) | (c) | 120: Several legs of 6 to 18 ticks plus the control lane; flight is 17 to 26 ticks for a pawn (MEASURED arcTicks=1… | 2.4 (GUESS) | yes |
| `P_heavy_skip` | A creature heavier than the limit is skipped with reason too_heavy_creature and stays put. | 300 (COUNT) | (c) | 30: Claim note: claim read from the scene name and Verdict key; body of the Verdict not read in detail. Older sup… | 1.4 (GUESS) | yes |
| `P_emp_no_throw` | An EMP blast gives no knockback request and nothing moves. | 300 (COUNT) | (c) | 30: Claim note: claim read from the scene name and Verdict key; body of the Verdict not read in detail. Older sup… | 1.4 (GUESS) | yes |
| `P_fire_half` | A fire blast pushes at half strength. | 300 (COUNT) | (c) | 5: Claim note: claim read from the scene name and Verdict key; body of the Verdict not read in detail. Older sup… | 1.5 (GUESS) | yes |
| `P_harmful_unpatched` | A harmful unpatched blast type does not push. | 300 (COUNT) | (c) | 30: Claim note: claim read from the scene name and Verdict key; body of the Verdict not read in detail. Older sup… | 1.4 (GUESS) | yes |
| `P_items` | Items in range of a blast are thrown and land on a cell. | 300 (COUNT) | (c) | 60: Claim note: claim read from the scene name and Verdict key; body of the Verdict not read in detail. Older sup… | 1.2 (GUESS) | yes |
| `P_shelf` | Goods on a shelf are skipped with an in_storage reason and stay. | 300 (COUNT) | (c) | 30: Claim note: claim read from the scene name and Verdict key; body of the Verdict not read in detail. Older sup… | 1.4 (GUESS) | yes |
| `P_in_pit_skip` | A pawn already in a pit is skipped with reason in_pit. | 300 (COUNT) | (c) | 10: Claim note: claim read from the scene name and Verdict key; body of the Verdict not read in detail. Older sup… | 1.4 (GUESS) | yes |
| `P_no_cross` | A thrown pawn does not cross an uncrossable cell. | 300 (COUNT) | (c) | 60: Claim note: claim read from the scene name and Verdict key; body of the Verdict not read in detail. Older sup… | 1.2 (GUESS) | yes |
| `P_corpse_into_pit` | A thrown corpse lands in the pit and descends once. | 300 (COUNT) | (c) | 60: Claim note: claim read from the scene name and Verdict key; body of the Verdict not read in detail. Older sup… | 1.2 (GUESS) | yes |
| `P_body_override` | A body-size override animal in the 160-200 kg band is thrown despite its weight. | 300 (COUNT) | (c) | 60: Claim note: claim read from the scene name and Verdict key; body of the Verdict not read in detail. Older sup… | 1.2 (GUESS) | yes |
| `P_impact_factor` | The impact factor setting scales the wall-stop damage. | 300 (COUNT) | (c) | 60: Claim note: claim read from the scene name and Verdict key; body of the Verdict not read in detail. Older sup… | 1.2 (GUESS) | yes |
| `P_lookup_zero_wins` | A zero force on the lookup extension wins over the def force: no throw. | 300 (COUNT) | (c) | 10: Claim note: claim read from the scene name and Verdict key; body of the Verdict not read in detail. Older sup… | 1.4 (GUESS) | yes |
| `P_goods_fly_midair` | A thrown good is in the air mid-path with height above zero. | 300 (COUNT) | (c) | 40: Claim note: claim read from the scene name and Verdict key; body of the Verdict not read in detail. Older sup… | 1.3 (GUESS) | yes |
| `P_goods_fly_lands` | A thrown good lands on its planned cell. | 300 (COUNT) | (c) | 40: Claim note: claim read from the scene name and Verdict key; body of the Verdict not read in detail. Older sup… | 1.3 (GUESS) | yes |
| `P_goods_fly_wall` | A thrown good stops at a wall. | 300 (COUNT) | (c) | 40: Claim note: claim read from the scene name and Verdict key; body of the Verdict not read in detail. Older sup… | 1.3 (GUESS) | yes |
| `P_goods_fly_rebound` | A thrown good rebounds off a wall with less speed. | 300 (COUNT) | (c) | 60: Claim note: claim read from the scene name and Verdict key; body of the Verdict not read in detail. Older sup… | 1.2 (GUESS) | yes |
| `P_goods_fly_off` | With the goods-fly switch off, goods do not fly. | 300 (COUNT) | (c) | 30: Claim note: claim read from the scene name and Verdict key; body of the Verdict not read in detail. Older sup… | 1.4 (GUESS) | yes |
| `P_container_thrown` | A container with contents is thrown as a unit. | 300 (COUNT) | (c) | 60: Claim note: claim read from the scene name and Verdict key; body of the Verdict not read in detail. Older sup… | 1.2 (GUESS) | yes |
| `P_land_no_bump` | A thrown good landing on a cell causes no bump to the pawn there. | 300 (COUNT) | (c) | 40: Claim note: claim read from the scene name and Verdict key; body of the Verdict not read in detail. Older sup… | 1.3 (GUESS) | yes |
| `P_land_no_bump_pit` | A thrown good landing in a pit causes no bump. | 300 (COUNT) | (c) | 40: Claim note: claim read from the scene name and Verdict key; body of the Verdict not read in detail. Older sup… | 1.3 (GUESS) | yes |
| `P_gas_clumps` | Gas clumps are placed as listed around the source. | 300 (COUNT) | (c) | 60: Claim note: claim read from the scene name and Verdict key; body of the Verdict not read in detail. Older sup… | 1.2 (GUESS) | yes |
| `sc_pawn_arc_carried_thing` | A colonist carrying a stack is thrown; two things fly on two arcs and land. | 750 (COUNT) | (c) | 100: Flight 26 ticks measured (visit_6 evidence); pickup staging (up to 600) could be a direct carry set instead o… | 1.2 (MEASURED) | no |
| `sc_pawn_arc_bruise_sizes` | A thrown colonist stopped by a squirrel, elephant or colonist: both bruised by size. | 720 (GUESS) | (c) | 60: Flight plus bruise at landing; flight is 17 to 26 ticks for a pawn (MEASURED arcTicks=17 in design/concepts/E… | - | no |
| `sc_pawn_land_on_pawn_sizes` | A thrown colonist lands on a squirrel, a muffalo or a walker that stepped onto its path. | 300 (COUNT) | (c) | 60: Timing is the claim: the walker enters the landing cell 2 ticks before landing, so real ticks are needed; fli… | - | no |
| `sc_lookup_sources` | Four live blasts, one colonist each: the knockback force is read from the right source in order. | 1000 (GUESS) | (c) | 120: Four blasts, one flight each. The split says ticks 0.0 s: wall is outside calls (hundreds of get_bridge_statu… | - | no |
| `sc_pawn_arc_sandbag_no_contact` | A pawn behind a sandbag the throw cannot cross takes no impact damage. | 240 (GUESS) | (c) | 60: Flight plus a negative read at landing. The split says ticks 0.0 s: wall is outside calls (hundreds of get_br… | - | no |
| `sc_gas_chain_pawn_on_cover` | A colonist on an intact pit cover is shoved one cell by the gas burst, not dropped. | 1500 (COUNT) | (c) | 300: Walk to the cover (staging) can be a direct placement; BURN is how long the gas burns to the burst. The burst… | 1.1 (MEASURED) | no |
| `sc_storeroom_mortar_rebound_legs` | Steel thrown across three walled storerooms: each rebound leg is shorter than the one before. | 360 (COUNT) | (c) | 90: Three legs of 6 to 18 ticks (COUNT RM_ThingFlyer_Knockback.cs:211) plus the wall stops; the journal trace is… | 0.9 (MEASURED) | no |
| `sc_blast_show` | A grenade and a mortar shell on soil and stone show fire, flash, camera shake and scar, with show switches. | 1000 (COUNT) | (c) | 90: Shots are timed at tick 4 to 90 after each blast (COUNT); the show is a picture claim, a judge looks at the s… | 4.2 (MEASURED) | no |
| `sc_settings_sweep_show_switches` | Each show switch off in turn removes only its own show; a throw compared show-on and show-off is equal. | 1500 (COUNT) | (c) | 120: Shots at 1 to 8 ticks and a throw settled by 120 ticks; flight is 17 to 26 ticks for a pawn (MEASURED arcTick… | 2.9 (MEASURED) | no |
| `sc_save_in_air` | A save taken 2 ticks after an HE-shell blast with goods in the air reloads and the goods still land. | 250 (COUNT) | (c) | 40: Save at tick 2, load, goods land within 18 ticks; one save and two loads are the cost (about 22 s per small-l… | 0.2 (MEASURED) | no |
| `sc_walk_frames` | Interleaved mod-on and mod-off frame arms over the stocked colony stay inside the frame budget. | 0 (COUNT) | (d) | Frame budget needs real rendered frames of a stocked colony over wall time: the 686.8 s is mostly 657 s of ou… | - | no |
| `sc_scar_section_corner` | A 20-cell crater and scorch on a map-section corner draw whole across the section edge. | 0 (COUNT) | (b) | Terrain scars are laid and a shot taken; no clock moves. | - | no |
| `sc_ied_flash_dust` | Ten IED blasts on cleared ground: the share of flat light-grey flash pixels stays under the bar. | 3600 (COUNT) | (c) | 600: The flash image is from the first frames after the blast; 10 blasts x 60 ticks. Today also advances 300 per b… | 29.7 (MEASURED) | no |
| `sc_scar_inside_walls` | A shell against a walled room wall and one on open ground: the room scar is clipped to the room. | 240 (GUESS) | (c) | 30: Scar is laid at blast time (a few ticks); a shot follows. The split says ticks 0.0 s: wall is outside calls (… | - | no |

#### FlowWorks

| check | what it reads | ticks today | cheapest | ticks it needs, or why | saves s per visit | site rebuilt on a saved map |
|---|---|---|---|---|---|---|
| `sc_dig_and_read` | Depths read apart, banks dry; the dig takes hours. | 1400 (COUNT) | (b) | Depth, bank-dry and height reads are state reads of staged cells; the "takes hours" figure is the work-amount… | 23.3 (GUESS) | unknown |
| `sc_dig_finds` | With dig labour forced to 0.25, a forced cut makes exactly one find; switches off make none. | 48000 (COUNT) | (c) | 1500: The only caller of the find roll is the real RM_DigCanalJob, so one colonist must cut 3 cells; at labour 0.25… | - | unknown |
| `sc_fill_front` | Fill front advances cell by cell, tar behind water, banks dry. | 0 (COUNT) | (b) | Flow pulses are deterministic (jawa/flowworks_pulse, no game ticks); read the cell levels after each pulse. | - | no |
| `sc_fill_tiers` | Fill tiers and liquids told apart; 0.5 m reads silty. | 5750 (COUNT) | (b) | Staged through ProofFillWithFluid with the engine frozen; front and tier reads follow from deterministic puls… | 21.5 (GUESS) | unknown |
| `sc_one_surface` | Four rows: a canal and a pit filled at two heights settle to one surface; gaps read in dL. | 5000 (COUNT) | (b) | Table says kind A, flow pulses are deterministic, one valid run decides; a level surface is a pulse fixed poi… | 22.7 (GUESS) | no |
| `sc_source_draws` | A moat drawing a full pond lowers its litres and wet squares; a tap-0 sink takes nothing. | 0 (COUNT) | (b) | Pure pulse reads. | - | no |
| `sc_source_refills` | Rain on an emptied dug pond: first water read is below the brim, then reads more later. | 180000 (COUNT) | (c) | 1000: Rain fill is per pulse and the scene already sets rainFillPerPulse; raising the knob 10x (as canal_fire does… | 13.9 (GUESS) | no |
| `sc_lake_endless` | A body touching the map edge reads Endless; its stock does not drop while a moat beside it takes water. | 0 (COUNT) | (b) | Reads the body flag and stock after pulses. | - | no |
| `sc_canal_fire` | The tar burns back to the pool and leaves a spent channel. | 7000 (COUNT) | (d) | Fire spread (creep 120 ticks/cell) and burn-out are game-tick processes; burnDaysPerNotch is already pushed t… | - | unknown |
| `sc_slime` | A wader on shallow slime slips; slip off or natural slime does not; crossings repeat. | 18000 (COUNT) | (d) | Statistical bar: three crossings per lane, a per-crossing slip chance (table p about 0.13 each); the roll nee… | - | unknown |
| `sc_pawn_height` | One order over five pads and back, sink read every tick: rises with depth out, falls on the way back. | 12100 (COUNT) | (c) | 400: The claim needs the pawn moving across 5 pads and back (about 10 squares each way at 4.6 squares/s = about 13… | 177.9 (GUESS) | no |
| `sc_pit_reads` | Pits read as holes; occupant below the lip; occupied and trapped told apart. | 2 (COUNT) | (b) | State reads of staged pits plus a def walk. | - | unknown |
| `sc_covered_pit` | A 3x3 D4 pit under a woven deck: weight tier and spike hits are fixed (kind A). | 1500 (COUNT) | (c) | 500: Kind A: deck weight tier and RM_PitTrapMath.SpikeHits have no roll; one load pass and the fall need about two… | 15.7 (GUESS) | unknown |
| `sc_ways_out` | Out by ladder or gear only; a jump into the 2 m pit is unhurt. | 7700 (COUNT) | (c) | 600: A ladder climb is a job of a few hundred ticks; the 6,000 is the wait for a colonist to build a ladder, which… | 71.9 (GUESS) | unknown |
| `sc_sluice` | Grate passes water, shut sluice seals the squares past it; the gate lifts and lowers with no wait. | 4500 (COUNT) | (b) | Flow reads after deterministic pulses; ProofSetGate takes effect with no wait. | 25.5 (GUESS) | unknown |
| `sc_hose_look` | Hose plump and tinted when flowing, flat when not; styles apart. | 2100 (COUNT) | (c) | 900: Needs a powered pump cycle (250 ticks) and the hose's 60-tick discovery; a look is read at plump and at flat… | 20.0 (GUESS) | no |
| `sc_one_network` | Litre ledger of one network in dL: powered pump on a 3-square water canal, tank, hose, reel. | 2740 (COUNT) | (c) | 900: Three pump cycles of 250 ticks plus the hose 60-tick discovery (same 900 as scene_tank_port_first_hose.py:21). | 16.8 (GUESS) | no |
| `sc_trench_cover_pawns` | A colonist in a trench is covered against a placed shooter; open ground gives none. | 70 (COUNT) | (c) | 70: A 70-tick settle for the cover cache after the dig; the cover read itself is one static call. | - | no |
| `sc_hung_bridge` | Both bridge paths complete; the span reads hung. | 330 (COUNT) | (c) | 270: Two load passes of 60 ticks and one 150-tick read; reach labels are polled paused first. | 1.0 (GUESS) | unknown |
| `sc_ice` | Crushed ice on the cut melts back into the pond. | 60000 (COUNT) | (d) | Freezing and melting follow temperature over game time; the bar is the melt-back ledger. | - | no |
| `sc_river` | Endless readout, weir pool held, a carried pawn moves with the current (scene R1). | 360 (COUNT) | (c) | 360: Motion of a pawn carried by moving water, watched in 6 steps; the shots are the claim. | - | no |
| `sc_pit_crowd` | Two pawns on one square in a fight: vanilla recovery never sets one over a pit wall. | 190 (COUNT) | (b) | One call per case (RM_Patch_PitRecovery.ProofRecover reads the mover's PatherTick answer); the 70-tick waits… | 3.2 (GUESS) | no |
| `sc_moat_walkers` | A colonist crosses a raised leaf, swims and tires; the sluice drains the moat; a drained moat is not swum. | 17000 (COUNT) | (c) | 3000: "Swims and tires" needs swim time (about 1,500 ticks block) plus one crossing walk; the drain is a pulse read. | 44.9 (GUESS) | no |
| `sc_hole_prison` | Captured raider held in the hole for 5,000 ticks (held, no way out); control: the hole off lets him out. | 5000 (COUNT) | (d) | The bar states 5,000 ticks held; also a mid save/load. | - | no |
| `sc_toss_flame` | The colonist walks to the rim and that square lights first. | 1200 (COUNT) | (c) | 300: Walk to the rim (about 5 squares) and the first flame; LCB uses 180 ticks for the same blast. | - | no |
| `sc_islands_walker` | Both raised leaves hold an ordered colonist on the span; a lost winch drops its leaf; he walks off. | 3010 (COUNT) | (c) | 600: An ordered walk of about 10 squares takes about 150 ticks; 1,500 is a fixed wait, not arrival-bounded. | 6.0 (GUESS) | no |
| `sc_walk_reload` | State digest equal across a save, 60 ticks and a load; swimmer still in deep water. | 60 (COUNT) | (c) | 60: A save must survive game time, not only a reload; 60 ticks is the claim. | - | no |
| `sc_walk_switch` | Switch off and on leaves the digest equal; off, a moat dug onto the wet one stays dry 600 ticks. | 2400 (COUNT) | (c) | 1200: Needs the off window (600 ticks, the claim's own number) and the on window; the second pair repeats them. | 4.5 (GUESS) | no |
| `sc_walk_second_order` | Chemfuel poured into its pit, then the pond drained into a moat: pond pays, fuel keeps stock. | 0 (COUNT) | (b) | Pulses only. | - | no |
| `sc_sprinkler_pump` | A pumped sprinkler head draws its net by its cells for one clean pulse; with no pump it never sprays. | 7750 (COUNT) | (c) | 500: One clean pulse plus the pump power wait: about two 250-tick pulses. | 8.4 (GUESS) | no |
| `sc_faucet_drink` | A thirsty colonist drinks at a pipe faucet and the faucet's tank is drawn (in one 2,500-tick chunk). | 2750 (COUNT) | (c) | 800: A walk and a drink job, about 500 ticks (GUESS); the 2,500 is today's chunk size. | 4.3 (GUESS) | no |
| `LOOK_BLIND_READER` | A reader who did not make the scene names what captures show: depth, liquid, hole or trap, hose, bridge. | 0 (COUNT) | (a) | Reads capture PNGs through an LLM reader and scores them; no game once the captures exist. | - | no |
| `OL_OWNER_LOOK_READS` | In-game state reads for the held look rows (opaque hides, goods covered, no surface shadow, pour never no-roo… | 0 (COUNT) | (b) | State reads on a built scene. | - | no |
| `sc_geyser_tub` | Pit on a geyser filled over the vent: bubbling water, Hot Tub on mouse-over, a pawn soaks and gains. | 3400 (COUNT) | (c) | 700: A soak job is a walk plus a few hundred ticks (GUESS); 2,700 is a fixed wait. | 6.4 (GUESS) | no |
| `sc_coating_wash` | Pawn wades through an oil and a blood pit: condition in health tab, look clean; entering water washes it off. | 1600 (COUNT) | (c) | 450: Three short walks of about 5 squares each (about 100-150 ticks). | 19.2 (GUESS) | no |
| `PIT_LOOK_1114_LIVE` | The same six fixes read in the running game on the sitting map. | 0 (COUNT) | (b) | Read-only state reads. | - | no |
| `WATER_ONE_SURFACE_LIVE` | On walk-save stations every wet dug square draws one water surface (cell_draw_census). | 0 (COUNT) | (b) | Read-only draw census. | - | no |
| `LCB_LIT_CHEMFUEL_BLAST_THROWS` | A lit 3x3 chemfuel pit beside three colonists: one flame blast sized like a vanilla stack that throws them. | 211 (COUNT) | (c) | 211: One blast and the thrown flight landing in 3 s. | - | unknown |
| `sc_ladder_weight` | Four adult colonists each weighed; a ladder carries them by weight tier. | 3000 (COUNT) | (c) | 300: Each walk is under 10 squares, a few hundred ticks (file comment). | - | no |
| `sc_tank_port_first_hose` | On the tank-port fixture the first hose couples at the first port; planted second hose uncoupled fails. | 900 (COUNT) | (c) | 900: Three pump cycles of 250 and the hose 60-tick discovery. | - | no |
| `LIVE_SLUICE_LIFT_DRAINS_THE_FULL_SIDE` | A shut sluice in a 1-wide D4 trench: lifting it drains the full side (kind A). | 3000 (COUNT) | (b) | Kind A deterministic pulses, one valid run decides; pulses replace the 1,000-tick waits. | - | unknown |
| `sc_tar_sheet_fire` | A tar sheet beside an equal dry-grass strip: fire creeps along the tar no sooner than the grass. | 6000 (COUNT) | (d) | Kind B: a creep roll per 60-tick check, 4% chance; second square needs about 9 rolls in 100 checks; budget 3… | - | unknown |
| `sc_pipe_down_pit_wall` | A pit dug across a pipe run: deepening under the laid pipe makes no liquid and leaves the pipe alone. | 1500 (COUNT) | (c) | 1100: Two pump windows of 2 pulses+50 are the ledger window; the power poll is a wait for the pump. | 4.1 (GUESS) | no |
| `sc_pool_intake_lift` | Intake in a deep pool with a pump and tank: pool and tank stocks read per chunk until draw stops. | 30500 (COUNT) | (d) | The end state "the draw stops" needs the pump cycles to run the volume (90,000 dL at about 38 dL/tick). | - | no |
| `sc_pump_station_gain` | A small pump and a refurbished station feed the same outlets from a pool: the station keeps every outlet. | 8750 (COUNT) | (d) | The bar is a count over a window set (35 windows, our own rule); fewer windows is a bar change, not a faster… | - | no |
| `sc_two_liquids_one_network` | One network with water and chemfuel tanks: fountain on water, hose on chemfuel, sprinkler on water read apart. | 60 (COUNT) | (c) | 60: A 60-tick settle for the network scan. | - | no |
| `sc_network_panel` | No panel before a monitor; after it, the panel opens at the monitor and at a tank, readings agree. | 60 (COUNT) | (b) | A UI open and read; the ticks are frame settles. | 1.0 (GUESS) | no |
| `sc_tank_gauges` | One tank of each look at empty, partial and full, water and tar: a capture beside the state read. | 60 (COUNT) | (b) | Spawn and read; the ticks only repaint. | 1.0 (GUESS) | no |
| `sc_fountain_loop` | A fountain of each design fed water from a pumped tank: supply stepped, max head low then high. | 1500 (COUNT) | (c) | 900: A pump cycle set (3 x 250 plus hose discovery) per head setting. | 3.4 (GUESS) | no |
| `sc_fountain_liquids` | One fountain on water, chemfuel, mucus, tar, then frozen, then motion off: a capture of each. | 25260 (COUNT) | (c) | 600: Per liquid a settle; the freeze is read at a cold state set by the scene. | 3.4 (GUESS) | no |
| `sc_canal_film_crops` | Crops beside a filled canal and a dry twin, then a shallow flood: film wetness by cell, crops drink. | 120500 (COUNT) | (d) | The bar is a day of crop growth under the film. | - | no |
| `sc_pour_spreads` | A water and a tar pour side by side: captures over time show each spreading at its own pace. | 1000 (COUNT) | (b) | Spread is flow pulses (tar 360 vs water 60 ticks/tile); one S.pulse per capture. | 4.0 (GUESS) | no |
| `sc_swale_soaks` | A swale floor beside plain soil, both watered: the swale soaks faster and its neighbours turn fertile. | 60 (COUNT) | (b) | Reads the soak value and fertility; the 60 ticks are a settle. | 1.0 (GUESS) | no |
| `sc_rain_fills_moat` | An open moat, open tank, roofed tank and fuel tank under forced heavy rain, then black rain: open two rise. | 12000 (COUNT) | (c) | 1200: Rain fill is per pulse; raising rainFillPerPulse 10x gives a notch in 2 pulses (same trick as source_refills). | 12.2 (GUESS) | no |
| `sc_dig_controls` | The dig control opens through normal UI: dig, fill, repair in one place; preview matches the real dig. | 20000 (COUNT) | (c) | 500: The UI/preview rows are static reads; only DC_real_dig_timed needs a real cut, which digLabourMultiplier 0.25… | 14.7 (GUESS) | no |
| `sc_pit_depth_look` | Pits of three depths and a pit within a pit, pawn beside each, one trapped, liquid in one: captures. | 60 (COUNT) | (b) | Spawn and capture. | 1.0 (GUESS) | no |
| `sc_wet_sluice_face` | A shut sluice with water on one side, each gate turn: a capture and the drawn water cells. | 250 (COUNT) | (b) | One flow pulse is 250 ticks; S.pulse(1) does it with no clock. | 3.3 (GUESS) | no |
| `sc_hidden_body_sign` | A corpse under tar, a living pawn under tar, a corpse under clear water: captures show the still sign. | 120 (COUNT) | (b) | Spawn, fill, capture. | 2.0 (GUESS) | no |
| `sc_drawbridge_shores` | Timber and steel drawbridges on a player floor: shore floors in each look, lowered and raised; crossing. | 3002 (COUNT) | (c) | 300: Two ordered crossings of about 6 squares, about 100-150 ticks each. | 10.4 (GUESS) | no |
| `sc_steel_span_pawn` | A pawn on each steel look's east-west span: captures at each cell show feet on the deck, rail over legs. | 180 (COUNT) | (b) | Place a pawn on each cell and read; the ticks settle layers. | 3.0 (GUESS) | no |
| `sc_reel_deployed` | A reel of each look deployed to an outlet: reel at the outlet, no feed pipe beside the base. | 7 (COUNT) | (b) | Build and capture. | 0.1 (GUESS) | no |
| `sc_works_rebuild_turn` | Each work wrecked, rebuilt on its cells, rotatable ones turned through each facing with a hose at each port. | 30 (COUNT) | (b) | Build, wreck, rebuild and read ports. | 0.5 (GUESS) | no |
| `sc_every_switch_off` | An old save loaded with every FlowWorks switch off and played a short while, then defaults back: no error lin… | 2460 (COUNT) | (c) | 600: "A short while" with every switch off needs one window; the other three repeat it per switch set. | 2.6 (GUESS) | no |
| `sc_raid_finds_its_way` | Storyteller raiders' own jobs against a moat, a pit with a fallen raider, a covered trench and a winch island. | 600 (COUNT) | (c) | 600: The raiders' own jobs need their raid time; no scripted orders. | - | no |
| `sc_water_based_damp` | On walk station 98 three full 1 m holes: water, green slime, chemfuel read in the sections after 120 ticks. | 120 (COUNT) | (c) | 120: The sections re-mesh in the first frames; 120 is a margin of many frames. | - | no |
| `sc_bridges_walked` | Every bridge and jetty over a 4 m pit: one/two colonists and a pack animal walked; held and arrived. | 31500 (GUESS) | (c) | 3150: A 5-square walk is about 100 ticks; 21 cases x 150 ticks (GUESS). | - | no |

#### GimmeSomeSlack

| check | what it reads | ticks today | cheapest | ticks it needs, or why | saves s per visit | site rebuilt on a saved map |
|---|---|---|---|---|---|---|
| `sc_conduit_invisible` | No pipe drawn on conduit cells; one cord per edge; hidden-conduit run owns no cord. | 0 (COUNT) | (b) | 2: Cords and pipes are drawn at once after the build. | - | yes |
| `sc_cords_slack` | Every cord edge is slack (1.4x chord), no bend tighter than minimum radius, excursion on long edges. | 0 (COUNT) | (b) | 2: Geometry of built cords read once. | - | yes |
| `sc_no_sharp_turn` | No forced or unforced sharp turns in any cord, at plug and junction ends too. | 0 (COUNT) | (b) | 2: Geometry read once. | - | yes |
| `sc_walls` | Cords never cross walls the grid does not run through. | 0 (COUNT) | (b) | 2: Geometry against walls read once. | - | yes |
| `sc_junction_strips` | Junction strips are drawn on tees and bends in every look. | 0 (COUNT) | (b) | 2: Strips drawn at junctions read once. | - | yes |
| `sc_dense_tangle` | Dense blocks of cords tangle only above the setting threshold. | 0 (COUNT) | (b) | 2: Tangle count read once per setting. | - | yes |
| `sc_no_repeat` | No two cords in a scene are drawn the same. | 0 (COUNT) | (b) | 2: Cord looks compared in one read. | - | yes |
| `sc_true_to_grid` | Drawn cord graph equals the power grid: same nets, ends and edges. | 0 (COUNT) | (b) | 2: Drawn graph vs grid read once per board. | - | yes |
| `sc_cords_under_items` | Cords under batteries, stacks, furniture, junction pieces and liquid draw dry or in the pit. | 0 (COUNT) | (b) | 2: Draw state of cords under items read once. | - | yes |
| `sc_cut_ends` | Cut cord ends read live or dead correctly on each side of the cut. | 0 (COUNT) | (c) | 6: Cut ends read after the cut lands; a few ticks. | - | yes |
| `sc_rewire_cost` | Rewiring a run costs the stated work or material. | 0 (COUNT) | (b) | 0: Cost of the rewire is read from the job def and the built stock. | - | yes |
| `sc_spans` | Aerial spans are drawn above pawns, below blueprints, with heads in the chosen look. | 0 (COUNT) | (b) | 3: Span draw and altitude read once. | - | yes |
| `sc_fallen_span` | A cut span lies on the ground as a fallen curve. | 0 (COUNT) | (c) | 30: A cut span falls; read after the cut lands. | - | yes |
| `sc_shock` | Fallen live wire shocks a pawn standing on it; dead wire shocks nobody. | 0 (COUNT) | (c) | 16: Shock is read after a settle; 16 total ticks. | - | yes |
| `sc_floor_end_shock` | A live floor end shocks, a dead or covered end spares, a fixer is spared. | 0 (COUNT) | (c) | 8: Floor end shock read after a few ticks. | - | yes |
| `sc_shock_reach` | Shock reach setting defaults to all and takes three values; switch off keeps reach. | 0 (COUNT) | (c) | 8: Reach at three values read per value. | - | yes |
| `sc_restring` | Restring job: drafted pawn gets none, work scheduler takes it, splicer spared, bystander shocked. | 0 (COUNT) | (c) | A pawn must take a job; window not read. | - | yes |
| `sc_tap_theft` | A tap clamp drains one way; a witness catches it and goodwill falls. | 0 (COUNT) | (c) | 250: A tap drain and a witness catch need one clamp event. | - | yes |
| `sc_four_looks` | All four cord looks load and switching look changes the textures drawn. | 0 (COUNT) | (b) | 0: Four looks load and switch. | - | yes |
| `sc_settings` | Every setting has its default, round-trips, and restores to default. | 0 (COUNT) | (a) | 0: Setting defaults, ranges and round trips are values the settings class holds. | - | yes |
| `sc_gravship` | Spans aboard a gravship fly or come down according to the keep-wires setting. | 0 (COUNT) | (c) | 30: A real flight and a landing are the claim. | - | yes |
| `sc_save_reload_wire_down` | A saved and reloaded map keeps the cut wire down and the cords true to grid. | 0 (COUNT) | (c) | Cut, save, reload, read; the settle before save is not read. | - | unknown |
| `sc_shock_restring` | Restringing a shocked wire rejoins it and clears the wire-down alert. | 0 (COUNT) | (c) | Restring job done by a colonist; work time not read. | - | unknown |
| `sc_owner_change` | Owner change cuts cross-owner wires when the setting is on, keeps them off. | 0 (COUNT) | (c) | 3: Owner change then a read of the cut state. | - | yes |
| `sc_fuel_ignition` | A fallen live wire ignites fuel when the setting is on. | 0 (COUNT) | (c) | A fallen wire ignites fuel after a sweep; window not read. | - | yes |
| `sc_statics_new_game` | Mod statics clear between games; nothing leaks into a new game. | 0 (COUNT) | (b) | 0: New game then read statics. | - | unknown |
| `sc_removal_consequence` | Removing a pole or conduit leaves the right cords, cut ends and alert. | 0 (COUNT) | (c) | 60: Removal then a settle read. | - | unknown |
| `sc_stub_joins` | Stub ends join the neighbouring run without a gap or a doubled cord. | 0 (COUNT) | (b) | 0: Join state read once. | - | unknown |
| `sc_battery_takes_looks` | A battery takes the run's look when joined and keeps it after a rebuild. | 104 (COUNT) | (c) | Battery look read after a 60-tick settle; need not read. | - | unknown |
| `sc_ship_ground_wire_snaps` | A span from a gravship pole to a ground pole snaps at launch, ground end stays down. | 30 (COUNT) | (c) | 30: A real flight with a cut aboard; the snap is read after landing. | - | unknown |
| `sc_switch_off_ends` | With the switches off, cord ends read as vanilla at both ends. | unknown | (b) | Switch off, read ends. | - | unknown |
| `sc_pole_icons_loaded` | Pole look icons load in the build menu. | 0 (COUNT) | (b) | 0: Icon textures read once. | - | unknown |
| `sc_pole_south_of_tree` | A pole south of a tree draws its span without being hidden. | 2 (COUNT) | (b) | 2: Build a tree and a pole, read the span draw. | - | unknown |
| `sc_no_roof_over_pole` | No roof is generated over a pole. | unknown | (b) | Read roof state once. | - | unknown |
| `sc_switch_light` | The lamp switch lights and unlights the lamp look. | unknown | (b) | Lamp switch, read draw. | - | unknown |
| `sc_restyle_whole_line` | Restyling one cord restyles the whole connected line. | unknown | (b) | Restyle one cord, read the whole line. | - | unknown |
| `sc_look_menu_icons` | Look menu icons show the looks. | 0 (COUNT) | (b) | 0: Icon textures read once. | - | yes |
| `sc_wall_lamp_looks` | Wall lamps take the cord look and draw on the wall face. | 2 (COUNT) | (b) | 2: Wall lamp looks read once; a picture look. | - | unknown |
| `P_MX_D00_n1_S0` | Matrix board D00/n1/S0: drawn cord graph is true to the grid. | 2 (COUNT) | (b) | 2: One board is built, 2 ticks let the cords draw, the graph is read once; the claim has no time in it. | - | no |
| `P_MX_D05_n10_S1` | Matrix board D05/n10/S1: drawn cord graph is true to the grid. | 2 (COUNT) | (b) | 2: One board is built, 2 ticks let the cords draw, the graph is read once; the claim has no time in it. | - | no |
| `P_MX_D10_n100_S2` | Matrix board D10/n100/S2: drawn cord graph is true to the grid. | 2 (COUNT) | (b) | 2: One board is built, 2 ticks let the cords draw, the graph is read once; the claim has no time in it. | - | no |
| `P_MX_D15_n1000_S3` | Matrix board D15/n1000/S3: drawn cord graph is true to the grid. | 2 (COUNT) | (b) | 2: One board is built, 2 ticks let the cords draw, the graph is read once; the claim has no time in it. | - | no |
| `P_MX_C00_empty` | Matrix board C00/empty: drawn cord graph is true to the grid. | 2 (COUNT) | (b) | 2: One board is built, 2 ticks let the cords draw, the graph is read once; the claim has no time in it. | - | no |
| `P_MX_F00_T0_S0` | Matrix board F00/T0/S0: drawn cord graph is true to the grid. | 2 (COUNT) | (b) | 2: One board is built, 2 ticks let the cords draw, the graph is read once; the claim has no time in it. | - | no |
| `P_MX_F04_T1_S0` | Matrix board F04/T1/S0: drawn cord graph is true to the grid. | 2 (COUNT) | (b) | 2: One board is built, 2 ticks let the cords draw, the graph is read once; the claim has no time in it. | - | no |
| `P_MX_F11_T2_S3` | Matrix board F11/T2/S3: drawn cord graph is true to the grid. | 2 (COUNT) | (b) | 2: One board is built, 2 ticks let the cords draw, the graph is read once; the claim has no time in it. | - | no |
| `P_MX_F13_T3_S1` | Matrix board F13/T3/S1: drawn cord graph is true to the grid. | 2 (COUNT) | (b) | 2: One board is built, 2 ticks let the cords draw, the graph is read once; the claim has no time in it. | - | no |
| `P_MX_F18_T4_S2` | Matrix board F18/T4/S2: drawn cord graph is true to the grid. | 2 (COUNT) | (b) | 2: One board is built, 2 ticks let the cords draw, the graph is read once; the claim has no time in it. | - | no |
| `P_MX_F21_T5_S1` | Matrix board F21/T5/S1: drawn cord graph is true to the grid. | 2 (COUNT) | (b) | 2: One board is built, 2 ticks let the cords draw, the graph is read once; the claim has no time in it. | - | no |
| `P_MX_F25_T6_S1` | Matrix board F25/T6/S1: drawn cord graph is true to the grid. | 2 (COUNT) | (b) | 2: One board is built, 2 ticks let the cords draw, the graph is read once; the claim has no time in it. | - | no |
| `P_MX_F30_T7_S2` | Matrix board F30/T7/S2: drawn cord graph is true to the grid. | 2 (COUNT) | (b) | 2: One board is built, 2 ticks let the cords draw, the graph is read once; the claim has no time in it. | - | no |
| `P_MX_F33_T8_S1` | Matrix board F33/T8/S1: drawn cord graph is true to the grid. | 2 (COUNT) | (b) | 2: One board is built, 2 ticks let the cords draw, the graph is read once; the claim has no time in it. | - | no |
| `P_MX_F39_T9_S3` | Matrix board F39/T9/S3: drawn cord graph is true to the grid. | 2 (COUNT) | (b) | 2: One board is built, 2 ticks let the cords draw, the graph is read once; the claim has no time in it. | - | no |
| `P_MX_F42_T10_S2` | Matrix board F42/T10/S2: drawn cord graph is true to the grid. | 2 (COUNT) | (b) | 2: One board is built, 2 ticks let the cords draw, the graph is read once; the claim has no time in it. | - | no |
| `P_MX_F47_T11_S3` | Matrix board F47/T11/S3: drawn cord graph is true to the grid. | 2 (COUNT) | (b) | 2: One board is built, 2 ticks let the cords draw, the graph is read once; the claim has no time in it. | - | no |
| `P_MX_F51_T12_S3` | Matrix board F51/T12/S3: drawn cord graph is true to the grid. | 2 (COUNT) | (b) | 2: One board is built, 2 ticks let the cords draw, the graph is read once; the claim has no time in it. | - | no |
| `P_MX_F54_T13_S2` | Matrix board F54/T13/S2: drawn cord graph is true to the grid. | 2 (COUNT) | (b) | 2: One board is built, 2 ticks let the cords draw, the graph is read once; the claim has no time in it. | - | no |
| `P_MX_F56_T14_S0` | Matrix board F56/T14/S0: drawn cord graph is true to the grid. | 2 (COUNT) | (b) | 2: One board is built, 2 ticks let the cords draw, the graph is read once; the claim has no time in it. | - | no |
| `P_MX_F60_T15_S0` | Matrix board F60/T15/S0: drawn cord graph is true to the grid. | 2 (COUNT) | (b) | 2: One board is built, 2 ticks let the cords draw, the graph is read once; the claim has no time in it. | - | no |
| `P_MX_A04_N3_R12_fallen` | Matrix board A04/N3/R12/fallen: drawn cord graph is true to the grid. | 35 (COUNT) | (c) | The claim reads the graph after a cut or kill, so the cut must take effect; the fall needs an advance of unkn… | - | no |
| `P_MX_A05_N3_R19_up` | Matrix board A05/N3/R19/up: drawn cord graph is true to the grid. | 35 (COUNT) | (c) | The claim reads the graph after a cut or kill, so the cut must take effect; the fall needs an advance of unkn… | - | no |
| `P_MX_A06_N5_R6_fallen` | Matrix board A06/N5/R6/fallen: drawn cord graph is true to the grid. | 35 (COUNT) | (c) | The claim reads the graph after a cut or kill, so the cut must take effect; the fall needs an advance of unkn… | - | no |
| `P_MX_A07_N5_R12_up` | Matrix board A07/N5/R12/up: drawn cord graph is true to the grid. | 35 (COUNT) | (c) | The claim reads the graph after a cut or kill, so the cut must take effect; the fall needs an advance of unkn… | - | no |
| `P_MX_A08_N5_R19_cut` | Matrix board A08/N5/R19/cut: drawn cord graph is true to the grid. | 35 (COUNT) | (c) | The claim reads the graph after a cut or kill, so the cut must take effect; the fall needs an advance of unkn… | - | no |
| `P_MX_A09_N2_R6_cut` | Matrix board A09/N2/R6/cut: drawn cord graph is true to the grid. | 35 (COUNT) | (c) | The claim reads the graph after a cut or kill, so the cut must take effect; the fall needs an advance of unkn… | - | no |
| `P_MX_A10_N2_R12_fallen` | Matrix board A10/N2/R12/fallen: drawn cord graph is true to the grid. | 35 (COUNT) | (c) | The claim reads the graph after a cut or kill, so the cut must take effect; the fall needs an advance of unkn… | - | no |
| `P_MX_A11_N2_R19_up` | Matrix board A11/N2/R19/up: drawn cord graph is true to the grid. | 35 (COUNT) | (c) | The claim reads the graph after a cut or kill, so the cut must take effect; the fall needs an advance of unkn… | - | no |
| `P_MX_A12_N3_R6_fallen` | Matrix board A12/N3/R6/fallen: drawn cord graph is true to the grid. | 35 (COUNT) | (c) | The claim reads the graph after a cut or kill, so the cut must take effect; the fall needs an advance of unkn… | - | no |
| `P_M1_conduit_transparent` | Row M1 conduit transparent | 2 (COUNT) | (b) | 2: Build the site, 2 ticks for cords to draw, read the census once. | - | yes |
| `P_M1_cords_exist` | Row M1 cords exist | 0 (COUNT) | (b) | 0: Build the site, 2 ticks for cords to draw, read the census once. | - | yes |
| `P_M1_node_census` | Row M1 node census | 0 (COUNT) | (b) | 0: Build the site, 2 ticks for cords to draw, read the census once. | - | yes |
| `P_M1c_end_pieces` | Row M1c end pieces | 0 (COUNT) | (b) | 0: Build the site, 2 ticks for cords to draw, read the census once. | - | yes |
| `P_M1h_cords_drawn_into_holes` | Row M1h cords drawn into holes | 0 (COUNT) | (b) | 0: Build the site, 2 ticks for cords to draw, read the census once. | - | yes |
| `P_M2b_no_vertex_unwalkable` | Row M2b no vertex unwalkable | 0 (COUNT) | (b) | 0: Build the site, 2 ticks for cords to draw, read the census once. | - | yes |
| `P_M2c_no_sharp_bends` | Row M2c no sharp bends | 0 (COUNT) | (b) | 0: Build the site, 2 ticks for cords to draw, read the census once. | - | yes |
| `P_M6_overlay_lines_intact` | Row M6 overlay lines intact | 0 (COUNT) | (b) | 0: Build the site, 2 ticks for cords to draw, read the census once. | - | yes |
| `P_M5_local_invalidation` | Row M5 local invalidation | 2 (COUNT) | (c) | 4: An edit then a read: the cord rebuild after the edit needs a few ticks. | - | yes |
| `P_M8_break_two_ends_live_dead` | Row M8 break two ends live dead | 2 (COUNT) | (c) | 4: An edit then a read: the cord rebuild after the edit needs a few ticks. | - | yes |
| `P_M2_cords_only_within_net` | Row M2 cords only within net | 0 (COUNT) | (c) | 4: An edit then a read: the cord rebuild after the edit needs a few ticks. | - | yes |
| `P_B1_rope_settle` | Row B1 rope settle | 4 (COUNT) | (b) | 4: Read the strands and strips after the site has built; 4 cumulative ticks. | - | yes |
| `P_B6_tangle_lit_strips` | Row B6 tangle lit strips | 0 (COUNT) | (b) | 0: Read the strands and strips after the site has built; 4 cumulative ticks. | - | yes |
| `P_B3c_spark_rides_whip` | Row B3c spark rides whip | 0 (COUNT) | (b) | 0: Read the strands and strips after the site has built; 4 cumulative ticks. | - | yes |
| `P_B3_whip_live_ends` | Row B3 whip live ends | 0 (COUNT) | (b) | 0: Read the strands and strips after the site has built; 4 cumulative ticks. | - | yes |
| `P_SW3_break_readout_off_no_glow_no_whip` | Row SW3 break readout off no glow no whip | 0 (COUNT) | (b) | 0: Flip a setting and read what is drawn or built; no time in the claim. | - | yes |
| `P_SW4_sparks_only_overlay_shut_no_glow` | Row SW4 sparks only overlay shut no glow | 0 (COUNT) | (b) | 0: Flip a setting and read what is drawn or built; no time in the claim. | - | yes |
| `P_B4b_sparks_thrown_ticking` | Row B4b sparks thrown ticking | 160 (COUNT) | (c) | Sparks are thrown by a tick event; the claim needs it to fire once; interval not read. | - | yes |
| `P_B4c_spark_intensity_scales_downed` | Row B4c spark intensity scales downed | 0 (COUNT) | (c) | Intensity scale is read from sparks thrown; needs the throw to happen per setting. | - | yes |
| `P_B4d_spark_budget_shared_visible_first` | Row B4d spark budget shared visible first | 5 (COUNT) | (c) | 5: Budget shared across ends is read after a few ticks. | - | yes |
| `P_M1e_machine_on_inwall_run_draws_a_cord` | Row M1e machine on inwall run draws a cord | 0 (COUNT) | (b) | 0: Flip a setting and read what is drawn or built; no time in the claim. | - | yes |
| `P_M1f_machine_on_hidden_conduit_draws_none` | Row M1f machine on hidden conduit draws none | 0 (COUNT) | (b) | 0: Flip a setting and read what is drawn or built; no time in the claim. | - | yes |
| `P_B7_ground_cords_never_sway` | Row B7 ground cords never sway | 32 (COUNT) | (c) | 30: B7 needs 30 ticks to see that ground cords do not sway; B5/B8/B9 read a draw state once. | - | yes |
| `P_B5_selection_highlight` | Row B5 selection highlight | 0 (COUNT) | (c) | 30: B7 needs 30 ticks to see that ground cords do not sway; B5/B8/B9 read a draw state once. | - | yes |
| `P_SW1_highlight_off_draws_no_ring` | Row SW1 highlight off draws no ring | 0 (COUNT) | (b) | 0: Flip a setting and read what is drawn or built; no time in the claim. | - | yes |
| `P_SW2_lod_off_far_zoom_draws_full` | Row SW2 lod off far zoom draws full | 0 (COUNT) | (b) | 0: Flip a setting and read what is drawn or built; no time in the claim. | - | yes |
| `P_B8_lod_far_zoom` | Row B8 lod far zoom | 0 (COUNT) | (c) | 30: B7 needs 30 ticks to see that ground cords do not sway; B5/B8/B9 read a draw state once. | - | yes |
| `P_B9_cutscene_guard_idle` | Row B9 cutscene guard idle | 0 (COUNT) | (c) | 30: B7 needs 30 ticks to see that ground cords do not sway; B5/B8/B9 read a draw state once. | - | yes |
| `P_B6b_strips_dark_when_dead` | Row B6b strips dark when dead | 260 (COUNT) | (c) | 250: Strips go dark after a watchdog sweep of the dead net. | 0.02 (MEASURED) | yes |
| `P_M10_tangle_threshold_setting` | Row M10 tangle threshold setting | 4 (COUNT) | (b) | 4: Setting read and a timed rebuild; no game clock needed beyond the rebuild. | - | yes |
| `P_M11_dive_through_setting` | Row M11 dive through setting | 6 (COUNT) | (b) | 3: Set and read once; A8 needs one tick for the dirty flag. | 0.01 (MEASURED) | yes |
| `P_M12a_slide_under_off_plug_on_cell_centre` | Row M12a slide under off plug on cell centre | 2 (COUNT) | (b) | 2: Set and read once; A8 needs one tick for the dirty flag. | - | yes |
| `P_M12b_slide_under_on_plug_off_centre` | Row M12b slide under on plug off centre | 0 (COUNT) | (b) | 0: Set and read once; A8 needs one tick for the dirty flag. | - | yes |
| `P_B13_hidden_conduit_hookup_not_drawn` | Row B13 hidden conduit hookup not drawn | 3 (COUNT) | (b) | 3: Set and read once; A8 needs one tick for the dirty flag. | - | yes |
| `P_SW5_hide_hookup_off_leaves_vanilla_wire` | Row SW5 hide hookup off leaves vanilla wire | 0 (COUNT) | (b) | 0: Flip a setting and read what is drawn or built; no time in the claim. | - | yes |
| `P_SW6_needless_loops_off_reaches_builder` | Row SW6 needless loops off reaches builder | 0 (COUNT) | (b) | 0: Flip a setting and read what is drawn or built; no time in the claim. | - | yes |
| `P_P1B_perf_rebuild` | Row P1B perf rebuild | 0 (COUNT) | (b) | 0: Setting read and a timed rebuild; no game clock needed beyond the rebuild. | - | yes |
| `P_A8_same_frame_dirty_not_dropped` | Row A8 same frame dirty not dropped | 6 (COUNT) | (b) | 3: Set and read once; A8 needs one tick for the dirty flag. | 0.01 (MEASURED) | yes |
| `P_ST1_styles_textures_load` | Row ST1 styles textures load | 0 (COUNT) | (b) | 0: Texture load, texture change and settings round-trip read once. | - | yes |
| `P_ST2_switch_changes_textures` | Row ST2 switch changes textures | 0 (COUNT) | (b) | 0: Texture load, texture change and settings round-trip read once. | - | yes |
| `P_ST3_extcord_colour_modes` | Row ST3 extcord colour modes | 2 (COUNT) | (b) | 0: Texture load, texture change and settings round-trip read once. | - | yes |
| `P_ST4_settings_roundtrip` | Row ST4 settings roundtrip | 0 (COUNT) | (b) | 0: Texture load, texture change and settings round-trip read once. | - | yes |
| `P_ST5_restore_default_and_master` | Row ST5 restore default and master | 1 (COUNT) | (b) | 0: Texture load, texture change and settings round-trip read once. | - | yes |
| `P_M8c_source_off_reads_dead_250` | Row M8c source off reads dead 250 | 260 (COUNT) | (c) | 250: Reads dead after the source is off for the row's own 250-tick window. | 0.02 (MEASURED) | yes |
| `P_M7_off_restores_vanilla` | Row M7 off restores vanilla | 2 (COUNT) | (b) | 2: Flip the master setting and read once; the mod's own off path draws vanilla at once. | - | yes |
| `P_M7b_on_again_invisible` | Row M7b on again invisible | 0 (COUNT) | (b) | 0: Flip the master setting and read once; the mod's own off path draws vanilla at once. | - | yes |
| `P_M13a_linked_one_net_across_gap` | Row M13a linked one net across gap | 3 (COUNT) | (b) | 3: Read the linked state, refusals, altitude or draw state once. | - | yes |
| `P_M13b_far_consumer_powered` | Row M13b far consumer powered | 210 (COUNT) | (c) | 210: A consumer is switched on at most every 200 ticks, so 210 is needed. | - | yes |
| `P_M13c_unlink_two_nets_relink_one` | Row M13c unlink two nets relink one | 33 (COUNT) | (c) | 3: Edit and read; the net recompute needs a few ticks. | 0.06 (MEASURED) | yes |
| `P_M13d_refusals` | Row M13d refusals | 0 (COUNT) | (b) | 0: Read the linked state, refusals, altitude or draw state once. | - | yes |
| `P_M13e_hostile_mast_not_autolinked` | Row M13e hostile mast not autolinked | 0 (COUNT) | (b) | 0: Read the linked state, refusals, altitude or draw state once. | - | yes |
| `P_R1_span_altitude_above_pawns_below_blueprints` | Row R1 span altitude above pawns below blueprints | 0 (COUNT) | (b) | 0: Read the linked state, refusals, altitude or draw state once. | - | yes |
| `P_R2_spans_and_heads_drawn` | Row R2 spans and heads drawn | 0 (COUNT) | (b) | 0: Read the linked state, refusals, altitude or draw state once. | - | yes |
| `P_M14_gap_control_without_fix` | Row M14 gap control without fix | 2 (COUNT) | (b) | 2: Read the linked state, refusals, altitude or draw state once. | - | yes |
| `P_M14a_remove_middle_both_ends_resolve` | Row M14a remove middle both ends resolve | 264 (COUNT) | (c) | 250: Both ends resolve after one watchdog sweep. | 0.03 (MEASURED) | yes |
| `P_M14b_dead_pole_drops_live_and_dead_cords` | Row M14b dead pole drops live and dead cords | 2 (COUNT) | (c) | 3: Edit and read; the net recompute needs a few ticks. | - | yes |
| `P_M14c_live_tip_glows` | Row M14c live tip glows | 0 (COUNT) | (b) | 0: Read the linked state, refusals, altitude or draw state once. | - | yes |
| `P_M15_explosion_cuts_span` | Row M15 explosion cuts span | 30 (COUNT) | (c) | 30: Explosion then 30 ticks for the cut to land. | - | yes |
| `P_M15a_wire_down_alert_lists_cut` | Row M15a wire down alert lists cut | 0 (COUNT) | (b) | 0: Read the linked state, refusals, altitude or draw state once. | - | yes |
| `P_M15b_restring_rejoins` | Row M15b restring rejoins | 3 (COUNT) | (c) | 3: Edit and read; the net recompute needs a few ticks. | - | yes |
| `P_M15c_wire_down_alert_clears_on_restring` | Row M15c wire down alert clears on restring | 0 (COUNT) | (b) | 0: Read the linked state, refusals, altitude or draw state once. | - | yes |
| `P_M15e_restring_is_a_colonist_job` | Row M15e restring is a colonist job | 7 (COUNT) | (c) | A colonist must take the job and do it; the work time is not read. | - | yes |
| `P_M15f_restring_joined_run_one_look` | Row M15f restring joined run one look | 5 (COUNT) | (c) | A colonist restrings and the joined run reads one look; work time not read. | - | yes |
| `P_M15d_diagonal_cut_halves_meet_on_line` | Row M15d diagonal cut halves meet on line | 35 (COUNT) | (c) | 3: Edit and read; the net recompute needs a few ticks. | 0.06 (MEASURED) | yes |
| `P_R3_sway_proxy` | Row R3 sway proxy | 0 (COUNT) | (b) | 0: Read the linked state, refusals, altitude or draw state once. | - | yes |
| `P_R3b_sway_looks_each_draw` | Row R3b sway looks each draw | 0 (COUNT) | (b) | 0: Read the linked state, refusals, altitude or draw state once. | - | yes |
| `P_M19_tap_drains_one_way` | Row M19 tap drains one way | 815 (COUNT) | (c) | 300: One tap event (a 250-tick clamp, tap_goodwill.py:18) plus margin shows the drain. | 1.03 (MEASURED) | yes |
| `P_M19n_taps_off_control` | Row M19n taps off control | 640 (COUNT) | (c) | 300: Same tap event needed to show no drain. | 0.68 (MEASURED) | yes |
| `P_M19m_tap_mixed_net_connects_own_conduit` | Row M19m tap mixed net connects own conduit | 305 (COUNT) | (c) | 300: Same tap event needed. | 0.01 (MEASURED) | yes |
| `P_PT_daily_call_unseen_costs_nothing` | Row PT daily call unseen costs nothing | 300 (COUNT) | (c) | 250: The daily call fires on a 250-tick clamp event; WINDOW 300 covers one (tap_goodwill.py:18). | 0.1 (MEASURED) | no |
| `P_PT_daily_call_seen_costs_goodwill` | Row PT daily call seen costs goodwill | 300 (COUNT) | (c) | 250: The daily call fires on a 250-tick clamp event; WINDOW 300 covers one (tap_goodwill.py:18). | 0.1 (MEASURED) | no |
| `P_PT_daily_call_removed_costs_nothing` | Row PT daily call removed costs nothing | 300 (COUNT) | (c) | 250: The daily call fires on a 250-tick clamp event; WINDOW 300 covers one (tap_goodwill.py:18). | 0.1 (MEASURED) | no |
| `P_M17_owner_change_cuts_cross_owner_wires` | Row M17 owner change cuts cross owner wires | 3 (COUNT) | (c) | 3: Edit and read; the net recompute needs a few ticks. | - | yes |
| `P_M20a_fallen_wire_shock_flip` | Row M20a fallen wire shock flip | 536 (COUNT) | (c) | A fallen wire's shock, knockback or ignition is a sweep effect; per-flip window not read. | - | yes |
| `P_M20b_fallen_wire_knockback_flip` | Row M20b fallen wire knockback flip | 0 (COUNT) | (c) | A fallen wire's shock, knockback or ignition is a sweep effect; per-flip window not read. | - | yes |
| `P_M20c_fallen_wire_ignites_flip` | Row M20c fallen wire ignites flip | 0 (COUNT) | (c) | A fallen wire's shock, knockback or ignition is a sweep effect; per-flip window not read. | - | yes |
| `P_M20e_shock_cells_die_with_wire` | Row M20e shock cells die with wire | 253 (COUNT) | (c) | Shock cells die with the wire after a sweep; keep-wires setting round-trip is a read. | - | yes |
| `P_M20d_keep_wires_setting_roundtrip` | Row M20d keep wires setting roundtrip | 0 (COUNT) | (c) | Shock cells die with the wire after a sweep; keep-wires setting round-trip is a read. | - | yes |
| `P_M21a_cut_wires_on_owner_change_off_keeps_link` | Row M21a cut wires on owner change off keeps link | 263 (COUNT) | (c) | Owner-change cut needs a sweep; drip loops read the sampled curve. | - | yes |
| `P_M21b_cut_wires_on_owner_change_on_cuts_link` | Row M21b cut wires on owner change on cuts link | 0 (COUNT) | (c) | Owner-change cut needs a sweep; drip loops read the sampled curve. | - | yes |
| `P_M21c_drip_loops_off_plain_curve` | Row M21c drip loops off plain curve | 0 (COUNT) | (c) | Owner-change cut needs a sweep; drip loops read the sampled curve. | - | yes |
| `P_M21d_drip_loops_on_loop_samples` | Row M21d drip loops on loop samples | 0 (COUNT) | (c) | Owner-change cut needs a sweep; drip loops read the sampled curve. | - | yes |
| `P_M22a_kinetic_sway_on_swings_never_cuts` | Row M22a kinetic sway on swings never cuts | 6 (COUNT) | (c) | 3: A sway needs a few ticks to swing or not. | 0.01 (MEASURED) | yes |
| `P_M22b_kinetic_sway_off_does_nothing` | Row M22b kinetic sway off does nothing | 6 (COUNT) | (c) | 3: A sway needs a few ticks to swing or not. | 0.01 (MEASURED) | yes |
| `P_M21e_keep_wires_on_gravship_off_setting_state` | Row M21e keep wires on gravship off setting state | 0 (COUNT) | (b) | 0: Setting state read; the setting default and round trip are a pure read. | - | yes |
| `P_M21f_keep_wires_on_gravship_on_setting_state` | Row M21f keep wires on gravship on setting state | 0 (COUNT) | (b) | 0: Setting state read; the setting default and round trip are a pure read. | - | yes |
| `P_S1_pick_reaches_blueprint` | Row S1 pick reaches blueprint | 2 (COUNT) | (b) | 2: Place, pick and read the look once. | - | yes |
| `P_S2_blueprint_frame_building` | Row S2 blueprint frame building | 3 (COUNT) | (b) | 2: Place, pick and read the look once. | - | yes |
| `P_S3_god_mode` | Row S3 god mode | 3 (COUNT) | (b) | 2: Place, pick and read the look once. | - | yes |
| `P_S4_copy_carries_look` | Row S4 copy carries look | 3 (COUNT) | (b) | 2: Place, pick and read the look once. | - | yes |
| `P_S5_reinstall_keeps_look` | Row S5 reinstall keeps look | 3 (COUNT) | (b) | 2: Place, pick and read the look once. | - | yes |
| `P_S8_legacy_unstyled_draws_default` | Row S8 legacy unstyled draws default | 3 (COUNT) | (b) | 2: Place, pick and read the look once. | - | yes |
| `P_S8b_legacy_joined_to_styled_stores_look` | Row S8b legacy joined to styled stores look | 5 (COUNT) | (b) | 2: Place, pick and read the look once. | 0.01 (MEASURED) | yes |
| `P_S6_spans_in_pole_look` | Row S6 spans in pole look | 0 (COUNT) | (b) | 0: Place, pick and read the look once. | - | yes |
| `P_S9a_two_runs_two_styles` | Row S9a two runs two styles | 2 (COUNT) | (b) | 2: Place, pick and read the look once. | - | yes |
| `P_S9b_bridge_largest_wins` | Row S9b bridge largest wins | 0 (COUNT) | (b) | 0: Place, pick and read the look once. | - | yes |
| `P_S9c_split_keeps_styles` | Row S9c split keeps styles | 0 (COUNT) | (b) | 0: Place, pick and read the look once. | - | yes |
| `P_S9d_restyle_and_materials` | Row S9d restyle and materials | 3 (COUNT) | (b) | 2: Place, pick and read the look once. | - | yes |
| `P_S10_legacy_default_materials` | Row S10 legacy default materials | 3 (COUNT) | (b) | 2: Place, pick and read the look once. | - | yes |
| `P_S11_lamp_master_off_vanilla` | Row S11 lamp master off vanilla | 0 (COUNT) | (b) | 0: Place, pick and read the look once. | - | yes |
| `P_S12a_D1_legacy_run_one_look` | Row S12a D1 legacy run one look | 0 (COUNT) | (b) | 0: Place, pick and read the look once. | - | yes |
| `P_S12b_D7_bulk_spawn_cost` | Row S12b D7 bulk spawn cost | 0 (COUNT) | (b) | 0: Place, pick and read the look once. | - | yes |
| `P_S12c_D5_multilink_one_frame` | Row S12c D5 multilink one frame | 0 (COUNT) | (b) | 0: Place, pick and read the look once. | - | yes |
| `P_S12e_batched_links_merge` | Row S12e batched links merge | 0 (COUNT) | (b) | 0: Place, pick and read the look once. | - | yes |
| `P_S7_save_load_styles` | Row S7 save load styles | 0 (COUNT) | (b) | 0: Save, load, read look; no tick advance in the claim. | - | yes |
| `P_S12d_D4_pending_queue_save` | Row S12d D4 pending queue save | 0 (COUNT) | (b) | 0: Save, load, read look; no tick advance in the claim. | - | no |
| `P_SC_doorway_run_is_one_cord` | Row SC doorway run is one cord | 3 (COUNT) | (b) | 3: Geometry or cut end state read after the build. | - | yes |
| `P_SC_cut_never_powered_both_dead` | Row SC cut never powered both dead | 5 (COUNT) | (b) | 5: Geometry or cut end state read after the build. | - | yes |
| `P_SC_cut_battery_each_side_both_live` | Row SC cut battery each side both live | 8 (COUNT) | (b) | 5: Geometry or cut end state read after the build. | 0.01 (MEASURED) | yes |
| `P_SC_bend_draws_no_joint_tee_draws_one` | Row SC bend draws no joint tee draws one | 0 (COUNT) | (b) | 0: Geometry or cut end state read after the build. | - | yes |
| `P_SC_sparse_room_no_tangle` | Row SC sparse room no tangle | 6 (COUNT) | (b) | 5: Geometry or cut end state read after the build. | - | yes |
| `P_SC_cords_all_slack` | Row SC cords all slack | 0 (COUNT) | (b) | 0: Geometry or cut end state read after the build. | - | yes |
| `P_SC_no_two_cords_alike` | Row SC no two cords alike | 0 (COUNT) | (b) | 0: Geometry or cut end state read after the build. | - | yes |
| `P_SC_restring_drafted_no_job` | Row SC restring drafted no job | 600 (COUNT) | (c) | A drafted pawn and a work-scheduler pawn must be seen taking or not taking a job; window not read. | - | yes |
| `P_SC_restring_work_scheduler_takes_it` | Row SC restring work scheduler takes it | 0 (COUNT) | (c) | A drafted pawn and a work-scheduler pawn must be seen taking or not taking a job; window not read. | - | yes |
| `P_SC_splicer_spared_bystander_shocked` | Row SC splicer spared bystander shocked | 9 (COUNT) | (c) | A drafted pawn and a work-scheduler pawn must be seen taking or not taking a job; window not read. | - | yes |
| `P_SC_dead_wire_shocks_nobody` | Row SC dead wire shocks nobody | 0 (COUNT) | (c) | A dead wire shocks nobody and lights no fuel over a window; window not read. | - | yes |
| `P_SC_floor_end_live_shocks` | Row SC floor end live shocks | 0 (COUNT) | (c) | 8: A floor end shock is read after a few ticks. | - | yes |
| `P_SC_floor_end_dead_spares` | Row SC floor end dead spares | 0 (COUNT) | (c) | 8: A floor end shock is read after a few ticks. | - | yes |
| `P_SC_floor_end_cord_behind_spares` | Row SC floor end cord behind spares | 0 (COUNT) | (c) | 8: A floor end shock is read after a few ticks. | - | yes |
| `P_SC_floor_end_unfinished_run_bites` | Row SC floor end unfinished run bites | 8 (COUNT) | (c) | 8: A floor end shock is read after a few ticks. | - | yes |
| `P_SC_floor_end_bites_aerial_master_off` | Row SC floor end bites aerial master off | 0 (COUNT) | (c) | 8: A floor end shock is read after a few ticks. | - | yes |
| `P_SC_floor_end_every_end_over_spark_budget` | Row SC floor end every end over spark budget | 0 (COUNT) | (c) | 8: A floor end shock is read after a few ticks. | - | yes |
| `P_SC_floor_end_fixer_spared_other_builder_shocked` | Row SC floor end fixer spared other builder shocked | 8 (COUNT) | (c) | 8: A floor end shock is read after a few ticks. | - | yes |
| `P_SC_shock_reach_default_all` | Row SC shock reach default all | 0 (COUNT) | (a) | 0: Setting defaults are in code; a pure read of the settings class. | - | yes |
| `P_SC_shock_reach_three_values` | Row SC shock reach three values | 0 (COUNT) | (c) | 8: Reach at three values is read per value after a short settle. | - | yes |
| `P_SC_shock_switch_default_on` | Row SC shock switch default on | 0 (COUNT) | (a) | 0: Setting defaults are in code; a pure read of the settings class. | - | yes |
| `P_SC_shock_switch_off_keeps_reach` | Row SC shock switch off keeps reach | 0 (COUNT) | (c) | 8: Reach at three values is read per value after a short settle. | - | yes |
| `P_SC_shock_reach_deck_cord_per_value` | Row SC shock reach deck cord per value | 8 (COUNT) | (c) | 8: Reach at three values is read per value after a short settle. | - | yes |
| `P_SC_dead_wire_lights_no_fuel` | Row SC dead wire lights no fuel | 0 (COUNT) | (c) | A dead wire shocks nobody and lights no fuel over a window; window not read. | - | yes |
| `P_SC_under_battery_dry` | Row SC under battery dry | 11 (COUNT) | (b) | 2: Build items and read cord draw state once. | 0.02 (MEASURED) | yes |
| `P_SC_under_item_stack_dry` | Row SC under item stack dry | 0 (COUNT) | (b) | 0: Build items and read cord draw state once. | - | yes |
| `P_SC_under_furniture_dry` | Row SC under furniture dry | 0 (COUNT) | (b) | 0: Build items and read cord draw state once. | - | yes |
| `P_SC_under_junction_piece_dry` | Row SC under junction piece dry | 0 (COUNT) | (b) | 0: Build items and read cord draw state once. | - | yes |
| `P_SC_under_liquid_pit` | Row SC under liquid pit | 0 (COUNT) | (b) | 0: Build items and read cord draw state once. | - | yes |
| `P_SC_cord_end_one_kind` | Row SC cord end one kind | 6 (COUNT) | (b) | 2: Build items and read cord draw state once. | 0.01 (MEASURED) | yes |
| `P_SC_box_stub_slope` | Row SC box stub slope | 0 (COUNT) | (b) | 0: Build items and read cord draw state once. | - | yes |
| `P_D1_zero_tick_rereads_same` | Row D1 zero tick rereads same | 0 (COUNT) | (b) | 0: A re-read of boards already built; D2 uses a fresh CordBuilder. | - | no |
| `P_D2_fresh_builder_same` | Row D2 fresh builder same | 0 (COUNT) | (b) | 0: A re-read of boards already built; D2 uses a fresh CordBuilder. | - | no |
| `P_SL1_save_landed_new_file_only` | Row SL1 save landed new file only | 3 (COUNT) | (b) | 3: Save then load then read; no tick advance in the claim. | - | no |
| `P_SL2_save_names_no_class_of_ours` | Row SL2 save names no class of ours | 3 (COUNT) | (b) | 3: Save then load then read; no tick advance in the claim. | - | no |
| `P_SL3_after_load_census_equal` | Row SL3 after load census equal | 3 (COUNT) | (b) | 3: Save then load then read; no tick advance in the claim. | - | no |
| `P_WD_save_before_cut_refused` | Row WD save before cut refused | unknown | (b) | 0: A refusal read at save time. | - | unknown |
| `P_WD_reload_true_to_grid` | Row WD reload true to grid | unknown | (c) | The cut wire must be down (a settle), then save and reload; window not read. | - | unknown |
| `P_WD_reload_live_dead_ends_equal` | Row WD reload live dead ends equal | unknown | (c) | The cut wire must be down (a settle), then save and reload; window not read. | - | unknown |
| `P_Z_log_budget` | Row Z log budget | unknown | (d) | The log budget is the output of the whole run; no part can be skipped without changing what is counted. | - | no |
| `P_SC_statics_clear_between_games` | Row SC statics clear between games | 0 (COUNT) | (b) | 0: A new game is started and statics read. | - | no |
| `P_GS1_keep_wires_on_gravship_on_aboard_span_flies` | Row GS1 keep wires on gravship on aboard span flies | 30 (COUNT) | (c) | 30: A real launch, flight and landing are the claim; 30 ticks after landing. | - | unknown |
| `P_GS1_keep_wires_on_gravship_off_aboard_span_taken_down` | Row GS1 keep wires on gravship off aboard span taken down | 30 (COUNT) | (c) | 30: A real launch, flight and landing are the claim; 30 ticks after landing. | - | unknown |
| `P_GS2_prelaunch_cords_fail_on_landed_map` | Row GS2 prelaunch cords fail on landed map | 3 (COUNT) | (b) | 3: Read the cord census before the launch. | - | unknown |
| `P_GS3_auto_link_on_keep_wires_off_span_stays_down` | Row GS3 auto link on keep wires off span stays down | 30 (COUNT) | (c) | 30: A real launch, flight and landing are the claim; 30 ticks after landing. | - | unknown |
| `live_cord_texture_station1` | The cord texture reads correctly on screen at station 1 (picture look). | unknown | (b) | A picture to be looked at (UNRESOLVED on ArchSmall, visit_1/SUMMARY.md). | - | unknown |
| `live_wall_faces_station1_3` | Wall faces over walls draw correctly at stations 1 to 3 (picture look). | unknown | (b) | A picture to be looked at (UNRESOLVED on ArchSmall, visit_1/SUMMARY.md). | - | unknown |
| `sc_cord_entry_pump` | A cord entering a pump draws into the pump face. | 4 (COUNT) | (b) | 4: Place a pump and a cord, read the entry draw once. | - | unknown |
| `sc_electrified_liquid_live` | Electrified liquid shocks pawns who step into it and clears when the wire dies. | 820 (COUNT) | (c) | A pawn must stand in electrified liquid over an event; interval not read. | - | yes |
| `sc_every_switch_off` | With every switch off, power behaves as vanilla. | 0 (COUNT) | (b) | 0: All switches off, power reads vanilla; read once. | - | yes |
| `sc_fallen_wire_curve_look` | A fallen wire's curve looks right on the ground. | unknown | (b) | A picture of a curve; state read once. | - | unknown |
| `sc_ignition_wind_sway_live` | Wind sway of a span does not ignite or cut it. | 11 (COUNT) | (c) | 10: A few ticks of wind to see that the span does not ignite or cut. | - | yes |
| `sc_launch_warns_snapping_wires` | The launch dialog names the wires that will snap. | 0 (COUNT) | (b) | 0: Dialog text read once. | - | unknown |
| `sc_lone_pole_broken_wires` | A lone pole with broken wires reads clicks and states right. | unknown | (b) | Clicks read once. | - | unknown |
| `sc_rejoin_clears_cut_wire` | Rejoining a cut wire clears the cut state. | unknown | (b) | 3: State read after rejoin; the script already has an advance=False path. | - | unknown |
| `sc_severed_pole_clicks` | A severed pole's wire clicks read correct. | unknown | (b) | Clicks read once. | - | unknown |
| `sc_shock_floor_live` | A fallen wire shocks a pawn on the floor cell it lies on. | 84 (COUNT) | (c) | A shock event must fire on a pawn; interval not read. | - | yes |
| `sc_wire_jobs_live` | Wire jobs (string, cut, restring) are accepted and done by colonists. | 82 (COUNT) | (c) | Colonists must do the wire jobs; work time not read. | - | yes |
| `sc_zap_bodies_live` | A live wire zaps bodies lying on it. | 19 (COUNT) | (c) | A zap on a body needs an event; interval not read. | - | yes |
| `sc_zero_four_switches_live` | With all four aerial switches at zero, spans behave as vanilla. | 24 (COUNT) | (c) | Spans at zero switches over a short window. | - | yes |

#### Graffiti

| check | what it reads | ticks today | cheapest | ticks it needs, or why | saves s per visit | site rebuilt on a saved map |
|---|---|---|---|---|---|---|
| `sc_spree_wall` | Every lane of the corridor holds marks made by its own painter. | 3000 (COUNT) | (c) | 1600: Each painter needs time to walk and paint; the one-painter spree at :141 gets its marks in 1600 ticks (COUNT). | 1.1 (GUESS) | no |
| `sc_spree_variety` | Every lane mark is captured at play zoom, unlabelled, for a judge who names the kinds. | 3000 (COUNT) | (c) | 1600: Reuses the marks of spree_wall; the cost is that row's wait; the capture is a screenshot of marks that exist. | - | no |
| `sc_wall_closeup` | Each mark lies on its wall face and climbs over the crease onto the top, the face bolder. | 1350 (COUNT) | (c) | 600: The painter must be out of frame before the shutter (600, :307); the two negative controls are polls that cou… | 0.6 (GUESS) | no |
| `sc_gallery` | Each cell reads as a deliberate punk mark; none as signage, English or dirt. | 0 (COUNT) | (b) | Marks are spawned and shot; a judge reads the images. | - | no |
| `sc_beauty_pair` | The judge picks the scrawl as uglier than the painted mark. | 0 (COUNT) | (b) | Two spawned marks, one image judged. | - | no |
| `sc_art_skill` | Room beauty falls for a skill 2 painter and rises for skill 16; viewers hold matching mark thoughts. | 7000 (COUNT) | (c) | 2500: Three serial windows (skill-2 room, mockery, skill-16 room) where each viewer reads the marks once; the rooms… | 3.4 (GUESS) | no |
| `sc_own_fun` | The paint joy job runs, joy rises, a maker thought appears; the idle colonist paints a tag. | 24060 (COUNT) | (c) | 9000: The joy job started after 6500 ticks (MEASURED) so the positive claim needs about that plus the 2560; the 150… | 11.3 (GUESS) | no |
| `sc_mockery` | Subject hurt and lowers opinion of the painter, a rival amused, a neutral viewer none. | 350 (COUNT) | (c) | 350: Already a poll that ends when the thought appears; no shorter window is known. | - | no |
| `sc_tribute_memorial` | Grief eased for the memorial painter; tribute subject warm and the rival jealous or annoyed. | 60750 (MEASURED) | (c) | 7000: The memorial painted at tick 6311 (MEASURED); the tribute was not chosen naturally in 60000 ticks and was ord… | 40.3 (GUESS) | no |
| `sc_answer_wall` | Four answer jobs (scrub, deface, reply, confront) complete, each by a pawn with a reason. | 11500 (COUNT) | (c) | 4000: The longest answer job took 3500 ticks (MEASURED); the extra 6000 window is read-limited and its reason was n… | 5.6 (GUESS) | no |
| `sc_scrub_protection` | Unforced own and devotional marks kept, control cleaned; the designated protected mark is scrubbed. | 4700 (COUNT) | (c) | The exit tick of the CleanDone poll is not recorded, so no cheaper number is known; the polls end when cleani… | - | no |
| `sc_sigil` | The ideology sigil: halo frame, ideo icon tinted in the ideo colour; glyph in the pool only with the ideo. | 0 (COUNT) | (b) | One probe call reads the fields. | - | no |
| `sc_player_orders` | Three painted by order, three matched, none pending. | 6000 (COUNT) | (c) | The poll ends when painted equals 3; the tick it ends at was not recorded, so no cheaper number is known. | - | no |
| `sc_hostile_thought` | An enemy mark gives a hostile thought: maker hostile, worker present, mood moved. | 0 (COUNT) | (b) | One probe call. | - | no |
| `sc_raid_retaken` | The enemy claim falls with the mark count; each scrub is done by the designated giver; the thought ends. | 15000 (COUNT) | (c) | The 15000 window must pass the claim's recompute cadence (the file's own comment); that cadence is in the ker… | - | no |
| `sc_going_over` | Painting over a rival mark: first one gone, one mark at the cell, rival faction. | 0 (COUNT) | (b) | One probe call. | - | no |
| `sc_visitors` | One goodwill change per visit, within the cap. | 2000 (COUNT) | (c) | 2000: A visit must run its course; no shorter window is known. | - | no |
| `sc_temperament` | Psychopath none, sensitive larger both ways, clean freak extra debuff and the cleaning break. | 3000 (COUNT) | (c) | 2500: Viewers read the marks in one window; the 500 is a follow-up read (GUESS). | 0.4 (GUESS) | no |
| `sc_settings` | Marks painted with ideoligions off survive reload unchanged; each setting switch stops only its own behaviour. | unknown | (c) | Painting by order needs some clock inside _order_mark (not read); the rest is probes and a reload. | - | no |
| `sc_wall_loss` | Both marks are gone the tick their wall goes. | 3020 (COUNT) | (c) | 540: The wall comes down at about 480 ticks (MEASURED); the claim is read the same tick; the final 2500 only shows… | 1.9 (GUESS) | no |
| `sc_weathered_raid_mark` | Unroofed mark despawns; roofed one keeps the claim until aged past its own life; then the claim ends. | 5000 (COUNT) | (c) | 5000: Already a clock jump plus the 2500-tick pass the weathering needs. | - | no |
| `H1_IDEO_RELOAD` | After the colony ideoligion is removed, a save reloads with 0 Graffiti reference errors. | 0 (COUNT) | (b) | Remove the ideoligion, save, reload, count log errors. | - | no |
| `sc_fight_giver` | The answer giver gives the free subject a confront job against the painter and the drafted, penned and bystan… | unknown | (c) | The first wait covers a grudge delay whose size lives in the kernel; not read. | - | no |
| `sc_reread_clock` | A walker rereads a mark once a day by the mark clock; unaged marks are not reread. | 12500 (COUNT) | (c) | The two 6000 windows are negative reads (not reread the same day); the kernel's reread cadence was not read,… | - | no |
| `sc_mood_returns_to_zero` | Six viewers of each temperament read three marks; after scrub and ageing past the ends, mood reads 0. | 6000 (COUNT) | (c) | Ageing is already by a kernel call; the waits cover the reading and scrub; the viewers' read cadence was not… | - | no |
| `sc_exit_tag_held_pawn` | Held hostile pawns given the leaving tag only exterior built walls with raid-eligible marks. | 0 (COUNT) | (b) | Probe reads of the toil tag cells. | - | no |
| `sc_pressure_points_read` | Tags start the pressure with one letter; larger mode pushes raid points; one scrub keeps it, both lift it. | 3000 (COUNT) | (c) | 3000: The claim must stand for 3000 ticks before the mode switch (the file's comment: under any mark's open life);… | - | no |
| `sc_visit_orders` | From one checkpoint, exit-then-visit and visit-then-exit charge the insult once with the same change. | 0 (COUNT) | (b) | Probe calls on the checkpoint. | - | no |
| `sc_marks_survive_reload` | Colony marks, enemy exit tags and the pressure record are equal after save and reload. | 0 (COUNT) | (b) | Save, reload, compare. | - | no |
| `sc_breach_pick_read` | FindBuildingToBreach picks the warning glyph wall with the bias on and the plain pick off. | 0 (COUNT) | (b) | One call reads both picks. | - | no |

#### Ignition

| check | what it reads | ticks today | cheapest | ticks it needs, or why | saves s per visit | site rebuilt on a saved map |
|---|---|---|---|---|---|---|
| `sc_turning_wind` | A gust, a lull and a wind turn show on a plume, windsock, vane and turbine. | unknown | (c) | 360: Wind vector is set; each state needs a short settle (~60 ticks) before reading lean/heading. | - | no |
| `sc_fire_edge` | A fire edge advances, turns with the wind and burns out at the sides. | 3400 (COUNT) | (d) | Front spread over time is the claim; pace per tick is the reading. | - | no |
| `sc_embers` | Sparks rise from fires, drift with the wind, and light dry fuel only where they land. | 2400 (COUNT) | (c) | 720: Ember drift and landing read from a few windows; light-or-not is a roll. | - | no |
| `sc_fire_weather` | A broad hot fire raises a smoke column and draws ground air toward it. | 6000 (COUNT) | (c) | 1200: Draw and column read at hot samples; COOL_AT 6000 reads the cooled control. | - | no |
| `sc_fire_orders` | A pawn can be ordered to light a target or throw a rag; wet ground decides whether it takes. | 1100 (COUNT) | (c) | 1100: Each arm needs a job to reach its target and the fire to take or not. | - | no |
| `sc_hot_wall` | A hot wall's heat reaches the near side and a wood stack on the far face. | 2400 (COUNT) | (d) | Heat conduction over time is the claim; four samples pre/+120/mid/late. | - | no |
| `sc_plumes` | A campfire plume is small, thinning, downwind; grass smoke thinner than tar; weather bank travels to a doorwa… | 2700 (COUNT) | (d) | Plume travel is a downwind spread over ticks. | - | no |
| `sc_shelter` | A roofed closed room stays clear; a source room fills roof-first; a door clears a hearth. | 3000 (COUNT) | (c) | 1500: Fill order needs the smoke to spread across the room. | - | no |
| `sc_breathing` | Smoke and gas harm, warn, kill when held, and ease in clean air. | unknown | (d) | Lethality is a hediff severity over time; the death tick is the reading. | - | no |
| `sc_cover` | Cover blocks turret hit chance; crossers held in smoke shadow. | 900 (COUNT) | (c) | 300: Power must come on (PowerNet turns on within 200 ticks per source comment). | - | no |
| `sc_fan` | A powered fan moves native BlindSmoke and ToxGas; facing and power change the drift. | 1800 (COUNT) | (c) | 1200: Carriers' outlet samples settle by +1200. | - | no |
| `sc_blast` | A hot blast leaves downwind smoke, soot where it reaches and new fire on exposed fuel. | 1650 (COUNT) | (c) | 1650: Already short. | - | no |
| `sc_ash` | Ash buries open paths and reveals; a sand cache opens once cleared. | 4000 (COUNT) | (d) | Ash burial clock and work to clear are the claim. | - | no |
| `sc_black` | Black ground that burned recently is hot; animals flee to smoke-free routes. | unknown | (c) | 1800: Hot-black needs COOL_TICKS 900 plus flee read. | - | no |
| `sc_red_sun` | The sky warms toward red as smoke thickens and clears as it disperses. | 9000 (COUNT) | (c) | 600: Sky tint is a function of smoke amount (a pure function exists?); reads need smoke at set levels, not the dis… | - | no |
| `sc_shimmer` | Heat shimmer shows over hot sources and clears late. | 6000 (COUNT) | (c) | 1200: Late read is the cool-off. | - | no |
| `sc_settings` | Settings pages and defaults hold; power wait up to 2520 ticks. | 2520 (COUNT) | (c) | 250: Settings read is no-clock (b); the power wait is a PowerOn poll. | - | no |
| `sc_each_effect_once` | With Ignition beside Explosive Knockback and Pyrelands, each blast's smoke/soot once, one ash, one lung condi… | 60 (COUNT) | (c) | 60: Already 2 and 60 ticks after blast. | - | no |
| `sc_foam_path_through_fire` | A colonist carries the firefoam sprayer into a live fire, foams a path, returns unburned. | unknown | (c) | 600: A job walk through fire, short. | - | no |
| `sc_fire_sense` | People step off ground fire reaches; a starving colonist eats before fire duty. | 600 (COUNT) | (c) | 600: Already short. | - | no |
| `sc_incoming_fire_upwind` | An announced incoming fire comes in from the upwind edge; the warning points at the fire that took. | 2400 (COUNT) | (c) | 1200: Edge origin read after the ignition. | - | no |
| `sc_ash_storm` | An ash storm buries an open path within about two game hours. | 6600 (COUNT) | (d) | Burial depth rises with storm time. | - | no |
| `sc_fire_start_mark` | After a large fire a mark shows where it started and what lit it. | unknown | (c) | 1800: Mark appears after the fire gets large. | - | no |

#### LeaningScrub

| check | what it reads | ticks today | cheapest | ticks it needs, or why | saves s per visit | site rebuilt on a saved map |
|---|---|---|---|---|---|---|
| `look_existing_home` | Labelled exploration findings only, never acceptance. | unknown | (b) | Exploration look, no acceptance reading; no clock claim. | - | unknown |
| `sc_wind_plain` | Production wind heading matches independent geometry within 0.1 degree on two tiles; map and reload agree; we… | 29400 (COUNT) | (b) | Heading is geometry of the tile bearing; _geometry_read already reads it with no ticks. The seven weather set… | 490 (GUESS) | no |
| `sc_gale_drawing` | Dust/fuzz travels with the map heading in Gale while ground stays readable; Clear removes the overlay. | 9180 (COUNT) | (c) | 8700: A player seeing overlay motion needs the Gale lerp to finish and a few hundred ticks of travel, then the Clea… | 8 (GUESS) | no |
| `sc_wind_audio` | Player hears the right wind and day/night insect beds in steady wind, fog, Stall and return, with no stuck or… | 0 (COUNT) | (d) | Hearing across weather changes needs a human at ordinary speed through the transitions; the packet is recorde… | - | no |
| `sc_gale_exposure` | In Gale the unroofed living non-mechanoid gains Deafened; roofed organic and mechanoid do not. | 16800 (COUNT) | (c) | 9000: Needs one Gale settle plus the application interval (600) and a Clear control (4200+); the last Gale re-entry… | 130 (GUESS) | no |
| `sc_raid_weight` | Enemy raid weight is multiplied by galeRaidWeightFactor only in enabled Gale; other weights unchanged; no ext… | 8400 (COUNT) | (b) | Weight is a pure function of the current weather and the settings; the settle only waits for the lerp. The 42… | 140 (GUESS) | no |
| `sc_scent` | Eligible wild non-predators choose attributed scent flee for an upwind in-range person; negative arms do not. | 102000 (COUNT) | (d) | An autonomous AI decision with negative arms (off, downwind, beyond, tame, predator) needs a full window each… | 630 (GUESS) | no |
| `sc_vaporator` | Characterization only: vaporator behaviour recorded, no acceptance. | 0 (COUNT) | (a) | Characterization records only; no live reading decides it (scene gives UNMEASURED). | - | no |
| `sc_working_wind` | Supplied load, stored energy and Gale output ratio match the factor; breakdown and completed repair seen. | 22600 (COUNT) | (d) | Breakdown comes from a mean-time wait (5,200) and repair is a colonist job; the two ratio reads need only the… | 140 (GUESS) | no |
| `sc_island_land` | Tree-tall islands abundant, form rooms rarer with clear ground; share meets target within generator tolerance. | unknown | (b) | Share and layout are reads of the generated map; exits 'remain passable' is a reachability query. | - | no |
| `sc_creep` | Safe young runners, downwind preference and map cap; protected cells unchanged; ExplosiveGrowth paths hold. | 30000 (COUNT) | (d) | Downwind preference and cap are rates over several creep events, so a window of cadences is the bar. | - | no |
| `sc_home_routes` | Maintained routes carry useful work; Creep and Walking share developed-ground exclusions; dirt-route upkeep a… | unknown | (d) | Useful work and labor cost are accumulations over a work window. | - | no |
| `sc_ordered_travel` | Routine work uses safe routes or visibly waits; one explicit order permits only its trip and return. | unknown | (c) | 1500: A trip across the map and back is a few hundred to ~1,500 ticks; stop at arrival and return. | - | no |
| `sc_walking` | Bounded onset-driven Walking advance; safe young front; production tail cane; one trim not permanent; connect… | 24000 (COUNT) | (d) | Onset-driven advance over several onset cycles and maturation days is the claim. | - | no |
| `ix_route_growth` | Only authorized trips enter hazards; both growers respect developed ground; routine supplies continue at meas… | unknown | (d) | Composite of creep, Walking and routes; each part is a window over work. | - | no |
| `sc_fire_bias` | Real downwind ignition and directional attempt counts match production bias, not a lucky single fire. | unknown | (d) | A count over many fires, not a single event. | - | no |
| `sc_stamping` | Real convergence and stamping on base; SW-library and campaign binding separately. | unknown | (d) | Autonomous convergence of animals on a fire. | - | no |
| `sc_maker` | Actual fire maker identified only by witness or fresh physical trail; loss of contact permits escape; identit… | unknown | (c) | 600: Identity is set by one witness/trail event; 600 ticks per arm. | - | no |
| `sc_pyre_beliefs` | Characterization only: pyre beliefs; no acceptance. | 0 (unknown) | (a) | No live reading decides it. | - | no |
| `sc_pyre_ritual` | Characterization only: pyre ritual; no acceptance. | 0 (unknown) | (a) | No live reading decides it. | - | no |
| `ix_fire_accountability` | Blaze location and justified maker stay distinct through spread, stamping, pursuit and reload; no blanket bla… | unknown | (d) | Composite across spread, pursuit and reload. | - | no |
| `sc_stall_wait` | Eligible small wanderers wait in Stall while larger animals and higher-priority jobs continue; wandering then… | unknown | (c) | 6000: GUESS cheap: Stall settle + a wander cycle in and out; Stall behaviour reads curWeather. The 4200-tick weathe… | - | no |
| `sc_concealment` | Shimmer when ripple hides an animal and target selection agrees; moving in Stall reveals; Gale extends size r… | unknown | (c) | Ripple has its own check interval; a few intervals decide it. | - | no |
| `sc_lee_reveal` | Local loss of moving concealment in lee and its return beyond; stationary animal obeys Stall-like logic. | unknown | (c) | A moving animal crossing lee edge: ticks of one crossing. | - | no |
| `sc_stall_predation` | Stall hunter selects visible reachable prey, completes approach and attack, avoids hidden or blocked prey. | unknown | (c) | Until the first attack or a cap. | - | no |
| `sc_sleeper` | One awakening preserves growth; wake hits are grounded and controlled; awake stand does not wake-hit again. | unknown | (c) | 480: GUESS: one awakening event (~480 ticks, a _run step in the ecology list). | - | no |
| `sc_bloom` | Delayed scatter, sway with release, true submerged exit only, finite shed and attended eruption; mental-state… | unknown | (d) | Flight needs a human beside the animal; any ticks spent on the flyer yield no verdict today. | - | no |
| `sc_arm_regrowth` | One arm lost per shed item; a missing arm regrows after one 15-day season before shedding again. | unknown | (c) | 600: 15 days is 900,000 ticks; the claim is a saved timer, so a declared clock jump (time_set_ticks, used by Direc… | - | no |
| `sc_arm_food` | Meat ingestion, nutrition debit and rot, not only a food-search result. | unknown | (c) | 1500: Until the pawn finishes eating; GUESS 1,500. | - | no |
| `sc_thornhold_quill` | Attributed quill wound and venom through the damage path, distinguished from ordinary hunting. | unknown | (c) | 600: One strike event; GUESS 600. | - | no |
| `sc_thornhold_den` | Den binding and scoped stand against an actual attacker with bounded recovery; peaceful passing causes no att… | unknown | (c) | 1500: Attack, recover, return: a few hundred ticks each; GUESS 1,500. | - | no |
| `sc_surrik` | Crust travel and surface strike on eligible terrain; bloom exit hole only when previously under; no double co… | unknown | (c) | 1500: One travel and strike; GUESS. | - | no |
| `sc_shokka` | Motionless edge ambush reacts to crossing traffic, not a normal chase. | unknown | (c) | 900: A crossing; GUESS 900. | - | no |
| `sc_fuzzviper` | Root-like wall hold and attack from the chosen run wall when traffic arrives. | unknown | (c) | 900: A crossing; GUESS 900. | - | no |
| `sc_ribbon_route` | Ordinary and hunt routes stay on canopy and refuse bare gaps; concealment and sway preserved. | unknown | (c) | 600: Route is chosen when ordered; short walk; GUESS. | - | no |
| `sc_pillowmoss` | Bounded inspectable wet ground under moss in fog versus a dry matched plot. | unknown | (c) | 4200: Fog arm needs the fog settle (4,200) to the wet ground; GUESS. | - | no |
| `sc_tanglefuzz` | Stable root-hollow residence, not accidental nearby animals; removing the anchor ends or reassigns binding. | unknown | (c) | 1500: Residence is settled after one wander cycle; the 4x6000 loops look beyond that. | - | no |
| `sc_cruststar` | Chosen lichen grazing; nutrition and resource debit and recovery agree. | unknown | (c) | 3000: A graze and a recovery step; GUESS. | - | no |
| `sc_shirrel_flight` | Actual bounded downwind flight, matching animation, landing and sweetline return at play zoom. | unknown | (d) | A human must watch a flyer; today's run produces no verdict for it. | - | no |
| `sc_rollbug` | Corpse carried to den, stripped gear conserved, progressive consumption, safe drop on interruption. | unknown | (c) | 3000: Carry, drop and eat steps; GUESS. | - | no |
| `ix_conceal_hunt` | Visible eligible prey chosen, hidden prey not; windbreak/moving-in-Stall reveal and targeting agree. | unknown | (c) | Composite of concealment and predation arms. | - | no |
| `ix_ecology_places` | Independently proven niches coexist with no global job patch replacing others or cross-plot omniscience. | unknown | (d) | Coexistence across niches over a window. | - | no |
| `sc_vine_contact` | Per-form free/thread/blocked bands; blocking strictly greater than 1.5; hollow has a wider free band and no c… | 240 (COUNT) | (c) | 240: Contact is read after one 60-tick set per regime; today is the cheapest form. | - | no |
| `sc_dripping` | Venom delivered and the retained stand resets and regrows for a second harvest when enabled; startup false gi… | unknown | (c) | Harvest then reset is an event with a saved clock; clock jump if needed. | - | no |
| `sc_twitcher` | One lash, spent/drooping pose and recovery agreeing with the saved clock; no repeated lash. | 120 (COUNT) | (c) | 120: Today is the cheapest form. | - | no |
| `sc_hollow` | Hollow galleries, wider free-pass band, no contact venom and huge-body block recognized. | 36000 (COUNT) | (c) | 1200: A crossing takes a few hundred ticks; stop on arrival or on block. GUESS 6 x 200. | 580 (GUESS) | no |
| `sc_crown` | Attributed crown arrivals; residents plus in-transit stay within the cap; busy jobs intact. | unknown | (d) | Needs a flyer watched by a human; ticks spent produce no verdict. | - | no |
| `sc_rearing` | Rearing/reveal then rest tied to saved state; Stall extends duration; Gale masks alert, not general immunity. | 360 (COUNT) | (c) | 360: Today is the cheapest form; weather settles unread. | - | no |
| `sc_hoard` | Exact eligible objects stored and returned once; corpse stays outside; ownership and clocks survive reload. | 250 (COUNT) | (c) | 250: Today is the cheapest form. | - | no |
| `sc_quench` | One foam extinguish; readable spent/ready states and saved recovery; no repeat burst while spent. | 660 (COUNT) | (c) | 600: Today is the cheapest form. | - | no |
| `sc_sworn` | Marked bodies spared by Sworn regardless of faction; unmarked or expired exposed; real research, sowing, reci… | unknown | (d) | Real research and sowing are part of the claim. | - | no |
| `sc_shedding` | Configured downwind litter and attributed shared scratch on contact; litter lifetime and appearance agree. | 310 (COUNT) | (c) | 250: Today is the cheapest form. | - | no |
| `sc_strangler` | Selected target wrapped and damaged; nearby auto-trim; saved wrap and target persist. | unknown | (c) | 300: GUESS: one wrap event and trim. | - | no |
| `sc_weeper` | Pools and no more than the polluted-cell cap across reload; shared contact/barrier remain. | 8000 (COUNT) | (d) | A cumulative cap over a window and reload. | - | no |
| `sc_lure` | Actual fruit chosen and eaten; local supply never above cap; food-search result alone is insufficient. | unknown | (c) | 1500: Stop when the fruit is eaten; GUESS 1,500. | - | no |
| `sc_tree_landmark` | A huge ancient named landmark above scrub; matching trunk and canopy; same name and history after reload. | 0 (COUNT) | (b) | Today is the cheapest form. | - | no |
| `sc_tree_shed` | Free felt before/after harvest only from a once-mature tree; saved everMature preserves it at low growth. | 2100 (COUNT) | (c) | 2100: Today already jumps the clock; the 2,100 is the shed cycle. | - | no |
| `sc_tree_scratch` | Wild/tame coat growth; ready unrestrained actors choose and finish rubbing, lose coat, leave product and felt… | unknown | (d) | An autonomous choice; loop already stops on the event; typical ticks unrecorded. | - | no |
| `sc_tree_healing` | Only completed eligible rubbing grants one readable healing hediff; parasites and disease removed over time b… | unknown | (d) | Removal over observed pulses is the claim. | - | no |
| `sc_tree_bank` | Bank received through real harvest once, retaining fraction; no duplicate on reload; failed harvest does not… | 300 (COUNT) | (c) | 300: 300 covers a harvest; today is near that. | - | no |
| `sc_felt_comfort` | Configured material comfort offset and a single apparel thought regardless of garment count, gone when felt r… | unknown | (b) | Comfort and thought are computed on read. | - | no |
| `sc_tree_traces` | Ash/token and matching saved history entry described as an abstract trace; no arriving pawn counted. | 2100 (COUNT) | (c) | 2100: Today is the cheapest form. | - | no |
| `sc_smother_claim` | One finished job consumes one blanket for one saved countdown; fresh default 120 engine days; per-claim durat… | unknown | (c) | 600: GUESS 600: one job; the countdown is a saved value read, not waited. | - | no |
| `sc_cane_fuel` | Wood-filter acceptance and two wood-equivalent units per cane; longer operation and integrated heat per equal… | 300 (COUNT) | (c) | 300: Today is the cheapest form. | - | no |
| `sc_native_cast` | Native ground cover and scrub generate as a fuzz plain with distinct native animals; every wildPlants entry h… | unknown | (b) | No clock claim. | - | no |
| `sc_ruins` | Characterization only: ruins; no acceptance. | 0 (unknown) | (a) | No live reading decides it. | - | no |
| `sc_camps` | Characterization only: camps; no acceptance. | 0 (unknown) | (a) | No live reading decides it. | - | no |
| `sc_settings` | Grouped controls each control their effect and persist; all-off colony work continues for 6,000 ticks with ze… | 6000 (COUNT) | (d) | The bar names the 6,000 ticks; controls and persistence parts are reads. | - | no |
| `sc_cuts` | No active guardian, roost, rage, farmer camps or drying scar and no text promising them; retained tree system… | unknown | (a) | Absence of defs and text is an XML read; retained systems are covered by other checks. | - | no |
| `sc_colony_walk` | Safe supply and deliberate trips work in both action orders; identities, poses, clocks, bank and mixed fuel r… | unknown | (d) | Phases and reload cycles are the claim. | - | no |
| `sc_removed_save_preservation` | No Scrub-owned alias registrations, legacy import, name conversion or save-only preservation ships; ordinary… | unknown | (a) | Absence of shipped legacy code is a scan. | - | no |
| `sc_acoustic_payload` | Appropriate banded Scrub payload read from actual pulses; absent targets give quiet response; absent engine l… | unknown | (c) | 300: One pulse set; GUESS 300. | - | no |
| `sc_proximity_hatch` | Near-pawn fertilized-egg hatch when integrated and normal timer hatch without the engine; egg consumed once f… | unknown | (c) | 2100: Egg progress is set near done; the 6,000 is a cap. 300+300+1500. | - | no |
| `ix_materials` | Finished products derive from counted inputs and pay once, with useful premium burn after a saved claim. | unknown | (c) | 300: A production event plus 300-tick burn window. | - | no |
| `floor_runtime` | Report advisory timing distributions and actual work; modelled loops cannot pass production performance. | unknown | (d) | A timing distribution over time. | - | no |
| `floor_persistence` | Identities and jobs persist and absent fields initialize without errors; no monotonic per-cycle growth in ret… | unknown | (d) | Growth over cycles is the claim. | - | no |
| `floor_payload` | Standing rules hold: no worldgen additions, all DLC, names, biome scope; new-map content is not world tile al… | unknown | (b) | Reads of loaded defs; much could be offline (a). | - | no |
| `floor_visual` | Distinct forms and states read correctly; art evaluation GREEN; overhang selects; waiting orders acknowledge. | unknown | (b) | Stills; motion cannot pass by this check. | - | no |
| `floor_recovery` | Exact captured state returns or an explicit recoverable owner hold remains; same-form bystanders survive. | unknown | (b) | State capture and return is a reload. | - | no |
| `sc_economy_production_observer` | Complete production events reconcile independent claim, coat, bank, arm and fuel snapshots; overflow, missing… | unknown | (c) | Needs one complete production event; refusal cases are pure. | - | no |

#### Pyrelands

| check | what it reads | ticks today | cheapest | ticks it needs, or why | saves s per visit | site rebuilt on a saved map |
|---|---|---|---|---|---|---|
| `sc_burn_line_walks` | A smoulder relights in open grass after the burn line dies; the front walks over three hours. | 11700 (COUNT) | (c) | 11700: Conductor's call 2 already cut the watch to 3 game hours; a front needs the fire clock. | - | no |
| `sc_ash_watered` | Watered ash strip grows ahead of the dry strip; temperature factor higher each day. | unknown | (c) | 2600: The factor is a state read of the crop's growth-rate factor, not of grown size. | - | no |
| `sc_burn_compounds` | Fresh wet scar out-grows dry fresh and wet old ash; burn bonus gone by day 7 on its own clock. | 395000 (COUNT) | (d) | The fade is a day-scale clock of the mod. The compounding half is a FertilityAt state read (northstar_plan.py… | - | no |
| `sc_grass_regrows` | Burned patch largely regrown by day 7; day-3 share near the weekly pace. | 7600 (COUNT) | (c) | 7600: Growth rate is staged as one growth step; selftest_pyrelands_regrow_rates pins the rates. | - | no |
| `sc_scorchfruit` | Fruit only on the burned pad, born within the burn; harvest feeds; unpicked plant soon gone; spoils. | 11600 (COUNT) | (c) | 3000: Fruit-in-fire needs the burn; spoilage is a def's rot arithmetic. | - | no |
| `sc_populations` | Every manifest defName present; grazers outnumber predators; at least 2 hawks, 8 ashwallows. | 60000 (COUNT) | (b) | 0: Census at map gen is no-clock; the allowlist-off control spawn day needs a day. | 300 (GUESS) | no |
| `sc_ruins` | Blackened ruins on deep ash with ash in them; walls painted charred. | 0 (COUNT) | (b) | Read once after map gen. | - | no |
| `sc_firehawk` | Hawk carries then drops an ember beyond the front before the front reaches it; far hawk takes seek-burn. | 6500 (COUNT) | (c) | 6500: A hawk's flight and job is a pawn clock. | - | no |
| `sc_furnace` | Warmth status beside the beast and gone away from it; beast's room hotter. | 90 (COUNT) | (c) | 90: Status is a state read after one wait. | - | no |
| `sc_ashwallow` | Burrowed status while the front is on its cell; health unchanged after. | 2600 (COUNT) | (c) | 2600: Front must reach the cell. | - | no |
| `sc_ullai` | The herd drifts to the two-day-old pad. | 16000 (COUNT) | (d) | A herd walk across the map is a pawn clock; the window is already paced from the measured speed. | - | no |
| `sc_three_skies` | Each sky's capture hour 10-14h; skies told apart; lightning under cinderfall and none under ash fall. | 28000 (COUNT) | (c) | 16800: Capture needs the weather blended (4,200 margin each); the strike claim could use a def read of the lightning… | 60 (GUESS) | no |
| `sc_no_rain` | No ordinary rain listed or chosen; forced rain gives black rain, never Rain. | 2500 (COUNT) | (c) | 100: A def read lists the weather; the forced roll needs a few ticks. | 8 (GUESS) | no |
| `sc_reload_keeps_the_burn` | After a reload the front burns in the same cells; same fruit; each scar cell keeps stamp, bonus, fertility. | 5500 (COUNT) | (c) | 5500: Save mid-burn and reload are the claim. | - | no |
| `sc_fire_sense` | Pawn's job turns to step-away within the window and ends 3 cells clear of every fire. | unknown | (c) | 600: A job's reaction window; Ignition's sc_fire_sense reads it in 600 ticks (DUTY_WINDOW). | - | no |
| `sc_sand_shovel` | Sand cell gives glass sand and turns to gravel; dug cell no longer takes the order. | unknown | (c) | A dig job completes once. | - | no |
| `sc_rite_hook_alone` | The log holds nothing from the rite hook. | 480 (COUNT) | (b) | 0: Hook is silent without Tribes; one call and a log read. | 2 (GUESS) | no |
| `sc_heat_dome` | Domed within 5 ticks of the hit; dome sprite at +60. | 1000 (COUNT) | (c) | 65: Reads at +5 and +60; the 900 hold is a control. | 5 (GUESS) | no |
| `sc_fire_dusts_ash` | Ashed cells on the burned pad above zero. | 3000 (COUNT) | (c) | 500: One ProbeAsh after the burn; no more. | 12 (GUESS) | no |
| `sc_flamefang_venom` | Venom present after each bite and rising over hours; tending slows it. | unknown | (d) | Severity rises per tick; tending effect is a rate. | - | no |
| `sc_foreign_arrivals` | Fixed-species incidents refuse; migration/manhunter bring only the biome's own kinds. | 600 (COUNT) | (b) | 0: CanFireNow dry runs are state reads. | 3 (GUESS) | no |
| `sc_firehawk_rewards` | One letter after the first carry, one after the second; butchered hawks give crestfeathers. | 6900 (COUNT) | (c) | 900: Carry is a hawk clock; butcher yield is no-clock. | - | no |
| `P_startup_and_def_wiring` | Startup log and def wiring are clean. | 0 (COUNT) | (b) | 0: Log scan; def wiring held offline by T_DEFS_OFFLINE (live_plan.md matrix). | - | no |
| `P_mapgen_log` | Map generation logs clean. | 0 (COUNT) | (b) | 0: Log read after generation. | - | no |
| `P_grass_cover` | Grass covers the map as designed. | 0 (COUNT) | (b) | 0: Census at map gen. | - | no |
| `P_animal_census` | Animal census as designed. | 0 (COUNT) | (b) | 0: Census at map gen. | - | no |
| `P_ambient_ash_drift` | Ash drift is the commonest weather. | 0 (COUNT) | (a) | A def (commonality) read. | - | no |
| `P_scorchfruit_produces` | Scorch-fruit plants produce fruit after the fire. | 3750 (COUNT) | (c) | 3750: Production needs the plant to grow after fire. | - | no |
| `P_scorchfruit_spoils` | Unrefrigerated scorch fruit spoils. | 270000 (COUNT) | (a) | Rot onset is a def's rot days times 60,000, plus one live ticking-down read. | 1320 (GUESS) | no |
| `P_furnace_room` | Beast room's heat over a matched control stands near the +25 C ceiling. | 30000 (COUNT) | (d) | Room temperature settles over hours; the ceiling arithmetic is held by selftest_furnace_warmth (offline). | - | no |
| `P_ashfall_weather_accumulation` | Ash accumulates under ash fall. | 2600 (COUNT) | (c) | 2600: A deposit read after a sweep. | - | no |
| `P_ashfall_drifts` | Ash drifts with the wind under ash fall. | 11500 (COUNT) | (c) | 4000: Drift needs wind-carry time; the first window may decide. | - | no |
| `P_blackrain` | Black rain washes more ash than clear and douses pad fires. | unknown | (c) | Wash and douse read after settle. | - | no |
| `firehawk_first_sighting_letter` | A carrying hawk gives exactly one letter; a second carry still one; toggle off gives none. | 6900 (COUNT) | (c) | 900: Carry is a hawk clock. | - | no |
| `firehawk_crestfeather_yield` | 400 butchered hawks give a 35% crestfeather yield within 4 sigma; trophy value as the def. | 0 (COUNT) | (b) | 0: A seeded call loop, no clock; a def read for value. | - | no |
| `sc_fire_catches_and_runs` | A fresh Pyrelands site load; Ignition's moving fire at its shipped pace; the front catches and runs. | unknown | (c) | Pace is read over a window. | - | no |
| `sc_roofed_grass_declines` | Roofed ember grass wilts and dies; read every few game hours over the wither time. | unknown | (d) | A wither is a timer over game hours; offline T_ROOF_WITHER_OFFLINE holds the model. | - | no |
| `sc_smoke_weather_chokes` | Under forced smoke weather an outdoor colonist is harmed and a closed clean room's colonist is not. | unknown | (c) | Harm is a hediff after exposure. | - | no |
| `sc_grass_seen_under_ash` | Grass stays visible under ordinary ash and hides under very deep ash. | unknown | (b) | 0: The depth thresholds are a pure function (T_GRASS_HIDE_DEPTH_OFFLINE); a live screenshot at set ash depth nee… | - | no |
| `sc_burn_comes_from_upwind` | Across three wind bearings and calm, the fire starts on the upwind fuelled edge. | 1440 (COUNT) | (c) | 1440: Start cell is chosen at the first watch interval; T_BURN_UPWIND_FIXTURE_OFFLINE holds the geometry. | - | no |
| `sc_one_ash_one_smoke_harm` | One ash store on burned grass and after ash fall; zero vanilla sand-grid ash; one smoke harm. | unknown | (c) | Store census after a burn and a fall. | - | no |
| `sc_firehawk_amid_blaze` | A wild hawk 6 cells from a 400-fire pad carries an ember and does not flee. | 3000 (COUNT) | (c) | 3000: Hawk job over 3,000 ticks (five times the measured +420 flee). | - | no |

#### UtilityCreatures

| check | what it reads | ticks today | cheapest | ticks it needs, or why | saves s per visit | site rebuilt on a saved map |
|---|---|---|---|---|---|---|
| `sc_command_yard` | Two species, trained command, penned feller fells stand and returns, pit dug, refusals, give-up and mid-clear… | 37000 (MEASURED) | (d) | The claim is ordered animal jobs finishing (fell about 2,900+ ticks, pits, pen return by vanilla handlers, hu… | - | no |
| `sc_left_to_nature` | Loose digger and feller act on their own in the bay only: pits, raise with spoil, replant, pens hold. | 373000 (MEASURED) | (c) | 35000: Each claim needs a real animal to act on its nature, a tick process, but the acts are rolled at the frequency… | 323 (GUESS) | no |
| `sc_whole_season` | Both commands finish before and after the reload, feller leaves and returns to its pen, natures act, changes… | 96000 (MEASURED) | (c) | 30000: Order finishing, pen return and the reload keeping the pit are tick processes (about 5,500 each, COUNT from c… | 111 (GUESS) | no |
| `LIVE_SETTINGS_PAGE` | The settings page lists switches, frequencies and work speed at shipped defaults; all-off plays with a clean… | 500 (COUNT) | (c) | 500: State reads of the settings type and defaults need no clock; "plays with a clean log" with every switch off n… | - | no |
| `T_SPEED_READING` | In command_yard the ordered job finishes in at most half the time of a skill-20 colonist (tuning reading). | 16500 (GUESS) | (c) | 9000: The claim is a ratio of two real job durations, so each side needs its clock; the fell half is concurrent wit… | 125 (GUESS) | no |
| `T_RATE_READING` | Over the shipped-frequency advance each loose animal acts at least once and spends under a tenth of its time… | 120000 (COUNT) | (d) | The claim is a rate over two days at the shipped frequency; raising the frequency changes the thing measured.… | - | no |
| `T_LOG_CLEAN` | The log stays clean through the three scenes and with every setting off. | 0 (COUNT) | (b) | A log read after each scene; it adds no clock of its own but only means something over the activity of the sc… | - | no |
| `T_STUMPS_NOT_TREES` | Every tree test of the mod source goes through IsFellableTree, requiring IsTree and excluding stumps. | 0 (COUNT) | (a) | Already offline. | - | no |
| `T_COMMAND_LEAVES_PEN` | Mod holds postfixes on Pawn.FenceBlocked and NeedsToBeManagedByRope so a commanded animal leaves its pen. | 0 (COUNT) | (a) | Already offline. | - | no |
| `T_COMMAND_THINK_ORDER` | The command job giver sits at Animal_PreMain above vanilla idle nodes and yields to urgent hunger or rest. | 0 (COUNT) | (a) | Already offline. | - | no |
| `T_NATURE_URGE_WAITS` | The nature urge is rolled at the C_RATE cadence and kept until the animal can act (kernel plus wiring). | 0 (COUNT) | (a) | Already offline. | - | no |
| `T_COMMAND_OVER_FORCED_WAIT` | Accepting a command clears queued jobs first and the StartJob prefix passes the resume flag. | 0 (COUNT) | (a) | Already offline. | - | no |
| `T_DIG_STANDS_BESIDE` | The dig job has a step-off toil between walk and dig taking the stand-beside square. | 0 (COUNT) | (a) | Already offline. | - | no |

#### WreckedMachines

| check | what it reads | ticks today | cheapest | ticks it needs, or why | saves s per visit | site rebuilt on a saved map |
|---|---|---|---|---|---|---|
| `sc_menu_and_research` | Research menu lists the mod's projects and research finishes open the machines' menus. | 0 (COUNT) | (b) | Build, bulk-finish research, read menus once. | - | no |
| `sc_no_handouts` | Generators give no components; machines taken apart leave none; recipes carry no free component. | 900000 (COUNT) | (c) | 15000: Generator samples and recipe read are no-clock/def reads; only the take-apart needs the deconstruct job to fi… | - | no |
| `sc_ruin_holds_wrecks` | World-map ruins hold wrecks; ruin switch off holds none. | unknown | (b) | Generate a map and read once; the claim is a count of things at generation. Map generation is the claim's cos… | - | no |
| `sc_rare_wreck_ordinary_map` | A rare wreck can appear on an ordinary map but not often. | unknown | (b) | Kind-B rate claim (1 in 20); needs N maps. An offline generator-roll count could carry a part, but the map ge… | - | no |
| `sc_carry_wreck_home` | A wreck can be uninstalled, carried and installed at home; each carries a carried form. | 60000 (COUNT) | (c) | 2500: Install finishing is a state; poll the installed state (a few thousand ticks) instead of a fixed half day. De… | 30 (GUESS) | no |
| `sc_study_opens_first_project` | Studying a wreck opens the first project, which stays locked before study and names the wreck. | 360000 (COUNT) | (d) | Study work is a pawn job with the research clock; the unlock follows the study finishing. A backdated or set… | - | no |
| `sc_second_study` | A second study of the same kind stays locked until its own study; survives reload. | 120000 (COUNT) | (c) | 15000: The stays-locked control needs to prove no unlock occurred: the study job's own cycle time suffices, not two… | 20 (GUESS) | no |
| `sc_repair_on_machine` | A wreck repairs on its machine in stages from Kludged upward; survives reload mid-work. | 80000 (COUNT) | (d) | The repair is stage work per work unit; the stage ladder is the claim. | - | no |
| `sc_repair_cancelled` | Cancelling a repair at each stage returns the machine to the stage it held, with refund per stage. | 180000 (COUNT) | (c) | 500: Cancel reads need the job started and the stage standing, not full repair; the Kludged control needs the leve… | - | no |
| `sc_uninstall_during_repair` | Uninstalling during a repair keeps the progress and refuses nothing. | unknown | (c) | 3000: Needs the repair to be mid-way; the Kludged control waits up to 180,000 ticks. | - | no |
| `sc_repair_needs_ground` | A wreck repair needs floor; plain floor refuses; laying floor allows it. | unknown | (c) | 5000: Refusal and floor-open are no-clock reads (b); the floor, carry and install need a few jobs. | - | no |
| `sc_component_gate` | Orders gated by components; delivered component cancels; repair to Refurbished. | 100000 (COUNT) | (c) | 2500: Order-gate reads are no-clock (b); repair needs one stage. | - | no |
| `sc_study_without_research_reinvented` | With no research reinvented the study flow still unlocks a project. | 360000 (COUNT) | (d) | Same study job as sc_study_opens_first_project. | - | no |
| `sc_levels_do_their_work` | Higher machine level means faster work; level changes power draw and outputs. | 100000 (COUNT) | (c) | 5000: Rate ratio is read from progress over a window, not completion; a shorter window gives the ratio. | 120 (GUESS) | no |
| `sc_levels_under_settings` | Level settings change output after Apply within 5 ticks. | 35 (COUNT) | (c) | 35: Already 5 ticks per read. | - | no |
| `sc_forge_plasteel` | The forge makes plasteel; old names and line-off controls hold. | 60000 (COUNT) | (c) | 1000: Plasteel yield is a rate; a progress read one cycle in shows it makes. Process-list and line-off reads are (b… | 150 (GUESS) | no |
| `sc_cell_and_emanator` | Cell/lamp lights; the emanator changes mood. | 15500 (COUNT) | (c) | 2500: Mood effect needs the mood to apply; one hour likely enough. | 60 (GUESS) | no |
| `sc_three_looks_rows` | The three machine looks (Kludged/Refurbished/Original) show as distinct rows to the art judge. | 0 (COUNT) | (b) | Rows captured once; needs the judge. | - | no |
| `sc_marks_agree` | Power marks agree with actual state, incl. cut-net control. | 310 (COUNT) | (c) | 310: Already short. | - | no |
| `sc_switch_machine_off` | Switching a machine off gives it back; off line stops generator output. | 0 (COUNT) | (b) | Switches and sampling, no clock. | - | no |
| `sc_all_switches_off` | All settings off: ruin generates no wrecks; control with ruin on 6 maps. | unknown | (b) | Map generation, read once. | - | no |
| `sc_cannery_tier` | Cannery tier menu and processes read as intended. | 0 (COUNT) | (b) | Menu/process reads after bulk research finish. | - | no |
| `sc_every_machine_onboarded` | Every factory machine has its gizmo and project. | 0 (COUNT) | (b) | Per-machine gizmo/project reads; the def half could be offline (a). | - | no |
| `sc_caravan_wreck_home` | A caravan brings a wreck home and it installs. | 720000 (COUNT) | (d) | A caravan trip is an advance of the world clock; cannot be shortened without a different claim. Includes away… | - | no |
| `sc_whole_journey` | The whole journey from wreck found to repaired machine works end to end. | unknown | (d) | The claim is the sequence on a real clock from a foreign save; a stage-by-stage split would test pieces, not… | - | no |
| `sc_whole_second_order` | The second-order journey (second machine/second study) works end to end. | unknown | (d) | Same as sc_whole_journey. | - | no |
| `sc_old_save` | A save made on the factory mod loads and its machines work. | 2750 (COUNT) | (c) | 2750: Load the old save and let machines tick once. | - | no |
| `sc_study_spike` | A study spike: a throwaway to learn the study loop (no scene function). | unknown | (b) | Spike or human walk with no scene function; no code to cost. | - | unknown |
| `sc_first_look_built_mod` | First look at the built mod (a walk, no scene function). | unknown | (b) | Spike or human walk with no scene function; no code to cost. | - | unknown |


## What could not be looked at

- **The game clock inside six of the ten costliest runs** (ExplosiveKnockback, FlowWorks, GimmeSomeSlack, Graffiti,
  Pyrelands, UtilityCreatures): their live calls went through proof or validation routes that write no scene trace and
  printed no split, before the split record existed (2026-12-14 5 PM). Could not look, not zero.
- **Per-check wall.** No record splits a scene's wall by check; a check's wall is its scene's (shared, not additive) or
  null. Most seconds saved are GUESS. Ignition, LeaningScrub and Pyrelands have no scene wall record at all
  (`range_rehearsal.json` UNRUN or absent).
- **The five-hour run's end and verdicts**: still running at the time of writing (its next scenes are projected, not
  measured). Whether its Ultrafast arm agrees: unknown.
- **What the 0.48 s per-run gap is**: GUESS the game-health process list that `e8713f865e` reads once; no visit on main
  has been measured since.
- **The readers' classes are one reading each**, not checked by a second reader; 21 ExplosiveKnockback `P_*` rows took
  their claim from the scene name; the readers left ticks unknown for about 40 rows (named in each mod's JSON).
- **Not in the study**: Codex and Gemini runs; runs after 2026-12-14 4 PM other than the five-hour run; the tokens of
  any run (wall time only).
