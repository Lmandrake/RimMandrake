using System;

namespace RimMandrake.Shared.PowderEdge
{
    /// <summary>
    /// The edge where a powder (sand, snow, ash) meets a thing that stands partly under it. One shape for every mod
    /// that hides the foot of a picture: Moving Dunes (what stands in the drift) and Creature Behaviors (the sand
    /// swimmers). The owner, 2026-12-24: "The sand covering an object should have an irregular \"cut\" where the sand
    /// comes up on a semi buried object, not a razor-flat line like liquid."
    ///
    /// Pure arithmetic (System only): the offline self-test compiles this file and checks it, number for number,
    /// against the Python reference the look was judged on (SelfTest/powder_edge_reference.py).
    ///
    /// The edge is scaled to the thing (height and wavelength alike): an egg has small waves, a wreck large ones. A small
    /// thing's edge is the near side of its round foot. A wall's face has long low waves only (calm).
    ///
    /// Units are map cells. x runs along the cut, z is up the screen. The edge is a row of points PITCH apart; the
    /// picture is kept above it, and the real ground shows under the uneven cut.
    /// </summary>
    internal static class RM_PowderEdgeKernel
    {
        public const int Sand = 0, Snow = 1, Ash = 2;

        /// <summary>The numbers of one powder's edge.</summary>
        public struct Style
        {
            public double amp, f0, drift, f1, f2, tAmp, tSpace, tProb, tUp, shadow, endDrop, nook, bank;
        }

        public static readonly Style[] Styles =
        {
            // sand: small tongues and slumps, grain-rough
            new Style { amp = 0.095, f0 = 0.55, drift = 0.075, f1 = 2.3, f2 = 6.1, tAmp = 0.095, tSpace = 0.42, tProb = 0.60, tUp = 0.62,
                        shadow = 0.075, endDrop = 0.6, nook = 1.1, bank = 0.9 },
            // snow: softer and rounder
            new Style { amp = 0.050, f0 = 0.45, drift = 0.040, f1 = 1.25, f2 = 2.7, tAmp = 0.030, tSpace = 0.70, tProb = 0.45, tUp = 0.75,
                        shadow = 0.06, endDrop = 0.7, nook = 1.2, bank = 1.0 },
            // ash: flatter
            new Style { amp = 0.018, f0 = 0.5, drift = 0.012, f1 = 2.0, f2 = 7.0, tAmp = 0.016, tSpace = 0.50, tProb = 0.35, tUp = 0.5,
                        shadow = 0.045, endDrop = 0.6, nook = 0.8, bank = 0.5 },
        };

        /// <summary>Cells over which the edge sinks toward an end of the picture (lower round a sharp edge, no crease).</summary>
        public const double EndRound = 0.30;
        /// <summary>Cells the powder runs on past the end of the solid part (the contact shadow thins out over them).</summary>
        public const double EndCap = 0.05;
        /// <summary>Cells between two points of the edge of a full-sized thing (closer on a small one).</summary>
        public const double Pitch = 1.0 / 12.0;
        /// <summary>The most columns one picture is cut into (a picture 5 cells wide or more has wider columns).</summary>
        public const int MaxColumns = 64;
        public const int MaxPoints = MaxColumns + 1;

        /// <summary>The contact shadow: bands of the picture's own shape over each other, darkest at the powder.</summary>
        public const int ShadowSteps = 6;
        public const float ShadowAlpha = 0.057f;

        /// <summary>The powder's own edge is grains, not a knife's: the picture thins out over the last cells above the edge
        /// (Feather times the thing's share of the full size), in FeatherSteps bands over each other.</summary>
        public const double Feather = 0.055, FeatherLeast = 0.022;
        public const int FeatherSteps = 3;
        public const float FeatherAlpha = 0.37f;     // three over each other: 0.37, 0.60, 0.75 of the picture
        /// <summary>The shade a standing thing lays on the powder at its foot: cells below the edge, the same under a
        /// wall, and the least share of the full size it is scaled by.</summary>
        public const double Foot = 0.13, FootCalm = 0.20, FootLeastShare = 0.35;

