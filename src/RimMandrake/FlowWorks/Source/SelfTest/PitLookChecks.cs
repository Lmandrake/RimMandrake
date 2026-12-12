// pit_depth_reads_beside_pawn (FlowWorks 0.2.0, offline decider T_PIT_LOOK_OFFLINE, prefix PitLook):
// "Deeper pits show taller walls, deeper shade, and less visible floor while liquid and a trapped pawn stay readable;
// equal drops produce equal wall heights inside nested cuts ('pit within a pit') and outside; and the edge line is a
// single thin black line of even width."
//
// THE RANGE (what the game can vary for this bar), written before runtime wiring:
//   - Depths: 1..40 notches (0.5 m .. 20 m).
//   - Nested cuts: outer depths 1..12 notches x inner drops 1..12 notches (compared against ground drop 0..drop).
//   - All 4 cardinal edges (N/S/E/W) for uniform single-sided edge line width.
// LEFT OUT, and why: play-zoom screenshot aesthetics alongside pawn sprites (live scene scene_pit_depth_look).
using System;
using System.IO;

namespace RimMandrake.FlowWorks.SelfTest
{
    internal static class PitLookChecks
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

        public static void Run(Action<string, Action> Case)
        {
            Case("PitLook_depth_nested_walls_and_edge_sweep", () =>
            {
                int bad = 0, n = 0;
                string first = null;
                void Need(bool ok, string why) { n++; if (!ok) { bad++; first ??= why; } }

                // Monotonic wall height, shade, and shrinking visible floor across depths 1..20 notches (0.5m..10m)
                float prevH = 0f, prevShade = 0f, prevFloor = 1.01f;
                for (int d = 1; d <= 20; d++)
                {
                    float h = RM_PitLookMath.WallHeightForDrop(d);
                    float sh = RM_PitLookMath.FloorShadeForDepth(d);
                    float fl = RM_PitLookMath.VisibleFloorFraction(d, 0, 0, 0, 0f);
                    Need(h > prevH && h <= RM_PitLookMath.MaxWallHeight, $"d={d}: wall height {h} not strictly rising (prev {prevH})");
                    Need(sh > prevShade && sh <= RM_PitLookMath.MaxFloorShade, $"d={d}: shade {sh} not strictly rising or unreadable");
                    Need(fl < prevFloor && fl > 0.08f, $"d={d}: visible floor {fl} not shrinking or unreadable (prev {prevFloor})");
                    prevH = h; prevShade = sh; prevFloor = fl;
                }

                // Equal drops produce EQUAL wall heights & side widths inside nested cuts and from ground: the walls layer's one plan
                // (RM_PitReliefMath.PlanStep), its corner pieces included
                for (int outer = 1; outer <= 12; outer++)
                for (int drop = 1; drop <= 12; drop++)
                {
                    var fromGround = RM_PitReliefMath.PlanStep(drop, 0, 0, 0, 0, 0, 0, 0f);
                    var nested = RM_PitReliefMath.PlanStep(outer + drop, outer, outer, outer, outer, outer, outer, 0f);
                    Need(Math.Abs(fromGround.T - nested.T) < 1e-6f && Math.Abs(fromGround.L - nested.L) < 1e-6f && Math.Abs(fromGround.R - nested.R) < 1e-6f,
                        $"outer={outer} drop={drop}: nested walls ({nested.T},{nested.L},{nested.R}) != ground walls ({fromGround.T},{fromGround.L},{fromGround.R})");
                    var cornerGround = RM_PitReliefMath.PlanStep(drop, drop, drop, drop, drop, 0, 0, 0f);
                    var cornerNested = RM_PitReliefMath.PlanStep(outer + drop, outer + drop, outer + drop, outer + drop, outer + drop, outer, outer, 0f);
                    Need(Math.Abs(cornerGround.CnwW - cornerNested.CnwW) < 1e-6f && Math.Abs(cornerGround.CnwH - cornerNested.CnwH) < 1e-6f
                        && Math.Abs(cornerGround.CnwH - RM_PitLookMath.WallHeightForDrop(drop)) < 1e-6f,
                        $"outer={outer} drop={drop}: nested corner piece ({cornerNested.CnwW},{cornerNested.CnwH}) != ground ({cornerGround.CnwW},{cornerGround.CnwH})");
                }

                // Uniform edge line width: single-sided (deeper owns it, shallower draws 0), identical across all drops
                for (int d = 1; d <= 16; d++)
                {
                    float deepEdge = RM_PitLookMath.EdgeLineWidth(d, 0);
                    float shallowEdge = RM_PitLookMath.EdgeLineWidth(0, d);
                    float sameEdge = RM_PitLookMath.EdgeLineWidth(d, d);
                    Need(Math.Abs(deepEdge - RM_PitLookMath.UniformEdgeLineWidth) < 1e-6f && shallowEdge == 0f && sameEdge == 0f,
                        $"d={d}: edge widths deep={deepEdge} shallow={shallowEdge} same={sameEdge}");
                }

                Report("pit depth wall/shade/floor monotonicity, nested equal-drop walls, and uniform edge line", bad, 0, n, first);
            });

            Case("PitLook_runtime_wiring", () =>
            {
                int bad = 0, n = 0;
                string first = null;
                void Need(bool ok, string why) { n++; if (!ok) { bad++; first ??= why; } }

                string walls = RiverSwitchFlipChecks.Src(Path.Combine("Superdeep", "RM_ExcavationWalls.cs"));
                Need(walls.Contains("RM_PitReliefMath.PlanStep(d, north, south, west, east, nw, ne, lv)"), "RM_ExcavationWalls does not draw from RM_PitReliefMath.PlanStep");
                Need(walls.Contains("ProofPitDepthLook"), "RM_ExcavationWalls missing ProofPitDepthLook");

                string csproj = RiverSwitchFlipChecks.Src("RimMandrake_FlowWorks.csproj");
                Need(csproj.Contains("RM_PitLookMath.cs"), "RM_PitLookMath.cs missing from mod csproj");

                Report("pit look runtime wiring", bad, 0, n, first);
            });
        }
    }
}
