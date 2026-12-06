using System;

namespace RimMandrake.CreatureBehaviors
{
    /// <summary>
    /// DirectSun 0.1.0, the mountain layer (bars mountain_long_shadow, inv_mountain_shade; rules R_height_by_depth,
    /// R_mined_mountain_stands, R_outcrop_is_rock, R_mountain_layer). Pure System.Math, so the offline SelfTest compiles
    /// this file as shipped (C_mountain_fake_map, C_band_rebuild_equal).
    ///
    /// The one input is a mask of the cells under a natural overhead mountain roof (thin or thick), read from the saved
    /// roof grid. A cell's height grows with its distance in cells from the nearest cell that is not under mountain roof:
    /// a wall's height at the edge, then <c>slope</c> per cell of depth, up to <c>peak</c> (design 1 of plan.md, "depth
    /// into the mass"). Mining the rock under the roof changes nothing (the roof stays); a cell whose roof is gone stops
    /// counting. Rock with no mountain roof is not in the mask: it casts through the shade grid's thing path, a wall's
    /// height (R_outcrop_is_rock).
    ///
    /// The band is cast by one sweep along the sun's direction: each cell carries the height of the shadow over it,
    /// S(c) = max(H(c), S(c - u) - tan E x |u|), where u is one cell step along the shadow. The cost is one pass over the
    /// map whatever the band's length, so the band carries no cast cap: it ends where the geometry ends it or at the map
    /// edge (R_mountain_layer). Off-map cells cast nothing and are not seeds of the distance field: a mass that runs off
    /// the map is read as continuing.
    /// </summary>
    public static class RM_MountainShade
    {
        /// <summary>A mountain's edge cell stands a wall's height: 1 on the staticSunShadowHeight scale that the shade
        /// grid gives a wall or natural rock (R_height_by_depth: "from a wall's height at the edge").</summary>
        public const float EdgeHeight = 1f;

        /// <summary>Height gained per cell of depth into the mass. Our own starting value (a tuning row, R_new_rows):
        /// three wall heights per cell, a flank of about 72 degrees, because RimWorld draws its mountains as sheer rock.
        /// A measured fact of the geometry (C_mountain_fake_map, 2026-12-06): a mass whose flank is atan(slope) steep
        /// throws only its edge's lee when the sun stands higher than that flank, so at slope 1 (45 degrees) a massif
        /// and a ridge threw the same one cell at E 45. At slope 3 a massif throws farther than a ridge under every sun
        /// below about 71 degrees. The bar asks only that a massif throw farther than a ridge and many times a wall's
        /// lee; sc_low_sun_flood informs the tuning.</summary>
        public const float DefaultSlope = 3f;

        /// <summary>The tallest a mass stands, in wall heights. Our own starting value (a tuning row, R_new_rows): a
        /// peak of 12 casts 12 x cot E from the core, about 21 cells at E 30 and 68 at E 10 less the core's depth, many
        /// times a wall's lee of 2 and 6 cells (C_mountain_fake_map prints the measured bands).</summary>
        public const float DefaultPeak = 12f;

        private const float Diagonal = 1.41421356f;

        /// <summary>Depth into the mass: 0 for a cell that is not in it, else the chamfer distance (1 per side step,
        /// sqrt 2 per diagonal step) to the nearest in-map cell that is not in it. A mass with no such cell anywhere
        /// reads float.PositiveInfinity.</summary>
        public static void Depth(bool[] mass, int width, int height, float[] depth)
        {
            int n = width * height;
            for (int i = 0; i < n; i++)
            {
                depth[i] = mass[i] ? float.PositiveInfinity : 0f;
            }
            // Forward pass: neighbours already visited are W, SW, S, SE (z ascending, x ascending).
            for (int z = 0; z < height; z++)
            {
                for (int x = 0; x < width; x++)
                {
                    int i = z * width + x;
                    if (!mass[i])
                    {
                        continue;
                    }
                    float d = depth[i];
                    if (x > 0) d = Math.Min(d, depth[i - 1] + 1f);
                    if (z > 0)
                    {
                        d = Math.Min(d, depth[i - width] + 1f);
                        if (x > 0) d = Math.Min(d, depth[i - width - 1] + Diagonal);
                        if (x < width - 1) d = Math.Min(d, depth[i - width + 1] + Diagonal);
                    }
                    depth[i] = d;
                }
            }
            // Backward pass: E, NE, N, NW.
            for (int z = height - 1; z >= 0; z--)
            {
                for (int x = width - 1; x >= 0; x--)
                {
                    int i = z * width + x;
                    if (!mass[i])
                    {
                        continue;
                    }
                    float d = depth[i];
                    if (x < width - 1) d = Math.Min(d, depth[i + 1] + 1f);
                    if (z < height - 1)
                    {
                        d = Math.Min(d, depth[i + width] + 1f);
                        if (x < width - 1) d = Math.Min(d, depth[i + width + 1] + Diagonal);
                        if (x > 0) d = Math.Min(d, depth[i + width - 1] + Diagonal);
                    }
                    depth[i] = d;
                }
            }
        }

