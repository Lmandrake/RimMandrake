// The whole-map answer of the landing guide, with no game. Each test names one promise.
using System;
using System.Collections.Generic;

namespace RimMandrake.GravshipLanding.SelfTest
{
    internal static class FieldTests
    {
        private static void True(bool ok, string what) { if (!ok) throw new Exception(what); }

        /// <summary>The slow honest answer: each hull cell asked by itself.</summary>
        private static bool Fits(byte[] codes, int w, int h, HullShape hull, int ax, int az, int allowed)
        {
            int wet = 0, empty = 0;
            foreach (KeyValuePair<int, int> c in hull.Cells())
            {
                int x = ax + c.Key, z = az + c.Value;
                if (x < 0 || z < 0 || x >= w || z >= h) return false;
                byte k = codes[z * w + x];
                if (RM_FieldKernel.Refuses(k)) return false;
                if (k == (byte)FieldCode.DeepWater) wet++;
                if (k == (byte)FieldCode.Space) empty++;
            }
            return wet <= allowed && empty < hull.cells;
        }

        private sealed class Rocks : IRockWorld
        {
            public int w, h; public bool[] rock, roof;
            private bool In(int x, int z) { return x >= 0 && z >= 0 && x < w && z < h; }
            public bool IsRock(int x, int z) { return In(x, z) && rock[z * w + x]; }
            public bool UnderMountain(int x, int z) { return In(x, z) && roof[z * w + x]; }
        }

        private static HullShape Hull(params string[] rows)
        {
            var l = new List<KeyValuePair<int, int>>();
            for (int z = 0; z < rows.Length; z++) for (int x = 0; x < rows[z].Length; x++) if (rows[z][x] == '#') l.Add(new KeyValuePair<int, int>(x - 1, z - 1));
            return HullShape.From(l);
        }

