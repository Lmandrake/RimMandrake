# In-game acceptance (Stage 6): a blind adversary's reading of Ignition 0.1.0

Item: RIMMANDRAKE_GRILL_IN_GAME_ACCEPTANCE_BLIND_ADVERSARY_FINDS_ROOT. Written 2026-12-04, about 11:45 PM PST.

This page is one independent reading. The reader did not get the Conductor's theory, and did not open
`design/specs/2026-12-04-convergence-report/report.md`. The reader changed no pipeline code and no mod code.

Each number is MEASURED (the source is named) or a GUESS with a percent. All times are Pacific.

## The answer in one paragraph

Stage 6 is built to make a certificate: 17 checks green on one exact build, in one clean game process. The stage starts
that certificate before the cheap things that change the mod are done: the read of each mod fix, a look at the picture,
the repair of the scenes. Each of those then lands a change, and each change voids the certificate. The pass that makes
the certificate cannot find the faults itself. A pass is close to a replay: the same scene on the same code returns the
same rows. After live pass 3, no scene run found a fault of the mod. On 2026-12-04 the game ran 485.8 scene minutes for
Ignition (MEASURED). 0 of those minutes found a fault of the mod. The real fault of the day, the smoke that did not leave
its fire, came from his look at 5:42 AM PST. Every row was green on it in every pass.

So the stage is not short of a tweak. The stage does its work in the wrong order, with a rule for "void" that does not
read what the game returned.

## Part 1. The timeline of 2026-12-04 for Ignition

