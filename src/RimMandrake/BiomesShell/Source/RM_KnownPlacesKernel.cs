using System;
using System.Collections.Generic;

namespace RimMandrake.Biomes
{
    public enum RM_PlaceState { Unknown, Known, Spent }

    // The rules of the marked places, with no game type in them. Page: design/specs/2026-12-30-marked-places/boundary.md.
    // Test: selftest_marked_places.py compiles this file and runs it on the tiles of the plan.
    // A tile is a direction of length 1 (the frame of PlanetLayer.LongLatOf). Angles are in degrees.
    public static class RM_KnownPlacesKernel
    {
        const double Deg = Math.PI / 180.0;

        static double Dot(double[] a, double[] b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
        static double[] Cross(double[] a, double[] b) => new[] { a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0] };
        static double Length(double[] a) => Math.Sqrt(Dot(a, a));

        public static double Angle(double[] a, double[] b) => Math.Atan2(Length(Cross(a, b)), Dot(a, b)) / Deg;

        /// <summary>From a place to the nearest point of the shorter arc from a to b.</summary>
        public static double FromPath(double[] place, double[] a, double[] b)
        {
            double ends = Math.Min(Angle(place, a), Angle(place, b));
            double[] n = Cross(a, b);
            double l = Length(n);
            if (l < 1e-9) return ends;                                               // no way flown yet
            bool beside = Dot(Cross(n, a), place) > 0 && Dot(Cross(b, n), place) > 0;      // past the start and short of the end
            return beside ? Math.Abs(Math.Asin(Math.Max(-1.0, Math.Min(1.0, Dot(n, place) / l)))) / Deg : ends;
        }

        /// <summary>A road tells of a place on the day side only. sun null: the sun moves, and each road counts.</summary>
        public static bool RoadTells(bool byRoad, double[] place, double[] sun) => byRoad && (sun == null || Dot(place, sun) > 0.0);

        public static RM_PlaceState State(bool showAll, bool famous, bool roadTells, bool found, bool spent) =>
            spent ? RM_PlaceState.Spent : showAll || famous || roadTells || found ? RM_PlaceState.Known : RM_PlaceState.Unknown;

        /// <summary>A saved spent entry holds while the tile holds what a strip leaves: a landmark of that kind or of none, and no other kind
        /// that can be spent. So a planet that is painted again has its own places.</summary>
        public static bool SpentStays<T>(T was, T landmarkKind, IEnumerable<T> onTile, Func<T, bool> neverSpent) where T : class
        {
            if (landmarkKind != null && !landmarkKind.Equals(was)) return false;
            if (onTile != null)
                foreach (T k in onTile)
                    if (!k.Equals(was) && !neverSpent(k)) return false;
            return true;
        }

        /// <summary>Is a thing of a named gift still there to take? A way down counts until somebody has gone in, hacked or not.</summary>
        public static bool StillGives(bool portal, bool entered, bool hackable, bool hacked) => portal ? !entered : !hackable || !hacked;

        /// <summary>What is left of the first count. What came later does not count: of each thing at most the first number of it.</summary>
        public static double Left(IDictionary<string, int> first, IDictionary<string, int> now, Func<string, double> worth)
        {
            double sum = 0.0;
            foreach (KeyValuePair<string, int> kv in first)
                if (now.TryGetValue(kv.Key, out int n)) sum += Math.Min(kv.Value, n) * worth(kv.Key);
            return sum;
        }

        /// <summary>gifts of one kind: {first count, what is left, the share that may be left}. A gift that the map never had says nothing.
        /// Null when the map had none of them: a place that gave nothing is not stripped.</summary>
        public static bool? Stripped(IEnumerable<double[]> gifts)
        {
            bool? all = null;
            foreach (double[] g in gifts)
            {
                if (g[0] <= 0.0) continue;
                if (g[1] > g[0] * g[2] + 1e-9) return false;
                all = true;
            }
            return all;
        }

        /// <summary>kinds: for each kind of the tile, null when it can never be spent or gave nothing, else whether all that it gives is stripped. The first is its own kind.</summary>
        public static bool Spent(IList<bool?> kinds)
        {
            if (kinds.Count == 0 || kinds[0] == null) return false;
            foreach (bool? k in kinds) if (k == false) return false;
            return true;
        }
    }
}