        public static List<string> Run(int maps, int seed, out int cases)
        {
            var fails = new List<string>(); int n = 0;
            Action<string, Action> t = (name, a) => { n++; try { a(); } catch (Exception e) { fails.Add("field: " + name + ": " + e.Message); } };

            t("the whole-map answer is the cell-by-cell answer, for a ring with a spoke, every turn, on many maps", () =>
            {
                var rnd = new Random(seed);
                int yes = 0, no = 0;
                for (int m = 0; m < maps; m++)
                {
                    int w = rnd.Next(9, 26), h = rnd.Next(9, 26), allowed = rnd.Next(0, 6);
                    var codes = new byte[w * h];
                    double bad = rnd.NextDouble() * 0.06, wet = rnd.NextDouble() * 0.4, empty = rnd.Next(4) == 0 ? 0.8 : 0;
                    for (int i = 0; i < codes.Length; i++)
                    {
                        double r = rnd.NextDouble();
                        codes[i] = r < bad ? (byte)rnd.Next(3, 14) : r < bad + wet ? (byte)FieldCode.DeepWater : r < bad + wet + empty ? (byte)FieldCode.Space : (byte)0;
                    }
                    HullShape hull = Hull("######", "#....#", "#.####", "#....#", "######");
                    for (int turn = 0; turn < 4; turn++, hull = hull.Turned())
                    {
                        FieldAnswer a = RM_FieldKernel.Solve(codes, w, h, hull, allowed);
                        var cover = new bool[w * h]; int places = 0;
                        for (int az = 0; az < h; az++) for (int ax = 0; ax < w; ax++)
                        {
                            bool want = Fits(codes, w, h, hull, ax, az, allowed);
                            True(a.anchors[az * w + ax] == want, "map " + m + " turn " + turn + " root " + ax + "," + az + ": want " + want);
                            if (want) { places++; yes++; foreach (KeyValuePair<int, int> c in hull.Cells()) cover[(az + c.Value) * w + ax + c.Key] = true; } else no++;
                        }
                        True(a.places == places, "count " + a.places + ", want " + places);
                        for (int i = 0; i < cover.Length; i++) True(cover[i] == a.cover[i], "map " + m + " turn " + turn + " cover of cell " + i);
                    }
                }
                True(yes > maps && no > maps, "the maps hold both answers: " + yes + " yes, " + no + " no");
            });
            t("four quarter turns give the hull back, and a turn keeps every cell", () =>
            {
                HullShape a = Hull("####", "#...", "##.."), b = a.Turned();
                True(b.cells == a.cells && b.maxX - b.minX == a.maxZ - a.minZ, "one turn");
                HullShape c = b.Turned().Turned().Turned();
                True(string.Join(",", c.x0) == string.Join(",", a.x0) && string.Join(",", c.x1) == string.Join(",", a.x1) && string.Join(",", c.z) == string.Join(",", a.z), "four turns");
            });
            t("open ground too small for the ship is not covered", () =>
            {
                var codes = new byte[20 * 20];
                for (int z = 0; z < 20; z++) codes[z * 20 + 8] = (byte)FieldCode.Lava;      // 8 columns on the left, 11 on the right
                FieldAnswer a = RM_FieldKernel.Solve(codes, 20, 20, Hull("##########"), 0);
                True(a.places == 2 * 19, "places " + a.places);       // the root stands one row over the hull, and must stand on the map
                for (int z = 0; z < 19; z++) True(!a.cover[z * 20 + 3] && a.cover[z * 20 + 12], "row " + z);
            });
            t("the court inside the ring may hold what refuses", () =>
            {
                var codes = new byte[7 * 7]; codes[3 * 7 + 3] = (byte)FieldCode.GreatHeart;
                FieldAnswer a = RM_FieldKernel.Solve(codes, 7, 7, Hull("#######", "#.....#", "#.....#", "#.....#", "#.....#", "#.....#", "#######"), 0);
                True(a.places == 1 && !a.cover[3 * 7 + 3] && a.cover[0], "places " + a.places);
            });
            t("the edge of the map ends the ground and is not counted as a refused place", () =>
            {
                var codes = new byte[10 * 10];
                for (int i = 0; i < 100; i++) if (i % 10 == 0 || i % 10 == 9 || i / 10 == 0 || i / 10 == 9) codes[i] = (byte)FieldCode.Edge;
                codes[5 * 10 + 5] = (byte)FieldCode.Trunk;
                FieldAnswer a = RM_FieldKernel.Solve(codes, 10, 10, Hull("##", "##"), 0);
                True(a.asked == 49 && a.places == 45, "asked " + a.asked + ", places " + a.places);
            });
            t("ground that another step took does not move a ship off a spot that is still good", () =>
            {
                int w = 30, h = 20; var codes = new byte[w * h]; var built = new bool[w * h];
                HullShape hull = Hull("####", "#..#", "####");
                int x = 8, z = 8;
                var kept = (byte[])codes.Clone();                       // the island's ship ground, closed to the search for other ground
                for (int cz = 4; cz < 14; cz++) for (int cx = 4; cx < 14; cx++) kept[cz * w + cx] = (byte)FieldCode.Zone;
                FieldAnswer other = RM_FieldKernel.Solve(kept, w, h, hull, 0);
                True(other.places > 0 && !other.anchors[z * w + x], "the scene: there is ground outside, and the spot is on the taken ground");
                True(RM_FieldKernel.Stands(codes, built, w, h, hull, x, z, 0), "the spot is still good and the ship was moved off it");
                built[(z - 1) * w + x - 1] = true;
                True(!RM_FieldKernel.Stands(codes, built, w, h, hull, x, z, 0), "a building under the hull");
            });
            t("a spot stands exactly where the whole-map answer accepts it and nothing is built under the hull", () =>
            {
                var rnd = new Random(seed + 13); int yes = 0, no = 0;
                for (int m = 0; m < maps; m++)
                {
                    int w = rnd.Next(7, 18), h = rnd.Next(7, 18), allowed = rnd.Next(0, 4);
                    var codes = new byte[w * h]; var built = new bool[w * h];
                    double empty = rnd.Next(5) == 0 ? 0.9 : 0;
                    for (int i = 0; i < codes.Length; i++)
                    {
                        codes[i] = (byte)(rnd.Next(30) == 0 ? rnd.Next(3, 14) : rnd.Next(8) == 0 ? (int)FieldCode.DeepWater : rnd.NextDouble() < empty ? (int)FieldCode.Space : 0);
                        built[i] = rnd.Next(40) == 0;
                    }
                    HullShape hull = Hull("####", "#..#", "#.##");
                    FieldAnswer a = RM_FieldKernel.Solve(codes, w, h, hull, allowed);
                    for (int z = -2; z < h + 2; z++) for (int x = -2; x < w + 2; x++)
                    {
                        bool want = x >= 0 && z >= 0 && x < w && z < h && a.anchors[z * w + x];
                        if (want) foreach (KeyValuePair<int, int> c in hull.Cells()) want &= !built[(z + c.Value) * w + x + c.Key];
                        True(RM_FieldKernel.Stands(codes, built, w, h, hull, x, z, allowed) == want, "map " + m + " root " + x + "," + z + ": want " + want);
                        if (want) yes++; else no++;
                    }
                }
                True(yes > maps && no > maps, "the maps hold both answers: " + yes + " yes, " + no + " no");
            });
            t("with no place at all, the ship is given the root that costs the least, and never the map's edge", () =>
            {
                var rnd = new Random(seed + 3); int nowhere = 0;
                for (int m = 0; m < maps; m++)
                {
                    int w = rnd.Next(7, 16), h = rnd.Next(7, 16); var codes = new byte[w * h];
                    for (int i = 0; i < codes.Length; i++) codes[i] = (byte)(rnd.Next(40) == 0 ? FieldCode.Edge : rnd.Next(2) == 0 ? FieldCode.MountainRock : rnd.Next(9) == 0 ? FieldCode.Trunk : FieldCode.Free);
                    HullShape hull = Hull("######", "#....#", "#.####", "######");
                    Func<byte, int> cost = c => c == (byte)FieldCode.Edge ? -1 : c == (byte)FieldCode.Trunk ? 3 : c == (byte)FieldCode.MountainRock ? 1 : 0;
                    long want = long.MaxValue;
                    for (int az = 0; az < h; az++) for (int ax = 0; ax < w; ax++)
                    {
                        long n = 0;
                        foreach (KeyValuePair<int, int> c in hull.Cells())
                        {
                            int x = ax + c.Key, z = az + c.Value;
                            if (x < 0 || z < 0 || x >= w || z >= h || cost(codes[z * w + x]) < 0) { n = long.MaxValue; break; }
                            n += cost(codes[z * w + x]);
                        }
                        want = Math.Min(want, n);
                    }
                    int at = RM_FieldKernel.Cheapest(codes, w, h, hull, cost, w / 2, h / 2, out long least);
                    True(want == least && (at < 0) == (want == long.MaxValue), "map " + m + ": " + least + ", want " + want);
                    if (at < 0) { nowhere++; continue; }
                    long there = 0;                             // the root itself: on the map, never on the edge, and at that price
                    foreach (KeyValuePair<int, int> c in hull.Cells())
                    {
                        int x = at % w + c.Key, z = at / w + c.Value;
                        True(x >= 0 && z >= 0 && x < w && z < h && cost(codes[z * w + x]) >= 0, "map " + m + ": the hull at root " + at % w + "," + at / w + " leaves the map or takes its edge");
                        there += cost(codes[z * w + x]);
                    }
                    True(there == least, "map " + m + ": root " + at % w + "," + at / w + " costs " + there + ", the price told is " + least);
                }
                True(nowhere < maps, "every map was impossible");
            });
            t("the hollow holds the hull with its margin, keeps inside its limit and has no straight edge", () =>
            {
                int w = 140, h = 130; var hull = new bool[w * h];
                for (int z = 30; z < 100; z++) for (int x = 30; x < 110; x++) hull[z * w + x] = x < 45 || x >= 95 || z < 45 || z >= 85;
                bool[] open = RM_FieldKernel.Hollow(hull, w, h, 2, 9, seed);
                int straight = 0, longest = 0, last = -1;
                for (int z = 0; z < h; z++) for (int x = 0; x < w; x++)
                {
                    int d = Math.Max(Math.Max(30 - x, x - 109), Math.Max(30 - z, z - 99));
                    if (d <= 0 ? hull[z * w + x] && !open[z * w + x] : d <= 2 ? !open[z * w + x] : d > 9 && open[z * w + x]) throw new Exception("cell " + x + "," + z + " at " + d);
                }
                for (int x = 30; x < 110; x++)
                {
                    int top = 0; while (open[(100 + top) * w + x]) top++;
                    straight = top == last ? straight + 1 : 1; last = top; longest = Math.Max(longest, straight);
                }
                True(longest < 20, "an edge of " + longest + " cells in one line");
            });
            t("only a body of water larger than the overhang is marked", () =>
            {
                var of = new bool[10 * 4];
                for (int i = 0; i < 4; i++) of[i] = true;
                for (int i = 20; i < 25; i++) of[i] = true;
                bool[] big = RM_FieldKernel.BodiesOver(of, 10, 4, 4);
                True(!big[0] && big[20] && big[24] && !big[30], "bodies");
            });
            t("the rock rule asked of the whole map and of one cell is one rule", () =>
            {
                var rnd = new Random(seed + 7); int crushed = 0, stands = 0;
                for (int m = 0; m < maps; m++)
                {
                    int w = rnd.Next(4, 24), h = rnd.Next(4, 24), boulder = rnd.Next(0, 12), spur = rnd.Next(0, 5);
                    var g = new Rocks { w = w, h = h, rock = new bool[w * h], roof = new bool[w * h] };
                    double dense = 0.2 + 0.75 * rnd.NextDouble();
                    for (int i = 0; i < w * h; i++) { g.rock[i] = rnd.NextDouble() < dense; g.roof[i] = rnd.Next(60) == 0; }
                    bool[] all = RM_RockKernel.Crushable(g.rock, g.roof, w, h, boulder, spur);
                    for (int i = 0; i < w * h; i++)
                    {
                        if (!g.rock[i]) { True(!all[i], "no rock, nothing to crush"); continue; }
                        True(all[i] == RM_RockKernel.CrushableAt(g, i % w, i / w, boulder, spur), "map " + m + " cell " + i + " boulder " + boulder + " spur " + spur);
                        if (all[i]) crushed++; else stands++;
                    }
                }
                True(crushed > maps && stands > maps, crushed + " crushed, " + stands + " stand");
            });
            t("a thin spur is crushed, the wide mountain behind it is not", () =>
            {
                int w = 30, h = 12; var rock = new bool[w * h];
                for (int z = 0; z < h; z++) for (int x = 0; x < 12; x++) rock[z * w + x] = true;
                for (int z = 5; z < 7; z++) for (int x = 12; x < 28; x++) rock[z * w + x] = true;
                bool[] c = RM_RockKernel.Crushable(rock, new bool[w * h], w, h, 9, 4);
                True(c[5 * w + 20] && !c[5 * w + 5] && !RM_RockKernel.Crushable(rock, new bool[w * h], w, h, 9, 0)[5 * w + 20], "spur");
            });
            t("the drawn area is exactly the covered cells, and its outline closes round it", () =>
            {
                var rnd = new Random(seed + 11);
                for (int m = 0; m < maps; m++)
                {
                    int w = rnd.Next(3, 30), h = rnd.Next(3, 30); var on = new bool[w * h]; double dense = rnd.NextDouble();
                    for (int i = 0; i < on.Length; i++) on[i] = rnd.NextDouble() < dense;
                    AreaRects a = AreaRects.Of(on, w, h);
                    var painted = new int[w * h];
                    for (int i = 0; i < a.fill.Count; i += 4) for (int z = (int)a.fill[i + 1]; z < (int)a.fill[i + 3]; z++) for (int x = (int)a.fill[i]; x < (int)a.fill[i + 2]; x++) painted[z * w + x]++;
                    int border = 0, drawn = 0;
                    for (int i = 0; i < on.Length; i++)
                    {
                        True(painted[i] == (on[i] ? 1 : 0), "map " + m + " cell " + i + " painted " + painted[i]);
                        if (!on[i]) continue;
                        int x = i % w, z = i / w;
                        border += (x == 0 || !on[i - 1] ? 1 : 0) + (x == w - 1 || !on[i + 1] ? 1 : 0) + (z == 0 || !on[i - w] ? 1 : 0) + (z == h - 1 || !on[i + w] ? 1 : 0);
                    }
                    for (int i = 0; i < a.edges.Count; i += 4) drawn += a.edges[i + 2] - a.edges[i] + a.edges[i + 3] - a.edges[i + 1];
                    True(border == drawn, "outline " + drawn + ", border " + border);
                }
            });
            t("a hole of a few cells has no outline of its own and stays out of the fill; a larger hole has its outline", () =>
            {
                const int w = 24, h = 12;
                foreach (int wide in new[] { 3, 5 })                    // 9 cells and 15
                {
                    var on = new bool[w * h]; int cells = 0;
                    for (int z = 1; z < h - 1; z++) for (int x = 1; x < w - 1; x++)
                        if (!(x >= 8 && x < 8 + wide && z >= 4 && z < 7)) { on[z * w + x] = true; cells++; }
                    AreaRects a = AreaRects.Of(on, w, h, 12);
                    float fill = 0f; bool inside = false;
                    for (int i = 0; i < a.fill.Count; i += 4) fill += (a.fill[i + 2] - a.fill[i]) * (a.fill[i + 3] - a.fill[i + 1]);
                    for (int i = 0; i < a.edges.Count; i += 4) inside |= a.edges[i] >= 8 && a.edges[i + 2] <= 8 + wide && a.edges[i + 1] >= 4 && a.edges[i + 3] <= 7;
                    True(fill == cells, "hole " + wide + " wide: the fill has " + fill + " cells, the ground " + cells);
                    True(inside == (wide == 5), "hole " + wide + " wide: outline inside is " + inside);
                }
            });
            t("the red bars cover each red cell by the same pattern, and nothing else", () =>
            {
                var rnd = new Random(31);
                for (int m = 0; m < 200; m++)
                {
                    int w = rnd.Next(1, 24), h = rnd.Next(1, 24); var on = new bool[w * h]; double dense = rnd.NextDouble();
                    for (int i = 0; i < on.Length; i++) on[i] = rnd.NextDouble() < dense;
                    List<float> q = AreaRects.Bars(on, w, h, 4, 2);
                    for (int z = 0; z < h; z++) for (int x = 0; x < w; x++) for (int s = 0; s < 2; s++)
                    {
                        float px = x + (s == 0 ? 0.3f : 0.8f), pz = z + (s == 0 ? 0.25f : 0.7f);      // the near half and the far half of the cell
                        int hits = 0;
                        for (int i = 0; i < q.Count; i += 8)
                        {
                            bool inside = true;
                            for (int a = 0; a < 4; a++)
                            {
                                float ax = q[i + a * 2], az = q[i + a * 2 + 1], bx = q[i + (a + 1) % 4 * 2], bz = q[i + (a + 1) % 4 * 2 + 1];
                                inside &= (bx - ax) * (pz - az) - (bz - az) * (px - ax) <= 0f;           // clockwise, as the camera sees the front of a face
                            }
                            if (inside) hits++;
                        }
                        int want = on[z * w + x] && (x + z + s) % 4 < 2 ? 1 : 0;
                        True(hits == want, "map " + m + " cell " + x + "," + z + " half " + s + ": " + hits + " bars, want " + want);
                    }
                }
            });
            t("green draws no line where red stands on the other side, and keeps the rest of its line", () =>
            {
                const int w = 12, h = 8;
                bool[] green = new bool[w * h], red = new bool[w * h];
                for (int z = 1; z < 7; z++) for (int x = 1; x < 11; x++) { green[z * w + x] = x < 6; red[z * w + x] = x >= 6 && z < 5; }
                int length = 0;
                AreaRects a = AreaRects.Of(green, w, h, 0, red);
                for (int i = 0; i < a.edges.Count; i += 4) length += a.edges[i + 2] - a.edges[i] + a.edges[i + 3] - a.edges[i + 1];
                True(length == 5 + 5 + 6 + 2, "the line is " + length + " long, 18 wanted (22 round the area, 4 of them along red)");
                // Red moved one cell away, over a strip that is neither: the widened red takes the line beside it away too.
                for (int z = 1; z < 5; z++) red[z * w + 6] = false;
                a = AreaRects.Of(green, w, h, 0, AreaRects.Wider(red, w, h));
                length = 0;
                for (int i = 0; i < a.edges.Count; i += 4) length += a.edges[i + 2] - a.edges[i] + a.edges[i + 3] - a.edges[i + 1];
                True(length == 5 + 5 + 6 + 1, "one cell beside red the line is " + length + " long, 17 wanted");
            });
            t("a map of 325 by 325 is answered for the size of the Utinni in half a second", () =>
            {
                var rnd = new Random(5);
                var codes = new byte[325 * 325];
                for (int i = 0; i < codes.Length; i++) if (rnd.Next(60000) == 0) codes[i] = (byte)FieldCode.Trunk;
                var l = new List<KeyValuePair<int, int>>();
                for (int x = 0; x < 92; x++) for (int z = 0; z < 86; z++) if (x < 12 || x >= 80 || z < 12 || z >= 74) l.Add(new KeyValuePair<int, int>(x, z));
                HullShape hull = HullShape.From(l);
                var clock = System.Diagnostics.Stopwatch.StartNew();
                FieldAnswer a = RM_FieldKernel.Solve(codes, 325, 325, hull, 300);
                Console.WriteLine("  325 x 325, " + hull.cells + " cells in " + hull.z.Length + " rows: " + a.places + " places in " + clock.ElapsedMilliseconds + " ms");
                True(clock.ElapsedMilliseconds < 500, clock.ElapsedMilliseconds + " ms");
            });
            cases = n;
            return fails;
        }
    }
}
