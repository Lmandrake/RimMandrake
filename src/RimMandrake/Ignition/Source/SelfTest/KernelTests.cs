// Pure-C# kernel test suites for RimMandrake: Ignition (T_KERNEL_AND_CENSUS).
// Verifies every production kernel in Source/Kernel/*.cs against its JSON case table generated
// from the kept Python simulator, plus save/load round-trips, contract invariants, and all-toggles-OFF safety.
using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Text.Json;

namespace RimMandrake.Ignition.SelfTest
{
    internal sealed class TestRunner
    {
        public int Passed;
        public int Failed;
        private readonly List<string> _failures = new List<string>();

        public void RunCase(string name, Action body)
        {
            try
            {
                body();
                Passed++;
            }
            catch (Exception ex)
            {
                Failed++;
                _failures.Add($"FAIL [{name}]: {ex.Message}");
                Console.WriteLine($"FAIL [{name}]: {ex.Message}");
            }
        }

        public static void AssertTrue(bool cond, string message)
        {
            if (!cond) throw new InvalidOperationException(message);
        }

        public static void AssertEqual<T>(T expected, T actual, string label)
        {
            if (!EqualityComparer<T>.Default.Equals(expected, actual))
                throw new InvalidOperationException($"{label}: expected {expected}, got {actual}");
        }

        public static void AssertNear(double expected, double actual, double tol, string label)
        {
            if (double.IsNaN(actual) || Math.Abs(expected - actual) > tol)
                throw new InvalidOperationException($"{label}: expected {expected:G17}, got {actual:G17} (diff={Math.Abs(expected - actual):G6} > tol={tol:G6})");
        }

        public IReadOnlyList<string> Failures => _failures;
    }

    internal static class KernelTests
    {
        private static JsonDocument LoadTable(string caseDir, string filename)
        {
            string path = Path.Combine(caseDir, filename);
            if (!File.Exists(path))
                throw new FileNotFoundException($"Missing case table: {path}");
            return JsonDocument.Parse(File.ReadAllText(path));
        }

        private static FuelKind ParseFuel(string name)
        {
            switch (name.ToUpperInvariant())
            {
                case "BARE": return FuelKind.Bare;
                case "DRY": return FuelKind.Dry;
                case "GREEN": return FuelKind.Green;
                case "BRUSH": return FuelKind.Brush;
                case "WOOD": return FuelKind.Wood;
                case "STONE": return FuelKind.Stone;
                case "WATER": return FuelKind.Water;
                case "WET": return FuelKind.Wet;
                case "BURNED": return FuelKind.Burned;
                case "DOOR": return FuelKind.Door;
                default: throw new ArgumentException("Unknown fuel: " + name);
            }
        }

        // =====================================================================
        // 1. WIND COMPOSITION KERNEL
        // =====================================================================
        public static void RunWindSuite(TestRunner t, string caseDir)
        {
            using JsonDocument doc = LoadTable(caseDir, "wind_cases.json");
            JsonElement root = doc.RootElement;

            foreach (JsonElement s in root.GetProperty("samples").EnumerateArray())
            {
                string name = s.GetProperty("name").GetString();
                t.RunCase("wind/" + name, () =>
                {
                    var kernel = new RM_WindKernel(
                        biasSeed: s.GetProperty("bias_seed").GetUInt64(),
                        gustSeed: s.GetProperty("gust_seed").GetUInt64(),
                        phaseBias: s.GetProperty("phase_bias").GetDouble(),
                        phaseGust: s.GetProperty("phase_gust").GetDouble(),
                        phaseLull: s.GetProperty("phase_lull").GetDouble());

                    int idx = 0;
                    foreach (JsonElement src in s.GetProperty("local_sources").EnumerateArray())
                    {
                        var kind = src.GetProperty("kind").GetString() == "fan"
                            ? LocalWindSourceKind.Fan
                            : LocalWindSourceKind.FireInflow;
                        kernel.RegisterLocalSource(new LocalWindSource(
                            "src_" + (idx++),
                            kind,
                            new Cell2(src.GetProperty("x").GetInt32(), src.GetProperty("y").GetInt32()),
                            src.GetProperty("radius").GetDouble(),
                            src.GetProperty("strength").GetDouble(),
                            src.GetProperty("bearing_deg").GetDouble(),
                            src.GetProperty("active").GetBoolean()));
                    }

                    var prevailing = new PrevailingWindSpec(
                        s.GetProperty("prevailing_enabled").GetBoolean(),
                        s.GetProperty("prevailing_bearing_deg").GetDouble(),
                        s.GetProperty("prevailing_bias").GetDouble());

                    var query = new Cell2(s.GetProperty("query_x").GetInt32(), s.GetProperty("query_y").GetInt32());
                    WindSample actual = kernel.SampleAt(
                        query,
                        s.GetProperty("weather_strength").GetDouble(),
                        s.GetProperty("weather_bearing_deg").GetDouble(),
                        prevailing);

                    JsonElement exp = s.GetProperty("expected");
                    TestRunner.AssertEqual(exp.GetProperty("is_calm").GetBoolean(), actual.IsCalm, "is_calm");
                    TestRunner.AssertNear(exp.GetProperty("strength").GetDouble(), actual.Strength, 1e-9, "strength");
                    TestRunner.AssertNear(exp.GetProperty("bearing_deg").GetDouble(), actual.BearingDegrees, 1e-9, "bearing_deg");
                    TestRunner.AssertNear(exp.GetProperty("vx").GetDouble(), actual.Vx, 1e-9, "vx");
                    TestRunner.AssertNear(exp.GetProperty("vy").GetDouble(), actual.Vy, 1e-9, "vy");
                });
            }

            // wind off is the vanilla-compatible fallback whatever the strength scale says (fresh read of a0e68455:
            // scale 0 then wind off at vanilla speed 1 read calm instead of strength 4)
            t.RunCase("wind/off_fallback_ignores_the_strength_scale", () =>
            {
                var k = new RM_WindKernel();
                double vanilla = RM_WindLevels.FromVanillaWindSpeed(1.0);
                var off = new RM_IgnitionSettingsData { WindEnabled = false, WindStrengthScale = 0f };
                var on = new RM_IgnitionSettingsData { WindEnabled = true, WindStrengthScale = 0f };
                TestRunner.AssertTrue(!k.WeatherCalm(vanilla, off), "wind off at vanilla speed 1 is not calm");
                WindSample w = k.SampleAt(new Cell2(5, 5), vanilla, 90.0, default(PrevailingWindSpec), off);
                TestRunner.AssertTrue(!w.IsCalm, "the fallback sample is not calm");
                TestRunner.AssertNear(vanilla, w.Strength, 1e-9, "the fallback carries the converted vanilla strength");
                TestRunner.AssertTrue(k.WeatherCalm(vanilla, on), "wind on at scale 0 is calm");
            });
            t.RunCase("wind/phase_trace_and_save_reload", () =>
            {
                JsonElement tr = root.GetProperty("phase_trace");
                var k1 = new RM_WindKernel(
                    biasSeed: tr.GetProperty("bias_seed").GetUInt64(),
                    gustSeed: tr.GetProperty("gust_seed").GetUInt64(),
                    phaseBias: tr.GetProperty("initial_phase_bias").GetDouble(),
                    phaseGust: tr.GetProperty("initial_phase_gust").GetDouble(),
                    phaseLull: tr.GetProperty("initial_phase_lull").GetDouble(),
                    rateBiasPerTick: tr.GetProperty("rate_bias_per_tick").GetDouble(),
                    rateGustPerTick: tr.GetProperty("rate_gust_per_tick").GetDouble(),
                    rateLullPerTick: tr.GetProperty("rate_lull_per_tick").GetDouble());

                var prevailing = new PrevailingWindSpec(
                    tr.GetProperty("prevailing_enabled").GetBoolean(),
                    tr.GetProperty("prevailing_bearing_deg").GetDouble(),
                    tr.GetProperty("prevailing_bias").GetDouble());
                double ws = tr.GetProperty("weather_strength").GetDouble();
                double wb = tr.GetProperty("weather_bearing_deg").GetDouble();

                var steps = tr.GetProperty("steps").EnumerateArray().ToList();
                RM_WindKernel kReloaded = null;
                for (int i = 0; i < steps.Count; i++)
                {
                    k1.AdvancePhase(10);
                    if (kReloaded != null) kReloaded.AdvancePhase(10);

                    if (i == 5)
                    {
                        WindSnapshot snap = k1.SaveState();
                        kReloaded = new RM_WindKernel();
                        kReloaded.LoadState(snap);
                    }

                    WindSample sample = k1.SampleAt(new Cell2(10, 10), ws, wb, prevailing);
                    JsonElement exp = steps[i].GetProperty("expected");
                    TestRunner.AssertNear(exp.GetProperty("vx").GetDouble(), sample.Vx, 1e-9, $"step[{i}].vx");
                    TestRunner.AssertNear(exp.GetProperty("vy").GetDouble(), sample.Vy, 1e-9, $"step[{i}].vy");
                    TestRunner.AssertNear(exp.GetProperty("strength").GetDouble(), sample.Strength, 1e-9, $"step[{i}].strength");

                    if (kReloaded != null)
                    {
                        WindSample rs = kReloaded.SampleAt(new Cell2(10, 10), ws, wb, prevailing);
                        TestRunner.AssertNear(sample.Vx, rs.Vx, 1e-12, $"reload step[{i}].vx");
                        TestRunner.AssertNear(sample.Vy, rs.Vy, 1e-12, $"reload step[{i}].vy");
                    }
                }
            });
        }

