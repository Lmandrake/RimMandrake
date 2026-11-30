// T_SLACK_TIES_STAY_ON_THE_CORD (quiet scan of CordSlacken.cs, bars no_unforced_sharp_turn and cords_never_repeat): a strand's tied loops (CordTie, the arc S0..S1 of its own
// cord that a strip plug's strain-relief loop takes) must lie on the cord the strand draws. CordSlacken.Slacken and CordSlacken.VaryLoop move the ties list they are given by
// the length they add, and only when they return a lay. A caller that then does not take that lay (the twin pass lays the same lead again on other streams, for the
// twin pass to choose among, and takes none of them into the strand) must hand them a copy. The twin pass did not: on the Modern and Scrapper colonies and the fuzz
// worlds, 10 of 84 first strands with a tied loop came out with the tie arc 6 cells past the cord's end (the strand 4.9 cells long, the tie at 8.50..9.71), and the bend
// bar then read the loop's own turning as a bend.
// Three readings:
//   colonies  every strand of the owner's sitting colonies (Modern, Scrapper), every twin shape the pass drew with the lead, and every draw LayEdge weighed
//             (CordBuilder.DrawTrace), keeps each tie arc on its cord, with the loop's points inside it;
//   seq 94    the fuzz's first failing sequence, built whole step by step, every draw read (the kept piece holds no tied loop after the fix, the draws do);
//   sweep     Slacken and VaryLoop on a cord with a tied loop at its tail: a lay returned carries the loop's own points on the arc the tie names; a null return leaves
//             the ties as they were;
//   fuzz      the same reading on every step of every random sequence (GssFuzz.CheckEndKinds).
// Each reading prints its worst value, its limit and its count; the planted faults turn the reading red, the plain cord stays green.
using System;
using System.Collections.Generic;
using System.Linq;
using RimMandrake.GimmeSomeSlack.Core;
using RimMandrake.Shared.Slack;

namespace RimMandrake.GimmeSomeSlack.SelfTest
{
    internal static class SlackTieChecks
    {
        private static void Check(bool ok, string msg) => Program.Check(ok, "slack ties: " + msg);

        /// <summary>How far past its cord's ends a tie arc may lie (cells): none.</summary>
        internal const double Limit = 1e-6;

        /// <summary>The fuzz's own tallies (GssFuzz.CheckEndKinds): ties read, and the worst overshoot past a cord's end.</summary>
        internal static double FuzzWorst; internal static int FuzzRead;

        /// <summary>The first strand whose tie does not lie on its cord (null when none): the arc inside [0, length] and holding at least three of the strand's points.
        /// <paramref name="worst"/> is the greatest overshoot past an end, <paramref name="read"/> how many ties were read.</summary>
        internal static string TieOffCord(CordStrand s, ref double worst, ref int read)
        {
            if (s == null || s.Ties == null || s.Pts == null || s.Pts.Count < 2) return null;
            double[] cum = Geo.CumLen(s.Pts);
            double L = cum[cum.Length - 1];
            string bad = null;
            foreach (CordTie t in s.Ties)
            {
                read++;
                double over = Math.Max(Math.Max(-t.S0, t.S1 - L), 0);
                worst = Math.Max(worst, over);
                int inside = 0;
                for (int i = 0; i < cum.Length; i++) if (cum[i] >= t.S0 - 1e-6 && cum[i] <= t.S1 + 1e-6) inside++;
                if (bad == null && (over > Limit || inside < 3)) bad = $"tie {t.S0:0.00}..{t.S1:0.00} on a cord {L:0.00} long holds {inside} points";
            }
            return bad;
        }

        /// <summary>The first piece's first off-cord tie, on the lead's strands and on each twin shape drawn with it (null when none).</summary>
        internal static string TiesOffCord(IEnumerable<LaidPiece> ps)
        {
            double worst = 0; int read = 0;
            return TiesOffCord(ps, ref worst, ref read);
        }

