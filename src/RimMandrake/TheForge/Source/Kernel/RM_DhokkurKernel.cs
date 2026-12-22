// Verse-free kernel of the dhokkur's wake show: the sealed/awake transition. RM_ForgeDhokkurWake.cs calls it;
// SelfTest/TheForgeFuzz.cs compiles this file alone (no Verse/RimWorld/UnityEngine).
namespace RimMandrake.TheForge
{
    public enum DhokkurTransition { None = 0, Wake = 1, Seal = 2 }

    public static class RM_DhokkurKernel
    {
        // Compares this check's sealed state with the last one seen. The very first check only records.
        public static DhokkurTransition Transition(bool seenState, bool wasSealed, bool sealedNow, bool rainingNow)
        {
            if (!seenState || sealedNow == wasSealed) return DhokkurTransition.None;
            if (!sealedNow && rainingNow) return DhokkurTransition.Wake;
            if (sealedNow) return DhokkurTransition.Seal;
            return DhokkurTransition.None;
        }
    }
}