        /// <summary>A thing FullWidth wide that stands FullHeight out of the powder has the edge at full size.</summary>
        public const double FullWidth = 1.6, FullHeight = 0.8;
        /// <summary>How much the height goes by the width that meets the powder (the rest by the thing's whole width: all of it
        /// would let the edge sink for a moment where wide arms follow a narrow trunk).</summary>
        public const double FootWeight = 0.6;
        /// <summary>The least share of the wavelength (a coin has waves too), of the height, and of Pitch.</summary>
        public const double MinWide = 0.22, HeightLeast = 0.02, Finest = 0.4;
        /// <summary>A small thing's edge is the near side of its round foot: its ends stand this share of its width higher, and
        /// never more than the second share of what stands out of the powder.</summary>
        public const double Belly = 0.18, BellyMost = 0.45;
        /// <summary>A small thing's edge is broken by small slumps (else it reads as the round bottom of a picture): cells high,
        /// at most this share of what stands out, and how many to a cell.</summary>
        public const double Slump = 0.07, SlumpMost = 0.25, SlumpF = 6.0;
        /// <summary>How fast the shape drifts with the depth. The bar (the self-test, many seeds): as the powder rises no
        /// point of the edge sinks, and none rises more than three times as fast as the level line.</summary>
        public const double Live = 0.62;
        /// <summary>A wall's face: long low waves only; cells of climb at which they have their full height.</summary>
        public const double CalmAmp = 0.16, CalmF = 0.62, CalmRise = 0.18;
        /// <summary>The foot of a picture is read over FootRows rows round the level line, so that nothing of the edge jumps
        /// as the powder passes a ledge of the picture.</summary>
        public const int FootRows = 12;
        public const double FootLow = -0.18, FootRow = 0.04, NookReach = 0.12, NookIn = 0.25;

        public static uint H32(int seed, int a, int b)
        {
            unchecked
            {
                uint x = (uint)seed * 0x9E3779B1u;
                x ^= (uint)a * 0x85EBCA6Bu;
                x = (x << 13) | (x >> 19);
                x *= 0xC2B2AE35u;
                x ^= (uint)b * 0x27D4EB2Fu;
                x ^= x >> 15;
                x *= 0x2C1B3C6Du;
                x ^= x >> 12;
                x *= 0x297A2D39u;
                x ^= x >> 15;
                return x;
            }
        }

        public static double H01(int seed, int a, int b = 0) { return H32(seed, a, b) / 4294967296.0; }

        /// <summary>Smooth value noise in [-1, 1].</summary>
        public static double VNoise(int seed, double x, double y)
        {
            double fl = Math.Floor(x), gl = Math.Floor(y);
            int xi = (int)fl, yi = (int)gl;
            double fx = x - fl, fy = y - gl;
            fx = fx * fx * (3 - 2 * fx);
            fy = fy * fy * (3 - 2 * fy);
            double a = H01(seed, xi, yi), b = H01(seed, xi + 1, yi), c = H01(seed, xi, yi + 1), d = H01(seed, xi + 1, yi + 1);
            return ((a + (b - a) * fx) * (1 - fy) + (c + (d - c) * fx) * fy) * 2 - 1;
        }

        /// <summary>How far the edge of a full-sized thing stands above (+) or below (-) the level line at x. phase: the cover height (the shape
        /// drifts slowly as the powder rises and falls). churn: a clock for a body that works in its hole (0 for what
        /// stands still). width: the picture's width (a wide thing has one side higher than the other).</summary>
        public static double Offset(int seed, double x, double phase, double churn, int style, double width)
        {
            Style s = Styles[style];
            double p = phase * Live;
            double e = s.amp * (0.6 * VNoise(seed, x * s.f1, p * 1.7 + churn) + 0.4 * VNoise(seed + 1, x * s.f2, p * 2.9 + churn * 1.6));
            e += s.drift * Math.Min(3.0, Math.Max(0.6, width)) * VNoise(seed + 8, x * s.f0, p * 0.9 + churn * 0.3);
            double sp = s.tSpace;
            int k0 = (int)Math.Floor(x / sp);
            for (int k = k0 - 1; k <= k0 + 1; k++)
            {
                if (H01(seed + 2, k) >= s.tProb) continue;
                double centre = (k + 0.2 + 0.6 * H01(seed + 3, k)) * sp;
                double w = sp * (0.20 + 0.30 * H01(seed + 4, k));
                double d = Math.Abs(x - centre) / w;
                if (d >= 1) continue;
                double sign = H01(seed + 5, k) < s.tUp ? 1.0 : -1.0;
                double live = 0.75 + 0.25 * VNoise(seed + 6, k, p * 2.0 + churn * 0.7);
                double q = 1 - d * d;
                e += sign * s.tAmp * q * q * (0.55 + 0.45 * H01(seed + 7, k)) * live;
            }
            return e;
        }

