// The overhead wires of the look of 2026-12-15 as JSON, for the offline raster (selftest_gss_span_raster.py): `--look-dump OUT.json`.
// For each look's mast (its seated insulators, PoleGeometryTable) it writes, through the PRODUCTION functions the game draws with:
//   * spans: the capture's east-west span, a north-south one and a diagonal; each strand's centre line and drawn half width (SpanStrands,
//     SpanStrandCurves, SpanMotion and SpanHalfWidth as SpanMesh.WriteVerts runs them, times the look's cable draw scale), at
//     rest and on two sway frames two frames apart at 60 fps (the capture's sway_f0 and sway_f2);
//   * the same spans through the layout as it stood on the walk build 866040c11a (PlantedStrands, kept verbatim: insulator i to
//     insulator i), drawn at draw scale 1 (the planted arm: it must read what the judges saw);
//   * fallen wires of the capture's cut span (east-west) and of a north-south cut, production (LayFallenStrands with the mast body,
//     FallenHangSplit with it) and planted (the walk build's three wires, no body, the split as it stood);
//   * the cut end's tip size and art (FrayTipHeight, FrayTexFor) beside the floor cord's FrayScale the walk build drew;
//   * the cable texels (CableTexels) of each look's strand art, read from the PNG, beside the source's.
using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Text;
using System.Text.RegularExpressions;
using RimMandrake.GimmeSomeSlack.Aerial;
using RimMandrake.GimmeSomeSlack.Core;

namespace RimMandrake.GimmeSomeSlack.SelfTest
{
    internal static class LookDump
    {
        private static string F(double d) => d.ToString("0.#####", CultureInfo.InvariantCulture);
        private static readonly string[] Looks = { "Scrapper", "Industrial", "Modern", "Futuristic" };

        /// <summary>SpanStrands as it stood on the walk build 866040c11a, verbatim: strand i from insulator InsulatorIndex(i) to the same index.</summary>
        internal static List<AerialMath.SpanStrand> PlantedStrands(P2 baseA, IList<P2> insA, P2 baseB, IList<P2> insB, int seed, int maxStrands)
        {
            int count = AerialMath.StrandCount(insA.Count, insB.Count, maxStrands);
            var list = new List<AerialMath.SpanStrand>(count);
            var avgZ = new double[count];
            for (int i = 0; i < count; i++)
            {
                int ia = AerialMath.InsulatorIndex(i, count, insA.Count), ib = AerialMath.InsulatorIndex(i, count, insB.Count);
                P2 oa = insA.Count > 0 ? insA[ia] : new P2(0, 0), ob = insB.Count > 0 ? insB[ib] : new P2(0, 0);
                avgZ[i] = 0.5 * (oa.Z + ob.Z);
                list.Add(new AerialMath.SpanStrand
                {
                    A = new P2(baseA.X + oa.X, baseA.Z + oa.Z), B = new P2(baseB.X + ob.X, baseB.Z + ob.Z),
                    InsA = ia, InsB = ib, SagMul = 0.9 + 0.25 * AerialMath.U(seed, 10 + i)
                });
            }
            if (count > 1)
            {
                var order = new int[count];
                for (int i = 0; i < count; i++) order[i] = i;
                Array.Sort(order, (a, b) => { int cmp = avgZ[b].CompareTo(avgZ[a]); return cmp != 0 ? cmp : a.CompareTo(b); });
                double band = 0.25 / count;
                for (int rank = 0; rank < count; rank++)
                {
                    int idx = order[rank];
                    AerialMath.SpanStrand s = list[idx];
                    s.SagMul = 0.90 + rank * band + 0.75 * band * AerialMath.U(seed, 10 + idx);
                    list[idx] = s;
                }
            }
            return list;
        }

        /// <summary>The look's span width (AerialMaterials.WidthOf), read from AerialMaterials.cs (the offline build has no Unity materials).</summary>
        internal static double WidthOf(string look)
        {
            string root = LookIconChecks.ModRoot();
            string mats = File.ReadAllText(Path.Combine(root, "Source", "Aerial", "AerialMaterials.cs"));
            double ww = double.Parse(Regex.Match(mats, @"WireWidth = ([0-9.]+)f;").Groups[1].Value, CultureInfo.InvariantCulture);
            double fac = double.Parse(Regex.Match(mats, @"FuturisticWidthFactor = ([0-9.]+)f;").Groups[1].Value, CultureInfo.InvariantCulture);
            return look == "Futuristic" ? (float)(ww * fac) : ww;
        }

