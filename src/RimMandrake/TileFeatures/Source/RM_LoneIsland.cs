using System;
using System.Collections.Generic;
using System.Linq;
using System.Reflection;
using System.Reflection.Emit;
using HarmonyLib;
using RimWorld;
using RimWorld.Planet;
using UnityEngine;
using Verse;
using Verse.Noise;

namespace RimMandrake.TileFeatures
{
    /// <summary>RM_LoneIsland: land in the middle of the map and the sea on every side. Vanilla's island worker also lays the mainland along
    /// one side, so no map of it is an island. The water, the shallows and the beach come from the coast worker, and so from the sea that
    /// the tile lies in. The land holds the ship and, beside it, the marked place of the tile (RM_LandformGeometry.PlanIsland).</summary>
    public class RM_TileMutatorWorker_LoneIsland : TileMutatorWorker_Coast
    {
        private const double ShapeFrequency = 0.015, RaggedFrequency = 0.045;
        private const float ShapeStrength = 35f, MacroFrequency = 0.006f, MacroStrength = 30f;

        private const int TrunkReach = 8;

        private RM_IslandPlan plan;
        private ModuleBase distance, ragged;
        private bool harbor;

        public RM_TileMutatorWorker_LoneIsland(TileMutatorDef def) : base(def)
        {
        }

        /// <summary>The plan of a map whose tile is a lone island; false for every other map, and with the landforms switched off (the def
        /// then has another worker). The side of the marked place follows from the tile, so the same tile gives the same map.</summary>
        public static bool TryPlan(Map map, out RM_IslandPlan plan)
        {
            plan = default;
            if (map == null || map.IsPocketMap || map.TileInfo?.Mutators == null) return false;
            foreach (TileMutatorDef m in map.TileInfo.Mutators)
                if (m.Worker is RM_TileMutatorWorker_LoneIsland)
                {
                    plan = RM_LandformGeometry.PlanIsland(map.Size.x, map.Size.z, Gen.HashCombineInt(map.Tile.tileId, 7919));
                    return true;
                }
            return false;
        }

        public override void Init(Map map)
        {
            GetCoastAngle(map.Tile); // the sea a map lies in is asked for with the angle; Sea Shores reads the planet again on it
            TryPlan(map, out plan);
            int seed = map.Tile.tileId;
            distance = new Translate(-map.Size.x / 2f, 0.0, -map.Size.z / 2f, new DistFromPoint(1f));
            distance = MapNoiseUtility.AddDisplacementNoise(distance, MacroFrequency, MacroStrength, 2, seed);
            distance = MapNoiseUtility.AddDisplacementNoise(distance, (float)ShapeFrequency, ShapeStrength, 4, seed);
            ragged = new ScaleBias(0.5, 0.5, new Perlin(RaggedFrequency, 2.0, 0.5, 3, seed + 2, QualityMode.Medium));
            harbor = map.TileInfo.Mutators.Any(m => m.Worker is TileMutatorWorker_Harbor);
            coastNoise = distance; // CoastTerrainAt lays nothing while this is null
        }

        protected override float GetNoiseValue(IntVec3 cell)
        {
            float w = (float)ragged.GetValue(cell), value = RM_LandformGeometry.IslandValue(cell.x, cell.z, plan, (float)distance.GetValue(cell), w);
            return harbor ? Mathf.Min(value, RM_LandformGeometry.IslandHarborCap(cell.x, cell.z, plan, w)) : value;
        }

        public override void GeneratePostElevationFertility(Map map)
        {
            base.GeneratePostElevationFertility(map);
            bool clearPlace = NeedsClearGround(map);
            MapGenFloatGrid elevation = MapGenerator.Elevation;
            foreach (IntVec3 c in map.AllCells)
                elevation[c] = Mathf.Min(elevation[c], RM_LandformGeometry.IslandHeightCap(c.x, c.z, plan, clearPlace, (float)ragged.GetValue(c)));
        }

