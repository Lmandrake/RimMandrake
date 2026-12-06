# Def audit: WreckedMachines

Audited after the 2026-12-05 20:23 PST XML additions and edits (`Defs/Placement/Placement_WreckedMachines.xml`, `Defs/ThingDefs_Items/Items_WreckedMachines.xml`, `Patches/WreckedMachines_PristineSmelterArt.xml`) across all 68 XML files under `src/RimMandrake/WreckedMachines/` (`About/About.xml`, 61 `Defs/` files, 3 `Patches/` files, and 3 test fixtures under `Source/onboarding_staged/_fixture/`).

No findings across `animal-density`, `mayrequire-top-level`, `xpath-matches-nothing`, and `undeclared-defname`.
- `animal-density`: no `BiomeDef` in this mod.
- `mayrequire-top-level`: 0 top-level `<Operation MayRequire|MayRequireAnyOf>` attributes and 0 `MayRequire` references to `Biomes.compose.json` member packageIds.
- `xpath-matches-nothing`: `validate_patch.py` returned 0 errors across all 3 patch files. Every patch xpath was verified against `src/` (`RimMandrake: FlowWorks`), RimWorld `Data/` (`Core/Defs/RecipeDefs/Recipes_Cremation.xml`: `CremateCorpse`), and VFE Factory 1.6 (`1.6/Defs/ThingDefs_Buildings/Buildings_Factories.xml`: `VFEFactory_AutomatedSmelter/graphicData/texPath`; `1.6/Defs/ProcessDefs/ProcessDefs_AutomatedSmelter.xml`: `VFEFactory_SmeltApparel` and `VFEFactory_SmeltWeapon` `results/li/workerClass`).
- `undeclared-defname`: every `RM_`/`RSW_`/`RUT_` defName reference resolves in `src/` (non-defName tokens are `buildingTags` strings `RM_RuinDrawsConduit`/`RM_RuinDrawsPipes`, `replaceTags`/`RM_MachineToggleExtension` key `RM_WM_Distillation`, and C# classes `RM_ResultWorker_SalvageRule`/`RM_RecipeWorker_CremateSalvage`). Every `ParentName` resolves against `src/`, RimWorld `Data/`, VFE Factory 1.6, and Research Reinvented 1.6 (`SpecialResearchOpportunityBase`).

could not look:
- none

read: 68 XML files; findings: 0; could not look: 0
