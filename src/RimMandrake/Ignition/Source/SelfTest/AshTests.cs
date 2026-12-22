// Offline tests of the ash rules (bar ash: "A player sees ash drift onto exposed paths, sees a mound where supplies are
// buried and can recover those supplies by clearing the ash"). The game side (Game/HeatAshSky.cs) lofts ash from fires and
// declared falls into RM_AshKernel, buries the loose stacks of each cell the kernel reports, and gives them back when
// RM_AshKernel.ShouldReveal says so. Each decision tested here is the shipped one.
using System;
using System.Collections.Generic;

namespace RimMandrake.Ignition.SelfTest
{
    internal static class AshTests
    {
        private const int W = 30, H = 30;

        private static double Mean(float[] d, IEnumerable<(int x, int y)> cells)
        {
            double s = 0; int n = 0;
            foreach (var c in cells) { s += d[c.y * W + c.x]; n++; }
            return s / n;
        }

        private static (int, int)[] Ring(int x0, int y0, int dx, int dy) =>
            new[] { (x0 + 2 * dx, y0 + 2 * dy), (x0 + 3 * dx, y0 + 3 * dy), (x0 + 4 * dx, y0 + 4 * dy) };

        private static double Sum(float[] d) { double s = 0; foreach (float v in d) s += v; return s; }

        /// <summary>A point column at (sx, sy) lofting `mass` every air step for `steps` steps under `wind`.</summary>
        private static void Run(RM_AshKernel k, float[] d, int sx, int sy, double mass, int steps, WindSample wind,
                                Func<int, int, bool> exposed = null, bool enabled = true, double rain = 0, List<int> crossed = null)
        {
            for (int i = 0; i < steps; i++)
            {
                if (enabled) k.Emit(sx, sy, mass);
                List<int> c = k.Step(d, exposed ?? ((x, y) => true), (x, y) => wind, enabled, rain);
                crossed?.AddRange(c);
            }
        }

