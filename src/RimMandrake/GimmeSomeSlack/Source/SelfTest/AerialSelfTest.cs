// Gimme Some Slack L5 (aerial lines) offline checks: the Verse-free half of the aerial feature
// (Source/Aerial/AerialMath.cs, the PRODUCTION file, compiled in directly). Design:
// design/RimMandrake/messy_conduit_phase2_design_2026-10-02.md section 2. Called from Program.Main.
using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.Linq;
using System.Text.RegularExpressions;
using RimMandrake.GimmeSomeSlack.Aerial;
using RimMandrake.GimmeSomeSlack.Core;
using RimMandrake.Shared.Slack;

namespace RimMandrake.GimmeSomeSlack.SelfTest
{
    internal static class AerialSelfTest
    {
        private static Action<bool, string> check;
        private static int mine, mineFails;

        private static void C(bool ok, string msg)
        {
            mine++;
            if (!ok) mineFails++;
            check(ok, "aerial: " + msg);
        }

        private static AnchorInfo A(int id, int x, int z, int faction = 0, int max = 4, params int[] linked) =>
            new AnchorInfo { Id = id, X = x, Z = z, Faction = faction, MaxLinks = max, Linked = new List<int>(linked) };

        public static void Run(Action<bool, string> chk)
        {
            check = chk;
            mine = mineFails = 0;
            Curve();
            Strands();
            Shadow();
            Sway();
            SwayLooks();
            SwayLooksDiffer();
            Links();
            Spanning();
            Removal();
            RuntimeBinding();
            Watchdog();
            Fallen();
            Explosion();
            KineticBlast();
            Tap();
            CanFail();
            Brackets();
            Round3();
            PipeKind();
            Drops();
            LaunchWarning();
            RejoinClearsCut();
            SeveredPoleClicks();
            LonePoleBrokenWires();
            ZeroFourSwitches();
            WireJobs();
            ConductiveLiquid();
            RetractJob();
            ShockFloor();
            ZapRule();
            IgnitionWindSway();
            SpanSwayFrameChecks.Run(C);
            SpanMotionChecks.Run(C);
            GaleRuleChecks.Run(C);
            IgnitionSparkRoute();
            Console.WriteLine($"aerial: {mine - mineFails}/{mine} checks passed");
        }

        // ------------------------------------------------------------------ catenary-ish sag curve
        private static void Curve()
        {
            var a = new P2(10, 10);
            var b = new P2(22, 10);
            List<P2> pts = AerialMath.SpanCurve(a, b, 0.06);
            C(pts.Count >= 4, "span curve has samples (" + pts.Count + ")");
            if (pts.Count < 4) return;
            C(P2.Dist(pts[0], a) < 1e-9 && P2.Dist(pts[pts.Count - 1], b) < 1e-9, "span ends exactly at both insulators");
            int low = 0;
            for (int i = 1; i < pts.Count; i++) if (pts[i].Z < pts[low].Z) low = i;
            double tLow = (pts[low].X - a.X) / (b.X - a.X);
            C(Math.Abs(tLow - 0.5) < 0.06, "lowest point at t~0.5 (t=" + tLow.ToString("0.00") + ")");
            double sag12 = a.Z - pts[low].Z;
            C(Math.Abs(sag12 - 0.06 * 12) < 0.02, "sag = factor x length (" + sag12.ToString("0.000") + " vs 0.72)");
            List<P2> pts24 = AerialMath.SpanCurve(new P2(10, 10), new P2(34, 10), 0.06);
            double sag24 = 10 - pts24.Min(p => p.Z);
            C(Math.Abs(sag24 / sag12 - 2.0) < 0.05, "sag proportional to length (24 vs 12 cells: x" + (sag24 / sag12).ToString("0.00") + ")");
            double maxStep = 0;
            for (int i = 1; i < pts.Count; i++) maxStep = Math.Max(maxStep, P2.Dist(pts[i - 1], pts[i]));
            C(maxStep <= 0.6, "sampled about every 0.5 cell (max step " + maxStep.ToString("0.00") + ")");
            // a north-south span still droops screen-down (top-down fake height)
            List<P2> ns = AerialMath.SpanCurve(new P2(5, 5), new P2(5, 15), 0.06);
            C(ns.Any(p => p.Z < Math.Min(5, 15) + 5 - 0.001 && p.X == 5), "north-south span is sampled along its length");
            C(AerialMath.SpanCurve(a, b, 0.0).All(p => Math.Abs(p.Z - 10) < 1e-9), "sag 0 is a straight line");
        }

        // ------------------------------------------------------------------ round 2 (owner 2026-10-04): wall brackets
        private static readonly string[] Rots = { "North", "East", "South", "West" };

        private static void Brackets()
        {
            Dictionary<string, P2> ins = BracketGeometryTable.Build();
            Dictionary<string, double> edge = BracketGeometryTable.PlateEdge();
            var looks = ins.Keys.Select(k => k.Split('/')[0]).Distinct().ToList();
            C(looks.Count >= 4, "bracket table carries every look (" + string.Join(",", looks) + ")");
            int n = 0;
            var bad = new List<string>();
            foreach (string look in looks)
                for (int rot = 0; rot < 4; rot++)
                {
                    string key = look + "/" + Rots[rot];
                    if (!ins.TryGetValue(key, out P2 i) || !edge.TryGetValue(key, out double e)) { bad.Add(key + " missing"); continue; }
                    n++;
                    P2 nrm = AerialMath.WallNormal(rot), t = new P2(-nrm.Z, nrm.X);
                    double dp = BracketGeometryTable.PlateDepth()[key];
                    P2 off = AerialMath.BracketDrawOffset(rot, e, dp);
                    double plateWorld = AerialMath.Dot(off, nrm) + e;                        // along the normal, from the cell centre
                    double insWorld = AerialMath.Dot(off, nrm) + AerialMath.Dot(i, nrm);
                    if (!AerialMath.BracketLeansOut(rot, i)) bad.Add(key + " leans INTO the wall (insulator " + i + ")");
                    if (Math.Abs(plateWorld - (0.5 + AerialMath.BracketInset(rot, dp))) > 1e-9) bad.Add(key + " plate edge at " + plateWorld.ToString("0.000") + ", not the wall's outer edge");
                    if (insWorld >= 0.5) bad.Add(key + " insulator buried in the wall (" + insWorld.ToString("0.00") + ")");
                    if (insWorld <= -0.5) bad.Add(key + " insulator past its own cell (" + insWorld.ToString("0.00") + ")");
                    if (Math.Abs(AerialMath.Dot(off, t)) > 1e-12) bad.Add(key + " draw offset slides along the wall");
                }
            C(n == looks.Count * 4 && bad.Count == 0, "brackets, " + n + " look x facing: lean OUT, plate on the wall's outer edge, insulator outside the wall in its own cell" +
              (bad.Count > 0 ? ": " + string.Join("; ", bad) : ""));
            // the facing convention: rot points AT the wall
            C(AerialMath.WallNormal(0).Z == 1 && AerialMath.WallNormal(1).X == 1 && AerialMath.WallNormal(2).Z == -1 && AerialMath.WallNormal(3).X == -1,
              "wall normal: N +z, E +x, S -z, W -x");
            // N/S at the outer edge, not the centre: the graphic centre stands OUT of the wall cell, not 0.9 onto it
            double sOff = AerialMath.Dot(AerialMath.BracketDrawOffset(2, 0.32, 0), AerialMath.WallNormal(2));
            C(sOff < 0.45, "a south bracket's graphic is drawn " + sOff.ToString("0.00") + " toward its wall (was 0.9: the wall's centre)");
            // can fail: the round-1 Scrapper/South insulator (plate-up art) leaned into the wall
            C(!AerialMath.BracketLeansOut(2, new P2(0.004, -0.229)) && !AerialMath.BracketLeansOut(1, new P2(0.3, 0.1)),
              "can fail: the round-1 Scrapper south art (insulator toward the wall) reads as leaning IN");
        }

        // ------------------------------------------------------------------ round 3 (owner 2026-10-04)
        private static void Round3()
        {
            Dictionary<string, P2> ins = BracketGeometryTable.Build();
            Dictionary<string, double> edge = BracketGeometryTable.PlateEdge();
            // how far the art reaches out from its wall: plate edge to insulator, along the normal
            double Reach(string look, int rot) => edge[look + "/" + Rots[rot]] - AerialMath.Dot(ins[look + "/" + Rots[rot]], AerialMath.WallNormal(rot));
            var looks = ins.Keys.Select(k => k.Split('/')[0]).Distinct().ToList();
            var bad = new List<string>();
            foreach (string look in looks)
            {
                // lean sign per facing, north (rot 0) included: the insulator stands out from the wall, never in it
                for (int rot = 0; rot < 4; rot++)
                    if (!(Reach(look, rot) > 0.05)) bad.Add(look + "/" + Rots[rot] + " reaches " + Reach(look, rot).ToString("0.00") + " (leans INTO its wall)");
                // the bracket on a wall's NORTH face (rot South) points away from the camera: foreshortened
                if (!(Reach(look, 2) < 0.75 * Reach(look, 0))) bad.Add(look + " north-wall bracket reaches " + Reach(look, 2).ToString("0.00") + ", not foreshortened vs the south-wall one " + Reach(look, 0).ToString("0.00"));
            }
            C(looks.Count >= 4 && bad.Count == 0, "round 3 brackets: every facing leans OUT, the north-wall one (rot South) foreshortened" + (bad.Count > 0 ? ": " + string.Join("; ", bad) : ""));
            // can fail: the round-2 Scrapper south art (full-height arm, plate edge 0.375, insulator +0.229) is NOT foreshortened
            C(!(0.375 + 0.229 < 0.75 * Reach("Scrapper", 0)), "can fail: the round-2 full-length north-wall arm reads as not foreshortened");

            // a broken 3-wire span drops 3 wires on each side, each from its own insulator, side by side, all to the break
            Func<int, int, bool> open = (x, z) => true;
            var basePt = new P2(10.5, 10.5);
            var tips = new List<P2> { new P2(10.1, 13.7), new P2(10.5, 13.8), new P2(10.9, 13.7) };
            var brk = new P2(16.5, 10.5);
            int n3 = AerialMath.StrandCount(3, 3, 3);
            List<FallenLay> three = AerialMath.LayFallenStrands(tips, basePt, brk, 6.3, 42, n3, open);
            bool fromEach = three.Count == 3 && Enumerable.Range(0, 3).All(i => P2.Dist(three[i].Pts[0], tips[i]) < 1e-9);
            bool toBreak = three.All(l => P2.Dist(l.Tip, brk) <= 3.0 && !l.Blocked);
            double gap = three.Count == 3 ? Math.Min(P2.Dist(three[0].Tip, three[1].Tip), P2.Dist(three[1].Tip, three[2].Tip)) : 0;
            C(n3 == 3 && fromEach && toBreak && gap > 0.5, "round 3: a broken 3-wire span drops " + three.Count + " wires, one from each insulator, each ending on its own spot near the break, " + gap.ToString("0.00") + " apart");
            C(AerialMath.StrandCount(3, 1, 3) == 1 && AerialMath.LayFallenStrands(tips, basePt, brk, 6.3, 42, AerialMath.StrandCount(3, 1, 3), open).Count == 1 &&
              AerialMath.StrandCount(3, 3, 2) == 2,
              "fallen wire count = the span's own strand count (mast-bracket 1, wires-per-span setting 2 -> 2)");
            List<FallenLay> again = AerialMath.LayFallenStrands(tips, basePt, brk, 6.3, 42, 3, open);
            C(again.Zip(three, (a, b) => a.Pts.Count == b.Pts.Count && a.Pts.Zip(b.Pts, (p, q) => P2.Dist(p, q) < 1e-12).All(v => v)).All(v => v), "three fallen wires deterministic by seed");
        }

        /// <summary>Fallen wires as JSON, for a picture without the game (ralph/live/fallen_preview.py).</summary>
        internal static void DumpFallen(string path)
        {
            Func<int, int, bool> open = (x, z) => true;
            var tips = new List<P2> { new P2(-0.4, 3.2), new P2(0.0, 3.3), new P2(0.4, 3.2) };
            var rows = new List<string>();
            var aims = new[] { (0.0, 6.0), (0.0, -6.0), (7.0, 0.0), (-4.0, 3.0), (11.0, 2.0), (0.0, 2.0), (14.0, 0.0), (12.0, 0.0), (0.0, 9.0) };
            // the last three with something in the way: a shed under the span 4.5 cells out, a wall across every way, a shed up the screen
            var ways = new Func<int, int, bool>[] { open, open, open, open, open, open,
                (x, z) => !(x >= 4 && x <= 9 && z >= -2 && z <= 2), (x, z) => x < 5, (x, z) => !(x >= -2 && x <= 3 && z >= 4 && z <= 6) };
            for (int a = 0; a < aims.Length; a++)
            {
                string blocked = string.Join(",", Enumerable.Range(-12, 30).SelectMany(x => Enumerable.Range(-12, 26).Where(z => !ways[a](x, z)).Select(z => "[" + x + "," + z + "]")));
                foreach (int seed in new[] { 11, 2024, 31337 })
                    foreach (FallenLay l in AerialMath.LayFallenStrands(tips, new P2(0, 0), new P2(aims[a].Item1, aims[a].Item2), P2.Dist(new P2(0, 0), new P2(aims[a].Item1, aims[a].Item2)) * 1.05, seed + a, 3, ways[a]))
                        rows.Add("{\"aim\":" + a + ",\"seed\":" + seed + ",\"ground\":" + l.GroundFrom + ",\"blocked\":[" + blocked + "],\"pts\":[" + string.Join(",", l.Pts.Select(p => "[" + p.X.ToString("0.###", System.Globalization.CultureInfo.InvariantCulture) + "," + p.Z.ToString("0.###", System.Globalization.CultureInfo.InvariantCulture) + "]")) + "]}");
            }
            System.IO.File.WriteAllText(path, "[" + string.Join(",", rows) + "]");
        }

        private static void Strands()
        {
            // B23 (owner review 2026-10-04): one wire per insulator, every wire ends AT an insulator tip. Since the look of
            // 2026-12-15 (31 defects, 3 judges: wires laid flat over the crossarm, strands fused into dashes and a black bar) a
            // wire ties only to an insulator it can leave without passing over another, and wires stand at least a width and
            // MinStrandGap apart: a span across the crossarm (north-south) keeps one wire per insulator, a span along it
            // (east-west) carries fewer. Measured Industrial crossarm; a north-south chain, an east-west span, a diagonal.
            var ins = new List<P2> { new P2(-0.735, 3.289), new P2(-0.001, 3.359), new P2(0.722, 3.266) };
            P2[] poles = { new P2(10.5, 10.5), new P2(10.5, 22.5), new P2(11.5, 34.5) };
            var spans = new List<List<AerialMath.SpanStrand>>();
            var pairs = new List<(P2 a, P2 b)> { (poles[0], poles[1]), (poles[1], poles[2]), (new P2(10.5, 10.5), new P2(22.5, 10.5)),
                                                  (new P2(10.5, 10.5), new P2(18.5, 16.5)) };
            double worst = 0, closest = 9;
            int crossing = 0;
            double w0 = AerialMath.DefaultWireWidth;
            foreach (var (pa, pb) in pairs)
            {
                List<AerialMath.SpanStrand> st = AerialMath.SpanStrands(pa, ins, pb, ins, 100 + spans.Count, 3);
                spans.Add(st);
                double len = P2.Dist(pa, pb), dx = (pb.X - pa.X) / len, dz = (pb.Z - pa.Z) / len;
                foreach (AerialMath.SpanStrand w in st)
                {
                    List<P2> curve = AerialMath.SpanCurve(w.A, w.B, 0.06 * w.SagMul);
                    double da = ins.Min(o => P2.Dist(curve[0], new P2(pa.X + o.X, pa.Z + o.Z)));
                    double db = ins.Min(o => P2.Dist(curve[curve.Count - 1], new P2(pb.X + o.X, pb.Z + o.Z)));
                    worst = Math.Max(worst, Math.Max(da, db));
                    if (AerialMath.CrossesFitting(ins, w.InsA, dx, dz, w0) || AerialMath.CrossesFitting(ins, w.InsB, -dx, -dz, w0)) crossing++;
                }
                for (int x = 0; x < st.Count; x++)
                    for (int y = x + 1; y < st.Count; y++)
                    {
                        double sa = Math.Abs((st[x].A.X - st[y].A.X) * -dz + (st[x].A.Z - st[y].A.Z) * dx);
                        double sb = Math.Abs((st[x].B.X - st[y].B.X) * -dz + (st[x].B.Z - st[y].B.Z) * dx);
                        closest = Math.Min(closest, Math.Min(sa, sb));
                    }
            }
            C(spans[0].Count == ins.Count && spans[1].Count == ins.Count && spans[0].Select(w => w.InsA).Distinct().Count() == ins.Count && worst < 1e-9,
              "B23 a span across the crossarm carries one wire per insulator (" + string.Join(",", spans.Select(st => st.Count)) + " of " + ins.Count +
              " on north-south, north-south, east-west, diagonal), each wire ending on an insulator tip (worst " + worst.ToString("0.0e0") + ")");
            C(crossing == 0 && closest >= w0 + AerialMath.MinStrandGap - 1e-9 && spans[2].Count < ins.Count,
              "no wire leaves its insulator over another (" + crossing + "), wires stand a width and the gap apart at both ends (closest " +
              closest.ToString("0.000") + "), and the east-west span carries fewer (" + spans[2].Count + ")");
            List<AerialMath.SpanStrand> toBracket = AerialMath.SpanStrands(poles[0], ins, new P2(14.5, 3.5), new List<P2> { new P2(0.0, -0.23) }, 7, 3);
            C(toBracket.Count == 1 && P2.Dist(toBracket[0].B, new P2(14.5, 3.27)) < 1e-9, "a span to a one-insulator wall bracket carries one wire, ending on its insulator");
            C(AerialMath.SpanStrands(poles[0], ins, poles[1], ins, 7, 1).Count == 1 && AerialMath.SpanStrands(poles[0], ins, poles[1], ins, 7, 2).Count == 2,
              "the wires-per-span setting caps the count");
            List<AerialMath.SpanStrand> s1 = AerialMath.SpanStrands(poles[0], ins, poles[1], ins, 12345, 3), s2 = AerialMath.SpanStrands(poles[0], ins, poles[1], ins, 12345, 3);
            C(s1.Zip(s2, (x, y) => x.SagMul == y.SagMul).All(v => v) && s1.All(w => w.SagMul >= 0.9 && w.SagMul <= 1.15), "strand sag x0.9-1.15, deterministic by seed");
        }

        private static void Shadow()
        {
            // B24: the span's ground shadow is a cast shadow under the sag, never the straight base-to-base line that read
            // as a faint wire: offset at the poles by the wire's height, swinging back toward the line under the low middle
            var a = new P2(10.5, 10.5); var b = new P2(22.5, 10.5);
            List<P2> sh = AerialMath.SpanShadow(a, b, 3.2, 3.2, 0.06);
            double endOff = Math.Abs(sh[0].Z - a.Z), midOff = Math.Abs(sh[sh.Count / 2].Z - a.Z);
            C(endOff > 0.4 && midOff < endOff - 0.08 && sh.All(p => p.Z <= a.Z + 1e-9),
              "B24 span shadow is cast (offset " + endOff.ToString("0.00") + " at the poles, " + midOff.ToString("0.00") + " under the sag), not a line between the feet");
        }

        private static void Sway()
        {
            // vanilla's wind has no direction: every span of a line must be blown the same way over the screen, whichever pole owns it
            bool same = true; double least = 9;
            for (int d = 0; d < 360; d += 5)
            {
                double dx = Math.Cos(d * Math.PI / 180), dz = Math.Sin(d * Math.PI / 180);
                double c1 = AerialMath.VanillaCross(dx, dz, 1), c2 = AerialMath.VanillaCross(-dx, -dz, 1);
                if (Math.Abs(c1 + c2) > 1e-9) same = false;     // the normal turns with the owner, the push over the screen does not
                least = Math.Min(least, Math.Abs(c1));
            }
            C(same && least > 0.7, "without Ignition a span is blown the same way over the screen whichever pole owns it, at " + least.ToString("0.00") + " of the wind or more");
        }

        /// <summary>One span of <paramref name="n"/> wires 0.45 cell apart, <paramref name="len"/> cells along (dx, dz), as the mesh moves it.</summary>
        internal static SpanMotion MotionOf(double len, double dx, double dz, int n = 3, int seed = 7, double sagK = 0.06)
        {
            var ends = new List<AerialMath.SpanStrand>(); var curves = new List<List<P2>>(); var sags = new List<double>();
            P2 a0 = new P2(60, 60), b0 = new P2(60 + len * dx, 60 + len * dz);
            for (int si = 0; si < n; si++)
            {
                double o = 0.45 * (si - (n - 1) / 2.0), mul = 0.95 + 0.08 * si;
                P2 a = new P2(a0.X - dz * o, a0.Z + dx * o), b = new P2(b0.X - dz * o, b0.Z + dx * o);
                ends.Add(new AerialMath.SpanStrand { A = a, B = b, InsA = si, InsB = si, SagMul = mul });
                curves.Add(AerialMath.SpanCurve(a, b, sagK * mul));
                sags.Add(sagK * mul * len);
            }
            return new SpanMotion(ends, curves, sags, a0, b0, 0.095, seed);
        }

