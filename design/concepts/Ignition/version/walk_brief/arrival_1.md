# Ignition 0.2.0 walk brief

written_by: program

## What to open

Open save `IGNITION_0.1.0_WALK_LABELLED`.

Grid key (x, z, width, height)

| mod | station | name | cells (x, z, w, h) |
|---|---|---|---|
| Ignition | 1 | Whole fire | 113, 1, 40, 30 |
| Ignition | 2 | Plumes | 1, 1, 40, 32 |
| Ignition | 3 | Ash | 65, 1, 24, 26 |
| Ignition | 4 | Red sky | 121, 55, 30, 20 |

## What changed since his last look

- Scope: version/next_version/scope_proposal_0.2.0.md
- New bars: blast_show_smoke, blast_show_soot_on_things, blast_show_soot_on_pawns, each_effect_once, foam_path_through_fire, fire_sense, incoming_fire_from_upwind, ash_storm, fire_start_mark.

## Known, not fixed: you need not report these

- Ignition 0.2.0 TO HIS EYE: 0.
- Checks without a current passing row: none recorded.

## What I noticed first

Use the grid key to find the stations in order.

## Bars and deciding checks

- `turning_wind` — sc_turning_wind
- `fire_edge` — sc_fire_edge
- `embers` — sc_embers, embers/broad_fire_throws_farther_in_held_gale
- `fire_weather` — sc_fire_weather
- `fire_orders` — sc_fire_orders
- `hot_wall` — sc_hot_wall
- `plumes` — sc_plumes
- `shelter` — sc_shelter
- `breathing` — sc_breathing
- `cover` — sc_cover
- `fan` — sc_fan
- `blast` — sc_blast
- `ash` — sc_ash
- `black` — sc_black, black/smoke_retreat_never_ends_on_unsafe_black
- `red_sun` — sc_red_sun
- `shimmer` — sc_shimmer
- `settings` — sc_settings
- `whole_fire` — sc_whole_fire
- `blast_show_smoke` — T_BLAST_SHOW_SMOKE_OFFLINE, sc_blast
- `blast_show_soot_on_things` — T_SOOT_ON_THINGS_OFFLINE, sc_blast
- `blast_show_soot_on_pawns` — T_SOOT_ON_PAWNS_OFFLINE, sc_blast
- `each_effect_once` — T_HANDOFF_CENSUS_OFFLINE, sc_each_effect_once
- `foam_path_through_fire` — T_FOAM_PATH_GATE_OFFLINE, sc_foam_path_through_fire
- `fire_sense` — T_FIRE_SENSE_OFFLINE, sc_fire_sense
- `incoming_fire_from_upwind` — T_INCOMING_FIRE_UPWIND_OFFLINE, sc_incoming_fire_upwind
- `ash_storm` — T_ASH_STORM_OFFLINE, sc_ash_storm
- `fire_start_mark` — T_FIRE_START_MARK_OFFLINE, sc_fire_start_mark
