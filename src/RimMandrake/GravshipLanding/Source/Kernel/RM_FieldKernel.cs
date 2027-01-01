// Verse-free kernel of the landing guide and of the landing census: every place on a map where the whole hull fits, and the ground that
// those places cover. RM_LandingField fills the codes from the live map; SelfTest/FieldTests.cs compiles this file alone.
// Keep it free of Verse/RimWorld/UnityEngine/HarmonyLib: it runs on a worker thread.
using System;
using System.Collections.Generic;
using System.Threading;

namespace RimMandrake.GravshipLanding
{
    /// <summary>What one cell of the map does to a hull over it. The order is part of the census file: append, never insert.</summary>
    public enum FieldCode : byte
    {
        Free, DeepWater, Space, Edge, Zone,                      // Space: ground of the void that the ship may stand over, but not alone
        MountainRock, MountainRoof, Trunk, GreatHeart, Lava, Unlandable, Unbreakable, Occupied, Forbidden,
    }

    /// <summary>The hull as rows of joined cells, for one turn of the ship. Positions are relative to the ship's root cell.</summary>
    public sealed class HullShape
    {
        public int[] z, x0, x1;      // x1 is one past the last cell
        public int cells, minX, maxX, minZ, maxZ;

        public static HullShape From(IEnumerable<KeyValuePair<int, int>> hull)
        {
            var rows = new SortedDictionary<int, SortedSet<int>>();
            foreach (KeyValuePair<int, int> c in hull)
            {
                if (!rows.TryGetValue(c.Value, out SortedSet<int> row)) rows[c.Value] = row = new SortedSet<int>();
                row.Add(c.Key);
            }
            var s = new HullShape { minX = int.MaxValue, maxX = int.MinValue, minZ = int.MaxValue, maxZ = int.MinValue };
            var lz = new List<int>(); var l0 = new List<int>(); var l1 = new List<int>();
            foreach (KeyValuePair<int, SortedSet<int>> row in rows)
            {
                int start = 0, prev = int.MinValue;
                foreach (int x in row.Value)
                {
                    if (prev == int.MinValue) start = x;
                    else if (x != prev + 1) { lz.Add(row.Key); l0.Add(start); l1.Add(prev + 1); start = x; }
                    prev = x;
                    s.cells++;
                    if (x < s.minX) s.minX = x;
                    if (x > s.maxX) s.maxX = x;
                }
                lz.Add(row.Key); l0.Add(start); l1.Add(prev + 1);
                if (row.Key < s.minZ) s.minZ = row.Key;
                if (row.Key > s.maxZ) s.maxZ = row.Key;
            }
            s.z = lz.ToArray(); s.x0 = l0.ToArray(); s.x1 = l1.ToArray();
            return s;
        }

        public IEnumerable<KeyValuePair<int, int>> Cells()
        {
            for (int r = 0; r < z.Length; r++) for (int x = x0[r]; x < x1[r]; x++) yield return new KeyValuePair<int, int>(x, z[r]);
        }

        /// <summary>One quarter turn clockwise, as the game turns a cell: (x, z) goes to (z, -x).</summary>
        public HullShape Turned()
        {
            var l = new List<KeyValuePair<int, int>>(cells);
            foreach (KeyValuePair<int, int> c in Cells()) l.Add(new KeyValuePair<int, int>(c.Value, -c.Key));
            return From(l);
        }
    }

    public sealed class FieldAnswer
    {
        public bool[] anchors;       // root cells where the whole hull is accepted
        public bool[] cover;         // cells that the hull stands on in at least one of those places
        public int places;           // how many
        public int asked;            // root cells where the whole hull lies inside the map's buildable part
    }

    public static class RM_FieldKernel
    {
        public static bool Refuses(byte code) { return code > (byte)FieldCode.Space; }

        /// <summary>The refusal that a player sees marked: the thing itself resists. The map's edge and a quest's zone only end the ground.</summary>
        public static bool Resists(byte code) { return code > (byte)FieldCode.Zone; }

        private static int[] RowSums(byte[] codes, int w, int h, Func<byte, bool> counts)
        {
            var p = new int[(w + 1) * h];
            for (int z = 0; z < h; z++)
            {
                int at = z * (w + 1), n = 0;
                for (int x = 0; x < w; x++) { if (counts(codes[z * w + x])) n++; p[at + x + 1] = n; }
            }
            return p;
        }

