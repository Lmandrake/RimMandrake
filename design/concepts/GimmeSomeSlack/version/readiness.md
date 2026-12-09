# GimmeSomeSlack 0.4.0 pipeline readiness

Read 2026-12-09 between 12:58 PM and 2:45 PM PST against origin/main `bdc6c07ed5` to `a09b7f28fb`, by the BENCH helper
of item `RIMMANDRAKE_REREAD_READINESS_LISTS_BEFORE_GAME_CONTENT_REOPENS` (Opus session on SteveDesktop, in a full clone
with media; the readings spend no model tokens; no build, no deploy, no game). This is the first readiness list of
GimmeSomeSlack 0.4.0; `version/readiness_0_3_0_preflight_to_build_20261130.md` is of an earlier version. The route is
from where the mod stands (0.4.0, In-game acceptance, Stage 6, since 2026-12-06 9:50 PM PST; OFF by pipe, act
`ct_000779`, "Game content work is paused in full") through in-game visit 1, the walk brief and his walk.

## Verdict

**READY** (2026-12-09 2:45 PM PST). No row reads BLOCKS and every component was looked at. The certificate reads **OK**
(54 bars, 3 decider rows on grandfathered red proofs) in a clone with media, with no rerun. The live card reads OPEN:
the build and offline cards are complete and the live plan is landed.

One trap, measured in this reading: in the slim clone the certificate (read only) refused 6 of 54 bars as
`ran_on_this_build` (`T_NO_HOSE`, `T_STUB_ART_CENSUS`, `T_POLE_SOUTH_DRAWS_FRONT_OFFLINE`, `T_LOOK_ICONS_OFFLINE`,
`T_WALL_LAMP_LOOKS_OFFLINE`). Each declares a `Textures` folder, which hashes differently without its media. In the full
clone all six read current and green. Read this certificate only in a clone with media (lesson filed today; polish line
on `design/specs/2026-12-06-certificate-stamps-production/polish.md`).

The smallest act left is the Conductor's or his: lift the game content pause on his word (`./pipe on GimmeSomeSlack
--why "<reason>"`). Then in-game visit 1 launches: the Dispatch step (`ingame_enabled` reads true in the tick's config)
or `maturation.py launch GimmeSomeSlack --item <ID naming IN_GAME_ACCEPTANCE>`. Visit 1 holds 234 stage-6 checks, 213
of them with a testq block.

## What was found on the way

| Finding | Evidence | Commit | Class |
| --- | --- | --- | --- |
| Certificate refused 6 bars in the slim clone | the slim clone lacks the media its `Textures` reads hash | none | INSTRUMENT TRAP: OK in a full clone |
| Blind challenge card "completed on 89d0e441ddb6, and a change since touches what its exit reads" | `version/test_table.json` | `2ae91fd57e` (2026-12-07, form-lint repair and testq blocks, pipeline) | BOOKKEEPING: pipeline writes into the mod's table; the stage moved on before |
| The tick's zero-token restamp of a parked mod never ran (found on four other mods today) | `maturation_dispatch._tick`: the pause gate withheld it, because `pipeline_pause.state` reads `pipe off <Mod>` as the mod's pause | `39a3e04ae9` (2026-12-08) | PIPELINE DEFECT, fixed in this list's landing. Not on this route: the stamps are green. |

## Readings in path order

| Component | Evidence in this pass | Reading |
| --- | --- | --- |
| Owner hold, pipe, pause | `./pipe why`: OFF by pipe, act `ct_000779` (2026-12-07 9:40 AM PST), his pause; `pipeline_pause.state` reads the same switch as PIPELINE PAUSED. No owner hold. In `mod_pipeline.advancing`. | Not a ticket: his pause. |
| Design Version | `VERSION.json`: 0.4.0 MINOR, locked 2026-12-06 by the owner. | Looked. |
| Offline certificate | Full clone: OK, 54 bars. Slim clone: REFUSED 6 (the trap above). | Looked. Green. |
| Offline build card, `mod_built` | Complete (moved on 2026-12-06). `mod_built`: BUILT at `d60143c540` (84 built, 6 partial, 2 UNREAD). | Looked. Green. |
| Blind challenge card | Open on a pipeline write (above); the stage passed it on 2026-12-06. | Looked. Bookkeeping. |
| Live card, live plan | `live-gate`: OPEN, "the build and offline cards read complete and the live plan is landed". | Looked. Green. |
| In-game acceptance (Stage 6) | `maturation.py next`: visit 1 exit absent; exit tests `order`, `version`, `hold`, `unrun_run` pass; `build_match` and `steward_confirms` wait on the visit. | Looked. The next step itself. |
| Dispatch tick | Its reading lives on Archmagi; from SteveDesktop `reading.json` is absent and ssh to Archmagi is refused (publickey). Alive by the ledger (DISPATCHER notes and calibration commits today up to 12:42 PM PST). Its config read through Archmagi's copy: `enabled`, `ingame_enabled`, `steward_enabled` true, `max_live` 2. Dry tick here: held, no launch. | Looked through the ledger, the config and a dry tick. |
| Judge calibration on the path | `live_game`, `repaired_check`, `walk_brief`, `maturation_advance`, `set_down_judge`: CALIBRATED, none due (the first three recalibrated today, `04b2ebb692`, `e4a89e7b71`, `6ad77857e5`). | Looked. Green. |
| Games and lane | `game_lock.py query all`: Steve1, Steve2 FREE. The SteveDesktop lane was UNREACHABLE from 2026-12-07 12:35 PM to 2026-12-09 7:06 AM PST and was proven again then (canary job DONE). Its stale-heartbeat alarm was the watcher's own lock, fixed at `301936da72` and `3ab4dcb73a` (fresh reads owed). | Looked. RARE. |
| Walk brief and his walk | No completion. Only the owner passes the walk. | NOT ON PATH now. |

Open items read (8 name or title matches that are not built or validated): `RIMMANDRAKE_AUTOBUILD_GIMMESOMESLACK_SEVEN_BARS_LEFT_RUN_TWO`
(a Stage 3 build run filed 2026-12-06 5:14 PM PST; the mod left Stage 3 that day: stale), `RIMMANDRAKE_APPLY_LONG_PLAY_CUTS_GRAFFITI_AND_SLACK_LOCKED`
(the Slack bar cut waits on the Conductor's call; a bar change is never a pipeline step), `RIMMANDRAKE_WRITE_SITTING_LANE_IF_SLACK_WALK_TRIAL_HOLDS`
(Conductor-owed after the 0.3.0 walk), `RIMMANDRAKE_PROVE_OBS_REPORT_ON_A_KEPT_GSS_RESULT`, `RIMMANDRAKE_REDRAW_POWER_POLE_TOPS_WITHOUT_WIRE_STUBS`
(art) and Conductor items. None is a pipeline fault on this route: NOT ON PATH. Pipeline items read for every mod:
`RIMMANDRAKE_FIND_SIX_RUNS_SHARED_ONE_PYRELANDS_CLONE` RARE (one sighting, 2026-11-21);
`RIMMANDRAKE_FIX_ROUTER_REFUSES_ORDERED_READ_ON_OFF_MOD` NOT ON PATH after `pipe on`.
