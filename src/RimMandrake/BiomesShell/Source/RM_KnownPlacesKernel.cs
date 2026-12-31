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

        // ---------------------------------------------------------------- the signs from afar
        public const double FadeSeconds = 0.2, CloseUp = 170.0, WholeGlobe = 340.0;      // heights of the camera; the planet has the radius 100 and the lowest camera is 125
        public const double FarGap = 0.088;                           // of the height of the screen: how far two signs of one family stand apart on the whole globe
        public const double OtherFamily = 3.2, Town = 2.6;            // a sign of another family, and a settlement, may stand so many times closer

        static double Smooth(double x) { x = Math.Max(0.0, Math.Min(1.0, x)); return x * x * (3.0 - 2.0 * x); }

        /// <summary>The gap between two signs of one family on the ground, as a chord on a planet of radius 1. 0 close by: there every sign stands.</summary>
        public static double Reach(double height, double radius, double halfTan) =>
            FarGap * Smooth((height - CloseUp) / (WholeGlobe - CloseUp)) * 2.0 * halfTan * (height - radius) / radius;

        /// <summary>For each sign the reach at which it parts from its neighbours; it stands while the reach is smaller. The sign that is farthest from
        /// all that stand already comes next, so that a lower camera only adds signs, and each sign that is left out has one that stands within the reach.
        /// It hangs on the places alone, not on the view: nothing jumps while the globe turns. Of two that are as far the first of the list comes first.</summary>
        public static double[] Part(IList<double[]> at, IList<string> family, IList<double[]> towns)
        {
            int n = at.Count;
            var near = new double[n];
            var part = new double[n];
            var stands = new bool[n];
            for (int i = 0; i < n; i++)
            {
                near[i] = double.PositiveInfinity;
                foreach (double[] t in towns) near[i] = Math.Min(near[i], Chord(at[i], t) * Town);
            }
            for (int k = 0; k < n; k++)
            {
                int next = -1;
                for (int i = 0; i < n; i++) if (!stands[i] && (next < 0 || near[i] > near[next])) next = i;
                stands[next] = true;
                part[next] = near[next];
                for (int i = 0; i < n; i++)
                    if (!stands[i]) near[i] = Math.Min(near[i], Chord(at[i], at[next]) * (family[i] == family[next] ? 1.0 : OtherFamily));
            }
            return part;
        }

        static double Chord(double[] a, double[] b)
        {
            double x = a[0] - b[0], y = a[1] - b[1], z = a[2] - b[2];
            return Math.Sqrt(x * x + y * y + z * z);
        }

        /// <summary>How much of a sign shows, 0 to 1. facing: 1 where the ground looks at the camera, 0 at the rim, where the ground is seen from the side
        /// and the signs would crowd.</summary>
        public static double Shows(double part, double reach, double facing) =>
            reach <= 0.0 ? 1.0 : facing <= 0.0 ? 0.0 : Smooth((part * facing / reach - 1.0) / 0.15);

        /// <summary>What is left of a sign that a seal has pushed aside by so many of its own widths. Close by it only steps aside; from afar it gives way.</summary>
        public static double GivesWay(double pushed, double reach) => reach <= 0.0 ? 1.0 : 1.0 - Smooth((pushed - 0.3) / 0.5);

        /// <summary>How strongly a sign is drawn after so many seconds more: it goes to whole or to gone, never to rest between. Less than 0: not drawn yet.</summary>
        public static double Fade(double was, double shows, double seconds)
        {
            double to = shows >= 0.5 ? 1.0 : 0.0;
            return was < 0.0 ? to : to > was ? Math.Min(to, was + seconds / FadeSeconds) : Math.Max(to, was - seconds / FadeSeconds);
        }
    }
}