        /// <summary>RIMMANDRAKE_CLEAN_SLACK_SWAY_POLE_WIRES_ONLY_NOT_CONDUIT (owner 2026-11-16: "They're too stiff."): the three
        /// looks pin both ends, swing the belly most, swing longer spans wider and slower, follow the wind, and beat the stiff
        /// 0.12-cell sway he saw. That each wire swings by itself is SpanMotionChecks (his walk of 2026-12-27).</summary>
        private static void SwayLooks()
        {
            var looks = (WireSwayLook[])Enum.GetValues(typeof(WireSwayLook));
            C(looks.Length == 3, "three sway looks");
            double[] spans = { 5, 10, 18 }, winds = { 0.15, 0.9, 2.2 };
            foreach (WireSwayLook look in looks)
            {
                double endErr = 0;
                var peak = new Dictionary<(double, double), double>();
                var period = new Dictionary<double, double>();
                foreach (double L in spans)
                    foreach (double w in winds)
                    {
                        SpanMotion m = MotionOf(L, 0, 1);
                        double pk = 0; int zc = 0; var series = new List<double>();
                        for (int f = 0; f < 1800; f++)
                        {
                            m.Pose(look, f / 30.0, w, w, 1.0);
                            for (int si = 0; si < 3; si++)
                                foreach (double te in new[] { 0.0, 1.0 }) { m.At(si, te, out double l0, out double r0); endErr = Math.Max(endErr, Math.Abs(l0) + Math.Abs(r0)); }
                            for (int si = 0; si < 3; si++)
                                foreach (int k in new[] { 0, m.Nodes - 1 }) endErr = Math.Max(endErr, Math.Abs(m.Off[si][k]) + Math.Abs(m.Rise[si][k]));
                            m.At(1, 0.5, out double lm, out double rm);
                            pk = Math.Max(pk, Math.Sqrt(lm * lm + rm * rm));
                            series.Add(lm);
                        }
                        double mean = series.Average();
                        for (int i = 1; i < series.Count; i++) if (Math.Sign(series[i] - mean) != Math.Sign(series[i - 1] - mean)) zc++;
                        peak[(L, w)] = pk;
                        if (w == 0.9) period[L] = zc > 1 ? 2 * 60.0 / zc : 99;
                    }
                C(endErr == 0, look + ": both attachment points stay exactly pinned at every frame (error " + endErr + ")");
                C(peak[(18, 0.9)] > peak[(10, 0.9)] && peak[(10, 0.9)] > peak[(5, 0.9)], look + ": longer spans swing wider (" +
                  peak[(5, 0.9)].ToString("0.00") + " / " + peak[(10, 0.9)].ToString("0.00") + " / " + peak[(18, 0.9)].ToString("0.00") + ")");
                C(period[18] > period[5] * 1.3, look + ": longer spans swing slower (period " + period[5].ToString("0.0") + " s short, " + period[18].ToString("0.0") + " s long)");
                C(peak[(10, 2.2)] > peak[(10, 0.9)] && peak[(10, 0.9)] > peak[(10, 0.15)], look + ": calm < breezy < storm");
                double stiff = 0;   // the sway he called too stiff: TiedSway.StiffSway
                for (int f = 0; f < 600; f++) stiff = Math.Max(stiff, Math.Abs(TiedSway.StiffSway(0.5, f / 30.0, 0.9, 0.12, 7)));
                C(peak[(10, 0.9)] > 2 * stiff, look + ": a breezy 10-cell span swings over twice the stiff sway's " + stiff.ToString("0.000") + " (" + peak[(10, 0.9)].ToString("0.000") + ")");
                double q1 = 0, q2 = 0, q3 = 0;
                SpanMotion m1 = MotionOf(10, 0, 1);
                for (int f = 0; f < 600; f++)
                {
                    m1.Pose(look, f / 30.0, 0.9, 0.9, 1.0);
                    m1.At(1, 0.1, out double a1, out double b1); q1 = Math.Max(q1, Math.Abs(a1) + Math.Abs(b1));
                    m1.At(1, 0.25, out double a2, out double b2); q2 = Math.Max(q2, Math.Abs(a2) + Math.Abs(b2));
                    m1.At(1, 0.5, out double a3, out double b3); q3 = Math.Max(q3, Math.Abs(a3) + Math.Abs(b3));
                }
                C(q1 < q2 && q2 < q3, look + ": displacement grows toward the belly (" + q1.ToString("0.000") + " < " + q2.ToString("0.000") + " < " + q3.ToString("0.000") + ")");
                bool z0 = m1.Pose(look, 3.3, 0.0, 0.0, 1.0); m1.At(1, 0.5, out double zl, out double zr);
                m1.Pose(look, 3.3, 0.9, 0.9, 1.0);
                bool s0 = m1.Pose(look, 3.3, 0.9, 0.9, 0.0); m1.At(1, 0.5, out double sl, out double sr);
                C(!z0 && !s0 && zl == 0 && zr == 0 && sl == 0 && sr == 0 && m1.Lean == 0, look + ": no wind or strength 0, no sway");
            }
        }

        /// <summary>"How the wires swing" changes what is drawn: one span, one clock, one wind, posed by each look.</summary>
        private static void SwayLooksDiffer()
        {
            var looks = (WireSwayLook[])Enum.GetValues(typeof(WireSwayLook));
            SpanMotion m = MotionOf(10, 0, 1);
            var most = new double[looks.Length, looks.Length];
            var pose = new List<double>[looks.Length];
            for (int f = 0; f < 600; f++)
            {
                for (int l = 0; l < looks.Length; l++)
                {
                    m.Pose(looks[l], f / 30.0, 2.2, 2.2, 1.0);
                    pose[l] = m.Off.Concat(m.Rise).SelectMany(v => v).ToList();
                }
                for (int i = 0; i < looks.Length; i++)
                    for (int j = i + 1; j < looks.Length; j++)
                        most[i, j] = Math.Max(most[i, j], pose[i].Zip(pose[j], (p, q) => Math.Abs(p - q)).Max());
            }
            for (int i = 0; i < looks.Length; i++)
                for (int j = i + 1; j < looks.Length; j++)
                    C(most[i, j] > 0.05, looks[i] + " and " + looks[j] + " draw a storm span differently (by up to " + most[i, j].ToString("0.000") + " cell)");
        }

        // ------------------------------------------------------------------ link rules
        private static void Links()
        {
            C(AerialMath.InRange(0, 0, 20, 0, 20) && !AerialMath.InRange(0, 0, 21, 0, 20), "range is inclusive at exactly range cells");
            C(AerialMath.InRange(0, 0, 12, 16, 20) && !AerialMath.InRange(0, 0, 12, 17, 20), "range is euclidean (12,16)=20 in, (12,17) out");
            C(AerialMath.CanLink(A(1, 0, 0), A(2, 10, 0), 20) == LinkVerdict.Ok, "two player anchors in range link");
            C(AerialMath.CanLink(A(1, 0, 0), A(2, 25, 0), 20) == LinkVerdict.OutOfRange, "beyond range refused");
            C(AerialMath.CanLink(A(1, 0, 0), A(1, 0, 0), 20) == LinkVerdict.Self, "self link refused");
            C(AerialMath.CanLink(A(1, 0, 0, 0, 4, 2), A(2, 5, 0, 0, 4, 1), 20) == LinkVerdict.AlreadyLinked, "duplicate link refused");
            C(AerialMath.CanLink(A(1, 0, 0, 0, 1, 9), A(2, 5, 0), 20) == LinkVerdict.FullA, "a full anchor refuses");
            C(AerialMath.CanLink(A(1, 0, 0), A(2, 5, 0, 0, 1, 9), 20) == LinkVerdict.FullB, "a full target refuses");
            C(AerialMath.CanLink(A(1, 0, 0, 0), A(2, 5, 0, 3), 20) == LinkVerdict.Foreign, "another faction's anchor refused (no grid merge)");
            var rf = A(2, 5, 0); rf.Roofed = true;
            C(AerialMath.CanLink(A(1, 0, 0), rf, 20) == LinkVerdict.Roofed, "a roofed anchor refuses");
            var na = A(2, 5, 0); na.IsAnchor = false;
            C(AerialMath.CanLink(A(1, 0, 0), na, 20) == LinkVerdict.NotAnchor, "a plain transmitter (their conduit) is not a link target");
            var others = new List<AnchorInfo> { A(2, 15, 0), A(3, 6, 0), A(4, 3, 0, 5), A(5, 2, 0, 0, 1, 77), A(6, 40, 0) };
            C(AerialMath.AutoLinkPick(A(1, 0, 0), others, 20) == 3, "auto-link picks the nearest VALID anchor (skips foreign 4, full 5)");
            C(AerialMath.AutoLinkPick(A(1, 0, 0), new List<AnchorInfo> { A(6, 40, 0) }, 20) == -1, "auto-link with nothing in range picks none");
            // RIMMANDRAKE_STOP_AUTOLINK_SPANNING_PAST_NEAR_POLE (walk station 32, 2026-11-24): three anchors in a row built together.
            // The last one is already wired to its nearest neighbour; it must not fall through to the far one (a span through the middle pole).
            C(AerialMath.AutoLinkPick(A(3, 14, 0, 0, 4, 2), new List<AnchorInfo> { A(1, 0, 0, 0, 4, 2), A(2, 9, 0, 0, 4, 1, 3) }, 20) == -1,
                "auto-link: an anchor already wired to its nearest neighbour links no farther one (three in a row stay a line, 2 spans)");
            C(AerialMath.AutoLinkPick(A(3, 14, 0, 0, 4, 1), new List<AnchorInfo> { A(1, 0, 0, 0, 4, 3), A(2, 9, 0) }, 20) == 2,
                "auto-link: a link to a FARTHER anchor does not stop the pick of a nearer one");
            C(AerialMath.Owns(3, 9) && !AerialMath.Owns(9, 3), "a span is owned by the lower thing id");
        }

        private static void Spanning()
        {
            // a row of five anchors 8 apart plus one far away: the MST links the row as a chain (4 links), not all pairs
            var sel = new List<AnchorInfo> { A(1, 0, 0), A(2, 8, 0), A(3, 16, 0), A(4, 24, 0), A(5, 32, 0), A(6, 90, 0) };
            List<(int, int)> mst = AerialMath.MinimumSpanningLinks(sel, 20);
            C(mst.Count == 4, "MST over a 5-chain + 1 unreachable = 4 links (" + mst.Count + ")");
            C(mst.All(p => Math.Abs(sel.First(a => a.Id == p.Item1).X - sel.First(a => a.Id == p.Item2).X) == 8), "MST links only neighbours 8 apart");
            var star = new List<AnchorInfo> { A(1, 0, 0, 0, 2), A(2, 5, 0), A(3, -5, 0), A(4, 0, 5), A(5, 0, -5) };
            List<(int, int)> m2 = AerialMath.MinimumSpanningLinks(star, 20);
            int deg1 = m2.Count(p => p.Item1 == 1 || p.Item2 == 1);
            C(deg1 <= 2 && m2.Count == 4, "MST respects maxLinks (hub degree " + deg1 + ", links " + m2.Count + ")");
            var pre = new List<AnchorInfo> { A(1, 0, 0, 0, 4, 2), A(2, 8, 0, 0, 4, 1), A(3, 16, 0) };
            List<(int, int)> m3 = AerialMath.MinimumSpanningLinks(pre, 20);
            C(m3.Count == 1 && m3[0] == (2, 3), "MST keeps existing links and adds only the missing one");
        }

        // ------------------------------------------------------------------ the despawn gap (design 2.2)
        private static void Removal()
        {
            var spans = new List<(int, SpanState)> { (2, SpanState.Up), (3, SpanState.Up), (4, SpanState.Cut) };
            RemovalPlan k = AerialMath.PlanRemoval(1, true, spans);
            C(k.Reseed.OrderBy(x => x).SequenceEqual(new[] { 2, 3, 4 }), "kill: EVERY former partner is re-seeded (despawn gap)");
            C(k.Fallen.Count == 2 && k.Fallen.All(f => f.Survivor != 4 && f.TowardDead), "kill: each UP span falls onto its survivor; a CUT one already lies");
            RemovalPlan d = AerialMath.PlanRemoval(1, false, spans);
            C(d.Reseed.Count == 3 && d.Fallen.Count == 0, "dismantle: partners re-seeded, cable coiled (nothing falls)");
            C(AerialMath.PlanRemoval(1, true, new List<(int, SpanState)>()).Reseed.Count == 0, "an unlinked anchor re-seeds nothing");
            C(AerialMath.ReseedOnLinkChange(5, 9).OrderBy(x => x).SequenceEqual(new[] { 5, 9 }), "link/unlink/cut re-seeds both ends");
            GravshipLaunch();
        }

        /// <summary>GS-1: a gravship launch despawns every ship thing with DestroyMode.WillReplace (decompiled 1.6,
        /// GravshipUtility.GenerateGravship). A span with both ends aboard is kept; a span to the ground snaps.</summary>
        private static void GravshipLaunch()
        {
            var spans = new List<(int, SpanState)> { (2, SpanState.Up), (3, SpanState.Up), (4, SpanState.Cut) };
            var aboard = new HashSet<int> { 1, 2, 4 };
            RemovalPlan g = AerialMath.PlanRemoval(1, false, spans, aboard);
            C(g.Kept.OrderBy(x => x).SequenceEqual(new[] { 2, 4 }), "launch: spans to anchors aboard (up or cut) are kept (" + string.Join(",", g.Kept) + ")");
            C(g.Grounded.SequenceEqual(new[] { 3 }) && g.Reseed.SequenceEqual(new[] { 3 }), "launch: the span to the grounded anchor comes down and only it is re-seeded");
            // RIMMANDRAKE_SNAP_SLACK_GROUND_CORD_AT_TAKEOFF_IT_COILS_TODAY (owner 2026-11-24: "the wire should snap ship-to-ground")
            C(g.Fallen.Count == 1 && g.Fallen[0].Survivor == 3 && g.Fallen[0].TowardDead, "launch: the UP span to the grounded anchor snaps and its half falls at that anchor (it was coiled before 2026-11-24)");
            RemovalPlan gc = AerialMath.PlanRemoval(1, false, new List<(int, SpanState)> { (3, SpanState.Cut) }, aboard);
            C(gc.Fallen.Count == 0 && gc.Grounded.SequenceEqual(new[] { 3 }), "launch: a span to the ground that was already cut drops nothing new");
            RemovalPlan gOff = AerialMath.PlanRemoval(1, false, spans, aboard, false);
            C(gOff.Kept.Count == 0 && gOff.Fallen.Count == 1 && gOff.Fallen[0].Survivor == 3 && gOff.Reseed.Count == 3,
                "launch with keep-wires OFF: spans aboard are taken down and coiled, the span to the ground still snaps");
            // both ends despawn in an unspecified order: whichever goes first, neither drops the shared span
            RemovalPlan first = AerialMath.PlanRemoval(2, false, new List<(int, SpanState)> { (1, SpanState.Up) }, aboard);
            C(first.Kept.SequenceEqual(new[] { 1 }) && first.Grounded.Count == 0 && first.Reseed.Count == 0, "launch: the other end, despawning first, keeps the span too");
            RemovalPlan off = AerialMath.PlanRemoval(1, false, spans, null);
            C(off.Kept.Count == 0 && off.Reseed.Count == 3 && off.Fallen.Count == 0, "no launch (a dismantle): every span taken down, nothing falls");
            RemovalPlan boom = AerialMath.PlanRemoval(1, true, spans, aboard);
            C(boom.Kept.Count == 0 && boom.Fallen.Count == 2, "killed during a launch: spans fall exactly as any kill");
        }

        // ------------------------------------------------------------------ launch warning (GSS 0.3.0, T_LAUNCH_WARNING_OFFLINE)
        /// <summary>Bars launch_names_wires_that_snap, launch_warning_forgets_unlinked_wire, launch_warning_switch_off. The launch
        /// confirm dialog names each ground anchor whose overhead wire to the ship snaps at take-off, with its cell. The dialog and
        /// the take-off share one decision: PlanRemoval at a launch, read by AerialMath.SnappedAtLaunch. A cut span and a span
        /// with both ends aboard are never named. The switch AerialSettings.warnSnapAtLaunch silences the dialog only.</summary>
        private static void LaunchWarning()
        {
            // T_LAUNCH_WARNING_OFFLINE prints every reading, pass or fail
            void R(bool ok, string msg) { Console.WriteLine("  T_LAUNCH_WARNING_OFFLINE " + (ok ? "ok   " : "FAIL ") + msg); C(ok, msg); }
            // a fake map: ids 1..3 aboard, 10..13 on the ground; cells are arbitrary but distinct
            var cell = new Dictionary<int, (int x, int z)> { [1] = (20, 30), [2] = (25, 30), [3] = (20, 26), [10] = (20, 40), [11] = (25, 41), [12] = (14, 26), [13] = (8, 26) };
            var aboardIds = new HashSet<int> { 1, 2, 3 };
            List<LaunchAnchor> Map(params (int a, int b, SpanState st)[] edges) =>
                cell.Keys.OrderBy(k => k).Select(k => new LaunchAnchor
                {
                    Id = k, X = cell[k].x, Z = cell[k].z, Aboard = aboardIds.Contains(k),
                    Spans = edges.Where(e => e.a == k || e.b == k).Select(e => (e.a == k ? e.b : e.a, e.st)).ToList(),
                }).ToList();
            // what the take-off does, read straight from PlanRemoval (the take-off's own call), for every aboard anchor
            List<int> TakeOff(List<LaunchAnchor> m, bool keep) =>
                m.Where(a => a.Aboard).SelectMany(a => AerialMath.PlanRemoval(a.Id, false, a.Spans, aboardIds, keep).Fallen.Select(f => f.Survivor))
                 .Distinct().OrderBy(x => x).ToList();
            string Ids(IEnumerable<int> xs) => "[" + string.Join(",", xs) + "]";
            string Named(List<LaunchSnap> w) => "[" + string.Join(",", w.Select(n => $"{n.Ground}@({n.X},{n.Z})")) + "]";

            var full = new[]
            {
                (1, 10, SpanState.Up),     // ship pole to a ground anchor: snaps, named
                (3, 10, SpanState.Up),     // a second ship pole to the same ground anchor: named once
                (3, 12, SpanState.Up),     // a third ship-to-ground span: named
                (2, 11, SpanState.Cut),    // control: already cut, drops nothing new
                (1, 2, SpanState.Up),      // control: both ends aboard
                (2, 3, SpanState.Cut),     // control: both ends aboard, cut
                (12, 13, SpanState.Up),    // control: both ends on the ground
            };
            foreach (bool keep in new[] { true, false })
            {
                List<LaunchAnchor> m = Map(full);
                List<LaunchSnap> w = AerialMath.LaunchWarning(m, keep, true);
                List<int> named = w.Select(n => n.Ground).ToList();
                R(named.SequenceEqual(new[] { 10, 12 }), $"launch warning (keep wires {keep}): names exactly the ground anchors 10 and 12, once each (read {Named(w)})");
                R(w.All(n => (n.X, n.Z) == cell[n.Ground]), $"launch warning (keep wires {keep}): each named anchor carries its own map cell (read {Named(w)})");
                R(!named.Contains(11) && !named.Any(aboardIds.Contains) && !named.Contains(13),
                  $"launch warning (keep wires {keep}): never names the cut span's anchor 11, an aboard anchor, or ground-to-ground 13 (read {Ids(named)})");
                R(named.SequenceEqual(TakeOff(m, keep)), $"launch warning (keep wires {keep}): names exactly what the take-off snaps (warning {Ids(named)}, take-off {Ids(TakeOff(m, keep))})");
                R(w.All(n => n.Aboard == 1 || n.Aboard == 3), $"launch warning (keep wires {keep}): each name carries the ship anchor it hangs from (read {string.Join(",", w.Select(n => n.Aboard))})");

                // launch_warning_forgets_unlinked_wire: the player unlinks 1-10 and 3-10 between two dialogs
                List<LaunchSnap> after = AerialMath.LaunchWarning(Map(full.Where(e => e.Item2 != 10).ToArray()), keep, true);
                R(after.Select(n => n.Ground).SequenceEqual(new[] { 12 }), $"after unlinking anchor 10 (keep wires {keep}) it is no longer named (read {Named(after)})");
                List<LaunchSnap> half = AerialMath.LaunchWarning(Map(full.Where(e => !(e.Item1 == 1 && e.Item2 == 10)).ToArray()), keep, true);
                R(half.Select(n => n.Ground).SequenceEqual(new[] { 10, 12 }), $"unlinking only 1-10 (keep wires {keep}) still names 10: its span to 3 still snaps (read {Named(half)})");
                List<LaunchSnap> cutNow = AerialMath.LaunchWarning(Map(full.Select(e => e.Item1 == 3 && e.Item2 == 12 ? (3, 12, SpanState.Cut) : e).ToArray()), keep, true);
                R(cutNow.Select(n => n.Ground).SequenceEqual(new[] { 10 }), $"cutting 3-12 before the dialog (keep wires {keep}) drops 12 from the warning (read {Named(cutNow)})");

                // launch_warning_switch_off: the dialog names nothing; the take-off plan snaps the same spans
                List<LaunchSnap> silent = AerialMath.LaunchWarning(m, keep, false);
                R(silent.Count == 0, $"switch off (keep wires {keep}): the warning names nothing (read {Named(silent)})");
                R(TakeOff(m, keep).SequenceEqual(new[] { 10, 12 }), $"switch off (keep wires {keep}): the take-off still snaps 10 and 12 (read {Ids(TakeOff(m, keep))})");
            }

            // the take-off's own reading of a plan: the stumps and the message come from SnappedAtLaunch
            var spans = new List<(int, SpanState)> { (10, SpanState.Up), (11, SpanState.Cut), (2, SpanState.Up) };
            RemovalPlan launch = AerialMath.PlanRemoval(1, false, spans, aboardIds, true);
            R(Ids(AerialMath.SnappedAtLaunch(launch, aboardIds, false)) == "[10]", $"take-off: SnappedAtLaunch reads only the up span to the ground (read {Ids(AerialMath.SnappedAtLaunch(launch, aboardIds, false))})");
            RemovalPlan dismantle = AerialMath.PlanRemoval(1, false, spans, null, true);
            R(AerialMath.SnappedAtLaunch(dismantle, null, false).Count == 0, "no launch (aboard unknown): nothing snaps at launch");
            RemovalPlan boom = AerialMath.PlanRemoval(1, true, spans, aboardIds, true);
            R(AerialMath.SnappedAtLaunch(boom, aboardIds, true).Count == 0, $"killed during a launch: no launch snap, the spans fall as any kill ({boom.Fallen.Count} fall)");

            // a partner the dialog cannot place (no anchor entry): still named, as the take-off still snaps it, with cell -1
            var lone = new List<LaunchAnchor> { new LaunchAnchor { Id = 1, X = 5, Z = 5, Aboard = true, Spans = new List<(int, SpanState)> { (99, SpanState.Up) } } };
            List<LaunchSnap> lw = AerialMath.LaunchWarning(lone, true, true);
            R(lw.Count == 1 && lw[0].Ground == 99 && lw[0].X == -1 && lw[0].Z == -1, $"a partner with no anchor entry is named with an unknown cell (read {Named(lw)})");
            R(AerialMath.LaunchSnapLine("small power mast", 14, 26) == "small power mast at (14, 26)", $"the dialog line reads '{AerialMath.LaunchSnapLine("small power mast", 14, 26)}'");

            // the whole range: every map of 2 + 2 anchors, every aboard subset, every pair none/up/cut, both keep values, switch on and off
            int cases = 0, bad = 0; string firstBad = null;
            int[] ids4 = { 1, 2, 3, 4 };
            var pairs = new List<(int, int)>();
            for (int i = 0; i < 4; i++) for (int j = i + 1; j < 4; j++) pairs.Add((ids4[i], ids4[j]));
            for (int sub = 0; sub < 16; sub++)
                for (int code = 0; code < 729; code++)
                    foreach (bool keep in new[] { true, false })
                        foreach (bool warn in new[] { true, false })
                        {
                            cases++;
                            var on = new HashSet<int>(ids4.Where((id, k) => (sub >> k & 1) == 1));
                            var edges = new List<(int a, int b, SpanState st)>();
                            int c = code;
                            foreach ((int a, int b) in pairs) { int v = c % 3; c /= 3; if (v > 0) edges.Add((a, b, v == 1 ? SpanState.Up : SpanState.Cut)); }
                            var m = ids4.Select(k => new LaunchAnchor
                            {
                                Id = k, X = k * 3, Z = k * 7, Aboard = on.Contains(k),
                                Spans = edges.Where(e => e.a == k || e.b == k).Select(e => (e.a == k ? e.b : e.a, e.st)).ToList(),
                            }).ToList();
                            // the bar, written out: a ground anchor with an UP span to an aboard anchor, when the switch is on
                            var want = warn ? edges.Where(e => e.st == SpanState.Up && on.Contains(e.a) != on.Contains(e.b))
                                                   .Select(e => on.Contains(e.a) ? e.b : e.a).Distinct().OrderBy(x => x).ToList() : new List<int>();
                            List<LaunchSnap> got = AerialMath.LaunchWarning(m, keep, warn);
                            var takeOff = m.Where(a => a.Aboard).SelectMany(a => AerialMath.SnappedAtLaunch(AerialMath.PlanRemoval(a.Id, false, a.Spans, on, keep), on, false)).Distinct().OrderBy(x => x).ToList();
                            var wantTakeOff = edges.Where(e => e.st == SpanState.Up && on.Contains(e.a) != on.Contains(e.b))
                                                   .Select(e => on.Contains(e.a) ? e.b : e.a).Distinct().OrderBy(x => x).ToList();
                            bool ok = got.Select(n => n.Ground).SequenceEqual(want) && got.All(n => n.X == n.Ground * 3 && n.Z == n.Ground * 7)
                                      && takeOff.SequenceEqual(wantTakeOff);
                            if (!ok) { bad++; if (firstBad == null) firstBad = $"aboard {Ids(on)} edges {string.Join(" ", edges.Select(e => $"{e.a}-{e.b}:{e.st}"))} keep {keep} warn {warn}: named {Named(got)} want {Ids(want)}, take-off {Ids(takeOff)} want {Ids(wantTakeOff)}"; }
                        }
            R(bad == 0 && cases == 16 * 729 * 4, $"range sweep: {cases} maps (16 aboard sets x 729 span sets x keep x switch), {bad} wrong, limit 0{(firstBad == null ? "" : "; first " + firstBad)}");

            // where the Verse-bound halves make the decision: the dialog patch, the take-off and the setting
            string dir = SwitchFlipChecks.AerialSourceDir();
            R(dir != null, "found Source/Aerial for the launch warning bindings");
            if (dir == null) return;
            string patchPath = Path.Combine(dir, "LaunchWireWarning.cs");
            string patch = File.Exists(patchPath) ? File.ReadAllText(patchPath) : "";
            string anchor = File.ReadAllText(Path.Combine(dir, "CompAerialAnchor.cs"));
            string settings = File.ReadAllText(Path.Combine(dir, "AerialSettings.cs"));
            string math = File.ReadAllText(Path.Combine(dir, "AerialMath.cs"));
            string csproj = File.ReadAllText(Path.Combine(Path.GetDirectoryName(dir), "RimMandrake_GimmeSomeSlack.csproj"));
            R(Regex.IsMatch(patch, @"\[HarmonyPatch\(typeof\(GravshipUtility\),\s*nameof\(GravshipUtility\.PreLaunchConfirmation\)\)\]") &&
              Regex.IsMatch(patch, @"\[RimMandrake\.Shared\.PatchFeature\(""Warn before wires snap at launch"",\s*typeof\(AerialSettings\),\s*""warnSnapAtLaunch""\)\]") &&
              csproj.Contains(@"<Compile Include=""Aerial\LaunchWireWarning.cs"" />"),
              $"the dialog patch postfixes GravshipUtility.PreLaunchConfirmation under the warnSnapAtLaunch switch and is compiled (patch file {(patch.Length > 0 ? "found" : "MISSING")})");
            R(Regex.IsMatch(patch, @"AerialMath\.LaunchWarning\([^;]*AerialSettings\.keepWiresOnGravship,\s*AerialSettings\.warnSnapAtLaunch\)") &&
              Regex.IsMatch(patch, @"bringAlongOnGravship\s*&&\s*engine\.OnValidSubstructure\(") && patch.Contains(".LaunchSpans()"),
              "the dialog asks AerialMath.LaunchWarning with the live keep-wires and warn settings, Gravship.AddThing's aboard rule and the take-off's own span list");
            string warnBody = Regex.Match(math, @"public static List<LaunchSnap> LaunchWarning\([\s\S]*?\n        \}").Value;
            R(warnBody.Contains("PlanRemoval(") && warnBody.Contains("SnappedAtLaunch(") && !warnBody.Contains("SpanState.Up"),
              "AerialMath.LaunchWarning decides by PlanRemoval and SnappedAtLaunch, with no span rule of its own");
            R(Regex.IsMatch(anchor, @"var spans = LaunchSpans\(\);") && Regex.IsMatch(anchor, @"List<int> snapped = AerialMath\.SnappedAtLaunch\(plan, aboard, killed\);") &&
              Regex.IsMatch(anchor, @"if \(l\.other != null && l\.state == SpanState\.Up && snapped\.Contains\(l\.other\.thingIDNumber\)\)") && anchor.Contains("if (snapped.Count > 0) NotifyGroundedAtLaunch(snapped.Count);"),
              "the take-off lays its stumps and its message from the same SnappedAtLaunch reading");
            R(settings.Contains("public static bool warnSnapAtLaunch = true;") && settings.Contains(@"Scribe_Values.Look(ref warnSnapAtLaunch, ""warnSnapAtLaunch"", true);") &&
              Regex.IsMatch(settings, @"keepWiresOnGravship = true;\s*warnSnapAtLaunch = true;\s*shockReach = ShockReach\.All;") && Regex.IsMatch(settings, @"""keepWiresOnGravship"",\s*""warnSnapAtLaunch""\s*\}") &&
              settings.Contains(@"""Warn before wires snap at launch""") && Regex.IsMatch(settings, @"Independent\([^)]*""warnSnapAtLaunch"""),
              "Mod Settings: 'Warn before wires snap at launch' under Overhead lines, on by default, saved, reset to on, independent of the master switch");
        }