        internal static List<P2> Seated(string look, string def)
        {
            var r = new List<P2>();
            UnityEngine.Vector2[] xs = PoleGeometryTable.Insulators()[look + "/" + def];
            for (int i = 0; i < xs.Length; i++) r.Add(AerialMath.SeatOnInsulator(new P2(xs[i].x, xs[i].y), look, i));
            return r;
        }

        /// <summary>Each strand's drawn centre line and half width in one frame, as SpanMesh.WriteVerts writes them (time NaN = rest).</summary>
        private static string Frame(List<AerialMath.SpanStrand> ends, List<List<P2>> curves, P2 a, P2 b, double width, double drawScale, int seed, double time, bool planted)
        {
            double len = P2.Dist(a, b);
            var dir = new P2((b.X - a.X) / len, (b.Z - a.Z) / len);
            var n = new P2(-dir.Z, dir.X);
            double midX = (a.X + b.X) / 2, midZ = (a.Z + b.Z) / 2;
            var sb = new StringBuilder("[");
            var sags = new List<double>();
            foreach (AerialMath.SpanStrand e0 in ends) sags.Add(Math.Max(0, 0.06 * e0.SagMul) * P2.Dist(e0.A, e0.B));
            // production: SpanMotion at vanilla wind 1.0; the planted arm swings each wire freely on its own sag, as the walk build did
            var motion = new SpanMotion(ends, curves, sags, a, b, width, seed);
            if (!double.IsNaN(time)) motion.Pose(WireSwayLook.Gust, time, 1.0, 1.0, 1.0);
            for (int si = 0; si < curves.Count; si++)
            {
                List<P2> s = curves[si];
                AerialMath.SpanStrand e = ends[si];
                var pts = new P2[s.Count];
                if (double.IsNaN(time)) pts = s.ToArray();
                else
                {
                    TiedSway.SwayStrandFrame fr = TiedSway.SwayFrame(WireSwayLook.Gust, time, 1.0, 1.0, sags[si], seed, si, midX, midZ);
                    for (int i = 0; i < s.Count; i++)
                    {
                        double t = AerialMath.ProjectT(e.A, e.B, s[i]), off, rise;
                        if (planted) TiedSway.SwayPose(fr, t, out off, out rise);
                        else motion.At(si, t, out off, out rise);
                        pts[i] = new P2(s[i].X + n.X * off, s[i].Z + n.Z * off + rise);
                    }
                }
                var cum = new double[pts.Length];
                for (int i = 1; i < pts.Length; i++) cum[i] = cum[i - 1] + P2.Dist(pts[i - 1], pts[i]);
                double total = cum[pts.Length - 1];
                if (si > 0) sb.Append(',');
                sb.Append("{\"insA\":").Append(e.InsA).Append(",\"insB\":").Append(e.InsB).Append(",\"pts\":[");
                for (int i = 0; i < pts.Length; i++)
                {
                    if (i > 0) sb.Append(',');
                    double hw = AerialMath.SpanHalfWidth(width, Math.Min(cum[i], total - cum[i])) * drawScale;
                    sb.Append('[').Append(F(pts[i].X)).Append(',').Append(F(pts[i].Z)).Append(',').Append(F(hw)).Append(']');
                }
                sb.Append("]}");
            }
            return sb.Append(']').ToString();
        }

        private static string Lays(List<FallenLay> lays, P2 basePt, MastBody body, double fw)
        {
            var sb = new StringBuilder("[");
            for (int i = 0; i < lays.Count; i++)
            {
                if (i > 0) sb.Append(',');
                FallenLay l = lays[i];
                int split = AerialMath.FallenHangSplit(l, l.Pts, basePt, body, fw);
                sb.Append("{\"groundFrom\":").Append(l.GroundFrom).Append(",\"split\":").Append(split).Append(",\"pts\":[")
                  .Append(string.Join(",", l.Pts.Select(q => "[" + F(q.X) + "," + F(q.Z) + "]"))).Append("]}");
            }
            return sb.Append(']').ToString();
        }

        /// <summary>The cable draw scale the game sets for <paramref name="look"/> (AerialMaterials.CableScale): its strand art's height
        /// remade by CableTexels.</summary>
        private static double CableScaleOf(string look, double w)
        {
            string tex = LookIconChecks.TexturesDir();
            string png = tex == null ? null : Path.Combine(tex, "RimMandrake", "GimmeSomeSlack", AerialMath.SpanCableRel(look).Replace('/', Path.DirectorySeparatorChar) + ".png");
            if (png == null || !File.Exists(png)) return 1;
            PngAlpha p = PngAlpha.Read(png);
            AerialMath.CableTexels(p.Pixels, p.W, p.H, AerialMath.CableIsSteel(look), AerialMath.CableFeatherShare(w), out int h2);
            return AerialMath.CableDrawScaleFor(p.H, h2);
        }