        /// <summary>The height of a mass cell at this depth: 0 outside the mass (depth 0), a wall's height at the edge
        /// (depth 1), then slope per cell up to the peak. A peak under a wall's height reads a wall's height.</summary>
        public static float HeightAt(float depth, float slope, float peak)
        {
            if (!(depth > 0f))
            {
                return 0f;
            }
            float top = Math.Max(EdgeHeight, peak);
            if (float.IsPositiveInfinity(depth))
            {
                return top;
            }
            float h = EdgeHeight + Math.Max(0f, slope) * (depth - 1f);
            return h > top ? top : h;
        }

        /// <summary>Heights of every cell from the mask (Depth, then HeightAt).</summary>
        public static void Heights(bool[] mass, int width, int height, float slope, float peak, float[] heights)
        {
            Depth(mass, width, height, heights);
            for (int i = 0; i < width * height; i++)
            {
                heights[i] = HeightAt(heights[i], slope, peak);
            }
        }

        /// <summary>
        /// Casts the band into <paramref name="band"/> (cleared first): for each cell that is not in the mass, the shade
        /// 0..1 that the mountain throws on it. (dirX, dirZ): the way shadows fall, away from the sun.
        /// lengthPerHeight: cot E, the cells a unit of height throws. A cell is in the band when the shadow still stands
        /// above the ground at its near edge (half a step in, so an edge cell of height 1 throws the same cells as a
        /// wall's lee, RM_SunHeatMath.CastInto); the band's last cell eases to tipShade as a wall's tip does.
        /// Returns the count of band cells. With no sun vector or lengthPerHeight &lt;= 0 the band is empty.
        /// </summary>
        public static int CastBand(float[] heights, bool[] mass, int width, int height, float dirX, float dirZ,
            float lengthPerHeight, float tipShade, float[] band)
        {
            int n = width * height;
            Array.Clear(band, 0, n);
            float norm = (float)Math.Sqrt(dirX * dirX + dirZ * dirZ);
            if (norm < 1e-4f || !(lengthPerHeight > 0f))
            {
                return 0;
            }
            dirX /= norm;
            dirZ /= norm;
            float tanE = 1f / lengthPerHeight;
            float[] shadow = new float[n];
            int count = 0;
            bool xMajor = Math.Abs(dirX) >= Math.Abs(dirZ);
            // One cell step u along the shadow: unit along the major axis, the minor component a fraction of a cell.
            float m = xMajor ? Math.Abs(dirX) : Math.Abs(dirZ);
            float ux = dirX / m, uz = dirZ / m;
            float stepLen = 1f / m;
            float drop = tanE * stepLen;
            int outerN = xMajor ? width : height;
            int innerN = xMajor ? height : width;
            int outerSign = (xMajor ? ux : uz) >= 0f ? 1 : -1;
            float minor = xMajor ? uz : ux; // in [-1, 1]
            for (int k = 0; k < outerN; k++)
            {
                int o = outerSign > 0 ? k : outerN - 1 - k;
                int oUp = o - outerSign;
                for (int j = 0; j < innerN; j++)
                {
                    int x = xMajor ? o : j;
                    int z = xMajor ? j : o;
                    int i = z * width + x;
                    float up = 0f;
                    if (oUp >= 0 && oUp < outerN)
                    {
                        // The upstream point sits at (oUp, j - minor) on the previous line: interpolate its two cells.
                        float pj = j - minor;
                        int j0 = (int)Math.Floor(pj);
                        float f = pj - j0;
                        float a = ShadowAt(shadow, width, height, xMajor, oUp, j0, innerN);
                        float b = f > 1e-6f ? ShadowAt(shadow, width, height, xMajor, oUp, j0 + 1, innerN) : 0f;
                        up = a * (1f - f) + b * f;
                    }
                    float carried = up - drop;
                    float h = heights[i];
                    shadow[i] = Math.Max(h, Math.Max(0f, carried));
                    if (!mass[i])
                    {
                        float nearEdge = up - 0.5f * drop;
                        if (nearEdge > 0f)
                        {
                            float s = carried >= 0f ? 1f : tipShade + (1f - tipShade) * Clamp01(nearEdge / (0.5f * drop));
                            band[i] = s;
                            count++;
                        }
                    }
                }
            }
            return count;
        }

