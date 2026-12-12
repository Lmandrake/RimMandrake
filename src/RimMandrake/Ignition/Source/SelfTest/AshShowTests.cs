// The offline model of the drawn ash (Kernel/RM_AshShow.cs, shipped; HeatAshSky.ShowAsh feeds it the map). Bar ash_height
// (plan.md, the actual ash surface: drawn ash, path cost, hidden plants) must hold as before, and the work of showing it must
// not stall the game (RIMMANDRAKE_TRACE_PYRE_BLACKRAIN_ASH_PATCH_STALLS_THE_CLOCK: 59,000 ash cells read from the world on
// every air step, 150-440 ms in one tick, 8-28 ticks/s under black rain on Steve1).
//
// The generator's range: map 60x60 and 250x250; ash on 10%, 50% or 95% of the cells; depth spread uniform to 0.8 or
// burnt-map-like (most shallow, a tail to burial depth); rain 0, 0.5 and 1.1 (black rain) washing through RM_AshKernel.Step;
// plants on 0% or 40% of the cells (grass with a show-through depth, crops with none, seedlings, trees); soot on 0% or 10%;
// a fresh map and a loaded one (filth of one clump on each shown cell). 72 maps, 24 air steps each. Left out: plants
// that spawn, grow or die during the run and filth that pawns clean or vanilla rain thins (the world changing under the
// book: its refresh visit re-reads those, the game smoke check ash_filth reads a sweep), ash that settles from the air (it
// changes depth as the rain does), and the timing of a real tick (the world calls are counted instead).
using System;
using System.Collections.Generic;

namespace RimMandrake.Ignition.SelfTest
{
    internal static class AshShowTests
    {
        private const double Visible = 0.03, Soot = 0.1;
        private const int Air = IgnitionMath.AirStepTicks;

        private sealed class World : IAshShowWorld
        {
            public int[] Filth;
            public bool[] SootOn, HasPlant, Tree, Sown;
            public double[] HideDepth, Growth;
            public long Reads, Changes, TickCalls;

            public int FilthAt(int i) { Reads++; TickCalls++; return Filth[i]; }
            public bool MakeFilth(int i) { Changes++; TickCalls++; if (Filth[i] > 0) return false; Filth[i] = 1; return true; }
            public void SetFilthThickness(int i, int k) { Changes++; TickCalls++; Filth[i] = Math.Min(RM_AshKernel.FilthThicknessMost, Math.Max(1, k)); }
            public void RemoveFilth(int i) { Changes++; TickCalls++; Filth[i] = 0; }
            public bool SootShows(int i) => SootOn[i];
            public int PathCost(float d) => d < 0.25f ? 0 : d < 0.5f ? 4 : d < 0.75f ? 8 : 12;   // vanilla 1.7 WeatherBuildupUtility
            public void PathCostChanged(int i) { Changes++; TickCalls++; }
            public bool ReadPlant(int i, out double hideDepth, out bool tree, out double growth, out bool sown)
            {
                Reads++; TickCalls++;
                hideDepth = HideDepth[i]; tree = Tree[i]; growth = Growth[i]; sown = Sown[i];
                return HasPlant[i];
            }
            public void HideChanged(int i) { Changes++; TickCalls++; }
        }

        /// <summary>The rule ShowAsh kept before the book (one full pass over every cell each air step), on plain arrays.</summary>
        private sealed class OldRule
        {
            public int[] Filth, Cost; public bool[] Shown, Hide;
            public void Step(float[] depth, World w)
            {
                for (int i = 0; i < depth.Length; i++)
                {
                    double d = depth[i];
                    if (Shown[i] && d < Visible)
                    {
                        Shown[i] = false;
                        if (!w.SootOn[i]) Filth[i] = 0;
                    }
                    if (d >= Visible)
                    {
                        if (!Shown[i]) { Shown[i] = true; if (Filth[i] == 0) Filth[i] = 1; }
                        if (Filth[i] > 0) Filth[i] = Math.Max(1, RM_AshKernel.FilthThickness(d, Visible));
                    }
                    Cost[i] = w.PathCost((float)d);
                    Hide[i] = w.HasPlant[i] && d > 0 && RM_AshKernel.HidesPlant(d, w.HideDepth[i], w.Tree[i], w.Growth[i], Visible, w.Sown[i]);
                }
            }
        }

