// Offline tests of Incoming fire from upwind, declared prevailing bearing, and Fire pace slider
// (Ignition 0.2.0, bar incoming_fire_from_upwind).
// Bar: "When a mod announces an incoming fire, the player sees it come in from the upwind edge, and the warning points
// at the fire that took. With no safe upwind edge the fire waits."
using System;
using System.Collections.Generic;

namespace RimMandrake.Ignition.SelfTest
{
    internal static class IncomingFireTests
    {
        private static List<Cell2> Perimeter(int x0, int y0, int side)
        {
            var list = new List<Cell2>();
            for (int x = x0; x < x0 + side; x++)
            {
                list.Add(new Cell2(x, y0));
                list.Add(new Cell2(x, y0 + side - 1));
            }
            for (int y = y0 + 1; y < y0 + side - 1; y++)
            {
                list.Add(new Cell2(x0, y));
                list.Add(new Cell2(x0 + side - 1, y));
            }
            return list;
        }

        private static List<Cell2> RectPerimeter(int x0, int y0, int w, int h)
        {
            var list = new List<Cell2>();
            for (int x = x0; x < x0 + w; x++)
            {
                list.Add(new Cell2(x, y0));
                list.Add(new Cell2(x, y0 + h - 1));
            }
            for (int y = y0 + 1; y < y0 + h - 1; y++)
            {
                list.Add(new Cell2(x0, y));
                list.Add(new Cell2(x0 + w - 1, y));
            }
            return list;
        }

        /// <summary>True when the cell lies on an edge line of the area (x0..x0+w-1, y0..y0+h-1) whose outward normal faces
        /// the wind best (dot with the upwind direction; both edges at an exact diagonal).</summary>
        private static bool OnFacingEdge(Cell2 c, int x0, int y0, int w, int h, WindSample wind)
        {
            Vec2 wv = wind.UnitVector;
            double west = wv.X, east = -wv.X, south = wv.Y, north = -wv.Y; // dot(outward normal, -wind)
            double best = Math.Max(Math.Max(west, east), Math.Max(south, north)) - 1e-9;
            return (c.X == x0 && west >= best) || (c.X == x0 + w - 1 && east >= best)
                || (c.Y == y0 && south >= best) || (c.Y == y0 + h - 1 && north >= best);
        }

        /// <summary>Bar incoming_fire_from_upwind, "With no safe upwind edge the fire waits", on the areas the game asks
        /// about: a whole map of 200, 250 or 275 cells with RimWorld's map.Center (size / 2, as Pyrelands' fire clock
        /// passes it) and a wide burn-query rectangle. At every wind bearing the edge that faces the wind is bare and every
        /// other edge is fuelled: the fire waits. With only that edge fuelled, the fire comes in on it. Judge look
        /// LOOK-Ignition-blind_round-1-7542cf: on the 250 map in east wind the fire came in at (1,249) on the north edge.</summary>
        private static string BareFacingEdgeWaits(int mapSize, int x0, int y0, int w, int h, Cell2 centre)
        {
            var area = RectPerimeter(x0, y0, w, h);
            int waits = 0, lits = 0;
            for (int deg = 0; deg < 360; deg += 5)
            {
                WindSample wind = new WindSample(5.0, deg);
                var bareMap = new FakeMap(mapSize, FuelKind.Dry, 1.0);
                var fuelMap = new FakeMap(mapSize, FuelKind.Bare, 1.0);
                foreach (Cell2 c in area)
                {
                    if (OnFacingEdge(c, x0, y0, w, h, wind)) { bareMap.SetFuel(c, FuelKind.Bare); fuelMap.SetFuel(c, FuelKind.Dry); }
                }
                var bareEdge = new RM_FireEdgeKernel();
                bool lit = RM_MovingFireKernel.TryStartIncomingFire(
                    bareMap, bareEdge, wind, default(PrevailingWindSpec), area, centre, 100,
                    RM_IgnitionSettingsData.ShippedDefaults(), "incoming_fire", "caller", null,
                    out Cell2 cell, out IncomingFireStatus st);
                TestRunner.AssertTrue(!lit && st == IncomingFireStatus.WaitingNoUpwindFuel && bareEdge.Fires.Count == 0,
                    $"{w}x{h} area, centre ({centre.X},{centre.Y}), bearing {deg}: the edge facing the wind is bare, the fire must wait, got {st} at ({cell.X},{cell.Y})");
                waits++;

                var fuelEdge = new RM_FireEdgeKernel();
                bool fuelLit = RM_MovingFireKernel.TryStartIncomingFire(
                    fuelMap, fuelEdge, wind, default(PrevailingWindSpec), area, centre, 100,
                    RM_IgnitionSettingsData.ShippedDefaults(), "incoming_fire", "caller", null,
                    out Cell2 fuelCell, out IncomingFireStatus fuelSt);
                TestRunner.AssertTrue(fuelLit && fuelSt == IncomingFireStatus.Lit && fuelEdge.Fires.ContainsKey(fuelCell)
                    && OnFacingEdge(fuelCell, x0, y0, w, h, wind),
                    $"{w}x{h} area, bearing {deg}: only the edge facing the wind is fuelled, the fire must come in on it, got {fuelSt} at ({fuelCell.X},{fuelCell.Y})");
                lits++;
            }
            return $"{w}x{h} centre ({centre.X},{centre.Y}): {waits} bearings wait, {lits} light on the facing edge";
        }

