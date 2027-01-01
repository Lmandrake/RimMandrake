// Verse-free: the flat shapes that the landing guide draws. Cells become as few rectangles as rows allow, and the outline runs along the
// border of each area, never inside it. Made on a worker thread; RM_LandingGuide gives the arrays to the graphics card.
using System.Collections.Generic;

namespace RimMandrake.GravshipLanding
{
    /// <summary>Rectangles in map cells: x0, z0, x1, z1, four numbers each.</summary>
    public sealed class AreaRects
    {
        public readonly List<float> fill = new List<float>();
        public readonly List<int> edges = new List<int>();      // border pieces on the cell lines, x0, z0, x1, z1: one of the two spans is 0
        public int areas;

        /// <summary>A hole of `quietHole` cells or fewer stays out of the fill and gets no outline: a ring round a few cells reads as a speck.
        /// Where a cell of `otherLine` stands on the far side there is no border either: that area draws its own line there, and two lines on one
        /// edge show as broken pieces of the lower one.</summary>
        public static AreaRects Of(bool[] on, int w, int h, int quietHole = 0, bool[] otherLine = null)
        {
            var a = new AreaRects();
            bool[] lined = on;
            if (quietHole > 0)
            {
                var off = new bool[on.Length];
                for (int i = 0; i < off.Length; i++) off[i] = !on[i];
                lined = RM_FieldKernel.BodiesOver(off, w, h, quietHole);
                for (int i = 0; i < lined.Length; i++) lined[i] = !lined[i];
            }
            bool Border(int x, int z, int px, int pz)
            {
                bool here = At(lined, w, h, x, z);
                if (here == At(lined, w, h, px, pz)) return false;
                return otherLine == null || !(here ? At(otherLine, w, h, px, pz) : At(otherLine, w, h, x, z));
            }
            // Rows of joined cells, and a row that repeats the one below it only makes that rectangle taller.
            var open = new Dictionary<long, int>();             // (x0, x1) -> index of its rectangle in fill
            for (int z = 0; z < h; z++)
            {
                var next = new Dictionary<long, int>();
                for (int x = 0; x < w; x++)
                {
                    if (!on[z * w + x]) continue;
                    int x0 = x;
                    while (x < w && on[z * w + x]) x++;
                    long key = ((long)x0 << 32) | (uint)x;
                    if (open.TryGetValue(key, out int at)) a.fill[at + 3] = z + 1;
                    else { at = a.fill.Count; a.fill.Add(x0); a.fill.Add(z); a.fill.Add(x); a.fill.Add(z + 1); }
                    next[key] = at;
                }
                open = next;
            }
            for (int z = 0; z <= h; z++)
                for (int x = 0; x < w; x++)
                {
                    int x0 = x;
                    while (x < w && Border(x, z, x, z - 1)) x++;
                    if (x > x0) { a.edges.Add(x0); a.edges.Add(z); a.edges.Add(x); a.edges.Add(z); }
                }
            for (int x = 0; x <= w; x++)
                for (int z = 0; z < h; z++)
                {
                    int z0 = z;
                    while (z < h && Border(x, z, x - 1, z)) z++;
                    if (z > z0) { a.edges.Add(x); a.edges.Add(z0); a.edges.Add(x); a.edges.Add(z); }
                }
            bool[] seen = RM_FieldKernel.BodiesOver(on, w, h, 0, out a.areas);
            return a;
        }

        private static bool At(bool[] on, int w, int h, int x, int z) { return x >= 0 && z >= 0 && x < w && z < h && on[z * w + x]; }

        /// <summary>The cells that are on and the eight round each of them. Given as `otherLine` it also takes away the short pieces of line one cell
        /// beside the other area.</summary>
        public static bool[] Wider(bool[] on, int w, int h)
        {
            var wide = new bool[on.Length];
            for (int z = 0; z < h; z++) for (int x = 0; x < w; x++)
                if (on[z * w + x])
                    for (int nz = z > 0 ? z - 1 : 0; nz <= z + 1 && nz < h; nz++) for (int nx = x > 0 ? x - 1 : 0; nx <= x + 1 && nx < w; nx++) wide[nz * w + nx] = true;
            return wide;
        }

        /// <summary>The four corners of each rectangle, clockwise: x and z of each.</summary>
        public static List<float> Corners(IList<float> rects)
        {
            var q = new List<float>(rects.Count * 2);
            for (int i = 0; i < rects.Count; i += 4)
            {
                float x0 = rects[i], z0 = rects[i + 1], x1 = rects[i + 2], z1 = rects[i + 3];
                q.Add(x0); q.Add(z0); q.Add(x0); q.Add(z1); q.Add(x1); q.Add(z1); q.Add(x1); q.Add(z0);
            }
            return q;
        }

        /// <summary>Slanted bars over the cells that are on: the points where (x + z) modulo `period` is less than `bar`. Shapes of four corners,
        /// x and z of each: made of the ground itself, so the pattern is there at every zoom and on every graphics card.</summary>
        public static List<float> Bars(bool[] on, int w, int h, int period, int bar)
        {
            var q = new List<float>();
            for (int c = 0; c < w + h; c++)
            {
                if (c % period >= bar) continue;
                // The strip between x + z = c and x + z = c + 1 is a row of half cells: the near half of cell (x, c - x), the far half of (x, c - x - 1).
                float b0 = 0f, t0 = 0f, b1 = 0f, t1 = 0f;
                bool open = false;
                for (int k = 0; k <= 2 * w; k++)
                {
                    int x = k / 2;
                    bool far = k % 2 == 1;
                    if (k < 2 * w && At(on, w, h, x, far ? c - x - 1 : c - x))
                    {
                        if (!open) { open = true; b0 = x; t0 = far ? x + 1 : x; }
                        b1 = far ? x + 1 : x; t1 = x + 1;
                    }
                    else if (open)
                    {
                        open = false;
                        q.Add(b0); q.Add(c - b0); q.Add(t0); q.Add(c + 1 - t0); q.Add(t1); q.Add(c + 1 - t1); q.Add(b1); q.Add(c - b1);
                    }
                }
            }
            return q;
        }

        /// <summary>The outline as rectangles of one width, square at each corner.</summary>
        public static float[] Lines(List<int> edges, float width)
        {
            float half = width / 2f;
            var r = new float[edges.Count];
            for (int i = 0; i < edges.Count; i += 4)
            {
                r[i] = edges[i] - half; r[i + 1] = edges[i + 1] - half;
                r[i + 2] = edges[i + 2] + half; r[i + 3] = edges[i + 3] + half;
            }
            return r;
        }
    }
}