        public static void Run(TestRunner t)
        {
            t.RunCase("ash/show_restores_missing_filth_on_load", () =>
            {
                var depth = new[] { 0.4f };
                var world = new World
                {
                    Filth = new int[1], SootOn = new bool[1], HasPlant = new bool[1],
                    Tree = new bool[1], Sown = new bool[1], HideDepth = new double[1], Growth = new double[1],
                };
                var book = new RM_AshShow(1, Visible);
                book.Load(depth);
                book.Tick(0, Air, depth, new int[1], new bool[1], world);
                int want = RM_AshKernel.FilthThickness(depth[0], Visible);
                TestRunner.AssertTrue(world.Filth[0] == want,
                    $"loaded ash with no saved filth should draw {want} clumps, got {world.Filth[0]}");
            });

            t.RunCase("ash/show_matches_the_full_pass_and_asks_the_world_only_on_change", () =>
            {
                int maps = 0;
                long newCalls = 0, oldCalls = 0, worstTick = 0, worstQuietReads = 0, quietBudget = 0;
                string worstQuiet = "";
                foreach (int side in new[] { 60, 250 })
                foreach (double cover in new[] { 0.10, 0.50, 0.95 })
                foreach (bool burnt in new[] { false, true })
                foreach (double rain in new[] { 0.0, 0.5, 1.1 })
                foreach (bool plants in new[] { false, true })
                {
                    bool loaded = (maps % 2) == 1, soot = (maps % 3) == 0;
                    var rng = new Random(9001 + maps);
                    int n = side * side;
                    var depth = new float[n];
                    var w = new World
                    {
                        Filth = new int[n], SootOn = new bool[n], HasPlant = new bool[n], Tree = new bool[n], Sown = new bool[n],
                        HideDepth = new double[n], Growth = new double[n],
                    };
                    for (int i = 0; i < n; i++)
                    {
                        if (rng.NextDouble() < cover)
                            depth[i] = (float)(burnt ? Math.Min(0.9, -0.15 * Math.Log(1 - rng.NextDouble())) : 0.8 * rng.NextDouble());
                        w.SootOn[i] = soot && rng.NextDouble() < 0.10;
                        if (plants && rng.NextDouble() < 0.40)
                        {
                            w.HasPlant[i] = true;
                            int kind = rng.Next(4);   // grass, crop, seedling crop, tree
                            w.HideDepth[i] = kind == 0 ? 0.2 : 99999;
                            w.Sown[i] = kind == 1 || kind == 2;
                            w.Growth[i] = kind == 2 ? 0.1 : 0.8;
                            w.Tree[i] = kind == 3;
                        }
                    }
                    var kernel = new RM_AshKernel(side, side);
                    kernel.RebuildCells(depth);
                    var book = new RM_AshShow(n, Visible);
                    var old = new OldRule { Filth = new int[n], Cost = new int[n], Shown = new bool[n], Hide = new bool[n] };
                    if (loaded)
                    {
                        // a save from before the drawn ash thickened: one clump on each shown cell
                        for (int i = 0; i < n; i++)
                            if (depth[i] >= Visible) { w.Filth[i] = 1; old.Filth[i] = 1; old.Shown[i] = true; }
                        book.Load(depth);
                    }
                    var cost = new int[n];
                    var hides = new bool[n];
                    // Each cell can read filth, lay and thicken it, update path cost, read a plant and update its mesh.
                    int tickBudget = 6 * ((n + Air - 1) / Air);
                    int tick = 0;
                    for (int step = 0; step < 24; step++)
                    {
                        long readsBefore = w.Reads, changesBefore = w.Changes;
                        for (int k = 0; k < Air; k++, tick++)
                        {
                            w.TickCalls = 0;
                            book.Tick(tick, Air, depth, cost, hides, w);
                            TestRunner.AssertTrue(w.TickCalls <= tickBudget,
                                $"map {maps} tick {tick}: {w.TickCalls} world calls exceed the one-phase limit {tickBudget}");
                            worstTick = Math.Max(worstTick, w.TickCalls);
                        }
                        old.Step(depth, w);
                        newCalls += w.Reads - readsBefore + w.Changes - changesBefore;
                        int ashCells = 0;
                        for (int i = 0; i < n; i++) if (depth[i] > 0f) ashCells++;
                        oldCalls += 2L * ashCells;   // the full pass read each ash cell's filth and plant
                        for (int i = 0; i < n; i++)
                        {
                            if (w.Filth[i] != old.Filth[i])
                                throw new Exception($"map {maps} step {step} cell {i}: the book drew {w.Filth[i]} clumps, the full pass {old.Filth[i]} (depth {depth[i]:F3})");
                            if (cost[i] != old.Cost[i])
                                throw new Exception($"map {maps} step {step} cell {i}: path cost {cost[i]}, the full pass {old.Cost[i]}");
                            if (hides[i] != old.Hide[i])
                                throw new Exception($"map {maps} step {step} cell {i}: plant hidden {hides[i]}, the full pass {old.Hide[i]} (depth {depth[i]:F3})");
                        }
                        // the world reads of an air step with no rain, after the first: only the refresh visits
                        if (rain == 0 && step >= 2)
                        {
                            long reads = w.Reads - readsBefore, budget = 2L * ashCells / RM_AshShow.RefreshVisits + 2 * side;
                            quietBudget = Math.Max(quietBudget, budget);
                            if (reads > worstQuietReads) { worstQuietReads = reads; worstQuiet = $"map {maps} ({side}x{side}, {ashCells} ash cells)"; }
                            TestRunner.AssertTrue(reads <= budget, $"map {maps}: a quiet air step read the world {reads} times (limit {budget}: the refresh visits)");
                        }
                        kernel.Step(depth, (x, y) => true, (x, y) => default, false, rain);
                    }
                    maps++;
                }
                Console.WriteLine($"  ash show: {maps} maps x 24 air steps agree with the full pass cell by cell; world calls {newCalls:N0} against the full pass's {oldCalls:N0} reads ({(double)newCalls / oldCalls:P1}); worst tick {worstTick:N0} calls; worst quiet air step {worstQuietReads:N0} reads ({worstQuiet}), limit {quietBudget:N0}");
                TestRunner.AssertTrue(newCalls * 4 < oldCalls, $"the book's world calls ({newCalls:N0}) are not a quarter of the full pass's reads ({oldCalls:N0})");
            });
        }
    }
}