        // =====================================================================
        // 2. MOVING FUEL EDGE KERNEL
        // =====================================================================
        public static void RunFireEdgeSuite(TestRunner t, string caseDir)
        {
            using JsonDocument doc = LoadTable(caseDir, "fire_edge_cases.json");
            JsonElement root = doc.RootElement;

            t.RunCase("fire_edge/travel_case_table", () =>
            {
                int checkedCount = 0;
                foreach (JsonElement c in root.GetProperty("travel_cases").EnumerateArray())
                {
                    var w = new WindSample(c.GetProperty("wind_strength").GetDouble(), c.GetProperty("wind_bearing_deg").GetDouble());
                    double actual = RM_FireEdgeKernel.TravelTicks(
                        w,
                        c.GetProperty("dryness").GetDouble(),
                        c.GetProperty("flammability").GetDouble(),
                        c.GetProperty("dx").GetInt32(),
                        c.GetProperty("dy").GetInt32(),
                        c.GetProperty("pace").GetDouble());

                    if (c.GetProperty("is_infinite").GetBoolean())
                        TestRunner.AssertTrue(double.IsPositiveInfinity(actual), $"case {checkedCount}: expected Inf, got {actual}");
                    else
                        TestRunner.AssertNear(c.GetProperty("expected_ticks").GetDouble(), actual, 1e-9, $"travel[{checkedCount}]");
                    checkedCount++;
                }
                TestRunner.AssertTrue(checkedCount >= 100, $"Expected >= 100 travel rows, saw {checkedCount}");
            });

            t.RunCase("fire_edge/lifetime_case_table", () =>
            {
                foreach (JsonElement c in root.GetProperty("lifetime_cases").EnumerateArray())
                {
                    FuelKind fk = ParseFuel(c.GetProperty("fuel").GetString());
                    TestRunner.AssertTrue(FuelCatalog.TryGetProfile(fk, out FuelProfile prof), "fuel profile " + fk);
                    int actual = RM_FireEdgeKernel.LifetimeTicks(prof, c.GetProperty("dryness").GetDouble());
                    TestRunner.AssertEqual(c.GetProperty("expected_ticks").GetInt32(), actual, $"lifetime {fk}");
                }
            });

            t.RunCase("fire_edge/oblique_wind_and_turn_scenario", () =>
            {
                JsonElement sc = root.GetProperty("oblique_turn_scenario");
                int turnTick = sc.GetProperty("turn_tick").GetInt32();
                int endTick = sc.GetProperty("end_tick").GetInt32();
                var wb = new WindSample(
                    sc.GetProperty("wind_before").GetProperty("strength").GetDouble(),
                    sc.GetProperty("wind_before").GetProperty("bearing_deg").GetDouble());
                var wa = new WindSample(
                    sc.GetProperty("wind_after").GetProperty("strength").GetDouble(),
                    sc.GetProperty("wind_after").GetProperty("bearing_deg").GetDouble());

                var map = new FakeMap();
                var edge = new RM_FireEdgeKernel();
                var sim = new FakeSimulation(map, fireEdge: edge, windAtTick: tk => tk < turnTick ? wb : wa);
                var startArr = sc.GetProperty("start_cell");
                sim.Light(new Cell2(startArr[0].GetInt32(), startArr[1].GetInt32()), sc.GetProperty("start_size").GetDouble());

                sim.AdvanceTo(turnTick);
                JsonElement eb = sc.GetProperty("expected_before");
                TestRunner.AssertEqual(eb.GetProperty("count").GetInt32(), edge.Ignited.Count, "before.count");
                TestRunner.AssertEqual(eb.GetProperty("min_x").GetInt32(), edge.Ignited.Min(c => c.X), "before.min_x");
                TestRunner.AssertEqual(eb.GetProperty("max_x").GetInt32(), edge.Ignited.Max(c => c.X), "before.max_x");
                TestRunner.AssertEqual(eb.GetProperty("min_y").GetInt32(), edge.Ignited.Min(c => c.Y), "before.min_y");
                TestRunner.AssertEqual(eb.GetProperty("max_y").GetInt32(), edge.Ignited.Max(c => c.Y), "before.max_y");
                TestRunner.AssertEqual(eb.GetProperty("active_fire_count").GetInt32(), edge.Fires.Count, "before.active_fire_count");

                sim.AdvanceTo(endTick);
                JsonElement ea = sc.GetProperty("expected_after");
                TestRunner.AssertEqual(ea.GetProperty("count").GetInt32(), edge.Ignited.Count, "after.count");
                TestRunner.AssertEqual(ea.GetProperty("min_x").GetInt32(), edge.Ignited.Min(c => c.X), "after.min_x");
                TestRunner.AssertEqual(ea.GetProperty("max_x").GetInt32(), edge.Ignited.Max(c => c.X), "after.max_x");
                TestRunner.AssertEqual(ea.GetProperty("min_y").GetInt32(), edge.Ignited.Min(c => c.Y), "after.min_y");
                TestRunner.AssertEqual(ea.GetProperty("max_y").GetInt32(), edge.Ignited.Max(c => c.Y), "after.max_y");
                TestRunner.AssertEqual(ea.GetProperty("active_fire_count").GetInt32(), edge.Fires.Count, "after.active_fire_count");
            });

            t.RunCase("fire_edge/bare_break_stops_direct_spread", () =>
            {
                JsonElement sc = root.GetProperty("bare_break_scenario");
                var map = new FakeMap();
                map.Fill(sc.GetProperty("break_x0").GetInt32(), 0, sc.GetProperty("break_x1").GetInt32(), 250, FuelKind.Bare);
                var w = new WindSample(sc.GetProperty("wind").GetProperty("strength").GetDouble(), sc.GetProperty("wind").GetProperty("bearing_deg").GetDouble());
                var edge = new RM_FireEdgeKernel();
                var sim = new FakeSimulation(map, fireEdge: edge, windAtTick: _ => w);
                var st = sc.GetProperty("start_cell");
                sim.Light(new Cell2(st[0].GetInt32(), st[1].GetInt32()), sc.GetProperty("start_size").GetDouble());
                sim.AdvanceTo(sc.GetProperty("end_tick").GetInt32());

                JsonElement exp = sc.GetProperty("expected");
                TestRunner.AssertEqual(exp.GetProperty("max_x").GetInt32(), edge.Ignited.Max(c => c.X), "break.max_x");
                TestRunner.AssertEqual(exp.GetProperty("count").GetInt32(), edge.Ignited.Count, "break.count");
                TestRunner.AssertEqual(exp.GetProperty("active_fire_count").GetInt32(), edge.Fires.Count, "break.active_fire_count");
            });

            t.RunCase("fire_edge/wet_line_drain_reexposes_fuel", () =>
            {
                JsonElement sc = root.GetProperty("wet_drain_scenario");
                var map = new FakeMap();
                var w = new WindSample(sc.GetProperty("wind").GetProperty("strength").GetDouble(), sc.GetProperty("wind").GetProperty("bearing_deg").GetDouble());
                var edge = new RM_FireEdgeKernel();
                var sim = new FakeSimulation(map, fireEdge: edge, windAtTick: _ => w);
                var wr = sc.GetProperty("wet_rect");
                var wet = new FakeWetLine(map, edge, wr[0].GetInt32(), wr[1].GetInt32(), wr[2].GetInt32(), wr[3].GetInt32());
                var st = sc.GetProperty("start_cell");
                sim.Light(new Cell2(st[0].GetInt32(), st[1].GetInt32()), sc.GetProperty("start_size").GetDouble());

                sim.AdvanceTo(sc.GetProperty("drain_tick").GetInt32());
                TestRunner.AssertEqual(sc.GetProperty("expected_before_drain_max_x").GetInt32(), edge.Ignited.Max(c => c.X), "before_drain_max_x");

                wet.Drain(map, edge, sim.Tick, w);
                sim.AdvanceTo(sc.GetProperty("end_tick").GetInt32());
                TestRunner.AssertEqual(sc.GetProperty("expected_after_drain_max_x").GetInt32(), edge.Ignited.Max(c => c.X), "after_drain_max_x");
                TestRunner.AssertEqual(sc.GetProperty("expected_ignited_count").GetInt32(), edge.Ignited.Count, "wet_drain.ignited_count");
            });

            t.RunCase("fire_edge/safe_upwind_edge_query_and_submerged_foam_veto", () =>
            {
                var map = new FakeMap(40, FuelKind.Dry, 1.0);
                var edge = new RM_FireEdgeKernel();
                var candidates = new List<Cell2>
                {
                    new Cell2(0, 20),  // west edge (upwind for east wind 0 deg)
                    new Cell2(39, 20), // east edge (downwind for east wind 0 deg)
                };

                // East wind (0 deg): west edge (0,20) must be chosen
                TestRunner.AssertTrue(edge.TrySelectSafeEdgeIgnition(map, new WindSample(8.0, 0.0), candidates, out Cell2 picked), "upwind edge should be selected");
                TestRunner.AssertEqual(new Cell2(0, 20), picked, "upwind cell");

                // Block west edge with submerged / foam veto -> must wait (return false) in east wind
                map.Submerged.Add(new Cell2(0, 20));
                TestRunner.AssertTrue(!edge.TrySelectSafeEdgeIgnition(map, new WindSample(8.0, 0.0), candidates, out _), "blocked upwind edge must leave incident waiting");

                // In calm, alternate eligible edge (39,20) serves
                TestRunner.AssertTrue(edge.TrySelectSafeEdgeIgnition(map, new WindSample(0.0, 0.0), candidates, out Cell2 calmPick), "calm fallback should pick eligible edge");
                TestRunner.AssertEqual(new Cell2(39, 20), calmPick, "calm fallback cell");

                // Firefoam blocks lighting directly
                map.Firefoam.Add(new Cell2(20, 20));
                TestRunner.AssertTrue(!edge.Light(map, new Cell2(20, 20), 0, new WindSample(4.0, 0.0)), "firefoam cell must not ignite");
            });

            t.RunCase("fire_edge/save_reload_mid_turn_and_cause_lineage", () =>
            {
                var w1 = new WindSample(10.0, 27.0);
                var w2 = new WindSample(10.0, 117.0);

                // Baseline uninterrupted run
                var mapA = new FakeMap();
                var edgeA = new RM_FireEdgeKernel();
                var simA = new FakeSimulation(mapA, fireEdge: edgeA, windAtTick: tk => tk < 600 ? w1 : w2);
                simA.Light(new Cell2(85, 85), 1.35, cause: "lightning", actorId: "weather_storm");
                simA.AdvanceTo(1200);

                // Interrupted run with save/load at tick 450
                var mapB = new FakeMap();
                var edgeB = new RM_FireEdgeKernel();
                var simB = new FakeSimulation(mapB, fireEdge: edgeB, windAtTick: tk => tk < 600 ? w1 : w2);
                simB.Light(new Cell2(85, 85), 1.35, cause: "lightning", actorId: "weather_storm");
                simB.AdvanceTo(450);

                FireEdgeSnapshot snap = edgeB.SaveState();
                var edgeB2 = new RM_FireEdgeKernel(snap.Pace);
                edgeB2.LoadState(snap);
                simB.FireEdge = edgeB2;
                simB.AdvanceTo(1200);

                TestRunner.AssertEqual(edgeA.Ignited.Count, edgeB2.Ignited.Count, "reload ignited count");
                TestRunner.AssertEqual(edgeA.Fires.Count, edgeB2.Fires.Count, "reload active fire count");
                foreach (Cell2 c in edgeA.Ignited)
                {
                    TestRunner.AssertTrue(edgeB2.Ignited.Contains(c), $"reload missing ignited cell {c}");
                    TestRunner.AssertEqual("lightning", edgeB2.BurnHistory[c].Cause, "cause lineage");
                    TestRunner.AssertEqual("weather_storm", edgeB2.BurnHistory[c].ActorId, "actor lineage");
                }
            });
        }

        /// <summary>One ember touch-down of the composed heat lane: its source patch, tick, reach and downwind run.</summary>
        internal struct LaneLanding { public int Patch; public Cell2 Source; public int Tick; public double Reach; public double Dx; }

        /// <summary>The game's composition of a burning lane offline (Game/Fire.cs TickFire: the front step, then the ember
        /// step with the local wind and the column loft; Game/FireWeather.cs every 60 ticks: the columns' loft per cell and
        /// their inflow as local wind sources; Game/Wind.cs: the weather plus the local sources at each cell). Each patch
        /// (x0, z0, w, h) is dry fuel on bare ground, every cell lit on `litTick` as a placed fire is adopted (start size
        /// 0.1). Returns the touch-downs on dry fuel across a one-cell break.</summary>
        internal static List<LaneLanding> ComposedHeatLane(ulong seed, double windStrength, int[][] patches, int litTick,
            int endTick)
        {
            var map = new FakeMap(64, FuelKind.Bare, 1.0);
            var patchOf = new Dictionary<Cell2, int>();
            for (int p = 0; p < patches.Length; p++)
            {
                int[] r = patches[p];
                map.Fill(r[0], r[1], r[0] + r[2], r[1] + r[3], FuelKind.Dry);
                for (int z = r[1]; z < r[1] + r[3]; z++) for (int x = r[0]; x < r[0] + r[2]; x++) patchOf[new Cell2(x, z)] = p;
            }
            var edge = new RM_FireEdgeKernel();
            var emb = new RM_EmberKernel(seed, 1.0);
            // Leave one bare column beyond the downwind edge. Keep the receiver available for every roll.
            int receiverX = patches.Max(r => r[0] + r[2]) + 1;
            map.Fill(receiverX, 0, 64, 64, FuelKind.Dry);
            var wk = new RM_WindKernel();
            var weather = new WindSample(windStrength, 0.0);
            var loftAt = new Dictionary<Cell2, double>();
            var landings = new List<LaneLanding>();
            int t = litTick;
            foreach (Cell2 c in patchOf.Keys)
                edge.Light(map, c, t, weather, 0.1, "vanilla", "unknown", (cell, burn) => emb.RegisterFireSource(t, cell, burn));
            for (t = litTick + IgnitionMath.StepTicks; t <= endTick; t += IgnitionMath.StepTicks)
            {
                int now = t;
                edge.Step(map, now, weather, null, (cell, burn) => emb.RegisterFireSource(now, cell, burn));
                emb.Step(map, edge, now, weather, weather, null, onLanding: l =>
                {
                    if (!l.TouchedDown || l.Target.X < receiverX) return;
                    double dx = l.X - l.Flight.Source.X, dz = l.Y - l.Flight.Source.Y;
                    landings.Add(new LaneLanding
                    {
                        Patch = patchOf.TryGetValue(l.Flight.Source, out int pi) ? pi : -1, Source = l.Flight.Source, Tick = now,
                        Reach = Math.Sqrt(dx * dx + dz * dz), Dx = dx,
                    });
                }, ignitionChanceOverride: (_, __) => 0.0,
                localWind: (lx, lz) => wk.SampleAt(new Cell2((int)Math.Round(lx), (int)Math.Round(lz)), windStrength, 0.0,
                    default(PrevailingWindSpec), null, true),
                loftAt: c => loftAt.TryGetValue(c, out double v) ? v : 0.0);
                if (now % 60 != 0) continue;
                loftAt.Clear();
                wk.ClearLocalSources();
                var cells = new List<FireWeatherCell>();
                foreach (KeyValuePair<Cell2, BurnRecord> kv in edge.Fires)
                    cells.Add(new FireWeatherCell(kv.Key, RM_EmberKernel.SourceHeat(kv.Value, map.DrynessAt(kv.Key), now), false));
                List<FireWeatherColumn> cols = RM_FireWeatherRule.Columns(cells);
                for (int k = 0; k < cols.Count; k++)
                {
                    foreach (Cell2 c in cols[k].Cells)
                        loftAt[c] = RM_FireWeatherRule.LoftOf(cells.Find(fc => fc.Cell == c).Heat, false, cols[k]);
                    wk.RegisterLocalSource(RM_FireWeatherRule.InflowSource("fireweather/" + k, cols[k]));
                }
            }
            return landings;
        }