        internal static string TiesOffCord(IEnumerable<LaidPiece> ps, ref double worst, ref int read)
        {
            foreach (LaidPiece p in ps)
            {
                foreach (CordStrand s in p.Strands)
                {
                    string bad = TieOffCord(s, ref worst, ref read);
                    if (bad != null) return (p.Key ?? "?") + ": " + bad;
                }
                if (p.TwinPts != null && p.Strands.Count > 0)
                    for (int ti = 0; ti < p.TwinPts.Length; ti++)
                    {
                        if (p.TwinPts[ti] == null) continue;
                        string bad = TieOffCord(p.TwinOf(ti).Strands[0], ref worst, ref read);
                        if (bad != null) return (p.Key ?? "?") + " twin " + (ti + 1) + ": " + bad;
                    }
            }
            return null;
        }

        /// <summary>Runs <paramref name="build"/> with every draw the lay makes of an edge read (CordBuilder.DrawTrace): the draws LayEdge weighs and drops as well as the one
        /// it keeps, whose tied loops are as likely to be moved. Returns the first off-cord tie (null when none); <paramref name="draws"/> counts the draws read.</summary>
        internal static string ReadDraws(Action build, ref double worst, ref int read, out int draws)
        {
            string bad = null; int n = 0; double wv = worst; int rv = read; object gate = new object();
            CordBuilder.DrawTrace = d => { lock (gate) { n++; bad = bad ?? TiesOffCord(new[] { d }, ref wv, ref rv); } };
            try { build(); } finally { CordBuilder.DrawTrace = null; }
            worst = wv; read = rv; draws = n;
            return bad;
        }

