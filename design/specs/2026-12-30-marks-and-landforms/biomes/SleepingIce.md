# The Sleeping Ice (`RM_SleepingIce`): what folds into its map generator

A hand-over page of the plan `design/specs/2026-12-30-marks-and-landforms/PLAN.md`, for the builder of this biome. It is made by `pages.py` from the planet of 2026-12-30; run that program again after a change of `ideas.py`.

- Tiles of this biome on the planet: 2915.
- Nature pass or ecosystem report: none yet. Its row in `~/hansolo/concepts/NaturePass/BIOMES.md` gives its class and its place in the order.
- Its class in the nature pass: LEAVE.

## What the generator makes, on some maps

The generator rolls each line below when the map is made, from the tile's number, so the same tile gives the same map on every visit. The world map says nothing of it before the landing. Where the game has a tile mutator for the thing, the generator uses that mutator (Truestore, biomes overview: use mutators as much as possible).

| what folds in | how often | what it looks like here | the kinds, with their tiles of today |
|---|---|---|---|
| Richer and poorer maps: more or fewer animals and plants, a herd's home ground, fertile soil | 1 map in 23 | The same biome, fuller or emptier: more or fewer animals and plants, one kind of animal at home on the map, a stretch of rich soil. The nature pass's law gives the range. | `AnimalLife_Increased` 15, `AnimalLife_Decreased` 23, `AnimalHabitat` 45, `PlantLife_Increased` 9, `VEE_PlantLife_Overgrown` 5, `Fertile` 9, `VEE_PoisonousFlora` 27 |
| Caves in the rock, cave pools | 1 map in 5 | Small caves in the rock; on some maps water stands in them. | `Caves` 492, `CaveLakes` 40, `UndergroundCave` 1 |
| Broken rock: chasm, canyons, jagged rocks, ridge, stone forest, twisted scar, crater | 1 map in 24 | A chasm, winding canyons, thin jagged ridges, one ridge that halves the map, a forest of stone spires, hills twisted by an old machine, or one crater. | `Chasm` 29, `VEE_SerpentineCanyons` 4, `VEE_JaggedRocks` 20, `VEE_RockRidge` 1, `TerraformingScar` 66, `VEE_MeteorCrater` 4 |
| Flesh pits | 1 map in 20 (new here) | Openings in the ground that lead to a cave of flesh; what lives there dies in strong sun. | none today |

How often is today's share of the biome's tiles, so the planet keeps the variety that it has; "every map" is set by hand where the thing is the place itself. A builder may change a number with a reason.

## What leaves this biome's tiles

