# Def audit: TheRot

No findings across `animal-density`, `mayrequire-top-level`, `xpath-matches-nothing`, and `undeclared-defname`.
Note: `RM_Glimmerslime` and `RM_RawDulcis` (`src/RimMandrake/TheRot/Defs/ThingDefs_Plants/RM_RotSporeKit_Flora.xml:991,1403`) carry `MayRequire="mandrake.rm.environmentalhazards"`, which `biomes_compose.build()` rewrites to `mandrake.rm.biomes` in the composed deploy copy (`src/RimMandrake/Utils/biomes_compose.py:516-525`).

could not look:
- xpath-matches-nothing src/RimMandrake/TheRot/Patches/RM_Dustveil_VEFThinkTree.xml : Third-party target `/Defs/ThinkTreeDef[defName="VEF_AnimalWeirdEater"]` (Vanilla Expanded Framework) is outside `src/` and RimWorld `Data/`.

read: 63 XML files; findings: 0; could not look: 1
