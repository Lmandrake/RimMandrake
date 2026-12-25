using System;
using System.Collections.Generic;
using RimWorld;
using UnityEngine;
using Verse;

namespace RimMandrake.CreatureBehaviors
{
    // ════════════════════════════════════════════════════════════════════
    // How a race moves over the ground, and so what it leaves in it. On a race's ThingDef:
    //
    //   <li Class="RimMandrake.CreatureBehaviors.RM_GaitExtension">
    //     <leaves>Wheels</leaves>   Prints, Wheels, Ball, Treads, ManyLegs, Slide, Hover, Pits, Plates or Claws
    //     <count>3</count>          optional: wheels (1..3) or legs (3..8)
    //     <gauge>0.62</gauge>       optional, cells: between the middles of the outer wheels, bands or feet
    //     <width>0.15</width>       optional, cells: of one groove, band, trough, pit or foot
    //     <length>0.3</length>      optional, cells: of one foot, or of the stance of many legs
    //   </li>
    //
    // A measure left out follows from the size of the body. A race with no extension is judged by its body (BodyDef):
    // what parts it has under it. So a mod's new droid on treads leaves treads without a word from us.
    // ════════════════════════════════════════════════════════════════════
    public class RM_GaitExtension : DefModExtension
    {
        public RM_GaitKind leaves = RM_GaitKind.Auto;
        public int count;
        public float gauge;
        public float width;
        public float length;

        public override IEnumerable<string> ConfigErrors()
        {
            foreach (string e in base.ConfigErrors()) yield return e;
            if (count < 0 || gauge < 0f || width < 0f || length < 0f) yield return "RM_GaitExtension: count, gauge, width and length cannot be below 0";
        }
    }

    public static class RM_Gait
    {
        private static readonly Dictionary<ThingDef, RM_GaitSpec> cache = new Dictionary<ThingDef, RM_GaitSpec>();

        /// <summary>The trough of a body that drags itself along.</summary>
        public static readonly RM_GaitSpec Dragged = new RM_GaitSpec { kind = RM_GaitKind.Slide, count = 1, width = 0.36f };

        private static RM_GaitExtension ExplicitGait(ThingDef race)
        {
            RM_GaitExtension ext = null;
            // a child def's list holds its parent's extensions too, its own last
            for (int i = 0; race.modExtensions != null && i < race.modExtensions.Count; i++)
                if (race.modExtensions[i] is RM_GaitExtension e) ext = e;
            return ext;
        }

        /// <summary>What this race leaves. Prints: the ordinary footprint pictures. Never Auto.</summary>
        public static RM_GaitSpec Of(ThingDef race)
        {
            if (cache.TryGetValue(race, out RM_GaitSpec s)) return s;
            RM_GaitExtension ext = ExplicitGait(race);
            if (ext != null) s = new RM_GaitSpec { kind = ext.leaves, count = ext.count, gauge = ext.gauge, width = ext.width, length = ext.length };
            if (s.kind == RM_GaitKind.Auto)
            {
                RM_GaitSpec own = ByBody(race);
                s.kind = own.kind;
                if (s.count == 0) s.count = own.count;
            }
            s = s.Filled(BodyWidth(race));
            cache[race] = s;
            return s;
        }

        /// <summary>About how wide the body stands, in cells.</summary>
        private static float BodyWidth(ThingDef race)
        {
            float size = race.race != null ? race.race.baseBodySize : 1f;
            return Mathf.Clamp(0.78f * Mathf.Sqrt(Mathf.Max(0.05f, size)), 0.2f, 2.2f);
        }

        // ── the body's own answer ────────────────────────────────────────

