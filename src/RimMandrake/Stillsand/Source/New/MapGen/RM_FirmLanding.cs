using System;
using System.Collections.Generic;
using RimWorld;
using Verse;

namespace RimMandrake.Stillsand
{
    // Bar 18 and the first minutes, W1 (owner: "the landing site has firm ground for a camp"): the landing is on firm
    // sand. Deep sand is slow going and swimmers' ground; a crew must not come down in it. Every deep-sand cell in a
    // round, ragged-edged patch (RM_FirmShape: 39 to 57 cells out from the landing spot, never a ruled line; review_002
    // SR-6) and within `shipMargin` of any rect the generator reserved for the landing ship, becomes plain sand. The
    // nub field's own small patch of deep sand (RM_GenStep_NubField, SR-5) is laid afterwards and is left alone. On a gravship landing the game's own GenStep_ReserveGravshipArea
    // (order 600) has already put MapGenerator.PlayerStartSpot where the landing marker will stand (GenStep_GravshipMarker,
    // order 1700), so this step (1240) firms the ground the ship comes down on. Runs before the wrecks are tidied and
    // before the track is laid. RM_MapComponent_FirmCamp does the same at run time round every grav engine, for a ship
    // the player moved off the marked spot.
    public class RM_GenStep_FirmLanding : GenStep
    {
        public int halfSize = RM_FirmShape.Radius;
        public int shipMargin = 14;

        public override int SeedPart => 771203519;

        public static int lastFirmed;
        public static IntVec3 lastStart = IntVec3.Invalid;

        public override void Generate(Map map, GenStepParams parms)
        {
            lastFirmed = 0;
            lastStart = IntVec3.Invalid;
            if (map == null || map.IsPocketMap || !RM_StillsandScope.Master) return;
            TerrainDef deep = DefDatabase<TerrainDef>.GetNamedSilentFail("RM_DeepSand");
            if (deep == null) return;
            IntVec3 start = RM_MapGenUtil.StartOr(map, map.Center);
            lastStart = start;
            RM_MapComponent_FirmCamp camp = map.GetComponent<RM_MapComponent_FirmCamp>();
            if (camp != null) camp.genStart = start;
            List<CellRect> used = MapGenerator.UsedRects;
            foreach (IntVec3 c in map.AllCells)
            {
                if (map.terrainGrid.TerrainAt(c) != deep) continue;
                bool near = RM_FirmShape.Inside(start, c, halfSize);
                if (!near && used != null)
                {
                    for (int i = 0; i < used.Count && !near; i++)
                    {
                        // only a rect that holds the landing: the island's own rect is not a landing
                        if (used[i].ExpandedBy(shipMargin).Contains(c) && used[i].ExpandedBy(2).Contains(start)) near = true;
                    }
                }
                if (!near) continue;
                map.terrainGrid.SetTerrain(c, TerrainDefOf.Sand);
                lastFirmed++;
            }
        }
    }

    /// <summary>The firm ground's outline: a circle whose radius wavers with the bearing (three slow lobes, 70 % to 102 %
    /// of `radius`) and is roughened cell by cell (+-1.5), so its edge against the pale deep sand reads as a natural
    /// shore from any zoom. A pure function of the centre: generation and the run-time camp draw the same shape.</summary>
    public static class RM_FirmShape
    {
        public const int Radius = 56;

        public static float EdgeAt(IntVec3 centre, float angleRad, float radius)
        {
            uint h = (uint)(centre.x * 73856093) ^ (uint)(centre.z * 19349663);
            float p1 = (h & 1023) * 0.00614f, p2 = ((h >> 10) & 1023) * 0.00614f, p3 = ((h >> 20) & 1023) * 0.00614f;
            return radius * (0.86f + 0.08f * (float)Math.Sin(3 * angleRad + p1) + 0.05f * (float)Math.Sin(7 * angleRad + p2)
                             + 0.03f * (float)Math.Sin(13 * angleRad + p3));
        }

        public static bool Inside(IntVec3 centre, IntVec3 c, float radius)
        {
            int dx = c.x - centre.x, dz = c.z - centre.z;
            float d2 = dx * dx + dz * dz;
            float min = radius * 0.69f - 2f;
            if (d2 <= min * min) return true;
            if (d2 > (radius * 1.03f + 2f) * (radius * 1.03f + 2f)) return false;
            float jitter = ((Gen.HashCombineInt(c.x, c.z) & 0xFF) / 255f - 0.5f) * 3f;
            return (float)Math.Sqrt(d2) + jitter <= EdgeAt(centre, (float)Math.Atan2(dz, dx), radius);
        }
    }

