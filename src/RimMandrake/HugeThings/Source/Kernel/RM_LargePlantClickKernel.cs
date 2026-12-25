// Verse-free kernel of the clicks on a large plant that no mod opted in: is this point of the ground on the plant's picture, which
// cells can hold the root of such a plant, what box does the selection draw, and in which order do the clicked things stand.
// The drawn square is RM_HugeFootprintKernel.Quad's. LargePlantClicks.cs adapts this file to Verse;
// SelfTest/LargePlantClickFuzz.cs tests it.
using System;
using System.Collections.Generic;

namespace RimMandrake.HugeThings
{
    /// <summary>Which texels of a picture show something (row 0 at the bottom, unflipped), and the box around them, 0..1.</summary>
    public sealed class PictureMask
    {
        public const byte Visible = 77;     // 0.3 of full alpha: a leaf's soft edge counts, its shadow does not

        public int W, H;
        public bool[] On;
        public float U0, V0, U1, V1;

        public static PictureMask FromAlpha(byte[] alpha, int w, int h)
        {
            var m = new PictureMask { W = w, H = h, On = new bool[w * h] };
            int x0 = w, y0 = h, x1 = -1, y1 = -1;
            for (int y = 0; y < h; y++)
            {
                for (int x = 0; x < w; x++)
                {
                    if (alpha[y * w + x] < Visible) continue;
                    m.On[y * w + x] = true;
                    x0 = Math.Min(x0, x);
                    x1 = Math.Max(x1, x);
                    y0 = Math.Min(y0, y);
                    y1 = Math.Max(y1, y);
                }
            }
            if (x1 < 0) return m;
            m.U0 = (float)x0 / w;
            m.U1 = (x1 + 1f) / w;
            m.V0 = (float)y0 / h;
            m.V1 = (y1 + 1f) / h;
            return m;
        }

        /// <summary>A picture that could not be read (a game with no graphics): the whole square.</summary>
        public static PictureMask Whole() => new PictureMask { W = 1, H = 1, On = new[] { true }, U1 = 1f, V1 = 1f };
    }

    /// <summary>One thing of a click, as the order needs it.</summary>
    public sealed class ClickThing
    {
        public int Id;
        public bool Pawn;
        public float Altitude;
        public int RootZ;
        /// <summary>The click is on the plant's picture itself, not only near it.</summary>
        public bool OnPicture;
    }

    public static class RM_LargePlantClickKernel
    {
        /// <summary>Drawn larger than its cell, in cells.</summary>
        public const float Large = 1f;

        /// <summary>A click this near the picture still means the plant (cells): a gap between leaves, the edge of a thin stem.
        /// A part of a cell this wide or less does not widen the selection box.</summary>
        public const float Slack = 0.25f;

        private const float Jitter = 0.05f;

        public static bool Hit(HugeQuad q, PictureMask m, bool flip, float px, float pz, float slack = 0f)
        {
            if (q.Size <= 0f) return false;
            float u = (px - q.MinX) / q.Size, v = (pz - q.MinZ) / q.Size, s = slack / q.Size;
            if (u <= -s || u >= 1f + s || v <= -s || v >= 1f + s) return false;
            if (flip) u = 1f - u;
            int x0 = Math.Max(0, (int)Math.Floor((u - s) * m.W)), x1 = Math.Min(m.W - 1, (int)Math.Floor((u + s) * m.W));
            int y0 = Math.Max(0, (int)Math.Floor((v - s) * m.H)), y1 = Math.Min(m.H - 1, (int)Math.Floor((v + s) * m.H));
            for (int y = y0; y <= y1; y++)
                for (int x = x0; x <= x1; x++)
                    if (m.On[y * m.W + x]) return true;
            return false;
        }

        /// <summary>Every cell that can hold the root of a plant whose picture, with the slack, holds the point. maxSide: the
        /// longest drawn side of any plant; maxVisual: the largest visual size (the square stands on the root's south edge
        /// by its visual size, so a drawSize above 1 reaches south of the root).</summary>
        public static CellBox SearchBox(float px, float pz, float maxSide, float maxVisual)
        {
            float half = maxSide / 2f + 0.5f + Jitter + Slack;
            float north = (maxVisual + maxSide) / 2f + 0.5f + Jitter + Slack;
            return new CellBox((int)Math.Floor(px - half) - 1, (int)Math.Floor(pz - north) - 1,
                               (int)Math.Ceiling(px + half), (int)Math.Ceiling(pz + maxSide / 2f + Slack));
        }

        /// <summary>The box that the selection draws: the root and each cell that the picture fills by more than the slack.</summary>
        public static CellBox SelectBox(int rootX, int rootZ, HugeQuad q, PictureMask m, bool flip)
        {
            if (q.Size <= 0f || m.U1 <= m.U0 || m.V1 <= m.V0) return new CellBox(rootX, rootZ, rootX, rootZ);
            float u0 = flip ? 1f - m.U1 : m.U0, u1 = flip ? 1f - m.U0 : m.U1;
            float ax = q.MinX + u0 * q.Size, bx = q.MinX + u1 * q.Size;
            float az = q.MinZ + m.V0 * q.Size, bz = q.MinZ + m.V1 * q.Size;
            int minX = rootX, maxX = rootX, minZ = rootZ, maxZ = rootZ;
            if (bx - ax > Slack)
            {
                int x0 = (int)Math.Floor(ax + Slack), x1 = (int)Math.Ceiling(bx - Slack) - 1;
                if (x0 <= x1) { minX = Math.Min(rootX, x0); maxX = Math.Max(rootX, x1); }
            }
            if (bz - az > Slack)
            {
                int z0 = (int)Math.Floor(az + Slack), z1 = (int)Math.Ceiling(bz - Slack) - 1;
                if (z0 <= z1) { minZ = Math.Min(rootZ, z0); maxZ = Math.Max(rootZ, z1); }
            }
            return new CellBox(minX, minZ, maxX, maxZ);
        }

        /// <summary>The ids in the order that a click walks them. listed: what the game found, in its order (pawns under the pointer,
        /// then the clicked cell's things from the highest down). hits: the large plants at the point. A plant whose picture is
        /// clicked stands where its altitude puts it, the southern of two first; one that is only near the click comes last,
        /// unless the game had it already.</summary>
        public static List<int> Order(List<ClickThing> listed, List<ClickThing> hits)
        {
            var on = new List<ClickThing>();
            var near = new List<ClickThing>();
            foreach (ClickThing h in hits)
            {
                if (h.OnPicture) on.Add(h);
                else if (!listed.Contains(h)) near.Add(h);
            }
            Comparison<ClickThing> front = (a, b) => a.Altitude != b.Altitude ? b.Altitude.CompareTo(a.Altitude)
                : a.RootZ != b.RootZ ? a.RootZ.CompareTo(b.RootZ) : a.Id.CompareTo(b.Id);
            on.Sort(front);
            near.Sort(front);
            var result = new List<int>(listed.Count + hits.Count);
            int next = 0;
            foreach (ClickThing t in listed)
            {
                if (on.Contains(t)) continue;
                while (!t.Pawn && next < on.Count && on[next].Altitude >= t.Altitude) result.Add(on[next++].Id);
                result.Add(t.Id);
            }
            while (next < on.Count) result.Add(on[next++].Id);
            foreach (ClickThing t in near) result.Add(t.Id);
            return result;
        }
    }
}
