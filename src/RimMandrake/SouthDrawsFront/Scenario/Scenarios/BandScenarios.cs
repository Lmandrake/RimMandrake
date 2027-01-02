// Every kind of thing against every kind, through the mod's own Band.cs: which row a thing has (RowOf), where its pictures go in it
// (Height), and what the hook on Graphics.DrawMesh does with a picture. Larger y = in front.
using System;
using System.Collections.Generic;
using RimMandrake.SouthDrawsFront;
using RimWorld;
using UnityEngine;
using Verse;
using K = RimMandrake.SouthDrawsFront.SouthDrawsFrontKernel;

public static partial class Scenarios
{
    // Where a picture that vanilla has at height y goes when this thing draws or prints it.
    static float Y(Thing t, float y) => Band.RowOf(t, t.Map, out Band.Row r) && Band.Height(r, y, out float to, out _) ? to : y;

    class Kind
    {
        public string name;
        public Func<Map, int, int, Thing> at;                       // map, x, z
        public Func<Thing, (float lo, float hi)> vanilla;           // the lowest and the highest height that vanilla or a comp draws at
        public Func<int, int, int, (float lo, float hi)> printed;   // a plant's: x, z, depth
    }

    static Thing Make<T>(string name, Map map, int x, int z, int layer, ThingCategory category) where T : Thing, new()
    {
        var t = new T { Map = map, Position = new IntVec3(x, 0, z) };
        t.def.defName = name;
        t.def.altitudeLayer = (AltitudeLayer)layer;
        t.def.category = category;
        return t;
    }

    static Kind Of<T>(string name, int layer, ThingCategory category, float over) where T : Thing, new() => new Kind
    {
        name = name, at = (m, x, z) => Make<T>(name, m, x, z, layer, category), vanilla = _ => (layer * Layer, layer * Layer + over),
    };

    static Kind PlantOf(string name, int layer, int meshes) => new Kind
    {
        name = name,
        printed = (x, z, depth) =>
        {
            float lo = float.MaxValue, hi = 0f;
            foreach (bool snow in new[] { false, true })
                foreach (float ax in new[] { 0.1f, 0.5f, 0.9f })
                    foreach (float az in new[] { 0.1f, 0.5f, 0.9f })
                    {
                        float y = K.PlantAltitude(layer, meshes, x, z, ax, az, snow, depth);
                        lo = Math.Min(lo, y); hi = Math.Max(hi, y);
                    }
            return (lo, hi);
        },
    };

    // A person or animal: nodes at layers -10..100 of its base, and what a comp draws just over that (a watcher's eye, a status dot).
    static readonly Kind[] Kinds =
    {
        Of<Building_Door>("a door's leaf", 14, ThingCategory.Building, 0.03f),
        Of<Building>("a wall with its scratches", 15, ThingCategory.Building, 0.19f),
        Of<Building>("a machine", 16, ThingCategory.Building, 0.35f),
        Of<Building>("a pump and the coupler on it", 17, ThingCategory.Building, 0.35f),
        Of<Building>("a planter on LowPlant", 11, ThingCategory.Building, 0.037f),
        Of<Building>("a power cell on ItemImportant", 19, ThingCategory.Building, 0.2f),
        PlantOf("a ground mat", 7, 1), PlantOf("grass", 11, 9), PlantOf("a tree", 15, 1), PlantOf("a 20-cell mushroom", 30, 1),
        Of<Plant>("a plant drawn in real time", 15, ThingCategory.Plant, 0.1f),
        Of<Thing>("an item", 18, ThingCategory.Item, 0.3f), Of<Thing>("a chunk", 18, ThingCategory.Item, 0.01f),
        Of<Thing>("paint on a wall", 17, ThingCategory.Filth, 0.01f),
        new Kind { name = "a person", at = (m, x, z) => Beast("a person", m, x + 0.5f, z + 0.5f, AltInc, 1.5f), vanilla = _ => (23 * Layer - 10 * Node, 23 * Layer + 105 * Node) },
        new Kind { name = "a person asleep", at = (m, x, z) => { var p = Beast("a person asleep", m, x + 0.5f, z + 0.5f, AltInc, 1.5f); p.Posture = PawnPosture.LayingOnGroundNormal; return p; },
            vanilla = _ => (20 * Layer - 10 * Node, 20 * Layer + 105 * Node) },
        new Kind { name = "an animal with a comp's lamp over it", at = (m, x, z) => Beast("lamp beast", m, x + 0.5f, z + 0.5f, -AltInc, 1f),
            vanilla = _ => (23 * Layer - 10 * Node, 23 * Layer + 0.36f) },
        // Corpse.DynamicDrawPhaseAt adds the pawn's random number to the height.
        new Kind { name = "a corpse", at = (m, x, z) => new Corpse { InnerPawn = Beast("dead", m, 0f, 0f, x % 2 == 0 ? AltInc : -AltInc, 3f), Map = m, Position = new IntVec3(x, 0, z) },
            vanilla = t => (19 * Layer + ((Corpse)t).InnerPawn.Drawer.SeededYOffset - 10 * Node, 19 * Layer + ((Corpse)t).InnerPawn.Drawer.SeededYOffset + 105 * Node) },
        new Kind { name = "a fire", at = (m, x, z) => Make<Fire>("Fire", m, x, z, 25, ThingCategory.Attachment), vanilla = _ => (25 * Layer, 25 * Layer + 0.04f) },
    };

    static (float lo, float hi) Heights(Kind k, Map map, int x, int z)
    {
        if (k.printed != null)
            return k.printed(x, z, map.Size.z);
        Thing t = k.at(map, x, z);
        var (lo, hi) = k.vanilla(t);
        return (Y(t, lo), Y(t, hi));
    }

