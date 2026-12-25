using System.Collections.Generic;
using RimWorld;
using UnityEngine;
using Verse;

namespace RimMandrake.Stillsand
{
    // ════════════════════════════════════════════════════════════════════
    // Bar 11, "nests where nothing walks". On the finished map (after the rock island and its cave, order 975):
    // take the largest outcrop of natural rock, pick the cell deepest inside it and far from the cave chamber, open
    // a 3x3 pocket there to the sky (rock and roof removed, rough stone floor), and put the soorrak nest, a clutch
    // and the nesting pair in it. The pocket keeps a wall of rock all round, so no walker reaches it until somebody
    // mines in; the pair comes and goes by RM_JobDriver_SoorrakSoar. A second step (reveal, after Fog 1500) lifts
    // the fog off the pocket and its rim so the nest can be seen from the start.
    // Switch: RM_ScopeAsk.SoorrakNest.
    // ════════════════════════════════════════════════════════════════════
    public class RM_GenStep_SoorrakNest : GenStep
    {
        public bool reveal;
        public ThingDef nestDef;
        public ThingDef eggDef;
        public PawnKindDef pairKind;
        public IntRange eggCount = new IntRange(2, 3);
        public int pairCount = 2;
        public int minDepth = 4;          // pocket (radius 1) plus a rock wall at least 2 cells thick
        public int fallbackDepth = 3;     // a wall 1 cell thick, when the rock is thinner
        public int minChamberDistance = 10;

        public override int SeedPart => 730114529;

        public override void Generate(Map map, GenStepParams parms)
        {
            if (!RM_ScopeAsk.SoorrakNest || nestDef == null)
            {
                return;
            }
            if (reveal)
            {
                Reveal(map);
                return;
            }
            IntVec3 center = FindNestCell(map, out string why);
            if (!center.IsValid)
            {
                Log.Message("[RM Stillsand] soorrak nest: no place on this map (" + why + ").");
                return;
            }
            Build(map, center);
        }

        private void Reveal(Map map)
        {
            foreach (Thing nest in map.listerThings.ThingsOfDef(nestDef))
            {
                foreach (IntVec3 c in nest.OccupiedRect().ExpandedBy(1))
                {
                    if (c.InBounds(map))
                    {
                        map.fogGrid.Unfog(c);
                    }
                }
            }
        }

        private static bool IsRock(Map map, IntVec3 c)
        {
            Building e = c.GetEdifice(map);
            return e != null && e.def.building != null && e.def.building.isNaturalRock;
        }

        public IntVec3 FindNestCell(Map map, out string why)
        {
            int w = map.Size.x, h = map.Size.z, n = w * h;
            bool[] rock = new bool[n];
            for (int i = 0; i < n; i++)
            {
                rock[i] = IsRock(map, map.cellIndices.IndexToCell(i));
            }

            // Largest 4-connected outcrop.
            int[] comp = new int[n];
            for (int i = 0; i < n; i++) comp[i] = -1;
            int best = -1, bestSize = 0, id = 0;
            var q = new Queue<int>();
            for (int i = 0; i < n; i++)
            {
                if (!rock[i] || comp[i] >= 0) continue;
                int size = 0;
                comp[i] = id;
                q.Enqueue(i);
                while (q.Count > 0)
                {
                    int k = q.Dequeue();
                    size++;
                    IntVec3 c = map.cellIndices.IndexToCell(k);
                    for (int d = 0; d < 4; d++)
                    {
                        IntVec3 o = c + GenAdj.CardinalDirections[d];
                        if (!o.InBounds(map)) continue;
                        int oi = map.cellIndices.CellToIndex(o);
                        if (rock[oi] && comp[oi] < 0) { comp[oi] = id; q.Enqueue(oi); }
                    }
                }
                if (size > bestSize) { bestSize = size; best = id; }
                id++;
            }
            if (best < 0)
            {
                why = "no natural rock";
                return IntVec3.Invalid;
            }

            // Depth: Chebyshev distance to the nearest cell that is not rock (the map border counts as open).
            int[] depth = Chebyshev(map, i => !rock[i], borderIsSeed: true);
            // Distance to the cave: any standable roofed cell (the chamber and its tunnel are roofed open floor).
            int[] cave = Chebyshev(map, i => { IntVec3 c = map.cellIndices.IndexToCell(i); return !rock[i] && c.Roofed(map) && c.Standable(map); }, borderIsSeed: false);

            IntVec3 pick = IntVec3.Invalid;
            float pickScore = float.MinValue;
            int deepest = 0;
            for (int pass = 0; pass < 2 && !pick.IsValid; pass++)
            {
                int need = pass == 0 ? minDepth : fallbackDepth;
                for (int i = 0; i < n; i++)
                {
                    if (comp[i] != best) continue;
                    deepest = Mathf.Max(deepest, depth[i]);
                    if (depth[i] < need || cave[i] < minChamberDistance) continue;
                    float score = depth[i] + 0.3f * Mathf.Min(cave[i], 30) + Rand.Value;
                    if (score > pickScore) { pickScore = score; pick = map.cellIndices.IndexToCell(i); }
                }
            }
            why = pick.IsValid ? "ok" : "largest outcrop " + bestSize + " cells, deepest " + deepest + ", none deep enough and far enough from the cave";
            return pick;
        }

