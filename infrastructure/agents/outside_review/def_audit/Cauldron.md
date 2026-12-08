# Def audit: Cauldron

No findings across `animal-density`, `mayrequire-top-level`, `xpath-matches-nothing`, and `undeclared-defname`.
Note: `MayRequire` attributes naming folded `Biomes.compose.json` members are rewritten to `mandrake.rm.biomes` at deploy time by `biomes_compose.stage_rewritten` (`deploy_custom_mods.py`).

could not look:
- xpath-matches-nothing src/RimMandrake/Cauldron/Patches/RM_CrystalMit_VEFThinkTree.xml : Third-party target def `/Defs/ThinkTreeDef[defName="VEF_AnimalWeirdEater"]` (L6) is outside `src/` and RimWorld `Data/`.

read: 41 XML files; findings: 0; could not look: 1
