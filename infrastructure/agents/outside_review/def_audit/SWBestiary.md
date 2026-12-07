# Def audit: SWBestiary

Re-audited all 244 XML files of `src/RimStarWars/SWBestiary/` at `82278d76b13a` (after `6b5bdd759bf` fixed all 8 `MayRequire="Ludeon.RimWorld.Odysse"` typos in `RSW_Behemoth.xml`, `RSW_Gualaar.xml`, `RSW_HarvesterBeetle.xml`, `RSW_IthorianReek.xml`, `RSW_JungleRancor.xml`, `RSW_Mastmot.xml`, `RSW_Silooth.xml`, and `RSW_Tibidee.xml`).

No findings across `animal-density`, `mayrequire-top-level`, `xpath-matches-nothing`, and `undeclared-defname` (`validate_patch.py`: 9 patch files, 0 errors).
Note: `MayRequire` attributes and `PatchOperationFindMod` entries naming folded `Biomes.compose.json` members are rewritten at deploy time by `biomes_compose.stage_rewritten` (`deploy_custom_mods.py:859`).

could not look:
- xpath-matches-nothing src/RimStarWars/SWBestiary/Patches/SeasWaterline/Waterline_Lane1.xml : Third-party target `/Defs/ThingDef[defName="DA_LeviathanCrab"]` is outside `src/` and RimWorld `Data/` (inside `PatchOperationConditional`, no `small_list.json`).

read: 244 XML files; findings: 0; could not look: 1
