using System;
using System.Collections.Generic;

namespace RimMandrake.PaintedClothes
{
    // The program that takes the thick black outline off a drawn garment. Plain arithmetic on arrays, so that it runs on a
    // worker thread and in the offline test. Its twin is src/RimMandrake/Utils/clothes/unline.py; selftest_painted_clothes.py
    // holds the two together.
    //   1. The drawn line: dark pixels at the edge tell how thick (Width) and how dark it is. No dark edge = no drawn outline,
    //      and the picture stays as it is.
    //   2. Every dark stroke of that thickness, at the edge or inside, takes the colour of the cloth beside it. A dark part that
    //      is thicker (a strap, a boot) stays.
    //   3. An inner stroke comes back as a soft fold. The flat drawing gets a round shade: light from the upper left.
    // The outline of the garment stays where it was.
    public sealed class Picture
    {
        public int W, H;
        public byte[] Rgba;                          // row 0 is the TOP row
        public Picture(int w, int h, byte[] rgba) { W = w; H = h; Rgba = rgba; }
    }

    public static class Unline
    {
        private const float Dark = 72f;              // no drawn line is brighter than this
        private const float Far = 1e12f;

        public struct Result { public Picture Image, Mask; public float Width; }

        // The size the work is done at: twice a small drawing, never more than 512.
        public static int WorkSize(int side) => side >= 512 ? side : Math.Min(512, side * 2);

