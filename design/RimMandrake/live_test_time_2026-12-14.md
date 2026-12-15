# Where a live visit's wall time goes, and what was cut, 2026-12-14

Line `RIMMANDRAKE_MEASURE_WHERE_LIVE_TEST_TIME_GOES_AND_CUT_THE`, seat BENCH. The user, 2026-12-14: "We need to
reduce the time of live game testing, and that will naturally open up more game availability for testing." and
"IF it finds out what's wrong, fix it, don't ticket it, unless it's a big change with unknown portions that need
measuring."

Status: complete. Each number says MEASURED, ESTIMATE or `unknown`. Times are PST.

## What to know first

- **The largest share of a live run's wall is the game's own clock, and in the scene library it runs at speed 1.** In
  the hours that the per-call bridge logs still hold, 59% of the scene library's wall (6,350 of 10,708 s, both
  machines) was `jawa/run_until` playing the game while the driver polled (MEASURED). Every scene-library row of the
  week reads arm `reference`, which is PLAY at speed Normal: ExplosiveKnockback 116 of 116, FlowWorks 27 of 27,
  Ignition 38 of 40 (MEASURED, `scene_runs.jsonl`). The one comparison on record measured 47 ticks/s at speed 1 and 506
  at Ultrafast on the same scene (`design/specs/2026-11-23-bridge-v2/experiments/play_vs_step_result.md`). A faster
  speed counts for no bar until a comparison says it agrees, so this cut is a measurement first (section 3, M1).
- **Where 25% of the week's live run-hours went inside the game could not be read**: 82 of 328 hours were live
  commands whose transcript holds no `[bridge split]` line. That record gap is now closed: each bridge client process
  writes its split to `<data root>/scratch/bridge_split.jsonl` (section 2, the one change made).
- **Waits for a game are 8% (27 hours), 21 of them in WreckedMachines' port.** A separate run owns `game_lock.py`
  wait and claim-any.
- Most of the mods are on the user's hold today; no fix was made in a held mod's folder. Two known fixes there wait for
  the hold to lift (section 3, M2 and M3).

## 1. Where the wall time goes, per mod (MEASURED)

**Source.** The 165 transcripts of the live-testing runs of the 7 days to 2026-12-14 4 PM (176 runs of the waste scan,
`design/RimMandrake/waste_scan_2026-12-14.md`; 11 runs resumed a transcript another run had started, and a transcript
is read once). The list is `live_test_time_2026-12-14/runs.json`; the script is
`live_test_time_2026-12-14/time_split.py`; its output is `live_test_time_2026-12-14/split_out.json`.

**Method.** A run's timeline is cut at each transcript line. A slice in which a tool call is open goes to that call's
bucket, by its command (`time_split.py` KINDS). A slice with no open call is the agent's own thinking. A gap of more
than 15 minutes with no open call is a session that ended and was resumed later: it is shown on the last line and is
not in the hours. A live command whose output shows `[bridge split]` lines is split by them; with no such line it is
`live, no split printed`. A call of 30 s or more that names a held game is a wait for a game.

**Shares of each mod's run-hours.**