    static void EveryKind()
    {
        // The rule itself.
        foreach (int depth in new[] { 75, 200, 250, 325, 500, 1000 })
        {
            var map = new Map(depth);
            string wrong = null;
            int pairs = 0;
            foreach (Kind south in Kinds)
                foreach (Kind north in Kinds)
                    foreach (int z in new[] { 0, 1, depth / 2, depth - 2 })
                        for (int x = 24; x < 36; x++)
                        {
                            var a = Heights(south, map, x, z);
                            pairs++;
                            foreach (int dx in new[] { 0, 1, 5 })
                                if (a.lo <= Heights(north, map, x + dx, z + 1).hi)
                                    wrong = wrong ?? south.name + " at z " + z + " under " + north.name + " a cell north of it";
                        }
            Check("map " + depth + ": of every two of " + Kinds.Length + " kinds, the one a row further south is in front, all its pictures over all of the other's (" + pairs + " pairs)",
                wrong == null, wrong);
        }
        var m = new Map(250);

        // Inside one place vanilla's order stays.
        string[] order = { "a door's leaf", "a wall with its scratches", "a machine", "a pump and the coupler on it", "a tree", "an item", "a person asleep", "a person", "a fire" };
        string mixed = null;
        for (int i = 1; i < order.Length; i++)
            foreach (int x in new[] { 24, 25, 26, 27 })
                foreach (int beside in new[] { 24, 25, 26, 27 })
                {
                    Kind over = Array.Find(Kinds, k => k.name == order[i]), under = Array.Find(Kinds, k => k.name == order[i - 1]);
                    if (Heights(over, m, x, 40).lo <= Heights(under, m, beside, 40).hi)
                        mixed = over.name + " under " + under.name;
                }
        Check("inside one row: door, wall, machine, pump, tree, item, who lies, who stands, fire", mixed == null, mixed);

        // The owner's picture of 2026-12-31: a burrow smaller than a cell with two eyes that a comp draws, over the stem of a shadespire south of it.
        Thing burrow = Beast("RM_Watcher", m, 30.5f, 42.5f, AltInc, 0.9f);
        float stem = K.PlantAltitude(15, 1, 30, 40, 0.5f, 0.5f, false, 250), eyes = 23 * Layer + 0.02f;
        Check("a burrow with eyes two rows north of a tall plant lies behind its stem, eyes too", Y(burrow, eyes) < stem && Y(burrow, 23 * Layer) < stem, Y(burrow, eyes) + " " + stem);
        Check("... vanilla draws it over the stem (the fault)", eyes > stem, "");

        // Things that lie on others, and walls.
        Building Block(string name, int x, int z, int w, int h, Traversability pass, int layer = 15)
        {
            var b = (Building)Make<Building>(name, m, x, z, layer, ThingCategory.Building);
            b.sizeX = w; b.sizeZ = h; b.def.passability = pass;
            foreach (int i in Cells(x, z, w, h)) m.edificeGrid.InnerArray[i] = b;
            return b;
        }
        IEnumerable<int> Cells(int x, int z, int w, int h) { for (int dz = 0; dz < h; dz++) for (int dx = 0; dx < w; dx++) yield return (z + dz) * 250 + x + dx; }
        var table = Block("table", 60, 60, 2, 2, Traversability.PassThroughOnly);
        Thing far = Make<Thing>("a meal at the far side", m, 60, 61, 18, ThingCategory.Item), near = Make<Thing>("a meal at the near side", m, 60, 60, 18, ThingCategory.Item);
        Check("a meal on the far side of a table lies on the table", Y(far, 18 * Layer) > Y(table, 15 * Layer + 0.18f), "");
        Check("... and under the meal on the near side", Y(near, 18 * Layer) > Y(far, 18 * Layer + 0.03f), "");
        var sleeper = Beast("sleeper", m, 70.5f, 61.5f, 0f, 1.5f);
        sleeper.Posture = PawnPosture.LayingOnGroundNormal;
        var bed = Block("bed", 70, 60, 1, 2, Traversability.PassThroughOnly);
        Check("who sleeps with the head at the far end of a bed lies on the bed", Y(sleeper, 20 * Layer) > Y(bed, 15 * Layer + 0.18f), "");
        Check("... and behind who stands at its south side", Y(Beast("at the side", m, 70.5f, 59.5f, 0f, 1.5f), 23 * Layer) > Y(sleeper, 20 * Layer + 105 * Node), "");
        var big = Block("a machine three rows deep", 75, 60, 3, 3, Traversability.PassThroughOnly);
        Check("a machine three rows deep is in front of who stands beside its far rows, and behind who stands south of it",
            Y(big, 15 * Layer) > Y(Beast("beside", m, 78.5f, 61.5f, 0f, 1.5f), 23 * Layer + 105 * Node)
            && Y(big, 15 * Layer + 0.35f) < Y(Beast("south", m, 76.5f, 59.5f, 0f, 1.5f), 23 * Layer - 10 * Node), "");
        var deck = Block("deck of a bridge", 80, 60, 3, 3, Traversability.Standable);
        bool onDeck = true;
        for (int z = 60; z < 63; z++) onDeck &= Y(Beast("walker", m, 81.5f, z + 0.5f, 0f, 1.5f), 23 * Layer) > Y(deck, 15 * Layer + 0.18f);
        Check("who walks on a deck of three rows is over it in each row", onDeck, "");
        var wall = Block("wall", 90, 60, 1, 1, Traversability.Impassable);
        var lamp = Make<Building>("a lamp on the wall's south face", m, 90, 59, 17, ThingCategory.Building);
        lamp.def.building = new BuildingProperties { isAttachment = true };
        var lampNorth = Make<Building>("a lamp on the wall's north face", m, 90, 61, 17, ThingCategory.Building);
        lampNorth.def.building = lamp.def.building;
        lamp.wall = lampNorth.wall = wall;
        Check("a lamp on either face of a wall is over the wall", Y(lamp, 17 * Layer) > Y(wall, 15 * Layer + 0.18f) && Y(lampNorth, 17 * Layer) > Y(wall, 15 * Layer + 0.18f), "");
        Building_Door side = (Building_Door)Make<Building_Door>("a door in a wall that runs north", m, 95, 60, 14, ThingCategory.Building);
        side.Rotation = new Rot4 { IsHorizontal = true };
        var part = Block("the wall north of it", 95, 61, 1, 1, Traversability.Impassable);
        Check("a door that slides under a wall's north and south part lies under both", Y(side, 14 * Layer + 0.03f) < Y(part, 15 * Layer), "");
        var fire = (Fire)Make<Fire>("Fire", m, 100, 60, 25, ThingCategory.Attachment);
        fire.parent = Beast("burning", m, 100.5f, 60.5f, 0f, 1.5f);
        Check("a fire on a person is over that person and behind who stands south of them",
            Y(fire, 25 * Layer) > Y(fire.parent, 23 * Layer + 105 * Node) && Y(fire, 25 * Layer) < Y(Beast("south", m, 100.5f, 59.5f, 0f, 1.5f), 23 * Layer - 10 * Node), "");
        var cards = new MoteAttached { Map = m, Position = new IntVec3(100, 0, 60), link1 = new MoteAttachLink { Target = new TargetInfo { Thing = fire.parent } } };
        cards.def.category = ThingCategory.Mote; cards.def.altitudeLayer = AltitudeLayer.Pawn;
        Check("the cards in a person's hands are over that person and behind who stands south of them",
            Y(cards, 23 * Layer) > Y(fire.parent, 23 * Layer + 60 * Node) && Y(cards, 23 * Layer) < Y(Beast("south", m, 100.5f, 59.5f, 0f, 1.5f), 23 * Layer - 10 * Node), "");

        // Walking from row to row.
        bool rising = true, half = true;
        var walker = Beast("walker", m, 110.5f, 60.5f, 0f, 1.5f);
        walker.pather.MovingNow = true;
        float before = float.MaxValue;
        float southWall = Y(Block("low wall", 111, 60, 1, 1, Traversability.Impassable), 15 * Layer + 0.18f);
        for (float foot = 60f; foot <= 61.001f; foot += 0.02f)
        {
            walker.Drawer.tweener.TweenedPos = new Vector3(110.5f, 0f, foot + 0.5f);
            float y = Y(walker, 23 * Layer);
            rising &= y < before;
            before = y;
            half &= foot < 60.4f ? y > southWall : foot <= 60.6f || y < southWall;
        }
        Check("a walker sinks behind the southern row step by step, never back", rising, "");
        Check("... and goes behind the wall there about halfway", half, "");

        // What stays out.
        bool Kept(Thing t, float y) => Y(t, y) == y;
        var air = new List<Thing>();
        foreach (var c in new[] { ThingCategory.Projectile, ThingCategory.Gas, ThingCategory.Mote }) air.Add(Make<Thing>(c.ToString(), m, 5, 5, 22, c));
        foreach (int layer in new[] { 4, 5, 7, 8, 10, 26, 28, 30, 39 }) air.Add(Make<Thing>("layer " + layer, m, 5, 5, layer, ThingCategory.Building));
        Check("floors, filth, conduits, clouds, projectiles, plans and what hangs overhead keep vanilla's height", air.TrueForAll(t => Kept(t, (int)t.def.altitudeLayer * Layer)), "");
        var bird = Beast("bird", m, 100.5f, 125.5f, 0f, 1f);
        bird.flight = new Pawn_FlightTracker { Flying = true, PositionOffsetFactor = 1f };
        Check("a bird in flight north of a person draws over everything on the ground", Kept(bird, bird.Drawer.DrawPosY) && bird.Drawer.DrawPosY > K.OverTop, bird.Drawer.DrawPosY.ToString());
        bird.flight.Flying = false; bird.flight.PositionOffsetFactor = 0f;
        Check("... and landed it has its row like anyone", Y(bird, bird.Drawer.DrawPosY) < K.BandTop, "");
        Check("a pawn on no map keeps vanilla's seeded offset",
            Math.Abs(new Pawn("carried", null, 0f, 0f, 0.012f).Drawer.DrawPosY - (Pawn.PawnLayerAltitude + 0.012f)) < 1e-6f, "");
        Check("the lintel of a door and the cable of a bridge stay over people", Kept(Block("bridge", 120, 60, 1, 1, Traversability.Standable), 23 * Layer + 0.35f), "");
        Check("the band leaves BuildingOnTop + 0.30 to the Item layer free for other mods", K.BandTop <= 17 * Layer + 0.3001f && K.BandBottom > 13 * Layer, K.BandTop.ToString());

        WideBeastsSideBySide(m);
        MountedRiderOnWideBeast(m);
        DrawnInRealTime(m, burrow, stem);
        LowLayersInRealTime();
        OnePawnsPictures();
        MapLayers();
        TheProbe();
    }