        /// <summary>Later steps know nothing of the ship: wreck fields, great trees and vents fall on its ground too. At the end the game's own
        /// clearing for a ship takes out what stops one, and with it (Huge Things) every great tree with its root there. The ring holds the
        /// roots whose trunk would reach in; only cells with a tree count there, so no wall of the marked place is touched.</summary>
        public static void ClearLanding(Map map)
        {
            if (!TryPlan(map, out RM_IslandPlan plan)) return;
            CellRect landing = RectOf(plan.landing);
            HashSet<IntVec3> cells = new HashSet<IntVec3>(landing.Cells);
            foreach (IntVec3 c in landing.ExpandedBy(TrunkReach).ClipInsideMap(map))
                if (c.GetPlant(map)?.def.plant.IsTree == true) cells.Add(c);
            GravshipPlacementUtility.ClearArea(map, IntVec3.Zero, cells, GravshipPlacementUtility.ClearMode.BlockingBuildingsOnly);
            FirmGround(map, landing);
        }

        /// <summary>What the game's clearing leaves, and a ship cannot stand on: a vent that nothing destroys, and deep sand or mud. The soft
        /// cells take the ground that most of the landing has.</summary>
        private static void FirmGround(Map map, CellRect landing)
        {
            Dictionary<TerrainDef, int> firm = new Dictionary<TerrainDef, int>();
            List<IntVec3> soft = new List<IntVec3>();
            HashSet<Thing> stuck = new HashSet<Thing>();
            foreach (IntVec3 c in landing)
            {
                foreach (Thing t in c.GetThingList(map))
                    if (t.def.building != null && !t.def.building.canLandGravshipOn) stuck.Add(t);
                TerrainDef ground = c.GetTerrain(map);
                if (!GenConstruct.CanBuildOnTerrain(TerrainDefOf.Substructure, c, map, Rot4.North)) soft.Add(c);
                else if (ground.natural) firm[ground] = firm.TryGetValue(ground, out int n) ? n + 1 : 1;
            }
            bool was = Thing.allowDestroyNonDestroyable;
            Thing.allowDestroyNonDestroyable = true;
            try
            {
                foreach (Thing t in stuck) t.Destroy(DestroyMode.Vanish);
            }
            finally
            {
                Thing.allowDestroyNonDestroyable = was;
            }
            if (firm.Count == 0) return;
            TerrainDef most = firm.MaxBy(kv => kv.Value).Key;
            foreach (IntVec3 c in soft) map.terrainGrid.SetTerrain(c, most);
        }

        /// <summary>Does another mark of the tile build a structure, or fill a lake? Then the hills leave the ground of the marked place too.
        /// A rich lode needs its rock.</summary>
        private static bool NeedsClearGround(Map map)
        {
            foreach (TileMutatorDef m in map.TileInfo.Mutators)
            {
                Type worker = m.Worker?.GetType();
                if (worker == null || worker == typeof(RM_TileMutatorWorker_LoneIsland)) continue;
                if (m.Worker is TileMutatorWorker_Lake) return true;
                MethodInfo builds = worker.GetMethod(nameof(TileMutatorWorker.GenerateCriticalStructures), new[] { typeof(Map) });
                if (builds != null && builds.DeclaringType != typeof(TileMutatorWorker)) return true;
            }
            return false;
        }

        public static CellRect RectOf(RM_Box b) => new CellRect(b.x, b.z, b.w, b.h);

        // Vanilla keeps Harbor's search near the middle of the map; on an island the middle is the ship's.
        public static IntVec3 HarborCenter(Map map)
        {
            return TryPlan(map, out RM_IslandPlan p) ? new IntVec3(p.anchorX, 0, p.anchorZ) : map.Center;
        }
    }

    /// <summary>The noise of a lake moved so that its water lies on the ground of the marked place, and held off the ship's ground.</summary>
    public class RM_NoiseOnPlace : ModuleBase
    {
        private readonly ModuleBase inner;
        private readonly RM_IslandPlan plan;
        private readonly double dx, dz;

        public RM_NoiseOnPlace(ModuleBase inner, RM_IslandPlan plan, double dx, double dz) : base(0)
        {
            this.inner = inner;
            this.plan = plan;
            this.dx = dx;
            this.dz = dz;
        }

        public override double GetValue(double x, double y, double z)
        {
            return Math.Min(inner.GetValue(x + dx, y, z + dz), RM_LandformGeometry.IslandPoolCap((int)x, (int)z, plan));
        }
    }

