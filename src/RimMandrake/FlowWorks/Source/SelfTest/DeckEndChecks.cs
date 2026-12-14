// RIMMANDRAKE_FIX_STEEL_BRIDGE_RAILS_TOWERS_CABLES_AND_JETTY_LOAD (his walk 2026-12-12, station 61 "Steel, Industrial":
// "I don't even know what those pipes are that the suspension bridge allegedly connects to. They lean "outwards" both north
// and south ... And the cables don't even connect to them on the north side"): the anchor table of every steel and heavy
// bridge and jetty end, solved on RM_DeckEndMath.Shape (the geometry RM_DeckArt.PrintEnd draws).
//
// THE RANGE: every style in RM_SuspensionStyles.xml whose RM_DeckArtExtension names a post (steel and heavy bridges and
// jetties, Scrapper / Industrial / Modern / Futuristic), its cable cut for its look; directions N, E, S, W; bridge lengths
// 1..8 deck squares (the walk map's stations are 4) and 20 (the steel cap); jetties 1 and 2; widths 1 and 2.
// For each: both towers of an end stand upright on the end's own square, as a matched pair either side of the deck; the
// main cable of each side starts at its own tower head at one end and ends at its own tower head at the other, unbroken;
// each hanger hangs from its own side's cable and ends on its own side's deck edge; each backstay leaves its own head;
// each jetty cable leaves its own head and lands on its own side of the deck.
// LEFT OUT: the pixels (the post sprite's saddle sits 4-6% under its top, where the cable meets it: checked by eye on the
// seven post pictures 2026-12-12; the live captures of flowworks_bridges_walked show the drawn result).
using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Xml.Linq;
using RimMandrake.FlowWorks.Pits;

namespace RimMandrake.FlowWorks.SelfTest
{
    internal static class DeckEndChecks
    {
        private const double Eps = 1e-6;

        private static void Assert(bool ok, string msg)
        {
            if (!ok) throw new Exception(msg);
        }

        // RM_DeckArtMath's (RM_DeckArt.cs is Verse code; selftest_flowworks_deck_strips.py holds these three to it)
        private static double CableHeight(double t, double head, double low) => head - (head - low) * 4 * t * (1 - t);

        private static List<double> HangerTs(int n, double pitch, double inset)
        {
            var ts = new List<double>();
            if (pitch <= 0 || n <= 0) return ts;
            int count = (int)Math.Floor(n / pitch + 0.5) - 1;
            if (count < 1) count = 1;
            double step = (double)n / (count + 1);
            for (int k = 1; k <= count; k++) ts.Add(Math.Min(0.97, Math.Max(0.03, (k * step + inset) / (n + 2 * inset))));
            return ts;
        }

        private static List<double> JettyTargets(int n, int fan) =>
            fan <= 1 || n <= 1 ? new List<double> { n - 0.1 } : new List<double> { n * 0.5, n - 0.1 };

        private static string Look(string defName)
        {
            foreach (string l in new[] { "Scrapper", "Industrial", "Modern", "Futuristic" })
                if (defName.EndsWith("_" + l)) return l;
            return null;
        }

