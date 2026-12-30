# The Fever Wood (`RM_FeverWood`): what folds into its map generator

A hand-over page of the plan `design/specs/2026-12-30-marks-and-landforms/PLAN.md`, for the builder of this biome. It is made by `pages.py` from the planet of 2026-12-30; run that program again after a change of `ideas.py`.

- Tiles of this biome on the planet: 52.
- Nature pass or ecosystem report: none yet. Its row in `~/hansolo/concepts/NaturePass/BIOMES.md` gives its class and its place in the order.
- Its class in the nature pass: FULL PASS.

## What the generator makes, on some maps

The generator rolls each line below when the map is made, from the tile's number, so the same tile gives the same map on every visit. The world map says nothing of it before the landing. Where the game has a tile mutator for the thing, the generator uses that mutator (Truestore, biomes overview: use mutators as much as possible).

| what folds in | how often | what it looks like here | the kinds, with their tiles of today |
|---|---|---|---|
| Richer and poorer maps: more or fewer animals and plants, a herd's home ground, fertile soil | 1 map in 4 | The same biome, fuller or emptier: more or fewer animals and plants, one kind of animal at home on the map, a stretch of rich soil. The nature pass's law gives the range. | `AnimalLife_Increased` 14 |
| Wet ground: marsh, mud, ponds, lakes, wetland, flood plain, slow river, river island | every map | Open pools and a lake among the trees, marsh and mud between firm ground, a river that spreads over its banks or slows to a chain of pools, an island in the river. | `Marshy` 31, `Muddy` 4, `Pond` 11, `VEE_FloodPlains` 10, `VEE_StagnantRivulet` 17 |
| Swarm country: locusts, hive nests, more infestations, the great hive, sickness, stench | every map | Nests of swarming insects, locusts that come for the grass, a great hive under high ground, foul air and more sickness. | `RM_LocustPlagues` 14, `RM_SwarmHiveNests` 19, `VEE_IncreasedInfestations` 18, `InsectMegahive` 18, `VEE_IncreasedDiseases` 8, `VEE_RottenStench` 20, `VEE_RotstinkVents` 10 |

How often is today's share of the biome's tiles, so the planet keeps the variety that it has; "every map" is set by hand where the thing is the place itself. A builder may change a number with a reason.

## Notes for the builder

- Open pools as in the Greentide: his words of 2026-12-29 on the oases of the jungle. The Conductor took the oasis marks off this biome on that day.

## What leaves this biome's tiles

- `MixedBiome` 1: dropped. It mixes the plants and animals of the next biome into the map. Each biome's life is being ordered by its own pass, and two of the neighbours on this planet do not even share a chemistry. 326 tiles.

## What a rule sets here

- High ground, by the heights of the neighbours: mountain 2.
- Solar power by the sun's height, weather by the biome and the planet's wind and rain, pollution by his ruling: no mark.

## Called-out marks that the plan puts on this biome's tiles

Old vault 1, Ruins 1.

Today 3 tiles of this biome show a mark on the world map; the list is `called_out_tiles.csv`.
