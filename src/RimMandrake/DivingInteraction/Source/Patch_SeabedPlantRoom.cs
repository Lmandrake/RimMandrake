using System.Collections.Generic;
using System.Reflection.Emit;
using HarmonyLib;
using RimWorld;
using UnityEngine;
using Verse;

namespace RimMandrake.DivingInteraction
{
    // RIMMANDRAKE_FIND_WHY_THE_FOUR_SEA_FLOORS_GROW_NO_PLANTS. A sea floor has room for the plants of its sea.
    //
    // WildPlantSpawner plants nothing on a map that already holds as many plants as it wants, and it wants
    //   GetBaseDesiredPlantsCountAt(cell) x biome.plantDensity x (fertility, or 1 when a listed plant ignores fertility).
    // The base count is the cell's own fertility, or 0.1 on barren water. The floors' ground has fertility 0 on purpose
    // (no crop grows in it), so the base count of the dry floor was 0 and the wanted number of the whole map was 0:
    // completelyIgnoreFertility lets a plant STAND on such ground, but nothing ever asked for one. Read in a game on
    // 1.7.5041, 250 x 250, before this patch: wanted 0 on the Twilight floor (0 plants) and 5 on the Grey floor (none of its
    // list). The Scald and the Chill wanted only the tenth of a plant that each of their few liquid cells asks for.
    //
    // The rule: on a sea floor, barren ground counts as full ground (1) where a plant of the sea can stand. So
    // plantDensity means there what it means on soil: the share of that ground that carries a plant. Liquid counts as full
    // ground only where a listed plant names that liquid as its bed (wildTerrainTags); any other liquid keeps the
    // engine's 0.1. Ground that no listed plant can stand on asks for nothing: its share would be packed into the beds.
    //
    // Region.GetBaseDesiredPlantsCount sums the same method, so the local and the whole-map numbers agree.
    // Off with the setting seabedFloorLifeEnabled: SeaOfFloor is then empty and every map keeps the engine's numbers.
    public static class RM_SeabedPlantRoom
    {
        private static readonly Dictionary<BiomeDef, Dictionary<TerrainDef, bool>> Room =
            new Dictionary<BiomeDef, Dictionary<TerrainDef, bool>>();

        /// <summary>A floor of the seabed layer, or the dive hatch's pocket map, whose biome is the sea itself.</summary>
        public static bool IsSeaFloor(Map map)
        {
            if (map == null || RM_SeabedFloorLife.SeaOfFloor.Count == 0)
            {
                return false;
            }

            BiomeDef biome = map.Biome;
            return RM_SeabedFloorLife.SeaOfFloor.ContainsKey(biome)
                || (map.IsPocketMap && RM_SeabedFloorLife.SeaOfFloor.ContainsValue(biome));
        }

        /// <summary>Can a plant of this biome's list stand on this barren ground?</summary>
        public static bool HasRoom(BiomeDef biome, TerrainDef terrain)
        {
            if (!Room.TryGetValue(biome, out Dictionary<TerrainDef, bool> ofBiome))
            {
                Room[biome] = ofBiome = new Dictionary<TerrainDef, bool>();
            }

            if (!ofBiome.TryGetValue(terrain, out bool room))
            {
                room = biome.AllWildPlants.Any(p => CanStand(p, terrain));
                ofBiome[terrain] = room;
            }

            return room;
        }

        public static bool CanStand(ThingDef plant, TerrainDef terrain)
        {
            if (!plant.plant.completelyIgnoreFertility
                || (plant.plant.terrainBlacklist != null && plant.plant.terrainBlacklist.Contains(terrain)))
            {
                return false;
            }

            HashSet<string> beds = plant.plant.WildTerrainTags;
            return beds.Count == 0 ? !terrain.IsWater : terrain.tags != null && beds.Overlaps(terrain.tags);
        }
    }

    [HarmonyPatch(typeof(WildPlantSpawner), nameof(WildPlantSpawner.GetBaseDesiredPlantsCountAt))]
    public static class Patch_SeabedPlantRoom
    {
        public static void Postfix(IntVec3 c, Map ___map, ref float __result)
        {
            if (__result >= 1f || !RM_SeabedPlantRoom.IsSeaFloor(___map) || ___map.fertilityGrid.FertilityAt(c) > 0f)
            {
                return;
            }

            if (RM_SeabedPlantRoom.HasRoom(___map.Biome, c.GetTerrain(___map)))
            {
                __result = 1f;
            }
        }
    }

    // Regrowth. The engine's chance that a cell is looked at again is the wanted number divided by the number of FERTILE cells. A
    // floor has none or few, so the quotient is no chance at all: infinite, or not a number. On soil it is close to plantDensity,
    // so a floor uses plantDensity, and a cleared floor grows back at the pace of any other biome.
    [HarmonyPatch(typeof(WildPlantSpawner), nameof(WildPlantSpawner.CachedChanceFromDensity), MethodType.Getter)]
    public static class Patch_SeabedPlantRegrowChance
    {
        public static void Postfix(WildPlantSpawner __instance, Map ___map, ref float __result)
        {
            if (RM_SeabedPlantRoom.IsSeaFloor(___map))
            {
                __result = Mathf.Clamp01(___map.Biome.plantDensity * __instance.CurrentPlantDensityFactor);
            }
        }
    }

    // The engine sows in order: a kind waits until the kinds of lower wildOrder stand at 0.57 of their share nearby. Three kinds
    // of the Grey Sea come first and stand only in its brine channels and seeps, so away from those the other kinds waited for
    // plants that can never come: 7 plants on 100 cells of open ground where 22 were wanted, and no regrowth at all (read in a
    // game). On a sea floor a kind waits only where some kind of lower order can stand on that ground.
    [HarmonyPatch(typeof(WildPlantSpawner), "EnoughLowerOrderPlantsNearby")]
    public static class Patch_SeabedPlantOrder
    {
        public static IEnumerable<CodeInstruction> Transpiler(IEnumerable<CodeInstruction> instructions)
        {
            var roster = AccessTools.Field(typeof(BiomeDef), nameof(BiomeDef.wildPlants));
            var map = AccessTools.Field(typeof(WildPlantSpawner), "map");
            var filter = AccessTools.Method(typeof(Patch_SeabedPlantOrder), nameof(WithTerrainCompatiblePlants));
            bool found = false;
            foreach (CodeInstruction instruction in instructions)
            {
                if (!instruction.LoadsField(roster))
                {
                    yield return instruction;
                    continue;
                }

                found = true;
                // The biome is already on the stack. Pass the candidate cell and map to the filter.
                instruction.opcode = OpCodes.Ldarg_1;
                instruction.operand = null;
                yield return instruction;
                yield return new CodeInstruction(OpCodes.Ldarg_0);
                yield return new CodeInstruction(OpCodes.Ldfld, map);
                yield return new CodeInstruction(OpCodes.Call, filter);
            }

            if (!found)
            {
                throw new System.InvalidOperationException("Wild plant order check no longer reads BiomeDef.wildPlants.");
            }
        }

        private static List<BiomePlantRecord> WithTerrainCompatiblePlants(BiomeDef biome, IntVec3 cell, Map map)
        {
            List<BiomePlantRecord> roster = biome.wildPlants;
            if (!RM_SeabedPlantRoom.IsSeaFloor(map))
            {
                return roster;
            }

            TerrainDef terrain = cell.GetTerrain(map);
            return roster.FindAll(entry => RM_SeabedPlantRoom.CanStand(entry.plant, terrain));
        }
    }
}