        /// <summary>The mean distance from source to touch-down over a lane's landings from its patches.</summary>
        internal static double MeanLaneReach(List<LaneLanding> landings)
        {
            double sum = 0.0;
            int n = 0;
            foreach (LaneLanding l in landings)
                if (l.Patch >= 0) { sum += l.Reach; n++; }
            TestRunner.AssertTrue(n > 0, "the source patch must touch down across the bare break");
            return sum / n;
        }

        // =====================================================================
        // 3. CONTINUOUS EMBER FLIGHT & LANDING KERNEL
        // =====================================================================
        public static void RunEmberSuite(TestRunner t, string caseDir)
        {
            using JsonDocument doc = LoadTable(caseDir, "ember_cases.json");
            JsonElement root = doc.RootElement;

            t.RunCase("embers/formula_case_tables", () =>
            {
                foreach (JsonElement c in root.GetProperty("source_heat_cases").EnumerateArray())
                {
                    var burn = new BurnRecord(
                        c.GetProperty("born").GetDouble(),
                        c.GetProperty("starts_at").GetDouble(),
                        c.GetProperty("ends").GetDouble(),
                        ParseFuel(c.GetProperty("fuel").GetString()));
                    double actual = RM_EmberKernel.SourceHeat(burn, c.GetProperty("dryness").GetDouble(), c.GetProperty("tick").GetDouble());
                    TestRunner.AssertNear(c.GetProperty("expected").GetDouble(), actual, 1e-9, "source_heat");
                }

                foreach (JsonElement c in root.GetProperty("ember_rate_cases").EnumerateArray())
                {
                    double actual = RM_EmberKernel.EmberRate(c.GetProperty("heat").GetDouble(), c.GetProperty("wind_strength").GetDouble());
                    TestRunner.AssertNear(c.GetProperty("expected").GetDouble(), actual, 1e-9, "ember_rate");
                }

                foreach (JsonElement c in root.GetProperty("flight_seconds_cases").EnumerateArray())
                {
                    double actual = RM_EmberKernel.FlightSeconds(c.GetProperty("heat").GetDouble());
                    TestRunner.AssertNear(c.GetProperty("expected").GetDouble(), actual, 1e-9, "flight_seconds");
                }

                foreach (JsonElement c in root.GetProperty("drift_cases").EnumerateArray())
                {
                    var w = new WindSample(c.GetProperty("wind_strength").GetDouble(), c.GetProperty("wind_bearing_deg").GetDouble());
                    TestRunner.AssertNear(c.GetProperty("expected_speed").GetDouble(), RM_EmberKernel.DriftSpeed(w.Strength), 1e-9, "drift_speed");
                    Vec2 d = RM_EmberKernel.DriftStep(w);
                    TestRunner.AssertNear(c.GetProperty("expected_dx").GetDouble(), d.X, 1e-9, "drift_dx");
                    TestRunner.AssertNear(c.GetProperty("expected_dy").GetDouble(), d.Y, 1e-9, "drift_dy");
                }

                foreach (JsonElement c in root.GetProperty("ignition_chance_cases").EnumerateArray())
                {
                    double actual = RM_EmberKernel.IgnitionChance(c.GetProperty("heat").GetDouble(), c.GetProperty("flammability").GetDouble());
                    TestRunner.AssertNear(c.GetProperty("expected").GetDouble(), actual, 1e-9, "ignition_chance");
                }
            });

            t.RunCase("embers/reload_keeps_non_default_drift", () =>
            {
                var map = new FakeMap(120, FuelKind.Bare, 1.0);
                var edge = new RM_FireEdgeKernel();
                var original = new RM_EmberKernel(driftScale: 2.0);
                var flight = new EmberFlight { Serial = 1, Source = new Cell2(50, 50), LandsTick = 60 };
                original.AddFlight(flight);
                var reloaded = new RM_EmberKernel();
                reloaded.LoadState(original.SaveState());
                var east = new WindSample(24.0, 0.0);
                var landings = new List<EmberLanding>();
                for (int tick = IgnitionMath.StepTicks; tick <= flight.LandsTick; tick += IgnitionMath.StepTicks)
                {
                    original.Step(map, edge, tick, east, east, onLanding: landings.Add);
                    reloaded.Step(map, edge, tick, east, east, onLanding: landings.Add);
                }
                TestRunner.AssertEqual(2, landings.Count, "both flights land once");
                TestRunner.AssertEqual(landings[0].Target, landings[1].Target, "reload keeps the touchdown cell");
            });

            t.RunCase("embers/flight_coordinates_remaining_heat_and_projection", () =>
            {
                JsonElement fs = root.GetProperty("flight_sample");
                var flight = new EmberFlight
                {
                    Serial = 1,
                    Source = new Cell2(fs.GetProperty("source")[0].GetInt32(), fs.GetProperty("source")[1].GetInt32()),
                    LaunchedTick = fs.GetProperty("launched").GetInt32(),
                    LandsTick = fs.GetProperty("lands").GetInt32(),
                    Heat = fs.GetProperty("heat").GetDouble(),
                    ScatterX = fs.GetProperty("scatter_x").GetDouble(),
                    ScatterY = fs.GetProperty("scatter_y").GetDouble(),
                    WindXAtLaunch = fs.GetProperty("wind_x").GetDouble(),
                    WindYAtLaunch = fs.GetProperty("wind_y").GetDouble(),
                    Roll = fs.GetProperty("roll").GetDouble(),
                };

                TestRunner.AssertNear(fs.GetProperty("expected_remaining_heat").GetDouble(), flight.RemainingHeat, 1e-9, "remaining_heat");
                var landing = new EmberLanding { Flight = flight, Target = new Cell2(104, 102), Lit = false };
                TestRunner.AssertEqual(fs.GetProperty("expected_can_light_dry").GetBoolean(), landing.CanLight(1.0), "can_light_dry");
                TestRunner.AssertEqual(fs.GetProperty("expected_can_light_zero_flam").GetBoolean(), landing.CanLight(0.0), "can_light_zero");

                foreach (JsonElement cp in fs.GetProperty("coordinates").EnumerateArray())
                {
                    EmberPosition pos = RM_EmberKernel.Coordinates(
                        flight,
                        cp.GetProperty("tick").GetInt32(),
                        cp.GetProperty("wind_x").GetDouble(),
                        cp.GetProperty("wind_y").GetDouble());
                    TestRunner.AssertNear(cp.GetProperty("expected_x").GetDouble(), pos.X, 1e-9, "coord.x");
                    TestRunner.AssertNear(cp.GetProperty("expected_y").GetDouble(), pos.Y, 1e-9, "coord.y");
                    TestRunner.AssertNear(cp.GetProperty("expected_height").GetDouble(), pos.Height, 1e-9, "coord.height");
                }

                JsonElement pr = fs.GetProperty("project_at_tick_80_wind_18_south");
                var ek = new RM_EmberKernel(10011UL, 1.0)
                {
                    WindX = pr.GetProperty("current_wind_x").GetDouble(),
                    WindY = pr.GetProperty("current_wind_y").GetDouble(),
                };
                EmberPosition proj = ek.ProjectLanding(
                    flight,
                    80,
                    new WindSample(pr.GetProperty("wind_strength").GetDouble(), pr.GetProperty("wind_bearing_deg").GetDouble()));
                TestRunner.AssertNear(pr.GetProperty("expected_x").GetDouble(), proj.X, 1e-9, "proj.x");
                TestRunner.AssertNear(pr.GetProperty("expected_y").GetDouble(), proj.Y, 1e-9, "proj.y");
                TestRunner.AssertNear(pr.GetProperty("expected_height").GetDouble(), proj.Height, 1e-9, "proj.height");
            });

            t.RunCase("embers/calm_hearth_emits_nearby_and_wind_turn_bends_airborne", () =>
            {
                // Calm hearth: embers rise (height > 0) and land within 1 cell
                var map = new FakeMap(250, FuelKind.Bare, 1.0);
                var src = new Cell2(100, 100);
                map.SetFuel(src, FuelKind.Dry);
                var edge = new RM_FireEdgeKernel();
                var embers = new RM_EmberKernel(10011UL);
                var sim = new FakeSimulation(map, fireEdge: edge, embers: embers, windAtTick: _ => new WindSample(0.0, 0.0));
                sim.Light(src, 1.35);

                bool sawAloft = false;
                var landed = new List<EmberLanding>();
                for (int tk = 10; tk <= 600; tk += 10)
                {
                    sim.AdvanceTo(tk, onLanding: landed.Add);
                    if (!sawAloft && embers.Flights.Count > 0)
                    {
                        EmberFlight f = embers.Flights.Values.First();
                        EmberPosition p = embers.PositionOf(f, tk);
                        TestRunner.AssertTrue(p.Height > 0.0, "calm ember height must be > 0");
                        TestRunner.AssertTrue(Math.Abs(p.X - src.X) < 1.5 && Math.Abs(p.Y - src.Y) < 1.5, "calm ember must stay near source");
                        sawAloft = true;
                    }
                }
                TestRunner.AssertTrue(sawAloft, "calm fire must produce visible airborne embers");
                sim.AdvanceTo(1800, onLanding: landed.Add);
                TestRunner.AssertTrue(landed.Count > 0, "calm embers must land");
                foreach (EmberLanding ev in landed)
                {
                    TestRunner.AssertTrue(Math.Abs(ev.Target.X - src.X) <= 1 && Math.Abs(ev.Target.Y - src.Y) <= 1, "calm ember landed too far");
                    TestRunner.AssertTrue(!ev.Lit, "bare ground must not ignite");
                    TestRunner.AssertTrue(!ev.TouchedDown, "a calm ember winks out in the air: none touches down (his ruling, 9:42 AM PST 2026-12-15)");
                }

                // Mid-flight wind turn + survival after source extinction + reload parity
                var map2 = new FakeMap(250, FuelKind.Bare, 1.0);
                map2.SetFuel(src, FuelKind.Dry);
                var edge2 = new RM_FireEdgeKernel();
                var embers2 = new RM_EmberKernel(42424UL);
                var sim2 = new FakeSimulation(map2, fireEdge: edge2, embers: embers2,
                    windAtTick: tk => new WindSample(24.0, tk < 60 ? 0.0 : 90.0));
                sim2.Light(src, 1.35);
                sim2.AdvanceTo(60);
                TestRunner.AssertTrue(embers2.Flights.Count > 0, "gale fire must have airborne flights by tick 60");
                EmberFlight tracked = embers2.Flights.Values.First(f => f.LaunchedTick < 60);
                EmberPosition beforeTurn = embers2.PositionOf(tracked, 60);

                // Extinguish the source while flight is still airborne, then save & reload
                edge2.Expire(map2, src);
                TestRunner.AssertEqual(0, edge2.Fires.Count, "source extinguished");
                TestRunner.AssertTrue(embers2.HasAirborneFlights, "airborne flight survives source extinction");

                EmberSnapshot snap = embers2.SaveState();
                var reloadedEmbers = new RM_EmberKernel();
                reloadedEmbers.LoadState(snap);
                sim2.Embers = reloadedEmbers;

                sim2.AdvanceTo(70);
                EmberPosition afterTurn = reloadedEmbers.PositionOf(reloadedEmbers.Flights[tracked.Serial], 70);
                TestRunner.AssertTrue(beforeTurn.X > src.X, "drifted east before turn");
                TestRunner.AssertTrue(Math.Abs(afterTurn.X - beforeTurn.X) < 0.5, "stopped drifting east after turn");
                TestRunner.AssertTrue(afterTurn.Y - beforeTurn.Y > 1.0, "turned south with new wind");

                // Put dry grass at projected landing cell and verify landing lights it once
                EmberPosition proj = reloadedEmbers.ProjectLanding(reloadedEmbers.Flights[tracked.Serial], sim2.Tick, new WindSample(24.0, 90.0));
                var landingCell = new Cell2((int)Math.Round(proj.X, MidpointRounding.ToEven), (int)Math.Round(proj.Y, MidpointRounding.ToEven));
                map2.SetFuel(landingCell, FuelKind.Dry);
                // the flight was decided at launch over bare ground (a Rise: it would wink out); the fuel placed under its
                // projected end now stands for a cell at risk at launch, so it flies as a landing flight
                EmberFlight asLanding = reloadedEmbers.Flights[tracked.Serial];
                asLanding.Kind = EmberFlightKind.Lands;
                reloadedEmbers.Flights[tracked.Serial] = asLanding;

                var events = new List<EmberLanding>();
                sim2.AdvanceTo(tracked.LandsTick, onLanding: events.Add, ignitionChanceOverride: (_, flam) => flam > 0 ? 1.0 : 0.0);
                TestRunner.AssertTrue(events.Any(e => e.Flight.Serial == tracked.Serial && e.Target == landingCell && e.Lit),
                    "reloaded airborne flight must light dry fuel at exact projected landing cell");
            });

            // plan.md fire weather + embers: a broad hot fire's column lofts the embers launched under it, so a big fire
            // throws them farther than a small one at the same per-cell heat (sc_embers heat_changes_reach)
            t.RunCase("embers/column_loft_lengthens_flights", () =>
            {
                var a = new RM_EmberKernel(99UL, 1.0);
                var b = new RM_EmberKernel(99UL, 1.0);
                double plainTicks = 0, liftedTicks = 0;
                for (int k = 0; k < 200; k++)
                {
                    EmberFlight p = a.Launch(0, new Cell2(10, 10), 0.8);
                    EmberFlight q = b.Launch(0, new Cell2(10, 10), 0.8, loft: 0.6);
                    plainTicks += p.LandsTick - p.LaunchedTick;
                    liftedTicks += q.LandsTick - q.LaunchedTick;
                }
                TestRunner.AssertTrue(liftedTicks > 1.4 * plainTicks, "a lofted ember stays aloft longer");
                var c = new RM_EmberKernel(99UL, 1.0);
                EmberFlight r = c.Launch(0, new Cell2(10, 10), 0.8, loft: 0.0);
                var d = new RM_EmberKernel(99UL, 1.0);
                EmberFlight u = d.Launch(0, new Cell2(10, 10), 0.8);
                TestRunner.AssertEqual(u.LandsTick, r.LandsTick, "no loft: the flight is the plain port's");
            });

            // bar embers: "real glowing embers arc downwind and light suitable fuel across a break as the fire strengthens";
            // plan.md fire weather: a broad hot front feeds a lofting column that draws surface air in; embers: heat drives the
            // time aloft. In the game's composition (ComposedHeatLane) a broad patch's embers land farther from their sources
            // than a small patch's at the same per-cell heat, in the gale and the storm (sc_embers heat_changes_reach). Each
            // patch burns alone on paired seeds. Suppress catches to keep secondary fires out of the lane. At wind 12
            // both sizes often reach the first receiving column, so compare exact touchdown points within the cells.
            t.RunCase("embers/broad_fire_throws_farther_in_held_gale", () =>
            {
                int[] small = { 4, 32, 2, 2 }, big = { 4, 36, 6, 6 };   // sc_embers SMALL and BIG
                const int lit = 5400, seeds = 30;
                const double limit = 3.0;   // the paired gap must exceed three standard errors of its own seed noise
                double worst = double.MaxValue;
                string worstLine = "";
                foreach (double ws in new[] { 12.0, 17.93, 24.0 })
                {
                    double sum = 0, sum2 = 0, ms = 0, mb = 0;
                    for (ulong seed = 1; seed <= seeds; seed++)
                    {
                        double a = MeanLaneReach(ComposedHeatLane(seed * 7919UL + 3UL, ws, new[] { small }, lit, lit + 1200));
                        double b = MeanLaneReach(ComposedHeatLane(seed * 7919UL + 3UL, ws, new[] { big }, lit, lit + 1200));
                        ms += a; mb += b; sum += b - a; sum2 += (b - a) * (b - a);
                    }
                    double gap = sum / seeds, sd = Math.Sqrt(Math.Max(0.0, (sum2 - seeds * gap * gap) / (seeds - 1)));
                    double z = sd > 0.0 ? gap / (sd / Math.Sqrt(seeds)) : (gap > 0.0 ? double.MaxValue : 0.0);
                    string line = $"wind {ws:F2}: mean reach small {ms / seeds:F2} big {mb / seeds:F2}, gap {gap:F3} = {z:F1} SE";
                    Console.WriteLine("  heat_lane " + line);
                    if (z < worst) { worst = z; worstLine = line; }
                }
                TestRunner.AssertTrue(worst > limit, "a broad fire's embers must land farther than a small fire's at the same " +
                    $"per-cell heat: worst {worstLine}; limit {limit} SE; cases 3 winds x {seeds} paired seeds");
            });

            // plan.md fire weather: "bends nearby plumes and embers in that local flow"; surface emberDriftX/Z is the
            // flights' ground velocity, wind drift included (sc_embers drift_*, sc_fire_weather ember_follows_flow).
            t.RunCase("embers/velocity_carries_wind_drift_and_flights_ride_local_flow", () =>
            {
                var flight = new EmberFlight
                {
                    Serial = 1, Source = new Cell2(50, 50), LaunchedTick = 0, LandsTick = 120, Heat = 1.0,
                    ScatterX = 0.6, ScatterY = -0.3, Roll = 0.99, Cause = "test", ActorId = "",
                };
                var east = new WindSample(18.0, 0.0);
                var north = new WindSample(18.0, 90.0);
                var k = new RM_EmberKernel(7UL, 1.0);
                Vec2 v = k.VelocityOf(flight, 40, east);
                Vec2 d = RM_EmberKernel.DriftStep(east);
                TestRunner.AssertNear(d.X / IgnitionMath.StepTicks + 0.6 / 120.0, v.X, 1e-9, "velocity x = wind drift + scatter");
                TestRunner.AssertNear(d.Y / IgnitionMath.StepTicks - 0.3 / 120.0, v.Y, 1e-9, "velocity y = wind drift + scatter");
                TestRunner.AssertTrue(v.X > 5 * Math.Abs(v.Y), "a gale flight's velocity points downwind");
                Vec2 calm = k.VelocityOf(flight, 40, new WindSample(0.0, 0.0));
                TestRunner.AssertNear(0.6 / 120.0, calm.X, 1e-9, "calm velocity is the scatter only");

                // the weather blows east; the local flow over the flight blows north: the flight follows the local flow
                var map = new FakeMap(120, FuelKind.Bare, 1.0);
                var edge = new RM_FireEdgeKernel();
                var plain = new RM_EmberKernel(7UL, 1.0);
                var local = new RM_EmberKernel(7UL, 1.0);
                var snap = new EmberSnapshot { DriftScale = 1.0, Flights = new List<EmberFlight> { flight }, Sources = new List<EmberSourceSchedule>() };
                plain.LoadState(snap);
                local.LoadState(snap);
                for (int tk = 10; tk <= 100; tk += 10)
                {
                    plain.Step(map, edge, tk, east, east);
                    local.Step(map, edge, tk, east, east, localWind: (x, y) => north);
                }
                EmberPosition pp = plain.PositionOf(plain.Flights[1], 100);
                EmberPosition lp = local.PositionOf(local.Flights[1], 100);
                TestRunner.AssertTrue(pp.X - 50 > 3.0 && Math.Abs(pp.Y - 50) < 1.0, "no local flow: the flight drifts east with the weather");
                TestRunner.AssertTrue(lp.Y - 50 > 3.0 && Math.Abs(lp.X - 50) < 1.0, "local flow north: the flight drifts north, not east");
                // the offset survives save and load
                var re = new RM_EmberKernel(7UL, 1.0);
                re.LoadState(local.SaveState());
                EmberPosition rp = re.PositionOf(re.Flights[1], 100);
                TestRunner.AssertNear(lp.X, rp.X, 1e-12, "reload keeps the local offset x");
                TestRunner.AssertNear(lp.Y, rp.Y, 1e-12, "reload keeps the local offset y");
            });

            // The tail an ember draws runs from where it was a few ticks ago to where it is. PositionOf holds the wind drift
            // of every tick alike, so the tail must take the drift flown from the wind over the flight, else a gale's embers
            // draw tails along their scatter only, pointing any way (live look, ArchBig, 2026-12-12).
            t.RunCase("embers/trail_follows_the_path_flown_wind_drift_included", () =>
            {
                const double driftScale = 2.0;
                var flight = new EmberFlight
                {
                    Serial = 1, Source = new Cell2(50, 50), LaunchedTick = 0, LandsTick = 240, Heat = 1.0,
                    ScatterX = -0.4, ScatterY = -0.3, Roll = 0.99, Cause = "test", ActorId = "",
                };
                var oblique = new WindSample(24.0, 35.0);
                var map = new FakeMap(120, FuelKind.Bare, 1.0);
                var edge = new RM_FireEdgeKernel();
                var k = new RM_EmberKernel(7UL, driftScale);
                k.LoadState(new EmberSnapshot { DriftScale = driftScale, Flights = new List<EmberFlight> { flight }, Sources = new List<EmberSourceSchedule>() });
                EmberPosition at90 = default;
                for (int tk = 10; tk <= 100; tk += 10)
                {
                    k.Step(map, edge, tk, oblique, oblique);
                    if (tk == 90) at90 = k.PositionOf(k.Flights[1], 90);
                }
                EmberFlight f = k.Flights[1];
                EmberPosition head = k.PositionOf(f, 100);
                EmberPosition tail = k.DrawTrailOf(f, 100, 10);
                Vec2 v = k.VelocityOf(f, 100, oblique);
                TestRunner.AssertNear(at90.X, tail.X, 1e-9, "tail x matches actual position 10 ticks ago (with DriftScale)");
                TestRunner.AssertNear(at90.Y, tail.Y, 1e-9, "tail y matches actual position 10 ticks ago (with DriftScale)");
                TestRunner.AssertNear(at90.Height, tail.Height, 1e-9, "tail height matches position 10 ticks ago");
                TestRunner.AssertNear(v.X * 10.0, head.X - tail.X, 1e-9, "tail x spans the distance flown in 10 ticks (drift + scatter)");
                TestRunner.AssertNear(v.Y * 10.0, head.Y - tail.Y, 1e-9, "tail y spans the distance flown in 10 ticks (drift + scatter)");
                TestRunner.AssertTrue(head.X - tail.X > 0.0 && head.Y - tail.Y > 0.0, "an oblique gale: the flight moves east-north, so its tail trails upwind on both axes");
                // a flight 5 ticks old has a tail no longer than its life: it reaches back to the launch point, not 10 ticks
                var young = new EmberFlight
                {
                    Serial = 2, Source = new Cell2(60, 60), LaunchedTick = 100, LandsTick = 200, Heat = 1.0,
                    ScatterX = 0.2, ScatterY = 0.1, Roll = 0.99, Cause = "test", ActorId = "", WindXAtLaunch = k.WindX, WindYAtLaunch = k.WindY,
                };
                EmberPosition born = k.DrawPositionOf(young, 100);
                EmberPosition fresh = k.DrawTrailOf(young, 105, 10);
                TestRunner.AssertNear(born.X, fresh.X, 1e-9, "tail of a young flight stops at its launch (x)");
                TestRunner.AssertNear(born.Y, fresh.Y, 1e-9, "tail of a young flight stops at its launch (y)");
                TestRunner.AssertNear(born.Height, fresh.Height, 1e-9, "tail of a young flight takes its launch height");
            });

            // The drawn ember moves every frame and never jumps at a kernel step (the user's look, 2026-12-15: "jerky little
            // glowing dots ... that lurch and stutter forward"). Step moves the shared drift every StepTicks ticks; the draw
            // carries the last step's drift between steps, so in a steady wind the drawn point just before a step and at the
            // step are the same point, and two frames inside one tick draw two points.
            t.RunCase("embers/drawn_point_moves_every_frame_and_meets_each_step", () =>
            {
                var flight = new EmberFlight
                {
                    Serial = 1, Source = new Cell2(50, 50), LaunchedTick = 0, LandsTick = 240, Heat = 1.0,
                    ScatterX = 0.3, ScatterY = -0.2, Roll = 0.99, Cause = "test", ActorId = "",
                };
                var gale = new WindSample(24.0, 20.0);
                var map = new FakeMap(120, FuelKind.Bare, 1.0);
                var edge = new RM_FireEdgeKernel();
                var k = new RM_EmberKernel(7UL, 1.0);
                k.AddFlight(flight);
                k.Step(map, edge, 10, gale, gale);
                k.Step(map, edge, 20, gale, gale);
                EmberPosition before = k.DrawPositionOf(k.Flights[1], 30.0 - 1e-6);
                EmberPosition a = k.DrawPositionOf(k.Flights[1], 25.25);
                EmberPosition b = k.DrawPositionOf(k.Flights[1], 25.75);
                k.Step(map, edge, 30, gale, gale);
                EmberPosition at = k.DrawPositionOf(k.Flights[1], 30.0);
                TestRunner.AssertNear(before.X, at.X, 1e-4, "steady gale: no jump in x at the step");
                TestRunner.AssertNear(before.Y, at.Y, 1e-4, "steady gale: no jump in y at the step");
                double moved = Math.Sqrt((b.X - a.X) * (b.X - a.X) + (b.Y - a.Y) * (b.Y - a.Y));
                TestRunner.AssertTrue(moved > 0.01, "two frames inside one tick draw two points (moved " + moved + " cells)");
                TestRunner.AssertTrue(b.Height > a.Height, $"a rising ember gains height within one tick ({a.Height} to {b.Height})");
                // the kernel's own flight is untouched: on a step tick the drawn point is the flight's point
                EmberPosition kp = k.PositionOf(k.Flights[1], 30);
                TestRunner.AssertNear(kp.X, at.X, 1e-12, "on a step tick the draw is the kernel's point (x)");
                TestRunner.AssertNear(kp.Y, at.Y, 1e-12, "on a step tick the draw is the kernel's point (y)");
            });

            // a flight the column lofted rides above the surface flow for the lofted part of its flight (Launch: aloft
            // 1 + loft times as long): the local flow bends it for 1 / (1 + loft) of what it bends a plain hop, and the
            // drift readout says the same (sc_embers heat_changes_reach; sc_fire_weather ember_follows_flow).
            t.RunCase("embers/lofted_flight_rides_above_surface_flow", () =>
            {
                var plainF = new EmberFlight
                {
                    Serial = 1, Source = new Cell2(50, 50), LaunchedTick = 0, LandsTick = 240, Heat = 1.0,
                    ScatterX = 0.0, ScatterY = 0.0, Roll = 0.99, Cause = "test", ActorId = "",
                };
                EmberFlight lofted = plainF;
                lofted.Loft = 1.0;
                var east = new WindSample(18.0, 0.0);
                var north = new WindSample(18.0, 90.0);
                var map = new FakeMap(120, FuelKind.Bare, 1.0);
                var edge = new RM_FireEdgeKernel();
                var a = new RM_EmberKernel(7UL, 1.0);
                var b = new RM_EmberKernel(7UL, 1.0);
                a.LoadState(new EmberSnapshot { DriftScale = 1.0, Flights = new List<EmberFlight> { plainF }, Sources = new List<EmberSourceSchedule>() });
                b.LoadState(new EmberSnapshot { DriftScale = 1.0, Flights = new List<EmberFlight> { lofted }, Sources = new List<EmberSourceSchedule>() });
                for (int tk = 10; tk <= 100; tk += 10)
                {
                    a.Step(map, edge, tk, east, east, localWind: (x, y) => north);
                    b.Step(map, edge, tk, east, east, localWind: (x, y) => north);
                }
                double pl = a.Flights[1].LocalY, ll = b.Flights[1].LocalY;
                Console.WriteLine($"  lofted_share: plain local offset {pl:F3}, lofted (loft 1) {ll:F3}, ratio {ll / pl:F3} (limit 0.5 +- 1e-9)");
                TestRunner.AssertTrue(pl > 3.0, "a plain hop is bent by the local flow");
                TestRunner.AssertNear(0.5 * pl, ll, 1e-9, "loft 1: the local flow bends the flight for half of it");
                Vec2 vp = a.VelocityOf(a.Flights[1], 100, north, east);
                Vec2 vl = b.VelocityOf(b.Flights[1], 100, north, east);
                Vec2 dE = RM_EmberKernel.DriftStep(east), dN = RM_EmberKernel.DriftStep(north);
                TestRunner.AssertNear(dN.Y / IgnitionMath.StepTicks, vp.Y, 1e-9, "a plain hop's readout drifts with the local flow");
                TestRunner.AssertNear(0.5 * (dE.X + dN.X) / IgnitionMath.StepTicks, vl.X, 1e-9, "the lofted readout keeps half the weather drift x");
                TestRunner.AssertNear(0.5 * (dE.Y + dN.Y) / IgnitionMath.StepTicks, vl.Y, 1e-9, "the lofted readout takes half the local drift y");
                var re = new RM_EmberKernel(7UL, 1.0);
                re.LoadState(b.SaveState());
                TestRunner.AssertNear(1.0, re.Flights[1].Loft, 1e-12, "reload keeps the flight's loft");
                var c = new RM_EmberKernel(9UL, 1.0);
                TestRunner.AssertNear(0.6, c.Launch(0, new Cell2(10, 10), 0.8, loft: 0.6).Loft, 1e-12, "Launch records the column's loft");
                TestRunner.AssertNear(0.0, c.Launch(0, new Cell2(10, 10), 0.8).Loft, 1e-12, "a plain launch has no loft");
            });
        }