        // fold: how dark a drawn inner line stays. round: how much round shade the flat drawing gets. mask may be null.
        public static Result Run(Picture source, Picture mask, float fold, float round)
        {
            int big = Math.Max(source.W, source.H), size = WorkSize(big);
            int w = Math.Max(1, source.W * size / big), h = Math.Max(1, source.H * size / big), n = w * h;
            float k = size / 512f;
            float[][] a = Upscale(source, w, h, premultiply: true);
            var inside = new bool[n]; var lum = new float[n];
            for (int i = 0; i < n; i++)
            {
                inside[i] = a[3][i] > 127f;
                lum[i] = .299f * a[0][i] + .587f * a[1][i] + .114f * a[2][i];
            }
            float[] dist = Distance(Not(inside), w, h, out _);
            float width = LineWidth(lum, inside, dist, w, h, out float top);
            if (width <= 0f) return new Result { Image = source, Mask = mask, Width = 0f };

            var dark = new bool[n];
            for (int i = 0; i < n; i++) dark[i] = inside[i] && lum[i] <= top;
            var notDarkInside = new bool[n]; var notDark = new bool[n];
            for (int i = 0; i < n; i++) { notDark[i] = !dark[i]; notDarkInside[i] = !dark[i] && inside[i]; }
            float[] deepIn = Distance(notDarkInside, w, h, out _), deep = Distance(notDark, w, h, out _);
            var blob = new bool[n];
            float thick = Math.Max(1.05f * width, 5f * k);
            for (int i = 0; i < n; i++) blob[i] = deepIn[i] > thick && deep[i] > .8f * width;
            float[] toBlob = Distance(blob, w, h, out _);
            var line = new bool[n]; var part = new bool[n];
            for (int i = 0; i < n; i++)
            {
                part[i] = toBlob[i] <= 1.05f * width;
                line[i] = dark[i] && (!part[i] || dist[i] <= width);
            }
            float ramp = 5f * k;                      // the drawn line fades over one source pixel: that grey is no cloth colour
            float[] toLine = Distance(line, w, h, out _);
            var cloth = new bool[n]; bool any = false;
            for (int i = 0; i < n; i++)
            {
                line[i] = toLine[i] <= ramp && inside[i] && !(part[i] && dist[i] > width + ramp);
                cloth[i] = inside[i] && !line[i] && dist[i] > .5f * width;
                any |= cloth[i];
            }
            if (!any) return new Result { Image = source, Mask = mask, Width = 0f };      // nothing but line: a drawing this program cannot read

            Distance(cloth, w, h, out int[] near);
            var hit = new float[n];
            for (int i = 0; i < n; i++) hit[i] = line[i] ? 1f : 0f;
            Blur(hit, w, h, 2f * k);
            var notLine = Not(line); float[] stroke = Distance(notLine, w, h, out _);
            var foldAt = new float[n]; float half = Math.Max(.6f * width, 4f * k);
            for (int i = 0; i < n; i++)
                foldAt[i] = line[i] && dist[i] > 1.25f * width + 3f * k ? Math.Min(1f, stroke[i] / half) : 0f;
            Blur(foldAt, w, h, 1.6f * k);
            var bulge = new float[n];
            for (int i = 0; i < n; i++) bulge[i] = Math.Min(dist[i], 46f * k);
            Blur(bulge, w, h, 9f * k);

            var shade = new float[n];
            for (int y = 0; y < h; y++)
                for (int x = 0; x < w; x++)
                {
                    int i = y * w + x;
                    float gx = Slope(bulge, i, x, w, 1), gy = Slope(bulge, i, y, h, w);
                    float light = Clamp(gx * .55f + gy * .84f, -1f, 1f);      // up the slope to the lower right: this edge looks to the upper left
                    float rim = 1f - Math.Min(1f, dist[i] / (16f * k));
                    shade[i] = (1f - fold * foldAt[i]) * Clamp(1f + round * (.55f * light - .45f * rim), 0f, 1.12f);
                }
            float[] alpha = (float[])a[3].Clone(); Blur(alpha, w, h, 2.4f * k);
            var o = new byte[n * 4];
            for (int c = 0; c < 3; c++)
            {
                var fill = new float[n];
                for (int i = 0; i < n; i++) fill[i] = line[i] || dist[i] <= .5f * width ? a[c][near[i]] : a[c][i];
                var soft = (float[])fill.Clone(); Blur(soft, w, h, 3f * k);
                for (int i = 0; i < n; i++) o[i * 4 + c] = ToByte((fill[i] * (1f - hit[i]) + soft[i] * hit[i]) * shade[i]);
            }
            for (int i = 0; i < n; i++) o[i * 4 + 3] = ToByte((alpha[i] - 96f) * 255f / 64f);
            var result = new Result { Image = new Picture(w, h, o), Width = width };
            if (mask != null)
            {
                float[][] m = Upscale(mask, w, h, premultiply: false); var p = new byte[n * 4];
                for (int i = 0; i < n; i++)
                {
                    int from = line[i] || dist[i] <= .5f * width ? near[i] : i;       // a line takes the dye of the cloth it lay on
                    for (int c = 0; c < 3; c++) p[i * 4 + c] = ToByte(m[c][from]);
                    p[i * 4 + 3] = 255;
                }
                result.Mask = new Picture(w, h, p);
            }
            // A small drawing is worked on at twice its size and then kept at 256: a person on the map is never drawn larger.
            while (Math.Max(result.Image.W, result.Image.H) > 256 && big <= 256)
            {
                result.Image = Half(result.Image, true);
                if (result.Mask != null) result.Mask = Half(result.Mask, false);
            }
            return result;
        }

        private static float LineWidth(float[] lum, bool[] inside, float[] dist, int w, int h, out float top)
        {
            top = 0f; int ring = 0; var darks = new List<float>();
            for (int i = 0; i < lum.Length; i++)
                if (inside[i] && dist[i] <= 1.5f) { ring++; if (lum[i] <= Dark) darks.Add(lum[i]); }
            if (ring == 0 || darks.Count < .5f * ring) return 0f;
            top = Math.Min(Dark, Percentile(darks, .5f) + 30f);              // a dark strap is lighter than the line round it, and stays
            var bright = new bool[lum.Length];
            for (int i = 0; i < lum.Length; i++) bright[i] = inside[i] && lum[i] > top;
            float[] near = Distance(bright, w, h, out _); var depth = new List<float>();
            for (int i = 0; i < lum.Length; i++) if (inside[i] && dist[i] <= 1.5f && lum[i] <= top) depth.Add(near[i]);
            float width = Percentile(depth, .75f);
            return width > Math.Max(w, h) ? 0f : width;                      // no bright pixel at all: a black silhouette, not a drawing with a line
        }

