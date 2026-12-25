using Verse;

namespace RimMandrake.Stillsand
{
    // ════════════════════════════════════════════════════════════════════
    // The dune gale's settings, reshaped for the 0.1.0 scope: the gale is one settings row (0.3.0): every switch reads
    // RM_StillsandScope.DuneGale. The old "Stillsand: dune gale"
    // file is no longer read. Pawns a gale already took are held and returned by FlowWorks' taken-by-land
    // service (RM_GaleTakenPolicy stays registered), so they still come back.
    // ════════════════════════════════════════════════════════════════════
    public static class RM_DuneGaleSettings
    {
        public static bool galeEnabled => RM_StillsandScope.DuneGale;
        public static float galeFrequency = 1f;
        public static bool carryEnabled => RM_StillsandScope.DuneGale;
        public static bool emergenceEnabled => RM_StillsandScope.DuneGale;
        public static bool seedingEnabled => RM_StillsandScope.DuneGale;

        public static bool EmergenceAllowed(string key)
        {
            return RM_StillsandScope.DuneGale;
        }
    }
}
