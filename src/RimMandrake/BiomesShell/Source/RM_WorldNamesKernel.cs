using System;

namespace RimMandrake.Biomes
{
    // The rules of the names of lands and seas on the world map, with no game in them: where each letter of a name stands, how tall
    // it is at a camera height, and how strong. RM_WorldNames.cs draws by these rules; selftest_world_names.py asks them here.
    // design/specs/2026-12-31-world-region-names/boundary.md is the page.
    public static class RM_WorldNamesKernel
    {
        // The names go as the camera leaves the ground for orbit, with every other mark of the ground: RM_WorldZoomKernel.Ground decides the
        // heights (whole to 820, gone at 1000), and no number of them stands here.
        // The tallest that a capital is drawn, as a share of the height of the screen, for a name read from the whole globe (1), from
        // the middle (2) and close (3). Danger guarded: the user called letters ten tiles tall "far too large and rather in the way".
        public static readonly double[] MostTall = { 0.0, 0.026, 0.018, 0.014 };
        // A name of tier 2 or 3 comes in when a tile is this wide, as a share of the height of the screen: nothing, then whole.
        // With the whole globe in view (a tile 1.4% of the screen wide at camera height 620) only the great names are read.
        public static readonly double[] ComesAt = { 0.0, 0.0, 0.0170, 0.0340 }, WholeAt = { 0.0, 0.0, 0.0210, 0.0420 };
        // A name of the whole globe or of the middle leaves again close to the ground, where it lies over roads and woods and says
        // little; a close name stays. A tile this wide, as a share of the height of the screen: whole, then gone.
        public const double LeavesAt = 0.075, GoneBy = 0.095;
        // The seal of a settlement is drawn about 72 of 1980 points of the screen wide (measured in the pictures of 2026-12-31): half of
        // that and a tenth more, as a share of the height of the screen. Danger guarded: a letter that shows from under a seal.
        public const double SealShare = 0.020;
        // A name that is drawn smaller than its land opens its gaps to this many times the gap of its kind, never wider. Danger guarded:
        // italic letters that stand a letter height apart are spelled out, not read (the picture judge of 2026-12-31 on "Twilight Sea").
        public const double Opens = 2.9;
        public const double AimCapitals = 0.38, AimItalic = 0.16;      // the gap that a name is set with where it has the room: capitals stand apart, italic closer
        public const double SmallCapital = 0.78;      // a small capital against a capital
        public const double TooSmall = 7.0, Readable = 10.0;       // points of the screen: a capital under the first is not drawn

        public static double Smooth(double lo, double hi, double x)
        {
            if (hi <= lo) return x >= hi ? 1.0 : 0.0;
            double t = Math.Max(0.0, Math.Min(1.0, (x - lo) / (hi - lo)));
            return t * t * (3.0 - 2.0 * t);
        }

        /// <summary>The strength of every name at a camera height (the distance of the camera from the middle of the planet).</summary>
        public static double ByHeight(double height) => RM_WorldZoomKernel.Ground(height);

        /// <summary>The strength of a name of a tier when a tile is this share of the height of the screen wide.</summary>
        public static double ByTier(int tier, double tileShare)
        {
            int t = Math.Max(1, Math.Min(3, tier));
            double comes = t == 1 ? 1.0 : Smooth(ComesAt[t], WholeAt[t], tileShare);
            return t == 3 ? comes : comes * (1.0 - Smooth(LeavesAt, GoneBy, tileShare));
        }

        /// <summary>The strength of a place near the edge of the globe. facing: the cosine between the letter and the camera, seen
        /// from the middle of the planet. horizon: that cosine at the edge (radius / camera height).</summary>
        public static double ByLimb(double facing, double horizon)
        {
            double room = 1.0 - horizon;
            return Smooth(horizon + 0.18 * room, horizon + 0.40 * room, facing);      // near the edge a name is squeezed flat long before it is hidden
        }

        static readonly double[] aPlace = new double[3], aAlong = new double[3], aUp = new double[3];      // one thread draws

        /// <summary>The strength of a whole name near the edge of the globe: that of its letter nearest to the edge, so that a name is
        /// read whole or not at all, and no two letters of it are left at the edge. widths: each letter, in letter heights. height, gap,
        /// start: as Lay gives them, in radians. eye: the unit vector from the middle of the planet to the camera.</summary>
        public static double ByLimbOfName(Bow bow, double[] widths, double height, double gap, double start, double[] eye, double horizon)
        {
            double[] place = aPlace;
            double least = 1.0, at = start;
            for (int i = 0; i < widths.Length; i++)
            {
                double w = widths[i] * height;
                bow.At(at + w / 2.0, place, aAlong, aUp);
                least = Math.Min(least, place[0] * eye[0] + place[1] * eye[1] + place[2] * eye[2]);
                at += w + gap;
            }
            return ByLimb(least, horizon);
        }

