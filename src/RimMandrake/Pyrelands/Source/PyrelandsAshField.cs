using System;
using System.Collections.Generic;
using System.Reflection;
using HarmonyLib;
using RimMandrake.Ignition;
using RimWorld;
using Verse;

namespace RimMandrake.Pyrelands
{
    // ════════════════════════════════════════════════════════════════════
    // PYRE_ASH_BUILD_EVERY_SCAR_A_SEEDBED — the ash field
    // (design/RimMandrake/pyrelands_ash_redesign_2026-10-12.md §3-§5a, §7).
    //
    // Deep ash is the Pyrelands' ordinary ground. Dry it feeds little (its XML fertility, written from ashDryFertility at
    // startup); WATERED it is as rich as rich soil; a fresh burn adds a bonus that fades over days, and a Black Rain's watered lift stacks
    // on it. All of it reaches every reader (plant growth, sowing, the fertility overlay, the mouseover) through one
    // postfix on FertilityGrid.CalculateFertilityAt, which vanilla never caches (RimSage, RimWorld/FertilityGrid.cs:44).
    //
    // Watered = (a) a FlowWorks dug cell holding fresh water, itself and its 8 neighbours (the shared rule in
    // _Shared/FlowWorksIrrigation), (b) within ashNaturalWaterRadius of water / mud / riverbank, (c) anywhere outdoors from a
    // Black Rain's start until blackRainWaterHours after it ends. (a) and (b) live in a SAVED per-cell watered-until grid refreshed
    // by an 8-pass sliced sweep (RM_SoakSources' cadence), each mark lasting one day, so a drained source's residual day survives a
    // reload (ASH_FIELD_FIX_FORGETS_THE_WATER); (c) is one saved per-map tick.
    //
    // The burn bonus: a SAVED per-cell "last fire tick", on its own clock. Rain never touches it (owner, d_blackrain_stop_wipe).
    // ════════════════════════════════════════════════════════════════════

    /// <summary>Opt a terrain into the ash field. Data, so another biome can opt its own ground in.</summary>
    public class RM_AshFieldExtension : DefModExtension
    {
        public float wateredFertility = 1.4f;
    }

    public class MapComponent_PyrelandsAshField : MapComponent
    {
        public const int IntervalTicks = 250;
        public const float FertilityCap = 2f;
        public const string BlackRainDefName = "RM_FE_BlackRain";

        // Saved.
        private int[] burnTick;
        // Live burns with fruit on and the fresh-burn bonus off. Only the fruit scan reads these stamps.
        private int[] fruitBurnTick;
        private int blackRainWateredUntil = -1;
        // Fires that took their one scorch-fruit roll (FireEcologyHook). Saved as the ids of fires still burning at the save, so a
        // fire alive across a save/load does not roll again (SCORCH_FRUIT_FIX_LANDS_ON_FIREBREAK, an item name).
        private HashSet<int> rolledFruitFires = new HashSet<int>();

        // Saved (ASH_FIELD_FIX_FORGETS_THE_WATER): a drained source's residual watered day must survive a reload.
        private int[] wateredUntil;
        // Saved (Pyrelands 0.3.0): one-time migration of pre-handoff Pyrelands sand-grid ash into Ignition's ash layer.
        private bool migratedSandAshToIgnition;
        // Unsaved.
        private int sweepCursor;
        private bool active;
        private bool overlayStale;

        private static readonly HashSet<string> FreshFluids = new HashSet<string> { "RM_Fluid_Water" };

        public MapComponent_PyrelandsAshField(Map map) : base(map)
        {
        }

        // The fertility postfix runs per plant / per overlay cell: remember the last map's component instead of scanning
        // map.components every call.
        private static Map lastMap;
        private static MapComponent_PyrelandsAshField lastComp;

        public static MapComponent_PyrelandsAshField For(Map map)
        {
            if (map == null) return null;
            if (map != lastMap || lastComp == null || lastComp.map != map)
            {
                lastComp = map.GetComponent<MapComponent_PyrelandsAshField>();
                lastMap = map;
            }
            return lastComp;
        }

        internal HashSet<int> RolledFruitFires => rolledFruitFires;

        public int BlackRainWateredUntil => blackRainWateredUntil;

        private void EnsureGrids()
        {
            int n = map.cellIndices.NumGridCells;
            if (burnTick == null || burnTick.Length != n) burnTick = NewBurnGrid(n);
            if (wateredUntil == null || wateredUntil.Length != n) wateredUntil = new int[n];
        }