        // ------------------------------------------------------------------ clicks on the old severed pole (T_SEVERED_POLE_CLICKS_OFFLINE)
        /// <summary>Owner, walk of 0.3.0 station 48, 2026-12-01: "Unlink All clears broken lines AND unlinks good connections too,
        /// obviously, as now. Unlink Wire then needs to be improved so that you can click on the old severed pole and the dangerous
        /// wires vanish. OR you can press Link Wire and click on the old severed pole and the line is restored. Period." The two
        /// click decisions (AerialMath.LinkClick, AerialMath.UnlinkClick) are run on his scene; where the Verse half acts on them
        /// (the two gizmos, TryLink, Restring, Unlink) is read from the source.
        /// RULED OUT (sitting of 2026-12-01, live): "Unlink wire is broken in state". Its old float-menu row took the cut span and
        /// both fallen halves down; the fault was the control (a menu at the cursor, where he clicked the pole on the map).</summary>
        private static void SeveredPoleClicks()
        {
            void R(bool ok, string msg) { Console.WriteLine("  T_SEVERED_POLE_CLICKS_OFFLINE " + (ok ? "ok   " : "FAIL ") + msg); C(ok, msg); }
            // his scene: masts A=1, B=2, C=3 in a row, 8 cells apart; A-B and B-C are cut, A-C is up
            var edges = new List<(int a, int b, SpanState st)> { (1, 2, SpanState.Cut), (2, 3, SpanState.Cut), (1, 3, SpanState.Up) };
            AnchorInfo Mast(int id, List<(int a, int b, SpanState st)> es, int max = 4) =>
                A(id, id * 8, 0, 0, max, es.Where(e => e.a == id || e.b == id).Select(e => e.a == id ? e.b : e.a).ToArray());
            bool CutBetween(List<(int a, int b, SpanState st)> es, int a, int b) =>
                es.Any(e => Math.Min(e.a, e.b) == Math.Min(a, b) && Math.Max(e.a, e.b) == Math.Max(a, b) && e.st == SpanState.Cut);
            bool Has(List<(int a, int b, SpanState st)> es, int a, int b, SpanState st) =>
                es.Any(e => Math.Min(e.a, e.b) == Math.Min(a, b) && Math.Max(e.a, e.b) == Math.Max(a, b) && e.st == st);
            string Show(List<(int a, int b, SpanState st)> es) => "[" + string.Join(" ", es.Select(e => $"{e.a}-{e.b}:{e.st}")) + "]";
            List<(int, int, SpanState)> Stored(List<(int a, int b, SpanState st)> es) =>
                es.SelectMany(e => new[] { (e.a, e.b, e.st), (e.b, e.a, e.st) }).ToList();

            // Link wire from A onto the old severed pole B: the span is restored (TryLink: Restring, then the rejoin rule)
            LinkAct act = AerialMath.LinkClick(Mast(1, edges), Mast(2, edges), 20, CutBetween(edges, 1, 2), out LinkVerdict v);
            R(act == LinkAct.Restore && v == LinkVerdict.Ok, $"Link wire on the old severed pole restores the cut span (read {act}, {v}; the old rule read Refuse, AlreadyLinked)");
            LinkAct back = AerialMath.LinkClick(Mast(2, edges), Mast(1, edges), 20, CutBetween(edges, 2, 1), out LinkVerdict vb);
            R(back == LinkAct.Restore && vb == LinkVerdict.Ok, $"the same click from the severed pole's side restores it too (read {back}, {vb})");
            var restored = edges.Select(e => Math.Min(e.a, e.b) == 1 && Math.Max(e.a, e.b) == 2 ? (a: e.a, b: e.b, st: SpanState.Up) : e).ToList();
            List<(int A, int B)> gone = AerialMath.CutSpansRejoined(Stored(restored), 1, true);
            restored.RemoveAll(e => gone.Contains((Math.Min(e.a, e.b), Math.Max(e.a, e.b))));
            R(Has(restored, 1, 2, SpanState.Up) && Has(restored, 1, 3, SpanState.Up) && !restored.Any(e => e.st == SpanState.Cut),
              $"after the restore A-B is one good span, A-C stays up and no cut span is left (B-C's ends are joined again; read {Show(restored)})");
            // what still refuses, and what does not
            LinkAct up = AerialMath.LinkClick(Mast(1, edges), Mast(3, edges), 20, CutBetween(edges, 1, 3), out LinkVerdict vu);
            R(up == LinkAct.Refuse && vu == LinkVerdict.AlreadyLinked, $"Link wire on a pole whose span to this one is up is refused as before (read {up}, {vu})");
            AnchorInfo roofed = Mast(2, edges); roofed.Roofed = true;
            LinkAct ra = AerialMath.LinkClick(Mast(1, edges), roofed, 20, true, out LinkVerdict vr);
            R(ra == LinkAct.Refuse && vr == LinkVerdict.Roofed, $"a roof over the severed pole refuses the restore, as the re-string job does (read {ra}, {vr})");
            LinkAct full = AerialMath.LinkClick(Mast(1, edges, 2), Mast(2, edges, 2), 20, true, out LinkVerdict vf);
            R(full == LinkAct.Restore && vf == LinkVerdict.Ok, $"an anchor with every insulator in use still restores its own cut span (read {full}, {vf})");
            LinkAct shortR = AerialMath.LinkClick(Mast(1, edges), Mast(2, edges), 4, true, out LinkVerdict vs);
            R(shortR == LinkAct.Restore && vs == LinkVerdict.Ok, $"a range setting made shorter since does not refuse the restore of a span that stands (read {shortR}, {vs})");
            AnchorInfo foreign = Mast(2, edges); foreign.Faction = 3;
            LinkAct fa = AerialMath.LinkClick(Mast(1, edges), foreign, 20, true, out LinkVerdict vfo);
            R(fa == LinkAct.Refuse && vfo == LinkVerdict.Foreign, $"another faction's pole is never restored to (read {fa}, {vfo})");
            // no cut span between the two: LinkClick is CanLink, case for case
            int same = 0, n = 0;
            foreach (AnchorInfo x in new[] { A(1, 0, 0), A(1, 0, 0, 0, 1, 9), A(1, 0, 0, 0, 4, 2), A(1, 0, 0, 3) })
                foreach (AnchorInfo y in new[] { A(2, 5, 0), A(2, 25, 0), A(1, 0, 0), A(2, 5, 0, 0, 1, 9), A(2, 5, 0, 3), new AnchorInfo { Id = 2, X = 5, Roofed = true, MaxLinks = 4 }, new AnchorInfo { Id = 2, X = 5, IsAnchor = false } })
                {
                    n++;
                    LinkVerdict want = AerialMath.CanLink(x, y, 20);
                    LinkAct got = AerialMath.LinkClick(x, y, 20, false, out LinkVerdict gv);
                    if (gv == want && got == (want == LinkVerdict.Ok ? LinkAct.String : LinkAct.Refuse)) same++;
                }
            R(same == n && n == 28, $"with no cut span between the two, a Link wire click is CanLink's verdict in {same} of {n} cases");

            // Unlink wire from A, click on the old severed pole B: that span alone goes (Unlink: its link and both fallen halves)
            R(AerialMath.UnlinkClick(Mast(1, edges), Mast(2, edges)) && AerialMath.UnlinkClick(Mast(2, edges), Mast(1, edges)), "Unlink wire accepts a click on the old severed pole, from either end");
            var after = edges.Where(e => !(Math.Min(e.a, e.b) == 1 && Math.Max(e.a, e.b) == 2)).ToList();
            R(Has(after, 2, 3, SpanState.Cut) && Has(after, 1, 3, SpanState.Up) && after.Count == 2, $"the click takes A-B alone: B-C stays cut and A-C stays up (read {Show(after)})");
            R(AerialMath.UnlinkClick(Mast(1, edges), Mast(3, edges)), "Unlink wire accepts a click on a pole whose span is up (one good wire taken down, as before)");
            R(!AerialMath.UnlinkClick(Mast(1, edges), A(4, 40, 0)) && !AerialMath.UnlinkClick(Mast(1, edges), Mast(1, edges)) &&
              !AerialMath.UnlinkClick(Mast(1, edges), new AnchorInfo { Id = 2, IsAnchor = false }),
              "Unlink wire refuses a pole this one holds no span to, itself, and a thing that is no anchor");

            // where the Verse-bound half acts
            string dir = SwitchFlipChecks.AerialSourceDir();
            R(dir != null, "found Source/Aerial for the click bindings");
            if (dir == null) return;
            string anchor = File.ReadAllText(Path.Combine(dir, "CompAerialAnchor.cs"));
            string verdict = Regex.Match(anchor, @"public static LinkVerdict Verdict\(CompAerialAnchor a, Thing b, out LinkAct act\)[\s\S]*?\n        \}").Value;
            R(verdict.Contains("AerialMath.LinkClick(") && verdict.Contains("SpanState.Cut"), "the Link wire verdict is AerialMath.LinkClick, told whether the span between the two is cut");
            string tryLink = Regex.Match(anchor, @"public static LinkVerdict TryLink\([\s\S]*?\n        \}").Value;
            R(Regex.IsMatch(tryLink, @"act == LinkAct\.Restore[\s\S]*?Restring\(a, b\)[\s\S]*?ClearRejoinedCuts\(a\);"), "TryLink puts a cut span back up with Restring (its fallen halves go) and then runs the rejoin rule");
            string restring = Regex.Match(anchor, @"public static bool Restring\([\s\S]*?\n        \}").Value;
            R(restring.Contains("a.fallen.RemoveAll(f => f.cutPartner == b.thingIDNumber);") && restring.Contains("b.fallen.RemoveAll(f => f.cutPartner == a.thingIDNumber);") &&
              restring.Contains("SpanState.Up") && restring.Contains("Changed(a, b);"), "Restring sets the span up and takes both fallen halves");
            string gizmos = Regex.Match(anchor, @"public override IEnumerable<Gizmo> CompGetGizmosExtra\(\)[\s\S]*?\n        \}\r?\n").Value;
            string unlinkWire = Regex.Match(gizmos, @"defaultLabel = pipe \? ""Unlink pipe span"" : ""Unlink wire"",[\s\S]*?\n                \};").Value;
            R(unlinkWire.Contains("Find.Targeter.BeginTargeting(") && unlinkWire.Contains("AerialMath.UnlinkClick(") && Regex.IsMatch(unlinkWire, @"Unlink\(this, \w+\)") &&
              !unlinkWire.Contains("FloatMenu"),
              "Unlink wire is a click target on the map (the pole at the span's other end), not a menu at the cursor");
            string linkWire = Regex.Match(gizmos, @"defaultLabel = pipe \? ""Link pipe span"" : ""Link wire"",[\s\S]*?\n            \};").Value;
            R(linkWire.Contains("Verdict(this, t.Thing) == LinkVerdict.Ok") && linkWire.Contains("TryLink(this, t.Thing, byHand: true)") && linkWire.Contains("SpanState.Cut"),
              "Link wire offers every pole its verdict allows, the old severed pole among them, and stays enabled on a full anchor that holds a cut span");
            R(gizmos.Contains("action = () => { foreach (CompAerialAnchor o in links.Select(l => l.other).Where(o => o != null).ToList()) Unlink(this, o);"),
              "Unlink all takes down every span of the anchor, cut or up, as before");
        }

        // ------------------------------------------------------------------ broken wires of a dead partner (T_LONE_POLE_BROKEN_WIRES_OFFLINE)
        /// <summary>Owner, walk of 0.3.0 station 48, 2026-12-01: "The bombs blew up two of the three poles, leaving the one pole
        /// having only a Link button with nothing to Link to (no way to clear up the wires). Unlink button should remain even on
        /// a lone pole if it has broken wires hanging, so it can be used to undo them. ... Wires on ground remain despite new
        /// linking. ... unlink wire or unlink all does NOT remove the broken wires." His scene as CompAerialAnchor.PostDeSpawn
        /// leaves it (measured live on his save GSS_48_LONE_POLE_HIS_STATE_20261201_1510: the survivor holds links [] and two
        /// cords with cutPartner -1): masts A=1 (8,0), B=2 (16,0) dead, C=3 (24,0) alone; C's dead-anchor fall lies toward A's
        /// cell, the cut half of B-C lies toward the cut at x 20 and is re-tagged toward B's cell.
        /// RULED OUT (sitting of 2026-12-01): "the halves still belong to a link record whose far end died". There is no record:
        /// PostDeSpawn deletes the survivor's link and re-tags its halves -1, so every rule keyed on a link missed them.</summary>
        private static void LonePoleBrokenWires()
        {
            void R(bool ok, string msg) { Console.WriteLine("  T_LONE_POLE_BROKEN_WIRES_OFFLINE " + (ok ? "ok   " : "FAIL ") + msg); C(ok, msg); }
            var cords = new List<CordInfo>
            {
                new CordInfo { Partner = -1, AimX = 8.5f, AimZ = 0.5f, TowardX = 8, TowardZ = 0 },     // the A-C span, up when A died
                new CordInfo { Partner = -1, AimX = 20.3f, AimZ = 0.4f, TowardX = 16, TowardZ = 0 },   // C's half of the cut B-C span
            };
            AnchorInfo c = A(3, 24, 0);
            R(AerialMath.OrphanCords(c, cords).Count == 2, "both broken wires of the lone pole are orphans: no span it holds reaches them");
            R(AerialMath.ShowUnlink(c, cords), "the lone pole with broken wires lying keeps its Unlink buttons (the old rule showed them only while it held a span)");
            R(!AerialMath.ShowUnlink(c, new List<CordInfo>()), "a bare pole with no span and no wire lying shows no Unlink button");
            AnchorInfo cLinked = A(3, 24, 0, 0, 4, 2);
            var cutHalf = new List<CordInfo> { new CordInfo { Partner = 2, AimX = 20.3f, AimZ = 0.4f, TowardX = 20, TowardZ = 0 } };
            R(AerialMath.OrphanCords(cLinked, cutHalf).Count == 0, "a cut half whose partner lives is no orphan (Unlink on that partner takes it, as before)");
            R(AerialMath.OrphanCords(A(3, 24, 0), cutHalf).Count == 1, "a half naming a partner this pole holds no span to is an orphan, whoever that partner was");

            // Unlink wire on the lone pole: a click on the pole itself takes every broken wire
            var self = AerialMath.UnlinkCordClick(c, cords, 24, 0);
            R(self.Count == 2, $"Unlink wire, click on the pole itself: both broken wires go (read {self.Count})");
            var atA = AerialMath.UnlinkCordClick(c, cords, 8, 0);
            var nearA = AerialMath.UnlinkCordClick(c, cords, 9, 1);
            R(atA.SequenceEqual(new[] { 0 }) && nearA.SequenceEqual(new[] { 0 }), "a click where dead pole A stood (or the cell beside it) takes A's wire alone");
            var onWire = AerialMath.UnlinkCordClick(c, cords, 21, 1);
            R(onWire.Contains(1), "a click on the lying half of B-C takes it");
            var empty = AerialMath.UnlinkCordClick(c, cords, 24, 8);
            R(empty.Count == 0, "a click far from every broken wire takes none (the targeter refuses it)");
            R(AerialMath.UnlinkCordClick(cLinked, cutHalf, 24, 0).Count == 0, "a click on the pole itself never takes a live partner's cut half (its span is unlinked by clicking that partner)");

            // a link by hand from the lone pole coils its broken wires; an auto-link keeps its one-for-one rule
            AnchorInfo cNew = A(3, 24, 0, 0, 4, 42);
            R(AerialMath.CordsTakenByLink(true, cNew, cords).Count == 2, "Link wire by hand from the lone pole to a new pole coils both broken wires (the old rule kept every one not aimed at the new pole's cell)");
            R(AerialMath.CordsTakenByLink(false, cNew, cords).Count == 0, "an auto-link takes no extra wire here (the replacement rule stays one for one, so Wire down still lists the rest)");

            // where the Verse half acts
            string dir = SwitchFlipChecks.AerialSourceDir();
            R(dir != null, "found Source/Aerial for the broken-wire bindings");
            if (dir == null) return;
            string anchor = File.ReadAllText(Path.Combine(dir, "CompAerialAnchor.cs"));
            string death = Regex.Match(anchor, @"public override void PostDeSpawn\([\s\S]*?\n        \}").Value;
            R(death.Contains("p.links.RemoveAll(l => l.other == this);") && death.Contains("f.cutPartner = -1;"),
              "the premise holds: a partner's death deletes the survivor's link and re-tags its halves -1");
            string gizmos = Regex.Match(anchor, @"public override IEnumerable<Gizmo> CompGetGizmosExtra\(\)[\s\S]*?\n        \}\r?\n").Value;
            R(gizmos.Contains("if (AerialMath.ShowUnlink(Info(), Cords()))"), "the Unlink buttons are gated on AerialMath.ShowUnlink, not on holding a span");
            string unlinkWire = Regex.Match(gizmos, @"defaultLabel = pipe \? ""Unlink pipe span"" : ""Unlink wire"",[\s\S]*?\n                \};").Value;
            R(unlinkWire.Contains("canTargetLocations = true") && unlinkWire.Contains("AerialMath.UnlinkCordClick(") && unlinkWire.Contains("CoilCords("),
              "Unlink wire takes a click on the ground or the pole itself and coils the broken wires AerialMath.UnlinkCordClick names");
            string unlinkAll = Regex.Match(gizmos, @"defaultLabel = ""Unlink all"",[\s\S]*?\n                \};").Value;
            R(unlinkAll.Contains("CoilCords(AerialMath.OrphanCords(Info(), Cords()))"), "Unlink all also coils every broken wire of a dead partner");
            string tryLink = Regex.Match(anchor, @"public static LinkVerdict TryLink\([\s\S]*?\n        \}").Value;
            R(tryLink.Contains("bool byHand") && Regex.Matches(tryLink, @"CoilCords\(AerialMath\.CordsTakenByLink\(byHand, ").Count >= 2,
              "TryLink coils each end's broken wires by AerialMath.CordsTakenByLink");
            R(gizmos.Contains("TryLink(this, t.Thing, byHand: true)"), "the Link wire button links by hand");
            string coil = Regex.Match(anchor, @"internal int CoilCords\([\s\S]*?\n        \}").Value;
            R(coil.Contains("fallen.RemoveAt(") && coil.Contains("DirtyGround(this)") && coil.Contains("Notify_SpansChanged()"),
              "CoilCords takes the cords off the ground layer and the shock contacts");
        }

