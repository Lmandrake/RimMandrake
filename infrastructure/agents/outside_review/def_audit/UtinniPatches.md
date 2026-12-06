# Def audit: UtinniPatches

Re-audited all 309 XML files under `src/RimUtinni/UtinniPatches/` after `60ab38e4b40` (deleted `Defs/ThingDefs_Races/RUT_FleetFlier.xml`, updated `FaunaNorm_Law3_Damage.xml` and `FaunaNorm_Law5_Tolerance.xml`; 0 lingering `RUT_FleetFlier` XML references) and `a497093f073` (`FlowWorks_SubsurfaceLiquid_Ashkarr.xml` and `ManyWaters_RiverSteam_Ashkarr.xml` updated to `FlowWorks: Earth & Water`; `validate_patch.py` 0 errors).

- xpath-matches-nothing src/RimUtinni/UtinniPatches/Patches/RotDecayHarvest_LivingProduce.xml:31 `PatchOperationFindMod/mods/li="RimUtinni: Rot Spore Kit"` and `/Defs/ThingDef[defName="RUT_Glimmerslime"]` (L37, L45), `/Defs/ThingDef[defName="RUT_RawDulcis"]` (L55, L63) : `RotSporeKit` was absorbed into `src/RimMandrake/TheRot` (shipped in `RimMandrake: Baroque Biomes`) and its crops were renamed to `RM_Glimmerslime` and `RM_RawDulcis` (`src/RimMandrake/TheRot/Defs/ThingDefs_Plants/RM_RotSporeKit_Flora.xml:965,1374`); neither `biomes_compose.folded_names()` nor any active mod matches `"RimUtinni: Rot Spore Kit"`, and the `RUT_*` defNames no longer exist, so zero ThingDefs in the game carry `RM_LivingProduceExtension` and `RM_MapComponent_LivingProduce` never runs.

other:
- findmod-uses-packageid src/RimUtinni/UtinniPatches/Patches/ClimbingGear_JawaFactions.xml:19 `PatchOperationFindMod/mods/li="mandrake.rm.flowworks"` : `PatchOperationFindMod` checks `About.xml` `<name>` (`FlowWorks: Earth & Water`), never `<packageId>`, so the guard always fails silently and none of the five factions (`RUT_Jawa_WildsteamClan`, `RUT_Jawa_Junkers`, `RUT_Jawa_IndigenousTribes`, `Pirate`, `TribeCivil`) receive the 0.35 `RimMandrake.FlowWorks.RM_ClimbingGearChance` extension.

