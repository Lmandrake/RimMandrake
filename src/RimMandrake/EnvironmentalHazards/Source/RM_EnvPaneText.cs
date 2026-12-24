using RimWorld;
using Verse;

namespace RimMandrake.EnvironmentalHazards
{
    /// <summary>One-click text, shared by the comps of this mod: the pane says what a person standing there notices, the
    /// information card holds the figures. Every word is in Languages/English/Keyed/RM_EnvironmentalHazards_Pane.xml.</summary>
    internal static class RM_EnvPaneText
    {
        private const string Prefix = "RM_EnvHaz_Pane_";

        // Low, so our rows follow the game's own basic rows, most of which use far higher priorities.
        private const int FirstRowPriority = 90;

        /// <summary>The pane line of one state. <paramref name="genericKey"/> is RM_EnvHaz_Pane_&lt;Kind&gt;_&lt;State&gt;, true of
        /// every thing that carries the comp. A thing with words of its own has the same key with its defName in place of
        /// the kind, and that one wins: RM_EnvHaz_Pane_RM_Thornbug_Frightened.</summary>
        public static string Line(Thing parent, string genericKey, params NamedArgument[] args)
        {
            string own = Prefix + parent.def.defName + genericKey.Substring(genericKey.LastIndexOf('_'));
            return (own.CanTranslate() ? own : genericKey).Translate(args);
        }

        public static string Cells(float cells) { return "RM_EnvHaz_Card_Cells".Translate(cells.ToString("0.#")); }

        /// <summary>The row of a gatherable animal, or null when the def names nothing to gather.</summary>
        public static StatDrawEntry Yields(Thing parent, ThingDef what, int amount, int days, string report, int order)
        {
            if (what == null)
            {
                return null;
            }
            string value = days == 1 ? "RM_EnvHaz_Card_YieldsValueDay".Translate(amount, what.label)
                : "RM_EnvHaz_Card_YieldsValue".Translate(amount, what.label, days);
            return Row(parent, "RM_EnvHaz_Card_Yields".Translate(), value, report, order);
        }

        /// <summary>One card row. Rows show in the order they are listed: a higher priority is drawn first.</summary>
        public static StatDrawEntry Row(Thing parent, string label, string value, string report, int order)
        {
            StatCategoryDef category = parent is Pawn ? StatCategoryDefOf.BasicsPawn
                : parent.def.category == ThingCategory.Building ? StatCategoryDefOf.Building
                : StatCategoryDefOf.BasicsNonPawn;
            return new StatDrawEntry(category, label, value, report, FirstRowPriority - order);
        }
    }
}