| bucket | DirectSun | ExplosiveKnockback | FlowWorks | GimmeSomeSlack | Graffiti | Ignition | LeaningScrub | Pyrelands | UtilityCreatures | WreckedMachines | **all** |
|---|---|---|---|---|---|---|---|---|---|---|---|
| runs | 14 | 18 | 28 | 11 | 2 | 23 | 10 | 21 | 14 | 24 | 165 |
| run-hours | 61.1 | 29.5 | 51.8 | 20.2 | 0.5 | 33.2 | 12.1 | 43.1 | 18.3 | 58.4 | 328.2 |
| wait for a game | 1% | 8% | <1% | 1% | 0 | 2% | <1% | 1% | 2% | 40% | 8% |
| game start, load and stop | 1% | 5% | 3% | 4% | 1% | 3% | 1% | 3% | 8% | 1% | 3% |
| mod-list swap | <1% | <1% | <1% | 1% | <1% | <1% | <1% | 1% | <1% | <1% | <1% |
| deploy | 3% | 6% | 1% | 3% | 2% | 4% | 3% | 5% | 2% | <1% | 3% |
| build (C#) | <1% | 1% | 1% | <1% | 0 | 1% | <1% | <1% | 1% | <1% | <1% |
| offline gate before the game (inside a proof) | 0 | 0 | 0 | 2% | 0 | 0 | 0 | 0 | 0 | 0 | <1% |
| staging, clock advance, bridge reads, loads, outside calls (split lines seen) | 1% | 1% | <1% | 1% | 0 | <1% | <1% | <1% | 2% | 2% | 1% |
| live, no split printed | 52% | 18% | 9% | 16% | 3% | 11% | 51% | 40% | 20% | 10% | 25% |
| judge looks | <1% | <1% | 16% | 15% | <1% | 9% | <1% | <1% | 3% | 4% | 5% |
| landing (publish, sync): waits for a landing | 4% | 8% | 7% | 9% | 14% | 14% | 4% | 7% | 7% | 6% | 7% |
| fresh reads | 3% | 3% | 4% | 2% | 0 | 6% | 4% | 4% | 4% | 6% | 4% |
| selftests and offline checks | 6% | 12% | 10% | 4% | <1% | 6% | 7% | 14% | 5% | 3% | 8% |
| records (rimflow, ledger, results) | 1% | 3% | 19% | 8% | 30% | 7% | 7% | 4% | 13% | 11% | 8% |
| reading and editing files | 6% | 3% | 6% | 2% | 5% | 7% | 3% | 2% | 1% | 1% | 4% |
| other commands | 10% | 6% | 9% | 15% | <1% | 16% | 5% | 7% | 12% | 6% | 9% |
| subagents | <1% | 7% | <1% | 0 | 0 | <1% | <1% | 0 | 0 | <1% | 1% |
| the agent's own thinking | 11% | 18% | 14% | 17% | 45% | 12% | 14% | 12% | 20% | 10% | 13% |
| idle within a run | `unknown`: no slice longer than 15 minutes with no open call lies inside a run; shorter ones are in thinking |||||||||||
| between runs (session resumed later; not in the hours), hours | 31.3 | 3.3 | 58.0 | 79.8 | 0.0 | 0.0 | 0.0 | 1.1 | 0.0 | 0.3 | 173.8 |

What the buckets hold that their names do not say (MEASURED, `lt_probe` reads of the same transcripts):

- **Records** are mostly poll loops for a game wrapped in a `game_lock.py` or `cli.py` command (FlowWorks 2.0 h in 28
  calls, WreckedMachines 3.0 h) and FlowWorks' mutation census (2.8 h). So the waits for a game are a lower bound.
  `./pipe why` (0.65 s), `game_lock.py query` (0.08 s) and `modledger.py packet` (0.11 s) are fast today.
- **Other commands** are mostly ad-hoc driver scripts that drive the game under a name the classifier does not know
  (`visit.sh`, `runner.sh`, `ds_pass.sh`, `tail --pid` waits on them: about 9 h, ESTIMATE from the largest entries), and judge retry loops that wait for
  the machine's load line (`look_retry.sh`, `judge_when_calm.sh`: 1.9 h).
- **Selftests and offline checks** include `report_cards.py` calls of up to 11 minutes in ExplosiveKnockback (2.3 h in
  12 calls). `report_cards.py live-gate` reads in 4.3 s (UtilityCreatures) and 2.0 s (ExplosiveKnockback) today
  (MEASURED), so it is not a cost now.

**Inside a live call (MEASURED, a short window only).** The per-call bridge log (`bridge_calls.jsonl`, a `start` and an
`end` row with `ms` per call) is bounded at 20 MB, so it holds only 6.4 hours on Archmagi (12-14 10:49 AM to 5:10 PM)
and 1.2 hours on SteveDesktop (4:01 PM to 5:12 PM). `live_test_time_2026-12-14/call_split.py` splits each client
process's wall by it:

| machine | processes | wall s | load | clock advance (`safe_advance`, step) | reads | other bridge calls | outside any bridge call |
|---|---|---|---|---|---|---|---|
| Archmagi | 71 | 6,217 | 1% | 4% | 5% | 11% | 80% |
| SteveDesktop | 77 | 9,460 | 1% | 5% | 7% | 7% | 80% |

The 80% "outside" is not idle. `scene_world.py` is the scene library's relay (a `python.exe` child of `scene.py`); it is
10,302 s of the 15,677 s. In it, `jawa/run_until` starts a run of the game's own clock and the driver asks its status
every 0.3 s (`scene.py` `POLL_S`); the clock runs between those calls, so the split counts it as "outside". The spans from
a run's start to its end are 1,509 of 3,945 s on Archmagi and 4,841 of 6,763 s on SteveDesktop: **59% of the scene
library's wall is the game playing at speed 1.** The rest of Archmagi's "outside" is one process: DirectSun's range
rehearsal 13b (10:49 to 11:51 AM, 22,251 calls), which spent 1,845 s in 1,580 gaps of 1.17 s each between a
`jawa/map_info` reply and the next `jawa/static_call`: the driver's own Python between two scene steps (M3).

**Inside a live call, from today's sittings (MEASURED, quoted).**

| sitting | wall | split |
|---|---|---|
| UtilityCreatures control rerun, 4 scenes (`control_rerun_utilitycreatures_2026-12-14.md`) | 454 s | clock advance 60%, outside calls 21%, load 10%, other 8%, reads 1%; setup before the first scene 3.7 min (deploy 114.5 s) |
| GimmeSomeSlack sitting (`gss_scene_sitting_2026-12-14.md`) | 3,152 s | the refused offline gate 19% (583 s), proof runs 23%, 27 scene runs 22%, between commands 15%, tier swaps and launches 10%, deploy 6% |

**Not measured.** The split of the 82 hours of `live, no split printed` by mod: `unknown` (no record held it; section 2
closes this). The tokens per bucket: `unknown` (wall time only). Codex and Gemini runs: not in the transcripts read.

## 2. The five largest shares, and what was cut

| share of 328 run-hours | what it is | what can be cut with no loss of what the test decides | done in this run |
|---|---|---|---|
| live calls, 27% (88 h) | the game and its driver | in the scene library, the clock at speed 1 (59% of its wall); DirectSun's 1.17 s per step; GimmeSomeSlack's offline gate while a game is held | the split record (below); the speed cut is M1 (a measurement first); M2 and M3 wait for the user's hold to lift |
| the agent's own thinking, 13% (43 h) | the model's turns | less re-reading by continuation runs (waste scan finding 3); nothing in the live harness | nothing: no change to the harness cuts it |
| waits for a game, 8% (27 h, a lower bound) | polls for a held game | a wait verb with a first-come queue | owned by the run on `game_lock.py` wait and claim-any (brief: do not edit) |
| other commands, 9% (30 h) | ad-hoc drivers (live in disguise) and judge retry loops for machine load | the judge loop's start checks | owned by the run on the judge loop's start checks |
| selftests, offline checks and records, 16% (53 h) | checks before and around a visit; poll loops | `report_cards.py` is fast today (2 to 4 s); the poll loops are game waits | nothing owed: measured fast |

**The one change made: the bridge split record** (`design/specs/2026-12-14-bridge-split-record/boundary.md`). Each
bridge client process now appends one row of its split (load, clock advance, reads, other, outside, the costliest
tools, the script and its arguments, the game and the run unit) to `<data root>/scratch/bridge_split.jsonl` at its exit,
bounded by one rotation at 20 MB. `call_split.py` reads that file. Seconds saved per visit: 0 (it is an instrument); it
turns the 25% `unknown` of this page into a measurement from today on. Tested offline (`selftest_bridge_split_record.py`: 6 tests, red on the old client, 6 planted faults each
caught) and on Archmagi's `python.exe` (a row written to `D:\ClaudeWork\rimmandrake\scratch\bridge_split.jsonl`, then
removed).

