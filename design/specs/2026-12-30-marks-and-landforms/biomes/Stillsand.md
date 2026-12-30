# The Stillsand (`RM_Stillsand`): what folds into its map generator

A hand-over page of the plan `design/specs/2026-12-30-marks-and-landforms/PLAN.md`, for the builder of this biome. It is made by `pages.py` from the planet of 2026-12-30; run that program again after a change of `ideas.py`.

- Tiles of this biome on the planet: 3978.
- Nature pass or ecosystem report: none yet. Its row in `~/hansolo/concepts/NaturePass/BIOMES.md` gives its class and its place in the order.
- Its class in the nature pass: LIGHT PASS.

## What the generator makes, on some maps

The generator rolls each line below when the map is made, from the tile's number, so the same tile gives the same map on every visit. The world map says nothing of it before the landing. Where the game has a tile mutator for the thing, the generator uses that mutator (Truestore, biomes overview: use mutators as much as possible).

| what folds in | how often | what it looks like here | the kinds, with their tiles of today |
|---|---|---|---|
| Sand country: dunes, pebble dunes, quicksand, red sand | every map | Open dune fields with little growth; on rarer maps round pebbles, red iron sand, or soft pits that slow a walker. Junk, ruins and old structures still come: only the sand changes. | `Dunes` 1393, `VEE_PebbleDunes` 19, `VEE_QuicksandDunes` 13, `VEE_RedDesert` 6 |
| Where water was: dry lake, dry river, salt plain, dust bowl, dry ground, old delta | 1 map in 32 | A flat white pan of salt or a cracked lake bed in the low part of the map; a dry river bed that crosses it; a fan of old channels near a sea. | `DryLake` 24, `VEE_DryRiver` 56, `VEE_SaltPlains` 35, `VEE_DustBowl` 9, `DryGround` 16, `VEE_PlantLife_Decimated` 1 |
| Ground with no ore | every map | Open ground with no ore veins and nothing under a deep drill; rock islands keep their ore. | `VEE_DeepOreDevoid` 554, `VEE_MineralDevoid` 554 |
| Plants of ours that a mark adds (hubba gourd, chakroot, jogan, nysillin) | 1 map in 3 | A few food plants of ours in the lee of rocks, by the biome's roster. | `RSW_WildTattooinePlants` 1365 |
| Richer and poorer maps: more or fewer animals and plants, a herd's home ground, fertile soil | 1 map in 50 | The same biome, fuller or emptier: more or fewer animals and plants, one kind of animal at home on the map, a stretch of rich soil. The nature pass's law gives the range. | `AnimalLife_Increased` 1, `AnimalLife_Decreased` 3, `PlantLife_Increased` 3 |
| Caves in the rock, cave pools | 1 map in 50 | Small caves in the rock; on some maps water stands in them. | `Caves` 6 |
| Broken rock: chasm, canyons, jagged rocks, ridge, stone forest, twisted scar, crater | 1 map in 50 | A chasm, winding canyons, thin jagged ridges, one ridge that halves the map, a forest of stone spires, hills twisted by an old machine, or one crater. | `VEE_RockRidge` 8, `TerraformingScar` 1, `VEE_MeteorCrater` 10 |

How often is today's share of the biome's tiles, so the planet keeps the variety that it has; "every map" is set by hand where the thing is the place itself. A builder may change a number with a reason.

## Notes for the builder

- The rare rock with its cave is this biome's fortune (Truestore): a called-out Great cavern or Old quarry stands only on a mountain tile, and the small caves of a rock island stay the generator's own.

## What leaves this biome's tiles

- `MineralRich` 142: a called-out mark; the plan places 3 on this biome's tiles (`called_out_tiles.csv`).
- `VEE_DeepOreRich` 33: a called-out mark; the plan places 2 on this biome's tiles (`called_out_tiles.csv`).
- `AncientRuins` 11: a called-out mark; the plan places 9 on this biome's tiles (`called_out_tiles.csv`).
- `Junkyard` 11: a called-out mark; the plan places 4 on this biome's tiles (`called_out_tiles.csv`).
- `AncientQuarry` 10: a called-out mark; the plan places 1 on this biome's tiles (`called_out_tiles.csv`).
- `SunnyMutator` 7: dropped. Clear weather more often. The sun stands still: 23 of the 145 marks lie on the Rot, at the edge of night.
- `Cavern` 6: a called-out mark; the plan places 4 on this biome's tiles (`called_out_tiles.csv`).
- `VEE_RedDesertPlants` 6: dropped. Each biome's plants are its own roster, made by the nature pass. These 516 marks add cotton, cocoa, oaks and cacti of the base game.
- `AncientUplink` 5: a called-out mark; the plan places 1 on this biome's tiles (`called_out_tiles.csv`).
- `MixedBiome` 5: dropped. It mixes the plants and animals of the next biome into the map. Each biome's life is being ordered by its own pass, and two of the neighbours on this planet do not even share a chemistry. 326 tiles.
- `VEE_MechanoidShipChunks` 4: it is not at home here (its homes: the Rust Cathedral, the Warscar, the Scald).
- `VEE_RottenStench` 3: it is not at home here (its homes: the Fever Wood, the Miasma, the Greentide).
- `VEE_SulfuricLake` 3: it is not at home here (its homes: the Rust Cathedral, the Warscar, the Scald).
- `AncientToxVent` 2: a called-out mark; the plan places 0 on this biome's tiles (`called_out_tiles.csv`).
- `RM_DerelictClusters` 2: it is not at home here (its homes: the Rust Cathedral, the Warscar, the Scald).
- `Stockpile` 2: a called-out mark; the plan places 0 on this biome's tiles (`called_out_tiles.csv`).
- `VEE_Cactus_Barrel` 2: dropped. Each biome's plants are its own roster, made by the nature pass. These 516 marks add cotton, cocoa, oaks and cacti of the base game.
- `VEE_Cactus_Hedgehog` 2: dropped. Each biome's plants are its own roster, made by the nature pass. These 516 marks add cotton, cocoa, oaks and cacti of the base game.
- `AbandonedColonyOutlander` 1: a called-out mark; the plan places 0 on this biome's tiles (`called_out_tiles.csv`).
- `AbandonedColonyTribal` 1: a called-out mark; the plan places 0 on this biome's tiles (`called_out_tiles.csv`).
- `RM_AncientBloodRainVent` 1: a called-out mark; the plan places 0 on this biome's tiles (`called_out_tiles.csv`).
- `RM_AncientGrayPallVent` 1: a called-out mark; the plan places 0 on this biome's tiles (`called_out_tiles.csv`).
- `SteamGeysers_Increased` 1: it is not at home here (its homes: the Forge, the Scald, the Weeping Stones, the Greentide, the Webwork).

## What a rule sets here

- Sea coast, by the real neighbours: straight coast 1.
- High ground, by the heights of the neighbours: cliffs 17, mountain 33, valley 12.
- Solar power by the sun's height, weather by the biome and the planet's wind and rain, pollution by his ruling: no mark.

## Called-out marks that the plan puts on this biome's tiles

Dead sarlacc 5, Fuel works 1, Giant bones 5, Great cavern 3, Junk field 4, Oasis 14, Old garrison 2, Old quarry 1, Old vault 2, Old vent 4, Rich lode 2, Ruins 5, Sarlacc 5, Uplink 1.

Today 186 tiles of this biome show a mark on the world map; the list is `called_out_tiles.csv`.
