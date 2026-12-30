// Selftest of the landform geometry (VEE_LANDFORMS_BUILD_CRATERS_AND_COMPANY), compiled straight from production
// RM_LandformGeometry.cs. Covers every pure decision the landform workers make: wobbly crater radius, crater zones and rim
// breaches, meandering lines and the distance/arc maths, the band-with-a-gap a ridge or canyon is drawn from, disc
// placement for cenotes/sinkholes/spires, and the tide. Two raster checks prove what a player would feel: a ridge with a
// gap leaves the map walkable end to end and one without does not; a crater with breaches can be walked into and one
// without cannot; a lone mountain (LANDFORMS_PROBE_REPLACE_OR_KEEP_EXPERIMENT) keeps every map edge open and most of the map
// walkable plain, swept over sizes, radii, offsets and seeds. Each of those carries a planted negative, so the instrument is shown able to see a failure.
// NOT covered: anything needing a Map (the workers turning these answers into elevation and terrain) - that is L3, live.

using System;
using System.Collections.Generic;

namespace RimMandrake.TileFeatures.SelfTest
{
    internal static class Program
    {
        private static int pass, fail;

        private static void Check(string name, bool ok)
        {
            Console.WriteLine((ok ? "PASS  " : "FAIL  ") + name);
            if (ok) pass++; else fail++;
        }

        private static bool Near(float a, float b, float eps = 1e-3f) { return Math.Abs(a - b) <= eps; }

        // 4-connected flood fill over cells where open[x,z]; true if (bx,bz) is reached from (ax,az)
        private static bool Connected(bool[,] open, int ax, int az, int bx, int bz)
        {
            int w = open.GetLength(0), h = open.GetLength(1);
            if (!open[ax, az] || !open[bx, bz]) return false;
            bool[,] seen = new bool[w, h];
            Queue<int> q = new Queue<int>();
            q.Enqueue(ax * h + az); seen[ax, az] = true;
            int[] dx = { 1, -1, 0, 0 }, dz = { 0, 0, 1, -1 };
            while (q.Count > 0)
            {
                int v = q.Dequeue(), x = v / h, z = v % h;
                if (x == bx && z == bz) return true;
                for (int k = 0; k < 4; k++)
                {
                    int nx = x + dx[k], nz = z + dz[k];
                    if (nx < 0 || nz < 0 || nx >= w || nz >= h || seen[nx, nz] || !open[nx, nz]) continue;
                    seen[nx, nz] = true; q.Enqueue(nx * h + nz);
                }
            }
            return false;
        }

        // Rasterise a lone mountain as RM_TileMutatorWorker_LoneMountain does (same centre offset, wobble, fit and margin),
        // with a smooth stand-in for Perlin noise; rock[x,z] where elevation > RockElevation. fit=false skips the fit (the
        // planted negative).
        private static bool[,] LoneRaster(int w, int h, float radiusFrac, int offX, int offZ, int seed, bool fit, int margin,
            out int cx, out int cz)
        {
            Random rng = new Random(seed);
            int size = Math.Min(w, h);
            cx = w / 2 + offX; cz = h / 2 + offZ;
            float[] amps = new float[3], ph = new float[3];
            for (int k = 0; k < 3; k++) { amps[k] = 0.04f; ph[k] = (float)(rng.NextDouble() * RM_LandformGeometry.TwoPi); }
            float baseR = size * radiusFrac;
            int room = Math.Min(Math.Min(cx, w - 1 - cx), Math.Min(cz, h - 1 - cz)) - margin;
            if (fit) baseR = RM_LandformGeometry.LoneMountainFit(baseR, amps, room);
            double a = rng.NextDouble() * 6, b = rng.NextDouble() * 6;
            bool[,] rock = new bool[w, h];
            for (int x = 0; x < w; x++)
                for (int z = 0; z < h; z++)
                {
                    float dx = x - cx, dz = z - cz;
                    float r = RM_LandformGeometry.WobbledRadius(baseR, (float)Math.Atan2(dz, dx), amps, ph);
                    float n = (float)(Math.Sin(x * 0.13 + a) * Math.Cos(z * 0.11 + b));
                    rock[x, z] = RM_LandformGeometry.LoneMountainElevation((float)Math.Sqrt(dx * dx + dz * dz), r, n)
                                 > RM_LandformGeometry.RockElevation;
                }
            return rock;
        }

