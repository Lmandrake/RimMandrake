using System;
using RimWorld;
using Verse;

namespace RimMandrake.Graffiti
{
    /// <summary>0.3.9 live probes (jawa/static_call; one string in, one line out) for review 038: goodwill gained while an insult is
    /// remembered, and the settings window closed with the memory switched off. Never called by play.</summary>
    public static class RM_Graffiti039Proof
    {
        /// <summary>"faction|-;n": the game's own goodwill event (scaled by the game, no recalculation asked). -> GAIN line</summary>
        public static string Gain(string args)
        {
            string[] a = args.Split(';');
            Faction f = RM_Graffiti038Proof.Named(a[0]);
            if (f == null) return "REFUSED no faction";
            bool ok = f.TryAffectGoodwillWith(Faction.OfPlayer, int.Parse(a[1].Trim()), canSendMessage: false, canSendHostilityLetter: false);
            return "GAIN " + ok + " | " + RM_Graffiti038Proof.Line(f);
        }

        /// <summary>"faction|-": what the Factions tab's "Recent events" tip holds for wall insults to this faction. -> RECENT count n | sum n</summary>
        public static string Recent(string args)
        {
            Faction f = RM_Graffiti038Proof.Named(args);
            if (f == null) return "REFUSED no faction";
            var ticks = new System.Collections.Generic.List<int>(); var gw = new System.Collections.Generic.List<int>();
            Find.HistoryEventsManager.GetRecent(RMGraffitiDefOf.RM_Graffiti_WallInsult, 3600000, ticks, gw, f);
            int sum = 0; foreach (int g in gw) sum += g;
            return "RECENT count " + ticks.Count + " | sum " + sum + " | label " + RMGraffitiDefOf.RM_Graffiti_WallInsult.LabelCap;
        }

        /// <summary>"faction|-": what closing the mod's settings window does (it writes the settings file). -> CLOSED line</summary>
        public static string CloseSettings(string args)
        {
            LoadedModManager.GetMod<RM_GraffitiMod>().WriteSettings();
            Faction f = RM_Graffiti038Proof.Named(args);
            return f == null ? "CLOSED" : "CLOSED memory " + RM_GraffitiSettings.factionMemoryEnabled + " | " + RM_Graffiti038Proof.Line(f);
        }
    }
}