        /// <summary>Every posted art in the styles file: (defName, jetty, spec with the look's cable cut).</summary>
        internal static List<(string def, bool jetty, EndSpec x)> PostedArts()
        {
            string path = RiverSwitchFlipChecks.SrcPath(Path.Combine("..", "Defs", "Pits", "ThingDefs", "RM_SuspensionStyles.xml"));
            var doc = XDocument.Load(path);
            var list = new List<(string, bool, EndSpec)>();
            foreach (XElement style in doc.Root.Elements())
            {
                string def = (string)style.Element("defName");
                XElement ext = style.Descendants("li").FirstOrDefault(li => ((string)li.Attribute("Class") ?? "").EndsWith("RM_DeckArtExtension"));
                if (def == null || ext == null || ext.Element("post") == null) continue;
                double D(string k, double dflt) => ext.Element(k) == null ? dflt : double.Parse((string)ext.Element(k), System.Globalization.CultureInfo.InvariantCulture);
                var x = new EndSpec
                {
                    deckWidth = D("deckWidth", 0.8), postHeight = D("postHeight", 1.2), postOut = D("postOut", 0.09),
                    postInset = D("postInset", 0.16), fan = (int)D("fan", 1), doubled = ((string)ext.Element("doubled") ?? "false").Trim() == "true",
                    sagLow = D("sagLow", 0.22), hangerPitch = D("hangerPitch", 0.5), hangerFactor = D("hangerFactor", 0.45),
                    backstayOut = D("backstayOut", 0.9), backstayBack = D("backstayBack", 0.42), backstayFootH = D("backstayFootH", 0.04),
                };
                x.cableThick = RM_RailingLayerMath.CableThicknessForLook(Look(def), (float)D("cableThick", 0.06));
                list.Add((def, def.Contains("Jetty"), x));
            }
            return list;
        }

        private static readonly int[][] Dirs = { new[] { 0, 1 }, new[] { 1, 0 }, new[] { 0, -1 }, new[] { -1, 0 } };   // N E S W

