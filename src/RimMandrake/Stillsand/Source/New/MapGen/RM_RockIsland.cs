using System;
using System.Collections.Generic;
using System.Linq;
using RimWorld;
using UnityEngine;
using Verse;

namespace RimMandrake.Stillsand
{
    // ════════════════════════════════════════════════════════════════════
    // STILLSAND_ONE_ISLAND_1 — bar 1, "An ocean of nothing ... open sand past every edge with one rock island".
    //
    // Vanilla rock comes from the elevation grid (GenStep_RocksFromGrid, order 200), and elevation comes from the
    // world tile's hilliness, which the biome cannot choose: a flat tile has no rock, a mountainous one a range.
    // So the carve step (RM_GenStep_PreciousCaveCarve, order 245: after RocksFromGrid 200, Terrain 210,
    // MutatorPostTerrain 220 and RemoveTinyIslands 240; before Roads 390 and every structure, scatter, plant,
    // animal, skeleton and wreck step) now:
    //   1. ClearAllRock: removes EVERY natural rock edifice (stone and ore lumps alike), every natural roof on the
    //      map (mountain roof over open sand would shade and could crush), stone chunks and rock rubble, and
    //      repaints the stony ground vanilla laid under and around the rock (rough stone, smoothed stone,
    //      gravel) with the nearest open sand, so the deep-sand patches run on through where the rock was.
    //   2. BuildIsland: lays one new island from scratch: a yardang (blunt head into the wind, tapering tail),
    //      long axis on the sun/shadow line, roughly islandAreaFraction of the map, placed off the map centre
    //      (the ship lands near the centre) and at least edgeMargin cells from every edge.
    // The ruins/shrines/ancient-junk/cave-hive/rock-chunk steps are taken off Stillsand maps by
    // Patches/RM_GiantSkeletons_Wiring.xml (BiomeDef.preventGenSteps); they all run after this step anyway, so
    // nothing they would place can be stranded inside removed rock.
    // ════════════════════════════════════════════════════════════════════
    public static class RM_RockIsland
    {
        public struct ClearReport
        {
            public int rockCells;
            public int oreCells;
            public int roofCells;
            public int chunks;
            public int terrainCells;
            public ThingDef dominantRock;
            public Dictionary<ThingDef, int> ores;
        }

        public static bool IsNaturalRock(Building b)
        {
            return b != null && b.def.building != null && b.def.building.isNaturalRock;
        }

        /// <summary>The stony ground vanilla lays under and beside rock: every natural rock's natural and
        /// leave terrain, their smoothed forms, and the biome's gravel.</summary>
        public static HashSet<TerrainDef> StonyTerrains(Map map)
        {
            HashSet<TerrainDef> set = new HashSet<TerrainDef>();
            foreach (ThingDef d in DefDatabase<ThingDef>.AllDefsListForReading)
            {
                BuildingProperties b = d.building;
                if (b == null || !b.isNaturalRock)
                {
                    continue;
                }
                AddWithSmoothed(set, b.naturalTerrain);
                AddWithSmoothed(set, b.leaveTerrain);
            }
            set.Add(map.Biome?.gravelTerrain ?? TerrainDefOf.Gravel);
            set.Add(TerrainDefOf.Gravel);
            set.Remove(null);
            return set;
        }

        private static void AddWithSmoothed(HashSet<TerrainDef> set, TerrainDef t)
        {
            if (t == null)
            {
                return;
            }
            set.Add(t);
            if (t.smoothedTerrain != null)
            {
                set.Add(t.smoothedTerrain);
            }
        }

