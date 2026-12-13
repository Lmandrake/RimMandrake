// FlowWorks 0.2.0 bar deployed_reel_hides_feed (offline decider T_REEL_PORT_OFFLINE): "A deployed hose leaves its reel at
// the outlet, and the reel's feed pipe is hidden under its base, in every reel look." Walk 5: the Modern reel showed its
// feed pipe when deployed (its deployed frame is open in the middle, where the 0.1.0 feed ended).
//
// RANGE (what the game can vary for this bar):
//   - the reel: RM_HoseReel, 2x2, drawSize 2.15, altitudeLayer Building; 4 looks (ReelIntakeGeometry.Looks: Scrapper,
//     Industrial, Modern, Futuristic) x 4 facings (the player turns it; west/east share the west picture mirrored, north and
//     south have their own pictures, Graphic_HoseReel); the deployed art shows in every carry state but Stored-and-not-laid
//     (Carrying, Laid, Dropped, Retracting: RM_MapComponent_Hoses.DrawFeed's deployedArt).
//   - what feeds it: a pipe, tank, pump or machine port in any of the 8 cells beside the footprint (4 sides x 2 edge cells),
//     the outlet side included (HosePortRule). Two drawn widths: a pipe feed is the pipe's bore strip (LiquidJoinRule.BoreHalf);
//     any other feed is flat hose cloth, its visible width HoseMath.VisibleWidth(0, plump) = FlatVisible x thickness, the
//     thickness setting over its whole slider range (RM_HoseSettings.ThicknessMin..ThicknessMax, read from the source).
//   - the laid hose: its target anywhere round the reel (8 bearings x 2 ranges), the shape settings over their slider
//     ranges (stiffness 0.6..2.5 squares, slack 0..2: RM_HoseSettings' sliders and clamps) and two lay seeds.
//   - the altitude the feed draws at: one band (DrawFeed(r, y0), y0 = Alt(LayerHose) + HoseBaseLift), whatever the reel's
//     crossing rank.
// REGIMES: (a) the feed's first full cover lies before the reel's centre (every look has such contacts): the 0.1.0 feed ran
//   on to the centre and showed through any hole past that point (gaps between drum flanges); (b) no cover at the centre
//   (Modern west/east): the 0.1.0 feed's end showed; (c) the setting off: the 0.1.0 path, unchanged (HoseReview's 256-case
//   feed check keeps it); (d) north/south pictures put the nozzle tip inside the footprint, under the picture, by design
//   (owner card 2026-10-22 "Player turns the reel"): the hose must still leave outward from there, never run back in.
// LEFT OUT: the stored art (its feed couples to the stored nozzle or runs in as before; not this bar); a 1x1 relay reel
//   (no nozzle, no picture grid: HideUnderArt leaves it unchanged); the pixels between grid samples (the cover grid,
//   ReelCoverGrid, is conservative: a grid cell counts only when every pixel under it is opaque); what the eye sees on a map
//   (the live scene scene_reel_deployed).
using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Globalization;
using System.IO;
using System.Text.RegularExpressions;
using RimMandrake.FlowWorks.Hose;
using RimMandrake.FlowWorks.Machinery;
using RimMandrake.Shared.Slack;

namespace RimMandrake.FlowWorks.SelfTest
{
    internal static class ReelPortChecks
    {
        private static void Assert(bool ok, string msg)
        {
            if (!ok) throw new Exception(msg);
        }

        private static readonly Cell[] Sides = { new Cell(0, 1), new Cell(1, 0), new Cell(0, -1), new Cell(-1, 0) };

        private static string F(double v) => v.ToString("0.000", CultureInfo.InvariantCulture);

        /// <summary>RM_HoseSettings' thickness slider range, read from its source (the settings class is Verse-bound).</summary>
        private static double[] Thicknesses()
        {
            Match m = Regex.Match(RiverSwitchFlipChecks.Src(Path.Combine("Hose", "RM_HoseSettings.cs")),
                @"ThicknessMin = ([0-9.]+)f, ThicknessMax = ([0-9.]+)f;");
            Assert(m.Success, "RM_HoseSettings declares ThicknessMin and ThicknessMax");
            double lo = double.Parse(m.Groups[1].Value, CultureInfo.InvariantCulture), hi = double.Parse(m.Groups[2].Value, CultureInfo.InvariantCulture);
            return new[] { lo, 1.0, hi };
        }

