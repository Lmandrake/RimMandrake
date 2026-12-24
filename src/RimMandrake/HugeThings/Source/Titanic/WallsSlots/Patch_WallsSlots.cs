using System.Collections.Generic;
using HarmonyLib;
using RimWorld;
using Verse;
using RimMandrake.HugeThings;

namespace RimMandrake.TitanicCreatures
{
    /// <summary>
    /// BIG_CREATURES_DESIGN_WALLS_AND_SLOTS §6 "caches must be cleared when a wall breaks": a building leaving the map drops every
    /// held crossing containing it the same tick, so a creature that held at a wall re-judges it as soon as part of it is gone
    /// (destroyed by anyone, deconstructed, minified). Off or with nothing held: one static read per despawn.
    /// </summary>
    [HarmonyPatch(typeof(Building), nameof(Building.DeSpawn))]
    internal static class Patch_Building_DeSpawn_WallsSlots
    {
        private static void Prefix(Building __instance)
        {
            if (!WallsSlotsUtility.AnyHeld || __instance == null || !__instance.Spawned) return;
            WallsSlotsUtility.NotifyDespawned(__instance.Map, __instance.OccupiedRect());
        }
    }

    /// <summary>
    /// §5.9: a built wall's CARD (the i button) says how wide a creature its run of wall holds back. It was a line on every wall's
    /// one-click pane until 2026-12-24 (the user: the pane keeps atmosphere and a sprinkling of critical information; the
    /// breakdown is behind the i). Only impassable, non-rock buildings, only while the rule is on.
    /// </summary>
    [HarmonyPatch(typeof(Building), nameof(Building.SpecialDisplayStats))]
    internal static class Patch_WallCard_WallsSlots
    {
        private static IEnumerable<StatDrawEntry> Postfix(IEnumerable<StatDrawEntry> __result, Building __instance)
        {
            foreach (StatDrawEntry row in __result) yield return row;
            Building b = __instance;
            if (!RM_HugeThingsSettings.WallsSlotsActive || b == null || !b.Spawned || b.def.passability != Traversability.Impassable) yield break;
            if (b.def.building == null || b.def.building.isNaturalRock || b is Building_TrunkBlocker || !b.def.destroyable) yield break;
            yield return WallsSlotsUtility.WallRow(b);
        }
    }
}
