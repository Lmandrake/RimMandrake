# The Rot (`RM_TheRot`): what folds into its map generator

A hand-over page of the plan `design/specs/2026-12-30-marks-and-landforms/PLAN.md`, for the builder of this biome. It is made by `pages.py` from the planet of 2026-12-30; run that program again after a change of `ideas.py`.

- Tiles of this biome on the planet: 2731.
- Nature pass or ecosystem report: ecosystem pass of 2026-12-25: `~/hansolo/concepts/TheRot/ECOSYSTEM_PASS.md; pictures D:\ClaudeWork\art\therot-ecosystem-2026-12-25`.
- Its class in the nature pass: FULL PASS, second.

## What the generator makes, on some maps

The generator rolls each line below when the map is made, from the tile's number, so the same tile gives the same map on every visit. The world map says nothing of it before the landing. Where the game has a tile mutator for the thing, the generator uses that mutator (Truestore, biomes overview: use mutators as much as possible).

| what folds in | how often | what it looks like here | the kinds, with their tiles of today |
|---|---|---|---|
| Richer and poorer maps: more or fewer animals and plants, a herd's home ground, fertile soil | 1 map in 10 | The same biome, fuller or emptier: more or fewer animals and plants, one kind of animal at home on the map, a stretch of rich soil. The nature pass's law gives the range. | `AnimalLife_Increased` 62, `AnimalLife_Decreased` 54, `AnimalHabitat` 66, `PlantLife_Increased` 14, `VEE_PlantLife_Overgrown` 51, `Fertile` 83 |
| The Rot's ground: mould in the air, spores to eat, mycelium, sinkhole pools | every map | Round sinkhole pools in the mat, a mould haze over the map, patches of glowing mycelium, and spores that a collector can gather. | `RM_MoldyEnvironment` 37, `RM_EdibleAirborneMicrofungi` 29, `VEE_Mycelium` 67, `VEE_Cenotes` 289, `VEE_Sinkholes` 24 |
| Wet ground: marsh, mud, ponds, lakes, wetland, flood plain, slow river, river island | 1 map in 30 | Open pools and a lake among the trees, marsh and mud between firm ground, a river that spreads over its banks or slows to a chain of pools, an island in the river. | `Muddy` 40, `Pond` 5, `Lake` 11, `LakeWithIsland` 10, `LakeWithIslands` 7, `Wetland` 16, `VEE_StagnantRivulet` 4 |
| Caves in the rock, cave pools | 1 map in 26 | Small caves in the rock; on some maps water stands in them. | `Caves` 83, `CaveLakes` 21, `UndergroundCave` 3 |
| Broken rock: chasm, canyons, jagged rocks, ridge, stone forest, twisted scar, crater | 1 map in 44 | A chasm, winding canyons, thin jagged ridges, one ridge that halves the map, a forest of stone spires, hills twisted by an old machine, or one crater. | `Chasm` 8, `VEE_SerpentineCanyons` 4, `VEE_JaggedRocks` 3, `VEE_RockRidge` 7, `VEE_StoneForest` 3, `TerraformingScar` 28, `VEE_MeteorCrater` 9 |
| The kind of a beach: gravel | 1 map in 50 | The beach is gravel and round stones, not sand. | `VEE_GravelBeach` 4 |

How often is today's share of the biome's tiles, so the planet keeps the variety that it has; "every map" is set by hand where the thing is the place itself. A builder may change a number with a reason.

## What leaves this biome's tiles