        /// <summary>One feed situation: a deployed reel, a port cell beside it and the feed's drawn half-width.</summary>
        private struct Feed
        {
            public HoseReelRect Reel; public Cell Side, Contact; public double Half; public string Name;
        }

        private static List<Feed> Feeds()
        {
            var l = new List<Feed>();
            double[] th = Thicknesses();
            double keep = HoseMath.WidthScale;
            try
            {
                var halves = new List<KeyValuePair<string, double>> { new KeyValuePair<string, double>("pipe", HoseJoints.FeedHalfWidth(HosePortKind.Pipe, 0)) };
                foreach (double t in th)
                {
                    HoseMath.WidthScale = t;   // what RM_HoseSettings.ApplyThickness does
                    halves.Add(new KeyValuePair<string, double>("cloth x" + t.ToString("0.0#", CultureInfo.InvariantCulture),
                        HoseJoints.FeedHalfWidth(HosePortKind.Tank, HoseMath.VisibleWidth(0, 1))));
                }
                foreach (string look in ReelIntakeGeometry.Looks)
                    for (int rot = 0; rot < 4; rot++)
                        foreach (Cell s in Sides)
                        {
                            var r = new HoseReelRect(10, 10, 2, 2) { Look = look, Rot = rot };
                            int k = 0;
                            foreach (Cell e in r.EdgeCells(s))
                            {
                                foreach (var h in halves)
                                    l.Add(new Feed { Reel = r, Side = s, Contact = e + s, Half = h.Value,
                                                     Name = look + " rot" + rot + " side " + s.X + "," + s.Z + " cell" + k + " " + h.Key });
                                k++;
                            }
                        }
            }
            finally { HoseMath.WidthScale = keep; }
            return l;
        }

        /// <summary>The fraction of the strip's cross-section at <paramref name="p"/> the deployed picture does not hide.</summary>
        private static double Uncovered(HoseReelRect reel, V2 p, V2 dir, double half)
        {
            const int n = 32;   // samples across the strip: finer than the grid's 1/32 cell for every half-width here
            int open = 0;
            V2 c = reel.Centre, nrm = new V2(-dir.Z, dir.X);
            for (int i = 0; i <= n; i++)
            {
                V2 q = p + nrm * (-half + 2 * half * i / n);
                if (!ReelCoverGrid.Covered(reel.Look, reel.Rot, q.X - c.X, q.Z - c.Z)) open++;
            }
            return open / (double)(n + 1);
        }

        private static bool Inside(HoseReelRect r, V2 p, double margin) =>
            p.X > r.X0 + margin && p.X < r.X0 + r.W - margin && p.Z > r.Z0 + margin && p.Z < r.Z0 + r.H - margin;

        /// <summary>DrawFeed's pipe-feed polyline ({ port, jog, centre }) before HideUnderArt.</summary>
        private static List<V2> PipeFeedPath(HoseReelRect reel, Cell side, Cell contact)
        {
            V2 centre = reel.Centre, port = contact.Centre;
            V2 jog = side.X != 0 ? new V2(port.X, centre.Z) : new V2(centre.X, port.Z);
            var o = new List<V2> { port };
            if (V2.Dist(port, jog) > 1e-6) o.Add(jog);
            o.Add(centre);
            return o;
        }

