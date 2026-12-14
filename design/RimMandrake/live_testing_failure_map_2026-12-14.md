# Where live testing fails, mod by mod (2026-12-14)

Line `RIMMANDRAKE_MEASURE_WHERE_LIVE_TESTING_FAILS_FOR_EACH_MOD_AND`. Read only: this run changed no code, no game and
no pipeline record. Readings were taken 2026-12-14 between 11:20 AM and 11:45 AM PST. Times are Pacific.
Each number is MEASURED from the source named beside it, or says UNMEASURED and why.

## The answer, on one page

**Where the time goes.** Only two of the seven stopped mods never passed in-game acceptance. The other five
(Pyrelands, ExplosiveKnockback, FlowWorks, Ignition, GimmeSomeSlack) passed it, one to four times each, and then
lost time in two loops that come after the pass.

- **LeaningScrub** held Steve1 for 32 hours (first rehearsal 2:57 AM on 12-13, stop 11:15 AM on 12-14). The game
  ran 55 rehearsals. It wrote no verdict on any of its 80 in-game checks.
- **DirectSun** had a PASS row for all 18 of its in-game checks by 6:20 PM on 12-13. The driver went on
  rehearsing the whole range, because a live row does not count until the range check reads OK. The scene fixes of
  that rehearsing made 16 of the 18 PASS rows count no more (`build_match.py check --mod DirectSun`, read at
  11:38 AM today). The driver then rehearsed for 12 more hours on ArchBig.
- **The loop after the pass, part one:** when a later commit touches what a check reads, the check runs again.
  FlowWorks met the in-game exit 4 times, Pyrelands 3 times, ExplosiveKnockback 3 times. After each exit, the
  Dispatch step opened a new visit. A commit in another mod on the same small list can start this loop: the
  Ignition commits reopened Pyrelands' smoke check today.
- **The loop after the pass, part two:** the walk look, a gate built at 3:59 PM on 12-13. A fresh judge must
  read every walk station before the user sees the walk. In the 13 hours before the stop, 5 mods went round
  2 to 7 looks each, with a fix run after each look (24 looks in all). A look named 6 to 138 faults. In Ignition's fix runs 2 to 4, a third to more than
  half of the faults checked were judge errors on vanilla art. The count of faults went
  down slowly but did not reach zero for any mod.

**The three failure classes that cost most** (853 non-pass rows in 31 visits of 10 mods):