        public static void Run(TestRunner t)
        {
            t.RunCase("ash/ash_builds_up_where_it_lies", () =>
            {
                // his words at the Ignition 0.2.0 walk, 2026-12-11: "Nothing was ever "buried" just dirtied for awhile". The
                // ash a player sees was one vanilla ash filth of thickness 1 on each cell at the visible depth, the same over
                // a dusting and over a drift deep enough to bury a stack. Vanilla draws a filth's thickness as that many ash
                // clumps (Graphic_Cluster.ScatterCount; at most 5, Filth.MaxThickness): the drawn ash thickens with the depth,
                // from one clump at the visible depth to the most at burial depth, and thins as it is swept or washed.
                const double visible = 0.03;
                int last = 0, steps = 0;
                for (double d = 0.0; d <= 1.0; d += 0.001)
                {
                    int k = RM_AshKernel.FilthThickness(d, visible);
                    TestRunner.AssertTrue(k >= last && k <= RM_AshKernel.FilthThicknessMost, $"the drawn ash never thins as it deepens: depth {d:F3} draws {k} after {last}");
                    if (k > last) steps++;
                    last = k;
                }
                Console.WriteLine($"  ash drawn: none under {visible} deep, {RM_AshKernel.FilthThickness(visible, visible)} at it, {RM_AshKernel.FilthThickness(0.5 * (visible + RM_AshKernel.BuryDepth), visible)} half way, {RM_AshKernel.FilthThickness(RM_AshKernel.BuryDepth, visible)} at burial depth {RM_AshKernel.BuryDepth} (the most: {RM_AshKernel.FilthThicknessMost}); {steps} steps");
                TestRunner.AssertEqual(0, RM_AshKernel.FilthThickness(visible * 0.99, visible), "ash under the visible depth draws nothing");
                TestRunner.AssertEqual(1, RM_AshKernel.FilthThickness(visible, visible), "ash at the visible depth draws one clump: a dusting");
                TestRunner.AssertEqual(RM_AshKernel.FilthThicknessMost, RM_AshKernel.FilthThickness(RM_AshKernel.BuryDepth, visible), "a drift deep enough to bury a stack draws the most ash");
                TestRunner.AssertTrue(RM_AshKernel.FilthThickness(0.5 * (visible + RM_AshKernel.BuryDepth), visible) > 1
                                      && RM_AshKernel.FilthThickness(0.5 * (visible + RM_AshKernel.BuryDepth), visible) < RM_AshKernel.FilthThicknessMost,
                                      "half way to burial depth draws a middle thickness: the player sees the drift build");
            });
            t.RunCase("ash/drifts_downwind", () =>
            {
                var k = new RM_AshKernel(W, H);
                var d = new float[W * H];
                Run(k, d, 10, 15, 0.1, 40, new WindSample(RM_WindLevels.Ordinary, 0));      // toward +x
                double e = Mean(d, Ring(10, 15, 1, 0)), w = Mean(d, Ring(10, 15, -1, 0)), n = Mean(d, Ring(10, 15, 0, 1));
                TestRunner.AssertTrue(e > 0.05, $"ash lands on the downwind path: east ring mean {e:G4}");
                TestRunner.AssertTrue(e > 10 * Math.Max(w, 1e-9) && e > 10 * Math.Max(n, 1e-9),
                    $"downwind beats upwind and crosswind: east {e:G4} west {w:G4} north {n:G4}");
            });
            // bar ash (sc_ash b6: stacks one cell off the downwind line got no ash, no mound, no path cost): ash spreads
            // across the width of the smoke it rides with (RM_PlumeKernel's puff spread law), not along a one-cell line
            t.RunCase("ash/lands_across_the_smoke_width", () =>
            {
                var k = new RM_AshKernel(W, H);
                var d = new float[W * H];
                Run(k, d, 10, 15, 0.1, 60, new WindSample(RM_WindLevels.Ordinary, 0));      // toward +x
                double line = d[15 * W + 14], side = Math.Min(d[14 * W + 14], d[16 * W + 14]);
                TestRunner.AssertTrue(line > 0 && side >= 0.4 * line,
                    $"a cell one off the line, four downwind, takes a share like the line's: line {line:G4} side {side:G4}");
                TestRunner.AssertNear(d[14 * W + 14], d[16 * W + 14], 1e-4, "the spread is even either side of the line");
                TestRunner.AssertTrue(d[10 * W + 14] < 0.1 * line, "five cells off the line stays nearly clean");
            });
            // bar ash (sc_ash b6: no plant was ever hidden): ordinary ash leaves grass visible, hides a very small plant, and
            // deep ash hides a low plant; vanilla's own show-through depth (hideAtSnowOrSandDepth, grass and bushes 0.5) decides
            t.RunCase("ash/hides_small_and_low_plants_never_grass_under_ordinary_ash", () =>
            {
                const double visible = 0.03, none = 99999.0;
                TestRunner.AssertTrue(!RM_AshKernel.HidesPlant(0.3, 0.5, false, 0.15, visible), "ordinary ash leaves the grass visible");
                TestRunner.AssertTrue(RM_AshKernel.HidesPlant(0.3, none, false, 0.15, visible), "the same ash covers a very small seedling");
                TestRunner.AssertTrue(!RM_AshKernel.HidesPlant(0.3, none, false, 0.6, visible), "a grown crop shows through");
                TestRunner.AssertTrue(RM_AshKernel.HidesPlant(0.8, 0.5, false, 0.15, visible), "deep ash hides a low plant");
                TestRunner.AssertTrue(!RM_AshKernel.HidesPlant(5.0, none, true, 0.1, visible), "a tree never hides");
                TestRunner.AssertTrue(!RM_AshKernel.HidesPlant(2.9, 0.65, false, 1.0, visible), "grown grass stands through a week of ash fall");
                TestRunner.AssertTrue(RM_AshKernel.HidesPlant(2.9, 0.65, false, 0.15, visible), "a seedling under the same ash is covered");
                TestRunner.AssertTrue(RM_AshKernel.HidesPlant(0.65 * RM_AshKernel.GrownHideFactor + 0.1, 0.65, false, 1.0, visible), "very deep ash hides grown grass");
                TestRunner.AssertTrue(!RM_AshKernel.HidesPlant(0.01, none, false, 0.15, visible), "unseen dust hides nothing");
                // live pass 1 (dn_turn_north, seedling_hidden): Moving Dunes gives Plant_Potato a show-through depth of 0.55,
                // so a sown seedling under 0.086 visible ash stayed visible; a very small sown plant hides under visible ash
                TestRunner.AssertTrue(RM_AshKernel.HidesPlant(0.086, 0.55, false, 0.15, visible, true),
                    "a sown seedling hides under visible ash even with a show-through depth from another mod");
                TestRunner.AssertTrue(!RM_AshKernel.HidesPlant(0.086, 0.5, false, 0.15, visible, false), "unsown grass stays visible");
                TestRunner.AssertTrue(!RM_AshKernel.HidesPlant(0.086, 0.55, false, 0.6, visible, true), "a grown sown crop shows through");
            });
            t.RunCase("ash/follows_a_wind_turn", () =>
            {
                var k = new RM_AshKernel(W, H);
                var d = new float[W * H];
                Run(k, d, 10, 15, 0.1, 20, new WindSample(RM_WindLevels.Ordinary, 0));
                double n1 = Mean(d, Ring(10, 15, 0, 1)), e1 = Mean(d, Ring(10, 15, 1, 0)), s1 = Mean(d, Ring(10, 15, 0, -1));
                Run(k, d, 10, 15, 0.1, 40, new WindSample(RM_WindLevels.Ordinary, 90));     // turned toward +y
                double gn = Mean(d, Ring(10, 15, 0, 1)) - n1, ge = Mean(d, Ring(10, 15, 1, 0)) - e1, gs = Mean(d, Ring(10, 15, 0, -1)) - s1;
                TestRunner.AssertTrue(gn > ge && gn > gs && gn > 0.05, $"after the turn the north ring gains most: N {gn:G4} E {ge:G4} S {gs:G4}");
            });
            t.RunCase("ash/roof_keeps_the_ground_clear", () =>
            {
                var k = new RM_AshKernel(W, H);
                var d = new float[W * H];
                Func<int, int, bool> exposed = (x, y) => !(y == 15 && (x == 13 || x == 14));
                Run(k, d, 10, 15, 0.1, 40, new WindSample(RM_WindLevels.Ordinary, 0), exposed);
                TestRunner.AssertEqual(0f, d[15 * W + 13], "roofed cell 13");
                TestRunner.AssertEqual(0f, d[15 * W + 14], "roofed cell 14");
                TestRunner.AssertTrue(d[15 * W + 12] > 0 && d[15 * W + 15] > 0, "the exposed cells either side of the roof take ash");
            });
            t.RunCase("ash/mass_is_conserved", () =>
            {
                var k = new RM_AshKernel(W, H);
                var d = new float[W * H];
                Func<int, int, bool> exposed = (x, y) => !(y == 15 && x == 13);
                Run(k, d, 10, 15, 0.1, 30, new WindSample(RM_WindLevels.Gust, 20), exposed);
                double total = Sum(d) + k.AirborneMass + k.LostMass;
                TestRunner.AssertNear(3.0, total, 1e-3, "ground + airborne + roofs and off-map = lofted");
                TestRunner.AssertTrue(k.LostMass > 0, "the roofed cell and the map edge took some");
            });
            t.RunCase("ash/burial_reported_once_when_depth_crosses", () =>
            {
                var k = new RM_AshKernel(W, H);
                var d = new float[W * H];
                var crossed = new List<int>();
                Run(k, d, 10, 15, 0.1, 60, new WindSample(RM_WindLevels.Ordinary, 0), crossed: crossed);
                int cell = 15 * W + 12;
                TestRunner.AssertTrue(d[cell] >= RM_AshKernel.BuryDepth, $"the path cell got deep enough to bury: {d[cell]:G4}");
                int times = 0; foreach (int c in crossed) if (c == cell) times++;
                TestRunner.AssertEqual(1, times, "the cell is reported once, when it crosses the burial depth");
                foreach (int c in crossed) TestRunner.AssertTrue(d[c] >= RM_AshKernel.BuryDepth, "every reported cell is at burial depth");
            });
            t.RunCase("ash/burial_not_reported_when_rain_washes_it_back_below", () =>
            {
                // A cell just under burial depth takes a little ash and crosses BuryDepth, then the same step's full rain
                // washes it back under. Nothing is buried there: the game buries every reported cell.
                var k = new RM_AshKernel(W, H);
                var d = new float[W * H];
                int cell = 5 * W + 5;
                d[cell] = 0.349f;
                k.RebuildCells(d);
                k.Emit(5, 5, 0.04);
                List<int> crossed = k.Step(d, (x, y) => true, (x, y) => new WindSample(0, 0), true, 1.0);
                TestRunner.AssertTrue(d[cell] < RM_AshKernel.BuryDepth, $"the rain left the cell under burial depth: {d[cell]:G4}");
                foreach (int c in crossed)
                    TestRunner.AssertTrue(d[c] >= RM_AshKernel.BuryDepth, $"reported cell {c} ends the step at burial depth: {d[c]:G4}");
            });
            t.RunCase("ash/sweep_clears_and_reveals", () =>
            {
                var k = new RM_AshKernel(W, H);
                var d = new float[W * H];
                Run(k, d, 10, 15, 0.1, 60, new WindSample(RM_WindLevels.Ordinary, 0));
                int cell = 15 * W + 12;
                float before = d[cell];
                TestRunner.AssertTrue(!RM_AshKernel.ShouldReveal(before), "a buried cell does not reveal");
                double got = k.Sweep(d, 12, 15);
                TestRunner.AssertNear(before, got, 1e-6, "the sweep removes the cell's ash");
                TestRunner.AssertEqual(0f, d[cell], "swept cell depth");
                TestRunner.AssertTrue(RM_AshKernel.ShouldReveal(d[cell]), "a swept cell reveals what it covered");
                TestRunner.AssertTrue(RM_AshKernel.RevealDepth < RM_AshKernel.BuryDepth, "reveal below burial (no flicker)");
                TestRunner.AssertNear(0, k.Sweep(d, -1, 3), 0, "a sweep off the map removes nothing");
            });
            t.RunCase("ash/rain_lowers_exposed_ash", () =>
            {
                var k = new RM_AshKernel(W, H);
                var d = new float[W * H];
                Run(k, d, 10, 15, 0.1, 60, new WindSample(RM_WindLevels.Ordinary, 0));
                Run(k, d, 10, 15, 0, 60, new WindSample(0, 0));                              // the airborne ash lands
                TestRunner.AssertNear(0, k.AirborneMass, 0, "nothing left aloft before the rain");
                int cell = 15 * W + 12;
                float before = d[cell];
                Run(k, d, 10, 15, 0, 1, new WindSample(0, 0), rain: 1.0);
                TestRunner.AssertTrue(d[cell] < before, "rain lowers the ash");
                Run(k, d, 10, 15, 0, 400, new WindSample(0, 0), rain: 1.0);
                TestRunner.AssertTrue(RM_AshKernel.ShouldReveal(d[cell]), $"lasting rain reveals: {d[cell]:G4}");
                TestRunner.AssertEqual(0, k.AshCellCount, "rain cleared every cell");
            });
            t.RunCase("ash/off_lofts_and_lays_nothing", () =>
            {
                var k = new RM_AshKernel(W, H);
                var d = new float[W * H];
                k.Emit(10, 15, 0.5);
                Run(k, d, 10, 15, 0.1, 20, new WindSample(RM_WindLevels.Ordinary, 0), enabled: false);
                TestRunner.AssertNear(0, Sum(d), 0, "no ash lands with ash off");
                TestRunner.AssertNear(0, k.AirborneMass, 0, "the airborne residual clears");
            });
            t.RunCase("ash/airborne_ash_survives_save_load", () =>
            {
                var a = new RM_AshKernel(W, H);
                var da = new float[W * H];
                Run(a, da, 10, 15, 0.1, 5, new WindSample(RM_WindLevels.Gust, 30));
                var b = new RM_AshKernel(W, H);
                b.LoadState(a.SaveState());
                var db = (float[])da.Clone();
                b.RebuildCells(db);
                Run(a, da, 10, 15, 0.1, 10, new WindSample(RM_WindLevels.Gust, 30), rain: 0.3);
                Run(b, db, 10, 15, 0.1, 10, new WindSample(RM_WindLevels.Gust, 30), rain: 0.3);
                for (int i = 0; i < da.Length; i++) TestRunner.AssertNear(da[i], db[i], 1e-6, "depth after reload at " + i);
            });
            t.RunCase("ash/buries_loose_supplies_only", () =>
            {
                TestRunner.AssertTrue(RM_AshKernel.IsBurialCandidate(true, true, true, false, false, false), "a loose exposed stack");
                TestRunner.AssertTrue(!RM_AshKernel.IsBurialCandidate(true, true, true, false, false, true), "not under a roof");
                TestRunner.AssertTrue(!RM_AshKernel.IsBurialCandidate(true, false, false, false, false, false), "not a pawn, plant or building");
                TestRunner.AssertTrue(!RM_AshKernel.IsBurialCandidate(true, true, true, true, false, false), "not a thing that vanishes when dropped");
                TestRunner.AssertTrue(!RM_AshKernel.IsBurialCandidate(true, true, true, false, true, false), "not a stack a pawn has reserved");
                TestRunner.AssertTrue(!RM_AshKernel.IsBurialCandidate(false, true, true, false, false, false), "not an unspawned thing");
            });

            t.RunCase("ash/drift_keeps_deep_ash", () =>
            {
                // Moving Dunes clamps every write of a provider powder to the most depth the provider registered
                // (ProviderDuneField.Write). Ignition's ash has no ceiling, so a slab taken from any depth the skies lay
                // must leave the rest: a most of 1.5 cut a 3.0 bank to 1.5 at its first touch (fresh read, 2026-12-21).
                foreach (float d in new[] { 1.6f, 2.0f, 3.36f, 10f, 100f })
                {
                    float after = Math.Min(Math.Max(d - 0.04f, 0f), RM_AshKernel.DriftDepthMost);
                    TestRunner.AssertNear(d - 0.04f, after, 1e-4, $"a slab taken from {d} leaves {d - 0.04f}");
                }
            });

            t.RunCase("ash/outside_write_crossings", () =>
            {
                // SetAshDepth buries a cell's loose items when a write rises through burial depth, and gives them back when it
                // falls to the reveal depth; other writes change nothing
                TestRunner.AssertEqual(1, RM_AshKernel.OutsideCrossing(0.30, 0.40), "a rise through burial depth buries");
                TestRunner.AssertEqual(1, RM_AshKernel.OutsideCrossing(0.0, RM_AshKernel.BuryDepth), "a rise to burial depth buries");
                TestRunner.AssertEqual(-1, RM_AshKernel.OutsideCrossing(0.40, 0.10), "a fall to the reveal depth reveals");
                TestRunner.AssertEqual(0, RM_AshKernel.OutsideCrossing(0.40, 0.50), "deeper buried ash: nothing");
                TestRunner.AssertEqual(0, RM_AshKernel.OutsideCrossing(0.20, 0.30), "a rise under burial depth: nothing");
                TestRunner.AssertEqual(0, RM_AshKernel.OutsideCrossing(0.05, 0.0), "already revealed: nothing");
            });

            t.RunCase("ash/outside_write_keeps_the_ash_cells", () =>
            {
                // Moving Dunes drifts the ash by writing depths from outside the kernel (SetAshDepth): the cells the rain
                // washes and the mounds walk must follow those writes, both ways.
                var k = new RM_AshKernel(W, H);
                var d = new float[W * H];
                int a = 5 * W + 5, b = 6 * W + 5;
                d[a] = 0.2f; k.NoteDepth(d, a);
                d[b] = 0.4f; k.NoteDepth(d, b);
                TestRunner.AssertEqual(2, k.AshCellCount, "two written cells are ash cells");
                d[a] = 0f; k.NoteDepth(d, a);
                TestRunner.AssertEqual(1, k.AshCellCount, "a cell written to 0 is no ash cell");
                k.NoteDepth(d, -1); k.NoteDepth(d, W * H);
                TestRunner.AssertEqual(1, k.AshCellCount, "off the array: nothing");
                k.Step(d, (x, y) => true, (x, y) => new WindSample(0, 0), false, 1.0);
                TestRunner.AssertNear(0.4 - RM_AshKernel.RainClearPerStep, d[b], 1e-6, "the rain washes the written cell");
            });
        }
    }
}
