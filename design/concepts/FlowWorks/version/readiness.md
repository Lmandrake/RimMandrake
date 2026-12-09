# FlowWorks 0.2.0 pipeline readiness

Read 2026-12-09 between 12:58 PM and 2:45 PM PST against origin/main `bdc6c07ed5` to `a09b7f28fb`, by the BENCH helper
of item `RIMMANDRAKE_REREAD_READINESS_LISTS_BEFORE_GAME_CONTENT_REOPENS` (Opus session on SteveDesktop, in a full clone
with media; the readings spend no model tokens; no build, no deploy, no game). It replaces the reading of 2026-12-08
3:05 PM PST (git holds it). FlowWorks is on the road back to the Offline build (Stage 3, since 2026-12-07 9:02 AM PST)
after in-game visit 1. It is OFF by pipe (act `ct_000782`, "Game content work is paused in full").

## Verdict

**READY** (2026-12-09 2:45 PM PST) for the pipeline: no row reads BLOCKS and every component was looked at. The
certificate was bookkeeping only (56 of 78 bars refused on stale stamps), and the zero-token rerun cleared it: the
Conductor's `bab3e9c263` (1:07 PM PST, 121 tests) and this run's own rerun (121 tests, 4958 s on SteveDesktop) both
read **OK** (78 bars). The three judge briefs that read "a calibration is due" yesterday read CALIBRATED with none due.
The pipeline defect that let the stamps go stale while the mod was off is fixed in the landing of this list.

The road back no longer waits on a decision: `road_back_items` passes (the moat walker item was superseded on his card
answer of 2026-12-09 by `RIMMANDRAKE_TOLERATE_FILM_DEBIT_IN_SWIM_DEPTH_MOAT_PASSABLE`, a mod fix). The mod's next step
is mod work, not a pipeline fault: `mod_built` reads NOT BUILT because `version/build_state.md` (last changed in
`622530b98f`) is older than the mod's own source change `4f448bc657`. Its path to pass: a run that did not write that
code reads the change against the rows and brings `build_state.md` up to date. Before the next live pass, the four
steps also need the live plan page (`version/live_plan.md` is absent; `live-gate` names it).

The smallest act left is the Conductor's or his: lift the game content pause on his word (`./pipe on FlowWorks --why
"<reason>"`). Then the tick's Stage 3 run takes the census and the mod fix.

## Why this reading differs from the READY of 2026-12-08

| What read not green | Its input that changed | Commit | Class |
| --- | --- | --- | --- |
| 56 of 78 bars refused, `ran_on_this_build` | `src/RimMandrake/FlowWorks/Source/SelfTest/WallClimbChecks.cs` and the FlowWorks patch of Climbing Gear | `ed17f7e3ed` (7:08 AM PST, `RIMMANDRAKE_FIX_CLIMBING_GEAR_FINDMOD_NAME_NOT_PACKAGEID`) | BOOKKEEPING: rerun green (`bab3e9c263`) |
| Nothing restamped them in the six hours the mod was OFF | `maturation_dispatch._tick`: the pause gate withheld the zero-token restamp, because `pipeline_pause.state` reads `pipe off <Mod>` as the mod's pause (dry tick: "it would have launched: its certificate rerun"); the restamp's selftest stubbed the pause | `39a3e04ae9` (2026-12-08) | PIPELINE DEFECT, fixed in this list's landing (selftest red before: 3 FAIL, `dec='pipeline_paused'`; green after). Not on the route after `pipe on`. |
| Road back refused on the moat item (yesterday) | his card answer of 2026-12-09 (moat item superseded) | ledger | CLEARED: `road_back_items` passes |
| Judge briefs "a calibration is due" (yesterday) | recalibrated | `04b2ebb692`, `e4a89e7b71`, `6ad77857e5` | CLEARED |

## Readings in path order

| Component | Evidence in this pass | Reading |
| --- | --- | --- |
| Owner hold, pipe, pause | OFF by pipe, act `ct_000782`, his pause; `pipeline_pause.state` reads the same switch as PIPELINE PAUSED. No owner hold. | Not a ticket: his pause. |
| Offline certificate | Start: REFUSED 56 of 78. After `--run`: OK (78 bars; 96 decider rows grandfathered for red proof). Read again on the tip: OK. | Looked. Green. |
| Road back | `maturation.py next`: `road_back_items` passes. | Looked. |
| Offline build card, `mod_built` | Card open; NOT BUILT, 1 fault (above). | Looked. Mod work: the census run is the next act. |
| Live plan | `live-gate`: "there is no live plan: design/concepts/FlowWorks/version/live_plan.md is absent". | Looked. Mod work on the route, before the next live pass. |
| Blind challenge, in-game acceptance cards | Both complete. | Looked. |
| Dispatch tick | Its reading lives on Archmagi; from SteveDesktop `reading.json` is absent and ssh to Archmagi is refused (publickey). Alive by the ledger (DISPATCHER notes and calibration commits today up to 12:42 PM PST). Dry tick here: FlowWorks held, no launch. | Looked through the ledger and a dry tick. |
| Judge calibration | all eight briefs CALIBRATED, none due. | Looked. Green. |
| Hose replay harness | `Source/Replay/Replay.Sources.props` still lacks `Hose/ReelCoverGrid.cs` (last edited `9cefe38848`, 2026-11-05), so `Utils/selftest_hose_replay.py` still fails to compile (yesterday's reading; not rebuilt today: no build in this run). No bar decider reads it. | REAL DEFECT, RARE (`polish.md` line 277). |
| Games and list | `game_lock.py query all`: Steve1, Steve2 FREE; the SteveDesktop lane was proven again at 7:06 AM PST today (canary job DONE). | NOT ON PATH for Stage 3. |
| Walk brief and his walk | No completion. | NOT ON PATH now. |

Open items read (28 name or title matches that are not built or validated): design and next-version items (dig
interface, waves, fountain art, thin film, placeholder arts, four unwatched laws), the moat fix above
(`RIMMANDRAKE_TOLERATE_FILM_DEBIT_IN_SWIM_DEPTH_MOAT_PASSABLE`, mod work on the route), harness items
(`RIMMANDRAKE_REPAIR_FLOWWORKS_HARNESS_SEVEN_RED_OR_BLIND_ROWS`, `RIMMANDRAKE_RESTORE_FLOWWORKS_PIT_PROOF_SETTINGS_FOUR_NEW_LEAKS`,
`RIMMANDRAKE_PROVE_FLOWWORKS_NINE_LIVE_ROWS_OWED_ONE_VISIT`: RARE, the visit's repairs), the perf item
`EXCAVATION_COMPONENT_DIAGNOSE_TICK_SPIKES` and other mods' items. None is a pipeline fault that BLOCKS this route.
Pipeline items read for every mod: `RIMMANDRAKE_FIND_SIX_RUNS_SHARED_ONE_PYRELANDS_CLONE` RARE (one sighting,
2026-11-21); `RIMMANDRAKE_FIX_ROUTER_REFUSES_ORDERED_READ_ON_OFF_MOD` NOT ON PATH after `pipe on`;
`STEVE_LANE_UNSTICK_STALLED_UNOWNED_STALEHEARTBEAT_CDHWKZ_R3` (a false lane alarm, fixed at `301936da72` and
`3ab4dcb73a`, fresh reads owed) RARE.