    // Beasts wider than the columns that a row tells apart (3 standing, 2 lying, none in the air): a herd of banthas and two beldons
    // in one row showed stripes of each other (seen in the game, 2027-01-01).
    static void WideBeastsSideBySide(Map m)
    {
        float closest = 9f, over = 9f, upright = 9f;
        string where = "";
        float[] parts = { -Node, 0f, Node, 2f * Node };   // behind the body, the body, two pictures on it
        foreach (bool lies in new[] { false, true })
            foreach (float cells in new[] { lies ? 2.5f : 3.2f, 4.2f, 10.9f })
            {
                float v = (lies ? 20 : 23) * Layer;
                for (int x = 100; x < 104; x++)
                    for (int dx = 1; dx < 12 && dx < cells; dx++)
                    {
                        Pawn a = Beast("a", m, x + 0.5f, 60.5f, 0f, cells), b = Beast("b", m, x + dx + 0.5f, 60.5f, 0f, cells);
                        foreach (float na in parts)
                            foreach (float nb in parts)
                            {
                                if (lies && dx >= 8) continue;
                                float gap = Math.Abs(Y(a, v + na) - Y(b, v + nb));
                                if (gap < closest) { closest = gap; where = (lies ? "lying " : "standing ") + cells + " cells, " + dx + " apart"; }
                            }
                        // Somebody small in the same row stands before the beast with every picture, whatever their columns.
                        if (dx % (lies ? 2 : 3) == 0)
                        {
                            Pawn small = Beast("small", m, x + dx + 0.5f, 60.5f, 0f, 1.5f);
                            over = Math.Min(over, Y(small, v - 10 * Node) - Y(a, v + 3 * Node));
                        }
                    }
                for (int x = 100; x < 112; x++)
                {
                    Pawn one = Beast("one", m, x + 0.5f, 60.5f, 0f, cells);
                    for (int i = 1; i < parts.Length; i++)
                        upright = Math.Min(upright, Y(one, v + parts[i]) - Y(one, v + parts[i - 1]));
                }
            }
        Check("two beasts of one row, as wide as they are, never share a height", closest > 0.9f * K.MinGap, where + ": " + closest / K.DepthStep + " depth steps");
        Check("... a small one in the same place of the row is in front of it with every picture", over > K.MinGap, (over / K.DepthStep).ToString());
        Check("... and a beast's own pictures keep their order: behind the body, the body, two on it", upright > 0.9f * K.MinGap, (upright / K.DepthStep).ToString());
        Pawn bigNorth = Beast("north", m, 103.5f, 61.5f, 0f, 10f), tiny = Beast("south", m, 100.5f, 60.5f, 0f, 1f);
        Check("... and the southern row stays in front", Y(tiny, 23 * Layer - 10 * Node) > Y(bigNorth, 23 * Layer + 5 * Node), "");

        closest = 9f;
        var air = new List<Pawn>();
        for (int i = 0; i < 24; i++)
        {
            Pawn p = Beast("flier " + i, m, 100.5f + i, 60.5f, 0f, 16f);
            p.thingIDNumber = 5000 + i;
            p.flight = new Pawn_FlightTracker { Flying = true, PositionOffsetFactor = 1f };
            foreach (Pawn q in air) closest = Math.Min(closest, Math.Abs(q.Drawer.DrawPosY - p.Drawer.DrawPosY));
            air.Add(p);
        }
        Check("24 fliers in one row: none shares a height with another", closest > K.MinGap * 0.9f, (closest / K.DepthStep).ToString());
        Pawn south = Beast("southern flier", m, 100.5f, 59.5f, 0f, 16f);
        south.thingIDNumber = 24;   // the lowest place of its row
        south.flight = new Pawn_FlightTracker { Flying = true, PositionOffsetFactor = 1f };
        Check("... and a flier one row south is in front of them all", air.TrueForAll(p => p.Drawer.DrawPosY < south.Drawer.DrawPosY), "");
    }

