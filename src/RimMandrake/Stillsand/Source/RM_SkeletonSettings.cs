namespace RimMandrake.Stillsand
{
    // ════════════════════════════════════════════════════════════════════
    // STILLSAND_SKELETONS_TRACKS_1 §9 settings, reshaped for the 0.1.0 scope (bars 14, 15): no page of their own
    // any more (the one "Stillsand" page draws the skeleton switches and the slider). The switches read
    // RM_StillsandScope (which includes the master switch); "later" and "dropped" features read its compiled-off
    // values, whatever an old settings file says. The old "Stillsand: skeletons and horizon" file is no longer read.
    // ════════════════════════════════════════════════════════════════════
    public static class RM_SkeletonSettings
    {
        public static bool skeletonPlacementEnabled => RM_StillsandScope.Skeletons;
        /// <summary>Scribed by RM_StillsandScope.Expose; the page's one slider.</summary>
        public static int maxSkeletonsPerMap = 3;
        public static bool corpseToSkeletonEnabled => RM_StillsandScope.CorpseToSkeleton;  // later
        public static float corpseToSkeletonDays = 15f;
        public static bool boneHarpEnabled => RM_StillsandScope.BoneHarp;
        public static bool horizonWarningsEnabled => RM_StillsandScope.Horizon;            // dropped
        public static float horizonWarningHours = 3f;
        public static bool horizonPassersEnabled => RM_StillsandScope.Horizon;             // dropped
        public static bool dustSettledLetterEnabled => RM_StillsandScope.Horizon;          // dropped
    }
}
