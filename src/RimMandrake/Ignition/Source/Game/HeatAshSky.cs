// Heat (hot walls, source heat, Direct Sun read, shimmer), ash and the sky. Frames only in this first landing: each
// subsystem's behaviour lands with its bar (hot_wall, shimmer, ash, red_sun), test first.
using System;
using System.Collections.Generic;
using RimWorld;
using Verse;

namespace RimMandrake.Ignition
{
    /// <summary>A declared HeatSource (IgnitionLaw): cells, heat, and the tick it goes cold (-1 never).</summary>
    public sealed class DeclaredHeatSource
    {
        public string Id;
        public List<IntVec3> Cells = new List<IntVec3>();
        public float Heat;
        public int UntilTick = -1;
        public bool Surface;
    }

    public partial class RM_IgnitionMapComponent
    {
        public const int HeatStepTicks = 60;
        private readonly List<int> sourceHeatCells = new List<int>();
        private readonly Dictionary<int, float> wallHeat = new Dictionary<int, float>();
        private readonly Dictionary<int, float> wallHeld = new Dictionary<int, float>();
        private readonly List<int> wallFieldCells = new List<int>();
        private readonly Dictionary<string, DeclaredHeatSource> heatSources = new Dictionary<string, DeclaredHeatSource>();

        public void RegisterHeatSource(DeclaredHeatSource src) => heatSources[src.Id] = src;
        public void UnregisterHeatSource(string id) => heatSources.Remove(id);

        private void InitHeat()
        {
        }

        private void TickHeat(int t)
        {
            if (t % HeatStepTicks != 0) return;
            WriteSourceHeat(t);
            TickHotWalls(t);
            TickBreathing(t);
        }

        private void PutHeat(IntVec3 c, double h)
        {
            if (!c.InBounds(map) || h <= 0) return;
            int i = Idx(c);
            if (sourceHeat[i] <= 0f) sourceHeatCells.Add(i);
            sourceHeat[i] = Math.Max(sourceHeat[i], (float)h);
        }

        /// <summary>The heat Ignition reads at each hot cell: burning cells (the front's heat, a vanilla fire's size), lit
        /// hearths, powered heaters (stove, smelter) and declared HeatSources.</summary>
        private void WriteSourceHeat(int t)
        {
            for (int k = 0; k < sourceHeatCells.Count; k++) sourceHeat[sourceHeatCells[k]] = 0f;
            sourceHeatCells.Clear();
            if (fireEdge != null)
                foreach (KeyValuePair<Cell2, BurnRecord> kv in fireEdge.Fires)
                    PutHeat(IV(kv.Key), RM_EmberKernel.SourceHeat(kv.Value, gameMap.DrynessAt(kv.Key), t));
            List<Thing> fires = map.listerThings.ThingsOfDef(ThingDefOf.Fire);
            for (int k = 0; k < fires.Count; k++)
                if (fires[k].Spawned && ((Fire)fires[k]).parent == null) PutHeat(fires[k].Position, ((Fire)fires[k]).fireSize);
            List<Thing> heaters = map.listerThings.ThingsInGroup(ThingRequestGroup.BuildingArtificial);
            for (int k = 0; k < heaters.Count; k++)
            {
                Thing b = heaters[k];
                var push = b.def.GetCompProperties<CompProperties_HeatPusher>();
                if (push == null || push.heatPerSecond <= 0f) continue;
                bool flame = b.def.HasComp(typeof(CompFireOverlay));
                if (flame && !IsLitHearth(b)) continue;
                var power = b.TryGetComp<CompPowerTrader>();
                if (power != null && !power.PowerOn) continue;
                if (!flame && power == null) continue;   // an unpowered, flameless pusher (a body, a cooler) is not a hot source
                PutHeat(b.Position, 0.5 * Math.Min(2f, push.heatPerSecond / 21f));
            }
            foreach (DeclaredHeatSource src in heatSources.Values)
            {
                if (src.UntilTick >= 0 && t >= src.UntilTick) continue;
                foreach (IntVec3 c in src.Cells) PutHeat(c, src.Heat);
            }
        }

        public static bool IsHeatWall(Building b, out bool metal)
        {
            metal = false;
            if (b == null || b.def.building == null || b.def.passability != Traversability.Impassable || b.def.Fillage != FillCategory.Full)
                return false;
            if (b.def.building.isNaturalRock) return true;
            List<StuffCategoryDef> cats = b.Stuff?.stuffProps?.categories;
            if (cats == null) return false;
            metal = cats.Contains(StuffCategoryDefOf.Metallic);
            return metal || cats.Contains(StuffCategoryDefOf.Stony);
        }

