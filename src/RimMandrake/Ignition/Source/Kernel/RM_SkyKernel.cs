// Red sun, Direct Sun and heat shimmer: Verse-free decisions (bars red_sun and shimmer). Game/HeatAshSky.cs reads the map's
// smoke, roofs, declared shade, sun glow and source heat, and calls these. The draw (sky colour, the water highlight, the
// heat-distortion flecks) only shows what these return.
using System;
using System.Collections.Generic;

namespace RimMandrake.Ignition
{
    public static class RM_SkyKernel
    {
        /// <summary>The render queue of the red-sun ground and water tint: after the game's lighting overlay (3100), under the
        /// painted smoke (RM_SmokePaint.RenderQueue), so the smoke keeps its grey (judge of ba57b1886b33: drawn over the
        /// smoke, the tint turned grass smoke pink-red and the tar bank see-through).</summary>
        public const int GroundTintQueue = 3120;

        /// <summary>The optical density at which one cell's patch of sky is 63% covered (its cover is 1 - exp(-column /
        /// RednessScale)). Display constant (guess), not a bar.</summary>
        public const double RednessScale = 0.25;
        /// <summary>The share of the map's sky the pall must cover for the sky to go 63% of the way to full red. Display
        /// constant (guess), not a bar: with it a staged pall over a tenth of the dense stage map reads amber-to-red, and a
        /// grass fire's own bank (a few hundred smoky cells of 40 000) leaves the light readable (SkyTests).</summary>
        public const double CoverScale = 0.10;
        /// <summary>Amber, then red: the colours the sunlight is pulled toward (r, g, b).</summary>
        public static readonly double[] Amber = { 1.0, 0.62, 0.28 };
        public static readonly double[] Red = { 0.92, 0.28, 0.16 };

        /// <summary>Direct Sun on a cell: a pure function of geometry (standing ruling §Direct Sun). sunGlow: the
        /// celestial sun glow (0 at night .. 1 at a high sun); roofed or in a declared shade (a canopy, a parasol): none.</summary>
        public static double DirectSun(double sunGlow, bool roofed, bool shaded) =>
            roofed || shaded ? 0.0 : Math.Max(0.0, Math.Min(1.0, sunGlow));

        /// <summary>One cell's share of sky cover: 1 - exp(-column / RednessScale), 0 clear .. 1 opaque. Bounded: an
        /// opaque column covers its own patch of sky and no more.</summary>
        public static double CellCover(double column) => column <= 0 ? 0.0 : 1.0 - Math.Exp(-column / RednessScale);

        /// <summary>The pall's cover of the map's sky: the mean CellCover over every cell (0 clear .. 1 a sky-wide opaque
        /// pall). The game has one sky colour per map, so the light path that colours it is the whole map's sky: one
        /// smoky bank covers its own share, never the map (his early look, 2026-12-04: a local bank read as a 98% red
        /// map under the thickest-disc rule). column: map-sized, y * width + x, every layer the sunlight crosses.</summary>
        public static double PallCover(double[] column, int width, int height)
        {
            if (column == null || column.Length == 0) return 0.0;
            if (column.Length != width * height) throw new ArgumentException("column is not width x height");
            double sum = 0.0;
            for (int i = 0; i < column.Length; i++) sum += CellCover(column[i]);
            return sum / column.Length;
        }

        /// <summary>The sky's redness, 0 clear .. 1 full red, from the pall's cover of the map's sky. Red sun off: 0.</summary>
        public static double Redness(double cover, RM_IgnitionSettingsData settings)
        {
            if (settings != null && !settings.RedSunEnabled) return 0.0;
            return cover <= 0 ? 0.0 : 1.0 - Math.Exp(-cover / CoverScale);
        }

        /// <summary>The map's sky redness from its smoke column: Redness(PallCover(column)).</summary>
        public static double MapRedness(double[] column, int width, int height, RM_IgnitionSettingsData settings) =>
            Redness(PallCover(column, width, height), settings);

