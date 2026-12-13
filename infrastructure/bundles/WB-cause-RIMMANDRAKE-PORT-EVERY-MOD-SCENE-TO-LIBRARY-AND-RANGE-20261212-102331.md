# WB-cause-RIMMANDRAKE-PORT-EVERY-MOD-SCENE-TO-LIBRARY-AND-RANGE-20261212-102331

State: working. 7 members, 0 closed. Group 1 (WreckedMachines) continues from the earlier bundle of the same cause:
`infrastructure/bundles/WB-cause-RIMMANDRAKE-PORT-EVERY-MOD-SCENE-TO-LIBRARY-AND-RANGE-20261212-045326.md` (design, segment 1,
restart 1, rehearsals 3-12).

## Restart 2 (2026-12-12 03:17 PST, after a fleet stop)

The stopped run had nothing unpublished (its bundle's diff.patch was empty).

Games: ArchSmall and ArchBig were held at the start. Steve1 was free: six mods of the wreckedmachines_solo tier were missing
there (Research Reinvented, VBrewE, VCookE, gravship, Genie, VGeneticsE) and were copied with
`infrastructure/stevedesktop/sync_test_mods.py --apply --only <id>...`; the staged companion (inbox
/mnt/d/RimTest/testq/companion/) was installed with the game down; scratch clone on Steve:
/home/mandrake/rmbig/scratch/UNKNOWN/wm_range_port. Steve1 was then taken by an Ignition walk; ArchSmall came free and holds
the work (tier wreckedmachines_solo, companion f75b18920c72b92e).

Found (diagnostic rehearsal of smelter_comes_home on Steve1, again on ArchSmall, with a 2 s monitor of program state,
current map, windows and the smelters map-wide; harness and logs /mnt/d/ClaudeWork/rimmandrake/scratch/wm_port3/):
- The vanished smelters and the 60 s clock stall were ONE event, an instrument fault. At tick 258200 (4.3 game days) the
  unnamed player faction made Faction.FactionTick open Dialog_NamePlayerFactionAndSettlement: the camera moved Map_1 (the
  range) -> Map_0 (the green room) and the game paused. Every later read listed the green room. Fixed d2da11e8de:
  range_live.save calls jawa/name_colony before the save (test_save_names_the_colony, red first). Fresh read: ENDED, its
  finding withdrawn by the reader.
- MOD fault: the 40 study comps need 3 sessions and named no progressedLetters, so sessions 1 and 2 of every study threw
  'Sequence contains no elements' in CompAnalyzable.SendAppropriateProgressLetter and CompMachineStudy never started its
  cooldown. Fixed ceb5f201ad (Patches/WreckedMachines_StudyProgress.xml; selftest_wm_study_progress_letter.py, red 40/40
  first). Fresh read: ENDED, its finding withdrawn by the reader. Not yet seen live.
- The full rehearsal refused UNRUN: build_state.md older than ceb5f201ad (mod_built). A census reader that did not write
  the code brings it up to date.

Then (05:17-07:15 PST):
- Card stamp fault fixed b42dc11a64: the tick stamped WM's Offline build card on the dispatch clone's local ledger commit
  8ebba02ec09b; every other clone read COULD NOT LOOK. report_cards.published_head; the card restamped by the program.
- Full rehearsal on ArchSmall (05:17-06:47): smelter_comes_home 9 of 12 bars PASS (the naming fix held past tick 258200);
  INCOMPLETE at wrecks_in_the_world. Four instrument faults fixed ee1e540096 (research starts of sc_second_study and
  sc_repair_needs_ground; carried steel in sc_repair_cancelled; whole-world ruin tiles; a near caravan tile) and one MOD
  fault fixed 0f0eaa5376: a study's cooldown fell only in CompTick, which no WM machine gets, so a study stood still after
  its first session (unmasked by ceb5f201ad). Census 4c50f87522; fresh reads of both ended with reader repairs landed
  (1550d713ae, the caravan test). Card re-completed 6c141b31a9; live gate OPEN.

Next: the full rehearsal (`take_first_free.sh` in wm_port3: ArchSmall, else ArchBig with the tier, companion and mods set by
big_full.sh). Read each scene; fix what reads FAIL or UNMEASURED; repeat. from_saves_of_play reads UNMEASURED until
wm_whole_journey_start and RM_WM_OLD_SAVE_BEFORE_THE_MOD exist (a save made by play at the first visit; the old save's
maker runs on the tier wreckedmachines_old_save_maker).
DirectSun's port is worked by another run (482cd6b3dc). Members not started: Ignition, FlowWorks, Pyrelands,
GimmeSomeSlack, Graffiti.

## Restart 3 (2026-12-12 08:13-14:45 PST)

Landed (each a chain or library fault of the instrument, none the mod's, unless marked MOD): 278c95c2a2 (sc_marks_agree read
a `powerOn` key jawa/power_net never answers; sc_three_looks_rows and sc_cell_and_emanator wrote outside their sub-bays;
sc_repair_needs_ground passed a defName to apply_architect_designator; the study scenes never chose the project and the
bench had no power; sc_no_handouts control X=1 of 5 passes), 8551b117c2 (the research-finished letter: chain closes it;
library scene_modcheck.close_pausing_windows after every read), 909bb1b33c (caravan crew hauls), 459a5f9578 (switch scenes
finish the factory research; CELL_SET security crate; bench wait on rising progress; details kept to 1500 chars),
1c5034984d (staging never samples a generator: the crate's Anomaly Tome logged an error and made the range SITE),
8bcc024d2c (caravan installs beside the crew outside the walled bays; `_job` reads pawn.job through cond_eval),
7bbff6bf62 (sc_all_switches_off finishes every original's research; rehearsal record). Fresh read of 8551b117c2: ended
(reader repair 8c6408351e, its FIX withdrawn). Fresh read of 7bbff6bf62: COULD NOT LOOK (Archmagi load over the line).

Rehearsals (records in /mnt/d/ClaudeWork/rimmandrake/scratch/wm_port3/): rehearse_full5 (ArchSmall, the letter stalled
the range), full7 (ArchBig, every scene reached), full8 (SITE: Tome error in staging), full9 (ArchBig 12:54-14:10):
INCOMPLETE only at from_saves_of_play; smelter_comes_home 11/12, ancient_factory_floor 10/12, wrecks_in_the_world 4/6,
switches_off 4/6.

Next (in order):
1. MOD fault, found by sc_marks_agree: the Kludged (and Refurbished) smelter has no CompBreakdownable (live comps listed in
   8bcc024d2c's message), so it never breaks down, though its description says "breaks down often" and onboard.py stamps
   VEF_BuildingBreakdownFactor x2 / x1.5. The VFE original (Buildings_Factories.xml, ParentName BuildingBase) has none
   either. Recommended fix: onboard.py stamps CompProperties_Breakdownable on Kludged and Refurbished of each line whose
   donor has a processor comp; regenerate; offline tests; deploy.
2. Rehearse again (ArchBig or ArchSmall; ArchSmall was held 09:06-14:00 by CODEX_FLOWWORKS_CARD): read the caravan
   (new home cell), sc_all_switches_off (finish_all), sc_repair_needs_ground (floor blueprints placed; ground stayed
   WoodPlankFloor 60000 ticks; the colonist's job now reads), sc_repair_cancelled (UNMEASURED in full9: the repair never
   reached 'working', REPAIR none; it PASSED in full7).
3. from_saves_of_play stays UNMEASURED until wm_whole_journey_start (play at the first visit) and
   RM_WM_OLD_SAVE_BEFORE_THE_MOD (maker on tier wreckedmachines_old_save_maker) exist.
4. Fresh read of 7bbff6bf62's files (validation.py, selftest_wm_range.py, scene_modcheck.py) when the load allows.
Each WM validation.py commit makes the certificate stale; the dispatch's zero-token rerun restamps it (a hand rerun of
the same stamps conflicted with it twice: let the dispatch do it, then read `report_cards.py live-gate`).
Members not started: Ignition, FlowWorks, Pyrelands, GimmeSomeSlack, Graffiti; DirectSun by another run.

## Restart 4 (2026-12-12 15:22-15:50 PST), offline only: both games held

Landed: 056a905f70 (MOD fault fixed: the Kludged and Refurbished level of each of the 17 processing lines now holds
CompProperties_Breakdownable; onboard.py derive() stamps it; tests red first: selftest_wm_breakdownable.py 34 of 34 levels,
Source/selftest_onboard.py 0 comps; the stamped smelter still equals the shipped smelter field by field; not yet seen live),
ce957927915e (selftest_wm_home_cell.py: offline test of the caravan's home cell `_home_cells_near`, five planted faults red).
Fresh read of 7bbff6bf62: ENDED (reader Gemini; one TEST GAP in selftest_wm_range.py, repaired by the reader in 730ec0e87a;
selftest_wm_range 16/16 after the repair).

Not done, test-2 evidence "you lack the access": ArchBig held by BENCH (embers look, since 15:25 PST), ArchSmall held by
CODEX_FLOWWORKS_CARD (since 09:06 PST), SteveDesktop closed to new work by the user. Looked twice (15:30, 15:45 PST).
The rehearsal is UNRUN in this restart. Its command: `python3 src/RimMandrake/Utils/range_live.py rehearse WreckedMachines --game <free-game> --speed Ultrafast`
(scratch/wm_port3/take_first_free.sh sets the tier, companion and mods). The two saves of from_saves_of_play need a game too:
`wm_whole_journey_start` (WHOLE_START_SAVE, validation.py `_whole_start`: made by play at the first visit, nothing placed by hand)
and `RM_WM_OLD_SAVE_BEFORE_THE_MOD` (chain make_old_save: `python3 src/RimMandrake/Utils/modset_builder.py --tier
wreckedmachines_old_save_maker --apply`, restart the game, `MODCHECK_KEEP_MODLIST=1 python.exe
src/RimMandrake/Utils/modcheck/cli.py run WreckedMachines --chains make_old_save`).
The range fingerprint is stale (Defs changed by 056a905f70): the next rehearsal rebuilds the range.

Next, in order, once a game is free: (1) deploy WM to the game, rehearse; (2) read the caravan home cell, sc_all_switches_off
(finish_all), sc_repair_needs_ground, sc_repair_cancelled, and sc_marks_agree (the Kludged smelter should now break down: the
comp_set Breakdownable call finds the comp); (3) make the two saves; (4) rehearse again until check reads other than REFUSED.

## Restart 5 (2026-12-12 16:02-16:15 PST), offline only: both games still held

Landed 928274cd4c (a save that play or the maker has not made, wm_whole_journey_start or RM_WM_OLD_SAVE_BEFORE_THE_MOD, now
spoils its scene UNMEASURED through validation._foreign_save; before, sc_whole_journey read FAIL and sc_old_save failed plain;
selftest_wm_missing_save.py, planted faults red) and the reader's repair a2f0a53bf9 (fresh read ended). Games at 16:02 and 16:12
PST: ArchBig held by BENCH (embers look), ArchSmall held by CODEX_FLOWWORKS_CARD, SteveDesktop closed by the user. Nothing else
is owed offline. Next, once a game is free: the Restart 4 list (rehearse, read each FAIL, make the two saves).
