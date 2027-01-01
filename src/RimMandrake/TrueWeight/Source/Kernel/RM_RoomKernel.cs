// The room of a craft that weight no longer limits: no game, no Unity.
using System;

namespace RimMandrake.TrueWeight
{
    public static class RM_RoomKernel
    {
        /// <summary>How many places of a hold something takes. A place is one cell of hold floor: one full stack, as on a shelf.</summary>
        public static float Places(int count, int stackLimit, int crateCells, float bodySize, bool worn)
        {
            if (count <= 0) return 0f;
            if (bodySize > 0f) return count * Math.Max(0.5f, bodySize);     // a body, alive or dead
            if (crateCells > 0) return count * crateCells;                  // a packed building keeps its floor
            if (worn) return count * 0.1f;                                  // ten rifles or coats to a place
            return count / (float)Math.Max(1, stackLimit);
        }
    }
}