    // A mark that builds a large structure (old harbor, garrison, fuel works) looks for flat ground nearest to the middle of the map, which
    // on an island is the ground of the ship. While those structures are laid, every cell outside of the ground of the marked place
    // reads as rock, so they find that ground and no other.
    [HarmonyPatch(typeof(GenStep_MutatorCriticalStructures), nameof(GenStep_MutatorCriticalStructures.Generate))]
    [RimMandrake.Shared.PatchFeature("Lone island: large structures beside the ship's ground", typeof(RM_TileFeaturesSettings), "landformsEnabled")]
    public static class Patch_GenStep_MutatorCriticalStructures_Generate
    {
        public static void Prefix(Map map, out float[] __state)
        {
            __state = null;
            if (!RM_TileMutatorWorker_LoneIsland.TryPlan(map, out RM_IslandPlan plan)) return;
            MapGenFloatGrid elevation = MapGenerator.Elevation;
            __state = new float[map.cellIndices.NumGridCells];
            foreach (IntVec3 c in map.AllCells)
            {
                __state[map.cellIndices.CellToIndex(c)] = elevation[c];
                if (!plan.place.Contains(c.x, c.z)) elevation[c] = 1f;
            }
        }

        public static void Finalizer(Map map, float[] __state)
        {
            if (__state == null) return;
            MapGenFloatGrid elevation = MapGenerator.Elevation;
            foreach (IntVec3 c in map.AllCells) elevation[c] = __state[map.cellIndices.CellToIndex(c)];
        }
    }

    // From here on the ship's ground is taken: vault hatch, uplink, ruins and wrecks ask for ground outside of the used rects. Not
    // earlier, because the game reserves the ground of an arriving ship just before this step and keeps off the used rects too.
    [HarmonyPatch(typeof(GenStep_MutatorNonCriticalStructures), nameof(GenStep_MutatorNonCriticalStructures.Generate))]
    [RimMandrake.Shared.PatchFeature("Lone island: the ship's ground stays free", typeof(RM_TileFeaturesSettings), "landformsEnabled")]
    public static class Patch_GenStep_MutatorNonCriticalStructures_Generate
    {
        public static void Prefix(Map map)
        {
            if (RM_TileMutatorWorker_LoneIsland.TryPlan(map, out RM_IslandPlan plan))
                MapGenerator.GetOrGenerateVar<List<CellRect>>("UsedRects").Add(RM_TileMutatorWorker_LoneIsland.RectOf(plan.landing));
        }
    }

    // The game takes land that no road from the edge of the map reaches for a closed pocket. No land of an island touches the edge, so the
    // game finds no place to start and no place for an animal, logs that, and takes any cell: animals then stand in the deep sea.
    [HarmonyPatch(typeof(GenStep_FindPlayerStartSpot), nameof(GenStep_FindPlayerStartSpot.Generate))]
    [RimMandrake.Shared.PatchFeature("Lone island: people start on the ship's ground", typeof(RM_TileFeaturesSettings), "landformsEnabled")]
    public static class Patch_GenStep_FindPlayerStartSpot_Generate
    {
        public static void Prefix(Map map)
        {
            if (map.wasSpawnedViaGravShipLanding || MapGenerator.PlayerStartSpotValid || !RM_TileMutatorWorker_LoneIsland.TryPlan(map, out RM_IslandPlan plan)) return;
            CellRect landing = RM_TileMutatorWorker_LoneIsland.RectOf(plan.landing);
            List<IntVec3> free = landing.Cells.Where(c => c.Standable(map) && !c.Roofed(map) && c.GetAffordances(map).Contains(TerrainAffordanceDefOf.Heavy)).ToList();
            if (free.Count > 0) MapGenerator.PlayerStartSpot = free.MinBy(c => c.DistanceToSquared(landing.CenterCell));
        }
    }

