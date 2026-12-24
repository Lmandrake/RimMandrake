// Offline tests of the pure rules the game-side code calls (Source/Kernel/RM_GameRulesKernel.cs and the forced path of
// RM_WindKernel.SampleAt). The game side holds no decision logic of its own: each decision here is the shipped one.
using System;
using System.Collections.Generic;

namespace RimMandrake.Ignition.SelfTest
{
    internal static class GameRulesTests
    {
        private static List<WindForcingSegment> TurnScript()
        {
            // RM_IgnitionFixture_WindScript_Turn (runtime_surface.md)
            double o = RM_WindLevels.Ordinary, g = RM_WindLevels.Gust;
            return new List<WindForcingSegment>
            {
                new WindForcingSegment(0, 1200, o, o, 30),
                new WindForcingSegment(1200, 2000, g, g, 30),
                new WindForcingSegment(2000, 2400, o, o, 30),
                new WindForcingSegment(2400, 3200, 0, 0, 30),
                new WindForcingSegment(3200, 3600, o, o, 30),
                new WindForcingSegment(3600, 5400, o, o, 130),
                new WindForcingSegment(5400, 6600, g, g, 130),
                new WindForcingSegment(6600, 7800, 0, 0, 130),
                new WindForcingSegment(7800, -1, o, o, 130),
            };
        }

