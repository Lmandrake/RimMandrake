# WB-cause-RIMMANDRAKE-PORT-EVERY-MOD-SCENE-TO-LIBRARY-AND-RANGE-20261213-185904

State: working. 1 member (RIMMANDRAKE_PORT_WRECKEDMACHINES_SCENES_ONTO_QUIET_RANGE), 0 closed. It continues
`infrastructure/bundles/WB-cause-RIMMANDRAKE-PORT-EVERY-MOD-SCENE-TO-LIBRARY-AND-RANGE-20261212-102331.md` (restarts 2-5).

## Segment 1 (2026-12-13 11:00 PST)

At the start: `range_live.py check WreckedMachines` REFUSED (rehearsal INCOMPLETE; range fingerprint stale;
from_saves_of_play has no readings). Both play saves now exist, in ArchBig's Saves (made by the visit runs of
RIMMANDRAKE_DRIVE_WRECKEDMACHINES_IN_GAME_VISIT_ONE_RUN_TWO): wm_whole_journey_start.rws (2026-12-13 09:12) and
RM_WM_OLD_SAVE_BEFORE_THE_MOD.rws (2026-12-13 01:22). ArchSmall's Saves (instances/b) has neither, so
scratch/wm_port3/arch_full.sh now copies them there before the launch.
Games at 11:01 PST: ArchBig held by BENCH (WreckedMachines in-game acceptance visit 1), ArchSmall held by BENCH (DirectSun
Test Pilot); SteveDesktop is out: the user's 2026-12-13 06:46Z words "Don't waste time trying to force work through
SteveDesktop before it's fully ready" (disk reconfiguration).
Next: take_first_free.sh (waits under both locks), then read each scene and fix what reads FAIL or UNMEASURED.

11:23 PST: rehearsal on ArchBig read UNRUN at once: live gate REFUSED (the visit-1 run's commits up to 4494a1cfe9 staled 12
offline deciders and sc_text_names_no_setting's red proof). Restamped in a full clone (maturation.py certificate --run;
red-seen --replay): 5ea44c0438 and 1d24a2b0b1; live gate OPEN. scratch/wm_port3/arch_full.sh and big_full.sh now restamp
the same way before a rehearsal when the gate reads other than OPEN.