    // A rider drawn inside a wide mount's DynamicDrawPhase (GiddyUp): without PushSubPawn, WidePlace clamps every rider node
    // layer >= 2 onto rung 3 (slope 0), flattening faces, robes and hair into one depth. PushSubPawn switches to a narrow pawn's
    // full node range in the mount's row and column, above the wide mount and behind the southern row; PopSubPawn restores the mount.
    static void MountedRiderOnWideBeast(Map m)
    {
        Pawn bantha = Beast("RSW_Bantha", m, 50.5f, 60.5f, 0f, 4.218f);
        Pawn tauntaun = Beast("RSW_Tauntaun", m, 55.5f, 60.5f, 0f, 2f);
        Pawn rider = Beast("rider", m, 50.5f, 60.5f, 0f, 1.5f);
        Pawn southPawn = Beast("south", m, 50.5f, 59.5f, 0f, 1.5f);
        float baseY = 23 * Layer;
        float DrawInCurrentBand(float y)
        {
            Matrix4x4 at = Matrix4x4.At(50.5f, y, 60.5f, 1f);
            Band.DrawMeshPrefix(Plane, ref at, 0);
            return at.m13;
        }
        // Without PushSubPawn, rider layers u=2..20 drawn inside bantha collapse to one height (the fault).
        Band.ThingDrawPrefix(bantha, DrawPhase.Draw, out Band.State outer);
        float mountTop = DrawInCurrentBand(baseY + 2 * Node);
        float crushedA = DrawInCurrentBand(baseY + 2 * Node);
        float crushedB = DrawInCurrentBand(baseY + 18 * Node);
        Check("mounted rider: without PushSubPawn, layers u=2..18 inside a wide beast collapse to one depth (the fault)",
            crushedA == crushedB, crushedA + " vs " + crushedB);
        // With PushSubPawn, 25 rider layers (-4..+20) stay strictly ordered by >= 0.9 * MinGap, all above mountTop, all behind southPawn.
        int mode = Band.PushSubPawn(rider);
        float prev = float.MinValue, minStep = float.MaxValue, first = 0f, last = 0f;
        for (int u = -4; u <= 20; u++)
        {
            float y = DrawInCurrentBand(baseY + u * Node);
            if (u == -4) first = y;
            if (u > -4) minStep = Math.Min(minStep, y - prev);
            prev = last = y;
        }
        Band.PopSubPawn();
        float afterPop = DrawInCurrentBand(baseY + 18 * Node);
        Band.ThingDrawFinalizer(outer);
        Check("mounted rider on wide beast: PushSubPawn reports wide (2), every layer -4..20 rises by >= 0.9 MinGap, above mount, behind south row",
            mode == 2 && minStep > 0.9f * K.MinGap && first > mountTop + 0.9f * K.MinGap && last < Y(southPawn, baseY - 10 * Node),
            "mode=" + mode + " minStep=" + (minStep / K.DepthStep).ToString("0.00") + " first-mount=" + ((first - mountTop) / K.DepthStep).ToString("0.00"));
        Check("... and PopSubPawn restores the wide beast's own band", afterPop == mountTop, afterPop + " vs " + mountTop);
        // Narrow mount (Tauntaun, drawSize 2): PushSubPawn reports narrow (1); with baseU = 6, rider layers -4..+20 sit above mount body u=0..1.
        Band.ThingDrawPrefix(tauntaun, DrawPhase.Draw, out Band.State narrowOuter);
        float tauntaunTop = DrawInCurrentBand(baseY + 1 * Node);
        int narrowMode = Band.PushSubPawn(rider);
        float riderLow = DrawInCurrentBand(baseY + (6 - 4) * Node);
        float riderHigh = DrawInCurrentBand(baseY + (6 + 20) * Node);
        Band.PopSubPawn();
        Band.ThingDrawFinalizer(narrowOuter);
        Check("mounted rider on narrow beast: PushSubPawn reports narrow (1), rider baseU=6 sits above mount u=1 and rises cleanly",
            narrowMode == 1 && riderLow > tauntaunTop + 0.9f * K.MinGap && riderHigh > riderLow + 20 * 0.9f * K.MinGap,
            "mode=" + narrowMode + " gap=" + ((riderLow - tauntaunTop) / K.DepthStep).ToString("0.00"));
        // Outside a band (or setting off), PushSubPawn returns 0 and does nothing.
        Check("mounted rider: outside a draw band, PushSubPawn returns 0", Band.PushSubPawn(rider) == 0, "");
    }

