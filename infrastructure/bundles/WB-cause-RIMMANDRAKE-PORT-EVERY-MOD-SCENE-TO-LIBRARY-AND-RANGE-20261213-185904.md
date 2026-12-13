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
