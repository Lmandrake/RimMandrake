# The Gelatinous Slime (`RM_GelatinousSlime`): what folds into its map generator

A hand-over page of the plan `design/specs/2026-12-30-marks-and-landforms/PLAN.md`, for the builder of this biome. It is made by `pages.py` from the planet of 2026-12-30; run that program again after a change of `ideas.py`.

- Tiles of this biome on the planet: 304.
- Nature pass or ecosystem report: none yet. Its row in `~/hansolo/concepts/NaturePass/BIOMES.md` gives its class and its place in the order.
- Its class in the nature pass: LIGHT PASS.

## What the generator makes, on some maps

The generator rolls each line below when the map is made, from the tile's number, so the same tile gives the same map on every visit. The world map says nothing of it before the landing. Where the game has a tile mutator for the thing, the generator uses that mutator (Truestore, biomes overview: use mutators as much as possible).

| what folds in | how often | what it looks like here | the kinds, with their tiles of today |
|---|---|---|---|
| Richer and poorer maps: more or fewer animals and plants, a herd's home ground, fertile soil | 1 map in 50 | The same biome, fuller or emptier: more or fewer animals and plants, one kind of animal at home on the map, a stretch of rich soil. The nature pass's law gives the range. | `AnimalLife_Increased` 2, `AnimalLife_Decreased` 2, `AnimalHabitat` 1, `VEE_PlantLife_Overgrown` 1 |
| Caves in the rock, cave pools | 1 map in 50 | Small caves in the rock; on some maps water stands in them. | `Caves` 1, `CaveLakes` 1, `UndergroundCave` 1 |
| Broken rock: chasm, canyons, jagged rocks, ridge, stone forest, twisted scar, crater | 1 map in 50 | A chasm, winding canyons, thin jagged ridges, one ridge that halves the map, a forest of stone spires, hills twisted by an old machine, or one crater. | `TerraformingScar` 4 |

How often is today's share of the biome's tiles, so the planet keeps the variety that it has; "every map" is set by hand where the thing is the place itself. A builder may change a number with a reason.

## What leaves this biome's tiles

- `VEE_SaltPlains` 28: it is not at home here (its homes: the Wastes, the Long Shade, the Stillsand, the Leaning Scrub, the Cracked Lands).
- `VEE_DeepOreDevoid` 26: it is not at home here (its homes: the Stillsand, the Long Shade, the Wastes, the Leaning Scrub).
- `VEE_MineralDevoid` 26: it is not at home here (its homes: the Stillsand, the Long Shade, the Wastes, the Leaning Scrub).
- `VEE_Cenotes` 18: it is not at home here (its homes: the Rot).
- `RM_AncientBloodRainVent` 9: a called-out mark; the plan places 0 on this biome's tiles (`called_out_tiles.csv`).
- `MixedBiome` 6: dropped. It mixes the plants and animals of the next biome into the map. Each biome's life is being ordered by its own pass, and two of the neighbours on this planet do not even share a chemistry. 326 tiles.
- `RM_AncientGrayPallVent` 6: a called-out mark; the plan places 0 on this biome's tiles (`called_out_tiles.csv`).
- `VEE_FleshPits` 6: it is not at home here (its homes: the Abyss, the Blue Desert, the Auroral Umbra, the Sleeping Ice).
- `AncientSmokeVent` 5: a called-out mark; the plan places 0 on this biome's tiles (`called_out_tiles.csv`).
- `DryLake` 5: it is not at home here (its homes: the Wastes, the Long Shade, the Stillsand, the Leaning Scrub, the Cracked Lands).
- `VEE_Sinkholes` 5: it is not at home here (its homes: the Rot).
- `AncientToxVent` 4: a called-out mark; the plan places 0 on this biome's tiles (`called_out_tiles.csv`).
- `RM_AncientFreezingVent` 4: a called-out mark; the plan places 0 on this biome's tiles (`called_out_tiles.csv`).
- `VEE_DustBowl` 4: it is not at home here (its homes: the Wastes, the Long Shade, the Stillsand, the Leaning Scrub, the Cracked Lands).
- `ArcheanTrees` 1: dropped. Each biome's plants are its own roster, made by the nature pass. These 516 marks add cotton, cocoa, oaks and cacti of the base game.
- `Junkyard` 1: a called-out mark; the plan places 0 on this biome's tiles (`called_out_tiles.csv`).
- `RM_TarLakes` 1: it is not at home here (its homes: the Sump).
- `VEE_Fertility_Reduced` 1: it is not at home here (its homes: the Wastes, the Long Shade, the Stillsand, the Leaning Scrub, the Cracked Lands).
- `VEE_QuicksandPits` 1: it is not at home here (its homes: the Stillsand, the Long Shade, the Wastes).

## What a rule sets here

- Solar power by the sun's height, weather by the biome and the planet's wind and rain, pollution by his ruling: no mark.

## Called-out marks that the plan puts on this biome's tiles

Rich lode 1.

Today 37 tiles of this biome show a mark on the world map; the list is `called_out_tiles.csv`.
