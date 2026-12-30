using System.Collections.Generic;
using System.Reflection;
using System.Reflection.Emit;
using HarmonyLib;
using RimWorld;
using RimWorld.Planet;
using Verse;

namespace RimMandrake.SeaShores
{
    [StaticConstructorOnStartup]
    public static class RM_SeaShoresHarmony
    {
        public const string HarmonyId = "mandrake.rm.seashores";

        static RM_SeaShoresHarmony()
        {
            Harmony harmony = new Harmony(HarmonyId);
            RimMandrake.Shared.PatchApplier.Apply(harmony, Assembly.GetExecutingAssembly(), "RimMandrake.SeaShores");

            // WorldGenStep_Mutators.TryAddMutator is private static, so it
            // cannot be reached by attribute.
            MethodInfo tryAdd = AccessTools.Method(typeof(WorldGenStep_Mutators), "TryAddMutator");
            if (tryAdd == null)
            {
                Log.Warning("[RM_SeaShores] WorldGenStep_Mutators.TryAddMutator not found; "
                          + "fresh worldgen will lay vanilla coasts beside modded seas. "
                          + "Existing worlds are still healed on load.");
            }
            else
            {
                try
                {
                    harmony.Patch(tryAdd, prefix: new HarmonyMethod(
                        typeof(RM_Patch_TryAddMutator), nameof(RM_Patch_TryAddMutator.Prefix)));
                }
                catch (System.Exception e)
                {
                    Log.Warning("[RM_SeaShores] TryAddMutator patch failed: " + e.Message + "; "
                              + "fresh worldgen will lay vanilla coasts beside modded seas. "
                              + "Existing worlds are still healed on load.");
                }
            }
        }
    }

    // Vanilla CoastDirectionAt only ever sees BiomeDefOf.Ocean. Where it found
    // nothing, look again for a sea of ours and answer the same shape of answer:
    // same dedupe, same tile-hash-seeded pick, so the direction is stable across
    // loads and identical for every consumer (IsCoastal, Basin, RiverConfluence).
    [HarmonyPatch(typeof(World), nameof(World.CoastDirectionAt))]
    public static class RM_Patch_CoastDirectionAt
    {
        public static void Postfix(PlanetTile tile, ref Rot4 __result)
        {
            if (__result.IsValid || !RM_SeaShoresSettings.Cur.seasCountAsCoast || !tile.Valid)
            {
                return;
            }
            Tile t = tile.Tile;
            if (t?.PrimaryBiome == null || !t.PrimaryBiome.canBuildBase)
            {
                return;
            }
            WorldGrid grid = Find.WorldGrid;
            if (grid == null)
            {
                return;
            }

            // A local list: worldgen may ask from more than one thread, and a shared static list would be cleared under it.
            var tmpNeighbours = new List<PlanetTile>();
            grid.GetTileNeighbors(tile, tmpNeighbours);
            var dirs = new List<Rot4>();
            var coasts = new List<bool>();
            for (int i = 0; i < tmpNeighbours.Count; i++)
            {
                RM_SeaShoreExtension ext = RM_SeaShoreUtility.ExtensionOf(grid[tmpNeighbours[i]]?.PrimaryBiome);
                dirs.Add(ext != null ? grid.GetRotFromTo(tile, tmpNeighbours[i]) : Rot4.Invalid);
                coasts.Add(ext != null && ext.countsAsCoast);
            }
            List<Rot4> tmpDirs = RM_SeaKernel.CoastDirections(dirs, coasts);
            if (tmpDirs.Count == 0)
            {
                return;
            }

            Rand.PushState();
            Rand.Seed = tile.GetHashCode();
            int index = Rand.Range(0, tmpDirs.Count);
            Rand.PopState();
            __result = tmpDirs[index];
        }
    }

    // The bay, the peninsula, the island and every other coast shape of the game ask CoastAngleAt for the biome Ocean alone, and
    // read "no answer" as angle 0: beside a sea of ours their water lay on one fixed side of the map, wherever the globe had the
    // sea. The river delta takes the missing answer as a number and throws, and its map got no shore and no river at all (read in
    // a game 2026-12-30, prove_coast_shapes_live.py). The mountain shapes (valley, basin, plateau, chasm, cliffs) ask the same question and turn
    // to the sea with this answer too.
    [HarmonyPatch(typeof(World), nameof(World.CoastAngleAt))]
    public static class RM_Patch_CoastAngleAt
    {
        public static void Postfix(World __instance, PlanetTile tile, BiomeDef waterBiome, ref float? __result)
        {
            if (__result.HasValue || waterBiome != BiomeDefOf.Ocean || !RM_SeaShoresSettings.Cur.landformsFaceSeas)
            {
                return;
            }
            RM_SeaShoreUtility.ForgetLandformSea();
            BiomeDef sea = RM_SeaShoreUtility.SeaInPlaceOfOcean(tile);
            if (sea != null)
            {
                __result = __instance.CoastAngleAt(tile, sea);
            }
        }
    }

