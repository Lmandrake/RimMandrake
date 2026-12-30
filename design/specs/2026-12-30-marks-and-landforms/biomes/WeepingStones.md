# The Weeping Stones (`RM_WeepingStones`): what folds into its map generator

A hand-over page of the plan `design/specs/2026-12-30-marks-and-landforms/PLAN.md`, for the builder of this biome. It is made by `pages.py` from the planet of 2026-12-30; run that program again after a change of `ideas.py`.

- Tiles of this biome on the planet: 107.
- Nature pass or ecosystem report: none yet. Its row in `~/hansolo/concepts/NaturePass/BIOMES.md` gives its class and its place in the order.
- Its class in the nature pass: FULL PASS.

## What the generator makes, on some maps

The generator rolls each line below when the map is made, from the tile's number, so the same tile gives the same map on every visit. The world map says nothing of it before the landing. Where the game has a tile mutator for the thing, the generator uses that mutator (Truestore, biomes overview: use mutators as much as possible).

| what folds in | how often | what it looks like here | the kinds, with their tiles of today |
|---|---|---|---|
| Richer and poorer maps: more or fewer animals and plants, a herd's home ground, fertile soil | 1 map in 13 | The same biome, fuller or emptier: more or fewer animals and plants, one kind of animal at home on the map, a stretch of rich soil. The nature pass's law gives the range. | `AnimalHabitat` 1, `VEE_PlantLife_Overgrown` 6, `Fertile` 2 |
| Fire ground: lava, magma vents, hot springs, steam, smoke geysers, caldera | 1 map in 20 (new here) | Where heat below meets water: steam geysers and hot springs near that water, never spread evenly over the map. Lava in pools and flows and vents that throw fire only in a volcanic crater (the Forge). The Truestore page `design/truestore/geysers_and_vents.md` has this biome's row. | none today |

How often is today's share of the biome's tiles, so the planet keeps the variety that it has; "every map" is set by hand where the thing is the place itself. A builder may change a number with a reason.

## Notes for the builder

- Water is this biome: every map has its pools, made by the biome's own oasis maker (`RM_TileMutatorWorker_Oasis`). No oasis mark stands on the world map here; 105 of the 107 tiles carry one today.
- Fire ground here is the hot seep oasis: near a volcano, on open flat ground, the pool is warmed from below and steam geysers may stand by it. No other water here steams (Truestore).

## What leaves this biome's tiles

- `Oasis` 105: it folds into this biome: the generator makes it, and the world map shows no mark of it.
- `VEE_Cenotes` 14: it is not at home here (its homes: the Rot).
- `MixedBiome` 4: dropped. It mixes the plants and animals of the next biome into the map. Each biome's life is being ordered by its own pass, and two of the neighbours on this planet do not even share a chemistry. 326 tiles.
- `WildTropicalPlants` 4: dropped. Each biome's plants are its own roster, made by the nature pass. These 516 marks add cotton, cocoa, oaks and cacti of the base game.
- `Cavern` 1: a called-out mark; the plan places 0 on this biome's tiles (`called_out_tiles.csv`).
- `InsectMegahive` 1: it is not at home here (its homes: the Fever Wood, the Miasma, the Greentide).
- `WildPlants` 1: dropped. Each biome's plants are its own roster, made by the nature pass. These 516 marks add cotton, cocoa, oaks and cacti of the base game.

## What a rule sets here

- Sea coast, by the real neighbours: bay 2, straight coast 2.
- High ground, by the heights of the neighbours: cliffs 2, mountain 3.
- Solar power by the sun's height, weather by the biome and the planet's wind and rain, pollution by his ruling: no mark.

## Called-out marks that the plan puts on this biome's tiles

Uplink 1.

Today 105 tiles of this biome show a mark on the world map; the list is `called_out_tiles.csv`.
