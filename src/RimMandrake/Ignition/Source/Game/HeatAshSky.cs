// Heat (hot walls, source heat, Direct Sun read, shimmer), ash and the sky. Frames only in this first landing: each
// subsystem's behaviour lands with its bar (hot_wall, shimmer, ash, red_sun), test first.
using Verse;

namespace RimMandrake.Ignition
{
    public partial class RM_IgnitionMapComponent
    {
        private void InitHeat()
        {
        }

        private void TickHeat(int t)
        {
        }

        private void ExposeHeat()
        {
        }

        private void InitAsh()
        {
        }

        private void TickAsh(int t)
        {
        }

        private void ExposeAsh()
        {
            LookFloats(ref ashDepth, "ashDepth", N);
            LookFloats(ref sootDepth, "ashSootDepth", N);
        }

        /// <summary>Ash on a cell was cleared (a sweep, rain): reveal what it covered.</summary>
        public void OnAshCleared(IntVec3 c)
        {
        }

        private void TickSky(int t)
        {
        }

        private void UpdateSky()
        {
        }
    }
}
