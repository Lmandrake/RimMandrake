// The paint of Ignition smoke (plan.md §Plumes: "Paint the same sampled density used by breath, eye effects and sight").
// Verse-free: the game's section layer (Game/SmokePaint.cs) asks this law what to draw on each cell, and where.
//
// Repair of the second-look staging faults (RIMMANDRAKE_FIX_IGNITION_SMOKE_SIX_FAULTS_BEFORE_HIS_SECOND_LOOK):
// - opacity is a soft, never-flat curve of density times the material's optical thickness: a broad fire's plume thins with
//   distance instead of painting one top step (Opacity), and a tar bank is optically thick (Thickness);
// - every smoke colour except weather dust is a neutral grey, drawn after the game's light (PaintAfterLight), so the
//   red-sun sky and firelight never turn it pink or orange; daylight dims it by Brightness only;
// - a cell mixes the materials of its neighbourhood (Mix), so two kinds of smoke meet in a soft band, not a hard edge;
// - each cloud quad is clipped to the section that draws it (Clip), and a section draws the clipped clouds of its
//   neighbours' cells too: every pixel is drawn by one section only, so no seam can depend on which section draws first.
// His early look (2026-12-04, "diffuse out and sparsify"): thin smoke paints as sparse wisps of one faint step (Wisp).
using System;
using System.Collections.Generic;

namespace RimMandrake.Ignition
{
    public static class RM_SmokePaint
    {
        /// <summary>Opacity steps of the painted smoke (one material per step and smoke material).</summary>
        public const int Levels = 16;
        /// <summary>The most opaque one cloud ever paints: the ground and pawns stay faintly readable through a bank.</summary>
        public const double MaxAlpha = 0.8;
        /// <summary>Loose puffs passing overhead, and a room's roof layer, show at this share of their density: the player
        /// sees them, and the head sample (what a pawn breathes) still reads as the stronger smoke.</summary>
        public const double OverheadWeight = 0.45;
        public const double RoofWeight = 0.45;
        /// <summary>The smoke is drawn after the game's lighting (a post-light shader): only Brightness dims it.</summary>
        public const bool PaintAfterLight = true;
        /// <summary>The render queue of the painted smoke: after the lighting overlay (3100) and the red-sun tint
        /// (RM_SkyKernel.GroundTintQueue), under the fog of war (3175).</summary>
        public const int RenderQueue = 3150;
        /// <summary>The faintest the smoke gets in the dark (keeps dawn/dusk campfire, grass and tar plumes readable
        /// against firelit and unlit soil instead of collapsing to dirt luminance).</summary>
        public const double NightBrightness = 0.62;
        /// <summary>How far one cloud quad reaches past its own cell, at most (grow + offset): under one cell.</summary>
        public const double MaxReach = 0.8;

        /// <summary>The density one cell shows: its head sample, or a fainter share of what lies above it.</summary>
        public static double Shown(double head, double overhead, double roofLayer) =>
            Math.Max(Math.Max(0.0, head), Math.Max(OverheadWeight * Math.Max(0.0, overhead), RoofWeight * Math.Max(0.0, roofLayer)));

        /// <summary>Optical thickness per unit of density of a smoke material (its runtime surface ordinal): soot-rich tar and
        /// blast smoke hide far more than the same amount of pale grass smoke.</summary>
        public static double Thickness(int material)
        {
            if (material == RM_SmokeMaterialSurface.Ordinal(SmokeMaterialKind.Grass)) return 0.9;
            if (material == RM_SmokeMaterialSurface.Ordinal(SmokeMaterialKind.Tar)) return 12.0;
            if (material == RM_SmokeMaterialSurface.Ordinal(SmokeMaterialKind.Blast)) return 3.0;
            if (material == RM_SmokeMaterialSurface.Ordinal(SmokeMaterialKind.Weather)) return 1.5;
            // ordinary fire smoke (wood, a campfire, a building): thicker than pale grass smoke, thinner than blast smoke.
            // At 1.5 a lone lit campfire's plume (head density 0.09 two cells downwind, read live) painted at opacity 0.10
            // and showed nothing over dark soil (judge look LOOK-Ignition-live_game-1-469e17, selftest_campfire_plume_reads.py)
            return 2.9;
        }

