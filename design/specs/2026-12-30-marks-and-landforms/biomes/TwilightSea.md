# The Twilight Sea (`RM_TwilightSea`): what folds into its map generator

A hand-over page of the plan `design/specs/2026-12-30-marks-and-landforms/PLAN.md`, for the builder of this biome. It is made by `pages.py` from the planet of 2026-12-30; run that program again after a change of `ideas.py`.

- Tiles of this biome on the planet: 607.
- Nature pass or ecosystem report: sea floor repair of 2026-12-29, no nature pass: `~/hansolo/concepts/NaturePass/SEAS_2026-12-29.md`.
- Its class in the nature pass: LIGHT PASS.

## What the generator makes, on some maps

The generator rolls each line below when the map is made, from the tile's number, so the same tile gives the same map on every visit. The world map says nothing of it before the landing. Where the game has a tile mutator for the thing, the generator uses that mutator (Truestore, biomes overview: use mutators as much as possible).

| what folds in | how often | what it looks like here | the kinds, with their tiles of today |
|---|---|---|---|
| Richer and poorer maps: more or fewer animals and plants, a herd's home ground, fertile soil | 1 map in 14 | The same biome, fuller or emptier: more or fewer animals and plants, one kind of animal at home on the map, a stretch of rich soil. The nature pass's law gives the range. | `AnimalLife_Increased` 25, `AnimalLife_Decreased` 2, `AnimalHabitat` 1, `VEE_PlantLife_Overgrown` 2, `Fertile` 1, `VEE_MarineSanctuary` 15 |

How often is today's share of the biome's tiles, so the planet keeps the variety that it has; "every map" is set by hand where the thing is the place itself. A builder may change a number with a reason.

## Notes for the builder

- A sea is its floor: no coast, island, ice or beach mark belongs on a sea tile.

## What leaves this biome's tiles

- `VEE_GravelBeach` 21: it is not at home here (its homes: the Leaning Scrub, the Rot, the Wastes).
- `VEE_Cenotes` 7: it is not at home here (its homes: the Rot).
- `Iceberg` 5: dropped. A sea is its floor, and nobody stands on its surface (Truestore). All 48 of these marks lie on sea-floor tiles.
- `MixedBiome` 5: dropped. It mixes the plants and animals of the next biome into the map. Each biome's life is being ordered by its own pass, and two of the neighbours on this planet do not even share a chemistry. 326 tiles.
- `MineralRich` 2: a called-out mark; the plan places 0 on this biome's tiles (`called_out_tiles.csv`).
- `DryLake` 1: it is not at home here (its homes: the Wastes, the Long Shade, the Stillsand, the Leaning Scrub, the Cracked Lands).
- `LakeWithIslands` 1: it is not at home here (its homes: the Greentide, the Webwork, the Fever Wood, the Miasma, the Rot, the Contagion).
- `Stockpile` 1: a called-out mark; the plan places 0 on this biome's tiles (`called_out_tiles.csv`).
- `SunnyMutator` 1: dropped. Clear weather more often. The sun stands still: 23 of the 145 marks lie on the Rot, at the edge of night.
- `TerraformingScar` 1: it is not at home here (its homes: the Stillsand, the Long Shade, the Leaning Scrub, the Wastes, the Cracked Lands, the Pyrelands, the Weeping Stones, the Greentide, the Webwork, the Fever Wood, the Miasma, the Contagion, the Forge, the Rust Cathedral, the Warscar, the Cauldron, the Rot, the Gelatinous Slime, the Sump, the Abyss, the Sleeping Ice, the Blue Desert, the Auroral Umbra).
- `WildPlants` 1: dropped. Each biome's plants are its own roster, made by the nature pass. These 516 marks add cotton, cocoa, oaks and cacti of the base game.

## What a rule sets here

- Solar power by the sun's height, weather by the biome and the planet's wind and rain, pollution by his ruling: no mark.

## Called-out marks that the plan puts on this biome's tiles

None.

Today 46 tiles of this biome show a mark on the world map; the list is `called_out_tiles.csv`.