        /// <summary>Pull a light colour toward amber (the first half of the redness) then red, keeping its brightness so
        /// the map stays readable (the glow, which drives plants and solar power, is never touched).</summary>
        public static void Tint(double r, double g, double b, double redness, out double ro, out double go, out double bo)
        {
            ro = r; go = g; bo = b;
            if (redness <= 0) return;
            double a = Math.Min(1.0, redness * 2.0), d = Math.Max(0.0, redness * 2.0 - 1.0);
            double tr = Amber[0] + (Red[0] - Amber[0]) * d, tg = Amber[1] + (Red[1] - Amber[1]) * d, tb = Amber[2] + (Red[2] - Amber[2]) * d;
            double lum = Math.Max(r, Math.Max(g, b));
            ro = r + (tr * lum - r) * a;
            go = g + (tg * lum - g) * a;
            bo = b + (tb * lum - b) * a;
        }

        /// <summary>How far the sky tint moves the map's light: the largest change it makes to a channel of white light
        /// (0 none .. 0.84 at full red). The tint pulls toward amber's blue (0.28) first, so the blue channel moves most.</summary>
        public static double TintShift(double redness)
        {
            Tint(1.0, 1.0, 1.0, redness, out double r, out double g, out double b);
            return Math.Max(Math.Abs(1.0 - r), Math.Max(Math.Abs(1.0 - g), Math.Abs(1.0 - b)));
        }

        /// <summary>The sky sign comes on when the tint moves a channel of the light this far: about the step in a colour
        /// that the eye can just tell (Weber fraction about 1 to 2%). Display constant (from that textbook step), not a bar.</summary>
        public const double PallSignOn = 0.02;
        /// <summary>The sign goes off when the tint is back under this: half the on step, so a pall that hovers at the
        /// edge does not blink the sign on and off at each sky step.</summary>
        public const double PallSignOff = 0.01;

        /// <summary>Is the sky sign shown (the "smoky sky" condition in the list at the top right, as vanilla shows a
        /// volcanic winter or a toxic fallout)? No hue change without a sign (his second look, 2026-12-05: "the whole map
        /// turned grey in hue with no sign"). shown: whether it is shown now (the hysteresis).</summary>
        public static bool PallSign(double redness, bool shown) => TintShift(redness) >= (shown ? PallSignOff : PallSignOn);

        /// <summary>The sunlight on one cell's ground, pulled toward amber then red by the smoke over that cell (its own
        /// CellCover, 0 clear .. 1 opaque): under a thick local bank the light goes red, the clear ground beside it keeps its
        /// colour (plan.md §Red sun, "along the light path"). No sunlight (roofed, shaded, night): none. Red sun off: none.</summary>
        public static double GroundTint(double column, double directSun, RM_IgnitionSettingsData settings) =>
            (settings != null && !settings.RedSunEnabled) || directSun <= 0 ? 0.0 : CellCover(column);

        /// <summary>The ground tint that shows through the painted smoke of its cell: a cloud of opacity `smokeOpacity`
        /// hides the lit ground in that share (the reddened ground under a dense bank read as pink smoke, live 2026-12-05).</summary>
        public static double GroundTintUnder(double tint, double smokeOpacity) =>
            Math.Max(0.0, tint) * Math.Max(0.0, 1.0 - Math.Max(0.0, Math.Min(1.0, smokeOpacity)) / 0.8);

        /// <summary>The ground tint's alpha at full tint (1.0): the per-cell quads' 0.22 kept (display constant, not a bar).</summary>
        public const double GroundTintAlpha = 0.22;

        /// <summary>The ground tint at the corner (x, z) of the cell grid (the lower-left corner of cell (x, z)): the mean of
        /// the four cells that share it. The game draws each lit cell and its ring as a quad with these corner values, so
        /// the tint runs on across a cell edge and fades out over the ring instead of stepping at the cell grid (a blind
        /// judge of the drift frames, 2026-12-05: "an orange-brown rectangular halo with a stepped outline"). Each corner's
        /// hat integrates to one cell, so the drawn total equals the cells' total.</summary>
        public static double GroundTintCorner(Func<int, int, double> under, int x, int z) =>
            0.25 * (under(x - 1, z - 1) + under(x, z - 1) + under(x - 1, z) + under(x, z));