        /// <summary>The most opaque one cloud of a material paints: a dark tar bank hides more of the ground than other smoke
        /// but stays smoke, not a flat fill (his words at the 0.2.0 walk, 2026-12-11: "absolutely midnight black ... no
        /// texture"); every other smoke stops at MaxAlpha. Never 1: the ground stays readable.
        /// Blast smoke stops at RM_BlastSmokeShow.FlightSightAlpha: drawn after the light over every layer, it must leave a
        /// pawn or a thing thrown through it readable (bar blast_show_smoke).</summary>
        public static double MaxAlphaOf(int material) =>
            material == RM_SmokeMaterialSurface.Ordinal(SmokeMaterialKind.Tar) ? 0.85
            : material == RM_SmokeMaterialSurface.Ordinal(SmokeMaterialKind.Blast) ? RM_BlastSmokeShow.FlightSightAlpha
            : MaxAlpha;

        /// <summary>The opacity of one cell's cloud: 0 below IgnitionMath.VisibleThreshold, then maxAlpha * (1 - e^-(k d)),
        /// which still rises at a broad fire's densities (no flat top step).</summary>
        public static double Opacity(double shown, double thickness, double maxAlpha = MaxAlpha)
        {
            if (!(shown > IgnitionMath.VisibleThreshold)) return 0.0;
            return Math.Max(0.0, Math.Min(0.95, maxAlpha)) * (1.0 - Math.Exp(-Math.Max(0.0, thickness) * shown));
        }

        public static double Opacity(double shown, int material) => Opacity(shown, Thickness(material), MaxAlphaOf(material));

        /// <summary>The one faint step that thin smoke paints at (his early look, 2026-12-04: thinning smoke should "diffuse
        /// out and sparsify"). A cell thinner than this paints a wisp of this opacity or nothing (Wisp). A wisp must still
        /// show: at 0.15 a grey wisp over soil of luminance 0.26 stood out by 0.03 (about 8 of 255) and a lone campfire's
        /// plume read as no smoke at all (judge look LOOK-Ignition-live_game-1-469e17); at 0.35 it stands out by 0.074.</summary>
        public const double WispAlpha = 0.35;

        /// <summary>What a cell of the given opacity paints: at or above WispAlpha, its own opacity; thinner, a wisp of
        /// WispAlpha on a share opacity / WispAlpha of the cells (a stable hash of the cell picks which) and nothing on the
        /// rest. The mean over a patch is the smoke's own opacity, so the paint still reads the one sample; a thinning cloud
        /// breaks into fewer and fewer wisps instead of a smooth disc whose faint edge recedes.</summary>
        public static double Wisp(double opacity, int x, int z) => Wisp(opacity, x, z, WispAlpha);

        /// <summary>Wisp with another wisp step.</summary>
        public static double Wisp(double opacity, int x, int z, double wispAlpha)
        {
            if (!(opacity > 0.0)) return 0.0;
            if (opacity >= wispAlpha) return opacity;
            return Hash01(x, z, 7) < opacity / wispAlpha ? wispAlpha : 0.0;
        }

        /// <summary>The name of the smoke under the cursor (his early look, 2026-12-04: "We likely want 'smokey' or some other
        /// identifier to appear when the cursor hovers over a smoke-filled area"), from the one sample the paint reads (shown,
        /// RM_SmokePaint.Shown) and its material: null where nothing paints; else a thickness word from the cell's opacity
        /// (Thin, Thick, Dense) and its kind ("grass smoke", "tar smoke", "blast smoke", "dust haze", "smoke").</summary>
        public static string HoverWord(double shown, int material, bool paints)
        {
            if (!paints || !(shown > IgnitionMath.VisibleThreshold)) return null;
            double op = Opacity(shown, material);
            string thick = op < 0.2 ? "Thin" : op < 0.5 ? "Thick" : "Dense";
            string kind = material == RM_SmokeMaterialSurface.Ordinal(SmokeMaterialKind.Grass) ? "grass smoke"
                : material == RM_SmokeMaterialSurface.Ordinal(SmokeMaterialKind.Tar) ? "tar smoke"
                : material == RM_SmokeMaterialSurface.Ordinal(SmokeMaterialKind.Blast) ? "blast smoke"
                : material == RM_SmokeMaterialSurface.Ordinal(SmokeMaterialKind.Weather) ? "dust haze"
                : "smoke";
            return thick + " " + kind;
        }

