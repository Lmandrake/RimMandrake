using System.Collections.Generic;
using System.Linq;
using System.Reflection;
using System.Text;
using HarmonyLib;
using RimWorld;
using Verse;
using Verse.Sound;
using RimMandrake.CreatureBehaviors;

namespace RimMandrake.Stillsand
{
    /// <summary>Bridge reads for the settings bars (14, 15). Static, string in, string out.</summary>
    public static class RM_StillsandProbe
    {
        /// <summary>One line per switch: key raw=… effective=…, then the compiled-off features and the hooks armed.</summary>
        public static string Scope(string arg = null)
        {
            StringBuilder sb = new StringBuilder("SCOPE applies=" + RM_StillsandScope.ApplyCount
                + " lastError=" + (RM_StillsandScope.LastApplyError == null ? "none" : "yes") + "\n");
            foreach (RM_StillsandScope.Row r in RM_StillsandScope.Rows)
            {
                sb.Append(r.key).Append(" raw=").Append(r.raw()).Append(" effective=").Append(r.effective()).Append('\n');
            }
            sb.Append("maxSkeletonsPerMap=").Append(RM_SkeletonSettings.maxSkeletonsPerMap).Append('\n');
            sb.Append("compiledOff:");
            foreach (FieldInfo f in typeof(RM_StillsandScope).GetFields(BindingFlags.Public | BindingFlags.Static))
            {
                if (f.FieldType == typeof(bool) && f.IsInitOnly) sb.Append(' ').Append(f.Name).Append('=').Append(f.GetValue(null));
            }
            sb.Append("\nhooks:").Append(RM_StillsandScopePatches.Armed);
            return sb.ToString();
        }

        /// <summary>"Master=false" (or any row key): sets the switch, runs ApplyNow, returns the new state.
        /// In memory only; the settings file is written when the settings page closes.</summary>
        public static string Set(string nameEqualsValue)
        {
            string s = (nameEqualsValue ?? "").Trim();
            int eq = s.IndexOf('=');
            if (eq <= 0) return "SET error: want Name=true|false";
            string key = s.Substring(0, eq).Trim();
            if (!bool.TryParse(s.Substring(eq + 1).Trim(), out bool v)) return "SET error: value must be true or false";
            if (key == "maxSkeletonsPerMap") return "SET error: use a number field, not a switch";
            RM_StillsandScope.Row r = RM_StillsandScope.RowFor(key);
            if (r == null) return "SET error: no switch '" + key + "'";
            r.set(v);
            RM_StillsandScope.ApplyNow();
            return "SET " + r.key + "=" + r.raw() + "\n" + Scope();
        }

        /// <summary>What a switched-off feature left behind on the current map (and live sounds anywhere).</summary>
        public static string Orphans(string arg = null)
        {
            Map map = Find.CurrentMap;
            if (map == null) return "ORPHANS error: no current map";
            List<string> found = new List<string>();
            HediffDef submerged = DefDatabase<HediffDef>.GetNamedSilentFail("RM_SandSubmerged");
            HediffDef lured = DefDatabase<HediffDef>.GetNamedSilentFail("RM_DrumLureLured");
            HediffDef lureHide = DefDatabase<HediffDef>.GetNamedSilentFail("RM_DrumLureSubmersion");
            FieldInfo lureTarget = AccessTools.Field(typeof(RM_CompDrumLure), "luredTarget");
            foreach (Pawn p in map.mapPawns.AllPawnsSpawned)
            {
                HediffSet hs = p.health?.hediffSet;
                if (hs == null) continue;
                bool ours = RM_StillsandScope.Ours(p.def);
                if (!RM_StillsandScope.Swimmers && ours && submerged != null && hs.GetFirstHediffOfDef(submerged) != null)
                    found.Add("submerged " + p.ThingID);
                if (!RM_StillsandScope.Drums && lured != null && hs.GetFirstHediffOfDef(lured) != null)
                    found.Add("lured " + p.ThingID);
                if (!RM_StillsandScope.Drums && ours && lureHide != null && hs.GetFirstHediffOfDef(lureHide) != null)
                    found.Add("drummerHidden " + p.ThingID);
                RM_CompDrumLure lure = ours ? p.GetComp<RM_CompDrumLure>() : null;
                if (lure != null && !RM_StillsandScope.Drums && lureTarget?.GetValue(lure) != null)
                    found.Add("lureHolds " + p.ThingID);
            }
            List<Sustainer> all = Find.SoundRoot?.sustainerManager?.AllSustainers;
            if (all != null)
            {
                foreach (Sustainer s in all)
                {
                    if (s != null && !s.Ended && RM_StillsandScope.SoundAllowed(s.def) == false) found.Add("sustainer " + s.def.defName);
                }
            }
            foreach (GameCondition gc in map.gameConditionManager.ActiveConditions)
            {
                if (RM_StillsandScope.Ours(gc.def) && !RM_StillsandScope.DuneGale) found.Add("condition " + gc.def.defName);
            }
            if (RM_StillsandScope.IsStillsand(map))
            {
                RM_MapComponent_PinnedSun pin = RM_MapComponent_PinnedSun.For(map);
                if (!RM_StillsandScope.PinnedSun && pin != null && pin.IsActive) found.Add("pinnedSunActive");
                if (!RM_StillsandScope.PinnedSun && map.weatherManager?.eventHandler?.LiveEventsListForReading
                        .Any(e => e is RM_WeatherEvent_PinnedSun) == true && pin != null && !pin.PinsShadowOnly)
                    found.Add("pinnedSkyEvent");
            }
            RM_MapComponent_PreciousCave cave = map.GetComponent<RM_MapComponent_PreciousCave>();
            if (cave != null && !RM_StillsandScope.CaveKeeps && cave.frozenThings.Count > 0) found.Add("caveFrozen " + cave.frozenThings.Count);
            RM_MapComponent_Zuurrik z = map.GetComponent<RM_MapComponent_Zuurrik>();
            if (z != null && !RM_StillsandScope.Zuurrik && z.HasSwarm) found.Add("zuurrikSwarm (pawns stay; nothing vanishes)");
            RM_MapComponent_HorizonPlume plume = RM_MapComponent_HorizonPlume.For(map);
            if (plume != null && plume.ActiveCount > 0) found.Add("horizonPlumes " + plume.ActiveCount);
            return found.Count == 0 ? "ORPHANS none" : "ORPHANS " + found.Count + "\n" + string.Join("\n", found);
        }
            /// <summary>"SolarStill=true" / "WringingStill=true": flip a switched-out feature for this session only (a live check of
        /// code that waits for a later version). Not saved, no settings row.</summary>
        public static string Dev(string arg)
        {
            string[] kv = (arg ?? "").Split('=');
            if (kv.Length != 2 || !bool.TryParse(kv[1].Trim(), out bool v)) return "usage: SolarStill=true";
            switch (kv[0].Trim())
            {
                default: return "unknown " + kv[0] + " (the stills are a settings row now: Set Stills=true)";
            }
            return "SolarStill=" + RM_StillsandScope.SolarStill + " WringingStill=" + RM_StillsandScope.WringingStill;
        }
}
}
