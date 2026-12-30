using System;
using System.Collections.Generic;

namespace RimMandrake.Biomes
{
    // The geometry of the line of asteroids round the terminator, with no game type in it.
    // Page: design/specs/2026-12-30-asteroid-line/boundary.md. Test: selftest_asteroid_line.py compiles this file and runs it on the real orbit tiles.
    // A tile is a direction of length 1: x to longitude 90, y to the north pole, z away from longitude 0 (the frame of PlanetLayer.LongLatOf).
    public sealed class RM_AsteroidLineKernel
    {
        const double Deg = Math.PI / 180.0;

        readonly double[][] at;
        readonly double[] sun, east, north;      // east and north: two ways square to the sun line; the ring is measured from the first to the second
        public readonly double tileWidth;        // degrees between two neighbours, on average

        public RM_AsteroidLineKernel(double[][] tiles, double sunLatitude, double sunLongitude)
        {
            at = tiles;
            sun = Direction(sunLatitude, sunLongitude);
            double[] pole = Math.Abs(sun[1]) < 0.9 ? new[] { 0.0, 1.0, 0.0 } : new[] { 1.0, 0.0, 0.0 };
            east = Unit(Cross(pole, sun));
            north = Cross(sun, east);
            // hexagons that cover the ball: one tile has 4 pi / n of it, and two neighbours stand sqrt(2 / sqrt 3 * area) apart
            tileWidth = Math.Sqrt(2.0 / Math.Sqrt(3.0) * 4.0 * Math.PI / Math.Max(1, tiles.Length)) / Deg;
        }

        public static double[] Direction(double latitude, double longitude)
        {
            double la = latitude * Deg, lo = longitude * Deg;
            return new[] { Math.Cos(la) * Math.Sin(lo), Math.Sin(la), -Math.Cos(la) * Math.Cos(lo) };
        }

        static double Dot(double[] a, double[] b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
        static double[] Cross(double[] a, double[] b) => new[] { a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0] };

        static double[] Unit(double[] a)
        {
            double l = Math.Sqrt(Dot(a, a));
            return new[] { a[0] / l, a[1] / l, a[2] / l };
        }

        /// <summary>Degrees between two directions.</summary>
        public static double Angle(double[] a, double[] b) => Math.Acos(Math.Max(-1.0, Math.Min(1.0, Dot(a, b)))) / Deg;

        public double Between(int a, int b) => Angle(at[a], at[b]);

        /// <summary>Degrees of the sun over the horizon of a tile; under it, less than 0.</summary>
        public double SunHeight(int tile) => 90.0 - Angle(at[tile], sun);

        /// <summary>The sun stands on the horizon of the tile or over it. A tile exactly on the terminator is lit, whatever the last digit says.</summary>
        bool Lit(int tile) => SunHeight(tile) > -0.01;

        /// <summary>A tile of the ring: the terminator runs through it or along its edge.</summary>
        public bool OnRing(int tile) => Math.Abs(SunHeight(tile)) <= tileWidth / 2.0;

        /// <summary>The tile of each rock of the line, in order round the ring: the nearest lit tile to each of `rocks` even points of the terminator.
        /// `first` is the place of the first point, in steps. A point with no lit tile within a tile width gives no place.</summary>
        public List<int> Line(int rocks, double first)
        {
            var places = new List<int>();
            for (int k = 0; k < rocks; k++)
            {
                double turn = 2.0 * Math.PI * (k + first) / rocks;
                var point = new double[3];
                for (int i = 0; i < 3; i++) point[i] = Math.Cos(turn) * east[i] + Math.Sin(turn) * north[i];
                Add(places, point, true);
            }
            return places;
        }

        /// <summary>Adds the free tile nearest to a point, when one lies within a tile width.</summary>
        public void Add(List<int> places, double[] point, bool lit)
        {
            int best = -1;
            double angle = tileWidth;
            for (int i = 0; i < at.Length; i++)
            {
                double a = Angle(at[i], point);
                if (a >= angle || (lit && !Lit(i)) || places.Contains(i)) continue;
                best = i;
                angle = a;
            }
            if (best >= 0) places.Add(best);
        }

        /// <summary>The free place with the widest gap round it, or -1. `first` breaks a tie, so that a new world does not always begin at one spot.</summary>
        public int WidestGap(List<int> places, Predicate<int> free, int first)
        {
            int best = -1;
            double widest = -1.0;
            for (int k = 0; k < places.Count; k++)
            {
                int tile = places[(k + first) % places.Count];
                if (!free(tile)) continue;
                double gap = 360.0;
                foreach (int other in places) if (other != tile && !free(other)) gap = Math.Min(gap, Between(tile, other));
                if (gap <= widest + 0.001) continue;
                best = tile;
                widest = gap;
            }
            return best;
        }
    }
}