        private static int[] NewBurnGrid(int count)
        {
            int[] ticks = new int[count];
            for (int i = 0; i < count; i++) ticks[i] = -1;
            return ticks;
        }

        private static void LookBurnGrid(ref int[] ticks, string key)
        {
            byte[] bytes = null;
            if (Scribe.mode == LoadSaveMode.Saving && ticks != null)
            {
                bytes = new byte[ticks.Length * 4];
                Buffer.BlockCopy(ticks, 0, bytes, 0, bytes.Length);
            }
            DataExposeUtility.LookByteArray(ref bytes, key);
            if (Scribe.mode == LoadSaveMode.LoadingVars && bytes != null && bytes.Length % 4 == 0)
            {
                ticks = new int[bytes.Length / 4];
                Buffer.BlockCopy(bytes, 0, ticks, 0, bytes.Length);
            }
        }

        public override void ExposeData()
        {
            base.ExposeData();
            Scribe_Values.Look(ref blackRainWateredUntil, "blackRainWateredUntil", -1);
            byte[] wu = null;
            if (Scribe.mode == LoadSaveMode.Saving && wateredUntil != null)
            {
                wu = new byte[wateredUntil.Length * 4];
                Buffer.BlockCopy(wateredUntil, 0, wu, 0, wu.Length);
            }
            DataExposeUtility.LookByteArray(ref wu, "ashWateredUntil");
            if (Scribe.mode == LoadSaveMode.LoadingVars && wu != null && wu.Length % 4 == 0)
            {
                // A save without the grid reads as "nothing watered"; EnsureGrids drops a grid of the wrong size.
                wateredUntil = new int[wu.Length / 4];
                Buffer.BlockCopy(wu, 0, wateredUntil, 0, wu.Length);
            }
            List<int> rolled = null;
            if (Scribe.mode == LoadSaveMode.Saving)
            {
                var live = new List<int>();
                foreach (Thing f in map.listerThings.ThingsOfDef(ThingDefOf.Fire)) live.Add(f.thingIDNumber);
                rolled = RM_FireEcoKernel.RolledStillBurning(rolledFruitFires, live);
            }
            Scribe_Collections.Look(ref rolled, "rolledFruitFires", LookMode.Value);
            if (Scribe.mode == LoadSaveMode.LoadingVars)
            {
                rolledFruitFires = rolled != null ? new HashSet<int>(rolled) : new HashSet<int>();
            }
            // A save without the grids (or from a different map size) reads as "never burned".
            LookBurnGrid(ref burnTick, "ashBurnTick");
            LookBurnGrid(ref fruitBurnTick, "ashFruitBurnTick");
            Scribe_Values.Look(ref migratedSandAshToIgnition, "migratedSandAshToIgnition", false);
        }

        // A removed map despawns nothing, so its furnace-beasts never unregister from the warmth field: drop the map there.
        public override void MapRemoved()
        {
            base.MapRemoved();
            FurnaceWarmthField.ForgetMap(map);
            // The For() cache must not hold a removed map alive (ASH_FIELD_FIX_FORGETS_THE_WATER).
            if (lastMap == map || lastComp == this)
            {
                lastMap = null;
                lastComp = null;
            }
        }

        public override void FinalizeInit()
        {
            base.FinalizeInit();
            EnsureGrids();
            if (!migratedSandAshToIgnition)
            {
                PyrelandsIgnitionBridge.MigrateSavedSandGridAsh(map);
                migratedSandAshToIgnition = true;
            }
            active = ScanForAshField();
            // Re-write the settings into the defs on every load (a game loaded after a settings change sees them).
            AshFieldFertilityPatches.ApplySettings();
        }

        /// <summary>The field runs where its conditions are: ground carrying RM_AshFieldExtension, or a cell that has burned (a
        /// saved burn stamp; StampBurn turns it on live). Never the biome's name (bar mechanics_switch_plain_no_biome).</summary>
        private bool ScanForAshField()
        {
            if (burnTick != null)
                for (int i = 0; i < burnTick.Length; i++)
                    if (burnTick[i] >= 0) return true;
            TerrainGrid g = map.terrainGrid;
            foreach (IntVec3 c in map.AllCells)
            {
                TerrainDef t = g.TerrainAt(c);
                if (t != null && t.HasModExtension<RM_AshFieldExtension>()) return true;
            }
            return false;
        }

