# The Auroral Umbra (`RUT_Umbra`): what folds into its map generator

A hand-over page of the plan `design/specs/2026-12-30-marks-and-landforms/PLAN.md`, for the builder of this biome. It is made by `pages.py` from the planet of 2026-12-30; run that program again after a change of `ideas.py`.

- Tiles of this biome on the planet: 2531.
- Nature pass or ecosystem report: none yet. Its row in `~/hansolo/concepts/NaturePass/BIOMES.md` gives its class and its place in the order.
- Its class in the nature pass: ROSTER FIRST.

## What the generator makes, on some maps

The generator rolls each line below when the map is made, from the tile's number, so the same tile gives the same map on every visit. The world map says nothing of it before the landing. Where the game has a tile mutator for the thing, the generator uses that mutator (Truestore, biomes overview: use mutators as much as possible).

| what folds in | how often | what it looks like here | the kinds, with their tiles of today |
|---|---|---|---|
| Richer and poorer maps: more or fewer animals and plants, a herd's home ground, fertile soil | 1 map in 50 | The same biome, fuller or emptier: more or fewer animals and plants, one kind of animal at home on the map, a stretch of rich soil. The nature pass's law gives the range. | `AnimalLife_Increased` 1, `VEE_PoisonousFlora` 23 |
| Caves in the rock, cave pools | 1 map in 4 | Small caves in the rock; on some maps water stands in them. | `Caves` 544, `UndergroundCave` 23 |
| Broken rock: chasm, canyons, jagged rocks, ridge, stone forest, twisted scar, crater | 1 map in 30 | A chasm, winding canyons, thin jagged ridges, one ridge that halves the map, a forest of stone spires, hills twisted by an old machine, or one crater. | `Chasm` 1, `VEE_SerpentineCanyons` 1, `VEE_JaggedRocks` 2, `VEE_RockRidge` 2, `VEE_StoneForest` 1, `TerraformingScar` 72, `VEE_MeteorCrater` 4 |
| Radiation in the ground | 1 map in 20 (new here) | A weak radiation over the whole map. | none today |
| Flesh pits | 1 map in 20 (new here) | Openings in the ground that lead to a cave of flesh; what lives there dies in strong sun. | none today |

How often is today's share of the biome's tiles, so the planet keeps the variety that it has; "every map" is set by hand where the thing is the place itself. A builder may change a number with a reason.

## What leaves this biome's tiles

- `MineralRich` 43: a called-out mark; the plan places 3 on this biome's tiles (`called_out_tiles.csv`).
- `VEE_DeepOreRich` 10: a called-out mark; the plan places 3 on this biome's tiles (`called_out_tiles.csv`).
- `AncientRuins_Frozen` 7: a called-out mark; the plan places 4 on this biome's tiles (`called_out_tiles.csv`).
- `VEE_DeepOreDevoid` 6: it is not at home here (its homes: the Stillsand, the Long Shade, the Wastes, the Leaning Scrub).
- `VEE_MineralDevoid` 6: it is not at home here (its homes: the Stillsand, the Long Shade, the Wastes, the Leaning Scrub).
- `AncientRuins` 3: a called-out mark; the plan places 0 on this biome's tiles (`called_out_tiles.csv`).
- `AncientWarehouse` 3: a called-out mark; the plan places 1 on this biome's tiles (`called_out_tiles.csv`).
- `MixedBiome` 3: dropped. It mixes the plants and animals of the next biome into the map. Each biome's life is being ordered by its own pass, and two of the neighbours on this planet do not even share a chemistry. 326 tiles.
- `Sandy` 1: it is not at home here (its homes: the Stillsand, the Long Shade, the Wastes).
- `SunnyMutator` 1: dropped. Clear weather more often. The sun stands still: 23 of the 145 marks lie on the Rot, at the edge of night.

## What a rule sets here

- Sea coast, by the real neighbours: bay 15, island 1, peninsula 5, pool shore 10, straight coast 22.
- High ground, by the heights of the neighbours: cliffs 45, hollow 2, mountain 203, valley 67.
- Solar power by the sun's height, weather by the biome and the planet's wind and rain, pollution by his ruling: no mark.

## Called-out marks that the plan puts on this biome's tiles

Fuel works 1, Great cavern 6, Junk field 2, Old garrison 1, Old vault 2, Rich lode 3, Ruins 4, Uplink 1.

Today 55 tiles of this biome show a mark on the world map; the list is `called_out_tiles.csv`.
