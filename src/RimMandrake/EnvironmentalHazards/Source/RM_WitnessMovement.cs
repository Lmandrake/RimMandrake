using Verse;
namespace RimMandrake.EnvironmentalHazards
{
    public static class RM_WitnessMovement
    {
        public static void Position_Prefix(Thing __instance, out IntVec3 __state) => __state=__instance.Position;
        public static void Position_Postfix(Thing __instance, IntVec3 __state)
        {
            Pawn p=__instance as Pawn;
            if (p?.Map != null && p.Spawned && RM_WitnessSettings.enabled)
                p.Map.GetComponent<RM_MapComponent_WitnessEvidence>().Moved(p,__state,p.Position);
        }
    }
}