        public static void Run(TestRunner t)
        {
            t.RunCase("incoming_fire/real_map_sizes_bare_upwind_edge_waits", () =>
            {
                var lines = new List<string>();
                foreach (int n in new[] { 200, 250, 275 })
                    lines.Add(BareFacingEdgeWaits(n, 0, 0, n, n, new Cell2(n / 2, n / 2)));
                lines.Add(BareFacingEdgeWaits(80, 5, 5, 61, 21, new Cell2(35, 15)));
                Console.WriteLine($"  incoming_fire/real_map_sizes_bare_upwind_edge_waits: {string.Join("; ", lines)}");
            });

            t.RunCase("incoming_fire/all_72_wind_angles_pick_upwind_edge", () =>
            {
                var map = new FakeMap(40, FuelKind.Dry, 1.0);
                var edge = new RM_FireEdgeKernel();
                var perimeter = Perimeter(5, 5, 21); // x 5..25, y 5..25; centre (15,15)
                var centre = new Cell2(15, 15);
                double worstDot = 2.0;
                int checkedAngles = 0;

                for (int deg = 0; deg < 360; deg += 5)
                {
                    WindSample wind = new WindSample(4.0, deg);
                    bool ok = RM_MovingFireKernel.SelectIncomingEdge(
                        map, edge, wind, default(PrevailingWindSpec), perimeter, centre, true,
                        out Cell2 pick, out IncomingFireStatus status);
                    TestRunner.AssertTrue(ok && status == IncomingFireStatus.Lit, $"angle {deg}: expected Lit, got {status}");
                    Vec2 wv = wind.UnitVector;
                    double rx = pick.X - centre.X, ry = pick.Y - centre.Y;
                    double rlen = Math.Sqrt(rx * rx + ry * ry);
                    double dot = (rx * (-wv.X) + ry * (-wv.Y)) / rlen;
                    if (dot < worstDot) worstDot = dot;
                    TestRunner.AssertTrue(dot >= 0.90, $"angle {deg}: picked ({pick.X},{pick.Y}) upwind dot={dot:F3} < 0.90");
                    checkedAngles++;
                }
                Console.WriteLine($"  incoming_fire/all_72_wind_angles_pick_upwind_edge: {checkedAngles} angles, worst upwind dot={worstDot:F3} (limit >= 0.90)");
            });

            t.RunCase("incoming_fire/blocked_upwind_edge_waits_never_lights_downwind", () =>
            {
                var map = new FakeMap(40, FuelKind.Bare, 1.0);
                // Put dry grass ONLY on the east (downwind) half (x >= 16); west (upwind) side is bare/water/foamed.
                for (int x = 16; x <= 25; x++)
                    for (int y = 5; y <= 25; y++)
                        map.SetFuel(new Cell2(x, y), FuelKind.Dry);
                var edge = new RM_FireEdgeKernel();
                var perimeter = Perimeter(5, 5, 21);
                var centre = new Cell2(15, 15);
                WindSample eastWind = new WindSample(5.0, 0.0); // blows east (+x), so upwind is west (x < 15)

                bool started = RM_MovingFireKernel.TryStartIncomingFire(
                    map, edge, eastWind, default(PrevailingWindSpec), perimeter, centre, 100,
                    RM_IgnitionSettingsData.ShippedDefaults(), "incoming_fire", "caller", null,
                    out _, out IncomingFireStatus status);
                TestRunner.AssertTrue(!started, "blocked upwind edge must not light downwind");
                TestRunner.AssertEqual(IncomingFireStatus.WaitingNoUpwindFuel, status, "status must be WaitingNoUpwindFuel");
                TestRunner.AssertEqual(0, edge.Fires.Count, "zero fires lit while waiting");

                // Also test wet/foamed/submerged upwind edge cells: still waits.
                for (int y = 5; y <= 25; y++)
                {
                    var c = new Cell2(5, y);
                    map.SetFuel(c, FuelKind.Dry);
                    if (y % 2 == 0) map.Firefoam.Add(c);
                    else map.Submerged.Add(c);
                }
                bool startedBlocked = RM_MovingFireKernel.TryStartIncomingFire(
                    map, edge, eastWind, default(PrevailingWindSpec), perimeter, centre, 200,
                    RM_IgnitionSettingsData.ShippedDefaults(), "incoming_fire", "caller", null,
                    out _, out IncomingFireStatus statusBlocked);
                TestRunner.AssertTrue(!startedBlocked, "foamed/submerged upwind edge still waits");
                TestRunner.AssertEqual(IncomingFireStatus.WaitingNoUpwindFuel, statusBlocked, "foamed/submerged status");
                Console.WriteLine("  incoming_fire/blocked_upwind_edge_waits_never_lights_downwind: bare + foam/submerged wait verified");
            });

            // Judge look LOOK-Ignition-blind_round-1 (sealed refusal, key T_INCOMING_FIRE_UPWIND_OFFLINE, "missing"): with the
            // upwind edge bare and fuel only on the side edges near the upwind corners, the fire must wait. It must not come in
            // from a side edge. Before the fix the 0.25 alignment gate (a 151-degree arc) lit (6,5) on the south edge here.
            t.RunCase("incoming_fire/side_edge_fuel_only_waits_and_lit_cell_is_on_the_upwind_edge", () =>
            {
                var perimeter = Perimeter(5, 5, 21); // x 5..25, y 5..25; centre (15,15)
                var centre = new Cell2(15, 15);
                WindSample eastWind = new WindSample(5.0, 0.0); // blows east (+x): the upwind edge is the west edge x = 5

                // 1. The refusal's case: the west edge (corners included) bare, dry grass on the south and north edges x 6..14.
                var sideMap = new FakeMap(40, FuelKind.Bare, 1.0);
                for (int x = 6; x <= 14; x++)
                {
                    sideMap.SetFuel(new Cell2(x, 5), FuelKind.Dry);
                    sideMap.SetFuel(new Cell2(x, 25), FuelKind.Dry);
                }
                var sideEdge = new RM_FireEdgeKernel();
                bool sideLit = RM_MovingFireKernel.TryStartIncomingFire(
                    sideMap, sideEdge, eastWind, default(PrevailingWindSpec), perimeter, centre, 100,
                    RM_IgnitionSettingsData.ShippedDefaults(), "incoming_fire", "caller", null,
                    out Cell2 sideCell, out IncomingFireStatus sideStatus);
                TestRunner.AssertTrue(!sideLit,
                    $"side-edge fuel only: the fire must wait, but it came in at ({sideCell.X},{sideCell.Y}) on a side edge");
                TestRunner.AssertEqual(IncomingFireStatus.WaitingNoUpwindFuel, sideStatus, "side-edge fuel only: status");
                TestRunner.AssertEqual(0, sideEdge.Fires.Count, "side-edge fuel only: zero fires");

                // 2. Every wind bearing: fuel only the perimeter cells that lie off the upwind edge (more than 47 degrees from
                // upwind, seen from the centre). The fire waits at every bearing; a side-edge or downwind ignition is a failure.
                int waits = 0;
                for (int deg = 0; deg < 360; deg += 5)
                {
                    WindSample wind = new WindSample(5.0, deg);
                    Vec2 wv = wind.UnitVector;
                    var map = new FakeMap(40, FuelKind.Bare, 1.0);
                    foreach (Cell2 c in perimeter)
                    {
                        double rx = c.X - centre.X, ry = c.Y - centre.Y;
                        double dot = (rx * (-wv.X) + ry * (-wv.Y)) / Math.Sqrt(rx * rx + ry * ry);
                        if (dot < Math.Cos(47.0 * Math.PI / 180.0)) map.SetFuel(c, FuelKind.Dry);
                    }
                    var edge = new RM_FireEdgeKernel();
                    bool lit = RM_MovingFireKernel.TryStartIncomingFire(
                        map, edge, wind, default(PrevailingWindSpec), perimeter, centre, 100,
                        RM_IgnitionSettingsData.ShippedDefaults(), "incoming_fire", "caller", null,
                        out Cell2 cell, out IncomingFireStatus st);
                    TestRunner.AssertTrue(!lit && st == IncomingFireStatus.WaitingNoUpwindFuel && edge.Fires.Count == 0,
                        $"angle {deg}: upwind edge bare, expected the fire to wait, got {st} at ({cell.X},{cell.Y})");
                    waits++;
                }

                // 3. The whole upwind edge serves, not only its middle: fuel only the west edge next to a corner.
                var cornerMap = new FakeMap(40, FuelKind.Bare, 1.0);
                var nearCorner = new Cell2(5, 6);
                cornerMap.SetFuel(nearCorner, FuelKind.Dry);
                var cornerEdge = new RM_FireEdgeKernel();
                bool cornerLit = RM_MovingFireKernel.TryStartIncomingFire(
                    cornerMap, cornerEdge, eastWind, default(PrevailingWindSpec), perimeter, centre, 100,
                    RM_IgnitionSettingsData.ShippedDefaults(), "incoming_fire", "caller", null,
                    out Cell2 cornerCell, out IncomingFireStatus cornerStatus);
                TestRunner.AssertTrue(cornerLit && cornerStatus == IncomingFireStatus.Lit, $"west edge near the corner lights, got {cornerStatus}");
                TestRunner.AssertEqual(nearCorner, cornerCell, "the lit cell is the fuelled west-edge cell");
                Console.WriteLine($"  incoming_fire/side_edge_fuel_only_waits_and_lit_cell_is_on_the_upwind_edge: side-only waits, {waits} bearings wait with the upwind edge bare, west edge near corner lights at ({cornerCell.X},{cornerCell.Y})");
            });

            t.RunCase("incoming_fire/calm_serves_any_fuelled_edge_and_prevailing_biases_choice", () =>
            {
                var map = new FakeMap(40, FuelKind.Bare, 1.0);
                // Only one fuelled cell on the east edge.
                var lone = new Cell2(25, 15);
                map.SetFuel(lone, FuelKind.Dry);
                var edge = new RM_FireEdgeKernel();
                var perimeter = Perimeter(5, 5, 21);
                var centre = new Cell2(15, 15);
                WindSample calm = new WindSample(0.0, 0.0);

                bool okCalm = RM_MovingFireKernel.SelectIncomingEdge(
                    map, edge, calm, default(PrevailingWindSpec), perimeter, centre, true,
                    out Cell2 pickCalm, out IncomingFireStatus stCalm);
                TestRunner.AssertTrue(okCalm && stCalm == IncomingFireStatus.Lit, "calm picks the lone fuelled edge");
                TestRunner.AssertEqual(lone, pickCalm, "calm selected the only fuelled cell");

                // Declared prevailing bearing (blowing toward 90 deg north -> upwind is south y=5):
                // with fuel on both north and south edges, prevailing bearing guides calm selection to south edge.
                var fullMap = new FakeMap(40, FuelKind.Dry, 1.0);
                var prevailingNorth = new PrevailingWindSpec(true, 90.0, 0.5);
                bool okPrev = RM_MovingFireKernel.SelectIncomingEdge(
                    fullMap, edge, calm, prevailingNorth, perimeter, centre, true,
                    out Cell2 pickPrev, out IncomingFireStatus stPrev);
                TestRunner.AssertTrue(okPrev && stPrev == IncomingFireStatus.Lit, "declared prevailing selects upwind edge");
                TestRunner.AssertTrue(pickPrev.Y < centre.Y, $"prevailing north (90 deg) picks south upwind cell, got ({pickPrev.X},{pickPrev.Y})");

                // Declared prevailing bearing also biases RM_WeatherWander + TryStartIncomingFire end-to-end.
                ulong rng = 42UL;
                double bearing = 270.0; // starts opposite 90 deg
                for (int step = 0; step < 400; step++)
                    bearing = RM_WeatherWander.Step(bearing, prevailingNorth, ref rng, 60);
                WindSample drifted = new WindSample(3.0, bearing);
                bool lit = RM_MovingFireKernel.TryStartIncomingFire(
                    fullMap, edge, drifted, prevailingNorth, perimeter, centre, 500,
                    RM_IgnitionSettingsData.ShippedDefaults(), "pyrelands_burn", "PyrelandsClock", null,
                    out Cell2 litCell, out IncomingFireStatus litSt);
                TestRunner.AssertTrue(lit && litSt == IncomingFireStatus.Lit, "real caller starts fire");
                TestRunner.AssertTrue(edge.Fires.ContainsKey(litCell), "returned litCell matches the fire that actually took");
                Console.WriteLine($"  incoming_fire/calm_serves_any_fuelled_edge_and_prevailing_biases_choice: calm={pickCalm.X},{pickCalm.Y} prev={pickPrev.X},{pickPrev.Y} lit={litCell.X},{litCell.Y}");
            });

            t.RunCase("incoming_fire/switch_off_blocks_and_tells_caller_no_warning", () =>
            {
                var map = new FakeMap(40, FuelKind.Dry, 1.0);
                var edge = new RM_FireEdgeKernel();
                var perimeter = Perimeter(5, 5, 21);
                var centre = new Cell2(15, 15);
                var offSettings = RM_IgnitionSettingsData.ShippedDefaults();
                offSettings.IncomingFiresEnabled = false;

                bool started = RM_MovingFireKernel.TryStartIncomingFire(
                    map, edge, new WindSample(4.0, 0.0), default(PrevailingWindSpec), perimeter, centre, 100,
                    offSettings, "incoming_fire", "caller", null, out _, out IncomingFireStatus st);
                TestRunner.AssertTrue(!started, "incomingFiresEnabled=false starts no fire");
                TestRunner.AssertEqual(IncomingFireStatus.Disabled, st, "caller receives Disabled so it sends no warning");
                TestRunner.AssertEqual(0, edge.Fires.Count, "no fires lit when disabled");
                Console.WriteLine("  incoming_fire/switch_off_blocks_and_tells_caller_no_warning: disabled returns Disabled, 0 fires");
            });

            t.RunCase("incoming_fire/fire_pace_slider_scales_front_speed", () =>
            {
                int RunSpread(float pace)
                {
                    var map = new FakeMap(40, FuelKind.Dry, 1.0);
                    var edge = new RM_FireEdgeKernel();
                    var settings = RM_IgnitionSettingsData.ShippedDefaults();
                    settings.FirePace = pace;
                    WindSample wind = new WindSample(4.0, 0.0);
                    edge.Light(map, new Cell2(5, 10), 0, wind);
                    for (int tick = 10; tick <= 600; tick += 10)
                        edge.Step(map, tick, wind, settings);
                    int maxX = 5;
                    foreach (Cell2 c in edge.Ignited)
                        if (c.X > maxX) maxX = c.X;
                    return maxX - 5;
                }

                int slow = RunSpread(0.5f);
                int norm = RunSpread(1.0f);
                int fast = RunSpread(2.0f);
                TestRunner.AssertTrue(slow < norm && norm < fast,
                    $"Fire pace must order spread distance: slow={slow} < default={norm} < fast={fast}");
                TestRunner.AssertEqual(1.0, RM_MovingFireKernel.EffectiveFirePace(RM_IgnitionSettingsData.ShippedDefaults()),
                    "default FirePace equals 1.0 (0.1.0 passed pace)");

                // Verify first-Step replan (link created by Light before first Step is immediately replanned to FirePace)
                // and SaveState/LoadState preserves Pace.
                var mapP = new FakeMap(40, FuelKind.Dry, 1.0);
                var edgeP = new RM_FireEdgeKernel();
                var fastSettings = RM_IgnitionSettingsData.ShippedDefaults();
                fastSettings.FirePace = 2.0f;
                WindSample wP = new WindSample(4.0, 0.0);
                edgeP.Light(mapP, new Cell2(5, 10), 0, wP);
                edgeP.Step(mapP, 10, wP, fastSettings);
                TestRunner.AssertNear(2.0, edgeP.Pace, 1e-6, "Pace updated on first Step");
                FireEdgeSnapshot snapP = edgeP.SaveState();
                var loadedP = new RM_FireEdgeKernel();
                loadedP.LoadState(snapP);
                TestRunner.AssertNear(2.0, loadedP.Pace, 1e-6, "LoadState preserves Pace");
                Console.WriteLine($"  incoming_fire/fire_pace_slider_scales_front_speed: reach slow={slow}, default={norm}, fast={fast}, save/load pace={loadedP.Pace:F1}");
            });
        }
    }
}
