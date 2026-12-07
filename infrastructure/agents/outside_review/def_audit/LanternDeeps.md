# Def audit: LanternDeeps

Re-audited all 47 XML files of `src/RimMandrake/LanternDeeps/` at `82278d76b13a` (including the updated `Defs/Fauna/RM_LanternDeeps_Fauna_ThingDefs_Races.xml`).

No findings across `animal-density` (`RM_LanternDeeps` sets `animalDensity` = `2.5`), `mayrequire-top-level`, `xpath-matches-nothing` (`validate_patch.py`: 7 patch files, 0 errors), and `undeclared-defname`.

could not look:
- xpath-matches-nothing src/RimMandrake/LanternDeeps/Patches/RM_LanternDeepEvictCrystalFauna.xml : Third-party target defs under `BMT_CrystalCaverns` (`Biomes! Caverns`, guarded by `PatchOperationFindMod`, no `small_list.json`) are outside `src/` and RimWorld `Data/`.
- xpath-matches-nothing src/RimMandrake/LanternDeeps/Patches/RM_LanternstoneFictionRename.xml : Third-party target defs `BMT_ResourceBlueCrystal` / `BMT_Crystal_Blue*` (`Biomes! Caverns`, guarded by `PatchOperationFindMod`, no `small_list.json`) are outside `src/` and RimWorld `Data/`.

read: 47 XML files; findings: 0; could not look: 2
