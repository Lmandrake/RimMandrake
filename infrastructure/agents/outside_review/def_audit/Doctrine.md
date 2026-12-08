# Def audit — Doctrine
- Date: 2026-12-08
- Mod path: `src/RimUtinni/Doctrine/`
- XML files parsed: 8
- Reference corpus: all `src/` defs + local RimWorld `Data/` (Core + DLCs)
- Result: AUDIT 0

## Could not look

could not look: xpath-matches-nothing src/RimUtinni/Doctrine/Patches/DroidsAreMachines.xml : L102 FindMod `Asimov` (third-party mod outside src/ and RimWorld Data/); L104 `/Defs/FleshTypeDef[defName="Asimov_Automaton"]/isOrganic` (third-party defName(s): Asimov_Automaton); L113 `/Defs/FleshTypeDef[defName="Asimov_Automaton"]` (FindMod: Asimov)
could not look: xpath-matches-nothing src/RimUtinni/Doctrine/Patches/FoundNotForged.xml : L29 FindMod `Rimefeller` (third-party mod outside src/ and RimWorld Data/); L55 FindMod `Vanilla Helixien Gas Expanded` (third-party mod outside src/ and RimWorld Data/); L33 `/Defs/ThingDef[defName="OilWell" or defName="DeepOilWell" or defName="OilStorage" or defName="CrudeCracker" or defName="RefineryLoadingBay"][not(designationCategory)]` (third-party defName(s): OilWell, DeepOilWell, OilStorage); L42 `/Defs/ThingDef[defName="OilWell" or defName="DeepOilWell" or defName="OilStorage" or defName="CrudeCracker" or defName="RefineryLoadingBay"]/designationCategory[text()]` (third-party defName(s): OilWell, DeepOilWell, OilStorage); L57 `/Defs/ThingDef[defName="VHGE_HelixienPump"]/designationCategory[text()]` (third-party defName(s): VHGE_HelixienPump)
could not look: xpath-matches-nothing src/RimUtinni/Doctrine/Patches/MegafaunaYield.xml : L391 FindMod `Better Infestations (Continued)` (third-party mod outside src/ and RimWorld Data/); L411 FindMod `Big and Small - Framework` (third-party mod outside src/ and RimWorld Data/); L446 FindMod `Big and Small - Genes & More` (third-party mod outside src/ and RimWorld Data/); L481 FindMod `Biomes! Caverns` (third-party mod outside src/ and RimWorld Data/); L1283 FindMod `Biomes! Polluted Lands` (third-party mod outside src/ and RimWorld Data/); +721 more
could not look: xpath-matches-nothing src/RimUtinni/Doctrine/Patches/NoDroidManufacture.xml : L20 FindMod `Outer Rim - Droid Depot` (third-party mod outside src/ and RimWorld Data/); L26 `/Defs/ThingDef[defName="OuterRim_DroidFactory"]/designationCategory` (FindMod: Outer Rim - Droid Depot); L39 `/Defs/ThingDef[defName="OuterRim_DroidFactory"]/description` (FindMod: Outer Rim - Droid Depot)
