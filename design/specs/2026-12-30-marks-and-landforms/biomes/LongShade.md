# The Long Shade (`RM_LongShade`): what folds into its map generator

A hand-over page of the plan `design/specs/2026-12-30-marks-and-landforms/PLAN.md`, for the builder of this biome. It is made by `pages.py` from the planet of 2026-12-30; run that program again after a change of `ideas.py`.

- Tiles of this biome on the planet: 2547.
- Nature pass or ecosystem report: none yet. Its row in `~/hansolo/concepts/NaturePass/BIOMES.md` gives its class and its place in the order.
- Its class in the nature pass: FULL PASS.

## What the generator makes, on some maps

The generator rolls each line below when the map is made, from the tile's number, so the same tile gives the same map on every visit. The world map says nothing of it before the landing. Where the game has a tile mutator for the thing, the generator uses that mutator (Truestore, biomes overview: use mutators as much as possible).

| what folds in | how often | what it looks like here | the kinds, with their tiles of today |
|---|---|---|---|
| Sand country: dunes, pebble dunes, quicksand, red sand | 1 map in 50 | Open dune fields with little growth; on rarer maps round pebbles, red iron sand, or soft pits that slow a walker. Junk, ruins and old structures still come: only the sand changes. | `Dunes` 36, `VEE_QuicksandPits` 6 |
| Where water was: dry lake, dry river, salt plain, dust bowl, dry ground, old delta | 1 map in 16 | A flat white pan of salt or a cracked lake bed in the low part of the map; a dry river bed that crosses it; a fan of old channels near a sea. | `DryLake` 24, `VEE_DryRiver` 49, `VEE_SaltPlains` 65, `VEE_DustBowl` 9, `DryGround` 12, `VEE_RelictDelta` 1, `VEE_PlantLife_Decimated` 1, `VEE_Fertility_Reduced` 1 |
| Ground with no ore | 1 map in 7 | Open ground with no ore veins and nothing under a deep drill; rock islands keep their ore. | `VEE_DeepOreDevoid` 374, `VEE_MineralDevoid` 374 |
| Richer and poorer maps: more or fewer animals and plants, a herd's home ground, fertile soil | 1 map in 50 | The same biome, fuller or emptier: more or fewer animals and plants, one kind of animal at home on the map, a stretch of rich soil. The nature pass's law gives the range. | `AnimalLife_Increased` 10, `AnimalLife_Decreased` 13, `AnimalHabitat` 6, `PlantLife_Increased` 8, `VEE_PlantLife_Overgrown` 7, `Fertile` 3 |
| Caves in the rock, cave pools | 1 map in 50 | Small caves in the rock; on some maps water stands in them. | `Caves` 10, `CaveLakes` 10, `UndergroundCave` 3 |
| Broken rock: chasm, canyons, jagged rocks, ridge, stone forest, twisted scar, crater | 1 map in 50 | A chasm, winding canyons, thin jagged ridges, one ridge that halves the map, a forest of stone spires, hills twisted by an old machine, or one crater. | `VEE_RockRidge` 4, `TerraformingScar` 2, `VEE_MeteorCrater` 4 |

How often is today's share of the biome's tiles, so the planet keeps the variety that it has; "every map" is set by hand where the thing is the place itself. A builder may change a number with a reason.

## What leaves this biome's tiles