could not look:
- xpath-matches-nothing src/RimUtinni/UtinniPatches/Patches/AncientArsenal_Ashkarr.xml : Third-party target defs (`AncientSoldierBoss`) are outside `src/` and RimWorld `Data/`.
- xpath-matches-nothing src/RimUtinni/UtinniPatches/Patches/AncientDangerGenSteps_AmbientDoctrine.xml : Third-party targets (`COMIGO_GreaterSwamp_Tropical`, `GRiNDTerra Terrain Retexture`, `Comigo's Greater Swamps (Continued)`) are outside `src/` and RimWorld `Data/`.
- xpath-matches-nothing src/RimUtinni/UtinniPatches/Patches/AncientsAreRakata.xml : Third-party targets (`AncientSoldierBoss`, `Ancient urban ruins`) are outside `src/` and RimWorld `Data/`.
- xpath-matches-nothing src/RimUtinni/UtinniPatches/Patches/AnimalBiomeDuplicates_Fix.xml : Third-party animal defs (`Titan`, `Cannok`, etc.) are outside `src/` and RimWorld `Data/`.
- xpath-matches-nothing src/RimUtinni/UtinniPatches/Patches/AnimalBiomeDuplicates_Generated.xml : Third-party animal defs (`GiantToad`, `Orray`, etc.) are outside `src/` and RimWorld `Data/`.
- xpath-matches-nothing src/RimUtinni/UtinniPatches/Patches/AnimalTolerances_Ashkarr.xml : Third-party animal defs (`AM_Dryad_Corruptor`, etc.) are outside `src/` and RimWorld `Data/`.
- xpath-matches-nothing src/RimUtinni/UtinniPatches/Patches/ApparelTags_DeadTagRepair.xml : Third-party targets (`AncientSoldierBoss`, `Ancient urban ruins`, `Outer Rim - Galactic Empire`) are outside `src/` and RimWorld `Data/`.
- xpath-matches-nothing src/RimUtinni/UtinniPatches/Patches/ArtFold/Grithe_LabelPatch.xml : Third-party target (`GR_ParagonRat`) is outside `src/` and RimWorld `Data/`.
- xpath-matches-nothing src/RimUtinni/UtinniPatches/Patches/ArtFold/Grutt_LabelPatch.xml : Third-party target (`GR_Molebear`) is outside `src/` and RimWorld `Data/`.
- xpath-matches-nothing src/RimUtinni/UtinniPatches/Patches/BetterInfestations_SilenceOwnEvents.xml : Third-party targets (`BI_SwarmingHorde`, `BI_InsectRaid`, `Better Infestations (Continued)`) are outside `src/` and RimWorld `Data/`.
- xpath-matches-nothing src/RimUtinni/UtinniPatches/Patches/BiomeCastEvictions_WildBiomes.xml : Third-party animal defs (`Acklay`, `Akk`, etc.) are outside `src/` and RimWorld `Data/`.
- xpath-matches-nothing src/RimUtinni/UtinniPatches/Patches/BiomeDescriptions_Ashkarr.xml : Third-party target (`COMIGO_GreaterSwamp_Tropical`) is outside `src/` and RimWorld `Data/`.
- xpath-matches-nothing src/RimUtinni/UtinniPatches/Patches/BiomeFaunaStatAdjustments_Generated.xml : Third-party target (`Beldon`) is outside `src/` and RimWorld `Data/`.
- xpath-matches-nothing src/RimUtinni/UtinniPatches/Patches/BiomeNames_Ashkarr.xml : Third-party target (`COMIGO_GreaterSwamp_Tropical`) is outside `src/` and RimWorld `Data/`.
- xpath-matches-nothing src/RimUtinni/UtinniPatches/Patches/BlackstarCompany.xml : Third-party target (`DV_PirateKeshig`) is outside `src/` and RimWorld `Data/`.
- xpath-matches-nothing src/RimUtinni/UtinniPatches/Patches/Cauldron_Rename.xml : Third-party target (`AM_Dryad_Corruptor`, etc.) is outside `src/` and RimWorld `Data/`.
- xpath-matches-nothing src/RimUtinni/UtinniPatches/Patches/Contagion_Rename.xml : Third-party target (`GR_Fleshling`) is outside `src/` and RimWorld `Data/`.
- xpath-matches-nothing src/RimUtinni/UtinniPatches/Patches/CreatureResize_Ashkarr.xml : Third-party targets (`GR_Thrumbalope`, etc.) are outside `src/` and RimWorld `Data/`.
- xpath-matches-nothing src/RimUtinni/UtinniPatches/Patches/FactionSlate/BannedFactions.xml : Third-party targets (`CASacrilegHunters`, etc.) are outside `src/` and RimWorld `Data/`.
- xpath-matches-nothing src/RimUtinni/UtinniPatches/Patches/FactionSlate/OnlyOurFactions.xml : Third-party targets (`BMT_PustuleHornets`, etc.) are outside `src/` and RimWorld `Data/`.
- xpath-matches-nothing src/RimUtinni/UtinniPatches/Patches/FaunaNorm_Law3_Damage.xml : Third-party targets (`GR_Chickenrabbit`, etc.) are outside `src/` and RimWorld `Data/`.
- xpath-matches-nothing src/RimUtinni/UtinniPatches/Patches/FaunaNorm_Law6_Products.xml : Third-party targets (`AM_Dryad_Ocular`, etc.) are outside `src/` and RimWorld `Data/`.
- xpath-matches-nothing src/RimUtinni/UtinniPatches/Patches/FishTypesStrip_NoFishBiomes.xml : Third-party targets (`COMIGO_GreaterSwamp`, `Comigo's Greater Swamps (Continued)`) are outside `src/` and RimWorld `Data/`.
- xpath-matches-nothing src/RimUtinni/UtinniPatches/Patches/FixedIdeo_StructureFallback.xml : Third-party targets (`AM_Structure_Scavenger`, `VME_Structure_Corporate`) are outside `src/` and RimWorld `Data/`.
- xpath-matches-nothing src/RimUtinni/UtinniPatches/Patches/FreeDroidEnclaves_LeaderFallback.xml : Third-party mod (`Outer Rim - Droid Depot`) is outside `src/` and RimWorld `Data/`.
- xpath-matches-nothing src/RimUtinni/UtinniPatches/Patches/GalacticEmpire_Campaign.xml : Third-party mod (`Outer Rim - Galactic Empire`) is outside `src/` and RimWorld `Data/`.
- xpath-matches-nothing src/RimUtinni/UtinniPatches/Patches/JawaGroundHulk_Register.xml : Third-party target (`BrokenSubstructure`) is outside `src/` and RimWorld `Data/`.
- xpath-matches-nothing src/RimUtinni/UtinniPatches/Patches/JawaWorld_BiomeMix.xml : Third-party target (`TidallyLocked`) is outside `src/` and RimWorld `Data/`.
- xpath-matches-nothing src/RimUtinni/UtinniPatches/Patches/MeleeAnimation_LassoRemoval.xml : Third-party mod (`Melee Animation`) is outside `src/` and RimWorld `Data/`.
- xpath-matches-nothing src/RimUtinni/UtinniPatches/Patches/MiningCo_CzerkaRename.xml : Third-party targets (`MiningCo`, `MiningCo. Spaceship (Continued)`, `MiningCo. MMS (Continued)`) are outside `src/` and RimWorld `Data/`.
- xpath-matches-nothing src/RimUtinni/UtinniPatches/Patches/RebelAlliance_Suppress.xml : Third-party target (`OuterRim_RebelAlliance`) is outside `src/` and RimWorld `Data/`.
- xpath-matches-nothing src/RimUtinni/UtinniPatches/Patches/Slime_Rename.xml : Third-party target (`GR_Chickenrabbit`, etc.) is outside `src/` and RimWorld `Data/`.
- xpath-matches-nothing src/RimUtinni/UtinniPatches/Patches/VQEPatients_AreRakata.xml : Third-party targets (`VQE_Experiment`, `Vanilla Quests Expanded - Ancients`) are outside `src/` and RimWorld `Data/`.
- xpath-matches-nothing src/RimUtinni/UtinniPatches/Patches/VQEQuestText_AreForsaken.xml : Third-party targets (`VQE_AncientLabComplex`, `Vanilla Quests Expanded - Ancients`) are outside `src/` and RimWorld `Data/`.
- xpath-matches-nothing src/RimUtinni/UtinniPatches/Patches/VanillaBeastExcision_RouteStrikes.xml : Third-party targets (`VEE_Megafauna`, `VEE_DomesticatedEscapees`) are outside `src/` and RimWorld `Data/`.

read: 309 XML files; findings: 2; could not look: 35
