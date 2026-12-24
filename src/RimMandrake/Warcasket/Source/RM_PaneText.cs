using RimWorld;
using Verse;

namespace RimMandrake.Warcasket
{
    /// <summary>One-click text of this mod: the pane says what a person standing there notices, the information card
    /// holds the figures. Every word is in Languages/English/Keyed/RM_Warcasket_Pane.xml.</summary>
    internal static class RM_PaneText
    {
        // Low, so our rows follow the game's own basic rows, most of which use far higher priorities.
        private const int FirstRowPriority = 90;

        /// <summary>One card row. Rows show in the order they are listed: a higher priority is drawn first.</summary>
        public static StatDrawEntry Row(string label, string value, string report, int order)
        {
            return new StatDrawEntry(StatCategoryDefOf.Basics, label, value, report, FirstRowPriority - order);
        }
    }
}
