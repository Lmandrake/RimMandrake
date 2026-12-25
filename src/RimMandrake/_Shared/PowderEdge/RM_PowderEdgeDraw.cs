using System;
using System.Collections.Generic;
using System.Diagnostics;
using UnityEngine;
using Verse;

namespace RimMandrake.Shared.PowderEdge
{
    /// <summary>
    /// Draws the edge of RM_PowderEdgeKernel: cuts a four-cornered picture at the edge (the picture thins out over the last
    /// grains above it: the feather), lays the contact shadow on what is left of it, and lays the thing's own shade on the
    /// powder at its foot; the real ground shows under the cut. The caller owns the lists (a section's submeshes, or a mesh
    /// it draws each frame); this file makes the triangles, the materials and the "where is the picture solid" masks.
    ///
    /// Cost: one cut is Columns(width) columns (12 to a cell, up to 30 on a small thing, 64 at most); an upright picture is
    /// strips with shared corners, a turned one is clipped column by column. A mask is read from
    /// the graphics card once for each picture (kept, MaxMasks at most). `cuts` and `ticks` count the work for the
    /// probes of the mods that use it.
    /// </summary>
    [StaticConstructorOnStartup]
    internal static class RM_PowderEdgeDraw
    {
        private const int P = RM_PowderEdgeKernel.MaxPoints, C = RM_PowderEdgeKernel.MaxCorners;
        private static readonly double[] xs = new double[P], zs = new double[P], thick = new double[P], full = new double[P], foot = new double[P], contact = new double[P],
            lo = new double[P], hi = new double[P];
        private static readonly bool[] cov = new bool[P];
        private static readonly double[] colX = new double[P * C], colZ = new double[P * C];
        private static readonly int[] counts = new int[P];
        private static readonly double[] s1 = new double[C], s2 = new double[C], s3 = new double[C], s4 = new double[C];
        private static readonly double[] q4x = new double[4], q4z = new double[4];

        /// <summary>Cuts made, masks read and the time spent in Cut since the game started (Stopwatch ticks).</summary>
        public static long cuts, masksRead, ticks;
        /// <summary>The highest point of the last cut's edge where the picture stands on it (map z): a sun shadow starts above it.</summary>
        public static float lastTop;
        public static double MsPerCut { get { return cuts == 0 ? 0.0 : ticks * 1000.0 / Stopwatch.Frequency / cuts; } }
        public static int MaskCount { get { return masks.Count; } }

        /// <summary>Lists a part of the edge is written to (verts, uvs and tris always; colors when the mesh carries them).</summary>
        public sealed class Sink
        {
            public List<Vector3> verts;
            public List<Vector3> uvs;
            public List<Color32> colors;
            public List<int> tris;
            /// <summary>The part takes the picture's own corner colours (a plant sways by them), not white.</summary>
            public bool keepColour;

            public void Use(List<Vector3> v, List<Vector3> u, List<Color32> c, List<int> t, bool keep = false) { verts = v; uvs = u; colors = c; tris = t; keepColour = keep; }
        }

        /// <summary>A picture as laid on the map: four corners in order round it, with what each carries.</summary>
        public struct Picture
        {
            public Vector3 v0, v1, v2, v3;
            public Vector3 uv0, uv1, uv2, uv3;
            public Color32 c0, c1, c2, c3;
        }

        // ── masks: where a picture is solid ──

        private struct MaskKey : IEquatable<MaskKey>
        {
            public int tex, u0, v0, u1, v1;
            public bool Equals(MaskKey o) { return tex == o.tex && u0 == o.u0 && v0 == o.v0 && u1 == o.u1 && v1 == o.v1; }
            public override bool Equals(object o) { return o is MaskKey && Equals((MaskKey)o); }
            public override int GetHashCode() { unchecked { return ((((tex * 397) ^ u0) * 397 ^ v0) * 397 ^ u1) * 397 ^ v1; } }
        }

        private const int MaskSize = 64;
        /// <summary>The most masks kept; when more pictures than this were cut, all are dropped and read again as needed
        /// (a mask is 4 kB; the danger guarded is a mod list with thousands of pictures growing the store for ever).</summary>
        private const int MaxMasks = 1500;
        private sealed class Mask
        {
            public bool[] at;
            public float u0, v0, u1, v1;      // the solid part's reach, as shares of the read frame
        }
        private static readonly Dictionary<MaskKey, Mask> masks = new Dictionary<MaskKey, Mask>();
        private static Texture2D readBack;