        /// <summary>The island as the worker lays it, with sine noise of the game's strength in place of its Perlin noise.</summary>
        private static float[,] IslandRaster(int size, int side, int seed, out RM_IslandPlan plan)
        {
            Random rng = new Random(seed);
            double[] ph = new double[8];
            for (int i = 0; i < 8; i++) ph[i] = rng.NextDouble() * Math.PI * 2;
            plan = RM_LandformGeometry.PlanIsland(size, size, side);
            float[,] v = new float[size, size];
            for (int x = 0; x < size; x++)
                for (int z = 0; z < size; z++)
                {
                    double mx = x + 35 * Math.Sin(x * 0.09 + ph[0]) * Math.Sin(z * 0.09 + ph[1]) + 30 * Math.Sin(z * 0.04 + ph[2]);
                    double mz = z + 35 * Math.Sin(x * 0.09 + ph[3]) * Math.Sin(z * 0.09 + ph[4]) + 30 * Math.Sin(x * 0.04 + ph[5]);
                    double d = Math.Sqrt((mx - size / 2.0) * (mx - size / 2.0) + (mz - size / 2.0) * (mz - size / 2.0));
                    v[x, z] = RM_LandformGeometry.IslandValue(x, z, plan, (float)d, (float)(0.5 + Math.Sin(x * 0.2 + ph[6]) * Math.Sin(z * 0.2 + ph[7])));
                }
            return v;
        }

