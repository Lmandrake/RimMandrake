using System;
using System.Collections.Generic;
using RimWorld;
using Verse;
using RimMandrake.HugeThings;
using RimMandrake.TitanicCreatures;

internal static class Program
{
    private static int checks;

    private static void Check(bool cond, string msg)
    {
        checks++;
        if (!cond) throw new Exception(msg);
    }

    private static Building Wall(int hp = 195, Faction faction = null)
    {
        return new Building
        {
            HitPoints = hp,
            Faction = faction,
            def = new ThingDef { passability = Traversability.Impassable, destroyable = true, building = new BuildingProperties() }
        };
    }

    private static Building Rock()
    {
        return new Building
        {
            HitPoints = 1000,
            def = new ThingDef { passability = Traversability.Impassable, destroyable = true, building = new BuildingProperties { isNaturalRock = true } }
        };
    }

    private static Building_Door Door(bool open, bool canPhysicallyPass, bool pawnCanOpen = false, Faction faction = null, int hp = 160)
    {
        return new Building_Door
        {
            open = open,
            canPhysicallyPass = canPhysicallyPass,
            pawnCanOpen = pawnCanOpen,
            Faction = faction,
            HitPoints = hp,
            def = new ThingDef { passability = Traversability.PassThroughOnly, destroyable = true, building = new BuildingProperties() }
        };
    }

    private static Pawn Giant(Map map, int x, int z, float bodySize, int footprint, Faction faction = null)
    {
        return new Pawn
        {
            Map = map,
            Position = new IntVec3(x, 0, z),
            BodySize = bodySize,
            FootprintSize = footprint,
            Faction = faction,
            Spawned = true
        };
    }

    private static void AssertStraightCardinalPlan(WallsSlotsUtility.SqueezePlan plan, Map map, Pawn p, IntVec3 wantDir, string label)
    {
        Check(plan != null, label + ": PlanSqueeze returned null");
        Check(plan.cells.Count >= 3, label + ": plan has too few cells (" + plan.cells.Count + ")");
        Check(plan.ticks > 0f, label + ": plan ticks <= 0");
        Check(plan.cells[0].WalkableBy(map, p), label + ": entry " + plan.cells[0] + " not WalkableBy pawn");
        Check(plan.cells[plan.cells.Count - 1].WalkableBy(map, p), label + ": exit " + plan.cells[plan.cells.Count - 1] + " not WalkableBy pawn");
        for (int i = 1; i < plan.cells.Count; i++)
        {
            IntVec3 step = plan.cells[i] - plan.cells[i - 1];
            Check(step == wantDir, label + ": step " + i + " was " + step + ", want " + wantDir);
        }
    }

    private static void TestDiagonalApproachOneThickGap()
    {
        // Sealed finding 1: Passage(p)=4 creature approaching a 2-wide straight north-south wall gap diagonally (9,9)->(10,10).
        var map = new Map();
        for (int z = 0; z < map.Height; z++)
            if (z != 9 && z != 10) map.Put(10, z, Wall());
        Pawn p = Giant(map, 6, 6, 16f, 4);
        var route = new List<IntVec3>
        {
            new IntVec3(6, 6), new IntVec3(7, 7), new IntVec3(8, 8), new IntVec3(9, 9),
            new IntVec3(10, 10), new IntVec3(11, 10), new IntVec3(12, 11), new IntVec3(13, 12), new IntVec3(14, 13), new IntVec3(14, 14)
        };
        var plan = WallsSlotsUtility.PlanSqueeze(p, route);
        AssertStraightCardinalPlan(plan, map, p, new IntVec3(1, 0, 0), "1-thick 2-wide diagonal entry");
        Check(plan.cells.Contains(new IntVec3(10, 10)), "1-thick 2-wide diagonal entry: plan does not cross gap cell (10,10)");
    }