        private static Mask MaskOf(Texture tex, float uMin, float vMin, float uMax, float vMax)
        {
            if (tex == null || uMax - uMin < 1e-5f || vMax - vMin < 1e-5f) return null;
            MaskKey key = new MaskKey { tex = tex.GetInstanceID(), u0 = Mathf.RoundToInt(uMin * 8192f), v0 = Mathf.RoundToInt(vMin * 8192f),
                                        u1 = Mathf.RoundToInt(uMax * 8192f), v1 = Mathf.RoundToInt(vMax * 8192f) };
            Mask m;
            if (masks.TryGetValue(key, out m)) return m;
            if (masks.Count >= MaxMasks) masks.Clear();
            RenderTexture prev = RenderTexture.active;
            RenderTexture rt = RenderTexture.GetTemporary(MaskSize, MaskSize, 0, RenderTextureFormat.ARGB32);
            try
            {
                Graphics.Blit(tex, rt, new Vector2(uMax - uMin, vMax - vMin), new Vector2(uMin, vMin));
                RenderTexture.active = rt;
                if (readBack == null) readBack = new Texture2D(MaskSize, MaskSize, TextureFormat.RGBA32, false);
                readBack.ReadPixels(new Rect(0, 0, MaskSize, MaskSize), 0, 0, false);
                Color32[] px = readBack.GetPixels32();
                m = new Mask { at = new bool[MaskSize * MaskSize] };
                int iMin = MaskSize, iMax = -1, jMin = MaskSize, jMax = -1;
                for (int i = 0; i < m.at.Length; i++)
                {
                    if (px[i].a <= 90) continue;
                    m.at[i] = true;
                    int a = i % MaskSize, b = i / MaskSize;
                    if (a < iMin) iMin = a;
                    if (a > iMax) iMax = a;
                    if (b < jMin) jMin = b;
                    if (b > jMax) jMax = b;
                }
                if (iMax < 0) m = null;      // a picture with no solid part read: treat it as all solid
                else { m.u0 = iMin / (float)MaskSize; m.u1 = (iMax + 1) / (float)MaskSize; m.v0 = jMin / (float)MaskSize; m.v1 = (jMax + 1) / (float)MaskSize; }
            }
            catch (Exception e)
            {
                m = null;
                Log.WarningOnce("[RM powder edge] could not read where a picture is solid (every picture is taken as solid): " + e.Message, 0x51ED6E);
            }
            finally
            {
                RenderTexture.active = prev;
                RenderTexture.ReleaseTemporary(rt);
            }
            masks[key] = m;
            masksRead++;
            return m;
        }

        /// <summary>The mask of a picture as text, 32 by 16, the top row first (the live checks read it).</summary>
        public static string MaskText(Texture tex)
        {
            Mask m = MaskOf(tex, 0f, 0f, 1f, 1f);
            if (m == null) return "no mask";
            System.Text.StringBuilder sb = new System.Text.StringBuilder();
            for (int j = 15; j >= 0; j--)
            {
                for (int i = 0; i < 32; i++) sb.Append(m.at[(j * 4 + 2) * MaskSize + i * 2 + 1] ? '#' : '.');
                sb.Append('/');
            }
            return sb.ToString();
        }

        /// <summary>The picture's own frame: a point of the map as shares (s, t) along its sides v0-v1 and v0-v3.</summary>
        private sealed class Frame : RM_PowderEdgeKernel.IOpaque
        {
            public Picture p;
            public double e1x, e1z, e3x, e3z, det;
            public Mask mask;
            public bool upright;         // its sides run along x and z
            public float uMin, vMin, uW, vH;

            public bool Set(ref Picture pic)
            {
                p = pic;
                mask = null;
                e1x = p.v1.x - p.v0.x; e1z = p.v1.z - p.v0.z; e3x = p.v3.x - p.v0.x; e3z = p.v3.z - p.v0.z;
                det = e1x * e3z - e1z * e3x;
                upright = Math.Abs(p.v0.x - p.v1.x) < 1e-5f && Math.Abs(p.v2.x - p.v3.x) < 1e-5f && Math.Abs(p.v0.z - p.v3.z) < 1e-5f && Math.Abs(p.v1.z - p.v2.z) < 1e-5f;
                return Math.Abs(det) > 1e-9;
            }