        public override void MapComponentTick()
        {
            if (!active) return;
            int now = Find.TickManager.TicksGame;
            if ((now + map.uniqueID) % IntervalTicks != 0) return;
            AshFieldFertilityPatches.RefreshWeatherIfGateChanged();
            if (!PyrelandsMechanicsGate.On) return;
            try
            {
                EnsureGrids();
                WeatherDef w = map.weatherManager?.curWeather;
                if (w != null)
                {
                    if (w.defName == BlackRainDefName && RM_PyrelandsSettings.blackRainWaterHours > 0)
                    {
                        if (blackRainWateredUntil <= now) overlayStale = true;   // dry to wet
                        blackRainWateredUntil = RM_FireEcoKernel.ExtendWatered(blackRainWateredUntil, now,
                            RM_PyrelandsSettings.blackRainWaterHours * GenDate.TicksPerHour);
                    }
                }
                if (RM_FireEcoKernel.WateredExpiredWithin(blackRainWateredUntil, now, IntervalTicks)) overlayStale = true;   // wet to dry
                if (RM_PyrelandsSettings.ashWaterFertilityEnabled) Sweep(now);
                if (overlayStale)
                {
                    // Wet ash is drawn black by the ash cover (PyrelandsAshCover.cs): rebuild its sections when the water changes,
                    // at most every 600 ticks (a throttled change stays stale and goes out next interval).
                    if (now - lastCoverDirtyTick >= 600)
                    {
                        overlayStale = false;
                        lastCoverDirtyTick = now;
                        map.mapDrawer.WholeMapChanged(MapMeshFlagDefOf.Things);
                    }
                    if (Find.PlaySettings != null && Find.PlaySettings.showFertilityOverlay && Find.CurrentMap == map)
                    {
                        map.fertilityGrid.Drawer.SetDirty();
                    }
                }
            }
            catch (Exception e)
            {
                Log.WarningOnce("[RimMandrake.Pyrelands] ash-field tick: " + e, 0x46E10);
            }
        }

        /// <summary>One of 8 slices: water/mud/riverbank cells mark their radius, FlowWorks irrigation marks its 3x3.</summary>
        private void Sweep(int now)
        {
            int n = wateredUntil.Length;
            int slice = (n + 7) / 8;
            int start = sweepCursor * slice;
            int end = Math.Min(n, start + slice);
            sweepCursor = (sweepCursor + 1) % 8;
            int r = RM_PyrelandsSettings.ashNaturalWaterRadius;
            CellIndices idx = map.cellIndices;
            TerrainGrid g = map.terrainGrid;
            bool changed = false;
            int until = now + GenDate.TicksPerDay;
            // Wet to dry: a stamp in this slice that ran out since the slice was last swept (8 intervals ago).
            for (int i = start; i < end; i++)
            {
                if (RM_FireEcoKernel.WateredExpiredWithin(wateredUntil[i], now, 8 * IntervalTicks)) { changed = true; break; }
            }
            for (int i = start; i < end; i++)
            {
                if (r <= 0) break;
                TerrainDef t = g.TerrainAt(i);
                if (t == null || !(t.IsWater || t == TerrainDefOf.Mud || t.defName == "Riverbank")) continue;
                IntVec3 c = idx.IndexToCell(i);
                for (int dx = -r; dx <= r; dx++)
                {
                    for (int dz = -r; dz <= r; dz++)
                    {
                        IntVec3 nb = new IntVec3(c.x + dx, 0, c.z + dz);
                        if (!nb.InBounds(map)) continue;
                        int j = idx.CellToIndex(nb);
                        if (wateredUntil[j] <= now) changed = true;
                        wateredUntil[j] = until;
                        if (until > maxWateredUntil) maxWateredUntil = until;
                    }
                }
            }
            if (RimMandrake.Shared.FlowWorksIrrigationRead.TryGrids(map, FreshFluids, out RimMandrake.Shared.FlowWorksIrrigationRead.Grids grids) && grids.Length == n)
            {
                for (int i = start; i < end; i++)
                {
                    if (!grids.IsSource(i)) continue;   // per cell: only fresh water waters the ash
                    RimMandrake.Shared.FlowWorksIrrigationRead.ForWatered(map, idx.IndexToCell(i), nb =>
                    {
                        int j = idx.CellToIndex(nb);
                        if (wateredUntil[j] <= now) changed = true;
                        wateredUntil[j] = until;
                        if (until > maxWateredUntil) maxWateredUntil = until;
                    });
                }
            }
            if (changed) overlayStale = true;
        }

