# The Greentide (`RM_Greentide`): what folds into its map generator

A hand-over page of the plan `design/specs/2026-12-30-marks-and-landforms/PLAN.md`, for the builder of this biome. It is made by `pages.py` from the planet of 2026-12-30; run that program again after a change of `ideas.py`.

- Tiles of this biome on the planet: 237.
- Nature pass or ecosystem report: ecosystem pass of 2026-12-25: `~/hansolo/concepts/Greentide/ECOSYSTEM_PASS.md; pictures D:\ClaudeWork\art\greentide-ecosystem-2026-12-25`.
- Its class in the nature pass: FULL PASS (livings and numbers are left).

## What the generator makes, on some maps

The generator rolls each line below when the map is made, from the tile's number, so the same tile gives the same map on every visit. The world map says nothing of it before the landing. Where the game has a tile mutator for the thing, the generator uses that mutator (Truestore, biomes overview: use mutators as much as possible).

| what folds in | how often | what it looks like here | the kinds, with their tiles of today |
|---|---|---|---|
| Richer and poorer maps: more or fewer animals and plants, a herd's home ground, fertile soil | 1 map in 6 | The same biome, fuller or emptier: more or fewer animals and plants, one kind of animal at home on the map, a stretch of rich soil. The nature pass's law gives the range. | `AnimalLife_Increased` 29, `AnimalLife_Decreased` 3, `AnimalHabitat` 3, `VEE_PlantLife_Overgrown` 2, `Fertile` 3 |
| Wet ground: marsh, mud, ponds, lakes, wetland, flood plain, slow river, river island | 1 map in 2 | Open pools and a lake among the trees, marsh and mud between firm ground, a river that spreads over its banks or slows to a chain of pools, an island in the river. | `Marshy` 26, `Muddy` 3, `Pond` 2, `Lake` 1, `Wetland` 3, `VEE_FloodPlains` 53, `VEE_StagnantRivulet` 41, `RiverIsland` 21 |
| Swarm country: locusts, hive nests, more infestations, the great hive, sickness, stench | 1 map in 24 | Nests of swarming insects, locusts that come for the grass, a great hive under high ground, foul air and more sickness. | `RM_LocustPlagues` 6, `RM_SwarmHiveNests` 3, `VEE_IncreasedInfestations` 3, `InsectMegahive` 2, `VEE_IncreasedDiseases` 2, `VEE_RotstinkVents` 3 |
| Caves in the rock, cave pools | 1 map in 22 | Small caves in the rock; on some maps water stands in them. | `Caves` 1, `CaveLakes` 10 |
| Broken rock: chasm, canyons, jagged rocks, ridge, stone forest, twisted scar, crater | 1 map in 11 | A chasm, winding canyons, thin jagged ridges, one ridge that halves the map, a forest of stone spires, hills twisted by an old machine, or one crater. | `VEE_SerpentineCanyons` 19, `TerraformingScar` 2 |
| Fire ground: lava, magma vents, hot springs, steam, smoke geysers, caldera | 1 map in 50 | Where heat below meets water: steam geysers and hot springs near that water, never spread evenly over the map. Lava in pools and flows and vents that throw fire only in a volcanic crater (the Forge). The Truestore page `design/truestore/geysers_and_vents.md` has this biome's row. | `LavaCaves` 3 |

How often is today's share of the biome's tiles, so the planet keeps the variety that it has; "every map" is set by hand where the thing is the place itself. A builder may change a number with a reason.

## Notes for the builder

- His words of 2026-12-29: the oases in the jungle stood for open pools. Make open pools on some maps, with the life of a pool. The Conductor's proposal, not yet his ruling: some maps have a pool and some have none.
- Fire ground here is a rare geyser on the bank of the river, where the volcanic range is near: PROPOSED in the Truestore (geysers and vents), not his ruling.

## What leaves this biome's tiles

- `MixedBiome` 17: dropped. It mixes the plants and animals of the next biome into the map. Each biome's life is being ordered by its own pass, and two of the neighbours on this planet do not even share a chemistry. 326 tiles.
- `VEE_Cenotes` 14: it is not at home here (its homes: the Rot).
- `VEE_DeepOreRich` 12: a called-out mark; the plan places 0 on this biome's tiles (`called_out_tiles.csv`).
- `AncientRuins` 7: a called-out mark; the plan places 0 on this biome's tiles (`called_out_tiles.csv`).
- `MineralRich` 7: a called-out mark; the plan places 0 on this biome's tiles (`called_out_tiles.csv`).
- `WildTropicalPlants` 7: dropped. Each biome's plants are its own roster, made by the nature pass. These 516 marks add cotton, cocoa, oaks and cacti of the base game.
- `Stockpile` 5: a called-out mark; the plan places 1 on this biome's tiles (`called_out_tiles.csv`).
- `SunnyMutator` 5: dropped. Clear weather more often. The sun stands still: 23 of the 145 marks lie on the Rot, at the edge of night.
- `VEE_DeepOreDevoid` 5: it is not at home here (its homes: the Stillsand, the Long Shade, the Wastes, the Leaning Scrub).
- `VEE_DryRiver` 5: it is not at home here (its homes: the Wastes, the Long Shade, the Stillsand, the Leaning Scrub, the Cracked Lands).
- `WildPlants` 5: dropped. Each biome's plants are its own roster, made by the nature pass. These 516 marks add cotton, cocoa, oaks and cacti of the base game.
- `VEE_MineralDevoid` 4: it is not at home here (its homes: the Stillsand, the Long Shade, the Wastes, the Leaning Scrub).
- `AncientQuarry` 2: a called-out mark; the plan places 0 on this biome's tiles (`called_out_tiles.csv`).
- `AncientWarehouse` 2: a called-out mark; the plan places 0 on this biome's tiles (`called_out_tiles.csv`).
- `Cavern` 2: a called-out mark; the plan places 0 on this biome's tiles (`called_out_tiles.csv`).
- `Junkyard` 2: a called-out mark; the plan places 1 on this biome's tiles (`called_out_tiles.csv`).
- `AncientChemfuelRefinery` 1: a called-out mark; the plan places 0 on this biome's tiles (`called_out_tiles.csv`).
- `AncientUplink` 1: a called-out mark; the plan places 0 on this biome's tiles (`called_out_tiles.csv`).
- `ArcheanTrees` 1: dropped. Each biome's plants are its own roster, made by the nature pass. These 516 marks add cotton, cocoa, oaks and cacti of the base game.
- `VEE_AlluvialFan` 1: it is not at home here (its homes: the Wastes, the Long Shade, the Stillsand, the Leaning Scrub, the Cracked Lands).
- `VEE_Fertility_Reduced` 1: it is not at home here (its homes: the Wastes, the Long Shade, the Stillsand, the Leaning Scrub, the Cracked Lands).
- `VEE_PlantLife_Decimated` 1: it is not at home here (its homes: the Wastes, the Long Shade, the Stillsand, the Leaning Scrub, the Cracked Lands).

## What a rule sets here

- Sea coast, by the real neighbours: bay 1, peninsula 1, straight coast 10.
- High ground, by the heights of the neighbours: cliffs 1, mountain 1, valley 3.
- River marks, by the river links: Headwater 1, River 154, RiverConfluence 7, RiverDelta 3.
- Solar power by the sun's height, weather by the biome and the planet's wind and rain, pollution by his ruling: no mark.

## Called-out marks that the plan puts on this biome's tiles

Junk field 1, Old garrison 1, Old vault 1.

Today 55 tiles of this biome show a mark on the world map; the list is `called_out_tiles.csv`.