            public void ST(double x, double z, out float s, out float t)
            {
                double dx = x - p.v0.x, dz = z - p.v0.z;
                s = (float)((dx * e3z - dz * e3x) / det);
                t = (float)((e1x * dz - e1z * dx) / det);
            }

            public bool At(double x, double z)
            {
                float s, t;
                ST(x, z, out s, out t);
                if (!(s >= 0f && s <= 1f && t >= 0f && t <= 1f)) return false;     // not a number (a picture with no area): no
                if (mask == null) return true;
                float u = p.uv0.x + (p.uv1.x - p.uv0.x) * s + (p.uv3.x - p.uv0.x) * t;
                float v = p.uv0.y + (p.uv1.y - p.uv0.y) * s + (p.uv3.y - p.uv0.y) * t;
                int i = (int)((u - uMin) / uW * MaskSize), j = (int)((v - vMin) / vH * MaskSize);
                if (i < 0) i = 0; else if (i >= MaskSize) i = MaskSize - 1;
                if (j < 0) j = 0; else if (j >= MaskSize) j = MaskSize - 1;
                return mask.at[j * MaskSize + i];
            }

            /// <summary>How wide the solid part reaches along x, and its highest point (all of the picture without a mask).</summary>
            public void Reach(out double width, out double top)
            {
                double x0 = double.MaxValue, x1 = double.MinValue;
                top = double.MinValue;
                double a = p.uv1.x - p.uv0.x, b = p.uv3.x - p.uv0.x, c = p.uv1.y - p.uv0.y, d = p.uv3.y - p.uv0.y, k = a * d - b * c;
                bool all = mask == null || Math.Abs(k) < 1e-12;
                for (int i = 0; i < 4; i++)
                {
                    double s = i == 1 || i == 2 ? 1.0 : 0.0, t = i >= 2 ? 1.0 : 0.0;
                    if (!all)
                    {
                        double u = uMin + uW * (i < 2 ? mask.u0 : mask.u1) - p.uv0.x, v = vMin + vH * (i == 1 || i == 2 ? mask.v1 : mask.v0) - p.uv0.y;
                        s = (u * d - v * b) / k; t = (a * v - c * u) / k;
                    }
                    double x = p.v0.x + e1x * s + e3x * t, z = p.v0.z + e1z * s + e3z * t;
                    if (x < x0) x0 = x;
                    if (x > x1) x1 = x;
                    if (z > top) top = z;
                }
                width = x1 - x0;
            }

            public Vector3 Pos(double x, double z, float s, float t, float lift)
            {
                return new Vector3((float)x, p.v0.y + (p.v1.y - p.v0.y) * s + (p.v3.y - p.v0.y) * t + lift, (float)z);
            }

            public Vector3 UV(float s, float t) { return p.uv0 + (p.uv1 - p.uv0) * s + (p.uv3 - p.uv0) * t; }

            public Color32 Col(float s, float t)
            {
                return Color32.LerpUnclamped(Color32.LerpUnclamped(p.c0, p.c1, s), Color32.LerpUnclamped(p.c3, p.c2, s), t);
            }
        }

        private static readonly Frame frame = new Frame();
        private static readonly Color32 White = new Color32(255, 255, 255, 255);

        /// <summary>What an edge is drawn into. Only body is needed: a part whose sink is null is left out.</summary>
        public struct Parts
        {
            /// <summary>What is left of the picture; drawn with the picture's own material.</summary>
            public Sink body;
            /// <summary>The last grains above the edge, where the picture thins out: FeatherMaterial. Null: the cut is sharp.</summary>
            public Sink feather;
            /// <summary>The contact shadow on the picture: ShadowMaterial.</summary>
            public Sink shadow;
            /// <summary>The shade on the powder at the thing's foot: FootMaterial, laid at height footY; must carry colours.</summary>
            public Sink foot;
            /// <summary>How far above the picture the shadow is laid (its highest band at 0.8 * lift).</summary>
            public float lift;
            public float footY;
        }