        private static float Percentile(List<float> v, float q)
        {
            v.Sort(); float at = q * (v.Count - 1); int i = (int)at;
            return i + 1 < v.Count ? v[i] + (v[i + 1] - v[i]) * (at - i) : v[i];
        }

        private static bool[] Not(bool[] m) { var r = new bool[m.Length]; for (int i = 0; i < r.Length; i++) r[i] = !m[i]; return r; }
        private static float Clamp(float v, float a, float b) => v < a ? a : v > b ? b : v;
        private static byte ToByte(float v) => (byte)Clamp(v, 0f, 255f);

        private static float Slope(float[] v, int i, int at, int count, int step)
        {
            if (count < 2) return 0f;
            if (at == 0) return v[i + step] - v[i];
            if (at == count - 1) return v[i] - v[i - step];
            return (v[i + step] - v[i - step]) * .5f;
        }

        // For each pixel the distance to the nearest pixel of `to`, and that pixel (exact, two passes of parabolas).
        private static float[] Distance(bool[] to, int w, int h, out int[] nearest)
        {
            int n = w * h, m = Math.Max(w, h);
            var d = new float[n]; var from = new int[n];
            for (int i = 0; i < n; i++) { d[i] = to[i] ? 0f : Far; from[i] = i; }
            var f = new float[m]; var g = new int[m]; var v = new int[m]; var z = new float[m + 1];
            for (int x = 0; x < w; x++) Pass(d, from, x, w, h, f, g, v, z);
            for (int y = 0; y < h; y++) Pass(d, from, y * w, 1, w, f, g, v, z);
            for (int i = 0; i < n; i++) d[i] = (float)Math.Sqrt(d[i]);
            nearest = from; return d;
        }

        private static void Pass(float[] d, int[] from, int start, int step, int count, float[] f, int[] g, int[] v, float[] z)
        {
            int k = -1;
            for (int q = 0; q < count; q++)
            {
                f[q] = d[start + q * step]; g[q] = from[start + q * step];
                if (f[q] >= Far) continue;
                float s = float.NegativeInfinity;
                while (k >= 0)
                {
                    s = (f[q] + (float)q * q - (f[v[k]] + (float)v[k] * v[k])) / (2f * (q - v[k]));
                    if (s > z[k]) break;
                    k--;
                }
                k++; v[k] = q; z[k] = k == 0 ? float.NegativeInfinity : s;
            }
            if (k < 0) return;
            int last = k; k = 0;
            for (int q = 0; q < count; q++)
            {
                while (k < last && z[k + 1] < q) k++;
                int p = v[k]; d[start + q * step] = f[p] + (float)(q - p) * (q - p); from[start + q * step] = g[p];
            }
        }

        // Gaussian blur, the edge mirrored, cut at four sigma.
        private static void Blur(float[] v, int w, int h, float sigma)
        {
            int r = (int)(4f * sigma + .5f); if (r < 1) return;
            var g = new float[2 * r + 1]; float sum = 0f;
            for (int i = -r; i <= r; i++) { g[i + r] = (float)Math.Exp(-.5 * i * i / (sigma * sigma)); sum += g[i + r]; }
            for (int i = 0; i < g.Length; i++) g[i] /= sum;
            var line = new float[Math.Max(w, h) + 2 * r];
            for (int y = 0; y < h; y++) BlurLine(v, y * w, 1, w, g, r, line);
            for (int x = 0; x < w; x++) BlurLine(v, x, w, h, g, r, line);
        }