    // The old harbor walks from its house towards the water until a cell has the terrain tag Ocean, and lays its dock from there over
    // cells with that tag. The brine of the Grey Sea has no such tag, so the walk left the map, threw, and the harbor had no dock
    // (read in a game 2026-12-30, prove_islands_and_harbors_live.py). While the harbor is laid, the water of the sea that the map
    // lies beside carries the tag; afterwards it does not, because the same brine fills pools inland that are no ocean.
    [HarmonyPatch(typeof(TileMutatorWorker_Harbor), nameof(TileMutatorWorker_Harbor.GenerateCriticalStructures))]
    public static class RM_Patch_HarborFindsTheSea
    {
        private const string OceanTag = "Ocean";
        private const float Rock = 1f; // over the height that the game calls clear ground

        public class Lent
        {
            public List<TerrainDef> tagged = new List<TerrainDef>();
            public Dictionary<IntVec3, float> heights = new Dictionary<IntVec3, float>();
        }

        public static void Prefix(Map map, out Lent __state)
        {
            __state = null;
            BiomeDef sea = RM_SeaShoreUtility.LandformSeaOf(map);
            if (sea == null)
            {
                return;
            }
            __state = new Lent();
            foreach (TerrainDef water in new[] { RM_SeaShoreUtility.DeepTerrainOf(sea), RM_SeaShoreUtility.ShallowTerrainOf(sea) })
            {
                if (water == null || water.IsOcean)
                {
                    continue;
                }
                water.tags = water.tags ?? new List<string>();
                water.tags.Add(OceanTag);
                __state.tagged.Add(water);
            }
            // The game lays its largest clear rects over land and water alike and then drops each one with water in it, so on a map of
            // much water it finds no ground and builds no harbor. With the water read as rock, only dry ground is clear.
            MapGenFloatGrid elevation = MapGenerator.Elevation;
            foreach (IntVec3 c in map.AllCells)
            {
                if (c.GetTerrain(map).IsWater)
                {
                    __state.heights[c] = elevation[c];
                    elevation[c] = Rock;
                }
            }
        }

        // A finalizer runs after a throw too, so neither the tag nor the heights stay.
        public static void Finalizer(Lent __state)
        {
            if (__state == null)
            {
                return;
            }
            foreach (TerrainDef water in __state.tagged)
            {
                water.tags.Remove(OceanTag);
            }
            MapGenFloatGrid elevation = MapGenerator.Elevation;
            foreach (KeyValuePair<IntVec3, float> kv in __state.heights)
            {
                elevation[kv.Key] = kv.Value;
            }
        }
    }

    // The same shapes take their water from these three helpers, which read the LAND biome and then the vanilla ocean. On a map
    // beside a sea of ours the ocean's water is that sea's own. RM_SeaCoast answers for itself and is not changed by this.
    [HarmonyPatch(typeof(MapGenUtility), nameof(MapGenUtility.DeepOceanWaterTerrainAt))]
    public static class RM_Patch_DeepOceanWater
    {
        public static void Postfix(Map map, ref TerrainDef __result)
        {
            __result = RM_SeaShoreUtility.DeepTerrainOf(RM_SeaShoreUtility.LandformSeaOf(map)) ?? __result;
        }
    }

    [HarmonyPatch(typeof(MapGenUtility), nameof(MapGenUtility.ShallowOceanWaterTerrainAt))]
    public static class RM_Patch_ShallowOceanWater
    {
        public static void Postfix(Map map, ref TerrainDef __result)
        {
            __result = RM_SeaShoreUtility.ShallowTerrainOf(RM_SeaShoreUtility.LandformSeaOf(map)) ?? __result;
        }
    }

    [HarmonyPatch(typeof(MapGenUtility), nameof(MapGenUtility.BeachTerrainAt))]
    public static class RM_Patch_BeachTerrain
    {
        public static void Postfix(Map map, ref TerrainDef __result)
        {
            __result = RM_SeaShoreUtility.ExtensionOf(RM_SeaShoreUtility.LandformSeaOf(map))?.beachTerrain ?? __result;
        }
    }

    // Worldgen asks for vanilla Coast the moment CoastDirectionAt is valid —
    // which, thanks to the postfix above, now includes tiles beside our seas.
    // Substitute our mutator there so the shore is laid with the sea's water.
    // A tile that genuinely borders the vanilla ocean is left alone.
    public static class RM_Patch_TryAddMutator
    {
        public static void Prefix(Tile tile, PlanetLayer layer, ref TileMutatorDef mutator)
        {
            if (mutator != TileMutatorDefOf.Coast || RM_SeaShoresDefOf.RM_SeaCoast == null || tile == null)
            {
                return;
            }
            if (HasVanillaOceanNeighbour(tile.tile, layer))
            {
                return;
            }
            if (RM_SeaShoreUtility.PrimarySeaFor(tile.tile) == null)
            {
                return;
            }
            mutator = RM_SeaShoresDefOf.RM_SeaCoast;
        }