        /// <summary>
        /// Cuts the picture at the edge whose level line is r.z0 (r.xLeft, r.xRight, r.solidWidth and r.zTop are set here from
        /// the picture). maskTex: the picture's texture, or null to take the whole frame as solid. Returns false when nothing
        /// of the picture is left.
        /// </summary>
        public static bool Cut(ref Picture pic, ref RM_PowderEdgeKernel.Request r, Texture maskTex, ref Parts parts)
        {
            long t0 = Stopwatch.GetTimestamp();
            try
            {
                lastTop = float.MinValue;
                if (!frame.Set(ref pic)) return false;
                r.xLeft = Mathf.Min(Mathf.Min(pic.v0.x, pic.v1.x), Mathf.Min(pic.v2.x, pic.v3.x));
                r.xRight = Mathf.Max(Mathf.Max(pic.v0.x, pic.v1.x), Mathf.Max(pic.v2.x, pic.v3.x));
                double zMin = Mathf.Min(Mathf.Min(pic.v0.z, pic.v1.z), Mathf.Min(pic.v2.z, pic.v3.z));
                double zMax = Mathf.Max(Mathf.Max(pic.v0.z, pic.v1.z), Mathf.Max(pic.v2.z, pic.v3.z));
                ReadMask(ref pic, maskTex);
                frame.Reach(out r.solidWidth, out r.zTop);
                int points = RM_PowderEdgeKernel.BuildEdge(ref r, frame, xs, zs, thick, cov, full);
                for (int i = 0; i < points; i++) if (thick[i] > 0.9 && zs[i] > lastTop) lastTop = (float)zs[i];
                if (!frame.upright)
                {
                    q4x[0] = pic.v0.x; q4x[1] = pic.v1.x; q4x[2] = pic.v2.x; q4x[3] = pic.v3.x;
                    q4z[0] = pic.v0.z; q4z[1] = pic.v1.z; q4z[2] = pic.v2.z; q4z[3] = pic.v3.z;
                    // ClipHalf keeps the inside whichever way round the corners run
                    RM_PowderEdgeKernel.CutAbove(q4x, q4z, xs, zs, points, colX, colZ, counts, s1, s2, s3, s4);
                }
                double thin = parts.feather == null ? 0.0 : Math.Max(RM_PowderEdgeKernel.FeatherLeast, RM_PowderEdgeKernel.Feather * r.share);
                for (int i = 0; i < points; i++) { lo[i] = zs[i] + thin; hi[i] = zMax + 1.0; }
                bool any = Band(parts.body, points, zMin, zMax, 0f, true);
                if (parts.feather != null)
                {
                    for (int i = 0; i < points; i++) hi[i] = zs[i] + thin;
                    for (int b = 0; b < RM_PowderEdgeKernel.FeatherSteps; b++)
                    {
                        // FeatherSteps + 1 steps from nothing to the whole picture: the lowest shows nothing
                        for (int i = 0; i < points; i++) lo[i] = zs[i] + thin * (b + 0.5) / RM_PowderEdgeKernel.FeatherSteps;
                        any |= Band(parts.feather, points, zMin, zMax, 0f, true);
                    }
                }
                if (any && parts.shadow != null)
                {
                    double high = RM_PowderEdgeKernel.Styles[r.style].shadow * Math.Max(RM_PowderEdgeKernel.FootLeastShare, r.share);
                    for (int i = 0; i < points; i++) lo[i] = zs[i];
                    for (int b = 0; b < RM_PowderEdgeKernel.ShadowSteps; b++)
                    {
                        for (int i = 0; i < points; i++) hi[i] = zs[i] + high * (b + 1) / RM_PowderEdgeKernel.ShadowSteps * thick[i];
                        Band(parts.shadow, points, zMin, zMax, parts.lift * (0.4f + 0.4f * b / (RM_PowderEdgeKernel.ShadowSteps - 1)), parts.shadow.keepColour);
                    }
                }
                if (any && parts.foot != null) Foot(ref r, points, thin, ref parts);
                cuts++;
                return any;
            }
            finally
            {
                ticks += Stopwatch.GetTimestamp() - t0;
            }
        }