    private static void TestMixedCardinalAndDiagonalInsideTwoThickGap()
    {
        // 2-thick wall at x=10..11 with 2-wide gap at z=9..10; 1x1 route steps straight then diagonally inside the gap.
        var map = new Map();
        for (int z = 0; z < map.Height; z++)
            if (z != 9 && z != 10) { map.Put(10, z, Wall()); map.Put(11, z, Wall()); }
        Pawn p = Giant(map, 6, 9, 16f, 4);
        var route = new List<IntVec3>
        {
            new IntVec3(6, 9), new IntVec3(7, 9), new IntVec3(8, 9), new IntVec3(9, 9),
            new IntVec3(10, 9), new IntVec3(11, 10), new IntVec3(12, 11), new IntVec3(13, 11)
        };
        var plan = WallsSlotsUtility.PlanSqueeze(p, route);
        AssertStraightCardinalPlan(plan, map, p, new IntVec3(1, 0, 0), "2-thick 2-wide mixed cardinal+diagonal");
        Check(plan.cells.Contains(new IntVec3(10, 9)) && plan.cells.Contains(new IntVec3(11, 9)),
            "2-thick 2-wide mixed cardinal+diagonal: plan does not cross both layers along z=9");
    }

    private static void TestAllDiagonalAcrossThreeWideTwoThickGap()
    {
        // 2-thick wall at x=10..11 with 3-wide gap at z=9..11; B=6 giant (min squeeze 3) routes diagonally across both layers.
        var map = new Map();
        for (int z = 0; z < map.Height; z++)
            if (z < 9 || z > 11) { map.Put(10, z, Wall()); map.Put(11, z, Wall()); }
        Pawn p = Giant(map, 5, 5, 36f, 4);
        var route = new List<IntVec3>
        {
            new IntVec3(5, 5), new IntVec3(6, 6), new IntVec3(7, 7), new IntVec3(8, 8), new IntVec3(9, 9),
            new IntVec3(10, 10), new IntVec3(11, 11), new IntVec3(12, 11), new IntVec3(13, 12)
        };
        var plan = WallsSlotsUtility.PlanSqueeze(p, route);
        AssertStraightCardinalPlan(plan, map, p, new IntVec3(1, 0, 0), "2-thick 3-wide all-diagonal");
        Check(plan.cells.Contains(new IntVec3(10, 10)) && plan.cells.Contains(new IntVec3(11, 10)),
            "2-thick 3-wide all-diagonal: plan does not cross both layers along z=10");
    }

    private static void TestDiagonalApproachEastWestWall()
    {
        // East-west wall at z=10 with 2-wide gap at x=9..10; diagonal entry (9,9)->(10,10) resolves to (0,1).
        var map = new Map();
        for (int x = 0; x < map.Width; x++)
            if (x != 9 && x != 10) map.Put(x, 10, Wall());
        Pawn p = Giant(map, 6, 6, 16f, 4);
        var route = new List<IntVec3>
        {
            new IntVec3(6, 6), new IntVec3(7, 7), new IntVec3(8, 8), new IntVec3(9, 9),
            new IntVec3(10, 10), new IntVec3(10, 11), new IntVec3(11, 12), new IntVec3(12, 13)
        };
        var plan = WallsSlotsUtility.PlanSqueeze(p, route);
        AssertStraightCardinalPlan(plan, map, p, new IntVec3(0, 0, 1), "east-west wall diagonal entry");
        Check(plan.cells.Contains(new IntVec3(10, 10)), "east-west wall diagonal entry: plan does not cross (10,10)");
    }