        // =====================================================================
        // 4. PLUME PUFFS KERNEL
        // =====================================================================
        public static void RunPlumeSuite(TestRunner t, string caseDir)
        {
            // plan.md hot walls: "Shared air still treats that wall as sealed"; plumes: "At pawn height sealed room
            // boundaries ... block transfer". A puff's head-height density does not reach a cell behind a wall
            // (sc_hot_wall sealed_far_air read the near fire's smoke on the far side).
            t.RunCase("plumes/head_height_density_stops_at_a_wall", () =>
            {
                var k = new RM_PlumeKernel();
                k.Puffs.Add(new SmokePuff(5.0, 5.0, 1.0, 2.0));
                k.RebuildIndex();
                var wall = new HashSet<Cell2> { new Cell2(7, 5) };
                var far = new HashSet<Cell2> { new Cell2(7, 9) };
                double open = k.OutdoorDensityAndMaterial(new Cell2(8, 5), out _, out _);
                double walled = k.OutdoorDensityAndMaterial(new Cell2(8, 5), out _, out bool anyWalled, c => wall.Contains(c));
                double elsewhere = k.OutdoorDensityAndMaterial(new Cell2(8, 5), out _, out _, c => far.Contains(c));
                double sameSide = k.OutdoorDensityAndMaterial(new Cell2(6, 5), out _, out _, c => wall.Contains(c));
                TestRunner.AssertTrue(open > 0.001, "open air: the puff reaches the cell");
                TestRunner.AssertNear(0.0, walled, 0.0, "a wall between: nothing reaches the far side");
                TestRunner.AssertTrue(!anyWalled, "a walled-off puff names no material");
                TestRunner.AssertNear(open, elsewhere, 1e-12, "a wall off the line changes nothing");
                TestRunner.AssertTrue(sameSide > 0.001, "the near side still reads the puff");
            });

            // his early look (2026-12-04): a plume left in calm air "should likely 'diffuse out and sparsify' rather than just
            // 'shrink into a circle'". A broad fire smokes for 30 air steps in a breeze, then goes out in calm air: the cloud
            // it leaves widens while it thins, and ends by thinning away, never by a visible bank vanishing at once.
            t.RunCase("plumes/calm_cloud_diffuses_out_and_thins_away", () =>
            {
                var k = new RM_PlumeKernel();
                var breeze = new WindSample(1.0, 0.0);
                var calm = new WindSample(0.0, 0.0);
                int grass = RM_SmokeMaterialSurface.Ordinal(SmokeMaterialKind.Grass);
                var fire = new List<SmokeEmission>();
                for (int x = 0; x < 18; x++)
                    for (int y = 0; y < 18; y++)
                        fire.Add(new SmokeEmission(new Cell2(x, y), 0.38, SmokeMaterialKind.Grass));
                // cloud: the cells with any smoke (above IgnitionMath.VisibleThreshold); painted: the cells the paint law draws
                // (RM_SmokePaint.Opacity, then .Wisp); reach: the 90th-percentile distance of cloud cells from their centre
                int Look(out int painted, out double reach)
                {
                    var cells = new List<Cell2>();
                    painted = 0;
                    for (int x = -40; x < 60; x++)
                        for (int y = -40; y < 90; y++)
                        {
                            double d = k.OutdoorDensity(new Cell2(x, y));
                            if (!(d > IgnitionMath.VisibleThreshold)) continue;
                            cells.Add(new Cell2(x, y));
                            if (RM_SmokePaint.Wisp(RM_SmokePaint.Opacity(d, grass), x, y) > 0.0) painted++;
                        }
                    reach = 0.0;
                    if (cells.Count == 0) return 0;
                    double cx = cells.Average(c => c.X), cy = cells.Average(c => c.Y);
                    var dist = cells.Select(c => Math.Sqrt((c.X - cx) * (c.X - cx) + (c.Y - cy) * (c.Y - cy))).OrderBy(v => v).ToList();
                    reach = dist[(int)(0.9 * (dist.Count - 1))];
                    return cells.Count;
                }
                int tick = 0;
                for (int s = 0; s < 30; s++, tick += IgnitionMath.AirStepTicks) k.Step(tick, breeze, fire);
                int atEnd = Look(out int paintedAtEnd, out double reachAtEnd);
                int peak = atEnd, peakPainted = paintedAtEnd, cloud = atEnd, lastCloud = atEnd, lastPainted = paintedAtEnd;
                double reachAtPeak = reachAtEnd;
                for (int s = 0; s < 150 && cloud > 0; s++, tick += IgnitionMath.AirStepTicks)
                {
                    k.Step(tick, calm, null);
                    cloud = Look(out int painted, out double reach);
                    if (cloud > 0) { lastCloud = cloud; lastPainted = painted; }
                    if (cloud > peak) { peak = cloud; reachAtPeak = reach; }
                    peakPainted = Math.Max(peakPainted, painted);
                }
                TestRunner.AssertTrue(cloud == 0, $"the cloud clears within 150 steps of calm air ({cloud} cells left)");
                TestRunner.AssertTrue(lastPainted <= 0.15 * peakPainted && lastPainted <= 0.15 * lastCloud,
                    $"it ends by thinning away into sparse wisps: the last painted frame draws {lastPainted} cells, of a {peakPainted}-cell painted peak and a {lastCloud}-cell cloud");
                TestRunner.AssertTrue(peak >= 1.3 * atEnd, $"the cloud widens after its fire goes out ({atEnd} cells -> at most {peak}), never only shrinks");
                TestRunner.AssertTrue(reachAtPeak >= reachAtEnd, $"its edge moves out as it widens (reach {reachAtEnd:F1} -> {reachAtPeak:F1})");
            });

            using JsonDocument doc = LoadTable(caseDir, "plume_cases.json");
            JsonElement root = doc.RootElement;

            t.RunCase("plumes/wind_turn_leaves_old_trail_and_turns_new", () =>
            {
                JsonElement sc = root.GetProperty("wind_turn_scenario");
                int turnTick = sc.GetProperty("turn_tick").GetInt32();
                var wb = new WindSample(sc.GetProperty("wind_before").GetProperty("strength").GetDouble(), sc.GetProperty("wind_before").GetProperty("bearing_deg").GetDouble());
                var wa = new WindSample(sc.GetProperty("wind_after").GetProperty("strength").GetDouble(), sc.GetProperty("wind_after").GetProperty("bearing_deg").GetDouble());

                var map = new FakeMap();
                var hc = sc.GetProperty("hearth");
                map.Hearths[new Cell2(hc[0].GetInt32(), hc[1].GetInt32())] = sc.GetProperty("hearth_amount").GetDouble();
                var plumes = new RM_PlumeKernel();
                var rooms = new RM_RoomExchangeKernel();
                var sim = new FakeSimulation(map, plumes: plumes, rooms: rooms, windAtTick: tk => tk < turnTick ? wb : wa);

                sim.AdvanceTo(1140);
                JsonElement p1 = sc.GetProperty("probe_1140");
                TestRunner.AssertEqual(p1.GetProperty("puff_count").GetInt32(), plumes.Puffs.Count, "1140.puff_count");
                TestRunner.AssertNear(p1.GetProperty("57,50").GetDouble(), plumes.OutdoorDensity(new Cell2(57, 50)), 1e-9, "1140.(57,50)");
                TestRunner.AssertNear(p1.GetProperty("50,57").GetDouble(), plumes.OutdoorDensity(new Cell2(50, 57)), 1e-9, "1140.(50,57)");
                TestRunner.AssertNear(p1.GetProperty("50,50").GetDouble(), plumes.OutdoorDensity(new Cell2(50, 50)), 1e-9, "1140.(50,50)");

                // Save/load round trip before turn
                PlumeSnapshot snap = plumes.SaveState();
                var reloaded = new RM_PlumeKernel();
                reloaded.LoadState(snap);
                sim.Plumes = reloaded;

                sim.AdvanceTo(1320);
                JsonElement p2 = sc.GetProperty("probe_1320");
                TestRunner.AssertEqual(p2.GetProperty("puff_count").GetInt32(), reloaded.Puffs.Count, "1320.puff_count");
                TestRunner.AssertNear(p2.GetProperty("57,55").GetDouble(), reloaded.OutdoorDensity(new Cell2(57, 55)), 1e-9, "1320.(57,55)");
                TestRunner.AssertNear(p2.GetProperty("50,56").GetDouble(), reloaded.OutdoorDensity(new Cell2(50, 56)), 1e-9, "1320.(50,56)");
                TestRunner.AssertNear(p2.GetProperty("50,50").GetDouble(), reloaded.OutdoorDensity(new Cell2(50, 50)), 1e-9, "1320.(50,50)");
            });

            t.RunCase("plumes/hard_wind_connected_trail", () =>
            {
                JsonElement sc = root.GetProperty("hard_wind_scenario");
                var map = new FakeMap();
                var hc = sc.GetProperty("hearth");
                map.Hearths[new Cell2(hc[0].GetInt32(), hc[1].GetInt32())] = sc.GetProperty("hearth_amount").GetDouble();
                var w = new WindSample(sc.GetProperty("wind").GetProperty("strength").GetDouble(), sc.GetProperty("wind").GetProperty("bearing_deg").GetDouble());
                var plumes = new RM_PlumeKernel();
                var rooms = new RM_RoomExchangeKernel();
                var sim = new FakeSimulation(map, plumes: plumes, rooms: rooms, windAtTick: _ => w);
                sim.AdvanceTo(sc.GetProperty("end_tick").GetInt32());

                TestRunner.AssertEqual(sc.GetProperty("expected_puff_count").GetInt32(), plumes.Puffs.Count, "hard_wind.puff_count");
                int x0 = sc.GetProperty("x_range")[0].GetInt32();
                int y = sc.GetProperty("y").GetInt32();
                int idx = 0;
                foreach (JsonElement expectedVal in sc.GetProperty("expected_densities").EnumerateArray())
                {
                    TestRunner.AssertNear(expectedVal.GetDouble(), plumes.OutdoorDensity(new Cell2(x0 + idx, y)), 1e-9, $"hard_wind[{x0 + idx},{y}]");
                    idx++;
                }
            });

            t.RunCase("plumes/merge_budget_conserves_mass_and_centroid", () =>
            {
                JsonElement mc = root.GetProperty("merge_budget_case");
                var plumes = new RM_PlumeKernel();
                for (int x = 0; x < 200; x += 2)
                    for (int y = 0; y < 200; y += 2)
                        plumes.Puffs.Add(new SmokePuff(x, y, 0.6, 0.8, x % 11));

                plumes.MergePuffs();
                TestRunner.AssertTrue(plumes.Puffs.Count <= RM_PlumeKernel.PuffBudget, "must stay within puff budget");
                TestRunner.AssertEqual(mc.GetProperty("expected_count").GetInt32(), plumes.Puffs.Count, "merged puff count");
                TestRunner.AssertNear(mc.GetProperty("expected_mass_after").GetDouble(), plumes.Puffs.Sum(p => p.Mass), 1e-6, "conserved mass");
                TestRunner.AssertNear(mc.GetProperty("expected_x_moment").GetDouble(), plumes.Puffs.Sum(p => p.X * p.Mass), 1e-4, "conserved x moment");
                TestRunner.AssertNear(mc.GetProperty("expected_y_moment").GetDouble(), plumes.Puffs.Sum(p => p.Y * p.Mass), 1e-4, "conserved y moment");
            });

            t.RunCase("plumes/immediate_door_withdrawal", () =>
            {
                JsonElement wc = root.GetProperty("withdraw_case");
                JsonElement pf = wc.GetProperty("puff");
                var plumes = new RM_PlumeKernel();
                plumes.Puffs.Add(new SmokePuff(pf.GetProperty("x").GetDouble(), pf.GetProperty("y").GetDouble(), pf.GetProperty("mass").GetDouble(), pf.GetProperty("variance").GetDouble()));
                plumes.RebuildIndex();
                var cell = new Cell2(wc.GetProperty("cell")[0].GetInt32(), wc.GetProperty("cell")[1].GetInt32());

                TestRunner.AssertNear(wc.GetProperty("expected_before").GetDouble(), plumes.OutdoorDensity(cell), 1e-9, "withdraw.before");
                double removed = plumes.Withdraw(cell, wc.GetProperty("requested").GetDouble());
                TestRunner.AssertNear(wc.GetProperty("expected_removed").GetDouble(), removed, 1e-9, "withdraw.removed");
                TestRunner.AssertNear(wc.GetProperty("expected_after").GetDouble(), plumes.OutdoorDensity(cell), 1e-9, "withdraw.after");
            });
        }

