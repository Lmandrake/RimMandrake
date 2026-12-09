# Pyrelands 0.3.0 pipeline readiness

Read 2026-12-09 between 12:58 PM and 2:45 PM PST against origin/main `bdc6c07ed5` to `a09b7f28fb`, by the BENCH helper
of item `RIMMANDRAKE_REREAD_READINESS_LISTS_BEFORE_GAME_CONTENT_REOPENS` (Opus session on SteveDesktop, in a full clone
with media; the readings spend no model tokens; no build, no deploy, no game). This is the first readiness list of
Pyrelands 0.3.0. The route is from where the mod stands (0.3.0, In-game acceptance, Stage 6, since 2026-12-06 5:32 PM
PST; OFF by pipe, act `ct_000777`, "Game content work is paused in full") through in-game visit 1, the walk brief and
his walk. Pyrelands is the one biome mod that advances; no owner hold lies on it.

## Verdict

**READY** (2026-12-09 2:45 PM PST). No row reads BLOCKS and every component was looked at. What read red at the start
was bookkeeping and one fault of form, all cleared at zero tokens:

1. Stale stamps and three void red proofs: the Conductor's `bab3e9c263` (1:07 PM PST) reran 9 tests and replayed the
   stored planted faults of `T_BURN_UPWIND_FIXTURE_OFFLINE`, `T_PYRELANDS_ONE_STORE_CENSUS_OFFLINE` and `T_SITE` (failed
   0). This run's own `certificate --run` and `red-seen Pyrelands --replay` read the same ("replayed 3 ... failed 0").
2. On SteveDesktop the tip still refused 1 bar (`ullai_cross_the_map_as_vanilla_herds`): the reads of
   `T_ULLAI_HERD_MIGRATES` named an absolute Archmagi path (`/mnt/c/Program Files (x86)/.../Races_Animal_Base.xml`),
   which SteveDesktop does not hold, so its stamp hashed differently on each machine. The read is dropped from
   `version/test_table.json` in this list's landing (the test reads the game data through `game_paths.A_GAME_DIR`), and
   the test was restamped (1 test, 12.5 s). The certificate reads **OK** (25 bars, 2 on grandfathered red proofs).

The pipeline defect that let the stamps go stale while the mod was off (the pause gate withheld the tick's zero-token
restamp) is fixed in the same landing.

The visit's first step is mod work, not a pipeline fault: `live-gate` reads REFUSED on one fault, `mod_built` NOT BUILT,
because `version/build_state.md` (last changed in `8fdc7a8727`) is older than `c0a68ef48a` (2026-12-07, the smoke
weather rewritten to Ignition's smoke harm: `Defs/WeatherDefs/Smoke.xml`, `PyrelandsAshField.cs`, `PyrelandsFireFront.cs`,
`RM_PyrelandsMod.cs`). Its path to pass: a run that did not write that code reads the change against the rows and brings
`build_state.md` up to date. The live driver's brief does this first ("`live-gate` must read OPEN; when it reads
REFUSED, do its path to pass first", `maturation_autonomy.live_rules`).

