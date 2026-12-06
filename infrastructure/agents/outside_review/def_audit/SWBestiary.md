# Def audit: SWBestiary

No findings across `animal-density`, `xpath-matches-nothing`, and `undeclared-defname`.
Note: `MayRequire` attributes and `PatchOperationFindMod` entries naming folded `Biomes.compose.json` members are rewritten at deploy time by `biomes_compose.stage_rewritten` (`deploy_custom_mods.py:859`).

other:
- mayrequire-typo src/RimStarWars/SWBestiary/Defs/ThingDefs_Races/RSW_Behemoth.xml:111 `MayRequire="Ludeon.RimWorld.Odysse"` on `willNeverEat/li` (`Plant_TreeArchean`) : Package ID is missing the trailing `y` (`Ludeon.RimWorld.Odyssey`), so the element never loads even with Odyssey active and the creature can eat Archean trees.
- mayrequire-typo src/RimStarWars/SWBestiary/Defs/ThingDefs_Races/RSW_Gualaar.xml:95 `MayRequire="Ludeon.RimWorld.Odysse"` on `willNeverEat/li` (`Plant_TreeArchean`) : Package ID is missing the trailing `y` (`Ludeon.RimWorld.Odyssey`), so the element never loads even with Odyssey active and the creature can eat Archean trees.
- mayrequire-typo src/RimStarWars/SWBestiary/Defs/ThingDefs_Races/RSW_HarvesterBeetle.xml:93 `MayRequire="Ludeon.RimWorld.Odysse"` on `willNeverEat/li` (`Plant_TreeArchean`) : Package ID is missing the trailing `y` (`Ludeon.RimWorld.Odyssey`), so the element never loads even with Odyssey active and the creature can eat Archean trees.
- mayrequire-typo src/RimStarWars/SWBestiary/Defs/ThingDefs_Races/RSW_IthorianReek.xml:101 `MayRequire="Ludeon.RimWorld.Odysse"` on `willNeverEat/li` (`Plant_TreeArchean`) : Package ID is missing the trailing `y` (`Ludeon.RimWorld.Odyssey`), so the element never loads even with Odyssey active and the creature can eat Archean trees.
- mayrequire-typo src/RimStarWars/SWBestiary/Defs/ThingDefs_Races/RSW_JungleRancor.xml:140 `MayRequire="Ludeon.RimWorld.Odysse"` on `willNeverEat/li` (`Plant_TreeArchean`) : Package ID is missing the trailing `y` (`Ludeon.RimWorld.Odyssey`), so the element never loads even with Odyssey active and the creature can eat Archean trees.
- mayrequire-typo src/RimStarWars/SWBestiary/Defs/ThingDefs_Races/RSW_Mastmot.xml:93 `MayRequire="Ludeon.RimWorld.Odysse"` on `willNeverEat/li` (`Plant_TreeArchean`) : Package ID is missing the trailing `y` (`Ludeon.RimWorld.Odyssey`), so the element never loads even with Odyssey active and the creature can eat Archean trees.
- mayrequire-typo src/RimStarWars/SWBestiary/Defs/ThingDefs_Races/RSW_Silooth.xml:146 `MayRequire="Ludeon.RimWorld.Odysse"` on `willNeverEat/li` (`Plant_TreeArchean`) : Package ID is missing the trailing `y` (`Ludeon.RimWorld.Odyssey`), so the element never loads even with Odyssey active and the creature can eat Archean trees.
- mayrequire-typo src/RimStarWars/SWBestiary/Defs/ThingDefs_Races/RSW_Tibidee.xml:117 `MayRequire="Ludeon.RimWorld.Odysse"` on `willNeverEat/li` (`Plant_TreeArchean`) : Package ID is missing the trailing `y` (`Ludeon.RimWorld.Odyssey`), so the element never loads even with Odyssey active and the creature can eat Archean trees.

could not look:
- xpath-matches-nothing src/RimStarWars/SWBestiary/Patches/SeasWaterline/Waterline_Lane1.xml : Third-party target `/Defs/ThingDef[defName="DA_LeviathanCrab"]` is outside `src/` and RimWorld `Data/`.

read: 244 XML files; findings: 8; could not look: 1
