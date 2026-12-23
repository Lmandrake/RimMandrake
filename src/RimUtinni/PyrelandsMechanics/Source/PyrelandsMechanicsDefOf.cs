using RimWorld;
using Verse;
using Verse.AI;

namespace RimMandrake.Utinni.PyrelandsMechanics
{
    [DefOf]
    public static class PyrelandsMechanicsDefOf
    {
        /// <summary>The Deep Desert Tribes: vanilla's TribeCivil, reskinned.</summary>
        public static FactionDef TribeCivil;

        /// <summary>The hidden faction a party belongs to while the sacred truce holds.</summary>
        public static FactionDef RUT_TribesTruceBound;

        public static DutyDef RUT_RiteHarvest;

        public static IncidentDef RUT_FlameHarvest;

        public static ThingDef RUT_BurnCairn;

        public static HediffDef RUT_DaughterFlame;

        public static ThingDef RUT_HarvestHearth;
        public static ThingDef RUT_HideWindbreak;
        public static ThingDef RUT_ColdCamp;
        public static JobDef RUT_PitchCamp;

        static PyrelandsMechanicsDefOf() => DefOfHelper.EnsureInitializedInCtor(typeof(PyrelandsMechanicsDefOf));
    }
}