        /// <summary>The edge along a wall's face: long, low, rounded waves, no tongues. phase: how high the powder has climbed.</summary>
        public static double CalmOffset(int seed, double x, double phase, int style)
        {
            double a = CalmAmp * Styles[style].amp / Styles[Sand].amp;
            a *= Math.Min(1.0, Math.Max(0.0, phase) / CalmRise);
            double p = phase * Live;
            return a * (0.72 * VNoise(seed, x * CalmF, p * 1.1) + 0.28 * VNoise(seed + 1, x * CalmF * 2.3, p * 1.6));
        }

        /// <summary>The share of the full wavelength for a thing whose picture is solid over solidWidth cells.</summary>
        public static double WideShare(double solidWidth) { return Math.Min(1.0, Math.Max(MinWide, solidWidth / FullWidth)); }
        /// <summary>The share of the full height for a thing that stands `stands` cells out of the powder.</summary>
        public static double HighShare(double stands) { return Math.Min(1.0, Math.Max(HeightLeast, stands / FullHeight)); }

        public static int Columns(double width, double wide, int most)
        {
            int n = (int)Math.Ceiling(width / (Pitch * Math.Max(Finest, wide)));
            n = n < 4 ? 4 : n > MaxColumns ? MaxColumns : n;
            return most > 0 && n > most ? most : n;
        }

        /// <summary>Is the picture solid at (x, z)?</summary>
        public interface IOpaque { bool At(double x, double z); }

        /// <summary>What an edge is built from.</summary>
        public struct Request
        {
            public double xLeft, xRight;     // the picture's reach along the cut
            public double z0;                // the level line
            public int seed;                 // the thing (its place or id): the same thing keeps its edge
            public double phase, churn;
            public double wind;              // -1..1: the powder banks higher toward +x (wind > 0) or -x
            public int style;
            public bool continuesLeft, continuesRight;   // the picture runs on past that end (a wall in a row)
            public double bowlCx, bowlHalf, bowlRise;    // the level line is the near rim of a round hole
            public double solidWidth, zTop;              // how wide the picture is solid anywhere, its highest solid point: the
                                                         // edge is scaled to them (solidWidth 0: a full-sized edge)
            public bool calm;                            // a wall's face: long low waves only
            public int most;                             // the most columns (0: as many as the shape needs)
            public double share;                         // set by BuildEdge: the thing's share of the full size
        }

