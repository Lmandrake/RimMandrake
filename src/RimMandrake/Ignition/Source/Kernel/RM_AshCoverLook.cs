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
        /// <summary>Texture side in pixels, and the cells one copy of it spans: 64 pixels a cell, so close views show
        /// crisp wind-drifted powder without pixelation, and the copy repeats every four cells.</summary>
        public const int TexSize = 256;
        public const int TileCells = 4;
        /// <summary>The cover's render queue: after cutout things and terrain (2450 and under) and before every transparent
        /// layer (field edges 2900, blueprints 2950, filth, shadows and things 3000), so everything on the ground draws over
        /// it as over snow. Danger it guards: in the shared transparent queue the sections sort by distance, and the ash
        /// clumps of the next section drew under this section's cover in dark stripes along the section borders (live look,
        /// Steve2, 2026-12-12).</summary>
        public const int RenderQueue = 2460;

        /// <summary>Concave boundary shaping across a bare-ground step: stays linear between covered cells (lo > 0 ->
        /// smooth gradient with no step pinch at integer cell edges) while keeping the fade into adjacent bare cells
        /// (lo == 0) narrow and gentle so a 1-cell bare gap stays visibly open ground.</summary>
        private static double ShapeBoundary(double mean, double lo, double hi)
        {
            if (hi <= lo) return lo;
            if (lo > 0.0) return mean;
            double t = Math.Max(0.0, Math.Min(1.0, (mean - lo) / (hi - lo)));
            return lo + (hi - lo) * Math.Pow(t, 2.6);
        }

        /// <summary>One corner's opacity from the cover of the four cells that meet there: concave-shaped mean, matching
        /// <see cref="EdgeOpacity"/> along any straight patch edge so the cover fades cleanly without comb streaks,
        /// hard edge kinks, or bright ramps pinching a 1-cell bare gap into a dark stripe.</summary>
        public static double CornerOpacity(double a, double b, double c, double d)
        {
            double lo = Math.Min(Math.Min(a, b), Math.Min(c, d));
            double hi = Math.Max(Math.Max(a, b), Math.Max(c, d));
            return ShapeBoundary(0.25 * (a + b + c + d), lo, hi);
        }

        /// <summary>One cell-edge midpoint's opacity from the two cells that share that edge: concave-shaped mean, so a
        /// bare strip between two covered patches stays open ground with no pale seam or dark V-stripe.</summary>
        public static double EdgeOpacity(double a, double b) =>
            ShapeBoundary(0.5 * (a + b), Math.Min(a, b), Math.Max(a, b));

        /// <summary>World-space texture coordinate of a cell coordinate (x or z, integer or half-cell).</summary>
        public static double UV(double cell) => cell / TileCells;

        /// <summary>Wrapped [0, 1] texture coordinates for a sub-quad spanning [c0, c1] (width <= 1 cell, never crossing
        /// a TileCells boundary). Danger it guards: RimWorld 1.7's Map/Transparent shader clamps UVs to [0, 1] even with
        /// TextureWrapMode.Repeat, turning any patch past cell 4 into a single flat untextured colour (Pyrelands
        /// walk_look arrival 3, stations 5 and 8).</summary>
        public static void SubQuadUV(double c0, double c1, out double u0, out double u1)
        {
            double f0 = c0 / TileCells;
            double tile = Math.Floor(f0);
            u0 = f0 - tile;
            u1 = (c1 / TileCells) - tile;
        }

        /// <summary>The cover texture, RGBA bytes row by row, tileable: wind-drifted granular ash powder with crisp
        /// fine mineral grit, wind-scoured micro-ripples, dark cinders and pale ash flecks; alpha 0.90 .. 1.0 so
        /// deep ash reads as solid fallen powder on the ground rather than translucent hazy fog.</summary>
        public static byte[] Pixels(int seed = 7)
        {
            int n = TexSize;
            var px = new byte[n * n * 4];
            var rnd = new Random(seed);
            double[] oDrift = Lattice(rnd, 6), oLump1 = Lattice(rnd, 14), oLump2 = Lattice(rnd, 32);
            double[] oFine = Lattice(rnd, 64), oGrit = Lattice(rnd, 128), oa = Lattice(rnd, 32);
            for (int y = 0; y < n; y++)
                for (int x = 0; x < n; x++)
                {
                    double u = x / (double)n, v = y / (double)n;
                    double uvDiag = u + v;
                    if (uvDiag >= 1.0) uvDiag -= 1.0;
                    double drift = Noise(oDrift, 6, u, uvDiag) - 0.5;
                    double lump1 = Noise(oLump1, 14, u, v) - 0.5;
                    double lump2 = Noise(oLump2, 32, u, v) - 0.5;
                    double fine = Noise(oFine, 64, u, v);
                    double grit = Noise(oGrit, 128, u, v);
                    double relief = 0.16 * drift + 0.18 * lump1 + 0.22 * lump2 + 0.24 * (fine - 0.5) + 0.20 * (grit - 0.5);
                    double g = Grey + 0.68 * relief;
                    double cinder = SmoothStep(0.32, 0.0, fine) * SmoothStep(0.48, 0.0, grit);
                    double fleck = SmoothStep(0.68, 1.0, fine) * SmoothStep(0.56, 1.0, grit);
                    g += 0.22 * fleck - 0.28 * cinder;
                    double a = 0.90 + 0.10 * Noise(oa, 32, u, v);
                    int k = (y * n + x) * 4;
                    px[k] = Byte(g + Warm);
                    px[k + 1] = Byte(g);
                    px[k + 2] = Byte(g - Warm);
                    px[k + 3] = Byte(a);
                }
            return px;
        }

        private static double SmoothStep(double edge0, double edge1, double x)
        {
            double t = Math.Max(0.0, Math.Min(1.0, (x - edge0) / (edge1 - edge0)));
            return t * t * (3.0 - 2.0 * t);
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