        /// <summary>The strength of a name whose capital is this many points of the screen tall.</summary>
        public static double BySmall(double points) => Smooth(TooSmall, Readable, points);

        /// <summary>The strength of a letter that stands this far from a mark of the map: whole at the reach, where it stands clear of
        /// the seal; gone at seven tenths of it, where the seal lies on it.</summary>
        public static double ByMark(double away, double reach) => Smooth(0.7 * reach, reach, away);

        /// <summary>How far a letter keeps from a mark of the map: six tenths of its height and the seal. height and span (the ground
        /// that the height of the screen holds) in one unit.</summary>
        public static double Reach(double height, double span) => 0.6 * height + SealShare * span;

        /// <summary>A name moved along its line off the marks of the map. Gives the strength of the whole name and where it begins:
        /// the nearest place to start where no letter touches a mark; with no such place, the place where the name is least hurt, and
        /// the name is that weak as a whole. So a name is read whole or not at all, and no word stands with a hole in it.
        /// All lengths in radians; marks are unit vectors from the middle of the planet, and a fourth number of a mark is its own half width,
        /// which the name keeps clear of too. enough: a place no better than this is not looked at to its end.</summary>
        public static double Clear(Bow bow, double[] widths, double height, double gap, double start, double length, double[][] marks, int count, double reach, out double best, double enough = -1.0)
        {
            best = start;
            if (count == 0) return 1.0;
            double own = 0.0;
            for (int i = 0; i < widths.Length; i++) own += widths[i];
            double room = Math.Max(0.0, length - (own * height + gap * Math.Max(0, widths.Length - 1))), step = Math.Max(height, room / 16.0), most = enough;
            for (int k = 0; k <= 32; k++)          // 16 steps each way: a step is at least room / 16, so the whole line is searched from any start
            {
                double at = start + ((k & 1) == 1 ? 1 : -1) * ((k + 1) / 2) * step;
                if (k > 0 && (at < 0.0 || at > room)) continue;
                double s = Free(bow, widths, height, gap, at, marks, count, reach, most);
                if (s > most) { most = s; best = at; }
                if (s >= 1.0) break;
            }
            return most;
        }

        /// <summary>The same over the lines that a name may lie on: its own first, then those beside it, each on its own land. The first line
        /// with a clear place takes it; with none, the line where the name is hurt least. which: the line that it took.</summary>
        public static double ClearOnAny(Bow[] lines, double[] widths, double height, double gap, double start, double[][] marks, int count, double reach, out int which, out double best)
        {
            which = 0; best = start;
            double most = -1.0;
            for (int i = 0; i < lines.Length && most < 1.0; i++)
            {
                double s = Clear(lines[i], widths, height, gap, start, lines[i].Length, marks, count, reach, out double at, most);
                if (s > most) { most = s; which = i; best = at; }
            }
            return most;
        }

        static double Free(Bow bow, double[] widths, double height, double gap, double start, double[][] marks, int count, double reach, double enough)
        {
            double least = 1.0, at = start;
            for (int i = 0; i < 2 * widths.Length - 1; i++)                          // each letter, and the middle of each gap: a sign between two letters reads as a letter
            {
                double w = i % 2 == 0 ? widths[i / 2] * height : gap;
                bow.At(at + w / 2.0, aPlace, aAlong, aUp);
                for (int m = 0; m < count; m++)
                {
                    double dx = aPlace[0] - marks[m][0], dy = aPlace[1] - marks[m][1], dz = aPlace[2] - marks[m][2];
                    least = Math.Min(least, ByMark(Math.Sqrt(dx * dx + dy * dy + dz * dz), marks[m].Length > 3 ? reach + marks[m][3] : reach));
                }
                if (least <= enough) return least;
                at += w;
            }
            return least;
        }

        /// <summary>The circle on the planet through three places, walked from the first to the third. All lengths are radians.</summary>
        public sealed class Bow
        {
            readonly double[] n, c, a, b;
            public readonly double Radius, Sweep, Length;

