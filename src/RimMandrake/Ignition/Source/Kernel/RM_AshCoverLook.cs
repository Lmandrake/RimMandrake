// The look of the fallen ash cover (Verse-free; SelfTest/AshShowTests.cs runs it). The game side (Game/AshCover.cs) draws
// one quad per cell that touches ash, each corner's opacity from the four cells that meet there (CornerOpacity), over a
// tileable powdery grey texture (Pixels) laid in world space, so the cover runs across cells and sections with no seam.
// His words at the 0.2.0 walk (2026-12-12): "WAY more ash needs to stack up on the map and cover things ... it reads like
// dust that's blown away as fast as it appears". Before it, the depth was drawn only as vanilla ash clumps.
using System;

namespace RimMandrake.Ignition
{
    public static class RM_AshCoverLook
    {
        /// <summary>The ash's grey (sRGB 0..1): a light, neutral grey, a little warm. The mound (make_ash_mound_texture.py
        /// ASH_GREY) is drawn in the same grey, so a heap reads as more of the same ash.</summary>
        public const double Grey = 0.58;
        public const double Warm = 0.015;
        /// <summary>Texture side in pixels, and the cells one copy of it spans: 32 pixels a cell, so a cell shows its own
        /// powder, and the copy repeats every four cells.</summary>
        public const int TexSize = 128;
        public const int TileCells = 4;
        /// <summary>The cover's render queue: after cutout things and terrain (2450 and under) and before every transparent
        /// layer (field edges 2900, blueprints 2950, filth, shadows and things 3000), so everything on the ground draws over
        /// it as over snow. Danger it guards: in the shared transparent queue the sections sort by distance, and the ash
        /// clumps of the next section drew under this section's cover in dark stripes along the section borders (live look,
        /// Steve2, 2026-12-12).</summary>
        public const int RenderQueue = 2460;

        /// <summary>One corner's opacity from the cover of the four cells that meet there: their plain mean, matching
        /// <see cref="EdgeOpacity"/> along any straight patch edge so the cover fades cleanly across half a cell without
        /// comb streaks, hard edge kinks, or per-cell X-blots across a one-cell bare gap.</summary>
        public static double CornerOpacity(double a, double b, double c, double d) =>
            0.25 * (a + b + c + d);

        /// <summary>One cell-edge midpoint's opacity from the two cells that share that edge: their plain mean, so a bare
        /// strip between two covered patches stays bare down its centerline with no pale horizontal seams.</summary>
        public static double EdgeOpacity(double a, double b) =>
            0.5 * (a + b);

        /// <summary>World-space texture coordinate of a cell coordinate (x or z, integer or half-cell).</summary>
        public static double UV(double cell) => cell / TileCells;

        /// <summary>The cover texture, RGBA bytes row by row, tileable: the ash grey with soft lumps (two octaves of
        /// periodic value noise, about a tenth in value either way) and scattered dark and light grains; alpha 0.80 .. 1.0
        /// so even whole cover shows its powder over the ground's own texture only faintly.</summary>
        public static byte[] Pixels(int seed = 7)
        {
            int n = TexSize;
            var px = new byte[n * n * 4];
            var rnd = new Random(seed);
            double[] o1 = Lattice(rnd, 8), o2 = Lattice(rnd, 32), oa = Lattice(rnd, 16);
            for (int y = 0; y < n; y++)
                for (int x = 0; x < n; x++)
                {
                    double u = x / (double)n, v = y / (double)n;
                    double lump = 0.65 * Noise(o1, 8, u, v) + 0.35 * Noise(o2, 32, u, v) - 0.5;   // about -0.5 .. 0.5
                    double g = Grey + 0.20 * lump;
                    double grain = rnd.NextDouble();
                    if (grain < 0.035) g -= 0.18 + 0.10 * rnd.NextDouble();       // dark cinders
                    else if (grain > 0.985) g += 0.10 + 0.06 * rnd.NextDouble();  // pale flecks
                    double a = 0.80 + 0.20 * Noise(oa, 16, u, v);
                    int k = (y * n + x) * 4;
                    px[k] = Byte(g + Warm);
                    px[k + 1] = Byte(g);
                    px[k + 2] = Byte(g - Warm);
                    px[k + 3] = Byte(a);
                }
            return px;
        }

        private static byte Byte(double v) => (byte)Math.Round(255.0 * Math.Max(0.0, Math.Min(1.0, v)));

        private static double[] Lattice(Random rnd, int cells)
        {
            var l = new double[cells * cells];
            for (int i = 0; i < l.Length; i++) l[i] = rnd.NextDouble();
            return l;
        }

        /// <summary>Smooth value noise on a periodic lattice of `cells` x `cells` (tiles at u, v in 0..1).</summary>
        private static double Noise(double[] l, int cells, double u, double v)
        {
            double fx = u * cells, fy = v * cells;
            int x0 = (int)Math.Floor(fx), y0 = (int)Math.Floor(fy);
            double tx = fx - x0, ty = fy - y0;
            tx = tx * tx * (3 - 2 * tx);
            ty = ty * ty * (3 - 2 * ty);
            int x1 = (x0 + 1) % cells, y1 = (y0 + 1) % cells;
            x0 %= cells; y0 %= cells;
            double a = l[y0 * cells + x0], b = l[y0 * cells + x1], c = l[y1 * cells + x0], d = l[y1 * cells + x1];
            return (a * (1 - tx) + b * tx) * (1 - ty) + (c * (1 - tx) + d * tx) * ty;
        }
    }
}