        /// <summary>The part of the picture between the lines lo and hi, column by column.</summary>
        private static bool Band(Sink sink, int points, double zMin, double zMax, float lift, bool colour)
        {
            bool any = false;
            if (!frame.upright)
            {
                for (int c = 0; c + 1 < points; c++)
                {
                    int m = counts[c];
                    if (m < 3) continue;
                    for (int k = 0; k < m; k++) { s3[k] = colX[c * C + k]; s4[k] = colZ[c * C + k]; }
                    double x0 = xs[c], dx = xs[c + 1] - x0, dz = lo[c + 1] - lo[c];
                    m = RM_PowderEdgeKernel.ClipHalf(s3, s4, m, -dz, dx, x0 * dz - lo[c] * dx, s1, s2);      // above lo
                    if (m < 3) continue;
                    if (hi[c] < zMax || hi[c + 1] < zMax)
                    {
                        dz = hi[c + 1] - hi[c];
                        m = RM_PowderEdgeKernel.ClipHalf(s1, s2, m, dz, -dx, hi[c] * dx - x0 * dz, s3, s4);  // below hi
                        if (m < 3) continue;
                        Fan(sink, s3, s4, m, lift, colour);
                    }
                    else Fan(sink, s1, s2, m, lift, colour);
                    any = true;
                }
                return any;
            }
            // an upright picture: one strip, its corners shared from column to column
            bool open = false;
            for (int i = 0; i < points; i++) { lo[i] = Math.Min(zMax, Math.Max(zMin, lo[i])); hi[i] = Math.Min(zMax, Math.Max(lo[i], hi[i])); }
            for (int c = 0; c + 1 < points; c++)
            {
                if (hi[c] - lo[c] < 1e-6 && hi[c + 1] - lo[c + 1] < 1e-6) { open = false; continue; }
                if (!open) Pair(sink, c, lift, colour);
                Pair(sink, c + 1, lift, colour);
                open = any = true;
                int n = sink.verts.Count;
                sink.tris.Add(n - 4); sink.tris.Add(n - 3); sink.tris.Add(n - 1);
                sink.tris.Add(n - 4); sink.tris.Add(n - 1); sink.tris.Add(n - 2);
            }
            return any;
        }

        private static void Pair(Sink sink, int i, float lift, bool colour)
        {
            Corner(sink, xs[i], lo[i], lift, colour);
            Corner(sink, xs[i], hi[i], lift, colour);
        }

        private static void Corner(Sink sink, double x, double z, float lift, bool colour)
        {
            float s, t;
            frame.ST(x, z, out s, out t);
            sink.verts.Add(frame.Pos(x, z, s, t, lift));
            sink.uvs.Add(frame.UV(s, t));
            if (sink.colors != null) sink.colors.Add(colour ? frame.Col(s, t) : White);
        }

        /// <summary>How much of the light is left on the powder where the thing touches it, for sand and ash, and for snow.</summary>
        private static readonly Color FootSand = new Color(0.66f, 0.63f, 0.60f), FootSnow = new Color(0.68f, 0.73f, 0.84f);
        // the rows of the foot shade: how far down (shares of its reach), and how dark (shares of the full shade)
        private static readonly double[] footDown = { 0.0, 0.35, 0.68, 1.0 }, footDark = { 1.0, 0.52, 0.16, 0.0 };
        private const int ContactRows = 5;
        private const double ContactRow = 0.024;

