# Ignition 0.1.0 walk brief

written_by: program

## What to open

Open save `IGNITION_0.1.0_WALK_LABELLED`.

Grid key (x, z, width, height)

| mod | station | name | cells (x, z, w, h) |
|---|---|---|---|
| Ignition | 1 | Whole fire | 113, 1, 40, 30 |
| Ignition | 2 | Plumes | 1, 1, 40, 32 |
| Ignition | 3 | Ash | 65, 1, 24, 26 |
| Ignition | 4 | Red sky | 65, 55, 30, 20 |

## What changed since his last look

No changes listed in the version record.

## Known, not fixed: you need not report these

- Checks without a current passing row: `sc_breathing`.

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