- `VEE_Cactus_OrganPipe` 167: dropped. Each biome's plants are its own roster, made by the nature pass. These 516 marks add cotton, cocoa, oaks and cacti of the base game.
- `VEE_Cactus_Beavertail` 164: dropped. Each biome's plants are its own roster, made by the nature pass. These 516 marks add cotton, cocoa, oaks and cacti of the base game.
- `Oasis` 28: a called-out mark; the plan places 10 on this biome's tiles (`called_out_tiles.csv`).
- `SunnyMutator` 19: dropped. Clear weather more often. The sun stands still: 23 of the 145 marks lie on the Rot, at the edge of night.
- `MineralRich` 16: a called-out mark; the plan places 4 on this biome's tiles (`called_out_tiles.csv`).
- `MixedBiome` 16: dropped. It mixes the plants and animals of the next biome into the map. Each biome's life is being ordered by its own pass, and two of the neighbours on this planet do not even share a chemistry. 326 tiles.
- `VEE_Cenotes` 16: it is not at home here (its homes: the Rot).
- `Junkyard` 14: a called-out mark; the plan places 2 on this biome's tiles (`called_out_tiles.csv`).
- `Stockpile` 11: a called-out mark; the plan places 0 on this biome's tiles (`called_out_tiles.csv`).
- `VEE_Sinkholes` 10: it is not at home here (its homes: the Rot).
- `VEE_RisingWaters` 8: dropped. It floods the coast by a clock. This world has no moon and no clock (Truestore, the Miasma): the sea comes in by surges, and the surge of the Miasma is that biome's own. 90 tiles.
- `RM_AncientFreezingVent` 7: a called-out mark; the plan places 1 on this biome's tiles (`called_out_tiles.csv`).
- `RM_AncientGrayPallVent` 7: a called-out mark; the plan places 3 on this biome's tiles (`called_out_tiles.csv`).
- `VEE_Cactus_Barrel` 5: dropped. Each biome's plants are its own roster, made by the nature pass. These 516 marks add cotton, cocoa, oaks and cacti of the base game.
- `VEE_Cactus_Hedgehog` 5: dropped. Each biome's plants are its own roster, made by the nature pass. These 516 marks add cotton, cocoa, oaks and cacti of the base game.
- `AncientSmokeVent` 4: a called-out mark; the plan places 2 on this biome's tiles (`called_out_tiles.csv`).
- `VEE_DeepOreRich` 4: a called-out mark; the plan places 3 on this biome's tiles (`called_out_tiles.csv`).
- `AncientToxVent` 3: a called-out mark; the plan places 0 on this biome's tiles (`called_out_tiles.csv`).
- `AncientUplink` 3: a called-out mark; the plan places 0 on this biome's tiles (`called_out_tiles.csv`).
- `Muddy` 3: it is not at home here (its homes: the Greentide, the Webwork, the Fever Wood, the Miasma, the Rot, the Contagion).
- `VEE_RottenStench` 3: it is not at home here (its homes: the Fever Wood, the Miasma, the Greentide).
- `VEE_SulfuricLake` 3: it is not at home here (its homes: the Rust Cathedral, the Warscar, the Scald).
- `WildPlants` 3: dropped. Each biome's plants are its own roster, made by the nature pass. These 516 marks add cotton, cocoa, oaks and cacti of the base game.
- `AbandonedColonyOutlander` 2: a called-out mark; the plan places 0 on this biome's tiles (`called_out_tiles.csv`).
- `AbandonedColonyTribal` 2: a called-out mark; the plan places 0 on this biome's tiles (`called_out_tiles.csv`).
- `AncientQuarry` 2: a called-out mark; the plan places 1 on this biome's tiles (`called_out_tiles.csv`).
- `LakeWithIsland` 2: it is not at home here (its homes: the Greentide, the Webwork, the Fever Wood, the Miasma, the Rot, the Contagion).
- `RM_MoldyEnvironment` 2: it is not at home here (its homes: the Rot).
- `RSW_WildTattooinePlants` 2: it is not at home here (its homes: the Stillsand, the Leaning Scrub, the Wastes).
- `VEE_MineableComponentSpacer` 2: it is not at home here (its homes: the Rust Cathedral, the Warscar, the Scald).
- `VEE_Mycelium` 2: it is not at home here (its homes: the Rot).
- `LavaCaves` 1: it is not at home here (its homes: the Forge, the Scald, the Weeping Stones, the Greentide, the Webwork).
- `RM_AncientBloodRainVent` 1: a called-out mark; the plan places 0 on this biome's tiles (`called_out_tiles.csv`).
- `RM_EdibleAirborneMicrofungi` 1: it is not at home here (its homes: the Rot).
- `SteamGeysers_Increased` 1: it is not at home here (its homes: the Forge, the Scald, the Weeping Stones, the Greentide, the Webwork).
- `Wetland` 1: it is not at home here (its homes: the Greentide, the Webwork, the Fever Wood, the Miasma, the Rot, the Contagion).

## What a rule sets here

- Sea coast, by the real neighbours: bay 1, broken coast 1, peninsula 4, straight coast 22.
- High ground, by the heights of the neighbours: mountain 5, valley 2.
- Solar power by the sun's height, weather by the biome and the planet's wind and rain, pollution by his ruling: no mark.

## Called-out marks that the plan puts on this biome's tiles

Dead sarlacc 2, Fuel works 3, Giant bones 2, Junk field 2, Oasis 10, Old garrison 1, Old quarry 1, Old vault 3, Old vent 6, Rich lode 3, Ruins 6, Sarlacc 3.

Today 173 tiles of this biome show a mark on the world map; the list is `called_out_tiles.csv`.