        /// <summary>Removes every natural rock, natural roof, stone chunk and rock rubble on the map and repaints
        /// stony ground with the nearest open sand. Runs with the region updater off (the caller's job).</summary>
        public static ClearReport ClearAllRock(Map map)
        {
            ClearReport rep = new ClearReport { ores = new Dictionary<ThingDef, int>() };
            Dictionary<ThingDef, int> counts = new Dictionary<ThingDef, int>();
            List<Thing> doomed = new List<Thing>();
            foreach (IntVec3 c in map.AllCells)
            {
                Building ed = c.GetEdifice(map);
                if (IsNaturalRock(ed))
                {
                    doomed.Add(ed);
                    if (ed.def.IsNonResourceNaturalRock)
                    {
                        counts[ed.def] = counts.TryGetValue(ed.def, out int n) ? n + 1 : 1;
                        rep.rockCells++;
                    }
                    else
                    {
                        rep.oreCells++;
                        rep.ores[ed.def] = rep.ores.TryGetValue(ed.def, out int m) ? m + 1 : 1;
                    }
                }
                List<Thing> list = c.GetThingList(map);
                for (int i = 0; i < list.Count; i++)
                {
                    Thing t = list[i];
                    if (t == ed)
                    {
                        continue;
                    }
                    if (IsChunk(t.def) || t.def == ThingDefOf.Filth_RubbleRock)
                    {
                        doomed.Add(t);
                        rep.chunks++;
                    }
                }
                RoofDef roof = map.roofGrid.RoofAt(c);
                if (roof != null && roof.isNatural)
                {
                    map.roofGrid.SetRoof(c, null);
                    rep.roofCells++;
                }
            }
            foreach (Thing t in doomed)
            {
                if (!t.Destroyed)
                {
                    t.Destroy(DestroyMode.Vanish);
                }
            }
            rep.dominantRock = counts.Count > 0 ? counts.OrderByDescending(kv => kv.Value).First().Key : null;
            rep.terrainCells = RepaintStonyGround(map);
            return rep;
        }

        private static bool IsChunk(ThingDef d)
        {
            return d.thingCategories != null && d.thingCategories.Contains(ThingCategoryDefOf.StoneChunks);
        }

        /// <summary>Multi-source flood from every open-sand cell into the stony cells: each stony cell takes the
        /// terrain of the sand cell it was reached from. Water is left alone. Returns cells repainted.</summary>
        private static int RepaintStonyGround(Map map)
        {
            HashSet<TerrainDef> stony = StonyTerrains(map);
            int w = map.Size.x;
            int h = map.Size.z;
            TerrainDef[] from = new TerrainDef[w * h];
            bool[] bad = new bool[w * h];
            Queue<int> q = new Queue<int>();
            int badCount = 0;
            for (int z = 0; z < h; z++)
            {
                for (int x = 0; x < w; x++)
                {
                    int i = z * w + x;
                    TerrainDef t = map.terrainGrid.TerrainAt(new IntVec3(x, 0, z));
                    if (t != null && stony.Contains(t))
                    {
                        bad[i] = true;
                        badCount++;
                    }
                    else if (t != null && !t.IsWater)
                    {
                        from[i] = t;
                        q.Enqueue(i);
                    }
                }
            }
            if (badCount == 0)
            {
                return 0;
            }
            TerrainDef fallback = FallbackSand(map);
            int painted = 0;
            while (q.Count > 0)
            {
                int i = q.Dequeue();
                int x = i % w;
                int z = i / w;
                if (x > 0) Visit(i - 1, i);
                if (x < w - 1) Visit(i + 1, i);
                if (z > 0) Visit(i - w, i);
                if (z < h - 1) Visit(i + w, i);
            }
            // Anything no sand reached (a whole-map mountain with no open ground at all) takes the biome's sand.
            for (int i = 0; i < bad.Length; i++)
            {
                if (bad[i])
                {
                    map.terrainGrid.SetTerrain(new IntVec3(i % w, 0, i / w), fallback);
                    painted++;
                }
            }
            return painted;

            void Visit(int j, int src)
            {
                if (!bad[j])
                {
                    return;
                }
                bad[j] = false;
                from[j] = from[src];
                map.terrainGrid.SetTerrain(new IntVec3(j % w, 0, j / w), from[j]);
                painted++;
                q.Enqueue(j);
            }
        }

        public static TerrainDef FallbackSand(Map map)
        {
            List<TerrainThreshold> byFert = map.Biome?.terrainsByFertility;
            if (byFert != null)
            {
                TerrainDef t = TerrainThreshold.TerrainAtValue(byFert, 0f);
                if (t != null)
                {
                    return t;
                }
            }
            return TerrainDefOf.Sand;
        }

        /// <summary>The map's stone: the rock vanilla laid most of (when it laid any), else the tile's first
        /// natural rock type, else sandstone.</summary>
        public static ThingDef ChooseRock(Map map, ThingDef dominant)
        {
            if (dominant != null && dominant.IsNonResourceNaturalRock)
            {
                return dominant;
            }
            ThingDef first = null;
            if (Find.World != null && map.Tile.Valid)
            {
                first = Find.World.NaturalRockTypesIn(map.Tile)?.FirstOrDefault(d => d != null && d.IsNonResourceNaturalRock);
            }
            return first ?? ThingDefOf.Sandstone;
        }