        /// <summary>The shade on the powder at the foot: one soft strip in the way of the game's own shade at walls. It lies
        /// only where the thing touches the powder (the nearer its solid part comes to the edge, the darker), runs out toward
        /// open ends, and comes up under the thing, so that no lit line is left between the two. The game draws it after the
        /// feather, so it is darkest at the edge and not above it (a feather it covered was darkened twice: an inked rim).</summary>
        private static void Foot(ref RM_PowderEdgeKernel.Request r, int points, double thin, ref Parts parts)
        {
            double reach = r.calm ? RM_PowderEdgeKernel.FootCalm : RM_PowderEdgeKernel.Foot * Math.Max(RM_PowderEdgeKernel.FootLeastShare, r.share);
            double step = xs[1] - xs[0];
            int near = Math.Max(1, (int)(0.5 * reach / step + 0.5));
            for (int i = 0; i < points; i++)
            {
                double sum = 0.0, all = 0.0;
                for (int k = 0; k < ContactRows; k++)
                {
                    double w = ContactRows - k;
                    all += w;
                    if (r.calm || frame.At(xs[i], zs[i] + thin + ContactRow * k)) sum += w;
                }
                contact[i] = sum / all;
            }
            for (int i = 0; i < points; i++)
            {
                double sum = 0.0, all = 0.0;
                for (int j = i - near; j <= i + near; j++)
                {
                    double w = near + 1 - Math.Abs(j - i);
                    all += w;
                    if (j < 0 ? r.continuesLeft : j >= points ? r.continuesRight : true) sum += w * (j < 0 ? contact[0] : j >= points ? contact[points - 1] : contact[j]);
                }
                foot[i] = sum / all;
                // the ends of the strip are where the picture ends: nothing may stop short there
                double end = Math.Min(r.continuesLeft ? 1.0 : (xs[i] - xs[0]) / (near * step), r.continuesRight ? 1.0 : (xs[points - 1] - xs[i]) / (near * step));
                if (end < 1.0) foot[i] *= end;
            }
            Sink sink = parts.foot;
            Color full = r.style == RM_PowderEdgeKernel.Snow ? FootSnow : FootSand;
            const int Rows = 5;
            bool open = false;
            for (int c = 0; c + 1 < points; c++)
            {
                if (foot[c] <= 0.004 && foot[c + 1] <= 0.004) { open = false; continue; }
                for (int e = open ? 1 : 0; e < 2; e++)
                {
                    int i = c + e;
                    for (int k = 0; k < Rows; k++)
                    {
                        double z = k == 0 ? zs[i] + (thin > 0.0 ? thin : 0.4 * reach) : zs[i] - reach * footDown[k - 1];
                        float dark = k == 0 ? 0f : (float)(footDark[k - 1] * foot[i]);
                        sink.verts.Add(new Vector3((float)xs[i], parts.footY, (float)z));
                        sink.uvs.Add(Vector3.zero);
                        if (sink.colors != null) sink.colors.Add((Color32)Color.Lerp(Color.white, full, dark));
                    }
                }
                open = true;
                int n = sink.verts.Count, a = n - 2 * Rows, b = n - Rows;
                for (int k = 0; k + 1 < Rows; k++)
                {
                    sink.tris.Add(a + k); sink.tris.Add(b + k); sink.tris.Add(b + k + 1);
                    sink.tris.Add(a + k); sink.tris.Add(b + k + 1); sink.tris.Add(a + k + 1);
                }
            }
        }

        /// <summary>
        /// Makes the box a sun shadow starts from small enough to lie behind the solid part of the picture cut last: the game
        /// draws the box itself black and counts on the thing to hide it, and a cut thing stands lower on it (between the
        /// leaves of a plant it showed). bottom: the lowest z the box may have. False: no part of the picture hides a box.
        /// </summary>
        public static bool HideBox(ref float centreZ, float centreX, ref float wide, ref float deep, float bottom)
        {
            float bestW = 0f, bestD = 0f;
            for (int a = 0; a < 5; a++)
            {
                float w = wide * (1f - 0.2f * a);
                for (int b = 0; b < 6; b++)
                {
                    float d = deep * (1f - 0.17f * b);
                    if (w * d <= bestW * bestD) break;
                    bool hid = true;
                    for (int i = 0; i < 13 && hid; i++)
                        for (int j = 0; j < 6 && hid; j++) hid = frame.At(centreX + (w + 0.03f) * (i / 12f - 0.5f), bottom + 0.01f + (d + 0.02f) * j / 5f);
                    if (hid) { bestW = w; bestD = d; break; }
                }
            }
            if (bestW <= 0f) return false;
            wide = bestW; deep = bestD; centreZ = bottom + bestD * 0.5f;
            return true;
        }

        /// <summary>Takes note of a picture that is cut at a level line, for HideBox.</summary>
        public static bool Look(ref Picture pic, Texture maskTex)
        {
            if (!frame.Set(ref pic)) return false;
            ReadMask(ref pic, maskTex);
            return true;
        }

        private static void ReadMask(ref Picture pic, Texture maskTex)
        {
            frame.mask = null;
            if (maskTex == null) return;
            frame.uMin = Mathf.Min(Mathf.Min(pic.uv0.x, pic.uv1.x), Mathf.Min(pic.uv2.x, pic.uv3.x));
            frame.vMin = Mathf.Min(Mathf.Min(pic.uv0.y, pic.uv1.y), Mathf.Min(pic.uv2.y, pic.uv3.y));
            float uMax = Mathf.Max(Mathf.Max(pic.uv0.x, pic.uv1.x), Mathf.Max(pic.uv2.x, pic.uv3.x));
            float vMax = Mathf.Max(Mathf.Max(pic.uv0.y, pic.uv1.y), Mathf.Max(pic.uv2.y, pic.uv3.y));
            frame.uW = uMax - frame.uMin; frame.vH = vMax - frame.vMin;
            frame.mask = MaskOf(maskTex, frame.uMin, frame.vMin, uMax, vMax);
        }