        /// <summary>0: nothing painted; 1..Levels: the opacity step of an opacity in (0, MaxAlpha].</summary>
        public static int Level(double opacity)
        {
            if (!(opacity > 0.0)) return 0;
            int l = (int)Math.Ceiling(Math.Min(1.0, opacity / MaxAlpha) * Levels);
            return Math.Max(1, Math.Min(Levels, l));
        }

        public static double AlphaOf(int level) => MaxAlpha * Math.Max(0, Math.Min(Levels, level)) / Levels;

        /// <summary>The colour of a smoke material (its runtime surface ordinal, RM_SmokeMaterialSurface.Ordinal; -1 none reads
        /// as ordinary fire smoke). Neutral greys: grass, ordinary and blast smoke one darker grey, tar a dark grey; only
        /// weather dust keeps its sandy tint.</summary>
        public static void ColorOf(int material, out double r, out double g, out double b)
        {
            // `material` is the painted field's value: the runtime surface's ordinal (RM_SmokeMaterialSurface.Ordinal),
            // which differs from the kernel enum's order (blind round of 1ad125a7: grass painted as tar)
            // his pick at the second look, 2026-12-05 ("I preferred column C"): grass and ordinary fire smoke paint in
            // the darker grey of blast smoke (column C of IGNITION_0.1.0_SECOND_LOOK)
            if (material == RM_SmokeMaterialSurface.Ordinal(SmokeMaterialKind.Grass)) { r = 0.47; g = 0.47; b = 0.47; return; }   // grass smoke: thin (Thickness), column C's grey
            if (material == RM_SmokeMaterialSurface.Ordinal(SmokeMaterialKind.Tar)) { r = 0.13; g = 0.13; b = 0.13; return; }     // 0.2.0: the owner's list of kinds asks "black smoke" of chemfuel and "thick black smoke" of oil and tar (0.10 once read as a stain over dark soil, 0.20 with its pale crest as grey-blue haze over a burning pool)
            if (material == RM_SmokeMaterialSurface.Ordinal(SmokeMaterialKind.Blast)) { r = 0.47; g = 0.47; b = 0.47; return; }   // sooty blast smoke
            if (material == RM_SmokeMaterialSurface.Ordinal(SmokeMaterialKind.Weather)) { r = 0.66; g = 0.60; b = 0.52; return; } // a dusty weather bank
            r = 0.47; g = 0.47; b = 0.47;                                                                                          // ordinary fire smoke: column C's grey
        }

        /// <summary>The colour of one flow sheet over a material: layer 0 (smaller billow puffs) lifts toward a lighter
        /// neutral grey crest and layer 1 (broader drift layer) drops toward a deeper charcoal underside, so thick tar
        /// and smoke banks show visible billowing puffs and crevices instead of a flat dark stain.</summary>
        public static void FlowSheetColor(int material, int layer, out double r, out double g, out double b)
        {
            ColorOf(material, out r, out g, out b);
            bool tar = material == RM_SmokeMaterialSurface.Ordinal(SmokeMaterialKind.Tar);
            bool weather = material == RM_SmokeMaterialSurface.Ordinal(SmokeMaterialKind.Weather);
            double shift = layer <= 0 ? (tar ? 0.09 : weather ? 0.06 : 0.16) : -(tar ? 0.07 : weather ? 0.05 : 0.06);
            r = Math.Max(0.0, Math.Min(1.0, r + shift));
            g = Math.Max(0.0, Math.Min(1.0, g + shift));
            b = Math.Max(0.0, Math.Min(1.0, b + shift));
        }

        /// <summary>How bright the smoke paints under the sky's glow (0 night .. 1 noon): drawn after the light, the smoke
        /// takes the day's brightness here and never its hue.</summary>
        public static double Brightness(double skyGlow) =>
            NightBrightness + (1.0 - NightBrightness) * Math.Max(0.0, Math.Min(1.0, skyGlow));