        /// <summary>Hot walls (RM_HotWallRule): a stone or metal wall touching a hot cell carries heat to its far face over
        /// time; the far face radiates to the cells beside it and lights fuel that touches it after sustained heat.</summary>
        private void TickHotWalls(int t)
        {
            for (int k = 0; k < wallFieldCells.Count; k++) { wallFarHeat[wallFieldCells[k]] = 0f; wallHotCue[wallFieldCells[k]] = 0f; }
            wallFieldCells.Clear();
            if (!S.HotWallsEnabled) { wallHeat.Clear(); wallHeld.Clear(); return; }
            var near = new Dictionary<int, float>();
            for (int k = 0; k < sourceHeatCells.Count; k++)
            {
                IntVec3 c = CellOf(sourceHeatCells[k]);
                for (int d = 0; d < 4; d++)
                {
                    IntVec3 w = c + GenAdj.CardinalDirections[d];
                    if (!w.InBounds(map) || !IsHeatWall(w.GetEdifice(map), out _)) continue;
                    int wi = Idx(w);
                    near[wi] = Math.Max(near.TryGetValue(wi, out float v) ? v : 0f, sourceHeat[sourceHeatCells[k]]);
                }
            }
            var walls = new HashSet<int>(wallHeat.Keys);
            foreach (int wi in near.Keys) walls.Add(wi);
            double secs = HeatStepTicks / 60.0;
            foreach (int wi in walls)
            {
                IntVec3 w = CellOf(wi);
                if (!IsHeatWall(w.GetEdifice(map), out bool metal)) { wallHeat.Remove(wi); wallHeld.Remove(wi); continue; }
                float heat = (float)RM_HotWallRule.Step(wallHeat.TryGetValue(wi, out float h0) ? h0 : 0f,
                    near.TryGetValue(wi, out float n0) ? n0 : 0f, metal, secs);
                if (heat <= 0f) { wallHeat.Remove(wi); wallHeld.Remove(wi); continue; }
                wallHeat[wi] = heat;
                wallFarHeat[wi] = heat;
                wallHotCue[wi] = S.ShimmerEnabled ? heat / 100f : 0f;
                wallFieldCells.Add(wi);
                float held = heat >= RM_HotWallRule.IgniteHeat ? (wallHeld.TryGetValue(wi, out float hh) ? hh : 0f) + (float)secs : 0f;
                wallHeld[wi] = held;
                if (!RM_HotWallRule.Ignites(heat, held)) continue;
                for (int d = 0; d < 4; d++)
                {
                    IntVec3 f = w + GenAdj.CardinalDirections[d];
                    if (!f.InBounds(map) || sourceHeat[Idx(f)] > 0f || f.GetEdifice(map) != null || wallLitTick[Idx(f)] >= 0) continue;
                    if (!HasTouchingFuel(f)) continue;
                    if (FireUtility.TryStartFireIn(f, map, 0.3f, null)) wallLitTick[Idx(f)] = t;
                }
            }
        }

        private bool HasTouchingFuel(IntVec3 c)
        {
            List<Thing> things = c.GetThingList(map);
            for (int k = 0; k < things.Count; k++)
                if (!(things[k] is Pawn) && things[k].def != ThingDefOf.Fire && things[k].GetStatValue(StatDefOf.Flammability) > 0.1f) return true;
            return false;
        }

        /// <summary>The radiant wall heat at a cell now: the far faces within RM_HotWallRule.RadiantReach.</summary>
        public float RadiantAt(IntVec3 c)
        {
            double r = 0;
            foreach (KeyValuePair<int, float> kv in wallHeat)
            {
                IntVec3 w = CellOf(kv.Key);
                double d = Math.Sqrt((w.x - c.x) * (w.x - c.x) + (w.z - c.z) * (w.z - c.z));
                r += RM_HotWallRule.Radiant(kv.Value, d);
            }
            return (float)Math.Min(1.0, r);
        }

        private void ExposeHeat()
        {
            List<int> keys = null; List<float> vals = null;
            if (Scribe.mode == LoadSaveMode.Saving) { keys = new List<int>(wallHeat.Keys); vals = new List<float>(wallHeat.Values); }
            Scribe_Collections.Look(ref keys, "heatWallKeys", LookMode.Value);
            Scribe_Collections.Look(ref vals, "heatWallVals", LookMode.Value);
            if (Scribe.mode == LoadSaveMode.LoadingVars && keys != null && vals != null)
            {
                wallHeat.Clear();
                for (int k = 0; k < keys.Count && k < vals.Count; k++) wallHeat[keys[k]] = vals[k];
            }
        }

        private void InitAsh()
        {
        }

        private void TickAsh(int t)
        {
        }

        private void ExposeAsh()
        {
            LookFloats(ref ashDepth, "ashDepth", N);
            LookFloats(ref sootDepth, "ashSootDepth", N);
        }

        /// <summary>Ash on a cell was cleared (a sweep, rain): reveal what it covered.</summary>
        public void OnAshCleared(IntVec3 c)
        {
        }

        private void TickSky(int t)
        {
        }

        private void UpdateSky()
        {
        }
    }
}