- `VEE_DeepOreDevoid` 76: it is not at home here (its homes: the Stillsand, the Long Shade, the Wastes, the Leaning Scrub).
- `VEE_MineralDevoid` 76: it is not at home here (its homes: the Stillsand, the Long Shade, the Wastes, the Leaning Scrub).
- `MineralRich` 62: a called-out mark; the plan places 1 on this biome's tiles (`called_out_tiles.csv`).
- `MixedBiome` 55: dropped. It mixes the plants and animals of the next biome into the map. Each biome's life is being ordered by its own pass, and two of the neighbours on this planet do not even share a chemistry. 326 tiles.
- `Cavern` 52: a called-out mark; the plan places 5 on this biome's tiles (`called_out_tiles.csv`).
- `Stockpile` 45: a called-out mark; the plan places 2 on this biome's tiles (`called_out_tiles.csv`).
- `VEE_SaltPlains` 34: it is not at home here (its homes: the Wastes, the Long Shade, the Stillsand, the Leaning Scrub, the Cracked Lands).
- `DryGround` 26: it is not at home here (its homes: the Wastes, the Long Shade, the Stillsand, the Leaning Scrub, the Cracked Lands).
- `SunnyMutator` 23: dropped. Clear weather more often. The sun stands still: 23 of the 145 marks lie on the Rot, at the edge of night.
- `AncientUplink` 18: a called-out mark; the plan places 2 on this biome's tiles (`called_out_tiles.csv`).
- `LavaCaves` 18: it is not at home here (its homes: the Forge, the Scald, the Weeping Stones, the Greentide, the Webwork).
- `AncientRuins` 16: a called-out mark; the plan places 3 on this biome's tiles (`called_out_tiles.csv`).
- `ArcheanTrees` 14: dropped. Each biome's plants are its own roster, made by the nature pass. These 516 marks add cotton, cocoa, oaks and cacti of the base game.
- `VEE_QuicksandPits` 8: it is not at home here (its homes: the Stillsand, the Long Shade, the Wastes).
- `Junkyard` 7: a called-out mark; the plan places 4 on this biome's tiles (`called_out_tiles.csv`).
- `VEE_RisingWaters` 7: dropped. It floods the coast by a clock. This world has no moon and no clock (Truestore, the Miasma): the sea comes in by surges, and the surge of the Miasma is that biome's own. 90 tiles.
- `AncientGarrison` 6: a called-out mark; the plan places 3 on this biome's tiles (`called_out_tiles.csv`).
- `AncientWarehouse` 6: a called-out mark; the plan places 1 on this biome's tiles (`called_out_tiles.csv`).
- `VEE_Cactus_Beavertail` 6: dropped. Each biome's plants are its own roster, made by the nature pass. These 516 marks add cotton, cocoa, oaks and cacti of the base game.
- `VEE_Cactus_OrganPipe` 5: dropped. Each biome's plants are its own roster, made by the nature pass. These 516 marks add cotton, cocoa, oaks and cacti of the base game.
- `VEE_DustBowl` 5: it is not at home here (its homes: the Wastes, the Long Shade, the Stillsand, the Leaning Scrub, the Cracked Lands).
- `AncientSmokeVent` 4: a called-out mark; the plan places 0 on this biome's tiles (`called_out_tiles.csv`).
- `AncientToxVent` 4: a called-out mark; the plan places 0 on this biome's tiles (`called_out_tiles.csv`).
- `RM_AncientBloodRainVent` 4: a called-out mark; the plan places 0 on this biome's tiles (`called_out_tiles.csv`).
- `VEE_Fertility_Reduced` 4: it is not at home here (its homes: the Wastes, the Long Shade, the Stillsand, the Leaning Scrub, the Cracked Lands).
- `VEE_PlantLife_Decimated` 4: it is not at home here (its homes: the Wastes, the Long Shade, the Stillsand, the Leaning Scrub, the Cracked Lands).
- `RM_AncientGrayPallVent` 3: a called-out mark; the plan places 1 on this biome's tiles (`called_out_tiles.csv`).
- `VEE_DeepOreRich` 3: a called-out mark; the plan places 1 on this biome's tiles (`called_out_tiles.csv`).
- `DryLake` 2: it is not at home here (its homes: the Wastes, the Long Shade, the Stillsand, the Leaning Scrub, the Cracked Lands).
- `RM_AncientFreezingVent` 2: a called-out mark; the plan places 0 on this biome's tiles (`called_out_tiles.csv`).
- `VEE_DryRiver` 2: it is not at home here (its homes: the Wastes, the Long Shade, the Stillsand, the Leaning Scrub, the Cracked Lands).
- `RM_QuicksandPits` 1: it is not at home here (its homes: the Stillsand, the Long Shade, the Wastes).
- `VEE_MineableComponentSpacer` 1: it is not at home here (its homes: the Rust Cathedral, the Warscar, the Scald).
- `VEE_RelictDelta` 1: it is not at home here (its homes: the Wastes, the Long Shade, the Stillsand, the Leaning Scrub, the Cracked Lands).
- `WildPlants` 1: dropped. Each biome's plants are its own roster, made by the nature pass. These 516 marks add cotton, cocoa, oaks and cacti of the base game.

## What a rule sets here

- Sea coast, by the real neighbours: bay 3, broken coast 4, pool shore 12, straight coast 34.
- High ground, by the heights of the neighbours: cliffs 3, hollow 1, mountain 89, valley 5.
- Solar power by the sun's height, weather by the biome and the planet's wind and rain, pollution by his ruling: no mark.

## Called-out marks that the plan puts on this biome's tiles

Fuel works 1, Great cavern 5, Junk field 4, Old garrison 3, Old vault 3, Old vent 5, Rich lode 1, Ruins 4, Uplink 2.

Today 872 tiles of this biome show a mark on the world map; the list is `called_out_tiles.csv`.