        /// <summary>Asks every root cell of the map. The cost is one subtraction for each row of the hull, never one for each hull cell.</summary>
        public static FieldAnswer Solve(byte[] codes, int w, int h, HullShape hull, int waterAllowed, CancellationToken stop = default(CancellationToken))
        {
            var a = new FieldAnswer { anchors = new bool[w * h], cover = new bool[w * h] };
            if (hull.cells == 0) return a;
            int[] refuse = RowSums(codes, w, h, Refuses);
            int[] edge = RowSums(codes, w, h, c => c == (byte)FieldCode.Edge);
            int[] water = RowSums(codes, w, h, c => c == (byte)FieldCode.DeepWater);
            bool anySpace = Array.IndexOf(codes, (byte)FieldCode.Space) >= 0;
            int[] space = anySpace ? RowSums(codes, w, h, c => c == (byte)FieldCode.Space) : null;
            int runs = hull.z.Length, wide = w + 1;
            var diff = new int[wide * h];
            // The rows of the hull that reach farthest are asked first for the edge: they decide it alone.
            for (int az = -hull.minZ; az + hull.maxZ < h; az++)
            {
                stop.ThrowIfCancellationRequested();
                for (int ax = -hull.minX; ax + hull.maxX < w; ax++)
                {
                    bool refused = false, off = false;
                    int wet = 0, empty = 0;
                    for (int r = 0; r < runs; r++)
                    {
                        int at = (az + hull.z[r]) * wide + ax, a0 = at + hull.x0[r], a1 = at + hull.x1[r];
                        if (edge[a1] != edge[a0]) { off = true; break; }
                        if (refused) continue;
                        if (refuse[a1] != refuse[a0]) { refused = true; continue; }
                        wet += water[a1] - water[a0];
                        if (wet > waterAllowed) { refused = true; continue; }
                        if (anySpace) empty += space[a1] - space[a0];
                    }
                    if (off) continue;
                    a.asked++;
                    if (refused || empty == hull.cells) continue;
                    if (az < 0 || az >= h || ax < 0 || ax >= w) continue;     // the ship's root itself must stand on the map
                    a.places++;
                    a.anchors[az * w + ax] = true;
                    for (int r = 0; r < runs; r++)
                    {
                        int at = (az + hull.z[r]) * wide + ax;
                        diff[at + hull.x0[r]]++;
                        diff[at + hull.x1[r]]--;
                    }
                }
            }
            for (int z = 0; z < h; z++)
            {
                int n = 0;
                for (int x = 0; x < w; x++) { n += diff[z * wide + x]; a.cover[z * w + x] = n > 0; }
            }
            return a;
        }

        /// <summary>The spot that a ship has at (x, z) is still good: Solve accepts this root, and nothing is built under the hull. Ground that
        /// another step took is not asked: it closes ground to the search for a new place, and a lone island takes the ship's own ground so.</summary>
        public static bool Stands(byte[] codes, bool[] built, int w, int h, HullShape hull, int x, int z, int waterAllowed)
        {
            if (hull.cells == 0 || x < 0 || z < 0 || x >= w || z >= h) return false;
            int wet = 0, empty = 0;
            foreach (KeyValuePair<int, int> c in hull.Cells())
            {
                int cx = x + c.Key, cz = z + c.Value;
                if (cx < 0 || cz < 0 || cx >= w || cz >= h) return false;
                int i = cz * w + cx;
                if (built[i] || Refuses(codes[i])) return false;
                if (codes[i] == (byte)FieldCode.DeepWater) wet++;
                else if (codes[i] == (byte)FieldCode.Space) empty++;
            }
            return wet <= waterAllowed && empty < hull.cells;
        }

        /// <summary>The accepted root nearest to a cell, or -1.</summary>
        public static int Nearest(bool[] anchors, int w, int h, int x, int z)
        {
            int best = -1; long bestD = long.MaxValue;
            for (int i = 0; i < anchors.Length; i++)
            {
                if (!anchors[i]) continue;
                long dx = i % w - x, dz = i / w - z, d = dx * dx + dz * dz;
                if (d < bestD) { bestD = d; best = i; }
            }
            return best;
        }

