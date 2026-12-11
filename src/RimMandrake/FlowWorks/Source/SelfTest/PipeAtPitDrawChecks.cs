// pipe_follows_pit_floor_and_wall (FlowWorks 0.2.0), the picture: sealed live refusal LOOK-FlowWorks-live_game-1-9deb51,
// station 91 "Pipe across a pit": "a pipe laid east-west across a pit about 3 cells wide (with a deeper centre cell) is drawn
// as one straight, level line at the same brightness as the pipe on the bank ... no riser or elbow at either wall, no change
// of shade on the floor run". RM_PipeAtPitMath.BuildLayout computed the follow route, but nothing printed it: the cells kept
// the plain linked atlas. These cases decide what each pipe cell prints (RM_PipeAtPitMath.LeavesAtlas, CellStrokes,
// CellFittings; printed by Patch_Pipe_FollowPit in RM_PipeAtPitDraw.cs).
//
// THE RANGE: station 91's geometry (a 3x3 pit, its centre cell deeper or level) at depths 1, 2, 4, 8 and 12 notches, centre
// 0 or 4 notches deeper, crossed east-west and north-south; a 2-cell gap (the level span); flat ground; the switch off.
// PASS reading: the five cells bank-pit-pit-pit-bank leave the atlas, the dug cells' runs are darker than the bank by
// DarkenFactor, each wall carries a riser with two elbows, and the strokes join into one line from bank edge to bank edge.
// FAIL reading (the judged build): no cell leaves the atlas, so the pit run prints at bank brightness with no riser.
// LEFT OUT: the pixels on screen (the live station 91 capture decides those).
using System;
using System.Collections.Generic;
using System.Linq;
using RimMandrake.FlowWorks.Machinery;

namespace RimMandrake.FlowWorks.SelfTest
{
    internal static class PipeAtPitDrawChecks
    {
        private const float Eps = 1e-3f;

        private static void Assert(bool ok, string msg)
        {
            if (!ok) throw new Exception(msg);
        }

        private struct Site
        {
            public int W, H;
            public int[,] Depth;
            public List<PipeCellInput> Cells;
            public PipePitLayout Lay;
            public bool EastWest;
            public int D, Extra;
            // the cell k steps along the pipe (k = 0..10), crossing the pit at k = 4, 5, 6
            public (int x, int z) At(int k) => EastWest ? (k, 5) : (5, 10 - k);
        }

        /// <summary>Station 91: an 11x11 grid, a 3x3 pit at 4..6 dug d, its centre dug d + extra, one pipe row through the middle
        /// (east-west from west to east, or north-south from north to south).</summary>
        private static Site Station91(int d, int extra, bool eastWest, bool followOn = true)
        {
            var s = new Site { W = 11, H = 11, Depth = new int[11, 11], Cells = new List<PipeCellInput>(), EastWest = eastWest, D = d, Extra = extra };
            for (int x = 4; x <= 6; x++)
                for (int z = 4; z <= 6; z++)
                    s.Depth[x, z] = d;
            s.Depth[5, 5] = d + extra;
            for (int k = 0; k <= 10; k++)
            {
                var c = s.At(k);
                s.Cells.Add(new PipeCellInput(c.x, c.z));
            }
            s.Lay = RM_PipeAtPitMath.BuildLayout(s.W, s.H, s.Depth, s.Cells, followOn);
            return s;
        }

        private static IEnumerable<(int d, int extra, bool ew)> Range()
        {
            foreach (int d in new[] { 1, 2, 4, 8, 12 })
                foreach (int extra in new[] { 0, 4 })
                    foreach (bool ew in new[] { true, false })
                        yield return (d, extra, ew);
        }

        private static string Name(Site s) => $"d={s.D} extra={s.Extra} {(s.EastWest ? "E-W" : "N-S")}";