        private static void Fan(Sink sink, double[] px, double[] pz, int count, float lift, bool colour)
        {
            int i0 = sink.verts.Count;
            for (int k = 0; k < count; k++)
            {
                double x = px[k], z = pz[k];
                float s, t;
                frame.ST(x, z, out s, out t);
                sink.verts.Add(frame.Pos(x, z, s, t, lift));
                sink.uvs.Add(frame.UV(s, t));
                if (sink.colors != null) sink.colors.Add(colour ? frame.Col(s, t) : White);
            }
            // a picture laid the other way round (mirrored) is turned, or its back would face the camera and not be drawn
            int near = frame.det < 0.0 ? 0 : 1;
            for (int k = 1; k + 1 < count; k++) { sink.tris.Add(i0); sink.tris.Add(i0 + k + near); sink.tris.Add(i0 + k + 1 - near); }
        }

        // ── materials ──

        private static readonly Dictionary<long, Material> shadowMats = new Dictionary<long, Material>();
        private static readonly Color SandShadow = new Color(0.08f, 0.065f, 0.05f, RM_PowderEdgeKernel.ShadowAlpha);
        private static readonly Color SnowShadow = new Color(0.10f, 0.13f, 0.22f, RM_PowderEdgeKernel.ShadowAlpha);

        private static bool Sways(Material body) { return body.shader == ShaderDatabase.CutoutPlant || body.shader == ShaderDatabase.TransparentPlant; }

        private static Material Copy(Material body, string name, Color color)
        {
            bool sways = Sways(body);
            Material m = new Material(sways ? ShaderDatabase.TransparentPlant : ShaderDatabase.Transparent) { name = name, mainTexture = body.mainTexture, color = color };
            // a linked building picks its tile of a sheet through the material, not through the corners
            m.mainTextureScale = body.mainTextureScale;
            m.mainTextureOffset = body.mainTextureOffset;
            if (sways) WindManager.Notify_PlantMaterialCreated(m);      // it bends with the plant it lies on
            return m;
        }

        /// <summary>The contact shadow's material for a picture's material: the same picture, dark and thin.</summary>
        public static Material ShadowMaterial(Material body, int style)
        {
            if (body == null) return null;
            long key = ((long)body.GetInstanceID() << 2) | (uint)style;
            Material m;
            if (shadowMats.TryGetValue(key, out m) && (m != null || body.mainTexture == null)) return m;
            Color c = style == RM_PowderEdgeKernel.Snow ? SnowShadow : SandShadow;
            if (Sways(body)) c.a *= 0.55f;      // on the dark green of plants the full shadow reads as an inked line
            m = body.mainTexture == null ? null : Copy(body, "RM_PowderEdgeShadow", c);
            shadowMats[key] = m;
            return m;
        }

        private static readonly Dictionary<int, Material> featherMats = new Dictionary<int, Material>();

        /// <summary>The material of the grains where the picture thins out: the same picture, partly clear. Null (the cut stays
        /// sharp) for a shader that paints with a second picture (a plain copy would show its bare colours) and for a plant (the plants'
        /// clear shader draws the copy solid).</summary>
        public static Material FeatherMaterial(Material body)
        {
            if (body == null || body.mainTexture == null) return null;
            if (body.shader != ShaderDatabase.Cutout && body.shader != ShaderDatabase.Transparent) return null;
            Material m;
            if (featherMats.TryGetValue(body.GetInstanceID(), out m) && m != null) return m;
            Color c = body.color;
            c.a *= RM_PowderEdgeKernel.FeatherAlpha;
            m = Copy(body, "RM_PowderEdgeFeather", c);
            featherMats[body.GetInstanceID()] = m;
            return m;
        }

        /// <summary>The material of the shade on the powder: the game's own for the shade at walls (its corner colours darken
        /// what lies under it), so a foot sink must carry colours.</summary>
        public static Material FootMaterial { get { return MatBases.EdgeShadow; } }

        public static string State()
        {
            return "cuts=" + cuts + " msPerCut=" + MsPerCut.ToString("F4") + " masks=" + masks.Count + " masksRead=" + masksRead
                + " shadowMats=" + shadowMats.Count + " featherMats=" + featherMats.Count;
        }
    }
}
