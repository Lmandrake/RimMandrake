// Offline tests of the black-refuge rules (bar black: "A fleeing pawn or animal can retreat into cooled black ground when
// the route and air there are safe"). The game side (Game/Black.cs) writes blackSafe from RM_BlackSafetyKernel each air
// step and sends a pawn fleeing a fire to the nearest cell RM_BlackSafetyKernel.IsRefuge accepts. Each decision tested
// here is the shipped one.
using System;
using System.Collections.Generic;

namespace RimMandrake.Ignition.SelfTest
{
    internal static class BlackTests
    {
        private static bool Safe(double heat, double smoke, bool reachable = true) =>
            RM_BlackSafetyKernel.IsSafeBlackCell(FuelKind.Burned, false, heat, smoke, reachable);

        public static void Run(TestRunner t)
        {
            t.RunCase("black/burn_read_recent_and_lineage", () =>
            {
                // contracts.md AshAndBurn: no recent burn on a pristine cell; unknown actor for an anonymous ignition; a recent
                // burn reads within its window and not after
                TestRunner.AssertTrue(!RM_BurnRead.Recent(-1, 5000, 60000), "a pristine cell: no recent burn");
                TestRunner.AssertTrue(RM_BurnRead.Recent(4000, 5000, 60000), "spent 1000 ticks ago: a recent burn");
                TestRunner.AssertTrue(!RM_BurnRead.Recent(4000, 70000, 60000), "spent long ago: no longer recent");
                TestRunner.AssertTrue(!RM_BurnRead.Recent(6000, 5000, 60000), "a spent tick from the future (a bad save) is not recent");
                TestRunner.AssertEqual("unknown", RM_BurnRead.Name(null), "an anonymous ignition's actor reads unknown");
                TestRunner.AssertEqual("unknown", RM_BurnRead.Name(""), "an empty actor reads unknown");
                TestRunner.AssertEqual("Thing_Human12", RM_BurnRead.Name("Thing_Human12"), "a known actor reads as itself");
            });
            t.RunCase("black/the_walked_route_must_be_clean", () =>
            {
                // fresh read of 9f5cb473: a refuge behind a wall whose only doorway is smoky is unsafe even when the straight
                // line through the wall is clean; the route the pawn walks decides (its first cell, where it stands, excluded)
                var route = new List<Cell2> { new Cell2(0, 0), new Cell2(1, 0), new Cell2(2, 1), new Cell2(3, 2) };
                Func<int, int, bool> smokyDoor = (x, z) => x == 2 && z == 1;
                TestRunner.AssertTrue(!RM_BlackSafetyKernel.RouteCellsAirSafe(route, smokyDoor), "the doorway on the walked route is smoky");
                TestRunner.AssertTrue(RM_BlackSafetyKernel.RouteCellsAirSafe(route, (x, z) => x == 0 && z == 0), "the start cell does not count");
                TestRunner.AssertTrue(RM_BlackSafetyKernel.RouteCellsAirSafe(route, (x, z) => false), "a clean route");
                TestRunner.AssertTrue(!RM_BlackSafetyKernel.RouteCellsAirSafe(null, (x, z) => false), "no route is not a safe route");
            });
            t.RunCase("black/a_running_flee_is_reassessed", () =>
            {
                // plan.md: "Reassess if a plume, hot wall or new fire makes the black unsafe": a pawn still on its way to a
                // black refuge that stopped qualifying is turned back to think again; one that arrived, or that is no longer
                // heading there, is left alone
                TestRunner.AssertTrue(RM_BlackSafetyKernel.Reassess(true, false, false), "heading to a refuge that turned unsafe: think again");
                TestRunner.AssertTrue(!RM_BlackSafetyKernel.Reassess(true, true, false), "the refuge is still safe: keep going");
                TestRunner.AssertTrue(!RM_BlackSafetyKernel.Reassess(false, false, false), "no longer heading there: nothing to do");
                TestRunner.AssertTrue(!RM_BlackSafetyKernel.Reassess(true, false, true), "already standing there: the breathing retreat decides");
            });
            t.RunCase("black/spent_ground_cools_then_qualifies", () =>
            {
                double justOut = RM_BlackSafetyKernel.ResidualHeat(0);
                TestRunner.AssertTrue(!Safe(justOut, 0), $"black the flame just left is too hot: heat {justOut:G4}");
                TestRunner.AssertTrue(!Safe(RM_BlackSafetyKernel.ResidualHeat(RM_BlackSafetyKernel.CoolTicks - 60), 0),
                    "still too hot a second before it is cool");
                TestRunner.AssertTrue(Safe(RM_BlackSafetyKernel.ResidualHeat(RM_BlackSafetyKernel.CoolTicks), 0),
                    "cool enough to stand on after CoolTicks");
                TestRunner.AssertTrue(Safe(RM_BlackSafetyKernel.ResidualHeat(6000), 0), "long-cold black qualifies");
                double prev = double.MaxValue;
                for (int a = 0; a <= 3000; a += 100)
                {
                    double h = RM_BlackSafetyKernel.ResidualHeat(a);
                    TestRunner.AssertTrue(h <= prev && h >= 0, "residual heat only falls");
                    prev = h;
                }
                TestRunner.AssertTrue(RM_BlackSafetyKernel.ResidualHeat(-5) >= justOut, "an unknown (negative) age reads hot");
                TestRunner.AssertTrue(RM_BlackSafetyKernel.CoolTicks <= 1500,
                    "a grass burn's black is usable within a game hour's first part (sc_black: cool by T_FLEE + 4000)");
            });
            // live pass 1 (dn_steady_front, unsafe_disconnected): a walled-off black read as connected. Every cell inside the
            // ring had burned; a plant that grew back on one of them counted as open ground. Ground that burned and grew back
            // inside the same walls is still inside the trap: only ground that never burned opens a district.
            t.RunCase("black/regrowth_inside_a_walled_black_does_not_open_it", () =>
            {
                TestRunner.AssertTrue(!RM_BlackSafetyKernel.OpenGroundCell(5000, true), "burned, then a sprout grew: not open ground");
                TestRunner.AssertTrue(!RM_BlackSafetyKernel.OpenGroundCell(5000, false), "burned: not open ground");
                TestRunner.AssertTrue(RM_BlackSafetyKernel.OpenGroundCell(-1, false), "never burned: open ground");
                var ring = new List<bool>();
                for (int i = 0; i < 48; i++) ring.Add(!RM_BlackSafetyKernel.OpenGroundCell(3000, i == 17));
                TestRunner.AssertTrue(!RM_BlackSafetyKernel.ConnectedToOpenGround(ring), "a ringed black with one sprout is still closed");
            });
            t.RunCase("black/route_air_must_be_safe", () =>
            {
                var bad = new HashSet<(int, int)> { (5, 5) };
                Func<int, int, bool> unsafeAt = (x, y) => bad.Contains((x, y));
                TestRunner.AssertTrue(!RM_BlackSafetyKernel.RouteAirSafe(new Cell2(0, 0), new Cell2(9, 9), unsafeAt),
                    "a straight route through a smoky cell is unsafe");
                TestRunner.AssertTrue(RM_BlackSafetyKernel.RouteAirSafe(new Cell2(0, 0), new Cell2(9, 0), unsafeAt),
                    "a route that misses the smoke is safe");
                TestRunner.AssertTrue(RM_BlackSafetyKernel.RouteAirSafe(new Cell2(5, 5), new Cell2(5, 9), unsafeAt),
                    "the cell the pawn already stands in does not block its retreat");
                TestRunner.AssertTrue(!RM_BlackSafetyKernel.RouteAirSafe(new Cell2(5, 0), new Cell2(5, 5), unsafeAt),
                    "smoke on the destination itself blocks it");
                var visited = new List<(int, int)>();
                RM_BlackSafetyKernel.RouteAirSafe(new Cell2(0, 0), new Cell2(4, 2), (x, y) => { visited.Add((x, y)); return false; });
                TestRunner.AssertEqual(4, visited.Count, "every step of the line is read once, the start cell excepted");
                for (int i = 1; i < visited.Count; i++)
                {
                    int dx = Math.Abs(visited[i].Item1 - visited[i - 1].Item1), dy = Math.Abs(visited[i].Item2 - visited[i - 1].Item2);
                    TestRunner.AssertTrue(dx <= 1 && dy <= 1, "the read line has no gaps");
                }
                TestRunner.AssertEqual((4, 2), visited[visited.Count - 1], "the line ends on the destination");
            });
            t.RunCase("black/refuge_needs_every_condition", () =>
            {
                TestRunner.AssertTrue(RM_BlackSafetyKernel.IsRefuge(true, true, true, false), "safe, reachable, clean route, no flame near");
                TestRunner.AssertTrue(!RM_BlackSafetyKernel.IsRefuge(false, true, true, false), "not safe black");
                TestRunner.AssertTrue(!RM_BlackSafetyKernel.IsRefuge(true, false, true, false), "this pawn cannot reach it");
                TestRunner.AssertTrue(!RM_BlackSafetyKernel.IsRefuge(true, true, false, false), "the route crosses harmful air or flame");
                TestRunner.AssertTrue(!RM_BlackSafetyKernel.IsRefuge(true, true, true, true), "a flame burns next to it");
            });
            t.RunCase("black/nearest_refuge_wins_over_the_vanilla_flee", () =>
            {
                // radial order (nearest first): unburned grass, smoky-route black, black by a flame, clean black, far clean black
                var cands = new List<(bool safe, bool reach, bool route, bool flame)>
                {
                    (false, true, true, false), (true, true, false, false), (true, true, true, true),
                    (true, true, true, false), (true, true, true, false),
                };
                TestRunner.AssertEqual(3, RM_BlackSafetyKernel.FirstRefuge(cands.Count,
                    i => RM_BlackSafetyKernel.IsRefuge(cands[i].safe, cands[i].reach, cands[i].route, cands[i].flame)),
                    "the nearest cell that meets every condition");
                TestRunner.AssertEqual(-1, RM_BlackSafetyKernel.FirstRefuge(3,
                    i => RM_BlackSafetyKernel.IsRefuge(cands[i].safe, cands[i].reach, cands[i].route, cands[i].flame)),
                    "no refuge: the vanilla flee destination stands");
            });
            t.RunCase("black/district_with_open_ground_is_connected", () =>
            {
                TestRunner.AssertTrue(RM_BlackSafetyKernel.ConnectedToOpenGround(new[] { true, true, false }),
                    "black that shares its district with unburned ground is connected");
                TestRunner.AssertTrue(!RM_BlackSafetyKernel.ConnectedToOpenGround(new[] { true, true, true }),
                    "a walled-off patch of black alone in its district is not");
                TestRunner.AssertTrue(!RM_BlackSafetyKernel.ConnectedToOpenGround(new bool[0]), "no district: not connected");
            });
        }
    }
}
