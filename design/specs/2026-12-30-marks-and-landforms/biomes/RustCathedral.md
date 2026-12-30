# The Rust Cathedral (`RM_RustCathedral`): what folds into its map generator

A hand-over page of the plan `design/specs/2026-12-30-marks-and-landforms/PLAN.md`, for the builder of this biome. It is made by `pages.py` from the planet of 2026-12-30; run that program again after a change of `ideas.py`.

- Tiles of this biome on the planet: 236.
- Nature pass or ecosystem report: none yet. Its row in `~/hansolo/concepts/NaturePass/BIOMES.md` gives its class and its place in the order.
- Its class in the nature pass: LEAVE.

## What the generator makes, on some maps

The generator rolls each line below when the map is made, from the tile's number, so the same tile gives the same map on every visit. The world map says nothing of it before the landing. Where the game has a tile mutator for the thing, the generator uses that mutator (Truestore, biomes overview: use mutators as much as possible).

| what folds in | how often | what it looks like here | the kinds, with their tiles of today |
|---|---|---|---|
| Richer and poorer maps: more or fewer animals and plants, a herd's home ground, fertile soil | 1 map in 8 | The same biome, fuller or emptier: more or fewer animals and plants, one kind of animal at home on the map, a stretch of rich soil. The nature pass's law gives the range. | `AnimalLife_Increased` 8, `AnimalLife_Decreased` 22 |
| Broken rock: chasm, canyons, jagged rocks, ridge, stone forest, twisted scar, crater | 1 map in 11 | A chasm, winding canyons, thin jagged ridges, one ridge that halves the map, a forest of stone spires, hills twisted by an old machine, or one crater. | `TerraformingScar` 22 |
| The machine city's own: derelict clusters, ship chunks, spacer parts, sour lakes and canals | every map | Dead machine clusters, chunks of a fallen ship, old parts in the rock, and water that is sour or poisoned. | `RM_DerelictClusters` 170, `VEE_MechanoidShipChunks` 95, `VEE_MineableComponentSpacer` 15, `VEE_SulfuricLake` 66, `VEE_SulfuricRiver` 2, `VEE_ContaminatedReservoir` 4 |
| Toxic gas geysers | 1 map in 3 | A few geysers that breathe toxic gas, at the dead machines. | `VEE_ToxicVents` 84 |

How often is today's share of the biome's tiles, so the planet keeps the variety that it has; "every map" is set by hand where the thing is the place itself. A builder may change a number with a reason.

## Notes for the builder

- Heat vents are the breath of the machine city: the generator makes them on its maps (today 164 of 236 tiles carry `AncientHeatVent`). Outside this biome a heat vent is a called-out Old vent: a ruin in the cold country past the terminator.
- Junk is the place: `Junkyard` (77 tiles today) folds in here and is a called-out Junk field everywhere else.
- His word of 2026-12-28 makes this biome much less toxic. Keep toxic geysers rare, and put no radiation here.

## What leaves this biome's tiles

- `AncientHeatVent` 164: it folds into this biome: the generator makes it, and the world map shows no mark of it.
- `RM_AmbientRadiation` 104: it is not at home here (its homes: the Wastes, the Auroral Umbra).
- `AncientRuins` 78: a called-out mark; the plan places 1 on this biome's tiles (`called_out_tiles.csv`).
- `Junkyard` 77: it folds into this biome: the generator makes it, and the world map shows no mark of it.
- `MineralRich` 60: a called-out mark; the plan places 0 on this biome's tiles (`called_out_tiles.csv`).
- `AncientUplink` 23: a called-out mark; the plan places 1 on this biome's tiles (`called_out_tiles.csv`).
- `Stockpile` 18: a called-out mark; the plan places 0 on this biome's tiles (`called_out_tiles.csv`).
- `RM_AncientGrayPallVent` 12: a called-out mark; the plan places 0 on this biome's tiles (`called_out_tiles.csv`).
- `VEE_FloodPlains` 11: it is not at home here (its homes: the Greentide, the Webwork, the Fever Wood, the Miasma, the Rot, the Contagion).
- `AncientGarrison` 7: a called-out mark; the plan places 0 on this biome's tiles (`called_out_tiles.csv`).
- `SunnyMutator` 7: dropped. Clear weather more often. The sun stands still: 23 of the 145 marks lie on the Rot, at the edge of night.
- `MixedBiome` 6: dropped. It mixes the plants and animals of the next biome into the map. Each biome's life is being ordered by its own pass, and two of the neighbours on this planet do not even share a chemistry. 326 tiles.
- `VEE_DeadlifeVents` 6: dropped. Dust that raises the dead. His card of 2026-10-22: "Drop them". Truestore (geysers and vents): no vent raises the dead.
- `AncientWarehouse` 5: a called-out mark; the plan places 1 on this biome's tiles (`called_out_tiles.csv`).
- `AncientChemfuelRefinery` 4: a called-out mark; the plan places 1 on this biome's tiles (`called_out_tiles.csv`).
- `RM_AncientBloodRainVent` 4: a called-out mark; the plan places 0 on this biome's tiles (`called_out_tiles.csv`).
- `RM_AncientFreezingVent` 4: a called-out mark; the plan places 0 on this biome's tiles (`called_out_tiles.csv`).
- `AncientInfestedSettlement` 3: a called-out mark; the plan places 0 on this biome's tiles (`called_out_tiles.csv`).
- `VEE_Volcano` 1: it is not at home here (its homes: the Forge, the Scald, the Weeping Stones, the Greentide, the Webwork).

## What a rule sets here

- High ground, by the heights of the neighbours: plateau 1.
- River marks, by the river links: River 10.
- Solar power by the sun's height, weather by the biome and the planet's wind and rain, pollution by his ruling: no mark.

## Called-out marks that the plan puts on this biome's tiles

Fuel works 1, Launch site 1, Old vault 1, Ruins 1, Uplink 1.

Today 155 tiles of this biome show a mark on the world map; the list is `called_out_tiles.csv`.
