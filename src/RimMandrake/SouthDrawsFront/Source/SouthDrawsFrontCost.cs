using System;
using System.Diagnostics;
using System.Globalization;
using Verse;

namespace RimMandrake.SouthDrawsFront
{
    public static partial class SouthDrawsFrontPatches
    {
        private const int CostFrames = 40;

        /// <summary>Live probe (stage_draw_order_live.py --cost, by jawa/static_call): what the order costs a frame. Draws the current
        /// map again and again inside this one call, in turn with the order on and off, and gives the time of each in milliseconds.
        /// Other programs on the machine disturb a frame rate; the best and the middle of these times stay.</summary>
        public static string ProbeCost()
        {
            Map map = Find.CurrentMap;
            if (map == null || !installed)
                return "UNMEASURED no map";
            var ms = new[] { new double[CostFrames], new double[CostFrames] };
            bool was = SouthDrawsFrontSettings.southDrawsFront;
            int moved = Band.MovedOwned + Band.MovedLoose;
            try
            {
                for (int i = 0; i < CostFrames * 2; i++)
                {
                    SouthDrawsFrontSettings.southDrawsFront = i % 2 == 0;
                    long t = Stopwatch.GetTimestamp();
                    map.mapDrawer.DrawMapMesh();
                    map.dynamicDrawManager.DrawDynamicThings();
                    map.flecks.FleckManagerDraw();
                    ms[i % 2][i / 2] = (Stopwatch.GetTimestamp() - t) * 1000.0 / Stopwatch.Frequency;
                }
            }
            finally
            {
                SouthDrawsFrontSettings.southDrawsFront = was;
            }
            moved = (Band.MovedOwned + Band.MovedLoose - moved) / CostFrames;
            Array.Sort(ms[0]);
            Array.Sort(ms[1]);
            return string.Format(CultureInfo.InvariantCulture, "onBest={0:0.000};onMiddle={1:0.000};offBest={2:0.000};offMiddle={3:0.000};moved={4};frames={5}",
                ms[0][0], ms[0][CostFrames / 2], ms[1][0], ms[1][CostFrames / 2], moved, CostFrames);
        }
    }
}
