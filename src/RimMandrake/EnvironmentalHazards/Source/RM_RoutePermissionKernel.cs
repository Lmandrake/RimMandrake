namespace RimMandrake.EnvironmentalHazards
{
    // A permission belongs to exactly one saved job chain. The driver's two
    // phases are outward=0 and return=1; completed or cancelled jobs have no scope.
    public static class RM_RoutePermissionKernel
    {
        public static bool Matches(int pawn, int map, int job, int actualPawn, int actualMap, int actualJob, int phase)
            => pawn == actualPawn && map == actualMap && job == actualJob && (phase == 0 || phase == 1);
        public static bool PhysicallyBlocked(float size, float threshold) => size > threshold;
        public static bool MayEnter(bool enabled, bool player, bool flying, bool armed, bool physical, bool permission)
            => !physical && !(enabled && player && !flying && armed && !permission);
        // The engine takes one customizer per path request, and a mechanic that finds the slot filled steps aside
        // (Direct Sun's sun-cost pathing, RM_SunHeatPatches.Postfix_GenerateNewPathRequest). This kit fills the slot
        // only when it has a cell to mark for the pawn: a body-size barrier on the map, a routine hazard armed on
        // the map, or a cell filter of the pawn.
        public static bool FillsPathSlot(bool anyBarriers, bool routine, bool anyRoutineHazard, bool filtered)
            => anyBarriers || (routine && anyRoutineHazard) || filtered;
    }
}
