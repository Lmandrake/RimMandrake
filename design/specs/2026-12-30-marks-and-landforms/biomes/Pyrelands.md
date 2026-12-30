# The Pyrelands (`RM_Pyrelands`): what folds into its map generator

A hand-over page of the plan `design/specs/2026-12-30-marks-and-landforms/PLAN.md`, for the builder of this biome. It is made by `pages.py` from the planet of 2026-12-30; run that program again after a change of `ideas.py`.

- Tiles of this biome on the planet: 213.
- Nature pass or ecosystem report: none yet. Its row in `~/hansolo/concepts/NaturePass/BIOMES.md` gives its class and its place in the order.
- Its class in the nature pass: LEAVE.

## What the generator makes, on some maps

The generator rolls each line below when the map is made, from the tile's number, so the same tile gives the same map on every visit. The world map says nothing of it before the landing. Where the game has a tile mutator for the thing, the generator uses that mutator (Truestore, biomes overview: use mutators as much as possible).

| what folds in | how often | what it looks like here | the kinds, with their tiles of today |
|---|---|---|---|
| Richer and poorer maps: more or fewer animals and plants, a herd's home ground, fertile soil | 1 map in 11 | The same biome, fuller or emptier: more or fewer animals and plants, one kind of animal at home on the map, a stretch of rich soil. The nature pass's law gives the range. | `AnimalLife_Increased` 8, `AnimalLife_Decreased` 5, `AnimalHabitat` 2, `VEE_PlantLife_Overgrown` 5, `VEE_NoTrees` 4 |
| Caves in the rock, cave pools | 1 map in 50 | Small caves in the rock; on some maps water stands in them. | `Caves` 2 |
| Broken rock: chasm, canyons, jagged rocks, ridge, stone forest, twisted scar, crater | 1 map in 11 | A chasm, winding canyons, thin jagged ridges, one ridge that halves the map, a forest of stone spires, hills twisted by an old machine, or one crater. | `TerraformingScar` 19 |

How often is today's share of the biome's tiles, so the planet keeps the variety that it has; "every map" is set by hand where the thing is the place itself. A builder may change a number with a reason.

## What leaves this biome's tiles

- `Oasis` 28: a called-out mark; the plan places 1 on this biome's tiles (`called_out_tiles.csv`).
- `Marshy` 17: it is not at home here (its homes: the Greentide, the Webwork, the Fever Wood, the Miasma, the Rot, the Contagion).
- `AncientRuins` 14: a called-out mark; the plan places 1 on this biome's tiles (`called_out_tiles.csv`).
- `SunnyMutator` 14: dropped. Clear weather more often. The sun stands still: 23 of the 145 marks lie on the Rot, at the edge of night.
- `VEE_FloodPlains` 14: it is not at home here (its homes: the Greentide, the Webwork, the Fever Wood, the Miasma, the Rot, the Contagion).
- `MixedBiome` 13: dropped. It mixes the plants and animals of the next biome into the map. Each biome's life is being ordered by its own pass, and two of the neighbours on this planet do not even share a chemistry. 326 tiles.
- `MineralRich` 11: a called-out mark; the plan places 0 on this biome's tiles (`called_out_tiles.csv`).
- `Dunes` 7: it is not at home here (its homes: the Stillsand, the Long Shade, the Wastes).
- `DryGround` 6: it is not at home here (its homes: the Wastes, the Long Shade, the Stillsand, the Leaning Scrub, the Cracked Lands).
- `Junkyard` 6: a called-out mark; the plan places 1 on this biome's tiles (`called_out_tiles.csv`).
- `VEE_DeepOreDevoid` 5: it is not at home here (its homes: the Stillsand, the Long Shade, the Wastes, the Leaning Scrub).
- `VEE_DeepOreRich` 5: a called-out mark; the plan places 0 on this biome's tiles (`called_out_tiles.csv`).
- `VEE_MineralDevoid` 5: it is not at home here (its homes: the Stillsand, the Long Shade, the Wastes, the Leaning Scrub).
- `Stockpile` 4: a called-out mark; the plan places 0 on this biome's tiles (`called_out_tiles.csv`).
- `VEE_SaltPlains` 4: it is not at home here (its homes: the Wastes, the Long Shade, the Stillsand, the Leaning Scrub, the Cracked Lands).
- `AncientUplink` 3: a called-out mark; the plan places 1 on this biome's tiles (`called_out_tiles.csv`).
- `DryLake` 2: it is not at home here (its homes: the Wastes, the Long Shade, the Stillsand, the Leaning Scrub, the Cracked Lands).
- `Sandy` 2: it is not at home here (its homes: the Stillsand, the Long Shade, the Wastes).
- `VEE_Cenotes` 2: it is not at home here (its homes: the Rot).
- `ArcheanTrees` 1: dropped. Each biome's plants are its own roster, made by the nature pass. These 516 marks add cotton, cocoa, oaks and cacti of the base game.
- `Pond` 1: it is not at home here (its homes: the Greentide, the Webwork, the Fever Wood, the Miasma, the Rot, the Contagion).
- `SteamGeysers_Increased` 1: it is not at home here (its homes: the Forge, the Scald, the Weeping Stones, the Greentide, the Webwork).
- `VEE_DryRiver` 1: it is not at home here (its homes: the Wastes, the Long Shade, the Stillsand, the Leaning Scrub, the Cracked Lands).
- `VEE_RedDesert` 1: it is not at home here (its homes: the Stillsand, the Long Shade, the Wastes).
- `VEE_RedDesertPlants` 1: dropped. Each biome's plants are its own roster, made by the nature pass. These 516 marks add cotton, cocoa, oaks and cacti of the base game.
- `VEE_ResurgentCaldera` 1: it is not at home here (its homes: the Forge, the Scald, the Weeping Stones, the Greentide, the Webwork).
- `VEE_StagnantRivulet` 1: it is not at home here (its homes: the Greentide, the Webwork, the Fever Wood, the Miasma, the Rot, the Contagion).
- `WildPlants` 1: dropped. Each biome's plants are its own roster, made by the nature pass. These 516 marks add cotton, cocoa, oaks and cacti of the base game.
- `WildTropicalPlants` 1: dropped. Each biome's plants are its own roster, made by the nature pass. These 516 marks add cotton, cocoa, oaks and cacti of the base game.

## What a rule sets here

- Solar power by the sun's height, weather by the biome and the planet's wind and rain, pollution by his ruling: no mark.

## Called-out marks that the plan puts on this biome's tiles

Junk field 1, Oasis 1, Ruins 1, Uplink 1.

Today 73 tiles of this biome show a mark on the world map; the list is `called_out_tiles.csv`.