        /// <summary>The fire-tick postfix's stamp: this cell burned now.</summary>
        public void StampBurn(IntVec3 c, int now)
        {
            EnsureGrids();
            int i = map.cellIndices.CellToIndex(c);
            burnTick[i] = now;
            active = true;
        }

        /// <summary>The tick this cell last burned, reading both Pyrelands' stamps and Ignition's burn record
        /// (RM_IgnitionBurnRead.At), -1 when never.</summary>
        public int BurnTickAt(IntVec3 c)
        {
            int local = (burnTick != null && burnTick.Length == map.cellIndices.NumGridCells && c.InBounds(map))
                ? burnTick[map.cellIndices.CellToIndex(c)]
                : -1;
            int ign = PyrelandsIgnitionBridge.BurnTickFromIgnition(map, c);
            return Math.Max(local, ign);
        }

        internal void StampFruitBurn(IntVec3 c, int now)
        {
            int n = map.cellIndices.NumGridCells;
            if (fruitBurnTick == null || fruitBurnTick.Length != n) fruitBurnTick = NewBurnGrid(n);
            fruitBurnTick[map.cellIndices.CellToIndex(c)] = now;
        }

        internal int FruitBurnTickAt(IntVec3 c)
        {
            int stamp = BurnTickAt(c);
            if (fruitBurnTick == null || fruitBurnTick.Length != map.cellIndices.NumGridCells || !c.InBounds(map)) return stamp;
            return Math.Max(stamp, fruitBurnTick[map.cellIndices.CellToIndex(c)]);
        }

        // Unsaved: the latest watered-until stamp this session laid or loaded, so the ash cover can skip a map with nothing wet.
        private int maxWateredUntil = -1;
        private int lastCoverDirtyTick = -99999;

        /// <summary>Whether any ash may be watered at this tick (the ash cover draws wet ground black only then).</summary>
        public bool MayBeWet(int now)
        {
            if (!RM_PyrelandsSettings.ashWaterFertilityEnabled) return false;
            if (blackRainWateredUntil > now || maxWateredUntil > now) return true;
            if (maxWateredUntil == -1 && wateredUntil != null)
            {
                int m = 0;
                for (int i = 0; i < wateredUntil.Length; i++) if (wateredUntil[i] > m) m = wateredUntil[i];
                maxWateredUntil = m;
                return m > now;
            }
            return false;
        }

        /// <summary>Watered ash terrain: the cover layer draws this ground, and the loose ash on it, near black.</summary>
        public bool IsWetAshGround(IntVec3 c, int now)
        {
            TerrainDef t = c.GetTerrain(map);
            return t != null && t.HasModExtension<RM_AshFieldExtension>() && IsWatered(c, now);
        }

        public bool IsWatered(IntVec3 c, int now)
        {
            if (!RM_PyrelandsSettings.ashWaterFertilityEnabled) return false;
            if (wateredUntil != null && wateredUntil.Length == map.cellIndices.NumGridCells && wateredUntil[map.cellIndices.CellToIndex(c)] > now) return true;
            return RM_FireEcoKernel.BlackRainWaters(blackRainWateredUntil, now, RM_PyrelandsSettings.blackRainWaterHours, c.Roofed(map));
        }

        public float BonusAt(IntVec3 c, int now)
        {
            if (!RM_PyrelandsSettings.freshBurnBonusEnabled || !c.InBounds(map)) return 0f;
            int bt = BurnTickAt(c);
            return RM_FireEcoKernel.BurnBonus(bt, now, RM_PyrelandsSettings.freshBurnBonus,
                (int)(RM_PyrelandsSettings.freshBurnDays * GenDate.TicksPerDay));
        }

        public float BonusDaysLeft(IntVec3 c, int now)
        {
            if (!c.InBounds(map)) return 0f;
            int bt = BurnTickAt(c);
            return RM_FireEcoKernel.BonusDaysLeft(bt, now,
                (int)(RM_PyrelandsSettings.freshBurnDays * GenDate.TicksPerDay));
        }

        /// <summary>Dry = the terrain's own XML fertility (deep ash's is written from ashDryFertility at startup); watered = the
        /// extension's (deep ash's written from ashWateredFertility).</summary>
        public float FertilityFor(IntVec3 c, TerrainDef terrain, RM_AshFieldExtension ext)
        {
            int now = Find.TickManager.TicksGame;
            return RM_FireEcoKernel.AshFertility(terrain.fertility, ext.wateredFertility,
                IsWatered(c, now), RM_PyrelandsSettings.ashWaterFertilityEnabled, BonusAt(c, now), FertilityCap);
        }