        public struct IslandParams
        {
            public int area;
            public double aspect;
            public double taper;
            public double wobble;
            public int edgeMargin;
            public double minCentreDist;
            public double maxCentreDist;
            public int attempts;
        }

        /// <summary>Lays one yardang of `rock` with its long axis on (ux, uz) (the shadow line, unit vector). Returns
        /// the island's cells, empty when no placement fitted. Every cell keeps edgeMargin from the map edge;
        /// the island's centre stays between min and max CentreDist from the map centre.</summary>
        public static List<IntVec3> BuildIsland(Map map, ThingDef rock, double ux, double uz, IslandParams p, out IntVec3 centre)
        {
            centre = IntVec3.Invalid;
            int w = map.Size.x;
            int h = map.Size.z;
            RM_PreciousCaveGeometry.YardangAxes(Math.Max(30, p.area), p.aspect, out double a, out double b);
            double phase = Rand.Range(0f, 6.283f);
            double freq = Rand.Range(1.5f, 3f);
            int reach = (int)Math.Ceiling(a + b) + 2;
            Vector2 mapC = new Vector2(w / 2f, h / 2f);
            for (int attempt = 0; attempt < p.attempts; attempt++)
            {
                // Shrink a little on later attempts so a small map still gets its island.
                double scale = attempt < p.attempts / 2 ? 1.0 : 0.8;
                double sa = a * scale;
                double sb = b * scale;
                float ang = Rand.Range(0f, 360f) * Mathf.Deg2Rad;
                float dist = Rand.Range((float)p.minCentreDist, (float)p.maxCentreDist);
                IntVec3 c0 = new IntVec3(Mathf.RoundToInt(mapC.x + Mathf.Sin(ang) * dist), 0,
                    Mathf.RoundToInt(mapC.y + Mathf.Cos(ang) * dist));
                List<IntVec3> cells = new List<IntVec3>();
                bool ok = true;
                for (int z = c0.z - reach; z <= c0.z + reach && ok; z++)
                {
                    for (int x = c0.x - reach; x <= c0.x + reach; x++)
                    {
                        double dx = x - c0.x;
                        double dz = z - c0.z;
                        double du = dx * ux + dz * uz;
                        double dv = -dx * uz + dz * ux;
                        // A gentle sideways wobble along the length: wind-carved, not a stamped ellipse.
                        dv -= p.wobble * sb * Math.Sin(freq * Math.PI * (du / Math.Max(1.0, sa)) + phase);
                        if (!RM_PreciousCaveGeometry.InYardang(du, dv, sa, sb, p.taper))
                        {
                            continue;
                        }
                        if (x < p.edgeMargin || z < p.edgeMargin || x >= w - p.edgeMargin || z >= h - p.edgeMargin)
                        {
                            ok = false;
                            break;
                        }
                        IntVec3 c = new IntVec3(x, 0, z);
                        // deep sand carries the Water tag (FlowWorks) but is ground: the island may stand in it. Before 0.1.2
                        // a spot touching deep sand was refused, and on some maps all 400 tries failed, leaving the
                        // half-size fallback island 29 cells from the landing.
                        TerrainDef ter = c.GetTerrain(map);
                        if ((ter.IsWater && ter.defName != "RM_DeepSand") || c.GetEdifice(map) != null
                            || MapGenerator.UsedRects.Any(rr => rr.Contains(c)))
                        {
                            ok = false;
                            break;
                        }
                        cells.Add(c);
                    }
                }
                if (!ok || cells.Count < 60)
                {
                    continue;
                }
                cells = LargestPiece(cells);
                foreach (IntVec3 c in cells)
                {
                    foreach (Thing t in c.GetThingList(map).ToList())
                    {
                        if (t.def.category == ThingCategory.Item || t.def.category == ThingCategory.Filth
                            || t.def.category == ThingCategory.Plant)
                        {
                            t.Destroy(DestroyMode.Vanish);
                        }
                    }
                    GenSpawn.Spawn(rock, c, map);
                    if (rock.building?.naturalTerrain != null)
                    {
                        map.terrainGrid.SetTerrain(c, rock.building.naturalTerrain);
                    }
                }
                centre = c0;
                return cells;
            }
            return new List<IntVec3>();
        }

