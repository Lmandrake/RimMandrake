# Do UtilityCreatures' live scenes read the same at the fastest speed as at speed 1? 2026-12-15

Line `RIMMANDRAKE_COMPARE_UTILITYCREATURES_LIVE_SCENES_AT_SPEED_1`, seat BENCH, on the Conductor's night order of 11:14 PM PST
2026-12-14, with the cheap design of `whole_run_study_2026-12-15.md` (Part 1, "The cheapest design"). It replaces the
five-hour run `RIMMANDRAKE_COMPARE_LIVE_SCENES_AT_SPEED_1_AND_AT_THE` (5 runs a side per scene, no verdict).

Each number says MEASURED (read from a record named here) or GUESS. Times are PST. Nothing in this run changed a test or a verdict, and
`scene_speeds.json` was **not** written (step 5 asks for it only when every scene AGREES; one does not).

## The answer, per scene

"Fastest speed" is Ultrafast. "Scene seconds" is the wall time of the scene's own reading inside one visit (MEASURED, `wall_seconds` of
the visit record); the visit process adds about 45 s of load and null runs.

| scene | state | speed 1, scene seconds | fastest, scene seconds | what was compared |
|---|---|---|---|---|
| `settings_page` | **AGREES**: the fastest speed may decide its bars | 8.8 (1 visit) | 1.4 (1 visit) | 5 readings, all equal in verdict and in evidence; its one 500-tick run equal tick by tick |
| `command_yard` | **AGREES** (the differences are the scene's own spread) | 802 median (806, 797, 792, 812; 4 visits) | 249 median (249, 324, 240; 3 visits) | 39 readings: no verdict differs between speeds; evidence differs in detail |
| `whole_season` | **AGREES** (the differences are the scene's own spread) | 916 median (1,891, 676, 916; 3 visits) | 132 median (153, 92, 132; 3 visits) | 10 readings: PASS in all 6 visits |
| `left_to_nature` | **DIFFERS** (kept at speed 1 for lack of visits, see below) | 6,373 median (6,373, 6,352, 6,597; 3 visits) | 596 median (588, 596, 602; 3 visits) | 21 readings per visit: 3 differ in verdict between visits |

Ratio, median scene seconds: `settings_page` 6 x, `command_yard` 3.2 x, `whole_season` 6.9 x, `left_to_nature` 10.7 x.
Visits of `left_to_nature` all played the same 390,001 ticks in 79 runs; `whole_season` visits ended on different ticks (38,551 to 113,151 at
speed 1, 38,101 to 74,601 fastest), because the scene stops on its own state, so its seconds follow its ticks.

### `left_to_nature`: DIFFERS

The reading `feller_nature.fells_in_and_out_of_home` (bar `inv_cutter_own_behaviour`) read FAIL in **3 of 3** fastest-speed visits
("loose feller trace inside home: False, outside home: True") and in **1 of 3** speed-1 visits (extra 2; the pair visit and extra 1 read PASS). Two other readings of
bar `inv_digger_backfills` also failed at both speeds: `bare_never_raised` 1 of 3 at speed 1 and 1 of 3 fastest; `raise_with_spoil` 0 of 3 at
speed 1 and 1 of 3 fastest. Every other reading of the 21 read PASS in all six visits. The evidence under PASS differs a great deal between any two visits
(loose digger acts 21 at speed 1 against 11, 13 and 19 fastest; loose feller acts 22 against 19, 13 and 17; the digger's work share 0.051 against 0.034, 0.036 and 0.072),
and `left_to_nature_final.json` lists each.

- First reading that differs between the pair's two visits: the pair visit at speed 1 read `fells_in_and_out_of_home` PASS ("inside home: True, outside home: True"), the pair visit at the fastest speed read it FAIL ("inside home: False").
- First tick that differs: run 2, tick offset 63 of the run (loose feller `RM_UtilityFeller21615` stands on cell z 20 at speed 1 and z 21 at the fastest speed). Any two visits diverge in run 2 (see "The random state" below), so this tick names no cause.
- Speed or spread: **not separable with 3 visits a side.** Speed 1 fails this reading too (1 of 3), so the scene is flaky at speed 1. The fastest speed fails it
  more often (3 of 3) and fails one more reading (`raise_with_spoil`) that speed 1 never failed. Fisher's exact test on 3 of 3 against 1 of 3 gives
  p = 0.4 (two sided, computed by hand from the hypergeometric: 4 fails among 6 visits): the numbers cannot call it the speed, and they cannot clear it.
  The rule I took (below) keeps a scene at speed 1 when a reading fails in a larger share of the fastest-speed visits than of the speed-1 visits.
- The saving, were it declared: 5,777 s a visit (MEASURED medians, 6,373 against 596). This is the one scene where the saving is large and where the evidence leans against the speed. Nine visits a side (about 20 hours at speed 1 alone) would settle it; a cheaper way is to read what a loose feller does
  per tick at both speeds (the nature behaviour's trigger), which this run did not do.

### `command_yard`: AGREES (spread)

Raw pair: DIFFERS in the trace (run 2, tick offset 238: the loose feller `RM_UtilityFeller21514`'s job reads `Wait_Wander` at speed 1 and `Wait_MaintainPosture` fastest),
equal in the verdict of all 39 readings. Evidence text differs in two readings: where the pen's feller stood at the end (cell 62,29 against 63,28; nature acts 0 against 1), and the dig time of the
skill-20 colonist (7,500 ticks at speed 1, 7,250 fastest; ratio 0.267 against 0.276).

Control, same speed twice with the same random states written back (MEASURED, `command_yard_ctl_Normal.out`): the second speed-1 visit diverges from the first at **the same place** (run 2, tick offset 238, same pawn,
same job), so the trace difference is the scene's own spread, not the speed. Seven visits in all (4 at speed 1, 3 fastest): every reading's verdict equal, except one FAIL at **speed 1**
(`inv_exceptional_at_task.fell_half`, extra 2: the animal's cut ended `TreesReserved`; the fastest speed read PASS 3 of 3). The dig time of the colonist reads 7,250 to 7,500 ticks at speed 1 and 7,000 to 7,250 fastest, quantised by the scene's 250-tick chunk; 3 visits a side cannot tell a shift of one chunk from spread.

### `whole_season`: AGREES (spread)

Raw pair: DIFFERS in the trace (run 2, tick offset 435: a pawn's cell x 70 at speed 1 and 69 fastest). All 10 readings read PASS in all 6 visits. Of the 15 pairs of the 6 traced visits, 6 same-speed pairs and 9 cross-speed pairs
all diverge in run 2 (offsets 251 to 435), so the first divergence is the scene's own spread. The evidence that differs between visits (`natures_before_load`, `natures_after_load`: the numbers of nature acts, and the
rest-state reason `Hunger` against `OtherJob`) differs as much between two visits of one speed as between speeds.

### `settings_page`: AGREES

One visit a side, 500 ticks, the one recorded run equal tick by tick on the random state written back. It reads settings and defaults only; the speed cannot act on it. One visit a side is thin, and a thin look is enough for a scene whose
five readings are values of a settings type, not clocks.

## How it was looked at

- **Start.** The range of UtilityCreatures on Steve2, made fresh by `range_live.py rehearse` (no standing record of the standing save existed on Steve2; the
  copied save was overwritten by the rehearsal), COMPLETE, all four scenes read at speed 1 (MEASURED: `command_yard` 822 s, `left_to_nature` 5,275 s, `whole_season` 745 s, `settings_page` 9.6 s). Each later visit loads that saved start and reads one scene by itself:
  `range_live.py visit UtilityCreatures --scene S --speed <Normal|Ultrafast> --pair [--pair-rands F]`.
- **Recorded.** `--pair` (new) records every cast pawn's cell (x, z) and job on each tick it changes, in every `s.run` of the scene, and keeps each run's trace path and its random state at the start.
  `scene_speed_pair.py` compares two visits run by run (`scene_compare.compare`, the tick-by-tick reader of `scene.py compare`) and reading by reading (the verdict and the evidence text of every selector of every bar).
- **The random state: pinned, and it did not hold.** The fast visit was given the speed-1 visit's random state at the start of each run (`s.run(rand=...)`; the game wrote it back: `written_back` = every run).
  Two visits of one speed with the same states still diverged in run 2 in every scene that has a cast (command_yard control, whole_season 6 of 6 same-speed pairs, left_to_nature 6 of 6). So the scene's own spread is not the random
  state alone (an idle job, a wander step: something the state does not fix: UNMEASURED which), and **the pair design cannot hand out an EQUAL verdict for these scenes**; the control (same speed twice) is what tells speed from spread.
  The runs also stop being the same runs: the plan (start tick and tick count of each run) of two visits of command_yard differs from run 30 on and of whole_season from run 9 on, so the written-back state belongs to a different tick after that.
- **Spread.** Each scene whose pair differed was visited twice more at each speed with the same random states (3 a side; `command_yard` 4 at speed 1, with the control). `scene_speed.decide` reads the claims' verdicts across the visits; `matrix` compares every two visits.
- **The rule that decides AGREES or DIFFERS** (`scene_speed_pair.final_verdict`), written down before the last scene was read and tightened after it: a scene AGREES when (a) no reading differs by speed (a reading that one speed reads both ways is not a difference of speed),
  (b) no reading fails in a larger share of the fastest-speed visits than of the speed-1 visits, and (c) two visits of one speed diverge no later than the two speeds do. Part (b) was added after `left_to_nature`'s
  visits were in: without it `left_to_nature` would read AGREES (its readings fail at speed 1 as well), and I judged a reading that fails 3 of 3 against 1 of 3 too different to hand to the fastest speed. A person may overrule it with more visits.
- **Wall.** Per speed, per scene, the scene seconds are in the table above; the visit process adds 41 to 63 s of load, null runs and clean-up (MEASURED, process seconds minus scene seconds of the pair visits), except the first fastest visit of `left_to_nature`, which took 1,224 s of process against 632 and 650 s for the next two (UNMEASURED why).

## What it cost, against the five-hour run

| | this run | the five-hour run |
|---|---|---|
| waiting for a free game | 3 h 05 min (23:54 to 02:59) | none recorded |
| the standing save on Steve2 (one rehearsal at speed 1) | 1 h 55 min, 03:46 to 05:41 | 5 h, no verdict, 35% in rehearsals that failed |
| the scene visits | about 8 h 40 min (GUESS, summed from the visit times) over 21 visits; `left_to_nature` alone 22,118 s (6.1 h, MEASURED in `visits.log`) | 40 visits planned |
| total, from launch to the last visit | about 15 h 30 min (23:54 to 15:20), 12 h 20 min with a game held | 5 h, stopped |

This run's wall is **longer** than the five hours: the cheap design cut the visits per scene from 10 to 6 or fewer, but `left_to_nature` at speed 1 is 110 minutes a visit on main (the old run's number: 88 min inside a rehearsal), three of those were needed, and the
wait for a game and the first rehearsal on a game with no standing save cost 5 hours that the old run did not pay on ArchSmall. About 1.5 hours went to my own faults (below; GUESS). With the standing save present on the game and the three decided scenes declared, one pass would take: `left_to_nature` at speed 1 (110 min) + the three others at the fastest speed (about 9 min with their loads).

## What this run did not see

- It did not see **why** two visits of one speed diverge in run 2 with the same written-back random state (an unpinned source in the game's idle jobs and wander; not looked for). A cause would make the pair design able to say EQUAL.
- It did not see whether `left_to_nature`'s extra fells and fewer backfills at the fastest speed are the speed. Three visits a side cannot tell (p about 0.4); it kept speed 1.
- `command_yard`'s and `whole_season`'s AGREES rest on 3 to 4 visits a side and on every reading's verdict equal, not on equal traces. A rare reading (one that FAILs 1 in 20) would not show.
- Only the quantised readings that the scene prints were compared. Readings the scene does not take (a sprite, a sound) are unchanged by this look.
- The save was not run at speed Fast or Superfast; only Ultrafast.
- No other mod, no other game map. One game (Steve2), one mod list (UtilityCreatures' small list).
- `scene_runs.jsonl` was not written (it records the speed arm of a judged run; nothing declared a speed).

## What to do with it

- **Declare** `settings_page`, `command_yard` and `whole_season` at Ultrafast: the saving is about **1,340 s a visit** (MEASURED medians: 802 + 916 + 8.8 against 249 + 132 + 1.4 seconds of scene time), the library already reads the declaration
  (`scene_speed.declared_speeds` over `scene_speeds.json`: a scene's row with verdict AGREE and no `set_aside` plays at its speed; the row's key is provenance only).
- **Declared 3:51 PM PST 2026-12-15** (line `RIMMANDRAKE_UTILITYCREATURES_SCENE_SPEED_PAIR_PY_RECORD_TAKES`, the Conductor's decision): `settings_page`, `command_yard` and `whole_season` play at Ultrafast and `left_to_nature` at speed 1, by `python3 src/RimMandrake/Utils/scene_speed_pair.py record UtilityCreatures --scene settings_page --scene command_yard --scene whole_season`. The new `command_yard` row replaces the 5-run ArchSmall row of 2026-12-14, which also read AGREE. Each row keeps the readings of every visit, and `scene_speed.after_visit` sets a row aside when a later fast visit reads a bar otherwise than speed 1 read it.
- Keep `left_to_nature` at speed 1 until a look at its nature behaviour's trigger, or nine visits a side, says what the speed does to a loose feller's `fells_in_and_out_of_home`.
- `left_to_nature` is also flaky at speed 1 (`fells_in_and_out_of_home` 1 of 3, `bare_never_raised` 1 of 3): a defect of the scene, for the owner of UtilityCreatures' bars.

## Faults of this run and what was done

- `range_live.py visit --pair` without `--pair-rands` read a file named None and made the speed-1 visit UNRUN. Fixed (`read_pair_rands`, with a test); the shipped command passes an empty list for the speed-1 visit.
  The fix was held back until the last visit, because `range_live.py` is inside the range's fingerprint: an edit between rehearsal and visit makes every visit refuse as stale.
- Three times a `pkill -f` / `pgrep -f` matched this run's own shell (known trap, `infrastructure/state/facts/tool_traps.md`), and once a wait loop on `game_lock.py wait` never ended because that process stays alive as the holder after it claims: 44 minutes of a claimed game idle.
- A `nohup` rehearsal started in one tool call outlived it; a second start was refused by the open session (as designed) and truncated the first one's output file; the record the rehearsal wrote is the one read.
- A visit killed by hand left a calm profile armed by its dead driver; `scene.py end-session` does not release it. Released with `jawa/calm_profile action=leave driver=<dead id>`. (Gap for the scene library: `end-session` should leave the calm profile of the driver it ends.)
- A background task is stopped at 2 hours; a visit of `left_to_nature` took 110 minutes. One visit a task.

## Files

- `src/RimMandrake/Utils/scene_speed_pair.py`, `selftest_scene_speed_pair.py` (new), `range_live.py` (`--pair`, `--pair-rands`, `pair_probes`, `open_rand`, `read_pair_rands`), `scene_range.py` (the visit's run rows carry the trace path and the random states).
- Records (on SteveDesktop, `D:\ClaudeWork\rimmandrake\scratch\scene_speed2\`, not in git): `<scene>_pair.json`, `<scene>_final.json`, the visit outputs `<scene>_<pair|ctl|extraN>_<speed>.out`, `visits.log`.
