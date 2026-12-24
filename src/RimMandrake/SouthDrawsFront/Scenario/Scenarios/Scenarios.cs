// Literal scenarios for "if you are more south, you go in front" (owner 2026-10-16, 2026-11-08) at the pawn caller.
// Larger y = nearer the camera = in front. A render node adds layer * 0.000366 to its pawn's y (PawnRenderUtility.cs:334).
using System;
using System.Collections.Generic;
using System.Globalization;
using RimMandrake.SouthDrawsFront;
using RimWorld;
using UnityEngine;
using Verse;
using K = RimMandrake.SouthDrawsFront.SouthDrawsFrontKernel;

public static class Scenarios
{
    const float Node = 0.0003658537f;
    const float Layer = 0.36585367f;
    const float AltInc = 0.03658537f;
    static int failed, passed;

    static void Check(string scenario, bool ok, string detail)
    {
        Console.WriteLine((ok ? "PASS: " : "FAIL: ") + scenario + (ok ? "" : "  " + detail));
        if (ok) passed++; else failed++;
    }

    // Is a's body (node layer bodyLayer) drawn over b's node on layer bLayer where they overlap?
    static bool InFront(Pawn a, float aLayer, Pawn b, float bLayer) => a.Drawer.DrawPosY + aLayer * Node > b.Drawer.DrawPosY + bLayer * Node;

    public static int Main()
    {
        var map = new Map(250);
        SouthDrawsFrontSettings.southDrawsFront = true;

        // The reported case: two Dalgo mares one cell apart, the northern one holding the larger thing-id seed.
        var southMare = new Pawn("south mare", map, 100.5f, 120.5f, -AltInc * 0.8f);
        var northMare = new Pawn("north mare", map, 100.5f, 121.5f, +AltInc * 0.8f);
        Check("two Dalgo mares a cell apart: the southern mare's body covers the northern mare's body",
            InFront(southMare, 0, northMare, 0), southMare.Drawer.DrawPosY + " vs " + northMare.Drawer.DrawPosY);
        Check("... and covers the northern mare's wound overlay (layer 1) too", InFront(southMare, 0, northMare, 1), "");

        SouthDrawsFrontSettings.southDrawsFront = false;
        Check("setting off: vanilla's seed decides, and the northern mare draws over the southern one (the bug)",
            InFront(northMare, 0, southMare, 0), "");
        SouthDrawsFrontSettings.southDrawsFront = true;

        // Walking: tweened positions a third of a cell apart, seeds the wrong way round.
        var walker = new Pawn("walking mare", map, 50.2f, 60.30f, -AltInc);
        var behind = new Pawn("mare just behind", map, 50.9f, 60.63f, AltInc);
        Check("two mares mid-stride a third of a cell apart: the southern one is in front", InFront(walker, 0, behind, 0), "");

        // A herd: five big animals in a column, every southern one over every northern one.
        bool herd = true;
        var column = new Pawn[5];
        for (int i = 0; i < 5; i++)
            column[i] = new Pawn("herd " + i, map, 30.5f, 200.5f + i * 0.8f, (i % 2 == 0 ? 1 : -1) * AltInc * 0.9f);
        for (int i = 0; i < 5; i++)
            for (int j = i + 1; j < 5; j++)
                herd &= InFront(column[i], 0, column[j], 0);
        Check("a column of five big animals 0.8 cells apart: each one covers everyone north of it", herd, "");

        // Not on a map (carried, in a caravan): vanilla.
        var carried = new Pawn("carried pawn", null, 0f, 0f, 0.012f);
        Check("a pawn on no map keeps vanilla's seeded offset",
            Math.Abs(carried.Drawer.DrawPosY - (Pawn.PawnLayerAltitude + 0.012f)) < 1e-6f, carried.Drawer.DrawPosY.ToString());

        // A bird in full flight standing (by its ground position) north of a mare: it is in the air, so in front.
        var bird = new Pawn("flying bird", map, 100.5f, 125.5f, 0f) { flight = new RimWorld.Pawn_FlightTracker { Flying = true, PositionOffsetFactor = 1f } };
        Check("a bird in full flight north of a mare draws over the mare", InFront(bird, 0, southMare, 90), "");
        var landed = new Pawn("landed bird", map, 100.5f, 125.5f, 0f) { flight = new RimWorld.Pawn_FlightTracker { Flying = false, PositionOffsetFactor = 0f } };
        Check("the same bird landed is ordered like any pawn: behind the southern mare", InFront(southMare, 0, landed, 0), "");

        // Bounds: the southernmost ground pawn's top node stays under PawnUnused; a flyer there under PawnState.
        var edge = new Pawn("pawn at the south edge", map, 1f, 0f, 0f);
        Check("the southernmost pawn's highest node stays under the next layer",
            edge.Drawer.DrawPosY + 100 * Node < Pawn.PawnLayerAltitude + Layer, edge.Drawer.DrawPosY.ToString());
        var edgeFly = new Pawn("flyer at the south edge", map, 1f, 0f, 0f) { flight = new RimWorld.Pawn_FlightTracker { Flying = true, PositionOffsetFactor = 1f } };
        Check("a flyer at the south edge stays under PawnState",
            edgeFly.Drawer.DrawPosY + 100 * Node < Pawn.PawnLayerAltitude + 2 * Layer, edgeFly.Drawer.DrawPosY.ToString());
        var northEdge = new Pawn("pawn at the north edge", map, 1f, 249.5f, 0f);
        Check("the northernmost pawn draws no lower than vanilla's lowest seed",
            northEdge.Drawer.DrawPosY >= Pawn.PawnLayerAltitude - AltInc - 1e-6f, northEdge.Drawer.DrawPosY.ToString());

        LyingAndDead(map);
        PlantsAndAnimals();
        VeilOverlap();
        ProbeFiltering();

        Console.WriteLine(failed == 0 ? "PASS: " + passed + " scenarios" : "FAIL: " + failed + " of " + (passed + failed) + " scenarios");
        // The rule itself, for the Python census (selftest_south_draws_front_scenarios.py compares every line).
        for (int layer = 0; layer <= 36; layer++)
            foreach (float cells in new[] { 0.5f, 1f, 1.05f, 20f })
                Console.WriteLine("TWIN " + layer + " " + cells.ToString("R", CultureInfo.InvariantCulture) + " " + (K.OrdersPlant(layer, cells) ? 1 : 0));
        return failed == 0 ? 0 : 1;
    }

