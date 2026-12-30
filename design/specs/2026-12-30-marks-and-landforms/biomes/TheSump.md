# The Sump (`RM_TheSump`): what folds into its map generator

A hand-over page of the plan `design/specs/2026-12-30-marks-and-landforms/PLAN.md`, for the builder of this biome. It is made by `pages.py` from the planet of 2026-12-30; run that program again after a change of `ideas.py`.

- Tiles of this biome on the planet: 170.
- Nature pass or ecosystem report: none yet. Its row in `~/hansolo/concepts/NaturePass/BIOMES.md` gives its class and its place in the order.
- Its class in the nature pass: ROSTER FIRST.

## What the generator makes, on some maps

The generator rolls each line below when the map is made, from the tile's number, so the same tile gives the same map on every visit. The world map says nothing of it before the landing. Where the game has a tile mutator for the thing, the generator uses that mutator (Truestore, biomes overview: use mutators as much as possible).

| what folds in | how often | what it looks like here | the kinds, with their tiles of today |
|---|---|---|---|
| Richer and poorer maps: more or fewer animals and plants, a herd's home ground, fertile soil | 1 map in 50 | The same biome, fuller or emptier: more or fewer animals and plants, one kind of animal at home on the map, a stretch of rich soil. The nature pass's law gives the range. | `AnimalLife_Increased` 1 |
| Broken rock: chasm, canyons, jagged rocks, ridge, stone forest, twisted scar, crater | 1 map in 24 | A chasm, winding canyons, thin jagged ridges, one ridge that halves the map, a forest of stone spires, hills twisted by an old machine, or one crater. | `TerraformingScar` 7 |
| Tar lakes | every map | Shallow and deep tar that nobody crosses or bridges. | `RM_TarLakes` 3 |

How often is today's share of the biome's tiles, so the planet keeps the variety that it has; "every map" is set by hand where the thing is the place itself. A builder may change a number with a reason.

## What leaves this biome's tiles

- `VEE_SaltPlains` 37: it is not at home here (its homes: the Wastes, the Long Shade, the Stillsand, the Leaning Scrub, the Cracked Lands).
- `VEE_DeepOreDevoid` 20: it is not at home here (its homes: the Stillsand, the Long Shade, the Wastes, the Leaning Scrub).
- `VEE_MineralDevoid` 20: it is not at home here (its homes: the Stillsand, the Long Shade, the Wastes, the Leaning Scrub).
- `VEE_RisingWaters` 8: dropped. It floods the coast by a clock. This world has no moon and no clock (Truestore, the Miasma): the sea comes in by surges, and the surge of the Miasma is that biome's own. 90 tiles.
- `Junkyard` 4: a called-out mark; the plan places 0 on this biome's tiles (`called_out_tiles.csv`).
- `RSW_WildGalacticPlants` 2: it is not at home here (its homes: the Stillsand, the Leaning Scrub, the Wastes).
- `VEE_Cactus_Beavertail` 2: dropped. Each biome's plants are its own roster, made by the nature pass. These 516 marks add cotton, cocoa, oaks and cacti of the base game.
- `VEE_Cenotes` 2: it is not at home here (its homes: the Rot).
- `MixedBiome` 1: dropped. It mixes the plants and animals of the next biome into the map. Each biome's life is being ordered by its own pass, and two of the neighbours on this planet do not even share a chemistry. 326 tiles.
- `Stockpile` 1: a called-out mark; the plan places 0 on this biome's tiles (`called_out_tiles.csv`).
- `VEE_Cactus_OrganPipe` 1: dropped. Each biome's plants are its own roster, made by the nature pass. These 516 marks add cotton, cocoa, oaks and cacti of the base game.
- `VEE_FleshPits` 1: it is not at home here (its homes: the Abyss, the Blue Desert, the Auroral Umbra, the Sleeping Ice).
- `VEE_GravelBeach` 1: it is not at home here (its homes: the Leaning Scrub, the Rot, the Wastes).
- `VEE_MineableComponentSpacer` 1: it is not at home here (its homes: the Rust Cathedral, the Warscar, the Scald).
- `VEE_StagnantRivulet` 1: it is not at home here (its homes: the Greentide, the Webwork, the Fever Wood, the Miasma, the Rot, the Contagion).

## What a rule sets here

- Sea coast, by the real neighbours: bay 3, straight coast 9.
- Solar power by the sun's height, weather by the biome and the planet's wind and rain, pollution by his ruling: no mark.

## Called-out marks that the plan puts on this biome's tiles

Old garrison 1, Old harbor 1, Ruins 1.

Today 10 tiles of this biome show a mark on the world map; the list is `called_out_tiles.csv`.