    static readonly Mesh Plane = new Mesh { bounds = new Bounds { extents = new Vector3(0.5f, 0f, 0.5f) } };

    // One Graphics.DrawMesh through the hooks, inside a thing's draw or (null) with no owner.
    static float Draw(Thing owner, float x, float y, float z, float side, int layer = 0)
    {
        Matrix4x4 at = Matrix4x4.At(x, y, z, side);
        Band.State s = default;
        if (owner != null) Band.ThingDrawPrefix(owner, DrawPhase.Draw, out s);
        Band.DrawMeshPrefix(Plane, ref at, layer);
        if (owner != null) Band.ThingDrawFinalizer(s);
        return at.m13;
    }

    static void DrawnInRealTime(Map map, Thing burrow, float stem)
    {
        Find.CurrentMap = map;
        Time.frameCount++;
        float eye = 23 * Layer + 0.02f;
        Check("the hook: the eyes that a comp draws go behind the stem", Draw(burrow, 30.5f, eye, 42.6f, 0.3f) < stem, "");
        SouthDrawsFrontSettings.southDrawsFront = false;
        Check("setting off: every picture keeps vanilla's height", Draw(burrow, 30.5f, eye, 42.6f, 0.3f) == eye && Draw(null, 60.5f, 17 * Layer, 60.5f, 1f) == 17 * Layer, "");
        SouthDrawsFrontSettings.southDrawsFront = true;
        Check("the hook leaves what is not on the map's layer (a portrait, a ghost) alone", Draw(burrow, 30.5f, eye, 42.6f, 0.3f, 1) == eye, "");
        Band.ThingDrawPrefix(burrow, DrawPhase.ParallelPreDraw, out Band.State parallel);
        Check("the parallel phase never touches the hook's state", !parallel.set, "");

        // A thing drawn inside another's draw (who is carried, a gun in a turret): the outer one goes on afterwards.
        Band.ThingDrawPrefix(burrow, DrawPhase.Draw, out Band.State outer);
        Draw(Make<Building>("inner", map, 10, 10, 15, ThingCategory.Building), 10.5f, 15 * Layer, 10.5f, 1f);
        Matrix4x4 again = Matrix4x4.At(30.5f, eye, 42.6f, 0.3f);
        Band.DrawMeshPrefix(Plane, ref again, 0);
        Band.ThingDrawFinalizer(outer);
        Check("after a thing drawn inside another's draw, the outer one still has its row", again.m13 < stem, "");

        // Pictures that no thing owns.
        Building table = map.edificeGrid[new IntVec3(60, 0, 60)];
        float lid = Draw(null, 61f, 17 * Layer + 0.3f, 60.8f, 1f);
        Check("a small picture of a map component on a building goes over that building, in its row",
            lid > Y(table, 15 * Layer + 0.18f) && lid < Y(Beast("south", map, 60.5f, 59.5f, 0f, 1.5f), 23 * Layer - 10 * Node), lid.ToString());
        Check("no dark is seen before it is drawn", !OverPlaces.Any(map), "");
        float dark = 17 * Layer + 0.325f;
        Check("a wide dark over the band keeps its height", Draw(null, 100f, dark, 100f, 40f) == dark, "");
        var under = Beast("in the dark", map, 100.5f, 100.5f, 0f, 1.5f);
        var beside = Beast("beside the dark", map, 130.5f, 100.5f, 0f, 1.5f);
        Check("... a person under it is drawn over it, one beside it is not lifted", Y(under, 23 * Layer) > dark && Y(beside, 23 * Layer) < K.BandTop, "");
        Check("... and two of them keep south in front", Y(Beast("south in the dark", map, 101.5f, 99.5f, 0f, 1.5f), 23 * Layer - 10 * Node) > Y(under, 23 * Layer + 105 * Node), "");
        Corpse Dead(string label, int x, int z) => new Corpse { InnerPawn = Beast(label, map, 0f, 0f, 0f, 1.5f), Map = map, Position = new IntVec3(x, 0, z) };
        Check("... a corpse under it is drawn over it, as vanilla has it, and before a person north of it",
            Y(Dead("dead in the dark", 100, 99), 19 * Layer - 10 * Node) > Math.Max(dark, Y(under, 23 * Layer + 105 * Node)), "");
        Check("... an item under it stays in the dark", Y(Make<Thing>("item in the dark", map, 100, 98, 18, ThingCategory.Item), 18 * Layer) < K.BandTop, "");
        Time.frameCount += 5;
        Check("... until it is no longer drawn", Y(under, 23 * Layer) < K.BandTop, "");

        // Items are printed, so a picture over them counts only when it stays in its place.
        Thing item = Make<Thing>("item under a root", map, 150, 150, 18, ThingCategory.Item);
        for (int f = 0; f < 100; f++) { Time.frameCount++; Draw(null, 120f + f * 0.5f, dark, 150f, 10f); }
        Check("a mist that drifts over an item leaves it in the band", Y(item, 18 * Layer) < K.BandTop, "");
        for (int f = 0; f < 40; f++) { Time.frameCount++; Draw(null, 150f, dark, 150f, 10f); }
        Check("... a root that stays over it does not cover it", Y(item, 18 * Layer) > dark, "");
        OverPlaces.SaysWhatIsPainted = () => true;     // the mod of the root answers at Stands; here nothing is painted on this cell
        Check("... beside a root, in its square, the item keeps its row", Y(item, 18 * Layer) < K.BandTop, "");
        OverPlaces.SaysWhatIsPainted = null;
        Time.frameCount += 5;

        // Lines.
        Vector3 a = new Vector3(30.5f, 21 * Layer, 40.5f), b = new Vector3(30.5f, 21 * Layer, 44.5f);
        Band.LinePrefix(ref a, ref b);
        var north = Beast("led", map, 30.5f, 44.5f, 0f, 1.5f);
        var asleep = Beast("led and asleep", map, 30.5f, 44.5f, 0f, 1.5f);
        asleep.Posture = PawnPosture.LayingOnGroundNormal;
        Check("a rope between two people goes under both, over the ground of its row", a.y == b.y && a.y < Y(north, 23 * Layer - 10 * Node) && a.y < Y(asleep, 20 * Layer - 10 * Node) && a.y > K.RowBase(44, 250), a.y.ToString());
        Check("... and is then left at its height", Draw(null, 30.5f, a.y, 42.5f, 1f) == a.y, "");
        Band.LineFinalizer();
        a.y = b.y = 39 * Layer;
        Band.LinePrefix(ref a, ref b);
        Band.LineFinalizer();
        Check("a line that marks a target keeps its height", a.y == 39 * Layer, "");
    }

