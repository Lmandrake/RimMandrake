using System;
using System.Collections.Generic;
using System.Reflection;
using HarmonyLib;
using RimMandrake.Ignition;
using RimWorld;
using Verse;

namespace RimMandrake.Pyrelands
{
    /// <summary>
    /// Pyrelands 0.3.0 handoff bridge to RimMandrake: Ignition (contracts Wind, IgnitionLaw, AshAndBurn, SmokeSource).
    /// Pyrelands requires Ignition from 0.3.0: loose ash, wind-driven fire spread, smoke harm, fire sense and the firefoam
    /// sprayer live in Ignition. This bridge routes Pyrelands' declarations, mapgen ruin ash, saved-ash migration, animal
    /// igniters and burn-record reads through Ignition's single map component.
    /// </summary>
    /// <summary>Declares the words a player reads for each cause id Pyrelands passes to Ignition (RM_BurnKernel.FireCauseWords),
    /// so a fire-start mark reads "Lit by a wildfire on the wind", never a raw id.</summary>
    [StaticConstructorOnStartup]
    public static class PyrelandsFireCauseWords
    {
        static PyrelandsFireCauseWords()
        {
            foreach (KeyValuePair<string, string> kv in RM_BurnKernel.FireCauseWords)
            {
                if (!RM_BurnRecordKernel.DeclareCause(kv.Key, kv.Value))
                    Log.Error("[RimMandrake.Pyrelands] Ignition refused the fire-start words for '" + kv.Key + "' ('" + kv.Value
                              + "'): its marks read as an unknown cause");
            }
        }
    }

    public static class PyrelandsIgnitionBridge
    {
        private static readonly FieldInfo AshKernelField = AccessTools.Field(typeof(RM_IgnitionMapComponent), "ash");
        private static readonly MethodInfo EnsureInitMethod = AccessTools.Method(typeof(RM_IgnitionMapComponent), "EnsureInit");
        private static readonly Dictionary<BiomeDef, bool> FreeOfForeignSandCache = new Dictionary<BiomeDef, bool>();

        private static RM_IgnitionMapComponent ReadyComponent(Map map)
        {
            if (map == null) return null;
            RM_IgnitionMapComponent ign = RM_IgnitionMapComponent.Of(map);
            if (ign == null) return null;
            if (ign.ashDepth == null || ign.ashDepth.Length != map.cellIndices.NumGridCells)
            {
                EnsureInitMethod?.Invoke(ign, null);
            }
            return ign;
        }

        /// <summary>Current weather wind from Ignition's one wind simulation.</summary>
        public static WindSample WeatherWind(Map map)
        {
            RM_IgnitionMapComponent ign = RM_IgnitionMapComponent.Of(map);
            return ign != null ? ign.WeatherWind : default(WindSample);
        }

        /// <summary>Current loose-ash depth on a cell from Ignition's single ash store.</summary>
        public static float AshDepthAt(Map map, IntVec3 c)
        {
            RM_IgnitionMapComponent ign = RM_IgnitionMapComponent.Of(map);
            return ign != null ? ign.AshDepthAt(c) : 0f;
        }

        /// <summary>Deposits loose ash into Ignition's single ash store (ruins at mapgen, yesterday's fire scar),
        /// raising the cell to at least <paramref name="minDepth"/> without thinning deeper ash.</summary>
        public static void DepositAsh(Map map, IntVec3 c, float minDepth)
        {
            if (map == null || !c.InBounds(map) || minDepth <= 0f) return;
            RM_IgnitionMapComponent ign = ReadyComponent(map);
            if (ign == null || ign.ashDepth == null) return;
            int idx = ign.Idx(c);
            if (idx < 0 || idx >= ign.ashDepth.Length) return;
            if (ign.ashDepth[idx] < minDepth)
            {
                ign.ashDepth[idx] = minDepth;
                if (AshKernelField?.GetValue(ign) is RM_AshKernel kernel)
                {
                    kernel.RebuildCells(ign.ashDepth);
                }
            }
            if (minDepth >= RM_IgnitionMapComponent.AshVisibleDepth && c.GetFirstThing(map, ThingDefOf.Filth_Ash) == null)
            {
                FilthMaker.TryMakeFilth(c, map, ThingDefOf.Filth_Ash);
            }
        }

        /// <summary>Marks charred ruin soot in Ignition's soot depth array beside the charred floor paint.</summary>
        public static void DepositRuinSoot(Map map, IntVec3 c, float minSoot)
        {
            if (map == null || !c.InBounds(map) || minSoot <= 0f) return;
            RM_IgnitionMapComponent ign = ReadyComponent(map);
            if (ign == null || ign.sootDepth == null) return;
            int idx = ign.Idx(c);
            if (idx >= 0 && idx < ign.sootDepth.Length && ign.sootDepth[idx] < minSoot)
            {
                ign.sootDepth[idx] = minSoot;
            }
        }