        private static float ShadowAt(float[] shadow, int width, int height, bool xMajor, int o, int j, int innerN)
        {
            if (j < 0 || j >= innerN)
            {
                return 0f;
            }
            int x = xMajor ? o : j;
            int z = xMajor ? j : o;
            return shadow[z * width + x];
        }

        /// <summary>The band length along one line of cells: from the cell after (x, z) in the shadow's direction, the
        /// count of consecutive band cells (the live and offline checks read it the same way).</summary>
        public static int RunLength(float[] band, int width, int height, int x, int z, int stepX, int stepZ)
        {
            int len = 0;
            for (int t = 1; ; t++)
            {
                int cx = x + stepX * t, cz = z + stepZ * t;
                if (cx < 0 || cz < 0 || cx >= width || cz >= height || !(band[cz * width + cx] > 0f))
                {
                    return len;
                }
                len++;
            }
        }

        /// <summary>DirectSun 0.1.0 (bar mountain_band_drawn; rule R_drawn_band_one_layer): stamps the mountain band into
        /// the map's shared rendered-shadow alpha layer (`alpha`, row-major texW x texH at `texelsPerCell` per cell) by
        /// max, so the band and any drawn tree crown form one shadow without stacking darker. Each texel samples `band`
        /// bilinearly across cell centres (x + 0.5, z + 0.5): at every band cell's centre texel the alpha equals the
        /// cell's band shade, at every non-band cell's centre it equals 0, and along the band's edge it eases smoothly
        /// across one cell. Returns the count of band cells (`band[i] > 0`). Pure System.Math, compiled offline.</summary>
        public static int StampBandShadow(float[] alpha, int texW, int texH, int texelsPerCell, float[] band,
            int width, int height)
        {
            if (alpha == null || band == null || width <= 0 || height <= 0 || texelsPerCell <= 0
                || texW < width * texelsPerCell || texH < height * texelsPerCell || band.Length < width * height)
            {
                return 0;
            }
            int cells = 0;
            for (int i = 0; i < width * height; i++)
            {
                if (band[i] > 0f)
                {
                    cells++;
                }
            }
            if (cells == 0)
            {
                return 0;
            }
            float inv = 1f / texelsPerCell;
            for (int tz = 0; tz < texH; tz++)
            {
                float vz = (tz + 0.5f) * inv - 0.5f;
                int z0 = (int)Math.Floor(vz);
                float fz = vz - z0;
                int z1 = z0 + 1;
                if (z0 < 0) z0 = 0; else if (z0 >= height) z0 = height - 1;
                if (z1 < 0) z1 = 0; else if (z1 >= height) z1 = height - 1;
                int row0 = z0 * width;
                int row1 = z1 * width;
                int texRow = tz * texW;
                for (int tx = 0; tx < texW; tx++)
                {
                    float vx = (tx + 0.5f) * inv - 0.5f;
                    int x0 = (int)Math.Floor(vx);
                    float fx = vx - x0;
                    int x1 = x0 + 1;
                    if (x0 < 0) x0 = 0; else if (x0 >= width) x0 = width - 1;
                    if (x1 < 0) x1 = 0; else if (x1 >= width) x1 = width - 1;
                    float b00 = band[row0 + x0];
                    float b10 = band[row0 + x1];
                    float b01 = band[row1 + x0];
                    float b11 = band[row1 + x1];
                    if (b00 <= 0f && b10 <= 0f && b01 <= 0f && b11 <= 0f)
                    {
                        continue;
                    }
                    float top = b00 + (b10 - b00) * fx;
                    float bot = b01 + (b11 - b01) * fx;
                    float a = Clamp01(top + (bot - top) * fz);
                    int ti = texRow + tx;
                    if (a > alpha[ti])
                    {
                        alpha[ti] = a;
                    }
                }
            }
            return cells;
        }

        private static float Clamp01(float v)
        {
            return v < 0f ? 0f : (v > 1f ? 1f : v);
        }
    }

