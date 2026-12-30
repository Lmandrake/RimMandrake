# The Forge (`RM_TheForge`): what folds into its map generator

A hand-over page of the plan `design/specs/2026-12-30-marks-and-landforms/PLAN.md`, for the builder of this biome. It is made by `pages.py` from the planet of 2026-12-30; run that program again after a change of `ideas.py`.

- Tiles of this biome on the planet: 44.
- Nature pass or ecosystem report: none yet. Its row in `~/hansolo/concepts/NaturePass/BIOMES.md` gives its class and its place in the order.
- Its class in the nature pass: LIGHT PASS.

## What the generator makes, on some maps

The generator rolls each line below when the map is made, from the tile's number, so the same tile gives the same map on every visit. The world map says nothing of it before the landing. Where the game has a tile mutator for the thing, the generator uses that mutator (Truestore, biomes overview: use mutators as much as possible).

| what folds in | how often | what it looks like here | the kinds, with their tiles of today |
|---|---|---|---|
| Richer and poorer maps: more or fewer animals and plants, a herd's home ground, fertile soil | 1 map in 7 | The same biome, fuller or emptier: more or fewer animals and plants, one kind of animal at home on the map, a stretch of rich soil. The nature pass's law gives the range. | `AnimalLife_Increased` 6 |
| Caves in the rock, cave pools | 1 map in 4 | Small caves in the rock; on some maps water stands in them. | `Caves` 5, `CaveLakes` 7 |
| Fire ground: lava, magma vents, hot springs, steam, smoke geysers, caldera | every map | Where heat below meets water: steam geysers and hot springs near that water, never spread evenly over the map. Lava in pools and flows and vents that throw fire only in a volcanic crater (the Forge). The Truestore page `design/truestore/geysers_and_vents.md` has this biome's row. | `LavaFlow` 3, `LavaLake` 1, `LavaCrater` 1, `RM_MagmaticQuagmire` 3, `RM_MagmaVents` 5, `RM_GeothermalHotspots` 8, `VEE_SmokeVents` 3 |

How often is today's share of the biome's tiles, so the planet keeps the variety that it has; "every map" is set by hand where the thing is the place itself. A builder may change a number with a reason.

## Notes for the builder

- The densest steam on the planet, and the only biome with magma vents and open lava (Truestore, geysers and vents).

## What leaves this biome's tiles

- `MineralRich` 12: a called-out mark; the plan places 0 on this biome's tiles (`called_out_tiles.csv`).
- `VEE_DeepOreRich` 3: a called-out mark; the plan places 0 on this biome's tiles (`called_out_tiles.csv`).
- `VEE_ToxicVents` 3: it is not at home here (its homes: the Rust Cathedral, the Warscar, the Cauldron).

## What a rule sets here

- Sea coast, by the real neighbours: straight coast 6.
- High ground, by the heights of the neighbours: hollow 3, mountain 41.
- Solar power by the sun's height, weather by the biome and the planet's wind and rain, pollution by his ruling: no mark.

## Called-out marks that the plan puts on this biome's tiles

None.

Today 7 tiles of this biome show a mark on the world map; the list is `called_out_tiles.csv`.
