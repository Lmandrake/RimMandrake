# Def audit: ExplosiveKnockback

Audited all 7 XML files under `src/RimMandrake/ExplosiveKnockback/` (`About/About.xml`, 4 `Defs/` files, and 2 `Patches/` files) after `c3b9c8eb8c8` (moved smoke/soot to Ignition; updated `Defs/FleckDefs/RM_KnockbackBlast_Flecks.xml`, removed `Defs/HediffDefs/RM_KnockbackSoot.xml` and `Patches/RM_KnockbackSoot_Charred.xml`).

No findings across `animal-density`, `mayrequire-top-level`, `xpath-matches-nothing`, and `undeclared-defname`.
- `animal-density`: no `BiomeDef` in this mod.
- `mayrequire-top-level`: 0 top-level `<Operation MayRequire|MayRequireAnyOf>` attributes and 0 composed-member `MayRequire` references.
- `xpath-matches-nothing`: `validate_patch.py` returned 0 errors across both patch files; all 7 patch xpaths resolve (6 `DamageDef` targets in `RM_Knockback_DamageDefs.xml` against RimWorld `Data/`, and 4 `ThingDef` targets in `RM_Knockback_HiddenStorage.xml` against `src/RimStarWars/Armoury/`, `Jawa Armoury Rebalance`).
- `undeclared-defname`: 0 undeclared `RM_`/`RSW_`/`RUT_` defName references; all `ParentName` references (`FleckBase`, `FleckBase_RandomGraphic`, `FleckBase_RandomGraphic_Thrown`, `BaseFilth`, `PawnFlyerBase`, `EtherealThingBase`) resolve in RimWorld `Data/`.

could not look:
- none

read: 7 XML files; findings: 0; could not look: 0