        /// <summary>The two materials one cell paints and their shares (share1 + share2 = 1): every cell of the 3 x 3
        /// neighbourhood votes for its material with its shown density, the centre twice. A cell inside one kind of smoke
        /// paints that kind alone (share1 = 1, m2 = m1); a cell at the meeting of two kinds paints both.</summary>
        public static void Mix(int[] materials, double[] shown, out int m1, out double share1, out int m2, out double share2)
        {
            // materials/shown: 9 cells, index 4 the centre; a cell with no smoke has shown 0
            double w1 = 0, w2 = 0;
            m1 = materials[4]; m2 = materials[4];
            // one pass for the best material, one for the second (at most 9 distinct values: no allocation)
            for (int i = 0; i < 9; i++)
            {
                double w = Weight(materials, shown, materials[i]);
                if (w > w1 || (w == w1 && materials[i] < m1 && w > 0)) { w1 = w; m1 = materials[i]; }
            }
            for (int i = 0; i < 9; i++)
            {
                if (materials[i] == m1) continue;
                double w = Weight(materials, shown, materials[i]);
                if (w > w2 || (w == w2 && materials[i] < m2 && w > 0)) { w2 = w; m2 = materials[i]; }
            }
            if (!(w2 > 0)) { m2 = m1; share1 = 1.0; share2 = 0.0; return; }
            share1 = w1 / (w1 + w2);
            share2 = w2 / (w1 + w2);
        }

        private static double Weight(int[] materials, double[] shown, int m)
        {
            double w = 0;
            for (int i = 0; i < 9; i++)
                if (materials[i] == m && shown[i] > IgnitionMath.VisibleThreshold) w += i == 4 ? 2.0 * shown[i] : shown[i];
            return w;
        }

        /// <summary>A stable hash of a cell to [0, 1) (k picks one of several independent draws).</summary>
        public static double Hash01(int x, int z, int k)
        {
            unchecked
            {
                uint v = (uint)(x * 73856093) ^ (uint)(z * 19349663) ^ (uint)(k * 83492791);
                v ^= v >> 13; v *= 0x5bd1e995u; v ^= v >> 15; v *= 0x27d4eb2du; v ^= v >> 16;
                return (v & 0xFFFFFF) / 16777216.0;
            }
        }

        /// <summary>One cell's soft cloud quad: a little larger than the cell and jittered by the cell (stable between
        /// rebuilds), so neighbouring clouds overlap into one bank instead of a grid. flipU/flipV mirror the texture.</summary>
        public static void CloudQuad(int x, int z, out double x1, out double z1, out double x2, out double z2, out bool flipU, out bool flipV)
        {
            double grow = 0.35 + 0.25 * Hash01(x, z, 1), ox = -0.2 + 0.4 * Hash01(x, z, 2), oz = -0.2 + 0.4 * Hash01(x, z, 3);
            x1 = x - grow + ox; x2 = x + 1 + grow + ox;
            z1 = z - grow + oz; z2 = z + 1 + grow + oz;
            flipU = Hash01(x, z, 4) < 0.5;
            flipV = Hash01(x, z, 5) < 0.5;
        }

        // ---- The flow (his second look, 2026-12-05: the smoke sat "unchanging" and read as soot on the ground; he wants it
        // to change slowly and move). Two soft noise sheets, laid on the smoky cells with each cell's own opacity, pan with
        // the wind at the puffs' own speed, the second slower and off the wind's line, so the billows inside a plume drift
        // downwind and keep re-forming: vanilla's fog does the same with two panned textures (WeatherOverlayDualPanner).
        // The pan advances by game ticks, so a paused game holds still. Picked offline: smokedrift sim_paint.py, 2026-12-05.

        /// <summary>The flow texture's side in texels (one tile).</summary>
        public const int FlowTexSize = 128;
        /// <summary>Map cells one tile of each flow sheet spans (the billow size; picked by eye in the offline sim).</summary>
        public static readonly double[] FlowTileCells = { 6.0, 9.0 };
        /// <summary>Each sheet's pan speed as a share of the puffs' speed, and its angle off the wind (degrees).</summary>
        public static readonly double[] FlowSpeedShare = { 1.0, 0.6 };
        public static readonly double[] FlowSkewDeg = { 0.0, 35.0 };
        /// <summary>Cells per tick the puffs move per unit of wind strength (RM_PlumeKernel.Step: 0.36 * strength per air step).</summary>
        public const double FlowCellsPerTickPerStrength = 0.36 / IgnitionMath.AirStepTicks;
        /// <summary>The slowest a sheet pans (cells per tick: 0.12 cells a second at speed 1): calm smoke still churns, the
        /// two sheets drifting apart (bearings FlowCalmBearingDeg), never frozen.</summary>
        public const double FlowCalmCellsPerTick = 0.002;
        public static readonly double[] FlowCalmBearingDeg = { 30.0, 210.0 };

