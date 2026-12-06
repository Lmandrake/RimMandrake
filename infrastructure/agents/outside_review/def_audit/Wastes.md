# Def audit: Wastes

Audited all 42 XML files under `src/RimMandrake/Wastes/` (`About/About.xml`, `Defs/`, and 4 `Patches/` files) after `645165a0b27` (updated `Defs/ThingDefs_Races/RM_Grimewing.xml` flight animation frames and stage colours).

No findings across `animal-density`, `mayrequire-top-level`, `xpath-matches-nothing`, and `undeclared-defname`.
- `animal-density`: `RM_Wastes` (`Defs/BiomeDefs/RM_Wastes_Biome.xml:32`) sets `<animalDensity>0.1</animalDensity>`.
- `mayrequire-top-level`: 0 top-level `<Operation MayRequire|MayRequireAnyOf>` attributes and 0 composed-member `MayRequire` references.
- `xpath-matches-nothing`: `validate_patch.py` returned 0 errors across all 4 patch files; every patch xpath resolves against `src/` and RimWorld `Data/`.
- `undeclared-defname`: every `RM_`/`RSW_`/`RUT_` defName reference and `ParentName` resolves against `src/` and RimWorld `Data/` (`RM_Dunes_WastesAsh` is added via `PatchOperationAdd` in `Patches/RM_Wastes_MovingDunesBinding.xml:45`).

could not look:
- none

read: 42 XML files; findings: 0; could not look: 0