        // =====================================================================
        // 5. ROOM EXCHANGE KERNEL
        // =====================================================================
        public static void RunRoomExchangeSuite(TestRunner t, string caseDir)
        {
            using JsonDocument doc = LoadTable(caseDir, "room_exchange_cases.json");
            JsonElement root = doc.RootElement;

            foreach (JsonElement bc in root.GetProperty("barn_cases").EnumerateArray())
            {
                string name = bc.GetProperty("name").GetString();
                t.RunCase("rooms/" + name, () =>
                {
                    var map = FakeMap.CreateBarn(bc.GetProperty("door_open").GetBoolean(), bc.GetProperty("hearths").GetInt32());
                    var plumes = new RM_PlumeKernel();
                    var rooms = new RM_RoomExchangeKernel();
                    var sim = new FakeSimulation(map, plumes: plumes, rooms: rooms);

                    sim.AdvanceTo(3600);
                    RoomSmokeStore s1 = rooms.GetOrCreateStore(1);
                    var exp3600 = bc.GetProperty("expected_layers_3600");
                    TestRunner.AssertNear(exp3600[0].GetDouble(), s1.Floor, 1e-9, "3600.floor");
                    TestRunner.AssertNear(exp3600[1].GetDouble(), s1.Head, 1e-9, "3600.head");
                    TestRunner.AssertNear(exp3600[2].GetDouble(), s1.Roof, 1e-9, "3600.roof");
                    TestRunner.AssertTrue(s1.Roof > s1.Head && s1.Head > s1.Floor, "roof > head > floor ordering");

                    // Save/load round trip at tick 3600
                    RoomExchangeSnapshot rSnap = rooms.SaveState();
                    PlumeSnapshot pSnap = plumes.SaveState();
                    var rooms2 = new RM_RoomExchangeKernel();
                    rooms2.LoadState(rSnap);
                    var plumes2 = new RM_PlumeKernel();
                    plumes2.LoadState(pSnap);
                    sim.Rooms = rooms2;
                    sim.Plumes = plumes2;

                    sim.AdvanceTo(36000);
                    RoomSmokeStore s2 = rooms2.GetOrCreateStore(1);
                    var exp36000 = bc.GetProperty("expected_layers_36000");
                    TestRunner.AssertNear(exp36000[0].GetDouble(), s2.Floor, 1e-9, "36000.floor");
                    TestRunner.AssertNear(exp36000[1].GetDouble(), s2.Head, 1e-9, "36000.head");
                    TestRunner.AssertNear(exp36000[2].GetDouble(), s2.Roof, 1e-9, "36000.roof");
                    TestRunner.AssertEqual(bc.GetProperty("expected_head_reaches_harm_36000").GetBoolean(), s2.Head >= IgnitionMath.HarmThreshold, "harm_threshold");
                });
            }

            t.RunCase("rooms/burned_door_vents_like_open_door", () =>
            {
                JsonElement sc = root.GetProperty("burned_door_case");
                var map = FakeMap.CreateBarn(doorOpen: false, hearths: 1);
                map.Breaches.Add(map.Rooms[0].Door);
                map.SetFuel(map.Rooms[0].Door, FuelKind.Burned);
                var plumes = new RM_PlumeKernel();
                var rooms = new RM_RoomExchangeKernel();
                var sim = new FakeSimulation(map, plumes: plumes, rooms: rooms);
                sim.AdvanceTo(36000);

                RoomSmokeStore s = rooms.GetOrCreateStore(1);
                var exp = sc.GetProperty("expected_layers_36000");
                TestRunner.AssertNear(exp[0].GetDouble(), s.Floor, 1e-9, "burned_door.floor");
                TestRunner.AssertNear(exp[1].GetDouble(), s.Head, 1e-9, "burned_door.head");
                TestRunner.AssertNear(exp[2].GetDouble(), s.Roof, 1e-9, "burned_door.roof");
                TestRunner.AssertTrue(s.Head < IgnitionMath.HarmThreshold, "burned door must keep head below harm");
            });

            t.RunCase("rooms/east_wall_breach_vents_outside", () =>
            {
                JsonElement sc = root.GetProperty("east_wall_breach_case");
                var map = FakeMap.CreateBarn(doorOpen: false, hearths: 1);
                var bc = new Cell2(sc.GetProperty("breach_cell")[0].GetInt32(), sc.GetProperty("breach_cell")[1].GetInt32());
                map.Breaches.Add(bc);
                map.SetFuel(bc, FuelKind.Burned);
                var w = new WindSample(sc.GetProperty("wind").GetProperty("strength").GetDouble(), sc.GetProperty("wind").GetProperty("bearing_deg").GetDouble());
                var plumes = new RM_PlumeKernel();
                var rooms = new RM_RoomExchangeKernel();
                var sim = new FakeSimulation(map, plumes: plumes, rooms: rooms, windAtTick: _ => w);
                sim.AdvanceTo(sc.GetProperty("end_tick").GetInt32());

                var probe = new Cell2(sc.GetProperty("probe_outside")[0].GetInt32(), sc.GetProperty("probe_outside")[1].GetInt32());
                TestRunner.AssertNear(sc.GetProperty("expected_outside_density_3600").GetDouble(), plumes.OutdoorDensity(probe), 1e-9, "breach.outside_density");
                RoomSmokeStore s = rooms.GetOrCreateStore(1);
                var exp = sc.GetProperty("expected_layers_3600");
                TestRunner.AssertNear(exp[1].GetDouble(), s.Head, 1e-9, "breach.head");
            });

            foreach (JsonElement oc in root.GetProperty("outside_plume_ingress_cases").EnumerateArray())
            {
                string name = oc.GetProperty("name").GetString();
                t.RunCase("rooms/" + name, () =>
                {
                    var map = FakeMap.CreateBarn(oc.GetProperty("door_open").GetBoolean(), hearths: 0);
                    var oh = oc.GetProperty("outside_hearth");
                    map.Hearths[new Cell2(oh[0].GetInt32(), oh[1].GetInt32())] = oh[2].GetDouble();
                    var w = new WindSample(oc.GetProperty("wind").GetProperty("strength").GetDouble(), oc.GetProperty("wind").GetProperty("bearing_deg").GetDouble());
                    var plumes = new RM_PlumeKernel();
                    var rooms = new RM_RoomExchangeKernel();
                    var sim = new FakeSimulation(map, plumes: plumes, rooms: rooms, windAtTick: _ => w);
                    sim.AdvanceTo(oc.GetProperty("end_tick").GetInt32());

                    RoomSmokeStore s = rooms.GetOrCreateStore(1);
                    var exp = oc.GetProperty("expected_layers");
                    TestRunner.AssertNear(exp[0].GetDouble(), s.Floor, 1e-9, "ingress.floor");
                    TestRunner.AssertNear(exp[1].GetDouble(), s.Head, 1e-9, "ingress.head");
                    TestRunner.AssertNear(exp[2].GetDouble(), s.Roof, 1e-9, "ingress.roof");
                    TestRunner.AssertNear(oc.GetProperty("expected_outside_door_density").GetDouble(), plumes.OutdoorDensity(map.Rooms[0].Outside), 1e-9, "ingress.outside_door");
                });
            }

            t.RunCase("rooms/chimney_vents_dirty_two_hearth_room_below_harm", () =>
            {
                var map = FakeMap.CreateBarn(doorOpen: true, hearths: 2);
                map.Rooms[0].HasChimney = true;
                map.Rooms[0].ChimneyOutside = new Cell2(99, 105);
                map.Rooms[0].ChimneyShare = 2.0;
                var plumes = new RM_PlumeKernel();
                var rooms = new RM_RoomExchangeKernel();
                var sim = new FakeSimulation(map, plumes: plumes, rooms: rooms);
                sim.AdvanceTo(36000);
                TestRunner.AssertTrue(rooms.GetOrCreateStore(1).Head < IgnitionMath.HarmThreshold,
                    "chimney roof vent must keep dirty two-hearth room below harm threshold");
            });

            t.RunCase("rooms/one_cell_roof_port_does_not_overshoot", () =>
            {
                var rooms = new RM_RoomExchangeKernel();
                var room = new RoomDescriptor { RoomId = 1, Area = 1 };
                room.OpenPorts.Add(new RoomPort(new Cell2(1, 0), 1.0, exchangesFromRoof: true));

                rooms.ExchangeRoom(room, 0.0, _ => 1.0, (_, requested) => requested);

                TestRunner.AssertNear(0.20 * 0.9996, rooms.GetOrCreateStore(1).Roof, 1e-9,
                    "roof density reaches the outside target before decay");
            });

            // Calm-air pocket lane (live pass 2 dn_calm_air, sc_breathing lane 0: four colonists in and beside the smoke
            // bank died at a harm far above the bank's own ~0.4-0.9 while colonists roofed cells around it; lane 4, same bank
            // and no roofs, stayed alive). Air.BuildPockets makes each connected roofed component of an outdoor
            // (under-75%-roofed) lane a pocket whose ports are its unroofed walkable neighbours; RunPocketLane builds the same
            // descriptors by the same flood fill. Bars, each over every step and every pocket:
            //  - smoke is conserved: no step adds more than its sources emitted (limit 1e-9);
            //  - the far end (x 28, 17 cells past the bank) stays under 0.05 head density;
            //  - a pocket with no source inside never reads above the highest of its own head, its own floor and
            //    0.2 x the outdoor density at its ports before the step (0.2 is the kernel's own outside-to-room target,
            //    RM_RoomExchangeKernel.ExchangeRoom): a passive roof cannot concentrate the smoke around it (limit 1e-9).
            bool LaneBank(int x, int z) => x >= 5 && x <= 11 && z >= 1 && z <= 5;
            var rng30 = new Random(29096);   // the live run's seed; ~30% roofed = the live 44 of 145 lane cells
            var random30 = new HashSet<int>();
            for (int z = 1; z <= 5; z++) for (int x = 1; x <= 29; x++) if (rng30.NextDouble() < 0.30) random30.Add(z * 100 + x);
            foreach (var lc in new[]
            {
                new { Name = "control_no_roofs", Roof = (Func<int, int, bool>)((x, z) => false), Vent = 1.0f, Ticks = 8000 },
                new { Name = "checkerboard_beyond_bank", Roof = (Func<int, int, bool>)((x, z) => (x + z) % 2 == 0 && !LaneBank(x, z)), Vent = 1.0f, Ticks = 8000 },
                new { Name = "checkerboard_over_bank", Roof = (Func<int, int, bool>)((x, z) => (x + z) % 2 == 0), Vent = 1.0f, Ticks = 8000 },
                new { Name = "checkerboard_over_bank_vent3", Roof = (Func<int, int, bool>)((x, z) => (x + z) % 2 == 0), Vent = 3.0f, Ticks = 8000 },
                new { Name = "random30_seed29096", Roof = (Func<int, int, bool>)((x, z) => random30.Contains(z * 100 + x)), Vent = 1.0f, Ticks = 8000 },
                new { Name = "strips_z2_z4", Roof = (Func<int, int, bool>)((x, z) => z == 2 || z == 4), Vent = 1.0f, Ticks = 8000 },
                new { Name = "checkerboard_over_bank_36000", Roof = (Func<int, int, bool>)((x, z) => (x + z) % 2 == 0), Vent = 1.0f, Ticks = 36000 },
                new { Name = "random30_36000", Roof = (Func<int, int, bool>)((x, z) => random30.Contains(z * 100 + x)), Vent = 1.0f, Ticks = 36000 },
            })
            {
                t.RunCase("rooms/calm_pocket_lane_" + lc.Name, () =>
                {
                    PocketLaneResult r = RunPocketLane(lc.Roof, lc.Vent, lc.Ticks);
                    Console.WriteLine($"  pocket_lane {lc.Name}: pockets={r.Pockets} steps={r.Steps} cells_read={r.CellsRead} "
                        + $"worst_mass_gain={r.WorstGain:G4} (limit 1e-9) total_end={r.TotalEnd:F3} emitted={r.Emitted:F1} "
                        + $"far_x28_worst={r.FarWorst:F4} at tick {r.FarWorstTick} (limit 0.05) bank_outdoor={r.BankOutdoor:F3} "
                        + $"pocket_head_worst={r.PocketWorst:F3} at ({r.PocketWorstX},{r.PocketWorstZ}) "
                        + $"passive_excess_worst={r.PassiveExcess:G4} at tick {r.PassiveExcessTick} (limit 1e-9) passive_reads={r.PassiveReads}");
                    TestRunner.AssertTrue(r.WorstGain <= 1e-9, $"smoke not conserved: a step added {r.WorstGain:G6} beyond its sources");
                    TestRunner.AssertTrue(r.TotalEnd <= r.Emitted + 1e-9, $"lane holds {r.TotalEnd:F3} > emitted {r.Emitted:F3}");
                    TestRunner.AssertTrue(r.FarWorst < 0.05, $"far end x28 head {r.FarWorst:F4} at tick {r.FarWorstTick} >= 0.05");
                    TestRunner.AssertTrue(r.PassiveExcess <= 1e-9,
                        $"a source-free pocket read {r.PassiveExcess:G6} above its own head, floor and 0.2 x its ports' outdoor density (tick {r.PassiveExcessTick})");
                });
            }
        }