    [HarmonyPatch(typeof(RCellFinder), nameof(RCellFinder.RandomAnimalSpawnCell_MapGen))]
    [RimMandrake.Shared.PatchFeature("Lone island: animals stand on the land", typeof(RM_TileFeaturesSettings), "landformsEnabled")]
    public static class Patch_RCellFinder_RandomAnimalSpawnCell_MapGen
    {
        public static bool Prefix(Map map, ref IntVec3 __result)
        {
            if (!RM_TileMutatorWorker_LoneIsland.TryPlan(map, out _)) return true;
            if (!CellFinderLoose.TryGetRandomCellWith(c => OpenLand(c, map), map, 1000, out IntVec3 cell)) return true;
            __result = cell;
            return false;
        }

        private static bool OpenLand(IntVec3 c, Map map)
        {
            if (!c.Standable(map)) return false;
            TerrainDef ground = c.GetTerrain(map);
            return !ground.IsWater && !ground.avoidWander && !ground.dangerous && c.GetRoom(map)?.PsychologicallyOutdoors == true;
        }
    }

    // The ship's ground is cleared when the map is done: a biome lays its vents and gardens after the last step of the generator.
    [HarmonyPatch(typeof(MapComponentUtility), nameof(MapComponentUtility.MapGenerated))]
    [RimMandrake.Shared.PatchFeature("Lone island: nothing on the ship's ground stops a ship", typeof(RM_TileFeaturesSettings), "landformsEnabled")]
    public static class Patch_MapComponentUtility_MapGenerated
    {
        public static void Postfix(Map map) => RM_TileMutatorWorker_LoneIsland.ClearLanding(map);
    }

    // The harbor looks for its house nearest to the middle of the map and runs its dock towards the middle. On an island both ask from
    // the water beyond the marked place instead, so the house stands at the shore and the dock runs out to sea.
    [HarmonyPatch(typeof(TileMutatorWorker_Harbor), nameof(TileMutatorWorker_Harbor.GenerateCriticalStructures))]
    [RimMandrake.Shared.PatchFeature("Lone island: the harbor runs out to sea", typeof(RM_TileFeaturesSettings), "landformsEnabled")]
    public static class Patch_Harbor_GenerateCriticalStructures_Center
    {
        public static IEnumerable<CodeInstruction> Transpiler(IEnumerable<CodeInstruction> instructions)
        {
            MethodInfo center = AccessTools.PropertyGetter(typeof(Map), nameof(Map.Center));
            MethodInfo ours = AccessTools.Method(typeof(RM_TileMutatorWorker_LoneIsland), nameof(RM_TileMutatorWorker_LoneIsland.HarborCenter));
            int n = 0;
            foreach (CodeInstruction i in instructions)
            {
                if (i.Calls(center))
                {
                    i.opcode = OpCodes.Call;
                    i.operand = ours;
                    n++;
                }
                yield return i;
            }
            if (n == 0) Log.Warning("[RM TileFeatures] the harbor asks for the middle of the map no more (game update?): on a lone island it will look for the ship's ground.");
        }
    }

    // The pool of an oasis lies in the middle of the map, moved by its noise. On an island it moves to the ground of the marked place.
    [HarmonyPatch(typeof(TileMutatorWorker_Lake), nameof(TileMutatorWorker_Lake.Init))]
    [RimMandrake.Shared.PatchFeature("Lone island: the pool beside the ship's ground", typeof(RM_TileFeaturesSettings), "landformsEnabled")]
    public static class Patch_Lake_Init
    {
        public static void Postfix(Map map, ref ModuleBase ___lakeNoise)
        {
            if (___lakeNoise == null || !RM_TileMutatorWorker_LoneIsland.TryPlan(map, out RM_IslandPlan plan)) return;
            double sum = 0, sx = 0, sz = 0;
            foreach (IntVec3 c in map.AllCells)
            {
                double over = ___lakeNoise.GetValue(c.x, 0.0, c.z) - TileMutatorWorker_Lake.WaterThreshold;
                if (over <= 0) continue;
                sum += over;
                sx += over * c.x;
                sz += over * c.z;
            }
            if (sum <= 0) return;
            map.waterInfo.lakeCenter = new IntVec3(plan.place.CenterX, 0, plan.place.CenterZ);
            ___lakeNoise = new RM_NoiseOnPlace(___lakeNoise, plan, sx / sum - plan.place.CenterX, sz / sum - plan.place.CenterZ);
        }
    }
}