        public static void Run(Action<string, Action> Case)
        {
            Case("ReelPort_feed_end_hidden", () =>
            {
                // every deployed feed ends (the strip's end, its whole width) under an opaque part of the reel's picture
                double worst = 0; string at = null; int n = 0, outside = 0;
                double pipeWorst = 0; string pipeAt = null; int pipeN = 0, pipeOutside = 0;
                double modernRawCentreUncovered = 0;
                foreach (Feed f in Feeds())
                {
                    List<V2> path = HoseJoints.ReelFeed(f.Reel, f.Side, f.Contact, true, out bool onN, out _, out _, f.Half);
                    Assert(!onN && path.Count >= 2, f.Name + ": a deployed reel's feed runs in under the reel");
                    V2 a = path[path.Count - 2], b = path[path.Count - 1];
                    V2 dir = (b - a) * (1 / Math.Max(1e-9, V2.Dist(a, b)));
                    double u = Uncovered(f.Reel, b, dir, f.Half);
                    if (!Inside(f.Reel, b, -1e-9)) outside++;
                    if (u > worst) { worst = u; at = f.Name; }
                    n++;
                    if (f.Name.EndsWith(" pipe"))
                    {
                        List<V2> raw = PipeFeedPath(f.Reel, f.Side, f.Contact);
                        if (f.Reel.Look == "Modern" && (f.Reel.Rot == 1 || f.Reel.Rot == 3))
                        {
                            V2 ra = raw[raw.Count - 2], rb = raw[raw.Count - 1];
                            V2 rdir = (rb - ra) * (1 / Math.Max(1e-9, V2.Dist(ra, rb)));
                            double ru = Uncovered(f.Reel, rb, rdir, f.Half);
                            if (ru > modernRawCentreUncovered) modernRawCentreUncovered = ru;
                        }
                        List<V2> ppath = HoseJoints.HideUnderArt(raw, f.Reel, f.Half);
                        V2 pa = ppath[ppath.Count - 2], pb = ppath[ppath.Count - 1];
                        V2 pdir = (pb - pa) * (1 / Math.Max(1e-9, V2.Dist(pa, pb)));
                        double pu = Uncovered(f.Reel, pb, pdir, f.Half);
                        if (!Inside(f.Reel, pb, -1e-9)) pipeOutside++;
                        if (pu > pipeWorst) { pipeWorst = pu; pipeAt = f.Name; }
                        pipeN++;
                    }
                }
                Console.WriteLine("        worst uncovered fraction of a feed end " + F(worst) + " (" + (at ?? "none") + "), limit 0, ends outside the footprint "
                                  + outside + ", cases " + n + "; pipe-path worst " + F(pipeWorst) + " (" + (pipeAt ?? "none") + "), cases " + pipeN
                                  + "; control uncut Modern centre uncovered " + F(modernRawCentreUncovered));
                Assert(n == 4 * 4 * 8 * 4, "read " + n + " feeds, want 4 looks x 4 facings x 8 port cells x 4 widths = 512");
                Assert(pipeN == 4 * 4 * 8, "read " + pipeN + " pipe feeds, want 128");
                Assert(modernRawCentreUncovered > 0, "control: uncut Modern pipe feed to centre must read uncovered (" + F(modernRawCentreUncovered) + ")");
                Assert(worst == 0, "a deployed feed ends where the reel's picture does not hide it: " + at + " (" + F(worst) + " of its width shows)");
                Assert(pipeWorst == 0, "a deployed pipe feed ends where the reel's picture does not hide it: " + pipeAt + " (" + F(pipeWorst) + " of its width shows)");
                Assert(outside == 0 && pipeOutside == 0, outside + "/" + pipeOutside + " feeds end outside the reel's footprint");
            });

            Case("ReelPort_no_show_through", () =>
            {
                // past the point where the picture first hides the feed's whole width, no drawn part of it shows again
                // (through a hole between drum flanges, the Modern frame's open middle)
                double worst = 0; string at = null; int n = 0, samples = 0;
                double step = 1.0 / (2 * ReelCoverGrid.N);   // a quarter of a grid cell (the grid's cell is 2 / N)
                foreach (Feed f in Feeds())
                {
                    var paths = new List<List<V2>> { HoseJoints.ReelFeed(f.Reel, f.Side, f.Contact, true, out _, out _, out _, f.Half) };
                    if (f.Name.EndsWith(" pipe")) paths.Add(HoseJoints.HideUnderArt(PipeFeedPath(f.Reel, f.Side, f.Contact), f.Reel, f.Half));
                    foreach (List<V2> path in paths)
                    {
                        bool hidden = false; double shows = 0;
                        for (int i = 1; i + 1 < path.Count; i++)
                        {
                            V2 a = path[i], b = path[i + 1];
                            double len = V2.Dist(a, b);
                            if (len < 1e-9) continue;
                            V2 dir = (b - a) * (1 / len);
                            int m = Math.Max(1, (int)Math.Ceiling(len / step));
                            for (int k = 1; k <= m; k++)
                            {
                                V2 p = a + (b - a) * (k / (double)m);
                                bool cov = Uncovered(f.Reel, p, dir, f.Half) == 0;
                                samples++;
                                if (cov) hidden = true;
                                else if (hidden) shows += len / m;
                            }
                        }
                        if (shows > worst) { worst = shows; at = f.Name; }
                    }
                    n++;
                }
                Console.WriteLine("        worst feed length showing past its first cover " + F(worst) + " cells (" + (at ?? "none") + "), limit 0, cases "
                                  + n + ", samples " + samples);
                Assert(n == 512 && samples > n, "read " + n + " feeds (" + samples + " samples)");
                Assert(worst == 0, "a deployed feed shows through the reel's picture after going under it: " + at + ", " + F(worst) + " cells");
            });

            Case("ReelPort_feed_under_base_layer", () =>
            {
                // the feed draws below the reel's body, so wherever the picture is opaque it hides the feed
                double y0 = DrawOrder.Alt(DrawOrder.LayerHose) + DrawOrder.HoseBaseLift;   // DrawFeed(r, y0), every reel
                double feed = HoseJoints.FeedAltitude((float)y0), body = DrawOrder.Alt(HoseJoints.ReelBodyLayer);
                double margin = body - feed;
                Console.WriteLine("        feed altitude " + F(feed) + " under the reel body's " + F(body) + ": margin " + F(margin)
                                  + ", limit > 0, cases 1 band");
                Assert(margin > 0, "the reel's feed draws at " + F(feed) + ", over the reel body (" + F(body) + ")");
                string def = File.ReadAllText(Path.Combine(Path.GetDirectoryName(RiverSwitchFlipChecks.SrcPath("FluidDef.cs")), "..", "Defs", "Hose", "RM_HoseReel.xml"));
                Assert(Regex.IsMatch(def, @"<altitudeLayer>Building</altitudeLayer>"), "RM_HoseReel draws on AltitudeLayer.Building (HoseJoints.ReelBodyLayer)");
                string comp = RiverSwitchFlipChecks.Src(Path.Combine("Hose", "RM_MapComponent_Hoses.cs"));
                RiverSwitchFlipChecks.Has(comp, @"float y0 = \(float\)RimMandrake\.Shared\.Slack\.DrawOrder\.Alt\(RimMandrake\.Shared\.Slack\.DrawOrder\.LayerHose\) \+ RimMandrake\.Shared\.Slack\.DrawOrder\.HoseBaseLift;",
                    "the hose band's base altitude");
                RiverSwitchFlipChecks.Has(comp, @"DrawFeed\(r, y0\);", "every feed draws in the base band");
                RiverSwitchFlipChecks.Has(comp, @"fy = HoseJoints\.FeedAltitude\(y\);", "the feed's altitude is HoseJoints.FeedAltitude");
                RiverSwitchFlipChecks.Has(comp, @"PipeStrip\(path, fy\) : Ribbon\(Densify\(path\), width, fy,", "both feed meshes draw at that altitude");
                RiverSwitchFlipChecks.Has(comp, @"HoseJoints\.ReelFeed\(r\.Rect, r\.portSide, r\.portContact, deployedArt, out (?:bool )?onNozzle, out (?:V2 )?face, out (?:V2 )?axis, RM_HoseSettings\.reelFeedHidesUnderArt \? HoseJoints\.FeedHalfWidth\(r\.portKind, vis\) : 0\);",
                    "the drawn feed is the hidden-under-the-picture path when the setting is on");
                RiverSwitchFlipChecks.Has(comp, @"if \(deployedArt && RM_HoseSettings\.reelFeedHidesUnderArt\)\s+path = HoseJoints\.HideUnderArt\(path, r\.Rect, HoseJoints\.FeedHalfWidth\(r\.portKind, vis\)\);",
                    "a deployed reel's pipe feed is hidden under the reel art when the setting is on");
                string probe = RiverSwitchFlipChecks.Src(Path.Combine("Hose", "HoseJointProbe.cs"));
                RiverSwitchFlipChecks.Has(probe, @"RM_HoseSettings\.reelFeedHidesUnderArt \? HoseJoints\.FeedHalfWidth\(r\.portKind, vis\) : 0;", "the joint probe reads the path the draw draws");
            });

            Case("ReelPort_hose_leaves_at_outlet", () =>
            {
                // the laid hose starts at the deployed nozzle and never runs back in across the footprint
                var sw = Stopwatch.StartNew();
                double worstDepth = 0, worstStart = 0; string atDepth = null, atStart = null, why = null; int n = 0, notOk = 0;
                // the corners of RM_HoseSettings' stiffness slider (0.6..2.5) and slack clamp (0..2), 8 bearings (straight out, the diagonals,
                // sideways, behind). The full sweep (16 bearings x bends 0.6/1.2/2.5 x slack 0/1/2 x seeds 7/9001, 9216 lays, 144 s,
                // 2026-12-05) read the same worst values, 0.000 and 0.000.
                double[] bends = { 0.6, 2.5 }, slacks = { 0, 2 };
                ulong[] seeds = { 7 };
                foreach (string look in ReelIntakeGeometry.Looks)
                    for (int rot = 0; rot < 4; rot++)
                    {
                        var reel = new HoseReelRect(19, 20, 2, 2) { Look = look, Rot = rot };
                        V2 outw = reel.Outward.Value, mouth = reel.Mouth, c = reel.Centre;
                        foreach (double range in new[] { 3.0, 6.0 })
                            for (int b = 0; b < 8; b++)
                            {
                                double ang = b * Math.PI / 4;
                                var target = new V2(c.X + range * Math.Cos(ang), c.Z + range * Math.Sin(ang)).Floor;
                                foreach (double bend in bends)
                                    foreach (double slack in slacks)
                                        foreach (ulong seed in seeds)
                                        {
                                            var w = new CordWorld(50, 40);
                                            HoseLay lay = HoseLayQueue.LayFromOn(w, reel, mouth, reel.Outward, target.Centre, null, null,
                                                new HoseShapeParams { MinBendRadius = bend, Slack = slack }, seed);
                                            n++;
                                            if (!lay.Ok) { notOk++; why = why ?? lay.Reason; continue; }   // no hose is laid: nothing drawn
                                            string name = look + " rot" + rot + " to " + target.X + "," + target.Z + " bend " + bend + " slack " + slack;
                                            double gs = V2.Dist(lay.Flat[0], reel.NozzleTip);
                                            if (gs > worstStart) { worstStart = gs; atStart = name; }
                                            foreach (List<V2> pose in new[] { lay.Flat, lay.Plump })
                                                foreach (V2 p in pose)
                                                {
                                                    if (!Inside(reel, p, 0)) continue;
                                                    double d = (mouth.X - p.X) * outw.X + (mouth.Z - p.Z) * outw.Z;
                                                    if (d > worstDepth) { worstDepth = d; atDepth = name; }
                                                }
                                        }
                            }
                    }
                // can-fail: the pre-2026-10-05 start (the reel's centre, no outlet) runs out across the footprint
                var old = new HoseReelRect(19, 20, 2, 2) { Look = "Modern", Rot = 3 };
                HoseLay oldLay = HoseLayQueue.LayFromOn(new CordWorld(50, 40), old, old.Centre, null, new Cell(26, 21).Centre, null, null, new HoseShapeParams(), 7);
                double oldDepth = 0;
                foreach (V2 p in oldLay.Flat)
                    if (Inside(old, p, 0)) oldDepth = Math.Max(oldDepth, (old.Mouth.X - p.X) * old.Outward.Value.X + (old.Mouth.Z - p.Z) * old.Outward.Value.Z);
                Console.WriteLine("        worst run back inside the footprint " + F(worstDepth) + " (" + (atDepth ?? "none") + "), limit " + F(HoseJoints.Tolerance)
                                  + "; worst start off the deployed nozzle " + F(worstStart) + " (" + (atStart ?? "none") + "), limit " + F(HoseJoints.Tolerance)
                                  + "; lays " + n + " (" + notOk + " not laid: " + (why ?? "-") + "), " + sw.ElapsedMilliseconds + " ms; control (centre start) " + F(oldDepth));
                Assert(oldDepth > HoseJoints.Tolerance, "control: a lay from the reel's centre reads as running inside the footprint (" + F(oldDepth) + ")");
                Assert(n == 4 * 4 * 16 * 2 * 2 && notOk < n, "read " + n + " lays, " + notOk + " not laid");
                Assert(worstStart <= HoseJoints.Tolerance, "a laid hose starts " + F(worstStart) + " off the deployed nozzle: " + atStart);
                Assert(worstDepth <= HoseJoints.Tolerance, "a laid hose runs " + F(worstDepth) + " back inside the reel from its outlet: " + atDepth);
            });
        }
    }
}
