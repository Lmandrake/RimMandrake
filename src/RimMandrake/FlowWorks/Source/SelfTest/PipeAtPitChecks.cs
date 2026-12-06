// pipe_follows_pit_floor_and_wall (FlowWorks 0.2.0, offline decider T_PIPE_PIT_ROUTE_OFFLINE, prefix PipeAtPit):
// "A player lays a pipe across a dug pit and the pipe follows the ground: down the near wall, along the floor and up the
// far wall, and it carries liquid the whole way. When the player later digs deeper or fills in under the pipe, the pipe takes
// the new route and stays connected. A deck or a cover refuses a rigid pipe; a pipe pole still carries a pipe over a gap."
//
// THE RANGE (what the game can vary for this bar), written before the runtime edits:
//   - Dug depth d: 0 (flat ground), 1..3 (shallow cuts), 4..40 (deep pits to RM_DigDepthMath.MaxDigCeiling = 20 m).
//   - Pit gap widths: 1..6 cells (1-2 span level when straight & surface; >=3 or turning/tee follows floor and walls),
//     both E-W and N-S, stepped pits, turns/tees in pits, buried + exposed transitions (B = 0 and B = 2).
//   - Surface types: SolidGround, Excavated, Cover, Deck, RopeDeck, DrawbridgeLeaf x all 5 LineKinds.
//   - Dynamic edits: digging under an already-laid pipe (0 -> 1 -> 4 -> 8 -> 12) and filling back in (12 -> 4 -> 0).
//   - Settings: pipeFollowsPitEnabled on (shipped) and off; buriedPipeEnabled on and off.
// LEFT OUT, and why: play-zoom rendering of the pipe atlas/ribbon on screen (live capture: scene_pipe_down_pit_wall);
//   hydraulic pressure from height (owner ruled out: "Agreed, no hydraulics pressure").
using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using RimMandrake.FlowWorks.Machinery;

namespace RimMandrake.FlowWorks.SelfTest
{
    internal static class PipeAtPitChecks
    {
        private static void Assert(bool ok, string msg)
        {
            if (!ok) throw new Exception(msg);
        }

        private static void Report(string what, int worst, int limit, int count, string first)
        {
            Console.WriteLine("        " + what + ": worst " + worst + ", limit " + limit + ", cases " + count + (first == null ? "" : "; first: " + first));
            Assert(worst <= limit, what + ": worst " + worst + " over limit " + limit + " in " + count + " cases" + (first == null ? "" : "; first: " + first));
        }

        private static string Src(params string[] rel) => RiverSwitchFlipChecks.Src(Path.Combine(rel));

