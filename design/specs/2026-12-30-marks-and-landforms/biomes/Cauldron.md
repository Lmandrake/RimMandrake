# The Cauldron (`RM_Cauldron`): what folds into its map generator

A hand-over page of the plan `design/specs/2026-12-30-marks-and-landforms/PLAN.md`, for the builder of this biome. It is made by `pages.py` from the planet of 2026-12-30; run that program again after a change of `ideas.py`.

- Tiles of this biome on the planet: 493.
- Nature pass or ecosystem report: nature pass, the first run of the prompt: `~/hansolo/concepts/Cauldron/NATURE_PASS_RESULT.md; diagnosis ~/hansolo/concepts/NaturePass/CAULDRON_DIAGNOSIS.md; livings ~/hansolo/concepts/NaturePass/livings/RM_Cauldron.csv`.
- Its class in the nature pass: FULL PASS, first.

## What the generator makes, on some maps

The generator rolls each line below when the map is made, from the tile's number, so the same tile gives the same map on every visit. The world map says nothing of it before the landing. Where the game has a tile mutator for the thing, the generator uses that mutator (Truestore, biomes overview: use mutators as much as possible).

| what folds in | how often | what it looks like here | the kinds, with their tiles of today |
|---|---|---|---|
| Richer and poorer maps: more or fewer animals and plants, a herd's home ground, fertile soil | 1 map in 50 | The same biome, fuller or emptier: more or fewer animals and plants, one kind of animal at home on the map, a stretch of rich soil. The nature pass's law gives the range. | `AnimalHabitat` 2, `VEE_PlantLife_Overgrown` 1 |
| Caves in the rock, cave pools | 1 map in 22 | Small caves in the rock; on some maps water stands in them. | `Caves` 15, `CaveLakes` 1, `UndergroundCave` 6 |
| Broken rock: chasm, canyons, jagged rocks, ridge, stone forest, twisted scar, crater | 1 map in 33 | A chasm, winding canyons, thin jagged ridges, one ridge that halves the map, a forest of stone spires, hills twisted by an old machine, or one crater. | `Chasm` 5, `VEE_SerpentineCanyons` 6, `TerraformingScar` 4 |
| Toxic gas geysers | every map | A few geysers that breathe toxic gas, at the dead machines. | none today |

How often is today's share of the biome's tiles, so the planet keeps the variety that it has; "every map" is set by hand where the thing is the place itself. A builder may change a number with a reason.

## Notes for the builder

- Vents order this biome (the nature pass). A called-out Old vent here is one of the great ducts of the buried machine, not one of the biome's own small vents.

## What leaves this biome's tiles

- `VEE_SaltPlains` 52: it is not at home here (its homes: the Wastes, the Long Shade, the Stillsand, the Leaning Scrub, the Cracked Lands).
- `VEE_DeepOreDevoid` 31: it is not at home here (its homes: the Stillsand, the Long Shade, the Wastes, the Leaning Scrub).
- `VEE_MineralDevoid` 31: it is not at home here (its homes: the Stillsand, the Long Shade, the Wastes, the Leaning Scrub).
- `RM_AncientFreezingVent` 20: a called-out mark; the plan places 0 on this biome's tiles (`called_out_tiles.csv`).
- `AncientSmokeVent` 12: a called-out mark; the plan places 0 on this biome's tiles (`called_out_tiles.csv`).
- `VEE_Cactus_OrganPipe` 12: dropped. Each biome's plants are its own roster, made by the nature pass. These 516 marks add cotton, cocoa, oaks and cacti of the base game.
- `RM_AncientBloodRainVent` 11: a called-out mark; the plan places 2 on this biome's tiles (`called_out_tiles.csv`).
- `VEE_Cactus_Beavertail` 10: dropped. Each biome's plants are its own roster, made by the nature pass. These 516 marks add cotton, cocoa, oaks and cacti of the base game.
- `VEE_RisingWaters` 9: dropped. It floods the coast by a clock. This world has no moon and no clock (Truestore, the Miasma): the sea comes in by surges, and the surge of the Miasma is that biome's own. 90 tiles.
- `RM_AncientGrayPallVent` 8: a called-out mark; the plan places 0 on this biome's tiles (`called_out_tiles.csv`).
- `VEE_Sinkholes` 7: it is not at home here (its homes: the Rot).
- `AncientToxVent` 3: a called-out mark; the plan places 2 on this biome's tiles (`called_out_tiles.csv`).
- `Cavern` 3: a called-out mark; the plan places 0 on this biome's tiles (`called_out_tiles.csv`).
- `CoastalAtoll` 3: dropped. A ring of land round a lagoon with very little room: the ship cannot land. 5 tiles.
- `MixedBiome` 3: dropped. It mixes the plants and animals of the next biome into the map. Each biome's life is being ordered by its own pass, and two of the neighbours on this planet do not even share a chemistry. 326 tiles.
- `Stockpile` 3: a called-out mark; the plan places 1 on this biome's tiles (`called_out_tiles.csv`).
- `SunnyMutator` 3: dropped. Clear weather more often. The sun stands still: 23 of the 145 marks lie on the Rot, at the edge of night.
- `DryGround` 2: it is not at home here (its homes: the Wastes, the Long Shade, the Stillsand, the Leaning Scrub, the Cracked Lands).
- `MineralRich` 2: a called-out mark; the plan places 0 on this biome's tiles (`called_out_tiles.csv`).
- `ToxicLake` 2: it is not at home here (its homes: the Rust Cathedral, the Warscar, the Scald).
- `VEE_AlluvialFan` 2: it is not at home here (its homes: the Wastes, the Long Shade, the Stillsand, the Leaning Scrub, the Cracked Lands).
- `VEE_QuicksandPits` 2: it is not at home here (its homes: the Stillsand, the Long Shade, the Wastes).
- `HotSprings` 1: it is not at home here (its homes: the Forge, the Scald, the Weeping Stones, the Greentide, the Webwork).
- `RM_MoldyEnvironment` 1: it is not at home here (its homes: the Rot).
- `RSW_WildTattooinePlants` 1: it is not at home here (its homes: the Stillsand, the Leaning Scrub, the Wastes).
- `VEE_MineableComponentSpacer` 1: it is not at home here (its homes: the Rust Cathedral, the Warscar, the Scald).
- `VEE_Mycelium` 1: it is not at home here (its homes: the Rot).
- `VEE_RelictDelta` 1: it is not at home here (its homes: the Wastes, the Long Shade, the Stillsand, the Leaning Scrub, the Cracked Lands).
- `VEE_SulfuricLake` 1: it is not at home here (its homes: the Rust Cathedral, the Warscar, the Scald).

## What a rule sets here

- Sea coast, by the real neighbours: bay 2, peninsula 2, pool shore 8, straight coast 30.
- High ground, by the heights of the neighbours: cliffs 2, mountain 13, valley 2.
- Solar power by the sun's height, weather by the biome and the planet's wind and rain, pollution by his ruling: no mark.

## Called-out marks that the plan puts on this biome's tiles

Fuel works 1, Old vault 2, Old vent 4, Ruins 1.

Today 12 tiles of this biome show a mark on the world map; the list is `called_out_tiles.csv`.
