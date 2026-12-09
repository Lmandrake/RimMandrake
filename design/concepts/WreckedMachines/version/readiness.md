# WreckedMachines 0.1.0 pipeline readiness

Read 2026-12-09 between 12:58 PM and 2:45 PM PST against origin/main `bdc6c07ed5` to `a09b7f28fb`, by the BENCH helper
of item `RIMMANDRAKE_REREAD_READINESS_LISTS_BEFORE_GAME_CONTENT_REOPENS` (Opus session on SteveDesktop, in a full clone
with media; the readings spend no model tokens; no build, no deploy, no game). It replaces the reading of 2026-12-08
3:05 PM PST (git holds it). WreckedMachines is in the Blind challenge (Stages 4 and 5, since 2026-12-05 10:30 PM PST)
and is OFF by pipe (act `ct_000783`, "Game content work is paused in full").

## Verdict

**READY** (2026-12-09 2:45 PM PST). No row reads BLOCKS and every component was looked at. The one real red at the start
was bookkeeping: `T_DISTILLATION_LOADS` stale on another mod's edit, cleared by the zero-token rerun (the Conductor's
`bab3e9c263`, 1:07 PM PST, and this run's own rerun: 1 test, 2.3 s). The certificate reads **OK** (15 bars) on the tip.
The three judge briefs that read "a calibration is due" yesterday read CALIBRATED with none due. The pipeline defect
that let the stamp go stale while the mod was off is fixed in the landing of this list.

One trap, measured again in this reading: in the slim clone the certificate (read only) refused 8 of 15 bars, 7 of them
on `T_ONBOARDING_COMPLETE`, whose declared `Textures` folder hashes differently without its media. In the full clone
that test reads green and current. Read this certificate only in a clone with media (lesson filed today; polish line on
`design/specs/2026-12-06-certificate-stamps-production/polish.md`).

The smallest act left is the Conductor's or his: lift the game content pause on his word (`./pipe on WreckedMachines
--why "<reason>"`). Then the tick launches blind cycle 1.

## Why this reading differs from the READY of 2026-12-08

| What read not green | Its input that changed | Commit | Class |
| --- | --- | --- | --- |
| `T_DISTILLATION_LOADS` stale (bar `inv_distillation_module`) | its declared reads in `src/RimMandrake/FlowWorks/Source` and the FlowWorks patches | `ed17f7e3ed` (7:08 AM PST, a FlowWorks Climbing Gear guard) | BOOKKEEPING: another mod's edit; rerun green |
| `T_ONBOARDING_COMPLETE` stale (7 bars), slim clone only | none: the slim clone lacks the media its `Textures` read hashes | none | INSTRUMENT TRAP: OK in a full clone |
| Nothing restamped it while the mod was OFF | `maturation_dispatch._tick`: the pause gate withheld the zero-token restamp, because `pipeline_pause.state` reads `pipe off <Mod>` as the mod's pause. A dry tick on this mod's stale table read "PIPELINE PAUSED ... it would have launched: its certificate rerun"; after the fix it reads `would_launch`. | `39a3e04ae9` (2026-12-08) | PIPELINE DEFECT, fixed in this list's landing (selftest red before, green after). Not on the route after `pipe on`. |
| Judge briefs "a calibration is due" (yesterday) | recalibrated | `04b2ebb692`, `e4a89e7b71`, `6ad77857e5` | CLEARED |

## Readings in path order

| Component | Evidence in this pass | Reading |
| --- | --- | --- |
| Owner hold, pipe, pause | OFF by pipe, act `ct_000783` (2026-12-07 9:40 AM PST), his pause; `pipeline_pause.state` reads the same switch as PIPELINE PAUSED. No owner hold. | Not a ticket: his pause. |
| Offline certificate | Start, full clone: REFUSED 1 of 15. `certificate --run`: 1 test rerun, 16 kept; OK, 15 bars. Read again on the tip: OK. | Looked. Green. |
| Offline build card, `mod_built` | Card open, "completed on dd910bbcfa30, and a change since touches what its exit reads". `mod_built`: BUILT at `a09b7f28fb` (37 built, 1 UNREAD). | Looked. Bookkeeping: a held mod's card is decided only after `pipe on`. |
| Game-side census | None recorded (it lists; it refuses nothing). | Looked. NOT ON PATH as a gate. |
| Dispatch tick | Its reading lives on Archmagi; from SteveDesktop `reading.json` is absent and ssh to Archmagi is refused (publickey). Alive by the ledger (DISPATCHER notes and calibration commits today up to 12:42 PM PST). Dry tick here: held, no launch. | Looked through the ledger and a dry tick. |
| Blind challenge (Stages 4 and 5) | `maturation.py next`: blind cycle 1 exit absent; exit tests `order`, `version`, `hold` pass. `blind_round` brief CALIBRATED. | Looked. The next step itself. |
| Judge calibration on the later path | all eight briefs CALIBRATED, none due. | Looked. Green. |
| Live card | `live-gate`: REFUSED, "Offline build open; Blind challenge open". | Looked. Expected at this stage. |
| Live plan, games | `live_plan.md` landed 2026-12-05. `game_lock.py query all`: Steve1, Steve2 FREE; the SteveDesktop lane was proven again at 7:06 AM PST today. | NOT ON PATH for the blind round. |
| Harness hazard | `RIMMANDRAKE_HUNT_REFURBISHED_SMELTER_STALL_ONE_SILENT_STOP_SEEN`: one sighting, still open. | RARE. |
| Walk brief and his walk | No completion. | NOT ON PATH now. |

Open items read (6 name or title matches that are not built or validated): later-version and other mods' items
(`RIMMANDRAKE_EXTEND_WRECK_REPAIR_TO_SHIP_PARTS_NEXT_VERSION`, `SALVAGE_WRECKAGE_EVERYWHERE_1`, `ABYSS_LIGHTFALL_BROOD_WRECK_1`,
`RIMMANDRAKE_JUDGE_WRECK_ROSTER_ON_FRESH_MAP_PLAY_ZOOM`) and the hunt above (RARE). The Conductor act
`RIMMANDRAKE_CONDUCTOR_SWITCH_ON_WRECKEDMACHINES_FLOWWORKS_AND` reads done. Pipeline items read for every mod:
`RIMMANDRAKE_FIND_SIX_RUNS_SHARED_ONE_PYRELANDS_CLONE` RARE (one sighting, 2026-11-21);
`RIMMANDRAKE_FIX_ROUTER_REFUSES_ORDERED_READ_ON_OFF_MOD` NOT ON PATH after `pipe on`.
