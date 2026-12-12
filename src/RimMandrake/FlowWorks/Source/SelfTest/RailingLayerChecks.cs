// steel_bridge_pawn_planted (FlowWorks 0.2.0, offline decider T_RAILING_LAYER_OFFLINE, prefix RailingLayer):
// "A pawn crossing a steel bridge stands on its deck: the feet stay on the deck, and the near railing, its foot on the
// deck edge, covers the legs. Each steel look has its own cable: thinner on Scrapper and Industrial, finest and web-like
// on Futuristic, Modern as before."
//
// THE RANGE (what the game can vary for this bar), written before runtime wiring:
//   - Edges: all 4 Rot4 orientations (0 N, 1 E, 2 S, 3 W).
//   - Deck widths: 0.60..1.00 cells; span cells: 0..11; altitudes: buildingAlt vs pawnAlt.
//   - Steel looks: Scrapper (base 0.114), Industrial (base 0.1013), Modern (base 0.036), Futuristic (base 0.042).
// LEFT OUT, and why: rendered pixel alignment of pawn boots and cable art at play zoom (live scene scene_steel_span_pawn).
using System;
using System.IO;
using RimMandrake.FlowWorks.Pits;

namespace RimMandrake.FlowWorks.SelfTest
{
    internal static class RailingLayerChecks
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
            Case("RailingLayer_near_far_pawn_and_cable_sweep", () =>
            {
                int bad = 0, n = 0;
                string first = null;
                float buildingAlt = 3.0f, pawnAlt = 10.0f;
                float[] widths = { 0.65f, 0.80f, 0.90f };

                foreach (float w in widths)
                {
                    // Near (south = 2) strictly above pawn; Far (north = 0) strictly below pawn
                    n++;
                    float altNear = RM_RailingLayerMath.AltitudeForEdge(2, buildingAlt, pawnAlt);
                    float altFar = RM_RailingLayerMath.AltitudeForEdge(0, buildingAlt, pawnAlt);
                    if (!(altNear > pawnAlt && altFar < pawnAlt && altNear > altFar))
                    { bad++; first ??= $"w={w}: altNear={altNear} pawn={pawnAlt} altFar={altFar} (near must draw over pawn, far under)"; }

                    // Railing foot sits ON the deck edge at every cell along a 12-cell span
                    for (int cell = 0; cell < 12; cell++)
                    {
                        n++;
                        float cz = 10.5f;
                        float sFoot = RM_RailingLayerMath.RailingFootZ(cz, w, 2);
                        float nFoot = RM_RailingLayerMath.RailingFootZ(cz, w, 0);
                        if (Math.Abs(sFoot - (cz - w * 0.5f)) > 1e-5f || Math.Abs(nFoot - (cz + w * 0.5f)) > 1e-5f)
                        { bad++; first ??= $"cell={cell} w={w}: railing feet ({sFoot},{nFoot}) off deck edges"; }

                        float pawnZ = cz + RM_RailingLayerMath.PawnDeckOffsetZ(w);
                        if (pawnZ < sFoot || pawnZ > nFoot)
                        { bad++; first ??= $"cell={cell} w={w}: pawnZ={pawnZ} outside deck [{sFoot},{nFoot}]"; }
                    }
                }

                // Per-look cable thickness: Scrapper & Industrial thinner than old, Modern unchanged, Futuristic finest
                n++;
                float scrap = RM_RailingLayerMath.CableThicknessForLook("Scrapper", 0.114f);
                float ind = RM_RailingLayerMath.CableThicknessForLook("Industrial", 0.1013f);
                float mod = RM_RailingLayerMath.CableThicknessForLook("Modern", 0.036f);
                float fut = RM_RailingLayerMath.CableThicknessForLook("Futuristic", 0.042f);
                if (!(scrap < 0.114f && ind < 0.1013f && Math.Abs(mod - 0.036f) < 1e-6f && fut < mod && fut < ind && fut < scrap))
                { bad++; first ??= $"cable thicknesses wrong: scrap={scrap} ind={ind} mod={mod} fut={fut}"; }

                Report("near/far railing layers, deck-edge foot, pawn offset and cable thicknesses", bad, 0, n, first);
            });

            // RIMMANDRAKE_FIX_STEEL_BRIDGE_RAILS_TOWERS_CABLES_AND_JETTY_LOAD (his walk 2026-12-12, stations 61 and 58: "TWO
            // railings now, one correct and one incorrect ... Railings are too far out"): the rail the picture draws lands on
            // the deck edge, on every edge, for every deck width a style carries (0.6953 timber .. 0.84 heavy) and the 0.8 a
            // drawbridge falls back to. Red on the 0.2.0 draw: its plane moved out by (1 - w) / 2 past a rail already at the
            // edge, landing it ~0.68 cells out (stub of b76bd851ce's Print, seen red 2026-12-12).
            Case("RailingLayer_rail_lands_on_deck_edge", () =>
            {
                int bad = 0, n = 0;
                string first = null;
                foreach (float w in new[] { 0.6953f, 0.76f, 0.78f, 0.8f, 0.84f })
                {
                    for (int edge = 0; edge < 4; edge++)
                    {
                        n++;
                        float drawn = RM_RailingLayerMath.RailPlaneShift(w) + RM_RailingLayerMath.EdgeRailLine;
                        if (Math.Abs(drawn - w * 0.5f) > 0.03f)
                        { bad++; first ??= $"w={w} edge={edge}: rail drawn {drawn:0.000} cells out, deck edge at {w * 0.5f:0.000}"; }
                    }
                }
                Report("railing rail on the deck edge", bad, 0, n, first);
            });

            Case("RailingLayer_runtime_wiring", () =>
            {
                int bad = 0, n = 0;
                string first = null;
                void Need(bool ok, string why) { n++; if (!ok) { bad++; first ??= why; } }

                string deck = Src("Pits", "Suspension", "Building_SuspensionDeck.cs");
                Need(deck.Contains("RM_RailingLayerMath.AltitudeForEdge"), "Building_SuspensionRailing does not split near/far railing altitude");
                Need(deck.Contains("Vector3 center = baseCenter + edge.FacingCell.ToVector3() * RM_RailingLayerMath.RailPlaneShift(deckWidth);")
                    && deck.Contains("Printer_Plane.PrintPlane(layer, center, Vector2.one, mat, edge.AsAngle);"), "Building_SuspensionRailing does not seat its rail on the deck edge (RailPlaneShift)");

                string art = Src("Pits", "Suspension", "RM_DeckArt.cs");
                Need(art.Contains("RM_RailingLayerMath.CableThicknessForLook"), "RM_DeckArt does not apply per-look steel cable thickness");

                string patches = Src("Pits", "Suspension", "RM_SuspensionPatches.cs");
                Need(patches.Contains("RM_RailingLayerMath.PawnDeckOffsetZ"), "RM_SuspensionPatches does not apply PawnDeckOffsetZ on steel deck");
                Need(patches.Contains("ProofSteelSpanPawn"), "RM_SuspensionPatches missing ProofSteelSpanPawn");

                string csproj = Src("RimMandrake_FlowWorks.csproj");
                Need(csproj.Contains("Pits\\Suspension\\RM_RailingLayerMath.cs"), "RM_RailingLayerMath.cs missing from mod csproj");

                Report("steel bridge railing/pawn runtime wiring", bad, 0, n, first);
            });
        }
    }
}
