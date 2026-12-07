# Def audit: MandrakePatches

Audited all 8 XML files under `src/RimMandrake/MandrakePatches/` (`About/About.xml` and 7 `Patches/` files; 0 `Defs/` files) after `dbb3ca19ed5` (removed `Defs/JobDefs/RM_Patches_JobDefs.xml`).

No findings across `animal-density`, `mayrequire-top-level`, `xpath-matches-nothing`, and `undeclared-defname`.
- `animal-density`: no `BiomeDef` in this mod.
- `mayrequire-top-level`: 0 top-level `<Operation MayRequire|MayRequireAnyOf>` attributes and 0 composed-member `MayRequire` references.
- `xpath-matches-nothing`: `validate_patch.py` returned 0 errors across all 7 patch files; vanilla targets in `AnimaTree_NoRandomSpawn.xml` and `WorldMapReadability_Ashkarr.xml` resolve against RimWorld `Data/`.
- `undeclared-defname`: 0 undeclared `RM_`/`RSW_`/`RUT_` defName references.

could not look:
- xpath-matches-nothing src/RimMandrake/MandrakePatches/Patches/BTDGravshipQuest_GrammarFix.xml : Third-party target `BTD_DownedGravship` (`[BTD] Gravship Blueprints`) is outside `src/` and RimWorld `Data/`.
- xpath-matches-nothing src/RimMandrake/MandrakePatches/Patches/BuzzerApostrophe_Fix.xml : Third-party targets `DV_NamerFactionOutlanderBuzzer` / `DV_NamerSettlementOutlanderBuzzer` (`Det's Xenotypes - Buzzers`) are outside `src/` and RimWorld `Data/`.
- xpath-matches-nothing src/RimMandrake/MandrakePatches/Patches/DrillTurret_ShootingJob.xml : Third-party target `OperateDrillTurret` (`MiningCo. DrillTurret (Continued)`) is outside `src/` and RimWorld `Data/`.
- xpath-matches-nothing src/RimMandrake/MandrakePatches/Patches/HeadSetForFA_Revive.xml : Third-party target `BS_InsectoidHumanoid_FourArmed_FaceAdjustment` (`Facial Animation Compatability Project`) is outside `src/` and RimWorld `Data/`.
- xpath-matches-nothing src/RimMandrake/MandrakePatches/Patches/ThirdPartySignConfigErrors_Fix.xml : Third-party targets `SignBillboard`..`SignWoodenMulti` (`Signs and Comments`) are outside `src/` and RimWorld `Data/`.

read: 8 XML files; findings: 0; could not look: 5
