# The Wastes (`RM_Wastes`): what folds into its map generator

A hand-over page of the plan `design/specs/2026-12-30-marks-and-landforms/PLAN.md`, for the builder of this biome. It is made by `pages.py` from the planet of 2026-12-30; run that program again after a change of `ideas.py`.

- Tiles of this biome on the planet: 426.
- Nature pass or ecosystem report: none yet. Its row in `~/hansolo/concepts/NaturePass/BIOMES.md` gives its class and its place in the order.
- Its class in the nature pass: FULL PASS, after the last paint.

## What the generator makes, on some maps

The generator rolls each line below when the map is made, from the tile's number, so the same tile gives the same map on every visit. The world map says nothing of it before the landing. Where the game has a tile mutator for the thing, the generator uses that mutator (Truestore, biomes overview: use mutators as much as possible).

| what folds in | how often | what it looks like here | the kinds, with their tiles of today |
|---|---|---|---|
| Sand country: dunes, pebble dunes, quicksand, red sand | 1 map in 18 | Open dune fields with little growth; on rarer maps round pebbles, red iron sand, or soft pits that slow a walker. Junk, ruins and old structures still come: only the sand changes. | `Dunes` 23, `VEE_QuicksandDunes` 1 |
| Where water was: dry lake, dry river, salt plain, dust bowl, dry ground, old delta | every map | A flat white pan of salt or a cracked lake bed in the low part of the map; a dry river bed that crosses it; a fan of old channels near a sea. | `VEE_DryRiver` 3, `VEE_SaltPlains` 19, `VEE_DustBowl` 5, `DryGround` 6, `VEE_AlluvialFan` 1, `VEE_Fertility_Reduced` 1 |
| Ground with no ore | 1 map in 5 | Open ground with no ore veins and nothing under a deep drill; rock islands keep their ore. | `VEE_DeepOreDevoid` 94, `VEE_MineralDevoid` 94 |
| Plants of ours that a mark adds (hubba gourd, chakroot, jogan, nysillin) | 1 map in 50 | A few food plants of ours in the lee of rocks, by the biome's roster. | `RSW_WildTattooinePlants` 3 |
| Richer and poorer maps: more or fewer animals and plants, a herd's home ground, fertile soil | 1 map in 47 | The same biome, fuller or emptier: more or fewer animals and plants, one kind of animal at home on the map, a stretch of rich soil. The nature pass's law gives the range. | `AnimalLife_Increased` 3, `AnimalLife_Decreased` 4, `AnimalHabitat` 1, `VEE_PlantLife_Overgrown` 1 |
| Caves in the rock, cave pools | 1 map in 50 | Small caves in the rock; on some maps water stands in them. | `UndergroundCave` 1 |
| Broken rock: chasm, canyons, jagged rocks, ridge, stone forest, twisted scar, crater | 1 map in 33 | A chasm, winding canyons, thin jagged ridges, one ridge that halves the map, a forest of stone spires, hills twisted by an old machine, or one crater. | `Chasm` 2, `VEE_SerpentineCanyons` 1, `TerraformingScar` 9, `VEE_ToxicCrater` 1 |
| Radiation in the ground | 1 map in 20 (new here) | A weak radiation over the whole map. | none today |
| The kind of a beach: gravel | 1 map in 50 | The beach is gravel and round stones, not sand. | `VEE_GravelBeach` 2 |

How often is today's share of the biome's tiles, so the planet keeps the variety that it has; "every map" is set by hand where the thing is the place itself. A builder may change a number with a reason.

## What leaves this biome's tiles

- `SunnyMutator` 12: dropped. Clear weather more often. The sun stands still: 23 of the 145 marks lie on the Rot, at the edge of night.
- `Junkyard` 9: a called-out mark; the plan places 2 on this biome's tiles (`called_out_tiles.csv`).
- `Stockpile` 8: a called-out mark; the plan places 0 on this biome's tiles (`called_out_tiles.csv`).
- `VEE_FloodPlains` 7: it is not at home here (its homes: the Greentide, the Webwork, the Fever Wood, the Miasma, the Rot, the Contagion).
- `MineralRich` 6: a called-out mark; the plan places 1 on this biome's tiles (`called_out_tiles.csv`).
- `VEE_RisingWaters` 6: dropped. It floods the coast by a clock. This world has no moon and no clock (Truestore, the Miasma): the sea comes in by surges, and the surge of the Miasma is that biome's own. 90 tiles.
- `AncientRuins` 5: a called-out mark; the plan places 1 on this biome's tiles (`called_out_tiles.csv`).
- `ToxicLake` 4: it is not at home here (its homes: the Rust Cathedral, the Warscar, the Scald).
- `Marshy` 3: it is not at home here (its homes: the Greentide, the Webwork, the Fever Wood, the Miasma, the Rot, the Contagion).
- `MixedBiome` 3: dropped. It mixes the plants and animals of the next biome into the map. Each biome's life is being ordered by its own pass, and two of the neighbours on this planet do not even share a chemistry. 326 tiles.
- `AncientWarehouse` 2: a called-out mark; the plan places 1 on this biome's tiles (`called_out_tiles.csv`).
- `Oasis` 2: a called-out mark; the plan places 0 on this biome's tiles (`called_out_tiles.csv`).
- `Pond` 2: it is not at home here (its homes: the Greentide, the Webwork, the Fever Wood, the Miasma, the Rot, the Contagion).
- `RM_AncientBloodRainVent` 2: a called-out mark; the plan places 0 on this biome's tiles (`called_out_tiles.csv`).
- `RM_AncientFreezingVent` 2: a called-out mark; the plan places 0 on this biome's tiles (`called_out_tiles.csv`).
- `RM_AncientGrayPallVent` 2: a called-out mark; the plan places 0 on this biome's tiles (`called_out_tiles.csv`).
- `VEE_Cactus_Beavertail` 2: dropped. Each biome's plants are its own roster, made by the nature pass. These 516 marks add cotton, cocoa, oaks and cacti of the base game.
- `VEE_Cenotes` 2: it is not at home here (its homes: the Rot).
- `AncientSmokeVent` 1: a called-out mark; the plan places 0 on this biome's tiles (`called_out_tiles.csv`).
- `AncientUplink` 1: a called-out mark; the plan places 0 on this biome's tiles (`called_out_tiles.csv`).
- `RM_TarLakes` 1: it is not at home here (its homes: the Sump).
- `VEE_Cactus_OrganPipe` 1: dropped. Each biome's plants are its own roster, made by the nature pass. These 516 marks add cotton, cocoa, oaks and cacti of the base game.
- `VEE_DeepOreRich` 1: a called-out mark; the plan places 0 on this biome's tiles (`called_out_tiles.csv`).
- `VEE_MineableComponentSpacer` 1: it is not at home here (its homes: the Rust Cathedral, the Warscar, the Scald).
- `VEE_SulfuricLake` 1: it is not at home here (its homes: the Rust Cathedral, the Warscar, the Scald).

## What a rule sets here

- Sea coast, by the real neighbours: bay 5, peninsula 1, pool shore 2, straight coast 33.
- High ground, by the heights of the neighbours: mountain 2.
- River marks, by the river links: River 3.
- Solar power by the sun's height, weather by the biome and the planet's wind and rain, pollution by his ruling: no mark.

## Called-out marks that the plan puts on this biome's tiles

Junk field 2, Old harbor 2, Old quarry 1, Old vault 1, Old vent 1.

Today 32 tiles of this biome show a mark on the world map; the list is `called_out_tiles.csv`.
