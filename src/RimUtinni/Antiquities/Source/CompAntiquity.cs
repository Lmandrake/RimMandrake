using Verse;

namespace RimMandrake.Utinni.Antiquities
{
    public class CompProperties_Antiquity : CompProperties
    {
        public CompProperties_Antiquity()
        {
            compClass = typeof(CompAntiquity);
        }
    }

    // Non-destructive by design (design doc section 4.2: "spent for
    // knowledge but intact for silver") -- reading only ever flips this
    // flag. No per-instance narrative text field yet: the four-axis
    // generator (section 4.3) is ANTIQUITIES_TREE_BUILD_1 slice 2, not
    // built here.
    public class CompAntiquity : ThingComp
    {
        public bool catalogued;
        /// <summary>The world's count of pieces (AntiquityLedger) holds this one.</summary>
        public bool counted;
        /// <summary>A trader's stock made it; it counts when the clan has it.</summary>
        public bool fromTrade;

        public override void PostSpawnSetup(bool respawningAfterLoad)
        {
            base.PostSpawnSetup(respawningAfterLoad);
            // The pieces of a map in the making are counted together, when the map is made (AntiquityPlacer).
            if (counted || respawningAfterLoad || Current.ProgramState != ProgramState.Playing) return;
            AntiquityLedger ledger = AntiquityLedger.Current;
            if (ledger == null) return;
            counted = true;
            ledger.supply.Came(fromTrade);
        }

        public override void PostExposeData()
        {
            base.PostExposeData();
            Scribe_Values.Look(ref catalogued, "catalogued", defaultValue: false);
            Scribe_Values.Look(ref counted, "counted", defaultValue: false);
            Scribe_Values.Look(ref fromTrade, "fromTrade", defaultValue: false);
        }

        public override string CompInspectStringExtra()
        {
            return catalogued
                ? "RUT_Antiquity_Catalogued".Translate()
                : "RUT_Antiquity_Uncatalogued".Translate();
        }
    }
}