        /// <summary>The live harness's state read (jawa/static_call): the CURRENT map's FertilityAt at a cell, through the postfix,
        /// plus the parts that made it. One line, `key=value;...`.</summary>
        public static string ProbeCell(IntVec3 c)
        {
            Map m = Find.CurrentMap;
            if (m == null || !c.InBounds(m)) return "error=no map or out of bounds";
            var comp = For(m);
            int now = Find.TickManager.TicksGame;
            TerrainDef t = c.GetTerrain(m);
            int i = m.cellIndices.CellToIndex(c);
            return RM_FireEcoKernel.ProbeLine(m.fertilityGrid.FertilityAt(c), t?.defName, t != null && t.HasModExtension<RM_AshFieldExtension>(),
                comp != null && comp.IsWatered(c, now), t?.fertility ?? 0f, t?.GetModExtension<RM_AshFieldExtension>()?.wateredFertility ?? 0f,
                comp?.BonusAt(c, now) ?? 0f, comp?.BurnTickAt(c) ?? -1, now,
                (int)(RM_PyrelandsSettings.freshBurnDays * GenDate.TicksPerDay), m.weatherManager?.curWeather?.defName == BlackRainDefName,
                c.Roofed(m), comp?.blackRainWateredUntil ?? -1, comp != null && comp.active, RM_PyrelandsSettings.ashWaterFertilityEnabled,
                PyrelandsMechanicsGate.On, AshFieldFertilityPatches.EffectiveFertilityCap(m, c));
        }

        /// <summary>Bar ash_fertility_probe: ProbeCell over a rectangle "x,z,w,h" (at most 400 cells), "x,z:line|x,z:line|...".
        /// Refuses a malformed or oversized rectangle with `error=`.</summary>
        public static string ProbeRect(string rect)
        {
            string[] p = (rect ?? "").Split(',');
            if (p.Length != 4 || !int.TryParse(p[0], out int x0) || !int.TryParse(p[1], out int z0) || !int.TryParse(p[2], out int w)
                || !int.TryParse(p[3], out int h) || w <= 0 || h <= 0)
                return "error=rect must be x,z,w,h with w,h > 0";
            if ((long)w * h > 400) return "error=rect holds " + ((long)w * h) + " cells; at most 400";
            var parts = new List<string>();
            for (int z = z0; z < z0 + h; z++)
                for (int x = x0; x < x0 + w; x++)
                    parts.Add(x + "," + z + ":" + ProbeCell(new IntVec3(x, 0, z)));
            return string.Join("|", parts);
        }

        /// <summary>Harness freshness read (jawa/static_call): cells on the CURRENT map that have burned since generation (a burn
        /// stamp), excluding those within `radius` (Chebyshev) of any pad in `pads` ("x,z;x,z;..."). Replaces the old "deep ash
        /// means it burned" census, which deep-ash-everywhere made meaningless. -1 = no component.</summary>
        public static int CountBurnedOutside(string pads, int radius)
        {
            Map m = Find.CurrentMap;
            var comp = For(m);
            if (comp == null || comp.burnTick == null) return -1;
            var centres = new List<IntVec3>();
            foreach (string p in (pads ?? "").Split(';'))
            {
                string[] xz = p.Split(',');
                if (xz.Length == 2 && int.TryParse(xz[0], out int x) && int.TryParse(xz[1], out int z)) centres.Add(new IntVec3(x, 0, z));
            }
            int n = 0;
            for (int i = 0; i < comp.burnTick.Length; i++)
            {
                if (comp.burnTick[i] < 0) continue;
                IntVec3 c = m.cellIndices.IndexToCell(i);
                bool near = false;
                for (int k = 0; k < centres.Count && !near; k++)
                {
                    near = Math.Abs(c.x - centres[k].x) <= radius && Math.Abs(c.z - centres[k].z) <= radius;
                }
                if (!near) n++;
            }
            return n;
        }

