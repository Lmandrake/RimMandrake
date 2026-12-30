# The Abyss (`RM_Abyss`): what folds into its map generator

A hand-over page of the plan `design/specs/2026-12-30-marks-and-landforms/PLAN.md`, for the builder of this biome. It is made by `pages.py` from the planet of 2026-12-30; run that program again after a change of `ideas.py`.

- Tiles of this biome on the planet: 754.
- Nature pass or ecosystem report: none yet. Its row in `~/hansolo/concepts/NaturePass/BIOMES.md` gives its class and its place in the order.
- Its class in the nature pass: FULL PASS.

## What the generator makes, on some maps

The generator rolls each line below when the map is made, from the tile's number, so the same tile gives the same map on every visit. The world map says nothing of it before the landing. Where the game has a tile mutator for the thing, the generator uses that mutator (Truestore, biomes overview: use mutators as much as possible).

| what folds in | how often | what it looks like here | the kinds, with their tiles of today |
|---|---|---|---|
| Richer and poorer maps: more or fewer animals and plants, a herd's home ground, fertile soil | 1 map in 30 | The same biome, fuller or emptier: more or fewer animals and plants, one kind of animal at home on the map, a stretch of rich soil. The nature pass's law gives the range. | `AnimalLife_Increased` 1, `AnimalLife_Decreased` 4, `AnimalHabitat` 14, `PlantLife_Increased` 7 |
| Caves in the rock, cave pools | 1 map in 15 | Small caves in the rock; on some maps water stands in them. | `Caves` 36, `CaveLakes` 14, `UndergroundCave` 1 |
| Broken rock: chasm, canyons, jagged rocks, ridge, stone forest, twisted scar, crater | 1 map in 25 | A chasm, winding canyons, thin jagged ridges, one ridge that halves the map, a forest of stone spires, hills twisted by an old machine, or one crater. | `Chasm` 15, `VEE_JaggedRocks` 5, `TerraformingScar` 10 |
| Flesh pits | 1 map in 20 (new here) | Openings in the ground that lead to a cave of flesh; what lives there dies in strong sun. | none today |

How often is today's share of the biome's tiles, so the planet keeps the variety that it has; "every map" is set by hand where the thing is the place itself. A builder may change a number with a reason.

## What leaves this biome's tiles

- `VEE_DeepOreDevoid` 47: it is not at home here (its homes: the Stillsand, the Long Shade, the Wastes, the Leaning Scrub).
- `VEE_MineralDevoid` 47: it is not at home here (its homes: the Stillsand, the Long Shade, the Wastes, the Leaning Scrub).
- `DryGround` 27: it is not at home here (its homes: the Wastes, the Long Shade, the Stillsand, the Leaning Scrub, the Cracked Lands).
- `MixedBiome` 26: dropped. It mixes the plants and animals of the next biome into the map. Each biome's life is being ordered by its own pass, and two of the neighbours on this planet do not even share a chemistry. 326 tiles.
- `VEE_Sinkholes` 18: it is not at home here (its homes: the Rot).
- `RM_AncientFreezingVent` 12: a called-out mark; the plan places 0 on this biome's tiles (`called_out_tiles.csv`).
- `Stockpile` 10: a called-out mark; the plan places 0 on this biome's tiles (`called_out_tiles.csv`).
- `MineralRich` 7: a called-out mark; the plan places 1 on this biome's tiles (`called_out_tiles.csv`).
- `LavaCaves` 5: it is not at home here (its homes: the Forge, the Scald, the Weeping Stones, the Greentide, the Webwork).
- `RM_AncientBloodRainVent` 5: a called-out mark; the plan places 2 on this biome's tiles (`called_out_tiles.csv`).
- `VEE_QuicksandPits` 5: it is not at home here (its homes: the Stillsand, the Long Shade, the Wastes).
- `Cavern` 4: a called-out mark; the plan places 1 on this biome's tiles (`called_out_tiles.csv`).
- `VEE_Fertility_Reduced` 4: it is not at home here (its homes: the Wastes, the Long Shade, the Stillsand, the Leaning Scrub, the Cracked Lands).
- `VEE_PlantLife_Decimated` 4: it is not at home here (its homes: the Wastes, the Long Shade, the Stillsand, the Leaning Scrub, the Cracked Lands).
- `AncientSmokeVent` 3: a called-out mark; the plan places 0 on this biome's tiles (`called_out_tiles.csv`).
- `AncientUplink` 3: a called-out mark; the plan places 1 on this biome's tiles (`called_out_tiles.csv`).
- `HotSprings` 3: it is not at home here (its homes: the Forge, the Scald, the Weeping Stones, the Greentide, the Webwork).
- `RM_AncientGrayPallVent` 3: a called-out mark; the plan places 0 on this biome's tiles (`called_out_tiles.csv`).
- `RM_TarLakes` 3: it is not at home here (its homes: the Sump).
- `AncientChemfuelRefinery` 2: a called-out mark; the plan places 0 on this biome's tiles (`called_out_tiles.csv`).
- `AncientGarrison` 2: a called-out mark; the plan places 0 on this biome's tiles (`called_out_tiles.csv`).
- `AncientToxVent` 2: a called-out mark; the plan places 0 on this biome's tiles (`called_out_tiles.csv`).
- `AncientWarehouse` 2: a called-out mark; the plan places 0 on this biome's tiles (`called_out_tiles.csv`).
- `InsectMegahive` 2: it is not at home here (its homes: the Fever Wood, the Miasma, the Greentide).
- `DryLake` 1: it is not at home here (its homes: the Wastes, the Long Shade, the Stillsand, the Leaning Scrub, the Cracked Lands).
- `SunnyMutator` 1: dropped. Clear weather more often. The sun stands still: 23 of the 145 marks lie on the Rot, at the edge of night.
- `ToxicLake` 1: it is not at home here (its homes: the Rust Cathedral, the Warscar, the Scald).
- `VEE_RisingWaters` 1: dropped. It floods the coast by a clock. This world has no moon and no clock (Truestore, the Miasma): the sea comes in by surges, and the surge of the Miasma is that biome's own. 90 tiles.
- `VEE_SulfuricLake` 1: it is not at home here (its homes: the Rust Cathedral, the Warscar, the Scald).

## What a rule sets here

- Sea coast, by the real neighbours: straight coast 1.
- High ground, by the heights of the neighbours: cliffs 5, mountain 38, valley 10.
- Solar power by the sun's height, weather by the biome and the planet's wind and rain, pollution by his ruling: no mark.

## Called-out marks that the plan puts on this biome's tiles

Great cavern 1, Junk field 1, Old vent 2, Rich lode 1, Ruins 4, Uplink 1.

Today 145 tiles of this biome show a mark on the world map; the list is `called_out_tiles.csv`.
