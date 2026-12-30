# The Scald (`RM_TheScald`): what folds into its map generator

A hand-over page of the plan `design/specs/2026-12-30-marks-and-landforms/PLAN.md`, for the builder of this biome. It is made by `pages.py` from the planet of 2026-12-30; run that program again after a change of `ideas.py`.

- Tiles of this biome on the planet: 312.
- Nature pass or ecosystem report: sea floor repair of 2026-12-29, no nature pass: `~/hansolo/concepts/NaturePass/SEAS_2026-12-29.md`.
- Its class in the nature pass: LIGHT PASS.

## What the generator makes, on some maps

The generator rolls each line below when the map is made, from the tile's number, so the same tile gives the same map on every visit. The world map says nothing of it before the landing. Where the game has a tile mutator for the thing, the generator uses that mutator (Truestore, biomes overview: use mutators as much as possible).

| what folds in | how often | what it looks like here | the kinds, with their tiles of today |
|---|---|---|---|
| Richer and poorer maps: more or fewer animals and plants, a herd's home ground, fertile soil | 1 map in 24 | The same biome, fuller or emptier: more or fewer animals and plants, one kind of animal at home on the map, a stretch of rich soil. The nature pass's law gives the range. | `AnimalLife_Increased` 13 |
| Fire ground: lava, magma vents, hot springs, steam, smoke geysers, caldera | 1 map in 10 | Where heat below meets water: steam geysers and hot springs near that water, never spread evenly over the map. Lava in pools and flows and vents that throw fire only in a volcanic crater (the Forge). The Truestore page `design/truestore/geysers_and_vents.md` has this biome's row. | `SteamGeysers_Increased` 30 |
| The machine city's own: derelict clusters, ship chunks, spacer parts, sour lakes and canals | 1 map in 7 | Dead machine clusters, chunks of a fallen ship, old parts in the rock, and water that is sour or poisoned. | `VEE_SulfuricLake` 31, `ToxicLake` 14 |

How often is today's share of the biome's tiles, so the planet keeps the variety that it has; "every map" is set by hand where the thing is the place itself. A builder may change a number with a reason.

## Notes for the builder

- The sour and toxic lakes and the steam are the floor's own vent fields (world definition 13.5): the floor's generator makes them by the distance to the shore and to the Forge.

## What leaves this biome's tiles

- `MineralRich` 1: a called-out mark; the plan places 0 on this biome's tiles (`called_out_tiles.csv`).

## What a rule sets here

- Solar power by the sun's height, weather by the biome and the planet's wind and rain, pollution by his ruling: no mark.

## Called-out marks that the plan puts on this biome's tiles

None.

Today 1 tiles of this biome show a mark on the world map; the list is `called_out_tiles.csv`.