        // ------------------------------------------------------------------ a link rejoins a cut span (T_REJOIN_CLEARS_CUT_OFFLINE)
        /// <summary>RIMMANDRAKE_CLEAR_CUT_SPAN_WHEN_NEW_LINKS_REJOIN_ITS_ENDS, bar rejoined_cut_wire_leaves_ground. After the player
        /// links poles so that wire joins the two ends of a cut overhead wire again, none of that cut wire is left on the ground.
        /// The rule (AerialMath.CutSpansRejoined) is run here the way CompAerialAnchor.TryLink runs it: add the link, then take
        /// down each span the rule returns. Where the Verse half acts (TryLink, Unlink, the setting) is read from the source.</summary>
        private static void RejoinClearsCut()
        {
            void R(bool ok, string msg) { Console.WriteLine("  T_REJOIN_CLEARS_CUT_OFFLINE " + (ok ? "ok   " : "FAIL ") + msg); C(ok, msg); }
            // spans as both ends store them (the game's links lists): every edge twice
            List<(int, int, SpanState)> Stored(List<(int a, int b, SpanState st)> edges) =>
                edges.SelectMany(e => new[] { (e.a, e.b, e.st), (e.b, e.a, e.st) }).ToList();
            // TryLink: the new span goes up, then each rejoined cut span is taken down (Unlink: its link, halves and shock go)
            List<(int a, int b, SpanState st)> Link(List<(int a, int b, SpanState st)> edges, int a, int b, bool on)
            {
                var next = edges.ToList();
                next.Add((a, b, SpanState.Up));
                List<(int A, int B)> gone = AerialMath.CutSpansRejoined(Stored(next), a, on);
                next.RemoveAll(e => gone.Contains((Math.Min(e.a, e.b), Math.Max(e.a, e.b))));
                return next;
            }
            bool Has(List<(int a, int b, SpanState st)> edges, int a, int b, SpanState st) =>
                edges.Any(e => Math.Min(e.a, e.b) == Math.Min(a, b) && Math.Max(e.a, e.b) == Math.Max(a, b) && e.st == st);
            string Show(List<(int a, int b, SpanState st)> edges) => "[" + string.Join(" ", edges.Select(e => $"{e.a}-{e.b}:{e.st}")) + "]";

            // the bar: anchors A=1, B=2, C=3 in a row; A to C is cut; the player links A to B, then B to C
            var start = new List<(int a, int b, SpanState st)> { (1, 3, SpanState.Cut) };
            var half = Link(start, 1, 2, true);
            R(Has(half, 1, 3, SpanState.Cut), $"after A-B only, C is not reached: the cut span A-C stays (read {Show(half)})");
            var done = Link(half, 2, 3, true);
            R(!done.Any(e => Math.Min(e.a, e.b) == 1 && Math.Max(e.a, e.b) == 3), $"after A-B and B-C the span A-C is gone: no cut link, so no fallen half and no shock (read {Show(done)})");
            R(Has(done, 1, 2, SpanState.Up) && Has(done, 2, 3, SpanState.Up) && done.Count == 2, $"the two new spans stay up and nothing else changes (read {Show(done)})");
            var other = Link(Link(start, 2, 3, true), 1, 2, true);
            R(!Has(other, 1, 3, SpanState.Cut), $"linking B-C first, then A-B, clears A-C the same (read {Show(other)})");
            // the link made from the far side (TryLink(B, A)): the rule starts from B
            var fromB = Link(Link(start, 2, 1, true), 3, 2, true);
            R(!Has(fromB, 1, 3, SpanState.Cut), $"links made from the middle pole's side clear A-C the same (read {Show(fromB)})");

            // the second case: a cut span whose ends are NOT joined by Up spans stays as it is
            var apart = Link(Link(new List<(int a, int b, SpanState st)> { (1, 3, SpanState.Cut), (4, 5, SpanState.Up) }, 1, 2, true), 2, 4, true);
            R(Has(apart, 1, 3, SpanState.Cut), $"a cut span whose far end no up span reaches stays cut (read {Show(apart)})");
            var viaCut = Link(new List<(int a, int b, SpanState st)> { (1, 3, SpanState.Cut), (2, 3, SpanState.Cut) }, 1, 2, true);
            R(Has(viaCut, 1, 3, SpanState.Cut) && Has(viaCut, 2, 3, SpanState.Cut), $"a path through another cut span joins nothing: both cut spans stay (read {Show(viaCut)})");
            // an unrelated cut span elsewhere on the map stays
            var far = Link(new List<(int a, int b, SpanState st)> { (1, 3, SpanState.Cut), (7, 8, SpanState.Cut), (2, 3, SpanState.Up) }, 1, 2, true);
            R(!Has(far, 1, 3, SpanState.Cut) && Has(far, 7, 8, SpanState.Cut), $"only the rejoined cut span goes; a cut span of another line stays (read {Show(far)})");
            // a long way round: A-B-C-D up, A-D cut, the last link closes the ring
            var ring = Link(new List<(int a, int b, SpanState st)> { (1, 4, SpanState.Cut), (1, 2, SpanState.Up), (3, 4, SpanState.Up) }, 2, 3, true);
            R(!Has(ring, 1, 4, SpanState.Cut), $"a rejoin through several poles clears the cut span (read {Show(ring)})");
            // the switch off: nothing is cleared
            var off = Link(Link(start, 1, 2, false), 2, 3, false);
            R(Has(off, 1, 3, SpanState.Cut), $"switch off: the cut span stays on the ground as before (read {Show(off)})");
            R(AerialMath.CutSpansRejoined(Stored(done.Concat(new[] { (1, 3, SpanState.Cut) }).ToList()), 2, true).SequenceEqual(new[] { (1, 3) }),
              "the rule names the rejoined pair once, lower id first, though both ends store it");

            // the whole range: every span set on 4 anchors (each pair none / up / cut), every linked anchor, against union-find
            int cases = 0, bad = 0; string firstBad = null;
            int[] ids4 = { 1, 2, 3, 4 };
            var pairs = new List<(int, int)>();
            for (int i = 0; i < 4; i++) for (int j = i + 1; j < 4; j++) pairs.Add((ids4[i], ids4[j]));
            for (int code = 0; code < 729; code++)
                foreach (int linked in ids4)
                    foreach (bool on in new[] { true, false })
                    {
                        cases++;
                        var edges = new List<(int a, int b, SpanState st)>();
                        int c = code;
                        foreach ((int a, int b) in pairs) { int v = c % 3; c /= 3; if (v > 0) edges.Add((a, b, v == 1 ? SpanState.Up : SpanState.Cut)); }
                        var root = ids4.ToDictionary(k => k, k => k);
                        int Find(int x) { while (root[x] != x) x = root[x]; return x; }
                        foreach (var e in edges.Where(e => e.st == SpanState.Up)) root[Find(e.a)] = Find(e.b);
                        var want = on ? edges.Where(e => e.st == SpanState.Cut && Find(e.a) == Find(linked) && Find(e.b) == Find(linked))
                                             .Select(e => (e.a, e.b)).OrderBy(p => p.a).ThenBy(p => p.b).ToList() : new List<(int, int)>();
                        List<(int A, int B)> got = AerialMath.CutSpansRejoined(Stored(edges), linked, on);
                        if (!got.Select(p => (p.A, p.B)).SequenceEqual(want))
                        {
                            bad++;
                            if (firstBad == null) firstBad = $"spans {Show(edges)} linked {linked} on {on}: got [{string.Join(",", got)}] want [{string.Join(",", want)}]";
                        }
                    }
            R(bad == 0 && cases == 729 * 4 * 2, $"range sweep: {cases} cases (729 span sets x 4 linked anchors x switch), {bad} wrong, limit 0{(firstBad == null ? "" : "; first " + firstBad)}");

            // where the Verse-bound half acts: every link passes TryLink; TryLink takes each rejoined span down through Unlink
            string dir = SwitchFlipChecks.AerialSourceDir();
            R(dir != null, "found Source/Aerial for the rejoin bindings");
            if (dir == null) return;
            string anchor = File.ReadAllText(Path.Combine(dir, "CompAerialAnchor.cs"));
            string settings = File.ReadAllText(Path.Combine(dir, "AerialSettings.cs"));
            string tryLink = Regex.Match(anchor, @"public static LinkVerdict TryLink\([\s\S]*?\n        \}").Value;
            R(Regex.IsMatch(tryLink, @"Changed\(a, b\);\s*ClearRejoinedCuts\(a\);\s*return v;"), "TryLink, after the new span goes up, clears the cut spans it rejoins");
            string clear = Regex.Match(anchor, @"private static void ClearRejoinedCuts\([\s\S]*?\n        \}").Value;
            R(clear.Contains("AerialMath.CutSpansRejoined(") && clear.Contains("AerialSettings.rejoinClearsCut") && Regex.IsMatch(clear, @"Unlink\(\w+, \w+\)") &&
              clear.Contains("SpanState.Up"),
              "ClearRejoinedCuts walks the up spans, asks AerialMath.CutSpansRejoined under the rejoinClearsCut switch and takes each span down with Unlink");
            string unlink = Regex.Match(anchor, @"public static bool Unlink\([\s\S]*?\n        \}").Value;
            R(unlink.Contains("a.fallen.RemoveAll(f => f.cutPartner == b.thingIDNumber);") && unlink.Contains("b.fallen.RemoveAll(f => f.cutPartner == a.thingIDNumber);") &&
              unlink.Contains("Changed(a, b);"),
              "Unlink takes both fallen halves (their sparks and shock contacts are drawn from them) and re-dirties the ground and the contacts");
            int linkCalls = Regex.Matches(File.ReadAllText(Path.Combine(dir, "RM_MapComponent_Aerial.cs")) + anchor, @"\.links\.Add\(new SpanLink").Count;
            R(linkCalls == 2 && Regex.Matches(tryLink, @"\.links\.Add\(new SpanLink").Count == 2, $"every new span is made in TryLink alone ({linkCalls} span adds in the aerial sources, 2 in TryLink)");
            R(settings.Contains("public static bool rejoinClearsCut = true;") && settings.Contains(@"Scribe_Values.Look(ref rejoinClearsCut, ""rejoinClearsCut"", true);") &&
              Regex.IsMatch(settings, @"\n\s*autoLink = true;\s*rejoinClearsCut = true;\s*maxStrands = 3;") && Regex.IsMatch(settings, @"""autoLink"",\s*""rejoinClearsCut"",\s*""maxStrands""") &&
              settings.Contains(@"""Linking around a cut wire clears its fallen halves""") && Regex.IsMatch(settings, @"Independent\([^)]*""rejoinClearsCut"""),
              "Mod Settings: 'Linking around a cut wire clears its fallen halves' under Overhead lines, on by default, saved, reset to on, independent of the master switch");
        }

        // The offline suite also checks where the Verse-bound paths make these decisions.
        private static void RuntimeBinding()
        {
            string dir = SwitchFlipChecks.AerialSourceDir();
            C(dir != null, "found Source/Aerial for runtime bindings");
            if (dir == null) return;
            string anchor = File.ReadAllText(Path.Combine(dir, "CompAerialAnchor.cs"));
            string map = File.ReadAllText(Path.Combine(dir, "RM_MapComponent_Aerial.cs"));

            // gravship_keeps_connections / mod_settings: vanilla spawns landed masts with respawningAfterLoad=false.
            C(Regex.IsMatch(anchor, @"if \(!GravshipPlacementUtility\.placingGravship && \(!respawningAfterLoad \|\| autoLinkPendingSaved\)[^\n]*QueueAutoLink\(this\);"),
              "gravship landing skips the build auto-link queue while new and saved-pending masts can still queue");

            // fallen_wire_shocks_crossers: a second cut between sweeps can find the first cut's cached liveness.
            C(Regex.IsMatch(map, @"if \(contactsDirty && !sweep\)\s*\{[^}]*PollFallen\(\);[^}]*RebuildContacts\("),
              "a dead recut refreshes liveness before the between-sweep contact rebuild");

            // fallen_wire_shock: vanilla's HasActivePowerSource omits connector traders.
            string live = Regex.Match(map, @"public bool AnchorLive\([^;]+;").Value;
            C(live.Contains("NetOf(a) is PowerNet n") && live.Contains("n.HasActivePowerSource") &&
              Regex.IsMatch(live, @"n\.powerComps\.Any\(t => t\.PowerOn && t\.PowerOutput > 0f && t\.parent\.GetComp<CompPowerTap>\(\) != null\)"),
              "a tap-only net counts a powered-on clamp with positive output as a fallen-wire source");

            // wire_down_alert: bind the offline orphan choice to both auto-link paths and to TryLink's exact-cell pickup.
            string auto = Regex.Match(map, @"private void TryAutoLink\([\s\S]*?(?=public int orphanRelinks;)").Value;
            C(map.Contains("TryAutoLink(a, nearest, false);") && map.Contains("TryAutoLink(a, o, true);") &&
              Regex.IsMatch(auto, @"ClosestOrphan\(other\.fallen,\s*f => f\.cutPartner == -1 \? f\.toward\.DistanceToSquared\(a\.Position\) : int\.MaxValue\)") &&
              auto.Contains("if (requireOrphan && orphan == null) return;") &&
              Regex.IsMatch(auto, @"int Orphans\(\) => a\.fallen\.Count\(f => f\.cutPartner == -1\) \+ other\.fallen\.Count\(f => f\.cutPartner == -1\);\s*int fallenBefore = Orphans\(\);\s*if \(CompAerialAnchor\.TryLink\(a, other\.parent\) != LinkVerdict\.Ok\) return;") &&
              Regex.IsMatch(auto, @"if \(Orphans\(\) < fallenBefore\) orphanRelinks\+\+;\s*else if \(orphan != null && other\.fallen\.Remove\(orphan\)\)") &&
              anchor.Contains("b.fallen.RemoveAll(f => f.cutPartner == -1 && f.toward == a.Position);"),
              "both auto-link paths pick up a nearby orphan only after linking without an exact pickup");
            C(File.ReadAllText(Path.Combine(dir, "Alert_WireDown.cs")).Contains("a.fallen.Count > 0"),
              "Wire down still lists a player anchor with a remaining fallen wire");

            // A successful link to the survivor applies the exact-cell pickup, then the shared orphan choice if needed.
            int Remaining(params (int x, int z)[] fallen)
            {
                var left = fallen.Select(f => Tuple.Create(f.x, f.z)).ToList();
                var orphan = AerialMath.ClosestOrphan(left, f => (f.Item1 - 47) * (f.Item1 - 47) + (f.Item2 - 50) * (f.Item2 - 50));
                if (left.RemoveAll(f => f.Item1 == 47 && f.Item2 == 50) == 0 && orphan != null)
                    left.Remove(orphan);
                return left.Count;
            }
            int remaining = Remaining((47, 50), (47, 51));
            C(remaining == 1, $"rebuilding one of two adjacent lost masts leaves one fallen wire for Wire down (found {remaining})");
            C(Remaining((47, 51)) == 0, "the single orphan is recovered when its replacement is one cell away");
            C(Remaining((47, 49), (47, 51)) == 2, "two equally close orphans stay on the ground");
            C(AerialMath.ClosestOrphan(new[] { "beside", "exact" }, f => f == "exact" ? 0 : 1) == "exact",
              "an exact-cell orphan takes precedence over a nearby orphan");
            C(AerialMath.ClosestOrphan(new[] { "diagonal", "beside", "other diagonal" }, f => f == "beside" ? 1 : 2) == "beside",
              "only the closest orphan is selected when several are within one cell");
            C(AerialMath.ClosestOrphan(new[] { "out of reach", "cut" }, f => f == "cut" ? int.MaxValue : 4) == null,
              "a distant orphan and a cut wire with a surviving partner are ineligible for proximity recovery");
        }

        private static void Watchdog()
        {
            var reads = new List<SpanNetRead>
            {
                new SpanNetRead { Span = 0, State = SpanState.Up, NetA = 7, NetB = 7 },
                new SpanNetRead { Span = 1, State = SpanState.Up, NetA = 7, NetB = -1 },
                new SpanNetRead { Span = 2, State = SpanState.Up, NetA = 7, NetB = 8 },
                new SpanNetRead { Span = 3, State = SpanState.Cut, NetA = 7, NetB = 8 },
                new SpanNetRead { Span = 4, State = SpanState.Up, NetA = -1, NetB = -1 },
            };
            List<int> rep = AerialMath.WatchdogRepairs(reads);
            C(rep.OrderBy(x => x).SequenceEqual(new[] { 1, 2, 4 }), "watchdog repairs UP spans with a net-less or split end, never a cut span (" + string.Join(",", rep) + ")");
        }

        // ------------------------------------------------------------------ a fallen / cut wire is ONE cable (B11/B21)
        /// <summary>T_FALLEN_CURVE_OFFLINE (bar fallen_wire_curves_onto_ground, 0.3.0): the shipped fallen wire, as LayFallenStrands lays it, swept over
        /// what the game varies for it: wire length (the half-span to the break, 2 to 14 cells), the way it falls (16 directions), the insulator height
        /// (a lamp mast's 1.9, a pole's 3.22), strand count (1 to 3) and shape seed, on open ground and beside a wall. The instrument is the one the ground
        /// cords answer to: CordShapeAudit.Kinks, a turn of KinkDeg (50) or more within KinkArc (0.12 cell), a radius under 0.14 (the owner's walk of
        /// 2026-11-22, "radical kinks"). On open ground no wire has a kink anywhere, its touchdown included; beside a wall a kink is allowed only where a
        /// blocked cell lies within ForceNear (0.3 cell) of it. The shock cells (GroundCells, which LayTouches and RM_FallenWireShock read) are the cells under the drawn ground wire.
        /// Left out: walkable maps with no wall (open ground is the sweep's own case), roofs (a fallen wire is laid on the ground, roofs do not enter).</summary>
        private static void FallenTouchdown()
        {
            Func<int, int, bool> openAll = (x, z) => true;
            int lays = 0, kinked = 0, walled = 0, unforced = 0, forcedSeen = 0, cellBad = 0;
            double worst = 0; string where = "", whereW = "", whereC = "", whereK = "";
            double[] lengths = { 2.0, 3.5, 5.0, 7.0, 10.0, 14.0 };
            double[] heights = { 1.9, 3.22 };
            for (int dir = 0; dir < 16; dir++)
                foreach (double len in lengths)
                    foreach (double ht in heights)
                        for (int count = 1; count <= 3; count++)
                            for (int seed = 1; seed <= 6; seed++)
                                foreach (bool wall in new[] { false, true })
                                {
                                    double a = dir * Math.PI / 8, cx = Math.Cos(a), cz = Math.Sin(a);
                                    var basePt = new P2(40.5, 40.5);
                                    var tips = new List<P2> { new P2(40.5 - 0.3, 40.5 + ht), new P2(40.5, 40.5 + ht), new P2(40.5 + 0.3, 40.5 + ht) };
                                    var brk = new P2(40.5 + len * cx, 40.5 + len * cz);
                                    // the wall: a line of blocked cells across the fall, half way out, with a one-cell gap off its line by seed
                                    int wx = (int)Math.Floor(40.5 + 0.5 * len * cx), wz = (int)Math.Floor(40.5 + 0.5 * len * cz);
                                    Func<int, int, bool> walk = !wall || len < 3 ? openAll : (x, z) =>
                                    {
                                        int d = Math.Abs(cx) >= Math.Abs(cz) ? (x == wx ? Math.Abs(z - wz) : 99) : (z == wz ? Math.Abs(x - wx) : 99);
                                        return d > 2 || d == 1 + seed % 2;
                                    };
                                    if (wall && len < 3) continue;
                                    foreach (FallenLay f in AerialMath.LayFallenStrands(tips, basePt, brk, len * 1.05, seed * 131 + dir, count, walk))
                                    {
                                        lays++;
                                        var pts = f.Pts.Select(p => new V2(p.X, p.Z)).ToList();
                                        List<double> ks = CordShapeAudit.Kinks(pts, null);
                                        double t = MaxTurn(pts, CordShapeAudit.KinkArc);
                                        if (!wall)
                                        {
                                            if (ks.Count > 0) { kinked++; whereK += " [dir " + dir + " len " + len + " ht " + ht + " n " + count + " seed " + seed + " kinks at " + string.Join(",", ks.Select(v => v.ToString("0.00"))) + " of " + Geo.Length(pts).ToString("0.00") + ", ground from " + Geo.CumLen(pts)[Math.Max(0, f.GroundFrom)].ToString("0.00") + (f.Blocked ? ", blocked" : "") + "]"; }
                                            if (t > worst) { worst = t; where = "dir " + dir + " len " + len + " ht " + ht + " n " + count + " seed " + seed; }
                                        }
                                        else
                                        {
                                            walled++;
                                            double[] cum = new double[pts.Count];
                                            for (int i = 1; i < pts.Count; i++) cum[i] = cum[i - 1] + V2.Dist(pts[i - 1], pts[i]);
                                            foreach (double s in ks)
                                            {
                                                int i = Array.FindIndex(cum, c => c >= s); V2 k = pts[Math.Max(0, i)];
                                                bool forced = false;
                                                for (int x = (int)Math.Floor(k.X) - 1; x <= (int)Math.Floor(k.X) + 1 && !forced; x++)
                                                    for (int z = (int)Math.Floor(k.Z) - 1; z <= (int)Math.Floor(k.Z) + 1 && !forced; z++)
                                                        if (!walk(x, z) && Math.Max(Math.Max(x - k.X, k.X - (x + 1)), 0) + Math.Max(Math.Max(z - k.Z, k.Z - (z + 1)), 0) <= CordShapeAudit.ForceNear) forced = true;
                                                if (forced) forcedSeen++;
                                                else { unforced++; whereW = "dir " + dir + " len " + len + " ht " + ht + " n " + count + " seed " + seed + " at " + k; }
                                            }
                                        }
                                        // the shock cells are the cells under the drawn ground wire, nothing more or less
                                        var shock = new HashSet<(int, int)>(AerialMath.GroundCells(f).Select(c => (c.x, c.z)));
                                        shock.Add(((int)Math.Floor(f.Tip.X), (int)Math.Floor(f.Tip.Z)));
                                        // the drawn ground wire, walked cell by cell (a grid walk, not the production clip): each segment's cells in order
                                        var drawn = new HashSet<(int, int)>();
                                        List<P2> g = AerialMath.GroundPts(f).ToList();
                                        if (g.Count > 0) drawn.Add(((int)Math.Floor(g[0].X), (int)Math.Floor(g[0].Z)));
                                        for (int i = 0; i + 1 < g.Count; i++) foreach (var c in GridWalk(g[i], g[i + 1])) drawn.Add(c);
                                        var missing = shock.Where(c => !drawn.Contains(c)).ToList();
                                        var extra = drawn.Where(c => !shock.Contains(c)).ToList();
                                        if (missing.Count > 0 || extra.Count > 0) { cellBad++; whereC = "dir " + dir + " len " + len + " n " + count + " seed " + seed + " missing " + missing.Count + " extra " + extra.Count; }
                                    }
                                }
            // the reading, pass or fail: worst value, limit, cases read
            Console.WriteLine("T_FALLEN_CURVE_OFFLINE: " + lays + " lays (" + (lays - walled) + " open, " + walled + " beside a wall); open ground worst turn in "
                + CordShapeAudit.KinkArc + " cell " + worst.ToString("0.0") + " deg (limit " + CordShapeAudit.KinkDeg + ") at " + where + "; kinked " + kinked
                + "; wall kinks forced " + forcedSeen + ", unforced " + unforced + "; shock cells differ " + cellBad);
            // the sideways bend is held softly: more bend still moves the wire out, never onto a flat line along the limit
            C(AerialMath.Geo2Clamp(2.0, 2.6) < AerialMath.Geo2Clamp(3.0, 2.6) && AerialMath.Geo2Clamp(3.0, 2.6) < AerialMath.Geo2Clamp(5.0, 2.6) && AerialMath.Geo2Clamp(50, 2.6) <= 2.6 && AerialMath.Geo2Clamp(-50, 2.6) >= -2.6,
                "fallen wire: the sideways limit is soft (no flat stretch along the limit between two corners; walk brief 2026-11-24)");
            C(AerialMath.FallenPolishHooked, "fallen wire: AerialMath found FallenUnkink.Polish in its assembly (the unkink step is on)");
            C(kinked == 0, "fallen wire, open ground: no kink anywhere on the wire (CordShapeAudit.Kinks, " + CordShapeAudit.KinkDeg + " deg in " + CordShapeAudit.KinkArc
                + " cell): " + kinked + " of " + (lays - walled) + " lays kinked; worst turn in " + CordShapeAudit.KinkArc + " cell " + worst.ToString("0.0") + " deg (limit "
                + CordShapeAudit.KinkDeg + ") at " + where + whereK);
            C(walled > 0 && unforced == 0, "fallen wire, beside a wall: a kink only where a blocked cell is within " + CordShapeAudit.ForceNear + " cell of it: "
                + unforced + " unforced, " + forcedSeen + " forced, over " + walled + " lays" + (unforced > 0 ? "; one at " + whereW : ""));
            C(cellBad == 0, "fallen wire: the shock cells (AerialMath.GroundCells) are the cells under the drawn ground wire: " + cellBad + " of " + lays + " lays differ"
                + (cellBad > 0 ? "; one: " + whereC : ""));
            C(!ShockRule.Takes(ShockReach.All, LineKind.DownedSpan, true, true, false, false, true) && ShockRule.Takes(ShockReach.All, LineKind.DownedSpan, true, true, false, false, false),
                "fallen wire: the colonist re-stringing that wire is exempt, a bystander on the same cell is shocked");
        }

