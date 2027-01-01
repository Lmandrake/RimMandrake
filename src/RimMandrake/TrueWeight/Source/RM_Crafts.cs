using System;
using System.Collections.Generic;
using System.Linq;
using RimWorld;
using UnityEngine;
using Verse;

namespace RimMandrake.TrueWeight
{
    /// <summary>The holds of the shuttles. An air craft is limited by weight; an orbital craft by the room in its hold.</summary>
    public static class RM_Holds
    {
        private static readonly Dictionary<CompProperties_Transporter, float> was = new Dictionary<CompProperties_Transporter, float>();
        private static readonly HashSet<ThingDef> orbital = new HashSet<ThingDef>();
        public static readonly Dictionary<ThingDef, string> kinds = new Dictionary<ThingDef, string>();

        public static void Apply()
        {
            foreach (KeyValuePair<CompProperties_Transporter, float> e in was) e.Key.massCapacity = e.Value;
            was.Clear(); orbital.Clear(); kinds.Clear();
            Dictionary<string, RM_Craft> named = RM_WeightDefOf.RM_Crafts.crafts.ToDictionary(c => c.defName);
            foreach (ThingDef d in DefDatabase<ThingDef>.AllDefsListForReading)
            {
                CompProperties_Transporter t = d.GetCompProperties<CompProperties_Transporter>();
                if (t == null || d.GetCompProperties<CompProperties_Shuttle>() == null) continue;
                // a shuttle that nobody has sorted counts as an air craft, the smaller of the two
                string kind = named.TryGetValue(d.defName, out RM_Craft c) ? c.kind : "air";
                kinds[d] = kind;
                if (!RM_WeightSettings.holds || kind == "none") continue;
                was[t] = t.massCapacity;
                t.massCapacity = kind == "orbital" ? RM_WeightSettings.orbitalHold : RM_WeightSettings.airHold;
                if (kind == "orbital") orbital.Add(d);
            }
        }

        /// <summary>The places in this craft's hold, or 0: no limit of room. A craft that a quest sent with a limit of its own keeps that one.</summary>
        public static float Room(CompTransporter t) => t != null && RM_WeightSettings.holds && t.massCapacityOverride <= 0f && orbital.Contains(t.parent.def) ? RM_WeightSettings.orbitalRoom : 0f;

        public static float Places(Thing t, int count)
        {
            Thing i = t.GetInnerIfMinified();
            float body = i is Pawn p ? p.BodySize : i is Corpse c && c.InnerPawn != null ? c.InnerPawn.BodySize : 0f;
            return RM_RoomKernel.Places(count, t.def.stackLimit, i != t ? i.def.size.Area : 0, body, t.def.IsWeapon || t.def.IsApparel);
        }
        public static float Used(CompTransporter t)
        {
            float n = 0f;
            foreach (Thing x in (IEnumerable<Thing>)t.innerContainer) n += Places(x, x.stackCount);
            return n;
        }
        public static float Used(List<TransferableOneWay> ts)
        {
            float n = 0f;
            if (ts != null) foreach (TransferableOneWay t in ts)
            {
                int left = t.CountToTransfer;
                for (int i = 0; i < t.things.Count && left > 0; i++) { int k = Math.Min(left, t.things[i].stackCount); n += Places(t.things[i], k); left -= k; }
            }
            return n;
        }
        public static string Line(float used, float room) => "RM_Weight_Room".Translate(used.ToString("#,0.#"), room.ToString("#,0"));
    }
}
