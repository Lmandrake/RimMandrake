// Offline tests of the ash storm rule (Ignition 0.2.0, bar ash_storm): "During an ash storm the player watches wind-driven
// ash cross the map and bury open paths and loose supplies while roofed ground stays clear, and sweeps the paths and the
// supplies clear after it." The storm is a rule, not a weather: a map-wide ash fall (a weather that declares its ash, or a
// declared fall) in a hard wind. The game side (Game/HeatAshSky.cs) emits each map-wide fall through
// RM_AshStormKernel.EmitFall, steps RM_AshKernel as for any ash, buries the cells it reports, and draws the storm's sheets
// RM_AshStormKernel.Sheets gives. Each decision tested here is the shipped one. Range: wind 0 to a gale in eight
// directions, amount 0.5 to 2, a 100 x 100 map with a roofed shed, rain and dry, settings on and off.
using System;
using System.Collections.Generic;

namespace RimMandrake.Ignition.SelfTest
{
    internal static class AshStormTests
    {
        private const int W = 100, H = 100;
        /// <summary>A roofed shed in the middle of the map (x 46..53, z 46..53).</summary>
        private static bool Roofed(int x, int z) => x >= 46 && x <= 53 && z >= 46 && z <= 53;
        private static bool Exposed(int x, int z) => !Roofed(x, z);

        /// <summary>Runs a map-wide fall of `amount` for `steps` air steps under a steady wind; returns the steps at which each
        /// cell first reached burial depth.</summary>
        private static Dictionary<int, int> Storm(RM_AshKernel k, float[] d, double amount, WindSample wind, int steps,
                                                  RM_IgnitionSettingsData s, double rain = 0, int stepBase = 0)
        {
            var buriedAt = new Dictionary<int, int>();
            for (int i = 0; i < steps; i++)
            {
                RM_AshStormKernel.EmitFall(k, W, H, amount, wind.Strength, s, stepBase + i);
                foreach (int c in k.Step(d, Exposed, (x, y) => wind, s.AshEnabled, rain))
                    if (!buriedAt.ContainsKey(c)) buriedAt[c] = i + 1;
            }
            return buriedAt;
        }

        /// <summary>An open path near the map's middle, 35 cells or more from every edge (a gale carries most of its ash about
        /// 26 cells before it lands, so a storm strips the upwind edge strip of a map) and clear of the shed (z 38, x 40..59).</summary>
        private static IEnumerable<int> Path()
        {
            for (int x = 40; x < 60; x++) yield return 38 * W + x;
        }

        private static WindSample Wind(double strength, double bearing) => new WindSample(strength, bearing);

        /// <summary>The same storm on a `w` x `h` map with every cell open: the cells Step reported crossing burial depth
        /// (the game buries each one's loose stacks: HeatAshSky.TickAsh BuryAt), with the step each first crossed.</summary>
        private static Dictionary<int, int> OpenStorm(int w, int h, float[] d, double amount, WindSample wind, int steps,
                                                      RM_IgnitionSettingsData s)
        {
            var k = new RM_AshKernel(w, h);
            var buriedAt = new Dictionary<int, int>();
            for (int i = 0; i < steps; i++)
            {
                RM_AshStormKernel.EmitFall(k, w, h, amount, wind.Strength, s, i);
                foreach (int c in k.Step(d, (x, z) => true, (x, z) => wind, s.AshEnabled, 0))
                    if (!buriedAt.ContainsKey(c)) buriedAt[c] = i + 1;
            }
            return buriedAt;
        }

        /// <summary>The cells within `strip` cells of the upwind edge (or edges, in a diagonal wind) of a `w` x `h` map for
        /// a wind toward `bearing` degrees.</summary>
        private static IEnumerable<int> UpwindStrip(int w, int h, double bearing, int strip)
        {
            double vx = Math.Cos(bearing * Math.PI / 180.0), vz = Math.Sin(bearing * Math.PI / 180.0);
            for (int z = 0; z < h; z++)
                for (int x = 0; x < w; x++)
                    if ((vx > 0.1 && x < strip) || (vx < -0.1 && x >= w - strip) || (vz > 0.1 && z < strip) || (vz < -0.1 && z >= h - strip))
                        yield return z * w + x;
        }

