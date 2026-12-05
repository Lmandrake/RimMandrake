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
        /// <summary>The faintest the smoke gets in the dark (the darkness of a night with no light).</summary>
        public const double NightBrightness = 0.22;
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
            return 1.5;   // ordinary fire smoke
        }

        /// <summary>The most opaque one cloud of a material paints: a soot-black tar bank nearly hides the ground (its
        /// darkness is what shows over dark rock); every other smoke stops at MaxAlpha. Never 1: the ground stays readable.</summary>
        public static double MaxAlphaOf(int material) =>
            material == RM_SmokeMaterialSurface.Ordinal(SmokeMaterialKind.Tar) ? 0.92 : MaxAlpha;

        /// <summary>The opacity of one cell's cloud: 0 below IgnitionMath.VisibleThreshold, then maxAlpha * (1 - e^-(k d)),
        /// which still rises at a broad fire's densities (no flat top step).</summary>
        public static double Opacity(double shown, double thickness, double maxAlpha = MaxAlpha)
        {
            if (!(shown > IgnitionMath.VisibleThreshold)) return 0.0;
            return Math.Max(0.0, Math.Min(0.95, maxAlpha)) * (1.0 - Math.Exp(-Math.Max(0.0, thickness) * shown));
        }

        public static double Opacity(double shown, int material) => Opacity(shown, Thickness(material), MaxAlphaOf(material));

        /// <summary>The one faint step that thin smoke paints at (his early look, 2026-12-04: thinning smoke should "diffuse
        /// out and sparsify"). A cell thinner than this paints a wisp of this opacity or nothing (Wisp).</summary>
        public const double WispAlpha = 0.15;

        /// <summary>What a cell of the given opacity paints: at or above WispAlpha, its own opacity; thinner, a wisp of
        /// WispAlpha on a share opacity / WispAlpha of the cells (a stable hash of the cell picks which) and nothing on the
        /// rest. The mean over a patch is the smoke's own opacity, so the paint still reads the one sample; a thinning cloud
        /// breaks into fewer and fewer wisps instead of a smooth disc whose faint edge recedes.</summary>
        public static double Wisp(double opacity, int x, int z) => Wisp(opacity, x, z, WispAlpha);

        /// <summary>Wisp with a material's own wisp step (WispAlphaOf).</summary>
        public static double Wisp(double opacity, int x, int z, double wispAlpha)
        {
            if (!(opacity > 0.0)) return 0.0;
            if (opacity >= wispAlpha) return opacity;
            return Hash01(x, z, 7) < opacity / wispAlpha ? wispAlpha : 0.0;
        }

        /// <summary>The tar bank's head density at its source (read live at his second look, 2026-12-05).</summary>
        public const double TarSourceDensity = 0.22;

        /// <summary>The wisp step of a material. Tar's is its bank's opacity at the source: his words at the second look,
        /// 2026-12-05, "tar smoke really should be extremely black at all times", so thin tar breaks into fewer wisps as
        /// black as its bank, never a pale veil that reads grey over light ground.</summary>
        public static double WispAlphaOf(int material) =>
            material == RM_SmokeMaterialSurface.Ordinal(SmokeMaterialKind.Tar)
                ? Opacity(TarSourceDensity, Thickness(material), MaxAlphaOf(material)) : WispAlpha;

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
        /// as ordinary fire smoke). Neutral greys: grass, ordinary and blast smoke one darker grey, tar near-black; only
        /// weather dust keeps its sandy tint.</summary>
        public static void ColorOf(int material, out double r, out double g, out double b)
        {
            // `material` is the painted field's value: the runtime surface's ordinal (RM_SmokeMaterialSurface.Ordinal),
            // which differs from the kernel enum's order (blind round of 1ad125a7: grass painted as tar)
            // his pick at the second look, 2026-12-05 ("I preferred column C"): grass and ordinary fire smoke paint in
            // the darker grey of blast smoke (column C of IGNITION_0.1.0_SECOND_LOOK)
            if (material == RM_SmokeMaterialSurface.Ordinal(SmokeMaterialKind.Grass)) { r = 0.47; g = 0.47; b = 0.47; return; }   // grass smoke: thin (Thickness), column C's grey
            if (material == RM_SmokeMaterialSurface.Ordinal(SmokeMaterialKind.Tar)) { r = 0.05; g = 0.05; b = 0.05; return; }     // a dense black tar bank: nearly opaque (MaxAlphaOf), it shows over dark rock by darkening it
            if (material == RM_SmokeMaterialSurface.Ordinal(SmokeMaterialKind.Blast)) { r = 0.47; g = 0.47; b = 0.47; return; }   // sooty blast smoke
            if (material == RM_SmokeMaterialSurface.Ordinal(SmokeMaterialKind.Weather)) { r = 0.66; g = 0.60; b = 0.52; return; } // a dusty weather bank
            r = 0.47; g = 0.47; b = 0.47;                                                                                          // ordinary fire smoke: column C's grey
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

        /// <summary>FlowAdvance for a sheet whose tile spans `tile` cells (the pan wraps there): tar's masks (TarMaskTileCells).</summary>
        public static void FlowAdvance(ref double panX, ref double panZ, int layer, double windVx, double windVz, long fromTick, long ticks, double tile)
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

        /// <summary>The vertex opacity of one flow sheet over a cell of opacity a: half of it each (the texel multiplies it).</summary>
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

        /// <summary>The least the cloud under the sheets may show of a material, where both sheets read clear: tar's bank
        /// opacity (his words at the second look, 2026-12-05, "tar smoke really should be extremely black at all times": the
        /// flow's clear gaps must not thin tar to a grey veil; the sheets only darken it), none for the other smokes.</summary>
        public static double FlowFloorOf(int material) =>
            material == RM_SmokeMaterialSurface.Ordinal(SmokeMaterialKind.Tar) ? WispAlphaOf(material) : 0.0;

        /// <summary>BlobAlphaUnderFlow with a floor: never under min(a, floor) (FlowFloorOf).</summary>
        public static double BlobAlphaUnderFlow(double a, double floor) =>
            Math.Max(BlobAlphaUnderFlow(a), Math.Min(Math.Max(0.0, a), Math.Max(0.0, floor)));

        // ---- Tar's paint. His words at the second look, 2026-12-05: "tar smoke really should be extremely black at all
        // times". The fresh judge of the drift build (2026-12-05): the tar "sit still on the ground like dark stains or
        // mould": thin tar painted black wisps on cells a fixed hash picked (static), and the black flow sheets over a black
        // cloud showed no change. Tar now paints with masks: hard-edged lobes of a panned noise, each lobe as black as
        // the tar bank (TarMaskAlpha), the share of a cell they cover its tar opacity over TarMaskAlpha (TarMaskLevel).
        // The lobes drift with the wind and re-form as the two masks slide over each other; thin tar shows fewer,
        // smaller black lobes, never a grey veil. Picked offline: smokedrift tar_sim.py (design D3), 2026-12-05.

        /// <summary>The steps of tar's cover: a cell's mask covers level / TarMaskLevels of it on average.</summary>
        public const int TarMaskLevels = 16;
        /// <summary>Map cells one tile of each tar mask spans: longer than the flow sheets' (6, 9) so the lobes do not
        /// repeat across a plume (the offline sim's 6-cell tile showed as wallpaper); they wrap at 16 x 23 = 368 cells.</summary>
        public static readonly double[] TarMaskTileCells = { 16.0, 23.0 };
        /// <summary>The level whose lobes are full size: under it a thinner cell shows fewer of these lobes (picked whole by
        /// a stable hash), not smaller ones. Smaller lobes were mostly rim: the first build's tar_mask test read 0.50 of a
        /// level-1 lobe's painted points black against 0.74 at level 9 (2026-12-05). Level 3, not 8: level 8's lobes join
        /// into networks up to 15% of a tile (smokedrift lobe_map.py), too coarse to pick a level's share from; level 3's
        /// largest is 2.5%, under the 3.2% step of one level.</summary>
        public const int TarFullLobeLevel = 3;
        /// <summary>The lattice of TarNoise's first octave per tile: lobes about 2 cells across (16 cells / 8).</summary>
        public const int TarNoiseLattice = 8;
        /// <summary>A tar mask texture's side: 256 texels to a 16-cell tile, so the one-texel rim is 1/16 cell. At 128 the rim
        /// left 0.72 of a lobe's painted points black (tar_mask test, 2026-12-05): extremely black needs a thinner rim.</summary>
        public const int TarTexSize = 256;

        private static readonly double[][] tarNoise = new double[2][];
        private static readonly double[][] tarSorted = new double[2][];
        private static readonly double[][][] tarMask = { new double[TarMaskLevels + 1][], new double[TarMaskLevels + 1][] };

        /// <summary>One tar mask layer's noise: TarTexSize^2 values (index v * size + u), a three-octave value noise on a
        /// lattice that wraps, with no contrast curve (its values spread, so every share has its own threshold).</summary>
        public static double[] TarNoise(int layer)
        {
            layer = layer <= 0 ? 0 : 1;
            if (tarNoise[layer] != null) return tarNoise[layer];
            int n = TarTexSize;
            var acc = new double[n * n];
            double amp = 1.0, tot = 0.0;
            for (int o = 0; o < 3; o++)
            {
                int cells = TarNoiseLattice << o, seed = (layer == 0 ? 31 : 47) + o;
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
            for (int i = 0; i < acc.Length; i++) acc[i] /= tot;
            var sorted = (double[])acc.Clone();
            Array.Sort(sorted);
            tarSorted[layer] = sorted;
            return tarNoise[layer] = acc;
        }

        /// <summary>The alpha clip of the tar dissolve: a tar texel shows where its texture alpha times the vertex alpha
        /// passes this (the cutout shader's own test).</summary>
        public const double TarCutoff = 0.5;

        /// <summary>One tar layer's dissolve texture alpha: 0.5 + 0.5 x the texel's rank in its noise, so a vertex alpha
        /// v shows the texels ranked above 2 x TarCutoff / v - 1 (TarCutVertexAlpha).</summary>
        public static double[] TarCutAlpha(int layer)
        {
            double[] nz = TarNoise(layer), sorted = tarSorted[layer <= 0 ? 0 : 1];
            var a = new double[nz.Length];
            for (int i = 0; i < nz.Length; i++)
            {
                int r = Array.BinarySearch(sorted, nz[i]);
                if (r < 0) r = ~r;
                a[i] = 0.5 + 0.5 * r / (double)(sorted.Length - 1);
            }
            return a;
        }

        /// <summary>The share of its texture one tar layer shows at a tar opacity: the two layers over each other cover
        /// 1 - (1 - s)^2 = min(1, opacity / TarMaskAlpha).</summary>
        public static double TarCutLayerShare(double tarOpacity) =>
            !(tarOpacity > 0) ? 0.0 : 1.0 - Math.Sqrt(1.0 - Math.Min(1.0, tarOpacity / TarMaskAlpha));

        /// <summary>The vertex alpha that makes a layer show share s of its texels: alpha x v passes TarCutoff for the
        /// texels ranked above 1 - s.</summary>
        public static double TarCutVertexAlpha(double layerShare) =>
            TarCutoff / (1.0 - 0.5 * Math.Max(0.0, Math.Min(1.0, layerShare)));

        /// <summary>The share of its texture one mask layer covers at a level: the two layers together cover
        /// 1 - (1 - s)^2 = level / TarMaskLevels.</summary>
        public static double TarMaskLayerShare(int level) =>
            level <= 0 ? 0.0 : level >= TarMaskLevels ? 1.0 : 1.0 - Math.Sqrt(1.0 - (double)level / TarMaskLevels);

        /// <summary>The noise value above which a layer's mask is on at a level (the noise's own quantile).</summary>
        public static double TarMaskThreshold(int layer, int level)
        {
            layer = layer <= 0 ? 0 : 1;
            TarNoise(layer);
            if (level >= TarMaskLevels) return double.NegativeInfinity;
            if (level <= 0) return double.PositiveInfinity;
            double[] s = tarSorted[layer];
            return s[(int)Math.Round((1.0 - TarMaskLayerShare(level)) * (s.Length - 1))];
        }

        /// <summary>The mask's value (0..1) for a noise value at a level: 1 inside a lobe, 0 outside, with a rim one texel
        /// wide whatever the noise's slope (slope: the noise's change per texel there), so a lobe is solid black with an
        /// anti-aliased edge, never a soft grey ramp where the noise is flat.</summary>
        public static double TarMaskValue(double noise, double threshold, double slope) =>
            double.IsNegativeInfinity(threshold) ? 1.0 : double.IsPositiveInfinity(threshold) ? 0.0
            : Math.Max(0.0, Math.Min(1.0, (noise - threshold) / Math.Max(slope, 1e-9) + 0.5));

        /// <summary>The noise's change per texel at a texel (central differences, wrapping): the rim's scale.</summary>
        private static double TarSlope(double[] nz, int n, int i)
        {
            int u = i % n, v = i / n;
            double gu = 0.5 * (nz[v * n + (u + 1) % n] - nz[v * n + (u + n - 1) % n]);
            double gv = 0.5 * (nz[((v + 1) % n) * n + u] - nz[((v + n - 1) % n) * n + u]);
            return Math.Sqrt(gu * gu + gv * gv);
        }

        /// <summary>One mask texture (TarTexSize^2 values in 0..1): layer's noise through TarMaskValue at the level.</summary>
        public static double[] TarMask(int layer, int level)
        {
            layer = layer <= 0 ? 0 : 1;
            level = Math.Max(0, Math.Min(TarMaskLevels, level));
            if (tarMask[layer][level] != null) return tarMask[layer][level];
            double[] nz = TarNoise(layer);
            int n = TarTexSize;
            var m = new double[nz.Length];
            if (level > 0 && level < TarFullLobeLevel)
            {
                // fewer full-size lobes: the lobes of TarFullLobeLevel, whole, largest first (a small lobe is mostly rim:
                // hash order read 0.744 of level 1's painted points black, under level 3's 0.77), until their area
                // reaches this level's share (so each level's lobes hold the last level's: tar thickening adds lobes)
                double[] full = TarMask(layer, TarFullLobeLevel);
                var comp = new int[full.Length];
                var area = new List<double>();
                var key = new List<double>();
                var stack = new Stack<int>();
                for (int i = 0; i < full.Length; i++) comp[i] = -1;
                for (int i = 0; i < full.Length; i++)
                {
                    if (!(full[i] > 0) || comp[i] >= 0) continue;
                    int id = area.Count; double sum = 0;
                    comp[i] = id; stack.Push(i);
                    while (stack.Count > 0)
                    {
                        int c = stack.Pop(); sum += full[c];
                        int u = c % n, v = c / n;
                        int[] nb = { v * n + (u + 1) % n, v * n + (u + n - 1) % n, ((v + 1) % n) * n + u, ((v + n - 1) % n) * n + u };
                        foreach (int d in nb) if (full[d] > 0 && comp[d] < 0) { comp[d] = id; stack.Push(d); }
                    }
                    area.Add(sum); key.Add(Hash01(i % n, i / n, 53 + layer));
                }
                var order = new int[area.Count];
                for (int k = 0; k < order.Length; k++) order[k] = k;
                Array.Sort(order, (a, b) => area[a] != area[b] ? area[b].CompareTo(area[a]) : key[a].CompareTo(key[b]));
                // level by level from the first, so each level holds the last level's lobes: a lobe joins (largest
                // first) when it brings the area nearer this level's share
                var on = new bool[area.Count];
                double got = 0;
                for (int l = 1; l <= level; l++)
                {
                    double want = TarMaskLayerShare(l) * full.Length;
                    foreach (int k in order)
                        if (!on[k] && Math.Abs(got + area[k] - want) < Math.Abs(got - want)) { on[k] = true; got += area[k]; }
                }
                for (int i = 0; i < m.Length; i++) m[i] = comp[i] >= 0 && on[comp[i]] ? full[i] : 0.0;
                return tarMask[layer][level] = m;
            }
            double t = TarMaskThreshold(layer, level);
            for (int i = 0; i < nz.Length; i++) m[i] = TarMaskValue(nz[i], t, TarSlope(nz, n, i));
            return tarMask[layer][level] = m;
        }

        /// <summary>The black of a tar lobe: the tar bank's most (MaxAlphaOf(tar)); the two layers over each other reach
        /// 1 - (1 - 0.92)^2 = 0.99.</summary>
        public static double TarMaskAlpha => MaxAlphaOf(RM_SmokeMaterialSurface.Ordinal(SmokeMaterialKind.Tar));

        /// <summary>The mask level a cell of tar opacity paints at: its opacity over TarMaskAlpha in TarMaskLevels steps,
        /// so the mean cover is the opacity; under half a step, one step on a share of the cells a stable hash picks
        /// (the mean kept) and nothing on the rest.</summary>
        public static int TarMaskLevel(double tarOpacity, int x, int z)
        {
            if (!(tarOpacity > 0.0)) return 0;
            double s = Math.Min(1.0, tarOpacity / TarMaskAlpha) * TarMaskLevels;
            int l = (int)Math.Floor(s + 0.5);
            if (l == 0) l = Hash01(x, z, 7) < s ? 1 : 0;
            return Math.Max(0, Math.Min(TarMaskLevels, l));
        }

        /// <summary>Pieces per side of a tar cell whose level differs from a neighbour's. One level per whole cell cut the
        /// plume's edge into straight cell-long bands (the owner's save, 2026-12-05); a cell at an edge is painted as
        /// TarSub x TarSub pieces, each at the level of the tar opacity read between the cell centres, so the black steps
        /// down over a quarter cell at a time. 4: a piece is 4 texels of a 16-cell tile at TarTexSize 256.</summary>
        public const int TarSub = 4;

        /// <summary>Tar opacity at point (fx, fz) of a grid of cell opacities op (w x h, row-major, cell (i, k) spanning
        /// [i, i+1] x [k, k+1]), each held to TarMaskAlpha, read bilinearly between cell centres; the grid's own edge cells hold
        /// to the edge.</summary>
        public static double TarOpBetween(double[] op, int w, int h, double fx, double fz)
        {
            double gx = fx - 0.5, gz = fz - 0.5;
            int i0 = (int)Math.Floor(gx), k0 = (int)Math.Floor(gz);
            double tx = gx - i0, tz = gz - k0;
            int i1 = Math.Min(w - 1, Math.Max(0, i0 + 1)), k1 = Math.Min(h - 1, Math.Max(0, k0 + 1));
            i0 = Math.Min(w - 1, Math.Max(0, i0)); k0 = Math.Min(h - 1, Math.Max(0, k0));
            double a = TarMaskAlpha;   // read what a cell paints: above full black it paints no more
            return (Math.Min(a, op[k0 * w + i0]) * (1 - tx) + Math.Min(a, op[k0 * w + i1]) * tx) * (1 - tz)
                 + (Math.Min(a, op[k1 * w + i0]) * (1 - tx) + Math.Min(a, op[k1 * w + i1]) * tx) * tz;
        }

        /// <summary>How grid cell (i, k) of map cell (x, z) paints its tar: 0 nothing (it and its eight neighbours hold no
        /// tar level), 1 one quad at its own level (all nine share it), else TarSub pieces a side (TarPieceLevel). The grid
        /// must hold the cell's eight neighbours.</summary>
        public static int TarCellSplit(double[] op, int w, int i, int k, int x, int z)
        {
            int own = TarMaskLevel(op[k * w + i], x, z);
            bool any = own > 0, same = true;
            for (int dk = -1; dk <= 1; dk++)
                for (int di = -1; di <= 1; di++)
                {
                    int l = TarMaskLevel(op[(k + dk) * w + i + di], x + di, z + dk);
                    if (l > 0) any = true;
                    if (l != own) same = false;
                }
            return !any ? 0 : same ? 1 : TarSub;
        }

        /// <summary>The level of piece (s, t) of TarSub x TarSub in grid cell (i, k) of map cell (x, z): the level of the
        /// opacity between the centres at the piece's centre (under half a step, the cell's own hash picks one step).</summary>
        public static int TarPieceLevel(double[] op, int w, int h, int i, int k, int s, int t, int x, int z) =>
            TarMaskLevel(TarOpBetween(op, w, h, i + (s + 0.5) / TarSub, k + (t + 0.5) / TarSub), x, z);

        /// <summary>A tar mask's texture coordinate at map point coord (world space: sections meet with no seam).</summary>
        public static double TarMaskUV(double coord, int layer) => coord / TarMaskTileCells[layer <= 0 ? 0 : 1];

        /// <summary>The texture offset of a tar mask panned by (panX, panZ) cells (the pan wraps at its tile).</summary>
        public static void TarMaskOffset(double panX, double panZ, int layer, out double offU, out double offV)
        {
            double tile = TarMaskTileCells[layer <= 0 ? 0 : 1];
            offU = Wrap(-panX / tile, 1.0);
            offV = Wrap(-panZ / tile, 1.0);
        }

        /// <summary>A tar mask's value at map point (x, z) under pan (panX, panZ): what the draw shows (bilinear, wrapping).</summary>
        public static double TarMaskAt(int layer, int level, double x, double z, double panX, double panZ)
        {
            double[] t = TarMask(layer, level);
            TarMaskOffset(panX, panZ, layer, out double ou, out double ov);
            int n = TarTexSize;
            double fu = Wrap(TarMaskUV(x, layer) + ou, 1.0) * n - 0.5, fv = Wrap(TarMaskUV(z, layer) + ov, 1.0) * n - 0.5;
            int iu = (int)Math.Floor(fu), iv = (int)Math.Floor(fv);
            double tu = fu - iu, tv = fv - iv;
            int u0 = ((iu % n) + n) % n, u1 = (u0 + 1) % n, v0 = ((iv % n) + n) % n, v1 = (v0 + 1) % n;
            return (t[v0 * n + u0] * (1 - tu) + t[v0 * n + u1] * tu) * (1 - tv) + (t[v1 * n + u0] * (1 - tu) + t[v1 * n + u1] * tu) * tv;
        }

        /// <summary>The soft cloud a tar cell keeps under its masks: the tar bank's opacity (WispAlphaOf(tar)) where the
        /// cell's tar reaches the bank, so the gaps between lobes never show ground through a dense bank; none under it
        /// (thin tar is lobes only). The offline sim's D3 kept the same core.</summary>
        public static double TarCoreAlpha(double tarOpacity)
        {
            double bank = WispAlphaOf(RM_SmokeMaterialSurface.Ordinal(SmokeMaterialKind.Tar));
            return tarOpacity >= bank ? bank : 0.0;
        }

        /// <summary>The tar cover the draw shows at a point of a cell at a level: the two masks over each other, each
        /// TarMaskAlpha black where it is on.</summary>
        public static double TarCoverAt(int level, double x, double z, double panX0, double panZ0, double panX1, double panZ1)
        {
            if (level <= 0) return 0.0;
            double a = TarMaskAlpha;
            double m0 = TarMaskAt(0, level, x, z, panX0, panZ0), m1 = TarMaskAt(1, level, x, z, panX1, panZ1);
            return 1.0 - (1.0 - a * m0) * (1.0 - a * m1);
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