    static Pawn Beast(string label, Map map, float x, float z, float seed, float cells)
    {
        var p = new Pawn(label, map, x, z, seed);
        p.ageTracker.CurKindLifeStage = new PawnKindLifeStage { bodyGraphicData = new GraphicData { drawSize = new Vector2(cells, cells) } };
        return p;
    }

    // Where the body of a lying pawn is drawn: vanilla's GetBodyPos result (the flat LayingPawn altitude), then the hook.
    static float LyingY(Pawn p)
    {
        var r = new Vector3(p.Drawer.tweener.TweenedPos.x, AltitudeLayer.LayingPawn.AltitudeFor(), p.Drawer.tweener.TweenedPos.z);
        LargeAnimals.GetBodyPosPostfix(p, new Vector3(r.x, p.Drawer.DrawPosY, r.z), PawnPosture.LayingOnGroundNormal, ref r);
        return r.y;
    }

    // Where a corpse's pawn is drawn: the hook, then vanilla's Corpse.DynamicDrawPhaseAt line (+ SeededYOffset).
    static float DeadY(Corpse c, float z)
    {
        var loc = new Vector3(10f, 19 * Layer, z);   // AltitudeLayer.ItemImportant, a corpse's own layer
        LargeAnimals.CorpseDrawPrefix(c, ref loc);
        return loc.y + c.InnerPawn.Drawer.SeededYOffset;
    }

