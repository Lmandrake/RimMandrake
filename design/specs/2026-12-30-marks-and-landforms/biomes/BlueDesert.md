# The Blue Desert (`RM_BlueDesert`): what folds into its map generator

A hand-over page of the plan `design/specs/2026-12-30-marks-and-landforms/PLAN.md`, for the builder of this biome. It is made by `pages.py` from the planet of 2026-12-30; run that program again after a change of `ideas.py`.

- Tiles of this biome on the planet: 1001.
- Nature pass or ecosystem report: none yet. Its row in `~/hansolo/concepts/NaturePass/BIOMES.md` gives its class and its place in the order.
- Its class in the nature pass: ROSTER FIRST.

## What the generator makes, on some maps

The generator rolls each line below when the map is made, from the tile's number, so the same tile gives the same map on every visit. The world map says nothing of it before the landing. Where the game has a tile mutator for the thing, the generator uses that mutator (Truestore, biomes overview: use mutators as much as possible).

| what folds in | how often | what it looks like here | the kinds, with their tiles of today |
|---|---|---|---|
| Richer and poorer maps: more or fewer animals and plants, a herd's home ground, fertile soil | 1 map in 50 | The same biome, fuller or emptier: more or fewer animals and plants, one kind of animal at home on the map, a stretch of rich soil. The nature pass's law gives the range. | `AnimalLife_Increased` 2, `AnimalHabitat` 3, `PlantLife_Increased` 1, `VEE_PlantLife_Overgrown` 1, `Fertile` 1, `VEE_PoisonousFlora` 11 |
| Caves in the rock, cave pools | 1 map in 3 | Small caves in the rock; on some maps water stands in them. | `Caves` 291, `CaveLakes` 5 |
| Broken rock: chasm, canyons, jagged rocks, ridge, stone forest, twisted scar, crater | 1 map in 26 | A chasm, winding canyons, thin jagged ridges, one ridge that halves the map, a forest of stone spires, hills twisted by an old machine, or one crater. | `Chasm` 4, `VEE_SerpentineCanyons` 3, `VEE_JaggedRocks` 3, `VEE_RockRidge` 2, `TerraformingScar` 26 |
| Flesh pits | 1 map in 50 | Openings in the ground that lead to a cave of flesh; what lives there dies in strong sun. | `VEE_FleshPits` 2 |

How often is today's share of the biome's tiles, so the planet keeps the variety that it has; "every map" is set by hand where the thing is the place itself. A builder may change a number with a reason.

## What leaves this biome's tiles

- `MineralRich` 30: a called-out mark; the plan places 0 on this biome's tiles (`called_out_tiles.csv`).
- `VEE_DeepOreDevoid` 13: it is not at home here (its homes: the Stillsand, the Long Shade, the Wastes, the Leaning Scrub).
- `VEE_MineralDevoid` 13: it is not at home here (its homes: the Stillsand, the Long Shade, the Wastes, the Leaning Scrub).
- `MixedBiome` 12: dropped. It mixes the plants and animals of the next biome into the map. Each biome's life is being ordered by its own pass, and two of the neighbours on this planet do not even share a chemistry. 326 tiles.
- `AncientRuins` 9: a called-out mark; the plan places 0 on this biome's tiles (`called_out_tiles.csv`).
- `AncientWarehouse` 7: a called-out mark; the plan places 2 on this biome's tiles (`called_out_tiles.csv`).
- `VEE_DeepOreRich` 6: a called-out mark; the plan places 0 on this biome's tiles (`called_out_tiles.csv`).
- `Cavern` 4: a called-out mark; the plan places 2 on this biome's tiles (`called_out_tiles.csv`).
- `Stockpile` 4: a called-out mark; the plan places 0 on this biome's tiles (`called_out_tiles.csv`).
- `VEE_Cenotes` 4: it is not at home here (its homes: the Rot).
- `ToxicLake` 2: it is not at home here (its homes: the Rust Cathedral, the Warscar, the Scald).
- `AncientRuins_Frozen` 1: a called-out mark; the plan places 0 on this biome's tiles (`called_out_tiles.csv`).
- `Muddy` 1: it is not at home here (its homes: the Greentide, the Webwork, the Fever Wood, the Miasma, the Rot, the Contagion).
- `SunnyMutator` 1: dropped. Clear weather more often. The sun stands still: 23 of the 145 marks lie on the Rot, at the edge of night.

## What a rule sets here

- High ground, by the heights of the neighbours: basin 1, cliffs 24, hollow 1, mountain 77, valley 6.
- Solar power by the sun's height, weather by the biome and the planet's wind and rain, pollution by his ruling: no mark.

## Called-out marks that the plan puts on this biome's tiles

Great cavern 2, Junk field 2, Old garrison 2, Old vault 2.

Today 51 tiles of this biome show a mark on the world map; the list is `called_out_tiles.csv`.
