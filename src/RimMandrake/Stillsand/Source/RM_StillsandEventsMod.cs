using RimWorld;
using Verse;

namespace RimMandrake.Stillsand
{
    // ════════════════════════════════════════════════════════════════════
    // The event creatures' settings, reshaped for the 0.1.0 scope: the leviathans and the mirror beam are 0.2.0,
    // the horn 0.2.0 (SW layer), the den quest later. All read RM_StillsandScope's compiled-off values and have no
    // settings page; the old "Stillsand: event creatures" file is no longer read.
    // ════════════════════════════════════════════════════════════════════
    public static class RM_StillsandEventsSettings
    {
        public static bool mirrorBeamEnabled => RM_StillsandScope.Leviathans;
        public static bool mirrorBeamSharedSun = true;
        public static bool hornEnabled => RM_StillsandScope.KraytHorn;
        public static float hornAnswerChance = 0.15f;
        public static bool denQuestEnabled => RM_StillsandScope.DenQuest;

        public static bool EnabledFor(IncidentDef def)
        {
            return def != null && RM_StillsandScope.Leviathans;
        }

        public static float OddsFor(IncidentDef def)
        {
            return 1f;
        }
    }
}