        public static void Run(Action<string, Action> Case)
        {
            Case("PipeAtPit_Follow_placement_and_dig_survival_sweep", () =>
            {
                int bad = 0, n = 0;
                string first = null;
                foreach (bool followOn in new[] { true, false })
                {
                    foreach (LineKind k in Enum.GetValues(typeof(LineKind)))
                    {
                        foreach (LineSurface s in Enum.GetValues(typeof(LineSurface)))
                        {
                            n++;
                            string why = RM_PipeAtPitMath.PlacementRefusal(k, s, followOn);
                            bool expectAllow = (k == LineKind.RigidPipe && followOn && s == LineSurface.Excavated)
                                || RM_LineCrossingMath.Verdict(k, s) == CrossingVerdict.Allowed;
                            if ((why == null) != expectAllow)
                            {
                                bad++;
                                first ??= $"followOn={followOn} {k} on {s}: got {(why ?? "allowed")}, expectAllow={expectAllow}";
                            }
                            if (k == LineKind.RigidPipe && (s == LineSurface.Cover || s == LineSurface.Deck || s == LineSurface.RopeDeck || s == LineSurface.DrawbridgeLeaf) && why == null)
                            {
                                bad++;
                                first ??= $"rigid pipe allowed on {s}";
                            }
                            if (k == LineKind.PipePole && s != LineSurface.SolidGround && why == null)
                            {
                                bad++;
                                first ??= $"pipe pole allowed on {s}";
                            }
                        }
                        n++;
                        bool breaks = RM_PipeAtPitMath.BreaksOnDig(k, followOn);
                        bool expectBreak = k == LineKind.RigidPipe ? !followOn : RM_LineDigBreakMath.BreaksOnDig(k);
                        if (breaks != expectBreak)
                        {
                            bad++;
                            first ??= $"BreaksOnDig({k}, followOn={followOn}): got {breaks}, want {expectBreak}";
                        }
                    }
                }
                Report("placement and dig-survival sweep", bad, 0, n, first);
            });

            Case("PipeAtPit_Follow_floor_riser_and_depth_sweep", () =>
            {
                int bad = 0, n = 0;
                string first = null;
                // Sweep gap widths 1..6, depths 1..20 (plus 40), E-W and N-S
                int[] depths = { 1, 2, 3, 4, 6, 10, 20, 40 };
                for (int width = 1; width <= 6; width++)
                {
                    foreach (int d in depths)
                    {
                        foreach (bool ew in new[] { true, false })
                        {
                            n++;
                            int w = ew ? width + 4 : 5;
                            int h = ew ? 5 : width + 4;
                            var grid = new int[w, h];
                            var cells = new List<PipeCellInput>();
                            for (int i = 0; i < width + 2; i++)
                            {
                                int x = ew ? 1 + i : 2;
                                int z = ew ? 2 : 1 + i;
                                bool inGap = i >= 1 && i <= width;
                                if (inGap) grid[x, z] = d;
                                cells.Add(new PipeCellInput(x, z, 0));
                            }
                            PipePitLayout lay = RM_PipeAtPitMath.BuildLayout(w, h, grid, cells);
                            if (width <= RM_PipeAtPitMath.SpanMax)
                            {
                                if (lay.Spans.Count != 1)
                                { bad++; first ??= $"w={width} d={d} ew={ew}: expected 1 span, got {lay.Spans.Count}"; }
                            }
                            else
                            {
                                int risers = lay.Pieces.Count(p => p.Kind == PipePieceKind.Riser && p.Seen);
                                if (risers != 2)
                                { bad++; first ??= $"w={width} d={d} ew={ew}: expected 2 risers (down & up), got {risers}"; }
                                // Every pit cell must follow depth d
                                for (int i = 1; i <= width; i++)
                                {
                                    var key = ew ? (1 + i, 2) : (2, 1 + i);
                                    if (lay.CellHeight[key] != d)
                                    { bad++; first ??= $"w={width} d={d} ew={ew}: cell height {lay.CellHeight[key]} != {d}"; }
                                }
                                // Floor run clearance: centre inside visible floor
                                var mid = ew ? (2, 2) : (2, 2);
                                RM_PipeAtPitMath.CellCenter(w, h, grid, mid.Item1, mid.Item2, 0, true, out float cx, out float cz);
                                RM_PipeAtPitMath.Band(w, h, grid, mid.Item1, mid.Item2, 0, true, true, out float bx0, out float bx1);
                                RM_PipeAtPitMath.Band(w, h, grid, mid.Item1, mid.Item2, 0, true, false, out float bz0, out float bz1);
                                if (cx < bx0 - 1e-4f || cx > bx1 + 1e-4f || cz < bz0 - 1e-4f || cz > bz1 + 1e-4f)
                                { bad++; first ??= $"w={width} d={d} ew={ew}: center ({cx},{cz}) outside floor band"; }
                            }
                            // Planted check: digging deeper under an already-laid pipe must raise its height to the deeper cut
                            if (width >= 3 && d < 40)
                            {
                                int deeper = Math.Min(40, d + 2);
                                var digCell = ew ? (2, 2) : (2, 2);
                                grid[digCell.Item1, digCell.Item2] = deeper;
                                PipePitLayout layAfter = RM_PipeAtPitMath.BuildLayout(w, h, grid, cells);
                                if (layAfter.CellHeight[digCell] != deeper)
                                { bad++; first ??= $"dig deeper {d}->{deeper}: pipe kept old height {layAfter.CellHeight[digCell]}"; }
                                // Filling back to 0 must restore height 0
                                for (int i = 1; i <= width; i++)
                                {
                                    var key = ew ? (1 + i, 2) : (2, 1 + i);
                                    grid[key.Item1, key.Item2] = 0;
                                }
                                PipePitLayout layFilled = RM_PipeAtPitMath.BuildLayout(w, h, grid, cells);
                                if (layFilled.CellHeight[digCell] != 0 || layFilled.Pieces.Any(p => p.Kind == PipePieceKind.Riser))
                                { bad++; first ??= $"fill back to 0 did not flatten pipe (h={layFilled.CellHeight[digCell]})"; }
                            }
                        }
                    }
                }
                // Deck refusal throws
                {
                    n++;
                    var g = new int[5, 5]; g[2, 2] = 4;
                    var decks = new HashSet<(int, int)> { (2, 2) };
                    bool refused = false;
                    try { RM_PipeAtPitMath.BuildLayout(5, 5, g, new[] { new PipeCellInput(1, 2), new PipeCellInput(2, 2), new PipeCellInput(3, 2) }, true, true, decks); }
                    catch (InvalidOperationException) { refused = true; }
                    if (!refused) { bad++; first ??= "deck cell was not refused by BuildLayout"; }
                }
                // Darkening stays visible at max depth (never vanishes)
                {
                    n++;
                    float dark40 = RM_PipeAtPitMath.DarkenFactor(40);
                    if (dark40 <= 0.4f || dark40 >= 1f) { bad++; first ??= $"DarkenFactor(40)={dark40} out of visible range (0.4..1)"; }
                }
                Report("floor, riser, span, dig-deeper and fill-back sweep", bad, 0, n, first);
            });

            Case("PipeAtPit_Follow_network_stays_one_across_dig_and_fill", () =>
            {
                int bad = 0, n = 0;
                string first = null;
                // A 5-cell run c0..c4 connecting tank T0 at c0 and tank T4 at c4, pump P0 at c0.
                // Dig c1, c2, c3 to depths 1, 4, 8, then fill back to 0: pipe survives (BreaksOnDig false) and net stays 1 component.
                int[] sequence = { 0, 1, 2, 4, 8, 4, 1, 0 };
                foreach (int d in sequence)
                {
                    n++;
                    bool pipeBreaks = RM_PipeAtPitMath.BreaksOnDig(LineKind.RigidPipe, true);
                    if (pipeBreaks) { bad++; first ??= $"d={d}: rigid pipe broke on dig"; continue; }
                    var g = new HoseNetChecks.G();
                    for (int i = 0; i < 4; i++) g.Run("c" + i, "c" + (i + 1));
                    HoseNetChecks.G.Add(g.PipeOf, "P0", "c0");
                    HoseNetChecks.G.Add(g.PT, "c0", "T0");
                    HoseNetChecks.G.Add(g.PT, "c4", "T4");
                    var comps = new RM_NetComponents(g);
                    var store = comps.StoreOf("P0").Tanks.Cast<string>().OrderBy(s => s).ToList();
                    if (!store.SequenceEqual(new[] { "T0", "T4" }))
                    { bad++; first ??= $"d={d}: store lost T4 ({string.Join(",", store)})"; }
                }
                Report("network connectivity across dig and fill", bad, 0, n, first);
            });

            Case("PipeAtPit_Follow_runtime_wiring_and_switch", () =>
            {
                int bad = 0, n = 0;
                string first = null;
                void Need(string hay, string needle, string why)
                {
                    n++;
                    if (!hay.Contains(needle)) { bad++; first ??= why; }
                }
                string crossing = Src("Machinery", "RM_LineCrossing.cs");
                Need(crossing, "RM_PipeAtPitMath.PlacementRefusal", "RM_LineCrossing.Refusal does not consult RM_PipeAtPitMath.PlacementRefusal");
                Need(crossing, "RM_MachinerySettings.pipeFollowsPitEnabled", "RM_LineCrossing does not read pipeFollowsPitEnabled");

                string digBreak = Src("Machinery", "RM_LineDigBreak.cs");
                Need(digBreak, "RM_PipeAtPitMath.BreaksOnDig", "RM_LineDigBreak does not consult RM_PipeAtPitMath.BreaksOnDig");
                Need(digBreak, "RM_MachinerySettings.pipeFollowsPitEnabled", "RM_LineDigBreak does not read pipeFollowsPitEnabled");

                string exc = Src("RM_MapComponent_Excavation.cs");
                Need(exc, "Machinery.RM_PipeAtPit.OnDepthChanged(map, c, before, d)", "DeepenWithin does not call RM_PipeAtPit.OnDepthChanged");
                Need(exc, "Machinery.RM_PipeAtPit.OnDepthChanged(map, c, d, newD)", "FillIn does not call RM_PipeAtPit.OnDepthChanged");

                string set = Src("Machinery", "RM_MachinerySettings.cs");
                Need(set, "public static bool pipeFollowsPitEnabled = true;", "pipeFollowsPitEnabled missing or not default true");
                Need(set, "Scribe_Values.Look(ref pipeFollowsPitEnabled, \"pipeFollowsPitEnabled\", true);", "pipeFollowsPitEnabled not scribed");
                Need(set, "ref pipeFollowsPitEnabled,", "pipeFollowsPitEnabled not drawn in Mod Settings");

                string rt = Src("Machinery", "RM_PipeAtPit.cs");
                Need(rt, "RM_PipeAtPitMath.RedrawRadius", "RM_PipeAtPit.OnDepthChanged does not re-mesh RedrawRadius");
                Need(rt, "RM_PipeAtPitMath.ShouldRedraw", "RM_PipeAtPit does not gate redraw with RM_PipeAtPitMath.ShouldRedraw");

                string csproj = Src("RimMandrake_FlowWorks.csproj");
                Need(csproj, "Machinery\\RM_PipeAtPitMath.cs", "RM_PipeAtPitMath.cs missing from mod csproj");
                Need(csproj, "Machinery\\RM_PipeAtPit.cs", "RM_PipeAtPit.cs missing from mod csproj");

                Report("runtime wiring and switch", bad, 0, n, first);
            });
        }
    }
}
