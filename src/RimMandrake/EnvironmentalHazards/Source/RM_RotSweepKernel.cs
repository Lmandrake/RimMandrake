namespace RimMandrake.EnvironmentalHazards
{
    // The schedule of the accelerated-rot sweep (RM_MapComponent_AcceleratedRot). Item
    // RIMMANDRAKE_ISOLATE_GAME_FREEZES_SMALLEST_LIST_BEYOND_ONE_MOD: the sweep walked every thing on the map in ONE tick
    // every 250. On an RM_TheRot quicktest (41,460 things, 3,573 filth) that one tick took 185-475 ms (live, ArchBig,
    // 2026-12-03), a visible freeze every ~4 s at speed 1. The sweep now spreads its period over its ticks: tick phase p
    // of the period handles things p, p + 250, p + 500, ... of the list taken at the period's start. Each thing is still
    // handled once a period.
    // Kept free of Verse/Unity so the offline SelfTest compiles this exact file (RotSweepChecks).
    public static class RM_RotSweepKernel
    {
        // The first index that tick phase `phase` (0 .. interval-1) of a period handles in a list of `count` things; the
        // phase then handles every interval-th thing after it: for (i = First(..); i < count; i += interval). A phase outside
        // the period, a count under 1 or an interval under 1 handles nothing (First returns count).
        public static int First(int count, int phase, int interval)
        {
            if (count < 1 || interval < 1 || phase < 0 || phase >= interval)
            {
                return count < 0 ? 0 : count;
            }
            // strided, not contiguous: the things come in spawn order, so map-gen filth lies in long runs, and a contiguous
            // slice of a run thinned up to 33 ms of filth in one tick (live, 2026-12-03); a stride spreads every run
            return phase < count ? phase : count;
        }
    }
}
