// Which of two planet layers on ONE sphere is drawn: the surface, or the sea floor that is its geometric twin.
// Verse-free: SelfTest/DivingFuzz.cs compiles this file alone.
namespace RimMandrake.DivingInteraction
{
    public static class RM_SharedSphereKernel
    {
        /// <summary>True when a layer stands down for its twin on the same sphere. The one that is viewed is drawn; when neither is viewed
        /// (from orbit, or as the backdrop of a map in space) the surface of the planet is drawn, and nothing under it.</summary>
        public static bool StandsDown(bool selected, bool twinSelected, bool surface)
        {
            return twinSelected || !selected && !surface;
        }
    }
}
