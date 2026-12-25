using System.Collections.Generic;
using System.Linq;
using RimWorld;
using Verse;

namespace RimMandrake.Stillsand
{
    // Bar 1: the island is the one piece of stone and it stands clear. The Wreckage field step knows nothing of the
    // island, so a wreck can land against or on it. This late step moves any Stillsand wreck that stands within
    // `clearance` cells of rock (or of anything that is not open sand) out onto open sand.
    public class RM_GenStep_WreckTidy : GenStep
    {
        public int clearance = 6;
        public int edgeMargin = 8;
        public float startSpotClearance = 18f;
        public int attempts = 400;

        public override int SeedPart => 550913277;

        public static int lastMoved;
        public static float lastNear;
        public float nearWreck = 55f;

        private static bool OpenSand(Map map, IntVec3 c)
        {
            if (!c.InBounds(map)) return false;
            TerrainDef t = map.terrainGrid.TerrainAt(c);
            if (t == null || (t.defName != "Sand" && t.defName != "RM_DeepSand")) return false;
            if (c.Roofed(map)) return false;
            return true;
        }

        private bool ClearAround(Map map, IntVec3 c, Thing self)
        {
            foreach (IntVec3 n in GenRadial.RadialCellsAround(c, clearance, true))
            {
                if (!OpenSand(map, n)) return false;
                Building b = n.GetEdifice(map);
                if (b != null && b != self) return false;
            }
            return true;
        }

        public override void Generate(Map map, GenStepParams parms)
        {
            lastMoved = 0;
            if (map == null || map.IsPocketMap) return;
            List<Thing> wrecks = map.listerThings.AllThings
                .Where(t => t.def.defName.StartsWith("RM_StillsandWreck") && t.Spawned).ToList();
            IntVec3 start = RM_MapGenUtil.StartOr(map, IntVec3.Invalid);
            foreach (Thing w in wrecks)
            {
                if (ClearAround(map, w.Position, w) && !RM_MapGenUtil.Reserved(w.OccupiedRect())) continue;
                Rot4 rot = w.Rotation;
                for (int i = 0; i < attempts; i++)
                {
                    IntVec3 c = new IntVec3(Rand.Range(edgeMargin, map.Size.x - edgeMargin), 0,
                        Rand.Range(edgeMargin, map.Size.z - edgeMargin));
                    if (start.IsValid && c.DistanceTo(start) < startSpotClearance) continue;
                    if (!ClearAround(map, c, w)) continue;
                    if (RM_MapGenUtil.Reserved(GenAdj.OccupiedRect(c, rot, w.def.size))) continue;
                    if (GenAdj.OccupiedRect(c, rot, w.def.size).Cells.Any(x => x.GetThingList(map).Any(t => t.def.category == ThingCategory.Building || t.def.category == ThingCategory.Pawn))) continue;
                    w.DeSpawn();
                    GenSpawn.Spawn(w, c, map, rot);
                    lastMoved++;
                    break;
                }
            }
            // The first salvage is in reach: if no wreck stands within `nearWreck` cells of the landing, the nearest one is
            // moved to firm sand between `startSpotClearance + 6` and `nearWreck` cells from it (FirstLanding, 2026-12-19:
            // "the paying wrecks are 110 cells off across the deep sand").
            lastNear = -1f;
            if (!start.IsValid || wrecks.Count == 0) return;
            Thing nearest = wrecks.Where(w => w.Spawned).OrderBy(w => w.Position.DistanceTo(start)).FirstOrDefault();
            if (nearest == null) return;
            lastNear = nearest.Position.DistanceTo(start);
            if (lastNear <= nearWreck) return;
            for (int i = 0; i < attempts; i++)
            {
                float d = Rand.Range(startSpotClearance + 6f, nearWreck);
                IntVec3 c = (start.ToVector3Shifted() + UnityEngine.Quaternion.AngleAxis(Rand.Range(0f, 360f), UnityEngine.Vector3.up) * new UnityEngine.Vector3(d, 0f, 0f)).ToIntVec3();
                if (!c.InBounds(map) || c.DistanceToEdge(map) < edgeMargin) continue;
                CellRect r = GenAdj.OccupiedRect(c, nearest.Rotation, nearest.def.size);
                if (!ClearAround(map, c, nearest) || RM_MapGenUtil.Reserved(r)) continue;
                if (r.Cells.Any(x => map.terrainGrid.TerrainAt(x).defName != "Sand" || x.GetThingList(map).Any(t => t.def.category == ThingCategory.Building || t.def.category == ThingCategory.Pawn))) continue;
                Rot4 rot = nearest.Rotation;
                nearest.DeSpawn();
                GenSpawn.Spawn(nearest, c, map, rot);
                lastMoved++;
                lastNear = c.DistanceTo(start);
                break;
            }
        }
    }
}