        private static int[] Chebyshev(Map map, System.Func<int, bool> seed, bool borderIsSeed)
        {
            int n = map.cellIndices.NumGridCells;
            int[] dist = new int[n];
            var q = new Queue<int>();
            for (int i = 0; i < n; i++)
            {
                IntVec3 c = map.cellIndices.IndexToCell(i);
                if (seed(i))
                {
                    dist[i] = 0;
                    q.Enqueue(i);
                }
                else if (borderIsSeed && (c.x == 0 || c.z == 0 || c.x == map.Size.x - 1 || c.z == map.Size.z - 1))
                {
                    dist[i] = 1;
                    q.Enqueue(i);
                }
                else
                {
                    dist[i] = int.MaxValue;
                }
            }
            while (q.Count > 0)
            {
                int k = q.Dequeue();
                IntVec3 c = map.cellIndices.IndexToCell(k);
                for (int d = 0; d < 8; d++)
                {
                    IntVec3 o = c + GenAdj.AdjacentCells[d];
                    if (!o.InBounds(map)) continue;
                    int oi = map.cellIndices.CellToIndex(o);
                    if (dist[oi] > dist[k] + 1)
                    {
                        dist[oi] = dist[k] + 1;
                        q.Enqueue(oi);
                    }
                }
            }
            return dist;
        }

        private void Build(Map map, IntVec3 center)
        {
            CellRect pocket = CellRect.CenteredOn(center, 1);
            foreach (IntVec3 c in pocket)
            {
                TerrainDef floor = null;
                List<Thing> things = c.GetThingList(map);
                for (int i = things.Count - 1; i >= 0; i--)
                {
                    Thing t = things[i];
                    if (t.def.building != null && t.def.building.isNaturalRock)
                    {
                        floor = floor ?? t.def.building.naturalTerrain;
                    }
                    if (!(t is Pawn))
                    {
                        t.Destroy(DestroyMode.Vanish);
                    }
                }
                map.roofGrid.SetRoof(c, null);
                map.terrainGrid.SetTerrain(c, floor ?? TerrainDefOf.Gravel);
            }
            GenSpawn.Spawn(ThingMaker.MakeThing(nestDef), center, map, Rot4.North, WipeMode.Vanish);

            var cells = new List<IntVec3>();
            foreach (IntVec3 c in pocket) cells.Add(c);
            cells.Shuffle();
            int eggs = eggDef == null ? 0 : eggCount.RandomInRange;
            for (int i = 0; i < eggs && i < cells.Count; i++)
            {
                GenSpawn.Spawn(ThingMaker.MakeThing(eggDef), cells[i], map, WipeMode.VanishOrMoveAside);
            }
            if (pairKind != null)
            {
                for (int i = 0; i < pairCount; i++)
                {
                    Gender g = i % 2 == 0 ? Gender.Female : Gender.Male;
                    Pawn p = PawnGenerator.GeneratePawn(new PawnGenerationRequest(pairKind, null, PawnGenerationContext.NonPlayer,
                        forceGenerateNewPawn: true, canGeneratePawnRelations: false, fixedBiologicalAge: Rand.Range(2f, 12f), fixedGender: g));
                    GenSpawn.Spawn(p, cells[(eggs + i) % cells.Count], map, WipeMode.VanishOrMoveAside);
                    p.TryGetComp<RM_CompSoorrakNest>()?.SetHome(center, map);
                }
            }
        }
    }
}
