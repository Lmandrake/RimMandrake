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

        // Relief: finding N2 of the Moving Dunes 0.2.5 review (2026-12-19). Moving Dunes drifts the ash, so banks 1.4 deep
        // build beside walls on ground of 0.6; the cover is whole at burial depth, so the bank could not be told from the
        // flat ash around it. Where the ground of ash is steep (the foot of a bank, whichever way it falls) the cover is
        // darkened through the vertex colour, which multiplies the texture: the bank's top stays light inside a darker
        // foot. Darken only: flat ash of any depth stays exactly white, as the owner accepted the flat look.

        /// <summary>Below this fall (depth per cell, see ReliefFall) a cell draws no shade: the ordinary small unevenness
        /// of an ash field must not speckle it.</summary>
        public const double ReliefDeadBand = 0.12;
        /// <summary>At this fall per cell (and steeper) the shade is whole.</summary>
        /// Pyrelands 1.0.6 (2026-12-21): 0.25, was 0.5. A cinderfall's lee bank falls about 0.27 a cell (0.33 to 1.97 over
        /// six cells, Steve2); at half shade it did not show under a burn's red smoke tint.
        public const double ReliefFullDrop = 0.25;
        /// <summary>The brightness of a whole shade (vertex colour, 1 = white): a flank reads as relief, not as soot.</summary>
        public const double ReliefDarkest = 0.55;

        /// <summary>How steep the ash lies across a cell, from the depths of its four neighbours (central differences
        /// both ways; on a steady slope it is the depth difference between neighbours). Off the map, pass the cell's own
        /// depth.</summary>
        public static double ReliefFall(double w, double e, double s, double n)
        {
            // Seen live (ArchBig, 2026-12-19): a shade on the flank away from a fixed light alone was too faint to read, and
            // a bank lying against a wall on that side showed nothing at all. So the foot of a bank is shaded all round:
            // the steepness of the ground whichever way it falls (central differences both ways).
            double dx = 0.5 * (w - e), dz = 0.5 * (n - s);
            return Math.Sqrt(dx * dx + dz * dz);
        }

        /// <summary>The shade of one cell, 0 (none) .. 1 (whole): zero inside the dead band, rising
        /// linearly to whole at ReliefFullDrop.</summary>
        public static double ReliefShade(double w, double e, double s, double n)
        {
            double f = ReliefFall(w, e, s, n);
            if (!(f > ReliefDeadBand)) return 0.0;
            return Math.Min(1.0, (f - ReliefDeadBand) / (ReliefFullDrop - ReliefDeadBand));
        }

        /// <summary>The shade of cell (x, z) on a map of raw depths (index z * width + x, as RM_IgnitionMapComponent.Idx):
        /// a neighbour off the map reads as the cell's own depth (no slope at the edge); a cell off the map has none.</summary>
        public static double ReliefShadeAt(float[] depth, int width, int height, int x, int z) =>
            ReliefShadeAt(depth, width, height, x, z, null);

        /// <summary>The shade of cell (x, z) where holds(x, z) says which cells can take ash (null: all). A neighbour that
        /// cannot (a wall, rock, a roof) reads as the cell's own depth, as a neighbour off the map does: its depth 0 is no
        /// foot of a bank, and read as bare ground it drew a dark rim on flat deep ash round every wall. A cell that cannot
        /// take ash has no shade.</summary>
        public static double ReliefShadeAt(float[] depth, int width, int height, int x, int z, Func<int, int, bool> holds)
        {
            if (x < 0 || z < 0 || x >= width || z >= height) return 0.0;
            if (holds != null && !holds(x, z)) return 0.0;
            // Only what lies above burial depth counts as relief: the rim of an ordinary ash patch on bare ground keeps the
            // look it had (no shade), and the redraw steps (RM_AshKernel.ReliefStep) exist only above burial depth too.
            double floor = RM_AshKernel.BuryDepth;
            double d = Math.Max(floor, depth[z * width + x]);
            double w = x > 0 && (holds == null || holds(x - 1, z)) ? Math.Max(floor, depth[z * width + x - 1]) : d;
            double e = x < width - 1 && (holds == null || holds(x + 1, z)) ? Math.Max(floor, depth[z * width + x + 1]) : d;
            double s = z > 0 && (holds == null || holds(x, z - 1)) ? Math.Max(floor, depth[(z - 1) * width + x]) : d;
            double n = z < height - 1 && (holds == null || holds(x, z + 1)) ? Math.Max(floor, depth[(z + 1) * width + x]) : d;
            return ReliefShade(w, e, s, n);
        }

        /// <summary>A cell corner's shade: the mean of the four cells that meet there (the same from each of them).</summary>
        public static double ReliefCorner(double a, double b, double c, double d) => 0.25 * (a + b + c + d);
        /// <summary>A cell-edge midpoint's shade: the mean of the two cells that share the edge.</summary>
        public static double ReliefEdge(double a, double b) => 0.5 * (a + b);

        /// <summary>One vertex colour channel (0..255) for a shade: 255 exactly at no shade, 255 * ReliefDarkest whole.
        /// Shared vertices take the mean of the cells' shades that meet there (corner: four, edge midpoint: two, centre:
        /// the cell's own), the same from either cell, so the shade runs across cells and sections with no seam.</summary>
        public static byte ReliefChannel(double shade)
        {
            double s = Math.Max(0.0, Math.Min(1.0, shade));
            return (byte)Math.Round(255.0 * (1.0 - (1.0 - ReliefDarkest) * s));
        }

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
