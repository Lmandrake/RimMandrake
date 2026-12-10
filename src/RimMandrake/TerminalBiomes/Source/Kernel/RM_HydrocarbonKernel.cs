// Verse-free rules of the Chill's hydrocarbon life (owner, 2026-12-05). SelfTest/TerminalBiomesFuzz.cs (family "shell")
// compiles this file alone, so it must stay free of Verse/RimWorld/UnityEngine.
//   * The Oddu "is a bivalve that never moves ... it opens and closes": ONE open and ONE closed picture by its state.
//     Its description says it closes when the aurora fades, so it stands open only while the drowned aurora reads above
//     zero; dead or downed it is shut. With no aurora reader at all (the Diving Interaction type absent) it stays open
//     rather than shut for good.
//   * "hydrocarbon-based life is inedible to us, it would be like drinking propane": food of hydrocarbon life is refused
//     to every eater that is not hydrocarbon life itself (the Chill's own grazers keep their one biochemistry).
namespace RimMandrake.TerminalBiomes
{
    public static class RM_HydrocarbonKernel
    {
        public static bool ShellClosed(bool dead, bool downed, bool auroraReadable, float intensity)
        {
            return dead || downed || (auroraReadable && intensity <= 0f);
        }

        public static bool MayEat(bool foodIsHydrocarbon, bool eaterIsHydrocarbon) { return !foodIsHydrocarbon || eaterIsHydrocarbon; }

        // A saved DrugPolicy entry must be pruned before DrugPolicy.InitializeIfNeeded sorts entries by
        // CompProperties_Drug.listOrder: a hydrocarbon def that lost <ingestible> and CompProperties_Drug
        // (RM_RimeNoduleEuphoric after 379b8cb7707) otherwise NREs inside SortBy and then logs
        // "<defName> is not ingestible." on every pawn drug check.
        public static bool ShouldPruneDrugPolicyEntry(bool entryHasDef, bool isHydrocarbon, bool isDrug, bool hasDrugComp)
        {
            return entryHasDef && isHydrocarbon && (!isDrug || !hasDrugComp);
        }
    }
}