        private static void LoneIsland()
        {
            bool deepEdge = true, land = true, inside = true, apart = true, garrison = true, anchorWet = true, shallows = true;
            int maps = 0; double least = 1, most = 0;
            foreach (int size in new[] { 230, 250, 275, 325, 400 })
                for (int side = 0; side < 4; side++)
                    for (int seed = 0; seed < 12; seed++)
                    {
                        float[,] v = IslandRaster(size, side, seed, out RM_IslandPlan p);
                        maps++;
                        int dry = 0, shallow = 0;
                        for (int x = 0; x < size; x++)
                            for (int z = 0; z < size; z++)
                            {
                                int edge = Math.Min(Math.Min(x, size - 1 - x), Math.Min(z, size - 1 - z));
                                if (edge <= RM_LandformGeometry.IslandEdge && v[x, z] >= RM_LandformGeometry.IslandDeep) deepEdge = false;
                                if ((p.landing.Contains(x, z) || p.place.Contains(x, z)) && v[x, z] < RM_LandformGeometry.IslandBeach) land = false;
                                if (v[x, z] >= RM_LandformGeometry.IslandShallow) dry++;
                                else if (v[x, z] >= RM_LandformGeometry.IslandDeep) shallow++;
                            }
                        if (shallow < size) shallows = false;
                        least = Math.Min(least, (double)dry / (size * size)); most = Math.Max(most, (double)dry / (size * size));
                        foreach (RM_Box b in new[] { p.landing, p.place })
                            if (b.x < 10 || b.z < 10 || b.x + b.w > size - 10 || b.z + b.h > size - 10) inside = false;
                        if (p.landing.w != 98 || p.landing.h != 98) land = false;
                        if (Math.Min(p.place.w, p.place.h) < (size >= 250 ? 60 : 50)) garrison = false;
                        for (int x = p.place.x; x < p.place.x + p.place.w; x++)
                            for (int z = p.place.z; z < p.place.z + p.place.h; z++)
                                if (p.landing.Contains(x, z)) apart = false;
                        if (v[p.anchorX, p.anchorZ] >= RM_LandformGeometry.IslandShallow) anchorWet = false;
                    }
            Check("lone island: deep water along every edge of " + maps + " maps, whatever the noise", deepEdge);
            Check("lone island: all of the ship's ground and of the place's ground is land above the beach", land);
            Check("lone island: both grounds keep 10 cells from the edge, the border the game asks of a structure", inside);
            Check("lone island: the marked place never lies on the ship's ground", apart);
            Check("lone island: an old garrison of 60 by 60 cells fits beside the ship from 250 cells up", garrison);
            Check("lone island: the harbor's anchor lies in the water", anchorWet);
            Check("lone island: shallows between the beach and the deep", shallows);
            Check("lone island: land is a quarter to two thirds of the map (read " + least.ToString("0.00") + " to " + most.ToString("0.00") + ")", least > 0.25 && most < 0.67);
            RM_IslandPlan small = RM_LandformGeometry.PlanIsland(120, 120, 0);
            Check("lone island: a map too small for the ship still has a plan inside it", small.landing.w > 0 && small.place.h > 0 && small.place.z + small.place.h <= 120);
            RM_IslandPlan a = RM_LandformGeometry.PlanIsland(250, 250, 1), n = RM_LandformGeometry.PlanIsland(250, 250, -3);
            Check("lone island: a negative side number is a side too", a.place.x == n.place.x && a.place.z == n.place.z);

            // --- the harbor: from the middle of the place outward, water within 14 cells and then all the way, over 31 cells of it from 250 up
            // (the longest dock is 27 and looks 3 ahead); the place itself stays land; the sides of the island keep their shore
            bool wet = true, dockRoom = true, placeDry = true, sides = true;
            foreach (int size in new[] { 250, 275, 325 })
                for (int side = 0; side < 4; side++)
                    foreach (float w in new[] { 0f, 1f })
                    {
                        RM_IslandPlan h = RM_LandformGeometry.PlanIsland(size, size, side);
                        int sx = Math.Sign(h.anchorX - h.place.CenterX), sz = Math.Sign(h.anchorZ - h.place.CenterZ);
                        if (h.place.w > h.place.h) { sx = 0; } else { sz = 0; }
                        int x = h.place.CenterX, z = h.place.CenterZ, sea = 0, dry = 0;
                        while (x >= 0 && z >= 0 && x < size && z < size)
                        {
                            float c = RM_LandformGeometry.IslandHarborCap(x, z, h, w);
                            if (h.place.Contains(x, z)) { if (c < 1f) placeDry = false; }
                            else if (c < RM_LandformGeometry.IslandShallow) sea++;
                            else if (sea > 0) wet = false;
                            else dry++;
                            x += sx; z += sz;
                        }
                        if (dry > 14 || sea < 34) dockRoom = false;
                        int ex = sx > 0 ? h.place.x + h.place.w + 12 : sx < 0 ? h.place.x - 13 : h.place.x, ez = sz > 0 ? h.place.z + h.place.h + 12 : sz < 0 ? h.place.z - 13 : h.place.z;
                        if (RM_LandformGeometry.IslandHarborCap(ex, ez, h, w) <= 0.6f) sides = false;
                    }
            Check("lone island: the harbor's water lies before the place and never stops", wet);
            Check("lone island: 34 cells of water before the harbor, room for the longest dock", dockRoom);
            Check("lone island: the harbor's water never takes the place itself", placeDry);
            Check("lone island: the harbor's water is a front, not the whole side", sides);

            // --- rock: none on the ship's ground, none on the place's ground when it is cleared, hills everywhere else
            RM_IslandPlan q = RM_LandformGeometry.PlanIsland(250, 250, 0);
            bool bare = true, kept = true, back = true;
            for (int x = 0; x < 250; x++)
                for (int z = 0; z < 250; z++)
                    foreach (float w in new[] { 0f, 1f })
                    {
                        float open = RM_LandformGeometry.IslandHeightCap(x, z, q, true, w), shut = RM_LandformGeometry.IslandHeightCap(x, z, q, false, w);
                        if (q.landing.Contains(x, z) && (open >= 0.7f || shut >= 0.7f)) bare = false;
                        if (q.place.Contains(x, z) && open >= 0.7f) bare = false;
                        if (q.landing.Distance(x, z) > 18f && shut < 1f) kept = false;
                        if (Math.Min(q.landing.Distance(x, z), q.place.Distance(x, z)) > 18f && open < 1f) back = false;
                    }
            Check("lone island: no rock on the ship's ground, nor on the place's ground when a structure needs it", bare);
            Check("lone island: the hills stand on the place's ground when nothing needs it clear (a rich lode)", kept);
            Check("lone island: the hills come back within 18 cells", back);
            bool pool = true;
            for (int x = 0; x < 250; x++)
                for (int z = 0; z < 250; z++)
                {
                    float c = RM_LandformGeometry.IslandPoolCap(x, z, q);
                    if (q.landing.Contains(x, z) && c > 0.45f) pool = false;
                    if (q.landing.Distance(x, z) >= 12f && c < 1f) pool = false;
                }
            Check("lone island: the pool of an oasis never reaches the ship's ground, and is free from 12 cells off it", pool);
        }