        /// <summary>The cells segment a-b passes through, by an Amanatides-Woo grid walk (the test's own instrument, independent of
        /// AerialMath.GroundCells' clip).</summary>
        private static IEnumerable<(int, int)> GridWalk(P2 a, P2 b)
        {
            int x = (int)Math.Floor(a.X), z = (int)Math.Floor(a.Z), xe = (int)Math.Floor(b.X), ze = (int)Math.Floor(b.Z);
            double dx = b.X - a.X, dz = b.Z - a.Z;
            int sx = Math.Sign(dx), sz = Math.Sign(dz);
            double tdx = sx != 0 ? Math.Abs(1 / dx) : double.MaxValue, tdz = sz != 0 ? Math.Abs(1 / dz) : double.MaxValue;
            double tx = sx > 0 ? (x + 1 - a.X) * tdx : sx < 0 ? (a.X - x) * tdx : double.MaxValue;
            double tz = sz > 0 ? (z + 1 - a.Z) * tdz : sz < 0 ? (a.Z - z) * tdz : double.MaxValue;
            yield return (x, z);
            for (int guard = 0; guard < 10000 && (x != xe || z != ze); guard++)
            {
                if (tx < tz) { x += sx; tx += tdx; } else { z += sz; tz += tdz; }
                if (Math.Min(tx, tz) > 1 + 1e-9 && (x != xe || z != ze)) yield break;
                yield return (x, z);
            }
        }

        /// <summary>The kink instrument's own reading of a line: the largest turn, in degrees, summed with its sign over <paramref name="arc"/>
        /// of line resampled at CordShapeAudit.KinkStep (CordShapeAudit.Kinks flags it at KinkDeg).</summary>
        private static double MaxTurn(List<V2> pts, double arc)
        {
            List<V2> q = Geo.Resample(pts, CordShapeAudit.KinkStep);
            int n = q.Count, k = Math.Max(2, (int)Math.Round(arc / CordShapeAudit.KinkStep));
            if (n < k + 2) return 0;
            var t = new double[n];
            for (int i = 1; i < n - 1; i++)
            {
                V2 u = q[i] - q[i - 1], v = q[i + 1] - q[i];
                t[i] = Math.Atan2(u.X * v.Z - u.Z * v.X, u.X * v.X + u.Z * v.Z);
            }
            double worst = 0;
            for (int i = 1; i + k - 1 < n - 1; i++)
            {
                double s = 0;
                for (int j = i; j < i + k - 1; j++) s += t[j];
                worst = Math.Max(worst, Math.Abs(s) * 180 / Math.PI);
            }
            return worst;
        }

        /// <summary>The touchdown's turn reading (bar fallen_wire_curves_onto_ground): the largest turn, in degrees, summed with its sign over
        /// <see cref="TouchArc"/> of line, on the stretch from the insulator to <see cref="TouchPast"/> cell past the touchdown, and where it is.
        /// CordShapeAudit.Kinks (50 degrees in 0.12 cell) let a V through here: the judged live wire of LOOK-GimmeSomeSlack-live_game-1-27fa3a
        /// (Steve2, west mast, 2026-12-12) turned 94 degrees in 0.42 cell at its touchdown and read 41 degrees in 0.12 cell, under that limit.</summary>
        internal static (double deg, P2 at) TouchTurn(FallenLay f)
        {
            if (f.GroundFrom < 0 || f.Pts.Count < 3) return (0, f.Tip);
            var pts = f.Pts.Select(p => new V2(p.X, p.Z)).ToList();
            double end = Geo.CumLen(pts)[f.GroundFrom] + TouchPast;
            List<V2> q = Geo.Resample(pts, CordShapeAudit.KinkStep);
            int n = q.Count, k = Math.Max(2, (int)Math.Round(TouchArc / CordShapeAudit.KinkStep));
            double step = Geo.Length(pts) / Math.Max(1, n - 1);
            var t = new double[n];
            for (int i = 1; i < n - 1; i++)
            {
                V2 u = q[i] - q[i - 1], v = q[i + 1] - q[i];
                t[i] = Math.Atan2(u.X * v.Z - u.Z * v.X, u.X * v.X + u.Z * v.Z);
            }
            double worst = 0; P2 at = f.Tip;
            for (int i = 1; i + k - 1 < n - 1 && i * step <= end; i++)
            {
                double s = 0;
                for (int j = i; j < i + k - 1; j++) s += t[j];
                double d = Math.Abs(s) * 180 / Math.PI;
                if (d > worst) { worst = d; V2 m = q[i + (k - 1) / 2]; at = new P2(m.X, m.Z); }
            }
            return (worst, at);
        }

        /// <summary>The window of the touchdown reading (a turn summed over a quarter cell: 45 degrees there is a radius of 0.32 cell, 15 pixels
        /// at play zoom, a bend; the judged V read 66 degrees, a radius of 0.2 cell), and how far past the touchdown it reads.</summary>
        internal const double TouchArc = 0.25, TouchPast = 0.6;
        /// <summary>The two readings: a touchdown that turns no more than TouchPassDeg in TouchArc reads as a curve, one that turns
        /// TouchFailDeg or more reads as a V (the judged live V: 66). Between them a look decides (two_readings).</summary>
        internal const double TouchPassDeg = 45, TouchFailDeg = 60;
        /// <summary>A break under this many cells from its mast leaves a cable (2.1 cells) hardly longer than a lamp mast's insulator is high: falling
        /// up the screen, it comes down past its own ground run and must turn back up it within a cell, a curl at its foot (KNOWN_LIMITS.md). Those
        /// lays are read and counted, and do not decide the check.</summary>
        internal const double TouchShortBreak = 3;

        /// <summary>T_FALLEN_TOUCHDOWN_ROUND (bar fallen_wire_curves_onto_ground, "no sharp bend where it touches down; only a wall or another blocked
        /// cell may force a tight turn"): the shipped fallen wire, as LayFallenStrands lays it, over the sweep of FallenTouchdown (16 directions, 2 to
        /// 14 cells, both insulator heights, 1 to 3 strands, 6 seeds; open ground and beside a wall). On open ground no touchdown of a break
        /// TouchShortBreak or more from its mast reads a V (TouchFailDeg); the PASS and between counts are printed with it. Beside a wall a V
        /// stands only where the wall forces it: a blocked cell lies within ForceNear of it, or the same strands laid without the wall read no V
        /// there (the wall kept the drop from swinging round: a drop is never drawn over a blocked cell it did not cross). The judged code read
        /// 899 V on open ground (all breaks).</summary>
        private static void FallenTouchdownRound()
        {
            int lays = 0, open = 0, pass = 0, fail = 0, between = 0, shortOpen = 0, shortV = 0, walledV = 0, wallNear = 0, wallCaused = 0, unforced = 0;
            double worst = 0, worstShort = 0; string where = "", whereW = "";
            double[] lengths = { 2.0, 3.5, 5.0, 7.0, 10.0, 14.0 };
            double[] heights = { 1.9, 3.22 };
            for (int dir = 0; dir < 16; dir++)
                foreach (double len in lengths)
                    foreach (double ht in heights)
                        for (int count = 1; count <= 3; count++)
                            for (int seed = 1; seed <= 6; seed++)
                                foreach (bool wall in new[] { false, true })
                                {
                                    if (wall && len < 3) continue;
                                    double a = dir * Math.PI / 8, cx = Math.Cos(a), cz = Math.Sin(a);
                                    var basePt = new P2(40.5, 40.5);
                                    var tips = new List<P2> { new P2(40.5 - 0.3, 40.5 + ht), new P2(40.5, 40.5 + ht), new P2(40.5 + 0.3, 40.5 + ht) };
                                    var brk = new P2(40.5 + len * cx, 40.5 + len * cz);
                                    int wx = (int)Math.Floor(40.5 + 0.5 * len * cx), wz = (int)Math.Floor(40.5 + 0.5 * len * cz);
                                    int sd = seed;
                                    Func<int, int, bool> walk = !wall ? (x, z) => true : (Func<int, int, bool>)((x, z) =>
                                    {
                                        int d = Math.Abs(cx) >= Math.Abs(cz) ? (x == wx ? Math.Abs(z - wz) : 99) : (z == wz ? Math.Abs(x - wx) : 99);
                                        return d > 2 || d == 1 + sd % 2;
                                    });
                                    List<FallenLay> strands = AerialMath.LayFallenStrands(tips, basePt, brk, len * 1.05, seed * 131 + dir, count, walk);
                                    List<FallenLay> bare = null;      // the same strands with the wall taken away: what the wall itself changed
                                    for (int si = 0; si < strands.Count; si++)
                                    {
                                        FallenLay f = strands[si];
                                        lays++;
                                        var (deg, at) = TouchTurn(f);
                                        string here = "dir " + dir + " len " + len + " ht " + ht + " n " + count + " seed " + seed + " at (" + at.X.ToString("0.00") + "," + at.Z.ToString("0.00") + ")";
                                        if (!wall && len < TouchShortBreak)
                                        {
                                            shortOpen++;
                                            if (deg >= TouchFailDeg) shortV++;
                                            worstShort = Math.Max(worstShort, deg);
                                        }
                                        else if (!wall)
                                        {
                                            open++;
                                            if (deg <= TouchPassDeg) pass++; else if (deg >= TouchFailDeg) fail++; else between++;
                                            if (deg > worst) { worst = deg; where = here; }
                                        }
                                        else if (deg >= TouchFailDeg)
                                        {
                                            walledV++;
                                            bool forced = false;
                                            for (int x = (int)Math.Floor(at.X) - 1; x <= (int)Math.Floor(at.X) + 1 && !forced; x++)
                                                for (int z = (int)Math.Floor(at.Z) - 1; z <= (int)Math.Floor(at.Z) + 1 && !forced; z++)
                                                    if (!walk(x, z) && Math.Max(Math.Max(x - at.X, at.X - (x + 1)), 0) + Math.Max(Math.Max(z - at.Z, at.Z - (z + 1)), 0) <= CordShapeAudit.ForceNear) forced = true;
                                            if (forced) { wallNear++; continue; }
                                            bare = bare ?? AerialMath.LayFallenStrands(tips, basePt, brk, len * 1.05, seed * 131 + dir, count, (x, z) => true);
                                            if (si < bare.Count && TouchTurn(bare[si]).deg < TouchFailDeg) { wallCaused++; continue; }
                                            unforced++; whereW = here + " " + deg.ToString("0.0") + " deg";
                                        }
                                    }
                                }
            // the reading, pass or fail: counts on each side of both lines, the worst value and where, the short breaks apart
            Console.WriteLine("T_FALLEN_TOUCHDOWN_ROUND: " + lays + " lays; open ground, breaks " + TouchShortBreak + "+ cells out: " + open + " lays, worst touchdown turn in "
                + TouchArc + " cell " + worst.ToString("0.0") + " deg at " + where + "; PASS reading (<= " + TouchPassDeg + ") " + pass + ", V (>= " + TouchFailDeg + ") " + fail
                + ", between " + between + "; short breaks (under " + TouchShortBreak + " cells, not deciding): " + shortOpen + " lays, " + shortV + " V, worst "
                + worstShort.ToString("0.0") + "; beside a wall: " + walledV + " V (" + wallNear + " within " + CordShapeAudit.ForceNear + " cell of a blocked cell, "
                + wallCaused + " where the same lay without the wall reads none), unforced " + unforced);
            C(open > 0 && fail == 0, "T_FALLEN_TOUCHDOWN_ROUND fallen wire, open ground: no touchdown reads a V (turn in " + TouchArc + " cell >= " + TouchFailDeg
                + " deg): " + fail + " of " + open + " lays do; " + pass + " read a curve (<= " + TouchPassDeg + "), " + between + " between; worst " + worst.ToString("0.0") + " deg at " + where);
            C(unforced == 0, "T_FALLEN_TOUCHDOWN_ROUND fallen wire, beside a wall: a touchdown V (>= " + TouchFailDeg + " deg) only where the wall forces it (a blocked cell within "
                + CordShapeAudit.ForceNear + " cell, or the same lay without the wall reads none): " + unforced + " unforced of " + walledV + (unforced > 0 ? "; one at " + whereW : ""));
        }

        private static void SparseFallenTouchdown()
        {
            var sparse = new FallenLay
            {
                Pts = new List<P2> { new P2(10, 14), new P2(10, 10.05), new P2(10, 10), new P2(10.05, 10), new P2(14, 10) },
                GroundFrom = 2,
                Tip = new P2(14, 10)
            };
            FallenUnkink.Polish(sparse, (x, z) => true);
            double sparseTurn = TouchTurn(sparse).deg;
            C(sparseTurn <= TouchPassDeg && P2.Dist(sparse.Pts[0], new P2(10, 14)) < 1e-9
                && P2.Dist(sparse.Pts[sparse.Pts.Count - 1], sparse.Tip) < 1e-9
                && P2.Dist(sparse.Pts[sparse.GroundFrom], new P2(10, 10)) < 0.5,
                $"T_FALLEN_TOUCHDOWN_ROUND sparse open lay keeps its ends and rounds near touchdown ({sparseTurn:0.0} deg)");
        }

        private static void Fallen()
        {
            SparseFallenTouchdown();
            FallenTouchdown();
            FallenTouchdownRound();
            Func<int, int, bool> open = (x, z) => true;
            var basePt = new P2(10.5, 10.5);
            var top = new P2(10.5 + 0.087, 10.5 + 3.22);                 // the middle insulator, 3.22 cells up
            var brk = new P2(16.5, 10.5);                                 // the cut cell's centre (half of a 12-cell span)
            FallenLay f = AerialMath.LayFallen(top, basePt, brk, 6.0 * 1.05, 42, open);
            double maxSeg = 0, len = 0;
            for (int i = 1; i < f.Pts.Count; i++) { double d = P2.Dist(f.Pts[i - 1], f.Pts[i]); len += d; maxSeg = Math.Max(maxSeg, d); }
            // B21 (owner review 2026-10-04): the downed wire reaches down to the break, as one piece from the insulator
            C(f.Pts.Count >= 10 && P2.Dist(f.Pts[0], top) < 1e-9 && P2.Dist(f.Tip, f.Pts[f.Pts.Count - 1]) < 1e-9 &&
              P2.Dist(f.Tip, brk) <= 2.6 && maxSeg <= 0.3 && !f.Blocked,
              "B21 cut wire is ONE polyline from the insulator to the break point (start " + f.Pts[0] + " tip " + f.Tip + " break " + brk + ", max gap " + maxSeg.ToString("0.00") + ")");
            int touch = f.GroundFrom;
            C(f.Pts.All(p => p.Z <= top.Z + 1e-9) && touch > 0 && len < 2.4 * (P2.Dist(basePt, brk) + 3.22),
              "it hangs down from the top, then lies on the ground to the break, length " + len.ToString("0.00"));
            for (int seed = 1; seed <= 40; seed++)
            {
                FallenLay q = AerialMath.LayFallen(top, basePt, new P2(10.5, 17.5), 7.35, seed, open);
                double dev = q.Pts.Skip(q.GroundFrom).Max(p => Math.Abs(p.X - 10.5));
                C(dev >= 0.5 && dev <= 4.2, "seed " + seed + ": a 7-cell wire lying along its own span's line leaves that line, by " + dev.ToString("0.00") + " cells");
            }
            // a wall along one side of where it falls (rows below the base blocked): a wire whose bends go that way turns them the other way, and stays
            // a loose cord, rather than halving its slack into a rod (the Futuristic cut span beside rocks, pass 10). Halving only: 16/40; mirror first: 31/40
            int loose = 0;
            var lens = new List<string>();
            for (int seed = 1; seed <= 40; seed++)
            {
                FallenLay q = AerialMath.LayFallen(top, basePt, brk, 6.3, seed, (x, z) => z >= 10);
                double ql = 0;
                for (int i = q.GroundFrom + 1; i < q.Pts.Count; i++) ql += P2.Dist(q.Pts[i - 1], q.Pts[i]);
                double dev = q.Pts.Skip(q.GroundFrom).Max(p => Math.Abs(p.Z - 10.5));
                if (dev >= 0.6) loose++;
                lens.Add(dev.ToString("0.0"));
            }
            C(loose >= 28, "beside a wall " + loose + "/40 fallen wires still bend 0.6+ cell off their line (" + string.Join(" ", lens) + ")");
            // a shed built under the span (pass 12: a mortar on a lamp mast over a shed): the wire's own line meets the shed's wall 4.5 cells out.
            // It falls beside the shed with its whole length, a loose cord. Before, every seed stopped at that wall as a straight rod (0/40)
            Func<int, int, bool> shed = (x, z) => !(x >= 15 && x <= 20 && z >= 9 && z <= 13);
            int whole = 0, across = 0;
            var shedLens = new List<string>();
            for (int seed = 1; seed <= 40; seed++)
            {
                FallenLay q = AerialMath.LayFallen(top, basePt, new P2(24.5, 10.5), 14.7, seed, shed);
                double ql = 0;
                for (int i = q.GroundFrom + 1; i < q.Pts.Count; i++) ql += P2.Dist(q.Pts[i - 1], q.Pts[i]);
                if (q.GroundFrom >= 0 && q.Pts.Skip(q.GroundFrom).Any(p => !shed((int)Math.Floor(p.X), (int)Math.Floor(p.Z)))) across++;
                if (!q.Blocked && ql >= 0.8 * 14) whole++;
                shedLens.Add(ql.ToString("0"));
            }
            C(whole >= 36 && across == 0, "a shed under the span: " + whole + "/40 fallen wires lie their whole length beside it, " + across + " across it (" + string.Join(" ", shedLens) + ")");
            // a wall across every way it could fall: it stops at the wall, and the cable it has left lies piled in front of it, not as a rod
            FallenLay pile = AerialMath.LayFallen(top, basePt, new P2(24.5, 10.5), 14.7, 42, (x, z) => x < 16);
            double pl = 0;
            for (int i = pile.GroundFrom + 1; i < pile.Pts.Count; i++) pl += P2.Dist(pile.Pts[i - 1], pile.Pts[i]);
            C(pile.Blocked && pile.Tip.X < 16 && pl >= 1.6 * (pile.Tip.X - basePt.X), "a wall across its way: it piles up in front of the wall (" + pl.ToString("0.0") + " of cable in " +
              (pile.Tip.X - basePt.X).ToString("0.0") + " cells, tip " + pile.Tip + ")");
            FallenLay g = AerialMath.LayFallen(top, basePt, brk, 6.3, 42, (x, z) => x != 14);
            C(g.Blocked && g.Tip.X < 14 && g.Pts.Skip(1).All(p => (int)Math.Floor(p.X) != 14 || p.Z > 11.2), "a wall stops the lying wire before the wall (tip " + g.Tip + ")");
            FallenLay h = AerialMath.LayFallen(top, basePt, brk, 6.3, 42, open);
            C(h.Pts.Count == f.Pts.Count && h.Pts.Zip(f.Pts, (p, q) => P2.Dist(p, q) < 1e-12).All(v => v), "fallen wire deterministic by seed");
            FallenLay k = AerialMath.LayFallen(top, basePt, new P2(22.5, 10.5), 12.6, 7, open);
            double kl = 0;
            for (int i = 1; i < k.Pts.Count; i++) kl += P2.Dist(k.Pts[i - 1], k.Pts[i]);
            C(P2.Dist(k.Tip, new P2(22.5, 10.5)) <= 2.6 && kl > 0.85 * 12.6, "a span whose far pole died lies all the way to the dead pole's cell (" + kl.ToString("0.0") + ")");
            C(AerialMath.InsulatorIndex(0, 1, 3) == 1 && AerialMath.InsulatorIndex(0, 2, 3) == 0 && AerialMath.InsulatorIndex(1, 2, 3) == 2 &&
              Enumerable.Range(0, 3).All(i => AerialMath.InsulatorIndex(i, 3, 3) == i) && AerialMath.InsulatorIndex(2, 3, 1) == 0,
              "span strands fan to distinct insulators on the crossarm (1 -> middle, 2 -> outer pair, 3 -> one each)");
        }

        private static void Explosion()
        {
            var a = new P2(0, 0);
            var b = new P2(10, 0);
            C(AerialMath.SpanHit(a, b, new P2(5, 2), 2.5) && !AerialMath.SpanHit(a, b, new P2(5, 3), 2.5), "explosion hits a span whose ground line is within radius");
            C(Math.Abs(AerialMath.ClosestT(a, b, new P2(3, 4)) - 0.3) < 1e-9, "cut point = closest point on the span (t 0.3)");
            C(!AerialMath.SpanHit(a, b, new P2(-4, 0), 2.5), "beyond the end is a miss");
        }

        /// <summary>Owner Q3 (2026-10-06): a kinetic blast sways spans and never cuts them; ordinary blasts still cut.</summary>
        private static void KineticBlast()
        {
            var a = new P2(0, 0);
            var b = new P2(10, 0);
            var c = new P2(5, 1);
            const double hp = 40, dmg = 50;
            // kinetic: intact AND swayed, whatever the damage number says
            AerialMath.BlastKind kk = AerialMath.BlastKindFor(true, true, dmg, true, true);
            AerialMath.SpanBlast k = AerialMath.BlastSpan(a, b, c, 3, hp, dmg, kk);
            C(kk == AerialMath.BlastKind.Sway, "kinetic blast verdict is Sway (" + kk + ")");
            C(k.Hit && !k.Cut && k.Hp == hp, "kinetic blast leaves the span intact (hp " + k.Hp + ", cut " + k.Cut + ")");
            C(k.Kick >= AerialMath.BlastKickFloor && k.Kick <= 1 && Math.Abs(k.Kick - (1 - 1.0 / 3)) < 1e-9, "kinetic kick falls off with distance (" + k.Kick.ToString("0.000") + ")");
            C(k.Side == -1 && AerialMath.BlastSpan(a, b, new P2(5, -1), 3, hp, dmg, kk).Side == 1, "kinetic wave pushes the span away from the blast");
            double peak = 0;
            for (int age = 0; age < AerialMath.BlastSwayTicks; age++) peak = Math.Max(peak, Math.Abs(AerialMath.BlastSway(0.5, age, k.Kick, k.Side, 0.12, 7)));
            C(peak > 0.12 && peak <= 0.12 * AerialMath.BlastSwayGain + 1e-9, "kinetic blast swings mid-span harder than wind, within gain (" + peak.ToString("0.000") + ")");
            C(AerialMath.BlastSway(0.5, 0, k.Kick, k.Side, 0.12, 7) < 0, "first frame throws the span to the push side");
            C(AerialMath.BlastSway(0.0, 5, 1, 1, 0.12, 7) == 0 && AerialMath.BlastSway(1.0, 5, 1, 1, 0.12, 7) == 0, "blast sway is 0 at both insulators");
            C(AerialMath.BlastSway(0.5, AerialMath.BlastSwayTicks, 1, 1, 0.12, 7) == 0 && AerialMath.BlastSway(0.5, -1, 1, 1, 0.12, 7) == 0, "blast sway is 0 before the blast and once it settles");
            C(AerialMath.BlastSway(0.5, 30, 1, 1, 0.12, 7) == AerialMath.BlastSway(0.5, 30, 1, 1, 0.12, 7), "blast sway deterministic");
            C(!AerialMath.BlastSpan(a, b, new P2(5, 4), 3, hp, dmg, kk).Hit, "kinetic blast out of reach does nothing");
            // the kinetic setting off: ignored, still never cut
            C(AerialMath.BlastKindFor(true, true, dmg, true, false) == AerialMath.BlastKind.None, "kinetic sway off: the blast is ignored, never a cut");
            // ordinary blast: existing behaviour (wound, part at hp 0)
            AerialMath.BlastKind nk = AerialMath.BlastKindFor(true, false, dmg, true, true);
            AerialMath.SpanBlast n = AerialMath.BlastSpan(a, b, new P2(5, 0), 3, hp, dmg, nk);   // on the line: full damage
            C(nk == AerialMath.BlastKind.Cut && n.Hit && n.Cut && n.Hp == hp - dmg && n.Kick == 0, "ordinary blast still cuts (hp " + n.Hp + ")");
            AerialMath.SpanBlast w = AerialMath.BlastSpan(a, b, c, 3, hp, 10, nk);
            C(w.Hit && !w.Cut && Math.Abs(w.Hp - (hp - 10 * AerialMath.BlastCutFalloff(1, 3))) < 1e-9, "ordinary weak blast wounds without parting, with distance falloff (hp " + w.Hp + ")");
            C(AerialMath.BlastKindFor(true, false, dmg, false, true) == AerialMath.BlastKind.None, "explosions-cut setting off: ordinary blast ignored");
            C(AerialMath.BlastKindFor(false, false, dmg, true, true) == AerialMath.BlastKind.None && AerialMath.BlastKindFor(true, false, 0, true, true) == AerialMath.BlastKind.None,
              "harmless or zero-damage blast does nothing");
        }