        /// <summary>The root where the hull lies on the least that must go, for a map with no accepted place: `cost` of a code, below 0 where no
        /// ship can ever stand. Of equal roots the one nearest to (cx, cz). -1 when no root is possible.</summary>
        public static int Cheapest(byte[] codes, int w, int h, HullShape hull, Func<byte, int> cost, int cx, int cz, out long least)
        {
            least = long.MaxValue;
            int best = -1, wide = w + 1; long bestD = long.MaxValue;
            var sum = new long[wide * h];
            int[] never = RowSums(codes, w, h, c => cost(c) < 0);
            for (int z = 0; z < h; z++)
            {
                long n = 0;
                for (int x = 0; x < w; x++) { n += Math.Max(0, cost(codes[z * w + x])); sum[z * wide + x + 1] = n; }
            }
            for (int az = Math.Max(0, -hull.minZ); az < h && az + hull.maxZ < h; az++)
                for (int ax = Math.Max(0, -hull.minX); ax < w && ax + hull.maxX < w; ax++)
                {
                    long n = 0; bool ok = true;
                    for (int r = 0; r < hull.z.Length && n <= least; r++)
                    {
                        int at = (az + hull.z[r]) * wide + ax, a0 = at + hull.x0[r], a1 = at + hull.x1[r];
                        if (never[a1] != never[a0]) { ok = false; break; }
                        n += sum[a1] - sum[a0];
                    }
                    if (!ok || n > least) continue;
                    long dx = ax - cx, dz = az - cz, d = dx * dx + dz * dz;
                    if (n == least && d >= bestD) continue;
                    least = n; bestD = d; best = az * w + ax;
                }
            return best;
        }

        /// <summary>A hollow round the hull with a ragged edge, as wind and water leave it: every cell nearer to the hull than a border that wanders
        /// between `min` and `max` cells.</summary>
        public static bool[] Hollow(bool[] hull, int w, int h, int min, int max, int seed)
        {
            var far = new int[hull.Length];
            var line = new List<int>();
            for (int i = 0; i < far.Length; i++) { far[i] = hull[i] ? 0 : int.MaxValue; if (hull[i]) line.Add(i); }
            for (int k = 0; k < line.Count; k++)                      // steps to the eight neighbours, nearest first
            {
                int c = line[k], x = c % w, z = c / w;
                if (far[c] >= max) continue;
                for (int dz = -1; dz <= 1; dz++)
                    for (int dx = -1; dx <= 1; dx++)
                    {
                        int nx = x + dx, nz = z + dz;
                        if (nx < 0 || nz < 0 || nx >= w || nz >= h || far[nz * w + nx] <= far[c] + 1) continue;
                        far[nz * w + nx] = far[c] + 1; line.Add(nz * w + nx);
                    }
            }
            var open = new bool[hull.Length];
            foreach (int c in line) open[c] = far[c] <= min + (max - min) * Wander(c % w / 7f, c / w / 7f, seed);
            return open;
        }

        /// <summary>Smooth noise from 0 to 1.</summary>
        private static float Wander(float x, float z, int seed)
        {
            int x0 = (int)x, z0 = (int)z; float fx = x - x0, fz = z - z0;
            fx = fx * fx * (3f - 2f * fx); fz = fz * fz * (3f - 2f * fz);
            float a = Dice(x0, z0, seed) + (Dice(x0 + 1, z0, seed) - Dice(x0, z0, seed)) * fx, b = Dice(x0, z0 + 1, seed) + (Dice(x0 + 1, z0 + 1, seed) - Dice(x0, z0 + 1, seed)) * fx;
            return a + (b - a) * fz;
        }

        private static float Dice(int x, int z, int seed)
        {
            unchecked { uint n = (uint)(x * 374761393 + z * 668265263 + seed * 1274126177); n = (n ^ (n >> 13)) * 1274126177u; return ((n ^ (n >> 16)) & 0xffff) / 65535f; }
        }

        /// <summary>Marks each body of joined cells (sides only) that holds more than `limit` cells.</summary>
        public static bool[] BodiesOver(bool[] of, int w, int h, int limit) { return BodiesOver(of, w, h, limit, out int _); }

        public static bool[] BodiesOver(bool[] of, int w, int h, int limit, out int bodies)
        {
            bodies = 0;
            var big = new bool[of.Length];
            var seen = new bool[of.Length];
            var body = new List<int>();
            for (int s = 0; s < of.Length; s++)
            {
                if (!of[s] || seen[s]) continue;
                body.Clear(); body.Add(s); seen[s] = true;
                for (int i = 0; i < body.Count; i++)
                {
                    int c = body[i], x = c % w;
                    if (x > 0) Join(c - 1, of, seen, body);
                    if (x < w - 1) Join(c + 1, of, seen, body);
                    if (c >= w) Join(c - w, of, seen, body);
                    if (c < of.Length - w) Join(c + w, of, seen, body);
                }
                if (body.Count <= limit) continue;
                bodies++;
                foreach (int c in body) big[c] = true;
            }
            return big;
        }

        private static void Join(int c, bool[] of, bool[] seen, List<int> body)
        {
            if (of[c] && !seen[c]) { seen[c] = true; body.Add(c); }
        }
    }
}
