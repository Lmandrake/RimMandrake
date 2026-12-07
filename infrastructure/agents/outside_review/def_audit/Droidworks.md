# Def audit: Droidworks

Audited all 49 XML files under `src/RimStarWars/Droidworks/` (`About/About.xml`, `Defs/`, and 6 `Patches/` files) after `a497093f073` (`Patches/FlowWorks_DroidsDigDeep.xml` updated `PatchOperationFindMod` to `FlowWorks: Earth & Water`).

No findings across `animal-density`, `mayrequire-top-level`, `xpath-matches-nothing`, and `undeclared-defname`.
- `animal-density`: no `BiomeDef` in this mod.
- `mayrequire-top-level`: 0 top-level `<Operation MayRequire|MayRequireAnyOf>` attributes and 0 composed-member `MayRequire` references.
- `xpath-matches-nothing`: `validate_patch.py` returned 0 errors across all 6 patch files; all `src/` and RimWorld `Data/` patch xpaths resolve (including `RSW_DW_FleshType_Droid` under `FlowWorks: Earth & Water` in `Patches/FlowWorks_DroidsDigDeep.xml`).
- `undeclared-defname`: every `RM_`/`RSW_`/`RUT_` defName reference and `ParentName` resolves against `src/` and RimWorld `Data/` (`RSW_DW_ModuleTag_PrimitiveFabricated` in `Modules_Droidworks_Primitive.xml` is a tag string).

could not look:
- xpath-matches-nothing src/RimStarWars/Droidworks/Patches/BTD_DistressCall_Repoint.xml : Third-party target `/Defs/IncidentDef[defName="BTD_DroidDistressCall"]/modExtensions/li[@Class="RWM_BTD_Remix_GravshipBlueprints.BTD_ModExtension_DroidDistressCallSettings"]/rewardDroidKindDefs` is outside `src/` and RimWorld `Data/`.

read: 49 XML files; findings: 0; could not look: 1