        /// <summary>Regrowth read (jawa/static_call), bar pyre_embergrass_regrows: every cell on the CURRENT map with a burn stamp,
        /// binned by whole days since its LAST burn, and per bin how many cells hold a living ember grass or quickgrass now and
        /// how many of those are past half grown. Fire-proof cells (water, rock, buildings) never get a stamp, so the share is of
        /// ground that burned. "days=cells/grassy/halfGrown;..." oldest bin last.</summary>
        public static string ProbeRegrowth()
        {
            Map m = Find.CurrentMap;
            var comp = For(m);
            if (comp == null || comp.burnTick == null) return "error=no ash field on the current map";
            int now = Find.TickManager.TicksGame;
            var cells = new SortedDictionary<int, int[]>();
            for (int i = 0; i < comp.burnTick.Length; i++)
            {
                if (comp.burnTick[i] < 0) continue;
                int d = Math.Max(0, (now - comp.burnTick[i]) / GenDate.TicksPerDay);
                if (!cells.TryGetValue(d, out int[] row)) cells[d] = row = new int[3];
                row[0]++;
                Plant p = m.thingGrid.ThingAt<Plant>(m.cellIndices.IndexToCell(i));
                if (p == null || (p.def.defName != "RM_FE_Plant_EmberGrass" && p.def.defName != "RM_FE_Plant_Quickgrass")) continue;
                row[1]++;
                if (p.Growth >= 0.5f) row[2]++;
            }
            var parts = new List<string>();
            foreach (var kv in cells) parts.Add(kv.Key + "=" + kv.Value[0] + "/" + kv.Value[1] + "/" + kv.Value[2]);
            return "now=" + now + ";" + string.Join(";", parts);
        }

        /// <summary>Harness weather read (jawa/static_call): the LIVE RM_Pyrelands weather table after the ambient-ash settings
        /// were written, "defName=commonality;...".</summary>
        public static string WeatherShares()
        {
            BiomeDef b = DefDatabase<BiomeDef>.GetNamedSilentFail("RM_Pyrelands");
            if (b == null) return "error=no RM_Pyrelands";
            var parts = new List<string>();
            foreach (WeatherCommonalityRecord r in b.baseWeatherCommonalities)
            {
                parts.Add(r.weather?.defName + "=" + r.commonality.ToString("0.###", System.Globalization.CultureInfo.InvariantCulture));
            }
            return string.Join(";", parts);
        }

        /// <summary>The readable sign (design §3): " watered", " fresh burn +0.32 (3 days)". Empty when neither.</summary>
        public string SignFor(IntVec3 c)
        {
            int now = Find.TickManager.TicksGame;
            string s = "";
            if (IsWatered(c, now)) s += ", " + "RM_AshSignWatered".Translate();
            float b = BonusAt(c, now);
            if (b > 0.005f)
            {
                s += ", " + "RM_AshSignFreshBurn".Translate(b.ToString("0.00"), BonusDaysLeft(c, now).ToString("0.#"));
            }
            return s;
        }
    }

    // ── Harmony: fertility postfix, mouseover sign, startup settings writes ──
    [StaticConstructorOnStartup]
    public static class AshFieldFertilityPatches
    {
        private static readonly Dictionary<TerrainDef, RM_AshFieldExtension> extCache = new Dictionary<TerrainDef, RM_AshFieldExtension>();
        private static AccessTools.FieldRef<MouseoverReadout, TerrainDef> cachedTerrainRef;
        private static AccessTools.FieldRef<MouseoverReadout, string> cachedTerrainStringRef;
        private static AccessTools.FieldRef<MouseoverReadout, bool> cachedPollutedRef;

        static AshFieldFertilityPatches()
        {
            var h = new Harmony("mandrake.rm.pyrelands.ashfield");
            MethodInfo calc = AccessTools.Method(typeof(FertilityGrid), "CalculateFertilityAt");
            if (calc == null)
            {
                Log.Error("[RimMandrake.Pyrelands] ash-field fertility: FertilityGrid.CalculateFertilityAt NOT FOUND — deep ash reads its XML (dry) fertility only.");
            }
            else
            {
                try
                {
                    h.Patch(calc, postfix: new HarmonyMethod(typeof(AshFieldFertilityPatches), nameof(FertilityPostfix)));
                    Log.Message("[RimMandrake.Pyrelands] ash-field fertility: armed; deep ash reads watered / fresh-burn fertility");
                }
                catch (Exception e)
                {
                    Log.Error("[RimMandrake.Pyrelands] ash-field fertility: patch FAILED — " + e.Message);
                }
            }
            try
            {
                cachedTerrainRef = AccessTools.FieldRefAccess<MouseoverReadout, TerrainDef>("cachedTerrain");
                cachedTerrainStringRef = AccessTools.FieldRefAccess<MouseoverReadout, string>("cachedTerrainString");
                cachedPollutedRef = AccessTools.FieldRefAccess<MouseoverReadout, bool>("cachedPolluted");
                h.Patch(AccessTools.Method(typeof(MouseoverReadout), "MouseoverReadoutOnGUI"),
                    prefix: new HarmonyMethod(typeof(AshFieldFertilityPatches), nameof(MouseoverPrefix)));
            }
            catch (Exception e)
            {
                Log.Warning("[RimMandrake.Pyrelands] ash-field mouseover sign not armed (fertility still works): " + e.Message);
            }
            ApplySettings();
        }