        private static void LoneMountain()
        {
            // --- the profile: rock inside t = 0.75 and none beyond t = 1.25 for any noise; bounded; flat plain far out
            bool core = true, plain = true, bounded = true;
            for (float t = 0f; t <= 3f; t += 0.01f)
                for (float n = -1.5f; n <= 1.5f; n += 0.05f)
                {
                    float e = RM_LandformGeometry.LoneMountainElevation(t * 50f, 50f, n);
                    if (e < 0f || e > 1f) bounded = false;
                    if (t < 0.749f && e <= RM_LandformGeometry.RockElevation) core = false;
                    if (t > 1.251f && e > RM_LandformGeometry.RockElevation) plain = false;
                }
            Check("lone mountain: rock everywhere inside 0.75 radius, whatever the noise", core);
            Check("lone mountain: never rock beyond 1.25 radius, whatever the noise", plain);
            Check("lone mountain: elevation stays in [0, 1] (noise clamped)", bounded);
            Check("lone mountain: the far plain is at elevation 0 (no other high ground)",
                Near(RM_LandformGeometry.LoneMountainElevation(150f, 50f, 1f), 0f));
            Check("lone mountain: radius 0 makes no mountain", Near(RM_LandformGeometry.LoneMountainElevation(0f, 0f, 1f), 0f));
            float[] am = { 0.04f, 0.04f, 0.04f };
            Check("lone mountain: reach = baseR * (1 + sum|amp|) * 1.25", Near(RM_LandformGeometry.LoneMountainReach(40f, am), 40f * 1.12f * 1.25f));
            Check("lone mountain: fit leaves a mountain that already fits unchanged", Near(RM_LandformGeometry.LoneMountainFit(40f, am, 60), 40f));
            Check("lone mountain: fit shrinks a mountain to its room", Near(RM_LandformGeometry.LoneMountainReach(RM_LandformGeometry.LoneMountainFit(40f, am, 30), am), 30f));

            // --- raster sweep over map sizes, radius range, the worker's extreme centre offsets and 20 seeds: the centre is
            // rock, no rock within the margin of any edge, the mountain is a real mass, and most of the map is open plain
            // reachable from the edge (landing room, and raiders can walk in)
            const int margin = 6;
            bool centreRock = true, edgesOpen = true, mass = true, roomy = true;
            int maps = 0; double minRock = 1, maxRock = 0;
            foreach (int size in new[] { 200, 250, 325 })
                foreach (float rf in new[] { 0.18f, 0.22f, 0.26f })
                    foreach (int o in new[] { -size / 10, 0, size / 10 })
                        for (int seed = 0; seed < 20; seed++)
                        {
                            bool[,] rock = LoneRaster(size, size, rf, o, -o, seed, true, margin, out int cx, out int cz);
                            maps++;
                            if (!rock[cx, cz]) centreRock = false;
                            int nRock = 0;
                            bool[,] open = new bool[size, size];
                            for (int x = 0; x < size; x++)
                                for (int z = 0; z < size; z++)
                                {
                                    open[x, z] = !rock[x, z];
                                    if (rock[x, z]) nRock++;
                                    bool nearEdge = x < margin || z < margin || x >= size - margin || z >= size - margin;
                                    if (nearEdge && rock[x, z]) edgesOpen = false;
                                }
                            double frac = (double)nRock / (size * size);
                            minRock = Math.Min(minRock, frac); maxRock = Math.Max(maxRock, frac);
                            if (frac < 0.03) mass = false;
                            int reach = 0;
                            bool[,] seen = new bool[size, size];
                            Queue<int> q = new Queue<int>();
                            q.Enqueue(0); seen[0, 0] = true;
                            int[] ddx = { 1, -1, 0, 0 }, ddz = { 0, 0, 1, -1 };
                            while (q.Count > 0)
                            {
                                int v = q.Dequeue(), x = v / size, z = v % size; reach++;
                                for (int k = 0; k < 4; k++)
                                {
                                    int nx = x + ddx[k], nz = z + ddz[k];
                                    if (nx < 0 || nz < 0 || nx >= size || nz >= size || seen[nx, nz] || !open[nx, nz]) continue;
                                    seen[nx, nz] = true; q.Enqueue(nx * size + nz);
                                }
                            }
                            if ((double)reach / (size * size) < 0.5) roomy = false;
                        }
            Check("lone mountain sweep (" + maps + " maps): the centre is always rock", centreRock);
            Check("lone mountain sweep: no rock within " + margin + " cells of any edge", edgesOpen);
            Check("lone mountain sweep: the mountain is a real mass (>= 3% of the map; seen "
                  + minRock.ToString("0.000") + ".." + maxRock.ToString("0.000") + ")", mass);
            Check("lone mountain sweep: at least half the map is open plain reachable from the corner", roomy);

            // --- planted negative: the same oversized mountain without the fit reaches an edge, and the check sees it
            bool[,] bad = LoneRaster(200, 200, 0.45f, 20, 20, 1, false, margin, out _, out _);
            bool badEdge = false;
            for (int i = 0; i < 200; i++)
                for (int j = 200 - margin; j < 200; j++)
                    if (bad[j, i] || bad[i, j]) badEdge = true;
            Check("lone mountain planted negative: an unfitted oversized mountain reaches the edge margin (instrument sees it)", badEdge);
            bool[,] good = LoneRaster(200, 200, 0.45f, 20, 20, 1, true, margin, out _, out _);
            bool goodEdge = false;
            for (int i = 0; i < 200; i++)
                for (int j = 200 - margin; j < 200; j++)
                    if (good[j, i] || good[i, j]) goodEdge = true;
            Check("lone mountain: the same oversized mountain, fitted, keeps the edge margin clear", !goodEdge);
        }