        private sealed class PocketLaneResult
        {
            public int Pockets, Steps, CellsRead, FarWorstTick, PocketWorstX, PocketWorstZ, PassiveExcessTick, PassiveReads;
            public double WorstGain = double.NegativeInfinity, TotalEnd, Emitted, FarWorst, BankOutdoor, PocketWorst;
            public double PassiveExcess = double.NegativeInfinity;
        }

        /// <summary>The sc_breathing lane 0 layout offline: granite walls x 0 / 30, z 0 / 6; a 7x5 SmokeField bank x 5..11,
        /// z 1..5 at 1.2 per air step (RM_IgnitionFixture_SmokeField amount); calm air; the roofed lane cells given by
        /// <paramref name="roofed"/>, grouped into pockets exactly as Air.BuildPockets groups them (flood fill in cell-index
        /// order, id -(first index + 1), ports the distinct unroofed walkable neighbours N/E/S/W, share 1, no port: no pocket).</summary>
        private static PocketLaneResult RunPocketLane(Func<int, int, bool> roofed, float vent, int ticks)
        {
            const int W = 40, X0 = 0, X1 = 30, Z0 = 0, Z1 = 6;
            var map = new FakeMap(W, FuelKind.Bare);
            for (int x = X0; x <= X1; x++) { map.SetFuel(new Cell2(x, Z0), FuelKind.Stone); map.SetFuel(new Cell2(x, Z1), FuelKind.Stone); }
            for (int z = Z0; z <= Z1; z++) { map.SetFuel(new Cell2(X0, z), FuelKind.Stone); map.SetFuel(new Cell2(X1, z), FuelKind.Stone); }
            bool Bank(int x, int z) => x >= 5 && x <= 11 && z >= 1 && z <= 5;
            bool Roofed(int x, int z) => x > X0 && x < X1 && z > Z0 && z < Z1 && roofed(x, z);
            var descs = new List<RoomDescriptor>();
            var pocketAt = new Dictionary<Cell2, RoomDescriptor>();
            var sourced = new HashSet<int>();
            var dirs = new[] { new Cell2(0, 1), new Cell2(1, 0), new Cell2(0, -1), new Cell2(-1, 0) };   // GenAdj.CardinalDirections
            var seen = new HashSet<Cell2>();
            for (int z0 = Z0; z0 <= Z1; z0++)
                for (int x0 = X0; x0 <= X1; x0++)
                {
                    var start = new Cell2(x0, z0);
                    if (!Roofed(x0, z0) || seen.Contains(start)) continue;
                    var cells = new List<Cell2>();
                    var set = new HashSet<Cell2> { start };
                    seen.Add(start);
                    var queue = new Queue<Cell2>();
                    queue.Enqueue(start);
                    while (queue.Count > 0)
                    {
                        Cell2 c = queue.Dequeue();
                        cells.Add(c);
                        foreach (Cell2 dv in dirs)
                        {
                            var n = new Cell2(c.X + dv.X, c.Y + dv.Y);
                            if (seen.Contains(n) || !Roofed(n.X, n.Y)) continue;
                            seen.Add(n); set.Add(n); queue.Enqueue(n);
                        }
                    }
                    var d = new RoomDescriptor { RoomId = -(z0 * W + x0 + 1), Area = cells.Count, ContainsCell = c => set.Contains(c) };
                    var seenPort = new HashSet<Cell2>();
                    foreach (Cell2 c in cells)
                        foreach (Cell2 dv in dirs)
                        {
                            var n = new Cell2(c.X + dv.X, c.Y + dv.Y);
                            if (set.Contains(n) || Roofed(n.X, n.Y) || map.BlocksAir(n)) continue;
                            if (seenPort.Add(n)) d.OpenPorts.Add(new RoomPort(n, 1.0, false));
                        }
                    if (d.OpenPorts.Count == 0) continue;
                    descs.Add(d);
                    foreach (Cell2 c in cells) { pocketAt[c] = d; if (Bank(c.X, c.Y)) sourced.Add(d.RoomId); }
                }
            var settings = RM_IgnitionSettingsData.ShippedDefaults();
            settings.VentilationScale = vent;
            var plumes = new RM_PlumeKernel();
            var rooms = new RM_RoomExchangeKernel();
            var calm = new WindSample(0.0, 0.0);
            var r = new PocketLaneResult { Pockets = descs.Count };
            double Total()
            {
                double m = 0.0;
                foreach (SmokePuff p in plumes.Puffs) m += p.Mass;
                foreach (RoomDescriptor d in descs)
                    if (rooms.TryGetStore(d.RoomId, out RoomSmokeStore s)) m += (s.Floor + s.Head + s.Roof) * d.Area / 6.0;
                return m;
            }
            double prev = 0.0;
            var bound = new Dictionary<int, double>();
            for (int tick = IgnitionMath.AirStepTicks; tick <= ticks; tick += IgnitionMath.AirStepTicks)
            {
                bound.Clear();
                foreach (RoomDescriptor d in descs)
                {
                    if (sourced.Contains(d.RoomId)) continue;
                    double b = 0.0;
                    if (rooms.TryGetStore(d.RoomId, out RoomSmokeStore s0)) b = Math.Max(s0.Head, s0.Floor);
                    foreach (RoomPort p in d.OpenPorts) b = Math.Max(b, 0.20 * plumes.OutdoorDensity(p.OutsideCell));
                    bound[d.RoomId] = b;
                }
                var em = new List<SmokeEmission>();
                double stepEmit = 0.0;
                for (int z = 1; z <= 5; z++)
                    for (int x = 5; x <= 11; x++) { em.Add(new SmokeEmission(new Cell2(x, z), 1.2 / 35.0, SmokeMaterialKind.OrdinaryFire)); stepEmit += 1.2 / 35.0; }
                rooms.StepWithPlumes(map, tick, calm, descs, em, plumes, settings);
                r.Steps++;
                r.Emitted += stepEmit;
                double now = Total();
                r.WorstGain = Math.Max(r.WorstGain, now - prev - stepEmit);
                prev = now;
                foreach (KeyValuePair<int, double> kv in bound)
                {
                    double h = rooms.TryGetStore(kv.Key, out RoomSmokeStore s1) ? s1.Head : 0.0;
                    r.PassiveReads++;
                    if (h - kv.Value > r.PassiveExcess) { r.PassiveExcess = h - kv.Value; r.PassiveExcessTick = tick; }
                }
                for (int z = 1; z <= 5; z++)
                    for (int x = 1; x <= 29; x++)
                    {
                        var c = new Cell2(x, z);
                        double head;
                        if (pocketAt.TryGetValue(c, out RoomDescriptor pd))
                        {
                            head = rooms.TryGetStore(pd.RoomId, out RoomSmokeStore s) ? s.Head : 0.0;
                            if (head > r.PocketWorst) { r.PocketWorst = head; r.PocketWorstX = x; r.PocketWorstZ = z; }
                        }
                        else head = plumes.OutdoorDensityAndMaterial(c, out _, out _, map.BlocksAir);
                        r.CellsRead++;
                        if (x == 28 && head > r.FarWorst) { r.FarWorst = head; r.FarWorstTick = tick; }
                    }
                r.BankOutdoor = plumes.OutdoorDensity(new Cell2(8, 3));
            }
            if (r.PassiveReads == 0) r.PassiveExcess = 0.0;
            r.TotalEnd = prev;
            return r;
        }

