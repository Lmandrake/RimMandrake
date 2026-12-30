# The Contagion (`RM_Contagion`): what folds into its map generator

A hand-over page of the plan `design/specs/2026-12-30-marks-and-landforms/PLAN.md`, for the builder of this biome. It is made by `pages.py` from the planet of 2026-12-30; run that program again after a change of `ideas.py`.

- Tiles of this biome on the planet: 503.
- Nature pass or ecosystem report: ecosystem pass of 2026-12-25: `~/hansolo/concepts/Contagion/ECOSYSTEM_PASS.md; pictures D:\ClaudeWork\art\contagion-ecosystem-2026-12-25`.
- Its class in the nature pass: FULL PASS (livings, numbers, more cover).

## What the generator makes, on some maps

The generator rolls each line below when the map is made, from the tile's number, so the same tile gives the same map on every visit. The world map says nothing of it before the landing. Where the game has a tile mutator for the thing, the generator uses that mutator (Truestore, biomes overview: use mutators as much as possible).

| what folds in | how often | what it looks like here | the kinds, with their tiles of today |
|---|---|---|---|
| Richer and poorer maps: more or fewer animals and plants, a herd's home ground, fertile soil | 1 map in 5 | The same biome, fuller or emptier: more or fewer animals and plants, one kind of animal at home on the map, a stretch of rich soil. The nature pass's law gives the range. | `AnimalLife_Increased` 80, `AnimalLife_Decreased` 6, `AnimalHabitat` 8, `PlantLife_Increased` 2, `VEE_PlantLife_Overgrown` 4, `Fertile` 2, `VEE_NoTrees` 1 |
| Wet ground: marsh, mud, ponds, lakes, wetland, flood plain, slow river, river island | 1 map in 9 | Open pools and a lake among the trees, marsh and mud between firm ground, a river that spreads over its banks or slows to a chain of pools, an island in the river. | `Marshy` 26, `Muddy` 3, `Pond` 3, `Lake` 1, `LakeWithIslands` 2, `Wetland` 1, `VEE_StagnantRivulet` 20, `RiverIsland` 2 |
| Caves in the rock, cave pools | 1 map in 10 | Small caves in the rock; on some maps water stands in them. | `Caves` 18, `CaveLakes` 33 |
| Broken rock: chasm, canyons, jagged rocks, ridge, stone forest, twisted scar, crater | 1 map in 24 | A chasm, winding canyons, thin jagged ridges, one ridge that halves the map, a forest of stone spires, hills twisted by an old machine, or one crater. | `Chasm` 1, `VEE_SerpentineCanyons` 19, `TerraformingScar` 1 |

How often is today's share of the biome's tiles, so the planet keeps the variety that it has; "every map" is set by hand where the thing is the place itself. A builder may change a number with a reason.

## Notes for the builder

- No steam and no hot spring here, though it stands on the volcanic peaks: its water is rain that runs off them (PROPOSED in the Truestore, geysers and vents). The 7 hot springs of today leave.

## What leaves this biome's tiles

- `MineralRich` 73: a called-out mark; the plan places 5 on this biome's tiles (`called_out_tiles.csv`).
- `MixedBiome` 44: dropped. It mixes the plants and animals of the next biome into the map. Each biome's life is being ordered by its own pass, and two of the neighbours on this planet do not even share a chemistry. 326 tiles.
- `VEE_DeepOreRich` 41: a called-out mark; the plan places 3 on this biome's tiles (`called_out_tiles.csv`).
- `AncientRuins` 29: a called-out mark; the plan places 0 on this biome's tiles (`called_out_tiles.csv`).
- `Cavern` 12: a called-out mark; the plan places 6 on this biome's tiles (`called_out_tiles.csv`).
- `Stockpile` 12: a called-out mark; the plan places 0 on this biome's tiles (`called_out_tiles.csv`).
- `VEE_Cenotes` 11: it is not at home here (its homes: the Rot).
- `AncientGarrison` 9: a called-out mark; the plan places 0 on this biome's tiles (`called_out_tiles.csv`).
- `HotSprings` 7: it is not at home here (its homes: the Forge, the Scald, the Weeping Stones, the Greentide, the Webwork).
- `VEE_DryRiver` 6: it is not at home here (its homes: the Wastes, the Long Shade, the Stillsand, the Leaning Scrub, the Cracked Lands).
- `SunnyMutator` 5: dropped. Clear weather more often. The sun stands still: 23 of the 145 marks lie on the Rot, at the edge of night.
- `WildTropicalPlants` 5: dropped. Each biome's plants are its own roster, made by the nature pass. These 516 marks add cotton, cocoa, oaks and cacti of the base game.
- `AbandonedColonyTribal` 4: a called-out mark; the plan places 0 on this biome's tiles (`called_out_tiles.csv`).
- `AncientUplink` 4: a called-out mark; the plan places 0 on this biome's tiles (`called_out_tiles.csv`).
- `DryLake` 4: it is not at home here (its homes: the Wastes, the Long Shade, the Stillsand, the Leaning Scrub, the Cracked Lands).
- `VEE_ToxicVents` 4: it is not at home here (its homes: the Rust Cathedral, the Warscar, the Cauldron).
- `WildPlants` 4: dropped. Each biome's plants are its own roster, made by the nature pass. These 516 marks add cotton, cocoa, oaks and cacti of the base game.
- `LavaCaves` 3: it is not at home here (its homes: the Forge, the Scald, the Weeping Stones, the Greentide, the Webwork).
- `VEE_DeepOreDevoid` 2: it is not at home here (its homes: the Stillsand, the Long Shade, the Wastes, the Leaning Scrub).
- `VEE_MineralDevoid` 2: it is not at home here (its homes: the Stillsand, the Long Shade, the Wastes, the Leaning Scrub).
- `VEE_SmokeVents` 2: it is not at home here (its homes: the Forge, the Scald, the Weeping Stones, the Greentide, the Webwork).
- `ArcheanTrees` 1: dropped. Each biome's plants are its own roster, made by the nature pass. These 516 marks add cotton, cocoa, oaks and cacti of the base game.
- `InsectMegahive` 1: it is not at home here (its homes: the Fever Wood, the Miasma, the Greentide).
- `RSW_WildTattooinePlants` 1: it is not at home here (its homes: the Stillsand, the Leaning Scrub, the Wastes).

## What a rule sets here

- Sea coast, by the real neighbours: bay 6, broken coast 1, straight coast 56.
- High ground, by the heights of the neighbours: cliffs 82, hollow 9, mountain 327, valley 21.
- River marks, by the river links: Headwater 11, River 12.
- Solar power by the sun's height, weather by the biome and the planet's wind and rain, pollution by his ruling: no mark.

## Called-out marks that the plan puts on this biome's tiles

Great cavern 4, Old quarry 2, Rich lode 3.

Today 134 tiles of this biome show a mark on the world map; the list is `called_out_tiles.csv`.
