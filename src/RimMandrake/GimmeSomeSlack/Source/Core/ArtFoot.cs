using System;

namespace RimMandrake.GimmeSomeSlack.Core
{
    /// <summary>The base of a building's drawn art, measured from its picture: where the foot of the art stands, where the
    /// middle of its base is, and whether the art stands on a base that is wider than what is drawn at the footprint's
    /// centre (a standing lamp: a thin stem on a plate or tripod). Distances are cells, z from the footprint centre
    /// (negative is south, down the screen).</summary>
    public struct ArtBase
    {
        /// <summary>False when the picture held no opaque pixel or could not be read: then nothing below is a reading.</summary>
        public bool Measured;
        /// <summary>The art stands on a base: the base is wider than twice what is drawn on the footprint-centre row, and the
        /// middle of the base is clearly south of the centre.</summary>
        public bool Standing;
        /// <summary>The lowest opaque edge of the art, the middle of the base band, and the top of the base band.</summary>
        public double FootDz, CentreDz, TopDz;
        /// <summary>Half the widest opaque span in the base band, and half the opaque span on the footprint-centre row.</summary>
        public double BaseHalfWidth, StemHalfWidth;
    }

    /// <summary>Where a cord ends on a building, by the building's drawn shape (his sitting of 2026-12-14, 11:18 PM PST:
    /// "Power cord goes RIGHT into a lamp midsection rather than underneath its base as intended."). The game side
    /// (ArtFootRegistry) reads the opaque pixels of the graphic the thing draws now (its look included), its draw size and
    /// its draw offset, and calls <see cref="Measure"/>; the floor cord (CordWorldAdapter.ArtInsets, MachineInfo.BaseDz)
    /// and the pole's drop wire (RM_MapComponent_Aerial.DeviceHome) both end at <see cref="EndDz"/>. Verse-free: the
    /// selftest measures the shipped pictures with the same code (SelfTest/ArtFootChecks.cs).</summary>
    public static class ArtFoot
    {
        /// <summary>A row belongs to the base while its opaque span is at least this share of the widest span below it.
        /// Danger it guards: the stem of a standing lamp read as base (the cord would end on the stem again). Evidence: the
        /// four lamp looks' stems are 4 to 10 px wide on 28 to 33 px bases (128 px pictures, measured 2026-12-14).</summary>
        public const double BaseShare = 0.5;

        /// <summary>The tallest base band, cells. Danger it guards: a building whose art is wide all the way up (a heater)
        /// read as one huge base. A cap that is reached means the art has no distinct base.</summary>
        public const double MaxBaseHeight = 0.45;

        /// <summary>The base's middle must lie at least this far south of the footprint centre for the end to move.
        /// Danger it guards: a base drawn at the centre moved by a pixel of measuring noise.</summary>
        public const double MinDrop = 0.08;

        /// <summary>Measure using the local quad dimensions selected by Graphic.MeshAt and Graphic.Print.</summary>
        public static ArtBase MeasureFacing(Func<int, int, bool> opaque, int texW, int texH, double drawW, double drawH,
                                            double offsetZ, int rotation, bool shouldDrawRotated,
                                            double meshW = 0, double meshH = 0)
        {
            // MeshAt overrides can retain the north dimensions even on an east or west graphic.
            // Without usable bounds, follow the standard Graphic.MeshAt / Print rule.
            if (meshW > 0 && meshH > 0)
                return Measure(opaque, texW, texH, meshW, meshH, offsetZ);
            if ((rotation & 1) != 0 && !shouldDrawRotated)
                return Measure(opaque, texW, texH, drawH, drawW, offsetZ);
            return Measure(opaque, texW, texH, drawW, drawH, offsetZ);
        }

        /// <summary>Measure a picture. <paramref name="opaque"/>(x, y) with y counted from the TOP row; the picture is drawn
        /// <paramref name="drawW"/> by <paramref name="drawH"/> cells, centred on the footprint centre plus
        /// <paramref name="offsetZ"/> cells north.</summary>
        public static ArtBase Measure(Func<int, int, bool> opaque, int texW, int texH, double drawW, double drawH, double offsetZ)
        {
            var b = new ArtBase();
            if (opaque == null || texW <= 0 || texH <= 0 || drawW <= 0 || drawH <= 0) return b;
            var lo = new int[texH];
            var hi = new int[texH];
            int foot = -1;
            for (int y = 0; y < texH; y++)
            {
                lo[y] = -1; hi[y] = -1;
                for (int x = 0; x < texW; x++)
                    if (opaque(x, y)) { if (lo[y] < 0) lo[y] = x; hi[y] = x; }
                if (lo[y] >= 0) foot = y;
            }
            if (foot < 0) return b;
            double rowH = drawH / texH, colW = drawW / texW;
            double Dz(double y) => offsetZ + drawH * 0.5 - (y + 0.5) * rowH;
            int Span(int y) => y < 0 || y >= texH || lo[y] < 0 ? 0 : hi[y] - lo[y] + 1;

            int maxSpan = Span(foot), top = foot;
            for (int y = foot - 1; y >= 0; y--)
            {
                int s = Span(y);
                if (s == 0 || s < BaseShare * maxSpan) break;
                if ((foot - y + 1) * rowH > MaxBaseHeight) { top = -1; break; }
                maxSpan = Math.Max(maxSpan, s);
                top = y;
            }
            b.Measured = true;
            b.FootDz = Dz(foot) - rowH * 0.5;
            b.BaseHalfWidth = maxSpan * colW * 0.5;
            if (top < 0)
            {
                // the art is wide all the way up: no distinct base, the footprint centre stays the end
                b.TopDz = b.CentreDz = Dz(Math.Max(0, foot - (int)Math.Round(MaxBaseHeight / rowH)));
                b.Standing = false;
                return b;
            }
            b.TopDz = Dz(top) + rowH * 0.5;
            b.CentreDz = Dz((top + foot) / 2.0);
            int centreRow = (int)Math.Floor((offsetZ + drawH * 0.5) / rowH);
            int stem = Span(centreRow);
            b.StemHalfWidth = stem * colW * 0.5;
            b.Standing = stem < BaseShare * maxSpan && b.CentreDz <= -MinDrop;
            return b;
        }

        /// <summary>The cord's end, z from the footprint centre: the middle of a standing base, else the centre (0).</summary>
        public static double EndDz(ArtBase b) => b.Measured && b.Standing ? b.CentreDz : 0;

        /// <summary>The floor cord's end on a one-cell building (MachineInfo.BaseDz).</summary>
        public static double FloorEndDz(ArtBase b, string defName) => EndDz(b);

        /// <summary>The pole drop wire's end on a one-cell floor building (RM_MapComponent_Aerial.DeviceHome).</summary>
        public static double DropEndDz(ArtBase b) => EndDz(b);
    }
}