        internal static RM_AshFieldExtension ExtOf(TerrainDef t)
        {
            if (t == null) return null;
            if (!extCache.TryGetValue(t, out RM_AshFieldExtension e))
            {
                e = t.GetModExtension<RM_AshFieldExtension>();
                extCache[t] = e;
            }
            return e;
        }

        public static void FertilityPostfix(IntVec3 loc, Map ___map, ref float __result)
        {
            try
            {
                if (___map == null || !PyrelandsMechanicsGate.On) return;
                TerrainDef terrain = ___map.terrainGrid.TerrainAt(loc);
                RM_AshFieldExtension ext = ExtOf(terrain);
                if (ext == null) return;
                Thing edifice = loc.GetEdifice(___map);
                if (edifice != null && edifice.def.AffectsFertility) return;
                var comp = MapComponent_PyrelandsAshField.For(___map);
                if (comp == null) return;
                __result = Math.Min(comp.FertilityFor(loc, terrain, ext), EffectiveFertilityCap(___map, loc));
            }
            catch (Exception e)
            {
                Log.WarningOnce("[RimMandrake.Pyrelands] ash-field fertility: " + e.Message, 0x46E11);
            }
        }

        internal static float EffectiveFertilityCap(Map map, IntVec3 cell)
        {
            return ModsConfig.BiotechActive && map.pollutionGrid.IsPolluted(cell)
                ? Math.Min(MapComponent_PyrelandsAshField.FertilityCap, FertilityGrid.MaxPollutedFertility)
                : MapComponent_PyrelandsAshField.FertilityCap;
        }

        // The vanilla readout caches its terrain line per TERRAIN, so two deep-ash cells would show one cell's fertility. On an
        // ash-field cell this writes the line itself (same shape as vanilla's, plus the sign) and marks the cache current.
        public static void MouseoverPrefix(MouseoverReadout __instance)
        {
            try
            {
                Map map = Find.CurrentMap;
                if (map == null) return;
                IntVec3 c = UI.MouseCell();
                if (!c.InBounds(map) || c.Fogged(map)) return;
                TerrainDef t = c.GetTerrain(map);
                if (ExtOf(t) == null) return;
                var comp = MapComponent_PyrelandsAshField.For(map);
                bool polluted = c.IsPolluted(map);
                float f = c.GetFertility(map);
                string fert = f > 0.0001f ? " " + "FertShort".TranslateSimple() + " " + f.ToStringPercent() : "";
                string label = polluted ? "PollutedTerrain".Translate(t.label).CapitalizeFirst().Resolve() : t.LabelCap.Resolve();
                cachedTerrainStringRef(__instance) = label + " (" + "WalkSpeed".Translate(Verse.AI.GenPath.SpeedPercentString(t.pathCost)) + fert + ")"
                    + (comp != null && PyrelandsMechanicsGate.On ? comp.SignFor(c) : "");
                cachedTerrainRef(__instance) = t;
                cachedPollutedRef(__instance) = polluted;
            }
            catch (Exception e)
            {
                Log.WarningOnce("[RimMandrake.Pyrelands] ash-field mouseover: " + e.Message, 0x46E12);
            }
        }

        private static float clearWeightXml = -1f;
        private static float smokeWeightXml = -1f;
        private static readonly Dictionary<WeatherDef, float> skyWeightXml = new Dictionary<WeatherDef, float>();
        private static readonly string[] ThreeSkyDefNames = { "RM_FE_Weather_AshFall", "RM_FE_Weather_Cinderfall", RM_FireEcoKernel.BlackRainDefName };
        private static bool? lastWeatherGate;

        internal static void RefreshWeatherIfGateChanged()
        {
            if (lastWeatherGate != PyrelandsMechanicsGate.On) ApplySettings();
        }

