using System.Collections.Generic;
using System.Linq;
using RimWorld;
using Verse;

namespace RimMandrake.Stillsand
{
    // Bar 12 (the first minutes): "the glass nubs (some of which turn to follow)". The biome's wild roster alone
    // leaves a landing with one nub in 60,000 cells, so the map is given one sure field of light-pipe nubs within
    // sight of the landing, with piinnok sitting among them (they look like nubs until they turn).
    // review_002 SR-5: a piinnok lives only in deep sand and walks back to it when idle, and the landing's firm ground
    // has none; so the field lays its own ragged patch of deep sand (radius + 1.5 to 3) and the firm camp spares it.
    // The patch touches no other deep sand inside the firm ground, so no swimmer can reach it.
    public class RM_GenStep_NubField : GenStep
    {
        public ThingDef nub;
        public PawnKindDef watcher;
        public IntRange nubs = new IntRange(8, 12);
        public IntRange watchers = new IntRange(2, 3);
        public FloatRange distanceFromStart = new FloatRange(13f, 20f);
        public float radius = 5.5f;
        public int attempts = 200;

        public override int SeedPart => 913355207;

        public static IntVec3 lastCentre = IntVec3.Invalid;
        public static int lastNubs, lastWatchers;

        private static bool Sand(Map map, IntVec3 c)
        {
            if (!c.InBounds(map) || c.Roofed(map) || c.GetEdifice(map) != null) return false;
            string t = map.terrainGrid.TerrainAt(c)?.defName;
            return (t == "Sand" || t == "RM_DeepSand") && c.GetPlant(map) == null && c.Standable(map);
        }

        public override void Generate(Map map, GenStepParams parms)
        {
            lastCentre = IntVec3.Invalid; lastNubs = 0; lastWatchers = 0;
            if (!RM_StillsandScope.LandingScene || map == null || map.IsPocketMap || nub == null) return;
            IntVec3 start = RM_MapGenUtil.StartOr(map, map.Center);
            if (!start.InBounds(map)) start = map.Center;
            IntVec3 centre = IntVec3.Invalid;
            // review_003 L6: when the ground near the landing is too broken for a whole field, look a little further, then take a
            // rougher patch; only a landing with no sand round it goes without.
            for (int i = 0; i < attempts * 3; i++)
            {
                float ang = Rand.Range(0f, 360f);
                float further = i < attempts ? 0f : 8f, need = i < attempts * 2 ? 0.9f : 0.7f;
                IntVec3 c = (start.ToVector3Shifted() + UnityEngine.Quaternion.AngleAxis(ang, UnityEngine.Vector3.up)
                    * UnityEngine.Vector3.forward * (distanceFromStart.RandomInRange + further * Rand.Value)).ToIntVec3();
                if (!c.InBounds(map) || c.DistanceToEdge(map) < 10) continue;
                if (RM_MapGenUtil.Reserved(CellRect.CenteredOn(c, UnityEngine.Mathf.CeilToInt(radius)))) continue;
                if (GenRadial.RadialCellsAround(c, radius, true).Count(x => Sand(map, x)) < GenRadial.NumCellsInRadius(radius) * need) continue;
                centre = c; break;
            }
            if (!centre.IsValid) { Log.Message("[Stillsand] no room for the nub field near the landing."); return; }
            lastCentre = centre;
            TerrainDef deep = DefDatabase<TerrainDef>.GetNamedSilentFail("RM_DeepSand");
            if (deep != null && watcher != null)
            {
                float outer = radius + 3f;
                foreach (IntVec3 x in GenRadial.RadialCellsAround(centre, outer, true))
                {
                    if (!x.InBounds(map) || map.terrainGrid.TerrainAt(x)?.defName != "Sand") continue;
                    if (RM_MapGenUtil.Reserved(CellRect.SingleCell(x))) continue;
                    // a ragged shoal, not a disc: the edge swings between radius - 0.5 and radius + 3
                    float edge = radius - 0.5f + 3.5f * UnityEngine.Mathf.PerlinNoise(x.x * 0.23f + centre.x * 1.7f, x.z * 0.23f + centre.z * 1.3f);
                    if (x.DistanceTo(centre) <= edge) map.terrainGrid.SetTerrain(x, deep);
                }
                RM_MapComponent_FirmCamp camp = RM_MapComponent_FirmCamp.For(map);
                if (camp != null) { camp.nubCentre = centre; camp.nubRadius = outer; }
            }
            List<IntVec3> cells = GenRadial.RadialCellsAround(centre, radius, true).Where(x => Sand(map, x)).InRandomOrder().ToList();
            int wantNubs = nubs.RandomInRange, wantWatchers = watcher == null ? 0 : watchers.RandomInRange;
            List<IntVec3> used = new List<IntVec3>();
            foreach (IntVec3 c in cells)
            {
                if (used.Any(u => u.AdjacentTo8WayOrInside(c))) continue;
                if (lastNubs < wantNubs)
                {
                    Plant p = (Plant)ThingMaker.MakeThing(nub);
                    p.Growth = Rand.Range(0.85f, 1f);
                    GenSpawn.Spawn(p, c, map);
                    lastNubs++; used.Add(c);
                }
                else if (lastWatchers < wantWatchers)
                {
                    Pawn w = PawnGenerator.GeneratePawn(watcher, null);
                    GenSpawn.Spawn(w, c, map);
                    lastWatchers++; used.Add(c);
                }
                else break;
            }
        }
    }
}
