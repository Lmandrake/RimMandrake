using System.Collections.Generic;
using HarmonyLib;
using RimWorld;
using Verse;
using Verse.AI;

namespace RimMandrake.Graffiti
{
    // GRAFFITI_FRAMEWORK_BUILD_1 family Taunt, "Come And Take It": raiders
    // bias toward breaching AT a taunt mark - the lure-layer funnel into a
    // prepared kill zone. Mechanism only; no taunt ThingDef/content ships
    // here (owner-voice work, reserved elsewhere) - a content pack marks a
    // mark's ModExtension_Graffiti.breachLure = true and this hook does
    // the rest generically.
    //
    // Real hook point (RimSage-verified, not guessed):
    // Verse.AI.BreachingGrid.FindBuildingToBreach() is the sole place a
    // raid's LordToil_AssaultColonyBreaching.UpdateCurrentBreachTarget()
    // picks WHICH building to breach - a pure nearest-with-most-
    // reachable-sides flood-fill from the raid's own breach start, with no
    // existing scoring hook to bias into. Postfixed rather than
    // transpiled: cheapest, safest way to override a single Thing result
    // without reimplementing the flood fill BreachingGrid itself owns.
    [StaticConstructorOnStartup]
    public static class BreachBiasHookMod
    {
        static BreachBiasHookMod()
        {
            var harmony = new Harmony("mandrake.rm.graffiti.breachbias");
            harmony.Patch(
                AccessTools.Method(typeof(BreachingGrid), nameof(BreachingGrid.FindBuildingToBreach)),
                postfix: new HarmonyMethod(typeof(BreachBiasHookMod), nameof(Postfix)));
            harmony.Patch(
                AccessTools.Method(typeof(BreachingGrid), nameof(BreachingGrid.CreateBreachPath)),
                postfix: new HarmonyMethod(typeof(BreachBiasHookMod), nameof(PathPostfix)));
        }

        private static bool addingLurePath;

        // The lure must lie ON the breach path. Vanilla's breach path is one
        // A* path from the raid's start to its destination, widened by the
        // breach radius; FindBuildingToBreach only considers buildings on it
        // (IsWorthBreachingBuilding is path-relative) and breachers only fire
        // from cells of its walk corridor (SafeUseableFiringPosition reads
        // ReachableGrid). So a glyph on a wall away from that one path was
        // never picked (visit 1, 2026-12-06: 1 of 13 reads), and widening
        // the pick alone would send raiders at a wall with no firing cell.
        // CreateBreachPath only ADDS cells to its grids, so a second call
        // from the same start to the lured wall adds a branch the raid can
        // walk and fire from; the pick postfix below then takes the lured
        // wall through vanilla's own three gates.
        public static void PathPostfix(BreachingGrid __instance, IntVec3 start, int breachRadius, int walkMargin, bool useAvoidGrid, IntVec3 end)
        {
            if (addingLurePath || !RM_GraffitiSettings.breachBiasEnabled)
            {
                return;
            }
            Map map = __instance.Map;
            if (map == null || !start.IsValid || !end.IsValid)
            {
                return;
            }
            Building lured = NearestLureWall(map, end);
            if (lured == null)
            {
                return;
            }
            addingLurePath = true;
            try
            {
                __instance.CreateBreachPath(start, lured.Position, breachRadius, walkMargin, useAvoidGrid);
                __instance.Notify_BuildingStateChanged(lured);
            }
            finally
            {
                addingLurePath = false;
            }
        }

        // The breachable building beside a lure mark nearest the raid's
        // destination (ties by thing id), with no path gate: the path is
        // what PathPostfix is about to add.
        private static Building NearestLureWall(Map map, IntVec3 dest)
        {
            var buildings = new List<Building>();
            var distSq = new List<long>();
            var ties = new List<int>();
            foreach (Thing markThing in map.listerThings.AllThings)
            {
                ModExtension_Graffiti ext = markThing.def.GetModExtension<ModExtension_Graffiti>();
                if (ext == null || !ext.breachLure)
                {
                    continue;
                }
                for (int i = 0; i < 9; i++)
                {
                    IntVec3 c = markThing.Position + GenAdj.AdjacentCellsAndInside[i];
                    if (!c.InBounds(map))
                    {
                        continue;
                    }
                    Building b = c.GetEdifice(map);
                    if (b != null && BreachingUtility.ShouldBreachBuilding(b))
                    {
                        IntVec3 d = b.Position - dest;
                        buildings.Add(b);
                        distSq.Add((long)d.x * d.x + (long)d.z * d.z);
                        ties.Add(b.thingIDNumber);
                        break;
                    }
                }
            }
            int best = RM_GraffitiKernel.ChooseLure(distSq, ties);
            return best < 0 ? null : buildings[best];
        }

        public static void Postfix(BreachingGrid __instance, ref Thing __result)
        {
            if (!RM_GraffitiSettings.breachBiasEnabled)
            {
                return;
            }
            if (__result == null)
            {
                // No breachable building found at all - nothing to bias.
                return;
            }
            Map map = __instance.Map;
            if (map == null)
            {
                return;
            }
            Building lured = FindLuredBuilding(__instance, map, __result);
            if (lured != null)
            {
                __result = lured;
            }
        }

        // Any breach-eligible building adjacent to (or itself carrying,
        // for a mark placed directly on a door/wall) a breachLure mark
        // wins over the plain-nearest pick, provided it passes the SAME
        // eligibility gates the original flood-fill used
        // (BreachingUtility.ShouldBreachBuilding /
        // IsWorthBreachingBuilding / at least one reachable adjacent
        // side) - this hook never sends raiders at a building the
        // original algorithm would have rejected outright.
        private static Building FindLuredBuilding(BreachingGrid grid, Map map, Thing fallback)
        {
            var buildings = new List<Building>();
            var distSq = new List<long>();
            var ties = new List<int>();
            foreach (Thing markThing in map.listerThings.AllThings)
            {
                ModExtension_Graffiti ext = markThing.def.GetModExtension<ModExtension_Graffiti>();
                if (ext == null || !ext.breachLure)
                {
                    continue;
                }
                Building candidate = FindEligibleBuildingNear(grid, map, markThing.Position);
                if (candidate != null)
                {
                    IntVec3 d = candidate.Position - fallback.Position;
                    buildings.Add(candidate);
                    distSq.Add((long)d.x * d.x + (long)d.z * d.z);
                    ties.Add(candidate.thingIDNumber);
                }
            }
            // the nearest luring building to the plain pick, not whichever mark the thing list happens to yield first
            int best = RM_GraffitiKernel.ChooseLure(distSq, ties);
            return best < 0 ? null : buildings[best];
        }

        private static Building FindEligibleBuildingNear(BreachingGrid grid, Map map, IntVec3 markCell)
        {
            for (int i = 0; i < 9; i++)
            {
                IntVec3 c = markCell + GenAdj.AdjacentCellsAndInside[i];
                if (!c.InBounds(map))
                {
                    continue;
                }
                List<Thing> thingList = c.GetThingList(map);
                for (int j = 0; j < thingList.Count; j++)
                {
                    if (thingList[j] is Building building
                        && BreachingUtility.ShouldBreachBuilding(building)
                        && BreachingUtility.IsWorthBreachingBuilding(grid, building)
                        && BreachingUtility.CountReachableAdjacentCells(grid, building) > 0)
                    {
                        return building;
                    }
                }
            }
            return null;
        }
    }
}
