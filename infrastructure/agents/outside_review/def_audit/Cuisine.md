# Def audit: Cuisine

No findings across `animal-density`, `mayrequire-top-level`, `xpath-matches-nothing`, and `undeclared-defname`.
Note: `MayRequire` attributes naming folded `Biomes.compose.json` members are rewritten to `mandrake.rm.biomes` at deploy time by `biomes_compose.stage_rewritten` (`deploy_custom_mods.py`).

could not look:
- xpath-matches-nothing src/RimStarWars/Cuisine/Patches/RSW_VceRationSealer.xml : `PatchOperationFindMod` names third-party mod `Vanilla Cooking Expanded` (L7, L70) and targets `VCE_*` defs (`VCE_CanningMachine`, `VCE_CannedMeat`, etc.) outside `src/` and RimWorld `Data/`.

read: 16 XML files; findings: 0; could not look: 1