        private static readonly double[][] flowNoise = new double[2][];
        private static readonly double[] flowMean = new double[2];
        private static double[] cloudAlpha;

        /// <summary>Side in texels of the soft radially feathered cloud puff texture (<see cref="CloudAlpha"/>).</summary>
        public const int CloudTexSize = 128;

        /// <summary>Soft radially feathered cloud puff texture (<see cref="CloudTexSize"/>^2 alphas in [0, 1], clamped
        /// to 0 on the outer border): replaces vanilla GasCloudThickA's sharp vertical side cliffs so axis-aligned
        /// clipped smoke quads never form a straight upright cutoff edge at a plume fringe (walk_look_arrival_1 Run 12,
        /// Station 9). Mean alpha (~0.24) and peak (~0.54) match GasCloudThickA so plume density stays unchanged.</summary>
        public static double[] CloudAlpha()
        {
            if (cloudAlpha != null) return cloudAlpha;
            int n = CloudTexSize;
            var acc = new double[n * n];
            double c = (n - 1) * 0.5;
            double invR = 1.0 / (c - 1.5);
            for (int v = 0; v < n; v++)
                for (int u = 0; u < n; u++)
                {
                    double dx = (u - c) * invR, dy = (v - c) * invR;
                    double r = Math.Sqrt(dx * dx + dy * dy);
                    if (r >= 0.98) { acc[v * n + u] = 0.0; continue; }
                    // Multi-octave organic billow modulation (periodic on [0,1] then masked by radial falloff)
                    double b1 = CloudNoise(u, v, n, 4, 41);
                    double b2 = CloudNoise(u, v, n, 8, 53);
                    double b3 = CloudNoise(u, v, n, 16, 67);
                    double billow = 0.55 * b1 + 0.30 * b2 + 0.15 * b3;
                    // Domain-warped radial plateau + long gentle feather (r ~ 0.34..0.98) so outer boundary is
                    // softly billowy with zero straight-edge cutoff and mean alpha (~0.21) close to GasCloudThickA.
                    double rw = r + 0.08 * (billow - 0.5) * (1.0 - r);
                    double t = Math.Max(0.0, Math.Min(1.0, (0.98 - rw) / 0.64));
                    double radial = 0.55 * t + 0.45 * S(t);
                    acc[v * n + u] = Math.Max(0.0, Math.Min(0.62, radial * (0.55 + 0.12 * billow)));
                }
            return cloudAlpha = acc;
        }

        private static double CloudNoise(int u, int v, int n, int cells, int seed)
        {
            double fu = (double)u * cells / n, fv = (double)v * cells / n;
            int iu = (int)Math.Floor(fu), iv = (int)Math.Floor(fv);
            double tu = S(fu - iu), tv = S(fv - iv);
            double a = Hash01(iu % cells, iv % cells, seed), b = Hash01((iu + 1) % cells, iv % cells, seed);
            double c = Hash01(iu % cells, (iv + 1) % cells, seed), d = Hash01((iu + 1) % cells, (iv + 1) % cells, seed);
            return (a * (1 - tu) + b * tu) * (1 - tv) + (c * (1 - tu) + d * tu) * tv;
        }

        /// <summary>One flow sheet's texture: FlowTexSize^2 values in [0, 1] (index v * size + u), a three-octave value noise
        /// on a lattice that wraps, so the tile repeats with no seam; soft billows with clear gaps (a contrast curve).</summary>
        public static double[] FlowNoise(int layer)
        {
            layer = layer <= 0 ? 0 : 1;
            if (flowNoise[layer] != null) return flowNoise[layer];
            int n = FlowTexSize;
            var acc = new double[n * n];
            double amp = 1.0, tot = 0.0;
            for (int o = 0; o < 3; o++)
            {
                int cells = 4 << o, seed = (layer == 0 ? 11 : 23) + o;
                for (int v = 0; v < n; v++)
                {
                    double fv = (double)v * cells / n; int iv = (int)Math.Floor(fv); double tv = S(fv - iv);
                    for (int u = 0; u < n; u++)
                    {
                        double fu = (double)u * cells / n; int iu = (int)Math.Floor(fu); double tu = S(fu - iu);
                        double a = Hash01(iu % cells, iv % cells, seed), b = Hash01((iu + 1) % cells, iv % cells, seed);
                        double c = Hash01(iu % cells, (iv + 1) % cells, seed), d = Hash01((iu + 1) % cells, (iv + 1) % cells, seed);
                        acc[v * n + u] += amp * ((a * (1 - tu) + b * tu) * (1 - tv) + (c * (1 - tu) + d * tu) * tv);
                    }
                }
                tot += amp; amp *= 0.5;
            }
            double sum = 0.0;
            for (int i = 0; i < acc.Length; i++)
            {
                double t = Math.Max(0.0, Math.Min(1.0, (acc[i] / tot - 0.30) / 0.40));
                acc[i] = S(t);
                sum += acc[i];
            }
            flowMean[layer] = sum / acc.Length;
            return flowNoise[layer] = acc;
        }