    // LowPlant to Shadows lie under the band. What stands there and is drawn in real time goes through the hook on Graphics.DrawMesh.
    static void LowLayersInRealTime()
    {
        var map = new Map(250);
        Find.CurrentMap = map;
        float wall = Y(Make<Building>("wall a row north", map, 40, 41, 15, ThingCategory.Building), 15 * Layer + 0.18f);
        foreach (int layer in new[] { 11, 12, 13 })
            foreach (Thing t in new Thing[] { Make<Building>("low building", map, 40, 40, layer, ThingCategory.Building),
                Make<Plant>("low plant", map, 40, 40, layer, ThingCategory.Plant) })
            {
                float at = Draw(t, 40.5f, layer * Layer, 40.5f, 1f);
                Check("the hook: a " + t.def.defName + " on layer " + layer + " drawn in real time lies in its row, in front of the wall a row north",
                    at > wall && at < K.BandTop, at + " " + wall);
                float shadow = layer * Layer - 0.02f;
                Check("... and a picture under its own layer keeps its height", Draw(t, 40.5f, shadow, 40.5f, 1f) == shadow, "");
            }
    }

    static void OnePawnsPictures()
    {
        List<PawnGraphicDrawRequest> Nodes(float body, params float[] layers)
        {
            var l = new List<PawnGraphicDrawRequest>();
            foreach (float layer in layers)
                l.Add(new PawnGraphicDrawRequest { preDrawnComputedMatrix = new Matrix4x4 { m11 = 1f, m13 = body + layer * Node } });
            return l;
        }
        float body = 23 * Layer;
        var parms = new PawnDrawParms { matrix = new Matrix4x4 { m13 = body } };
        // A person: a cape behind (-5), body, shell clothes, a head, hair, a hat, a gun in front; two share a layer.
        var nodes = Nodes(body, 0, 10, 20, 20, -5, 50, 62, 70, 90);
        PawnPictures.ParallelPreDrawPostfix(parms, nodes);
        bool rising = true, flat = true;
        for (int i = 0; i < nodes.Count; i++)
        {
            Matrix4x4 at = nodes[i].preDrawnComputedMatrix;
            flat &= at.m11 <= 0.001f;
            if (i > 0) rising &= at.m13 >= nodes[i - 1].preDrawnComputedMatrix.m13;
        }
        Check("a person's pictures are sent from back to front, and lie flat", rising && flat, "");
        Check("... the body where it was, the cape just under it, two of one layer together",
            nodes[1].preDrawnComputedMatrix.m13 == body && nodes[0].preDrawnComputedMatrix.m13 < body && nodes[3].preDrawnComputedMatrix.m13 == nodes[4].preDrawnComputedMatrix.m13, "");
        foreach (int depth in new[] { 200, 250, 325 })
        {
            var map = new Map(depth);
            var p = Beast("person", map, 30.5f, depth / 2 + 0.5f, 0f, 1.5f);
            float least = float.MaxValue;
            for (int i = 1; i < nodes.Count; i++)
                if (nodes[i].preDrawnComputedMatrix.m13 > nodes[i - 1].preDrawnComputedMatrix.m13)
                    least = Math.Min(least, Y(p, nodes[i].preDrawnComputedMatrix.m13) - Y(p, nodes[i - 1].preDrawnComputedMatrix.m13));
            // Nearer than SafeSteps they may share a height; they are then painted in the order they are sent.
            Check("map " + depth + ": in its row a person's pictures keep that order (" + (least / K.DepthStep).ToString("0.00") + " depth steps between two)", least > 0f, "");
        }
        var portrait = Nodes(body, 0, 50);
        PawnPictures.ParallelPreDrawPostfix(new PawnDrawParms { matrix = parms.matrix, Portrait = true }, portrait);
        SouthDrawsFrontSettings.southDrawsFront = false;
        var off = Nodes(body, 0, 50);
        PawnPictures.ParallelPreDrawPostfix(parms, off);
        SouthDrawsFrontSettings.southDrawsFront = true;
        Check("a portrait, and every pawn with the setting off, keeps vanilla's pictures", portrait[1].preDrawnComputedMatrix.m13 == body + 50 * Node && portrait[0].preDrawnComputedMatrix.m11 == 1f
            && off[1].preDrawnComputedMatrix.m13 == body + 50 * Node && off[0].preDrawnComputedMatrix.m11 == 1f, "");
    }

