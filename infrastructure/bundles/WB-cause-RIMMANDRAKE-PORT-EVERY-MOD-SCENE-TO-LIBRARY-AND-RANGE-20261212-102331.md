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
