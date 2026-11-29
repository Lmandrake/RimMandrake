# EXPLOSIVE_GROWTH_MERGE_COMES_HOME

Prose of the item: `design/RimMandrake/biome_sprint_kickoff_2026-10-15.md` §1 (ExplosiveGrowth). Owner, 2026-10-16: "Yes,
Explosive Plant Growth should move into Baroque Biomes. It should only natively apply to plants within the Baroque
Biomes, though option settings could allow it to apply to other plants from other mods or vanilla basegame (irrelevant
in Utinni). Simpler."

## spec
Fold ExplosiveGrowth into Baroque Biomes (`mandrake.rm.biomes`) as a composed engine member. The reflection bridges
become direct `ExplosiveGrowthAPI` calls. Retire the standalone packageId `mandrake.rm.explosivegrowth` from every test
tier, every live mod list and every deployed Mods folder.

The scope half of the ruling (native soak only in Baroque Biomes, an option extends it) was later replaced. The
guiding principles of 2026-11-21 say that a mechanic works by its physical conditions, not by its biome. The biome scope
gate of this engine is on `design/specs/2026-11-21-guiding-principles/conversion_list.md` (rows R6, R7, code 65 and the
switch rows of §ExplosiveGrowth). The first reader mod that advances converts that gate. This item does not prove the
biome gate live, because the conversion removes it.

## verify
`python3 src/RimMandrake/rimflow/list_effect.py check '<the item check>'`. The check reads the composition, every
tier, every small list, the live ModsConfig of ArchBig and ArchSmall and their Mods folders.

## criteria
- `Biomes.compose.json` composes ExplosiveGrowth (engine, wave 2, before EnvironmentalHazards).
- No tier wants `mandrake.rm.explosivegrowth`. Each tier that names it forbids it.
- No small list and no live ModsConfig (ArchBig, ArchSmall) holds `mandrake.rm.explosivegrowth`.
- No standalone ExplosiveGrowth folder is in the Mods folder of ArchBig or ArchSmall.

## refs
file: src/RimMandrake/Biomes.compose.json
file: src/RimMandrake/Utils/modset_builder.py
file: src/RimMandrake/ExplosiveGrowth/Source/RM_ExplosiveGrowthRegistry.cs
tier: biomes_sprint
