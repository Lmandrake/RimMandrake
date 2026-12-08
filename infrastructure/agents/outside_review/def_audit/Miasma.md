# Def audit: Miasma

No findings across `animal-density`, `mayrequire-top-level`, `xpath-matches-nothing`, and `undeclared-defname`.
Note: `MayRequire` / `MayRequireAnyOf` attributes naming folded `Biomes.compose.json` members are rewritten to `mandrake.rm.biomes` at deploy time by `biomes_compose.stage_rewritten` (`deploy_custom_mods.py`).

could not look:
- xpath-matches-nothing src/RimMandrake/Miasma/Patches/RM_DecayDrake_VEFThinkTree.xml : Third-party target def `/Defs/ThinkTreeDef[defName="VEF_AnimalWeirdEater"]` (L7) is outside `src/` and RimWorld `Data/`.

read: 51 XML files; findings: 0; could not look: 1
