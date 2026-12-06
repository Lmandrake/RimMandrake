# Def audit: FlowWorks

No findings across `animal-density`, `mayrequire-top-level`, `xpath-matches-nothing`, and `undeclared-defname`.
Note: `MayRequire` attributes and `PatchOperationFindMod` entries naming folded `Biomes.compose.json` members are rewritten to `mandrake.rm.biomes` / `RimMandrake: Baroque Biomes` at deploy time by `biomes_compose.stage_rewritten` (`deploy_custom_mods.py:859`).

could not look:
- xpath-matches-nothing src/RimMandrake/FlowWorks/Patches/Compat/RM_VFEFarming_Sprinkler.xml : Third-party target `Defs/ThingDef[defName="VFE_Sprinkler"]/comps` (`Vanilla Furniture Expanded - Farming`) is outside `src/` and RimWorld `Data/`.
- xpath-matches-nothing src/RimMandrake/FlowWorks/Patches/LiquidTypes/RM_LiquidDef_AstrofuelAdoption.xml : Third-party target `/Defs/ThingDef[defName="VGE_Astrofuel"]` is outside `src/` and RimWorld `Data/`.

read: 133 XML files; findings: 0; could not look: 2