        /// <summary>The edge across a picture. Fills xs, zs (the cut line) and thick (0..1: how much powder stands there,
        /// which scales the contact shadow); cov and full are scratch. Each holds at least MaxPoints. Returns the number of
        /// points (columns + 1).</summary>
        public static int BuildEdge(ref Request r, IOpaque opaque, double[] xs, double[] zs, double[] thick, bool[] cov, double[] full)
        {
            Style s = Styles[r.style];
            double width = r.xRight - r.xLeft;
            bool whole = r.calm || r.solidWidth <= 0.0;
            double wide = whole ? 1.0 : WideShare(r.solidWidth);
            double high = whole ? 1.0 : Math.Min(wide, HighShare(r.zTop - r.z0));
            int n = Columns(width, wide, r.most);
            double step = width / n;
            int first = -1, last = -1;
            for (int i = 0; i <= n; i++)
            {
                double x = r.xLeft + width * i / n;
                xs[i] = x;
                double b = r.z0;
                if (r.bowlHalf > 0.0)
                {
                    double q = Math.Min(1.0, Math.Abs(x - r.bowlCx) / r.bowlHalf);
                    b += r.bowlRise * (1.0 - Math.Sqrt(1.0 - q * q));
                }
                zs[i] = b;
                full[i] = 1.0;
                cov[i] = opaque == null || opaque.At(x, b + 0.03) || opaque.At(x, b + 0.10);
                if (cov[i]) { if (first < 0) first = i; last = i; }
            }
            if (first < 0)
            {
                r.share = high;
                for (int i = 0; i <= n; i++) thick[i] = 0.0;
                return n + 1;
            }
            double left = r.xLeft, right = r.xRight;
            if (opaque != null && !r.calm) FootOf(xs, zs, n, opaque, full, out left, out right);
            // the height goes by what meets the powder (a trunk under wide arms is a narrow thing); r.share: the thing's share
            double foots = whole ? 1.0 : wide + FootWeight * (Math.Min(wide, WideShare(right - left)) - wide);
            high = Math.Min(high, foots);
            r.share = high;
            double small = 1.0 - foots;
            double midX = 0.5 * (r.xLeft + r.xRight), half = Math.Max(0.5 * (right - left), 1e-6);
            double big = 1.0 - Math.Min(1.0, small * 2.0);
            double belly = Math.Min(Belly * 2.0 * half, BellyMost * Math.Max(0.0, r.zTop - r.z0)) * (1.0 - big);
            double slump = Math.Min(Slump, SlumpMost * Math.Max(0.0, r.zTop - r.z0)) * (1.0 - big) * s.amp / Styles[Sand].amp;
            int reach = Math.Max(1, (int)(NookReach / step + 0.5));
            for (int i = 0; i <= n; i++)
            {
                double t;
                if (i >= first && i <= last) t = cov[i] ? 1.0 : 0.75;
                else
                {
                    double d = (i < first ? first - i : i - last) * step;
                    t = d < EndCap ? Math.Sqrt(1.0 - (d / EndCap) * (d / EndCap)) : 0.0;
                }
                thick[i] = t;
                double x = xs[i];
                if (r.calm) { zs[i] += CalmOffset(r.seed, x, r.phase, r.style); continue; }
                double e = high * Offset(r.seed, midX + (x - midX) / wide, r.phase, r.churn, r.style, width);
                double xn = Math.Max(-1.0, Math.Min(1.0, (x - 0.5 * (left + right)) / half));
                e += high * s.amp * s.bank * r.wind * xn;
                e += belly * (xn * xn - 0.35);
                if (slump > 0.0) e += slump * (1.0 - xn * xn * xn * xn) * VNoise(r.seed + 9, x * SlumpF, r.phase * Live * 1.3 + r.churn);
                if (big > 0.0)
                {
                    double dEnd = Math.Max(0.0, Math.Min(r.continuesLeft ? double.MaxValue : x - left, r.continuesRight ? double.MaxValue : right - x));
                    if (dEnd < EndRound)
                    {
                        double q = 1.0 - dEnd / EndRound;
                        e -= big * s.amp * s.endDrop * q * q * (3.0 - 2.0 * q);
                    }
                }
                double inside = opaque == null ? 0.0 : Math.Min(1.0, Math.Min(x - left, right - x) / NookIn);
                if (inside > 0.0)
                {
                    // a nook between two solid parts: the powder heaps there (the narrower the gap, the higher)
                    double near = 0.0, wideGap = 0.0, wNear = 0.0, wWide = 0.0;
                    for (int j = Math.Max(0, i - 4 * reach); j <= Math.Min(n, i + 4 * reach); j++)
                    {
                        double gap = 1.0 - full[j];
                        double wn = Math.Max(0.0, 1.0 - Math.Abs(j - i) / (reach + 1.0)), ww = 1.0 - Math.Abs(j - i) / (4.0 * reach + 1.0);
                        near += wn * gap; wNear += wn; wideGap += ww * gap; wWide += ww;
                    }
                    e += high * s.amp * s.nook * (near / wNear) * (1.0 - wideGap / wWide) * inside;
                }
                zs[i] += e;
            }
            return n + 1;
        }