    static void LyingAndDead(Map map)
    {
        var southSleeper = Beast("south sleeper", map, 10.5f, 20.5f, -AltInc, 3f);
        var northSleeper = Beast("north sleeper", map, 10.5f, 21.5f, AltInc, 3f);
        var northStander = Beast("north stander", map, 10.5f, 21.5f, AltInc, 3f);
        var southStander = Beast("south stander", map, 10.5f, 19.5f, -AltInc, 3f);
        Check("two large animals asleep a cell apart: the southern one is in front", LyingY(southSleeper) > LyingY(northSleeper), "");
        Check("a large animal asleep south of a standing one is in front of it", LyingY(southSleeper) > northStander.Drawer.DrawPosY, "");
        Check("... and behind a standing one south of it", LyingY(southSleeper) < southStander.Drawer.DrawPosY, "");
        var deadSouth = new Corpse { InnerPawn = Beast("dead south", map, 0f, 0f, -AltInc, 3f), Map = map };
        var deadNorth = new Corpse { InnerPawn = Beast("dead north", map, 0f, 0f, AltInc, 3f), Map = map };
        Check("two large corpses a cell apart: the southern one is in front, whatever the seeds", DeadY(deadSouth, 20.5f) > DeadY(deadNorth, 21.5f), "");
        Check("a large corpse south of a standing animal is in front of it", DeadY(deadNorth, 20.5f) > northStander.Drawer.DrawPosY, "");
        Check("... and behind a standing animal south of it", DeadY(deadNorth, 20.5f) < southStander.Drawer.DrawPosY, "");

        float flat = AltitudeLayer.LayingPawn.AltitudeFor();
        var hare = Beast("hare", map, 10.5f, 20.5f, 0f, 1f);
        Check("an animal of one cell asleep keeps vanilla's altitude", LyingY(hare) == flat, LyingY(hare).ToString());
        var person = Beast("person", map, 10.5f, 20.5f, 0f, 1.5f);
        person.RaceProps.Humanlike = true;
        Check("a person asleep keeps vanilla's altitude", LyingY(person) == flat, LyingY(person).ToString());
        var held = Beast("held animal", map, 10.5f, 20.5f, 0f, 3f);
        held.Spawned = false;
        Check("an animal in a holder keeps the altitude its holder gives", LyingY(held) == flat, LyingY(held).ToString());
        var smallDead = new Corpse { InnerPawn = Beast("dead hare", map, 0f, 0f, 0.01f, 1f), Map = map };
        Check("a corpse of one cell keeps vanilla's altitude", Math.Abs(DeadY(smallDead, 20.5f) - (19 * Layer + 0.01f)) < 1e-6f, "");
        SouthDrawsFrontSettings.southDrawsFront = false;
        Check("setting off: lying and dead keep vanilla's altitudes", LyingY(southSleeper) == flat
            && Math.Abs(DeadY(deadSouth, 20.5f) - (19 * Layer - AltInc)) < 1e-6f, "");
        SouthDrawsFrontSettings.southDrawsFront = true;

        // A pack animal's own nodes: body 0, wounds 3, pack 5, foam 10.
        var pack = Beast("pack animal", map, 10.5f, 21.5f, 0f, 3f);
        var parms = new PawnDrawParms { matrix = new Matrix4x4 { m13 = pack.Drawer.DrawPosY } };
        List<PawnGraphicDrawRequest> Nodes()
        {
            var l = new List<PawnGraphicDrawRequest>();
            foreach (int layer in new[] { 0, 3, 5, 10 })
                l.Add(new PawnGraphicDrawRequest { preDrawnComputedMatrix = new Matrix4x4 { m11 = 1f, m13 = pack.Drawer.DrawPosY + layer * Node } });
            return l;
        }
        // The highest point of a node's picture: vanilla's pawn mesh lifts its north edge (MeshMakerPlanes, backLift).
        float Top(PawnGraphicDrawRequest r) => r.preDrawnComputedMatrix.m13 + 0.0018292684f * r.preDrawnComputedMatrix.m11;
        var nodes = Nodes();
        Check("vanilla: the northern animal's pack draws over the animal a cell south of it (the fault)",
            nodes[2].preDrawnComputedMatrix.m13 > southSleeper.Drawer.DrawPosY, "");
        LargeAnimals.ParallelPreDrawPostfix(pack, parms, nodes);
        bool rising = true;
        for (int i = 1; i < nodes.Count; i++)
            rising &= nodes[i].preDrawnComputedMatrix.m13 > nodes[i - 1].preDrawnComputedMatrix.m13;
        Check("the pack animal's own nodes keep their order", rising, "");
        Check("none of its nodes draws over the animal a cell south of it", Top(nodes[3]) < southSleeper.Drawer.DrawPosY, "");
        // An elephant is one node, and its tilted picture alone is 1.5 rows high (live, ArchSmall 2026-12-22: half an oak
        // drew over it, none of the oak over a thrumbo).
        var body = new List<PawnGraphicDrawRequest> { Nodes()[0] };
        Check("vanilla: the top of a one-node animal reaches over the plant copy a cell south (the fault)",
            Top(body[0]) > K.OverPlantAltitude(pack.Drawer.DrawPosY, 20.5f, 21.5f, false, 250), "");
        LargeAnimals.ParallelPreDrawPostfix(pack, parms, body);
        Check("a one-node animal lies under the plant a cell south of it, to the top of its picture",
            Top(body[0]) < K.OverPlantAltitude(pack.Drawer.DrawPosY, 20.5f, 21.5f, false, 250), "");
        var hareNode = new List<PawnGraphicDrawRequest> { Nodes()[0] };
        LargeAnimals.ParallelPreDrawPostfix(Beast("hare in the pack's place", map, 10.5f, 21.5f, 0f, 1f), parms, hareNode);
        Check("a small animal's picture does not reach over the animal a cell south of it either", Top(hareNode[0]) < southSleeper.Drawer.DrawPosY, "");
        var man = Beast("person in the pack's place", map, 10.5f, 21.5f, 0f, 1.5f);
        man.RaceProps.Humanlike = true;
        var manNodes = Nodes();
        LargeAnimals.ParallelPreDrawPostfix(man, parms, manNodes);
        Check("a person's own nodes keep vanilla's altitudes", Top(manNodes[3]) == Top(Nodes()[3]), "");
        var portrait = Nodes();
        LargeAnimals.ParallelPreDrawPostfix(pack, new PawnDrawParms { matrix = parms.matrix, Portrait = true }, portrait);
        Check("a portrait keeps vanilla's node altitudes", portrait[3].preDrawnComputedMatrix.m13 == Nodes()[3].preDrawnComputedMatrix.m13, "");

        // The southern plant drawn again over that animal.
        float y = pack.Drawer.DrawPosY, top = Top(nodes[3]);
        float near = K.OverPlantAltitude(y, 20.5f, 21.5f, false, 250), far = K.OverPlantAltitude(y, 14.5f, 21.5f, false, 250);
        Check("a plant a cell south of the animal is drawn over every node of it", near > top, near + " vs " + top);
        Check("of two southern plants the more southern one is in front", far > near, "");
        Check("the plant's snow lies over the plant and under the next plant south",
            K.OverPlantAltitude(y, 20.5f, 21.5f, true, 250) > near && K.OverPlantAltitude(y, 20.5f, 21.5f, true, 250) < K.OverPlantAltitude(y, 19.5f, 21.5f, false, 250), "");
        float snow = K.OverPlantAltitude(y, 20.5f, 21.5f, true, 250), veil = K.VeilAltitude(near, 250), next = K.OverPlantAltitude(y, 19.5f, 21.5f, false, 250);
        const float depthStep = 65f / (1 << 24);   // the camera's 0.5..65.5 over a 24-bit depth buffer
        Check("plant, its snow, another mod's veil, the next plant south: each at least 2 steps of the depth buffer over the last",
            snow - near > 2f * depthStep && veil - snow > 2f * depthStep && next - veil > 2f * depthStep,
            (snow - near) / depthStep + " " + (veil - snow) / depthStep + " " + (next - veil) / depthStep);
        Check("none of them reaches the animal in the next row south",
            K.OverPlantAltitude(y, 0f, 21.5f, true, 250) < southSleeper.Drawer.DrawPosY
            && K.VeilAltitude(K.OverPlantAltitude(y, 0f, 21.5f, false, 250), 250) < southSleeper.Drawer.DrawPosY, "");
    }

