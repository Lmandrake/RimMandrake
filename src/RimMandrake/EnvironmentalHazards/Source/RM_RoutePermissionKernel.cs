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
    }
}