        public static void Run(Action<string, Action> Case)
        {
            Case("DeckEnds_anchor_table_sweep", () =>
            {
                var arts = PostedArts();
                Assert(arts.Count >= 12, "posted bridge and jetty arts found: " + arts.Count + " (want the steel and heavy looks)");
                Assert(arts.Any(a => a.jetty) && arts.Any(a => !a.jetty), "both bridges and jetties among the posted arts");
                int cases = 0, bad = 0;
                string first = null;
                void Need(bool ok, string why) { if (!ok) { bad++; first ??= why; } }
                foreach (var (def, jetty, x) in arts)
                {
                    foreach (int[] d in Dirs)
                    {
                        int sx = d[0] == 0 ? (d[1] > 0 ? 1 : -1) : 0, sz = d[0] == 0 ? 0 : (d[0] > 0 ? -1 : 1);   // Side: dir turned clockwise
                        foreach (int width in new[] { 1, 2 })
                        {
                            foreach (int n in jetty ? new[] { 1, 2 } : new[] { 1, 2, 3, 4, 5, 6, 7, 8, 20 })
                            {
                                cases++;
                                string tag = $"{def} dir=({d[0]},{d[1]}) w={width} n={n}";
                                int length = jetty ? n + 1 : n + 2;
                                // lane-0 squares of the two ends (origin 10,10)
                                double nx = 10.5, nz = 10.5, fx = 10.5 + d[0] * (length - 1), fz = 10.5 + d[1] * (length - 1);
                                var hts = HangerTs(n, x.hangerPitch, x.postInset);
                                var jts = JettyTargets(n, x.fan);
                                EndShape near = RM_DeckEndMath.Shape(d[0], d[1], sx, sz, nx, nz, width, n, true, jetty, true, x, CableHeight, hts, jts);
                                EndShape far = jetty ? null : RM_DeckEndMath.Shape(d[0], d[1], sx, sz, fx, fz, width, n, false, false, true, x, CableHeight, hts, jts);
                                double across = (width - 1) * 0.5, sw = across + x.deckWidth * 0.5;
                                double cx = nx + sx * across, cz = nz + sz * across;
                                double Along(double px, double pz) => (px - cx) * d[0] + (pz - cz) * d[1];
                                double Across(double px, double pz) => (px - cx) * sx + (pz - cz) * sz;
                                foreach (EndShape e in far == null ? new[] { near } : new[] { near, far })
                                {
                                    bool isNear = e == near;
                                    double endAlong = isNear ? 0 : length - 1;
                                    // towers: a matched pair on the end's own square, either side of the deck, upright (head over foot)
                                    double a0 = Along(e.footX[0], e.footZ[0]), a1 = Along(e.footX[1], e.footZ[1]);
                                    double c0 = Across(e.footX[0], e.footZ[0]), c1 = Across(e.footX[1], e.footZ[1]);
                                    Need(Math.Abs(a0 - a1) < Eps, $"{tag}: the two towers of one end stand at different places along the run ({a0:0.000} / {a1:0.000})");
                                    Need(Math.Abs(a0 - endAlong) <= 0.5 + Eps, $"{tag}: a tower stands off its own end square (along {a0:0.000}, square {endAlong})");
                                    Need(Math.Abs(c0 + c1) < Eps && c0 < -sw && c1 > sw, $"{tag}: the towers are not a pair either side of the deck (across {c0:0.000} / {c1:0.000}, deck edge {sw:0.000})");
                                    Need(Math.Abs(e.head - x.postHeight) < Eps, $"{tag}: tower head {e.head} is not the post height {x.postHeight}");
                                    if (jetty)
                                    {
                                        int expected = jts.Count * (x.doubled ? 2 : 1);
                                        for (int side = 0; side < 2; side++)
                                        {
                                            int actual = e.runs.Count(r => r.k == EndRunKind.JettyCable && r.s == side);
                                            Need(actual == expected, $"{tag}: side {side} has {actual} jetty cables, expected {expected}");
                                        }
                                    }
                                    foreach (EndRun r in e.runs)
                                    {
                                        double fs = Across(e.footX[r.s], e.footZ[r.s]);
                                        switch (r.k)
                                        {
                                            case EndRunKind.Backstay:
                                                Need(Math.Abs(r.px - e.footX[r.s]) < Eps && Math.Abs(r.pz - e.footZ[r.s]) < Eps && Math.Abs(r.h - e.head) < Eps,
                                                    $"{tag}: a backstay does not leave its own tower head");
                                                Need(Math.Sign(Across(r.qx, r.qz)) == Math.Sign(fs), $"{tag}: a backstay crosses to the other side");
                                                break;
                                            case EndRunKind.JettyCable:
                                                Need(Math.Abs(Across(r.px, r.pz) - fs) < Eps && Math.Abs(Along(r.px, r.pz) - Along(e.footX[r.s], e.footZ[r.s])) < 0.05 && Math.Abs(r.h - e.head) < Eps,
                                                    $"{tag}: a jetty cable does not leave its own tower head");
                                                double land = Across(r.qx, r.qz);
                                                Need(Math.Sign(land) == Math.Sign(fs) && Math.Abs(land) <= sw + Eps, $"{tag}: a jetty cable lands off its own side of the deck (across {land:0.000}, edge {sw:0.000})");
                                                Need(Along(r.qx, r.qz) > 0.5 && Along(r.qx, r.qz) <= n + 0.5, $"{tag}: a jetty cable lands off the deck along the run");
                                                break;
                                            case EndRunKind.Hanger:
                                                Need(Math.Abs(Across(r.px, r.pz) - fs) < Eps && Math.Abs(r.h - CableHeight(r.t0, x.postHeight, x.sagLow)) < Eps,
                                                    $"{tag}: a hanger does not hang from its own side's main cable");
                                                Need(Math.Abs(Math.Abs(Across(r.qx, r.qz)) - sw) < Eps && Math.Sign(Across(r.qx, r.qz)) == Math.Sign(fs) && Math.Abs(r.g - RM_DeckEndMath.HangerFootH) < Eps,
                                                    $"{tag}: a hanger does not end on its own side's deck edge (across {Across(r.qx, r.qz):0.000}, edge {sw:0.000})");
                                                Need(Along(r.qx, r.qz) > 0.5 - Eps && Along(r.qx, r.qz) < n + 0.5 + Eps, $"{tag}: a hanger lands off the deck along the run");
                                                break;
                                        }
                                    }
                                }
                                if (far != null)
                                {
                                    for (int s = 0; s < 2; s++)
                                    {
                                        var main = near.runs.Concat(far.runs).Where(r => r.k == EndRunKind.Main && r.s == s).OrderBy(r => r.t0).ToList();
                                        Need(main.Count == RM_DeckEndMath.MainPieces, $"{tag}: side {s} main cable has {main.Count} of {RM_DeckEndMath.MainPieces} pieces (each end prints its half)");
                                        if (main.Count == 0) continue;
                                        EndRun a = main[0], b = main[main.Count - 1];
                                        Need(Math.Abs(a.px - near.footX[s]) < Eps && Math.Abs(a.pz - near.footZ[s]) < Eps && Math.Abs(a.h - near.head) < Eps,
                                            $"{tag}: side {s} main cable does not start at the near tower head");
                                        Need(Math.Abs(b.qx - far.footX[s]) < Eps && Math.Abs(b.qz - far.footZ[s]) < Eps && Math.Abs(b.g - far.head) < Eps,
                                            $"{tag}: side {s} main cable does not end at the far tower head (ends {b.qx:0.000},{b.qz:0.000} h {b.g:0.000}; head {far.footX[s]:0.000},{far.footZ[s]:0.000} h {far.head:0.000})");
                                        for (int k = 1; k < main.Count; k++)
                                        {
                                            Need(Math.Abs(main[k].px - main[k - 1].qx) < Eps && Math.Abs(main[k].pz - main[k - 1].qz) < Eps && Math.Abs(main[k].h - main[k - 1].g) < Eps,
                                                $"{tag}: side {s} main cable breaks at t={main[k].t0:0.000}");
                                        }
                                    }
                                    Need(Math.Abs(near.head - far.head) < Eps, $"{tag}: the two ends' towers differ in height");
                                }
                            }
                        }
                    }
                }
                Console.WriteLine("        anchor table: " + arts.Count + " arts, " + cases + " ends solved, " + bad + " faults" + (first == null ? "" : "; first: " + first));
                Assert(bad == 0, "anchor table: " + bad + " faults in " + cases + " cases; first: " + first);
            });

            Case("DeckEnds_wait_for_both_lanes", () =>
            {
                string art = RiverSwitchFlipChecks.Src(Path.Combine("Pits", "Suspension", "RM_DeckArt.cs"));
                int start = art.IndexOf("public static bool DeckComplete(", StringComparison.Ordinal);
                int end = art.IndexOf("public static void DirtyEnds(", StringComparison.Ordinal);
                Assert(start >= 0 && end > start, "DeckComplete not found");
                string body = art.Substring(start, end - start);
                Assert(body.Contains("for (int lane = 0; lane < r.width; lane++)") && body.Contains("r.Cell(lane, i)"),
                    "lane 0 built and lane 1 missing: cables must wait for both lanes");
            });

            Case("DeckEnds_print_end_draws_the_shape", () =>
            {
                string art = RiverSwitchFlipChecks.Src(Path.Combine("Pits", "Suspension", "RM_DeckArt.cs"));
                int at = art.IndexOf("public static void PrintEnd(", StringComparison.Ordinal);
                int end = art.IndexOf("public static EndSpec SpecOf(", StringComparison.Ordinal);
                Assert(at > 0 && end > at, "RM_DeckArt.PrintEnd / SpecOf not found");
                string body = art.Substring(at, end - at);
                Assert(body.Contains("EndShapeOf(r, x, near, cables)") && body.Contains("foreach (EndRun run in e.runs)"),
                    "PrintEnd draws RM_DeckEndMath.Shape's runs (the geometry this sweep solves)");
                Assert(!body.Contains("RM_DeckArtMath.HangerTs") && !body.Contains("RM_DeckArtMath.JettyTargets"),
                    "PrintEnd computes no cable of its own beside the shape");
            });
        }
    }
}
