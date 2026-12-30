# The Webwork (`RM_Webwork`): what folds into its map generator

A hand-over page of the plan `design/specs/2026-12-30-marks-and-landforms/PLAN.md`, for the builder of this biome. It is made by `pages.py` from the planet of 2026-12-30; run that program again after a change of `ideas.py`.

- Tiles of this biome on the planet: 91.
- Nature pass or ecosystem report: none yet. Its row in `~/hansolo/concepts/NaturePass/BIOMES.md` gives its class and its place in the order.
- Its class in the nature pass: LIGHT PASS.

## What the generator makes, on some maps

The generator rolls each line below when the map is made, from the tile's number, so the same tile gives the same map on every visit. The world map says nothing of it before the landing. Where the game has a tile mutator for the thing, the generator uses that mutator (Truestore, biomes overview: use mutators as much as possible).

| what folds in | how often | what it looks like here | the kinds, with their tiles of today |
|---|---|---|---|
| Richer and poorer maps: more or fewer animals and plants, a herd's home ground, fertile soil | 1 map in 4 | The same biome, fuller or emptier: more or fewer animals and plants, one kind of animal at home on the map, a stretch of rich soil. The nature pass's law gives the range. | `AnimalLife_Increased` 20, `AnimalHabitat` 1, `Fertile` 1 |
| Wet ground: marsh, mud, ponds, lakes, wetland, flood plain, slow river, river island | 1 map in 2 | Open pools and a lake among the trees, marsh and mud between firm ground, a river that spreads over its banks or slows to a chain of pools, an island in the river. | `Marshy` 32, `LakeWithIsland` 1, `VEE_FloodPlains` 19, `VEE_StagnantRivulet` 1 |
| Caves in the rock, cave pools | 1 map in 23 | Small caves in the rock; on some maps water stands in them. | `Caves` 2, `CaveLakes` 2 |
| Fire ground: lava, magma vents, hot springs, steam, smoke geysers, caldera | 1 map in 50 | Where heat below meets water: steam geysers and hot springs near that water, never spread evenly over the map. Lava in pools and flows and vents that throw fire only in a volcanic crater (the Forge). The Truestore page `design/truestore/geysers_and_vents.md` has this biome's row. | `LavaCaves` 1 |

How often is today's share of the biome's tiles, so the planet keeps the variety that it has; "every map" is set by hand where the thing is the place itself. A builder may change a number with a reason.

## Notes for the builder

- Open pools as in the Greentide: his words of 2026-12-29 on the oases of the jungle.
- Fire ground here is a few warm pools and no geyser: PROPOSED in the Truestore (geysers and vents), not his ruling.

## What leaves this biome's tiles

- `MixedBiome` 10: dropped. It mixes the plants and animals of the next biome into the map. Each biome's life is being ordered by its own pass, and two of the neighbours on this planet do not even share a chemistry. 326 tiles.
- `VEE_DryRiver` 6: it is not at home here (its homes: the Wastes, the Long Shade, the Stillsand, the Leaning Scrub, the Cracked Lands).
- `AncientRuins` 5: a called-out mark; the plan places 0 on this biome's tiles (`called_out_tiles.csv`).
- `MineralRich` 5: a called-out mark; the plan places 1 on this biome's tiles (`called_out_tiles.csv`).
- `SunnyMutator` 3: dropped. Clear weather more often. The sun stands still: 23 of the 145 marks lie on the Rot, at the edge of night.
- `Junkyard` 2: a called-out mark; the plan places 0 on this biome's tiles (`called_out_tiles.csv`).
- `VEE_Cenotes` 2: it is not at home here (its homes: the Rot).
- `VEE_DeepOreDevoid` 2: it is not at home here (its homes: the Stillsand, the Long Shade, the Wastes, the Leaning Scrub).
- `VEE_DeepOreRich` 2: a called-out mark; the plan places 1 on this biome's tiles (`called_out_tiles.csv`).
- `VEE_MineralDevoid` 2: it is not at home here (its homes: the Stillsand, the Long Shade, the Wastes, the Leaning Scrub).
- `ArcheanTrees` 1: dropped. Each biome's plants are its own roster, made by the nature pass. These 516 marks add cotton, cocoa, oaks and cacti of the base game.
- `Cavern` 1: a called-out mark; the plan places 0 on this biome's tiles (`called_out_tiles.csv`).
- `Dunes` 1: it is not at home here (its homes: the Stillsand, the Long Shade, the Wastes).
- `PlantGrove` 1: dropped. Each biome's plants are its own roster, made by the nature pass. These 516 marks add cotton, cocoa, oaks and cacti of the base game.
- `Stockpile` 1: a called-out mark; the plan places 0 on this biome's tiles (`called_out_tiles.csv`).
- `WildTropicalPlants` 1: dropped. Each biome's plants are its own roster, made by the nature pass. These 516 marks add cotton, cocoa, oaks and cacti of the base game.

## What a rule sets here

- Sea coast, by the real neighbours: straight coast 2.
- High ground, by the heights of the neighbours: mountain 1, valley 1.
- Solar power by the sun's height, weather by the biome and the planet's wind and rain, pollution by his ruling: no mark.

## Called-out marks that the plan puts on this biome's tiles

Rich lode 1.

Today 24 tiles of this biome show a mark on the world map; the list is `called_out_tiles.csv`.
