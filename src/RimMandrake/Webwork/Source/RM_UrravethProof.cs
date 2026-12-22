using System.Globalization;
using System.Linq;
using Verse;

namespace RimMandrake.Webwork
{
    /// <summary>A deterministic trigger for jawa/static_call on the CURRENT map (a quicktest map is fine). It sets the setting it
    /// needs for the call and restores it; nothing here touches Find.WorldGrid.</summary>
    public static class RM_UrravethProof
    {
        private static int Count(Map map, string def)
        {
            ThingDef d = DefDatabase<ThingDef>.GetNamedSilentFail(def);
            return d == null ? 0 : map.listerThings.ThingsOfDef(d).Count;
        }

        /// <summary>args "chance" (default 1). Rolls the site gate at that chance, places the site if it passes.
        /// "SITE rolled B | placed N | pieces A->B | layoutRows R | pieceDefs D | DEF=n ..."</summary>
        public static string ProofSite(string args)
        {
            Map map = Find.CurrentMap;
            if (map == null) return "REFUSED: no current map";
            float chance = float.TryParse((args ?? "1").Trim(), NumberStyles.Float, CultureInfo.InvariantCulture, out float c) ? c : 1f;
            string[] defs = RM_GenStep_UrravethRemains.Layout.Select(row => row.def).Distinct().ToArray();
            float was = RM_WebworkSettings.urravethSiteChance;
            try
            {
                RM_WebworkSettings.urravethSiteChance = chance;
                int before = defs.Sum(d => Count(map, d));
                bool rolled = RM_GenStep_UrravethRemains.RollSite();
                int placed = rolled ? new RM_GenStep_UrravethRemains().PlaceSite(map) : 0;
                return "SITE rolled " + rolled + " | placed " + placed + " | pieces " + before + "->" + defs.Sum(d => Count(map, d))
                    + " | layoutRows " + RM_GenStep_UrravethRemains.Layout.Length
                    + " | pieceDefs " + defs.Count(d => DefDatabase<ThingDef>.GetNamedSilentFail(d) != null)
                    + " | " + string.Join(" ", defs.Select(d => d + "=" + Count(map, d)));
            }
            finally
            {
                RM_WebworkSettings.urravethSiteChance = was;
            }
        }
    }
}
