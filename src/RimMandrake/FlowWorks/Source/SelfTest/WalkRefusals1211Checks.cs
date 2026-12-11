// The offline half of the five sealed refusals of live look LOOK-FlowWorks-live_game-1-805b2d (judged 271b7ad9f27,
// 2026-12-11); the live half is northstar/live_walk_refusals_1211.py on the staged walk.
//   one_still_surface / fill_level_legible / inv_looks: the pit walls layer draws its sub-meshes in render-queue order, so the
//     water sheet lies over the floor shade in every section whatever square came first (RM_SubMeshOrderMath).
//   tank_side_shows_fill_and_liquid: every stored liquid's fill reads apart from the empty glass (RM_TankGaugeMath.FillContrast
//     against the liquids' own colours in Defs/LiquidTypes/LiquidDefs/RM_LiquidDefRegistry.xml).
//   hidden_body_shows_still_sign: the realtime gate that hides a pawn under an opaque liquid keeps her silhouette data
//     (RM_SubmergeDraw.KeepSilhouette), so vanilla's far-zoom silhouette pass never reads a null graphic.
// THE RANGE: every order in which a section's cells can first ask for the walls layer's materials (all permutations of the
// layer's queues, with repeats); every liquid in the registry that has a colour; both gauge kinds.
using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Text.RegularExpressions;
using RimMandrake.FlowWorks.Machinery;

namespace RimMandrake.FlowWorks.SelfTest
{
    internal static class WalkRefusals1211Checks
    {
        private static void Assert(bool ok, string msg)
        {
            if (!ok) throw new Exception(msg);
        }

        // RM_FaceMaterial's queues: face, shade, detail, outline, ash, soot, tint, debris, under-sheet, sheet
        private static readonly int[] Queues = { 2440, 2441, 2442, 2443, 2444, 2445, 2446, 2447, 2448, 2449 };

        private static IEnumerable<int[]> Permutations(int[] items, int k)
        {
            if (k == items.Length)
            {
                yield return (int[])items.Clone();
                yield break;
            }
            for (int i = k; i < items.Length; i++)
            {
                (items[k], items[i]) = (items[i], items[k]);
                foreach (int[] p in Permutations(items, k + 1)) yield return p;
                (items[k], items[i]) = (items[i], items[k]);
            }
        }