        // ------------------------------------------------------------------ the one-way power tap
        private static void Tap()
        {
            double k = 1.6666667E-05;
            C(Math.Abs(AerialMath.TapStolenPerTick(500, 1000 * k, 0, k, false, true) - 500 * k) < 1e-12, "victim surplus 1000 W: tap takes its full 500 W");
            C(Math.Abs(AerialMath.TapStolenPerTick(500, 200 * k, 0, k, false, true) - 200 * k) < 1e-12, "victim surplus 200 W, no battery: tap takes only 200 W");
            C(Math.Abs(AerialMath.TapStolenPerTick(500, -100 * k, 600, k, false, true) - 500 * k) < 1e-12, "victim in deficit but with stored energy: batteries pay the full rate");
            C(AerialMath.TapStolenPerTick(500, -100 * k, 0, k, false, true) == 0, "victim with nothing to give: 0, never negative");
            C(AerialMath.TapStolenPerTick(500, 1000 * k, 600, k, true, true) == 0, "tapping our own net steals nothing");
            C(AerialMath.TapStolenPerTick(500, 1000 * k, 600, k, false, false) == 0, "taps disabled in settings: 0");
            C(Math.Abs(AerialMath.TapStolenPerTick(500, -100 * k, 300 * k, k, false, true) - 200 * k) < 1e-12, "deficit 100 W + 300 W-ticks stored: 200 W this tick");
        }

        // ------------------------------------------------------------------ PIPE_POLES_BUILD_SAG_WITH_SUBSTANCE phase 4: span kinds
        private static AnchorInfo P(int id, int x, int z, int max = 2, params int[] linked)
        {
            AnchorInfo a = A(id, x, z, 0, max, linked);
            a.Kind = AerialLineKind.Pipe;
            return a;
        }

        private static void PipeKind()
        {
            C(AerialMath.CanLink(P(1, 0, 0), A(2, 5, 0), 20) == LinkVerdict.WrongKind, "a pipe pole never links to a power mast (no pipe on a power grid)");
            C(AerialMath.CanLink(A(1, 0, 0), P(2, 5, 0), 20) == LinkVerdict.WrongKind, "a power mast never links to a pipe pole");
            C(AerialMath.CanLink(P(1, 0, 0), P(2, 5, 0), 12) == LinkVerdict.Ok, "two pipe poles in range link");
            float r12 = AerialKinds.RangeFor(AerialLineKind.Pipe, 20f, AerialKinds.PipeMaxSpanDefault);
            C(r12 == 12f && AerialMath.CanLink(P(1, 0, 0), P(2, 12, 0), r12) == LinkVerdict.Ok
              && AerialMath.CanLink(P(1, 0, 0), P(2, 13, 0), r12) == LinkVerdict.OutOfRange, "pipe span cap: 12 links, 13 refused (power's 20 does not apply)");
            C(AerialKinds.RangeFor(AerialLineKind.Power, 20f, 12f) == 20f, "power range stays the power slider's");
            C(AerialKinds.RangeFor(AerialLineKind.Pipe, 20f, 999f) == AerialKinds.PipeSpanMax && AerialKinds.RangeFor(AerialLineKind.Pipe, 20f, -5f) == AerialKinds.PipeSpanMin
              && AerialKinds.RangeFor(AerialLineKind.Pipe, 20f, float.NaN) == AerialKinds.PipeSpanMin, "a registered pipe range is bounded (garbage cannot make a 999-cell pipe)");
            C(AerialKinds.SagFor(AerialLineKind.Pipe, 0.06f, 0.02f) == 0.02f && AerialKinds.SagFor(AerialLineKind.Power, 0.06f, 0.02f) == 0.06f, "sag per kind");
            C(AerialKinds.SagFor(AerialLineKind.Pipe, 0.06f, 1f) == AerialKinds.PipeSagMax && AerialKinds.SagFor(AerialLineKind.Pipe, 0.06f, -1f) == 0f, "pipe sag bounded");
            C(AerialKinds.PipeSagDefault < 0.06f / 2f, "owner's widths card: pipe sag about a third of the wire's 6%");
            // sag at the extremes, through the production curve
            List<P2> flat = AerialMath.SpanCurve(new P2(0, 0), new P2(12, 0), AerialKinds.SagFor(AerialLineKind.Pipe, 0.06f, 0f));
            C(flat.All(q => Math.Abs(q.Z) < 1e-12), "pipe sag 0: the span is a straight chord");
            List<P2> deep = AerialMath.SpanCurve(new P2(0, 0), new P2(12, 0), AerialKinds.SagFor(AerialLineKind.Pipe, 0.06f, 0.06f));
            C(Math.Abs(deep.Min(q => q.Z) + 0.72) < 1e-6 && Math.Abs(AerialKinds.SagDepth(12, 0.06) - 0.72) < 1e-12, "pipe sag 6% over 12 cells: 0.72 cells deep at mid-span");
            C(deep[0].Z == 0 && deep[deep.Count - 1].Z == 0, "the pipe ends stay on the insulators at any sag");
            C(AerialKinds.StrandCap(AerialLineKind.Pipe, 3) == 1 && AerialKinds.StrandCap(AerialLineKind.Power, 3) == 3, "a pipe span is one strand");
            C(!AerialKinds.Drips(AerialLineKind.Pipe, true) && AerialKinds.Drips(AerialLineKind.Power, true) && !AerialKinds.Sways(AerialLineKind.Pipe)
              && !AerialKinds.CarriesPower(AerialLineKind.Pipe) && AerialKinds.CarriesPower(AerialLineKind.Power), "a pipe: no drip loop, no sway, no power");
            var mixed = new List<AnchorInfo> { P(1, 0, 0), P(2, 8, 0), A(3, 4, 0), A(4, 12, 0) };
            List<(int, int)> mst = AerialMath.MinimumSpanningLinks(mixed, 20);
            C(mst.Count == 2 && mst.Contains((1, 2)) && mst.Contains((3, 4)), "auto-link selected never joins kinds (pipe 1-2, power 3-4)");
            var others = new List<AnchorInfo> { A(2, 1, 0), P(3, 6, 0) };
            C(AerialMath.AutoLinkPick(P(1, 0, 0), others, 12) == 3, "a new pipe pole auto-links to the nearest PIPE pole, skipping a nearer mast");
        }

        // ------------------------------------------------------------------ a checker that cannot fail proves nothing
        private static void CanFail()
        {
            int before = mineFails;
            Action<bool, string> real = check;
            int planted = 0;
            check = (ok, msg) => { if (!ok) planted++; };
            C(AerialMath.CanLink(A(1, 0, 0), A(2, 25, 0), 20) == LinkVerdict.Ok, "planted: an out-of-range link reads Ok");
            C(AerialMath.SpanCurve(new P2(0, 0), new P2(10, 0), 0.06).All(p => p.Z == 0), "planted: a sagging span is straight");
            check = real;
            mineFails = before;
            mine -= 2;
            C(planted == 2, "sanity probe: both planted wrong expectations were detected (" + planted + "/2)");
        }
        // ------------------------------------------------------------------ a mast's local drop is a too-long cord on the ground (pass 13)
        /// <summary>Blind judge, pass 12: the drop "from the lamp mast to a lamp" read as "a shallow taut arc" in every look; owner, sitting
        /// 2026-11-08: "Items should connect to the bottom of a power pole (beneath its base)". A drop is a loose cord on the ground from the
        /// pole's foot to the device (SittingChecks.FootDrop holds the foot itself).</summary>
        private static void Drops()
        {
            var basePt = new P2(20.5, 20.5);
            int total = 0, ends = 0, loose = 0, rods = 0, tight = 0, high = 0, highFree = 0, upLays = 0;
            double worst = 0, worstRatio = 99;
            for (int dir = 0; dir < 8; dir++)
                for (int seed = 0; seed < 10; seed++)
                {
                    double ang = dir * Math.PI / 4 + 0.2 * seed / 10.0, d = 2.5 + 0.4 * seed;
                    var dev = new P2(basePt.X + Math.Cos(ang) * d, basePt.Z + Math.Sin(ang) * d);
                    total++;
                    FallenLay l = AerialMath.LayFootDrop(basePt, dev, 1000 + 37 * seed + dir, (x, z) => true);
                    if (P2.Dist(l.Pts[0], basePt) < 1e-9 && P2.Dist(l.Pts[l.Pts.Count - 1], dev) < 1e-6 && l.GroundFrom == 0) ends++;
                    double ratio = PathLen(l.Pts, 0) / Math.Max(1e-6, P2.Dist(basePt, dev));
                    worstRatio = Math.Min(worstRatio, ratio);
                    if (ratio >= 1.3) loose++;
                    double run = AerialMath.LongestStraight(l.Pts, AerialMath.DeadStraight);
                    worst = Math.Max(worst, run);
                    if (run > 2.5) rods++;
                    if (MinRadius(l.Pts) < 0.4) tight++;
                    // the run stays down the screen: none of it behind the pole or under the wires, up-screen of its foot and device
                    double Rise(List<P2> f) { double hi = Math.Max(basePt.Z, dev.Z), r = 0; foreach (P2 q in f) r = Math.Max(r, q.Z - hi); return r; }
                    if (Rise(l.Pts) > AerialMath.DropRise + 1e-6) high++;
                    if (dev.Z > basePt.Z + 0.5) { upLays++; List<P2> free = AerialMath.LooseRun(basePt, dev, 1000 + 37 * seed + dir, _ => true); if (free != null && Rise(free) > 0.6) highFree++; }
                }
            C(ends == total, $"each drop leaves the pole's foot on the ground and ends on its device ({ends}/{total})");
            C(loose == total, $"each drop is at least 1.3x the ground it covers ({loose}/{total}, worst {worstRatio:0.00}x)");
            C(rods == 0, $"no drop has a dead-straight stretch over 2.5 cells ({rods}, worst {worst:0.00})");
            // owner, 2026-11-07: "what they avoid are sharp curves unless they must": slow wide curves, not kinks and hairpins
            C(tight <= total / 10, $"at most one drop in ten bends tighter than a 0.4-cell radius ({tight}/{total})");
            C(high == 0, $"no drop wanders more than {AerialMath.DropRise} cell up-screen of its foot and device, behind the pole and under the wires ({high}/{total})");
            C(highFree >= upLays / 4, $"can fail: let free, the run to a device up-screen of the pole rises over 0.6 cell past it in {highFree}/{upLays}");
        }

        /// <summary>The tightest radius of curvature along a dense run, over half-cell windows, its first and last half cell left out.</summary>
        private static double MinRadius(List<P2> p)
        {
            double worst = double.MaxValue;
            for (int i = 20; i < p.Count - 20; i += 2)
            {
                P2 a = p[i - 10], b = p[i], c = p[i + 10];
                double ab = P2.Dist(a, b), bc = P2.Dist(b, c), ca = P2.Dist(c, a);
                double ar = Math.Abs((b.X - a.X) * (c.Z - a.Z) - (b.Z - a.Z) * (c.X - a.X)) / 2;
                if (ar > 1e-9) worst = Math.Min(worst, ab * bc * ca / (4 * ar));
            }
            return worst;
        }

        private static double PathLen(List<P2> p, int from)
        {
            double L = 0;
            for (int i = from + 1; i < p.Count; i++) L += P2.Dist(p[i - 1], p[i]);
            return L;
        }

        // ------------------------------------------------------------------ 0.4.0: plain switches default on (T_SETTINGS_ZERO_FOUR_OFFLINE)
        /// <summary>T_SETTINGS_ZERO_FOUR_OFFLINE (bar new_switches_plain_default_on): sweeps all combinations of
        /// (shockOn x wireWorkIsJob x shockFloorsEnabled x electrifiedLiquidEnabled x live) on ShockRule's pure 0.4.0
        /// gating, then verifies AerialSettings.cs defaults, save/load, reset, window labels (no biome), Masters
        /// declarations, and production read sites.</summary>
        private static void ZeroFourSwitches()
        {
            int cases = 0, wrong = 0;
            // 1. pure gating table: every combination of the four switches x source/grid live
            foreach (bool shockOn in new[] { false, true })
                foreach (bool wireJob in new[] { false, true })
                    foreach (bool floorsOn in new[] { false, true })
                        foreach (bool liquidOn in new[] { false, true })
                            foreach (bool live in new[] { false, true })
                            {
                                cases++;
                                bool gotJob = ShockRule.WireWorkUsesJob(wireJob);
                                bool gotMenu = ShockRule.ShockFloorInBuildMenu(floorsOn);
                                bool gotFloor = ShockRule.ShockFloorLive(shockOn, floorsOn, live);
                                bool gotLiq = ShockRule.LiquidElectrifies(shockOn, liquidOn, live);
                                if (gotJob != wireJob || gotMenu != floorsOn ||
                                    gotFloor != (shockOn && floorsOn && live) ||
                                    gotLiq != (shockOn && liquidOn && live))
                                    wrong++;
                            }
            C(wrong == 0 && cases == 32, $"0.4.0 switches pure gating: {cases} cases read, {wrong} wrong (limit 0)");
            C(ShockRule.WireWorkIsJobDefault && ShockRule.ShockFloorsDefault && ShockRule.ElectrifiedLiquidDefault,
              "0.4.0 switches: shipped pure defaults are all true");
            // Live wires can shock off stops all zaps (shock floor and liquid) while wire-jobs remains independent
            C(!ShockRule.ShockFloorLive(false, true, true) && !ShockRule.LiquidElectrifies(false, true, true) && ShockRule.WireWorkUsesJob(true),
              "0.4.0 switches: shockOn off stops shock floor and liquid zaps while wire jobs stay independent");
            // Each switch off disables only its own feature
            C(!ShockRule.WireWorkUsesJob(false) && ShockRule.ShockFloorLive(true, true, true) && ShockRule.LiquidElectrifies(true, true, true),
              "0.4.0 switches: wireWorkIsJob off disables only wire jobs");
            C(!ShockRule.ShockFloorInBuildMenu(false) && !ShockRule.ShockFloorLive(true, false, true) && ShockRule.LiquidElectrifies(true, true, true) && ShockRule.WireWorkUsesJob(true),
              "0.4.0 switches: shockFloorsEnabled off hides build menu and makes floor dead conduit only");
            C(!ShockRule.LiquidElectrifies(true, false, true) && ShockRule.ShockFloorLive(true, true, true) && ShockRule.WireWorkUsesJob(true),
              "0.4.0 switches: electrifiedLiquidEnabled off disables only liquid electrification");

            // 2. source binding on AerialSettings.cs and production callers
            string dir = SwitchFlipChecks.AerialSourceDir();
            C(dir != null, "0.4.0 switches: Aerial source folder found");
            if (dir == null) return;
            string settings = File.ReadAllText(Path.Combine(dir, "AerialSettings.cs"));
            var faults = ZeroFourSettingsFaults(settings);
            C(faults.Count == 0, $"0.4.0 switches AerialSettings binding: {faults.Count} fault(s) (limit 0)" +
              (faults.Count > 0 ? ": " + string.Join("; ", faults) : ""));
            string anchor = File.ReadAllText(Path.Combine(dir, "CompAerialAnchor.cs"));
            string shock = File.ReadAllText(Path.Combine(dir, "RM_FallenWireShock.cs"));
            string comp = File.ReadAllText(Path.Combine(dir, "RM_MapComponent_Aerial.cs"));
            C(anchor.Contains("AerialSettings.wireWorkIsJob"), "0.4.0 switches: CompAerialAnchor reads AerialSettings.wireWorkIsJob");
            C(shock.Contains("AerialSettings.shockFloorsEnabled"), "0.4.0 switches: RM_FallenWireShock reads AerialSettings.shockFloorsEnabled");
            C(shock.Contains("AerialSettings.electrifiedLiquidEnabled") && comp.Contains("AerialSettings.electrifiedLiquidEnabled"),
              "0.4.0 switches: RM_FallenWireShock and RM_MapComponent_Aerial read AerialSettings.electrifiedLiquidEnabled");
            C(Regex.IsMatch(comp, @"public void Notify_SettingsChanged\(\)[\s\S]{0,200}contactsDirty = true;"),
              "0.4.0 switches: Notify_SettingsChanged marks contacts dirty so current-map toggles act at once");

            // planted: defaulting false or naming a biome is caught
            string plantFalse = settings.Replace("public static bool wireWorkIsJob = true;", "public static bool wireWorkIsJob = false;");
            string plantBiome = settings.Replace("\"Wire work is a colonist job\"", "\"Wire work is a colonist job outside this biome\"");
            C(ZeroFourSettingsFaults(plantFalse).Count > 0 && ZeroFourSettingsFaults(plantBiome).Count > 0,
              "0.4.0 switches: planted default-false and biome-gated label are both refused");
        }