        private static int Main()
        {
            // --- wobbled radius
            float[] amps = { 0.05f, 0.04f, 0.03f }, ph = { 0.3f, 1.1f, 2.0f };
            bool inBounds = true;
            for (int i = 0; i < 3600; i++)
            {
                float r = RM_LandformGeometry.WobbledRadius(40f, i * RM_LandformGeometry.TwoPi / 3600f, amps, ph);
                if (r < 40f * (1f - 0.12f) - 1e-3f || r > 40f * (1f + 0.12f) + 1e-3f) inBounds = false;
            }
            Check("wobbled radius stays within baseR*(1 +/- sum|amp|) over a full turn", inBounds);
            Check("wobbled radius with no harmonics is the base radius", Near(RM_LandformGeometry.WobbledRadius(40f, 1.3f, null, null), 40f));

            // --- angle gap
            Check("angle gap wraps: 0 vs 2pi-0.1 is 0.1", Near(RM_LandformGeometry.AngleGap(0f, RM_LandformGeometry.TwoPi - 0.1f), 0.1f));
            Check("angle gap: pi vs -pi is 0", Near(RM_LandformGeometry.AngleGap((float)Math.PI, -(float)Math.PI), 0f));

            // --- crater zones
            Check("crater: beyond radius is Outside", RM_LandformGeometry.CraterZone(41f, 40f, 0.2f, 0f, 0f) == RM_CraterZone.Outside);
            Check("crater: zero radius is Outside", RM_LandformGeometry.CraterZone(0f, 0f, 0.2f, 0f, 0f) == RM_CraterZone.Outside);
            Check("crater: outer band is Rim", RM_LandformGeometry.CraterZone(38f, 40f, 0.2f, 0f, 0f) == RM_CraterZone.Rim);
            Check("crater: rim inside a breach is Basin",
                RM_LandformGeometry.CraterZone(38f, 40f, 0.2f, 0f, 0f, 1.0f, new[] { 1.05f }, 0.1f) == RM_CraterZone.Basin);
            Check("crater: rim outside the breach stays Rim",
                RM_LandformGeometry.CraterZone(38f, 40f, 0.2f, 0f, 0f, 2.0f, new[] { 1.05f }, 0.1f) == RM_CraterZone.Rim);
            Check("crater: centre with a dome is Dome", RM_LandformGeometry.CraterZone(4f, 40f, 0.2f, 0f, 0.25f) == RM_CraterZone.Dome);
            Check("crater: centre with a pool is Pool", RM_LandformGeometry.CraterZone(12f, 40f, 0.2f, 0.55f, 0f) == RM_CraterZone.Pool);
            Check("crater: between pool and rim is Basin", RM_LandformGeometry.CraterZone(28f, 40f, 0.2f, 0.55f, 0f) == RM_CraterZone.Basin);
            bool order = true; RM_CraterZone prev = RM_CraterZone.Dome;
            int Rank(RM_CraterZone z) { return z == RM_CraterZone.Dome ? 0 : z == RM_CraterZone.Pool ? 1 : z == RM_CraterZone.Basin ? 2 : z == RM_CraterZone.Rim ? 3 : 4; }
            for (float d = 0f; d <= 45f; d += 0.25f)
            {
                RM_CraterZone z = RM_LandformGeometry.CraterZone(d, 40f, 0.2f, 0.5f, 0.2f);
                if (Rank(z) < Rank(prev)) order = false;
                prev = z;
            }
            Check("crater: along a ray the zones run dome, pool, basin, rim, outside and never go back", order);

            // --- crater enclosure raster (with planted negative)
            bool CraterWalkable(int breaches)
            {
                int n = 121, c = 60;
                bool[,] open = new bool[n, n];
                float[] br = new float[breaches];
                for (int i = 0; i < breaches; i++) br[i] = i * RM_LandformGeometry.TwoPi / Math.Max(1, breaches) + 0.4f;
                for (int x = 0; x < n; x++)
                    for (int z = 0; z < n; z++)
                    {
                        float dx = x - c, dz = z - c;
                        float ang = (float)Math.Atan2(dz, dx);
                        float r = RM_LandformGeometry.WobbledRadius(40f, ang, amps, ph);
                        RM_CraterZone zone = RM_LandformGeometry.CraterZone((float)Math.Sqrt(dx * dx + dz * dz), r, 0.2f, 0f, 0f, ang, br, 0.12f);
                        open[x, z] = zone != RM_CraterZone.Rim;
                    }
                return Connected(open, 0, 0, c, c);
            }
            Check("crater raster: two breaches let a walker from the map edge reach the basin", CraterWalkable(2));
            Check("crater raster (planted negative): no breach seals the basin off", !CraterWalkable(0));

            // --- meander
            RM_LandformGeometry.Meander(50f, 50f, 0f, 40f, 20, 0f, 2f, 0f, out float[] xs, out float[] zs);
            bool straight = true;
            for (int i = 0; i < zs.Length; i++) if (!Near(zs[i], 50f)) straight = false;
            Check("meander with zero amplitude is a straight line of segments+1 points", xs.Length == 21 && straight);
            Check("meander with zero amplitude is 2*halfLength long", Near(RM_LandformGeometry.PolylineLength(xs, zs), 80f, 0.01f));
            Check("meander midpoint sits on the centre", Near(xs[10], 50f) && Near(zs[10], 50f));
            RM_LandformGeometry.Meander(50f, 50f, 0.7f, 40f, 64, 9f, 1.7f, 0.4f, out xs, out zs);
            bool within = true;
            float nx = -(float)Math.Sin(0.7f), nz = (float)Math.Cos(0.7f);
            for (int i = 0; i < xs.Length; i++)
                if (Math.Abs((xs[i] - 50f) * nx + (zs[i] - 50f) * nz) > 9f + 1e-3f) within = false;
            Check("meander never strays more than its amplitude from its axis", within);

            // --- distances
            float dseg = RM_LandformGeometry.DistToSegment(0f, 1f, -1f, 0f, 1f, 0f, out float tseg);
            Check("distance to segment: (0,1) to (-1,0)-(1,0) is 1 at t=0.5", Near(dseg, 1f) && Near(tseg, 0.5f));
            float dend = RM_LandformGeometry.DistToSegment(3f, 0f, -1f, 0f, 1f, 0f, out float tend);
            Check("distance to segment clamps to the end point", Near(dend, 2f) && Near(tend, 1f));
            float dpl = RM_LandformGeometry.DistToPolyline(10f, 3f, new[] { 0f, 10f, 10f }, new[] { 0f, 0f, 10f }, out float arc);
            Check("distance to polyline picks the nearest leg and the arc length to it", Near(dpl, 0f) && Near(arc, 13f));

            // --- ridge band with a gap, raster (with planted negative)
            bool RidgeWalkable(float gapLen)
            {
                int n = 120;
                RM_LandformGeometry.Meander(60f, 60f, 0f, 90f, 60, 6f, 1.2f, 0.3f, out float[] rx, out float[] rz);
                float len = RM_LandformGeometry.PolylineLength(rx, rz);
                float gs = gapLen > 0f ? len / 2f - gapLen / 2f : -1f;
                bool[,] open = new bool[n, n];
                for (int x = 0; x < n; x++)
                    for (int z = 0; z < n; z++)
                        open[x, z] = !RM_LandformGeometry.OnBand(x, z, rx, rz, 3.5f, gs, gs + gapLen);
                return Connected(open, 60, 0, 60, n - 1);
            }
            Check("ridge raster: an 8-cell gap leaves the two halves of the map connected", RidgeWalkable(8f));
            Check("ridge raster (planted negative): with no gap the ridge cuts the map in two", !RidgeWalkable(0f));

            // --- disc placement
            bool noOverlap = true, inside = true, vetoKept = true, capped = true;
            for (int seed = 0; seed < 200; seed++)
            {
                List<RM_Disc> ds = RM_LandformGeometry.PlaceDiscs(150, 120, 12, 1, 4, 6, 3, new Random(seed), (x, z, r) => x > 20);
                if (ds.Count > 12) capped = false;
                for (int i = 0; i < ds.Count; i++)
                {
                    RM_Disc a = ds[i];
                    if (a.x - a.r < 6 || a.z - a.r < 6 || a.x + a.r > 150 - 1 - 6 || a.z + a.r > 120 - 1 - 6) inside = false;
                    if (a.x <= 20) vetoKept = false;
                    for (int j = i + 1; j < ds.Count; j++)
                    {
                        RM_Disc b = ds[j];
                        int need = a.r + b.r + 3;
                        if ((a.x - b.x) * (a.x - b.x) + (a.z - b.z) * (a.z - b.z) < need * need) noOverlap = false;
                    }
                }
            }
            Check("discs never overlap (spacing kept) over 200 seeds", noOverlap);
            Check("discs stay inside the margin over 200 seeds", inside);
            Check("discs honour the veto (no centre at x <= 20)", vetoKept);
            Check("discs never exceed the requested count", capped);
            List<RM_Disc> d1 = RM_LandformGeometry.PlaceDiscs(150, 120, 12, 1, 4, 6, 3, new Random(7));
            List<RM_Disc> d2 = RM_LandformGeometry.PlaceDiscs(150, 120, 12, 1, 4, 6, 3, new Random(7));
            bool same = d1.Count == d2.Count;
            for (int i = 0; same && i < d1.Count; i++) same = d1[i].x == d2[i].x && d1[i].z == d2[i].z && d1[i].r == d2[i].r;
            Check("disc placement is deterministic for one seed", same && d1.Count > 0);
            Check("a map too small for any disc returns none", RM_LandformGeometry.PlaceDiscs(10, 10, 5, 4, 4, 6, 3, new Random(1)).Count == 0);

            // --- tide
            Check("tide: low at tick 0", Near(RM_LandformGeometry.TideLevel(0, 60000), 0f));
            Check("tide: high at half a period", Near(RM_LandformGeometry.TideLevel(30000, 60000), 1f));
            Check("tide: low again after a full period", Near(RM_LandformGeometry.TideLevel(60000, 60000), 0f));
            Check("tide: the sea itself is never 'flooded'", !RM_LandformGeometry.TideFloods(0, 12, 1f));
            Check("tide: at high tide the reach-th cell floods and the next does not",
                RM_LandformGeometry.TideFloods(12, 12, 1f) && !RM_LandformGeometry.TideFloods(13, 12, 1f));
            Check("tide: at low tide nothing floods", !RM_LandformGeometry.TideFloods(1, 12, 0f));
            bool mono = true;
            for (int d = 1; d <= 12; d++)
                for (float lv = 0f; lv < 1f; lv += 0.05f)
                    if (RM_LandformGeometry.TideFloods(d, 12, lv) && !RM_LandformGeometry.TideFloods(d, 12, lv + 0.05f)) mono = false;
            Check("tide: a rising level never un-floods a cell", mono);
            Check("tide: reach 0 (switched off) floods nothing", !RM_LandformGeometry.TideFloods(1, 0, 1f));

            LoneMountain();
            LoneIsland();

            Console.WriteLine();
            Console.WriteLine("landform geometry: " + pass + " passed, " + fail + " failed");
            return fail == 0 ? 0 : 1;
        }
    }
}