**Examined and cleared (MEASURED):**

- A clock advance that runs to its guard: UtilityCreatures' `sc_left_to_nature` already stops when every awaited act is
  seen after its two-day window (`validation.py` line 1238). Its 360,000 ticks on 12-14 were a random draw that never
  felled a home tree, not a guard that ignores the event.
- A deploy that nothing needed: `maturation.py game-repair` deploys nothing when the game copy is current. A deploy plan
  reads in 30.8 s (UtilityCreatures with FlowWorks) and 71.4 s (GimmeSomeSlack with the composed biomes) from a slim
  clone, and 36.7 s and 91.3 s from a full one: the slim clone's widening is not the cost. A repair that copies runs
  the plan, the copy and the plan again (114.5 s and 175.4 s in today's sittings).
- `report_cards.py live-gate`: 4.3 s and 2.0 s.

## 3. Not built: changes that need a measurement first

**M1. Play the scene library's clock faster than speed 1.** Expected saving: up to about 90% of the run spans, which
are 59% of the scene library's wall (47 against 506 ticks/s). Why not built: a run at a speed other than Normal counts
for no bar until its scene's traces were compared with speed 1 and agreed at the level of play
(`design/specs/2026-11-23-bridge-v2/05_build_design.md` Decision 2), and the comparison key changes with every change of
a mod the scene touches, so a comparison per key saves nothing. What must be measured first: for each scene of two or
three mods, `scene.py compare` at speed 1 and Ultrafast, five runs each, and whether the claims' outcomes agree. Today
only one scene is compared (pawn positions; no claim outcome), and speed 1 does not agree with itself there. If the
outcomes agree, the decision is the Conductor's: Ultrafast as the arm that counts, with a scene that reads a per-frame
value declaring speed 1. Unmeasured parts: how many bars read a per-frame value; the comparison's cost per scene.

**M2. GimmeSomeSlack's offline gate inside a held game (mod on the user's hold).** Measured: 605, 1,050, about 660,
940 and 582 s per proof route with the game held and idle (waste scan); on 12-14 it refused after 582.4 s on a check that
decides in 0.3 s. The fix is known: (a) `src/RimMandrake/GimmeSomeSlack/validation.py` line 595 pins the text
`... LayFootDrop(foot, from, d.thingIDNumber, walk);`, which `ad9edb1960` changed to `..., walk, exitDir);`, so
`O7_gpt_read_fixes` reads red on every route; (b) `northstar/proof_all.py --live` runs the gate after the game is up:
keep the gate's result for the commit (HEAD, clean tree) and reuse it, so a driver runs `proof_all.py --offline-gate`
before it takes the game and a second proof run on the same commit runs no gate. Saving: 582 to 1,050 s of held game
per proof route. Waits for: the user's hold on GimmeSomeSlack.

**M3. DirectSun's 1.17 s between scene steps (mod on the user's hold).** 1,845 s of a 3,736 s rehearsal (49%) were
gaps between a `jawa/map_info` reply and the next step. The cause is not known: a profile of one rehearsal step
(`python3 -m cProfile` on the driver) names it. Waits for: the user's hold on DirectSun.

**M4. Scenes on two free games at once, and no reload between scenes of one saved map.** Owned by the runs on standing
saved maps (`scene_range.py`, `range_live.py`, `range_saves.py`); unmeasured here.

## Files

- `live_test_time_2026-12-14/time_split.py`: the per-mod split of the transcripts (section 1).
- `live_test_time_2026-12-14/call_split.py`: the split inside live processes, from the per-call log or the split record.
- `live_test_time_2026-12-14/runs.json`: the 176 runs read (mod, unit, host, transcript path); `split_out.json`: the
  output behind the table.
