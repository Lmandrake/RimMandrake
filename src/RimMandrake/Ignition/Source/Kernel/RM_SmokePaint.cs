// The paint of Ignition smoke (plan.md §Plumes: "Paint the same sampled density used by breath, eye effects and sight").
// Verse-free: the game's section layer (Game/SmokePaint.cs) asks this law what to draw on each cell.
using System;

namespace RimMandrake.Ignition
{
    public static class RM_SmokePaint
    {
        /// <summary>Opacity steps of the painted smoke (one material per step and smoke material).</summary>
        public const int Levels = 8;
        /// <summary>Head-height density that paints at full strength: a declared bank's core (about 0.7 to 1.0) is full,
        /// a campfire plume two cells downwind (about 0.35) is half.</summary>
        public const double FullDensity = 0.6;
        /// <summary>The most opaque the smoke ever paints: the ground and pawns stay faintly readable through a bank.</summary>
        public const double MaxAlpha = 0.85;
        /// <summary>Loose puffs passing overhead, and a room's roof layer, show at this share of their density: the player
        /// sees them, and the head sample (what a pawn breathes) still reads as the stronger smoke.</summary>
        public const double OverheadWeight = 0.45;
        public const double RoofWeight = 0.45;

        /// <summary>The density one cell shows: its head sample, or a fainter share of what lies above it.</summary>
        public static double Shown(double head, double overhead, double roofLayer) =>
            Math.Max(Math.Max(0.0, head), Math.Max(OverheadWeight * Math.Max(0.0, overhead), RoofWeight * Math.Max(0.0, roofLayer)));

        /// <summary>0: nothing painted (below IgnitionMath.VisibleThreshold); 1..Levels: the opacity step.</summary>
        public static int Level(double shown)
        {
            if (!(shown > IgnitionMath.VisibleThreshold)) return 0;
            int l = (int)Math.Ceiling(Math.Min(1.0, shown / FullDensity) * Levels);
            return Math.Max(1, Math.Min(Levels, l));
        }

        public static double AlphaOf(int level) => MaxAlpha * Math.Max(0, Math.Min(Levels, level)) / Levels;

        /// <summary>The colour of a smoke material (its runtime surface ordinal, RM_SmokeMaterialSurface.Ordinal; -1 none reads as ordinary fire smoke).</summary>
        public static void ColorOf(int material, out double r, out double g, out double b)
        {
            // `material` is the painted field's value: the runtime surface's ordinal (RM_SmokeMaterialSurface.Ordinal),
            // which differs from the kernel enum's order (blind round of 1ad125a7: grass painted as tar)
            if (material == RM_SmokeMaterialSurface.Ordinal(SmokeMaterialKind.Grass)) { r = 0.80; g = 0.79; b = 0.74; return; }   // thin, pale grass smoke
            if (material == RM_SmokeMaterialSurface.Ordinal(SmokeMaterialKind.Tar)) { r = 0.10; g = 0.09; b = 0.08; return; }     // a dense black tar bank
            if (material == RM_SmokeMaterialSurface.Ordinal(SmokeMaterialKind.Blast)) { r = 0.30; g = 0.28; b = 0.26; return; }   // sooty blast smoke
            if (material == RM_SmokeMaterialSurface.Ordinal(SmokeMaterialKind.Weather)) { r = 0.66; g = 0.60; b = 0.52; return; } // a dusty weather bank
            r = 0.48; g = 0.47; b = 0.46;                                                                                          // ordinary fire smoke
        }
    }
}
