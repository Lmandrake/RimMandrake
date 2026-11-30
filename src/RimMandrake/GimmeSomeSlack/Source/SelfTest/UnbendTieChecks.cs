// T_UNBEND_TIES_STAY_WITH_THE_LAY (quiet scan of CordSlacken.cs): CordSlacken.Unbend eases a strand's bends and moves the strand's tied loops (the ties list the caller
// passes in) along with the cord it lengthens. It returns null when a bend is left, and the caller then keeps the strand as it was: its tied loops must be where they
// were. A list that came back shifted by a lay the caller never took puts the tie band's arc (CordTie.S0..S1) off the loop it holds, and the bend bar then reads that
// loop's own turning as a bend.
// The scenes: a cord with two hairpins, a tied loop near its far end (a strip plug's), over open floor, hairpin sizes and places swept. Every scene that ends in null leaves the
// ties as they were; a scene that ends in a strand carries the ties by the length that it gained (the tied loop stays on its own cord).
using System;
using System.Collections.Generic;
using System.Linq;
using RimMandrake.GimmeSomeSlack.Core;
using RimMandrake.Shared.Slack;

namespace RimMandrake.GimmeSomeSlack.SelfTest
{
    internal static class UnbendTieChecks
    {
        internal static void Run()
        {
            int scenes = 0, nulls = 0, taken = 0, shiftedOnNull = 0, wrongOnTaken = 0;
            string firstBad = null;
            var w = new CordWorld(24, 24);
            // tail: the cord past the second hairpin; at 1.2 that hairpin lies inside the end pin (1.4 cells) and cannot be eased, so the strand is eased by its first hairpin only
            foreach (double tail in new[] { 1.2, 3.5 })
            foreach (double a1 in new[] { 4.0, 5.0 })
            foreach (double gap in new[] { 2.2, 3.0, 4.0 })
            foreach (double wd in new[] { 0.35, 0.5, 0.7 })
            foreach (double ht in new[] { 0.2, 0.3, 0.45 })
            {
                var way = new List<V2> { new V2(2, 10), new V2(a1, 10), new V2(a1 - wd, 10 + ht), new V2(a1 + 0.1, 10), new V2(a1 + gap, 10), new V2(a1 + gap - wd, 10 + ht), new V2(a1 + gap + 0.1, 10), new V2(a1 + gap + tail, 10) };
                List<V2> P = Geo.Resample(way, 0.05);
                double L = Geo.Length(P);
                var ties = new List<CordTie> { new CordTie { S0 = L - Math.Min(1.3, tail * 0.75), S1 = L - 0.2, At = P[P.Count - 8], Angle = 0 } };
                CordTie before = ties[0];
                List<V2> r = CordSlacken.Unbend(w, P, 0.22, tail < 2 ? 1.4 : 0.22, null, null, q => true, ties, 0, 0);
                scenes++;
                if (r == null)
                {
                    nulls++;
                    if (ties[0].S0 != before.S0 || ties[0].S1 != before.S1)
                    {
                        shiftedOnNull++;
                        firstBad = firstBad ?? $"tail {tail} a1 {a1} gap {gap} wd {wd} ht {ht}: tie {before.S0:0.00000}..{before.S1:0.00000} came back {ties[0].S0:0.00000}..{ties[0].S1:0.00000} with the strand kept";
                    }
                }
                else
                {
                    taken++;
                    double grow = Geo.Length(r) - L;
                    if (Math.Abs(ties[0].S0 - (before.S0 + grow)) > 1e-6 || Math.Abs(ties[0].S1 - (before.S1 + grow)) > 1e-6) wrongOnTaken++;
                }
            }
            Console.WriteLine($"unbend ties: {scenes} scenes, {taken} eased, {nulls} kept, {shiftedOnNull} kept with ties shifted, {wrongOnTaken} eased with ties off by the growth");
            if (firstBad != null) Console.WriteLine("  first: " + firstBad);
            Program.Check(shiftedOnNull == 0, $"Unbend returns null: the ties stay as they were ({shiftedOnNull} of {nulls} kept strands came back with shifted ties)");
            Program.Check(wrongOnTaken == 0, $"Unbend returns a strand: its tail ties move by the length it gained ({wrongOnTaken} of {taken} off)");
            Program.Check(taken > 0 && nulls > 0, $"the sweep holds both outcomes ({taken} eased, {nulls} kept)");
        }
    }
}
