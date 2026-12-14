// Heat (hot walls, source heat, Direct Sun read, shimmer), ash and the sky (red sun). The decisions are the kernels'
// (RM_SkyKernel, RM_ShimmerKernel, RM_AshKernel, RM_AshShow, RM_HotWallRule); this file feeds them the map and shows what they return.
using System;
using System.Collections.Generic;
using HarmonyLib;
using RimWorld;
using UnityEngine;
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

    /// <summary>A declared ash fall (AshAndBurn): a point column at Cell, or a storm over the whole map; Amount scales the
    /// lofted ash; it ends at UntilTick (-1 never) or when its declarer unregisters it.</summary>
    public sealed class DeclaredAshFall : IExposable
    {
        public string Id;
        public IntVec3 Cell;
        public bool MapWide;
        public float Amount = 1f;
        public int UntilTick = -1;

        public void ExposeData()
        {
            Scribe_Values.Look(ref Id, "id");
            Scribe_Values.Look(ref Cell, "cell");
            Scribe_Values.Look(ref MapWide, "mapWide");
            Scribe_Values.Look(ref Amount, "amount", 1f);
            Scribe_Values.Look(ref UntilTick, "untilTick", -1);
        }
    }

    /// <summary>The ash contract (AshAndBurn) for a weather: a WeatherDef that carries this extension is a map-wide ash fall
    /// of `amount` while it holds, and an ash storm in a hard wind (bar ash_storm). The weather's own mod declares it (its
    /// li guarded MayRequire="mandrake.rm.ignition"); Ignition names no other mod's weather.</summary>
    public class RM_IgnitionWeatherAsh : DefModExtension
    {
        public float amount = 1f;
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
            surfaceHeatCells.Clear();
            foreach (DeclaredHeatSource src in heatSources.Values)
            {
                if (src.UntilTick >= 0 && t >= src.UntilTick) continue;
                foreach (IntVec3 c in src.Cells)
                {
                    // a hot surface shimmers only in Direct Sun, unless a fire or appliance also heats the cell
                    if (src.Surface && c.InBounds(map) && sourceHeat[Idx(c)] <= 0f) surfaceHeatCells.Add(Idx(c));
                    PutHeat(c, src.Heat);
                }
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

        // ------------------------------------------------------------ ash (contract AshAndBurn, bar ash)
        /// <summary>Ash lofted per unit of fire smoke per air step. A grass cell's smoke (0.28) lofts about 0.014 a step for
        /// its 20 to 40 steps alight, so a path beside a broad grass burn gathers burial depth (RM_AshKernel.BuryDepth)
        /// and a lone burning tuft leaves only a visible dusting.</summary>
        public const double AshPerSmoke = 0.05;
        /// <summary>Ash a declared point column (RM_IgnitionFixture_AshPlumeWhole) lofts per air step at amount 1: enough to
        /// bury a stack a few cells downwind within about a game hour.</summary>
        public const double AshPlumePerStep = 0.1;
        /// <summary>A declared ash storm lofts at one point in every AshStormSpacing x AshStormSpacing block of the map: dense
        /// enough to lie evenly once it drifts, sparse enough to cost one parcel per block per step.</summary>
        public const int AshStormSpacing = RM_AshStormKernel.Spacing;
        public const double AshStormPerStep = RM_AshStormKernel.PerStep;
        /// <summary>Ash at or above this depth shows as vanilla ash filth on the cell (the drift a player sees).</summary>
        public const float AshVisibleDepth = 0.03f;

        internal RM_AshKernel ash;
        private readonly Dictionary<string, DeclaredAshFall> ashFalls = new Dictionary<string, DeclaredAshFall>();
        /// <summary>What the ash draws on each cell, and when to ask the world again (Kernel/RM_AshShow.cs).</summary>
        private RM_AshShow ashShow;
        private AshShowWorld ashShowWorld;

        public void RegisterAshFall(DeclaredAshFall f) => ashFalls[f.Id] = f;
        public void UnregisterAshFall(string id) => ashFalls.Remove(id);

        /// <summary>The ash depth on a cell (Moving Dunes' depth provider for an ash cache reads this).</summary>
        public float AshDepthAt(IntVec3 c) => ashDepth != null && c.InBounds(map) ? ashDepth[Idx(c)] : 0f;

        private void InitAsh()
        {
            ash = new RM_AshKernel(Width, Height);
            ashShow = new RM_AshShow(Width * Height, AshVisibleDepth);
            ashShowWorld = new AshShowWorld(this);
        }

        private bool AshExposed(int x, int z)
        {
            int i = Idx(x, z);
            if (map.roofGrid.Roofed(i)) return false;
            Building ed = new IntVec3(x, 0, z).GetEdifice(map);
            return ed == null || ed.def.Fillage != FillCategory.Full;
        }

        private void TickAsh(int t)
        {
            if (ash == null) InitAsh();
            bool on = S.AshEnabled;
            // the drawn ash follows the depth: each tick the cells of its phase, so each cell once in each air step
            ShowAsh(t);
            if (t % IgnitionMath.AirStepTicks != 0) return;
            FlushAshCover();
            if (on) EmitAsh(t);
            List<int> crossed = ash.Step(ashDepth, AshExposed, PuffWind, on, map.weatherManager.RainRate);
            SyncAshMounds();
            if (on) foreach (int i in crossed) BuryAt(CellOf(i));
            // a buried stack shows again when its ash cache reveals (Moving Dunes reads AshDepthAt on its own rare tick);
            // its mound goes with it
            ClearGoneAshMounds();
        }

        /// <summary>Burning cells loft ash into the air their smoke rides (the same amounts as CollectFireEmissions);
        /// declared falls loft theirs. A fire under a roof keeps its ash indoors.</summary>
        private void EmitAsh(int t)
        {
            List<Thing> fires = map.listerThings.ThingsOfDef(ThingDefOf.Fire);
            for (int k = 0; k < fires.Count; k++)
            {
                var f = (Fire)fires[k];
                if (!f.Spawned || f.parent != null || map.roofGrid.Roofed(f.Position)) continue;
                double smoke = 0.28 * Math.Min(1.0, f.fireSize);
                if (fireEdge != null && fireEdge.Fires.TryGetValue(C2(f.Position), out BurnRecord br)
                    && FuelCatalog.TryGetProfile(br.Fuel, out FuelProfile prof))
                    smoke = prof.Smoke;
                ash.Emit(f.Position.x, f.Position.z, AshPerSmoke * smoke);
            }
            var ended = new List<string>();
            int step = t / IgnitionMath.AirStepTicks;
            double wind = WeatherWind.Strength;
            double mapWide = 0;
            foreach (DeclaredAshFall fall in ashFalls.Values)
            {
                if (fall.UntilTick >= 0 && t >= fall.UntilTick) { ended.Add(fall.Id); continue; }
                if (!fall.MapWide) { ash.Emit(fall.Cell.x, fall.Cell.z, AshPlumePerStep * fall.Amount); continue; }
                RM_AshStormKernel.EmitFall(ash, Width, Height, fall.Amount, wind, S, step);
                mapWide += fall.Amount;
            }
            foreach (string id in ended) ashFalls.Remove(id);
            // a weather that declares its ash (RM_IgnitionWeatherAsh on its WeatherDef) is a map-wide fall while it holds
            float weatherAsh = WeatherAshAmount();
            if (weatherAsh > 0f)
            {
                RM_AshStormKernel.EmitFall(ash, Width, Height, weatherAsh, wind, S, step);
                mapWide += weatherAsh;
            }
            ashStormNow = RM_AshStormKernel.IsStorm(mapWide > 0, wind, S);
            ashStormAmount = mapWide;
            if (ashStormNow) ShowAshStormSheets(step);
        }

        private double ashStormAmount;

        /// <summary>The ash the map's weather declares now: the current weather's RM_IgnitionWeatherAsh amount, scaled by how
        /// far the weather has come in (a weather fading in or out falls lighter).</summary>
        private float WeatherAshAmount()
        {
            WeatherManager wm = map.weatherManager;
            float a = wm.curWeather?.GetModExtension<RM_IgnitionWeatherAsh>()?.amount ?? 0f;
            float b = wm.lastWeather?.GetModExtension<RM_IgnitionWeatherAsh>()?.amount ?? 0f;
            float p = wm.TransitionLerpFactor;
            return Mathf.Max(0f, Mathf.Lerp(b, a, p));
        }

        /// <summary>The storm's look: the sheets RM_AshStormKernel.Sheets gives for this air step, drawn as vanilla dust puffs
        /// tinted ash-grey across the camera's view, blowing downwind. Drawn only on the map in view.</summary>
        private void ShowAshStormSheets(int step)
        {
            if (Find.CurrentMap != map || FleckDefOf.DustPuffThick == null) return;
            WindSample w = WeatherWind;
            double len = Math.Sqrt(w.Vx * w.Vx + w.Vy * w.Vy);
            if (len < 1e-9) return;
            CellRect view = Find.CameraDriver.CurrentViewRect.ClipInsideMap(map);
            if (view.Area <= 0) return;
            foreach (AshSheet sh in RM_AshStormKernel.Sheets(true, w.Strength, ashStormAmount, w.Vx / len, w.Vy / len,
                         Gen.HashCombineInt(step, map.uniqueID)))
            {
                var pos = new Vector3(view.minX + (float)sh.X01 * view.Width, 0f, view.minZ + (float)sh.Z01 * view.Height);
                if (!pos.ToIntVec3().InBounds(map) || pos.ToIntVec3().Roofed(map)) continue;
                FleckCreationData d = FleckMaker.GetDataStatic(pos, map, FleckDefOf.DustPuffThick, (float)sh.Scale);
                d.velocityAngle = (float)(Math.Atan2(sh.Vx, sh.Vz) * 180.0 / Math.PI);
                d.velocitySpeed = (float)Math.Sqrt(sh.Vx * sh.Vx + sh.Vz * sh.Vz);
                d.rotationRate = 0f;
                d.instanceColor = new Color(0.42f, 0.40f, 0.38f, (float)sh.Alpha);
                map.flecks.CreateFleck(d);
            }
        }

        /// <summary>The cell's ash just reached burial depth: its loose exposed supplies go under one ash cache of Moving
        /// Dunes (the same burial service and cache as sand). Eligible: an item a pawn can haul, exposed to the sky, not
        /// reserved, never a plant, a building or a pawn, and eligible by Moving Dunes' own sand rules (not stored, not in
        /// the home area, not forbidden): plan.md §Scope "Keep the existing sand eligibility rules. Ash buries eligible
        /// loose, exposed supplies and never plants as items, built things or pawns".</summary>
        private void BuryAt(IntVec3 c)
        {
            if (map.roofGrid.Roofed(c) || !RM_DunesAdapter.AshAvailable) return;
            var buried = new List<Thing>();
            List<Thing> list = c.GetThingList(map);
            for (int k = 0; k < list.Count; k++)
            {
                Thing th = list[k];
                if (RM_AshKernel.IsBurialCandidate(th.Spawned, th.def.category == ThingCategory.Item, th.def.EverHaulable,
                        th.def.destroyOnDrop, map.reservationManager.IsReservedByAnyoneOf(th, Faction.OfPlayer), false)
                    && RM_DunesAdapter.IsCandidate(th, map))
                    buried.Add(th);
            }
            // the cache draws nothing, so Ignition's own mound marks the buried supplies (Game/AshMound.cs)
            if (buried.Count > 0 && RM_DunesAdapter.BuryAsh(c, map, buried)) PlaceAshMound(c);
        }

        /// <summary>Ash a player can see: vanilla ash filth on each cell at AshVisibleDepth or more, as thick as the depth
        /// (RM_AshKernel.FilthThickness: one clump for a dusting, the most at burial depth), gone when the ash is.</summary>
        /// <summary>Shows the ash depth as the player meets it (plan.md, the actual ash surface): vanilla ash filth that thickens
        /// with the depth, the path cost vanilla gives the same depth of snow or sand (WeatherBuildupUtility), and the plant
        /// hidden when RM_AshKernel.HidesPlant says so. RM_AshShow decides which cells need the world this tick.</summary>
        private void ShowAsh(int t)
        {
            ashShow.Tick(t, IgnitionMath.AirStepTicks, ashDepth, ashPathCost, ashHidesPlant, ashShowWorld);
        }

        /// <summary>Cells whose drawn ash cover changed since the last air step (RM_AshShow, through CoverChanged).</summary>
        private readonly System.Collections.Generic.HashSet<int> ashCoverDirty = new System.Collections.Generic.HashSet<int>();
        /// <summary>Cells whose clumps went under the cover or came out of it since the last air step.</summary>
        private readonly System.Collections.Generic.HashSet<int> ashClumpsDirty = new System.Collections.Generic.HashSet<int>();
        /// <summary>Cells holding a plant whose ash depth is at or above BuryDepth (for redrawing ash-dusted tall plants on threshold crossings).</summary>
        private readonly System.Collections.Generic.HashSet<int> ashPlantDeep = new System.Collections.Generic.HashSet<int>();

        /// <summary>Mark the sections of the cells whose cover changed, once each air step: a map-wide fall changes the
        /// cover of cells all over the map on every tick, and a mark on every tick would rebuild every section every
        /// frame. A cell's corners read its neighbours, so the sections beside it are marked too.</summary>
        private void FlushAshCover()
        {
            if (ashCoverDirty.Count == 0) return;
            ulong f = SectionLayer_RMAshCover.Flag;
            foreach (int i in ashCoverDirty)
            {
                IntVec3 c = CellOf(i);
                map.mapDrawer.MapMeshDirty(c, f, true, false);
                bool deep = ashDepth != null && i >= 0 && i < ashDepth.Length && ashDepth[i] >= RM_AshKernel.BuryDepth;
                bool wasDeep = ashPlantDeep.Contains(i);
                if (deep != wasDeep)
                {
                    if (deep)
                    {
                        if (c.GetPlant(map) != null)
                        {
                            ashPlantDeep.Add(i);
                            ashClumpsDirty.Add(i);
                        }
                    }
                    else
                    {
                        ashPlantDeep.Remove(i);
                        if (c.GetPlant(map) != null) ashClumpsDirty.Add(i);
                    }
                }
            }
            ashCoverDirty.Clear();
            foreach (int i in ashClumpsDirty) map.mapDrawer.MapMeshDirty(CellOf(i), MapMeshFlagDefOf.Things);
            ashClumpsDirty.Clear();
        }

        public int AshPathCostAt(IntVec3 c) => ashPathCost != null && c.InBounds(map) ? ashPathCost[Idx(c)] : 0;
        public bool AshHidesPlantAt(IntVec3 c) => ashHidesPlant != null && c.InBounds(map) && ashHidesPlant[Idx(c)];
        /// <summary>Whether the ash cover hides the ash clumps on c (Patch_Thing_Print_AshCoverHidesClumps).</summary>
        public bool AshClumpsHiddenAt(IntVec3 c) => ashShow != null && c.InBounds(map) && ashShow.ClumpsHidden(Idx(c));

        /// <summary>The world calls of RM_AshShow on this map.</summary>
        private sealed class AshShowWorld : IAshShowWorld
        {
            private readonly RM_IgnitionMapComponent c;
            internal AshShowWorld(RM_IgnitionMapComponent comp) { c = comp; }

            private Filth AshFilth(int i) => c.CellOf(i).GetFirstThing(c.map, ThingDefOf.Filth_Ash) as Filth;

            public int FilthAt(int i)
            {
                Filth f = AshFilth(i);
                return f == null ? 0 : Math.Max(1, f.thickness);
            }

            public bool MakeFilth(int i) => FilthMaker.TryMakeFilth(c.CellOf(i), c.map, ThingDefOf.Filth_Ash);

            public void SetFilthThickness(int i, int k)
            {
                Filth f = AshFilth(i);
                if (f == null) return;
                while (f.thickness < k && f.CanBeThickened) f.ThickenFilth();
                while (f.thickness > k && f.thickness > 1) f.ThinFilth();
            }

            public void RemoveFilth(int i) => AshFilth(i)?.Destroy();

            public bool SootShows(int i) => c.sootDepth[i] >= SootVisibleDepth;

            public int PathCost(float depth) =>
                WeatherBuildupUtility.MovementTicksAddOn(WeatherBuildupUtility.GetBuildupCategory(depth));

            public void PathCostChanged(int i) => c.map.pathing.RecalculatePerceivedPathCostAt(c.CellOf(i));

            public bool ReadPlant(int i, out double hideDepth, out bool tree, out double growth, out bool sown)
            {
                Plant p = c.CellOf(i).GetPlant(c.map);
                hideDepth = p?.def.hideAtSnowOrSandDepth ?? 0.0;
                tree = p?.def.plant != null && p.def.plant.IsTree;
                growth = p?.Growth ?? 0.0;
                sown = p?.def.plant != null && p.def.plant.Sowable;
                return p != null;
            }

            public void HideChanged(int i) => c.map.mapDrawer.MapMeshDirty(c.CellOf(i), MapMeshFlagDefOf.Things);

            /// <summary>The cover is redrawn at the next air step (FlushAshCover), or at once after a sweep (OnAshCleared).</summary>
            public void CoverChanged(int i, bool clumpsFlip)
            {
                c.ashCoverDirty.Add(i);
                if (clumpsFlip) c.ashClumpsDirty.Add(i);
            }
        }

        private void ExposeAsh()
        {
            LookFloats(ref ashDepth, "ashDepth", N);
            LookFloats(ref sootDepth, "ashSootDepth", N);
            List<float> px = null, py = null, pm = null, pa = null;
            double lost = 0;
            if (Scribe.mode == LoadSaveMode.Saving && ash != null)
            {
                px = new List<float>(); py = new List<float>(); pm = new List<float>(); pa = new List<float>();
                foreach (AshParcel p in ash.Parcels) { px.Add((float)p.X); py.Add((float)p.Y); pm.Add((float)p.Mass); pa.Add((float)p.Age); }
                lost = ash.LostMass;
            }
            Scribe_Collections.Look(ref px, "ashParcelX", LookMode.Value);
            Scribe_Collections.Look(ref py, "ashParcelZ", LookMode.Value);
            Scribe_Collections.Look(ref pm, "ashParcelMass", LookMode.Value);
            Scribe_Collections.Look(ref pa, "ashParcelAge", LookMode.Value);
            Scribe_Values.Look(ref lost, "ashLostMass");
            List<DeclaredAshFall> falls = Scribe.mode == LoadSaveMode.Saving ? new List<DeclaredAshFall>(ashFalls.Values) : null;
            Scribe_Collections.Look(ref falls, "ashFalls", LookMode.Deep);
            if (Scribe.mode == LoadSaveMode.LoadingVars)
            {
                if (ash == null) InitAsh();
                var parcels = new List<AshParcel>();
                if (px != null && py != null && pm != null)
                    for (int k = 0; k < px.Count && k < py.Count && k < pm.Count; k++) parcels.Add(new AshParcel(px[k], py[k], pm[k], pa != null && k < pa.Count ? pa[k] : 0f));
                ash.LoadState(new AshSnapshot { Parcels = parcels, LostMass = lost });
                ash.RebuildCells(ashDepth);
                ashFalls.Clear();
                if (falls != null) foreach (DeclaredAshFall f in falls) if (f?.Id != null) ashFalls[f.Id] = f;
                ashShow.Load(ashDepth);
                ashPlantDeep.Clear();
            }
        }

        /// <summary>Ash on a cell was cleared (a sweep): its ash cache gives back what it covered at once (Moving Dunes'
        /// reveal), instead of at the cache's next rare tick.</summary>
        public void OnAshCleared(IntVec3 c)
        {
            if (!c.InBounds(map)) return;
            int idx = Idx(c);
            if (RM_AshKernel.ShouldReveal(ashDepth[idx])) RM_DunesAdapter.RevealAshAt(c, map);
            if (ashPlantDeep.Remove(idx) && ashDepth[idx] < RM_AshKernel.BuryDepth)
                map.mapDrawer.MapMeshDirty(c, MapMeshFlagDefOf.Things);
            ClearGoneAshMounds();
            ashShow.Visit(idx, Find.TickManager.TicksGame / IgnitionMath.AirStepTicks, true, ashDepth, ashPathCost,
                          ashHidesPlant, ashShowWorld);
            FlushAshCover();   // the swept cell shows bare at once
        }

        // ------------------------------------------------------------ Direct Sun, red sun and shimmer
        public const int SkyStepTicks = 60;
        private readonly HashSet<int> surfaceHeatCells = new HashSet<int>();
        private readonly Dictionary<string, List<IntVec3>> shades = new Dictionary<string, List<IntVec3>>();
        private readonly HashSet<int> shadedCells = new HashSet<int>();
        private readonly List<int> shimmerCells = new List<int>();
        private readonly List<int> litWaterCells = new List<int>();
        private readonly List<int> litGroundCells = new List<int>();
        private double[] skyColumn, shimmerWork;
        private float[] groundTint;
        private static FleckDef heatDistortion;
        private static readonly Material[] waterMats = new Material[16];
        // the ground tint's draw: one mesh a frame over the lit cells in view and their ring (RM_SkyKernel.GroundTintDrawn)
        private float[] groundShown;
        private readonly List<int> groundShownCells = new List<int>();
        private readonly HashSet<int> groundQuads = new HashSet<int>();
        private readonly List<Vector3> groundVerts = new List<Vector3>();
        private readonly List<Color32> groundColors = new List<Color32>();
        private readonly List<int> groundTris = new List<int>();
        private Mesh groundMesh;
        private static Material groundMat;

        /// <summary>A declared shade (a canopy, a parasol): no Direct Sun reaches these cells.</summary>
        public void RegisterShade(string id, List<IntVec3> cells)
        {
            shades[id] = cells ?? new List<IntVec3>();
            RebuildShade();
        }

        public void UnregisterShade(string id)
        {
            if (shades.Remove(id)) RebuildShade();
        }

        private void RebuildShade()
        {
            shadedCells.Clear();
            foreach (List<IntVec3> cells in shades.Values)
                foreach (IntVec3 c in cells)
                    if (c.InBounds(map)) shadedCells.Add(Idx(c));
        }

        /// <summary>The sky sign: while the pall tints the map's light enough to see (RM_SkyKernel.PallSign), the "smoky
        /// sky" condition stands in the list at the top right, as vanilla shows a volcanic winter; it ends when the tint
        /// clears. No hue change without a sign (his second look, 2026-12-05).</summary>
        private void UpdateSkySign()
        {
            GameConditionDef def = DefDatabase<GameConditionDef>.GetNamedSilentFail(GameCondition_RM_SmokySky.DefName);
            if (def == null || map.gameConditionManager == null) return;
            GameCondition active = map.gameConditionManager.GetActiveCondition(def);
            var cond = active as GameCondition_RM_SmokySky;
            if (active != null && cond == null) return;   // another class on our def: never register a second one
            bool shown = cond != null && !cond.Cleared;
            bool want = RM_SkyKernel.PallSign(skyRedness, shown);
            if (want == shown) return;
            if (want)
            {
                var made = (GameCondition_RM_SmokySky)GameConditionMaker.MakeCondition(def);
                made.Permanent = true;   // it lasts while the smoke does: this map component ends it
                map.gameConditionManager.RegisterCondition(made);
            }
            else cond.Cleared = true;   // the manager ends it at its next tick (Expired)
        }

        private void TickSky(int t)
        {
            if (t % SkyStepTicks != 0) return;
            SkyLightStep();
            TickShimmer(t);
        }

        /// <summary>The light step: the pall's cover, the sky's redness and its sign, the sunlit water and the lit ground.
        /// Run each sky step, and once after a load (FinalizeInit), so a paused, freshly loaded save shows the tinted sky
        /// and its sign at once, not after the first unpaused second (2026-12-05: palDensity and skyRedness read 0 at load).</summary>
        internal void SkyLightStep()
        {
            if (skyColumn == null || skyColumn.Length != N) { skyColumn = new double[N]; shimmerWork = new double[N]; groundTint = new float[N]; }
            double glow = GenCelestial.CurCelestialSunGlow(map);
            litWaterCells.Clear();
            for (int k = 0; k < litGroundCells.Count; k++) groundTint[litGroundCells[k]] = 0f;
            litGroundCells.Clear();
            for (int i = 0; i < N; i++)
            {
                bool roofed = map.roofGrid.Roofed(i);
                directSun[i] = (float)RM_SkyKernel.DirectSun(glow, roofed, shadedCells.Contains(i));
                // the light path crosses the outdoor head layer and everything passing overhead
                skyColumn[i] = (roofed ? 0.0 : smokeHead[i]) + smokeOverhead[i];
            }
            palDensity = (float)RM_SkyKernel.PallCover(skyColumn, Width, Height);   // the pall's cover of the map's sky
            skyRedness = (float)RM_SkyKernel.Redness(palDensity, S);
            UpdateSkySign();
            for (int i = 0; i < N; i++)
            {
                TerrainDef ter = map.terrainGrid.TerrainAt(i);
                bool water = ter != null && ter.IsWater;
                waterTint[i] = (float)RM_SkyKernel.WaterTint(skyRedness, water, directSun[i]);
                if (waterTint[i] > 0f) litWaterCells.Add(i);
                // the sunlight through the smoke over this cell: red under a thick local bank (the glow near a fire)
                if (!water && skyColumn[i] > 0)
                {
                    groundTint[i] = (float)RM_SkyKernel.GroundTint(skyColumn[i], directSun[i], S);
                    if (groundTint[i] > 0f) litGroundCells.Add(i);
                }
            }
        }

        private void TickShimmer(int t)
        {
            for (int k = 0; k < shimmerCells.Count; k++) shimmer[shimmerCells[k]] = 0f;
            shimmerCells.Clear();
            if (sourceHeatCells.Count == 0 && wallHeat.Count == 0) return;
            Array.Clear(shimmerWork, 0, shimmerWork.Length);
            var hot = new List<(int, double)>(sourceHeatCells.Count);
            foreach (int i in sourceHeatCells)
                hot.Add((i, RM_ShimmerKernel.At(sourceHeat[i], surfaceHeatCells.Contains(i), directSun[i], false, S)));
            // a hot wall radiates from its face: the open cells against it (the near face beside the fire already shimmers)
            foreach (KeyValuePair<int, float> wh in wallHeat)
            {
                double face = RM_ShimmerKernel.WallFace(wh.Value, S);
                if (face <= 0) continue;
                IntVec3 w = CellOf(wh.Key);
                for (int d = 0; d < 4; d++)
                {
                    IntVec3 f = w + GenAdj.CardinalDirections[d];
                    if (!f.InBounds(map) || f.GetEdifice(map) != null) continue;
                    hot.Add((Idx(f), face));
                }
            }
            RM_ShimmerKernel.Spread(shimmerWork, Width, Height, hot);
            foreach (Pawn p in map.mapPawns.AllPawnsSpawned)
                if (p.Position.InBounds(map)) shimmerWork[Idx(p.Position)] = 0.0;   // a pawn's silhouette stays sharp
            foreach ((int c, double _) in hot)
            {
                int cx = c % Width, cz = c / Width;
                for (int dz = -1; dz <= 1; dz++)
                    for (int dx = -1; dx <= 1; dx++)
                    {
                        int x = cx + dx, z = cz + dz;
                        if (x < 0 || z < 0 || x >= Width || z >= Height) continue;
                        int i = Idx(x, z);
                        if (shimmerWork[i] <= 0 || shimmer[i] > 0f) continue;
                        shimmer[i] = (float)shimmerWork[i];
                        shimmerCells.Add(i);
                    }
            }
            ThrowShimmer(t);
        }

        /// <summary>The draw: the vanilla heat-distortion fleck (a refraction over what lies behind) over each shimmering
        /// cell in view, staggered so the waver is layered and never a pulse in step.</summary>
        private void ThrowShimmer(int t)
        {
            if (shimmerCells.Count == 0 || Find.CurrentMap != map) return;
            if (heatDistortion == null) heatDistortion = DefDatabase<FleckDef>.GetNamedSilentFail("HeatDistortion");
            CellRect view = Find.CameraDriver.CurrentViewRect;
            int step = t / SkyStepTicks;
            foreach (int i in shimmerCells)
            {
                if ((step + i) % 4 != 0) continue;   // one fleck per cell about every 4 s; each lives about 9 s
                IntVec3 c = CellOf(i);
                if (!view.Contains(c)) continue;
                Vector3 at = c.ToVector3Shifted() + new Vector3(Rand.Range(-0.2f, 0.2f), 0f, Rand.Range(0f, 0.3f));
                // the renderer fallback (plan.md): with no refraction fleck, a soft heat glow keeps the heat readable
                if (heatDistortion != null) FleckMaker.Static(at, map, heatDistortion, 0.9f + 1.1f * shimmer[i]);
                else FleckMaker.ThrowHeatGlow(c, map, 0.5f + 0.5f * shimmer[i]);
            }
        }

        /// <summary>The warm highlight of the red sun on sunlit water, and the sunlight reddened by the smoke over each
        /// cell, drawn under the smoke by render queue (RM_SkyKernel.GroundTintQueue < RM_SmokePaint.RenderQueue), so the
        /// smoke itself keeps its grey: altitude alone did not order them.</summary>
        private void UpdateSky()
        {
            if (litWaterCells.Count == 0 && litGroundCells.Count == 0) return;
            CellRect view = Find.CameraDriver.CurrentViewRect;
            float y = AltitudeLayer.MoteLow.AltitudeFor();
            if (litGroundCells.Count > 0) DrawGroundTint(view, y);
            foreach (int i in litWaterCells)
            {
                IntVec3 c = CellOf(i);
                if (!view.Contains(c)) continue;
                int bucket = Math.Min(15, (int)(waterTint[i] * 16f));
                if (bucket <= 0) continue;
                if (waterMats[bucket] == null)
                {
                    double r, g, b;
                    RM_SkyKernel.Tint(0.9, 0.9, 0.9, bucket / 15.0, out r, out g, out b);
                    waterMats[bucket] = new Material(SolidColorMaterials.SimpleSolidColorMaterial(new Color((float)r, (float)g, (float)b, 0.28f * bucket / 15f))) { renderQueue = RM_SkyKernel.GroundTintQueue };
                }
                Graphics.DrawMesh(MeshPool.plane10, new Vector3(c.x + 0.5f, y, c.z + 0.5f), Quaternion.identity, waterMats[bucket], 0);
            }
        }

        /// <summary>The sunlight reddened by the smoke over each lit cell in view, drawn as one mesh: each lit cell and its
        /// ring a quad whose corners carry RM_SkyKernel.GroundTintCorner, so the tint runs on smoothly across the cell
        /// grid (RM_SkyKernel.GroundTintDrawn, SkyTests sky/ground_tint_has_no_cell_steps) instead of a flat square per cell.</summary>
        private void DrawGroundTint(CellRect view, float y)
        {
            int N = Width * Height;
            if (groundShown == null || groundShown.Length != N) groundShown = new float[N];
            CellRect near = view.ExpandedBy(1);
            bool smokeOn = smokeHead != null && RM_IgnitionSettings.smokeAndVentilationEnabled;
            foreach (int i in litGroundCells)
            {
                if (!near.Contains(CellOf(i))) continue;
                // the painted smoke of the cell hides the lit ground in the share of its opacity (RM_SkyKernel.GroundTintUnder)
                double op = !smokeOn ? 0.0
                    : RM_SmokePaint.Opacity(RM_SmokePaint.Shown(smokeHead[i], smokeOverhead[i], smokeRoofLayer[i]), smokeMaterial[i]);
                float u = (float)RM_SkyKernel.GroundTintUnder(groundTint[i], op);
                if (u <= 0f) continue;
                groundShown[i] = u;
                groundShownCells.Add(i);
            }
            groundQuads.Clear();
            foreach (int i in groundShownCells)
            {
                int x = i % Width, z = i / Width;
                for (int dz = -1; dz <= 1; dz++)
                    for (int dx = -1; dx <= 1; dx++)
                    {
                        int nx = x + dx, nz = z + dz;
                        if (nx >= 0 && nz >= 0 && nx < Width && nz < Height && view.Contains(new IntVec3(nx, 0, nz)))
                            groundQuads.Add(nz * Width + nx);
                    }
            }
            groundVerts.Clear(); groundColors.Clear(); groundTris.Clear();
            Func<int, int, double> under = (cx, cz) => cx < 0 || cz < 0 || cx >= Width || cz >= Height ? 0.0 : groundShown[cz * Width + cx];
            foreach (int q in groundQuads)
            {
                int x = q % Width, z = q / Width;
                // vertices (0,0), (0,1), (1,1), (1,0) and triangles (0,1,2), (0,2,3): the split RM_SkyKernel.GroundTintDrawn models
                int b = groundVerts.Count;
                AddGroundCorner(under, x, z, y);
                AddGroundCorner(under, x, z + 1, y);
                AddGroundCorner(under, x + 1, z + 1, y);
                AddGroundCorner(under, x + 1, z, y);
                groundTris.Add(b); groundTris.Add(b + 1); groundTris.Add(b + 2);
                groundTris.Add(b); groundTris.Add(b + 2); groundTris.Add(b + 3);
            }
            foreach (int i in groundShownCells) groundShown[i] = 0f;
            groundShownCells.Clear();
            if (groundTris.Count == 0) return;
            if (groundMesh == null)
            {
                groundMesh = new Mesh { name = "RM_IgnitionGroundTint", indexFormat = UnityEngine.Rendering.IndexFormat.UInt32 };
                groundMesh.MarkDynamic();
            }
            groundMesh.Clear();
            groundMesh.SetVertices(groundVerts);
            groundMesh.SetColors(groundColors);
            groundMesh.SetTriangles(groundTris, 0);
            if (groundMat == null)
                groundMat = new Material(ShaderDatabase.TransparentPostLight)
                    { name = "RM_IgnitionGroundTint", mainTexture = BaseContent.WhiteTex, renderQueue = RM_SkyKernel.GroundTintQueue };
            Graphics.DrawMesh(groundMesh, Matrix4x4.identity, groundMat, 0);
        }

        private void AddGroundCorner(Func<int, int, double> under, int x, int z, float y)
        {
            double c = Math.Max(0.0, Math.Min(1.0, RM_SkyKernel.GroundTintCorner(under, x, z)));
            RM_SkyKernel.Tint(0.9, 0.9, 0.9, c, out double r, out double g, out double bl);
            groundVerts.Add(new Vector3(x, y, z));
            groundColors.Add(new Color32((byte)Math.Round(255 * r), (byte)Math.Round(255 * g), (byte)Math.Round(255 * bl),
                (byte)Math.Round(255 * RM_SkyKernel.GroundTintAlpha * c)));
        }

        /// <summary>The sky's light colour this frame, pulled toward amber then red by the pall (red sun).</summary>
        public void TintSky(ref SkyTarget target)
        {
            if (skyRedness <= 0f) return;
            Color c = target.colors.sky;
            RM_SkyKernel.Tint(c.r, c.g, c.b, skyRedness, out double r, out double g, out double b);
            target.colors.sky = new Color((float)r, (float)g, (float)b, c.a);
        }
    }

    /// <summary>Red sun: the map's sky colour follows the pall over it. The glow (plants, solar power) is never touched.</summary>
    [HarmonyPatch(typeof(SkyManager), "CurrentSkyTarget")]
    public static class Patch_SkyManager_CurrentSkyTarget
    {
        private static readonly AccessTools.FieldRef<SkyManager, Map> MapOf = AccessTools.FieldRefAccess<SkyManager, Map>("map");

        public static void Postfix(SkyManager __instance, ref SkyTarget __result)
        {
            Map m = MapOf(__instance);
            if (m == null || !RM_IgnitionSettings.redSunEnabled) return;
            RM_IgnitionMapComponent.Of(m)?.TintSky(ref __result);
        }
    }

    /// <summary>The sky sign: smoke over the map tints its daylight (RM_SkyKernel.Tint). Registered and ended by the map
    /// component (UpdateSkySign); no effect of its own: the tint is HeatAshSky's.</summary>
    public class GameCondition_RM_SmokySky : GameCondition
    {
        public const string DefName = "RM_SmokySky";
        /// <summary>Set when the tint has cleared: the manager ends the condition at its next tick.</summary>
        public bool Cleared;

        public override bool Expired => Cleared;

        public override void ExposeData()
        {
            base.ExposeData();
            Scribe_Values.Look(ref Cleared, "cleared");   // a save made between the clear and the manager's end keeps it ended
        }

        public override string Description
        {
            get
            {
                var comp = SingleMap?.GetComponent<RM_IgnitionMapComponent>();
                if (comp == null) return base.Description;
                return base.Description + "\n\n" + "Smoke covers about " + (comp.palDensity * 100f).ToString("0.#") + "% of the sky over this map.";
            }
        }
    }
}