        /// <summary>The ground tint as the game draws it at map point (fx, fz) in cells, 0 .. 1, from each cell's shown tint
        /// `under(x, z)` (GroundTintUnder; 0 off the map or unlit): the cell's quad, corners GroundTintCorner, split along
        /// its (0,0)-(1,1) diagonal as HeatAshSky lays the triangles (0,1,2) and (0,2,3) over the vertices (0,0), (0,1),
        /// (1,1), (1,0), and linear in each triangle as the GPU interpolates vertex colour.</summary>
        public static double GroundTintDrawn(Func<int, int, double> under, double fx, double fz)
        {
            int x = (int)Math.Floor(fx), z = (int)Math.Floor(fz);
            double u = fx - x, v = fz - z;
            double c00 = GroundTintCorner(under, x, z), c11 = GroundTintCorner(under, x + 1, z + 1);
            return v >= u
                ? (1 - v) * c00 + (v - u) * GroundTintCorner(under, x, z + 1) + u * c11
                : (1 - u) * c00 + (u - v) * GroundTintCorner(under, x + 1, z) + v * c11;
        }

        /// <summary>The warm highlight on a water cell: the sky's redness where the sun lights the water, none in shade
        /// (no uniform recolour of every water cell).</summary>
        public static double WaterTint(double redness, bool water, double directSun) =>
            water && directSun > 0 ? Math.Max(0.0, Math.Min(1.0, redness)) : 0.0;
    }

    public static class RM_ShimmerKernel
    {
        /// <summary>The soft edge's share of its source's shimmer, one cell out. Nothing reaches farther (a narrow edge).</summary>
        public const double EdgeShare = 0.4;

        /// <summary>Shimmer over one hot cell. heat: Ignition's source heat there (fire, lit hearth, working stove or
        /// smelter, declared HeatSource); surface: a hot outdoor surface, which shimmers only in Direct Sun; pawn: a pawn
        /// stands there (its silhouette stays sharp).</summary>
        public static double At(double heat, bool surface, double directSun, bool pawn, RM_IgnitionSettingsData settings)
        {
            if (settings != null && !settings.ShimmerEnabled) return 0.0;
            if (heat <= 0 || pawn) return 0.0;
            if (surface && directSun <= 0) return 0.0;
            double scale = settings != null ? Math.Max(0.0, (double)settings.ShimmerStrength) : 1.0;
            return Math.Min(1.0, heat) * scale;
        }

        /// <summary>Wall heat (RM_HotWallRule's 0..100 far-face state) below which the face shows no cue: the heat at
        /// which the far face starts to radiate harm to the next cell (a quarter of a fully grown open fire).</summary>
        public const double WallCueHeat = 25.0;

        /// <summary>Shimmer over the open cells against a hot wall's face (plan.md: "A hot wall radiates from its hot face";
        /// §Hot walls: "Show a local heat cue with the shimmer on"). 0 below WallCueHeat; rises to 1 at a wall at full
        /// heat; the shimmer switch and strength apply as to every source.</summary>
        public static double WallFace(double wallHeat, RM_IgnitionSettingsData settings)
        {
            if (settings != null && !settings.ShimmerEnabled) return 0.0;
            if (!(wallHeat > WallCueHeat)) return 0.0;
            double scale = settings != null ? Math.Max(0.0, (double)settings.ShimmerStrength) : 1.0;
            return Math.Min(1.0, (wallHeat - WallCueHeat) / (100.0 - WallCueHeat)) * scale;
        }

        /// <summary>Lay the shimmer of each (cell, strength) into field, with a soft edge of EdgeShare on the 8 neighbours.</summary>
        public static void Spread(double[] field, int width, int height, IEnumerable<(int Cell, double Strength)> sources)
        {
            foreach ((int c, double s) in sources)
            {
                if (s <= 0) continue;
                int cx = c % width, cz = c / width;
                for (int dz = -1; dz <= 1; dz++)
                    for (int dx = -1; dx <= 1; dx++)
                    {
                        int x = cx + dx, z = cz + dz;
                        if (x < 0 || z < 0 || x >= width || z >= height) continue;
                        double v = dx == 0 && dz == 0 ? s : s * EdgeShare;
                        int i = z * width + x;
                        if (v > field[i]) field[i] = v;
                    }
            }
        }
    }
}
