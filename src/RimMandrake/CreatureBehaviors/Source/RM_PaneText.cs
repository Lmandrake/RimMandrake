using System.Collections.Generic;
using RimWorld;
using Verse;

namespace RimMandrake.CreatureBehaviors
{
    /// <summary>One-click text, shared by the comps: the pane says what a person standing there notices, the
    /// information card holds the figures. Every word is in Languages/English/Keyed/RM_CreatureBehaviors_Pane.xml.</summary>
    internal static class RM_PaneText
    {
        /// <summary>The pane line, plus the last-decision line when developer mode is on. Null when neither exists.</summary>
        public static string WithDevLine(string pane, RM_LastOutcomeLog log)
        {
            string dev = RM_LastOutcomeLog.InspectLine(log);
            if (dev == null)
            {
                return pane;
            }
            return pane.NullOrEmpty() ? dev : pane + "\n" + dev;
        }

        /// <summary>The pawn when it is up and on a map, else null (a dead or downed carrier has no behaviour to show).</summary>
        public static Pawn ActivePawn(Thing parent)
        {
            return parent is Pawn pawn && pawn.Spawned && !pawn.Dead && !pawn.Downed ? pawn : null;
        }

        public static string Cells(float cells) { return "RM_Card_Cells".Translate(cells.ToString("0.#")); }

        /// <summary>One card row. Rows show in the order they are listed: a higher priority is drawn first.</summary>
        public static StatDrawEntry Row(Thing parent, string label, string value, string report, int order)
        {
            StatCategoryDef category = parent is Pawn ? StatCategoryDefOf.BasicsPawn : StatCategoryDefOf.Building;
            return new StatDrawEntry(category, label, value, report, FirstRowPriority - order);
        }

        // Low, so our rows follow the game's own basic rows, most of which use far higher priorities.
        private const int FirstRowPriority = 90;
    }
}
