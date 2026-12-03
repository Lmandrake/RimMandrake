// Red sun, Direct Sun and heat shimmer: Verse-free decisions (bars red_sun and shimmer). Game/HeatAshSky.cs reads the map's
// smoke, roofs, declared shade, sun glow and source heat, and calls these. The draw (sky colour, the water highlight, the
// heat-distortion flecks) only shows what these return.
using System;
using System.Collections.Generic;

namespace RimMandrake.Ignition
{
    public static class RM_SkyKernel
    {
        /// <summary>Radius in cells of the patch of sky a pall must fill to read as a pall: a player looking at the map
        /// sees a sky tinted by a broad smoke cover, not by one smoky cell. Display constant (guess), not a bar.</summary>
        public const int PallRadius = 6;
        /// <summary>The optical density at which the sky has gone 63% of the way to full red. Display constant (guess).</summary>
        public const double RednessScale = 0.25;
        /// <summary>Amber, then red: the colours the sunlight is pulled toward (r, g, b).</summary>
        public static readonly double[] Amber = { 1.0, 0.62, 0.28 };
        public static readonly double[] Red = { 0.92, 0.28, 0.16 };

        /// <summary>Direct Sun on a cell: a pure function of geometry (standing ruling §Direct Sun). sunGlow: the
        /// celestial sun glow (0 at night .. 1 at a high sun); roofed or in a declared shade (a canopy, a parasol): none.</summary>
        public static double DirectSun(double sunGlow, bool roofed, bool shaded) =>
            roofed || shaded ? 0.0 : Math.Max(0.0, Math.Min(1.0, sunGlow));

        /// <summary>The optical density of the pall on the light path: the smoke column (per cell, every layer the sunlight
        /// crosses) averaged over the thickest PallRadius disc on the map. column: map-sized, y * width + x.</summary>
        public static double PallDensity(double[] column, int width, int height, int radius = PallRadius)
        {
            var hot = new List<int>();
            for (int i = 0; i < column.Length; i++) if (column[i] > 0) hot.Add(i);
            if (hot.Count == 0) return 0.0;
            int r2 = radius * radius;
            var offsets = new List<(int X, int Z)>();
            for (int dz = -radius; dz <= radius; dz++)
                for (int dx = -radius; dx <= radius; dx++)
                    if (dx * dx + dz * dz <= r2) offsets.Add((dx, dz));

            // Each smoky cell contributes to every disc that contains it, including discs with clear centres.
            var sums = new double[column.Length];
            double best = 0.0;
            foreach (int c in hot)
            {
                int cx = c % width, cz = c / width;
                foreach ((int dx, int dz) in offsets)
                {
                    int x = cx + dx, z = cz + dz;
                    if (x < 0 || x >= width || z < 0 || z >= height) continue;
                    int i = z * width + x;
                    sums[i] += column[c];
                    best = Math.Max(best, sums[i]);
                }
            }
            return best / offsets.Count;
        }

        /// <summary>The sky's redness, 0 clear .. 1 full red, from the pall's optical density. Red sun off: 0.</summary>
        public static double Redness(double density, RM_IgnitionSettingsData settings)
        {
            if (settings != null && !settings.RedSunEnabled) return 0.0;
            return density <= 0 ? 0.0 : 1.0 - Math.Exp(-density / RednessScale);
        }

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
