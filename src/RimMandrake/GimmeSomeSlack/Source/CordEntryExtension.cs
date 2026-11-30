using System.Collections.Generic;
using System.Linq;
using RimMandrake.GimmeSomeSlack.Core;
using Verse;

namespace RimMandrake.GimmeSomeSlack
{
    /// <summary>The cord-entry declaration a def of any mod may carry (the contract: Core/CordEntry.cs; the mixed-mod rule,
    /// design/RimMandrake/standing_rulings.md §A need that crosses two mods). Another mod declares it in its own def, guarded so
    /// it is skipped when Gimme Some Slack is absent:
    /// <code>
    /// &lt;modExtensions&gt;
    ///   &lt;li Class="RimMandrake.GimmeSomeSlack.CordEntryExtension" MayRequire="mandrake.rm.gimmesomeslack"&gt;
    ///     &lt;entry&gt;Corners&lt;/entry&gt;
    ///   &lt;/li&gt;
    /// &lt;/modExtensions&gt;
    /// </code>
    /// A def with no declaration takes <see cref="CordEntry.Default"/>. Gimme Some Slack keeps no list of another mod's defs:
    /// it reads only this. selftest_gss_cord_entry_census.py checks every pipe device of the mods on a list with this one.</summary>
    public class CordEntryExtension : DefModExtension
    {
        public CordEntryMode entry = CordEntry.Default;
    }

    /// <summary>Reads every declaration once, after the defs load (defs never change after that).</summary>
    [StaticConstructorOnStartup]
    public static class CordEntryRegistry
    {
        static CordEntryRegistry()
        {
            CordEntry.Clear();
            foreach (ThingDef d in DefDatabase<ThingDef>.AllDefsListForReading)
            {
                CordEntryExtension x = d.GetModExtension<CordEntryExtension>();
                if (x != null) CordEntry.Declare(d.defName, x.entry);
            }
        }

        /// <summary>State read (bridge static_call): the defs that declared corner entry, sorted, comma-joined.</summary>
        public static string CornerDefs() =>
            string.Join(",", DefDatabase<ThingDef>.AllDefsListForReading.Where(d => CordEntry.AtCorners(d.defName)).Select(d => d.defName).OrderBy(n => n));
    }
}
