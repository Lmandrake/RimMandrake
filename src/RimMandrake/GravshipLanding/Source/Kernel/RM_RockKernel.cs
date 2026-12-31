// Verse-free kernel of the rock rule: which rock the ship presses into the ground, and which is mountain.
// "Major mountains should be a no no ... but otherwise it should just crush stuff" (the owner, 2026-09-05); "boulders are pressed into the
// ground", "mountain rock" threatens the ship (the owner, 2026-12-25).
using System.Collections.Generic;

namespace RimMandrake.GravshipLanding
{
    public static class RM_RockKernel
    {
        /// <summary>For the whole map: true where a rock cell is crushed. Rock is crushed when no mountain hangs over it and it is either a
        /// boulder (a mass of at most `boulder` joined cells, none of them under a mountain) or a thin spur (no square of `spur` + 1 by
        /// `spur` + 1 cells, all rock, holds it).</summary>
        public static bool[] Crushable(bool[] rock, bool[] mountain, int w, int h, int boulder, int spur)
        {
            int n = w * h;
            var crush = new bool[n];
            bool[] solid = spur > 0 ? Solid(rock, w, h, spur + 1) : null;
            var seen = new bool[n];
            var body = new List<int>();
            for (int s = 0; s < n; s++)
            {
                if (!rock[s] || seen[s]) continue;
                body.Clear(); body.Add(s); seen[s] = true;
                bool under = false;
                for (int i = 0; i < body.Count; i++)
                {
                    int c = body[i], x = c % w, z = c / w;
                    under |= mountain[c];
                    for (int dz = -1; dz <= 1; dz++)
                        for (int dx = -1; dx <= 1; dx++)
                        {
                            int nx = x + dx, nz = z + dz;
                            if (nx < 0 || nz < 0 || nx >= w || nz >= h) continue;
                            int d = nz * w + nx;
                            if (rock[d] && !seen[d]) { seen[d] = true; body.Add(d); }
                        }
                }
                bool small = !under && body.Count <= boulder;
                foreach (int c in body) crush[c] = !mountain[c] && (small || (solid != null && !solid[c]));
            }
            return crush;
        }

        /// <summary>True for each cell that lies in some all-rock square of side `side`.</summary>
        public static bool[] Solid(bool[] rock, int w, int h, int side)
        {
            var best = new int[w * h];
            var diff = new int[(w + 1) * (h + 1)];
            for (int z = 0; z < h; z++)
                for (int x = 0; x < w; x++)
                {
                    int i = z * w + x;
                    if (!rock[i]) continue;
                    int a = x > 0 ? best[i - 1] : 0, b = z > 0 ? best[i - w] : 0, c = x > 0 && z > 0 ? best[i - w - 1] : 0;
                    best[i] = 1 + System.Math.Min(a, System.Math.Min(b, c));
                    if (best[i] < side) continue;
                    int x0 = x - side + 1, z0 = z - side + 1;       // the square whose far corner is this cell
                    diff[z0 * (w + 1) + x0]++; diff[z0 * (w + 1) + x + 1]--; diff[(z + 1) * (w + 1) + x0]--; diff[(z + 1) * (w + 1) + x + 1]++;
                }
            var solid = new bool[w * h];
            var above = new int[w + 1];
            for (int z = 0; z < h; z++)
            {
                int run = 0;
                for (int x = 0; x < w; x++) { above[x] += diff[z * (w + 1) + x]; run += above[x]; solid[z * w + x] = run > 0; }
            }
            return solid;
        }

        /// <summary>The same answer for one rock cell, asked of the map near it alone.</summary>
        public static bool CrushableAt(IRockWorld world, int x, int z, int boulder, int spur)
        {
            if (world.UnderMountain(x, z)) return false;
            if (RM_CrushKernel.IsBoulder(world, x, z, boulder)) return true;
            if (spur <= 0) return false;
            int side = spur + 1, span = 2 * side - 1;
            var best = new int[span, span];
            for (int j = 0; j < span; j++)
                for (int i = 0; i < span; i++)
                {
                    if (!world.IsRock(x - side + 1 + i, z - side + 1 + j)) continue;
                    int a = i > 0 ? best[i - 1, j] : 0, b = j > 0 ? best[i, j - 1] : 0, c = i > 0 && j > 0 ? best[i - 1, j - 1] : 0;
                    best[i, j] = 1 + System.Math.Min(a, System.Math.Min(b, c));
                    if (best[i, j] >= side && i >= side - 1 && j >= side - 1) return false;
                }
            return true;
        }
    }
}