        // =====================================================================
        // 6. CONTRACT INVARIANTS (Blast dedup, Breathing warning, Hot wall, Black)
        // =====================================================================
        public static void RunContractsSuite(TestRunner t)
        {
            t.RunCase("gas/saturated_corridor_is_order_independent", () =>
            {
                int[] densities = { 255, 255, 0 };
                var forward = RM_GasDriftRule.Step(new[] { 0, 1 }, i => densities[i], _ => new Vec2(1, 0), _ => true, 3, 1, 1);
                var reverse = RM_GasDriftRule.Step(new[] { 1, 0 }, i => densities[i], _ => new Vec2(1, 0), _ => true, 3, 1, 1);
                for (int i = 0; i < 3; i++) TestRunner.AssertEqual(forward[i], reverse[i], $"same density at cell {i}");
                TestRunner.AssertEqual(92, forward[2], "gas reaches outlet");
                TestRunner.AssertEqual(510, forward[0] + forward[1] + forward[2], "gas conserved");
            });
            t.RunCase("contracts/blast_deduplication_across_reload", () =>
            {
                var dedup = new RM_BlastDeduplicator();
                TestRunner.AssertTrue(dedup.TryAccept("blast:1001"), "first receipt accepted");
                TestRunner.AssertTrue(!dedup.TryAccept("blast:1001"), "duplicate rejected");

                var saved = dedup.SaveState();
                var reloaded = new RM_BlastDeduplicator();
                reloaded.LoadState(saved);
                TestRunner.AssertTrue(!reloaded.TryAccept("blast:1001"), "replayed ID after reload rejected");
                TestRunner.AssertTrue(reloaded.TryAccept("blast:1002"), "fresh ID after reload accepted");
                TestRunner.AssertTrue(!reloaded.TryAccept(""), "empty ID rejected");
            });

            t.RunCase("contracts/breathing_warning_before_collapse_and_gear_isolation", () =>
            {
                var unprotected = new BreathingEpisodeState();
                var masked = new BreathingEpisodeState();
                var gogglesOnly = new BreathingEpisodeState();
                var lungless = new BreathingEpisodeState();
                var blindSmokePawn = new BreathingEpisodeState();

                bool warnedBeforeCollapse = false;
                for (int step = 0; step < 30; step++)
                {
                    bool w = RM_BreathingKernel.StepPawn(ref unprotected, 0.30, 1.0, hasLungs: true, maskProtection: 0.0, eyeProtection: 0.0, isVanillaHarmlessBlindSmoke: false);
                    if (w && unprotected.LungDose < RM_BreathingKernel.CollapseThreshold)
                        warnedBeforeCollapse = true;
                    RM_BreathingKernel.StepPawn(ref masked, 0.30, 1.0, hasLungs: true, maskProtection: 0.75, eyeProtection: 0.0, isVanillaHarmlessBlindSmoke: false);
                    RM_BreathingKernel.StepPawn(ref gogglesOnly, 0.30, 1.0, hasLungs: true, maskProtection: 0.0, eyeProtection: 1.0, isVanillaHarmlessBlindSmoke: false);
                    RM_BreathingKernel.StepPawn(ref lungless, 0.30, 1.0, hasLungs: false, maskProtection: 0.0, eyeProtection: 0.0, isVanillaHarmlessBlindSmoke: false);
                    RM_BreathingKernel.StepPawn(ref blindSmokePawn, 0.30, 1.0, hasLungs: true, maskProtection: 0.0, eyeProtection: 0.0, isVanillaHarmlessBlindSmoke: true);
                }

                TestRunner.AssertTrue(warnedBeforeCollapse, "warning must fire before collapse");
                TestRunner.AssertEqual(1, unprotected.WarningsIssued, "latched episode emits exactly one warning");
                TestRunner.AssertTrue(masked.LungDose < unprotected.LungDose, "mask must reduce lung dose");
                TestRunner.AssertNear(0.0, gogglesOnly.EyeIrritation, 1e-12, "goggles protect eyes");
                TestRunner.AssertNear(unprotected.LungDose, gogglesOnly.LungDose, 1e-12, "goggles alone do not protect lungs");
                TestRunner.AssertNear(0.0, lungless.LungDose, 1e-12, "lungless pawn takes zero lung dose");
                TestRunner.AssertNear(0.0, blindSmokePawn.LungDose, 1e-12, "vanilla harmless BlindSmoke adds zero lung dose");

                // Recovery in clean air clears latch so an independent new episode can warn again
                for (int step = 0; step < 50; step++)
                    RM_BreathingKernel.StepPawn(ref unprotected, 0.0, 0.0, hasLungs: true, maskProtection: 0.0, eyeProtection: 0.0, isVanillaHarmlessBlindSmoke: false);
                TestRunner.AssertTrue(!unprotected.WarningLatched, "clean air recovery clears warning latch");
            });

            t.RunCase("contracts/hot_wall_bounded_conduction_and_cooling", () =>
            {
                var wall = new HotWallState { FarFaceHeat = 0.0, AirSealed = true };
                for (int i = 0; i < 40; i++)
                    RM_HotWallKernel.StepWall(ref wall, nearSideFireHeat: 60.0, conductivity: 0.24);

                TestRunner.AssertTrue(wall.AirSealed, "intact wall stays air-sealed");
                TestRunner.AssertTrue(wall.FarFaceHeat >= RM_HotWallKernel.IgnitionHeatThreshold && wall.FarFaceHeat <= RM_HotWallKernel.MaxWallHeat, "bounded hot face");
                TestRunner.AssertTrue(RM_HotWallKernel.CanIgniteTouchingFuel(wall, 1.0, distanceCells: 1), "touching fuel can ignite");
                TestRunner.AssertTrue(!RM_HotWallKernel.CanIgniteTouchingFuel(wall, 1.0, distanceCells: 2), "distant fuel stays safe");

                for (int i = 0; i < 50; i++)
                    RM_HotWallKernel.StepWall(ref wall, nearSideFireHeat: 0.0, conductivity: 0.24);
                TestRunner.AssertTrue(!RM_HotWallKernel.CanIgniteTouchingFuel(wall, 1.0, distanceCells: 1), "cooled wall stops igniting");
            });

            t.RunCase("contracts/black_is_safe_conditions", () =>
            {
                TestRunner.AssertTrue(RM_BlackSafetyKernel.IsSafeBlackCell(FuelKind.Burned, false, 0.05, 0.01, true), "cooled breathable reachable black is safe");
                TestRunner.AssertTrue(!RM_BlackSafetyKernel.IsSafeBlackCell(FuelKind.Burned, true, 0.05, 0.01, true), "burning scar is unsafe");
                TestRunner.AssertTrue(!RM_BlackSafetyKernel.IsSafeBlackCell(FuelKind.Burned, false, 0.50, 0.01, true), "hot scar is unsafe");
                TestRunner.AssertTrue(!RM_BlackSafetyKernel.IsSafeBlackCell(FuelKind.Burned, false, 0.05, 0.25, true), "smoke-invaded black is unsafe");
                TestRunner.AssertTrue(!RM_BlackSafetyKernel.IsSafeBlackCell(FuelKind.Burned, false, 0.05, 0.01, false), "unreachable black is unsafe");
                TestRunner.AssertTrue(!RM_BlackSafetyKernel.IsSafeBlackCell(FuelKind.Dry, false, 0.0, 0.0, true), "unburned grass is not black");
            });
        }

