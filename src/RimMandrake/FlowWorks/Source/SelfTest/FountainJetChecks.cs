// fountain_liquid_reads_by_motion + fountain_runs_and_returns (FlowWorks 0.2.0), prefix FountainJet: the production
// RM_FountainJetMath (the jet as a pure function, ported from art_source/Fountain/jet.py).
// WHAT WAS SEEN (live look 2026-12-11, station "four fountain liquids"): water, chemfuel, slime and tar fountains drew
// alike, with no jet; the only jet code was one flat-coloured quad whose width alone changed by liquid.
//
// THE RANGE: 3 designs (A tiered bowl, B spout pillar, C cairn spring) x 4 liquids x supply 0, 0.3, 1 x one loop of
// 240 ticks sampled every 4 ticks, max head 0, 0.5 and 1.5 cells.
// THE TWO READINGS, per liquid (pooled over the loop and the three designs at full supply):
//   - works: water breaks into many small clear drops that ring where they land; chemfuel is thinner (narrower ribbon,
//     finer drops) and lighter (more translucent) than water; mucus breaks into clumps at least twice water's size, tied
//     by strands, and splats; tar never breaks (its curtains and arcs reach the basin as a rope) and is dark.
//   - fails (the judged code): every liquid one flat quad: no pieces, no strands, no rope; the readings of the four
//     liquids differ only in width.
// LEFT OUT: the picture on screen (the live scene restaged at sc_walk_stations decides it), wind, fire and ice.
using System;
using System.Collections.Generic;
using RimMandrake.FlowWorks.Machinery;

namespace RimMandrake.FlowWorks.SelfTest
{
    internal static class FountainJetChecks
    {
        private static void Assert(bool ok, string msg)
        {
            if (!ok) throw new Exception(msg);
        }

        private static readonly FountainDesign[] Designs = { FountainDesign.TieredBowl, FountainDesign.SpoutPillar, FountainDesign.CairnSpring };
        private static readonly FountainMotionKind[] Kinds =
            { FountainMotionKind.WaterArc, FountainMotionKind.ChemfuelFineSpray, FountainMotionKind.MucusClumpSplatter, FountainMotionKind.TarOozeSputter };

        private struct Pooled
        {
            public int Frames, Ribbons, Pieces, Strands, Rings, Flight;
            public double PieceR, FlightR, MaxW, Luma, Alpha;
        }

        private static Pooled Pool(FountainMotionKind kind, float supply, float maxHead, FountainDesign[] designs)
        {
            var p = new Pooled();
            var q = new List<RM_FountainJetMath.Quad>();
            double rSum = 0, fSum = 0;
            int framesWithQuads = 0;
            foreach (FountainDesign d in designs)
            {
                for (int tick = 0; tick < RM_FountainJetMath.PeriodTicks; tick += 4)
                {
                    RM_FountainJetMath.Frame(q, d, kind, supply, maxHead, tick);
                    var r = RM_FountainJetMath.Read(q);
                    p.Frames++;
                    p.Ribbons += r.Ribbons; p.Pieces += r.Pieces; p.Strands += r.Strands; p.Rings += r.Rings;
                    rSum += r.MeanPieceR * r.Pieces;
                    fSum += r.MeanFlightR * r.FlightPieces;
                    p.Flight += r.FlightPieces;
                    p.MaxW = Math.Max(p.MaxW, r.MaxRibbonW);
                    if (q.Count > 0) { framesWithQuads++; p.Luma += r.MeanLuma; p.Alpha += r.MeanAlpha; }
                }
            }
            p.PieceR = p.Pieces > 0 ? rSum / p.Pieces : 0;
            p.FlightR = p.Flight > 0 ? fSum / p.Flight : 0;
            p.Luma = framesWithQuads > 0 ? p.Luma / framesWithQuads : 0;
            p.Alpha = framesWithQuads > 0 ? p.Alpha / framesWithQuads : 0;
            return p;
        }

        /// <summary>The lowest point (canvas y, larger is lower) a non-jet stream's ribbon reaches, and where its liquid lands.</summary>
        private static (float ribbonFoot, float land) RopeReach(FountainMotionKind kind)
        {
            // design B's left arc: launched at (84,84), lands 142 px below its spout
            var q = new List<RM_FountainJetMath.Quad>();
            float foot = float.MinValue;
            for (int tick = 0; tick < RM_FountainJetMath.PeriodTicks; tick += 8)
            {
                RM_FountainJetMath.Frame(q, FountainDesign.SpoutPillar, kind, 1f, 1.5f, tick);
                foreach (var x in q)
                {
                    if (x.Kind != RM_FountainJetMath.QuadKind.Ribbon || x.Core) continue;
                    if (x.X0 < 84f && x.X1 < 84f && x.Y0 > 84f) foot = Math.Max(foot, Math.Max(x.Y0, x.Y1));
                }
            }
            return (foot, 84f + 142f);
        }