Rehearsal 11:35-12:27 PST on ArchBig (scratch/wm_port3/rehearse_full_big.log, monitor_full_big.log): SITE.
- smelter_comes_home 11 of 12 bars PASS (study_opens_research now PASS). repair_on_the_machine FAIL:
  sc_repair_needs_ground carried_onto_factory_floor FAIL, sc_repair_cancelled UNMEASURED ('the repair of ...Wrecked54525
  never reached working in 60 reads: REPAIR none').
- wrecks_in_the_world: SITE 'range environment pins expired during the scene' after 300 s, the camera on Map_54 (a
  run's own generated map).
Causes and fixes (instrument faults of the range port, none MOD):
- jawa/range_environment's temperaturePinned is of the CURRENT map; a renewal that fell due while a run stood on its own
  map read the range's pins as expired. range_live._arm_pins/_pins now read the pin on the armed map ids
  (temperaturePinnedMapIds); range_map_driver records its slot maps the same way. Tests: selftest_scene_range
  test_a_scene_on_its_own_generated_map_keeps_the_range_pins, selftest_range_maps
  test_renewal_reads_the_pins_of_the_range_maps_not_the_current_map (each red on the planted old reading). selftest_range_maps'
  main ran only 5 named cases; it now runs the whole file (12 LiveMapProtocol cases ran in no selftest run before).
- The scene's bays share one map: sc_repair_needs_ground, sc_uninstall_during_repair and sc_carry_wreck_home took the first
  carried form map-wide, another run's. validation._carried_forms reads the run's own site.
- sc_repair_cancelled waited for each repair's stage in turn; the second could pass its stage meanwhile.
  validation._cancel_at_stages watches all at once and names each never-seen wreck's level.
  selftest_wm_shared_map_reads.py (5 cases, 5 plants red).
Next: fresh read, then rehearse again (range fingerprint stale after range_live.py).

12:52-13:43 PST: a full rehearsal on ArchBig reached from_saves_of_play and was ended by the user's hold (pipe off
game:ArchBig, the user's walk of WreckedMachines, which then passed). range_live writes no reading before the end.
18:26 PST: the gate refused again: the offline stage check (c7e479e279, landed 17:36) read RED (cast_random in _colonist;
thing_set_sample kind='list' read as a PawnKindDef: a false positive of the check) and mod-built NOT BUILT (build_state.md
older than the art redraws fb12f0730d). Fixed eabf5e0fb2 (fresh read ended, reader repair ecaaa5ed95) and 3eaa2c4032
(About.xml 'ships new art' read as a ship). Certificate restamped 07a758a328.

Rehearsal 19:28-21:24 PST on ArchSmall (scratch/wm_port3/rehearse_full_arch.log, monitor_full_arch.log): INCOMPLETE.
wrecks_in_the_world now reads to its end (the pin fix held). smelter_comes_home 8/12 PASS (repair_on_the_machine PASS);
ancient_factory_floor 9/12; wrecks_in_the_world 4/6; switches_off 4/6; from_saves_of_play SITE. Causes and fixes:
- from_saves_of_play: a save of play loaded by the scene re-arms the pins on its own maps (other ids than the range's);
  since 257b49f9c0 the driver read the pins on the range's ids: 'pins expired'. scene_modcheck.RangeBridge.reload hands
  the re-arm to the driver (range_pins_rearmed -> LibraryDriver._pins_rearmed). Test red first.
- sc_three_looks_rows control: PlantLighterWrecked plants the first spawned Kludged of the line on the map; another run's
  alloy forge came first. range_scenes.STAGE_FIRST stages it before the scene's other runs (layout and reads unchanged).
- sc_no_handouts control: thing_set_sample of Orbital_Empire (200 runs) passed the bridge's 60 s window.
  validation._sample asks GENERATOR_BATCH = 25 runs a call and sums the rows.
- sc_all_switches_off: the cell is a rare output and not in the first 40 sets: validation._cell_from_crate reads
  CELL_SET up to CELL_PASSES passes, as sc_switch_machine_off does.
- sc_caravan_wreck_home: the crew did not reach home in 40 steps of 15000 ticks; cause not read (no caravan tool). The
  fail now names each step's crew job and loaded tiles. Read it at the next rehearsal.
Next: fresh read, restamp, full rehearsal.

Rehearsal 21:43 (12-13) - 00:26 (12-14) PST on ArchSmall (scratch/wm_port3/rehearse_full_arch.log): INCOMPLETE only at
from_saves_of_play (both journey runs UNMEASURED, no SITE). switches_off 6/6; smelter_comes_home 11/12; ancient_factory_floor
9/12; wrecks_in_the_world 4/6. Causes and fixes:
- the planted row: the range is ONE map for all scenes and smelter_comes_home (staged first) places every line's Kludged;
  range.json now stages ancient_factory_floor first (with STAGE_FIRST inside it). Test red first.
- from_saves_of_play: the journey save's player faction is unnamed: Dialog_NamePlayerFactionAndSettlement at tick 258200
  paused the game ('the range clock stopped'). validation._foreign_save names the colony after a load. Test red first.
- sc_repair_needs_ground: the install waited a fixed 8000 ticks while the colonist still finished floor frames; it now
  polls up to 24 x 2500 ticks.
- sc_caravan_wreck_home: the crew fled and lay downed on the away map (FleeAndCower, Wait_Downed): its wild animals are
  removed with no death and the wild spawner blocked while the caravan runs.
Next: fresh read, restamp, full rehearsal.

Rehearsal 00:53-02:46 PST (12-14) on ArchSmall: INCOMPLETE only at wrecks_in_the_world (sc_caravan_wreck_home UNMEASURED).
ancient_factory_floor 12/12, smelter_comes_home 12/12, switches_off 6/6; from_saves_of_play's runs passed every step but
their controls read FAIL on jawa/name_colony ('a call play could not make'). Fixes:
- jawa/name_colony is a play act (PLAYER_ACT_FORMS): the OK a player gives the naming prompt.
- the caravan came home at (15, 9) and _home_cells_near (the diagonal toward the centre) ran into the first walled bay:
  it now asks the square ring 4..12 steps on the map, nearest first, ties toward the centre (selftest_wm_home_cell
  edge_strip red on the diagonal).
Also 7a4b7f02e8: the fresh reader's cut test table keeps the bars' map and names itself a cut (two false FIX findings).

Rehearsal 03:04-05:11 PST (12-14) on ArchSmall: INCOMPLETE only at wrecks_in_the_world. from_saves_of_play 2/2,
ancient_factory_floor 12/12, switches_off 6/6, smelter_comes_home 9/12 (three runs that PASSED at 00:53 on the same chain
code and layout failed: sc_second_study 'the Kludged cell's study did not open the second project'; sc_repair_cancelled
120 steel short with nothing held; sc_repair_needs_ground's colonist GotoWander with the floor unbuilt). Fixes:
- sc_repair_cancelled: 120 steel = the Kludged smelter's cost: the fourth repair finished during the longer watch; the
  count now adds the cost of a finished fourth repair (Costs, step 1).
- sc_caravan_wreck_home: home at (5, 205) every cell refused the install: the strip between the bays and the edge lies in
  RimWorld's no-build edge (10 cells). _home_cells_near asks buildable cells only, the near ring and then a coarse grid
  over the open ground, nearest first.
Open, chance: sc_second_study and sc_repair_needs_ground (each passed one rehearsal and failed the next).

Rehearsal 05:28-09:25 PST (12-14) on ArchSmall: INCOMPLETE; spoiled mostly by the site: ArchSmall's main thread silent 64 s
(GAME_BROKEN frames_stopped) in three smelter runs, and thing_set_sample timed out even at 25 runs (ArchBig ran DirectSun's
rehearsals beside it; drvfs reads returned ENOMEM). ancient_factory_floor 12/12, switches_off 6/6, from_saves_of_play 2/2.
Fixed: the caravan crew fled and lay downed again with the wildlife gone: the storyteller's incidents land on the away map;
the chain now applies the journey's hold (_hold_after_load). sc_repair_needs_ground's idle colonist (2 of 3 rehearsals):
theory, a random Construction skill under the factory floor's prerequisite (not read: the mod files could not be searched
from this host); _colonist now sets Construction 10 (as JOURNEY_SKILLS) and the floor's fail names the skill.
- Read after the landing (background grep of the factory mod's TerrainDefs): VFEF_FactoryFloor has constructionSkillPrerequisite 3, costList Steel 5, research VFE_BasicFactories. The theory of 44b31b1a51 holds: a colonist rolled under 3 Construction could not build the floor.

## End of segment 1 (2026-12-14 ~10:00 PST): LEFT OPEN

Scenes over the rehearsals of 12-14: ancient_factory_floor 12/12 (twice), switches_off 6/6 (three times), from_saves_of_play
2/2 (twice), smelter_comes_home 12/12 once (00:53) and 9/12 and 3/12 later (chance and a site fault, each cause fixed but
the floor's skill, read only after the landing), wrecks_in_the_world 4/6 (the caravan; fixed 615431b6de, 8c7793bbb3,
0dc928329e, 44b31b1a51, none yet seen live together).
The gate is shut by work outside this item: the art run f7c7caf378 (07:18) redrew the Kludged psychic emanator with no art
judge's record, so T_ONBOARDING_COMPLETE (pictures_judged) reads red; filed
RIMMANDRAKE_JUDGE_KLUDGED_EMANATOR_REDRAW_BEFORE_THE_RANGE_GATE (outcome check: that selftest).
Next, once that selftest is green: restamp (python3 src/RimMandrake/Utils/scratch_clone.py shape . --full; python3
src/RimMandrake/rimflow/maturation.py certificate WreckedMachines --run; ... red-seen WreckedMachines --replay), then
bash /mnt/d/ClaudeWork/rimmandrake/scratch/wm_port3/take_first_free.sh (it restamps itself when the gate reads not OPEN,
copies the two play saves to ArchSmall, and rehearses: python3 src/RimMandrake/Utils/range_live.py rehearse WreckedMachines
--game <free game> --speed Ultrafast). Read each scene; fix what reads FAIL or UNMEASURED. Rehearse on a quiet host: a
DirectSun rehearsal on ArchBig beside it made ArchSmall's main thread go silent 64 s (GAME_BROKEN).
Still owed by the spec: the count of scenes before and after in the port's record (3 scenarios in the live plan of
2026-12-11, 5 range scenes now: smelter_comes_home, wrecks_in_the_world, ancient_factory_floor, switches_off,
from_saves_of_play, covering the same 27 runs), and the polish lines 73/78/79/88 of
design/concepts/WreckedMachines/version/polish.md (second planted faults on live looks: they need a game).
