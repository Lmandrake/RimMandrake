# Def audit: TerminalBiomes

Audited all 134 XML files under `src/RimMandrake/TerminalBiomes/` (`About/About.xml`, `Defs/`, and 11 `Patches/` files) after `a497093f073` (`Patches/RM_ScaldWater_LiquidHeat.xml` updated `PatchOperationFindMod` to `FlowWorks: Earth & Water`).

No findings across `animal-density`, `mayrequire-top-level`, `xpath-matches-nothing`, and `undeclared-defname`.
- `animal-density`: all 5 non-abstract `BiomeDef` entries (`RM_ChillCrater`, `RM_GreySea`, `RM_TheChill`, `RM_TheScald`, `RM_TwilightSea`) set `<animalDensity>`.
- `mayrequire-top-level`: 0 top-level `<Operation MayRequire|MayRequireAnyOf>` attributes. Note: `MayRequire="mandrake.rm.theforge"` in `Defs/BiomeDefs/RM_TwilightSea.xml:52` is rewritten to `mandrake.rm.biomes` at deploy time by `biomes_compose.stage_rewritten` (`deploy_custom_mods.py:859`).
- `xpath-matches-nothing`: `validate_patch.py` returned 0 errors across all 11 patch files; every patch xpath resolves against `src/` and RimWorld `Data/`, including all 6 `RM_ScaldWater*` terrain targets under `FlowWorks: Earth & Water` in `Patches/RM_ScaldWater_LiquidHeat.xml`.
- `undeclared-defname`: every `RM_`/`RSW_`/`RUT_` defName reference and `ParentName` resolves against `src/` and RimWorld `Data/` (non-defName prefixed tokens are terrain/weapon/trade tags and back-compat aliases in `RM_SteamDevilRename_Aliases.xml`).

could not look:
- none

read: 134 XML files; findings: 0; could not look: 0
