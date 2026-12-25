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

public static partial class Scenarios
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
        VeilOverlap(false);
        VeilOverlap(true);
        CopiesInTheWind();
        Jungle();
        CopiesOverAnAnimal();
        SameRowNeighbours();
        SameRowAnimals();
        ProbeFiltering();
        CrownsBesideFog();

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
            Top(body[0]) > K.OverPlantAltitude(pack.Drawer.DrawPosY, 0, 250), "");
        LargeAnimals.ParallelPreDrawPostfix(pack, parms, body);
        Check("a one-node animal lies under the plant a cell south of it, to the top of its picture",
            Top(body[0]) < K.OverPlantAltitude(pack.Drawer.DrawPosY, 0, 250), "");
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
        float near = K.OverPlantAltitude(y, 0, 250);
        Check("a plant a cell south of the animal is drawn over every node of it", near > top, near + " vs " + top);
        foreach (int depth in new[] { 200, 250, 325, 1000 })
        {
            int levels = K.OverPlantLevels(depth);
            float least = float.MaxValue;
            for (int l = 1; l < levels; l++)
                least = Math.Min(least, K.OverPlantAltitude(8.5f, l, depth) - K.OverPlantAltitude(8.5f, l - 1, depth));
            Check("map " + depth + ": the " + levels + " levels of plants over an animal lie " + SafeSteps + " depth steps apart or more, under the next row's animal",
                levels >= 15 && least >= SafeSteps * K.DepthStep && K.OverPlantAltitude(8.5f, levels - 1, depth) < 8.5f + K.RowStep(depth), (least / K.DepthStep).ToString());
        }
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
        // Plants from other layers on the common one: one picture per cell, in its middle.
        float P(int layer, int x, int z) => K.PlantAltitude(layer, 1, x, z, 0.5f, 0.5f, false, 250);
        bool matsOrdered = true, underMushroom = true, overPot = true, behindWall = true;
        for (int a = 0; a < 48; a++)
            for (int b = 0; b < 48; b++)
            {
                matsOrdered &= P(7, a, 20) > P(7, b, 21);
                underMushroom &= P(7, a, 20) < P(17, b, 20) && P(7, a, 20) > P(17, b, 21);
                overPot &= P(18, a, 20) > K.BuildingAltitude(17, 20, 250) + K.BuildingColumn(17, b, 250);
                behindWall &= P(18, a, 20) < K.BuildingAltitude(15, 19, 250) + K.BuildingColumn(15, b, 250);
            }
        Check("a ground mat of 1.1 cells: the more southern of two is in front", matsOrdered, "");
        Check("a ground mat lies under the mushroom of its own row and over the one north of it", underMushroom, "");
        Check("a potted flower stays over its pot (a building of the same cell)", overPot, "");
        Check("... and behind the wall south of it", behindWall, "");
        foreach (int depth in new[] { 25, 200, 250, 325, 1000 })
            Check("map " + depth + ": no plant reaches the free height for another mod's pictures (BuildingOnTop + 0.32)",
                K.HighestPlant(0, depth) < 17 * Layer + 0.31f, K.HighestPlant(0, depth).ToString());
        Check("a plant of one cell keeps its layer outside LowPlant..BuildingOnTop", !K.OrdersPlant(7, 1f) && !K.OrdersPlant(18, 1f), "");
    }

    // ── No stripes: two overlapping pictures never lie closer than this many steps of the depth buffer. MEASURED (the comment at
    // SouthDrawsFrontKernel.DepthStep): stripes at 2.0 steps, none at 2.05; the rest is the rounding of a 32-bit altitude.
    const float SafeSteps = 2.1f;

    class Picture
    {
        public float x0, x1, z0, z1, y;
        public int cellX, cellZ, plant;   // plant: a number per plant; buildings count down from -1
        public bool snow;
        public string name;
        public bool Meets(Picture o) => x0 < o.x1 && x1 > o.x0 && z0 < o.z1 && z1 > o.z0;
    }

    // layer, maxMeshCount, visualSizeRange, drawSize: Greentide's trees and undergrowth (the walk of 2026-12-25), then vanilla's
    // widest tufts, a ground mat, and our widest plants.
    static readonly (string name, int layer, int meshes, float small, float large, float draw, bool wide)[] Flora =
    {
        ("Veluthar", 15, 1, 8.6f, 11.5f, 1f, false), ("Kaddrath", 15, 1, 7.9f, 11f, 1f, false), ("Sarnstilt", 15, 1, 5.4f, 7.5f, 1f, false),
        ("Ghemmel", 15, 1, 3.3f, 5f, 1f, false), ("Cundral", 15, 1, 1.2f, 2f, 1f, false), ("Brakkel", 11, 1, 2.5f, 4f, 1f, false),
        ("Illurin", 11, 1, 4.3f, 7.5f, 1f, false), ("TallGrass", 11, 9, 0.7f, 0.85f, 1f, false), ("YearningFruit", 11, 4, 0.6f, 1f, 1f, false),
        ("Agave", 11, 1, 0.9f, 1.4f, 1f, false), ("Corn", 11, 1, 0.5f, 1.4f, 1f, false), ("Masonmat", 7, 1, 1f, 1.1f, 1f, false),
        ("Chokevine", 11, 4, 0.78f, 0.88f, 2.25f, true), ("Brambles", 11, 4, 0.7f, 0.85f, 1.7f, true), ("Nightgrass", 11, 9, 0.4f, 0.6f, 1.4f, true),
        ("Dandelion", 11, 25, 0.3f, 0.4f, 1f, true), ("Greatbole", 15, 1, 12f, 16f, 1f, true), ("AgariluxPrime", 30, 1, 15f, 20f, 1f, true),
    };

    delegate float PlantRule(int layer, int meshes, int cellX, int cellZ, float atX, float atZ, bool snow, int depth, float foot);

    // One plant per cell as Plant.Print lays it (decompiled 1.6 and 1.7), in a strip of 56 x 26 cells.
    static List<Picture> Grow(int depth, int fromZ, int seed, bool wide, PlantRule rule)
    {
        var rng = new Random(seed);
        var all = new List<Picture>();
        int number = 0;
        for (int z = fromZ; z < fromZ + 26; z++)
            for (int x = 100; x < 156; x++)
            {
                var f = Flora[rng.Next(Flora.Length)];
                if (f.wide && !wide) continue;
                float grown = rng.NextDouble() < 0.5 ? 1f : (float)rng.NextDouble();
                float visual = f.small + (f.large - f.small) * grown, side = f.draw * visual;
                bool snowy = rng.Next(2) == 0;
                number++;
                float Jitter(float most) => ((float)rng.NextDouble() * 2f - 1f) * most;
                int n = (int)Math.Round(Math.Sqrt(f.meshes));
                for (int i = 0; i < Math.Max(1, (int)Math.Ceiling(grown * f.meshes)); i++)
                {
                    float cx, cz;
                    if (f.meshes == 1)
                    {
                        cx = x + 0.5f + Jitter(0.05f); cz = z + 0.5f + Jitter(0.05f);
                        if (cz - visual / 2f < z) cz = z + visual / 2f;
                    }
                    else
                    {
                        cx = x + (i / n + 0.5f) / n + Jitter(0.3f / n); cz = z + (i % n + 0.5f) / n + Jitter(0.3f / n);
                    }
                    for (int over = 0; over < (snowy ? 2 : 1); over++)
                        all.Add(new Picture
                        {
                            x0 = cx - side / 2f, x1 = cx + side / 2f, z0 = cz - side / 2f, z1 = cz + side / 2f, cellX = x, cellZ = z, plant = number,
                            snow = over == 1, name = f.name + "(" + x + "," + z + ")#" + i + (over == 1 ? " snow" : ""),
                            y = rule(f.layer, f.meshes, x, z, cx - x, cz - z, over == 1, depth, cz - side / (2f * f.draw)),
                        });
                }
            }
        return all;
    }

    // The first two overlapping pictures that would show stripes or stand in the wrong order, or null.
    static string FirstFault(List<Picture> all, out int pairs)
    {
        pairs = 0;
        var sorted = new List<Picture>(all);
        sorted.Sort((a, b) => a.x0.CompareTo(b.x0));
        for (int i = 0; i < sorted.Count; i++)
            for (int j = i + 1; j < sorted.Count && sorted[j].x0 < sorted[i].x1; j++)
            {
                Picture a = sorted[i], b = sorted[j];
                if (!a.Meets(b)) continue;
                pairs++;
                float steps = (a.y - b.y) / K.DepthStep;
                // A plant and its own snow have one outline: equal heights round alike there (measured), so both may share one.
                bool ownSnow = a.plant == b.plant && a.snow != b.snow && a.x0 == b.x0 && a.z0 == b.z0;
                if (ownSnow && (steps == 0f || (steps > 0f) == a.snow && Math.Abs(steps) >= SafeSteps)) continue;
                if (ownSnow || Math.Abs(steps) < SafeSteps)
                    return a.name + " and " + b.name + " are " + steps.ToString("0.00") + " depth steps apart";
                if (a.cellZ != b.cellZ && (a.cellZ < b.cellZ) != (steps > 0f))
                    return a.name + " and " + b.name + ": the northern one is in front";
            }
        return null;
    }

    static void Jungle()
    {
        PlantRule now = (layer, meshes, x, z, atX, atZ, snow, depth, foot) => K.PlantAltitude(layer, meshes, x, z, atX, atZ, snow, depth);
        // The rule until 0.1.1: every picture at the height of its own foot, its snow 0.000366 over it.
        PlantRule before = (layer, meshes, x, z, atX, atZ, snow, depth, foot) =>
            K.LayerAltitude(17) + K.PrintOffset(foot, depth) - (layer < 11 ? (17 - layer) * 0.00004f : 0f) + (snow ? 0.0003658537f : 0f);
        foreach (int depth in new[] { 200, 250, 325, 1000 })
        {
            // Fewer columns fit a row of a 1000-cell map: Greentide's own plants do (11.5 cells), the widest do not.
            bool wide = depth < 1000;
            string old = FirstFault(Grow(depth, depth / 2, 1, wide, before), out _);
            Check("jungle, map " + depth + ": the rule before the fix is refused", old != null, "");
            string fault = null;
            int read = 0;
            for (int seed = 0; seed < 3 && fault == null; seed++)
                foreach (int fromZ in new[] { 0, depth / 2, depth - 26 })
                {
                    fault = FirstFault(Grow(depth, fromZ, seed, wide, now), out int n) ?? fault;
                    read += n;
                }
            Check("jungle, map " + depth + ": no two overlapping plant pictures, snow too, lie under " + SafeSteps + " depth steps apart, and south is in front ("
                + read + " pairs; before: " + old + ")", fault == null && read > 100000, fault ?? read + " pairs");
        }
    }

    // Copies of the plants south of an animal, over that animal: read from the meshes that are sent to the screen.
    static void CopiesOverAnAnimal()
    {
        foreach (int depth in new[] { 200, 250, 325, 1000 })
        {
            var map = new Map(depth);
            int z = depth / 2;
            var printed = Grow(depth, z - 26, 5, depth < 1000, (layer, meshes, x, cz, atX, atZ, snow, d, foot) => K.PlantAltitude(layer, meshes, x, cz, atX, atZ, snow, d));
            var mats = new Dictionary<Material, Picture>();
            var plants = new Dictionary<int, Thing>();
            foreach (Picture q in printed)
            {
                if (q.x1 - q.x0 <= 1f) continue;
                if (!plants.TryGetValue(q.plant, out Thing t))
                    plants[q.plant] = t = new Thing { Map = map, Position = new IntVec3(q.cellX, 0, q.cellZ) };
                var mat = new Material { name = q.name, mainTexture = new Texture() };
                mats[mat] = q;
                SouthernPlantsOverAnimals.Record(t, new Vector3((q.x0 + q.x1) / 2f, q.y, (q.z0 + q.z1) / 2f), new Vector2(q.x1 - q.x0, q.z1 - q.z0), mat, false, null, null, 0f, q.snow);
            }
            var beast = Beast("elephant in the jungle", map, 128.5f, z + 0.5f, 0f, 4f);
            beast.Drawer.renderer.SilhouettePos = new Vector3(128.5f, beast.Drawer.DrawPosY, z + 0.5f);
            Time.frameCount++;
            List<Picture> Copies(params Pawn[] beasts)
            {
                Graphics.Drawn.Clear();
                foreach (Pawn b in beasts)
                    SouthernPlantsOverAnimals.PawnDrawPostfix(b, DrawPhase.Draw);
                SouthernPlantsOverAnimals.Flush();
                var l = new List<Picture>();
                foreach (var (mesh, mat) in Graphics.Drawn)
                    for (int v = 0; v < mesh.Verts.Count; v += 4)
                    {
                        Picture q = mats[mat];
                        l.Add(new Picture { x0 = mesh.Verts[v].x, x1 = mesh.Verts[v + 2].x, z0 = mesh.Verts[v].z, z1 = mesh.Verts[v + 2].z, y = mesh.Verts[v].y, cellX = q.cellX,
                            cellZ = q.cellZ, plant = q.plant, snow = q.snow, name = q.name });
                    }
                return l;
            }
            var copies = Copies(beast);
            string fault = FirstFault(copies, out int pairs);
            float low = float.MaxValue, high = 0f;
            foreach (Picture c in copies) { low = Math.Min(low, c.y); high = Math.Max(high, c.y); }
            Check("jungle, map " + depth + ": no two overlapping copies over an animal lie under " + SafeSteps + " depth steps apart, and south is in front (" + copies.Count + " copies, " + pairs + " pairs)",
                fault == null && copies.Count > 10, fault ?? copies.Count + " copies");
            Check("... and all lie between the animal and the next row's animal", low > beast.Drawer.DrawPosY + K.StackShare * K.RowStep(depth) && high < beast.Drawer.DrawPosY + K.RowStep(depth), low + " " + high);
            // The plant in front at each place is the one that is in front on the map.
            bool same = true;
            int bare = 0;
            for (float px = 126.6f; px < 130.4f; px += 0.21f)
                for (float pz = z - 1.4f; pz < z + 2.4f; pz += 0.21f)
                {
                    Picture a = null, b = null;
                    foreach (Picture c in copies) if (c.x0 < px && c.x1 > px && c.z0 < pz && c.z1 > pz && (a == null || c.y > a.y || c.y == a.y && c.snow)) a = c;
                    foreach (Picture q in printed) if (q.x1 - q.x0 > 1f && q.x0 < px && q.x1 > px && q.z0 < pz && q.z1 > pz && (b == null || q.y > b.y || q.y == b.y && q.snow)) b = q;
                    if (a?.name == b?.name) continue;
                    // A row of a deep map has no room for every copy: the rearmost are left out, and the animal shows there.
                    bool leftOut = a == null && !copies.Exists(c => c.name == b.name);
                    if (leftOut) bare++; else same = false;
                }
            // Of two overlapping copies cut at the animal's edge, the front one is cut wider: at one edge, rounding shows a line.
            string line = null;
            float edge = z + 0.5f - 2f;
            foreach (Picture a in copies)
                foreach (Picture b in copies)
                    if (b.y > a.y && a.plant != b.plant && b.x0 < a.x1 && b.x1 > a.x0 && Math.Abs(a.z0 - edge) < 0.1f && Math.Abs(b.z0 - edge) < 0.1f
                        && b.z0 > a.z0 - 0.0001f && a.z1 > b.z0 + 0.1f && printed.Exists(q => q.name == b.name && q.z0 < edge - 0.1f))
                        line = a.name + " is cut at " + a.z0 + ", " + b.name + " in front at " + b.z0;
            Check("... and each front one is cut a hair wider at the animal's edge than those behind it", line == null, line);
            // Two animals side by side in one row, 1 to 3 cells apart: the copies over both, together.
            string mixed = null;
            for (int side = 1; side <= 3 && depth < 1000; side++)
            {
                var second = Beast("elephant beside it", map, 128.5f + side, z + 0.5f, 0f, 4f);
                second.Drawer.renderer.SilhouettePos = new Vector3(128.5f + side, second.Drawer.DrawPosY, z + 0.5f);
                Time.frameCount++;
                List<Picture> both = Copies(beast, second);
                // One plant twice is one picture: the same colour whichever wins.
                for (int i = 0; i < both.Count && mixed == null; i++)
                    for (int j = 0; j < i && mixed == null; j++)
                    {
                        Picture a = both[i], b = both[j];
                        if (a.plant == b.plant || a.x0 >= b.x1 - 0.1f || b.x0 >= a.x1 - 0.1f || a.z0 >= b.z1 - 0.1f || b.z0 >= a.z1 - 0.1f) continue;
                        if (Math.Abs(a.y - b.y) < SafeSteps * K.DepthStep)
                            mixed = side + " cells apart: " + a.name + " and " + b.name + " are " + ((a.y - b.y) / K.DepthStep).ToString("0.00") + " depth steps apart";
                    }
                // Nothing is lost where the second set is cut out: over the second animal too, the front copy is the front plant on the map.
                for (float px = 128.6f + side - 2f; px < 130.4f + side && mixed == null; px += 0.21f)
                    for (float pz = z - 1.4f; pz < z + 2.4f && mixed == null; pz += 0.21f)
                    {
                        Picture a = null, b = null;
                        foreach (Picture c in both) if (c.x0 < px && c.x1 > px && c.z0 < pz && c.z1 > pz && (a == null || c.y > a.y || c.y == a.y && c.snow)) a = c;
                        foreach (Picture q in printed) if (q.x1 - q.x0 > 1f && q.cellZ < z && q.x0 < px && q.x1 > px && q.z0 < pz && q.z1 > pz && (b == null || q.y > b.y || q.y == b.y && q.snow)) b = q;
                        if (a?.plant != b?.plant)
                            mixed = side + " cells apart, at " + px + ", " + pz + ": " + (a?.name ?? "no copy") + " is in front, on the map " + (b?.name ?? "nothing");
                    }
                foreach (Picture c in both)
                    if (c.y >= beast.Drawer.DrawPosY + K.RowStep(depth)) mixed = mixed ?? "a copy reaches the next row's animal";
            }
            Check("... and the copies over two animals of one row, side by side, keep apart too", mixed == null, mixed);
            Check("... and the front one of them is the front one on the map (" + bare + " of 361 places show the animal for want of room)", same && (bare == 0 || depth == 1000), bare.ToString());
            Graphics.Drawn.Clear();
        }
    }

    // Buildings beside buildings and beside plants, in one row.
    static void SameRowNeighbours()
    {
        foreach (int depth in new[] { 200, 250, 325, 1000 })
        {
            float least = float.MaxValue, order = float.MaxValue;
            for (int x = 0; x < 48; x++)
            {
                foreach (int layer in new[] { 15, 17 })
                {
                    float Y(int l, int at) => K.BuildingAltitude(l, 40, depth) + K.BuildingColumn(l, at, depth);
                    for (int dx = 1; dx <= (depth < 1000 ? 3 : 0); dx++)
                        least = Math.Min(least, Math.Abs(Y(layer, x) - Y(layer, x + dx)));
                    foreach (int plantLayer in new[] { 7, 11, 17, 18 })
                        foreach (bool snow in new[] { false, true })
                            for (int at = 0; at < 48; at++)
                                least = Math.Min(least, Math.Abs(K.PlantAltitude(plantLayer, 1, at, 40, 0.5f, 0.5f, snow, depth) - Y(layer, x)));
                    order = Math.Min(order, K.BuildingAltitude(15, 39, depth) + K.BuildingColumn(15, x, depth) - Y(17, x + 1));
                    order = Math.Min(order, K.BuildingAltitude(15, 39, depth) + K.BuildingColumn(15, x, depth) - K.HighestPlant(40, depth));
                }
            }
            Check("map " + depth + ": a building beside a building of its layer, and a plant beside a building, lie " + SafeSteps + " depth steps apart or more",
                least >= SafeSteps * K.DepthStep, (least / K.DepthStep).ToString());
            Check("map " + depth + ": the lowest building of a row lies over the plants and buildings of the row north of it", order >= SafeSteps * K.DepthStep, (order / K.DepthStep).ToString());
        }
    }

    // Two animals side by side in one row (Steve4, 2026-12-25: stripes where two elephants, and an elephant and a megasloth, overlap).
    static void SameRowAnimals()
    {
        foreach (int depth in new[] { 200, 250, 325, 1000 })
        {
            var map = new Map(depth);
            int apart = depth < 1000 ? 5 : 2;
            float least = float.MaxValue, over = float.MaxValue;
            for (int x = 100; x < 124; x++)
                for (int dx = 1; dx <= apart; dx++)
                {
                    float a = LowTop(map, x, 4f, out float aTop), b = LowTop(map, x + dx, 3f, out float bTop);
                    // Both ends of the two pictures: they must not cross between them.
                    least = Math.Min(least, Math.Min(Math.Abs(a - b), Math.Abs(aTop - bTop)));
                    if ((a > b) != (aTop > bTop)) least = 0f;
                    over = Math.Min(over, Beast("south", map, x + dx + 0.5f, 39.5f, 0f, 3f).Drawer.DrawPosY - K.OverPlantAltitude(a - K.PawnColumn(x, depth), K.OverPlantLevels(depth) - 1, depth));
                }
            Check("map " + depth + ": two animals of one row up to " + apart + " cells apart lie " + SafeSteps + " depth steps apart or more, along their whole pictures",
                least >= SafeSteps * K.DepthStep, (least / K.DepthStep).ToString("0.00"));
            Check("map " + depth + ": the next row's animal lies over all of that row, its plant copies too", over >= SafeSteps * K.DepthStep, (over / K.DepthStep).ToString("0.00"));
        }

        // The body of an animal as drawn: its south edge's height, and its north edge's.
        static float LowTop(Map map, int x, float cells, out float top)
        {
            Pawn p = Beast("beast", map, x + 0.5f, 40.5f, 0f, cells);
            var body = new List<PawnGraphicDrawRequest> { new PawnGraphicDrawRequest { preDrawnComputedMatrix = new Matrix4x4 { m11 = 1f, m13 = p.Drawer.DrawPosY } } };
            LargeAnimals.ParallelPreDrawPostfix(p, new PawnDrawParms { matrix = new Matrix4x4 { m13 = p.Drawer.DrawPosY } }, body);
            float y = body[0].preDrawnComputedMatrix.m13;
            // A larger picture is steeper or not, the lift is the same: compare at the smaller one's north edge.
            top = y + K.PawnMeshLift * body[0].preDrawnComputedMatrix.m11 * (3f / cells);
            return y;
        }
    }

    // exact: a plant with the game's plant shader on 1.7, whose copies this mod's own shader moves with their plant.
    static void VeilOverlap(bool exact)
    {
        string kind = exact ? "in this mod's shader, " : "";
        var map = new Map(250);
        var tree = new Thing { Map = map, Position = new IntVec3(11, 0, 20) };
        var treeMat = new Material { name = "tree", mainTexture = new Texture(), renderQueue = 2450, shader = exact ? ShaderDatabase.CutoutPlant : null };
        var swayColors = new[] { new Color32(255, 255, 255, 0), new Color32(255, 255, 255, 255), new Color32(255, 255, 255, 255), new Color32(255, 255, 255, 0) };
        SouthernPlantsOverAnimals.Record(tree, new Vector3(11f, K.PlantAltitude(15, 1, 11, 20, 0f, 0.5f, false, 250), 20.5f), new Vector2(3f, 3f), treeMat, false, null, swayColors, 0f, false);

        Pawn DrawnBeast(string name, float x, float z, float cells)
        {
            var p = Beast(name, map, x, z, 0f, cells);
            p.Drawer.renderer.SilhouettePos = new Vector3(x, p.Drawer.DrawPosY, z);
            return p;
        }

        static bool PointInTri(float px, float pz, Vector3 a, Vector3 b, Vector3 c)
        {
            float d1 = (px - b.x) * (a.z - b.z) - (a.x - b.x) * (pz - b.z);
            float d2 = (px - c.x) * (b.z - c.z) - (b.x - c.x) * (pz - c.z);
            float d3 = (px - a.x) * (c.z - a.z) - (c.x - a.x) * (pz - a.z);
            bool hasNeg = d1 < 0f || d2 < 0f || d3 < 0f, hasPos = d1 > 0f || d2 > 0f || d3 > 0f;
            return !(hasNeg && hasPos);
        }

        float CopyAt(float px, float pz)
        {
            float top = 0f;
            foreach (var (mesh, mat) in Graphics.Drawn)
                if (mat == treeMat || mat.name == "tree copy")
                    for (int t = 0; t + 2 < mesh.Tris.Count; t += 3)
                    {
                        Vector3 a = mesh.Verts[mesh.Tris[t]], b = mesh.Verts[mesh.Tris[t + 1]], c = mesh.Verts[mesh.Tris[t + 2]];
                        if (PointInTri(px, pz, a, b, c))
                            top = Math.Max(top, a.y);
                    }
            return top;
        }

        // Count how many emitted veil triangles cover point (px, pz), and verify whether every copy vertex is still (alpha == 0).
        int VeilHits(float px, float pz, out bool allCopiesStill, bool hiddenToo = false)
        {
            int hits = 0;
            allCopiesStill = true;
            foreach (var (mesh, mat) in Graphics.Drawn)
            {
                if (mat.name == "tree copy")
                    continue;              // sways with its plant, and its veil with it (CopiesInTheWind)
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
                    if (PointInTri(px, pz, a, b, c) && (hiddenToo || a.y > CopyAt(px, pz)))   // a copy in front hides the veil under it
                        hits++;
                }
            }
            return hits;
        }

        // No veil: the tree (x 9.5 to 12.5, z 19 to 22) behind which an animal covers x 9 to 12, z 20 to 23. Corners: south-west,
        // north-west, north-east, south-east.
        Time.frameCount++;
        Graphics.Drawn.Clear();
        SouthernPlantsOverAnimals.PawnDrawPostfix(DrawnBeast("elephant in the wind", 10.5f, 21.5f, 3f), DrawPhase.Draw);
        SouthernPlantsOverAnimals.Flush();
        string sway = Graphics.Drawn.Count == 1 ? string.Join(" ", Graphics.Drawn[0].Item1.Colors.ConvertAll(c => c.a.ToString())) : Graphics.Drawn.Count + " meshes";
        if (!exact)
            Check("the wind moves only the uncut corners of a copy: a moving cut edge lets a line of the plant behind show", sway == "0 255 0 0", sway);
        else
            foreach (float head in new[] { 0f, 7f, 23f, 1234.5f })
            {
                // Where the shader puts the copy at this moment of the wind: inside the animal's picture, and up to its cut edges.
                treeMat.SetFloat(ShaderPropertyIDs.SwayHead, head);
                Time.frameCount++;
                Graphics.Drawn.Clear();
                SouthernPlantsOverAnimals.PawnDrawPostfix(DrawnBeast("elephant in the wind", 10.5f, 21.5f, 3f), DrawPhase.Draw);
                SouthernPlantsOverAnimals.Flush();
                Mesh copy = Graphics.Drawn[0].Item1;
                float east = 0f, south = 100f, most = 0f;
                for (int v = 0; v < copy.Verts.Count; v++)
                {
                    Vector4 q = copy.Uv4[1][v], w = copy.Uv4[2][v];
                    float S(float at) => (float)Math.Sin(head * CrownsOverFogKernel.SwayFreq + at * CrownsOverFogKernel.SwayWave);
                    float dx = CrownsOverFogKernel.SwayAmp * (S(q.x) * (w.x + w.y) + S(q.y) * (w.z + w.w)), dz = CrownsOverFogKernel.SwayAmp * (S(q.z) * (w.x + w.w) + S(q.w) * (w.y + w.z));
                    east = Math.Max(east, copy.Verts[v].x + dx);
                    south = Math.Min(south, copy.Verts[v].z + dz);
                    most = Math.Max(most, Math.Abs(dx) + Math.Abs(dz));
                }
                Check("in the wind (" + head + ") a copy still ends at the animal's edges: a moving cut edge lets a line of the plant behind show",
                    Math.Abs(east - 12f) < 0.0005f && Math.Abs(south - 20f) < 0.0005f && most > 0.01f, "east " + east + ", south " + south + ", moved " + most);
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
            Check(kind + "two same-row animals behind a veiled tree: overlap is veiled once, not double-blended",
                midHits == 1 && leftHits == 1 && rightHits == 1 && still1,
                $"mid={midHits} left={leftHits} right={rightHits} still={still1}");

            // Case 2: two animals whose z differs by less than the veil lift (~0.017 cells) still veil the overlap once.
            Time.frameCount++;
            Graphics.Drawn.Clear();
            SouthernPlantsOverAnimals.PawnDrawPostfix(DrawnBeast("south elephant", 10.5f, 21.5f, 3f), DrawPhase.Draw);
            SouthernPlantsOverAnimals.PawnDrawPostfix(DrawnBeast("near elephant", 11.5f, 21.505f, 3f), DrawPhase.Draw);
            SouthernPlantsOverAnimals.Flush();
            int closeHits = VeilHits(11.12f, 21.28f, out bool still2);
            Check(kind + "two animals within the veil depth band: overlap is veiled once",
                closeHits == 1 && still2, $"hits={closeHits} still={still2}");

            // Case 3: a second same-row animal wholly inside the first animal's veiled crop emits no duplicate veil yet stays still.
            Time.frameCount++;
            Graphics.Drawn.Clear();
            SouthernPlantsOverAnimals.PawnDrawPostfix(DrawnBeast("big elephant", 11.0f, 21.5f, 3f), DrawPhase.Draw);
            SouthernPlantsOverAnimals.PawnDrawPostfix(DrawnBeast("inner beast", 11.0f, 21.5f, 2f), DrawPhase.Draw);
            SouthernPlantsOverAnimals.Flush();
            int innerHits = VeilHits(11.12f, 21.28f, out bool still3);
            Check(kind + "a same-row animal inside another's veiled crop: veiled once and its copy still does not sway",
                innerHits == 1 && still3, $"hits={innerHits} still={still3}");

            // Case 4: two animals a full row apart (south copy's depth blocks north veil) each still get their own veil.
            Time.frameCount++;
            Graphics.Drawn.Clear();
            SouthernPlantsOverAnimals.PawnDrawPostfix(DrawnBeast("south row", 11.0f, 21.5f, 3f), DrawPhase.Draw);
            SouthernPlantsOverAnimals.PawnDrawPostfix(DrawnBeast("north row", 11.0f, 22.5f, 3f), DrawPhase.Draw);
            SouthernPlantsOverAnimals.Flush();
            int rowHits = VeilHits(11.12f, 21.28f, out _, hiddenToo: true);
            Check(kind + "two animals a full row apart: both rows emit their own veil (depth separates them)",
                rowHits == 2, $"hits={rowHits}");

            // Case 5: after Flush, the next frame clears per-flush tracking and veils normally again.
            Time.frameCount++;
            Graphics.Drawn.Clear();
            SouthernPlantsOverAnimals.PawnDrawPostfix(DrawnBeast("next frame", 10.5f, 21.5f, 3f), DrawPhase.Draw);
            SouthernPlantsOverAnimals.Flush();
            int nextHits = VeilHits(11.12f, 21.28f, out bool still5);
            Check(kind + "next frame after Flush: veil is emitted again cleanly",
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