        private static List<string> ZeroFourSettingsFaults(string s)
        {
            var f = new List<string>();
            foreach (var (field, label) in new[] {
                ("wireWorkIsJob", "Wire work is a colonist job"),
                ("shockFloorsEnabled", "Shock floors"),
                ("electrifiedLiquidEnabled", "Live wires electrify liquid") })
            {
                if (!s.Contains($"public static bool {field} = true;")) f.Add($"missing default-true field {field}");
                if (!s.Contains($"Scribe_Values.Look(ref {field}, \"{field}\", true);")) f.Add($"missing save/load default-true for {field}");
                if (!Regex.IsMatch(s, $@"ResetToDefaults\(\)[\s\S]*?{field} = true;")) f.Add($"ResetToDefaults does not reset {field}");
                Match cb = Regex.Match(s, $@"CheckboxLabeled\(\""([^\""]*)\"",\s*ref\s+{field}\b([^\n;]*)");
                if (!cb.Success) f.Add($"missing CheckboxLabeled for {field}");
                else
                {
                    if (cb.Groups[1].Value != label) f.Add($"label for {field} is '{cb.Groups[1].Value}', expected '{label}'");
                    if (Regex.IsMatch(cb.Value, @"\bbiome\b", RegexOptions.IgnoreCase)) f.Add($"{field} checkbox names a biome");
                }
            }
            if (!Regex.IsMatch(s, @"\.Declare\(""enabled""[^;]*""wireWorkIsJob""")) f.Add("wireWorkIsJob not declared under enabled");
            if (!Regex.IsMatch(s, @"\.Declare\(""shockOn""[^;]*""shockFloorsEnabled""")) f.Add("shockFloorsEnabled not declared under shockOn");
            if (!Regex.IsMatch(s, @"\.Declare\(""shockOn""[^;]*""electrifiedLiquidEnabled""")) f.Add("electrifiedLiquidEnabled not declared under shockOn");
            return f;
        }

        // ------------------------------------------------------------------ 0.4.0: link & unlink colonist jobs (T_WIRE_JOBS_OFFLINE)
        /// <summary>T_WIRE_JOBS_OFFLINE (bars link_is_colonist_job, unlink_is_colonist_job): sweeps the shipped wire-order
        /// state machine (planned link, pending unlink, working, done, cancelled, switch off, build auto-link, save/load
        /// roundtrip, watchdog/removal/launch/rejoin interaction, work ticks) and checks production call-site bindings.</summary>
        private static void WireJobs()
        {
            int cases = 0, wrong = 0;
            // 1. power & physical invariants across all four SpanStates
            var allStates = new[] { SpanState.Up, SpanState.Cut, SpanState.Planned, SpanState.Unlinking };
            foreach (SpanState st in allStates)
            {
                cases++;
                bool wantPower = st == SpanState.Up || st == SpanState.Unlinking;
                bool wantOrder = st == SpanState.Planned || st == SpanState.Unlinking;
                if (AerialMath.SpanCarriesPower(st) != wantPower || AerialMath.SpanIsPhysicallyUp(st) != wantPower ||
                    AerialMath.SpanHasPendingOrder(st) != wantOrder)
                    wrong++;
                // save/load enum string roundtrip (Scribe_Values.Look writes enum name)
                if (!Enum.TryParse(st.ToString(), false, out SpanState loaded) || loaded != st) wrong++;
            }
            C(wrong == 0, $"wire jobs states & save/load roundtrip: {cases} states read, {wrong} wrong (limit 0)");
            C(!AerialMath.SpanCarriesPower(SpanState.Planned), "wire jobs: a planned link carries NO power before completion");
            C(AerialMath.SpanCarriesPower(SpanState.Unlinking), "wire jobs: a pending unlink keeps carrying power until taken down");

            // 2. OrderLink matrix: hasExisting x existing x wireWorkIsJob x isAutoLinkBuild
            int linkCases = 0, linkWrong = 0;
            foreach (bool hasEx in new[] { false, true })
                foreach (SpanState ex in allStates)
                    foreach (bool jobOn in new[] { false, true })
                        foreach (bool autoBuild in new[] { false, true })
                        {
                            linkCases++;
                            SpanState? next = AerialMath.OrderLink(hasEx, ex, jobOn, autoBuild);
                            SpanState? want;
                            if (!hasEx)
                                want = (jobOn && !autoBuild) ? SpanState.Planned : SpanState.Up;
                            else if (ex == SpanState.Unlinking)
                                want = SpanState.Up;
                            else if (ex == SpanState.Cut)
                                want = (jobOn && !autoBuild) ? (SpanState?)null : SpanState.Up;
                            else
                                want = null;
                            if (next != want) linkWrong++;
                        }
            C(linkWrong == 0 && linkCases == 32, $"wire jobs OrderLink matrix: {linkCases} cases read, {linkWrong} wrong (limit 0)");

            string groundLayer = File.ReadAllText(Path.Combine(SwitchFlipChecks.AerialSourceDir(), "SectionLayer_RM_AerialGround.cs"));
            C(AerialMath.SpanIsPhysicallyUp(SpanState.Unlinking) &&
              groundLayer.Contains("if (!AerialMath.SpanIsPhysicallyUp(l.state) || l.other == null"),
              "wire jobs: the ground shadow filter includes a span pending unlink");

            // 3. OrderUnlink matrix: existing x wireWorkIsJob
            int unlinkCases = 0, unlinkWrong = 0;
            foreach (SpanState ex in allStates)
                foreach (bool jobOn in new[] { false, true })
                {
                    unlinkCases++;
                    (bool remove, SpanState? next) = AerialMath.OrderUnlink(ex, jobOn);
                    bool wantRemove = !jobOn || ex == SpanState.Planned || ex == SpanState.Cut;
                    SpanState? wantNext = wantRemove ? (SpanState?)null : SpanState.Unlinking;
                    if (remove != wantRemove || next != wantNext) unlinkWrong++;
                }
            C(unlinkWrong == 0 && unlinkCases == 8, $"wire jobs OrderUnlink matrix: {unlinkCases} cases read, {unlinkWrong} wrong (limit 0)");

            // 4. full lifecycle transitions (planned->done, planned->cancel, up->unlink->done, up->unlink->cancel)
            SpanState? sPlan = AerialMath.OrderLink(false, SpanState.Up, wireWorkIsJob: true, isAutoLinkBuild: false);
            C(sPlan == SpanState.Planned && !AerialMath.SpanCarriesPower(sPlan.Value), "lifecycle: hand link creates Planned with no power");
            SpanState? sDone = AerialMath.CompleteLink(sPlan.Value);
            C(sDone == SpanState.Up && AerialMath.SpanCarriesPower(sDone.Value), "lifecycle: completing Planned link brings it Up with power");
            var sCancel = AerialMath.CancelLink(SpanState.Planned);
            C(sCancel.remove && sCancel.next == null, "lifecycle: cancelling Planned link removes it cleanly");
            var sCancelUp = AerialMath.CancelLink(SpanState.Up);
            C(!sCancelUp.remove && sCancelUp.next == SpanState.Up, "lifecycle: CancelLink leaves an Up span untouched");

            var uOrder = AerialMath.OrderUnlink(SpanState.Up, wireWorkIsJob: true);
            C(!uOrder.remove && uOrder.next == SpanState.Unlinking && AerialMath.SpanCarriesPower(uOrder.next.Value),
              "lifecycle: hand unlink marks Unlinking while keeping power");
            C(AerialMath.CompleteUnlink(SpanState.Unlinking) && !AerialMath.CompleteUnlink(SpanState.Up) && !AerialMath.CompleteUnlink(SpanState.Planned),
              "lifecycle: CompleteUnlink removes only Unlinking spans");
            C(AerialMath.CancelUnlink(SpanState.Unlinking) == SpanState.Up && AerialMath.CancelUnlink(SpanState.Up) == null,
              "lifecycle: cancelling pending unlink restores Up without dropping power");

            // build-time auto-link & switch-off instant path
            C(AerialMath.OrderLink(false, SpanState.Up, wireWorkIsJob: true, isAutoLinkBuild: true) == SpanState.Up,
              "wire jobs: build-time auto-link strings immediately without a second job");
            C(AerialMath.OrderLink(false, SpanState.Up, wireWorkIsJob: false, isAutoLinkBuild: false) == SpanState.Up &&
              AerialMath.OrderUnlink(SpanState.Up, wireWorkIsJob: false).remove,
              "wire jobs: wireWorkIsJob off makes link and unlink act at once");

            // 5. Watchdog, PlanRemoval, LaunchWarning, CutSpansRejoined respect Planned vs Unlinking
            var wd = AerialMath.WatchdogRepairs(new[] {
                new SpanNetRead { Span = 1, State = SpanState.Planned, NetA = 1, NetB = 2 },
                new SpanNetRead { Span = 2, State = SpanState.Unlinking, NetA = 1, NetB = 2 },
                new SpanNetRead { Span = 3, State = SpanState.Unlinking, NetA = 1, NetB = 1 },
            });
            C(wd.SequenceEqual(new[] { 2 }), "wire jobs: watchdog ignores Planned split nets and still checks Unlinking spans");

            var remPlan = AerialMath.PlanRemoval(1, killed: true, new List<(int, SpanState)> { (2, SpanState.Planned), (3, SpanState.Unlinking) });
            C(remPlan.Fallen.Count == 1 && remPlan.Fallen[0].Survivor == 3,
              "wire jobs: killed pole drops Unlinking wire but never drops an unstrung Planned wire");

            var lw = AerialMath.LaunchWarning(new[] {
                new LaunchAnchor { Id = 1, X = 5, Z = 5, Aboard = true, Spans = new List<(int, SpanState)> { (2, SpanState.Planned), (3, SpanState.Unlinking) } },
                new LaunchAnchor { Id = 2, X = 12, Z = 5, Aboard = false },
                new LaunchAnchor { Id = 3, X = 15, Z = 5, Aboard = false },
            }, keepAboard: true, warn: true);
            C(lw.Count == 1 && lw[0].Ground == 3, "wire jobs: launch warning names Unlinking ground wire and omits unstrung Planned wire");

            var rej = AerialMath.CutSpansRejoined(new[] { (1, 3, SpanState.Cut), (1, 2, SpanState.Planned), (2, 3, SpanState.Up) }, 2, on: true);
            C(rej.Count == 0, "wire jobs: an unstrung Planned span never clears a cut span until strung");

            // 6. work duration scales with span length and construction speed
            int tickCases = 0, tickWrong = 0;
            foreach (double len in new[] { 1.0, 5.0, 10.0, 20.0, 40.0 })
            {
                int slow = AerialMath.WireWorkTicks(len, 0.5);
                int norm = AerialMath.WireWorkTicks(len, 1.0);
                int fast = AerialMath.WireWorkTicks(len, 2.0);
                tickCases += 3;
                if (!(slow >= norm && norm >= fast && fast >= 30)) tickWrong++;
            }
            C(tickWrong == 0 && AerialMath.WireWorkTicks(20.0, 1.0) > AerialMath.WireWorkTicks(5.0, 1.0),
              $"wire jobs work ticks: {tickCases} cases read, {tickWrong} wrong (limit 0); 5c={AerialMath.WireWorkTicks(5, 1)}t, 20c={AerialMath.WireWorkTicks(20, 1)}t");

            // 7. source binding checks on production game files
            string dir = SwitchFlipChecks.AerialSourceDir();
            if (dir == null) return;
            string anchor = File.ReadAllText(Path.Combine(dir, "CompAerialAnchor.cs"));
            string comp = File.ReadAllText(Path.Combine(dir, "RM_MapComponent_Aerial.cs"));
            string jobPath = Path.Combine(dir, "WireOrderJob.cs");
            // a second click on a wire that already waits for a colonist leaves it up: the pure rule decides every physically-up span
            string unlinkBody = Regex.Match(anchor, @"public static bool Unlink\([\s\S]*?\n        \}").Value;
            C(AerialMath.OrderUnlink(SpanState.Unlinking, true) == (false, SpanState.Unlinking) &&
              unlinkBody.Contains("AerialMath.OrderUnlink(la.state, true)") && !unlinkBody.Contains("la.state == SpanState.Up") &&
              Regex.IsMatch(unlinkBody, @"if \(!remove && next != null\)\s*\{\s*if \(la\.state == next\.Value\) return false;"),
              "wire jobs binding: unlinking a span that already waits for a colonist leaves it linked, never takes it down at once");
            C(anchor.Contains("AerialMath.SpanCarriesPower(l.state)"), "wire jobs binding: LivePartners uses AerialMath.SpanCarriesPower (Planned never conducts)");
            C(anchor.Contains("SpanState.Planned") && anchor.Contains("SpanState.Unlinking") && anchor.Contains("CancelWireOrder") && anchor.Contains("CompletePlannedLink"),
              "wire jobs binding: CompAerialAnchor implements Planned, Unlinking, CompletePlannedLink and CancelWireOrder");
            C(comp.Contains("SpanState.Planned"), "wire jobs binding: RM_MapComponent_Aerial draws Planned spans faintly");
            C(File.Exists(jobPath) && File.ReadAllText(jobPath).Contains("JobDriver_WireOrder") && File.ReadAllText(jobPath).Contains("WorkGiver_WireOrder"),
              "wire jobs binding: WireOrderJob.cs defines WorkGiver_WireOrder and JobDriver_WireOrder");
        }

        // ------------------------------------------------------------------ 0.4.0: conductive liquid (T_CONDUCTIVE_LIQUID_OFFLINE)
        /// <summary>T_CONDUCTIVE_LIQUID_OFFLINE (bars live_wire_electrifies_liquid, electrified_liquid_shown_and_cut,
        /// liquid_conducts_by_its_nature): sweeps the conductivity contract (RM_ConductivityExtension defaults, four
        /// classes, malformed diagnostic), reach flood fill over fake terrain grids (all four classes, disconnected
        /// pools, burnable non-extinguishing terrain, mixed pools, all four source kinds, power cut, switch off,
        /// inspect readout) and production source + vanilla sea patch bindings.</summary>
        private static void ConductiveLiquid()
        {
            // 1. contract defaults & parsing
            int contractCases = 0, contractWrong = 0;
            foreach (bool isWater in new[] { false, true })
                foreach (bool extFire in new[] { false, true })
                {
                    contractCases++;
                    LiquidConductivity want = (isWater && extFire) ? LiquidConductivity.Water : LiquidConductivity.None;
                    if (RimMandrake.GimmeSomeSlack.Aerial.ConductiveLiquid.DefaultFor(isWater, extFire) != want) contractWrong++;
                    if (RimMandrake.GimmeSomeSlack.Aerial.ConductiveLiquid.Resolve(null, false, isWater, extFire) != want) contractWrong++;
                }
            foreach (var (raw, want) in new[] {
                ("None", LiquidConductivity.None), ("Weak", LiquidConductivity.Weak),
                ("Water", LiquidConductivity.Water), ("Strong", LiquidConductivity.Strong) })
            {
                contractCases++;
                if (RimMandrake.GimmeSomeSlack.Aerial.ConductiveLiquid.Resolve(raw, true, false, false) != want) contractWrong++;
            }
            int malformedLogged = 0;
            foreach (string bad in new[] { "Bogus", "", "3", "water", null })
            {
                contractCases++;
                int before = malformedLogged;
                LiquidConductivity fallback = RimMandrake.GimmeSomeSlack.Aerial.ConductiveLiquid.Resolve(bad, true, true, true, _ => malformedLogged++);
                if (malformedLogged != before + 1 || fallback != LiquidConductivity.Water) contractWrong++;
            }
            C(contractWrong == 0 && malformedLogged == 5,
              $"conductive liquid contract: {contractCases} cases read, {contractWrong} wrong (limit 0), {malformedLogged}/5 malformed logged & skipped");
            // burnable non-extinguishing water-tagged terrain (oil/tar) defaults None
            C(RimMandrake.GimmeSomeSlack.Aerial.ConductiveLiquid.DefaultFor(isWater: true, extinguishesFire: false) == LiquidConductivity.None,
              "conductive liquid: burnable non-extinguishing liquid defaults None");

            // 2. reach ordering: Strong > Water > Weak > None == 0
            int rNone = RimMandrake.GimmeSomeSlack.Aerial.ConductiveLiquid.ReachOf(LiquidConductivity.None);
            int rWeak = RimMandrake.GimmeSomeSlack.Aerial.ConductiveLiquid.ReachOf(LiquidConductivity.Weak);
            int rWater = RimMandrake.GimmeSomeSlack.Aerial.ConductiveLiquid.ReachOf(LiquidConductivity.Water);
            int rStrong = RimMandrake.GimmeSomeSlack.Aerial.ConductiveLiquid.ReachOf(LiquidConductivity.Strong);
            C(rNone == 0 && rWeak > rNone && rWater > rWeak && rStrong > rWater,
              $"conductive liquid reach ordering: Strong({rStrong}) > Water({rWater}) > Weak({rWeak}) > None({rNone})");

            // 3. single-class flood fills over 25x25 grids (source at 12,12)
            var reachChecks = new[] {
                (LiquidConductivity.None, rNone),
                (LiquidConductivity.Weak, rWeak),
                (LiquidConductivity.Water, rWater),
                (LiquidConductivity.Strong, rStrong),
            };
            int fillWrong = 0, fillCellsRead = 0;
            foreach (var (cls, reach) in reachChecks)
            {
                var live = RimMandrake.GimmeSomeSlack.Aerial.ConductiveLiquid.FloodFill(
                    25, 25, (x, z) => cls,
                    new[] { new LiquidSource(12, 12, LiquidSourceKind.FallenWire, true) },
                    shockOn: true, electrifiedLiquidEnabled: true);
                if (cls == LiquidConductivity.None)
                {
                    fillCellsRead++;
                    if (live.Count != 0) fillWrong++;
                }
                else
                {
                    int maxDist = 0;
                    foreach (var kv in live)
                    {
                        fillCellsRead++;
                        int d = Math.Abs(kv.Key.x - 12) + Math.Abs(kv.Key.z - 12);
                        if (d > maxDist) maxDist = d;
                        if (d > reach) fillWrong++;
                    }
                    if (maxDist != reach) fillWrong++;
                    if (!live.ContainsKey((12 + reach, 12)) || live.ContainsKey((12 + reach + 1, 12))) fillWrong++;
                }
            }
            C(fillWrong == 0, $"conductive liquid class fills: {fillCellsRead} live cells read across 4 classes, {fillWrong} wrong (limit 0)");

            // 4. dry barrier splits disconnected pools (never crosses dry cells)
            var split = RimMandrake.GimmeSomeSlack.Aerial.ConductiveLiquid.FloodFill(
                20, 10, (x, z) => x == 8 ? LiquidConductivity.None : LiquidConductivity.Strong,
                new[] { new LiquidSource(6, 5, LiquidSourceKind.FallenWire, true) },
                shockOn: true, electrifiedLiquidEnabled: true);
            bool crossedDry = split.Keys.Any(k => k.x >= 8);
            C(!crossedDry && split.ContainsKey((7, 5)) && !split.ContainsKey((9, 5)),
              $"conductive liquid dry barrier: crossedDry={crossedDry} (limit false), pool A live={split.ContainsKey((7, 5))}, pool B safe={!split.ContainsKey((9, 5))}");

            // 5. mixed pool: fresh water strip vs salt water strip
            var mixed = RimMandrake.GimmeSomeSlack.Aerial.ConductiveLiquid.FloodFill(
                30, 5, (x, z) => z == 1 ? LiquidConductivity.Water : z == 3 ? LiquidConductivity.Strong : LiquidConductivity.None,
                new[] {
                    new LiquidSource(2, 1, LiquidSourceKind.FallenWire, true),
                    new LiquidSource(2, 3, LiquidSourceKind.FallenWire, true),
                },
                shockOn: true, electrifiedLiquidEnabled: true);
            int freshMax = mixed.Keys.Where(k => k.z == 1).Max(k => k.x - 2);
            int saltMax = mixed.Keys.Where(k => k.z == 3).Max(k => k.x - 2);
            C(saltMax > freshMax && freshMax == rWater && saltMax == rStrong,
              $"conductive liquid salt vs fresh reach: salt={saltMax} > fresh={freshMax}");

            // 6. every source kind (FallenWire, FloorEnd, DroppedCord, ShockFloor) electrifies connected liquid
            int kindOk = 0;
            foreach (LiquidSourceKind kind in Enum.GetValues(typeof(LiquidSourceKind)))
            {
                var r = RimMandrake.GimmeSomeSlack.Aerial.ConductiveLiquid.FloodFill(
                    15, 15, (x, z) => LiquidConductivity.Water,
                    new[] { new LiquidSource(7, 7, kind, true) },
                    shockOn: true, electrifiedLiquidEnabled: true);
                if (r.TryGetValue((10, 7), out ElectrifiedCell ec) && ec.SourceX == 7 && ec.SourceZ == 7 && ec.SourceKind == kind) kindOk++;
            }
            C(kindOk == 4, $"conductive liquid all 4 source kinds electrify at distance: {kindOk}/4");

            // 7. cutting power or flipping switch clears live cells & crackle set immediately; inspect names source wire
            var cut = RimMandrake.GimmeSomeSlack.Aerial.ConductiveLiquid.FloodFill(
                15, 15, (x, z) => LiquidConductivity.Strong,
                new[] { new LiquidSource(7, 7, LiquidSourceKind.FallenWire, false) },
                shockOn: true, electrifiedLiquidEnabled: true);
            var swOff = RimMandrake.GimmeSomeSlack.Aerial.ConductiveLiquid.FloodFill(
                15, 15, (x, z) => LiquidConductivity.Strong,
                new[] { new LiquidSource(7, 7, LiquidSourceKind.FallenWire, true) },
                shockOn: true, electrifiedLiquidEnabled: false);
            var masterOff = RimMandrake.GimmeSomeSlack.Aerial.ConductiveLiquid.FloodFill(
                15, 15, (x, z) => LiquidConductivity.Strong,
                new[] { new LiquidSource(7, 7, LiquidSourceKind.FallenWire, true) },
                shockOn: false, electrifiedLiquidEnabled: true);
            string readout = RimMandrake.GimmeSomeSlack.Aerial.ConductiveLiquid.InspectReadout(7, 7, LiquidSourceKind.FallenWire);
            C(cut.Count == 0 && swOff.Count == 0 && masterOff.Count == 0,
              $"conductive liquid power cut / switch off clears at once: cut={cut.Count}, liquidOff={swOff.Count}, shockOff={masterOff.Count} (limit 0)");
            C(readout.Contains("Electrified:") && readout.Contains("(7, 7)"),
              $"conductive liquid inspect readout names source wire: '{readout}'");

            // 8. production bindings + vanilla sea Strong XML patch
            string dir = SwitchFlipChecks.AerialSourceDir();
            if (dir == null) return;
            string modRoot = Path.GetDirectoryName(Path.GetDirectoryName(dir));
            string seaPatch = Path.Combine(modRoot, "Patches", "RM_VanillaSeaConductivity.xml");
            string extFile = Path.Combine(Path.GetDirectoryName(dir), "ConductivityExtension.cs");
            string shockSrc = File.ReadAllText(Path.Combine(dir, "RM_FallenWireShock.cs"));
            string compSrc = File.ReadAllText(Path.Combine(dir, "RM_MapComponent_Aerial.cs"));
            string pathSrc = File.ReadAllText(Path.Combine(dir, "RM_LiveWirePathCost.cs"));
            C(File.Exists(seaPatch) && File.ReadAllText(seaPatch).Contains("WaterOceanShallow") && File.ReadAllText(seaPatch).Contains("WaterOceanDeep") &&
              File.ReadAllText(seaPatch).Contains("RM_ConductivityExtension") && File.ReadAllText(seaPatch).Contains("<conductivity>Strong</conductivity>"),
              "conductive liquid binding: Patches/RM_VanillaSeaConductivity.xml declares WaterOceanShallow and WaterOceanDeep Strong");
            C(File.Exists(extFile) && File.ReadAllText(extFile).Contains("class RM_ConductivityExtension") &&
              File.ReadAllText(extFile).Contains("IsWater") && File.ReadAllText(extFile).Contains("extinguishesFire"),
              "conductive liquid binding: ConductivityExtension.cs defines RM_ConductivityExtension reading IsWater and extinguishesFire");
            C(shockSrc.Contains("ConductiveLiquid.FloodFill") && shockSrc.Contains("ShockRule.LiquidElectrifies") &&
              compSrc.Contains("liquidCells") && compSrc.Contains("LiquidCrackle") && pathSrc.Contains("liquidCells"),
              "conductive liquid binding: RM_FallenWireShock, RM_MapComponent_Aerial and RM_LiveWirePathCost wire flood fill, crackle and path cost");
        }

        // ------------------------------------------------------------------ 0.4.0: safely retract broken wires (T_RETRACT_JOB_OFFLINE)
        /// <summary>T_RETRACT_JOB_OFFLINE (bar retract_broken_wires_job): sweeps retract eligibility across all four
        /// far-pole partner states (in range, out of range, destroyed/orphan, flown to another map), verifies Up/Planned/
        /// Unlinking spans stay untouched, verifies scoped shock exemption (only the colonist retracting THIS pole from
        /// THIS pole's wires), work ticks, gravship turned landing offset rotation, and production bindings.</summary>
        private static void RetractJob()
        {
            // 1. four partner states: standing in range, standing out of range, destroyed (orphan), flown away (another map)
            var cases = new[] {
                ("standing in range", new[] { new CordInfo { Partner = 2, TowardX = 15, TowardZ = 10 } }, new[] { (2, SpanState.Cut), (3, SpanState.Up) }, 1, 1),
                ("standing out of range", new[] { new CordInfo { Partner = 4, TowardX = 70, TowardZ = 10 } }, new[] { (4, SpanState.Cut), (3, SpanState.Up) }, 1, 1),
                ("partner destroyed (orphan)", new[] { new CordInfo { Partner = -1, TowardX = 20, TowardZ = 10 }, new CordInfo { Partner = -1, TowardX = 5, TowardZ = 12 } }, new[] { (3, SpanState.Up), (5, SpanState.Planned) }, 2, 0),
                ("partner flown to another map", new[] { new CordInfo { Partner = 9, TowardX = 25, TowardZ = 25 } }, new[] { (9, SpanState.Cut), (6, SpanState.Unlinking) }, 1, 1),
            };
            int retractWrong = 0;
            foreach (var (label, cords, links, wantCords, wantCuts) in cases)
            {
                bool show = AerialMath.ShowRetractBrokenWires(cords, links);
                AerialMath.RetractPlan plan = AerialMath.PlanRetract(cords, links);
                bool keptHealthy = links.Where(l => l.Item2 != SpanState.Cut).All(l => !plan.CutPartnerIds.Contains(l.Item1));
                if (!show || !plan.Any || plan.CordIndices.Count != wantCords || plan.CutPartnerIds.Count != wantCuts || !keptHealthy)
                {
                    retractWrong++;
                    C(false, $"retract {label}: show={show} cords={plan.CordIndices.Count}/{wantCords} cuts={plan.CutPartnerIds.Count}/{wantCuts} keptHealthy={keptHealthy}");
                }
            }
            C(retractWrong == 0, $"retract partner matrix: {cases.Length} partner regimes read, {retractWrong} wrong (limit 0)");

            // clean pole with only Up/Planned/Unlinking shows no retract gizmo and plans nothing
            var cleanLinks = new[] { (2, SpanState.Up), (3, SpanState.Planned), (4, SpanState.Unlinking) };
            C(!AerialMath.ShowRetractBrokenWires(Array.Empty<CordInfo>(), cleanLinks) && !AerialMath.PlanRetract(Array.Empty<CordInfo>(), cleanLinks).Any,
              "retract clean pole: no broken wires -> gizmo hidden and empty retract plan");

            // 2. scoped shock exemption matrix: isRetractingJob x targetAnchor x wireOwner
            int exCases = 0, exWrong = 0;
            foreach (bool isRetract in new[] { false, true })
                foreach (int targetId in new[] { 0, 10, 20 })
                    foreach (int wireOwner in new[] { 10, 20, 30 })
                    {
                        exCases++;
                        bool want = isRetract && targetId > 0 && targetId == wireOwner;
                        if (AerialMath.RetractExempt(isRetract, targetId, wireOwner) != want) exWrong++;
                    }
            C(exWrong == 0 && exCases == 18, $"retract shock exemption matrix: {exCases} cases read, {exWrong} wrong (limit 0); other poles still shock");

            // 3. work duration scales with wire count and construction speed
            int wtCases = 0, wtWrong = 0;
            foreach (int n in new[] { 1, 2, 4, 6 })
            {
                int slow = AerialMath.RetractWorkTicks(n, 0.5);
                int norm = AerialMath.RetractWorkTicks(n, 1.0);
                int fast = AerialMath.RetractWorkTicks(n, 2.0);
                wtCases += 3;
                if (!(slow >= norm && norm >= fast && fast >= 30)) wtWrong++;
            }
            C(wtWrong == 0 && AerialMath.RetractWorkTicks(4, 1.0) > AerialMath.RetractWorkTicks(1, 1.0),
              $"retract work ticks: {wtCases} cases read, {wtWrong} wrong (limit 0); 1w={AerialMath.RetractWorkTicks(1, 1)}t, 4w={AerialMath.RetractWorkTicks(4, 1)}t");

            // 4. polish: gravship turned landing offset rotation (4-fold symmetry)
            var r0 = AerialMath.RotateOffset(3, 1, 0);
            var r1 = AerialMath.RotateOffset(3, 1, 1);
            var r2 = AerialMath.RotateOffset(3, 1, 2);
            var r3 = AerialMath.RotateOffset(3, 1, 3);
            var r4 = AerialMath.RotateOffset(3, 1, 4);
            C(r0 == (3, 1) && r1 == (1, -3) && r2 == (-3, -1) && r3 == (-1, 3) && r4 == (3, 1),
              $"gravship turned stump rotation: 0->{r0} 1->{r1} 2->{r2} 3->{r3} 4->{r4}");

            // 5. production source & def bindings
            string dir = SwitchFlipChecks.AerialSourceDir();
            if (dir == null) return;
            string modRoot = Path.GetDirectoryName(Path.GetDirectoryName(dir));
            string retractPath = Path.Combine(dir, "RetractJob.cs");
            string jobsXml = File.ReadAllText(Path.Combine(modRoot, "Defs", "Aerial", "RM_AerialWireJobs.xml"));
            string anchor = File.ReadAllText(Path.Combine(dir, "CompAerialAnchor.cs"));
            string shock = File.ReadAllText(Path.Combine(dir, "RM_FallenWireShock.cs"));
            string alert = File.ReadAllText(Path.Combine(dir, "Alert_WireDown.cs"));
            C(File.Exists(retractPath) && File.ReadAllText(retractPath).Contains("WorkGiver_RetractWires") &&
              File.ReadAllText(retractPath).Contains("JobDriver_RetractWires") && File.ReadAllText(retractPath).Contains("AerialMath.PlanRetract"),
              "retract binding: RetractJob.cs defines WorkGiver_RetractWires, JobDriver_RetractWires and calls AerialMath.PlanRetract");
            C(jobsXml.Contains("<defName>RM_RetractWires</defName>") && jobsXml.Contains("JobDriver_RetractWires") && jobsXml.Contains("WorkGiver_RetractWires"),
              "retract binding: Defs/Aerial/RM_AerialWireJobs.xml defines RM_RetractWires DesignationDef, JobDef and WorkGiverDef");
            C(anchor.Contains("Safely retract wires") && anchor.Contains("Retracting.OrderRetract") && shock.Contains("OnOwnRetract") &&
              shock.Contains("AerialMath.RetractExempt") && alert.Contains("Safely retract wires"),
              "retract binding: CompAerialAnchor gizmo, RM_FallenWireShock exemption and Alert_WireDown explanation wired");
        }

        // ------------------------------------------------------------------ 0.4.0: shock floor (T_SHOCK_FLOOR_OFFLINE)
        /// <summary>T_SHOCK_FLOOR_OFFLINE (bars shock_floor_laid_like_floor, shock_floor_zaps_crossers): sweeps shock
        /// floor liveness, sparking, zap eligibility, battery power drain to depletion, builder exemption, four looks,
        /// run membership, XML def (Electricity, CompPowerTransmitter, 4 ThingStyleDefs), and production bindings.</summary>
        private static void ShockFloor()
        {
            // 1. 64-case matrix: shockOn x shockFloorsEnabled x gridPowered x dead x alreadyOut x builderExempt
            int cases = 0, wrong = 0;
            foreach (bool shockOn in new[] { false, true })
                foreach (bool sfOn in new[] { false, true })
                    foreach (bool powered in new[] { false, true })
                        foreach (bool dead in new[] { false, true })
                            foreach (bool alreadyOut in new[] { false, true })
                                foreach (bool builder in new[] { false, true })
                                {
                                    cases++;
                                    bool liveWant = shockOn && sfOn && powered;
                                    bool zapWant = liveWant && !dead && !alreadyOut && !builder;
                                    if (ShockFloorRule.IsLive(shockOn, sfOn, powered) != liveWant) wrong++;
                                    if (ShockFloorRule.SparksNow(shockOn, sfOn, powered) != liveWant) wrong++;
                                    if (ShockFloorRule.CanZap(shockOn, sfOn, powered, dead, alreadyOut, builder) != zapWant) wrong++;
                                }
            C(wrong == 0 && cases == 64, $"shock floor liveness/zap matrix: {cases} cases read, {wrong} wrong (limit 0)");

            // 2. battery drain per zap until grid goes dead
            double bat = 100.0;
            bool z1 = ShockFloorRule.DrainOnZap(ref bat, 0.0, 40.0);
            bool z2 = ShockFloorRule.DrainOnZap(ref bat, 0.0, 40.0);
            bool z3 = ShockFloorRule.DrainOnZap(ref bat, 0.0, 40.0);
            bool liveAfterDrain = ShockFloorRule.GridHasPower(bat, 0.0, false);
            bool z4 = ShockFloorRule.DrainOnZap(ref bat, 0.0, 40.0);
            double emptyBat = 0.0;
            double residual = 0.005;
            bool residualLive = ShockFloorRule.GridHasPower(residual, 0, false);
            bool residualZap = ShockFloorRule.DrainOnZap(ref residual, 0);
            C(residualLive && residualZap && residual == 0 && !ShockFloorRule.GridHasPower(residual, 0, false),
              "shock floor: sub-0.01 Wd powers a final zap and drains to zero");

            bool genPowered = ShockFloorRule.DrainOnZap(ref emptyBat, 200.0, 40.0);
            C(z1 && z2 && z3 && Math.Abs(bat) < 1e-6 && !liveAfterDrain && !z4 && genPowered,
              $"shock floor battery drain: 100 Wd -> 3 zaps drained to {bat:0.##} Wd, liveAfterDrain={liveAfterDrain}, 4thZap={z4}, genSurplus={genPowered}");

            // 3. builder/repairer exemption scoped strictly to THIS cell
            C(ShockFloorRule.BuilderExempt(10, 10, 10, 10, true) &&
              !ShockFloorRule.BuilderExempt(10, 10, 11, 10, true) &&
              !ShockFloorRule.BuilderExempt(10, 10, 10, 10, false),
              "shock floor builder exemption: exempt on own cell build/repair only, never adjacent cell or non-build job");

            // 4. all four looks + run membership
            var texPaths = new HashSet<string>();
            int lookWrong = 0;
            foreach (string look in AerialStyles.Looks)
            {
                string sd = ShockFloorRule.StyleDefName(look);
                string tp = ShockFloorRule.LookTexturePath(look);
                texPaths.Add(tp);
                if (!ConduitStyles.TryParseStyleDefName(sd, out string d, out string l, out _) || d != ShockFloorRule.DefName || l != look)
                    lookWrong++;
            }
            C(lookWrong == 0 && texPaths.Count == 4 && ConduitStyles.IsRunMemberDef(ShockFloorRule.DefName, true),
              $"shock floor four looks: 4 looks read, {lookWrong} wrong (limit 0), {texPaths.Count} distinct textures, run member=true");

            // 5. XML def & production source bindings
            string dir = SwitchFlipChecks.AerialSourceDir();
            if (dir == null) return;
            string modRoot = Path.GetDirectoryName(Path.GetDirectoryName(dir));
            string sfXmlPath = Path.Combine(modRoot, "Defs", "Aerial", "RM_ShockFloor.xml");
            string sfXml = File.Exists(sfXmlPath) ? File.ReadAllText(sfXmlPath) : "";
            string shock = File.ReadAllText(Path.Combine(dir, "RM_FallenWireShock.cs"));
            string comp = File.ReadAllText(Path.Combine(dir, "RM_MapComponent_Aerial.cs"));
            string pw = File.ReadAllText(Path.Combine(dir, "PlaceWorkers_Aerial.cs"));
            string pathCost = File.ReadAllText(Path.Combine(dir, "RM_LiveWirePathCost.cs"));
            C(sfXml.Contains("<defName>RM_ShockFloor</defName>") && sfXml.Contains("<li>Electricity</li>") &&
              sfXml.Contains("<transmitsPower>true</transmitsPower>") && sfXml.Contains("CompProperties_Styleable") &&
              sfXml.Contains("RM_ShockFloor_Scrapper") && sfXml.Contains("RM_ShockFloor_Industrial") &&
              sfXml.Contains("RM_ShockFloor_Modern") && sfXml.Contains("RM_ShockFloor_Futuristic"),
              "shock floor binding: Defs/Aerial/RM_ShockFloor.xml defines RM_ShockFloor (Electricity, transmitsPower, Styleable, 4 looks)");
            C(shock.Contains("RebuildShockFloorContacts") && shock.Contains("CheckShockFloorPawns") && shock.Contains("DrainShockFloorNet") &&
              comp.Contains("ShockFloorSparks") && comp.Contains("LiquidSourceKind.ShockFloor") &&
              pw.Contains("PlaceWorker_ShockFloor") && pathCost.Contains("shockFloors"),
              "shock floor binding: RM_FallenWireShock, RM_MapComponent_Aerial, PlaceWorker_ShockFloor and RM_LiveWirePathCost wired");
        }

        // ------------------------------------------------------------------ 0.4.0: body-aware zap rule & messages (T_ZAP_RULE_OFFLINE)
        /// <summary>T_ZAP_RULE_OFFLINE (bars zap_reads_the_body, zap_tells_the_player): sweeps ZapRule.Evaluate over all
        /// body classes, animal sizes (person-sized vs very large), weak/healthy hearts, dead/already-out, and factions/
        /// maps (proving faction and map never change the outcome), plus ZapRule.FormatMessage for every outcome.</summary>
        private static void ZapRule()
        {
            // 1. ClassifyBody truth table
            C(RimMandrake.GimmeSomeSlack.Aerial.ZapRule.ClassifyBody(true, true, false) == ZapBodyKind.Humanoid &&
              RimMandrake.GimmeSomeSlack.Aerial.ZapRule.ClassifyBody(true, false, false) == ZapBodyKind.Animal &&
              RimMandrake.GimmeSomeSlack.Aerial.ZapRule.ClassifyBody(false, false, true) == ZapBodyKind.Mechanical &&
              RimMandrake.GimmeSomeSlack.Aerial.ZapRule.ClassifyBody(false, true, false) == ZapBodyKind.Mechanical,
              "zap classify: flesh human->Humanoid, flesh animal->Animal, mechanoid or non-flesh droid->Mechanical");

            // 2. full body x size x heart x dead x alreadyOut x faction x map sweep
            var specs = new[] {
                (ZapBodyKind.Humanoid, 1.0, false, ZapOutcome.KnockbackAndKnockout),
                (ZapBodyKind.Humanoid, 1.0, true,  ZapOutcome.HeartAttackDeath),
                (ZapBodyKind.Animal,   0.85, false, ZapOutcome.KnockbackAndKnockout),
                (ZapBodyKind.Animal,   2.15, false, ZapOutcome.KnockbackAndKnockout),
                (ZapBodyKind.Animal,   2.50, false, ZapOutcome.StaggerAndBurn),
                (ZapBodyKind.Animal,   4.00, false, ZapOutcome.StaggerAndBurn),
                (ZapBodyKind.Animal,   4.00, true,  ZapOutcome.HeartAttackDeath),
                (ZapBodyKind.Mechanical, 1.0, false, ZapOutcome.EmpStun),
                (ZapBodyKind.Mechanical, 4.0, true,  ZapOutcome.EmpStun),
            };
            int cases = 0, wrong = 0;
            string[] factions = { "Player", "Hostile", "Neutral", "Wild" };
            int[] maps = { 0, 1 };
            foreach (var (body, size, weak, want) in specs)
                foreach (bool dead in new[] { false, true })
                    foreach (bool alreadyOut in new[] { false, true })
                    {
                        ZapOutcome baseline = RimMandrake.GimmeSomeSlack.Aerial.ZapRule.Evaluate(body, size, weak, dead, alreadyOut).Outcome;
                        foreach (string _fac in factions)
                            foreach (int _map in maps)
                            {
                                cases++;
                                ZapDecision d = RimMandrake.GimmeSomeSlack.Aerial.ZapRule.Evaluate(body, size, weak, dead, alreadyOut);
                                ZapOutcome expected = (dead || alreadyOut) ? ZapOutcome.None : want;
                                if (d.Outcome != expected || d.Outcome != baseline) wrong++;
                                if (expected == ZapOutcome.KnockbackAndKnockout && !(d.Knockback && d.Knockout && d.BurnDamage > 0 && d.ThrowsSparks && d.PlaysCrack)) wrong++;
                                if (expected == ZapOutcome.StaggerAndBurn && !(d.StunTicks > 0 && d.BurnDamage > 0 && !d.Knockout && d.ThrowsSparks && d.PlaysCrack)) wrong++;
                                if (expected == ZapOutcome.EmpStun && !(d.StunTicks > 0 && d.EmpSparks && !d.Knockout && !d.FatalHeartAttack && d.ThrowsSparks && d.PlaysCrack)) wrong++;
                                if (expected == ZapOutcome.HeartAttackDeath && !(d.FatalHeartAttack && d.ThrowsSparks && d.PlaysCrack)) wrong++;
                            }
                    }
            C(wrong == 0 && cases == 288, $"zap body/faction/map sweep: {cases} cases read, {wrong} wrong (limit 0); faction & map invariant");

            // 3. player notification & message formatter across every active outcome
            var outcomes = new[] { ZapOutcome.KnockbackAndKnockout, ZapOutcome.StaggerAndBurn, ZapOutcome.EmpStun, ZapOutcome.HeartAttackDeath };
            int msgWrong = 0;
            foreach (ZapOutcome o in outcomes)
            {
                string m = RimMandrake.GimmeSomeSlack.Aerial.ZapRule.FormatMessage("Bess", "a shock floor", o, "her");
                if (!m.Contains("Bess") || !m.Contains("a shock floor") || m.Length < 20) msgWrong++;
                if (!RimMandrake.GimmeSomeSlack.Aerial.ZapRule.ShouldNotifyPlayer(true, o)) msgWrong++;
                if (RimMandrake.GimmeSomeSlack.Aerial.ZapRule.ShouldNotifyPlayer(false, o)) msgWrong++;
            }
            if (RimMandrake.GimmeSomeSlack.Aerial.ZapRule.ShouldNotifyPlayer(true, ZapOutcome.None)) msgWrong++;
            C(msgWrong == 0, $"zap player messages: {outcomes.Length} outcomes read, {msgWrong} wrong (limit 0); names victim, source and outcome");

            // 4. production bindings
            string dir = SwitchFlipChecks.AerialSourceDir();
            if (dir == null) return;
            string shock = File.ReadAllText(Path.Combine(dir, "RM_FallenWireShock.cs"));
            C(shock.Contains("ZapRule.ClassifyBody") && shock.Contains("ZapRule.Evaluate") &&
              shock.Contains("ZapRule.FormatMessage") && shock.Contains("DamageDefOf.EMP") && shock.Contains("DamageDefOf.Burn"),
              "zap binding: RM_FallenWireShock uses ZapRule.ClassifyBody, ZapRule.Evaluate, ZapRule.FormatMessage, EMP and Burn");
        }

        // ------------------------------------------------------------------ 0.4.0: Ignition wind sway (T_IGNITION_WIND_SWAY_OFFLINE)
        /// <summary>T_IGNITION_WIND_SWAY_OFFLINE (bar wires_lean_with_ignition_wind): sweeps Ignition directional wind
        /// vectors over span orientations, 24 bearings, 180-degree reversals, calm (zero vector and isCalm flag),
        /// along-span wind, and native fallback when Ignition is absent.</summary>
        private static double MeanLat(SpanMotion m, double dx, double dz, double vx, double vz)
        {
            double sum = 0; const int n = 600;
            for (int k = 0; k < n; k++)
            {
                m.Pose(WireSwayLook.Gust, 1.25 + k * 0.1, Math.Sqrt(vx * vx + vz * vz), AerialMath.CrossSpanWind(dx, dz, vx, vz), 1.0);
                for (int si = 0; si < m.Strands; si++) { m.At(si, 0.5, out double lat, out _); sum += lat / m.Strands; }   // the span, not one wire: neighbours push each other aside
            }
            return sum / n;
        }

        private static void IgnitionWindSway()
        {
            // A pure +Z wind vanishes if the bridge reads Vx for both axes.
            var map = new Verse.Map { Component = new RimMandrake.Ignition.RM_IgnitionMapComponent() };
            bool read = IgnitionBridge.TryGetWindAt(map, new Verse.IntVec3(10, 0, 10),
                out double worldX, out double worldZ, out bool calm);
            C(read && worldX == 0 && worldZ == 4 && !calm,
              $"Ignition bridge: Vx=0 Vy=4 gives world X=0 Z=4 (read={read}, X={worldX}, Z={worldZ}, calm={calm})");

            var spanDirs = new[] { (1.0, 0.0), (0.0, 1.0), (0.70710678, 0.70710678), (0.70710678, -0.70710678) };
            int cases = 0, wrong = 0;
            double worstRevErr = 0.0;
            foreach (var (dx, dz) in spanDirs)
            {
                SpanMotion m = MotionOf(10, dx, dz, seed: 42);
                double LeanOf(double x, double z) { m.Pose(WireSwayLook.Gust, 1.25, Math.Sqrt(x * x + z * z), AerialMath.CrossSpanWind(dx, dz, x, z), 1.0); return m.Lean; }
                for (int deg = 0; deg < 360; deg += 15)
                {
                    double rad = deg * Math.PI / 180.0;
                    double vx = 1.5 * Math.Cos(rad), vz = 1.5 * Math.Sin(rad);
                    double cross = AerialMath.CrossSpanWind(dx, dz, vx, vz);
                    double crossRev = AerialMath.CrossSpanWind(dx, dz, -vx, -vz);
                    cases++;
                    if (Math.Abs(cross + crossRev) > 1e-9) wrong++;

                    double lean1 = LeanOf(vx, vz), lean2 = LeanOf(-vx, -vz);
                    double revErr = Math.Abs(lean1 + lean2);
                    if (revErr > worstRevErr) worstRevErr = revErr;
                    if (revErr > 1e-9) wrong++;

                    // the lean: the span's mean side offset at mid-span over one swing (the swing itself may pass
                    // straight down, as the native Gust he picked does)
                    double lat1 = MeanLat(m, dx, dz, vx, vz), lat2 = MeanLat(m, dx, dz, -vx, -vz);
                    if (Math.Abs(cross) > 0.05)
                    {
                        if (Math.Sign(lean1) != Math.Sign(cross)) wrong++;
                        if (Math.Sign(lat1) != Math.Sign(cross)) wrong++;
                        if (Math.Sign(lat2) != -Math.Sign(cross)) wrong++;
                    }
                    else
                    {
                        if (Math.Abs(lean1) > 1e-6) wrong++;
                    }
                }
                // calm hangs completely still: Ignition's calm flag, followed for the 400 ticks the live check waits, and no wind at all
                var wind = new AerialMath.SpanWind();
                AerialMath.FollowIgnitionWind(ref wind, 6, 2, false, 0);
                for (int k = 0; k < 400; k++) AerialMath.FollowIgnitionWind(ref wind, 6, 2, true, 1 / 60.0);
                bool zero = m.Pose(WireSwayLook.Gust, 2.0, 0, 0, 1.0);
                m.At(0, 0.5, out double latZero, out double riseZero);
                cases += 2;
                if (!wind.Calm || zero || m.Lean != 0 || latZero != 0 || riseZero != 0) wrong++;
            }
            // without Ignition the wind has no direction: the mesh takes vanilla's speed as wind straight across
            SpanMotion fb = MotionOf(10, 1, 0, seed: 42);
            bool moves = fb.Pose(WireSwayLook.Gust, 1.25, 1.5, 1.5, 1.0);
            C(wrong == 0 && moves && fb.Lean > 0,
              $"ignition wind sway sweep: {cases} cases read, {wrong} wrong (limit 0), worst 180-deg rev err={worstRevErr:E2}, fallback lean={fb.Lean:0.###}");

            // production source bindings
            string dir = SwitchFlipChecks.AerialSourceDir();
            if (dir == null) return;
            string bridge = File.ReadAllText(Path.Combine(dir, "IgnitionBridge.cs"));
            string comp = File.ReadAllText(Path.Combine(dir, "RM_MapComponent_Aerial.cs"));
            C(bridge.Contains("RM_IgnitionMapComponent") && bridge.Contains("\"WindAt\"") && bridge.Contains("\"IsCalm\"") &&
              comp.Contains("IgnitionBridge.TryGetWindAt") && comp.Contains("AerialMath.FollowIgnitionWind") && comp.Contains("AerialMath.CrossSpanWind"),
              "ignition wind binding: IgnitionBridge reflects RM_IgnitionMapComponent.WindAt and RM_MapComponent_Aerial sways each span from its own followed Ignition wind (FollowIgnitionWind, CrossSpanWind)");
        }

        // ------------------------------------------------------------------ 0.4.0: Ignition spark route (T_IGNITION_SPARK_ROUTE_OFFLINE)
        /// <summary>T_IGNITION_SPARK_ROUTE_OFFLINE (work_no_bar Ignition conversion, supports live_wire_lights_fuel):
        /// verifies live-wire ignition routes through Ignition's SubmitFireAttempt with cause "live wire" when Ignition
        /// is present, and falls back to the 0.3.0 vanilla/FlowWorks route when Ignition is absent.</summary>
        private static void IgnitionSparkRoute()
        {
            int cases = 0, wrong = 0;
            foreach (bool present in new[] { false, true })
                foreach (bool ignRet in new[] { false, true })
                    foreach (bool fbRet in new[] { false, true })
                    {
                        cases++;
                        int ignCalls = 0, fbCalls = 0;
                        string seenCause = null;
                        bool got = AerialMath.RouteLiveWireIgnition(
                            present,
                            cause => { ignCalls++; seenCause = cause; return ignRet; },
                            () => { fbCalls++; return fbRet; });
                        if (present)
                        {
                            if (ignCalls != 1 || fbCalls != 0 || seenCause != "live wire" || got != ignRet) wrong++;
                        }
                        else
                        {
                            if (ignCalls != 0 || fbCalls != 1 || got != fbRet) wrong++;
                        }
                    }
            C(wrong == 0 && cases == 8, $"ignition spark route matrix: {cases} cases read, {wrong} wrong (limit 0); cause='live wire'");

            string dir = SwitchFlipChecks.AerialSourceDir();
            if (dir == null) return;
            string bridge = File.ReadAllText(Path.Combine(dir, "IgnitionBridge.cs"));
            string shock = File.ReadAllText(Path.Combine(dir, "RM_FallenWireShock.cs"));
            C(bridge.Contains("\"SubmitFireAttempt\"") && shock.Contains("AerialMath.RouteLiveWireIgnition") &&
              shock.Contains("IgnitionBridge.TrySubmitFireAttempt") && shock.Contains("FallbackIgniteAt"),
              "ignition spark binding: IgnitionBridge reflects SubmitFireAttempt and RM_FallenWireShock.IgniteAt routes through RouteLiveWireIgnition");
        }
    }
}

// Offline fixtures for the public contract reflected by the shipped IgnitionBridge.
namespace RimMandrake.Ignition
{
    internal sealed class RM_IgnitionMapComponent : Verse.MapComponent
    {
        public struct WindSample
        {
            public double Vx, Vy;
            public bool IsCalm;
        }

        public WindSample WindAt(Verse.IntVec3 cell) => new WindSample { Vx = 0, Vy = 4, IsCalm = false };
    }
}

namespace Verse
{
    internal class MapComponent { }
    public class Thing { }

    internal static class GenTypes
    {
        public static Type GetTypeInAnyAssembly(string name) => typeof(GenTypes).Assembly.GetType(name);
    }

    internal static class Log
    {
        public static void Warning(string message) => throw new InvalidOperationException(message);
        public static void ErrorOnce(string message, int key) => throw new InvalidOperationException(message);
    }
}