    static void PlantsAndAnimals()
    {
        Check("a plant in the animal's own row or north of it does not cover the animal", !K.PlantCovers(20.5f, 20.5f) && !K.PlantCovers(22.5f, 20.5f), "");
        Check("a plant one row south covers it", K.PlantCovers(19.5f, 20.5f), "");
        Check("crop: the middle half of a 4-cell side", K.Crop(10f, 14f, 11f, 13f, out float lo, out float hi) && lo == 0.25f && hi == 0.75f, "");
        Check("crop: a picture beside the plant takes nothing", !K.Crop(10f, 14f, 14f, 16f, out _, out _) && !K.Crop(10f, 14f, 7f, 10f, out _, out _), "");
        var cuts = new List<float>();
        K.VeilCuts(10.2f, 12.1f, cuts);
        Check("a veil is cut at every cell border and centre inside the copied part",
            string.Join(" ", cuts.ConvertAll(c => c.ToString("0.0", System.Globalization.CultureInfo.InvariantCulture))) == "10.2 10.5 11.0 11.5 12.0 12.1", string.Join(" ", cuts));
        K.VeilCuts(10f, 10.3f, cuts);
        Check("... and a part inside one half cell stays one piece", cuts.Count == 2 && cuts[0] == 10f && cuts[1] == 10.3f, string.Join(" ", cuts));
        // Plants from other layers on the common one.
        Check("a ground mat of 1.1 cells: the more southern of two is in front",
            K.PlantAltitude(7, 20.1f, 20, 250) > K.PlantAltitude(7, 21.0f, 21, 250), "");
        Check("a ground mat lies under the mushroom of its own row and over the one north of it",
            K.PlantAltitude(7, 20.0f, 20, 250) < K.PlantAltitude(17, 20.0f, 20, 250) && K.PlantAltitude(7, 20.0f, 20, 250) > K.PlantAltitude(17, 21.0f, 21, 250), "");
        Check("a potted flower stays over its pot (a building of the same cell)", K.PlantAltitude(18, 20.3f, 20, 250) > K.BuildingAltitude(17, 20, 250), "");
        Check("... and behind the wall south of it", K.PlantAltitude(18, 20.3f, 20, 250) < K.BuildingAltitude(15, 19, 250), "");
        float top = K.PlantAltitude(30, 0f, 0, 250) + K.MaxCarriedOffset;
        Check("no plant from any layer reaches the Item layer", top < 18 * Layer, top.ToString());
        Check("a plant of one cell keeps its layer outside LowPlant..BuildingOnTop", !K.OrdersPlant(7, 1f) && !K.OrdersPlant(18, 1f), "");
    }

