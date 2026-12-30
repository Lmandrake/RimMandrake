# The Grey Sea (`RM_GreySea`): what folds into its map generator

A hand-over page of the plan `design/specs/2026-12-30-marks-and-landforms/PLAN.md`, for the builder of this biome. It is made by `pages.py` from the planet of 2026-12-30; run that program again after a change of `ideas.py`.

- Tiles of this biome on the planet: 472.
- Nature pass or ecosystem report: sea floor repair of 2026-12-29, no nature pass: `~/hansolo/concepts/NaturePass/SEAS_2026-12-29.md`.
- Its class in the nature pass: LIGHT PASS.

## What the generator makes, on some maps

The generator rolls each line below when the map is made, from the tile's number, so the same tile gives the same map on every visit. The world map says nothing of it before the landing. Where the game has a tile mutator for the thing, the generator uses that mutator (Truestore, biomes overview: use mutators as much as possible).

| what folds in | how often | what it looks like here | the kinds, with their tiles of today |
|---|---|---|---|
| Richer and poorer maps: more or fewer animals and plants, a herd's home ground, fertile soil | 1 map in 3 | The same biome, fuller or emptier: more or fewer animals and plants, one kind of animal at home on the map, a stretch of rich soil. The nature pass's law gives the range. | `AnimalLife_Increased` 5, `AnimalHabitat` 172 |

How often is today's share of the biome's tiles, so the planet keeps the variety that it has; "every map" is set by hand where the thing is the place itself. A builder may change a number with a reason.

## Notes for the builder

- A sea is its floor: no coast, island, ice or beach mark belongs on a sea tile. 172 tiles carry `AnimalHabitat`. Check whether the Brine Elders (one on each tile, Truestore) stand on that mark before it leaves a tile.
- The small pools of brine round this sea are bodies of fewer than 10 tiles: the land beside them gets the shape pool shore.

## What leaves this biome's tiles

- `VEE_SaltPlains` 17: it is not at home here (its homes: the Wastes, the Long Shade, the Stillsand, the Leaning Scrub, the Cracked Lands).
- `IceDunes` 16: dropped. A sea is its floor, and nobody stands on its surface (Truestore). All 48 of these marks lie on sea-floor tiles.
- `Iceberg` 15: dropped. A sea is its floor, and nobody stands on its surface (Truestore). All 48 of these marks lie on sea-floor tiles.
- `VEE_DeepSnow` 12: dropped. A sea is its floor, and nobody stands on its surface (Truestore). All 48 of these marks lie on sea-floor tiles.
- `MixedBiome` 1: dropped. It mixes the plants and animals of the next biome into the map. Each biome's life is being ordered by its own pass, and two of the neighbours on this planet do not even share a chemistry. 326 tiles.

## What a rule sets here

- Solar power by the sun's height, weather by the biome and the planet's wind and rain, pollution by his ruling: no mark.

## Called-out marks that the plan puts on this biome's tiles

None.

Today 34 tiles of this biome show a mark on the world map; the list is `called_out_tiles.csv`.
