# The Warscar (`RM_Warscar`): what folds into its map generator

A hand-over page of the plan `design/specs/2026-12-30-marks-and-landforms/PLAN.md`, for the builder of this biome. It is made by `pages.py` from the planet of 2026-12-30; run that program again after a change of `ideas.py`.

- Tiles of this biome on the planet: 90.
- Nature pass or ecosystem report: none yet. Its row in `~/hansolo/concepts/NaturePass/BIOMES.md` gives its class and its place in the order.
- Its class in the nature pass: LEAVE.

## What the generator makes, on some maps

The generator rolls each line below when the map is made, from the tile's number, so the same tile gives the same map on every visit. The world map says nothing of it before the landing. Where the game has a tile mutator for the thing, the generator uses that mutator (Truestore, biomes overview: use mutators as much as possible).

| what folds in | how often | what it looks like here | the kinds, with their tiles of today |
|---|---|---|---|
| Richer and poorer maps: more or fewer animals and plants, a herd's home ground, fertile soil | 1 map in 8 | The same biome, fuller or emptier: more or fewer animals and plants, one kind of animal at home on the map, a stretch of rich soil. The nature pass's law gives the range. | `AnimalLife_Increased` 6, `AnimalLife_Decreased` 1, `PlantLife_Increased` 4 |
| Broken rock: chasm, canyons, jagged rocks, ridge, stone forest, twisted scar, crater | 1 map in 9 | A chasm, winding canyons, thin jagged ridges, one ridge that halves the map, a forest of stone spires, hills twisted by an old machine, or one crater. | `TerraformingScar` 10 |
| The machine city's own: derelict clusters, ship chunks, spacer parts, sour lakes and canals | every map | Dead machine clusters, chunks of a fallen ship, old parts in the rock, and water that is sour or poisoned. | `VEE_SulfuricLake` 4 |
| Toxic gas geysers | 1 map in 20 (new here) | A few geysers that breathe toxic gas, at the dead machines. | none today |

How often is today's share of the biome's tiles, so the planet keeps the variety that it has; "every map" is set by hand where the thing is the place itself. A builder may change a number with a reason.

## Notes for the builder

- Junk is the place: `Junkyard` folds in here and is a called-out Junk field everywhere else.

## What leaves this biome's tiles

- `AncientRuins` 9: a called-out mark; the plan places 2 on this biome's tiles (`called_out_tiles.csv`).
- `AncientGarrison` 6: a called-out mark; the plan places 1 on this biome's tiles (`called_out_tiles.csv`).
- `AncientUplink` 4: a called-out mark; the plan places 0 on this biome's tiles (`called_out_tiles.csv`).
- `Junkyard` 4: it folds into this biome: the generator makes it, and the world map shows no mark of it.
- `Stockpile` 4: a called-out mark; the plan places 0 on this biome's tiles (`called_out_tiles.csv`).
- `VEE_RottenStench` 4: it is not at home here (its homes: the Fever Wood, the Miasma, the Greentide).
- `Sandy` 3: it is not at home here (its homes: the Stillsand, the Long Shade, the Wastes).
- `DryGround` 1: it is not at home here (its homes: the Wastes, the Long Shade, the Stillsand, the Leaning Scrub, the Cracked Lands).
- `MineralRich` 1: a called-out mark; the plan places 0 on this biome's tiles (`called_out_tiles.csv`).
- `SunnyMutator` 1: dropped. Clear weather more often. The sun stands still: 23 of the 145 marks lie on the Rot, at the edge of night.

## What a rule sets here

- River marks, by the river links: River 3.
- Solar power by the sun's height, weather by the biome and the planet's wind and rain, pollution by his ruling: no mark.

## Called-out marks that the plan puts on this biome's tiles

Launch site 1, Old garrison 1, Old vent 1, Ruins 1.

Today 30 tiles of this biome show a mark on the world map; the list is `called_out_tiles.csv`.