        // A rich lode promises ore, and the game lays that ore (TileMutatorWorker_MineralRich, order 220) into rock that ClearAllRock takes away
        // again. So the one island of such a tile carries it. Every other island stays bare stone.
        public const float LodeShareMin = 0.25f, LodeShareMax = 0.35f;
        static readonly System.Reflection.MethodInfo mineralOf = typeof(TileMutatorWorker_MineralRich).GetMethod("GetMineableThingDefForTile",
            System.Reflection.BindingFlags.Instance | System.Reflection.BindingFlags.NonPublic);

        /// <summary>Puts lumps of ore into the island of a tile whose mutator makes it rich in a mineral: of the kinds that were cleared, as many
        /// cells as were cleared, but at least LodeShareMin and at most LodeShareMax of the island. Returns the cells of ore.</summary>
        public static int LayLode(Map map, List<IntVec3> island, ClearReport cleared)
        {
            TileMutatorWorker_MineralRich rich = map.TileInfo.Mutators.Select(m => m.Worker).OfType<TileMutatorWorker_MineralRich>().FirstOrDefault();
            if (rich == null || island.Count == 0)
            {
                return 0;
            }
            Dictionary<ThingDef, int> kinds = cleared.ores;
            if (kinds.Count == 0)
            {
                if (!(mineralOf?.Invoke(rich, new object[] { map.Tile }) is ThingDef own))
                {
                    Log.Warning("[Stillsand] the rich lode of this tile names no mineral: the island has no ore.");
                    return 0;
                }
                kinds = new Dictionary<ThingDef, int> { [own] = 1 };
            }
            int w = map.Size.x, n = 0;
            int target = Mathf.Clamp(cleared.oreCells, Mathf.RoundToInt(island.Count * LodeShareMin), Mathf.RoundToInt(island.Count * LodeShareMax));
            foreach (List<int> lump in RM_PreciousCaveGeometry.OreLumps(island.Select(c => c.z * w + c.x).ToList(), w, target, 12, 30, k => Rand.Range(0, k)))
            {
                ThingDef ore = kinds.RandomElementByWeight(kv => kv.Value).Key;
                foreach (int i in lump)
                {
                    GenSpawn.Spawn(ore, new IntVec3(i % w, 0, i / w), map);      // it takes the place of the stone (GenSpawn wipes it)
                    n++;
                }
            }
            return n;
        }

        /// <summary>The biggest edge-joined piece: at the thin tail of the shape a cell could stand off by itself (reviews 001 and 003: "one
        /// stray cell"), a second rock on a map that has one.</summary>
        private static List<IntVec3> LargestPiece(List<IntVec3> cells)
        {
            HashSet<IntVec3> left = new HashSet<IntVec3>(cells);
            List<IntVec3> best = new List<IntVec3>();
            while (left.Count > best.Count)
            {
                IntVec3 first = left.First();
                left.Remove(first);
                List<IntVec3> piece = new List<IntVec3> { first };
                for (int i = 0; i < piece.Count; i++)
                    for (int d = 0; d < 4; d++)
                    {
                        IntVec3 n = piece[i] + GenAdj.CardinalDirections[d];
                        if (left.Remove(n)) piece.Add(n);
                    }
                if (piece.Count > best.Count) best = piece;
            }
            return best;
        }

        /// <summary>Overhead-mountain roof on the island's interior (depth >= minDepth from open ground), as vanilla
        /// roofs the high ground of a hill: mining into the island leaves a roofed shelter, and the rim stays open.</summary>
        public static int RoofInterior(Map map, List<IntVec3> island, int minDepth)
        {
            int w = map.Size.x;
            int h = map.Size.z;
            bool[] grid = new bool[w * h];
            foreach (IntVec3 c in island)
            {
                grid[c.z * w + c.x] = true;
            }
            int[] depth = RM_PreciousCaveGeometry.DepthMap(grid, w, h);
            int n = 0;
            foreach (IntVec3 c in island)
            {
                if (depth[c.z * w + c.x] >= minDepth)
                {
                    map.roofGrid.SetRoof(c, RoofDefOf.RoofRockThick);
                    n++;
                }
            }
            return n;
        }
    }
}
