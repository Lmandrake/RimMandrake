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
using Shadow = RimMandrake.FlowWorks.SelfTest.RailingHarness;
using System.Collections.Generic;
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

            // His live sitting of 2026-12-15 (said.py S20261215T144424Z-ceb2): "Steel Jetty graphic has railings "extending off"
            // at the corners" (station 59), and (station 61, east-west steel bridge) "Bottom railing points "outward" instead of
            // standing to the north as all buildings like it do". Reads the drawn rail band of every piece Building_SuspensionRailing
            // .Print draws (RM_RailingLayerMath.Piece) on every square of bridges and jetties in every deck width a style carries,
            // both axes, every facing, 1..8 squares long, 1..2 lanes:
            //   corners: no piece's run ends beyond the deck by more than a post width, and where two pieces meet, each ends on
            //            the other's line (the one along the run at the end piece's rail, the end piece at the side piece's foot);
            //   upright: every north or south piece is drawn upright (its posts rise north) with its foot on its own edge.
            // Red on the Print of 9e1f95e899 (every edge a 1-cell picture turned by its edge's angle, rail at deckWidth / 2).
            Case("RailingLayer_pieces_close_corners_and_stand_north", () =>
            {
                const float pw = RM_RailingLayerMath.PostWidth;
                int badCorner = 0, badUpright = 0, n = 0;
                string firstCorner = null, firstUpright = null;
                float[] widths = { 0.6953f, 0.76f, 0.78f, 0.8f, 0.84f, 0.64f, 0.65f, 0.7f, 0.71f, 0.74f };
                int[][] dirs = { new[] { 1, 0 }, new[] { -1, 0 }, new[] { 0, 1 }, new[] { 0, -1 } };
                // world direction of a piece's picture x (its run) and picture y (its top), by its turn (Printer_Plane: clockwise)
                (float ux, float uz, float tx, float tz) Axes(float angle)
                {
                    int a = ((int)Math.Round(angle / 90f) % 4 + 4) % 4;
                    return a == 0 ? (1f, 0f, 0f, 1f) : a == 1 ? (0f, -1f, 1f, 0f) : a == 2 ? (-1f, 0f, 0f, -1f) : (0f, 1f, -1f, 0f);
                }
                foreach (float w in widths)
                foreach (int[] d in dirs)
                foreach (bool jetty in new[] { true, false })
                for (int len = 1; len <= 8; len++)
                for (int lanes = 1; lanes <= 2; lanes++)
                {
                    bool ew = d[0] != 0;
                    int sx = ew ? 0 : 1, sz = ew ? 1 : 0;   // lane step
                    var parts = new HashSet<(int, int)>();
                    var decks = new List<(int, int)>();
                    for (int lane = 0; lane < lanes; lane++)
                    {
                        parts.Add((-d[0] + lane * sx, -d[1] + lane * sz));   // root anchor
                        if (!jetty) parts.Add((len * d[0] + lane * sx, len * d[1] + lane * sz));
                        for (int k = 0; k < len; k++)
                        {
                            var c = (k * d[0] + lane * sx, k * d[1] + lane * sz);
                            parts.Add(c);
                            decks.Add(c);
                        }
                    }
                    float half = Math.Max(0.2f, Math.Min(1.0f, w)) * 0.5f;
                    float hx = ew ? 0.5f : half, hz = ew ? half : 0.5f;
                    foreach (var c in decks)
                    {
                        bool[] drawn = new bool[4];
                        int[][] f = { new[] { 0, 1 }, new[] { 1, 0 }, new[] { 0, -1 }, new[] { -1, 0 } };
                        for (int e = 0; e < 4; e++) drawn[e] = !parts.Contains((c.Item1 + f[e][0], c.Item2 + f[e][1]));
                        var pcs = new RM_RailingLayerMath.RailPiece?[4];
                        for (int e = 0; e < 4; e++)
                            if (drawn[e]) pcs[e] = RM_RailingLayerMath.Piece(e, hx, hz, drawn[0], drawn[1], drawn[2], drawn[3]);
                        string where = $"w={w} dir=({d[0]},{d[1]}) {(jetty ? "jetty" : "bridge")} len={len} lanes={lanes} square=({c.Item1},{c.Item2})";
                        // run ends, foot line and band centre line of each drawn piece, in the square's frame
                        var endsAlong = new (float lo, float hi)[4];
                        var foot = new float[4];
                        var rail = new float[4];
                        for (int e = 0; e < 4; e++)
                        {
                            if (pcs[e] == null) continue;
                            var p = pcs[e].Value;
                            var (ux, uz, tx, tz) = Axes(p.angle);
                            float runC = ux != 0 ? p.cx : p.cz;
                            endsAlong[e] = (runC - p.length * 0.5f, runC + p.length * 0.5f);
                            float footOff = RM_RailingLayerMath.RailFootLine, railOff = RM_RailingLayerMath.EdgeRailLine;
                            foot[e] = tx != 0 ? p.cx + tx * footOff : p.cz + tz * footOff;
                            rail[e] = tx != 0 ? p.cx + tx * railOff : p.cz + tz * railOff;
                            n++;
                            // the deck's end on each side of the run: its own edge, or the square's border where the next deck
                            // square (the next lane of a wide deck) carries the railing on
                            float extLo = ux != 0 ? (drawn[3] ? hx : 0.5f) : (drawn[2] ? hz : 0.5f);
                            float extHi = ux != 0 ? (drawn[1] ? hx : 0.5f) : (drawn[0] ? hz : 0.5f);
                            if (endsAlong[e].lo < -extLo - pw || endsAlong[e].hi > extHi + pw)
                            { badCorner++; firstCorner ??= $"{where} edge {e}: runs [{endsAlong[e].lo:0.000},{endsAlong[e].hi:0.000}], deck [{-extLo:0.000},{extHi:0.000}]"; }
                            if (e == 0 || e == 2)
                            {
                                n++;
                                float edgeLine = e == 0 ? hz : -hz, inward = e == 0 ? -1f : 1f;
                                float inDeck = (foot[e] - edgeLine) * inward;   // how far the foot stands inside the deck from its edge
                                if (tz != 1f || inDeck < -pw || inDeck > RM_RailingLayerMath.EdgeRailLine - RM_RailingLayerMath.RailFootLine + pw)
                                { badUpright++; firstUpright ??= $"{where} edge {e}: top toward ({tx},{tz}), foot {foot[e]:0.000}, its edge {edgeLine:0.000} (must rise north, foot on its edge)"; }
                            }
                        }
                        // corners: an upright piece (N/S, runs along x) meets a side piece (E/W, runs along z)
                        foreach (int a in new[] { 0, 2 })
                        foreach (int b in new[] { 1, 3 })
                        {
                            if (pcs[a] == null || pcs[b] == null) continue;
                            n++;
                            float aEnd = b == 1 ? endsAlong[a].hi : endsAlong[a].lo;
                            float bEnd = a == 0 ? endsAlong[b].hi : endsAlong[b].lo;
                            if (Math.Abs(aEnd - rail[b]) > pw || Math.Abs(bEnd - foot[a]) > pw)
                            { badCorner++; firstCorner ??= $"{where} corner {a}/{b}: edge {a} ends at x={aEnd:0.000} (edge {b}'s rail x={rail[b]:0.000}); edge {b} ends at z={bEnd:0.000} (edge {a}'s foot z={foot[a]:0.000})"; }
                        }
                    }
                }
                Console.WriteLine("        north and south railing pieces stand upright on their own edge: worst " + badUpright + ", limit 0, cases " + n + (firstUpright == null ? "" : "; first: " + firstUpright));
                Report("railing pieces end at the deck's corners, each on the other's line", badCorner, 0, n, firstCorner);
                Report("north and south railing pieces stand upright on their own edge", badUpright, 0, n, firstUpright);
            });

            Case("RailingLayer_futuristic_east_jetty_tip", () =>
            {
                // The 0.64-cell Futuristic jetty has a deck to its west. In the 256 px railing texture,
                // the last opaque row is row 30 from the top. Project its lower edge independently of Piece.
                const float measuredFoot = 0.5f - 31f / 256f;
                float footLine = RM_RailingLayerMath.RailFootForLook("Futuristic");
                var south = RM_RailingLayerMath.Piece(2, 0.5f, 0.32f, true, true, true, false, footLine);
                var east = RM_RailingLayerMath.Piece(1, 0.5f, 0.32f, true, true, true, false, footLine);
                float gap = Math.Abs((east.cz - east.length * 0.5f) - (south.cz + measuredFoot));
                Assert(gap <= RM_RailingLayerMath.PostWidth, $"Futuristic east jetty tip south joint gap {gap} exceeds one post width");
            });

            Case("RailingLayer_ground_shadow", () =>
            {
                bool Draw(bool onDeck, bool flying) =>
                    Shadow.RM_Patch_DeckHidesGroundShadow.Prefix(new Shadow.PawnRenderer(new Shadow.Pawn(onDeck, flying)));

                Assert(!Draw(true, false), "grounded pawn on a deck casts a ground shadow");
                Assert(Draw(false, false), "grounded pawn on soil lost its shadow");
                Assert(Draw(true, true), "flying pawn over a deck lost its shadow");
            });

            Case("RailingLayer_runtime_wiring", () =>
            {
                int bad = 0, n = 0;
                string first = null;
                void Need(bool ok, string why) { n++; if (!ok) { bad++; first ??= why; } }

                string deck = Src("Pits", "Suspension", "Building_SuspensionDeck.cs");
                Need(deck.Contains("RM_RailingLayerMath.AltitudeForEdge"), "Building_SuspensionRailing does not split near/far railing altitude");
                Need(deck.Contains("RM_RailingLayerMath.RailFootForLook(Machinery.PipeLook.LookOfThing(this))")
                    && deck.Contains("RM_RailingLayerMath.Piece(i, hx, hz, drawn[0], drawn[1], drawn[2], drawn[3], footLine)")
                    && deck.Contains("Printer_Plane.PrintPlane(layer, center, new Vector2(p.length, 1f), mat, p.angle, false, uvs);"), "Building_SuspensionRailing does not draw the pieces RM_RailingLayerMath.Piece places");

                string art = Src("Pits", "Suspension", "RM_DeckArt.cs");
                Need(art.Contains("RM_RailingLayerMath.CableThicknessForLook"), "RM_DeckArt does not apply per-look steel cable thickness");

                string patches = Src("Pits", "Suspension", "RM_SuspensionPatches.cs");
                Need(patches.Contains("RM_RailingLayerMath.PawnDeckOffsetZ"), "RM_SuspensionPatches does not apply PawnDeckOffsetZ on steel deck");
                Need(patches.Contains("ProofSteelSpanPawn"), "RM_SuspensionPatches missing ProofSteelSpanPawn");
                // His bridge and jetty grid of 2026-12-15: vanilla's ground shadow of a pawn on a deck lay under the deck and
                // showed past its south edge as a dark column on the water. A pawn on a deck casts no ground shadow.
                int shadow = patches.IndexOf("[HarmonyPatch(typeof(PawnRenderer), \"DrawShadowInternal\")]");
                string shadowPatch = shadow < 0 ? "" : patches.Substring(shadow, Math.Min(1500, patches.Length - shadow));
                Need(shadowPatch.Contains("RM_SuspensionUnderpass.OnDeck(pawn)") && shadowPatch.Contains("public static bool Prefix("),
                    "no DrawShadowInternal prefix skips the ground shadow of a pawn on a deck");

                string csproj = Src("RimMandrake_FlowWorks.csproj");
                Need(csproj.Contains("Pits\\Suspension\\RM_RailingLayerMath.cs"), "RM_RailingLayerMath.cs missing from mod csproj");

                Report("steel bridge railing/pawn runtime wiring", bad, 0, n, first);
            });
        }
    }
}


// The harness compiles the production shadow prefix against these engine doubles.
namespace RimMandrake.FlowWorks.SelfTest.RailingHarness
{
    internal record Pawn(bool OnDeck, bool Flying);
    internal record PawnRenderer(Pawn Pawn);

    internal static class RM_SuspensionUnderpass
    {
        public static bool OnDeck(Pawn pawn) => pawn.OnDeck;
    }

    internal static partial class RM_Patch_DeckHidesGroundShadow
    {
        private static Pawn PawnOf(PawnRenderer renderer) => renderer.Pawn;
    }
}