        public static void Run(TestRunner t)
        {
            t.RunCase("game_rules/forcing_turn_script", () =>
            {
                var s = TurnScript();
                double st, b;
                TestRunner.AssertTrue(RM_WindForcing.Evaluate(s, 900, out st, out b), "forced at 900");
                TestRunner.AssertNear(RM_WindLevels.Ordinary, st, 1e-9, "ordinary strength");
                TestRunner.AssertNear(30, b, 1e-9, "ordinary bearing");
                RM_WindForcing.Evaluate(s, 1800, out st, out b);
                TestRunner.AssertNear(RM_WindLevels.Gust, st, 1e-9, "gust strength");
                RM_WindForcing.Evaluate(s, 3000, out st, out b);
                TestRunner.AssertNear(0, st, 1e-9, "calm strength");
                RM_WindForcing.Evaluate(s, 4800, out st, out b);
                TestRunner.AssertNear(130, b, 1e-9, "turned bearing");
                RM_WindForcing.Evaluate(s, 99999, out st, out b);
                TestRunner.AssertNear(RM_WindLevels.Ordinary, st, 1e-9, "open last segment");
                TestRunner.AssertTrue(!RM_WindForcing.Evaluate(new List<WindForcingSegment>(), 5, out st, out b), "no segments: not forced");
            });
            t.RunCase("game_rules/forcing_ramp_linear", () =>
            {
                var ramp = new List<WindForcingSegment> { new WindForcingSegment(1800, 5400, 0, RM_WindLevels.Gale, 0) };
                double st, b;
                RM_WindForcing.Evaluate(ramp, 3600, out st, out b);
                TestRunner.AssertNear(RM_WindLevels.Gale / 2.0, st, 1e-9, "ramp midpoint");
                TestRunner.AssertTrue(!RM_WindForcing.Evaluate(ramp, 100, out st, out b), "before the first segment: not forced");
            });
            t.RunCase("game_rules/forced_sample_is_the_forced_weather", () =>
            {
                var k = new RM_WindKernel(phaseBias: 1.3, phaseGust: 2.2, phaseLull: 0.4);
                var prev = new PrevailingWindSpec(true, 60, 0.35);
                WindSample w = k.SampleAt(new Cell2(5, 5), 3.0, 130.0, prev, null, forced: true);
                TestRunner.AssertNear(3.0, w.Strength, 1e-9, "forced strength unchanged by gust envelope");
                TestRunner.AssertNear(130.0, w.BearingDegrees, 1e-9, "forced bearing not pulled by drift or prevailing");
                WindSample c = k.SampleAt(new Cell2(5, 5), 0.0, 130.0, prev, null, forced: true);
                TestRunner.AssertTrue(c.IsCalm && c.Vx == 0 && c.Vy == 0, "forced calm is true calm");
                WindSample u = k.SampleAt(new Cell2(5, 5), 3.0, 130.0, prev, null);
                TestRunner.AssertTrue(Math.Abs(u.BearingDegrees - 130.0) > 1e-6, "unforced sample still drifts and is pulled");
            });
            t.RunCase("game_rules/forced_fan_still_adds", () =>
            {
                var k = new RM_WindKernel();
                k.RegisterLocalSource(new LocalWindSource("fan", LocalWindSourceKind.Fan, new Cell2(0, 0), 6, 2.0, 90, true));
                WindSample w = k.SampleAt(new Cell2(0, 1), 0.0, 0.0, default(PrevailingWindSpec), null, forced: true);
                TestRunner.AssertTrue(!w.IsCalm && w.Vy > 0, "a fan moves air in forced calm");
            });
            t.RunCase("game_rules/wander_follows_prevailing", () =>
            {
                ulong rng = 77UL;
                double b = 250.0, sx = 0, sy = 0;
                var prev = new PrevailingWindSpec(true, 60, 0.35);
                for (int i = 0; i < 4000; i++)
                {
                    b = RM_WeatherWander.Step(b, prev, ref rng, 60);
                    if (i > 500) { sx += Math.Cos(b * Math.PI / 180); sy += Math.Sin(b * Math.PI / 180); }
                }
                double mean = WindSample.WrapDegrees(Math.Atan2(sy, sx) * 180 / Math.PI);
                TestRunner.AssertTrue(Math.Abs(RM_WindKernel.AngularDiffDegrees(mean, 60)) < 25, "mean bearing near prevailing: " + mean);
            });
            t.RunCase("game_rules/wander_without_prevailing_wanders", () =>
            {
                ulong rng = 5UL;
                double b = 0.0;
                var seen = new bool[8];
                double maxStep = 0;
                for (int i = 0; i < 20000; i++)
                {
                    double nb = RM_WeatherWander.Step(b, default(PrevailingWindSpec), ref rng, 60);
                    maxStep = Math.Max(maxStep, Math.Abs(RM_WindKernel.AngularDiffDegrees(b, nb)));
                    b = nb;
                    seen[(int)(WindSample.WrapDegrees(b) / 45.0) % 8] = true;
                }
                int n = 0;
                foreach (bool s in seen) if (s) n++;
                TestRunner.AssertTrue(n >= 6, "wandering weather visits most bearings: " + n + " of 8 eighths");
                TestRunner.AssertTrue(maxStep < 10.0, "a bearing changes slowly per 60 ticks: max " + maxStep);
                ulong r1 = 9, r2 = 9;
                TestRunner.AssertNear(RM_WeatherWander.Step(10, default(PrevailingWindSpec), ref r1, 60),
                                      RM_WeatherWander.Step(10, default(PrevailingWindSpec), ref r2, 60), 0, "deterministic");
            });
            t.RunCase("game_rules/reader_lean_and_facing", () =>
            {
                TestRunner.AssertNear(0, RM_WindReaderRule.Lean(0), 0, "calm lean is zero");
                double lo = RM_WindReaderRule.Lean(RM_WindLevels.Ordinary), hi = RM_WindReaderRule.Lean(RM_WindLevels.Gust);
                TestRunner.AssertTrue(hi > lo && lo > 0 && hi < 1, "lean rises with strength and never saturates");
                double f = RM_WindReaderRule.Facing(77.0, new WindSample(0, 130, 0, 0, true));
                TestRunner.AssertNear(77.0, f, 0, "calm keeps the last facing");
                f = RM_WindReaderRule.Facing(77.0, new WindSample(3, 130));
                TestRunner.AssertNear(130.0, f, 1e-9, "a reader faces the way the air moves");
            });
            t.RunCase("game_rules/reader_pane_state_and_compass_word", () =>
            {
                TestRunner.AssertEqual("Calm", RM_WindReaderRule.PaneState(RM_WindReaderRule.Lean(0)), "no wind");
                TestRunner.AssertEqual("Light", RM_WindReaderRule.PaneState(RM_WindReaderRule.Lean(0.1)), "a breath of wind");
                TestRunner.AssertEqual("Light", RM_WindReaderRule.PaneState(RM_WindReaderRule.Lean(RM_WindLevels.Ordinary)), "an ordinary wind is not hard");
                TestRunner.AssertEqual("Hard", RM_WindReaderRule.PaneState(RM_WindReaderRule.Lean(RM_WindLevels.Strong)), "a strong wind is hard");
                TestRunner.AssertEqual("Hard", RM_WindReaderRule.PaneState(RM_WindReaderRule.Lean(RM_WindLevels.Gale)), "a gale is hard");
                string[] want = { "East", "Northeast", "North", "Northwest", "West", "Southwest", "South", "Southeast" };
                int read = 0;
                for (int d = -720; d <= 720; d++)
                {
                    double x = Math.Cos(d * Math.PI / 180.0), z = Math.Sin(d * Math.PI / 180.0);
                    string p = RM_WindReaderRule.PointName(d);
                    // The word agrees with where the tail is drawn (x east, z north) on every side but the two within 22.5 degrees.
                    if (Math.Abs(x) > 0.3827) TestRunner.AssertEqual(x > 0, p.ToLowerInvariant().Contains("east"), "east side at " + d);
                    if (Math.Abs(z) > 0.3827) TestRunner.AssertEqual(z > 0, p.ToLowerInvariant().Contains("north"), "north side at " + d);
                    read++;
                }
                for (int i = 0; i < 8; i++) TestRunner.AssertEqual(want[i], RM_WindReaderRule.PointName(i * 45.0), "point " + i);
                Console.WriteLine("  game_rules/reader_pane_state_and_compass_word: " + read + " bearings read, 0 wrong");
            });
            t.RunCase("game_rules/plume_density_and_material", () =>
            {
                var k = new RM_PlumeKernel();
                k.Puffs.Add(new SmokePuff(5, 5, 1.0, 0.8, 0, SmokeMaterialKind.Tar));
                k.Puffs.Add(new SmokePuff(7, 5, 0.3, 0.8, 0, SmokeMaterialKind.Grass));
                k.RebuildIndex();
                double d = k.OutdoorDensityAndMaterial(new Cell2(5, 5), out SmokeMaterialKind m, out bool any);
                TestRunner.AssertNear(k.OutdoorDensity(new Cell2(5, 5)), d, 1e-12, "same density as OutdoorDensity");
                TestRunner.AssertTrue(any && m == SmokeMaterialKind.Tar, "dominant material at the tar puff");
                k.OutdoorDensityAndMaterial(new Cell2(7, 5), out m, out any);
                TestRunner.AssertTrue(any && m == SmokeMaterialKind.Grass, "dominant material at the grass puff");
                k.OutdoorDensityAndMaterial(new Cell2(40, 40), out m, out any);
                TestRunner.AssertTrue(!any, "no material where no puff reaches");
                TestRunner.AssertEqual(2, RM_SmokeMaterialSurface.Ordinal(SmokeMaterialKind.OrdinaryFire), "surface ordinal OrdinaryFire");
                TestRunner.AssertEqual(0, RM_SmokeMaterialSurface.Ordinal(SmokeMaterialKind.Grass), "surface ordinal Grass");
                TestRunner.AssertEqual(1, RM_SmokeMaterialSurface.Ordinal(SmokeMaterialKind.Tar), "surface ordinal Tar");
            });
            t.RunCase("game_rules/extinguish_spends_no_fuel_and_stops_spread", () =>
            {
                var map = new FakeMap(12, FuelKind.Dry);
                var k = new RM_FireEdgeKernel();
                var w = new WindSample(3, 0);
                TestRunner.AssertTrue(k.Light(map, new Cell2(5, 5), 0, w), "lit");
                k.Step(map, 1, w);
                TestRunner.AssertTrue(k.Links.Count > 0, "links planned");
                TestRunner.AssertTrue(k.Extinguish(new Cell2(5, 5)), "extinguished");
                TestRunner.AssertTrue(!k.Fires.ContainsKey(new Cell2(5, 5)), "no fire left");
                TestRunner.AssertEqual(FuelKind.Dry, map.FuelAt(new Cell2(5, 5)), "fuel not spent");
                foreach (CellPair p in k.Links.Keys) TestRunner.AssertTrue(!p.Source.Equals(new Cell2(5, 5)), "no link left from the cell");
                k.Step(map, 100000, w);
                TestRunner.AssertEqual(0, k.Fires.Count, "nothing spreads after");
                TestRunner.AssertTrue(!k.Extinguish(new Cell2(1, 1)), "no fire: false");
                var k2 = new RM_FireEdgeKernel();
                var map2 = new FakeMap(12, FuelKind.Dry);
                k2.Light(map2, new Cell2(5, 5), 0, w);
                double firstEnd = k2.Fires[new Cell2(5, 5)].Ends;
                k2.Extinguish(new Cell2(5, 5));
                TestRunner.AssertTrue(k2.Light(map2, new Cell2(5, 5), 50, w), "relightable after a crew put it out");
                k2.Step(map2, firstEnd + 1, w);
                TestRunner.AssertTrue(k2.Fires.ContainsKey(new Cell2(5, 5)), "the old fire's expiry does not end the new fire");
            });
            t.RunCase("game_rules/safe_ignition_upwind_of_the_query_centre", () =>
            {
                var map = new FakeMap(100, FuelKind.Dry);
                var k = new RM_FireEdgeKernel();
                var wind = new WindSample(3, 0);   // toward +x: upwind is -x of the query's own centre
                var centre = new Cell2(8, 16);
                var eastOnly = new List<Cell2>();
                for (int dz = -1; dz <= 1; dz++) for (int dx = 2; dx <= 4; dx++) eastOnly.Add(new Cell2(centre.X + dx, centre.Y + dz));
                TestRunner.AssertTrue(!k.TrySelectSafeEdgeIgnition(map, wind, eastOnly, centre, out _),
                    "only downwind fuel of the query centre: wait (even though it lies west of the map centre)");
                var both = new List<Cell2>(eastOnly);
                for (int dz = -1; dz <= 1; dz++) for (int dx = -4; dx <= -2; dx++) both.Add(new Cell2(centre.X + dx, centre.Y + dz));
                TestRunner.AssertTrue(k.TrySelectSafeEdgeIgnition(map, wind, both, centre, out Cell2 pick) && pick.X < centre.X,
                    "upwind block of the query centre is chosen");
                TestRunner.AssertTrue(k.TrySelectSafeEdgeIgnition(map, new WindSample(0, 0, 0, 0, true), eastOnly, centre, out _),
                    "calm: the alternate fuel serves");
            });
            t.RunCase("game_rules/lit_hearth_launches_sparks_calm_and_gale", () =>
            {
                // A lit hearth (a contained steady flame) launches flights in calm and in a gale; calm sparks settle
                // beside it, gale sparks reach farther; nothing launches with the switch off.
                var map = new FakeMap(64, FuelKind.Bare, 1.0);
                var hearth = new Cell2(30, 30);
                double heat = RM_EmberKernel.HearthHeat(21.0);
                TestRunner.AssertTrue(heat > 0.0 && heat < RM_EmberKernel.HearthHeat(1000.0) + 1e-9, "a hearth has a bounded heat");
                var edge = new RM_FireEdgeKernel();
                var calm = new RM_EmberKernel(77UL);
                int launched = 0;
                var landed = new List<EmberLanding>();
                int aloftSamples = 0, samples = 0;
                for (int tk = 60; tk <= 600; tk += 10)
                {
                    launched += calm.EmitSteady(tk, hearth, heat, 0.0, true, "hearth", "unknown", 10, RM_EmberKernel.HearthSparkRate);
                    samples++;
                    if (calm.Flights.Count > 0) aloftSamples++;
                    calm.Step(map, edge, tk, new WindSample(0.0, 0.0), new WindSample(0.0, 0.0), null, landed.Add);
                }
                TestRunner.AssertTrue(launched > 0, "a calm lit hearth launches sparks");
                TestRunner.AssertTrue(aloftSamples * 2 > samples, "a lit hearth shows sparks aloft most of the time");
                TestRunner.AssertTrue(RM_EmberKernel.IgnitionChance(heat, 1.0) < 0.01, "a hearth spark rarely lights what it lands on");
                TestRunner.AssertTrue(landed.Count > 0, "calm sparks settle");
                foreach (EmberLanding ev in landed)
                {
                    TestRunner.AssertTrue(Math.Abs(ev.Target.X - hearth.X) <= 1 && Math.Abs(ev.Target.Y - hearth.Y) <= 1, "calm sparks end beside the hearth");
                    TestRunner.AssertTrue(!ev.TouchedDown, "calm sparks wink out in the air: none touches down");
                }
                var gale = new RM_EmberKernel(77UL);
                double far = 0;
                for (int tk = 60; tk <= 600; tk += 10)
                {
                    gale.EmitSteady(tk, hearth, heat, RM_WindLevels.Gale, true, "hearth", "unknown", 10, RM_EmberKernel.HearthSparkRate);
                    gale.Step(map, edge, tk, new WindSample(RM_WindLevels.Gale, 90.0), new WindSample(RM_WindLevels.Gale, 90.0), null,
                        ev => far = Math.Max(far, Math.Abs(ev.Target.X - hearth.X) + Math.Abs(ev.Target.Y - hearth.Y)));
                }
                TestRunner.AssertTrue(far > 1.5, "gale sparks reach past the hearth's neighbours");
                var off = new RM_EmberKernel(77UL);
                TestRunner.AssertEqual(0, off.EmitSteady(60, hearth, heat, 0.0, false, "hearth", "unknown"), "switch off: no launch");
            });
            t.RunCase("game_rules/light_fire_from_the_upwind_side", () =>
            {
                // wind toward +x (bearing 0): the safe side of a target is its west side; the first offset is west
                var order = RM_FireOrderRule.SafeSides(new WindSample(RM_WindLevels.Ordinary, 0.0));
                TestRunner.AssertEqual(8, order.Count, "eight neighbours");
                TestRunner.AssertEqual(-1, order[0].X, "west first (dx)");
                TestRunner.AssertEqual(0, order[0].Y, "west first (dz)");
                TestRunner.AssertTrue(order[7].X == 1 && order[7].Y == 0, "east (downwind) last");
                var north = RM_FireOrderRule.SafeSides(new WindSample(RM_WindLevels.Ordinary, 90.0));
                TestRunner.AssertTrue(north[0].X == 0 && north[0].Y == -1, "wind toward +z: stand on the -z side");
                var calm = RM_FireOrderRule.SafeSides(new WindSample(0.0, 0.0));
                TestRunner.AssertEqual(8, calm.Count, "calm: every side serves");
            });
            t.RunCase("game_rules/wall_built_on_burned_ground_is_fuel", () =>
            {
                // the front spent the cell at tick 1000; with nothing new on it, it stays spent
                TestRunner.AssertTrue(RM_SpentFuelRule.Spent(1000, false, -1), "bare scar: spent");
                // a wall that stood through the burn (built at 200) is the fuel that burned: spent
                TestRunner.AssertTrue(RM_SpentFuelRule.Spent(1000, false, 200), "wall that stood through the burn: spent");
                // a wooden wall raised on the scar afterwards (tick 5000) is new fuel: the front and a molotov light it
                TestRunner.AssertTrue(!RM_SpentFuelRule.Spent(1000, false, 5000), "wall built after the burn: fuel");
                // a plant that sprouted after the burn is new fuel; a cell that never burned is never spent
                TestRunner.AssertTrue(!RM_SpentFuelRule.Spent(1000, true, -1), "regrown: fuel");
                TestRunner.AssertTrue(!RM_SpentFuelRule.Spent(-1, false, 5000), "never burned: fuel");
            });
            t.RunCase("game_rules/rag_thrown_only_from_within_reach", () =>
            {
                // sc_fire_orders' thrower stands 6 cells from the aim: in reach, it throws where it stands
                var aim = new Cell2(10, 46);
                TestRunner.AssertTrue(RM_RagThrowRule.InReach(new Cell2(4, 46), aim), "6 cells: in reach");
                // a thrower 50 cells away is out of reach: it walks first, never throws across the map
                TestRunner.AssertTrue(!RM_RagThrowRule.InReach(new Cell2(60, 46), aim), "50 cells: out of reach");
                TestRunner.AssertTrue(!RM_RagThrowRule.InReach(new Cell2(10, 96), aim), "50 cells north: out of reach");
                TestRunner.AssertTrue(!RM_RagThrowRule.InReach(new Cell2(18, 46), aim), "8 cells: past the 7.9 rag range");
                TestRunner.AssertTrue(RM_RagThrowRule.InReach(new Cell2(15, 51), aim), "diagonal (5,5) (~7.07 cells): in reach");
                TestRunner.AssertTrue(!RM_RagThrowRule.InReach(new Cell2(16, 52), aim), "diagonal (6,6) (~8.49 cells): past reach");
                // it walks to the in-reach stand cell nearest itself; a cell past reach is never chosen
                var stands = new List<Cell2> { new Cell2(11, 46), new Cell2(19, 46), new Cell2(17, 46), new Cell2(16, 46) };
                List<int> order = RM_RagThrowRule.StandOrder(stands, new Cell2(60, 46), aim);
                TestRunner.AssertEqual(3, order.Count, "the 9-cell candidate is dropped");
                TestRunner.AssertEqual(2, order[0], "nearest the thrower first: (17,46)");
                TestRunner.AssertEqual(3, order[1], "then (16,46)");
                TestRunner.AssertEqual(0, order[2], "then (11,46)");
                // equal-reach candidates around the aim: the first pick follows the thrower's side and axis
                var ring = new List<Cell2> { new Cell2(3, 46), new Cell2(17, 46), new Cell2(10, 53) };
                List<int> fromEast = RM_RagThrowRule.StandOrder(ring, new Cell2(60, 46), aim);
                TestRunner.AssertEqual(1, fromEast[0], "east thrower picks east stand first: (17,46)");
                TestRunner.AssertEqual(2, fromEast[1], "east thrower picks north stand second: (10,53)");
                TestRunner.AssertEqual(0, fromEast[2], "east thrower picks far west stand last: (3,46)");
                List<int> fromWest = RM_RagThrowRule.StandOrder(ring, new Cell2(0, 46), aim);
                TestRunner.AssertEqual(0, fromWest[0], "west thrower picks west stand first: (3,46)");
                TestRunner.AssertEqual(2, fromWest[1], "west thrower picks north stand second: (10,53)");
                TestRunner.AssertEqual(1, fromWest[2], "west thrower picks far east stand last: (17,46)");
                List<int> fromNorth = RM_RagThrowRule.StandOrder(ring, new Cell2(10, 96), aim);
                TestRunner.AssertEqual(2, fromNorth[0], "north thrower picks north stand first: (10,53)");
                TestRunner.AssertEqual(0, RM_RagThrowRule.StandOrder(new List<Cell2> { new Cell2(30, 46) }, new Cell2(60, 46), aim).Count,
                    "no candidate in reach: none");
            });
            t.RunCase("game_rules/smoke_off_clears_its_residual_puffs", () =>
            {
                // switched off: no new puff, and the puffs aloft clear within a minute of game time (a residual that
                // clears, never a faint haze for the rest of the puffs' lifetime)
                var k = new RM_PlumeKernel();
                var wind = new WindSample(RM_WindLevels.Ordinary, 0.0);
                var emit = new List<SmokeEmission> { new SmokeEmission(new Cell2(20, 20), 0.3) };
                for (int tk = 60; tk <= 600; tk += 60) k.Step(tk, wind, emit, null);
                TestRunner.AssertTrue(k.Puffs.Count > 0, "puffs while on");
                var off = new RM_IgnitionSettingsData { SmokeAndVentilationEnabled = false };
                for (int tk = 660; tk <= 660 + 60 * 20; tk += 60) k.Step(tk, wind, emit, off);
                TestRunner.AssertEqual(0, k.Puffs.Count, "off: the residual puffs are gone within 20 air steps");
            });
            t.RunCase("game_rules/fire_weather_columns", () =>
            {
                var broad = new List<FireWeatherCell>();
                for (int x = 0; x < 8; x++) for (int z = 0; z < 12; z++) broad.Add(new FireWeatherCell(new Cell2(10 + x, 10 + z), 0.6, false));
                var roofed = new List<FireWeatherCell>();
                for (int x = 0; x < 8; x++) for (int z = 0; z < 12; z++) roofed.Add(new FireWeatherCell(new Cell2(60 + x, 10 + z), 0.6, true));
                var small = new List<FireWeatherCell>();
                for (int x = 0; x < 2; x++) for (int z = 0; z < 2; z++) small.Add(new FireWeatherCell(new Cell2(10 + x, 60 + z), 0.6, false));
                var all = new List<FireWeatherCell>(broad); all.AddRange(roofed); all.AddRange(small);
                List<FireWeatherColumn> cols = RM_FireWeatherRule.Columns(all);
                TestRunner.AssertEqual(3, cols.Count, "three separate fires, three columns");
                FireWeatherColumn b = cols.Find(c => c.CentreX < 30 && c.CentreY < 30);
                FireWeatherColumn r = cols.Find(c => c.CentreX > 50);
                FireWeatherColumn sm = cols.Find(c => c.CentreY > 50);
                TestRunner.AssertTrue(b.Strength > 0 && b.CentreX > 10 && b.CentreX < 18 && b.CentreY > 10 && b.CentreY < 22, "broad column over its patch");
                TestRunner.AssertTrue(sm.Strength < b.Strength && sm.Inflow < b.Inflow, "a small fire lofts and draws less");
                TestRunner.AssertTrue(r.Strength < b.Strength && r.Inflow < b.Inflow, "a roof damps loft and draw");
                TestRunner.AssertTrue(b.Inflow <= RM_FireWeatherRule.MaxInflow, "inflow is bounded");
                TestRunner.AssertTrue(RM_FireWeatherRule.LoftOf(0.6, false, b) > RM_FireWeatherRule.LoftOf(0.6, false, sm), "a broad front lofts more per cell");
                var cool = new List<FireWeatherCell>();
                foreach (FireWeatherCell c in broad) cool.Add(new FireWeatherCell(c.Cell, 0.05, false));
                FireWeatherColumn cb = RM_FireWeatherRule.Columns(cool)[0];
                TestRunner.AssertTrue(cb.Strength < b.Strength && cb.Inflow < b.Inflow, "a cooling front weakens continuously");
                TestRunner.AssertEqual(0, RM_FireWeatherRule.Columns(new List<FireWeatherCell> { new FireWeatherCell(new Cell2(1, 1), 0.0, false) }).Count, "no heat, no column");
                // the inflow source draws toward the centre near the fire and nothing far away
                var k = new RM_WindKernel();
                k.RegisterLocalSource(RM_FireWeatherRule.InflowSource("c", b));
                WindSample near = k.SampleAt(new Cell2(7, 16), 6.0, 0.0, default(PrevailingWindSpec), null, true);
                WindSample far = k.SampleAt(new Cell2(70, 70), 6.0, 0.0, default(PrevailingWindSpec), null, true);
                TestRunner.AssertTrue(near.Vx > 6.0 + 0.1, "west reader: drawn east toward the fire (with the wind)");
                TestRunner.AssertNear(6.0, far.Vx, 1e-6, "far reader keeps the background");
            });
            t.RunCase("game_rules/mixed_smoke_keeps_its_flame_share", () =>
            {
                var plumes = new RM_PlumeKernel();
                var emissions = new[]
                {
                    new SmokeEmission(new Cell2(20, 20), 1.0, SmokeMaterialKind.Grass, 1.0),
                    new SmokeEmission(new Cell2(21, 20), 3.0, SmokeMaterialKind.Tar),
                };
                var ground = new WindSample(4.0, 0.0);
                var above = new WindSample(4.0, 90.0);
                plumes.Step(60, ground, emissions);
                TestRunner.AssertEqual(1, plumes.Puffs.Count, "the sources share a cluster");
                SmokePuff puff = plumes.Puffs[0];
                TestRunner.AssertNear(0.25, puff.Rise, 1e-9, "one quarter of the mass was born in flame");
                double x = puff.X, y = puff.Y;
                plumes.Step(120, ground, null, localWind: (_, __) => ground, risingWind: (_, __) => above);
                TestRunner.AssertNear(0.36 * 4.0 * 0.75, puff.X - x, 1e-9, "ground flow carries three quarters");
                TestRunner.AssertNear(0.36 * 4.0 * 0.25, puff.Y - y, 1e-9, "flow above inflow carries one quarter");
            });
            t.RunCase("game_rules/fire_smoke_leaves_its_own_inflow", () =>
            {
                // bar plumes: "A player can see where smoke from fire or weather is going". Seen live 2026-12-04 (walk
                // save, tick 2600): a 262-cell grass fire in ordinary wind read 16.07 over its centre and 0 five cells
                // downwind of its edge, because the puffs rode the column's own ground inflow back to the centre. Smoke
                // born in flame rises with the air its fire draws in; cold smoke nearby still bends toward the fire
                // (plan.md §Local fire weather: "bends nearby plumes").
                var cells = new List<FireWeatherCell>();
                for (int x = 44; x <= 56; x++) for (int z = 44; z <= 56; z++) cells.Add(new FireWeatherCell(new Cell2(x, z), 0.8, false));
                FireWeatherColumn col = RM_FireWeatherRule.Columns(cells)[0];
                TestRunner.AssertTrue(col.Inflow > RM_WindLevels.Ordinary * 0.9, $"the staged fire draws about as hard as the ordinary wind blows: {col.Inflow:F2}");
                var tracer = new Cell2(50, 66);          // cold smoke ten cells off the fire's flank
                var lee = new Cell2(66, 50);             // ten cells downwind of the fire's lee edge
                double Run(bool inflow, double rise, out double tracerDrift)
                {
                    var k = new RM_WindKernel();
                    if (inflow) k.RegisterLocalSource(RM_FireWeatherRule.InflowSource("c", col));
                    WindSample At(double x, double y, bool fire) => k.SampleAt(new Cell2((int)Math.Round(x), (int)Math.Round(y)),
                        RM_WindLevels.Ordinary, 0.0, default(PrevailingWindSpec), null, true, null, 1.0, fire);
                    WindSample weather = new RM_WindKernel().SampleAt(new Cell2(0, 0), RM_WindLevels.Ordinary, 0.0, default(PrevailingWindSpec), null, true);
                    var fire = new RM_PlumeKernel();
                    var cold = new RM_PlumeKernel();
                    var burn = new List<SmokeEmission>();
                    foreach (FireWeatherCell c in cells) burn.Add(new SmokeEmission(c.Cell, 0.09, SmokeMaterialKind.Grass, rise));
                    var trace = new List<SmokeEmission> { new SmokeEmission(tracer, 0.6, SmokeMaterialKind.Tar) };
                    for (int step = 1; step <= 30; step++)
                    {
                        fire.Step(step * IgnitionMath.AirStepTicks, weather, burn, null, (x, y) => At(x, y, true), (x, y) => At(x, y, false));
                        cold.Step(step * IgnitionMath.AirStepTicks, weather, trace, null, (x, y) => At(x, y, true), (x, y) => At(x, y, false));
                    }
                    double m = 0, sy = 0;
                    foreach (SmokePuff p in cold.Puffs) { m += p.Mass; sy += p.Mass * p.Y; }
                    tracerDrift = sy / m - tracer.Y;     // negative: toward the fire (the fire lies at lower z)
                    return fire.OutdoorDensity(lee);
                }
                double open = Run(false, 1.0, out double driftOpen);
                double risen = Run(true, 1.0, out double driftRisen);
                double held = Run(true, 0.0, out _);
                TestRunner.AssertTrue(open > 0.2, $"with no column the plume reaches ten cells downwind of the fire: {open:F3}");
                TestRunner.AssertTrue(risen > 0.5 * open, $"smoke born in flame leaves its own column's inflow: {risen:F3} downwind against {open:F3} with no inflow");
                TestRunner.AssertTrue(held < 0.25 * open, $"cold smoke at the same place is held by the inflow (the control): {held:F3} against {open:F3}");
                TestRunner.AssertTrue(Math.Abs(driftOpen) < 0.05 && driftRisen < -0.5, $"a cold tracer plume beside the fire still bends toward it: {driftRisen:F2} cells against {driftOpen:F2}");
            });
            // his early look (2026-12-04): thinning smoke should "diffuse out and sparsify". Thin smoke paints as sparse wisps
            // of one faint step: the share of cells that paint falls with the smoke, while the mean opacity over a patch stays
            // the smoke's own (the paint still reads the one sample); smoke at or above the wisp step paints as before.
            t.RunCase("game_rules/thin_smoke_paints_as_sparse_wisps", () =>
            {
                foreach (double op in new[] { 0.01, 0.03, 0.08 })
                {
                    int painted = 0, n = 0;
                    double sum = 0.0;
                    for (int x = 0; x < 120; x++)
                        for (int z = 0; z < 120; z++, n++)
                        {
                            double a = RM_SmokePaint.Wisp(op, x, z);
                            TestRunner.AssertTrue(a == 0.0 || a == RM_SmokePaint.WispAlpha, $"a thin cell paints nothing or one wisp step: {op} -> {a}");
                            if (a > 0) painted++;
                            sum += a;
                        }
                    double share = (double)painted / n, expect = op / RM_SmokePaint.WispAlpha;
                    TestRunner.AssertTrue(Math.Abs(share - expect) < 0.15 * expect + 0.005, $"the share of painted cells follows the smoke: {op} -> {share:F3} (expected {expect:F3})");
                    TestRunner.AssertTrue(Math.Abs(sum / n - op) < 0.15 * op, $"the mean opacity of a patch is the smoke's own: {op} -> {sum / n:F4}");
                }
                foreach (double op in new[] { RM_SmokePaint.WispAlpha, 0.5, 0.7 })
                    TestRunner.AssertNear(op, RM_SmokePaint.Wisp(op, 7, 11), 0.0, "smoke at or above the wisp step paints its own opacity");
                TestRunner.AssertNear(0.0, RM_SmokePaint.Wisp(0.0, 7, 11), 0.0, "clean air paints nothing");
                TestRunner.AssertTrue(RM_SmokePaint.WispAlpha >= 0.1 && RM_SmokePaint.WispAlpha < RM_SmokePaint.MaxAlpha, "a wisp is a readable, faint step");
            });
            // his early look (2026-12-04): "We likely want 'smokey' or some other identifier to appear when the cursor hovers
            // over a smoke-filled area". The mouseover readout names the smoke under the cursor from the one sample the paint
            // reads: nothing where nothing paints, its kind, and a thickness word that rises with the smoke.
            t.RunCase("game_rules/hover_names_the_smoke_under_the_cursor", () =>
            {
                int Sf(SmokeMaterialKind k) => RM_SmokeMaterialSurface.Ordinal(k);
                string Word(double density, int material) =>
                    RM_SmokePaint.HoverWord(density, material, paints: RM_SmokePaint.Opacity(density, material) > 0);
                int grass = Sf(SmokeMaterialKind.Grass), tar = Sf(SmokeMaterialKind.Tar);
                TestRunner.AssertTrue(Word(0.0, grass) == null, "clean air names nothing");
                TestRunner.AssertTrue(Word(IgnitionMath.VisibleThreshold * 0.5, grass) == null, "air too thin to paint names nothing");
                string thin = Word(0.05, grass);
                TestRunner.AssertTrue(thin == "Thin grass smoke", $"a trace of grass smoke reads thin grass smoke: {thin}");
                TestRunner.AssertTrue(Word(3.0, tar) == "Dense tar smoke", "a tar bank reads dense tar smoke: " + Word(3.0, tar));
                TestRunner.AssertTrue((Word(0.6, -1) ?? "").EndsWith(" smoke"), "smoke with no material reads as smoke");
                TestRunner.AssertTrue((Word(0.6, Sf(SmokeMaterialKind.Weather)) ?? "").EndsWith("dust haze"), "a weather bank reads as dust haze");
                string[] order = { "Thin", "Thick", "Dense" };
                foreach (int m in new[] { -1, grass, tar, Sf(SmokeMaterialKind.Blast), Sf(SmokeMaterialKind.Weather) })
                {
                    int last = 0;
                    for (double d = 0.02; d <= 6.0; d += 0.01)
                    {
                        string w = Word(d, m);
                        TestRunner.AssertTrue(w != null, $"painted smoke always has a name: material {m} at {d:G3}");
                        int at = Array.FindIndex(order, o => w.StartsWith(o + " "));
                        TestRunner.AssertTrue(at >= 0 && at + 1 >= last, $"the thickness word rises with the smoke: material {m} at {d:G3} reads {w}");
                        last = at + 1;
                    }
                }
            });
            t.RunCase("game_rules/smoke_paint_reads_the_one_sample", () =>
            {
                // plan.md §Plumes: paint the same sampled density used by breath, eye effects and sight (smokeHead); loose
                // puffs overhead and a room's roof layer show fainter; grass reads light, tar dark
                int Sf(SmokeMaterialKind k) => RM_SmokeMaterialSurface.Ordinal(k);
                int grass = Sf(SmokeMaterialKind.Grass);
                TestRunner.AssertEqual(0, RM_SmokePaint.Level(RM_SmokePaint.Opacity(RM_SmokePaint.Shown(0.0, 0.0, 0.0), grass)), "clean air paints nothing");
                TestRunner.AssertEqual(0, RM_SmokePaint.Level(RM_SmokePaint.Opacity(IgnitionMath.VisibleThreshold * 0.5, grass)), "below the visible threshold paints nothing");
                TestRunner.AssertTrue(RM_SmokePaint.Level(RM_SmokePaint.Opacity(IgnitionMath.VisibleThreshold * 2, grass)) >= 1, "a visible trace paints");
                foreach (int m in new[] { -1, grass, Sf(SmokeMaterialKind.Tar), Sf(SmokeMaterialKind.Blast), Sf(SmokeMaterialKind.Weather) })
                {
                    int last = 0;
                    for (double d = 0.0; d <= 4.0; d += 0.01)
                    {
                        int l = RM_SmokePaint.Level(RM_SmokePaint.Opacity(d, m));
                        TestRunner.AssertTrue(l >= last && l <= RM_SmokePaint.Levels, $"the paint level rises with density and is bounded: material {m}, {d:G3} -> {l}");
                        last = l;
                    }
                }
                TestRunner.AssertNear(0.3, RM_SmokePaint.Shown(0.3, 0.0, 0.0), 1e-12, "the head sample itself is what paints");
                TestRunner.AssertTrue(RM_SmokePaint.Shown(0.0, 0.5, 0.0) > 0 && RM_SmokePaint.Shown(0.0, 0.5, 0.0) < 0.5, "overhead puffs show, fainter");
                TestRunner.AssertTrue(RM_SmokePaint.Shown(0.0, 0.0, 0.5) > 0 && RM_SmokePaint.Shown(0.0, 0.0, 0.5) < 0.5, "a room's roof layer shows, fainter");
                TestRunner.AssertTrue(RM_SmokePaint.AlphaOf(RM_SmokePaint.Levels) <= 0.9 && RM_SmokePaint.AlphaOf(1) > 0.0, "never a solid fill");
                foreach (int m in new[] { -1, grass, Sf(SmokeMaterialKind.Tar), Sf(SmokeMaterialKind.Blast), Sf(SmokeMaterialKind.Weather) })
                    TestRunner.AssertTrue(RM_SmokePaint.Opacity(100.0, m) < 0.95, $"material {m} never paints a solid fill: the ground stays faintly readable");
                double Lum(int m) { RM_SmokePaint.ColorOf(m, out double r, out double g, out double b); return 0.3 * r + 0.59 * g + 0.11 * b; }
                // the painted field holds the runtime surface's ordinal (RM_SmokeMaterialSurface), not the kernel enum: the
                // blind round of 1ad125a7 read grass smoke painted as tar and tar as ordinary smoke
                // (his pick at the second look, 2026-12-05: grass and ordinary fire smoke paint in blast smoke's grey, so the
                // colours alone no longer tell those three apart; the ordinal is read through the colour of tar and weather
                // dust and through each material's own optical thickness)
                TestRunner.AssertTrue(Lum(Sf(SmokeMaterialKind.Tar)) + 0.2 < Lum(Sf(SmokeMaterialKind.Grass)),
                                      "a tar bank reads dark beside grass smoke");
                foreach (SmokeMaterialKind k in new[] { SmokeMaterialKind.Tar, SmokeMaterialKind.Weather })
                    TestRunner.AssertTrue(Math.Abs(Lum(Sf(k)) - Lum(Sf(SmokeMaterialKind.OrdinaryFire))) > 0.05, $"{k} paints its own colour, not ordinary smoke's");
                var thickSeen = new HashSet<double>();
                foreach (SmokeMaterialKind k in new[] { SmokeMaterialKind.Grass, SmokeMaterialKind.Tar, SmokeMaterialKind.Blast, SmokeMaterialKind.OrdinaryFire })
                    TestRunner.AssertTrue(thickSeen.Add(RM_SmokePaint.Thickness(Sf(k))), $"{k} paints with its own thickness, not another material's");
                TestRunner.AssertTrue(RM_SmokePaint.Thickness(Sf(SmokeMaterialKind.Grass)) < RM_SmokePaint.Thickness(Sf(SmokeMaterialKind.OrdinaryFire))
                                      && RM_SmokePaint.Thickness(Sf(SmokeMaterialKind.OrdinaryFire)) < RM_SmokePaint.Thickness(Sf(SmokeMaterialKind.Blast))
                                      && RM_SmokePaint.Thickness(Sf(SmokeMaterialKind.Blast)) < RM_SmokePaint.Thickness(Sf(SmokeMaterialKind.Tar)),
                                      "pale grass smoke is the thinnest, tar the thickest");
                TestRunner.AssertNear(Lum(Sf(SmokeMaterialKind.OrdinaryFire)), Lum(-1), 1e-12, "no material reads as ordinary fire smoke");
                TestRunner.AssertNear(RM_SmokePaint.Thickness(Sf(SmokeMaterialKind.OrdinaryFire)), RM_SmokePaint.Thickness(-1), 1e-12, "no material paints as thick as ordinary fire smoke");
            });
            t.RunCase("game_rules/smoke_paint_broad_plume_thins_downwind", () =>
            {
                // second-look staging fault 3: a broad grass fire's plume (head density 2.46, 2.21, 1.63, 0.92 at 1, 3, 6 and
                // 10 cells downwind, read live) painted one flat top step and thinned only at its far end
                int grass = RM_SmokeMaterialSurface.Ordinal(SmokeMaterialKind.Grass);
                double[] plume = { 2.46, 2.21, 1.63, 0.92, 0.35, 0.05 };
                for (int k = 1; k < plume.Length; k++)
                {
                    int near = RM_SmokePaint.Level(RM_SmokePaint.Opacity(plume[k - 1], grass));
                    int far = RM_SmokePaint.Level(RM_SmokePaint.Opacity(plume[k], grass));
                    TestRunner.AssertTrue(far < near, $"the plume paints thinner downwind: {plume[k - 1]} -> level {near}, {plume[k]} -> level {far}");
                }
                TestRunner.AssertTrue(RM_SmokePaint.Opacity(4.0, grass) > RM_SmokePaint.Opacity(2.0, grass), "no flat top: denser smoke still paints thicker");
            });
            t.RunCase("game_rules/smoke_paint_stays_grey_after_the_light", () =>
            {
                // second-look staging fault 4: under the red-sun sky and firelight the darker paints read as orange glow;
                // the smoke is drawn after the game's light, in neutral greys, and daylight changes only its brightness
                TestRunner.AssertTrue(RM_SmokePaint.PaintAfterLight, "the smoke is drawn after the game's light (a post-light shader)");
                // the fresh judge of ba57b1886b33 (sealed REFUSE, 2026-12-05 10:14Z): after the sky's first step the red-sun
                // ground tint (HeatAshSky.UpdateSky, a solid-colour square per cell) drew OVER the smoke, so grass smoke read
                // pink-red and the tar bank see-through. The draw order is set, not left to altitude: lighting overlay (3100)
                // < red-sun ground and water tint < smoke < fog of war (3175)
                TestRunner.AssertTrue(3100 < RM_SkyKernel.GroundTintQueue && RM_SkyKernel.GroundTintQueue < RM_SmokePaint.RenderQueue
                                      && RM_SmokePaint.RenderQueue < 3175,
                                      $"the red-sun tint draws after the light and under the smoke, the smoke under the fog: {RM_SkyKernel.GroundTintQueue} < {RM_SmokePaint.RenderQueue}");
                // and the tint shows only through the smoke: with smoke off the tint under the broad fire's plume reads as a
                // deep red patch, and grey smoke over it read pink (live, 2026-12-05). A painted cloud hides the lit ground
                // in the share of its opacity
                int grassM = RM_SmokeMaterialSurface.Ordinal(SmokeMaterialKind.Grass);
                double dense = RM_SmokePaint.Opacity(2.46, grassM), thin = RM_SmokePaint.Opacity(0.05, grassM);
                TestRunner.AssertNear(0.8, RM_SkyKernel.GroundTintUnder(0.8, 0.0), 1e-12, "with no smoke painted, the ground tint is whole");
                TestRunner.AssertTrue(RM_SkyKernel.GroundTintUnder(1.0, dense) <= 0.3, $"under a dense grass bank the red ground barely shows: {RM_SkyKernel.GroundTintUnder(1.0, dense):F2}");
                TestRunner.AssertTrue(RM_SkyKernel.GroundTintUnder(1.0, thin) > 0.9, "beside a thin plume the reddened light still shows");
                foreach (SmokeMaterialKind k in new[] { SmokeMaterialKind.Grass, SmokeMaterialKind.Tar, SmokeMaterialKind.Blast, SmokeMaterialKind.OrdinaryFire })
                {
                    RM_SmokePaint.ColorOf(RM_SmokeMaterialSurface.Ordinal(k), out double r, out double g, out double b);
                    TestRunner.AssertTrue(Math.Abs(r - g) <= 0.01 && Math.Abs(g - b) <= 0.01 && Math.Abs(r - b) <= 0.01, $"{k} smoke is a neutral grey, not warm: {r:F2} {g:F2} {b:F2}");
                }
                TestRunner.AssertNear(1.0, RM_SmokePaint.Brightness(1.0), 1e-12, "full daylight paints the colour itself");
                TestRunner.AssertNear(RM_SmokePaint.NightBrightness, RM_SmokePaint.Brightness(0.0), 1e-12, "a dark night dims it");
                TestRunner.AssertTrue(RM_SmokePaint.Brightness(0.5) > RM_SmokePaint.Brightness(0.2) && RM_SmokePaint.NightBrightness > 0, "brightness follows the sky and never goes black");
            });
            t.RunCase("game_rules/smoke_paint_tar_bank_reads_dense", () =>
            {
                // second-look staging fault 6: the tar source (head density 0.22) painted only a faint brown stain; soot-rich
                // tar is optically thick, so its bank reads dense and dark
                int tar = RM_SmokeMaterialSurface.Ordinal(SmokeMaterialKind.Tar), grass = RM_SmokeMaterialSurface.Ordinal(SmokeMaterialKind.Grass);
                TestRunner.AssertTrue(RM_SmokePaint.Opacity(0.22, tar) >= RM_SmokePaint.Opacity(0.88, grass), $"tar at its source paints as thick as grass smoke four times as dense: {RM_SmokePaint.Opacity(0.22, tar):F2} vs {RM_SmokePaint.Opacity(0.88, grass):F2}");
                TestRunner.AssertTrue(RM_SmokePaint.Level(RM_SmokePaint.Opacity(0.22, tar)) >= RM_SmokePaint.Levels / 2, "a tar bank paints at least half strength at its source");
                TestRunner.AssertTrue(RM_SmokePaint.Level(RM_SmokePaint.Opacity(0.069, tar)) < RM_SmokePaint.Level(RM_SmokePaint.Opacity(0.22, tar)), "and it still thins downwind");
                // the fresh judge of 36736be2b9 (sealed REFUSE, 2026-12-05): on the dark rock of the second-look map (ground
                // luminance about 0.29) the 0.42 grey tar plume read fainter than the small grass fire's plume (0.62 at its
                // source), so the thin grass looked denser than the dense tar. How much a cloud stands out from its ground:
                double Stand(int m, double d, double ground)
                {
                    RM_SmokePaint.ColorOf(m, out double r, out double g, out double b);
                    return RM_SmokePaint.Opacity(d, m) * Math.Abs(0.3 * r + 0.59 * g + 0.11 * b - ground);
                }
                foreach (double ground in new[] { 0.29, 0.6 })
                    TestRunner.AssertTrue(Stand(tar, 0.22, ground) > Stand(grass, 0.62, ground),
                        $"over ground {ground}: the tar bank at its source stands out more than the small grass plume at its source ({Stand(tar, 0.22, ground):F3} vs {Stand(grass, 0.62, ground):F3})");
            });
            t.RunCase("game_rules/smoke_paint_his_pick_grass_smoke_in_column_c_grey", () =>
            {
                // his words at the second look, 2026-12-05: "I preferred column C, except that tar smoke really should be
                // extremely black at all times". Column C drew every grass and ordinary fire puff in blast smoke's paint.
                // A paint colour he picked, not a bar: the test holds the pick (same colour as blast), not a number.
                int blast = RM_SmokeMaterialSurface.Ordinal(SmokeMaterialKind.Blast);
                RM_SmokePaint.ColorOf(blast, out double br, out double bg, out double bb);
                foreach (SmokeMaterialKind k in new[] { SmokeMaterialKind.Grass, SmokeMaterialKind.OrdinaryFire })
                {
                    RM_SmokePaint.ColorOf(RM_SmokeMaterialSurface.Ordinal(k), out double r, out double g, out double b);
                    Console.WriteLine($"  smoke paint pick: {k} {r:F2} {g:F2} {b:F2} vs column C (blast) {br:F2} {bg:F2} {bb:F2}");
                    TestRunner.AssertTrue(r == br && g == bg && b == bb, $"{k} smoke paints {r:F2} {g:F2} {b:F2}, not column C's grey {br:F2} {bg:F2} {bb:F2}");
                }
            });
            t.RunCase("game_rules/smoke_paint_tar_reads_as_smoke_not_a_black_spill", () =>
            {
                // his words at the Ignition 0.2.0 walk, 2026-12-11: "Good god the tar smoke is absolutely midnight black. Way
                // too black. There's no texture or anything." The dissolve of 2026-12-05 painted every shown texel of tar at
                // 0.05 black, 4 passes deep (a walk capture read 13/9/5 over ground 61/38/23). Tar reads as smoke: dark, with
                // visible structure, edges that thin out, lighter than pure black. Read the mean at each density so
                // a few faint wisps cannot hide a hard edge.
                int tar = RM_SmokeMaterialSurface.Ordinal(SmokeMaterialKind.Tar), grass = RM_SmokeMaterialSurface.Ordinal(SmokeMaterialKind.Grass);
                double Lum(int m) { RM_SmokePaint.ColorOf(m, out double r, out double g, out double b); return 0.3 * r + 0.59 * g + 0.11 * b; }
                double MeanPaint(double density)
                {
                    const int cells = 2500;
                    double op = RM_SmokePaint.Opacity(density, tar), sum = 0.0;
                    for (int i = 0; i < cells; i++)
                        sum += RM_SmokePaint.Wisp(op, i % 50, i / 50 + 3);
                    return sum / cells;
                }
                double bank = MeanPaint(0.22), last = bank;
                foreach (double density in new[] { IgnitionMath.VisibleThreshold * 10, IgnitionMath.VisibleThreshold * 5,
                                                   IgnitionMath.VisibleThreshold * 2.5, IgnitionMath.VisibleThreshold * 1.25 })
                {
                    double mean = MeanPaint(density);
                    TestRunner.AssertTrue(mean > 0.0 && mean < last,
                        $"tar thins toward its edge: mean paint at density {density:G3} is {mean:F3}, against {last:F3} closer to the bank");
                    last = mean;
                }
                TestRunner.AssertTrue(last <= 0.5 * bank, $"the outer fringe paints {last:F3}, more than half the bank's {bank:F3}");
                // the billows: under the two panned flow sheets, where both read clear the cloud alone shows (a lighter
                // gap); where both read dense the cell shows darker than its mean
                double dense = RM_SmokePaint.Opacity(5.0, tar), gap = RM_SmokePaint.BlobAlphaUnderFlow(dense);
                double s = RM_SmokePaint.FlowSheetAlpha(dense), peak = 1.0 - (1.0 - gap) * (1.0 - s) * (1.0 - s);
                Console.WriteLine($"  tar as smoke: colour luminance {Lum(tar):F3} (from 0.08: lighter than the 0.05 of the walk; grass {Lum(grass):F3}); most opaque {RM_SmokePaint.MaxAlphaOf(tar):F2} (at most 0.85); outer fringe mean {last:F3} (at most half the bank's {bank:F3}); dense bank between billows {gap:F3} .. {peak:F3} (spread at least 0.10)");
                TestRunner.AssertTrue(Lum(tar) >= 0.08, $"tar paints {Lum(tar):F3}: midnight black, not smoke");
                TestRunner.AssertTrue(Lum(tar) + 0.2 < Lum(grass), "tar still reads dark beside grass smoke");
                TestRunner.AssertTrue(RM_SmokePaint.MaxAlphaOf(tar) <= 0.85, $"a tar bank paints {RM_SmokePaint.MaxAlphaOf(tar):F2} opaque: a flat fill that hides the ground");
                TestRunner.AssertTrue(peak - gap >= 0.10, $"the flow sheets vary a dense tar bank by {peak - gap:F3}: no texture");
            });
            t.RunCase("game_rules/smoke_paint_two_kinds_meet_softly", () =>
            {
                // second-look staging fault 5: a cell painted only its dominant material, so grass and tar smoke met in a hard
                // straight edge; a cell mixes the materials of its neighbourhood
                int grass = RM_SmokeMaterialSurface.Ordinal(SmokeMaterialKind.Grass), tar = RM_SmokeMaterialSurface.Ordinal(SmokeMaterialKind.Tar);
                double ShareOfTar(int x)
                {
                    var mats = new int[9]; var shown = new double[9];
                    for (int dz = -1; dz <= 1; dz++)
                        for (int dx = -1; dx <= 1; dx++)
                        {
                            int i = (dz + 1) * 3 + dx + 1;
                            mats[i] = x + dx < 10 ? grass : tar;
                            shown[i] = 0.8;
                        }
                    RM_SmokePaint.Mix(mats, shown, out int m1, out double s1, out int m2, out double s2);
                    TestRunner.AssertNear(1.0, s1 + s2, 1e-12, "the two shares make the whole");
                    return (m1 == tar ? s1 : 0) + (m2 == tar && m2 != m1 ? s2 : 0);
                }
                TestRunner.AssertNear(0.0, ShareOfTar(5), 1e-12, "inside the grass smoke: grass alone");
                TestRunner.AssertNear(1.0, ShareOfTar(14), 1e-12, "inside the tar smoke: tar alone");
                double a = ShareOfTar(9), b = ShareOfTar(10);
                TestRunner.AssertTrue(a > 0.15 && a < 0.5 && b > 0.5 && b < 0.85, $"at the meeting both kinds paint: tar share {a:F2} then {b:F2}");
            });
            t.RunCase("game_rules/smoke_paint_sections_meet_without_seams", () =>
            {
                // second-look staging fault 2: hard straight seams every 17 cells (the map sections): a cloud of one section
                // overhung its neighbour, and the order in which sections draw changed what showed. Each cloud is clipped to
                // the section that draws it; a section also draws its neighbours' clipped clouds: every pixel belongs to one
                // section, and the pieces of a cloud tile it exactly with continuous texture coordinates
                const int Sec = 17;
                TestRunner.AssertTrue(RM_SmokePaint.MaxReach < 1.0, "a cloud reaches under one cell past its own: a section draws its own cells and one ring around");
                for (int z = 10; z < 40; z++)
                    for (int x = 10; x < 40; x++)
                    {
                        RM_SmokePaint.CloudQuad(x, z, out double x1, out double z1, out double x2, out double z2, out bool fu, out bool fv);
                        TestRunner.AssertTrue(x1 >= x - RM_SmokePaint.MaxReach - 1e-9 && x2 <= x + 1 + RM_SmokePaint.MaxReach + 1e-9 && z1 >= z - RM_SmokePaint.MaxReach - 1e-9 && z2 <= z + 1 + RM_SmokePaint.MaxReach + 1e-9, $"cloud of ({x},{z}) within its reach");
                        double area = 0;
                        int pieces = 0;
                        for (int sz = 0; sz < 3; sz++)
                            for (int sx = 0; sx < 3; sx++)
                            {
                                double rx1 = sx * Sec, rz1 = sz * Sec, rx2 = rx1 + Sec, rz2 = rz1 + Sec;
                                if (!RM_SmokePaint.Clip(x1, z1, x2, z2, fu, fv, rx1, rz1, rx2, rz2, out double cx1, out double cz1, out double cx2, out double cz2, out double u0, out double u1, out double v0, out double v1)) continue;
                                pieces++;
                                TestRunner.AssertTrue(cx1 >= rx1 && cx2 <= rx2 && cz1 >= rz1 && cz2 <= rz2, "a piece stays inside the section that draws it");
                                // texture coordinates: the piece's own share of the quad, mirrored as the quad is
                                double eu0 = (cx1 - x1) / (x2 - x1), eu1 = (cx2 - x1) / (x2 - x1);
                                if (fu) { eu0 = 1 - eu0; eu1 = 1 - eu1; }
                                TestRunner.AssertNear(eu0, u0, 1e-9, "u where the piece starts");
                                TestRunner.AssertNear(eu1, u1, 1e-9, "u where the piece ends");
                                double ev0 = (cz1 - z1) / (z2 - z1), ev1 = (cz2 - z1) / (z2 - z1);
                                if (fv) { ev0 = 1 - ev0; ev1 = 1 - ev1; }
                                TestRunner.AssertNear(ev0, v0, 1e-9, "v where the piece starts");
                                TestRunner.AssertNear(ev1, v1, 1e-9, "v where the piece ends");
                                area += (cx2 - cx1) * (cz2 - cz1);
                            }
                        TestRunner.AssertNear((x2 - x1) * (z2 - z1), area, 1e-9, $"the pieces of cloud ({x},{z}) tile it exactly ({pieces} pieces)");
                    }
            });
            t.RunCase("game_rules/closed_eyes_use_their_own_protection", () =>
            {
                // plan.md §Plumes: "Closed, protected eyes use their own protection": a sleeping pawn's shut eyes sting far
                // less than open ones; goggles never protect less when the eyes are shut
                TestRunner.AssertNear(0.0, RM_BreathingRule.EyeProtection(0.0, true), 1e-12, "open bare eyes: no protection");
                TestRunner.AssertTrue(RM_BreathingRule.EyeProtection(0.0, false) >= 0.75, "shut eyes protect themselves");
                TestRunner.AssertNear(0.9, RM_BreathingRule.EyeProtection(0.9, true), 1e-12, "goggles on open eyes");
                TestRunner.AssertTrue(RM_BreathingRule.EyeProtection(0.9, false) >= 0.9, "goggles on shut eyes: never less");
                var open = new BreathingState(); var shut = new BreathingState();
                for (int sec = 1; sec <= 30; sec++)
                {
                    RM_BreathingRule.Step(ref open, 0.0, 0.0, 0.6, 0, RM_BreathingRule.EyeProtection(0.0, true), false, 1.0);
                    RM_BreathingRule.Step(ref shut, 0.0, 0.0, 0.6, 0, RM_BreathingRule.EyeProtection(0.0, false), false, 1.0);
                }
                TestRunner.AssertTrue(shut.Eye < open.Eye / 3, $"a sleeper's eyes sting far less: {shut.Eye:G3} vs {open.Eye:G3}");
            });
            t.RunCase("game_rules/sealed_full_head_gear_protects_the_eyes", () =>
            {
                // contracts.md BreathingHarm: "Independently read eye coverage for eye effects". A sealed full-head piece
                // (Apparel_VacsuitHelmet, Apparel_GasMask: FullHead, immuneToToxGasExposure; vanilla's gas mask "prevents tox
                // gas irritants from entering through the eyes and mouth") keeps smoke off the eyes. Seen Pyrelands visit 5
                // sc_smoke_weather_chokes: the masked pawn's RM_EyeSting 0.184 against the bare pawn's 0.172.
                TestRunner.AssertTrue(RM_BreathingRule.GroupHoldsEyes("Eyes"), "the Eyes group holds the eyes");
                TestRunner.AssertTrue(RM_BreathingRule.GroupHoldsEyes("FullHead"), "the FullHead group holds the eyes");
                TestRunner.AssertTrue(!RM_BreathingRule.GroupHoldsEyes("UpperHead"), "a cap (UpperHead) leaves the eyes bare");
                TestRunner.AssertTrue(!RM_BreathingRule.GroupHoldsEyes("Torso"), "a shirt leaves the eyes bare");
                double sealedHelmet = RM_BreathingRule.NativeGearEyeProtection(RM_BreathingRule.GroupHoldsEyes("FullHead"), true);
                double goggles = RM_BreathingRule.NativeGearEyeProtection(true, false);
                TestRunner.AssertTrue(sealedHelmet > 0, $"a sealed full-head helmet protects the eyes: {sealedHelmet:G3}");
                TestRunner.AssertTrue(sealedHelmet > goggles, $"a seal keeps more off the eyes than a cover: {sealedHelmet:G3} vs {goggles:G3}");
                TestRunner.AssertNear(0.0, RM_BreathingRule.NativeGearEyeProtection(false, false), 1e-12, "bare eyes: none");
                var bare = new BreathingState(); var sealedEyes = new BreathingState();
                for (int sec = 1; sec <= 30; sec++)
                {
                    RM_BreathingRule.Step(ref bare, 0.0, 0.0, 0.6, 0, RM_BreathingRule.EyeProtection(0.0, true), false, 1.0);
                    RM_BreathingRule.Step(ref sealedEyes, 0.0, 0.0, 0.6, 0, RM_BreathingRule.EyeProtection(sealedHelmet, true), false, 1.0);
                }
                TestRunner.AssertTrue(sealedEyes.Eye < bare.Eye / 3, $"eyes under a sealed helmet sting far less: {sealedEyes.Eye:G3} vs {bare.Eye:G3}");
            });
            t.RunCase("game_rules/contract_gust_bounds_and_gas_sources", () =>
            {
                // contracts.md Wind: a registered gust bound caps the weather strength (the lowest bound wins); none leaves it
                TestRunner.AssertNear(9.0, RM_ContractRules.BoundGust(9.0, new double[0]), 1e-12, "no bound: unchanged");
                TestRunner.AssertNear(6.0, RM_ContractRules.BoundGust(9.0, new[] { 8.0, 6.0 }), 1e-12, "the lowest bound wins");
                TestRunner.AssertNear(3.0, RM_ContractRules.BoundGust(3.0, new[] { 6.0 }), 1e-12, "under the bound: unchanged");
                TestRunner.AssertNear(0.0, RM_ContractRules.BoundGust(5.0, new[] { -2.0 }), 1e-12, "a bad negative bound reads as calm, never a negative wind");
                // contracts.md GasSource: an omitted or bad rate emits none; a rate spreads over the reachable cells, at least
                // one unit on each while the rate covers them; cells with no air path receive nothing
                int Sum(int rate, int cells, int step) { int s = 0; for (int c = 0; c < cells; c++) s += RM_ContractRules.GasAt(rate, cells, c, step); return s; }
                TestRunner.AssertEqual(0, Sum(0, 4, 0), "omitted rate emits none");
                TestRunner.AssertEqual(0, Sum(-5, 4, 0), "a bad rate emits none");
                TestRunner.AssertEqual(0, RM_ContractRules.GasAt(100, 0, 0, 0), "no reachable cell receives nothing");
                TestRunner.AssertEqual(25, RM_ContractRules.GasAt(100, 4, 2, 0), "a rate spreads over its cells");
                for (int step = 0; step < 6; step++)
                {
                    TestRunner.AssertEqual(1, Sum(1, 4, step), "the declared rate is the total: one unit over four cells is one unit");
                    TestRunner.AssertEqual(7, Sum(7, 3, step), "a remainder is not lost or doubled");
                }
                int[] got = new int[4];
                for (int step = 0; step < 4; step++) for (int c = 0; c < 4; c++) got[c] += RM_ContractRules.GasAt(1, 4, c, step);
                TestRunner.AssertTrue(got[0] == 1 && got[1] == 1 && got[2] == 1 && got[3] == 1, "a small rate rotates over its cells");
            });
            t.RunCase("game_rules/fire_sound_crackle_to_roar", () =>
            {
                // plan.md §Local fire weather: one sound per burning area, mixed from a nearby crackle up to a sustained
                // roar by the same heat and wind that drive the column (never per fleck)
                var broad = new List<FireWeatherCell>();
                for (int x = 0; x < 8; x++) for (int z = 0; z < 12; z++) broad.Add(new FireWeatherCell(new Cell2(10 + x, 10 + z), 0.6, false));
                var small = new List<FireWeatherCell>();
                for (int x = 0; x < 2; x++) for (int z = 0; z < 2; z++) small.Add(new FireWeatherCell(new Cell2(10 + x, 60 + z), 0.6, false));
                FireWeatherColumn b = RM_FireWeatherRule.Columns(broad)[0];
                FireWeatherColumn sm = RM_FireWeatherRule.Columns(small)[0];
                double calm = 0.0, ord = RM_WindLevels.Ordinary, gale = RM_WindLevels.Gale;
                TestRunner.AssertNear(0.0, RM_FireWeatherRule.RoarOf(0.0, gale), 1e-9, "no fire: no roar, whatever the wind");
                TestRunner.AssertTrue(RM_FireWeatherRule.RoarOf(sm.Strength, ord) < 0.25, "a small fire is mostly crackle");
                TestRunner.AssertTrue(RM_FireWeatherRule.RoarOf(b.Strength, ord) > RM_FireWeatherRule.RoarOf(sm.Strength, ord), "a broad front roars more");
                TestRunner.AssertTrue(RM_FireWeatherRule.RoarOf(b.Strength, gale) > RM_FireWeatherRule.RoarOf(b.Strength, calm), "the wind fans the roar");
                double last = -1.0;
                for (double s = 0.0; s <= 200.0; s += 5.0)
                {
                    double r = RM_FireWeatherRule.RoarOf(s, gale * 3);
                    TestRunner.AssertTrue(r >= last && r >= 0.0 && r <= 1.0, $"the roar rises continuously and stays in 0..1: {s} -> {r:G4}");
                    last = r;
                }
                TestRunner.AssertTrue(RM_FireWeatherRule.RoarOf(200.0, gale) > 0.8, "a great front is a sustained roar");
                TestRunner.AssertNear(1.0 - RM_FireWeatherRule.RoarOf(b.Strength, ord), RM_FireWeatherRule.CrackleOf(b.Strength, ord), 1e-9, "crackle and roar are one mix");
            });
            t.RunCase("game_rules/puffs_move_with_the_local_flow", () =>
            {
                // weather toward +x, but the local flow at the puffs points toward +z (a fire's inflow, a fan): puffs go +z
                var k = new RM_PlumeKernel();
                var wind = new WindSample(RM_WindLevels.Ordinary, 0.0);
                var emit = new List<SmokeEmission> { new SmokeEmission(new Cell2(20, 20), 0.3) };
                k.Step(60, wind, emit, null, (x, y) => new WindSample(RM_WindLevels.Ordinary, 90.0));
                k.Step(120, wind, new List<SmokeEmission>(), null, (x, y) => new WindSample(RM_WindLevels.Ordinary, 90.0));
                double mx = 0, my = 0; foreach (SmokePuff p in k.Puffs) { mx += p.X; my += p.Y; }
                mx /= k.Puffs.Count; my /= k.Puffs.Count;
                TestRunner.AssertTrue(my - 20 > 1.0 && Math.Abs(mx - 20) < 1.0, "puffs drift with the local flow (+z), not the weather (+x)");
            });
            t.RunCase("game_rules/hot_wall_conducts_bounded_and_cools", () =>
            {
                double stone = 0, metal = 0, stoneEarly = -1;
                for (int s = 1; s <= 40; s++)
                {
                    stone = RM_HotWallRule.Step(stone, 1.6, false, 1.0);
                    metal = RM_HotWallRule.Step(metal, 1.6, true, 1.0);
                    if (s == 2) stoneEarly = stone;
                }
                TestRunner.AssertTrue(stoneEarly > 0 && stoneEarly < stone / 4, "heat crosses over time, not at once");
                TestRunner.AssertTrue(stone > 40 && stone <= 100 && metal > stone && metal <= 100, "bounded; metal conducts faster");
                double mild = 0;
                for (int s = 1; s <= 40; s++) mild = RM_HotWallRule.Step(mild, 0.2, false, 1.0);
                TestRunner.AssertTrue(mild < stone / 3 && !RM_HotWallRule.Ignites(mild, 40), "mild heat warms less and lights nothing");
                double hot = stone;
                for (int s = 1; s <= 200; s++) stone = RM_HotWallRule.Step(stone, 0.0, false, 1.0);
                TestRunner.AssertTrue(stone < hot / 10, "the far face recedes once the fire is out");
                TestRunner.AssertTrue(RM_HotWallRule.Radiant(80, 1) > 0 && RM_HotWallRule.Radiant(80, 9) == 0, "radiant is local");
                TestRunner.AssertTrue(RM_HotWallRule.Ignites(80, 10) && !RM_HotWallRule.Ignites(80, 2), "sustained heat lights touching fuel");
            });
            t.RunCase("game_rules/breathing_escalates_warns_kills_and_recovers", () =>
            {
                var s = new BreathingState();
                int warnAt = -1, collapseAt = -1, deathAt = -1;
                for (int sec = 1; sec <= 600 && deathAt < 0; sec++)
                {
                    BreathingEvents ev = RM_BreathingRule.Step(ref s, 0.4, 0.0, 0.4, 0, 0, false, 1.0);
                    if (ev.Warn) { TestRunner.AssertTrue(warnAt < 0, "one warning per episode"); warnAt = sec; }
                    if (ev.Collapsed) collapseAt = sec;
                    if (ev.Died) { deathAt = sec; TestRunner.AssertTrue(!ev.DiedOfGas, "a smoke death"); }
                }
                TestRunner.AssertTrue(warnAt > 0 && collapseAt > warnAt + 60 && deathAt > collapseAt, "warn well before collapse, then death");
                // harmful native gas (vanilla ToxGas) keeps its own harm path (vanilla ToxGasExposure): Ignition warns, stages
                // and routes on it, but never charges a second collapse or death (contracts.md BreathingHarm: never double-charge)
                var g = new BreathingState();
                bool gasWarned = false, gasCollapse = false, gasDied = false;
                for (int sec = 1; sec <= 1800; sec++)
                {
                    BreathingEvents ev = RM_BreathingRule.Step(ref g, 0.0, 0.5, 0.0, 0, 0, false, 1.0);
                    gasWarned |= ev.Warn; gasCollapse |= ev.Collapsed; gasDied |= ev.Died;
                }
                TestRunner.AssertTrue(gasWarned && g.Stage >= 1, "harmful gas warns and shows its symptom stage");
                TestRunner.AssertTrue(!gasCollapse && !gasDied, "harmful gas alone: no second collapse or death from Ignition");
                TestRunner.AssertTrue(g.GasDose > 0.9 * g.Dose, "the exposure is recorded as gas (a vanilla gas death is counted as gas)");
                TestRunner.AssertNear(0.0, RM_BreathingRule.HarmDose(g), 1e-9, "the lung hediff carries no gas dose");
                var mix = new BreathingState();
                for (int sec = 1; sec <= 30; sec++) RM_BreathingRule.Step(ref mix, 0.4, 0.4, 0.4, 0, 0, false, 1.0);
                TestRunner.AssertNear(mix.Dose - mix.GasDose, RM_BreathingRule.HarmDose(mix), 1e-9, "the lung hediff carries the smoke dose only");
                var r = new BreathingState();
                for (int sec = 1; sec <= 70; sec++) RM_BreathingRule.Step(ref r, 0.4, 0, 0.4, 0, 0, false, 1.0);
                TestRunner.AssertTrue(r.Warned && r.EpisodeOpen && r.Stage >= 1, "warned in an open episode");
                double d0 = r.Dose; int st0 = r.Stage;
                bool recovered = false;
                for (int sec = 1; sec <= 120; sec++) recovered |= RM_BreathingRule.Step(ref r, 0, 0, 0, 0, 0, false, 1.0).Recovered;
                TestRunner.AssertTrue(r.Dose < d0 && r.Stage < st0 && recovered && !r.EpisodeOpen, "clean air eases and closes the episode");
                bool warnedAgain = false;
                for (int sec = 1; sec <= 70; sec++) warnedAgain |= RM_BreathingRule.Step(ref r, 0.4, 0, 0.4, 0, 0, false, 1.0).Warn;
                TestRunner.AssertTrue(warnedAgain, "a new episode warns again");
                BreathingState u = new BreathingState(), m = new BreathingState(), gg = new BreathingState(), l = new BreathingState();
                for (int sec = 1; sec <= 30; sec++)
                {
                    RM_BreathingRule.Step(ref u, 0.4, 0, 0.4, 0, 0, false, 1.0);
                    RM_BreathingRule.Step(ref m, 0.4, 0, 0.4, 0.8, 0.0, false, 1.0);
                    RM_BreathingRule.Step(ref gg, 0.4, 0, 0.4, 0.0, 0.9, false, 1.0);
                    RM_BreathingRule.Step(ref l, 0.4, 0, 0.4, 0, 0, true, 1.0);
                }
                TestRunner.AssertTrue(m.Dose < u.Dose && gg.Eye < u.Eye && gg.Dose >= m.Dose && l.Dose == 0, "mask, goggles, lungless");
                TestRunner.AssertTrue(RM_BreathingRule.SightFactor(u.Eye) < 1.0 && RM_BreathingRule.SightFactor(0) == 1.0, "irritated eyes lower sight");
            });
            // bar fan (sc_fan b6): native gas crept at 0.03 cells/s per unit strength while Ignition's puffs move 0.36, so
            // vanilla decay took every kind before the far cell or the outlet. Gas now moves at the puffs' one air speed.
            t.RunCase("game_rules/gas_moves_at_the_air_speed_of_smoke", () =>
            {
                int w = 40, h = 1;
                int[] Run(double strength, int seconds)
                {
                    var a = new int[w];
                    a[2] = 255;
                    for (int sec = 0; sec < seconds; sec++)
                    {
                        var cells = new List<int>(); for (int i = 0; i < w; i++) if (a[i] > 0) cells.Add(i);
                        var n = RM_GasDriftRule.Step(cells, i => a[i], i => new Vec2(strength, 0.0), i => true, w, h, 1.0);
                        foreach (var kv in n) a[kv.Key] = kv.Value;
                    }
                    return a;
                }
                int[] fan = Run(8.0, 4);
                double mass = 0, moment = 0;
                for (int i = 0; i < w; i++) { mass += fan[i]; moment += i * fan[i]; }
                double travel = moment / mass - 2.0, want = 4 * 0.36 * 8.0;
                TestRunner.AssertEqual(255, (int)mass, "mass kept");
                TestRunner.AssertTrue(travel > 0.75 * want && travel < 1.25 * want,
                    "the gas travels at the puffs' air speed: " + travel.ToString("F2") + " cells, want about " + want.ToString("F2"));
                int[] ambient = Run(3.0, 10);
                TestRunner.AssertTrue(ambient[10] > 0, "ordinary weather carries the gas 8 cells in 10 seconds");
                TestRunner.AssertTrue(RM_GasDriftRule.Travel(8.0, 1.0) > RM_GasDriftRule.Travel(3.0, 1.0), "a stronger flow travels farther");
            });
            // bar fan (sc_fan b6): a fan's push passed the shared wall into the next corridor (the reversed fan's corridor read
            // +4.8 eastward flow from its neighbours' fans). Air from a local source stops at a wall, as head-height smoke does.
            t.RunCase("game_rules/local_flow_stops_at_a_wall_crossed_near_its_corner", () =>
            {
                var k = new RM_WindKernel();
                var fan = new Cell2(4, 5);
                var target = new Cell2(9, 9);
                var wall = new Cell2(5, 5);
                k.RegisterLocalSource(new LocalWindSource("fan", LocalWindSourceKind.Fan, fan, 9.0, 5.0, 0.0, true));
                WindSample open = k.SampleAt(target, 0.0, 0.0, default, forced: true);
                WindSample blocked = k.SampleAt(target, 0.0, 0.0, default, forced: true, blocksAir: c => c == wall);
                TestRunner.AssertTrue(open.Vx > 1.0, "the fan reaches the target with a clear line");
                TestRunner.AssertTrue(blocked.IsCalm, "the line crosses the wall's corner and the fan stops there");
            });
            t.RunCase("game_rules/door_draws_only_reachable_head_height_smoke", () =>
            {
                var map = new FakeMap(20, FuelKind.Bare);
                var port = new Cell2(10, 10);
                var wall = new Cell2(9, 10);
                map.SetFuel(wall, FuelKind.Stone);
                var room = new RoomDescriptor { RoomId = 1, Area = 12 };
                room.OpenPorts.Add(new RoomPort(port, 1.0));
                var rooms = new RM_RoomExchangeKernel();
                var plumes = new RM_PlumeKernel();
                var hidden = new SmokePuff(8, 10, 100.0, 1.0);
                plumes.Puffs.Add(hidden);
                plumes.RebuildIndex();
                var emissions = Array.Empty<SmokeEmission>();
                var calm = new WindSample(0.0, 0.0);
                rooms.StepWithPlumes(map, 60, calm, new[] { room }, emissions, plumes);
                TestRunner.AssertNear(0.0, rooms.GetOrCreateStore(1).Head, 1e-9, "a port in clear air takes no smoke through the wall");

                var reachable = new SmokePuff(11, 10, 10.0, 1.0);
                plumes.Puffs.Add(reachable);
                plumes.RebuildIndex();
                double hiddenBefore = hidden.Mass;
                rooms.StepWithPlumes(map, 120, calm, new[] { room }, emissions, plumes);
                TestRunner.AssertTrue(rooms.GetOrCreateStore(1).Head > 0.1, "the door admits smoke on its side of the wall");
                TestRunner.AssertNear(hiddenBefore * 0.946, hidden.Mass, 1e-9, "the port withdraws only reachable smoke");
            });
            t.RunCase("game_rules/local_flow_stops_at_a_wall", () =>
            {
                var k = new RM_WindKernel();
                k.RegisterLocalSource(new LocalWindSource("fan", LocalWindSourceKind.Fan, new Cell2(4, 5), 9.0, 5.0, 0.0, true));
                bool Wall(Cell2 c) => c.Y == 7;
                WindSample same = k.SampleAt(new Cell2(9, 5), 0.0, 0.0, default(PrevailingWindSpec), null, true, Wall);
                WindSample next = k.SampleAt(new Cell2(9, 9), 0.0, 0.0, default(PrevailingWindSpec), null, true, Wall);
                WindSample open = k.SampleAt(new Cell2(9, 9), 0.0, 0.0, default(PrevailingWindSpec), null, true);
                TestRunner.AssertTrue(same.Vx > 1.0, "the fan pushes its own corridor");
                TestRunner.AssertTrue(open.Vx > 1.0, "with no wall the push reaches the cell");
                TestRunner.AssertNear(0.0, next.Vx, 1e-9, "a wall between keeps the push out of the next corridor");
            });
            t.RunCase("game_rules/gas_drifts_with_the_local_flow_and_keeps_its_mass", () =>
            {
                int w = 10, h = 3;
                var d = new int[w * h];
                d[1 * w + 2] = 200;
                bool Open(int i) => true;
                bool SealedAt6(int i) => i % w < 6;
                Func<int, Vec2> east = i => new Vec2(5.0, 0.0);
                int total = 200;
                var a = (int[])d.Clone();
                for (int step = 0; step < 30; step++)
                {
                    var cells = new List<int>(); for (int i = 0; i < a.Length; i++) if (a[i] > 0) cells.Add(i);
                    var n = RM_GasDriftRule.Step(cells, i => a[i], east, Open, w, h, 1.0);
                    foreach (var kv in n) a[kv.Key] = kv.Value;
                }
                int sum = 0, far = 0; for (int i = 0; i < a.Length; i++) { sum += a[i]; if (i % w >= 6) far += a[i]; }
                TestRunner.AssertEqual(total, sum, "mass kept");
                TestRunner.AssertTrue(far > 0 && a[1 * w + 2] < 100, "the gas moved downwind");
                var b = (int[])d.Clone();
                for (int step = 0; step < 30; step++)
                {
                    var cells = new List<int>(); for (int i = 0; i < b.Length; i++) if (b[i] > 0) cells.Add(i);
                    var n = RM_GasDriftRule.Step(cells, i => b[i], east, SealedAt6, w, h, 1.0);
                    foreach (var kv in n) b[kv.Key] = kv.Value;
                }
                int sumB = 0, past = 0; for (int i = 0; i < b.Length; i++) { sumB += b[i]; if (i % w >= 6) past += b[i]; }
                TestRunner.AssertEqual(total, sumB, "a sealed outlet keeps the mass");
                TestRunner.AssertEqual(0, past, "nothing passes the seal");
                var c = (int[])d.Clone();
                var n0 = RM_GasDriftRule.Step(new List<int> { 1 * w + 2 }, i => c[i], i => new Vec2(0, 0), Open, w, h, 1.0);
                TestRunner.AssertEqual(0, n0.Count, "no flow, no drift");
            });
            // weather wind does not blow through a wall: a cell behind an upwind wall sits in its lee, and the weather
            // comes back over the fetch past it (sc_fan b9: a dead-end corridor closed upwind flushed at full weather)
            t.RunCase("game_rules/weather_wind_has_a_lee_behind_walls", () =>
            {
                int w = 30, h = 9;
                // a 3-wide corridor along x, walled on both long sides and closed at its west end (x 1)
                bool Blocks(int x, int z) => (z == 2 || z == 6) && x >= 1 && x <= 20 || x == 1 && z >= 2 && z <= 6;
                double east = 0.0;
                double behind = RM_WindLee.Share(2, 4, east, Blocks, w, h);
                double mid = RM_WindLee.Share(5, 4, east, Blocks, w, h);
                double far = RM_WindLee.Share(1 + RM_WindLee.LeeCells + 2, 4, east, Blocks, w, h);
                double open = RM_WindLee.Share(25, 8, east, Blocks, w, h);
                TestRunner.AssertTrue(behind < 0.2, $"the cell behind the upwind wall is sheltered ({behind:F2})");
                TestRunner.AssertTrue(behind < mid && mid < 1.0, $"the weather comes back with distance ({mid:F2})");
                TestRunner.AssertNear(1.0, far, 1e-9, "past the lee the weather is whole");
                TestRunner.AssertNear(1.0, open, 1e-9, "open ground takes the whole weather");
                // the long side walls run with the wind: they shelter nothing for a wind along them
                TestRunner.AssertNear(1.0, RM_WindLee.Share(25, 4, east, Blocks, w, h), 1e-9, "past the corridor's end, in line with it");
                double north = 90.0;   // wind toward +z: the south wall (z 2) is upwind of the corridor's cells
                TestRunner.AssertTrue(RM_WindLee.Share(10, 3, north, Blocks, w, h) < 0.2, "a crosswind is stopped by the side wall");
                // oblique and diagonal upwind rays never skip a blocking cell they enter (fresh read of 4faa05c0)
                double oblique = RM_WindLee.Share(9, 9, 35.0, (cx, cz) => cx == 8 && cz == 9, 20, 20);
                TestRunner.AssertNear(0.0, oblique, 1e-9, $"an oblique wind entering an adjacent wall sits in full lee ({oblique:F2})");
                double sealedCorner = RM_WindLee.Share(9, 9, 45.0, (cx, cz) => (cx == 8 && cz == 9) || (cx == 9 && cz == 8), 20, 20);
                TestRunner.AssertNear(0.0, sealedCorner, 1e-9, $"a 45-degree wind stops at a sealed diagonal corner ({sealedCorner:F2})");
                double grazedCorner = RM_WindLee.Share(9, 9, 45.0, (cx, cz) => cx == 8 && cz == 9, 20, 20);
                TestRunner.AssertNear(1.0, grazedCorner, 1e-9, $"a 45-degree wind grazing one open corner passes ({grazedCorner:F2})");
                double obliqueMid = RM_WindLee.Share(9, 9, Math.Atan2(4.0, 5.0) * 180.0 / Math.PI, (cx, cz) => cx == 6 && cz == 6, 20, 20);
                TestRunner.AssertNear(2.0 / RM_WindLee.LeeCells, obliqueMid, 1e-9, $"an oblique wind catches a mid-fetch wall cell ({obliqueMid:F2})");
                var k = new RM_WindKernel();
                WindSample whole = k.SampleAt(new Cell2(5, 4), 6.0, 0.0, default(PrevailingWindSpec), null, true);
                WindSample lee = k.SampleAt(new Cell2(5, 4), 6.0, 0.0, default(PrevailingWindSpec), null, true, null, 0.0);
                TestRunner.AssertTrue(whole.Strength > 1.0 && lee.IsCalm, "a cell in full lee samples calm weather");
            });
            // a fan blowing on the diagonal moves native gas on both axes, as it moves Ignition smoke (fresh read of a0e68455)
            t.RunCase("game_rules/gas_drifts_on_both_axes_of_a_diagonal_flow", () =>
            {
                int w = 12, h = 12;
                var a = new int[w * h];
                a[2 * w + 2] = 200;
                Func<int, Vec2> diag = i => new Vec2(3.0, 3.0);
                for (int step = 0; step < 10; step++)
                {
                    var cells = new List<int>(); for (int i = 0; i < a.Length; i++) if (a[i] > 0) cells.Add(i);
                    var n = RM_GasDriftRule.Step(cells, i => a[i], diag, i => true, w, h, 1.0);
                    foreach (var kv in n) a[kv.Key] = kv.Value;
                }
                double sx = 0, sz = 0; int sum = 0;
                for (int i = 0; i < a.Length; i++) { sum += a[i]; sx += a[i] * (i % w); sz += a[i] * (i / w); }
                double mx = sx / sum - 2, mz = sz / sum - 2;
                TestRunner.AssertEqual(200, sum, "mass kept");
                TestRunner.AssertTrue(mx > 0.5 && mz > 0.5, $"the gas moved on both axes (x {mx:F2}, z {mz:F2})");
                TestRunner.AssertTrue(Math.Abs(mx - mz) < 0.35 * Math.Max(mx, mz), $"an even diagonal moves it evenly (x {mx:F2}, z {mz:F2})");
            });
            // an uncommanded pawn's own AI leaves harmful air, but never over a player's order: one running, or one
            // queued behind a finished job (sc_shelter b5: every door keeper's queued Wait lost to the avoid at +1080)
            t.RunCase("game_rules/avoid_never_overrides_a_player_order", () =>
            {
                TestRunner.AssertTrue(RM_BreathingRule.ShouldAvoid(0.3, 1, false, false, true, false, false, false), "free pawn in harm leaves");
                TestRunner.AssertTrue(!RM_BreathingRule.ShouldAvoid(0.3, 1, false, false, true, true, false, false), "a running player order holds");
                TestRunner.AssertTrue(!RM_BreathingRule.ShouldAvoid(0.3, 1, false, false, true, false, true, false), "a queued player order holds");
                TestRunner.AssertTrue(!RM_BreathingRule.ShouldAvoid(0.3, 1, false, false, true, false, false, true), "already leaving: no new move");
                TestRunner.AssertTrue(!RM_BreathingRule.ShouldAvoid(0.01, 1, false, false, true, false, false, false), "clean enough air: stay");
                TestRunner.AssertTrue(!RM_BreathingRule.ShouldAvoid(0.3, 0, false, false, true, false, false, false), "no symptom yet: stay");
                TestRunner.AssertTrue(!RM_BreathingRule.ShouldAvoid(0.3, 2, true, false, true, false, false, false), "drafted: the player holds it");
                TestRunner.AssertTrue(!RM_BreathingRule.ShouldAvoid(0.3, 2, false, true, true, false, false, false), "downed: cannot");
                TestRunner.AssertTrue(!RM_BreathingRule.ShouldAvoid(0.3, 2, false, false, false, false, false, false), "an animal keeps its own AI");
            });
            // bar plumes: a source inside a roofed pocket (a negative space id, Air.BuildPockets) fills that pocket, never the
            // outdoors (fresh validation of 6c55f6e3: SplitSources tested `matchedRoom >= 0` with -1 meaning no match)
            t.RunCase("game_rules/a_pocket_with_a_negative_id_takes_its_own_source", () =>
            {
                var k = new RM_RoomExchangeKernel();
                var pocket = new RoomDescriptor { RoomId = -42, Area = 9, ContainsCell = c => c.X >= 0 && c.X < 3 && c.Y >= 0 && c.Y < 3 };
                k.SplitSources(new[] { pocket }, new[] { new SmokeEmission(new Cell2(1, 1), 0.5) },
                    out Dictionary<int, double> inputs, out List<SmokeEmission> outside);
                TestRunner.AssertTrue(inputs.TryGetValue(-42, out double got) && got > 0.49, "the pocket takes its source");
                TestRunner.AssertEqual(0, outside.Count, "nothing goes outdoors");
            });
            // bar shelter: a filled closed room keeps its smoke across save and load. Vanilla's Room.ID is not stable across
            // a load, so the store is keyed by the room's own cells (blind round 2, LOOK-Ignition-code_fix-1-fd8f31: stores
            // keyed by Room.ID landed in another room or were lost)
            t.RunCase("game_rules/a_room_store_reloads_onto_the_same_cells_after_room_ids_change", () =>
            {
                const int width = 50;
                var room = new List<Cell2>();
                for (int x = 10; x <= 12; x++) for (int z = 5; z <= 7; z++) room.Add(new Cell2(x, z));
                var other = new List<Cell2>();
                for (int x = 30; x <= 32; x++) for (int z = 20; z <= 22; z++) other.Add(new Cell2(x, z));
                var k = new RM_RoomExchangeKernel();
                int before = RM_RoomExchangeKernel.ClosedRoomKey(7, room, width);           // vanilla id 7 before the save
                k.GetOrCreateStore(before).Head = 0.4;
                var k2 = new RM_RoomExchangeKernel();
                k2.LoadState(k.SaveState());
                int after = RM_RoomExchangeKernel.ClosedRoomKey(12, room, width);           // the same room is id 12 after load
                TestRunner.AssertTrue(k2.TryGetStore(after, out RoomSmokeStore got) && Math.Abs(got.Head - 0.4) < 1e-9,
                    "the filled room finds its own smoke after the load");
                int stranger = RM_RoomExchangeKernel.ClosedRoomKey(7, other, width);        // another room now holds id 7
                TestRunner.AssertTrue(!k2.TryGetStore(stranger, out _), "another room that took the old id gets no smoke");
                TestRunner.AssertTrue(after > 0, "a closed room's key is positive (0 is outdoors, a pocket's is negative)");
                k2.GetOrCreateStore(stranger).Head = 0.2;
                k2.RetainStores(new HashSet<int> { after });
                TestRunner.AssertTrue(!k2.TryGetStore(stranger, out _), "a store whose space is gone is dropped at rebuild");
                TestRunner.AssertTrue(k2.TryGetStore(after, out _), "a store whose space stands is kept");
            });
            // bar breathing: "clean air helps" -- air the pawn's own AI would not leave (harm under AvoidHarm) lets the lungs
            // clear; a refuge in a thin haze (live pass 1, 2026-12-03: refuge0 0.032) must not keep the dose rising
            t.RunCase("game_rules/breathable_haze_lets_the_lungs_clear", () =>
            {
                var s = new BreathingState { Dose = 0.25, Stage = 2, EpisodeOpen = true, Warned = true };
                for (int k = 0; k < 10; k++) RM_BreathingRule.Step(ref s, 0.03, 0.0, 0.03, 0.0, 0.0, false, 1.0);
                TestRunner.AssertTrue(s.Dose < 0.25, $"a haze under the avoid level clears the dose ({s.Dose:F4})");
                var h = new BreathingState { Dose = 0.25, Stage = 2, EpisodeOpen = true, Warned = true };
                for (int k = 0; k < 10; k++) RM_BreathingRule.Step(ref h, RM_BreathingRule.AvoidHarm * 2, 0.0, 0.1, 0.0, 0.0, false, 1.0);
                TestRunner.AssertTrue(h.Dose > 0.25, $"harmful air still adds dose ({h.Dose:F4})");
            });
            // bar breathing: "an uncommanded worker leaves the plume" and stays out -- an idle wander never picks a cell of
            // harmful air, as vanilla's wander never picks RotStink (live pass 1: r and w wandered back into the field)
            t.RunCase("game_rules/idle_wander_refuses_harmful_air", () =>
            {
                TestRunner.AssertTrue(RM_BreathingRule.WanderRefuses(0.3, false, true, 0), "a free pawn does not wander into harm");
                TestRunner.AssertTrue(!RM_BreathingRule.WanderRefuses(0.03, false, true, 0), "a breathable haze is wanderable");
                TestRunner.AssertTrue(!RM_BreathingRule.WanderRefuses(0.3, true, true, 0), "drafted: the player holds it");
                TestRunner.AssertTrue(!RM_BreathingRule.WanderRefuses(0.3, false, false, 0), "an animal keeps its own AI");
                TestRunner.AssertTrue(!RM_BreathingRule.WanderRefuses(0.3, false, true, 20), "late tries take any cell, as vanilla's");
            });
            // bar hot_wall: "no wall-caused stress after cooling" -- a trace of radiant heat left on a cooled wall must not
            // hold the stress up (sc_hot_wall b6: stress 1.0 at +30000 with the far face cooled)
            t.RunCase("game_rules/heat_stress_builds_under_heat_and_sheds_after", () =>
            {
                double st = 0;
                for (int sec = 0; sec < 60; sec++) st = RM_HotWallRule.StressStep(st, 1.0, 1.0);
                TestRunner.AssertTrue(st > 0.3, "full radiant heat builds stress");
                for (int sec = 0; sec < 120; sec++) st = RM_HotWallRule.StressStep(st, 0.004, 1.0);
                TestRunner.AssertTrue(st == 0.0, "a trace of heat lets the stress shed to nothing");
                double low = 0;
                for (int sec = 0; sec < 600; sec++) low = RM_HotWallRule.StressStep(low, 0.05, 1.0);
                TestRunner.AssertTrue(low < 0.05, "weak heat holds only a little stress");
            });
            t.RunCase("game_rules/vanilla_strength_mapping", () =>
            {
                TestRunner.AssertNear(0, RM_WindLevels.FromVanillaWindSpeed(0), 0, "vanilla zero is calm");
                TestRunner.AssertTrue(RM_WindLevels.FromVanillaWindSpeed(2.0) > RM_WindLevels.FromVanillaWindSpeed(0.5), "monotonic");
            });
        }
    }
}