    private static void TestSqueezeNegativeControls()
    {
        // 1) A true 90-degree bent narrow corridor must still be rejected.
        var bentMap = new Map();
        // Narrow east-west corridor at x=10..11 (walls at z=8 and z=11), then closed at x=12, turning north through z=11..12 (walls at x=9 and x=12).
        for (int x = 10; x <= 12; x++) bentMap.Put(x, 8, Wall());
        bentMap.Put(12, 9, Wall()); bentMap.Put(12, 10, Wall()); bentMap.Put(12, 11, Wall()); bentMap.Put(12, 12, Wall());
        bentMap.Put(9, 11, Wall()); bentMap.Put(9, 12, Wall());
        Pawn pBent = Giant(bentMap, 6, 9, 16f, 4);
        var bentRoute = new List<IntVec3>
        {
            new IntVec3(8, 9), new IntVec3(9, 9), new IntVec3(10, 9), new IntVec3(11, 9),
            new IntVec3(11, 10), new IntVec3(11, 11), new IntVec3(11, 12), new IntVec3(11, 13)
        };
        Check(WallsSlotsUtility.PlanSqueeze(pBent, bentRoute) == null, "bent corridor should return null");

        // 2) Constricted on both X and Z at a diagonal corner must return null.
        var pinchMap = new Map();
        pinchMap.Put(10, 8, Wall()); pinchMap.Put(10, 11, Wall());
        pinchMap.Put(8, 10, Wall()); pinchMap.Put(11, 10, Wall());
        Pawn pPinch = Giant(pinchMap, 6, 6, 16f, 4);
        var pinchRoute = new List<IntVec3> { new IntVec3(9, 9), new IntVec3(10, 10), new IntVec3(11, 11) };
        Check(WallsSlotsUtility.PlanSqueeze(pPinch, pinchRoute) == null, "two-axis diagonal pinch should return null");

        // 3) Straight cardinal approach still works.
        var straightMap = new Map();
        for (int z = 0; z < straightMap.Height; z++)
            if (z != 9 && z != 10) straightMap.Put(10, z, Wall());
        Pawn pStraight = Giant(straightMap, 6, 9, 16f, 4);
        var straightRoute = new List<IntVec3>
        {
            new IntVec3(6, 9), new IntVec3(7, 9), new IntVec3(8, 9), new IntVec3(9, 9),
            new IntVec3(10, 9), new IntVec3(11, 9), new IntVec3(12, 9), new IntVec3(13, 9)
        };
        AssertStraightCardinalPlan(WallsSlotsUtility.PlanSqueeze(pStraight, straightRoute), straightMap, pStraight, new IntVec3(1, 0, 0), "straight cardinal baseline");
    }