    /// <summary>W1 at run time: on a Stillsand map, at load and then every 2500 ticks, each player grav engine (Odyssey) at a
    /// position not yet seen gets the deep sand of the same ragged round patch (RM_FirmShape) turned to plain sand, once; the nub field's patch is spared. Cells under a
    /// gravship foundation (substructure) or temporary terrain are left as they are; deep sand under a laid floor is
    /// made sand beneath it. The anchors are saved.</summary>
    public class RM_MapComponent_FirmCamp : MapComponent
    {
        public const int HalfSize = RM_FirmShape.Radius;
        public IntVec3 genStart = IntVec3.Invalid;
        /// <summary>SR-5: the nub field keeps its deep sand (the piinnok live in it); set by RM_GenStep_NubField.</summary>
        public IntVec3 nubCentre = IntVec3.Invalid;
        public float nubRadius;
        public List<IntVec3> anchors = new List<IntVec3>();
        public int lastFirmed;
        public string lastAnchor = "";

        public RM_MapComponent_FirmCamp(Map map) : base(map) { }

        public static RM_MapComponent_FirmCamp For(Map map) => map?.GetComponent<RM_MapComponent_FirmCamp>();

        public override void FinalizeInit()
        {
            base.FinalizeInit();
            Check();
        }

        public override void MapComponentTick()
        {
            if ((Find.TickManager.TicksGame + map.uniqueID * 37) % 2500 == 0) Check();
        }

        public int Check()
        {
            if (!ModsConfig.OdysseyActive || !RM_StillsandScope.Master || !RM_StillsandScope.IsStillsand(map)) return 0;
            int n = 0;
            List<Building> bs = map.listerBuildings.allBuildingsColonist;
            for (int i = 0; i < bs.Count; i++)
            {
                if (!(bs[i] is Building_GravEngine eng) || !eng.Spawned) continue;
                IntVec3 p = eng.Position;
                bool seen = false;
                for (int k = 0; k < anchors.Count && !seen; k++) seen = (anchors[k] - p).LengthHorizontalSquared <= 9;
                if (seen) continue;
                anchors.Add(p);
                int f = FirmAround(map, p, HalfSize);
                lastFirmed = f;
                lastAnchor = p + " firmed=" + f + " t=" + Find.TickManager.TicksGame;
                n += f;
            }
            return n;
        }

        public static int FirmAround(Map map, IntVec3 centre, int half)
        {
            TerrainDef deep = DefDatabase<TerrainDef>.GetNamedSilentFail("RM_DeepSand");
            if (deep == null) return 0;
            TerrainGrid g = map.terrainGrid;
            RM_MapComponent_FirmCamp camp = For(map);
            int n = 0;
            foreach (IntVec3 c in CellRect.CenteredOn(centre, half + 4).ClipInsideMap(map))
            {
                if (!RM_FirmShape.Inside(centre, c, half)) continue;
                // the nub field's patch stays deep, unless the ship itself stands on it
                if (camp != null && camp.nubCentre.IsValid && c.DistanceTo(camp.nubCentre) <= camp.nubRadius + 2f
                    && c.DistanceTo(centre) > 12f) continue;
                if (g.FoundationAt(c) != null || g.TempTerrainAt(c) != null) continue;
                if (g.UnderTerrainAt(c) == deep) { g.SetUnderTerrain(c, TerrainDefOf.Sand); n++; continue; }
                if (g.TopTerrainAt(c) == deep) { g.SetTerrain(c, TerrainDefOf.Sand); n++; }
            }
            return n;
        }

        /// <summary>Deep-sand cells left within `half` cells of a cell (38 is inside the ragged edge everywhere) (0 = firm camp ground), the nub field's patch not counted.</summary>
        public static int DeepIn(Map map, IntVec3 centre, int half)
        {
            TerrainDef deep = DefDatabase<TerrainDef>.GetNamedSilentFail("RM_DeepSand");
            if (deep == null || !centre.IsValid) return -1;
            int n = 0;
            RM_MapComponent_FirmCamp camp = For(map);
            foreach (IntVec3 c in CellRect.CenteredOn(centre, half).ClipInsideMap(map))
                if (map.terrainGrid.TerrainAt(c) == deep && c.DistanceTo(centre) <= half
                    && !(camp != null && camp.nubCentre.IsValid && c.DistanceTo(camp.nubCentre) <= camp.nubRadius + 2f)) n++;
            return n;
        }

        public override void ExposeData()
        {
            base.ExposeData();
            Scribe_Values.Look(ref genStart, "genStart", IntVec3.Invalid);
            Scribe_Collections.Look(ref anchors, "anchors", LookMode.Value);
            Scribe_Values.Look(ref nubCentre, "nubCentre", IntVec3.Invalid);
            Scribe_Values.Look(ref nubRadius, "nubRadius");
            if (Scribe.mode == LoadSaveMode.PostLoadInit && anchors == null) anchors = new List<IntVec3>();
        }
    }
}
