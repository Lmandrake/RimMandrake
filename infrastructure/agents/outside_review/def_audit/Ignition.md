# Def audit: Ignition

Re-audited all 15 XML files under `src/RimMandrake/Ignition/` (`About/About.xml`, 13 `Defs/` files, and 1 `Patches/` file) after the 2026-12-06 0.2.0 updates (`9a4afd78421`, `63f12e6ac7e`, `fd2b48df34c`, `4e7d6bdabbd`: added `Defs/ColorDefs/RM_Ignition_Soot.xml`, `Defs/HediffDefs/RM_Ignition_Soot.xml`, `Defs/ThingDefs/RM_Ignition_FireStartMark.xml`, `Defs/ThingDefs/RM_Ignition_Sprayer.xml`, `Defs/ThinkTreeDefs/RM_Ignition_EatBeforeFireDuty.xml`, `Patches/RM_Ignition_StepAwayFromFire.xml`, and updated `RM_IgnitionFixtures.xml` and `RM_Ignition_Jobs.xml`).

No findings across `animal-density`, `mayrequire-top-level`, `xpath-matches-nothing`, and `undeclared-defname`.
- `animal-density`: no `BiomeDef` in this mod.
- `mayrequire-top-level`: 0 top-level `<Operation MayRequire|MayRequireAnyOf>` attributes and 0 composed-member `MayRequire` references.
- `xpath-matches-nothing`: `validate_patch.py` returned 0 errors on `Patches/RM_Ignition_StepAwayFromFire.xml`, and its xpath (`Defs/ThinkTreeDef[defName="HumanlikeConstant"]/thinkRoot/subNodes/li[@Class="ThinkNode_ConditionalCanDoConstantThinkTreeJobNow"]/subNodes/li[@Class="JobGiver_FleePotentialExplosion"]`) resolves against RimWorld `Data/` (hit=1).
- `undeclared-defname`: every `ParentName`, vanilla def reference, and prefixed `RM_`/`RSW_`/`RUT_` defName resolves against `src/` and RimWorld `Data/`.

could not look:
- none

read: 15 XML files; findings: 0; could not look: 0
