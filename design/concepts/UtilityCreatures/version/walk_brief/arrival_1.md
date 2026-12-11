# UtilityCreatures 0.1.0 walk brief

written_by: program

## What to open

Open save `UtilityCreatures_0.1.0_walk_v6`.

Grid key (x, z, width, height)

| mod | station | name | cells (x, z, w, h) |
|---|---|---|---|
| UtilityCreatures | 1 | Clear trees | 70, 123, 10, 10 |
| UtilityCreatures | 2 | Dig a pit | 86, 123, 8, 5 |
| UtilityCreatures | 3 | Refused at the drag | 94, 123, 6, 5 |
| UtilityCreatures | 4 | The button and the Animals tab | 73, 117, 15, 5 |
| UtilityCreatures | 5 | Left to nature AFTER | 146, 106, 39, 39 |
| UtilityCreatures | 6 | Left to nature START | 146, 36, 39, 39 |
| UtilityCreatures | 7 | Mod Settings | 81, 110, 9, 4 |

## What changed since his last look

No changes listed in the version record.

## Known, not fixed: you need not report these

- UtilityCreatures 0.1.0 TO HIS EYE: 0.
- Checks without a current passing row: none recorded.

## What I noticed first

Use the grid key to find the stations in order.

## Bars and deciding checks

- `inv_drag_command_one_area` — sc_command_yard
- `inv_refuse_at_click` — sc_command_yard, T_ORDER_KERNEL
- `inv_interrupted_dropped` — sc_command_yard, T_ORDER_KERNEL, T_COMMAND_THINK_ORDER, T_COMMAND_OVER_FORCED_WAIT
- `inv_exceptional_at_task` — sc_command_yard
- `inv_digger_ordered_pit` — sc_command_yard, T_COMMAND_LEAVES_PEN, T_COMMAND_THINK_ORDER, T_COMMAND_OVER_FORCED_WAIT, T_DIG_STANDS_BESIDE
- `inv_digger_own_digging` — sc_left_to_nature, T_NATURE_KERNEL
- `inv_cutter_ordered_cut` — sc_command_yard, T_STUMPS_NOT_TREES, T_COMMAND_LEAVES_PEN, T_COMMAND_THINK_ORDER, T_COMMAND_OVER_FORCED_WAIT
- `inv_cutter_own_behaviour` — sc_left_to_nature, T_NATURE_KERNEL, T_STUMPS_NOT_TREES
- `inv_training_directs` — sc_command_yard, T_GIZMO_RULE
- `inv_mod_settings` — T_SETTINGS_SWITCHES, LIVE_SETTINGS_PAGE
- `inv_droid_orders` — T_OUT_STAYS_OUT
- `inv_shovel_for_animals` — T_OUT_STAYS_OUT
- `inv_standing_area_or_queue` — T_OUT_STAYS_OUT, T_ORDER_KERNEL
- `inv_feller_replants` — sc_left_to_nature, T_NATURE_KERNEL, T_STUMPS_NOT_TREES
- `inv_digger_backfills` — sc_left_to_nature, T_NATURE_KERNEL
- `inv_pen_contains_habit` — sc_left_to_nature, T_NATURE_KERNEL
- `inv_two_new_species` — sc_command_yard
- `two_beasts` — sc_command_yard
- `trained_command` — sc_command_yard, T_GIZMO_RULE
- `clear_trees` — sc_command_yard, T_STUMPS_NOT_TREES, T_COMMAND_LEAVES_PEN, T_COMMAND_THINK_ORDER, T_COMMAND_OVER_FORCED_WAIT
- `dig_pit` — sc_command_yard, T_COMMAND_LEAVES_PEN, T_COMMAND_THINK_ORDER, T_COMMAND_OVER_FORCED_WAIT, T_DIG_STANDS_BESIDE
- `refused_at_drag` — sc_command_yard, T_ORDER_KERNEL
- `given_up` — sc_command_yard, T_ORDER_KERNEL, T_COMMAND_THINK_ORDER, T_COMMAND_OVER_FORCED_WAIT
- `digger_nature` — sc_left_to_nature, T_NATURE_KERNEL
- `feller_nature` — sc_left_to_nature, T_NATURE_KERNEL, T_STUMPS_NOT_TREES, T_NATURE_URGE_WAITS
- `pen_holds` — sc_left_to_nature, T_NATURE_KERNEL
- `settings` — T_SETTINGS_SWITCHES, LIVE_SETTINGS_PAGE
- `whole_utility` — sc_whole_season, T_COMMAND_LEAVES_PEN, T_COMMAND_THINK_ORDER, T_COMMAND_OVER_FORCED_WAIT, T_DIG_STANDS_BESIDE