    /// <summary>
    /// RIMMANDRAKE_SPREAD_SHADE_GRID_RECOMPUTE_OVER_ITS_INTERVAL (DirectSun bundle_0_1_0.md step 3): slices the shade
    /// grid's periodic cell scan across ticks so a full-map recompute never stalls one tick. Pure System.Math, compiled
    /// as shipped by the SelfTest.
    /// </summary>
    public static class RM_ShadeSweepKernel
    {
        /// <summary>Slices of a spread recompute: 64 ticks (~1 s at speed 1) keeps each tick to ~1,000 cells on a
        /// 250x250 map (~1-2 ms, well under the 50 ms freeze bar and under one 16 ms frame).</summary>
        public const int DefaultSlices = 64;

        /// <summary>The half-open cell range [start, end) that `slice` (0 .. slices-1) scans out of `totalCells`. Every
        /// cell 0 .. totalCells-1 is visited once across slices 0 .. slices-1 with no gap and no overlap.</summary>
        public static void SliceRange(int totalCells, int slice, int slices, out int start, out int end)
        {
            if (totalCells <= 0 || slices <= 0 || slice < 0 || slice >= slices)
            {
                start = 0;
                end = 0;
                return;
            }
            start = (int)((long)totalCells * slice / slices);
            end = (int)((long)totalCells * (slice + 1) / slices);
        }
    }

    /// <summary>
    /// DirectSun 0.1.0, the light share (bar shade_takes_light; rules R_light_share, R_glow_untouched,
    /// R_tree_never_shades_itself, R_mirror_light). Pure System.Math, compiled as shipped by the SelfTest (C_light_share).
    ///
    /// Shade lowers only the sun's share of the light that sun-fed things read: share = 1 - shade x (1 - floor), never
    /// under the diffuse floor (the sky's light that no lee takes). A plant's light factor is the larger of what the
    /// lamps give it and what the shaded sky gives it, each through the plant's own light needs (vanilla's
    /// GrowthRateFactorFor_Light). So a crop that grows in the sun grows slower in shade and never stops from shade
    /// alone, and a lamp still feeds it in full. The glow grid is never written: these functions take numbers in and
    /// return a number.
    /// </summary>
    public static class RM_LightShare
    {
        /// <summary>The share of the sun's light that the sky's diffuse light keeps in full shade. Our own starting value
        /// (a tuning row, R_new_rows; plan.md risks): clear-sky diffuse light is a smaller part of daylight, raised for
        /// play so that a crop in a lee still yields; the bar asks only "slower, never stops".</summary>
        public const float DefaultDiffuseFloor = 0.4f;

        /// <summary>The sun's share (floor..1) at a cell of this shade (0..1).</summary>
        public static float SunShare(float shade, float diffuseFloor)
        {
            float f = Clamp01(diffuseFloor);
            return 1f - Clamp01(shade) * (1f - f);
        }

        /// <summary>A plant's growth light factor. vanillaFactor: what vanilla computed (its light factor at the
        /// combined glow); sunFactor: the plant's factor at the sky's glow alone; lampFactor: its factor at the lamp glow
        /// alone; shade: the cast shade of its cell, its own crown left out. Off, or no shade: vanillaFactor exactly.</summary>
        public static float PlantLightFactor(float vanillaFactor, float sunFactor, float lampFactor, float shade,
            float diffuseFloor, bool enabled)
        {
            if (!enabled || !(shade > 0f))
            {
                return vanillaFactor;
            }
            float shaded = sunFactor * SunShare(shade, diffuseFloor);
            float v = Math.Max(lampFactor, shaded);
            // Shade never adds light: a lamp-fed plant reads what vanilla gives it.
            return v > vanillaFactor ? vanillaFactor : v;
        }

        /// <summary>The shade that a plant's own growth reads (R_tree_never_shades_itself): where the crown that shades
        /// its cell most is its own, the cast shade without the crown layer; else the full cast shade. A tree under a
        /// stronger crown of another tree reads that crown.</summary>
        public static float ShadeForSelf(float castWithCrowns, float castWithoutCrowns, bool ownCrownTopsCell)
        {
            return ownCrownTopsCell ? castWithoutCrowns : castWithCrowns;
        }

        /// <summary>A panel's output factor: the mean sun share over its cells that are not roofed (vanilla already
        /// takes the roofed cells out). cellShade: the cast shade of each unroofed cell. 1 with no cells or off.</summary>
        public static float PanelFactor(float[] cellShade, int count, float diffuseFloor, bool enabled)
        {
            if (!enabled || count <= 0)
            {
                return 1f;
            }
            float sum = 0f;
            for (int i = 0; i < count; i++)
            {
                sum += SunShare(cellShade[i], diffuseFloor);
            }
            return sum / count;
        }

        private static float Clamp01(float v)
        {
            return v < 0f ? 0f : (v > 1f ? 1f : v);
        }
    }
}
