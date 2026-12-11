# Live plan: UtilityCreatures 0.1.0

The smallest set of dense scenarios that decides every locked bar, written after the build and the offline tests are complete and before any live test (`CLAUDE.md` §The test is built with the item; the live tests come last). One scenario stages one place where many bars act at the same time. Every PASS and FAIL reading is written before the run.

version: 0.1.0

## Scenarios

| scenario | runs | bars | PASS reads | FAIL reads |
|---|---|---|---|---|
| command_yard | sc_command_yard, T_SPEED_READING | inv_two_new_species, two_beasts, inv_training_directs, trained_command, inv_drag_command_one_area, inv_cutter_ordered_cut, clear_trees, inv_digger_ordered_pit, dig_pit, inv_exceptional_at_task, inv_refuse_at_click, refused_at_drag, inv_interrupted_dropped, given_up | Both working species defs load and tame; RM_Train_DigPit and RM_Train_ClearTrees sit after Obedience on the Animals tab for their own species only (not Megavole/Muffalo); gizmo shows only on trained beasts; invalid bare-ground and mixed soil+tile drags return RejectInput immediately with 0 cells stored; penned feller leaves pen, clears all 4 trees leaving bush/grass/chunk/wall untouched, yields wood, and finishes in <= 0.5x skill-20 colonist time; digger digs a level footprint across home area one level down, digs the shallow square of an uneven pair level with the deep one and no deeper, has a drag over a lone square already at the colonist depth refused whole, with spoil and no shovel in <= 0.5x colonist time; mid-job hunger drops command with readable give-up text and no auto-resume; save/load mid-clearing continues to finish; zero log errors. | Missing def or Odyssey Dig present; gizmo shown on untrained animal or Megavole; bare-ground or mixed soil+tile drag accepted or refused silently; feller cuts non-tree plants/wall or stops after one tree; digger leaves shallow/fake terrain or skips home-area cell or fails speed ratio > 0.5x; hungry digger resumes silently or leaves no give-up text; reload drops active clearing; any UtilityCreatures exception in Player.log. |
| left_to_nature | sc_left_to_nature, T_RATE_READING | inv_digger_own_digging, digger_nature, inv_digger_backfills, inv_cutter_own_behaviour, feller_nature, inv_feller_replants, inv_pen_contains_habit, pen_holds | Over 2 game days at shipped defaults: loose digger digs own pit steps strictly outside home area, mines natural rock, and refills pit-with-spoil by 1 level while consuming spoil from the heap (leaving spoil-less pit untouched); loose feller fells trees in and out of home area and leaves saplings only of felled kinds on growable soil (never sand, never unreachable kind); every changed cell/thing and animal inspect line carries the trace (no letter); penned digger on stone tiles with built walls and penned feller in treeless pen record 0 acts while loose controls act >= 1 time; each animal's own-work time share < 0.10 (C_RATE); switching natures off yields 0 further acts; zero log errors. | Loose digger digs own pit inside home area or refills spoil-less pit or fails to consume spoil; loose feller plants on sand or plants an unfelled tree kind; missing trace on cell/thing or animal; tiled-pen digger or treeless-pen feller acts outside fence; loose control records 0 acts or time share >= 0.10; nature still acts with switch off; any UtilityCreatures exception in Player.log. |
| whole_season | sc_whole_season, T_LOG_CLEAN | whole_utility | Both trained beasts complete Order 1 (clear trees then dig pit), survive autosave/reload cleanly, complete reversed Order 2 (pit first then clear trees), natures act within bounds on both sides of save, every changed cell is ordered or traced, and Player.log stays clean throughout. | Either order fails to complete or behaves differently after reload; autosave throws or drops command/memory state; nature escapes bounds; any UtilityCreatures exception in Player.log. |
| settings_page | LIVE_SETTINGS_PAGE | inv_mod_settings, settings | Mod Settings page reports all 6 settings at shipped defaults (commandsEnabled=True, diggerNatureEnabled=True, fellerNatureEnabled=True, frequencies=1, commandWorkSpeedMultiplier=1); switching all three feature toggles off ticks 500 ticks with zero log errors; restoring defaults returns all 6 values cleanly. | Any setting missing or default differs from shipped behaviour; switching all features off throws errors or breaks load/tick; restore fails to put defaults back. |

## Matrix

| bar | decided by |
|---|---|
| inv_drag_command_one_area | command_yard |
| inv_refuse_at_click | command_yard, offline: T_ORDER_KERNEL |
| inv_interrupted_dropped | command_yard, offline: T_ORDER_KERNEL |
| inv_exceptional_at_task | command_yard |
| inv_digger_ordered_pit | command_yard |
| inv_digger_own_digging | left_to_nature, offline: T_NATURE_KERNEL |
| inv_cutter_ordered_cut | command_yard |
| inv_cutter_own_behaviour | left_to_nature, offline: T_NATURE_KERNEL |
| inv_training_directs | command_yard, offline: T_GIZMO_RULE |
| inv_mod_settings | settings_page, offline: T_SETTINGS_SWITCHES |
| inv_droid_orders | offline: T_OUT_STAYS_OUT |
| inv_shovel_for_animals | offline: T_OUT_STAYS_OUT |
| inv_standing_area_or_queue | offline: T_OUT_STAYS_OUT, offline: T_ORDER_KERNEL |
| inv_feller_replants | left_to_nature, offline: T_NATURE_KERNEL |
| inv_digger_backfills | left_to_nature, offline: T_NATURE_KERNEL |
| inv_pen_contains_habit | left_to_nature, offline: T_NATURE_KERNEL |
| inv_two_new_species | command_yard |
| two_beasts | command_yard |
| trained_command | command_yard, offline: T_GIZMO_RULE |
| clear_trees | command_yard |
| dig_pit | command_yard |
| refused_at_drag | command_yard, offline: T_ORDER_KERNEL |
| given_up | command_yard, offline: T_ORDER_KERNEL |
| digger_nature | left_to_nature, offline: T_NATURE_KERNEL |
| feller_nature | left_to_nature, offline: T_NATURE_KERNEL |
| pen_holds | left_to_nature, offline: T_NATURE_KERNEL |
| settings | settings_page, offline: T_SETTINGS_SWITCHES |
| whole_utility | whole_season |
