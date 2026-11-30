# COLD_STORAGE_ART_BUILD_SPRITE_BATCH

## spec
Step 8 of `design/RimStarWars/cold_storage_line_2026-10-26.md` (section 7, Art needs): the cold-storage buildings,
stasis grade variants, preserved-food item icons, the VCE ration-sealer reskin with its ration-tin icons, and three
motes, through the art pipeline (`rimworld-art-evaluation`), the art judge (`design/RimMandrake/art_judge_brief.md`)
and a review sheet. Rakatan target: `design/RimStarWars/canon_references/rakata/`. The defs exist today with vanilla
stand-in textures.

## verify
`python3 design/concepts/ColdStorage/version/art_owed_check.py <coldstorage|cooling|reskin|motes>`: exit 0 when the
scope draws our own art, 1 with each stand-in named, 2 when it could not look.

## criteria
- Every texPath in `src/RimMandrake/ColdStorage/Defs` draws our own art.
- Every texPath in `src/RimStarWars/Cuisine/Defs/RSW_CoolingUnits.xml` draws our own art.
- A Cuisine patch gives `VCE_CanningMachine` and the five `VCE_Canned*` tins our own texPath.
- Three motes (stasis shimmer, frost-up, carbon steam) draw our own art.

## refs
file: src/RimMandrake/ColdStorage/Defs/ColdStorage_Units.xml
file: src/RimMandrake/ColdStorage/Defs/ColdStorage_StasisLockers.xml
file: src/RimMandrake/ColdStorage/Defs/Seals/Seals_Stations.xml
file: src/RimMandrake/ColdStorage/Defs/Seals/Seals_Items.xml
file: src/RimMandrake/ColdStorage/Defs/Seals/Seals_Frost.xml
file: src/RimStarWars/Cuisine/Defs/RSW_CoolingUnits.xml
def: ThingDef/RM_EvaporativeCrock
def: ThingDef/RSW_CryoUnit