        public static void Run(Action<string, Action> Case)
        {
            Case("FountainJet_liquids_move_apart", () =>
            {
                var water = Pool(FountainMotionKind.WaterArc, 1f, 1.5f, Designs);
                var fuel = Pool(FountainMotionKind.ChemfuelFineSpray, 1f, 1.5f, Designs);
                var mucus = Pool(FountainMotionKind.MucusClumpSplatter, 1f, 1.5f, Designs);
                var tar = Pool(FountainMotionKind.TarOozeSputter, 1f, 1.5f, Designs);
                string Row(string n, Pooled p) => $"{n}: ribbons {p.Ribbons} pieces {p.Pieces} pieceR {p.PieceR:F2} in flight {p.Flight} flightR {p.FlightR:F2} strands {p.Strands} rings {p.Rings} maxW {p.MaxW:F1} luma {p.Luma:F2} alpha {p.Alpha:F2}";
                Console.WriteLine("        " + Row("water", water));
                Console.WriteLine("        " + Row("chemfuel", fuel));
                Console.WriteLine("        " + Row("mucus", mucus));
                Console.WriteLine("        " + Row("tar", tar));
                var (tarFoot, land) = RopeReach(FountainMotionKind.TarOozeSputter);
                var (waterFoot, _) = RopeReach(FountainMotionKind.WaterArc);
                Console.WriteLine($"        B left arc: lands at y {land:F0}; tar ribbon reaches y {tarFoot:F0}, water ribbon y {waterFoot:F0}");

                // water: a fountain as expected: a ribbon that breaks into many small clear drops, ringing where they land
                Assert(water.Ribbons > 0 && water.Pieces > 20 * water.Frames / 10, $"water: too few drops ({water.Pieces} in {water.Frames} frames)");
                Assert(water.FlightR > 0 && water.FlightR < 2.5, $"water drops must be small: mean half-size in flight {water.FlightR:F2} px");
                Assert(water.Rings > 0, "water: no ripple rings where it lands");
                Assert(water.Strands == 0, "water: strands are mucus's");
                Assert(water.Luma > 0.6, $"water must read clear and light: luma {water.Luma:F2}");
                // chemfuel: thinner and lighter than water
                Assert(fuel.MaxW < water.MaxW * 0.85, $"chemfuel must run thinner than water: ribbon {fuel.MaxW:F1} vs {water.MaxW:F1} px");
                Assert(fuel.FlightR < water.FlightR, $"chemfuel drops must be finer than water's: {fuel.FlightR:F2} vs {water.FlightR:F2}");
                Assert(fuel.Alpha < water.Alpha, $"chemfuel must read lighter (more translucent) than water: alpha {fuel.Alpha:F2} vs {water.Alpha:F2}");
                // mucus: clumps and splatters
                // clumps: the pieces in flight after the break (landing splats and flecks are a different reading)
                Assert(mucus.FlightR > 2.0 * water.FlightR, $"mucus must fall in clumps: piece half-size in flight {mucus.FlightR:F2} vs water {water.FlightR:F2}");
                Assert(mucus.Strands > 0, "mucus: no strands tying its clumps");
                Assert(mucus.Pieces > 0 && mucus.Pieces < water.Pieces, $"mucus: fewer, bigger pieces than water ({mucus.Pieces} vs {water.Pieces})");
                // tar: oozes in a rope that reaches the basin, with gobs and drops; dark
                Assert(tarFoot >= land - 12f, $"tar must ooze as an unbroken rope to the basin: its ribbon stops at y {tarFoot:F0}, lands at {land:F0}");
                Assert(waterFoot < land - 12f, $"water's arc must break before it lands (it reached y {waterFoot:F0} of {land:F0})");
                Assert(tar.Pieces > 0, "tar: no gobs or sputtered drops");
                Assert(tar.Strands == 0, "tar: strands are mucus's");
                Assert(tar.Luma < 0.25, $"tar must read dark: luma {tar.Luma:F2}");
            });

            Case("FountainJet_every_design_and_liquid_draws", () =>
            {
                var q = new List<RM_FountainJetMath.Quad>();
                foreach (FountainDesign d in Designs)
                foreach (FountainMotionKind k in Kinds)
                {
                    int ribbons = 0;
                    for (int tick = 0; tick < RM_FountainJetMath.PeriodTicks; tick += 30)
                    {
                        RM_FountainJetMath.Frame(q, d, k, 1f, 1.5f, tick);
                        ribbons += RM_FountainJetMath.Read(q).Ribbons;
                    }
                    Assert(ribbons > 0, $"{d}/{k}: nothing flows at full supply");
                    RM_FountainJetMath.Frame(q, d, k, 0f, 1.5f, 17);
                    Assert(q.Count == 0, $"{d}/{k}: an unfed fountain drew {q.Count} pieces (it makes no liquid)");
                }
            });

            Case("FountainJet_periodic_pure_function", () =>
            {
                var a = new List<RM_FountainJetMath.Quad>();
                var b = new List<RM_FountainJetMath.Quad>();
                foreach (FountainDesign d in Designs)
                foreach (FountainMotionKind k in Kinds)
                foreach (int tick in new[] { 0, 37, 119, 239 })
                {
                    RM_FountainJetMath.Frame(a, d, k, 0.8f, 1.5f, tick);
                    RM_FountainJetMath.Frame(b, d, k, 0.8f, 1.5f, tick + 3 * RM_FountainJetMath.PeriodTicks);
                    Assert(a.Count == b.Count, $"{d}/{k} tick {tick}: {a.Count} vs {b.Count} pieces a loop later");
                    for (int i = 0; i < a.Count; i++)
                    {
                        Assert(a[i].X0 == b[i].X0 && a[i].Y0 == b[i].Y0 && a[i].A == b[i].A, $"{d}/{k} tick {tick}: piece {i} moved a loop later");
                    }
                }
                // a moving picture: two ticks apart the frame differs
                RM_FountainJetMath.Frame(a, FountainDesign.TieredBowl, FountainMotionKind.WaterArc, 1f, 1.5f, 10);
                RM_FountainJetMath.Frame(b, FountainDesign.TieredBowl, FountainMotionKind.WaterArc, 1f, 1.5f, 12);
                bool differs = a.Count != b.Count;
                for (int i = 0; !differs && i < a.Count; i++) differs = a[i].X0 != b[i].X0 || a[i].Y0 != b[i].Y0;
                Assert(differs, "the water jet does not move between ticks 10 and 12");
            });

            Case("FountainJet_height_follows_supply_and_head", () =>
            {
                float Apex(float supply, float head)
                {
                    var q = new List<RM_FountainJetMath.Quad>();
                    float top = float.MaxValue;
                    for (int tick = 0; tick < RM_FountainJetMath.PeriodTicks; tick += 4)
                    {
                        RM_FountainJetMath.Frame(q, FountainDesign.SpoutPillar, FountainMotionKind.WaterArc, supply, head, tick);
                        foreach (var x in q)
                            if (x.Kind == RM_FountainJetMath.QuadKind.Ribbon && Math.Abs(x.X0 - 128f) < 6f) top = Math.Min(top, Math.Min(x.Y0, x.Y1));
                    }
                    return top;
                }
                float full = Apex(1f, 3f), low = Apex(0.3f, 3f), capped = Apex(1f, 0.05f);
                Console.WriteLine($"        B's centre jet top (canvas y, smaller is higher): full {full:F0}, supply 0.3 {low:F0}, head 0.05 cell {capped:F0}");
                Assert(full < low - 10f, $"the jet must rise higher with more supply: full {full:F0} vs 0.3 {low:F0}");
                Assert(capped >= 47f - 0.05f * 256f - 2f, $"the jet rose above its maximum head: top {capped:F0}, cap at {47f - 0.05f * 256f:F0}");
                var q0 = new List<RM_FountainJetMath.Quad>();
                RM_FountainJetMath.Frame(q0, FountainDesign.SpoutPillar, FountainMotionKind.WaterArc, 1f, 0f, 40);
                foreach (var x in q0)
                    Assert(!(x.Kind == RM_FountainJetMath.QuadKind.Ribbon && Math.Abs(x.X0 - 128f) < 6f && x.Y0 < 47f),
                        "a maximum head of 0 must leave no jet above the spout");
            });
        }
    }
}
