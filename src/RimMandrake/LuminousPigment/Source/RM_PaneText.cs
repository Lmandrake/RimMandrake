using RimWorld;
using Verse;

namespace RimMandrake.LuminousPigment
{
    /// <summary>One-click text of this mod: the pane says what a person standing there notices, the information card
    /// holds the figures. Every word is in Languages/English/Keyed/RM_LuminousPigment.xml.</summary>
    // ONE_CLICK_KEYS: RM_LuminousPigment_Number_*
    internal static class RM_PaneText
    {
        // Low, so our rows follow the game's own basic rows, most of which use far higher priorities.
        private const int FirstRowPriority = 90;

        private const int LargestWordNumber = 24;

        /// <summary>"three" for 3, as the pane says it; digits above twenty-four.</summary>
        public static string NumberWord(int n)
        {
            return n >= 0 && n <= LargestWordNumber ? ("RM_LuminousPigment_Number_" + n).Translate().Resolve() : n.ToString();
        }

        /// <summary>One card row. Rows show in the order they are listed: a higher priority is drawn first.</summary>
        public static StatDrawEntry Row(Thing parent, string label, string value, string report, int order)
        {
            StatCategoryDef category = parent.def.category == ThingCategory.Building ? StatCategoryDefOf.Building : StatCategoryDefOf.BasicsNonPawn;
            return new StatDrawEntry(category, label, value, report, FirstRowPriority - order);
        }
    }
}
