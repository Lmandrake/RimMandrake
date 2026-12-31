// Living faces: which places of a head a wound changed. A mood's brow is painted with the ears and the skull it was cut from, so over a head that lost an ear it drew the ear again (Dec 28 2026).
using System;

namespace RM_Faces
{
    public static class RM_LossMask
    {
        /// <summary>The mask is this many cells wide and high.</summary>
        public const int G = 256;

        private static float Step(float a, float b, float x) { float t = (x - a) / (b - a); t = t < 0f ? 0f : t > 1f ? 1f : t; return t * t * (3f - 2f * t); }

        /// <summary>1 where the hurt head differs from the whole one, 0 where it is the same; null when it is the same everywhere. Both are RGBA bytes, W x H; the mask keeps their row order.</summary>
        public static float[] Of(byte[] whole, byte[] hurt, int W, int H)
        {
            float[] d = new float[G * G], low = new float[G * G]; for (int i = 0; i < low.Length; i++) low[i] = 1f;
            for (int y = 0; y < H; y++)
                for (int x = 0; x < W; x++)
                {
                    int p = 4 * (y * W + x), c = y * G / H * G + x * G / W; float a = whole[p + 3] / 255f, b = hurt[p + 3] / 255f;
                    float rgb = Math.Max(Math.Abs(whole[p] - hurt[p]), Math.Max(Math.Abs(whole[p + 1] - hurt[p + 1]), Math.Abs(whole[p + 2] - hurt[p + 2]))) / 255f;
                    float q = Math.Max(Math.Abs(a - b), Math.Min(a, b) * rgb); if (q > d[c]) d[c] = q; if (b < low[c]) low[c] = b;
                }
            bool any = false; float[] on = new float[G * G];
            for (int i = 0; i < d.Length; i++) { d[i] = Step(0.07f, 0.18f, d[i]); if (d[i] > 0.5f) { on[i] = 1f; any = true; } }
            if (!any) return null;
            float[] near = Widest(on, G / 25, true);      // beside the wound nothing stands outside the hurt outline: an ear that a mood moved
            for (int i = 0; i < d.Length; i++) d[i] = Math.Max(d[i], near[i] * Step(0.6f, 0.3f, low[i]));
            d = Widest(Widest(d, 4, true), 3, false);     // the small gaps inside an ear close
            float[] o = new float[G * G];
            for (int y = 0; y < G; y++)
                for (int x = 0; x < G; x++)
                {
                    float s = 0f; int n = 0;
                    for (int j = Math.Max(0, y - 1); j <= Math.Min(G - 1, y + 1); j++) for (int i = Math.Max(0, x - 1); i <= Math.Min(G - 1, x + 1); i++) { s += d[j * G + i]; n++; }
                    o[y * G + x] = s / n;
                }
            return o;
        }

        /// <summary>Lays several losses on one head: each cut's picture holds the whole of what stands beside its wound too, so a lost ear painted a broken horn whole again (seen Dec 28 2026). Of each cut only what differs from the whole head counts; where two differ, the greater change wins. All RGBA bytes, W x H.</summary>
        public static byte[] Together(byte[] whole, System.Collections.Generic.List<byte[]> cuts, int W, int H)
        {
            byte[] o = (byte[])whole.Clone(); float[] best = new float[W * H];
            foreach (byte[] cut in cuts)
            {
                float[] d = new float[W * H], t = new float[W * H];
                for (int i = 0; i < d.Length; i++)
                {
                    int p = 4 * i; float a = whole[p + 3] / 255f, b = cut[p + 3] / 255f;
                    float rgb = Math.Max(Math.Abs(whole[p] - cut[p]), Math.Max(Math.Abs(whole[p + 1] - cut[p + 1]), Math.Abs(whole[p + 2] - cut[p + 2]))) / 255f;
                    d[i] = Math.Max(Math.Abs(a - b), Math.Min(a, b) * rgb);
                }
                const int R = 2;      // the soft rim beside a change goes with it
                for (int y = 0; y < H; y++) for (int x = 0; x < W; x++) { float m = 0f; for (int i = Math.Max(0, x - R); i <= Math.Min(W - 1, x + R); i++) m = Math.Max(m, d[y * W + i]); t[y * W + x] = m; }
                for (int y = 0; y < H; y++)
                    for (int x = 0; x < W; x++)
                    {
                        float m = 0f; for (int j = Math.Max(0, y - R); j <= Math.Min(H - 1, y + R); j++) m = Math.Max(m, t[j * W + x]);
                        int i = y * W + x; if (m <= best[i]) continue;
                        float g = Step(0.02f, 0.08f, m); if (g <= 0f) continue;
                        best[i] = m; for (int k = 0; k < 4; k++) o[4 * i + k] = (byte)(o[4 * i + k] + (cut[4 * i + k] - o[4 * i + k]) * g + 0.5f);
                    }
            }
            return o;
        }

        /// <summary>The largest (or smallest) value within r cells, in a square.</summary>
        private static float[] Widest(float[] a, int r, bool max)
        {
            float[] t = new float[a.Length], o = new float[a.Length];
            for (int y = 0; y < G; y++) for (int x = 0; x < G; x++) { float m = a[y * G + x]; for (int i = Math.Max(0, x - r); i <= Math.Min(G - 1, x + r); i++) { float v = a[y * G + i]; if (max ? v > m : v < m) m = v; } t[y * G + x] = m; }
            for (int y = 0; y < G; y++) for (int x = 0; x < G; x++) { float m = t[y * G + x]; for (int i = Math.Max(0, y - r); i <= Math.Min(G - 1, y + r); i++) { float v = t[i * G + x]; if (max ? v > m : v < m) m = v; } o[y * G + x] = m; }
            return o;
        }

        /// <summary>The mask at a place of the head's canvas, 0..1 both ways, between the cells.</summary>
        public static float At(float[] m, float x, float y)
        {
            float fx = x * G - 0.5f, fy = y * G - 0.5f; int x0 = (int)Math.Floor(fx), y0 = (int)Math.Floor(fy); fx -= x0; fy -= y0;
            float C(int i, int j) { return i < 0 || j < 0 || i >= G || j >= G ? 0f : m[j * G + i]; }
            return (C(x0, y0) * (1f - fx) + C(x0 + 1, y0) * fx) * (1f - fy) + (C(x0, y0 + 1) * (1f - fx) + C(x0 + 1, y0 + 1) * fx) * fy;
        }

        /// <summary>Takes out of a picture (RGBA, w x h, first row at the bottom) what the mask names. x0, y0: its lower left corner on the head's canvas; sx, sy: its size there. True when anything went.</summary>
        public static bool Take(byte[] pic, int w, int h, float x0, float y0, float sx, float sy, float[] mask)
        {
            bool any = false;
            for (int y = 0; y < h; y++)
                for (int x = 0; x < w; x++)
                {
                    int p = 4 * (y * w + x) + 3; if (pic[p] == 0) continue;
                    float g = At(mask, x0 + (x + 0.5f) / w * sx, y0 + (y + 0.5f) / h * sy); if (g < 0.01f) continue;
                    byte n = (byte)(pic[p] * (1f - g) + 0.5f); if (n != pic[p]) { pic[p] = n; any = true; }
                }
            return any;
        }
    }
}