        /// <summary>Settings written into defs (design §5, §5a): deep ash's XML fertility = ashDryFertility, so vanilla readers agree;
        /// the biome's old Clear weight split between AshDrift and Clear; the heavy sheet layered on AshDrift. Run at startup and
        /// again on map load, when this mod writes settings, or when a running map observes a gate change (the weather overlay
        /// itself is fixed once a game has built its weather worker); the smoke weather's weight from its on/off and frequency.</summary>
        public static void ApplySettings()
        {
            try
            {
                bool gateOn = PyrelandsMechanicsGate.On;
                TerrainDef deep = DefDatabase<TerrainDef>.GetNamedSilentFail(RM_FireEcoKernel.DeepAshDefName);
                if (deep != null)
                {
                    RM_PyrelandsSettings.ashWateredFertility = Math.Max(RM_PyrelandsSettings.ashWateredFertility, RM_PyrelandsSettings.ashDryFertility);
                    deep.fertility = RM_PyrelandsSettings.ashDryFertility;
                    RM_AshFieldExtension ext = deep.GetModExtension<RM_AshFieldExtension>();
                    if (ext != null) ext.wateredFertility = RM_PyrelandsSettings.ashWateredFertility;
                }

                BiomeDef biome = DefDatabase<BiomeDef>.GetNamedSilentFail("RM_Pyrelands");
                WeatherDef drift = DefDatabase<WeatherDef>.GetNamedSilentFail("RM_FE_Weather_AshDrift");
                WeatherDef clear = WeatherDefOf.Clear;
                if (biome != null && drift != null && clear != null)
                {
                    WeatherCommonalityRecord driftRec = null, clearRec = null;
                    foreach (WeatherCommonalityRecord r in biome.baseWeatherCommonalities)
                    {
                        if (r.weather == drift) driftRec = r;
                        else if (r.weather == clear) clearRec = r;
                    }
                    if (driftRec != null)
                    {
                        if (clearWeightXml < 0f) clearWeightXml = driftRec.commonality + (clearRec?.commonality ?? 0f);
                        if (clearRec == null)
                        {
                            clearRec = new WeatherCommonalityRecord { weather = clear, commonality = 0f };
                            biome.baseWeatherCommonalities.Add(clearRec);
                        }
                        RM_FireEcoKernel.SplitClear(clearWeightXml, RM_PyrelandsSettings.ambientAshEnabled && gateOn,
                            RM_PyrelandsSettings.ambientAshShare, out float d, out float cl);
                        driftRec.commonality = d;
                        clearRec.commonality = cl;
                        lastWeatherGate = gateOn;
                    }
                }
                // bar pyre_smoke_weather_chokes: the smoke's weight = its XML weight x the frequency setting, 0 when off.
                WeatherDef smoke = DefDatabase<WeatherDef>.GetNamedSilentFail(RM_FireEcoKernel.SmokeWeatherDefName);
                if (biome != null && smoke != null)
                {
                    foreach (WeatherCommonalityRecord r in biome.baseWeatherCommonalities)
                    {
                        if (r.weather != smoke) continue;
                        if (smokeWeightXml < 0f) smokeWeightXml = r.commonality;
                        r.commonality = RM_FireEcoKernel.SmokeTableWeight(smokeWeightXml, RM_PyrelandsSettings.smokeWeatherEnabled, gateOn,
                            RM_PyrelandsSettings.smokeWeatherFrequency);
                        lastWeatherGate = gateOn;
                    }
                }
                // bar mechanics_switch_plain_no_biome ("the three weathers"): ash fall, cinderfall and black rain keep their XML weight,
                // 0 with their switch off. Their own switch only: "Mod enabled" off leaves the biome's skies as they were.
                if (biome != null)
                {
                    foreach (string skyName in ThreeSkyDefNames)
                    {
                        WeatherDef sky = DefDatabase<WeatherDef>.GetNamedSilentFail(skyName);
                        if (sky == null) continue;
                        foreach (WeatherCommonalityRecord r in biome.baseWeatherCommonalities)
                        {
                            if (r.weather != sky) continue;
                            if (!skyWeightXml.ContainsKey(sky)) skyWeightXml[sky] = r.commonality;
                            r.commonality = RM_PyrelandsSettings.threeSkiesEnabled ? skyWeightXml[sky] : 0f;
                        }
                    }
                }
                if (drift != null)
                {
                    Type hard = AccessTools.TypeByName("RimWorld.WeatherOverlay_SnowHard");
                    if (hard != null)
                    {
                        bool has = drift.overlayClasses.Contains(hard);
                        if (RM_PyrelandsSettings.ambientAshHeavy && !has) drift.overlayClasses.Add(hard);
                        else if (!RM_PyrelandsSettings.ambientAshHeavy && has) drift.overlayClasses.Remove(hard);
                    }
                }
            }
            catch (Exception e)
            {
                Log.Warning("[RimMandrake.Pyrelands] ash-field settings apply failed: " + e.Message);
            }
        }
    }
}