    private static void TestOpenLowDoorKindAtAndProbe()
    {
        // Sealed finding 2: an open low door (BlocksPawn=false, CanPhysicallyPass=false) between natural rock outcrops.
        var player = new Faction { name = "Player" };
        var raider = new Faction { name = "Raider", hostile = true };

        // Case A: wild/enemy giant meeting a held-open low door between rock outcrops (X7) -> Wall, BreakThrough.
        var map = new Map();
        for (int z = 0; z < map.Height; z++)
            if (z != 10) map.Put(10, z, Rock());
        var lowDoor = Door(open: true, canPhysicallyPass: false, pawnCanOpen: false, faction: player, hp: 160);
        map.Put(10, 10, lowDoor);
        Pawn wildGiant = Giant(map, 6, 10, 16f, 4, faction: null);

        var kindWild = WallsSlotsUtility.KindAt(wildGiant, new IntVec3(10, 10), out Building bWild);
        Check(kindWild == WallsSlotsUtility.CellKind.Wall && bWild == lowDoor,
            "open low door for wild giant: expected CellKind.Wall, got " + kindWild);

        var route = new List<IntVec3>
        {
            new IntVec3(6, 10), new IntVec3(7, 10), new IntVec3(8, 10), new IntVec3(9, 10),
            new IntVec3(10, 10), new IntVec3(11, 10), new IntVec3(12, 10), new IntVec3(13, 10), new IntVec3(14, 10)
        };
        var crWild = WallsSlotsUtility.Probe(wildGiant, route);
        Check(crWild != null && crWild.walls.Contains(lowDoor) && crWild.verdict == CrossVerdict.BreakThrough,
            "Probe on open low door between rock (wild giant): expected BreakThrough containing lowDoor, got " + (crWild == null ? "null" : crWild.verdict.ToString()));

        // Case B: own-faction tamed giant meeting its own colony's open or pawn-openable low door -> Protected, Forbidden.
        Pawn tamedGiant = Giant(map, 6, 10, 16f, 4, faction: player);
        var kindOwnOpen = WallsSlotsUtility.KindAt(tamedGiant, new IntVec3(10, 10), out Building bOwnOpen);
        Check(kindOwnOpen == WallsSlotsUtility.CellKind.Protected && bOwnOpen == lowDoor,
            "open low door for own-faction giant: expected CellKind.Protected, got " + kindOwnOpen);

        var crOwn = WallsSlotsUtility.Probe(tamedGiant, route);
        Check(crOwn != null && crOwn.forbidden && crOwn.verdict == CrossVerdict.Forbidden,
            "Probe on own-faction open low door: expected Forbidden, got " + (crOwn == null ? "null" : crOwn.verdict.ToString()));

        // Case C: closed low door where pawnCanOpen=true (so BlocksPawn=false) but CanPhysicallyPass=false -> Protected.
        var closedOwnLow = Door(open: false, canPhysicallyPass: false, pawnCanOpen: true, faction: player, hp: 160);
        map.Put(10, 10, closedOwnLow);
        var kindOwnClosed = WallsSlotsUtility.KindAt(tamedGiant, new IntVec3(10, 10), out Building bOwnClosed);
        Check(kindOwnClosed == WallsSlotsUtility.CellKind.Protected && bOwnClosed == closedOwnLow,
            "closed low door with pawnCanOpen=true for own-faction giant: expected CellKind.Protected, got " + kindOwnClosed);

        // Case D: normal held-open door (CanPhysicallyPass=true, BlocksPawn=false) stays Open and Probe returns null between rock.
        var normalOpen = Door(open: true, canPhysicallyPass: true, pawnCanOpen: false, faction: player, hp: 160);
        map.Put(10, 10, normalOpen);
        Check(WallsSlotsUtility.KindAt(wildGiant, new IntVec3(10, 10), out _) == WallsSlotsUtility.CellKind.Open,
            "normal held-open door should stay CellKind.Open");
        Check(WallsSlotsUtility.Probe(wildGiant, route) == null,
            "Probe through normal held-open door flanked by rock should return null");

        // Case E: enemy closed normal door (BlocksPawn=true, CanPhysicallyPass=false) stays Wall for raider vs player.
        var closedEnemy = Door(open: false, canPhysicallyPass: false, pawnCanOpen: false, faction: player, hp: 160);
        map.Put(10, 10, closedEnemy);
        Pawn raiderGiant = Giant(map, 6, 10, 16f, 4, faction: raider);
        Check(WallsSlotsUtility.KindAt(raiderGiant, new IntVec3(10, 10), out Building bEnemy) == WallsSlotsUtility.CellKind.Wall && bEnemy == closedEnemy,
            "closed enemy door should be CellKind.Wall");
    }

    private static int Main()
    {
        var tests = new (string name, Action run)[]
        {
            ("diagonal_1thick_gap", TestDiagonalApproachOneThickGap),
            ("mixed_2thick_gap", TestMixedCardinalAndDiagonalInsideTwoThickGap),
            ("all_diagonal_3wide_2thick_gap", TestAllDiagonalAcrossThreeWideTwoThickGap),
            ("diagonal_east_west_wall", TestDiagonalApproachEastWestWall),
            ("squeeze_negative_controls", TestSqueezeNegativeControls),
            ("open_low_door_kind_and_probe", TestOpenLowDoorKindAtAndProbe),
        };
        int failed = 0;
        foreach (var t in tests)
        {
            try
            {
                t.run();
                Console.WriteLine("PASS " + t.name);
            }
            catch (Exception e)
            {
                failed++;
                Console.WriteLine("FAIL " + t.name + ": " + e.Message);
            }
        }
        Console.WriteLine("walls-slots utility selftest: " + (tests.Length - failed) + "/" + tests.Length + " PASS (" + checks + " checks)");
        return failed == 0 ? 0 : 1;
    }
}
