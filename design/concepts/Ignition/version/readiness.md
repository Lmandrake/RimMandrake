# Ignition 0.2.0 pipeline readiness

Read 2026-12-09 between 12:58 PM and 2:45 PM PST against origin/main `bdc6c07ed5` to `a09b7f28fb`, by the BENCH helper
of item `RIMMANDRAKE_REREAD_READINESS_LISTS_BEFORE_GAME_CONTENT_REOPENS` (Opus session on SteveDesktop, in a full clone
with media; the readings spend no model tokens; no build, no deploy, no game). It replaces the reading of 2026-12-08
3:05 PM PST (git holds it). The route is from where Ignition stands (0.2.0, Blind challenge, Stages 4 and 5, since
2026-12-06 11:14 AM PST; OFF by pipe, act `ct_000780`, "Game content work is paused in full") through blind cycle 1, the
live plan, in-game acceptance, the walk brief and his walk.

## Verdict

**READY** (2026-12-09 2:45 PM PST). No row reads BLOCKS and every component was looked at. The one red at the start of
this reading was bookkeeping: the certificate refused 1 of 11 bars on a stale stamp, and the zero-token rerun cleared
it (the Conductor's `bab3e9c263`, 1:07 PM PST, and this run's own rerun read the same: 1 test, 0.4 s). The certificate
reads **OK** (11 bars) on the tip. The three judge briefs that read "a calibration is due" yesterday were recalibrated
today and read CALIBRATED with none due. The pipeline defect that let the stamp go stale while the mod was off (the
pause gate withheld the tick's zero-token restamp) is fixed in the landing of this list.

The smallest act left is the Conductor's or his: lift the game content pause on his word (`./pipe on Ignition --why
"<reason>"`; the same switch is the mod's pipeline pause). Then the tick launches blind cycle 1 (`maturation.py next
Ignition`: "blind cycle 1 ... or the Dispatch step").

## Why this reading differs from the READY of 2026-12-08

| What read not green | Its input that changed | Commit | Class |
| --- | --- | --- | --- |
| `T_HANDOFF_CENSUS_OFFLINE` stamp stale (bar `each_effect_once`) | its declared reads in `src/RimMandrake/Pyrelands` | `809ff99022` (12:21 PM PST, `HARNESS_REPAIR_CAUSE_04403525`, a Pyrelands harness repair) | BOOKKEEPING: another mod's edit; rerun green (`bab3e9c263`) |
| Nothing restamped it while the mod was OFF | `maturation_dispatch._tick`: `decide_off_cert_rerun` decided the zero-token rerun, then the pause gate withheld it, because `pipeline_pause.state` reads `pipe off <Mod>` as the mod's pause. Measured with a dry tick on a stale table: "PIPELINE PAUSED ... it would have launched: its certificate rerun". The selftest of yesterday's restamp stubbed the pause (`"pause": lambda t: {}`). | `39a3e04ae9` (2026-12-08) | PIPELINE DEFECT, fixed in this list's landing: the selftest reads the real pause (red before: 3 FAIL, `dec='pipeline_paused'`; green after); the gate passes a parked mod's restamp and a pause of everything still withholds it. Not on the route after `pipe on` (the gate's own rerun runs then). |
| Judge briefs `live_game`, `repaired_check`, `walk_brief` "a calibration is due" (yesterday) | recalibrated by the dispatch | `04b2ebb692`, `e4a89e7b71`, `6ad77857e5` (12:12 to 12:21 PM PST) | CLEARED: `refusal_contract.py calibrate --no-run` reads all eight briefs CALIBRATED, none due |

## Readings in path order

| Component | Evidence in this pass | Reading |
| --- | --- | --- |
| Owner hold, pipe, pause | `./pipe why`: OFF by pipe, act `ct_000780` (2026-12-07 9:40 AM PST), his pause "ends on his word"; `pipeline_pause.state` reads the same switch as PIPELINE PAUSED. No owner hold. | Not a ticket: his pause. |
| Offline certificate | Start (12:58 PM, slim clone and again full): REFUSED 1 of 11 (`ran_on_this_build T_HANDOFF_CENSUS_OFFLINE`). `certificate --run`: 1 test rerun, 22 kept; **OK** 11 bars. Read again on the tip: OK. | Looked. Green. |
| Offline build card | `report_cards show`: open, "completed on c6a916f13be4, and a change since touches what its exit reads". `mod_built`: BUILT (115 built, 6 partial, 6 UNREAD). | Looked. Bookkeeping: a held mod's card is read but never decided until `pipe on`. |
| Game-side census | `mutation_census` at `548d10e84aaf` (2026-12-05): 20 of 25 game-side files have no offline test that turns a planted fault red. It lists; it refuses nothing. | Looked. NOT ON PATH as a gate. |
| Dispatch tick | Its reading lives on Archmagi; from SteveDesktop `reading.json` is absent and ssh to Archmagi is refused (publickey). Alive by the ledger: DISPATCHER notes and judge calibration commits today up to 12:42 PM PST. A dry tick here (`maturation_dispatch.py tick`) reads Ignition as held, no launch. | Looked through the ledger and a dry tick. The restamp defect above is fixed. |
| Blind challenge (Stages 4 and 5) | `maturation.py next`: "blind cycle 1 exit absent: no record yet"; exit tests `order`, `version`, `hold` pass. `blind_round` brief CALIBRATED. | Looked. The next step itself. |
| Judge calibration on the later path | `blind_round`, `live_game`, `repaired_check`, `walk_brief`, `maturation_advance`, `coverage_judge`, `code_review`, `set_down_judge`: CALIBRATED, none due. | Looked. Green. |
| Pipeline checks on Ignition content | Rerun today: `Utils/selftest_sound_paths.py` FAIL, `RM_Ignition_Sounds.xml` clipPath `Misc/Fire/BurningLoop` resolves to no sound file. `Utils/selftest_paint_list.py` FAIL, "mandrake.rm.biomes hard-depends on mandrake.rm.ignition, which is not a member". Both unchanged since yesterday; neither is in Ignition's test table. | REAL DEFECTS in mod content, RARE for this route (`polish.md` line 34): the sound fault can log a red error when that sound first plays; the paint-list fault is Pyrelands' and the biome mods'. |
| Live card | `report_cards.py live-gate`: REFUSED, "Blind challenge open". | Looked. Expected at this stage. |
| Live plan, in-game acceptance, games | No in-game visit of 0.2.0 yet. `game_lock.py query all`: Steve1, Steve2 FREE; the Archmagi games are not read from here. | NOT ON PATH for the blind round; read again before Stage 6. |
| Walk brief and his walk | No completion. Only the owner passes the walk. | NOT ON PATH now. |

Open items read for this pass (947 open on the ledger; 5 name or title matches for Ignition, and every pipeline item
whose name or title names a component of this route): design and Conductor items
(`RIMMANDRAKE_BRING_IGNITION_EXPLORATION_TO_HIM_THEN_NARROW_TOGETHER`, `RIMMANDRAKE_CONDUCTOR_SHOW_HIM_THE_IGNITION_SMOKE_SAVE_THE`),
other mods' items (`SUMP_MECHANICS_1`, `FORGE_CYCLE_MECHANICS_1`, `FEVERWOOD_CROWN_ECOLOGY_AND_OIL_JOURNEYS`): NOT ON PATH.
Pipeline items: `RIMMANDRAKE_FIND_SIX_RUNS_SHARED_ONE_PYRELANDS_CLONE` (overlapping detached runs once shared one clone,
2026-11-21, cause not found; `detached_helper.live_status` still reads a `launch_failed` record as not holding): RARE.
`RIMMANDRAKE_FIX_ROUTER_REFUSES_ORDERED_READ_ON_OFF_MOD` refuses only while a mod is off: NOT ON PATH after `pipe on`.
`RIMMANDRAKE_PASS_OWNER_ITEMS_ON_ROAD_BACK_ULLAI_HELD` (a road back stuck at `fixer_spent` on an owner item) was closed
in this reading: its acceptance test passes on the tip (`PASS 3/3`; the fix is `897f4ff418`).