1. **SCENE (our staging):** 443 rows, 52% (185 classed by the driver, 258 by a word match on the row's text).
   Generated pawns and animals, the world facts of each game's own world, and holds that a load drops.
2. **HARNESS (our instruments):** 257 rows, 30%. Of these, 111 are test-queue jobs that ran on a mod list that is
   no tier's list, so they could count nothing. Also: payload checks, judge-packet size, argument shapes.
3. **SYSTEM (stops):** only 5 rows, because a stop kills a run before the run writes a row. Measured in time:
   the SteveDesktop disk change stopped DirectSun's visit 2 at 3:09 PM on 12-12, and the visit did not run again
   for 32 hours. The account-end stop of about 10:20 AM today killed three live runs in the middle of a pass.

MOD faults are 44 rows (5%). In LeaningScrub's rehearsals r1 to r52, 2 of 66 root faults were in the mod.

**What the passed mods' records show and the stopped ones lack.**

- Few in-game checks: 13 to 30 each, against 80 for LeaningScrub and 234 for GimmeSomeSlack.
- 1 to 3 visits, and no loop after the pass.
- All three reached the user before the walk-look gate existed. WreckedMachines passed at 3:23 PM on 12-13, which
  is 36 minutes before the gate landed.
- At the user's walk, the user's word closed what a judge or a test held open: "Let graffiti continue.";
  "Pass now, art is the next version" (WreckedMachines); "Approve current digger speed" (UtilityCreatures).

**Still a mystery.**

- In DirectSun's full passes, 90% to 92% of the wall time is outside any bridge call. The bridge split does not
  say what fills that time: game time running, harness code, or child processes.
- Why does DirectSun's shade tent turn to rubble in about 1,400 ticks at 38 C with no fire? This happened in
  3 of 5 runs. Why does its awning cast no shade in the full pass, but cast shade when its scene runs alone?
- What downs a LeaningScrub vine-room resident before each restore (rehearsals 51b, 52 and 53)? The record gives
  no hediff.
- WreckedMachines passed the in-game exit with its range rehearsal still INCOMPLETE. DirectSun's live rows are
  refused until the range check reads OK. Why the two mods are treated differently is not read.
- The spend of the walk-look runs is UNMEASURED: the Gemini fix runs and the look judges write no row in
  `run_spend.jsonl`.
- "The crystallization" did not separate the passed mods from the stopped ones (section 5).

## 1. How the rows are classed

- A row is one reading of one in-game check in one visit (`design/concepts/<Mod>/version/in_game/visit_<N>/rows.jsonl`).
  A row is not a root fault: one fault that spoils a scene gives one row for each check of that scene.
- **MOD:** the row's outcome is `MOD FAILURE`, or its class reads `MOD`.
- **SCENE:** the class reads `SITE`, or an `APPARATUS FAULT` whose reason names staging, a site, a pawn or a map.
  `SCENE?` in the tables means that only a word match on the row's text placed the row here.
- **HARNESS:** the class reads `HARNESS`, or the row is an `APPARATUS FAULT` with no scene word, or a judge did not
  run. `HARNESS:list` marks the test-queue rows that read "a chain job runs on modcheck's own mod list ... so this
  reading counts nothing".
- **GAME:** the outcome is `ENVIRONMENT FAULT` (a wild fire-hawk, cold weather of a fresh map). Drivers class most
  surprises of game behaviour as SITE or HARNESS, so the rows undercount GAME. The LeaningScrub study reclasses
  about 10 of its 66 roots as facts of the game (vanilla job rules, def and terrain facts).
- **SYSTEM:** the row's text names a stop, an account, a closed machine, or no free game.
- **UNCLASSED:** the row carries no class and no reason (98 rows).
- The script that classes the rows was run from the storage root, not committed: `D:\ClaudeWork\scratch\failure_map\visits.py`
  on SteveDesktop.

## 2. Each mod: visits, spend, standing PASS

Columns: the time the visit opened and closed (the moves in `version/stage_record.json`), the hours it was open,
the time of the first and last row, the games, the rows by class, and how the visit ended.

"Standing PASS" counts the stage-6 checks of `version/test_table.json` whose newest PASS or FAIL row (any visit,
early rows included) is PASS. The build match is not applied, except where the table says so.

"Spend" is the sum of `version/run_spend.jsonl` in `weighted_v2` tokens. It counts the rows dated from the first
in-game move to one hour after the newest verdict, or to now for a mod still in Stage 6. It counts only the runs
that were booked to the mod.

### LeaningScrub 0.1.0 (stopped in Stage 6)

| visit | open | rows | games | ended |
|---|---|---|---|---|
| 1 | 12-13 00:52, open | 2 rows, both COULD NOT LOOK, SYSTEM by the rule: `range_live.py visit` refused before any live call, range not FIXTURE_READY | ArchBig (share) | stopped by the user, 12-14 |

- Rehearsals: 55 on Steve1 [measured: the run folders under `D:\RimTest\data\waitalive\` on SteveDesktop].
  - r1 to r48: each rehearsal stopped at its first fault, 0 to 21 minutes each.
  - r49 to r54: each rehearsal was one pass that listed every fault. A pass took 65, 136, 153, 77, 68 and
    101 minutes.
  - r55 started at 8:38 AM and was killed by the account-end stop at 10:22 AM.
  - A certificate job (cert56) started at 10:59 AM. The user stopped it.
  - The faults of r1 to r52, root by root, are in `D:\Luke\dev\RimMandrake\design\RimMandrake\leaningscrub_rehearsal_study_2026-12-14.md`:
    66 roots, of which MOD 2, generated cast or map 12, state lost at a reload 8, and our own process 7.
- New since that study:
  - r53 (5:03 to 6:11 AM): a vine-room resident (`3:Human865048`) was downed at the restore (SCENE), and the
    weather_plain read found "range environment pins expired during the scene" (SCENE). The pass stopped
    poisoned.
  - r54 (6:35 to 8:15 AM): the weather_plain read took 72 minutes. Then the judge's look packet was 280,573
    characters, over its guard of 120,000 (HARNESS). The pass stopped poisoned.
- Readings with a value in the last six passes: 0, 14, 14, 0, 0, 0 of 126 bar slots.
- Standing PASS: 0 of 80 in-game checks.
- Spend: about 36.7 million.
  - 9.5 million is booked in `run_spend.jsonl`.
  - The 24-hour driver run `rm-detached-bench-rimmandrake-drive-leaningscrub-in-game-a-1797186343` booked
    UNMEASURED. I measured it from its transcript with `role_launch.transcript_usage`: 26.6 million.
  - The last run, `...-1797273583`, recorded 0.6 million.
- Wall time: 32 hours on one game, with no verdict.
- Design: 12 Designer runs on the Codex transport and 3 on Claude, 11-15 to 11-16. Locked by the pipeline on 11-16.

### DirectSun 0.1.0 (stopped in Stage 6)

| visit | open, close (h) | rows by class | games | ended |
|---|---|---|---|---|
| 1 | 12-11 16:15, 22:37 (6.4) | PASS 16, SCENE 49, HARNESS 14, UNCLASSED 15 | SteveDesktop | steward: "every open line needs the live game"; visit 2 opened |
| 2 | 12-11 22:37, open | 0 rows; no Exit block | — | stopped by the user, 12-14 |

The range rehearsals of visit 2:

- r1 to r8 on Steve1, 12-12 from 6:46 AM to 3:09 PM, with one-scene diagnostics (the camp scene's are numbered
  up to 12). Faults:
  - SCENE: crop slot, herd kind, band foils, devilstrand sown on the rice, light at hour 10, camp rice missing.
  - HARNESS: pins re-armed at a reload, `walk_trace` drafted an animal, the calm arm refused before the game
    was entered (twice), the quiet profile expired after the camp's reload.
  - SYSTEM: another run's EnvironmentalHazards deploy forced a redeploy.
  - All were fixed, test first. The visit ended on the SteveDesktop disk-change stop (SYSTEM).
- 12-13, 10:21 to 11:01 AM, on ArchSmall, by the run `RIMMANDRAKE_SHOW_DIRECTSUN_REPAIRED_SCENES_BOTH_WAYS_LIVE`:
  **COMPLETE.** Every null and all 35 readings PASS (`version/range_rehearsal.json`).
  - Rows for all 18 checks were written between 1:57 PM and 6:20 PM, all PASS (`in_game/early_rows.jsonl`).
- r9 to r12 on ArchBig, 12-13 11:27 PM to 12-14 8:41 AM: 64, 70, 85 and 84 minutes, with 12 one-scene
  diagnostics of 7 to 26 minutes each. PASS readings were 18, 23, 30 and 31 of 35; UNMEASURED readings were 12,
  7, 3 and 1. The faults were SCENE, from ArchBig's own world and clock:
  - no land tile in the sun band at local day;
  - no open, unshaded square;
  - the herd kind, and the herd's spot;
  - a cold crop;
  - the crown read too early, then in a leafless season;
  - a steel tent.
  Two faults were not explained (section 6). All the others were fixed test first.
- r13: started 9:33 AM, killed at 10:22 AM by the account-end stop (SYSTEM). Unread.
- r13b: started 10:43 AM, stopped by the user. Unread.
- Today the scene fixes landed at `3f6fc97fc4` (10:38 AM). The build match now counts 0 of the 18 rows and
  names 16 to run again.
- Standing PASS: 18 of 18 by newest row. 0 of 18 count on today's build [measured: `build_match.py check`].
- Spend: 59.4 million, in 13 entries (1 UNMEASURED).
- Wall time: 49 hours from the first row to the newest verdict. 67 hours from the first row to the stop.
- Design: 15 Designer runs, 11-27 to 11-29. Locked by the pipeline on 12-05.

### Pyrelands 0.3.0 (stopped in Stage 6)

| visit | open, close (h) | rows by class | games | ended |
|---|---|---|---|---|
| 1 | 12-06 17:32, 12-11 13:52 (116) | PASS 143, SCENE? 44, HARNESS:list 35, SCENE 29, HARNESS 17, UNCLASSED 12, MOD 8, GAME 1 | archmagi, Steve1, Steve2 | steward: mod fixed in the sitting (the Burn's rain); visit 2 |
| 2 | 12-11 13:52, 12-13 19:21 (54) | PASS 45, HARNESS:list 34, SCENE? 8, UNCLASSED 5, HARNESS 2, SCENE 2 | archmagi, Steve1, Steve2 | Conductor advanced on evidence |
| 3 | 12-13 19:32, 21:17 (1.8) | PASS 3 | SteveDesktop | exit met, 42 of 42 |
| 4 | 12-13 23:03, 12-14 01:22 (2.3) | 0 rows | — | exit met, 42 of 42 (steward) |
| 5 | 12-14 04:26, 06:58 (2.5) | PASS 4 | SteveDesktop | exit met, 42 of 42 |
| 6 | 12-14 07:32, open | PASS 11, MOD 1 | Steve3 | stopped. The MOD fail (`sc_grass_regreens`) came from walk-look fix `42e58bda32` (visit_6/SUMMARY.md) |

- Visits 3 to 6 were each opened by the Dispatch step: "in-game checks are owed before he walks".
  - Visit 3 ran for `sc_burn_line_walks`.
  - Visits 4 and 5 ran for `P_mapgen_log`.
  - Visit 6 ran for `sc_smoke_weather_chokes`, after the Ignition commits touched `Air.cs`.
- Standing PASS: 41 of 42 (1 FAIL, the newest).
- Spend: 62.6 million (2 entries UNMEASURED). Wall time: 185 hours from the first row to the newest verdict.
- Design: 0.3.0 opened on the user's scope card of 12-06. 0.1.0 had 36 Designer runs, 11-04 to 11-21.

### ExplosiveKnockback 0.3.0 (stopped)

| visit | open, close (h) | rows by class | ended |
|---|---|---|---|
| 1 | 12-11 16:20, 12-12 03:40 (11.3) | PASS 74, SCENE 13, HARNESS 2, UNCLASSED 1 | no mod-wrong line; 9 scene.py checks read spoiled |
| 2 | 12-12 03:40, 12-13 02:40 (23.0) | PASS 6, MOD 7, HARNESS 3, SCENE 2, SYSTEM 1 | 3 MOD faults fixed in the sitting |
| 3 | 12-13 02:40, 08:42 (6.0) | PASS 4, UNCLASSED 1 | zero mod-wrong lines |
| 4 | 12-13 08:42, 14:52 (6.2) | PASS 28, HARNESS 3, MOD 1 | exit met |
| 5 | 12-13 19:55, 22:17 (2.4) | PASS 16, SCENE 2 | exit met, 68 of 68 |
| 6 | 12-14 01:31, 10:23 (8.9) | PASS 18, SCENE 4, HARNESS 4 | exit met, 68 of 68 |

- The games were SteveDesktop (Steve2) and one Archmagi row.
- Visits 5 and 6 were each reopened by the Dispatch step for the same 14 checks.
- Standing PASS: 68 of 68.
- Spend: 36.2 million. Wall time: 61 hours from the first row to the newest verdict.
- Design: 0.3.0 opened on the scope card of 12-06. 0.1.0 was the hand pilot of 11-11 to 11-13 (`bench-ek-st*`).

### FlowWorks 0.2.0 (stopped at the walk look)

| visit | open, close (h) | rows by class | ended |
|---|---|---|---|
| 1 | 12-06 18:32, 12-07 09:02 (14.5) | PASS 196, SCENE? 86, UNCLASSED 28, HARNESS 26, MOD 11, HARNESS:list 8, SCENE 7 | back to offline build: 5 bars undecided |
| 2 | 12-09 19:34, 12-10 14:02 (18.5) | PASS 76, HARNESS:list 6, UNCLASSED 3, HARNESS 1 | exit met, 62 of 62 |
| 3 | 12-10 16:49, 22:37 (5.8) | PASS 45, SCENE 2, HARNESS 1 | exit met, 62 of 62 |
| 4 | 12-10 23:28, 12-11 01:37 (2.1) | PASS 38 | exit met, 62 of 62 |
| 5 | 12-11 05:25, 14:32 (9.1) | PASS 98, SCENE 5, HARNESS:list 4, HARNESS 1, UNCLASSED 1 | exit met, 62 of 62; walk brief 15:44 |

- Visits 3, 4 and 5 were each opened again for a list of more than 30 checks "owed before he walks".
- Standing PASS: 62 of 66 checks. 4 checks have no row, and the exit counts 62.
- Spend: 45.9 million. Wall time: 115 hours from the first row to the newest verdict.
- Design: 0.2.0 on the user's scope answer of 11-30. 0.1.0 had 9 Designer runs, 11-04 to 11-05.

### Ignition 0.2.0 (stopped at the walk look)

| visit | open, close (h) | rows by class | ended |
|---|---|---|---|
| 1 | 12-11 07:00, 11:51 (4.8) | PASS 27, HARNESS 5 (Archmagi) | exit met, 23 of 23 |

- Standing PASS: 23 of 23.
- Spend: 4.5 million. Wall time: 2.2 hours from the first row to the newest verdict.
- Design: 0.2.0 on the scope card of 12-06. 0.1.0 had 14 Codex Designer runs.

### GimmeSomeSlack 0.4.0 (stopped at the walk look)

| visit | open, close (h) | rows by class | ended |
|---|---|---|---|
| 1 | 12-06 21:50, 12-11 12:33 (111) | PASS 470, SCENE? 90, UNCLASSED 20, SCENE 17, HARNESS 16, MOD 2 | one bar undecided |
| 2 | 12-11 12:33, 12-12 19:42 (31) | PASS 470, SCENE? 26, HARNESS 6, UNCLASSED 5, SCENE 2 | 233 of 234 |
| 3 | 12-12 19:42, 12-13 04:03 (8.3) | PASS 15, HARNESS 1 | both refusals were pipeline record gaps |
| 4 | 12-13 04:09, 06:19 (2.2) | PASS 162 | exit met, 234 checks |

- Standing PASS: 234 of 234.
- Spend: 37.1 million. Wall time: 152 hours from the first row to the newest verdict.
- Design: 0.4.0 on the scope card of 12-06. 0.1.0 had 27 Designer runs, 11-04 to 11-13.

### The passed mods, for comparison

| mod | visits (open hours) | rows by class | standing PASS | spend | first row to newest verdict |
|---|---|---|---|---|---|
| Graffiti 0.1.0 | 2 (12.9, 5.1), Archmagi | PASS 76, SCENE 36, HARNESS 24, MOD 7, SYSTEM 2, UNCLASSED 2 | 29 of 30 (1 FAIL; passed on his word) | 23.3 M | 15.6 h |
| WreckedMachines 0.1.0 | 1 (40.1), Archmagi and Steve1 | PASS 55, HARNESS:list 24, SCENE 15, HARNESS 13, GAME 5, UNCLASSED 5, SCENE? 3, MOD 2 | 27 of 29 (exit counts 27) | 20.1 M | 30.3 h |
| UtilityCreatures 0.1.0 | 3 (93.4, 15.1, 2.8), Archmagi and SteveDesktop | PASS 30, HARNESS 7, MOD 5, SCENE 1 | 7 of 13 (exit counts 7) | 14.3 M | 31.6 h |

- WreckedMachines ported its scenes onto the quiet range on 12-12. That took at least 7 full rehearsals and many
  one-scene diagnostics on ArchSmall and ArchBig. Its bars read per scene rose pass by pass. Its exit was met on
  12-13 with `range_rehearsal.json` still INCOMPLETE.
- UtilityCreatures' visit 1 was open 3.3 days before its first row (12-06 18:32 to 12-10 00:41). Why it waited
  is not read.
- Design: Graffiti had 20 Designer runs, 11-14 to 11-17, and was locked by the user on 11-15. WreckedMachines had
  12 Designer runs, 11-26 to 11-27. UtilityCreatures had 12 Designer runs, 12-05 to 12-06.

## 3. The user's walks and the walk looks

**The user's walks** (his words, `owner_rulings.py`):

| mod | walk | what he found | result |
|---|---|---|---|
| Graffiti | 12-06 | an insult that shows no offense | passed 12-06 23:45 |
| UtilityCreatures | 12-11 13:44 to 14:23 | "Station 1: Perfect!"; digger speed asked | passed 14:04 |
| Ignition | 12-11 21:55 | "the tar smoke is absolutely midnight black ... Grief character has no face" | faults; rewalk 12-12 08:44: most stations pass, embers read green |
| FlowWorks | 12-12 00:38 to 02:04 | pit edges, overflow, buried pipe; "I cannot do any more reviews on the walk as it stands right now" | rewalk 09:53 to 10:49: many faults again |
| WreckedMachines | 12-13 about 14:17 | Refurbished and Kludged art | passed 15:23, "art is the next version" |
| GimmeSomeSlack | 12-13 14:34 | cable ends and switch; "should not have been shown to me like this ... This is not what I am for" | the walk-look gate was built that afternoon (commit `03ac7b4609`, 15:59) |

**The walk looks, 12-13 evening to 12-14 morning.** Each row is one look by three fresh judges. "Named" is the
count of faults that the look named. "Still named" is the count that the look before also named. The count of new
faults is named less still named. Looks that read "N lines" used the older count, which gives no "still named"
figure. Source: the spawn events of the `*_WALK_LOOK_FAULTS_*` items in the ledger.

| mod | look (time) | named | still named | new | the fix run after it |
|---|---|---|---|---|---|
| Ignition | 1 (00:09) | 72 lines | — | — | 5 groups fixed (about 40 hollow boxes from one fixture); judge errors filed |
| Ignition | 2 (02:38) | 29 | 9 | 20 | 12 real fixed, **17 judge errors** |
| Ignition | 3 (04:22) | 24 | 5 | 19 | 16 real fixed, **8 judge errors** |
| Ignition | 4 (06:48) | 15 | 3 | 12 | 9 real fixed, **6 judge errors** |
| Ignition | 5 (08:26) | 10 | 3 | 7 | 9 fixed, 1 judge error, a staging timeout |
| Ignition | 6 (09:40) | 1 line: the look itself failed | — | — | the walk rebuild fixed |
| Ignition | 7 (10:33) | 15 | 0 (the count started again) | 15 | 14 of 15 fixed, 1 judge error |
| GimmeSomeSlack | 1 (21:52, 12-13) | 1 line: the look failed | — | — | pipeline defect fixed |
| GimmeSomeSlack | 2 (23:05) | 71 lines | — | — | real faults fixed; judge and stitch errors filed |
| GimmeSomeSlack | 3 (01:09) | 36 | — | — | 23 fixed, **13 judge or stitch errors** |
| GimmeSomeSlack | 4 (03:04) | 47 | 5 | 42 | fixed (closed 08:46) |
| GimmeSomeSlack | 5 (09:12) | 1 line: the look failed | — | — | `walk_save.py` timeout fixed |
| GimmeSomeSlack | 6 (10:08) | 22 | 0 | 22 | fixed (closed 11:00) |
| FlowWorks | 1 (22:00, 12-13) | 124 lines | — | — | fixes at `a47fc1e7d5`; art faults sent to a Codex redraw |
| FlowWorks | 2 (23:17) | 104 lines | — | — | fixes at `7d1eed2852` (closed 04:13) |
| FlowWorks | 3 (07:26) | 123 | 0 | 123 | "no fix run of that look was ever booked"; no close recorded |
| FlowWorks | 4 (08:31) | 138 | 11 | 127 | fixed (closed 09:47); judge errors filed |
| FlowWorks | 5 (10:31) | 65, and COULD NOT LOOK at 33 station passes | 12 | 53 | open at the stop |
| Pyrelands | 1 (22:27, 12-13) | 1 line: the look failed | — | — | walk stage rebuilt from scratch |
| Pyrelands | 2 (02:05) | 16 | — | — | 14 real fixed, 2 judge errors |
| Pyrelands | 3 (03:19) | 23 | 4 | 19 | fixed (closed 04:24) |
| Pyrelands | 4 (07:21) | 9 | 2 | 7 | all 9 fixed (closed 08:17) |
| ExplosiveKnockback | 1 (22:40, 12-13) | 13 lines | — | — | all faults triaged (closed 23:15) |
| ExplosiveKnockback | 2 (00:51) | 6 lines | — | — | all 6 fixed (closed 01:33) |

- In 4 of the 24 looks, the look itself failed to run ("1 line").
- At every look, the faults were mostly new. Few were repeats of the look before. The fixes held, but each look
  found new faults, and no mod reached a READY look.
- A walk-look fix broke an in-game check: Pyrelands' `sc_grass_regreens` FAIL in visit 6 came from walk-look fix
  `42e58bda32`.
- Spend of the looks and the fix runs: UNMEASURED. The Gemini fix runs and the look judges write no row in
  `run_spend.jsonl`.

## 4. Where the time goes, by kind

| kind | evidence |
|---|---|
| rehearsals that do not converge | LeaningScrub: 55 rehearsals in 32 h on Steve1. Roots per one-pass rehearsal: 6, 5, 2, at least 4, 2, 1. No reading in the last 3 passes |
| rehearsals that converge, but slowly | DirectSun r9 to r12: one unread bar fewer each time; 64 to 85 minutes a pass |
| a pass whose own fixes undo the rows it had | DirectSun: 18 PASS rows of 12-13; the fixes of 12-14 left 0 of 18 that count |
| reopen after a pass | FlowWorks 3 reopens, Pyrelands 4, ExplosiveKnockback 2, GimmeSomeSlack 1, all by the Dispatch step's "owed before he walks" |
| the walk-look loop | 24 looks with their fix runs in 13 hours across 5 mods; in Ignition's fix runs 2 to 4, a third to more than half of the items were judge errors |
| test-queue rows that count nothing | 111 rows: Pyrelands 69, WreckedMachines 24, FlowWorks 18 |
| waiting with no game, or stopped | DirectSun visit 2: no run from 12-12 15:09 to 12-13 23:18 (disk change, then no free game). UtilityCreatures visit 1: 3.3 days to its first row |
| the reads themselves | LeaningScrub: the reads were 103 of r50's 136 minutes. DirectSun: 90% to 92% of each pass was outside any bridge call (`[bridge split]` line: r9 3,433 of 3,811 s; r12 4,636 of 5,048 s) |

## 5. Design dates and "the crystallization"

- The git log and `design/` name four Crystallize passes over the guiding documents:
  - Crystallize W47 on 11-19: CLAUDE.md knowledge merge, commit `3b90ed9505`.
  - The rule files on 11-21: commit `2ef5cf2273`, which took the 21 role files from 4,097 to 3,899 lines.
  - Crystallize W48 on 11-25: commit `04d26f5102`.
  - The large pass of 12-07 to 12-09:
    - role pages crystallized, commit `69de976285`;
    - steering numbers moved to the control store, commit `88faedc870`;
    - his words of 12-08 at 10:07 AM: "Accept the new crystallized documents";
    - his words of 12-10: "I've even crystallized recently to reduce the burden of number of rules to follow to
      strengthen compliance".
- What the large pass changed for the Designer: the role page text was compressed and its provenance moved out.
  The pipeline numbers moved to the control store. The rule "a known fix is done now" was added on 12-09 (commit
  `3ce58ec441`). The Designer loop brakes were added on 12-10 (commit `b3d7ef5bce`). The Designer's steps did not
  change.
- **No mod version in this map was designed after the large pass.** Every version was designed or scoped by 12-06.
  Every in-game visit ran on 12-05 or later.
- **Split by the first pass (11-19):**
  - Designed before 11-19: LeaningScrub (stalled) and Graffiti (passed). Also the first versions of FlowWorks,
    GimmeSomeSlack, Pyrelands and ExplosiveKnockback.
  - Designed after 11-19: DirectSun (stalled), WreckedMachines and UtilityCreatures (passed), and Ignition 0.1.0.
  - Both groups hold passes and stalls, so the design date does not separate them [measured from the dates above].
- Which pass the user calls "the crystallization" is UNMEASURED. These dates show the comparison under each
  reading.
- What does separate the stalled mods from the passed ones:
  - the count of in-game checks;
  - a range that stages a generated cast on many maps (LeaningScrub: 24 maps, a 115 MB save);
  - which gate came after the pass. The walk-look gate began on 12-13, after all three passed mods.

## 6. Open questions, each with the reading that would settle it

| question | the reading that settles it |
|---|---|
| What fills the time outside bridge calls in a DirectSun pass (90% to 92%)? | A per-phase clock in `range_live.py rehearse` (stage, wait for game time, read, restore), printed as each phase ends |
| Why does the DirectSun camp tent on tile 65193 turn to rubble (hit points 80, 41, then gone, no fire, air 38 C; 3 of 5 runs)? | Watch the tent on the game during the camp's one-scene rehearsal; read the damage log of the tent |
| Why do the awning's 3 x 3 cells on tile 99572 read shade 0.0 in the full pass, but shade when the scene runs alone? | Run the cover scene alone, then after the camp scene, on the same save; compare the awning's build reply and roof |
| What downs the LeaningScrub vine-room resident before each restore (r51b, r52, r53)? | Read the pawn's hediffs at the restore. The refusal names no hediff |
| Why did WreckedMachines' exit count its rows with the range rehearsal INCOMPLETE, while DirectSun's rows waited for a COMPLETE range? | Read the 12-13 exit reading of WreckedMachines against the `maturation.py live-row` refusal of DirectSun |
| Why do the exits count fewer checks than the test table holds (FlowWorks 62 of 66, WreckedMachines 27 of 29, UtilityCreatures 7 of 13)? | Read the exit reader's list of the checks it counts |
| How many walk-look faults are real? | Count the judge errors in each `*_CALIBRATE_WALK_LOOK_JUDGE_*` item against the faults that its look named |
| What did the walk looks spend? | Book the Gemini fix runs and the look judges in `run_spend.jsonl` |
