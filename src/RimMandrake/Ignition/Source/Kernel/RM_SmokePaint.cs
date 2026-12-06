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
        /// darkness is what shows over dark rock); every other smoke stops at MaxAlpha. Never 1: the ground stays readable.
        /// Blast smoke stops at RM_BlastSmokeShow.FlightSightAlpha: drawn after the light over every layer, it must leave a
        /// pawn or a thing thrown through it readable (bar blast_show_smoke).</summary>
        public static double MaxAlphaOf(int material) =>
            material == RM_SmokeMaterialSurface.Ordinal(SmokeMaterialKind.Tar) ? 0.92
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
        // mould". Tar paints as a dissolve of two panned noise textures: a texel shows, tar black, where its texture alpha
        // (the noise's rank, TarCutAlpha) times the vertex alpha passes the cutout shader's clip (TarCutoff). Each cell
        // corner's vertex alpha sets the share shown there (TarCutVertexByte of the four cells' mean share), and the GPU
        // runs it smoothly across the cell, so thin tar shows fewer, smaller black lobes, never a grey veil, and a lobe's
        // edge never follows a cell line. The lobes drift with the wind on their pans and re-form as the two layers slide
        // over each other. Level masks (one texture per level) cut lobes straight where a cell's level changed (the owner's
        // save, 2026-12-05). The cutout shader blends by the alpha it clipped on, so one pass let the ground through (the
        // probe build: lobes 24..48 luminance over ground 68, tar 13); the draw lays TarCutPasses passes.

        /// <summary>Map cells one tile of each tar layer spans: longer than the flow sheets' (6, 9) so the lobes do not
        /// repeat across a plume (the offline sim's 6-cell tile showed as wallpaper); they wrap at 16 x 23 = 368 cells.</summary>
        public static readonly double[] TarTileCells = { 16.0, 23.0 };
        /// <summary>The lattice of TarNoise's first octave per tile: lobes about 2 cells across (16 cells / 8).</summary>
        public const int TarNoiseLattice = 8;
        /// <summary>A tar texture's side: 256 texels to a 16-cell tile, a texel 1/16 cell (1.5 screen pixels at the owner's
        /// 24 pixels a cell), so a lobe's edge is cut by the texel, not by the cell.</summary>
        public const int TarTexSize = 256;

        private static readonly double[][] tarNoise = new double[2][];
        private static readonly double[][] tarSorted = new double[2][];
        private static readonly double[][] tarCut = new double[2][];

        /// <summary>One tar layer's noise: TarTexSize^2 values (index v * size + u), a three-octave value noise on a
        /// lattice that wraps.</summary>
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

        /// <summary>The black of tar where it shows: the tar bank's most (MaxAlphaOf(tar), 0.92), the lobe black of the
        /// build the owner picked from.</summary>
        public static double TarAlpha => MaxAlphaOf(RM_SmokeMaterialSurface.Ordinal(SmokeMaterialKind.Tar));

        /// <summary>The alpha clip of the tar dissolve: a tar texel shows where its texture alpha times the vertex alpha
        /// reaches this (the cutout shader's own test; it is set on the material where the shader has _Cutoff).</summary>
        public const double TarCutoff = 0.5;

        /// <summary>The passes the draw lays of each tar layer: the cutout shader blends a shown texel by the alpha it clipped
        /// on (TarCutoff at the least), so n passes show 1 - (1 - TarCutoff)^n; the fewest that reach TarAlpha (4: 0.9375).</summary>
        public static int TarCutPasses
        {
            get
            {
                int n = 1;
                while (1.0 - Math.Pow(1.0 - TarCutoff, n) < TarAlpha && n < 16) n++;
                return n;
            }
        }

        /// <summary>The vertex alpha byte that shows no texel (a texture alpha of 1 times 127/255 stays under TarCutoff):
        /// the byte of a corner with no tar, so a plume's last cell ramps up from it smoothly, not from 0 (a ramp from 0
        /// shows nothing until near the inner corner, so the plume's edge hugged the cell lines: the edge case, 2026-12-05).</summary>
        public static readonly byte TarCutClosedByte = (byte)Math.Floor(255.0 * TarCutoff);

        /// <summary>The power of the share curve over the vertex bytes: byte b first shows the texels of share
        /// ((b - TarCutClosedByte) / (255 - TarCutClosedByte))^3. The cube puts fine steps at low shares (thin tar): at the
        /// least opacity the cover case reads (0.0046, a share of 0.0025) one byte moves the share 17%, so the nearest
        /// byte misses by 9% at most (a square law: 16%; a linear rank: one byte showed 0.8% of texels, 130% over).</summary>
        public const double TarCutShareCurve = 3.0;

        /// <summary>One tar layer's dissolve texture alpha, read as the texture's bytes hold it (x/255): a texel of rank r in
        /// its noise (0 the lowest, 1 the highest) gets the alpha that first passes TarCutoff at the vertex byte
        /// b_r = TarCutClosedByte + (255 - TarCutClosedByte) (1 - r)^(1/TarCutShareCurve), so the highest ranks show first.</summary>
        public static double[] TarCutAlpha(int layer)
        {
            layer = layer <= 0 ? 0 : 1;
            if (tarCut[layer] != null) return tarCut[layer];
            double[] nz = TarNoise(layer), sorted = tarSorted[layer];
            var a = new double[nz.Length];
            double c = TarCutClosedByte, span = 255.0 - c;
            for (int i = 0; i < nz.Length; i++)
            {
                int r = Array.BinarySearch(sorted, nz[i]);
                if (r < 0) r = ~r;
                double rank = r / (double)(sorted.Length - 1);
                double br = c + span * Math.Pow(1.0 - rank, 1.0 / TarCutShareCurve);
                a[i] = Math.Round(255.0 * Math.Min(1.0, TarCutoff * 255.0 / Math.Max(br, c + 0.5))) / 255.0;
            }
            return tarCut[layer] = a;
        }

        private static double[] tarCutShown;

        /// <summary>The share of a layer's texels vertex byte b shows (texture alpha x b/255 reaches TarCutoff), for b in
        /// 0..255, counted on the texture's bytes (the two layers rank the same values, so they hold the same bytes).</summary>
        public static double TarCutByteShare(int b)
        {
            if (tarCutShown == null)
            {
                double[] t = TarCutAlpha(0);
                var f = new double[256];
                for (int v = 0; v < 256; v++)
                {
                    int n = 0;
                    foreach (double x in t) if (x * (v / 255.0) >= TarCutoff) n++;
                    f[v] = n / (double)t.Length;
                }
                tarCutShown = f;
            }
            return tarCutShown[Math.Max(0, Math.Min(255, b))];
        }

        /// <summary>The share of its texture one tar layer shows at a tar opacity: the two layers over each other cover
        /// 1 - (1 - s)^2 = min(1, opacity / TarAlpha).</summary>
        public static double TarCutLayerShare(double tarOpacity) =>
            !(tarOpacity > 0) ? 0.0 : 1.0 - Math.Sqrt(1.0 - Math.Min(1.0, tarOpacity / TarAlpha));

        /// <summary>The share at grid corner (ci, ck) of a grid of cell tar opacities op (w wide, cell (i, k) spanning
        /// [i, i+1] x [k, k+1]): the layer share of the four cells' mean opacity (each capped at TarAlpha). The mean is of
        /// opacities, not of shares: the cover 1 - (1 - s)^2 is concave in s, so a mean of shares over a dense and a clear
        /// cell laid more tar than the two hold (a ragged field at 0.92 laid 35% over, 2026-12-05).</summary>
        public static double TarCutCornerShare(double[] op, int w, int ci, int ck)
        {
            double m = 0.0;
            for (int dk = -1; dk <= 0; dk++)
                for (int di = -1; di <= 0; di++)
                {
                    double o = op[(ck + dk) * w + ci + di];
                    if (o > 0) m += Math.Min(o, TarAlpha);
                }
            return TarCutLayerShare(m / 4.0);
        }

        /// <summary>The vertex alpha byte the draw lays at a corner of share s: TarCutClosedByte at no tar, else the byte
        /// whose shown share (TarCutByteShare) is nearest s, ties to the lower byte. A binary search over the bytes where
        /// the share steps up (it never falls as the byte rises): a rebuild asks 2312 times a section, and a scan of the
        /// 129 bytes cost 0.47 ms a full-tar section (the reread of 810e1317fb5; tar_mask/the_corner_byte_is_exact_and_cheap).</summary>
        public static byte TarCutVertexByte(double share)
        {
            if (!(share > 0)) return TarCutClosedByte;
            if (tarCutStepShare == null)
            {
                var vs = new System.Collections.Generic.List<double>();
                var bs = new System.Collections.Generic.List<byte>();
                for (int b = TarCutClosedByte; b <= 255; b++)
                {
                    double f = TarCutByteShare(b);
                    if (vs.Count == 0 || f > vs[vs.Count - 1]) { vs.Add(f); bs.Add((byte)b); }   // the lowest byte of each share
                }
                tarCutStepByte = bs.ToArray();
                tarCutStepShare = vs.ToArray();
            }
            double[] v = tarCutStepShare;
            int lo = 0, hi = v.Length - 1;
            if (share >= v[hi]) return tarCutStepByte[hi];
            while (hi - lo > 1)   // v[lo] <= share < v[hi] once share >= v[0] (v[0] is the closed byte's 0)
            {
                int mid = (lo + hi) >> 1;
                if (v[mid] <= share) lo = mid; else hi = mid;
            }
            if (share < v[lo]) return tarCutStepByte[lo];
            return share - v[lo] <= v[hi] - share ? tarCutStepByte[lo] : tarCutStepByte[hi];
        }

        private static double[] tarCutStepShare;
        private static byte[] tarCutStepByte;

        /// <summary>The vertex alpha the GPU reads at point (fx, fz) of a cell quad (0..1 each way) from its corners' alphas
        /// in the draw's order, (0,0) (0,1) (1,1) (1,0): the quad is two triangles split on the (0,0)-(1,1) diagonal, each
        /// read linearly.</summary>
        public static double TarCutVertexAt(double v0, double v1, double v2, double v3, double fx, double fz) =>
            fz >= fx ? v0 + fx * (v2 - v1) + fz * (v1 - v0) : v0 + fx * (v3 - v0) + fz * (v2 - v3);

        /// <summary>What a tar layer shows of a texel of texture alpha texAlpha under vertex alpha v: nothing under the clip,
        /// else the passes' alpha 1 - (1 - texAlpha v)^TarCutPasses.</summary>
        public static double TarCutShown(double texAlpha, double v)
        {
            double a = texAlpha * v;
            return a >= TarCutoff ? 1.0 - Math.Pow(1.0 - Math.Min(1.0, a), TarCutPasses) : 0.0;
        }

        /// <summary>A tar layer's texture alpha at map point (x, z) under pan (panX, panZ): what the GPU samples (bilinear,
        /// wrapping).</summary>
        public static double TarCutTexAt(int layer, double x, double z, double panX, double panZ)
        {
            double[] t = TarCutAlpha(layer);
            TarOffset(panX, panZ, layer, out double ou, out double ov);
            int n = TarTexSize;
            double fu = Wrap(TarUV(x, layer) + ou, 1.0) * n - 0.5, fv = Wrap(TarUV(z, layer) + ov, 1.0) * n - 0.5;
            int iu = (int)Math.Floor(fu), iv = (int)Math.Floor(fv);
            double tu = fu - iu, tv = fv - iv;
            int u0 = ((iu % n) + n) % n, u1 = (u0 + 1) % n, v0 = ((iv % n) + n) % n, v1 = (v0 + 1) % n;
            return (t[v0 * n + u0] * (1 - tu) + t[v0 * n + u1] * tu) * (1 - tv) + (t[v1 * n + u0] * (1 - tu) + t[v1 * n + u1] * tu) * tv;
        }

        /// <summary>A tar texture's coordinate at map point coord (world space: sections meet with no seam).</summary>
        public static double TarUV(double coord, int layer) => coord / TarTileCells[layer <= 0 ? 0 : 1];

        /// <summary>The texture offset of a tar layer panned by (panX, panZ) cells (the pan wraps at its tile).</summary>
        public static void TarOffset(double panX, double panZ, int layer, out double offU, out double offV)
        {
            double tile = TarTileCells[layer <= 0 ? 0 : 1];
            offU = Wrap(-panX / tile, 1.0);
            offV = Wrap(-panZ / tile, 1.0);
        }

        /// <summary>The soft cloud a tar cell keeps under its lobes: the tar bank's opacity (WispAlphaOf(tar)) where the
        /// cell's tar reaches the bank, so the gaps between lobes never show ground through a dense bank; none under it
        /// (thin tar is lobes only). The offline sim's D3 kept the same core.</summary>
        public static double TarCoreAlpha(double tarOpacity)
        {
            double bank = WispAlphaOf(RM_SmokeMaterialSurface.Ordinal(SmokeMaterialKind.Tar));
            return tarOpacity >= bank ? bank : 0.0;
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
