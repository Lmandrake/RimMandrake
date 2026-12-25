using System;
using System.Diagnostics;
using System.Linq;
using Verse;

namespace RimMandrake.Stillsand
{
    /// <summary>Test probe (bar 16): runs N game ticks back to back and times them. 1x needs 16.7 ms a tick or less,
    /// 3x needs 5.6 ms or less.</summary>
    public static class RM_PerfProbe
    {
        public static string Run(string arg)
        {
            try
            {
                int n = int.TryParse((arg ?? "").Trim(), out int v) ? Math.Max(1, Math.Min(v, 20000)) : 600;
                double[] ms = new double[n];
                Stopwatch all = Stopwatch.StartNew();
                Stopwatch one = new Stopwatch();
                for (int i = 0; i < n; i++)
                {
                    one.Restart();
                    Find.TickManager.DoSingleTick();
                    ms[i] = one.Elapsed.TotalMilliseconds;
                }
                all.Stop();
                Array.Sort(ms);
                Map map = Find.CurrentMap;
                return "ticks=" + n + " mean=" + (all.Elapsed.TotalMilliseconds / n).ToString("0.00") + "ms median=" + ms[n / 2].ToString("0.00")
                    + "ms p95=" + ms[(int)(n * 0.95)].ToString("0.00") + "ms p99=" + ms[(int)(n * 0.99)].ToString("0.00") + "ms worst=" + ms[n - 1].ToString("0.00")
                    + "ms | budget 1x 16.7ms, 3x 5.6ms | maps=" + Find.Maps.Count + " pawnsOnMap=" + (map?.mapPawns.AllPawnsSpawnedCount ?? 0)
                    + " things=" + (map?.listerThings.AllThings.Count ?? 0) + " master=" + RM_StillsandScope.Master + " tick=" + Find.TickManager.TicksGame;
            }
            catch (Exception e) { return "ERR " + e; }
        }
    }
}