            public Bow(double[] p0, double[] p1, double[] p2)
            {
                p0 = Unit(p0); p1 = Unit(p1); p2 = Unit(p2);
                double[] m = Cross(Sub(p1, p0), Sub(p2, p1));
                if (Dot(m, m) < 1e-18)                              // two of the places are one: the great circle through the ends
                {
                    m = Cross(p0, p2);
                    if (Dot(m, m) < 1e-18) m = Math.Abs(p0[1]) < 0.9 ? Cross(p0, new[] { 0.0, 1.0, 0.0 }) : Cross(p0, new[] { 1.0, 0.0, 0.0 });
                }
                n = Unit(m);
                double d = Dot(n, p0);
                c = new[] { n[0] * d, n[1] * d, n[2] * d };
                a = Sub(p0, c);
                Radius = Math.Sqrt(Dot(a, a));
                b = Cross(n, a);
                double[] e = Sub(p2, c);
                double sweep = Math.Atan2(Dot(e, b), Dot(e, a));
                Sweep = sweep > 1e-9 ? sweep : sweep + 2.0 * Math.PI;
                Length = Radius * Sweep;
            }

            /// <summary>The place at the way s from the first place, the direction of the writing there, and the top of a letter there.
            /// A name that runs east has its tops to the north.</summary>
            public void At(double s, double[] place, double[] along, double[] up)
            {
                double t = s / Radius, ca = Math.Cos(t), sa = Math.Sin(t);
                for (int i = 0; i < 3; i++) { place[i] = c[i] + ca * a[i] + sa * b[i]; along[i] = -sa * a[i] + ca * b[i]; }
                double m = Math.Sqrt(Dot(along, along));
                for (int i = 0; i < 3; i++) along[i] /= m;
                up[0] = along[1] * place[2] - along[2] * place[1];
                up[1] = along[2] * place[0] - along[0] * place[2];
                up[2] = along[0] * place[1] - along[1] * place[0];
            }

            /// <summary>The same line moved to the side by an angle: to the tops of its letters, or under 0 to their feet.</summary>
            public Bow Beside(double way)
            {
                double[][] to = new double[3][];
                double[] place = new double[3], along = new double[3], up = new double[3];
                for (int k = 0; k < 3; k++)
                {
                    At(Length * k / 2.0, place, along, up);
                    to[k] = new double[3];
                    for (int i = 0; i < 3; i++) to[k][i] = place[i] * Math.Cos(way) + up[i] * Math.Sin(way);
                }
                return new Bow(to[0], to[1], to[2]);
            }

            /// <summary>The way along the bow (from the first place) of its point nearest to q; under 0 or over Length when q lies off an end.</summary>
            public double Nearest(double[] q)
            {
                double[] e = Sub(q, c);
                return Math.Atan2(Dot(e, b), Dot(e, a)) * Radius;      // a bow of a name sweeps less than half a turn
            }
        }

        /// <summary>A name on its line. widths: each letter with its own room, in letter heights. natural: the letter height that the
        /// land gives. length: the line. most: the tallest allowed now. look: the way along the line that the eye is nearest to.
        /// aim: the gap that this kind of name is set with, in letter heights. All lengths in one unit.
        /// Gives the height of a letter, the gap between two letters, and where the first letter begins.
        /// At its natural height a name fills its line. Drawn at half that height or less, its gaps are the aim, or its own gap where
        /// that lies between the aim and Opens times the aim; and it stays near the eye, inside its line.</summary>
        public static void Lay(double[] widths, double natural, double length, double most, double look, double aim, out double height, out double gap, out double start)
        {
            double own = 0.0;
            for (int i = 0; i < widths.Length; i++) own += widths[i];
            int gaps = Math.Max(1, widths.Length - 1);
            if (own <= 0.0 || length <= 0.0) { height = 0.0; gap = 0.0; start = 0.0; return; }
            double full = Math.Min(natural, length / own);         // the gaps never close below nothing: then the letters shrink
            height = Math.Min(full, most);
            double wide = (length - own * full) / gaps / full;     // the gap of the name at its natural height, in letter heights
            double small = Math.Max(aim, Math.Min(wide, aim * Opens));
            double g = small + (wide - small) * Smooth(0.5, 1.0, height / full);
            gap = Math.Min(g * height, (length - own * height) / gaps);
            double run = own * height + gap * gaps;
            double mid = Math.Max(run / 2.0, Math.Min(length - run / 2.0, look));
            start = mid - run / 2.0;
        }

        static double Dot(double[] x, double[] y) => x[0] * y[0] + x[1] * y[1] + x[2] * y[2];
        static double[] Sub(double[] x, double[] y) => new[] { x[0] - y[0], x[1] - y[1], x[2] - y[2] };
        static double[] Cross(double[] x, double[] y) => new[] { x[1] * y[2] - x[2] * y[1], x[2] * y[0] - x[0] * y[2], x[0] * y[1] - x[1] * y[0] };
        static double[] Unit(double[] v) { double m = Math.Sqrt(Dot(v, v)); return new[] { v[0] / m, v[1] / m, v[2] / m }; }
    }
}