    static void VeilOverlap()
    {
        var map = new Map(250);
        var tree = new Thing { Map = map, Position = new IntVec3(11, 0, 20) };
        var treeMat = new Material { name = "tree", mainTexture = new Texture(), renderQueue = 2450 };
        var swayColors = new[] { new Color32(255, 255, 255, 0), new Color32(255, 255, 255, 255), new Color32(255, 255, 255, 255), new Color32(255, 255, 255, 0) };
        SouthernPlantsOverAnimals.Record(tree, new Vector3(11f, K.PlantAltitude(20f, 250), 20.5f), new Vector2(3f, 3f), treeMat, false, null, swayColors, 0f, false);

        Pawn DrawnBeast(string name, float x, float z, float cells)
        {
            var p = Beast(name, map, x, z, 0f, cells);
            p.Drawer.renderer.SilhouettePos = new Vector3(x, p.Drawer.DrawPosY, z);
            return p;
        }

        // Count how many emitted veil triangles cover point (px, pz), and verify whether every copy vertex is still (alpha == 0).
        int VeilHits(float px, float pz, out bool allCopiesStill)
        {
            int hits = 0;
            allCopiesStill = true;
            foreach (var (mesh, mat) in Graphics.Drawn)
            {
                if (mat == treeMat)
                {
                    foreach (Color32 c in mesh.Colors)
                        allCopiesStill &= c.a == 0;
                    continue;
                }
                if (mat.name != "SouthernPlantsOverAnimals veil")
                    continue;
                for (int t = 0; t + 2 < mesh.Tris.Count; t += 3)
                {
                    Vector3 a = mesh.Verts[mesh.Tris[t]], b = mesh.Verts[mesh.Tris[t + 1]], c = mesh.Verts[mesh.Tris[t + 2]];
                    float d1 = (px - b.x) * (a.z - b.z) - (a.x - b.x) * (pz - b.z);
                    float d2 = (px - c.x) * (b.z - c.z) - (b.x - c.x) * (pz - c.z);
                    float d3 = (px - a.x) * (c.z - a.z) - (c.x - a.x) * (pz - a.z);
                    bool hasNeg = d1 < 0f || d2 < 0f || d3 < 0f, hasPos = d1 > 0f || d2 > 0f || d3 > 0f;
                    if (!(hasNeg && hasPos))
                        hits++;
                }
            }
            return hits;
        }

        var prevVeil = SouthernPlantsOverAnimals.VeilAt;
        try
        {
            SouthernPlantsOverAnimals.VeilAt = (m, x, z) => new Color(0f, 0f, 0f, 0.7f);

            // Case 1: two 3-cell animals standing side-by-side in the same row behind the 3-cell tree (x in [9.5, 12.5]).
            // Left animal covers x in [9.0, 12.0], right covers x in [10.0, 13.0]; overlap is x in [10.0, 12.0].
            Time.frameCount++;
            Graphics.Drawn.Clear();
            SouthernPlantsOverAnimals.PawnDrawPostfix(DrawnBeast("left elephant", 10.5f, 21.5f, 3f), DrawPhase.Draw);
            SouthernPlantsOverAnimals.PawnDrawPostfix(DrawnBeast("right elephant", 11.5f, 21.5f, 3f), DrawPhase.Draw);
            SouthernPlantsOverAnimals.Flush();
            int midHits = VeilHits(11.12f, 21.28f, out bool still1);
            int leftHits = VeilHits(9.62f, 21.28f, out _);
            int rightHits = VeilHits(12.12f, 21.28f, out _);
            Check("two same-row animals behind a veiled tree: overlap is veiled once, not double-blended",
                midHits == 1 && leftHits == 1 && rightHits == 1 && still1,
                $"mid={midHits} left={leftHits} right={rightHits} still={still1}");

            // Case 2: two animals whose z differs by less than the veil lift (~0.017 cells) still veil the overlap once.
            Time.frameCount++;
            Graphics.Drawn.Clear();
            SouthernPlantsOverAnimals.PawnDrawPostfix(DrawnBeast("south elephant", 10.5f, 21.5f, 3f), DrawPhase.Draw);
            SouthernPlantsOverAnimals.PawnDrawPostfix(DrawnBeast("near elephant", 11.5f, 21.505f, 3f), DrawPhase.Draw);
            SouthernPlantsOverAnimals.Flush();
            int closeHits = VeilHits(11.12f, 21.28f, out bool still2);
            Check("two animals within the veil depth band: overlap is veiled once",
                closeHits == 1 && still2, $"hits={closeHits} still={still2}");

            // Case 3: a second same-row animal wholly inside the first animal's veiled crop emits no duplicate veil yet stays still.
            Time.frameCount++;
            Graphics.Drawn.Clear();
            SouthernPlantsOverAnimals.PawnDrawPostfix(DrawnBeast("big elephant", 11.0f, 21.5f, 3f), DrawPhase.Draw);
            SouthernPlantsOverAnimals.PawnDrawPostfix(DrawnBeast("inner beast", 11.0f, 21.5f, 2f), DrawPhase.Draw);
            SouthernPlantsOverAnimals.Flush();
            int innerHits = VeilHits(11.12f, 21.28f, out bool still3);
            Check("a same-row animal inside another's veiled crop: veiled once and its copy still does not sway",
                innerHits == 1 && still3, $"hits={innerHits} still={still3}");

            // Case 4: two animals a full row apart (south copy's depth blocks north veil) each still get their own veil.
            Time.frameCount++;
            Graphics.Drawn.Clear();
            SouthernPlantsOverAnimals.PawnDrawPostfix(DrawnBeast("south row", 11.0f, 21.5f, 3f), DrawPhase.Draw);
            SouthernPlantsOverAnimals.PawnDrawPostfix(DrawnBeast("north row", 11.0f, 22.5f, 3f), DrawPhase.Draw);
            SouthernPlantsOverAnimals.Flush();
            int rowHits = VeilHits(11.12f, 21.28f, out _);
            Check("two animals a full row apart: both rows emit their own veil (depth separates them)",
                rowHits == 2, $"hits={rowHits}");

            // Case 5: after Flush, the next frame clears per-flush tracking and veils normally again.
            Time.frameCount++;
            Graphics.Drawn.Clear();
            SouthernPlantsOverAnimals.PawnDrawPostfix(DrawnBeast("next frame", 10.5f, 21.5f, 3f), DrawPhase.Draw);
            SouthernPlantsOverAnimals.Flush();
            int nextHits = VeilHits(11.12f, 21.28f, out bool still5);
            Check("next frame after Flush: veil is emitted again cleanly",
                nextHits == 1 && still5, $"hits={nextHits} still={still5}");
        }
        finally
        {
            SouthernPlantsOverAnimals.VeilAt = prevVeil;
            Graphics.Drawn.Clear();
        }
    }