        private static RM_GaitSpec ByBody(ThingDef race)
        {
            RaceProperties rp = race.race;
            BodyDef body = rp?.body;
            RM_GaitSpec s = new RM_GaitSpec { kind = RM_GaitKind.Prints };
            RM_FloatExtension fl = race.GetModExtension<RM_FloatExtension>();
            if (fl != null && fl.medium != RM_FloatMedium.Water) { s.kind = RM_GaitKind.Hover; return s; }   // it touches nothing
            if (body == null) return s;
            int legs = 0, movers = 0, treads = 0, wheels = 0, bellies = 0, rings = 0;
            foreach (BodyPartRecord part in body.AllParts)
            {
                string n = part.def.defName;
                if (Has(n, "Tread") || Has(n, "Caterpillar") || Has(n, "TrackLeft") || Has(n, "TrackRight")) { treads++; continue; }
                if (Has(n, "Wheel")) { wheels++; continue; }
                if (Has(n, "SnakeBody") || Has(n, "SnailFoot") || Has(n, "Slug")) bellies++;
                if (n.EndsWith("BodyFirstRing", StringComparison.Ordinal)) rings++;
                if (part.def.tags == null) continue;
                if (part.def.tags.Contains(BodyPartTagDefOf.MovingLimbCore)) legs++;
                if (part.def.tags.Contains(BodyPartTagDefOf.MovingLimbCore) || part.def.tags.Contains(BodyPartTagDefOf.MovingLimbSegment)
                    || part.def.tags.Contains(BodyPartTagDefOf.MovingLimbDigit)) movers++;
            }
            bool made = rp.IsMechanoid || !rp.IsFlesh;
            if (treads > 0) s.kind = RM_GaitKind.Treads;
            else if (wheels > 0) { s.kind = RM_GaitKind.Wheels; s.count = Mathf.Clamp(wheels, 1, 3); }
            else if (rings > 0) s.kind = RM_GaitKind.ManyLegs;
            else if (bellies > 0) s.kind = RM_GaitKind.Slide;
            else if (movers == 0) s.kind = made ? RM_GaitKind.Hover : RM_GaitKind.Slide;
            else if (legs >= 3 && (made || rp.Insect)) { s.kind = RM_GaitKind.Pits; s.count = legs; }
            else if (made && legs > 0) s.kind = RM_GaitKind.Plates;
            return s;
        }

        private static bool Has(string name, string part) { return name.IndexOf(part, StringComparison.OrdinalIgnoreCase) >= 0; }

        private static bool InWater(Map map, IntVec3 cell)
        {
            if (map == null || !cell.InBounds(map)) return false;
            return cell.GetTerrain(map).IsWater || map.generatorDef?.GetModExtension<RM_UnderwaterMapExtension>() != null
                || map.Biome?.GetModExtension<RM_UnderwaterMapExtension>() != null;
        }

        // ── what the ground keeps of this step ───────────────────────────

        /// <summary>True when this pawn leaves a track of the roll grid here (or nothing at all: Hover) and not a footprint picture.
        /// A surface's own picture for the race, or for the unseen, comes first.</summary>
        public static bool Rolls(Pawn pawn, RM_TrackSurfaceExtension surface, out RM_GaitSpec spec)
        {
            spec = default(RM_GaitSpec);
            if (!RM_CreatureBehaviorsSettings.rollTracksEnabled) return false;
            if (surface != null)
            {
                if (surface.OverrideFor(pawn.def) != null) return false;
                if (!surface.invisibleTexPath.NullOrEmpty() && pawn.IsPsychologicallyInvisible()) return false;
            }
            if (!pawn.Crawling && !pawn.Downed && !pawn.Dead)
            {
                RM_GaitExtension gait = ExplicitGait(pawn.def);
                if ((gait == null || gait.leaves == RM_GaitKind.Auto)
                    && pawn.def.GetModExtension<RM_FloatExtension>() is RM_FloatExtension fl
                    && fl.medium == RM_FloatMedium.Water && InWater(pawn.Map, pawn.Position))
                {
                    spec = new RM_GaitSpec { kind = RM_GaitKind.Hover };
                    return true;
                }
            }
            spec = pawn.Crawling && (surface == null || RM_TrackLay.KindOf(surface.dragTexPath) == RM_TrackKind.Drag) ? Dragged : Of(pawn.def);
            return spec.kind != RM_GaitKind.Prints;
        }

        /// <summary>For the check suite (static_call; arg: a race's defName, or empty for every mechanoid and droid race).</summary>
        public static string Report(string defName)
        {
            defName = (defName ?? "").Trim();
            var sb = new System.Text.StringBuilder();
            foreach (ThingDef d in DefDatabase<ThingDef>.AllDefsListForReading)
            {
                if (d.race == null || d.IsCorpse || (defName.Length > 0 ? d.defName != defName : !(d.race.IsMechanoid || !d.race.IsFlesh))) continue;
                RM_GaitSpec s = Of(d);
                sb.Append(d.defName).Append(' ').Append(s.kind).Append(' ').Append(s.Key)
                    .Append(d.HasModExtension<RM_GaitExtension>() ? " own" : " by body").Append('\n');
            }
            return sb.ToString();
        }
    }
}
