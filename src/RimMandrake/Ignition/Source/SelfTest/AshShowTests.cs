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
            public long PlantRedraws, Reads, Changes, TickCalls, CoverCalls, ClumpFlips;
            public int[] CoverRedraws;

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
            public void HideChanged(int i) { PlantRedraws++; Changes++; TickCalls++; }
            // the game only queues the cell for the next air step's mesh mark (HeatAshSky.FlushAshCover): not a world read
            public void CoverChanged(int i, bool clumpsFlip) { CoverCalls++; if (CoverRedraws != null) CoverRedraws[i]++; if (clumpsFlip) ClumpFlips++; }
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

        private static World NewWorld(int n) => new World
        {
            Filth = new int[n], SootOn = new bool[n], HasPlant = new bool[n], Tree = new bool[n], Sown = new bool[n],
            HideDepth = new double[n], Growth = new double[n], CoverRedraws = new int[n],
        };

        /// <summary>One air step of the book: every tick of it, so each cell is visited once.</summary>
        private static void AirStep(RM_AshShow book, ref int tick, float[] depth, int[] cost, bool[] hides, World w)
        {
            for (int k = 0; k < Air; k++, tick++) book.Tick(tick, Air, depth, cost, hides, w);
        }

        public static void Run(TestRunner t)
        {
            t.RunCase("ash/plant_redraw_crosses_dusting_depth", () =>
            {
                var w = NewWorld(1);
                w.HasPlant[0] = true;
                w.HideDepth[0] = 0.8;
                w.Growth[0] = 1.0;
                var depth = new[] { 0.34f };
                var book = new RM_AshShow(1, Visible);
                book.Load(depth);
                var costs = new int[1];
                var hides = new bool[1];
                book.Visit(0, 0, false, depth, costs, hides, w);
                depth[0] = 0.40f;
                book.Visit(0, 1, false, depth, costs, hides, w);
                TestRunner.AssertTrue(w.PlantRedraws == 1 && !hides[0], "redraw standing grass at deep ash");
                depth[0] = 0.34f;
                book.Visit(0, 2, true, depth, costs, hides, w);
                TestRunner.AssertTrue(w.PlantRedraws == 2 && !hides[0], "redraw standing grass after a sweep");
                depth[0] = 0.40f;
                book.Load(depth);
                depth[0] = 0f;
                book.Visit(0, 3, true, depth, costs, hides, w);
                TestRunner.AssertTrue(w.PlantRedraws == 3, "redraw grass swept immediately after loading");
            });
            // His look at the 0.2.0 walk (ArchBig, 2026-12-12): "the ash on the ground is so sparse ... The ash FALL still
            // adds ash that is then rapidly also removed ... WAY more ash needs to stack up on the map and cover things".
            // The depth stayed; only five clumps a cell were drawn. The cover draws the depth itself.
            t.RunCase("ash/cover_whole_at_burial_depth", () =>
            {
                TestRunner.AssertTrue(RM_AshKernel.CoverOpacity(Visible * 0.99, Visible) == 0.0, "no cover under the visible depth");
                double dust = RM_AshKernel.CoverOpacity(Visible, Visible);
                TestRunner.AssertTrue(dust >= 0.2 && dust <= 0.35, $"a dusting greys the ground faintly (opacity {dust:F2}, want 0.20..0.35)");
                double bury = RM_AshKernel.CoverOpacity(RM_AshKernel.BuryDepth, Visible);
                TestRunner.AssertTrue(bury >= 0.99, $"burial-depth ash is whole cover (opacity {bury:F2})");
                TestRunner.AssertEqual(RM_AshKernel.CoverLevels, RM_AshKernel.CoverLevel(2.0, Visible), "deep ash draws the last cover step");
                double half = RM_AshKernel.CoverOpacity(RM_AshKernel.BuryDepth / 3, Visible);
                TestRunner.AssertTrue(half >= 0.5, $"a third of burial depth already reads as heavy cover (opacity {half:F2}, want >= 0.5)");
                double last = 0;
                for (double d = 0; d <= 1.0; d += 0.005)
                {
                    double a = RM_AshKernel.CoverOpacity(d, Visible);
                    TestRunner.AssertTrue(a >= last - 1e-12, $"cover never thins as the ash deepens (depth {d:F3})");
                    last = a;
                }
                // the texture: the ash grey, opaque enough to be cover, and it tiles (its wrap seam is no harder than its rows)
                byte[] px = RM_AshCoverLook.Pixels();
                int n = RM_AshCoverLook.TexSize;
                double sum = 0, minA = 1;
                int largestChannelDifference = 0;
                for (int i = 0; i < px.Length; i += 4)
                {
                    int r = px[i], g = px[i + 1], b = px[i + 2];
                    sum += g / 255.0;
                    minA = Math.Min(minA, px[i + 3] / 255.0);
                    largestChannelDifference = Math.Max(largestChannelDifference, Math.Max(Math.Abs(r - g), Math.Abs(b - g)));
                }
                int warmDifference = (int)Math.Ceiling(255 * RM_AshCoverLook.Warm);
                TestRunner.AssertTrue(largestChannelDifference <= warmDifference,
                    $"the powder stays grey with a slight warm tint (maximum channel difference {largestChannelDifference}, want <= {warmDifference})");
                double mean = sum / (n * n);
                TestRunner.AssertTrue(Math.Abs(mean - RM_AshCoverLook.Grey) < 0.05, $"the cover texture's mean grey {mean:F2} is the ash grey {RM_AshCoverLook.Grey:F2}");
                double sq = 0;
                for (int i = 0; i < px.Length; i += 4)
                {
                    double d = px[i + 1] / 255.0 - mean;
                    sq += d * d;
                }
                double std = Math.Sqrt(sq / (n * n));
                TestRunner.AssertTrue(std >= 0.04, $"the cover texture carries visible powdery relief (std {std:F3}, want >= 0.04)");
                // Granular ash vs hazy fog (Pyrelands walk_look arrival 4, station 8): local high-frequency grit detail
                // (pixel contrast against its 4-pixel-away neighbours) must be crisp, and base alpha solid enough not to
                // look like translucent cloud/fog over bare dark soil.
                double hfSum = 0;
                for (int y = 0; y < n; y++)
                    for (int x = 0; x < n; x++)
                    {
                        double g0 = px[(y * n + x) * 4 + 1] / 255.0;
                        double gx = px[(y * n + ((x + 3) % n)) * 4 + 1] / 255.0;
                        double gy = px[(((y + 3) % n) * n + x) * 4 + 1] / 255.0;
                        hfSum += 0.5 * (Math.Abs(g0 - gx) + Math.Abs(g0 - gy));
                    }
                double hfContrast = hfSum / (n * n);
                TestRunner.AssertTrue(hfContrast >= 0.032,
                    $"the cover texture carries crisp granular powder grit, not cloudy fog (3px local contrast {hfContrast:F4}, want >= 0.032)");
                TestRunner.AssertTrue(minA >= 0.86, $"the cover texture is solid fallen ash, not translucent fog (least alpha {minA:F2}, want >= 0.86)");
                RM_AshCoverLook.SubQuadUV(116.0, 116.5, out double u0, out double u1);
                TestRunner.AssertTrue(u0 >= 0.0 && u0 < u1 && u1 <= 1.0,
                    $"SubQuadUV stays inside [0, 1] at far world coords (1.7 Map/Transparent clamps UVs past 1): [{u0:F4}, {u1:F4}]");
                RM_AshCoverLook.SubQuadUV(119.5, 120.0, out double uEnd0, out double uEnd1);
                TestRunner.AssertTrue(uEnd0 >= 0.0 && uEnd0 < uEnd1 && uEnd1 <= 1.0,
                    $"SubQuadUV at tile wrap edge stays inside [0, 1]: [{uEnd0:F4}, {uEnd1:F4}]");
                foreach (int stride in new[] { 1, n })
                {
                    int across = stride == 1 ? n : 1;
                    string axis = stride == 1 ? "x" : "y";
                    for (int channel = 0; channel < 4; channel++)
                    {
                        int seam = 0, inner = 0;
                        for (int line = 0; line < n; line++)
                        {
                            int first = 4 * line * across + channel;
                            seam += Math.Abs(px[first + 4 * (n - 1) * stride] - px[first]);
                            inner += Math.Abs(px[first + 4 * (n / 2) * stride] - px[first + 4 * (n / 2 - 1) * stride]);
                        }
                        TestRunner.AssertTrue(seam <= 3 * inner + n,
                            $"the cover texture tiles on {axis}: channel {channel} wrap difference {seam} against {inner} inside");
                    }
                }
                double lone = RM_AshCoverLook.CornerOpacity(1, 0, 0, 0);
                TestRunner.AssertTrue(lone > 0.0 && lone < 0.5, $"a lone covered cell's corner fades into the bare ground ({lone:F2})");
                TestRunner.AssertNear(lone, RM_AshCoverLook.CornerOpacity(0, 1, 0, 0), 1e-12, "the second cell contributes equally");
                TestRunner.AssertNear(lone, RM_AshCoverLook.CornerOpacity(0, 0, 1, 0), 1e-12, "the third cell contributes equally");
                TestRunner.AssertNear(lone, RM_AshCoverLook.CornerOpacity(0, 0, 0, 1), 1e-12, "the fourth cell contributes equally");
                TestRunner.AssertNear(1.0, RM_AshCoverLook.CornerOpacity(1, 1, 1, 1), 1e-12, "whole cover meets whole cover");
                TestRunner.AssertNear(RM_AshCoverLook.EdgeOpacity(1, 0), RM_AshCoverLook.CornerOpacity(1, 1, 0, 0), 1e-12,
                    "a straight patch edge has uniform opacity across corners and midpoints (no sawtooth comb)");
                TestRunner.AssertNear(0.0, RM_AshCoverLook.EdgeOpacity(0, 0), 1e-12,
                    "two bare neighbours share a bare edge midpoint (no pale horizontal seam in a bare gap)");
                // Run 12 Station 1 (x151.8 seam): between two covered cells (lo > 0), EdgeOpacity and CornerOpacity
                // must interpolate linearly without concave pinching, while bare-ground borders (lo == 0) stay concave.
                TestRunner.AssertNear(0.37, RM_AshCoverLook.EdgeOpacity(0.42, 0.32), 1e-12,
                    "two covered neighbours interpolate linearly across their shared edge (no vertical pinch seam)");
                TestRunner.AssertNear(0.37, RM_AshCoverLook.CornerOpacity(0.42, 0.32, 0.42, 0.32), 1e-12,
                    "four covered neighbours interpolate linearly at their shared corner");
                TestRunner.AssertTrue(RM_AshCoverLook.EdgeOpacity(1.0, 0.0) < 0.25,
                    "bare-ground edge keeps its concave fade so 1-cell bare gaps stay crisp");
            });

            t.RunCase("ash/cover_stays_after_fall_ends", () =>
            {
                const int side = 40;
                int n = side * side;
                var depth = new float[n];
                var cost = new int[n];
                var hides = new bool[n];
                var w = NewWorld(n);
                var kernel = new RM_AshKernel(side, side);
                var book = new RM_AshShow(n, Visible);
                var east = new WindSample(1.0, 90.0);
                int tick = 0;
                // the Ash station's point fall: 100 air steps (sc_ash: +0..+6000), then the airborne ash lands
                for (int s = 0; s < 130; s++)
                {
                    if (s < 100) kernel.Emit(12, 20, 0.1);
                    kernel.Step(depth, (x, y) => true, (x, y) => east, true, 0.0);
                    AirStep(book, ref tick, depth, cost, hides, w);
                }
                TestRunner.AssertTrue(kernel.AirborneMass < 1e-3, $"the fall has landed ({kernel.AirborneMass:F4} aloft)");
                var after = new int[n];
                int covered = 0, heavy = 0;
                for (int i = 0; i < n; i++)
                {
                    after[i] = book.Cover(i);
                    if (after[i] > 0) covered++;
                    if (after[i] >= RM_AshKernel.CoverLevels / 2) heavy++;
                    TestRunner.AssertEqual(RM_AshKernel.CoverLevel(depth[i], Visible), after[i], $"cell {i}: the drawn cover is the depth's");
                }
                TestRunner.AssertTrue(heavy >= 5, $"the fall leaves heavy cover around its column ({heavy} cells at half cover or more)");
                // no rain, no sweep, no fall: about 33 game hours (2000 air steps)
                var redraws = (int[])w.CoverRedraws.Clone();
                for (int s = 0; s < 2000; s++)
                {
                    kernel.Step(depth, (x, y) => true, (x, y) => east, true, 0.0);
                    AirStep(book, ref tick, depth, cost, hides, w);
                    if (s == 7)
                        for (int i = 0; i < n; i++) w.Filth[i] = 0;   // a pawn cleans every clump: the cover is the depth's, it stays
                }
                for (int i = 0; i < n; i++)
                {
                    TestRunner.AssertEqual(after[i], book.Cover(i), $"cell {i}: the cover stays after the fall ends");
                    TestRunner.AssertEqual(redraws[i], w.CoverRedraws[i], $"cell {i}: an unchanged cover is never redrawn");
                }
                Console.WriteLine($"  ash cover: {covered} cells covered after the point fall, {heavy} at half cover or more; all kept 2000 air steps with no rain or sweep");
                // a sweep clears its cell at once (the game's OnAshCleared visits the cell in full)
                int deepest = 0;
                for (int i = 0; i < n; i++) if (depth[i] > depth[deepest]) deepest = i;
                kernel.Sweep(depth, deepest % side, deepest / side);
                book.Visit(deepest, tick / Air, true, depth, cost, hides, w);
                TestRunner.AssertEqual(0, book.Cover(deepest), "a swept cell has no cover");
                // the rain washes the cover down
                for (int s = 0; s < 200; s++)
                {
                    kernel.Step(depth, (x, y) => true, (x, y) => east, true, 1.0);
                    AirStep(book, ref tick, depth, cost, hides, w);
                }
                int left = 0;
                for (int i = 0; i < n; i++) if (book.Cover(i) > 0 && depth[i] < Visible) left++;
                TestRunner.AssertEqual(0, left, "the rain's washed cells draw no cover");
                int lower = 0;
                for (int i = 0; i < n; i++) if (after[i] > 0 && book.Cover(i) < after[i]) lower++;
                TestRunner.AssertTrue(lower == covered, $"the rain thins every covered cell ({lower} of {covered})");
            });

            // Pyrelands review 020, F6 (bar 2: "after ash falls, standing grass shows under the ash and bare ash shows only
            // where no grass stands"): after days of ash fall the cover was whole under every tuft and the carpet read grey.
            t.RunCase("ash/cover_thins_under_standing_plant", () =>
            {
                TestRunner.AssertNear(RM_AshKernel.CoverOpacity(2.0, Visible), RM_AshKernel.CoverOpacity(2.0, Visible, false), 1e-12,
                    "bare deep ash keeps its whole cover");
                TestRunner.AssertNear(RM_AshKernel.CoverOverPlantOpacity, RM_AshKernel.CoverOpacity(2.86, Visible, true), 1e-12,
                    "deep ash under a standing plant draws at most the plant cap");
                TestRunner.AssertNear(RM_AshKernel.CoverOpacity(Visible, Visible), RM_AshKernel.CoverOpacity(Visible, Visible, true), 1e-12,
                    "a dusting under a plant is the dusting");
                TestRunner.AssertTrue(RM_AshKernel.CoverHidesClumps(RM_AshKernel.CoverLevel(2.0, Visible, true)),
                    "the thinned cover still hides the clumps (one ash, drawn once)");
                // one cell of grass (show-through 0.80, grown) and the ash rising past burial depth, then past its hide depth
                var w = NewWorld(1);
                w.HasPlant[0] = true; w.HideDepth[0] = 0.8; w.Growth[0] = 1.0;
                var depth = new[] { 0.5f };
                var book = new RM_AshShow(1, Visible);
                var hides = new bool[1];
                book.Visit(0, 0, false, depth, new int[1], hides, w);
                TestRunner.AssertTrue(book.PlantStands(0) && !hides[0], "grass under 0.5 ash stands drawn");
                TestRunner.AssertEqual(RM_AshKernel.CoverLevel(0.5, Visible, true), book.Cover(0), "its cover is the thinned step");
                TestRunner.AssertTrue(book.Cover(0) < RM_AshKernel.CoverLevels, "thinner than bare ash of the same depth");
                int stepBefore = book.Cover(0);
                depth[0] = 1.2f;
                book.Visit(0, 1, false, depth, new int[1], hides, w);
                TestRunner.AssertTrue(book.PlantStands(0) && !hides[0], "grown grass stands through a week of ash fall (past its bare show-through depth)");
                TestRunner.AssertEqual(stepBefore, book.Cover(0), "and its cover step does not change (the relief step may redraw it)");
                long before = w.CoverCalls;
                depth[0] = (float)(0.8 * RM_AshKernel.GrownHideFactor + 0.2);
                book.Visit(0, 2, false, depth, new int[1], hides, w);
                TestRunner.AssertTrue(hides[0] && !book.PlantStands(0), "past GrownHideFactor times its show-through depth the grass hides");
                TestRunner.AssertEqual(RM_AshKernel.CoverLevels, book.Cover(0), "a hidden plant's cell draws the whole cover");
                TestRunner.AssertEqual(before + 1, w.CoverCalls, "the change marks the cover once");
                // the plant goes (burnt, cut): seen on the next refresh visit, the cover fills
                depth[0] = 0.5f;
                book.Visit(0, 2, false, depth, new int[1], hides, w);
                w.HasPlant[0] = false;
                book.Visit(0, 3, true, depth, new int[1], hides, w);
                TestRunner.AssertTrue(!book.PlantStands(0), "no plant, no thinning");
                TestRunner.AssertEqual(RM_AshKernel.CoverLevel(0.5, Visible), book.Cover(0), "bare ash draws the depth's cover");
                var loaded = new RM_AshShow(1, Visible);
                loaded.Load(new[] { 2.0f });
                TestRunner.AssertTrue(!loaded.PlantStands(0), "a loaded cell draws whole cover until its plant is read");
            });

            t.RunCase("ash/cover_redrawn_only_on_change", () =>
            {
                var depth = new float[1];
                var w = NewWorld(1);
                var book = new RM_AshShow(1, Visible);
                int tick = 0, changes = 0, last = 0, lastRelief = 0;
                for (int s = 0; s < 80; s++)
                {
                    depth[0] = (float)(s * 0.01);
                    AirStep(book, ref tick, depth, new int[1], new bool[1], w);
                    int lv = RM_AshKernel.CoverLevel(depth[0], Visible);
                    int rel = RM_AshKernel.ReliefStep(depth[0]);
                    if (lv != last || rel != lastRelief) { changes++; last = lv; lastRelief = rel; }
                    TestRunner.AssertEqual(lv, book.Cover(0), $"step {s}: the drawn cover step");
                    TestRunner.AssertEqual(rel, book.Relief(0), $"step {s}: the drawn relief step");
                }
                TestRunner.AssertEqual(changes, w.CoverRedraws[0], "one redraw for each change of the cover or relief step");
                int reliefSteps = RM_AshKernel.ReliefStep(0.79);
                TestRunner.AssertTrue(changes <= RM_AshKernel.CoverLevels + reliefSteps,
                    $"a rising cell redraws at most once a step ({changes}; {reliefSteps} relief steps to 0.79)");
                w.Filth[0] = 0;   // a pawn cleaned the clumps
                AirStep(book, ref tick, depth, new int[1], new bool[1], w);
                TestRunner.AssertEqual(changes, w.CoverRedraws[0], "cleaning the clumps does not redraw the cover");
                TestRunner.AssertEqual(RM_AshKernel.CoverLevels, book.Cover(0), "the cover stays whole over cleaned clumps");
            });

            // The live look on Steve2 (2026-12-12, ash_cover_look): dark speckled stripes along section borders, where the
            // clumps of a neighbouring section drew under this section's cover (cover and filth shared the transparent
            // queue, sorted by section). The cover draws in a queue of its own below every transparent layer, and the
            // clumps are not drawn where the cover is heavy enough to read as one blanket of ash.
            t.RunCase("ash/cover_under_filth_and_hides_clumps", () =>
            {
                TestRunner.AssertTrue(RM_AshCoverLook.RenderQueue > 2450 && RM_AshCoverLook.RenderQueue < 2900,
                    $"the cover draws after cutout and terrain (2450) and before every transparent layer (2900): {RM_AshCoverLook.RenderQueue}");
                // the judge's capture of the same look (sc_ash_cover plume_ended, 2026-12-12): the clumps of the thinner
                // cover read as a dark speckled mass, soot and not ash, over the grey; the cover draws the ash at every depth
                TestRunner.AssertTrue(!RM_AshKernel.CoverHidesClumps(0), "bare ground hides nothing (soot's clumps still draw)");
                for (int lv = 1; lv <= RM_AshKernel.CoverLevels; lv++)
                    TestRunner.AssertTrue(RM_AshKernel.CoverHidesClumps(lv), $"cover step {lv}: wherever the cover draws, it hides the clumps");
                var depth = new float[1];
                var w = NewWorld(1);
                var book = new RM_AshShow(1, Visible);
                int tick = 0;
                for (int s = 0; s < 80; s++)
                {
                    depth[0] = (float)(s * 0.01);
                    AirStep(book, ref tick, depth, new int[1], new bool[1], w);
                    TestRunner.AssertEqual(RM_AshKernel.CoverHidesClumps(book.Cover(0)), book.ClumpsHidden(0), $"step {s}: clumps hidden as the cover says");
                }
                TestRunner.AssertTrue(book.ClumpsHidden(0), "deep ash hides its clumps");
                TestRunner.AssertEqual(1L, w.ClumpFlips, "a rising cell asks for one Things redraw, when its clumps go under");
                depth[0] = 0f;   // swept
                book.Visit(0, tick / Air, true, depth, new int[1], new bool[1], w);
                TestRunner.AssertTrue(!book.ClumpsHidden(0), "a swept cell hides nothing");
                TestRunner.AssertEqual(2L, w.ClumpFlips, "the sweep asks for one Things redraw");
                var loaded = new RM_AshShow(1, Visible);
                loaded.Load(new[] { 0.8f });
                TestRunner.AssertTrue(loaded.ClumpsHidden(0), "a loaded map hides the clumps under its deep ash");
            });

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

            t.RunCase("ash/relief_flat_ash_stays_white", () =>
            {
                foreach (float d in new[] { 0f, 0.03f, 0.1f, 0.35f, 0.6f, 1.0f, 1.4f, 1.5f })
                {
                    int W = 20, H = 20;
                    var depth = new float[W * H];
                    for (int i = 0; i < depth.Length; i++) depth[i] = d;
                    for (int z = 0; z < H; z++)
                        for (int x = 0; x < W; x++)
                        {
                            double sh = RM_AshCoverLook.ReliefShadeAt(depth, W, H, x, z);
                            TestRunner.AssertEqual(0.0, sh, $"flat ash {d}: cell {x},{z} has no shade");
                        }
                }
                TestRunner.AssertEqual((byte)255, RM_AshCoverLook.ReliefChannel(0.0), "no shade draws exactly white");
                TestRunner.AssertEqual((byte)255, RM_AshCoverLook.ReliefChannel(-1.0), "a lit flank draws exactly white (darken only)");
                TestRunner.AssertEqual((byte)Math.Round(255 * RM_AshCoverLook.ReliefDarkest), RM_AshCoverLook.ReliefChannel(1.0),
                    "a whole shade draws ReliefDarkest");
                TestRunner.AssertTrue(RM_AshCoverLook.ReliefDarkest >= 0.55 && RM_AshCoverLook.ReliefDarkest <= 0.8,
                    "a whole shade is 0.55 to 0.8 of full brightness");
            });

            t.RunCase("ash/relief_ridge_shades_one_flank", () =>
            {
                int W = 24, H = 24;
                // a north-south ridge of 1.4 on ground of 0.6 (a bank beside a wall): only its east flank falls away
                var depth = new float[W * H];
                for (int i = 0; i < depth.Length; i++) depth[i] = 0.6f;
                for (int z = 0; z < H; z++) depth[z * W + 10] = 1.4f;
                for (int z = 0; z < H; z++)
                    for (int x = 0; x < W; x++)
                    {
                        double sh = RM_AshCoverLook.ReliefShadeAt(depth, W, H, x, z);
                        if (x == 11 || x == 9) TestRunner.AssertTrue(sh > 0.5, $"flank {x},{z} is shaded ({sh:F2})");
                        else TestRunner.AssertEqual(0.0, sh, $"cell {x},{z} (ridge top or flat) has no shade");
                    }
                byte flank = RM_AshCoverLook.ReliefChannel(RM_AshCoverLook.ReliefShadeAt(depth, W, H, 11, 5));
                TestRunner.AssertTrue(flank < 215 && flank >= 140, $"the bank's flank reads darker ({flank}), not black");
                // Pyrelands 1.0.6 (2026-12-21, Steve2): a cinderfall's lee bank rose from 0.33 to 1.97 over six cells beside a wall,
                // about 0.3 a cell, and at a half shade it could not be seen under the Burn's red smoke tint: such a flank is whole
                var lee = new float[W * H];
                for (int z = 0; z < H; z++)
                    for (int x = 0; x < W; x++) lee[z * W + x] = (float)Math.Max(0.33, 1.97 - 0.27 * Math.Max(0, x - 11));
                TestRunner.AssertNear(1.0, RM_AshCoverLook.ReliefShadeAt(lee, W, H, 14, 5), 1e-4, "a drifted lee bank's flank (0.27 a cell) is whole shade");
                // an east-west ridge: only its south flank falls away
                for (int i = 0; i < depth.Length; i++) depth[i] = 0.6f;
                for (int x = 0; x < W; x++) depth[10 * W + x] = 1.4f;
                for (int z = 0; z < H; z++)
                    for (int x = 0; x < W; x++)
                    {
                        double sh = RM_AshCoverLook.ReliefShadeAt(depth, W, H, x, z);
                        if (z == 9 || z == 11) TestRunner.AssertTrue(sh > 0.5, $"flank {x},{z} is shaded ({sh:F2})");
                        else TestRunner.AssertEqual(0.0, sh, $"cell {x},{z} (ridge top or flat) has no shade");
                    }
            });

            t.RunCase("ash/relief_wall_beside_flat_ash_stays_white", () =>
            {
                // A cell that cannot hold ash (a wall, rock, a roof) keeps depth 0; read as bare ground it made flat deep ash
                // beside it look like a slope, a dark rim round every building (fresh read of Pyrelands 1.0.6, 2026-12-21).
                int W = 20, H = 20;
                foreach (float d in new[] { 0.6f, 1.0f, 2.0f })
                {
                    var depth = new float[W * H];
                    for (int z = 0; z < H; z++)
                        for (int x = 0; x < W; x++) depth[z * W + x] = x == 10 || z == 4 ? 0f : d;
                    Func<int, int, bool> holds = (x, z) => x != 10 && z != 4;
                    for (int z = 0; z < H; z++)
                        for (int x = 0; x < W; x++)
                            TestRunner.AssertEqual(0.0, RM_AshCoverLook.ReliefShadeAt(depth, W, H, x, z, holds),
                                $"flat ash {d} beside a wall: cell {x},{z} has no shade");
                    // bare ground that does hold ash is a real foot of the bank: it still shades
                    TestRunner.AssertTrue(RM_AshCoverLook.ReliefShadeAt(depth, W, H, 11, 10, (x, z) => true) > 0.0,
                        $"flat ash {d} beside bare open ground keeps its shade");
                }
            });

            t.RunCase("ash/relief_dead_band_and_ramp", () =>
            {
                int W = 30, H = 30;
                var depth = new float[W * H];
                // a slope falling east: below the dead band none, at ReliefFullDrop and steeper whole
                foreach (double per in new[] { 0.05, 0.11, 0.3, 0.5, 0.6 })
                {
                    for (int z = 0; z < H; z++)
                        for (int x = 0; x < W; x++) depth[z * W + x] = (float)(0.6 + per * (W - x));
                    double sh = RM_AshCoverLook.ReliefShadeAt(depth, W, H, 15, 15);
                    if (per < RM_AshCoverLook.ReliefDeadBand) TestRunner.AssertEqual(0.0, sh, $"slope {per}/cell draws nothing");
                    else if (per >= RM_AshCoverLook.ReliefFullDrop) TestRunner.AssertNear(1.0, sh, 1e-4, $"slope {per}/cell is whole shade");
                    else TestRunner.AssertTrue(sh > 0.0 && sh < 1.0, $"slope {per}/cell is part shade ({sh:F2})");
                    // the same slope rising east draws the same shade
                    for (int z = 0; z < H; z++)
                        for (int x = 0; x < W; x++) depth[z * W + x] = (float)(0.6 + per * x);
                    TestRunner.AssertNear(sh, RM_AshCoverLook.ReliefShadeAt(depth, W, H, 15, 15), 1e-4, $"slope {per}/cell rising east is shaded the same (the foot of a bank is shaded all round)");
                }
                // an uneven field: neighbours differ by at most 0.11 (random, above burial depth): nothing anywhere
                var rnd = new Random(5);
                for (int i = 0; i < depth.Length; i++) depth[i] = (float)(0.6 + 0.11 * (rnd.NextDouble() - 0.5));
                int shaded = 0;
                for (int z = 0; z < H; z++)
                    for (int x = 0; x < W; x++) if (RM_AshCoverLook.ReliefShadeAt(depth, W, H, x, z) > 0) shaded++;
                TestRunner.AssertEqual(0, shaded, "an ordinary uneven field draws no shade");
            });

            t.RunCase("ash/relief_shared_vertices_agree", () =>
            {
                // 3 x 3 sections of 17 cells, a bank across the section borders: each cell computes its vertices from
                // its own view (as SectionLayer_RMAshCover does); a vertex shared by cells must get one colour
                int S = 17, W = 3 * S, H = 3 * S;
                var depth = new float[W * H];
                var rnd = new Random(11);
                for (int z = 0; z < H; z++)
                    for (int x = 0; x < W; x++)
                    {
                        double r = Math.Sqrt((x - 17.3) * (x - 17.3) + (z - 16.6) * (z - 16.6));
                        depth[z * W + x] = (float)(0.6 + Math.Max(0.0, 0.9 - 0.25 * r) + 0.05 * rnd.NextDouble());
                    }
                double Sh(int x, int z) => RM_AshCoverLook.ReliefShadeAt(depth, W, H, x, z);
                byte NE(int x, int z) => RM_AshCoverLook.ReliefChannel(RM_AshCoverLook.ReliefCorner(Sh(x, z), Sh(x + 1, z), Sh(x, z + 1), Sh(x + 1, z + 1)));
                byte SW(int x, int z) => RM_AshCoverLook.ReliefChannel(RM_AshCoverLook.ReliefCorner(Sh(x - 1, z - 1), Sh(x, z - 1), Sh(x - 1, z), Sh(x, z)));
                byte NW(int x, int z) => RM_AshCoverLook.ReliefChannel(RM_AshCoverLook.ReliefCorner(Sh(x - 1, z), Sh(x, z), Sh(x - 1, z + 1), Sh(x, z + 1)));
                byte SE(int x, int z) => RM_AshCoverLook.ReliefChannel(RM_AshCoverLook.ReliefCorner(Sh(x, z - 1), Sh(x + 1, z - 1), Sh(x, z), Sh(x + 1, z)));
                byte E(int x, int z) => RM_AshCoverLook.ReliefChannel(RM_AshCoverLook.ReliefEdge(Sh(x, z), Sh(x + 1, z)));
                byte Wm(int x, int z) => RM_AshCoverLook.ReliefChannel(RM_AshCoverLook.ReliefEdge(Sh(x - 1, z), Sh(x, z)));
                byte N(int x, int z) => RM_AshCoverLook.ReliefChannel(RM_AshCoverLook.ReliefEdge(Sh(x, z), Sh(x, z + 1)));
                byte Sm(int x, int z) => RM_AshCoverLook.ReliefChannel(RM_AshCoverLook.ReliefEdge(Sh(x, z - 1), Sh(x, z)));
                int dark = 0, borderDark = 0;
                for (int z = 0; z < H - 1; z++)
                    for (int x = 0; x < W - 1; x++)
                    {
                        byte v = NE(x, z);
                        TestRunner.AssertTrue(v == SW(x + 1, z + 1) && v == NW(x + 1, z) && v == SE(x, z + 1), $"corner NE of {x},{z} is one colour");
                        TestRunner.AssertEqual(E(x, z), Wm(x + 1, z), $"edge E of {x},{z} is one colour");
                        TestRunner.AssertEqual(N(x, z), Sm(x, z + 1), $"edge N of {x},{z} is one colour");
                        if (v < 255) { dark++; if ((x + 1) % S == 0 || (z + 1) % S == 0) borderDark++; }
                    }
                TestRunner.AssertTrue(dark > 10 && borderDark > 0, $"the mound draws shade ({dark} corners, {borderDark} on section borders)");
            });

            t.RunCase("ash/relief_redraw_step_above_burial", () =>
            {
                double bury = RM_AshKernel.BuryDepth;
                for (int k = 0; k <= 1000; k++)
                {
                    double d = bury * k / 1000.0;
                    TestRunner.AssertEqual(0, RM_AshKernel.ReliefStep(d), $"depth {d:F4} at or under burial depth has no relief step");
                }
                TestRunner.AssertTrue(RM_AshKernel.ReliefStep(0.6) != RM_AshKernel.ReliefStep(1.4), "a bank 1.4 deep is another relief step than 0.6");
                TestRunner.AssertTrue(RM_AshKernel.ReliefStep(1.5) - RM_AshKernel.ReliefStep(bury + 1e-6) <= 12,
                    "burial depth to 1.5 is a dozen relief steps or fewer (a map-wide fall stays cheap)");
                TestRunner.AssertEqual(RM_AshKernel.CoverLevels, RM_AshKernel.CoverLevel(1.4, Visible), "the cover step stays whole above burial depth");

                // the book: a cell at 0.6 rising to 1.4 redraws the cover, and the clumps, cover step and path cost see the same
                var w = NewWorld(1);
                var depth = new[] { 0.6f };
                var book = new RM_AshShow(1, Visible);
                book.Load(depth);
                int tick = 0;
                var cost = new int[1];
                var hides = new bool[1];
                AirStep(book, ref tick, depth, cost, hides, w);
                long redraws = w.CoverRedraws[0], flips = w.ClumpFlips, costBefore = cost[0];
                int filthBefore = book.Drawn(0);
                depth[0] = 0.62f;   // same relief step
                AirStep(book, ref tick, depth, cost, hides, w);
                TestRunner.AssertEqual(redraws, (long)w.CoverRedraws[0], "a rise inside one relief step does not redraw");
                depth[0] = 1.4f;
                AirStep(book, ref tick, depth, cost, hides, w);
                TestRunner.AssertEqual(redraws + 1, (long)w.CoverRedraws[0], "a rise across relief steps redraws the cover");
                TestRunner.AssertEqual(RM_AshKernel.ReliefStep(1.4), book.Relief(0), "the book keeps the relief step");
                TestRunner.AssertEqual(RM_AshKernel.CoverLevels, book.Cover(0), "the cover step is unchanged");
                TestRunner.AssertEqual(flips, w.ClumpFlips, "the clumps are not flipped by a relief step");
                TestRunner.AssertEqual(filthBefore, book.Drawn(0), "the clumps are unchanged");
                TestRunner.AssertTrue(book.ClumpsHidden(0), "the clumps stay hidden");
                depth[0] = 0.3f;   // a sweep or the rain back under burial depth: relief 0, the cover step as before
                AirStep(book, ref tick, depth, cost, hides, w);
                TestRunner.AssertEqual(0, book.Relief(0), "under burial depth there is no relief step");
                TestRunner.AssertEqual(RM_AshKernel.CoverLevel(0.3, Visible), book.Cover(0), "the cover step follows the depth as before");
                // a load reads the relief step from the depth
                depth[0] = 1.0f;
                book.Load(depth);
                TestRunner.AssertEqual(RM_AshKernel.ReliefStep(1.0), book.Relief(0), "a load keeps the relief step of the depth");
            });

            t.RunCase("ash/relief_old_levels_unchanged_to_burial", () =>
            {
                // at or under burial depth the redraws are exactly the cover-step changes of the old rule
                var depth = new float[1];
                var w = NewWorld(1);
                var book = new RM_AshShow(1, Visible);
                int tick = 0, changes = 0, last = 0;
                for (int s = 0; s <= 35; s++)
                {
                    depth[0] = (float)(s * 0.01);
                    if (depth[0] > (float)RM_AshKernel.BuryDepth) break;
                    AirStep(book, ref tick, depth, new int[1], new bool[1], w);
                    int lv = RM_AshKernel.CoverLevel(depth[0], Visible);
                    if (lv != last) { changes++; last = lv; }
                    TestRunner.AssertEqual(0, book.Relief(0), $"step {s}: no relief step under burial depth");
                }
                TestRunner.AssertEqual(changes, w.CoverRedraws[0], "under burial depth: one redraw for each change of the old cover step");
            });
        }
    }
}