        private static double S(double t) => t * t * (3 - 2 * t);

        /// <summary>The mean of one flow sheet's texture (FlowNoise).</summary>
        public static double FlowMean(int layer) { FlowNoise(layer); return flowMean[layer <= 0 ? 0 : 1]; }

        /// <summary>Each sheet's line of travel meanders about its bearing (degrees either side, and the meander's period
        /// in ticks): a texture panned along a fixed line comes back to itself whenever the line runs along the tile (a
        /// steady wind along x or a diagonal: 333 ticks at Ordinary), and his look scene holds the wind steady toward +x.
        /// The meander makes the path no line, so the layout does not loop (smoke_flow/far_ticks_show_a_different_layout).</summary>
        public static readonly double[] FlowMeanderDeg = { 25.0, 20.0 };
        public static readonly double[] FlowMeanderTicks = { 1700.0, 2600.0 };

        /// <summary>The bearing (radians) a sheet travels at game tick `tick` under the wind (windVx, windVz), and its speed
        /// in cells per tick: the puffs' speed times the sheet's share, off the wind by its skew and meander; at calm or a
        /// breath, the floor speed on the sheet's own calm bearing (with the meander).</summary>
        public static double FlowHeading(int layer, double windVx, double windVz, double tick, out double speed)
        {
            layer = layer <= 0 ? 0 : 1;
            double strength = Math.Sqrt(windVx * windVx + windVz * windVz), bearing;
            speed = strength * FlowCellsPerTickPerStrength * FlowSpeedShare[layer];
            if (speed >= FlowCalmCellsPerTick)
                bearing = Math.Atan2(windVz, windVx) + FlowSkewDeg[layer] * Math.PI / 180.0;
            else
            {
                speed = FlowCalmCellsPerTick;
                bearing = FlowCalmBearingDeg[layer] * Math.PI / 180.0;
            }
            return bearing + FlowMeanderDeg[layer] * Math.PI / 180.0 * Math.Sin(2.0 * Math.PI * tick / FlowMeanderTicks[layer]);
        }

        /// <summary>Move one sheet's pan (cells; it wraps at the tile) on from game tick `fromTick` by `ticks` ticks of the
        /// map's weather wind (windVx, windVz: strength along x and z, RM_IgnitionTypes WindSample.Vx/.Vy). 0 ticks
        /// (paused): no move. A long step is taken in pieces of at most 30 ticks (a tenth of the fastest meander's
        /// quarter), each on its midpoint heading; each piece moves the whole sheet rigidly, so nothing ever re-rolls.</summary>
        public static void FlowAdvance(ref double panX, ref double panZ, int layer, double windVx, double windVz, long fromTick, long ticks)
            => FlowAdvance(ref panX, ref panZ, layer, windVx, windVz, fromTick, ticks, FlowTileCells[layer <= 0 ? 0 : 1]);

        private static void FlowAdvance(ref double panX, ref double panZ, int layer, double windVx, double windVz, long fromTick, long ticks, double tile)
        {
            layer = layer <= 0 ? 0 : 1;
            if (ticks <= 0) return;
            double x = panX, z = panZ;
            for (long done = 0; done < ticks;)
            {
                long step = Math.Min(30L, ticks - done);
                double h = FlowHeading(layer, windVx, windVz, fromTick + done + 0.5 * step, out double speed);
                x += speed * Math.Cos(h) * step;
                z += speed * Math.Sin(h) * step;
                done += step;
            }
            panX = Wrap(x, tile);
            panZ = Wrap(z, tile);
        }

        private static double Wrap(double v, double p) { v %= p; return v < 0 ? v + p : v; }

