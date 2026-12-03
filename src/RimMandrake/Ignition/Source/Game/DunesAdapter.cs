// The one adapter to Moving Dunes' burial service (plan.md: "Call Moving Dunes' burial/recovery path through one adapter").
// Moving Dunes is composed into mandrake.rm.biomes; Ignition holds no compile-time reference to it, so the public entry
// RimMandrake.MovingDunes.DuneBurialUtility.BuryThingsAt(IntVec3, Map, IEnumerable<Thing>, float) is found by name once.
// Absent (the mod not loaded): nothing is buried and the call says so.
using System.Collections.Generic;
using System.Reflection;
using Verse;

namespace RimMandrake.Ignition
{
    public static class RM_DunesAdapter
    {
        private static MethodInfo bury;
        private static bool looked;

        public static bool Available
        {
            get
            {
                if (!looked)
                {
                    looked = true;
                    System.Type t = GenTypes.GetTypeInAnyAssembly("RimMandrake.MovingDunes.DuneBurialUtility");
                    bury = t?.GetMethod("BuryThingsAt", BindingFlags.Public | BindingFlags.Static);
                    if (bury == null) Log.Warning("[Ignition] Moving Dunes' burial service is not loaded: sand caches are not made");
                }
                return bury != null;
            }
        }

        /// <summary>Bury `things` at `cell` in one Moving Dunes cache with `depth` of sand forced on the cell. True when a
        /// cache holds them.</summary>
        public static bool Bury(IntVec3 cell, Map map, List<Thing> things, float depth)
        {
            if (!Available || things == null || things.Count == 0) return false;
            return bury.Invoke(null, new object[] { cell, map, things, depth }) != null;
        }
    }
}
