// T_RIBBON_NEVER_WRAPS_OFFLINE (RIMMANDRAKE_FIX_GIMMESOMESLACK_GROUND_CORDS_FLAT_ON_ONE_SEVEN; owner, ArchBig, RimWorld 1.7.5028, 2026-12-04: the
// Scrapper cords "now read industrial", flat dark lines). RimWorld 1.7's Map/Transparent shader clamps `_MainTex`, so a cord strand whose u ran past 1
// drew its picture's last column all along. A cord ribbon is now cut where u crosses a whole number (Core/UvRun.cs). These checks read the cut:
//   * every vertex u is in [0, 1] (no quad asks the sampler to wrap: the 1.7 fault);
//   * each vertex samples the texel Repeat would have sampled there (u less the run's base is the cord's own u less a whole number), so 1.6 draws
//     the same picture as before;
//   * every point of the cord is a station, in order, and each cut opens where the run before it closed (the ribbon keeps its shape, no gap);
//   * no quad's u runs backwards (a quad never spans a cut).
// The range: polylines of 2..60 points, segments 0 (repeated point) .. 3 cells, tiles 0.32 (128x32 strips), 0.52 (the shadow), 2.56 (Scrapper's
// 1024x32), S0 in [0, 1) and the hole leads' shifted S0 (negative and past 1), points that land exactly on a whole u.
// Plant(): the cut switched off (one run, u as the old ribbon wrote it) must fail the [0, 1] check, so the check can fail.
using System;
using System.Collections.Generic;
using RimMandrake.GimmeSomeSlack.Core;

namespace RimMandrake.GimmeSomeSlack.SelfTest
{
    internal static class UvRunChecks
    {
        private const double Tol = 1e-7;

        /// <summary>The cord's own u at a station (the old ribbon's u, interpolated along the segment).</summary>
        private static double GlobalU(IList<double> u, UvRun.Station s) => s.I == 0 ? u[0] : u[s.I - 1] + (u[s.I] - u[s.I - 1]) * s.T;

        /// <summary>The cut's faults for one cord, as text (null = none).</summary>
        internal static string Faults(IList<double> u, List<UvRun.Station> st)
        {
            if (u.Count == 0) return st.Count == 0 ? null : "stations for an empty cord";
            if (st.Count == 0 || !st[0].Opens || st[0].I != 0) return "the first station is not point 0 opening a run";
            int nextPoint = 1;
            for (int k = 0; k < st.Count; k++)
            {
                UvRun.Station s = st[k];
                if (!double.IsFinite(s.U) || !double.IsFinite(s.T)) return "station " + k + " has non-finite coordinates";
                if (s.U < -Tol || s.U > 1 + Tol) return "station " + k + " u " + s.U + " is outside [0, 1]";
                double g = GlobalU(u, s), frac = g - s.U;
                if (Math.Abs(frac - Math.Round(frac)) > 1e-6) return "station " + k + " samples u " + s.U + " where the cord's u is " + g + " (not a whole number apart)";
                if (k == 0) continue;
                UvRun.Station p = st[k - 1];
                if (s.I < p.I || (s.I == p.I && s.T < p.T - Tol)) return "station " + k + " goes back along the cord";
                if (s.Opens)
                {
                    // the same place: the same segment and fraction, or the end of one segment and the start of the next
                    bool samePlace = (s.I == p.I && Math.Abs(s.T - p.T) <= Tol) || (s.I == p.I + 1 && p.T >= 1 - Tol && s.T <= Tol);
                    if (!samePlace) return "station " + k + " opens a run away from where the run before closed";
                    if (s.U > Tol) return "station " + k + " opens a run at u " + s.U + ", not 0";
                }
                else if (s.U < p.U - Tol) return "station " + k + " u runs backwards inside a quad (" + p.U + " to " + s.U + ")";
                if (!s.Opens && s.T == 1)
                {
                    if (s.I != nextPoint) return "point " + nextPoint + " is missing (station " + k + " is point " + s.I + ")";
                    nextPoint++;
                }
            }
            if (nextPoint != u.Count) return "only " + nextPoint + " of " + u.Count + " points are stations";
            return null;
        }

