// The public burn read for other mods (contract AshAndBurn; plan.md §Ash: "Offer a mod read without a player report or map
// mark"). Ignition names no foreign item: a reader calls these by name (or through a load-guarded adapter) and gets the
// defaults when Ignition has no state for the map.
using Verse;

namespace RimMandrake.Ignition
{
    public struct BurnInfo
    {
        public bool Known;
        public bool Burning;
        public int LitTick;
        public int SpentTick;
        public string Cause;
        public string Actor;
    }

    public static class RM_IgnitionBurnRead
    {
        public static BurnInfo At(Map map, IntVec3 c) =>
            RM_IgnitionMapComponent.Of(map)?.BurnAt(c)
            ?? new BurnInfo { Cause = "unknown", Actor = "unknown", LitTick = -1, SpentTick = -1 };

        public static bool RecentBurn(Map map, IntVec3 c, int withinTicks) =>
            RM_IgnitionMapComponent.Of(map)?.RecentBurn(c, withinTicks) ?? false;

        public static int FrontCount(Map map) => RM_IgnitionMapComponent.Of(map)?.FrontCount ?? 0;

        public static IntVec3 FrontCentre(Map map) => RM_IgnitionMapComponent.Of(map)?.FrontCentre ?? IntVec3.Invalid;
    }

    /// <summary>One published flash (contract AirWave): a declared liquid group or a combustible gas cloud that met a
    /// spark, sent once per real group after deduplication.</summary>
    public sealed class FlashNotice
    {
        public string Id;
        public System.Collections.Generic.List<IntVec3> Cells;
        public int Tick;
        public double Strength;
        public FlashKind Kind;
        public string Cause;
    }

    /// <summary>The public AirWave read for other mods: the air-reach query and the flash notices. A subscriber that is
    /// absent or throws is safe (its fault is logged once and the others still hear).</summary>
    public static class RM_IgnitionAirWave
    {
        public static event System.Action<Map, FlashNotice> Flash;

        public static System.Collections.Generic.List<BlastCell> Reach(Map map, IntVec3 origin, float radius) =>
            RM_IgnitionMapComponent.Of(map)?.AirReach(origin, radius) ?? new System.Collections.Generic.List<BlastCell>();

        internal static void Publish(Map map, FlashNotice n)
        {
            System.Action<Map, FlashNotice> h = Flash;
            if (h == null) return;
            foreach (System.Delegate d in h.GetInvocationList())
            {
                try { ((System.Action<Map, FlashNotice>)d)(map, n); }
                catch (System.Exception e) { Log.ErrorOnce("[Ignition] a flash subscriber failed: " + e.Message, d.Method.GetHashCode()); }
            }
        }
    }
}
