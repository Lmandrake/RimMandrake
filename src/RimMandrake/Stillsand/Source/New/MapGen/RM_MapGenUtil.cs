using System.Collections.Generic;
using Verse;

namespace RimMandrake.Stillsand
{
    /// <summary>What the map generator has already promised to something else: the landing ship's footprint
    /// (GenStep_ReserveGravshipArea adds it to MapGenerator.UsedRects, grown by 2) and the rock island's own rect.</summary>
    public static class RM_MapGenUtil
    {
        public static IntVec3 StartOr(Map map, IntVec3 fallback)
        {
            return MapGenerator.PlayerStartSpotValid ? MapGenerator.PlayerStartSpot : fallback;
        }

        public static bool Reserved(IntVec3 c, int margin = 2)
        {
            List<CellRect> used = MapGenerator.UsedRects;
            if (used == null) return false;
            for (int i = 0; i < used.Count; i++)
            {
                if (used[i].ExpandedBy(margin).Contains(c)) return true;
            }
            return false;
        }

        public static bool Reserved(CellRect r, int margin = 2)
        {
            List<CellRect> used = MapGenerator.UsedRects;
            if (used == null) return false;
            for (int i = 0; i < used.Count; i++)
            {
                if (used[i].ExpandedBy(margin).Overlaps(r)) return true;
            }
            return false;
        }
    }
}
