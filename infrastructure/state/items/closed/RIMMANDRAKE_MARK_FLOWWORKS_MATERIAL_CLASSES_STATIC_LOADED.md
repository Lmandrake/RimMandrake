# RIMMANDRAKE_MARK_FLOWWORKS_MATERIAL_CLASSES_STATIC_LOADED

FlowWorks: nine classes hold a static Material or Texture2D field and lack `[StaticConstructorOnStartup]`, so every load of a list with FlowWorks logs one error per class: "Type X probably needs a StaticConstructorOnStartup attribute, because it has a field ... of type Material. All assets must be loaded in the main thread."

Seen by the WreckedMachines in-game visit 1 driver (ArchBig, tier wreckedmachines_solo, 2026-12-13): 24 errors logged through a save load, 9 of them these (evidence: Transient/modcheck/WreckedMachines_20261213T092636Z.json, component log_clean_through_the_load).

## spec
Mark each class below `[StaticConstructorOnStartup]` (or move its static Material or Texture2D into a `[StaticConstructorOnStartup]` holder), so that no FlowWorks type is named by that load error:
- `Source/Sheet/SectionLayer_RMSheetWater.cs` (field film)
- `Source/Superdeep/RM_SubmergeDraw.cs` (shadowMats)
- `Source/Superdeep/RM_PitLipOcclusion.cs` (edgeShadeMat)
- `Source/Superdeep/RM_PitDepthDraw.cs`, class RM_Patch_PitGotoGhostSunk (circle)
- `Source/RM_LiquidSurface.cs` (rippleTex)
- `Source/Superdeep/RM_FaceMaterial.cs` (sheetMat)
- `Source/SelfTest/WeirPoolChecks.cs`, class RM_Building_FerryPost (ropeMat)
- `Source/Machinery/Building_RM_Fountain.cs` (discTex)
- `Source/SelfTest/TankTheftHarness.cs`, class Building_LiquidTank (gaugeFrameMat)

## verify
Load a list that holds FlowWorks (its small list) and read `jawa/drain_log errorsOnly=true`: no line "probably needs a StaticConstructorOnStartup attribute" names a FlowWorks type. Red now (9 lines).

## criteria
- no load error "probably needs a StaticConstructorOnStartup attribute" names a FlowWorks type
- the materials still draw (the pit lip, the sheet water, the fountain disc) on a FlowWorks walk map
