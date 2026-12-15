using System.Collections.Generic;
using Verse;

namespace JawaBench.BridgeTools
{
    /// <summary>The empty stage of stage_map.py (called through jawa/static_call, args "current"): despawn every spawned
    /// non-pawn thing whose def.destroyable is false (SteamGeyser, ancient fixtures). jawa/clear_area and
    /// jawa/destroy_batch skip them, so a geyser stayed under the stage; a plant staged on its cell was lost on reload and
    /// the scene read UNKNOWN_THING (Ignition dn_steady_front, SteamGeyser49171 at (39,0,97), 2026-12-14).</summary>
    public static class JawaBenchStageUndestroyables
    {
        /// <returns>how many things were despawned.</returns>
        public static int DespawnUndestroyables(Map map)
        {
            var snapshot = new List<Thing>(map.listerThings.AllThings);
            int removed = 0;
            foreach (Thing t in snapshot)
            {
                if (t == null || !t.Spawned || t is Pawn || t.def.destroyable) continue;
                t.DeSpawn(DestroyMode.Vanish);
                removed++;
            }
            return removed;
        }
    }
}