        public static void Run(Action<string, Action> Case)
        {
            Case("WalkRefusals1211_submesh_order_follows_queue", () =>
            {
                int n = 0;
                // every first-ask order of six of the layer's materials (720), and of the sheet's own three (face, tint, sheet)
                foreach (int[] p in Permutations(new[] { 2449, 2446, 2440, 2443, 2448, 2441 }, 0))
                {
                    int[] order = RM_SubMeshOrderMath.ByQueue(p);
                    var drawn = new List<int>();
                    foreach (int i in order) drawn.Add(p[i]);
                    Assert(RM_SubMeshOrderMath.InQueueOrder(drawn), "not in queue order: " + string.Join(",", p) + " -> " + string.Join(",", drawn));
                    Assert(drawn.IndexOf(2446) < drawn.IndexOf(2449), "the floor shade (2446) drawn after the sheet (2449) for " + string.Join(",", p));
                    n++;
                }
                // the judge's two sections: wet square first (sheet made before shade) and dry square first
                int[] wetFirst = { 2440, 2449, 2446 }, dryFirst = { 2440, 2446, 2449 };
                var a = new List<int>(); foreach (int i in RM_SubMeshOrderMath.ByQueue(wetFirst)) a.Add(wetFirst[i]);
                var b = new List<int>(); foreach (int i in RM_SubMeshOrderMath.ByQueue(dryFirst)) b.Add(dryFirst[i]);
                Assert(string.Join(",", a) == string.Join(",", b), "wet-first and dry-first sections draw in different orders: " + string.Join(",", a) + " / " + string.Join(",", b));
                // equal queues keep their order (two face materials of two grounds)
                int[] eq = { 2440, 2449, 2440, 2446 };
                int[] eo = RM_SubMeshOrderMath.ByQueue(eq);
                Assert(eo[0] == 0 && eo[1] == 2, "equal queues reordered: " + string.Join(",", eo));
                foreach (int q in Queues) Assert(q > 0, "queue");
                string walls = RiverSwitchFlipChecks.Src(Path.Combine("Superdeep", "RM_ExcavationWalls.cs"));
                Assert(Regex.IsMatch(walls, @"OrderSubMeshesByQueue\(\); FinalizeMesh\(MeshParts\.All\); \} private readonly"),
                    "SectionLayer_RMExcavationWalls.Regenerate does not order its sub-meshes by queue just before it finalizes them");
                string csproj = RiverSwitchFlipChecks.Src("RimMandrake_FlowWorks.csproj");
                Assert(csproj.Contains("Superdeep\\RM_SubMeshOrderMath.cs"), "RM_SubMeshOrderMath.cs missing from the mod csproj");
                Console.WriteLine("        sub-mesh order: " + n + " first-ask orders, all drawn in queue order, shade under sheet");
            });

            Case("WalkRefusals1211_tank_fill_reads_against_glass", () =>
            {
                string reg = File.ReadAllText(Path.Combine(Path.GetDirectoryName(RiverSwitchFlipChecks.SrcPath("RimMandrake_FlowWorks.csproj")),
                    "..", "Defs", "LiquidTypes", "LiquidDefs", "RM_LiquidDefRegistry.xml"));
                int n = 0, bad = 0;
                string first = null;
                float worst = 9f;
                string worstName = null;
                foreach (Match m in Regex.Matches(reg, @"<defName>(\w+)</defName>(?:(?!</LiquidDef>).)*?<color>\(([^)]*)\)</color>", RegexOptions.Singleline))
                {
                    string[] c = m.Groups[2].Value.Split(',');
                    float r = float.Parse(c[0], CultureInfo.InvariantCulture), g = float.Parse(c[1], CultureInfo.InvariantCulture),
                        b = float.Parse(c[2], CultureInfo.InvariantCulture);
                    float a = c.Length > 3 ? float.Parse(c[3], CultureInfo.InvariantCulture) : 1f;
                    float r0 = r, g0 = g, b0 = b;
                    RM_TankGaugeMath.FillShown(ref r, ref g, ref b, a);
                    float k = RM_TankGaugeMath.FillContrast(r, g, b, a);
                    var q = RM_TankGaugeMath.Compute(true, "Scrapper", 80000, 160000, r0, g0, b0, a);
                    if (Math.Abs(q.R - r) > 1e-5f || Math.Abs(q.G - g) > 1e-5f || Math.Abs(q.B - b) > 1e-5f)
                    {
                        bad++;
                        first ??= m.Groups[1].Value + ": the gauge draws (" + q.R + "," + q.G + "," + q.B + "), not the shown fill";
                    }
                    if (RM_TankGaugeMath.FillContrast(r0, g0, b0, a) >= RM_TankGaugeMath.MinFillContrast && (r != r0 || g != g0 || b != b0))
                    {
                        bad++;
                        first ??= m.Groups[1].Value + ": a liquid that already reads apart was recoloured";
                    }
                    n++;
                    if (k < worst) { worst = k; worstName = m.Groups[1].Value; }
                    if (k < RM_TankGaugeMath.MinFillContrast) { bad++; first ??= m.Groups[1].Value + " " + k.ToString("0.000", CultureInfo.InvariantCulture); }
                }
                Assert(n >= 4, "read only " + n + " liquid colours from RM_LiquidDefRegistry.xml");
                foreach (string want in new[] { "RM_Liquid_FreshWater", "RM_Liquid_Tar", "RM_Liquid_Chemfuel", "RM_Liquid_SlimeGreen" })
                {
                    Assert(reg.Contains("<defName>" + want + "</defName>"), want + " not in the registry");
                }
                Console.WriteLine("        tank glass: " + n + " liquids, least contrast " + worst.ToString("0.000", CultureInfo.InvariantCulture)
                    + " (" + worstName + "), limit " + RM_TankGaugeMath.MinFillContrast.ToString("0.00", CultureInfo.InvariantCulture));
                Assert(bad == 0, bad + " liquid(s) read like the empty glass; first: " + first);
                string tank = RiverSwitchFlipChecks.Src(Path.Combine("LiquidTypes", "Building_LiquidTank.cs"));
                Assert(Regex.IsMatch(tank, @"gaugeFrameMat \?\?= SolidColorMaterials\.SimpleSolidColorMaterial\(new Color\(Machinery\.RM_TankGaugeMath\.GlassR, Machinery\.RM_TankGaugeMath\.GlassG, Machinery\.RM_TankGaugeMath\.GlassB, Machinery\.RM_TankGaugeMath\.GlassA\)\)"),
                    "Building_LiquidTank's empty glass is not RM_TankGaugeMath's glass colour");
            });

            Case("WalkRefusals1211_hidden_pawn_keeps_silhouette", () =>
            {
                string sub = RiverSwitchFlipChecks.Src(Path.Combine("Superdeep", "RM_SubmergeDraw.cs"));
                Assert(Regex.IsMatch(sub, @"if \(v == RealtimeVerdict\.Hidden\) \{.*?if \(t is Pawn hidden\) \{ KeepSilhouette\(hidden, t\.DrawPos\); \} return false;"),
                    "the realtime gate hides a pawn without keeping her silhouette data (BeginRealtime -> KeepSilhouette)");
                Assert(sub.Contains("AccessTools.Method(typeof(PawnRenderer), \"SetSilhouetteData\")"), "KeepSilhouette does not set vanilla's silhouette data");
            });
        }
    }
}
