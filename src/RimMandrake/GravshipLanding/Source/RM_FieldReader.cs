// Reads the whole map for the landing guide, a slice at a time, so that no frame waits for it. It asks the same question as the ghost
// (RM_LandingJudge.Read), and the answer for one cell is one byte (FieldCode).
using System;
using System.Diagnostics;
using Verse;

namespace RimMandrake.GravshipLanding
{
    public sealed class RM_FieldReader
    {
        public readonly Map map;
        public readonly int w, h;
        public readonly byte[] codes;
        /// <summary>The refusing thing itself, also in the strip along the map's edge where no ship may stand: for the marks on the screen.</summary>
        public readonly bool[] resists;
        public readonly bool[] rock, thick;
        private bool[] crushRock;
        private int next;

        public RM_FieldReader(Map map)
        {
            this.map = map;
            w = map.Size.x; h = map.Size.z;
            codes = new byte[w * h];
            resists = new bool[w * h];
            rock = new bool[w * h];
            thick = new bool[w * h];
        }

        /// <summary>Works for about `ms` milliseconds; true when the whole map is read.</summary>
        public bool Step(float ms)
        {
            int n = w * h;
            long end = Stopwatch.GetTimestamp() + (long)(ms * Stopwatch.Frequency / 1000f);
            while (next < 2 * n)
            {
                int stop = Math.Min(next + 256, next < n ? n : 2 * n);
                if (next < n)
                    for (; next < stop; next++)
                    {
                        Building e = map.edificeGrid[next];
                        rock[next] = e != null && RM_LandingJudge.IsRock(e.def);
                        RoofDef r = map.roofGrid.RoofAt(next);
                        thick[next] = r != null && r.isThickRoof;
                    }
                else
                {
                    if (crushRock == null) crushRock = RM_RockKernel.Crushable(rock, thick, w, h, GravshipLandingSettings.boulderCells, GravshipLandingSettings.rockSpurCells);
                    for (; next < stop; next++)
                    {
                        int i = next - n;
                        FieldCode code = RM_LandingJudge.CodeOf(map.cellIndices.IndexToCell(i), map, crushRock[i], out bool resist);
                        codes[i] = (byte)code;
                        resists[i] = resist;
                    }
                }
                if (Stopwatch.GetTimestamp() >= end) break;
            }
            return next >= 2 * n;
        }
    }
}