    static void ProbeFiltering()
    {
        var map = new Map(250);
        Find.CurrentMap = map;
        Find.CameraDriver.CurrentViewRect = new CellRect { minX = 0, maxX = 100, minZ = 0, maxZ = 100 };

        Pawn Drawn(string name, float x, float z, float cells)
        {
            var p = Beast(name, map, x, z, 0f, cells);
            p.Drawer.renderer.SilhouettePos = new Vector3(x, p.Drawer.DrawPosY, z);
            map.mapPawns.AllPawnsSpawned.Add(p);
            return p;
        }

        // Visible pair: must appear and keep south-in-front order.
        Drawn("Elephant", 10.5f, 20.5f, 3f);
        Drawn("Elephant", 10.5f, 21.5f, 3f);

        // Fogged large animal (e.g. megaspider in an unrevealed Ancient Danger): never drawn, SilhouettePos.y == 0.
        var fogged = Beast("Megaspider", map, 10.5f, 19.5f, 0f, 1.8f);
        map.fogGrid.SetFogged(fogged.PositionHeld);
        map.mapPawns.AllPawnsSpawned.Add(fogged);

        // Invisible large animal: PawnRenderer skips it, SilhouettePos.y == 0.
        Drawn("VisibleNearHidden", 20.5f, 20.5f, 3f);
        var hidden = Beast("InvisibleBeast", map, 20.5f, 19.5f, 0f, 2f);
        hidden.Hidden = true;
        map.mapPawns.AllPawnsSpawned.Add(hidden);

        // Flying large animal north of a grounded one: intentionally lifted by +PawnBand, not a ground pair.
        Drawn("GroundedElephant", 30.5f, 20.5f, 3f);
        var flyer = Beast("GiantBird", map, 30.5f, 21.5f, 0f, 2.5f);
        flyer.flight = new Pawn_FlightTracker { Flying = true, PositionOffsetFactor = 1f };
        flyer.Drawer.renderer.SilhouettePos = new Vector3(30.5f, flyer.Drawer.DrawPosY, 21.5f);
        map.mapPawns.AllPawnsSpawned.Add(flyer);

        // Fogged corpse south of a visible animal: never drawn, SilhouettePos.y == 0.
        Drawn("VisibleNearCorpse", 40.5f, 20.5f, 3f);
        var deadInner = Beast("FoggedDead", map, 40.5f, 19.5f, 0f, 3f);
        deadInner.Spawned = false;
        deadInner.Dead = true;
        var corpse = new Corpse { InnerPawn = deadInner, Map = map, Position = new IntVec3(40, 0, 19), DrawPos = new Vector3(40.5f, 0f, 19.5f) };
        deadInner.Corpse = corpse;
        map.fogGrid.SetFogged(corpse.Position);
        map.listerThings.Corpses.Add(corpse);

        // Visible corpse south of a visible animal: must still be included.
        Drawn("VisibleNorthOfCorpse", 50.5f, 20.5f, 3f);
        var visDeadInner = Beast("VisibleDead", map, 50.5f, 19.5f, 0f, 3f);
        visDeadInner.Spawned = false;
        visDeadInner.Dead = true;
        var visCorpse = new Corpse { InnerPawn = visDeadInner, Map = map, Position = new IntVec3(50, 0, 19), DrawPos = new Vector3(50.5f, 0f, 19.5f) };
        visDeadInner.Corpse = visCorpse;
        visDeadInner.Drawer.renderer.SilhouettePos = new Vector3(50.5f, DeadY(visCorpse, 19.5f), 19.5f);
        map.listerThings.Corpses.Add(visCorpse);

        string probe = SouthDrawsFrontPatches.Probe();
        Check("probe: visible large animals still produce a pair", probe.Contains(";pair=Elephant|Elephant|"), probe);
        Check("probe: a visible large corpse still produces a pair", probe.Contains(";pair=VisibleDead (dead)|VisibleNorthOfCorpse|"), probe);
        Check("probe: a fogged large animal is excluded (never emits SilhouettePos.y == 0)", !probe.Contains("Megaspider"), probe);
        Check("probe: an invisible large animal is excluded", !probe.Contains("InvisibleBeast"), probe);
        Check("probe: a flying large animal is excluded from ground pairs", !probe.Contains("GiantBird"), probe);
        Check("probe: a fogged large corpse is excluded", !probe.Contains("FoggedDead"), probe);
    }
}