        internal static void Run()
        {
            // colonies
            int stranded = 0, twinned = 0, strandsWithTies = 0, drawsRead = 0;
            double worst = 0; int read = 0;
            foreach (string look in new[] { "Modern", "Scrapper" })
            {
                List<LaidPiece> ps = null;
                string badDraw = ReadDraws(() => SittingChecks.Lay(look, out _, out ps), ref worst, ref read, out int nd);
                drawsRead += nd;
                Check(badDraw == null, $"{look}: every draw of every edge keeps its tied loops on its cord ({badDraw ?? "none off"})");
                if (ps == null) { Check(false, "the sitting's world sitting_ba_" + look + ".json beside the self-test"); continue; }
                foreach (LaidPiece p in ps)
                {
                    stranded += p.Strands.Count;
                    strandsWithTies += p.Strands.Count(s => s.Ties != null && s.Ties.Count > 0);
                    if (p.TwinPts != null) twinned += p.TwinPts.Count(q => q != null);
                }
                string bad = TiesOffCord(ps, ref worst, ref read);
                Check(bad == null, $"{look}: every tied loop of every strand and every twin shape lies on its cord ({bad ?? "none off"})");
            }
            Console.WriteLine($"slack ties colonies: {stranded} strands, {strandsWithTies} with a tied loop, {twinned} twin shapes, {drawsRead} draws, {read} ties read, worst overshoot {worst:0.000} cells (limit {Limit:0})");
            Check(read >= 10 && strandsWithTies >= 5, $"the colonies hold tied loops for the instrument to read ({read} ties on {strandsWithTies} strands)");

            // the fuzz's random sequence 94: the first the fuzz found a twin shape's lay (CordBuilder's vary pass) moving the lead's tied loop 6 cells past its cord (the strand
            // 4.9 long, the tie at 8.50..9.71). Each step is built whole and every draw of its edges read: the tied draw is one LayEdge weighs against plain ones, and keeps
            // only while it is no worse, so the kept piece alone may hold no tie at all (after the fix it holds none: the draw's honest bend count no longer wins it)
            int steps94 = 0, read94 = 0, draws94 = 0; double worst94 = 0; string bad94 = null;
            foreach (var q in GssFuzz.CordWorlds(94).Where(q => q.seed == 94))
            {
                steps94++;
                string bd = ReadDraws(() => new CordBuilder().Build(q.w, q.opt, c => q.live(c)), ref worst94, ref read94, out int nd);
                draws94 += nd;
                bad94 = bad94 ?? bd;
            }
            Console.WriteLine($"slack ties sequence 94: {steps94} steps built whole, {draws94} draws, {read94} ties read, worst overshoot {worst94:0.000} cells (limit {Limit:0})");
            Check(bad94 == null && read94 > 0, $"random sequence 94 keeps every tied loop on its cord in every draw ({bad94 ?? read94 + " ties read, none off"})");

            // sweep: a straight-ish cord with a loop at its tail, laid slack
            int scenes = 0, lays = 0, nulls = 0, shiftedOnNull = 0, loopMoved = 0;
            var w = new CordWorld(40, 24);
            foreach (double len in new[] { 3.0, 3.6, 4.2, 5.0 })
            foreach (double loopLen in new[] { 0.9, 1.2 })
            foreach (double yaw in new[] { 0.0, 0.25, -0.25 })
            foreach (int side in new[] { 1, -1 })
            foreach (bool varyLoop in new[] { false, true })
            {
                var way = new List<V2> { new V2(3, 12), new V2(3 + len * Math.Cos(yaw), 12 + len * Math.Sin(yaw)) };
                List<V2> P = Geo.Resample(way, 0.05);
                double[] cum0 = Geo.CumLen(P);
                double L = cum0[cum0.Length - 1];
                // the loop lies inside the end pin, as a strip plug's does (the lay never touches a pin)
                double pinB = loopLen + 0.1;
                var ties = new List<CordTie> { new CordTie { S0 = L - loopLen, S1 = L - 0.2, At = P[P.Count - 6], Angle = 0 } };
                CordTie before = ties[0];
                List<V2> inside = P.Where((q, i) => cum0[i] >= before.S0 - 1e-6 && cum0[i] <= before.S1 + 1e-6).ToList();
                string key = (varyLoop ? "v" : "j") + scenes;
                List<V2> r = varyLoop
                    ? CordSlacken.VaryLoop(w, P, 0.2, pinB, null, null, q => true, ties, CordRng.Of(7, "slackties", key, 0), 1.0, 99)
                    : CordSlacken.Slacken(w, P, 0.2, pinB, null, null, q => true, ties, side, 0, 0, null, CordRng.Of(7, "slackties", key, 0));
                scenes++;
                if (r == null)
                {
                    nulls++;
                    if (ties[0].S0 != before.S0 || ties[0].S1 != before.S1) shiftedOnNull++;
                    continue;
                }
                lays++;
                double[] cum = Geo.CumLen(r);
                List<V2> arc = r.Where((q, i) => cum[i] >= ties[0].S0 - 1e-6 && cum[i] <= ties[0].S1 + 1e-6).ToList();
                if (!(arc.Count == inside.Count && arc.Zip(inside, (a, b) => V2.Dist(a, b)).All(d => d < 1e-9))) loopMoved++;
            }
            Console.WriteLine($"slack ties sweep: {scenes} scenes, {lays} laid slack, {nulls} kept, {shiftedOnNull} kept with ties shifted, {loopMoved} laid with the loop off its arc");
            Check(shiftedOnNull == 0, $"a lay that returns null leaves the ties as they were ({shiftedOnNull} of {nulls})");
            Check(loopMoved == 0, $"a lay that is returned carries the tied loop's own points on the arc its tie names ({loopMoved} of {lays}; worst 0 limit 0)");
            Check(lays >= 10 && nulls >= 1, $"the sweep holds both outcomes ({lays} laid, {nulls} kept)");
        }

        /// <summary>The planted faults: a tie past its cord's end is read red, a tie on its cord green.</summary>
        internal static void Plant()
        {
            List<V2> P = Geo.Resample(new List<V2> { new V2(2, 5), new V2(6, 5) }, 0.05);
            double L = Geo.Length(P), worst = 0; int read = 0;
            var good = new CordStrand { Pts = P, Ties = new List<CordTie> { new CordTie { S0 = L - 1.2, S1 = L - 0.2 } } };
            var past = new CordStrand { Pts = P, Ties = new List<CordTie> { new CordTie { S0 = L + 3, S1 = L + 4 } } };
            Check(TieOffCord(good, ref worst, ref read) == null && worst == 0, "can fail: a tie on its cord reads green");
            Check(TieOffCord(past, ref worst, ref read) != null && worst > 3.9, $"can fail: a tie 4 cells past its cord's end reads red (worst {worst:0.00})");
        }
    }
}
