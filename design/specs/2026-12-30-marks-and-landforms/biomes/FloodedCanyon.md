# The Cracked Lands (`RM_FloodedCanyon`): what folds into its map generator

A hand-over page of the plan `design/specs/2026-12-30-marks-and-landforms/PLAN.md`, for the builder of this biome. It is made by `pages.py` from the planet of 2026-12-30; run that program again after a change of `ideas.py`.

- Tiles of this biome on the planet: 288.
- Nature pass or ecosystem report: none yet. Its row in `~/hansolo/concepts/NaturePass/BIOMES.md` gives its class and its place in the order.
- Its class in the nature pass: FULL PASS.

## What the generator makes, on some maps

The generator rolls each line below when the map is made, from the tile's number, so the same tile gives the same map on every visit. The world map says nothing of it before the landing. Where the game has a tile mutator for the thing, the generator uses that mutator (Truestore, biomes overview: use mutators as much as possible).

| what folds in | how often | what it looks like here | the kinds, with their tiles of today |
|---|---|---|---|
| Where water was: dry lake, dry river, salt plain, dust bowl, dry ground, old delta | 1 map in 8 | A flat white pan of salt or a cracked lake bed in the low part of the map; a dry river bed that crosses it; a fan of old channels near a sea. | `DryLake` 27, `VEE_DryRiver` 6, `VEE_DustBowl` 1, `VEE_PlantLife_Decimated` 1, `VEE_Fertility_Reduced` 1 |
| Richer and poorer maps: more or fewer animals and plants, a herd's home ground, fertile soil | 1 map in 9 | The same biome, fuller or emptier: more or fewer animals and plants, one kind of animal at home on the map, a stretch of rich soil. The nature pass's law gives the range. | `AnimalLife_Increased` 19, `AnimalLife_Decreased` 6, `AnimalHabitat` 3, `VEE_PlantLife_Overgrown` 3, `VEE_NoTrees` 3 |
| Caves in the rock, cave pools | 1 map in 10 | Small caves in the rock; on some maps water stands in them. | `Caves` 24, `CaveLakes` 5 |
| Broken rock: chasm, canyons, jagged rocks, ridge, stone forest, twisted scar, crater | every map | A chasm, winding canyons, thin jagged ridges, one ridge that halves the map, a forest of stone spires, hills twisted by an old machine, or one crater. | `Chasm` 1 |

How often is today's share of the biome's tiles, so the planet keeps the variety that it has; "every map" is set by hand where the thing is the place itself. A builder may change a number with a reason.

## Notes for the builder

- Canyons are this biome: its generator makes them on every map; the rock walls of the canyon floor are cover (his card of 2026-11-19).

## What leaves this biome's tiles

- `MineralRich` 34: a called-out mark; the plan places 2 on this biome's tiles (`called_out_tiles.csv`).
- `Oasis` 23: a called-out mark; the plan places 2 on this biome's tiles (`called_out_tiles.csv`).
- `SunnyMutator` 16: dropped. Clear weather more often. The sun stands still: 23 of the 145 marks lie on the Rot, at the edge of night.
- `VEE_DeepOreRich` 16: a called-out mark; the plan places 1 on this biome's tiles (`called_out_tiles.csv`).
- `MixedBiome` 11: dropped. It mixes the plants and animals of the next biome into the map. Each biome's life is being ordered by its own pass, and two of the neighbours on this planet do not even share a chemistry. 326 tiles.
- `Stockpile` 7: a called-out mark; the plan places 0 on this biome's tiles (`called_out_tiles.csv`).
- `AncientRuins` 6: a called-out mark; the plan places 1 on this biome's tiles (`called_out_tiles.csv`).
- `AncientGarrison` 4: a called-out mark; the plan places 0 on this biome's tiles (`called_out_tiles.csv`).
- `Junkyard` 4: a called-out mark; the plan places 0 on this biome's tiles (`called_out_tiles.csv`).
- `AncientQuarry` 3: a called-out mark; the plan places 1 on this biome's tiles (`called_out_tiles.csv`).
- `LavaCaves` 3: it is not at home here (its homes: the Forge, the Scald, the Weeping Stones, the Greentide, the Webwork).
- `Muddy` 3: it is not at home here (its homes: the Greentide, the Webwork, the Fever Wood, the Miasma, the Rot, the Contagion).
- `VEE_DeepOreDevoid` 3: it is not at home here (its homes: the Stillsand, the Long Shade, the Wastes, the Leaning Scrub).
- `VEE_FloodPlains` 3: it is not at home here (its homes: the Greentide, the Webwork, the Fever Wood, the Miasma, the Rot, the Contagion).
- `VEE_MineralDevoid` 3: it is not at home here (its homes: the Stillsand, the Long Shade, the Wastes, the Leaning Scrub).
- `WildPlants` 3: dropped. Each biome's plants are its own roster, made by the nature pass. These 516 marks add cotton, cocoa, oaks and cacti of the base game.
- `AncientUplink` 2: a called-out mark; the plan places 1 on this biome's tiles (`called_out_tiles.csv`).
- `Dunes` 2: it is not at home here (its homes: the Stillsand, the Long Shade, the Wastes).
- `AbandonedColonyTribal` 1: a called-out mark; the plan places 0 on this biome's tiles (`called_out_tiles.csv`).
- `AncientWarehouse` 1: a called-out mark; the plan places 0 on this biome's tiles (`called_out_tiles.csv`).
- `Pond` 1: it is not at home here (its homes: the Greentide, the Webwork, the Fever Wood, the Miasma, the Rot, the Contagion).
- `VEE_GravelBeach` 1: it is not at home here (its homes: the Leaning Scrub, the Rot, the Wastes).

## What a rule sets here

- Sea coast, by the real neighbours: bay 1, straight coast 14.
- High ground, by the heights of the neighbours: cliffs 15, hollow 1, mountain 29, valley 3.
- River marks, by the river links: Headwater 2.
- Solar power by the sun's height, weather by the biome and the planet's wind and rain, pollution by his ruling: no mark.

## Called-out marks that the plan puts on this biome's tiles

Great cavern 2, Oasis 2, Old quarry 1, Rich lode 1, Ruins 1, Uplink 1.

Today 112 tiles of this biome show a mark on the world map; the list is `called_out_tiles.csv`.