        public static void Run(Action<string, Action> Case)
        {
            Case("PipeAtPitDraw_station91_prints_to_section", PipeAtPitPrintHarness.PrintCrossing);
            Case("PipeAtPitDraw_machine_riser_excluded_from_probe", PipeAtPitPrintHarness.MachineRiserProof);

            Case("PipeAtPitDraw_station91_cells_leave_the_atlas", () =>
            {
                int n = 0;
                foreach (var (d, extra, ew) in Range())
                {
                    Site s = Station91(d, extra, ew);
                    for (int k = 0; k <= 10; k++)
                    {
                        var c = s.At(k);
                        bool want = k >= 3 && k <= 7;   // the two bank cells carry the run to the wall's edge
                        bool got = RM_PipeAtPitMath.LeavesAtlas(s.W, s.H, s.Depth, s.Lay, c.x, c.z, true);
                        Assert(got == want, $"{Name(s)} cell k={k} {c}: LeavesAtlas={got}, want {want} (the judged build printed every cell from the flat atlas)");
                        n++;
                    }
                }
                Console.WriteLine("        " + n + " cells read");
            });

            Case("PipeAtPitDraw_station91_pit_run_darker_than_bank", () =>
            {
                foreach (var (d, extra, ew) in Range())
                {
                    Site s = Station91(d, extra, ew);
                    float want = RM_PipeAtPitMath.DarkenFactor(d);
                    Assert(want < 0.8f, $"DarkenFactor({d}) = {want}: the floor run would not read darker than the bank");
                    foreach (int k in new[] { 4, 6 })
                    {
                        var c = s.At(k);
                        var runs = RM_PipeAtPitMath.CellStrokes(s.Lay, c.x, c.z).Where(t => t.Kind == PipePieceKind.Run).ToList();
                        Assert(runs.Count > 0, $"{Name(s)} pit cell {c}: no floor run printed");
                        foreach (PipeStroke t in runs)
                            Assert(Math.Abs(t.Shade - want) < 1e-4f, $"{Name(s)} pit cell {c}: floor run shade {t.Shade:0.000}, want DarkenFactor({d}) = {want:0.000}");
                    }
                    if (extra > 0)
                    {
                        var c = s.At(5);
                        var runs = RM_PipeAtPitMath.CellStrokes(s.Lay, c.x, c.z).Where(t => t.Kind == PipePieceKind.Run).ToList();
                        Assert(runs.Count > 0, $"{Name(s)} centre cell {c}: no floor run printed");
                        foreach (PipeStroke t in runs)
                            Assert(t.Shade < want - 1e-3f, $"{Name(s)} centre cell {c}: run shade {t.Shade:0.000} not darker than the outer floor {want:0.000}");
                    }
                    foreach (int k in new[] { 3, 7 })
                    {
                        var c = s.At(k);
                        foreach (PipeStroke t in RM_PipeAtPitMath.CellStrokes(s.Lay, c.x, c.z))
                            Assert(Math.Abs(t.Shade - 1f) < 1e-4f, $"{Name(s)} bank cell {c}: stroke shade {t.Shade:0.000}, want 1 (the bank pipe's own brightness)");
                    }
                }
            });

            Case("PipeAtPitDraw_station91_riser_and_elbows_at_each_wall", () =>
            {
                foreach (var (d, extra, ew) in Range())
                {
                    Site s = Station91(d, extra, ew);
                    var cells = extra > 0 ? new[] { 4, 5, 6 } : new[] { 4, 6 };
                    foreach (int k in cells)
                    {
                        var c = s.At(k);
                        var risers = RM_PipeAtPitMath.CellStrokes(s.Lay, c.x, c.z).Where(t => t.Kind == PipePieceKind.Riser).ToList();
                        int wantRisers = k == 5 ? 2 : 1;
                        Assert(risers.Count >= wantRisers, $"{Name(s)} cell k={k} {c}: {risers.Count} riser stroke(s), want at least {wantRisers}");
                        foreach (PipeStroke r in risers)
                        {
                            Assert(r.Shade < 1f, $"{Name(s)} cell {c}: riser at bank brightness");
                            Assert(r.Length > 1e-4f, $"{Name(s)} cell {c}: zero-length riser");
                        }
                        int elbows = RM_PipeAtPitMath.CellFittings(s.Lay, c.x, c.z).Count(f => f.Kind == PipeMarkKind.Elbow);
                        Assert(elbows >= 2 * wantRisers, $"{Name(s)} cell k={k} {c}: {elbows} elbow(s), want {2 * wantRisers} (one at the top and one at the foot of each wall)");
                    }
                    if (ew)
                    {
                        // over the side faces: the west wall's riser lies in [4, 4 + ww], the east wall's in [7 - ew, 7]
                        float side = RM_WallFaceMathProbe.Side(d);
                        var west = RM_PipeAtPitMath.CellStrokes(s.Lay, 4, 5).Where(t => t.Kind == PipePieceKind.Riser).ToList();
                        Assert(west.All(t => Math.Min(t.Ax, t.Bx) >= 4f - Eps && Math.Max(t.Ax, t.Bx) <= 4f + side + Eps),
                            $"{Name(s)}: west riser not over the west side face [4, {4 + side:0.000}]: " + string.Join(" ", west.Select(t => $"{t.Ax:0.000}..{t.Bx:0.000}")));
                        var east = RM_PipeAtPitMath.CellStrokes(s.Lay, 6, 5).Where(t => t.Kind == PipePieceKind.Riser).ToList();
                        Assert(east.All(t => Math.Min(t.Ax, t.Bx) >= 7f - side - Eps && Math.Max(t.Ax, t.Bx) <= 7f + Eps),
                            $"{Name(s)}: east riser not over the east side face [{7 - side:0.000}, 7]: " + string.Join(" ", east.Select(t => $"{t.Ax:0.000}..{t.Bx:0.000}")));
                    }
                }
            });

            Case("PipeAtPitDraw_station91_one_line_bank_to_bank", () =>
            {
                foreach (var (d, extra, ew) in Range())
                {
                    Site s = Station91(d, extra, ew);
                    var strokes = new List<PipeStroke>();
                    for (int k = 3; k <= 7; k++)
                    {
                        var c = s.At(k);
                        foreach (PipeStroke t in RM_PipeAtPitMath.CellStrokes(s.Lay, c.x, c.z))
                        {
                            Assert(t.Ax >= c.x - Eps && t.Ax <= c.x + 1 + Eps && t.Bx >= c.x - Eps && t.Bx <= c.x + 1 + Eps
                                && t.Az >= c.z - Eps && t.Az <= c.z + 1 + Eps && t.Bz >= c.z - Eps && t.Bz <= c.z + 1 + Eps,
                                $"{Name(s)} cell {c}: stroke {t.Ax:0.000},{t.Az:0.000}->{t.Bx:0.000},{t.Bz:0.000} leaves its own cell");
                            strokes.Add(t);
                        }
                    }
                    // the free ends are where the atlas cells meet the ribbon: the outer edges of the two bank cells, on the
                    // bank pipe's centre line
                    var ends = new List<(float x, float z)>();
                    foreach (PipeStroke t in strokes) { ends.Add((t.Ax, t.Az)); ends.Add((t.Bx, t.Bz)); }
                    var free = ends.Where(p => ends.Count(q => Math.Abs(q.x - p.x) < Eps && Math.Abs(q.z - p.z) < Eps) == 1).ToList();
                    var wantA = ew ? (3f, 5.5f) : (5.5f, 8f);
                    var wantB = ew ? (8f, 5.5f) : (5.5f, 3f);
                    bool hasA = free.Any(p => Math.Abs(p.x - wantA.Item1) < Eps && Math.Abs(p.z - wantA.Item2) < Eps);
                    bool hasB = free.Any(p => Math.Abs(p.x - wantB.Item1) < Eps && Math.Abs(p.z - wantB.Item2) < Eps);
                    Assert(free.Count == 2 && hasA && hasB,
                        $"{Name(s)}: the line through the pit has free ends " + string.Join(" ", free.Select(p => $"({p.x:0.000},{p.z:0.000})"))
                        + $", want exactly {wantA} and {wantB} (a gap or a stray piece)");
                }
            });

            Case("PipeAtPitDraw_span_level_flat_and_switch_off_keep_their_pictures", () =>
            {
                // a 2-cell gap: the pipe spans level at bank brightness, no riser
                var g = new int[11, 11];
                g[4, 5] = 4; g[5, 5] = 4;
                var cells = Enumerable.Range(0, 11).Select(x => new PipeCellInput(x, 5)).ToList();
                PipePitLayout lay = RM_PipeAtPitMath.BuildLayout(11, 11, g, cells);
                foreach (int x in new[] { 4, 5 })
                {
                    var st = RM_PipeAtPitMath.CellStrokes(lay, x, 5);
                    Assert(st.Count > 0 && st.All(t => t.Kind == PipePieceKind.Span && Math.Abs(t.Shade - 1f) < 1e-4f),
                        $"span cell {x}: want only level span strokes at shade 1, got " + string.Join(" ", st.Select(t => t.Kind + "@" + t.Shade.ToString("0.00"))));
                }
                // flat ground: every cell keeps today's atlas
                var flat = new int[11, 11];
                PipePitLayout lf = RM_PipeAtPitMath.BuildLayout(11, 11, flat, cells);
                for (int x = 0; x <= 10; x++)
                    Assert(!RM_PipeAtPitMath.LeavesAtlas(11, 11, flat, lf, x, 5, true), $"flat ground cell {x} left the atlas");
                // the switch off: the pit draws as before (the atlas)
                Site off = Station91(4, 4, true, false);
                for (int k = 0; k <= 10; k++)
                    Assert(!RM_PipeAtPitMath.LeavesAtlas(off.W, off.H, off.Depth, off.Lay, k, 5, false), $"switch off: cell {k} left the atlas");
            });
        }
    }

    /// <summary>The side face width of a drop, read from the shipped wall-face table (the riser must lie over it).</summary>
    internal static class RM_WallFaceMathProbe
    {
        public static float Side(int drop) => RimMandrake.FlowWorks.RM_WallFaceMath.SideFaceWidth(drop);
    }
}