Sources: the run records and end messages in `D:\ClaudeWork\rimmandrake\dispatcher\detached\`, `scene_runs.jsonl`, the
run folders in `D:\ClaudeWork\rimmandrake\scratch\scene_runs\`, and `git log` of `src/RimMandrake/Ignition`.

Game minutes are scene minutes: from the start of a run folder to the last trace, capture, reading or receipt in it
(MEASURED, `experiments/minutes_2026-12-04.json`, 77 run folders, read at 11:20 PM PST). The time that a run held the
game is longer: the visit 1 driver spent 188.6 minutes in tools and the visit 2 driver 170.7 minutes (MEASURED, the
`tool_seconds` of each run record). Tokens are weighted tokens (`weighted_v2`) from each run record (MEASURED).

| start to end | run (its item) | what the run was for | scene minutes | weighted tokens | change to the mod's shipped code |
|---|---|---|---|---|---|
| 12-03 10:27 PM to 3:55 AM | builder (BUILD_IGNITION_FIRST_VERSION) | live passes 3 and 4, repair batches | 69.2 on 12-04 (pass 4) | 14,893,781 for the whole run | 5a451250 ember loft (pass 3); df767b08 by its fresh reader |
| 3:56 AM to 4:38 AM | builder, killed | repair batch after pass 4 | 0 | UNMEASURED (the run was killed) | 169c559a: the worker clause of the black bar, found by a new offline check |
| 4:41 AM to 6:52 AM | builder | live passes 5 and 6 | 33.9 | 5,661,073 | f6909e98 by a fresh reader |
| 6:53 AM to 8:49 AM | builder | live pass 7, and repair of the records so that a run can count | 70.1 | 7,294,493 | none |
| 8:59 AM to 12:29 PM | driver of visit 1 | every scenario, two times | 139.5 | 4,568,930 | none (one check repaired) |
| 12:33 PM to 12:55 PM | FIX_STALE_LIST_MATE_VOIDS_ALL_LIVE_ROWS | pipeline repair | 0 | 668,420 | none |
| 12:38 PM to 1:13 PM | steward of visit 1 (ROUTE_IGNITION_VISIT_ONE_FAILURES_BACK) | the fresh read of three mod fixes | 0 | 1,711,455 | b7f57b81: ash keeps the sand eligibility (it undoes 0187fe65) |
| 1:18 PM to 1:51 PM | TAME_IGNITION_RED_SKY | repair of what his look named | 0 | 2,757,160 | c98c4c4f, cc57935b: the sky |
| 1:59 PM | driver of visit 2, refused by a hold | nothing ran | 0 | 0 | none |
| 2:01 PM to 2:31 PM | NARROW_IGNITION_LIVE_READS | narrower declared reads | 0 | 1,582,385 | none |
| 2:36 PM to 2:47 PM | REPAIR_IGNITION_FORM_REFUSAL_AT_THE_GATE | pipeline repair (the tick) | 0 | 374,257 | none |
| 2:52 PM to 3:04 PM | REPAIR_IGNITION_FORM_REFUSAL_AT_THE_RUN_TWO | launched for a fault that was fixed | 0 | 770,127 | none |
| 3:02 PM to 3:26 PM | FIX_STAGE_CEILING_READS_SPENT | pipeline repair | 0 | 715,505 | none |
| 3:10 PM to 6:20 PM | driver of visit 2 | every scenario, then dn_turn_north five more times | 111.3 | 3,562,693 | none (one scene repaired) |
| 6:29 PM to 6:32 PM | steward of visit 2 | stopped: the account ran out | 0 | 131,261 | none |
| 6:37 PM to 7:23 PM | ROUTE_LIVE_LOOK_TO_BRIDGE_FROM_WSL | pipeline repair: the judge's look could not reach a game | 0 | 1,713,806 | none |
| 7:27 PM to 8:05 PM | SHOW_IGNITION_PLUME_GREY, two runs | no work was possible offline; one pipeline repair | 0 | 672,484 | none |
| 8:10 PM, still running at 10:40 PM | SHOW_IGNITION_PLUME_GREY, a Test Pilot sitting | found the cause of the smoke fault in the walk save | 56.7 in scene runs (GUESS 80% that all are this run's); the sitting's own game time is UNMEASURED | UNMEASURED (running) | 7621b0cb: smoke leaves its fire; 5893d433 by its fresh reader |
| 10:36 PM, running | RUN_IGNITION_ON_ONE_SEVEN | RimWorld 1.7 trial on ArchBig | 5.0 | UNMEASURED (running) | none |

The 11 launches between 8:59 AM and 6:32 PM (10 ran, 1 was refused) used 16,842,193 weighted tokens (MEASURED, the sum
of the rows above). One full pass of the 10 scenarios is 55.4 to 58.1 scene minutes and 60 to 65 minutes by the clock
(MEASURED: visit 1 pass A, visit 1 pass B, visit 2).

Four full passes ran on 2026-12-04: live pass 7, visit 1 pass A, visit 1 pass B and visit 2 (MEASURED). At 11:50 PM
`build_match.py check --mod Ignition` read 17 cases, 0 that count and 17 to run (MEASURED, in a clone level with origin
as of 10:53 PM).

## Part 2. The class of each game minute

The class of each run is the reader's judgment. The table of all 77 runs with their class is
`experiments/minutes_2026-12-04.json`.

| class | runs | scene minutes | share |
|---|---|---|---|
| The minute found a fault of the mod | 0 | 0 | 0% |
| The minute proved a bar: the first SUCCESS of the scenario on that shipped code, or a rerun that a touching change needed | 31 | 210.2 | 43% |
| The minute was spent again: a SUCCESS repeated on unchanged shipped code after a record, a hash, a stamp or a table entry voided the earlier run | 28 | 159.2 | 33% |
| The minute repaired the apparatus: a scene, check, harness or staging fault, its rerun, a planted proof, a refused start | 14 | 96.1 | 20% |
| The minute built a walk save | 2 | 15.3 | 3% |
| Other work (the RimWorld 1.7 trial) | 2 | 5.0 | 1% |
| Total | 77 | 485.8 | 100% |

All figures MEASURED from the run folders; the class is the reader's.

By part of the day (MEASURED):

| part of the day | proved | spent again | apparatus | walk save |
|---|---|---|---|---|
| midnight to 8:59 AM, builder passes 4 to 7 | 115.4 | 19.6 | 38.2 | 0 |
| 8:59 AM to 12:30 PM, visit 1 | 0 | 100.8 | 31.3 | 7.5 |
| 3:10 PM to 6:20 PM, visit 2 | 44.8 | 38.8 | 19.7 | 7.9 |
| 8:10 PM to 10:40 PM, the smoke fix | 50.0 | 0 | 6.8 | 0 |

Two things in this table are worse than the shares show.

- Visit 1 proved nothing new in 139.5 scene minutes. Every scenario had passed on the same shipped code in live pass 7.
- The 115.4 minutes "proved" before 8:59 AM never counted on the record. Until 7:09 AM no receipt carried the marks that
  the scene verdict ledger reads, and the commits of live pass 7 were never on origin/main (visit 1 `SUMMARY.md`).

Where the faults of the mod came from, for the whole stage (MEASURED from the commit bodies of each repair batch):

| source | faults of the mod found | when |
|---|---|---|
| live pass 1 (12-03, 11:32 AM) | 4 real (idle wander into harmful air; lungs clear in breathable air; a walled black read as open; a seedling under ash), and 1 false (0187fe65, ash eligibility) | first contact |
| live pass 2 (12-03, 6:10 PM) | 2 (walls of stone classed as wood fuel; a room store that overshot) | |
| live pass 3 (12-03, 11:10 PM) | 1 (ember loft in a held gale) | |
| live passes 4, 5, 6, 7, visit 1 pass A, visit 1 pass B, visit 2, the evening reruns | 0 | 12-04, all day |
| fresh readers of fixes | 4 changes (df767b08, f6909e98, b7f57b81, 5893d433) | 12-04 |
| his early look (5 minutes, 5:42 AM) | 2 fixes (the sky; the smoke) | 12-04 |
| a new offline check | 1 (169c559a) | 12-04 |

After live pass 3 the scenes found no fault of the mod in eight passes. In the same hours seven changes went into the
mod's shipped code, and none came from a scene (MEASURED).

The false fault matters. In live pass 1 a staged scene had its stacks in the home area, so nothing was buried. The
builder changed the mod to fit (0187fe65). The fresh read on 12-04 found that this broke the locked plan and undid it
(b7f57b81). That undo voided visit 1 and made visit 2. One wrong scene cost one wrong mod change and one full visit.

## Part 3. Root causes

Each cause is one sentence that can be false. The reading that would refute it follows.

**The pass comes before the cheap readers.** Every change to the mod that voided a pass on 2026-12-04 came from a source
that was open on the record before that pass started.
- Refuted by: one such change whose source did not exist before the pass started.
- Reading (MEASURED, 4 of 4): b7f57b81 came from the read of 0187fe65, owed since 12-03 12:28 PM, and voided visit 1
  (started 8:59 AM). The sky fix came from his look at 5:42 AM and voided visit 1. The smoke fix 7621b0cb came from the
  same look and voided visit 2 (started 3:10 PM). 5893d433 came from the read owed on 7621b0cb and voided the evening
  runs. The exit of the stage asks for the fix reads after the pass. The early look "moves no stage" by rule.

**A pass is a replay.** After a scene is green on a code state, a later run of it returns the same verdicts unless the
scene's own inputs changed, so a rerun after a void gives no information about the mod.
- Refuted by: a voided run whose rows differ from the rows of the clean run that replaced it.
- Reading: experiments "Void twins" and "Bit-identical readings" below. This is the top cause.

**The void fires on identity, not on readings.** The stage voids a row when a name of the build differs (a commit not on
origin, a list-mate's DLL, a process stamp, the text of a table entry), and for this mod the change relation sends back
13 or more of 17 checks for most real changes.
- Refuted by: a median far under 17 when the real commits are replayed through the real relation.
- Reading: experiment "Relation replay" below.

**The scenes are fitted to the build, and no row reads the picture.** When a scene and the mod disagree, the scene is
changed far more often than the mod, and a fault that a person sees in five minutes leaves every row green.
- Refuted by: a row that was red on a build with a fault that his look named; or more change in the mod than in the scenes.
- Reading (MEASURED): from live pass 1 to the end of 12-04 the scenes changed in 26 commits (1,215 lines added, 637
  removed) and the shipped code in 17 commits (639 added, 199 removed, of which 184 and 25 are test fixtures compiled
  into the mod). Both fixes from his look needed the green scene rewritten (c98c4c4f moved the smoke source of
  sc_red_sun; 56218593 moved the tar source of sc_whole_fire). The scene files hold 45 capture calls (`rd.shot`, "a
  picture for the fresh judge; never a row") and no row reads a capture. The first live look by a judge was sealed at 8:36 PM, after four
  full passes; before that, the look could not reach a game. Both live looks read REFUSE while the rows read 17 of 17.
  Experiment "Old readings through the new row" below.

**First contact happens under certificate rules.** The mod first met the game inside the stage's own machinery: when the
Offline build card read complete, the mod had no game-side code.
- Refuted by: game-side source at the card's commit.
- Reading (MEASURED): at 88a1be1b (12-02 6:34 PM) `Source/` held 8 kernel files and no `Game` folder. At the commit of
  the Blind challenge card (12-03 6:00 PM) `Source/Game` held 23 files. The first 73 live runs were single scenes run
  by the builder while it wrote that code.

## Part 4. Experiments

All four are offline. The scripts are in `experiments/`. Each one tried to refute a cause of Part 3.

**Void twins** (`exp_b_void_twins.py`; tries to refute "A pass is a replay"). Each voided run of 2026-12-04 is compared,
row by row, with the clean run that replaced it on the same shipped code. The rows are each run folder's `checks.json`.
- Live pass 7 (void: commits not on origin) against visit 1 pass B: 438 rows, 0 differ.
- Visit 1 pass A (void: a list-mate's DLL) against visit 1 pass B: 438 rows, 0 differ.
- Visit 2 dn_turn_north TUNED against its clean rerun: 85 rows, 0 differ. EXPLORED against its clean rerun: 86, 0 differ.
- Total: 1,047 voided rows, 0 verdicts changed (MEASURED). The cause is not refuted.
- Against the cause: one row changed between two runs on the same code with no void between them
  (`sc_breathing:warn_before_collapse_gas`, PASS at 10:04 AM, FAIL at 11:43 AM). The check was wrong, not the mod. So a
  rerun can show a weak check. It did so once in 876 rerun rows (MEASURED).

**Bit-identical readings** (`exp_d_determinism.py`; tries to refute "A pass is a replay" at the level of the numbers).
The kept readings of two passes are compared key by key.
- Same shipped code: live pass 7 against visit 1 pass A, 1,532 of 1,994 readings bit-identical (76.8%). Visit 1 pass A
  against pass B, 1,536 of 1,993 (77.1%).
- Across the ash and sky changes: visit 1 pass B against visit 2, 1,539 of 1,992 (77.3%) (MEASURED).
- The smoke probes north of the fire read 0.02580028958618641, 0.06526084989309311 and 0.009760230779647827 in six runs
  from 7:56 AM to 6:04 PM (MEASURED). The cause is not refuted. The changes between visit 1 and visit 2 moved the
  readings no more than a plain rerun does, and the stage still sent back 17 of 17 checks.
- Against the cause: about 23% of the readings differ between any two runs. The reader did not class them (pawn ids,
  pawn behaviour, tick offsets: GUESS 70%). A replay is exact for the fire and smoke fields, not for pawns.

**Relation replay** (`exp_a_relation_replay.py`; tries to refute "The void fires on identity"). Each real commit of
Ignition since the first live run goes through the real `rerun_relation.py`, with the present, narrowed test table on
both sides.
- 39 commits changed shipped code. Median checks touched: 17 of 17. 33 commits touch 13 or more. 5 touch 4 or fewer
  (MEASURED; `relation_replay_reading.json` holds an earlier run of the same replay).
- The smoke fix 7621b0cb touches 17 of 17. Its fresh reader's repair 5893d433 touches 15.
- The cause is not refuted for this mod. The narrowing of 2:01 PM works for a small change in one file (b7f57b81: 2
  checks) and does nothing for a change in the shared air and wind code, where the mod's real faults were.
- A second reading, not looked for: 25 commits changed only scenes, and the relation touches 0 checks for each. One of
  them (0cff8e86) changed the deciding function of sc_breathing itself. The relation reads "changed only in parts it
  does not reach". The reader did not find which other part of the stage sends that row back (GUESS 60% that the scene
  verdict ledger's checker hash does).

**Old readings through the new row** (`exp_c_replay_smoke.py`; tries to refute "no row reads the picture"). The kept
readings of the eight dn_turn_north runs made with the smoke fault go through the present `decide()` of sc_plumes,
sc_whole_fire and sc_ash.
- sc_plumes: 23 of 23 PASS in all eight. sc_ash: 38 of 38. sc_whole_fire: every old row PASS, except the one staging
  fault of 3:58 PM (MEASURED).
- The new row `plume_carries_P2`, added after the fix, reads UNMEASURED on all eight: the old runs never read the smoke
  over the fire, so the kept evidence cannot decide it. (`staged_sweep_started`, added at 5:42 PM, reads UNMEASURED on
  the six runs before it for the same reason.)
- The cause is not refuted. With the fault present the stage held no reading that could show it. The row that passed,
  `smoke_follows_P2`, compared 0.03 north with 0.0004 east. Both are close to no smoke.

## Part 5. The stage again, from zero

**Two uses of the game, never mixed.**

A *sitting* is for finding. It starts the day the mod first loads, as part of the build. The game may be dirty. No
hash, stamp or published commit is asked for, because nothing counts. The builder stages and debugs each scene there. A
fresh judge looks at the captures of each bar against the bar's sentence, in the same game. State probes find causes.
A sitting ends with fixes, and with one fingerprint for each scenario: a hash of its kept readings.

A *seal* is for the record: one pass of every scenario. It may start only when nothing that can change the mod is
open. Each mod fix has its fresh read. Each finding from a look is fixed or on the next version. Each scene has run
green since its last edit. His early look is taken, or its skip is recorded.

**What decides a bar.** The judge's sealed look at the picture decides the experience. The rows decide that the staged
opportunity was valid and that the behaviour holds. His walk decides last.

**What a change voids.** A change voids by readings, not by names. The relation picks the scenarios to run again, and
it may pick too many. Each rerun compares its fingerprint with the stored one. Equal: every earlier verdict and look
stands. Different: the rows are decided again offline from the new readings, and the judge looks only at the captures
that changed. A change that cannot reach the game (the text of a table entry, a commit replayed under a new hash, a
list-mate that no check reads) voids nothing. A process stamp voids a run only if the scene reads the stamped setting.

**When the game is used.** Sittings as needed. One seal for each version, about 60 scene minutes for Ignition. After
the seal, only fingerprint reruns of the scenarios that a late fix reaches.

**What this design loses.**

- The certificate that every row ran on the exact bytes that he walks. His walk alone sees a late cross-effect on a
  scenario that the relation did not pick.
- Exactness: a judge has variance and costs tokens; rows are free and repeat.
- The audit trail of sittings.
- A wait: the seal can stand behind a slow reader or look.

(Part 5 is about 390 words.)

## Part 6. What in the records contradicts this answer

- Live passes 1 to 3 found seven real faults of the mod by failed scenes. The scenes do find faults at first contact. A
  design with fewer scripted passes in the build would find them later, or not at all.
- The largest class of the day is "proved a bar", 43%. The day was not all waste.
- The full rerun of visit 2 found one thing that a narrow rerun would have missed. After b7f57b81 the relation names
  sc_ash and sc_settings only. The scene that broke was sc_whole_fire (its payload stood in the home area). All ran
  again, so it was seen. "Run fewer after a change" has a measured cost of one missed scene fault in this record.
- A rerun did show one weak check (sc_breathing). "A rerun gives no information" is false for the checks themselves. It
  holds for the mod.
- His look named a symptom, not a cause, and one reading of it was wrong. The look ran on RimWorld 1.7 at dawn. Visit 1
  put "no smoke" down to the red sky. The cause needed a sitting in the game on the evening of 12-04. "Five minutes
  found the fault" is true of the symptom only.
- The fingerprint in Part 5 needs readings that repeat. About 23% of the readings differ between two runs on the same
  code, and the reader did not show that a stable part can be cut out of them. A builder can also still fit a scene to
  the mod in a sitting, as now.
- The judge is not proven. Both live looks read REFUSE, one because "one frame cannot prove the walk bar". The design
  above rests on an instrument with two readings, and neither is a PASS.
- The two record voids guarded a real doubt. A row made on a commit that origin never held names a build that nobody
  can check out. The twins show no changed verdict, but two voids are a small sample.
- The pipeline did learn on the day. The evening pass after the smoke fix ran 5 scenarios in 36.3 scene minutes, not 10
  (MEASURED). A reader who expects convergence by repair has that reading on their side.
- The stage ran for the first time on a mod with 18 bars and one coupled simulation. A smaller mod can give a relation
  that separates its checks. One mod is one sample.
- The classes of Part 2 are one reader's judgment. Another reader can move runs between "proved" and "spent again".
  The count of minutes that found a fault of the mod stays 0 under any such move.