        internal static int Run(string path)
        {
            string tex = LookIconChecks.TexturesDir();
            var sb = new StringBuilder("{\"frayScaleOld\":").Append(F(CordBuilder.FrayScale))
                .Append(",\"frayU0\":").Append(F(CordBuilder.FrayU0)).Append(",\"looks\":{");
            bool firstLook = true;
            foreach (string look in Looks)
            {
                double w = WidthOf(look), fw = AerialMath.FallenWidth((float)w);
                List<P2> ins = Seated(look, "RM_AerialMast");
                MastBody body = MastBodyTable.Build()[look + "/RM_AerialMast"];
                if (!firstLook) sb.Append(',');
                firstLook = false;
                sb.Append('"').Append(look).Append("\":{\"width\":").Append(F(w)).Append(",\"fallenWidth\":").Append(F(fw))
                  .Append(",\"insulators\":[").Append(string.Join(",", ins.Select(q => "[" + F(q.X) + "," + F(q.Z) + "]"))).Append("]")
                  .Append(",\"body\":{\"top\":").Append(F(body.Top)).Append(",\"rows\":[").Append(string.Join(",", body.Rows.Select(F))).Append("]}");
                // spans: the capture's east-west masts (92,152) and (102,152); a north-south span; a diagonal
                var spans = new (string name, P2 a, P2 b)[]
                {
                    ("ew", new P2(92.5, 152.5), new P2(102.5, 152.5)),
                    ("ns", new P2(92.5, 152.5), new P2(92.5, 142.5)),
                    ("diag", new P2(92.5, 152.5), new P2(100.5, 155.5)),
                };
                sb.Append(",\"spans\":[");
                for (int k = 0; k < spans.Length; k++)
                {
                    var (name, a, b) = spans[k];
                    int seed = 1234 + 7 * k;
                    if (k > 0) sb.Append(',');
                    sb.Append("{\"name\":\"").Append(name).Append("\",\"a\":[").Append(F(a.X)).Append(',').Append(F(a.Z)).Append("],\"b\":[")
                      .Append(F(b.X)).Append(',').Append(F(b.Z)).Append("],\"arms\":{");
                    for (int arm = 0; arm < 2; arm++)
                    {
                        List<AerialMath.SpanStrand> ends = arm == 0 ? PlantedStrands(a, ins, b, ins, seed, 3) : AerialMath.SpanStrands(a, ins, b, ins, seed, 3, w);
                        List<List<P2>> curves = AerialMath.SpanStrandCurves(ends, a, b, 0.06, false, 0, 0);
                        double ds = arm == 0 ? 1.0 : CableScaleOf(look, w);
                        if (arm > 0) sb.Append(',');
                        sb.Append(arm == 0 ? "\"planted\":{" : "\"production\":{");
                        sb.Append("\"rest\":").Append(Frame(ends, curves, a, b, w, ds, seed, double.NaN, arm == 0));
                        sb.Append(",\"sway_f0\":").Append(Frame(ends, curves, a, b, w, ds, seed, 5000.0, arm == 0));
                        sb.Append(",\"sway_f2\":").Append(Frame(ends, curves, a, b, w, ds, seed, 5000.0 + 2.0 / 60, arm == 0));
                        sb.Append('}');
                    }
                    sb.Append("}}");
                }
                sb.Append(']');
                // fallen: the capture's cut span (masts 112 and 122, cut in the middle) and a north-south cut, both halves' anchor at 112
                var falls = new (string name, P2 basePt, P2 brk, P2 other)[]
                {
                    ("ew_west_mast", new P2(112.5, 152.5), new P2(117.5, 152.5), new P2(122.5, 152.5)),
                    ("ew_east_mast", new P2(122.5, 152.5), new P2(117.5, 152.5), new P2(112.5, 152.5)),
                    ("ns_fall_south", new P2(112.5, 152.5), new P2(112.5, 147.5), new P2(112.5, 142.5)),
                    ("ns_fall_north", new P2(112.5, 152.5), new P2(112.5, 157.5), new P2(112.5, 162.5)),
                };
                sb.Append(",\"fallen\":[");
                for (int k = 0; k < falls.Length; k++)
                {
                    var (name, bp, brk, other) = falls[k];
                    var tips = ins.Select(o => new P2(bp.X + o.X, bp.Z + o.Z)).ToList();
                    double len = P2.Dist(bp, brk) * 1.05;
                    int nProd = AerialMath.SpanStrands(bp, ins, other, ins, 0, 3, w).Count;
                    if (k > 0) sb.Append(',');
                    sb.Append("{\"name\":\"").Append(name).Append("\",\"base\":[").Append(F(bp.X)).Append(',').Append(F(bp.Z)).Append("],\"seeds\":[");
                    for (int seed = 1; seed <= 6; seed++)
                    {
                        if (seed > 1) sb.Append(',');
                        List<FallenLay> old = AerialMath.LayFallenStrands(tips, bp, brk, len, seed * 131, 3, (x, z) => true);
                        List<FallenLay> now = AerialMath.LayFallenStrands(tips, bp, brk, len, seed * 131, nProd, (x, z) => true, w, body);
                        sb.Append("{\"planted\":").Append(Lays(old, bp, null, fw)).Append(",\"production\":").Append(Lays(now, bp, body, fw)).Append('}');
                    }
                    sb.Append("]}");
                }
                sb.Append(']');
                // the cut end's tip
                sb.Append(",\"fray\":{\"tex\":\"").Append(AerialMath.FrayTexFor(look)).Append("\",\"height\":").Append(F(AerialMath.FrayTipHeight(fw, look)))
                  .Append(",\"band\":").Append(F(AerialMath.FrayBandFrac(look))).Append('}');
                // the dead cut end's tip (the ground layer draws it; the look of 2026-12-15 judged its orange blobs)
                sb.Append(",\"frayDead\":{\"tex\":\"").Append(AerialMath.FrayTexFor(look, false)).Append("\",\"height\":").Append(F(AerialMath.FrayTipHeight(fw, look, false)))
                  .Append(",\"band\":").Append(F(AerialMath.FrayBandFrac(look, false))).Append('}');
                // the cable texels: the source strand art and the remade cable, each column's mean alpha profile and the opaque texels' colour
                string rel = AerialMath.SpanCableRel(look);
                string png = tex == null ? null : Path.Combine(tex, "RimMandrake", "GimmeSomeSlack", rel.Replace('/', Path.DirectorySeparatorChar) + ".png");
                sb.Append(",\"cable\":{\"src\":\"").Append(rel).Append('"');
                if (png != null && File.Exists(png))
                {
                    PngAlpha p = PngAlpha.Read(png);
                    byte[] o = AerialMath.CableTexels(p.Pixels, p.W, p.H, AerialMath.CableIsSteel(look), AerialMath.CableFeatherShare(w), out int h2);
                    sb.Append(",\"h\":").Append(p.H).Append(",\"h2\":").Append(h2).Append(",\"drawScale\":").Append(F(AerialMath.CableDrawScaleFor(p.H, h2)))
                      .Append(",\"srcProfile\":").Append(Profile(p.Pixels, p.W, p.H)).Append(",\"profile\":").Append(Profile(o, p.W, h2))
                      .Append(",\"srcRgb\":").Append(Rgb(p.Pixels)).Append(",\"rgb\":").Append(Rgb(o));
                }
                else sb.Append(",\"missing\":\"").Append((png ?? "no --textures").Replace("\\", "/")).Append('"');
                sb.Append("}}");
            }
            sb.Append("}}");
            File.WriteAllText(path, sb.ToString());
            Console.WriteLine("look dump written to " + path);
            return 0;
        }

        private static string Profile(byte[] px, int w, int h)
        {
            var r = new List<string>(h);
            for (int y = 0; y < h; y++)
            {
                double s = 0;
                for (int x = 0; x < w; x++) s += px[(y * w + x) * 4 + 3];
                r.Add(F(s / w / 255.0));
            }
            return "[" + string.Join(",", r) + "]";
        }

        /// <summary>Every texel with alpha over 200, as [r,g,b] means: the colour a reader sees.</summary>
        private static string Rgb(byte[] px)
        {
            double r = 0, g = 0, b = 0;
            int n = 0;
            var samples = new List<string>();
            for (int i = 0; i + 3 < px.Length; i += 4)
                if (px[i + 3] > 200)
                {
                    r += px[i]; g += px[i + 1]; b += px[i + 2]; n++;
                    if (n % 97 == 0) samples.Add("[" + px[i] + "," + px[i + 1] + "," + px[i + 2] + "]");
                }
            return n == 0 ? "null" : "{\"mean\":[" + F(r / n) + "," + F(g / n) + "," + F(b / n) + "],\"n\":" + n + ",\"samples\":[" + string.Join(",", samples) + "]}";
        }
    }
}