        /// <summary>A sheet's texture coordinate at map point (x, z): the tile laid in world space, so neighbouring sections
        /// meet with no seam. The pan is applied as the material's texture offset (FlowOffset), not here.</summary>
        public static double FlowUV(double coord, int layer) => coord / FlowTileCells[layer <= 0 ? 0 : 1];

        /// <summary>The texture offset that shows a sheet panned by (panX, panZ) cells: the texel at a point is the one
        /// that lay `pan` upwind of it.</summary>
        public static void FlowOffset(double panX, double panZ, int layer, out double offU, out double offV)
        {
            double tile = FlowTileCells[layer <= 0 ? 0 : 1];
            offU = Wrap(-panX / tile, 1.0);
            offV = Wrap(-panZ / tile, 1.0);
        }

        /// <summary>A sheet's value at map point (x, z) under pan (panX, panZ): what the draw shows (FlowUV + FlowOffset,
        /// bilinear, wrapping). The tests and the offline check read it; the GPU does the same sum.</summary>
        public static double FlowAt(int layer, double x, double z, double panX, double panZ)
        {
            double[] t = FlowNoise(layer);
            FlowOffset(panX, panZ, layer, out double ou, out double ov);
            int n = FlowTexSize;
            double fu = Wrap(FlowUV(x, layer) + ou, 1.0) * n - 0.5, fv = Wrap(FlowUV(z, layer) + ov, 1.0) * n - 0.5;
            int iu = (int)Math.Floor(fu), iv = (int)Math.Floor(fv);
            double tu = fu - iu, tv = fv - iv;
            int u0 = ((iu % n) + n) % n, u1 = (u0 + 1) % n, v0 = ((iv % n) + n) % n, v1 = (v0 + 1) % n;
            return (t[v0 * n + u0] * (1 - tu) + t[v0 * n + u1] * tu) * (1 - tv) + (t[v1 * n + u0] * (1 - tu) + t[v1 * n + u1] * tu) * tv;
        }

        /// <summary>The vertex opacity of one flow sheet over a cell of opacity a: half the cell's opacity, so two sheets
        /// swing the smoke noticeably while keeping one-tick pan steps under half a paint level (BlobAlphaUnderFlow
        /// preserves the cell's mean opacity).</summary>
        public static double FlowSheetAlpha(double a) => 0.5 * Math.Max(0.0, Math.Min(1.0, a));

        /// <summary>The cloud quad's opacity under the two sheets, so the three together keep the cell's opacity a on
        /// average: 1 - (1 - blob)(1 - sheet0 * mean0)(1 - sheet1 * mean1) = a. The flow moves the smoke's shading, never its
        /// amount (breath, sight and the hover word read the one sample).</summary>
        public static double BlobAlphaUnderFlow(double a)
        {
            if (!(a > 0)) return 0.0;
            double s = FlowSheetAlpha(a), keep = (1 - s * FlowMean(0)) * (1 - s * FlowMean(1));
            return Math.Max(0.0, Math.Min(1.0, 1.0 - (1.0 - a) / keep));
        }

        /// <summary>The part of a quad that lies in a section rectangle [rx1, rx2) x [rz1, rz2), with the texture coordinates of
        /// that part (u0..u1, v0..v1 across x and z). False when nothing of the quad lies in it.</summary>
        public static bool Clip(double x1, double z1, double x2, double z2, bool flipU, bool flipV,
                                double rx1, double rz1, double rx2, double rz2,
                                out double cx1, out double cz1, out double cx2, out double cz2,
                                out double u0, out double u1, out double v0, out double v1)
        {
            cx1 = Math.Max(x1, rx1); cx2 = Math.Min(x2, rx2);
            cz1 = Math.Max(z1, rz1); cz2 = Math.Min(z2, rz2);
            u0 = u1 = v0 = v1 = 0;
            if (!(cx2 > cx1) || !(cz2 > cz1)) return false;
            u0 = (cx1 - x1) / (x2 - x1); u1 = (cx2 - x1) / (x2 - x1);
            v0 = (cz1 - z1) / (z2 - z1); v1 = (cz2 - z1) / (z2 - z1);
            if (flipU) { u0 = 1 - u0; u1 = 1 - u1; }
            if (flipV) { v0 = 1 - v0; v1 = 1 - v1; }
            return true;
        }
    }
}