        /// <summary>One-time load migration (Pyrelands 0.3.0 caveat): moves any pre-handoff Pyrelands sand-grid ash
        /// into Ignition's ashDepth layer and clears map.sandGrid so no second ash store remains.</summary>
        public static int MigrateSavedSandGridAsh(Map map)
        {
            if (map == null || !ModsConfig.OdysseyActive || map.sandGrid == null) return 0;
            // Legacy saves did not record sand provenance. Only the Pyrelands' own ash grid is safe to migrate.
            if (map.Biome?.defName != "RM_Pyrelands") return 0;
            if (!BiomeFreeOfForeignSand(map.Biome)) return 0;
            RM_IgnitionMapComponent ign = ReadyComponent(map);
            if (ign == null || ign.ashDepth == null) return 0;

            int moved = 0;
            foreach (IntVec3 c in map.AllCells)
            {
                float d = map.sandGrid.GetDepth(c);
                if (d <= 0f) continue;
                int idx = ign.Idx(c);
                if (idx >= 0 && idx < ign.ashDepth.Length && ign.ashDepth[idx] < d)
                {
                    ign.ashDepth[idx] = d;
                }
                map.sandGrid.SetDepth(c, 0f);
                moved++;
            }
            if (moved > 0 && AshKernelField?.GetValue(ign) is RM_AshKernel kernel)
            {
                kernel.RebuildCells(ign.ashDepth);
            }
            return moved;
        }

        private static bool BiomeFreeOfForeignSand(BiomeDef biome)
        {
            if (biome == null) return false;
            if (FreeOfForeignSandCache.TryGetValue(biome, out bool free)) return free;
            free = true;
            if (biome.baseWeatherCommonalities != null)
            {
                foreach (WeatherCommonalityRecord r in biome.baseWeatherCommonalities)
                {
                    if (r?.weather != null && r.commonality > 0f && r.weather.sandRate > 0f)
                    {
                        free = false;
                        break;
                    }
                }
            }
            FreeOfForeignSandCache[biome] = free;
            return free;
        }

        /// <summary>IgnitionLaw contract: submits an animal/biome fire attempt (fire-hawk ember, furnace-beast bed,
        /// standing burn, fire rite) through Ignition so it enters the moving fuel edge with cause and actor lineage.</summary>
        public static bool SubmitAnimalFireAttempt(Map map, IntVec3 cell, float heat, string cause, Thing instigator)
        {
            if (map == null || !cell.InBounds(map) || heat <= 0f) return false;
            RM_IgnitionMapComponent ign = RM_IgnitionMapComponent.Of(map);
            if (ign != null)
            {
                return ign.SubmitFireAttempt(cell, heat, cause, instigator);
            }
            return FireUtility.TryStartFireIn(cell, map, heat, instigator);
        }

        /// <summary>AshAndBurn contract: reads Ignition's burn record for a cell (latest of LitTick / SpentTick, or -1).</summary>
        public static int BurnTickFromIgnition(Map map, IntVec3 c)
        {
            if (map == null || !c.InBounds(map)) return -1;
            BurnInfo info = RM_IgnitionBurnRead.At(map, c);
            if (!info.Known) return -1;
            return Math.Max(info.LitTick, info.SpentTick);
        }

        /// <summary>Live probe (jawa/static_call): reads Ignition's single ash store over <paramref name="rect"/>
        /// ("x,z,w,h" or "all") and also reports vanilla sandGridMax so one-store checks can verify sandGrid stays empty.</summary>
        public static string ProbeAsh(string rect)
        {
            Map m = Find.CurrentMap;
            if (m == null) return "error=no map";
            if (!TryRect(m, rect, out CellRect r)) return "error=bad rect '" + rect + "' (want x,z,w,h or all)";
            int cells = 0, ashed = 0, deep = 0;
            double sum = 0;
            float max = 0f, sandMax = 0f;
            bool hasSand = ModsConfig.OdysseyActive && m.sandGrid != null;
            foreach (IntVec3 c in r)
            {
                float d = AshDepthAt(m, c);
                cells++;
                sum += d;
                if (d > max) max = d;
                if (d >= RM_IgnitionMapComponent.AshVisibleDepth) ashed++;
                if (d >= RM_FireEcoKernel.AshDepthPerLevel - RM_FireEcoKernel.AshDepthEpsilon) deep++;
                if (hasSand)
                {
                    float sd = m.sandGrid.GetDepth(c);
                    if (sd > sandMax) sandMax = sd;
                }
            }
            return string.Format(System.Globalization.CultureInfo.InvariantCulture,
                "cells={0};ashed={1};deep={2};depthSum={3:0.000};max={4:0.000};sandGridMax={5:0.000};weather={6}",
                cells, ashed, deep, sum, max, sandMax, m.weatherManager?.curWeather?.defName);
        }

