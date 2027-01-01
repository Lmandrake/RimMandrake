using System;
using System.Collections.Generic;
using System.Linq;
using System.Text;
using RimWorld;
using RimWorld.Planet;
using UnityEngine;
using Verse;
using Verse.AI.Group;

namespace RimMandrake.TrueWeight
{
    /// <summary>Beasts before wagons in a caravan: who pulls what, what the whole caravan can move, and how much softer ground slows it.</summary>
    public static class RM_Wagons
    {
        /// <summary>One way to hitch a caravan. gross: what the wagons and their loads may weigh together; pull: the force of the hitched.</summary>
        public class Plan
        {
            public float capacity, gross, pull;
            public List<RM_Beast> beasts = new List<RM_Beast>();
            public List<RM_Wagon> wagons = new List<RM_Wagon>();
            public List<Pawn> pawns = new List<Pawn>();
            public List<Thing> things = new List<Thing>();
            public int Hitched => beasts.Count(b => b.wagon >= 0);
        }

        /// <summary>The wagons that a window has among its goods, while that window asks for a capacity. seen: every wagon that the window lists, taken or not.</summary>
        private class Ask { public List<Thing> taken = new List<Thing>(); public HashSet<Thing> seen = new HashSet<Thing>(); }
        [ThreadStatic] private static Ask ask;
        /// <summary>The team whose way is being measured now, and how full the caravan is.</summary>
        [ThreadStatic] private static Plan onTheWay;
        [ThreadStatic] private static float loaded;

        public static bool On => RM_WeightSettings.pull && RM_WeightSettings.wagons;
        public static RM_WagonExt Of(Thing t) => t?.GetInnerIfMinified()?.def.GetModExtension<RM_WagonExt>();
        public static float Hold(RM_WagonExt w) => w.large ? RM_WeightSettings.largeHold : RM_WeightSettings.lightHold;

        // ---- which wagons go along ----

        public static List<Thing> Along(List<ThingCount> counts)
        {
            List<Thing> l = null;
            void Add(Thing t, int n) { if (n > 0 && Of(t) != null) { if (l == null) l = new List<Thing>(); if (!l.Contains(t)) l.Add(t); } }
            if (ask != null) foreach (Thing t in ask.taken) Add(t, 1);
            for (int i = 0; i < counts.Count; i++)
            {
                Thing t = counts[i].Thing;
                if (counts[i].Count <= 0 || t == null) continue;
                if (!(t is Pawn p)) { Add(t, counts[i].Count); continue; }
                if (p.inventory == null || InventoryCalculatorsUtility.ShouldIgnoreInventoryOf(p, IgnorePawnsInventoryMode.IgnoreIfAssignedToUnload)) continue;
                List<Thing> inv = p.inventory.innerContainer.InnerListForReading;
                for (int j = 0; j < inv.Count; j++) if (ask == null || !ask.seen.Contains(inv[j])) Add(inv[j], inv[j].stackCount);
            }
            return l;
        }

        public static void AskStart(List<TransferableOneWay> ts, bool left, bool mask = true)
        {
            ask = null;
            if (!On || ts == null) return;
            for (int i = 0; i < ts.Count; i++)
            {
                TransferableOneWay t = ts[i];
                if (!t.HasAnyThing || Of(t.AnyThing) == null) continue;
                if (ask == null) ask = new Ask();
                int n = left ? t.MaxCount - t.CountToTransfer : t.CountToTransfer;
                int took = 0;
                for (int j = 0; j < t.things.Count; j++)
                {
                    Thing x = t.things[j];
                    if (mask) ask.seen.Add(x);
                    if (took < n && (mask || !(x.ParentHolder is Pawn_InventoryTracker))) { ask.taken.Add(x); took++; }
                }
            }
        }
        public static void AskEnd() => ask = null;

        // ---- the hitch ----

        public static Plan Make(IEnumerable<Pawn> pawns, List<Thing> wagons)
        {
            var p = new Plan { things = wagons };
            foreach (Pawn x in pawns)
            {
                p.beasts.Add(new RM_Beast { id = p.pawns.Count, pull = RM_Bodies.Pull(x), pack = MassUtility.Capacity(x) });
                p.pawns.Add(x);
            }
            for (int i = 0; i < wagons.Count; i++) p.wagons.Add(new RM_Wagon { id = i, hold = Hold(Of(wagons[i])), tare = wagons[i].GetStatValue(StatDefOf.Mass) });
            p.capacity = RM_StrengthKernel.Hitch(p.beasts, p.wagons, RM_WeightSettings.roadDraft);
            p.gross = p.wagons.Sum(w => w.gross);
            p.pull = p.beasts.Where(b => b.wagon >= 0).Sum(b => b.pull);
            return p;
        }