- `VEE_DeepOreDevoid` 187: it is not at home here (its homes: the Stillsand, the Long Shade, the Wastes, the Leaning Scrub).
- `VEE_MineralDevoid` 187: it is not at home here (its homes: the Stillsand, the Long Shade, the Wastes, the Leaning Scrub).
- `MixedBiome` 68: dropped. It mixes the plants and animals of the next biome into the map. Each biome's life is being ordered by its own pass, and two of the neighbours on this planet do not even share a chemistry. 326 tiles.
- `MineralRich` 51: a called-out mark; the plan places 6 on this biome's tiles (`called_out_tiles.csv`).
- `Cavern` 32: a called-out mark; the plan places 5 on this biome's tiles (`called_out_tiles.csv`).
- `VEE_Cenotes` 32: it is not at home here (its homes: the Rot).
- `Stockpile` 30: a called-out mark; the plan places 0 on this biome's tiles (`called_out_tiles.csv`).
- `AncientRuins` 22: a called-out mark; the plan places 3 on this biome's tiles (`called_out_tiles.csv`).
- `LavaCaves` 11: it is not at home here (its homes: the Forge, the Scald, the Weeping Stones, the Greentide, the Webwork).
- `VEE_DeepOreRich` 11: a called-out mark; the plan places 6 on this biome's tiles (`called_out_tiles.csv`).
- `AncientUplink` 9: a called-out mark; the plan places 3 on this biome's tiles (`called_out_tiles.csv`).
- `AncientWarehouse` 9: a called-out mark; the plan places 3 on this biome's tiles (`called_out_tiles.csv`).
- `RM_AncientFreezingVent` 7: a called-out mark; the plan places 0 on this biome's tiles (`called_out_tiles.csv`).
- `ToxicLake` 6: it is not at home here (its homes: the Rust Cathedral, the Warscar, the Scald).
- `VEE_RisingWaters` 6: dropped. It floods the coast by a clock. This world has no moon and no clock (Truestore, the Miasma): the sea comes in by surges, and the surge of the Miasma is that biome's own. 90 tiles.
- `AncientChemfuelRefinery` 5: a called-out mark; the plan places 3 on this biome's tiles (`called_out_tiles.csv`).
- `InsectMegahive` 5: it is not at home here (its homes: the Fever Wood, the Miasma, the Greentide).
- `Junkyard` 5: a called-out mark; the plan places 3 on this biome's tiles (`called_out_tiles.csv`).
- `RM_AncientBloodRainVent` 5: a called-out mark; the plan places 0 on this biome's tiles (`called_out_tiles.csv`).
- `AncientGarrison` 4: a called-out mark; the plan places 3 on this biome's tiles (`called_out_tiles.csv`).
- `VEE_DeadlifeVents` 4: dropped. Dust that raises the dead. His card of 2026-10-22: "Drop them". Truestore (geysers and vents): no vent raises the dead.
- `AncientSmokeVent` 3: a called-out mark; the plan places 0 on this biome's tiles (`called_out_tiles.csv`).
- `SunnyMutator` 3: dropped. Clear weather more often. The sun stands still: 23 of the 145 marks lie on the Rot, at the edge of night.
- `VEE_Fertility_Reduced` 3: it is not at home here (its homes: the Wastes, the Long Shade, the Stillsand, the Leaning Scrub, the Cracked Lands).
- `VEE_PlantLife_Decimated` 3: it is not at home here (its homes: the Wastes, the Long Shade, the Stillsand, the Leaning Scrub, the Cracked Lands).
- `VEE_StagnantRivulet` 3: it is not at home here (its homes: the Greentide, the Webwork, the Fever Wood, the Miasma, the Rot, the Contagion).
- `DryLake` 2: it is not at home here (its homes: the Wastes, the Long Shade, the Stillsand, the Leaning Scrub, the Cracked Lands).
- `LakeWithIsland` 2: it is not at home here (its homes: the Greentide, the Webwork, the Fever Wood, the Miasma, the Rot, the Contagion).
- `Muddy` 2: it is not at home here (its homes: the Greentide, the Webwork, the Fever Wood, the Miasma, the Rot, the Contagion).
- `RM_TarLakes` 2: it is not at home here (its homes: the Sump).
- `WildPlants` 2: dropped. Each biome's plants are its own roster, made by the nature pass. These 516 marks add cotton, cocoa, oaks and cacti of the base game.
- `AbandonedColonyTribal` 1: a called-out mark; the plan places 0 on this biome's tiles (`called_out_tiles.csv`).
- `ArcheanTrees` 1: dropped. Each biome's plants are its own roster, made by the nature pass. These 516 marks add cotton, cocoa, oaks and cacti of the base game.
- `DryGround` 1: it is not at home here (its homes: the Wastes, the Long Shade, the Stillsand, the Leaning Scrub, the Cracked Lands).
- `RSW_WildGalacticPlants` 1: it is not at home here (its homes: the Stillsand, the Leaning Scrub, the Wastes).
- `VEE_AlluvialFan` 1: it is not at home here (its homes: the Wastes, the Long Shade, the Stillsand, the Leaning Scrub, the Cracked Lands).
- `VEE_DryRiver` 1: it is not at home here (its homes: the Wastes, the Long Shade, the Stillsand, the Leaning Scrub, the Cracked Lands).
- `Wetland` 1: it is not at home here (its homes: the Greentide, the Webwork, the Fever Wood, the Miasma, the Rot, the Contagion).

## What a rule sets here

- Sea coast, by the real neighbours: bay 8, peninsula 6, pool shore 9, straight coast 58.
- High ground, by the heights of the neighbours: basin 1, cliffs 22, hollow 4, mountain 163, valley 10.
- Solar power by the sun's height, weather by the biome and the planet's wind and rain, pollution by his ruling: no mark.

## Called-out marks that the plan puts on this biome's tiles

Fuel works 3, Great cavern 5, Junk field 3, Old garrison 3, Old harbor 1, Old vault 3, Rich lode 6, Ruins 7, Uplink 3.

Today 438 tiles of this biome show a mark on the world map; the list is `called_out_tiles.csv`.