        public static bool HasVanillaOceanNeighbour(PlanetTile tile, PlanetLayer layer)
        {
            if (layer == null || !tile.Valid)
            {
                return false;
            }
            var tmpNeighbours = new List<PlanetTile>();
            layer.GetTileNeighbors(tile, tmpNeighbours);
            for (int i = 0; i < tmpNeighbours.Count; i++)
            {
                if (layer[tmpNeighbours[i]]?.PrimaryBiome == BiomeDefOf.Ocean)
                {
                    return true;
                }
            }
            return false;
        }
    }

    // A water body made of a sea's water serves that SEA's fish, not the land
    // map's. Mirrors vanilla SetFishTypes exactly, including its two size
    // curves, with one addition: a band pair that is empty falls back to the
    // other pair, because RUT_TheScald keeps its catches in freshwater_* while
    // its terrain declares waterBodyType Saltwater.
    [HarmonyPatch(typeof(WaterBody), nameof(WaterBody.SetFishTypes))]
    public static class RM_Patch_SetFishTypes
    {
        public static void Postfix(WaterBody __instance, ref bool ___shouldHaveFish,
            List<ThingDef> ___commonFish, List<ThingDef> ___uncommonFish)
        {
            if (!RM_SeaShoresSettings.Cur.seaCatchTables || __instance?.map == null)
            {
                return;
            }
            BiomeDef sea = RM_SeaShoreUtility.SeaForWaterBody(__instance);
            RM_SeaShoreExtension ext = RM_SeaShoreUtility.ExtensionOf(sea);
            if (!RM_SeaKernel.CatchTableApplies(true, true, sea != null, sea?.fishTypes != null, ext != null && ext.providesCatch))
            {
                return;
            }

            ___commonFish.Clear();
            ___uncommonFish.Clear();

            // Vanilla returns before rolling shouldHaveFish when the LAND biome
            // has no fishTypes at all, which is the common case beside a sea.
            if (RM_SeaKernel.RollShouldHaveFish(__instance.map.Biome.fishTypes != null))
            {
                ___shouldHaveFish = Rand.Chance(
                    FishingUtility.ChanceForCommonFishFromWaterBodySizeCurve.Evaluate(__instance.Size));
            }
            if (!___shouldHaveFish)
            {
                return;
            }

            bool uncommon = Rand.Chance(
                FishingUtility.ChanceForUncommonFishFromWaterBodySizeCurve.Evaluate(__instance.Size));
            bool salt = __instance.waterBodyType == WaterBodyType.Saltwater;

            if (RM_SeaShoreUtility.BandFor(sea.fishTypes, salt, uncommon: false)
                    .TryRandomElement(out FishChance common) && common?.fishDef != null)
            {
                ___commonFish.Add(common.fishDef);
            }
            if (uncommon && RM_SeaShoreUtility.BandFor(sea.fishTypes, salt, uncommon: true)
                    .TryRandomElement(out FishChance rare) && rare?.fishDef != null)
            {
                ___uncommonFish.Add(rare.fishDef);
            }
        }
    }

    // FishingUtility.GetCatchesFor reads `pawn.Map.Biome` twice, both times to
    // reach fishTypes.rareCatchesSetMaker — the one catch path SetFishTypes
    // does not cover, because it is rolled at fishing time rather than cached
    // on the water body. Redirect those two loads to the biome that owns the
    // CELL being fished; FishBiomeFor returns map.Biome unchanged everywhere
    // else, so a non-sea map is bit-for-bit vanilla.
    [HarmonyPatch(typeof(FishingUtility), nameof(FishingUtility.GetCatchesFor))]
    public static class RM_Patch_RareCatches
    {
        public static IEnumerable<CodeInstruction> Transpiler(IEnumerable<CodeInstruction> instructions)
        {
            MethodInfo getBiome = AccessTools.PropertyGetter(typeof(Map), nameof(Map.Biome));
            MethodInfo replacement = AccessTools.Method(typeof(RM_SeaShoreUtility),
                nameof(RM_SeaShoreUtility.FishBiomeFor));
            int hits = 0;

            foreach (CodeInstruction ci in instructions)
            {
                if (getBiome != null && replacement != null && ci.Calls(getBiome))
                {
                    hits++;
                    // Rewrite in place so labels and exception blocks on the
                    // original instruction survive; the Map is already on the
                    // stack, so push the cell (arg 1) and call our resolver.
                    ci.opcode = OpCodes.Ldarg_1;
                    ci.operand = null;
                    yield return ci;
                    yield return new CodeInstruction(OpCodes.Call, replacement);
                }
                else
                {
                    yield return ci;
                }
            }

            if (hits == 0)
            {
                Log.Warning("[RM_SeaShores] rare-catch transpiler matched no Map.Biome load in "
                          + "FishingUtility.GetCatchesFor; rare catches stay vanilla. "
                          + "Common and uncommon catches are unaffected.");
            }
        }
    }
}
