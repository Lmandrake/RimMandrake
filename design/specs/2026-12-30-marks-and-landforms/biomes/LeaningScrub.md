# The Leaning Scrub (`RM_LeaningScrub`): what folds into its map generator

A hand-over page of the plan `design/specs/2026-12-30-marks-and-landforms/PLAN.md`, for the builder of this biome. It is made by `pages.py` from the planet of 2026-12-30; run that program again after a change of `ideas.py`.

- Tiles of this biome on the planet: 620.
- Nature pass or ecosystem report: none yet. Its row in `~/hansolo/concepts/NaturePass/BIOMES.md` gives its class and its place in the order.
- Its class in the nature pass: FULL PASS, third.

## What the generator makes, on some maps

The generator rolls each line below when the map is made, from the tile's number, so the same tile gives the same map on every visit. The world map says nothing of it before the landing. Where the game has a tile mutator for the thing, the generator uses that mutator (Truestore, biomes overview: use mutators as much as possible).

| what folds in | how often | what it looks like here | the kinds, with their tiles of today |
|---|---|---|---|
| Where water was: dry lake, dry river, salt plain, dust bowl, dry ground, old delta | 1 map in 5 | A flat white pan of salt or a cracked lake bed in the low part of the map; a dry river bed that crosses it; a fan of old channels near a sea. | `DryLake` 12, `VEE_DryRiver` 36, `VEE_SaltPlains` 44, `VEE_DustBowl` 1, `DryGround` 28, `VEE_RelictDelta` 5, `VEE_AlluvialFan` 2, `VEE_PlantLife_Decimated` 2, `VEE_Fertility_Reduced` 2 |
| Ground with no ore | 1 map in 7 | Open ground with no ore veins and nothing under a deep drill; rock islands keep their ore. | `VEE_DeepOreDevoid` 85, `VEE_MineralDevoid` 85 |
| Plants of ours that a mark adds (hubba gourd, chakroot, jogan, nysillin) | 1 map in 50 | A few food plants of ours in the lee of rocks, by the biome's roster. | `RSW_WildTattooinePlants` 1, `RSW_WildGalacticPlants` 3 |
| Richer and poorer maps: more or fewer animals and plants, a herd's home ground, fertile soil | 1 map in 17 | The same biome, fuller or emptier: more or fewer animals and plants, one kind of animal at home on the map, a stretch of rich soil. The nature pass's law gives the range. | `AnimalLife_Increased` 21, `AnimalLife_Decreased` 7, `AnimalHabitat` 11 |
| Caves in the rock, cave pools | 1 map in 27 | Small caves in the rock; on some maps water stands in them. | `Caves` 11, `CaveLakes` 11, `UndergroundCave` 1 |
| Broken rock: chasm, canyons, jagged rocks, ridge, stone forest, twisted scar, crater | 1 map in 26 | A chasm, winding canyons, thin jagged ridges, one ridge that halves the map, a forest of stone spires, hills twisted by an old machine, or one crater. | `Chasm` 13, `VEE_SerpentineCanyons` 11 |
| The kind of a beach: gravel | 1 map in 50 | The beach is gravel and round stones, not sand. | `VEE_GravelBeach` 2 |

How often is today's share of the biome's tiles, so the planet keeps the variety that it has; "every map" is set by hand where the thing is the place itself. A builder may change a number with a reason.

## What leaves this biome's tiles

- `MineralRich` 48: a called-out mark; the plan places 4 on this biome's tiles (`called_out_tiles.csv`).
- `VEE_RisingWaters` 41: dropped. It floods the coast by a clock. This world has no moon and no clock (Truestore, the Miasma): the sea comes in by surges, and the surge of the Miasma is that biome's own. 90 tiles.
- `Dunes` 36: it is not at home here (its homes: the Stillsand, the Long Shade, the Wastes).
- `Junkyard` 35: a called-out mark; the plan places 2 on this biome's tiles (`called_out_tiles.csv`).
- `Stockpile` 28: a called-out mark; the plan places 1 on this biome's tiles (`called_out_tiles.csv`).
- `VEE_Cactus_OrganPipe` 28: dropped. Each biome's plants are its own roster, made by the nature pass. These 516 marks add cotton, cocoa, oaks and cacti of the base game.
- `VEE_Cactus_Beavertail` 27: dropped. Each biome's plants are its own roster, made by the nature pass. These 516 marks add cotton, cocoa, oaks and cacti of the base game.
- `SunnyMutator` 20: dropped. Clear weather more often. The sun stands still: 23 of the 145 marks lie on the Rot, at the edge of night.
- `AncientWarehouse` 19: a called-out mark; the plan places 2 on this biome's tiles (`called_out_tiles.csv`).
- `AncientRuins` 18: a called-out mark; the plan places 3 on this biome's tiles (`called_out_tiles.csv`).
- `MixedBiome` 16: dropped. It mixes the plants and animals of the next biome into the map. Each biome's life is being ordered by its own pass, and two of the neighbours on this planet do not even share a chemistry. 326 tiles.
- `VEE_DeepOreRich` 16: a called-out mark; the plan places 2 on this biome's tiles (`called_out_tiles.csv`).
- `Oasis` 15: a called-out mark; the plan places 3 on this biome's tiles (`called_out_tiles.csv`).
- `Cavern` 14: a called-out mark; the plan places 4 on this biome's tiles (`called_out_tiles.csv`).
- `VEE_Sinkholes` 12: it is not at home here (its homes: the Rot).
- `AncientQuarry` 9: a called-out mark; the plan places 2 on this biome's tiles (`called_out_tiles.csv`).
- `WildPlants` 9: dropped. Each biome's plants are its own roster, made by the nature pass. These 516 marks add cotton, cocoa, oaks and cacti of the base game.
- `VEE_FloodPlains` 6: it is not at home here (its homes: the Greentide, the Webwork, the Fever Wood, the Miasma, the Rot, the Contagion).
- `AncientUplink` 4: a called-out mark; the plan places 0 on this biome's tiles (`called_out_tiles.csv`).
- `VEE_StagnantRivulet` 4: it is not at home here (its homes: the Greentide, the Webwork, the Fever Wood, the Miasma, the Rot, the Contagion).
- `LavaCaves` 3: it is not at home here (its homes: the Forge, the Scald, the Weeping Stones, the Greentide, the Webwork).
- `AncientChemfuelRefinery` 2: a called-out mark; the plan places 1 on this biome's tiles (`called_out_tiles.csv`).
- `CoastalAtoll` 2: dropped. A ring of land round a lagoon with very little room: the ship cannot land. 5 tiles.
- `RM_AncientBloodRainVent` 1: a called-out mark; the plan places 0 on this biome's tiles (`called_out_tiles.csv`).
- `RM_AncientFreezingVent` 1: a called-out mark; the plan places 0 on this biome's tiles (`called_out_tiles.csv`).

## What a rule sets here

- Sea coast, by the real neighbours: bay 10, broken coast 9, peninsula 33, pool shore 7, straight coast 92.
- High ground, by the heights of the neighbours: basin 1, cliffs 4, hollow 4, mountain 40, valley 7.
- River marks, by the river links: Headwater 1.
- Solar power by the sun's height, weather by the biome and the planet's wind and rain, pollution by his ruling: no mark.

## Called-out marks that the plan puts on this biome's tiles

Dead sarlacc 1, Fuel works 1, Great cavern 2, Junk field 2, Oasis 3, Old garrison 1, Old harbor 2, Old quarry 2, Old vault 3, Old vent 1, Rich lode 2, Ruins 2.

Today 127 tiles of this biome show a mark on the world map; the list is `called_out_tiles.csv`.