    // Two pawns side by side in one row never share a height (Steve4, 2026-12-25: stripes where two elephants overlap).
    static void SameRowPawns()
    {
        foreach (int depth in new[] { 200, 250, 325, 1000 })
            foreach (bool lying in new[] { false, true })
            {
                var map = new Map(depth);
                string mixed = null;
                for (int x = 100; x < 124; x++)
                {
                    Pawn P(int at) { var p = Beast("p", map, at + 0.5f, 40.5f, 0f, 3f); if (lying) p.Posture = PawnPosture.LayingOnGroundNormal; return p; }
                    float at0 = lying ? 20 * Layer : 23 * Layer;
                    for (int dx = 1; dx <= (lying ? 1 : 2); dx++)
                    {
                        // The numbered pictures of one, against those of the other.
                        float a0 = Y(P(x), at0 - 6 * Node), a1 = Y(P(x), at0 + 34 * Node), b0 = Y(P(x + dx), at0 - 6 * Node), b1 = Y(P(x + dx), at0 + 34 * Node);
                        float apart = a0 > b0 ? a0 - b1 : b0 - a1;
                        if (apart < (depth < 1000 ? SafeSteps * K.DepthStep : 0f)) mixed = x + " and " + (x + dx) + ": " + apart / K.DepthStep + " steps";
                    }
                }
                Check("map " + depth + ": two pawns " + (lying ? "that lie" : "that stand") + " side by side: all pictures of one over all of the other's", mixed == null, mixed);
            }
    }

