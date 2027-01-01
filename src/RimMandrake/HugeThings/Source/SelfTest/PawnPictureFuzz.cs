// Huge Things, which creatures are clicked on their picture because the picture is large (Kernel/RM_PawnPictureKernel.cs). The
// oracle is written from the requirement: a race is opted in when one picture of one of its kinds is 3 cells or longer on a side,
// whatever its body size, and only when nothing else opted it in. It counts in hundredths of a cell, as whole numbers.
//   pawnpicture  the named cases (at 3, just under, female, no kinds, bad sizes, several kinds), then random rosters
using System;
using System.Collections.Generic;
using System.Linq;
using K = RimMandrake.HugeThings.RM_PawnPictureKernel;
using F = RimMandrake.HugeThings.RM_HugeFootprintKernel;

namespace RimMandrake.HugeThings.SelfTest
{
    internal static class PawnPictureFuzz
    {
        public static long Cases, Checks;
        public static readonly string[] Families = { "pawnpicture" };

        private const int Limit = 300;      // the bar, in hundredths of a cell: 3.0 cells
        private static float smallestIn = float.PositiveInfinity, largestOut = float.NegativeInfinity;
        private static long racesIn, racesOut;

        private static void Check(bool ok, string msg)
        {
            Checks++;
            if (!ok) throw new Exception(msg);
        }

        private static bool Never(string race) => false;

        /// <summary>One race "a" with these pictures: is it opted in?</summary>
        private static bool One(params (float x, float y)[] pictures)
            => K.RacesToOptIn(pictures.Select(p => ("a", p.x, p.y)), Never).Count == 1;

        private static void Named()
        {
            float under = MathF.BitDecrement(3f);
            Check(One((3f, 3f)), "a picture of exactly 3 cells is not opted in");
            Check(!One((under, under)), "a picture just under 3 cells is opted in");
            Check(One((3f, 1f)) && One((1f, 3f)), "the longer side does not decide");
            Check(One((1.2f, 1.2f), (4.9f, 4.9f)), "a small body picture hides a large female picture");
            Check(One((4.9f, 4.9f), (1.2f, 1.2f)), "a small female picture hides a large body picture");
            Check(One((0.8f, 0.8f), (1.5f, 1.5f), (3.4f, 3.4f)), "the largest life stage does not decide");
            Check(!One(), "a race with no picture is opted in");
            Check(K.RacesToOptIn<string>(null, Never).Count == 0, "no list of pictures is not an empty answer");
            foreach (float bad in new[] { float.NaN, 0f, -0f, -1f, -7f, float.PositiveInfinity, float.NegativeInfinity })
            {
                Check(!One((bad, bad)), "drawSize " + bad + " opts in");
                Check(!One((bad, 7f)) && !One((7f, bad)), "a picture with a side of " + bad + " opts in");
                Check(One((bad, bad), (7f, 7f)) && One((7f, 7f), (bad, bad)), "drawSize " + bad + " hides a good picture of the same race");
            }
            // several kinds of one race, among the kinds of another
            List<string> got = K.RacesToOptIn(new[] { ("a", 1f, 1f), ("b", 2.9f, 2.9f), ("a", 7.4f, 7.4f), ("b", 1f, 1f), ("a", 2f, 2f) }, Never);
            Check(got.SequenceEqual(new[] { "a" }), "the largest picture of several kinds does not decide: " + string.Join(",", got));
            // opted in already (tiered, or by its XML): not counted again
            got = K.RacesToOptIn(new[] { ("titan", 9f, 9f), ("b", 7.9f, 7.9f), ("titan", 5f, 5f) }, r => r == "titan");
            Check(got.SequenceEqual(new[] { "b" }), "a race that is opted in already is counted again: " + string.Join(",", got));
            // the opt-in is worth something at the bar: the shipped click box (fraction 0.6, scale 1) is wider than the one vanilla cell
            Check(F.HitboxSide(K.MinDrawn, 0.6f, 1f) >= 2, "a picture at the bar gets no more than vanilla's one cell");
        }

        internal static string CaseRoster(int seed, bool tally = false)
        {
            Named();
            var r = new Random(seed);
            int races = r.Next(0, 8);
            var pictures = new List<(int race, float x, float y)>();
            var best = new int[races];          // hundredths of a cell; 0 = no picture that is drawn
            var already = new bool[races];
            float[] bad = { float.NaN, 0f, -3f, float.PositiveInfinity };
            for (int i = 0; i < races; i++)
            {
                already[i] = r.Next(4) == 0;
                int longest = r.Next(2) == 0 ? Limit : 2000;    // half of the races have no picture over the bar
                for (int p = r.Next(0, 7); p > 0; p--)
                {
                    // near the bar half of the time, else anything from a rat to the longest creature
                    int x = r.Next(2) == 0 ? r.Next(Limit - 3, longest == Limit ? Limit : Limit + 4) : r.Next(20, longest);
                    int y = r.Next(2) == 0 ? x : r.Next(20, longest == Limit ? Limit : Limit + 4);
                    bool spoilt = r.Next(6) == 0;
                    bool spoilX = r.Next(2) == 0;
                    float b = bad[r.Next(bad.Length)];
                    pictures.Add((i, spoilt && spoilX ? b : x / 100f, spoilt && !spoilX ? b : y / 100f));
                    if (!spoilt) best[i] = Math.Max(best[i], Math.Max(x, y));
                }
            }
            // the kinds of a race stand anywhere in the def list
            pictures = pictures.OrderBy(_ => r.Next()).ToList();
            List<int> got = K.RacesToOptIn(pictures, i => already[i]);
            Check(got.Distinct().Count() == got.Count, "a race is counted twice");
            for (int i = 0; i < races; i++)
            {
                bool want = best[i] >= Limit && !already[i];
                Check(got.Contains(i) == want, "race " + i + " largest " + best[i] / 100f + " already " + already[i] + ": opted in " + got.Contains(i) + ", the picture says " + want);
                if (!tally || already[i] || best[i] == 0) continue;
                if (want) { racesIn++; smallestIn = Math.Min(smallestIn, best[i] / 100f); }
                else { racesOut++; largestOut = Math.Max(largestOut, best[i] / 100f); }
            }
            return string.Join(",", got);
        }

        public static bool Run(double scale, int? one, string only)
        {
            int fails = 0, n = one.HasValue ? 1 : Math.Max(1, (int)(6000 * scale));
            for (int i = 0; i < n; i++)
            {
                int seed = one ?? i + 1;
                Cases++;
                try { if (CaseRoster(seed, true) != CaseRoster(seed)) throw new Exception("the same seed gave two answers"); }
                catch (Exception e)
                {
                    if (fails++ < 3) Console.WriteLine("FAIL pawnpicture seed " + seed + ": " + e.Message);
                }
            }
            Console.WriteLine((fails == 0 ? "ok   " : "FAIL ") + "pawnpicture: " + n + " cases, " + fails + " failed; smallest picture opted in "
                              + smallestIn + ", largest left out " + largestOut + ", limit " + K.MinDrawn + " cells; " + (racesIn + racesOut) + " races read ("
                              + racesIn + " in, " + racesOut + " out)");
            return fails == 0;
        }
    }
}