        /// <summary>The caravan window's number when wagons go along, or nothing.</summary>
        public static float? Capacity(List<ThingCount> counts, StringBuilder explanation)
        {
            if (!On) return null;
            List<Thing> wagons = Along(counts);
            if (wagons == null) return null;
            Plan p = Make(Pawns(counts), wagons);
            if (explanation != null)
            {
                for (int i = 0; i < p.beasts.Count; i++) if (p.beasts[i].wagon < 0) MassUtility.Capacity(p.pawns[i], explanation);
                foreach (RM_Wagon w in p.wagons)
                {
                    if (explanation.Length > 0) explanation.AppendLine();
                    string name = p.things[w.id].GetInnerIfMinified().def.label.CapitalizeFirst();
                    if (w.team == 0) { explanation.Append("  - " + "RM_Weight_NoTeam".Translate(name, w.tare.ToString("#,0"))); continue; }
                    explanation.Append("  - " + "RM_Weight_Team".Translate(name, w.team, w.gross.ToString("#,0"), (w.gross - w.tare).ToString("#,0"), w.hold.ToString("#,0")));
                }
            }
            return Mathf.Max(0f, p.capacity);
        }
        private static IEnumerable<Pawn> Pawns(List<ThingCount> counts)
        {
            for (int i = 0; i < counts.Count; i++) if (counts[i].Count > 0 && counts[i].Thing is Pawn p) yield return p;
        }

        // ---- softer ground ----

        public static void WayStart(Caravan c)
        {
            onTheWay = null;
            if (!On || c == null || c.Shuttle != null) return;
            var counts = new List<ThingCount>();
            foreach (Pawn p in c.PawnsListForReading) counts.Add(new ThingCount(p, 1));
            WayStart(counts, c.MassUsage);
        }
        public static void WayStart(List<ThingCount> counts, float usage)
        {
            onTheWay = null;
            if (!On) return;
            List<Thing> wagons = Along(counts);
            if (wagons == null) return;
            Plan p = Make(Pawns(counts), wagons);
            if (p.gross <= 0f) return;
            onTheWay = p; loaded = p.capacity <= 0f ? 1f : usage / p.capacity;
        }
        public static void WayEnd() => onTheWay = null;

        /// <summary>Which part of its weight a wagon asks for on the way from one tile to the next: by the road between them, or by the ground of the next.</summary>
        public static float Draft(PlanetTile from, PlanetTile to, out string name)
        {
            List<RM_Ground> gs = RM_WeightDefOf.RM_StrengthLaw.grounds;
            RoadDef road = from.Valid && from.Layer == to.Layer ? Find.WorldGrid.GetRoadDef(from, to, false) : null;
            if (road != null) foreach (RM_Ground g in gs) if (g.roads.Contains(road.defName)) { name = g.name; return g.draft; }
            BiomeDef biome = Find.WorldGrid[to].PrimaryBiome;
            List<TerrainThreshold> ts = biome?.terrainsByFertility;
            RM_Ground firm = gs[gs.Count - 1];
            name = firm.name;
            if (ts.NullOrEmpty()) return firm.draft;
            // the ground of a biome is a mix: each terrain counts for its part of the fertility scale, which runs from 0 to 1
            float sum = 0f, all = 0f, most = 0f;
            foreach (TerrainThreshold t in ts)
            {
                float part = Mathf.Clamp01(t.max) - Mathf.Clamp01(t.min);
                if (part <= 0f || t.terrain == null) continue;
                RM_Ground g = gs.FirstOrDefault(x => x.IsGround(t.terrain)) ?? firm;
                sum += g.draft * part; all += part;
                if (part > most) { most = part; name = g.name; }
            }
            return all <= 0f ? firm.draft : sum / all;
        }

        public static void Slow(PlanetTile from, PlanetTile to, ref int ticks, StringBuilder explanation)
        {
            if (onTheWay == null || ticks <= 0 || from == to) return;
            float draft = Draft(from, to, out string ground);
            float x = RM_StrengthKernel.Slower(onTheWay.gross, onTheWay.pull, loaded, RM_WeightSettings.Ground(draft));
            if (x <= 1.001f) return;
            ticks = Mathf.Clamp((int)(ticks * x), 1, 120000);
            explanation?.Append("\n" + "RM_Weight_Ground".Translate(ground, (1f / x).ToStringPercent(), (60000f / ticks).ToString("0.#")));
        }

        // ---- loading ----

        /// <summary>A caravan that gathers with a wagon: its beasts take the load that the wagon will bear.</summary>
        public static bool Gathers(Pawn p)
        {
            if (!On || !(p.GetLord()?.LordJob is LordJob_FormAndSendCaravan j) || j.transferables == null) return false;
            foreach (TransferableOneWay t in j.transferables) if (t.HasAnyThing && Of(t.AnyThing) != null) return true;
            foreach (Pawn o in j.lord.ownedPawns) if (o.inventory != null) foreach (Thing i in o.inventory.innerContainer) if (Of(i) != null) return true;
            return false;
        }
    }
}