        private static List<double> Cord(Random r, int n, double tile, double s0)
        {
            var u = new List<double>(n);
            double cur = s0 * 4.0;
            for (int i = 0; i < n; i++)
            {
                if (i > 0)
                {
                    double seg = r.Next(10) == 0 ? 0 : r.NextDouble() * (r.Next(4) == 0 ? 3.0 : 0.2);
                    cur += seg / tile;
                    // now and then a point lands exactly on a whole u
                    if (r.Next(7) == 0) cur = Math.Ceiling(cur);
                }
                u.Add(cur);
            }
            return u;
        }

        internal static void Run()
        {
            var st = new List<UvRun.Station>();
            var r = new Random(20261204);
            int cords = 0, cuts = 0;
            string first = null;
            foreach (double tile in new[] { 0.32, 0.52, 2.56 })
                for (int c = 0; c < 4000; c++)
                {
                    int n = 2 + r.Next(59);
                    double s0 = c % 5 == 0 ? r.NextDouble() * 6 - 2 : r.NextDouble();   // a hole lead's S0 is shifted past [0, 1)
                    List<double> u = Cord(r, n, tile, s0);
                    UvRun.Stations(u, st);
                    cords++;
                    foreach (UvRun.Station s in st) if (s.Opens) cuts++;
                    string f = Faults(u, st);
                    if (f != null && first == null) first = "tile " + tile + " cord " + c + ": " + f;
                }
            Program.Check(first == null, "T_RIBBON_NEVER_WRAPS_OFFLINE: " + (first ?? "ok") + " (" + cords + " cords, " + cuts + " runs)");
            // the fixed cases: a whole cord inside one repeat is one run with no cut; a cord over 2.5 repeats is cut twice
            UvRun.Stations(new List<double> { 0.1, 0.5, 0.9 }, st);
            Program.Check(st.Count == 3 && Faults(new List<double> { 0.1, 0.5, 0.9 }, st) == null, "T_RIBBON_NEVER_WRAPS_OFFLINE: a cord inside one repeat is one run of its 3 points (" + st.Count + " stations)");
            var two = new List<double> { 0.2, 1.4, 2.7 };
            UvRun.Stations(two, st);
            int opens = 0;
            foreach (UvRun.Station s in st) if (s.Opens) opens++;
            Program.Check(opens == 3 && st.Count == 7 && Faults(two, st) == null, "T_RIBBON_NEVER_WRAPS_OFFLINE: u 0.2 to 2.7 is three runs, seven stations (" + opens + " runs, " + st.Count + " stations)");
            Console.WriteLine("ribbon cut: " + cords + " cords, " + cuts + " runs, first fault: " + (first ?? "none"));
        }

        /// <summary>The cut switched off: one run with the cord's own u, as the ribbon wrote it before the fix. The check must name it.</summary>
        internal static void Plant()
        {
            var u = new List<double> { 0.3, 1.2, 2.9 };
            var old = new List<UvRun.Station>();
            for (int i = 0; i < u.Count; i++) old.Add(new UvRun.Station { I = i, T = 1, U = u[i], Opens = i == 0 });
            var nonFinite = new List<UvRun.Station>();
            var shortRun = new List<double> { 0.2, 0.7 };
            UvRun.Stations(shortRun, nonFinite);
            UvRun.Station bad = nonFinite[1];
            bad.U = double.NaN;
            nonFinite[1] = bad;
            Program.Check(Faults(shortRun, nonFinite) != null, "T_RIBBON_NEVER_WRAPS_OFFLINE plant: a NaN U is refused");

            string f = Faults(u, old);
            Program.Check(f != null && f.Contains("outside [0, 1]"), "T_RIBBON_NEVER_WRAPS_OFFLINE plant: the uncut ribbon is named (" + (f ?? "NOT CAUGHT") + ")");
        }
    }
}