        /// <summary>Harness reset (jawa/static_call): clears Ignition's ash layer on the CURRENT map. Returns cells cleared.</summary>
        public static int ClearAsh()
        {
            Map m = Find.CurrentMap;
            RM_IgnitionMapComponent ign = ReadyComponent(m);
            if (ign == null || ign.ashDepth == null) return -1;
            int n = 0;
            for (int i = 0; i < ign.ashDepth.Length; i++)
            {
                if (ign.ashDepth[i] <= 0f) continue;
                ign.ashDepth[i] = 0f;
                n++;
            }
            if (n > 0 && AshKernelField?.GetValue(ign) is RM_AshKernel kernel)
            {
                kernel.RebuildCells(ign.ashDepth);
            }
            if (n > 0 && m.mapDrawer != null)
            {
                foreach (IntVec3 c in m.AllCells)
                {
                    if (c.GetPlant(m) != null)
                    {
                        m.mapDrawer.MapMeshDirty(c, MapMeshFlagDefOf.Things);
                    }
                }
            }
            return n;
        }

        /// <summary>Review/test staging (jawa/static_call): raises Ignition's ash over <paramref name="rect"/> ("x,z,w,h")
        /// on the CURRENT map to <paramref name="depth"/>. Returns the cells that hold at least depth.</summary>
        public static int LayAsh(string rect, float depth)
        {
            Map m = Find.CurrentMap;
            RM_IgnitionMapComponent ign = ReadyComponent(m);
            if (m == null || ign == null || ign.ashDepth == null || !TryRect(m, rect, out CellRect r)) return -1;
            int n = 0;
            bool changed = false;
            foreach (IntVec3 c in r)
            {
                if (!c.InBounds(m) || c.Impassable(m)) continue;
                int idx = ign.Idx(c);
                if (idx < 0 || idx >= ign.ashDepth.Length) continue;
                if (ign.ashDepth[idx] < depth)
                {
                    ign.ashDepth[idx] = depth;
                    changed = true;
                    if (m.mapDrawer != null && c.GetPlant(m) != null)
                    {
                        m.mapDrawer.MapMeshDirty(c, MapMeshFlagDefOf.Things);
                    }
                }
                if (ign.ashDepth[idx] >= depth - RM_FireEcoKernel.AshDepthEpsilon) n++;
            }
            if (changed && AshKernelField?.GetValue(ign) is RM_AshKernel kernel)
            {
                kernel.RebuildCells(ign.ashDepth);
            }
            return n;
        }

        /// <summary>Bar pyre_ruins_scorched (jawa/static_call): built floors over <paramref name="rect"/> ("x,z,w,h" or "all")
        /// and how many carry charred paint or Ignition ruin soot, "cells=N;floors=N;charred=N".</summary>
        public static string ProbeCharred(string rect)
        {
            Map m = Find.CurrentMap;
            if (m == null) return "error=no map";
            if (!TryRect(m, rect, out CellRect r)) return "error=bad rect '" + rect + "' (want x,z,w,h or all)";
            ColorDef charredDef = DefDatabase<ColorDef>.GetNamedSilentFail("RM_FE_Charred");
            if (charredDef == null) return "error=no ColorDef RM_FE_Charred";
            RM_IgnitionMapComponent ign = RM_IgnitionMapComponent.Of(m);
            int cells = 0, floors = 0, charred = 0;
            foreach (IntVec3 c in r)
            {
                cells++;
                TerrainDef t = m.terrainGrid.TerrainAt(c);
                if (t == null || !t.IsFloor || t.IsRoad || t.IsWater) continue;
                floors++;
                bool hasSoot = ign?.sootDepth != null && ign.Idx(c) is int idx && idx >= 0 && idx < ign.sootDepth.Length && ign.sootDepth[idx] > 0f;
                if (m.terrainGrid.ColorAt(c) == charredDef || hasSoot) charred++;
            }
            return "cells=" + cells + ";floors=" + floors + ";charred=" + charred;
        }

        private static bool TryRect(Map m, string rect, out CellRect r)
        {
            r = CellRect.Empty;
            if (rect.NullOrEmpty() || rect.Trim() == "all")
            {
                r = new CellRect(0, 0, m.Size.x, m.Size.z);
                return true;
            }
            string[] p = rect.Split(',');
            if (p.Length != 4 || !int.TryParse(p[0], out int x) || !int.TryParse(p[1], out int z) || !int.TryParse(p[2], out int w)
                || !int.TryParse(p[3], out int hgt) || w <= 0 || hgt <= 0)
            {
                return false;
            }
            r = new CellRect(x, z, w, hgt).ClipInsideMap(m);
            return true;
        }
    }
}