        public static void Run(TestRunner t)
        {
            var on = new RM_IgnitionSettingsData();
            t.RunCase("ash_storm/a_hard_wind_makes_the_fall_a_storm", () =>
            {
                TestRunner.AssertTrue(!RM_AshStormKernel.IsStorm(true, RM_WindLevels.Ordinary, on), "an ash fall in ordinary wind is no storm");
                TestRunner.AssertTrue(RM_AshStormKernel.IsStorm(true, RM_AshStormKernel.HardWind, on), "an ash fall in a hard wind is a storm");
                TestRunner.AssertTrue(!RM_AshStormKernel.IsStorm(false, RM_WindLevels.Gale, on), "a gale with no ash fall is no storm");
                TestRunner.AssertTrue(!RM_AshStormKernel.IsStorm(true, RM_WindLevels.Gale, new RM_IgnitionSettingsData { AshStormEnabled = false }), "Ash storm off: no storm");
                TestRunner.AssertTrue(!RM_AshStormKernel.IsStorm(true, RM_WindLevels.Gale, new RM_IgnitionSettingsData { AshEnabled = false }), "Ash off: no storm");
            });
            t.RunCase("ash_storm/buries_open_paths_where_calm_only_dusts", () =>
            {
                // one game hour of fall (60 air steps): calm air dusts the path, a storm buries it
                int hour = 3600 / IgnitionMath.AirStepTicks;
                var kc = new RM_AshKernel(W, H); var dc = new float[W * H];
                Storm(kc, dc, 1.0, Wind(0, 0), hour, on);
                int worstBuriedSteps = 0, cases = 0;
                double calmMax = 0;
                foreach (int i in Path()) calmMax = Math.Max(calmMax, dc[i]);
                TestRunner.AssertTrue(calmMax > 0 && calmMax < RM_AshKernel.BuryDepth, $"an hour of fall in calm air only dusts the path (deepest {calmMax:F3}, burial {RM_AshKernel.BuryDepth})");
                foreach (double strength in new[] { RM_AshStormKernel.HardWind, 12.0, RM_WindLevels.Gale })
                    for (int k = 0; k < 8; k++)
                    {
                        cases++;
                        var ks = new RM_AshKernel(W, H); var ds = new float[W * H];
                        Dictionary<int, int> buried = Storm(ks, ds, 1.0, Wind(strength, k * 45.0), 2 * hour, on);
                        int path = 0, late = 0;
                        foreach (int i in Path())
                        {
                            path++;
                            if (!buried.TryGetValue(i, out int at)) { late++; continue; }
                            worstBuriedSteps = Math.Max(worstBuriedSteps, at);
                        }
                        TestRunner.AssertTrue(late == 0, $"wind {strength} toward {k * 45} deg: every open path cell is buried within two hours of storm ({late} of {path} not)");
                    }
                // his words at the Ignition 0.2.0 walk, 2026-12-11: "Rendering the ashfall produced a bunch of ash, but then the
                // ash vanished as quickly as it came. Nothing was ever "buried" just dirtied for awhile." The station asked
                // him to run the storm about twenty seconds at speed 3; the walk map ran 42 to 54 ticks a second in its scene
                // runs (dn_turn_north 13860 ticks in 328 s, dn_ash_storm 6660 in 123 s), so about 900 to 1100 ticks, while
                // the slowest open path took 90 air steps (5400 ticks) to bury. The danger guarded: a player who watches a storm
                // for as long as the walk asks sees only a dusting. Limit: one game hour (2500 ticks, 42 air steps), the storm's
                // design (RM_AshStormKernel.StormLoft), about 50 seconds at speed 3 on the walk map: inside the minute the
                // station now asks for.
                int watch = (int)Math.Ceiling(2500.0 / IgnitionMath.AirStepTicks);
                TestRunner.AssertTrue(worstBuriedSteps <= 2 * hour, $"storm burial within two game hours (slowest {worstBuriedSteps} steps)");
                Console.WriteLine($"  ash_storm/buries_open_paths: {cases} storms, calm hour deepest {calmMax:F3} (burial {RM_AshKernel.BuryDepth}), slowest storm burial {worstBuriedSteps} air steps (limit {watch}: one game hour)");
                TestRunner.AssertTrue(worstBuriedSteps <= watch, $"a storm takes {worstBuriedSteps} air steps to bury the slowest open path cell, past one game hour ({watch}): he watches it only dust the path");
            });
            t.RunCase("ash_storm/roofed_ground_stays_clear", () =>
            {
                var k = new RM_AshKernel(W, H); var d = new float[W * H];
                Dictionary<int, int> buried = Storm(k, d, 2.0, Wind(RM_WindLevels.Gale, 90), 240, on);
                double roofMax = 0;
                for (int z = 46; z <= 53; z++)
                    for (int x = 46; x <= 53; x++) roofMax = Math.Max(roofMax, d[z * W + x]);
                TestRunner.AssertEqual(0.0, roofMax, "no ash under the roof, even in a gale's storm");
                foreach (int c in buried.Keys) TestRunner.AssertTrue(!Roofed(c % W, c / W), "nothing buried under the roof");
                TestRunner.AssertTrue(buried.Count > 0, "the open ground around the shed is buried");
            });
            t.RunCase("ash_storm/wind_drives_the_ash_across_the_map", () =>
            {
                // the storm's sheets head downwind and only a storm draws them
                TestRunner.AssertEqual(0, RM_AshStormKernel.Sheets(false, RM_WindLevels.Gale, 1.0).Count, "no storm, no sheets");
                for (int k = 0; k < 8; k++)
                {
                    double bearing = k * 45.0;
                    double vx = Math.Cos(bearing * Math.PI / 180.0), vz = Math.Sin(bearing * Math.PI / 180.0);
                    List<AshSheet> sheets = RM_AshStormKernel.Sheets(true, RM_AshStormKernel.HardWind, 1.0, vx, vz, 7 + k);
                    TestRunner.AssertTrue(sheets.Count > 0, $"a storm toward {bearing} deg draws sheets");
                    foreach (AshSheet s in sheets)
                    {
                        double dot = s.Vx * vx + s.Vz * vz, speed = Math.Sqrt(s.Vx * s.Vx + s.Vz * s.Vz);
                        TestRunner.AssertTrue(dot > 0.9 * speed, $"toward {bearing} deg: each sheet moves downwind");
                    }
                }
                TestRunner.AssertTrue(RM_AshStormKernel.Sheets(true, RM_WindLevels.Gale, 1.0).Count > RM_AshStormKernel.Sheets(true, RM_AshStormKernel.HardWind, 1.0).Count,
                    "a harder wind draws more sheets");
                // and the ash itself is carried downwind: storm ash lofted at the middle of the map lands well downwind of
                // where it rose, in every direction. (This read the upwind edge taking less ash than the downwind edge, which
                // held only while the upwind edge strip was left bare: judge look LOOK-Ignition-blind_round-1-1851c3.)
                double stormLoft = RM_AshStormKernel.PerStep * RM_AshStormKernel.StormLoft;
                for (int k = 0; k < 8; k++)
                {
                    double bearing = k * 45.0;
                    double ux = Math.Cos(bearing * Math.PI / 180.0), uz = Math.Sin(bearing * Math.PI / 180.0);
                    WindSample gale = Wind(RM_WindLevels.Gale, bearing);
                    var ka = new RM_AshKernel(W, H); var da = new float[W * H];
                    ka.Emit(50, 50, stormLoft);
                    for (int i = 0; i < 40; i++) ka.Step(da, (x, z) => true, (x, z) => gale, true, 0);
                    double sum = 0, cx = 0, cz = 0;
                    for (int i = 0; i < da.Length; i++) { sum += da[i]; cx += da[i] * (i % W); cz += da[i] * (i / W); }
                    double along = (cx / sum - 50) * ux + (cz / sum - 50) * uz;
                    TestRunner.AssertTrue(along > 10.0, $"toward {bearing} deg: the storm carries its ash downwind ({along:F1} cells from where it rose)");
                }
            });
            t.RunCase("ash_storm/light_fall_still_draws_downwind_sheets", () =>
            {
                double wind = RM_AshStormKernel.HardWind;
                bool storm = RM_AshStormKernel.IsStorm(true, wind, on);
                List<AshSheet> sheets = RM_AshStormKernel.Sheets(storm, wind, 0.1, 0.0, 1.0, 7);
                TestRunner.AssertTrue(sheets.Count > 0, "a light fall at hard wind still draws storm sheets");
                foreach (AshSheet sheet in sheets)
                    TestRunner.AssertTrue(sheet.Vz > 0, "the light storm sheets move downwind");
            });
            t.RunCase("ash_storm/survives_save_load_mid_storm", () =>
            {
                var a = new RM_AshKernel(W, H); var da = new float[W * H];
                WindSample gale = Wind(RM_WindLevels.Gale, 30);
                Storm(a, da, 1.0, gale, 40, on);
                var b = new RM_AshKernel(W, H); var db = (float[])da.Clone();
                b.LoadState(a.SaveState());
                b.RebuildCells(db);
                Dictionary<int, int> ba = Storm(a, da, 1.0, gale, 40, on, 0, 40), bb = Storm(b, db, 1.0, gale, 40, on, 0, 40);
                for (int i = 0; i < da.Length; i++) TestRunner.AssertNear(da[i], db[i], 1e-6, $"cell {i} the same after a reload");
                TestRunner.AssertEqual(ba.Count, bb.Count, "the same cells bury after a reload");
            });
            t.RunCase("ash_storm/sweeping_clears_the_paths_and_the_supplies", () =>
            {
                var k = new RM_AshKernel(W, H); var d = new float[W * H];
                Dictionary<int, int> buried = Storm(k, d, 1.0, Wind(RM_WindLevels.Gale, 0), 120, on);
                int cleared = 0;
                foreach (int i in Path())
                {
                    TestRunner.AssertTrue(buried.ContainsKey(i), "the path was buried");
                    TestRunner.AssertTrue(k.Sweep(d, i % W, i / W) >= RM_AshKernel.BuryDepth, "a sweep takes the deep ash off");
                    TestRunner.AssertTrue(RM_AshKernel.ShouldReveal(d[i]), "the buried supplies show again");
                    cleared++;
                }
                Console.WriteLine($"  ash_storm/sweeping: {cleared} path cells swept clear and revealed");
            });
            // Which supplies the storm buries (Game/HeatAshSky.cs BuryAt asks IsBurialCandidate for each thing on a cell that
            // just reached burial depth). Judge look LOOK-Ignition-blind_round-1 (sealed refusal ash_storm): with the rule
            // planted to bury nothing, this suite passed; selftest_ash_storm_burial_pinned.py plants four faults.
            t.RunCase("ash_storm/buries_loose_supplies_only", () =>
            {
                var k = new RM_AshKernel(W, H); var d = new float[W * H];
                Dictionary<int, int> buried = Storm(k, d, 1.0, Wind(RM_WindLevels.Gale, 0), 120, on);
                int cells = 0;
                foreach (int i in Path())
                {
                    TestRunner.AssertTrue(buried.ContainsKey(i), "the storm buries the open path");
                    bool roofed = Roofed(i % W, i / W);
                    TestRunner.AssertTrue(RM_AshKernel.IsBurialCandidate(true, true, true, false, false, roofed),
                        $"a loose stack on the buried path at ({i % W},{i / W}) goes under the ash");
                    cells++;
                }
                // (spawned, item, haulable, destroyOnDrop, reserved, roofed) -> buried?
                var rows = new (bool, bool, bool, bool, bool, bool, bool, string)[]
                {
                    (true,  true,  true,  false, false, false, true,  "a loose stack in the open"),
                    (true,  true,  true,  false, false, true,  false, "a stack under a roof"),
                    (true,  true,  true,  false, true,  false, false, "a stack a pawn is carrying off"),
                    (true,  true,  true,  true,  false, false, false, "a thing that vanishes when dropped"),
                    (true,  false, false, false, false, false, false, "a pawn, plant or building"),
                    (true,  false, true,  false, false, false, false, "a haulable thing that is not an item"),
                    (true,  true,  false, false, false, false, false, "an item nobody can haul"),
                    (false, true,  true,  false, false, false, false, "an unspawned thing"),
                };
                foreach (var r in rows)
                    TestRunner.AssertEqual(r.Item7, RM_AshKernel.IsBurialCandidate(r.Item1, r.Item2, r.Item3, r.Item4, r.Item5, r.Item6),
                        $"storm burial of {r.Item8}");
                Console.WriteLine($"  ash_storm/buries_loose_supplies_only: {cells} buried path cells take their loose stacks; {rows.Length} kinds of thing checked");
            });
            t.RunCase("ash_storm/off_falls_as_ordinary_ash", () =>
            {
                var off = new RM_IgnitionSettingsData { AshStormEnabled = false };
                var k1 = new RM_AshKernel(W, H); var d1 = new float[W * H];
                var k2 = new RM_AshKernel(W, H); var d2 = new float[W * H];
                Storm(k1, d1, 1.0, Wind(RM_WindLevels.Gale, 0), 30, off);
                Storm(k2, d2, 1.0, Wind(RM_WindLevels.Ordinary, 0), 30, on);
                double s1 = 0, s2 = 0;
                foreach (float v in d1) s1 += v;
                foreach (float v in d2) s2 += v;
                double r = s1 / Math.Max(1e-9, s2);
                TestRunner.AssertTrue(r > 0.5 && r < 2.0, $"Ash storm off: a gale's fall lays ordinary amounts of ash ({s1:F2} vs {s2:F2})");
                TestRunner.AssertEqual(0, RM_AshStormKernel.Sheets(RM_AshStormKernel.IsStorm(true, RM_WindLevels.Gale, off), RM_WindLevels.Gale, 1.0).Count, "and draws no storm sheets");
                var kOff = new RM_AshKernel(W, H); var dOff = new float[W * H];
                Storm(kOff, dOff, 1.0, Wind(RM_WindLevels.Gale, 0), 30, new RM_IgnitionSettingsData { AshEnabled = false });
                double sOff = 0; foreach (float v in dOff) sOff += v;
                TestRunner.AssertEqual(0.0, sOff, "Ash off: no fall at all");
            });
            // Judge look LOOK-Ignition-blind_round-1-1851c3 (sealed refusal ash_storm): a map-wide fall lofted only over the
            // map, and a parcel drifts DriftPerStrength * wind cells before it settles, with nothing blowing in from beyond the
            // edge. So the cells along the upwind edge never took ash: on 250 x 250 after 600 air steps, columns x 0..1 (gust)
            // and x 0..4 (gale) stayed at depth 0 while the middle lay 3.5 deep, and a stack there was never buried. The bar
            // excepts only roofed ground. Danger guarded: a supply or path on the upwind edge strip that the storm never
            // buries. Limit: the same two game hours in which the storm buries the open path in the map's middle
            // (buries_open_paths_where_calm_only_dusts).
            t.RunCase("ash_storm/buries_the_upwind_edge_strip", () =>
            {
                int hour = 3600 / IgnitionMath.AirStepTicks, limit = 2 * hour, strip = 6, worst = 0, cells = 0;
                foreach ((int w, int h, double[] bearings) in new[] { (W, H, new[] { 0.0, 45.0, 90.0, 135.0, 180.0, 225.0, 270.0, 315.0 }),
                                                                     (250, 250, new[] { 0.0 }) })
                    foreach (double strength in new[] { RM_AshStormKernel.HardWind, RM_WindLevels.Gale })
                        foreach (double bearing in bearings)
                        {
                            var d = new float[w * h];
                            Dictionary<int, int> buried = OpenStorm(w, h, d, 1.0, Wind(strength, bearing), limit, on);
                            int late = 0, first = -1;
                            foreach (int i in UpwindStrip(w, h, bearing, strip))
                            {
                                cells++;
                                if (!buried.TryGetValue(i, out int at)) { late++; if (first < 0) first = i; continue; }
                                worst = Math.Max(worst, at);
                            }
                            TestRunner.AssertTrue(late == 0,
                                $"{w}x{h} wind {strength} toward {bearing} deg: every open cell within {strip} of the upwind edge is buried within two hours of storm ({late} not; first ({(first < 0 ? 0 : first % w)},{(first < 0 ? 0 : first / w)}) depth {(first < 0 ? 0 : d[first]):F3}, burial {RM_AshKernel.BuryDepth})");
                        }
                Console.WriteLine($"  ash_storm/buries_the_upwind_edge_strip: {cells} upwind edge cells buried, slowest {worst} air steps (limit {limit})");
            });
        }
    }
}
