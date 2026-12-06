# Def audit: WreckedMachines

Re-audited after the 2026-12-05 20:58 PST (`a14a6d7ca50`, `Defs/ThingDefs_Items/Items_WreckedMachines.xml`) and 21:09 PST (`4208df98089`, 19 `Defs/ThingDefs_Buildings/Buildings_WreckedMachines_*.xml` files) XML updates across all 68 XML files under `src/RimMandrake/WreckedMachines/` (`About/About.xml`, 61 `Defs/` files, 3 `Patches/` files, and 3 test fixtures under `Source/onboarding_staged/_fixture/`).

No findings across `animal-density`, `mayrequire-top-level`, `xpath-matches-nothing`, and `undeclared-defname`.
- `animal-density`: no `BiomeDef` in this mod.
- `mayrequire-top-level`: 0 top-level `<Operation MayRequire|MayRequireAnyOf>` attributes and 0 `MayRequire` references to `Biomes.compose.json` member packageIds.
- `xpath-matches-nothing`: `validate_patch.py` returned 0 errors across all 3 patch files. Every patch xpath was verified via `lxml` against `src/` (`RimMandrake: FlowWorks`, `Defs` hit=1), RimWorld `Data/` (`Core/Defs/RecipeDefs/Recipes_Cremation.xml`: `CremateCorpse`, hit=1), and VFE Factory 1.6 (`VFEFactory_AutomatedSmelter/graphicData/texPath`, hits=2; `VFEFactory_SmeltApparel` and `VFEFactory_SmeltWeapon` `results/li/workerClass`, hits=4).
- `undeclared-defname`: every `RM_`/`RSW_`/`RUT_` defName reference resolves in `src/` (non-defName tokens are `buildingTags` strings `RM_RuinDrawsConduit`/`RM_RuinDrawsPipes`, `replaceTags`/`RM_MachineToggleExtension` key `RM_WM_Distillation`, and C# classes `RM_ResultWorker_SalvageRule`/`RM_RecipeWorker_CremateSalvage`). Every `ParentName` resolves against `src/`, RimWorld `Data/`, VFE Factory 1.6 (`3686924415`), and Research Reinvented 1.6 (`2868392160`).

could not look:
- none

read: 68 XML files; findings: 0; could not look: 0