        /// <summary>The ends of the picture round the level line (still in zs), and how solid each column is there (0..1): the mean
        /// over FootRows rows, the middle rows counting most.</summary>
        private static void FootOf(double[] xs, double[] zs, int n, IOpaque opaque, double[] full, out double left, out double right)
        {
            for (int i = 0; i <= n; i++) full[i] = 0.0;
            left = right = 0.0;
            double ends = 0.0, total = 0.0;
            for (int row = 0; row < FootRows; row++)
            {
                double w = Math.Min(row + 1, FootRows - row), dz = FootLow + FootRow * row;
                int lo = -1, hi = -1;
                for (int i = 0; i <= n; i++)
                {
                    if (!opaque.At(xs[i], zs[i] + dz)) continue;
                    if (lo < 0) lo = i;
                    hi = i;
                    full[i] += w;
                }
                total += w;
                if (lo >= 0) { left += w * xs[lo]; right += w * xs[hi]; ends += w; }
            }
            if (ends <= 0.0)
            {
                left = xs[0]; right = xs[n];
                for (int i = 0; i <= n; i++) full[i] = 1.0;
                return;
            }
            left /= ends; right /= ends;
            for (int i = 0; i <= n; i++) full[i] /= total;
        }

        // ── cutting a four-cornered picture at the edge ──

        /// <summary>Keeps the part of the convex outline (px, pz, count corners, in order) for which a*x + b*z + c >= 0.
        /// Writes to (qx, qz) and returns the new count. The arrays hold at least count + 1.</summary>
        public static int ClipHalf(double[] px, double[] pz, int count, double a, double b, double c, double[] qx, double[] qz)
        {
            int m = 0;
            for (int i = 0; i < count; i++)
            {
                int j = i + 1 == count ? 0 : i + 1;
                double di = a * px[i] + b * pz[i] + c, dj = a * px[j] + b * pz[j] + c;
                bool ini = di >= 0, inj = dj >= 0;
                if (ini) { qx[m] = px[i]; qz[m] = pz[i]; m++; }
                if (ini != inj)
                {
                    double t = di / (di - dj);
                    qx[m] = px[i] + (px[j] - px[i]) * t; qz[m] = pz[i] + (pz[j] - pz[i]) * t; m++;
                }
            }
            return m;
        }

        /// <summary>The part of a four-cornered picture (corners in order round it) that stands above the edge, as one
        /// outline for each column c of the edge: outX/outZ hold column c's corners from c * MaxCorners, counts[c] is how
        /// many (0: nothing of the picture stands there). s1..s4 are scratch of MaxCorners each.</summary>
        public const int MaxCorners = 10;
        public static void CutAbove(double[] qx4, double[] qz4, double[] xs, double[] zs, int points, double[] outX, double[] outZ,
            int[] counts, double[] s1, double[] s2, double[] s3, double[] s4)
        {
            for (int c = 0; c + 1 < points; c++)
            {
                double x0 = xs[c], x1 = xs[c + 1];
                int m = ClipHalf(qx4, qz4, 4, 1, 0, -x0, s1, s2);                       // x >= x0
                if (m >= 3) m = ClipHalf(s1, s2, m, -1, 0, x1, s3, s4);                  // x <= x1
                if (m >= 3)
                {
                    // above the line through (x0, zs[c]) and (x1, zs[c+1]):  (z - z0) * dx - (x - x0) * dz >= 0
                    double dx = x1 - x0, dz = zs[c + 1] - zs[c];
                    m = ClipHalf(s3, s4, m, -dz, dx, x0 * dz - zs[c] * dx, s1, s2);
                }
                if (m < 3) { counts[c] = 0; continue; }
                counts[c] = m;
                for (int k = 0; k < m; k++) { outX[c * MaxCorners + k] = s1[k]; outZ[c * MaxCorners + k] = s2[k]; }
            }
        }
    }
}