        // =====================================================================
        // 7. MOD SETTINGS DEFAULTS & ALL-TOGGLES-OFF SAFETY
        // =====================================================================
        public static void RunSettingsSuite(TestRunner t)
        {
            t.RunCase("settings/defaults_all_on_and_all_off_clean_noop", () =>
            {
                RM_IgnitionSettingsData defaults = RM_IgnitionSettingsData.ShippedDefaults();
                TestRunner.AssertTrue(defaults.WindEnabled, "WindEnabled default ON");
                TestRunner.AssertTrue(defaults.MovingFireEnabled, "MovingFireEnabled default ON");
                TestRunner.AssertTrue(defaults.FireWeatherEnabled, "FireWeatherEnabled default ON");
                TestRunner.AssertTrue(defaults.FireOrdersEnabled, "FireOrdersEnabled default ON");
                TestRunner.AssertTrue(defaults.HotWallsEnabled, "HotWallsEnabled default ON");
                TestRunner.AssertTrue(defaults.SmokeAndVentilationEnabled, "SmokeAndVentilationEnabled default ON");
                TestRunner.AssertTrue(defaults.BreathingAndEyesEnabled, "BreathingAndEyesEnabled default ON");
                TestRunner.AssertTrue(defaults.SmokeCoverEnabled, "SmokeCoverEnabled default ON");
                TestRunner.AssertTrue(defaults.GasDriftAndFansEnabled, "GasDriftAndFansEnabled default ON");
                TestRunner.AssertTrue(defaults.BlastAftermathEnabled, "BlastAftermathEnabled default ON");
                TestRunner.AssertTrue(defaults.AshEnabled, "AshEnabled default ON");
                TestRunner.AssertTrue(defaults.RedSunEnabled, "RedSunEnabled default ON");
                TestRunner.AssertTrue(defaults.ShimmerEnabled, "ShimmerEnabled default ON");
                TestRunner.AssertTrue(defaults.SootEnabled, "SootEnabled default ON");
                TestRunner.AssertTrue(defaults.AshStormEnabled, "AshStormEnabled default ON");
                TestRunner.AssertTrue(defaults.FoamPathEnabled, "FoamPathEnabled default ON");
                TestRunner.AssertTrue(defaults.FireSenseEnabled, "FireSenseEnabled default ON");
                TestRunner.AssertTrue(defaults.MealBeforeFireDutyEnabled, "MealBeforeFireDutyEnabled default ON");
                TestRunner.AssertTrue(defaults.IncomingFiresEnabled, "IncomingFiresEnabled default ON");
                TestRunner.AssertTrue(defaults.FireStartMarkEnabled, "FireStartMarkEnabled default ON");
                TestRunner.AssertNear(1.0, defaults.FirePace, 1e-6, "FirePace default 1.0");

                RM_IgnitionSettingsData allOff = RM_IgnitionSettingsData.AllOff();
                TestRunner.AssertTrue(!allOff.AnyFeatureEnabled(), "AllOff must disable every toggle");

                // 1. Wind kernel with AllOff: neutral fallback, no drift, no local fan/inflow forcing
                var wind = new RM_WindKernel(101UL, 202UL, phaseBias: 1.2, phaseGust: 0.9, phaseLull: 0.4);
                wind.RegisterLocalSource(new LocalWindSource("f1", LocalWindSourceKind.Fan, new Cell2(50, 50), 10.0, 8.0, 90.0, true));
                WindSample wsOff = wind.SampleAt(new Cell2(51, 50), 4.0, 15.0, new PrevailingWindSpec(true, 180.0, 0.5), allOff);
                TestRunner.AssertNear(4.0, wsOff.Strength, 1e-9, "AllOff wind keeps raw weather strength");
                TestRunner.AssertNear(15.0, wsOff.BearingDegrees, 1e-9, "AllOff wind keeps raw weather bearing");

                // 2. Fire edge + embers with AllOff: no custom moving-edge spread, no new embers launched, no crash
                var map = FakeMap.CreateBarn(doorOpen: true, hearths: 1);
                var edge = new RM_FireEdgeKernel();
                var embers = new RM_EmberKernel(10011UL);
                var plumes = new RM_PlumeKernel();
                var rooms = new RM_RoomExchangeKernel();
                // Pre-seed residual smoke and an airborne ember to verify safe residual clearing with AllOff
                plumes.Puffs.Add(new SmokePuff(50, 50, 0.5, 0.8));
                plumes.RebuildIndex();
                rooms.GetOrCreateStore(1).Head = 0.25;
                var sim = new FakeSimulation(map, edge, embers, plumes, rooms, _ => new WindSample(14.0, 0.0), allOff);
                sim.Light(new Cell2(20, 20), 1.35);
                int ignitedBefore = edge.Ignited.Count;
                var target = new Cell2(40, 40);
                map.SetFuel(target, FuelKind.Dry);
                embers.AddFlight(new EmberFlight
                {
                    Serial = 1, Source = target, LandsTick = IgnitionMath.StepTicks, Heat = 1.0,
                });
                var landings = new List<EmberLanding>();
                sim.AdvanceTo(1200, onLanding: landings.Add, ignitionChanceOverride: (_, __) => 1.0);

                TestRunner.AssertEqual(1, landings.Count, "AllOff clears the existing flight once");
                TestRunner.AssertEqual(target, landings[0].Target, "flight touches down on the dry fuel");
                TestRunner.AssertTrue(!landings[0].Lit, "AllOff touchdown cannot ignite");
                TestRunner.AssertEqual(ignitedBefore, edge.Ignited.Count, "AllOff must not advance custom moving edge");
                TestRunner.AssertEqual(0, embers.Flights.Count, "AllOff must launch zero new embers");
                TestRunner.AssertEqual(0, embers.Spots.Count, "AllOff must ignite zero ember spots");
                TestRunner.AssertTrue(plumes.OutdoorDensity(new Cell2(50, 50)) < 0.01, "AllOff clears residual plumes and emits none");
                TestRunner.AssertTrue(rooms.GetOrCreateStore(1).Head < 0.15, "AllOff decays residual indoor smoke");

                // 3. Blast dedup, Breathing, HotWall with AllOff: clean no-op & residual clearing
                var dedup = new RM_BlastDeduplicator();
                TestRunner.AssertTrue(!dedup.TryAccept("blast:999", allOff), "AllOff ignores blast aftermath");

                var breath = new BreathingEpisodeState { LungDose = 0.4, EyeIrritation = 0.5, WarningLatched = true };
                bool warned = RM_BreathingKernel.StepPawn(ref breath, 0.8, 1.0, true, 0.0, 0.0, false, allOff);
                TestRunner.AssertTrue(!warned && breath.LungDose < 0.4 && breath.EyeIrritation < 0.5, "AllOff clears breathing residuals without warning");

                var wall = new HotWallState { FarFaceHeat = 80.0, AirSealed = true };
                RM_HotWallKernel.StepWall(ref wall, 100.0, 0.24, allOff);
                TestRunner.AssertTrue(wall.FarFaceHeat < 80.0, "AllOff cools hot wall");
                TestRunner.AssertTrue(!RM_HotWallKernel.CanIgniteTouchingFuel(wall, 1.0, 1, allOff), "AllOff blocks hot wall ignition");
            });
        }
    }
}