    static void MapLayers()
    {
        var map = new Map(250);
        Building pump = (Building)Make<Building>("pump", map, 20, 20, 15, ThingCategory.Building);
        map.edificeGrid.InnerArray[20 * 250 + 20] = pump;
        LayerSubMesh Quad(float x, float z, float side, float y, MapDrawLayer layer)
        {
            var q = new LayerSubMesh();
            foreach (var (dx, dz) in new[] { (0f, 0f), (0f, side), (side, side), (side, 0f) }) { q.verts.Add(new Vector3(x + dx, y, z + dz)); q.colors.Add(new Color32(0, 0, 0, 200)); }
            layer.subMeshes.Add(q);
            return q;
        }
        var other = new MapDrawLayer(map);
        LayerSubMesh Finish(LayerSubMesh q) { Band.GetSubMeshPostfix(other, q); Band.LayerFinalizePrefix(q, MeshParts.All); return q; }
        Band.ClearSubMeshesPrefix(other, MeshParts.All);
        LayerSubMesh cap = Finish(Quad(20f, 20f, 1f, 17 * Layer + 0.2f, other));
        Check("another mod's map layer: a cap printed on a pump goes over the pump, in its row", cap.verts[0].y > Y(pump, 15 * Layer + 0.18f)
            && cap.verts[0].y < K.RowBase(19, 250), cap.verts[0].y.ToString());
        LayerSubMesh floor = Finish(Quad(20f, 20f, 1f, 4 * Layer, other));
        Check("... a picture on the floor stays there", floor.verts[0].y == 4 * Layer, "");
        Band.ClearSubMeshesPrefix(other, MeshParts.All);
        float asked = K.BuildingAltitude(17, 20, 250) - 0.5f * K.LayerTie;   // as Gimme Some Slack does
        LayerSubMesh placed = Finish(Quad(20f, 20f, 1f, asked, other));
        Check("... a layer that asked BuildingAltitude has placed its pictures itself", placed.verts[0].y == asked, "");
        Band.ClearSubMeshesPrefix(other, MeshParts.All);
        LayerSubMesh dark = Finish(Quad(30f, 30f, 4f, 17 * Layer + 0.34f, other));
        var under = Beast("under the leaves", map, 32.5f, 32.5f, 0f, 1.5f);
        Check("... a canopy between the band and the people stays, and who is under it is drawn over it", dark.verts[0].y == 17 * Layer + 0.34f && Y(under, 23 * Layer) > dark.verts[0].y, "");
        Band.ClearSubMeshesPrefix(other, MeshParts.Colors);
        Check("... a layer whose colours alone are made again keeps its places", Y(under, 23 * Layer) > dark.verts[0].y, "");
        // Vanilla's MapDrawLayer.FinalizeMesh leaves out a mesh with no points: clearing is the last that is heard of it.
        Band.ClearSubMeshesPrefix(other, MeshParts.All);
        dark.verts.Clear();
        Check("... until the layer is made again without it", Y(under, 23 * Layer) < K.BandTop, "");

        // The other setting switches: every place is read again (Reset), and the same layers are made again.
        var again = new Map(250);
        var leaves = new MapDrawLayer(again);
        LayerSubMesh a = Quad(30f, 30f, 4f, 17 * Layer + 0.34f, leaves), b = Quad(60f, 60f, 4f, 17 * Layer + 0.34f, leaves);
        void Made(LayerSubMesh q) { Band.GetSubMeshPostfix(leaves, q); Band.LayerFinalizePrefix(q, MeshParts.All); }
        Made(a); Made(b);
        OverPlaces.Reset(again);
        Made(a); Made(b);
        var underA = Beast("under the first", again, 32.5f, 32.5f, 0f, 1.5f);
        var underB = Beast("under the second", again, 62.5f, 62.5f, 0f, 1.5f);
        Check("after every place is read again, who is under each of two pictures is still drawn over it",
            Y(underA, 23 * Layer) > a.verts[0].y && Y(underB, 23 * Layer) > b.verts[0].y, Y(underA, 23 * Layer) + " " + Y(underB, 23 * Layer));

        // An item is printed. A layer that is made again as it was must not print it again: that would make the layer again, for ever.
        var steady = new Map(250);
        var roots = new MapDrawLayer(steady);
        Thing log = Make<Thing>("log on a root", steady, 32, 32, 18, ThingCategory.Item);
        if (!steady.listerThings.All.Contains(log)) steady.listerThings.All.Add(log);
        LayerSubMesh root = Quad(30f, 30f, 4f, 17 * Layer + 0.33f, roots);
        void Again(bool with)
        {
            Band.ClearSubMeshesPrefix(roots, MeshParts.All);
            Band.GetSubMeshPostfix(roots, root);
            if (with) Band.LayerFinalizePrefix(root, MeshParts.All);
        }
        Again(true);
        OverPlaces.FrameDone(steady);
        steady.mapDrawer.dirty = 0;
        Again(true);
        OverPlaces.FrameDone(steady);
        Check("a map layer made again as it was does not print the items under it again", steady.mapDrawer.dirty == 0, steady.mapDrawer.dirty.ToString());
        Again(false);
        OverPlaces.FrameDone(steady);
        Check("... made again without its picture, it does, once", steady.mapDrawer.dirty == 1, steady.mapDrawer.dirty.ToString());
    }

    static void TheProbe()
    {
        var map = new Map(250);
        Find.CurrentMap = map;
        Check("probe: it asks for a start first", SouthDrawsFrontPatches.Probe().Contains(";captured=none"), "");
        SouthDrawsFrontPatches.ProbeStart();
        Check("probe: the start makes the map mesh again", map.mapDrawer.regenerated == 1, "");
        Thing south = Beast("Elephant", map, 10.5f, 20.5f, 0f, 3f), north = Beast("Hare", map, 10.5f, 21.5f, 0f, 1f);
        Draw(south, 10.5f, 23 * Layer, 20.9f, 3f);
        Draw(north, 10.5f, 23 * Layer, 21.5f, 1f);
        Draw(Beast("Far", map, 60.5f, 21.5f, 0f, 1f), 60.5f, 23 * Layer, 21.5f, 1f);
        string right = SouthDrawsFrontPatches.Probe();
        Check("probe: two pawns whose pictures meet are one right pair, a third far off none", right.Contains(";wrongs=0;pairs=bigAnimal>smallAnimal:1/0") && right.Contains("captured=3"), right);
        SouthDrawsFrontPatches.ProbeStart();
        Draw(south, 10.5f, 23 * Layer, 20.9f, 3f);
        Draw(north, 10.5f, 23 * Layer, 21.5f, 1f);
        Band.Capture.Point(north, 10.5f, 21.5f, 8.4f);   // one picture that escaped the order
        string wrong = SouthDrawsFrontPatches.Probe();
        Check("probe: one picture of the northern one that escaped makes the pair wrong, by name", wrong.Contains(";wrongs=1;pairs=bigAnimal>smallAnimal:0/1;wrong=Elephant|Hare|"), wrong);
    }

    // Which kinds are ordered, for the Python census (selftest_south_draws_front_scenarios.py compares every line).
    static void KindTwins()
    {
        foreach (ThingCategory c in Enum.GetValues(typeof(ThingCategory)))
            if (c != ThingCategory.Plant && c != ThingCategory.Pawn)
                for (int layer = 0; layer <= 39; layer++)
                    foreach (string node in new[] { "", "projectile", "skyfaller", "pawnFlyer" })
                    {
                        var def = new ThingDef { category = c, altitudeLayer = (AltitudeLayer)layer };
                        if (node == "projectile") def.projectile = def; else if (node == "skyfaller") def.skyfaller = def; else if (node == "pawnFlyer") def.pawnFlyer = def;
                        Console.WriteLine("KIND " + c + " " + (AltitudeLayer)layer + " " + (node == "" ? "-" : node) + " " + (Band.KindOf(def, out _) ? 1 : 0));
                    }
    }
}