The smallest act left is the Conductor's or his: lift the game content pause on his word (`./pipe on Pyrelands --why
"<reason>"`). Then in-game visit 1 launches: the Dispatch step (`ingame_enabled` reads true in the tick's config) or
`maturation.py launch Pyrelands --item RIMMANDRAKE_DRIVE_PYRELANDS_IN_GAME_ACCEPTANCE_VISIT_ONE` (filed first). Visit 1
holds 42 stage-6 checks, 41 of them with a testq block.

## What was found on the way

| What read not green | Its input that changed | Commit | Class |
| --- | --- | --- | --- |
| `T_SITE`, `T_BURN_UPWIND_FIXTURE_OFFLINE`, `T_PYRELANDS_ONE_STORE_CENSUS_OFFLINE` stale and their red proofs void | `selftest_pyrelands_site.py`, `selftest_pyrelands_ignition_handoff.py` and the harness | `201cbcdbd2` (2026-12-08), `809ff99022` (2026-12-09 12:21 PM PST, `HARNESS_REPAIR_CAUSE_04403525`) | BOOKKEEPING: rerun green, stored patches replayed red (`bab3e9c263`) |
| `T_CRESTFEATHER_OWN_ART_OFFLINE` stale (slim clone only) | none: the slim clone lacks the media its `Textures` read hashes | none | INSTRUMENT TRAP: current in a full clone |
| `T_ULLAI_HERD_MIGRATES` stale on SteveDesktop after the Conductor's restamp | its `reads` named a file on Archmagi's disk only | the test table | FAULT OF FORM, repaired in this list's landing; polish line on `design/specs/2026-12-06-certificate-stamps-production/polish.md` (a form check could refuse a read outside the repo) |
| Nothing restamped the stale stamps while the mod was OFF | `maturation_dispatch._tick`: the pause gate withheld the zero-token restamp, because `pipeline_pause.state` reads `pipe off <Mod>` as the mod's pause; the restamp's selftest stubbed the pause | `39a3e04ae9` (2026-12-08) | PIPELINE DEFECT, fixed in this list's landing (selftest red before: 3 FAIL, `dec='pipeline_paused'`; green after). Not on the route after `pipe on`. |
| Offline build card: COULD NOT LOOK once (12:59 PM PST, "git diff exited 128"), read again at 2:28 PM | — | — | Read again: open, "completed on a8dc9d47f83b, and a change since touches what its exit reads"; the one failed read was not repeated |

## Readings in path order

| Component | Evidence in this pass | Reading |
| --- | --- | --- |
| Owner hold, pipe, pause | `./pipe why`: OFF by pipe, act `ct_000777` (2026-12-07 9:40 AM PST), his pause "ends on his word"; `pipeline_pause.state` reads the same switch as PIPELINE PAUSED. No owner hold. In `mod_pipeline.advancing`. | Not a ticket: his pause. |
| Offline certificate | Start: REFUSED 4 of 25 (full clone). After the restamps, the replay and the read repair: OK, 25 bars. | Looked. Green. |
| Red proofs | `red-seen Pyrelands --replay`: replayed 3, failed 0, skipped 0. | Looked. Green. |
| Offline build card, `mod_built` | Card open (a change since its completion); `mod_built` NOT BUILT, 1 fault (above); 51 built, 1 UNREAD. | Looked. Mod work: the census is the visit's first step. |
| Blind challenge card | Complete (moved on 2026-12-06). | Looked. |
| Live card, live plan | `live-gate`: REFUSED on the `mod_built` fault only; `version/live_plan.md` is landed. | Looked. Clears with the census. |
| In-game acceptance (Stage 6) | `maturation.py next`: visit 1 exit absent; exit tests `order`, `version`, `hold`, `unrun_run` pass. `./pipe why` names which of the 42 checks the changes since their last runs touch. | Looked. The next step itself. |
| Harness repairs on the visit's checks | `HARNESS_REPAIR_CAUSE_04403525`: fix landed at `809ff99022` (offline red to green); its fresh read and the targeted testq rerun of `one_ash_one_smoke_harm` wait for the lift (dated wait on the ledger). `HARNESS_REPAIR_CAUSE_4C678AD7_2`: fix and sealed reader repair landed; its verification testq job waits for the lift. `RIMMANDRAKE_WHEN_PYRELANDS_IS_ON_AGAIN_IT_IS_OFF_BY`: the fresh read of `201cbcdbd2` is owed when the mod is on. | RARE: a harness fault returns "harness fault, no verdict" and spends no trial; each waits only for `pipe on`. |
| Work router | `RIMMANDRAKE_FIX_ROUTER_REFUSES_ORDERED_READ_ON_OFF_MOD`: the router refuses the fresh read of an ordered fix while the mod is off. | NOT ON PATH after `pipe on`: the condition ends with the act that starts the mod. |
| Dispatch tick | Its reading lives on Archmagi; from SteveDesktop `reading.json` is absent and ssh to Archmagi is refused (publickey). Alive by the ledger (DISPATCHER notes and calibration commits today up to 12:42 PM PST). Its config read through Archmagi's copy: `enabled`, `ingame_enabled`, `steward_enabled` true, `max_live` 2. Dry tick here: held, no launch. `RIMMANDRAKE_SHRINK_TICK_DEPLOY_PLAN_PEAK_HIT_ONE_GIG` (the tick's unit hit its memory cap once launching a Pyrelands visit, 2026-11-20). | Looked. RARE. |
| Judge calibration on the path | `live_game`, `repaired_check`, `walk_brief`, `maturation_advance`, `set_down_judge`: CALIBRATED, none due. | Looked. Green. |
| Games and lane | `game_lock.py query all`: Steve1, Steve2 FREE. The SteveDesktop lane was proven again at 7:06 AM PST today (canary job DONE) after being unreachable since 2026-12-07; its stale-heartbeat alarm (the watcher's own lock) is fixed at `301936da72` and `3ab4dcb73a`, fresh reads owed. | Looked. RARE. |
| Content checks | `Utils/selftest_paint_list.py` FAIL today: "mandrake.rm.biomes hard-depends on mandrake.rm.ignition, which is not a member". | REAL DEFECT, RARE: a paint-list fault, not a decider of a Pyrelands bar. |
| Walk brief and his walk | No completion. Only the owner passes the walk. | NOT ON PATH now. |

Open items read (32 name or title matches that are not built or validated): the harness and router items above;
`RIMMANDRAKE_DRIVE_PYRELANDS_IN_GAME_ACCEPTANCE_VISIT_SIX` (0.2.0's visit 6; 0.3.0 is at visit 1: stale);
`RIMMANDRAKE_STAGE_PYRE_POND_SO_SHORE_RING_CLAUSE_GETS_A_READING` and `RIMMANDRAKE_SHOW_PYRE_GRASS_UNDER_ASH_COVER_COUNTED_UNSEEN`
(mod test coverage), `RIMMANDRAKE_JUDGE_PYRE_POST_SHEET_ART_CRESTFEATHER_A_HORN` (art),
`RIMMANDRAKE_RECORD_PYRELANDS_WALK_TWO_HIS_FINDINGS_LIVE` and other Conductor-owed items; the faction items
(`PYRELANDSMECHANICS_DESIGN_FIRST_TOUCH`, `TRIBES_RITE_SCENES_BUILD_FORCE_THE_FIRE`, held with Deep Desert Tribes);
other mods' items. `RIMMANDRAKE_GUARD_DESIGNER_STAGE_ADVANCE_LOST_TO_A_STALE_OPEN` is a Designer fault: NOT ON PATH (the
mod is past the Designer). `RIMMANDRAKE_FIND_SIX_RUNS_SHARED_ONE_PYRELANDS_CLONE` (overlapping detached runs once
shared one clone, 2026-11-21, cause not found) RARE. `RIMMANDRAKE_PASS_OWNER_ITEMS_ON_ROAD_BACK_ULLAI_HELD` (a road back
stuck at `fixer_spent` on an owner item) was closed in this reading: its acceptance test passes on the tip (`PASS 3/3`;
the fix is `897f4ff418`). None BLOCKS this route.