        private static void BlurLine(float[] v, int start, int step, int count, float[] g, int r, float[] line)
        {
            for (int i = -r; i < count + r; i++)
            {
                int m = i;
                while (m < 0 || m >= count) m = m < 0 ? -m - 1 : 2 * count - 1 - m;
                line[i + r] = v[start + m * step];
            }
            for (int i = 0; i < count; i++)
            {
                float s = 0f;
                for (int j = 0; j < g.Length; j++) s += line[i + j] * g[j];
                v[start + i * step] = s;
            }
        }

        // Cubic resize (a = -0.5). The colour is weighed with its alpha, so that no halo of the clear ground comes in.
        private static float[][] Upscale(Picture p, int w, int h, bool premultiply)
        {
            int n = p.W * p.H; var r = new float[4][];
            for (int c = 0; c < 4; c++)
            {
                var v = new float[n];
                for (int i = 0; i < n; i++)
                    v[i] = premultiply && c < 3 ? p.Rgba[i * 4 + c] * p.Rgba[i * 4 + 3] / 255f : p.Rgba[i * 4 + c];
                r[c] = Resize(v, p.W, p.H, w, h);
            }
            for (int c = 0; c < 4; c++)
                for (int i = 0; i < w * h; i++)
                {
                    float v = r[c][i];
                    if (premultiply && c < 3) v = r[3][i] > 1f ? v * 255f / r[3][i] : 0f;
                    r[c][i] = c == 3 && premultiply ? v : Clamp(v, 0f, 255f);
                }
            for (int i = 0; i < w * h; i++) r[3][i] = Clamp(r[3][i], 0f, 255f);
            return r;
        }

        private static float[] Resize(float[] v, int w0, int h0, int w, int h)
        {
            if (w0 == w && h0 == h) return v;
            var t = new float[w * h0]; var o = new float[w * h];
            for (int y = 0; y < h0; y++) Row(v, y * w0, 1, w0, t, y * w, 1, w);
            for (int x = 0; x < w; x++) Row(t, x, w, h0, o, x, w, h);
            return o;
        }

        private static void Row(float[] v, int s0, int d0, int n0, float[] o, int s1, int d1, int n1)
        {
            float scale = (float)n0 / n1;
            for (int i = 0; i < n1; i++)
            {
                float c = (i + .5f) * scale; float sum = 0f, weight = 0f;
                for (int j = (int)(c - 2f + .5f); j < (int)(c + 2f + .5f); j++)
                {
                    if (j < 0 || j >= n0) continue;
                    float x = Math.Abs(j + .5f - c), q = x < 1f ? (1.5f * x - 2.5f) * x * x + 1f : x < 2f ? ((-.5f * x + 2.5f) * x - 4f) * x + 2f : 0f;
                    sum += v[s0 + j * d0] * q; weight += q;
                }
                o[s1 + i * d1] = weight != 0f ? sum / weight : 0f;
            }
        }

        private static Picture Half(Picture p, bool premultiply)
        {
            int w = p.W / 2, h = p.H / 2; var o = new byte[w * h * 4];
            for (int y = 0; y < h; y++)
                for (int x = 0; x < w; x++)
                {
                    int a = 0; var s = new int[3]; var plain = new int[3];
                    for (int j = 0; j < 4; j++)
                    {
                        int i = ((y * 2 + (j >> 1)) * p.W + x * 2 + (j & 1)) * 4, al = premultiply ? p.Rgba[i + 3] : 255;
                        a += p.Rgba[i + 3];
                        for (int c = 0; c < 3; c++) { s[c] += p.Rgba[i + c] * al; plain[c] += p.Rgba[i + c]; }
                    }
                    int at = (y * w + x) * 4;
                    for (int c = 0; c < 3; c++) o[at + c] = (byte)(!premultiply || a == 0 ? plain[c] / 4 : s[c] / a);
                    o[at + 3] = (byte)(a / 4);
                }
            return new Picture(w, h, o);
        }
    }
}
