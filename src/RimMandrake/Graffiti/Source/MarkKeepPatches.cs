using System.Collections.Generic;
using HarmonyLib;
using RimWorld;
using Verse;

namespace RimMandrake.Graffiti
{
    // Fix pass A-F11 and A-F23. A mark is paint on a wall, kept as a thing on the floor cell in front of it. The game treats that thing as
    // floor dirt in three places, and the paint went with it, with no word to the player:
    //  - GenSpawn.SpawningWipes: anything not standable spawned on the cell (a bed, a shelf, a chunk) wiped "the filth" under it;
    //  - FilthMaker.RemoveAllFilth: a floor laid, removed or smoothed on the cell cleared it;
    //  - SmoothableWallUtility.SmoothWall: smoothing the rock replaces it with its smoothed form, which WallLossPatch read as the wall lost.
    // Now a mark stays through all three: the wall it is on still stands. Only a building that fills the cell itself (a wall, a door)
    // still wipes it, as before: there is no floor in front of the wall any more.
    [StaticConstructorOnStartup]
    public static class MarkKeepPatches
    {
        /// <summary>True while the game smooths a rock wall: the wall is replaced, not lost.</summary>
        internal static bool smoothing;

        static MarkKeepPatches()
        {
            var h = new Harmony("mandrake.rm.graffiti.markkeep");
            h.Patch(AccessTools.Method(typeof(GenSpawn), nameof(GenSpawn.SpawningWipes)), postfix: new HarmonyMethod(typeof(MarkKeepPatches), nameof(WipesPostfix)));
            h.Patch(AccessTools.Method(typeof(FilthMaker), nameof(FilthMaker.RemoveAllFilth)), prefix: new HarmonyMethod(typeof(MarkKeepPatches), nameof(RemoveAllFilthPrefix)));
            h.Patch(AccessTools.Method(typeof(SmoothableWallUtility), nameof(SmoothableWallUtility.SmoothWall)),
                prefix: new HarmonyMethod(typeof(MarkKeepPatches), nameof(SmoothPrefix)), finalizer: new HarmonyMethod(typeof(MarkKeepPatches), nameof(SmoothFinalizer)));
        }

        internal static bool IsMarkDef(BuildableDef d)
        {
            return d is ThingDef td && td.thingClass != null && typeof(Filth_Mark).IsAssignableFrom(td.thingClass);
        }

        /// <summary>Does a thing of this def, spawned on a mark's cell, leave the mark? Yes unless it fills the cell (wall, door, rock).</summary>
        internal static bool KeepsMark(BuildableDef newDef)
        {
            ThingDef nd = newDef as ThingDef;
            if (nd == null) return true;                                   // a terrain: the floor is not the wall
            if (nd.IsDoor) return false;
            return !(nd.passability == Traversability.Impassable && nd.fillPercent >= 0.99f);
        }

        public static void WipesPostfix(BuildableDef newEntDef, BuildableDef oldEntDef, ref bool __result)
        {
            if (__result && IsMarkDef(oldEntDef) && KeepsMark(newEntDef)) __result = false;
        }

        private static readonly List<Filth> toRemove = new List<Filth>();

        /// <summary>The game's own removal, leaving marks alone.</summary>
        public static bool RemoveAllFilthPrefix(IntVec3 c, Map map)
        {
            if (map == null || !c.InBounds(map)) return true;
            List<Thing> list = c.GetThingList(map);
            bool anyMark = false;
            for (int i = 0; i < list.Count; i++) if (list[i] is Filth_Mark) { anyMark = true; break; }
            if (!anyMark) return true;
            toRemove.Clear();
            for (int i = 0; i < list.Count; i++) if (list[i] is Filth f && !(f is Filth_Mark)) toRemove.Add(f);
            foreach (Filth f in toRemove) if (!f.Destroyed) f.Destroy();
            toRemove.Clear();
            return false;
        }

        public static void SmoothPrefix() { smoothing = true; }

        public static System.Exception SmoothFinalizer(System.Exception __exception) { smoothing = false; return __exception; }
    }
}
