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
        public static double Wisp(double opacity, int x, int z)
        {
            if (!(opacity > 0.0)) return 0.0;
            if (opacity >= WispAlpha) return opacity;
            return Hash01(x, z, 7) < opacity / WispAlpha ? WispAlpha : 0.0;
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
        /// as ordinary fire smoke). Neutral greys, light to dark; only weather dust keeps its sandy tint.</summary>
        public static void ColorOf(int material, out double r, out double g, out double b)
        {
            // `material` is the painted field's value: the runtime surface's ordinal (RM_SmokeMaterialSurface.Ordinal),
            // which differs from the kernel enum's order (blind round of 1ad125a7: grass painted as tar)
            if (material == RM_SmokeMaterialSurface.Ordinal(SmokeMaterialKind.Grass)) { r = 0.80; g = 0.80; b = 0.80; return; }   // thin, pale grass smoke
            if (material == RM_SmokeMaterialSurface.Ordinal(SmokeMaterialKind.Tar)) { r = 0.05; g = 0.05; b = 0.05; return; }     // a dense black tar bank: nearly opaque (MaxAlphaOf), it shows over dark rock by darkening it
            if (material == RM_SmokeMaterialSurface.Ordinal(SmokeMaterialKind.Blast)) { r = 0.47; g = 0.47; b = 0.47; return; }   // sooty blast smoke
            if (material == RM_SmokeMaterialSurface.Ordinal(SmokeMaterialKind.Weather)) { r = 0.66; g = 0.60; b = 0.52; return; } // a dusty weather bank
            r = 0.54; g = 0.54; b = 0.54;                                                                                          // ordinary fire smoke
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
