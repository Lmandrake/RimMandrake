# ExplosiveKnockback 0.3.0 pipeline readiness

Read 2026-12-09 between 12:58 PM and 2:45 PM PST against origin/main `bdc6c07ed5` to `a09b7f28fb`, by the BENCH helper
of item `RIMMANDRAKE_REREAD_READINESS_LISTS_BEFORE_GAME_CONTENT_REOPENS` (Opus session on SteveDesktop, in a full clone
with media; the readings spend no model tokens; no build, no deploy, no game). This is the first readiness list of
ExplosiveKnockback 0.3.0. The route is from where the mod stands (0.3.0, Blind challenge, Stages 4 and 5, since
2026-12-06 5:56 AM PST; OFF by pipe, act `ct_000784`, "Game content work is paused in full") through blind cycle 1, the
live plan, in-game acceptance, the walk brief and his walk.

## Verdict

**READY** (2026-12-09 2:45 PM PST). No row reads BLOCKS and every component was looked at. Nothing read red: the
certificate reads **OK** (57 bars, 6 of them on grandfathered red proofs) with no rerun, the Offline build card is
complete and nothing since touches what its exit reads, and `mod_built` reads BUILT.

The smallest act left is the Conductor's or his: lift the game content pause on his word (`./pipe on ExplosiveKnockback
--why "<reason>"`; the same switch is the mod's pipeline pause). Then the tick launches blind cycle 1
(`maturation.py next ExplosiveKnockback`: "blind cycle 1 ... or the Dispatch step").

## What was found on the way

| Finding | Evidence | Commit | Class |
| --- | --- | --- | --- |
| The tick's zero-token restamp of a parked mod never ran (found on Ignition, WreckedMachines, FlowWorks and Pyrelands today) | `maturation_dispatch._tick`: the pause gate withheld it, because `pipeline_pause.state` reads `pipe off <Mod>` as the mod's pause | `39a3e04ae9` (2026-12-08) | PIPELINE DEFECT, fixed in this list's landing. Not on this route: ExplosiveKnockback's stamps are green. |
| Judge briefs "a calibration is due" (the 2026-12-08 lists of four other mods) | recalibrated by the dispatch | `04b2ebb692`, `e4a89e7b71`, `6ad77857e5` (12:12 to 12:21 PM PST) | CLEARED: all eight briefs CALIBRATED, none due |

## Readings in path order

| Component | Evidence in this pass | Reading |
| --- | --- | --- |
| Owner hold, pipe, pause | `./pipe why`: OFF by pipe, act `ct_000784` (2026-12-07 9:40 AM PST), his pause "ends on his word"; `pipeline_pause.state` reads the same switch as PIPELINE PAUSED. No owner hold. In `mod_pipeline.advancing`. | Not a ticket: his pause. |
| Offline certificate | OK: "57 bars' offline deciders registered, run on this build, green and seen red (6 grandfathered)"; red proof grandfathered on 12 decider rows. Same at the start and on the tip. | Looked. Green. |
| Offline build card, `mod_built` | Complete, "completed by program on c5fc72ff048b; nothing since touches what its exit reads". `mod_built`: BUILT at `a09b7f28fb` (78 built, 2 partial, 4 UNREAD). | Looked. Green. |
| Game-side census | None recorded (`mutation_census.py run ExplosiveKnockback --write` lists; it refuses nothing). | Looked. NOT ON PATH as a gate. |
| Dispatch tick | Its reading lives on Archmagi; from SteveDesktop `reading.json` is absent and ssh to Archmagi is refused (publickey). Alive by the ledger (DISPATCHER notes and calibration commits today up to 12:42 PM PST). Its config read through Archmagi's copy: `enabled`, `blind_enabled`, `ingame_enabled`, `steward_enabled` true, `max_live` 2. Dry tick here: held, no launch. | Looked through the ledger, the config and a dry tick. |
| Blind challenge (Stages 4 and 5) | `maturation.py next`: "blind cycle 1 exit absent: no record yet"; exit tests `order`, `version`, `hold`, `judge_certificate` pass. `blind_round` brief CALIBRATED. | Looked. The next step itself. |
| Judge calibration on the later path | `blind_round`, `live_game`, `repaired_check`, `walk_brief`, `maturation_advance`, `coverage_judge`, `code_review`, `set_down_judge`: CALIBRATED, none due. | Looked. Green. |
| Live card, live plan | `live-gate`: REFUSED, "Blind challenge open". `version/live_plan.md` is landed. | Looked. Expected at this stage. |
| Games | `game_lock.py query all`: Steve1, Steve2 FREE; the SteveDesktop lane was proven again at 7:06 AM PST today (canary job DONE). | NOT ON PATH for the blind round; read again before Stage 6. |
| Walk brief and his walk | No completion. Only the owner passes the walk. | NOT ON PATH now. |

Open items read (947 open on the ledger; the one that names the mod is
`RIMMANDRAKE_ADMIT_INHABITED_TO_PIPELINE_AFTER_FOUR_MODS_NEVER_SEEN_IT`, a Conductor item that waits on this mod's
in-game pass): NOT ON PATH. Pipeline items read for every mod: `RIMMANDRAKE_FIND_SIX_RUNS_SHARED_ONE_PYRELANDS_CLONE`
(overlapping detached runs once shared one clone, 2026-11-21, cause not found) RARE;
`RIMMANDRAKE_FIX_ROUTER_REFUSES_ORDERED_READ_ON_OFF_MOD` refuses only while a mod is off: NOT ON PATH after `pipe on`;
`STEVE_LANE_UNSTICK_STALLED_UNOWNED_STALEHEARTBEAT_CDHWKZ_R3` (a false lane alarm, fixed at `301936da72` and `3ab4dcb73a`,
fresh reads owed) RARE.
