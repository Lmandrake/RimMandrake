// Offline tests of the sky and heat-shimmer rules (bars red_sun: "A player sees the sky and light on water warm toward red
// as smoke thickens and clear as the pall disperses"; shimmer: "A player sees heat shimmer over a sunny hot surface and over
// a hot fire, stove or smelter indoors"). Game/HeatAshSky.cs feeds these kernels the map's smoke, sun and heat; each
// decision tested here is the shipped one.
using System;
using System.Collections.Generic;

namespace RimMandrake.Ignition.SelfTest
{
    internal static class SkyTests
    {
        private const int W = 40, H = 40;

        private static double[] Pall(int cx, int cz, double amount, int r)
        {
            var col = new double[W * H];
            for (int z = cz - r; z <= cz + r; z++)
                for (int x = cx - r; x <= cx + r; x++)
                    if ((x - cx) * (x - cx) + (z - cz) * (z - cz) <= r * r) col[z * W + x] = amount;
            return col;
        }

        /// <summary>The smoke column on a map after `steps` air steps of the real plume kernel (Game/Air.cs TickAir: one
        /// RM_PlumeKernel per layer, stepped every AirStepTicks with the weather wind; the column is the kernel's
        /// OutdoorDensity per cell, as Air.cs WriteAirFields reads it). emit(step) gives that step's emissions.</summary>
        internal static double[] PlumeColumn(int w, int h, Func<int, List<SmokeEmission>> emit, int fromStep, int toStep,
            WindSample wind, RM_PlumeKernel k)
        {
            for (int s = fromStep; s <= toStep; s++)
                k.Step(s * IgnitionMath.AirStepTicks, wind, emit(s));
            var col = new double[w * h];
            for (int z = 0; z < h; z++)
                for (int x = 0; x < w; x++)
                    col[z * w + x] = k.OutdoorDensity(new Cell2(x, z));
            return col;
        }

        /// <summary>Emissions of `perStep` in total spread evenly over a rect (Game/Air.cs: a declared source's amount is
        /// shared by its cells).</summary>
        internal static List<SmokeEmission> RectEmission(int x0, int z0, int w, int h, double perStep, SmokeMaterialKind m)
        {
            var list = new List<SmokeEmission>(w * h);
            if (perStep <= 0) return list;
            double each = perStep / (w * h);
            for (int z = z0; z < z0 + h; z++)
                for (int x = x0; x < x0 + w; x++) list.Add(new SmokeEmission(new Cell2(x, z), each, m));
            return list;
        }

        /// <summary>The staged pall of sc_red_sun (Defs/Fixtures RM_IgnitionFixture_PallScript: a declared Overhead
        /// SmokeSource over PallSide x PallSide cells, none +0..+900, low +900..+2400, high +2400..+4800, none after),
        /// read at the scene's four samples (+600 clear, +2100 mid, +4500 thick, +9000 dispersed) on the dense stage
        /// save's 200 x 200 map in an ordinary wind. Returns the sky redness at each sample.</summary>
        internal const int PallSide = 61;
        internal const int PallLowStart = 900, PallHighStart = 2400, PallEnd = 4800;
        internal const double PallLowAmount = 40.0, PallHighAmount = 150.0;
        internal static double[] StagedPallRedness(double low, double high, int side, out double[] cover, double windStrength = 8.0)
        {
            const int M = 200;
            var k = new RM_PlumeKernel();
            var wind = new WindSample(windStrength, 90.0);
            int x0 = 100 - side / 2, z0 = 100 - side / 2;
            Func<int, List<SmokeEmission>> emit = st =>
            {
                int rel = st * IgnitionMath.AirStepTicks;
                double a = rel < PallLowStart ? 0.0 : rel < PallHighStart ? low : rel < PallEnd ? high : 0.0;
                return RectEmission(x0, z0, side, side, a, SmokeMaterialKind.Tar);
            };
            int[] at = { 600, 2100, 4500, 9000 };
            var red = new double[at.Length];
            cover = new double[at.Length];
            int done = 0;
            var s = new RM_IgnitionSettingsData();
            for (int i = 0; i < at.Length; i++)
            {
                int to = at[i] / IgnitionMath.AirStepTicks;
                double[] col = PlumeColumn(M, M, emit, done + 1, to, wind, k);
                done = to;
                cover[i] = RM_SkyKernel.PallCover(col, M, M);
                red[i] = RM_SkyKernel.MapRedness(col, M, M, s);
            }
            return red;
        }

        /// <summary>A grass fire's local bank (Game/Air.cs CollectFireEmissions: each burning dry-grass cell emits
        /// FuelCatalog Dry smoke 0.28 per air step at head height) after `steps` air steps on a 200 x 200 map.</summary>
        internal static double LocalBankRedness(int fw, int fh, int steps, out double cover, double windStrength = 8.0)
        {
            const int M = 200;
            var k = new RM_PlumeKernel();
            FuelCatalog.TryGetProfile(FuelKind.Dry, out FuelProfile dry);
            Func<int, List<SmokeEmission>> emit = st => RectEmission(60, 100, fw, fh, dry.Smoke * fw * fh, SmokeMaterialKind.Grass);
            double[] col = PlumeColumn(M, M, emit, 1, steps, new WindSample(windStrength, 90.0), k);
            cover = RM_SkyKernel.PallCover(col, M, M);
            return RM_SkyKernel.MapRedness(col, M, M, new RM_IgnitionSettingsData());
        }

        public static void Run(TestRunner t)
        {
            // bar red_sun: "A player sees the sky and light on water warm toward red as smoke thickens and clear as the pall
            // disperses"; plan.md §Red sun: "Sample optical density of the pall along the light path ... Keep map
            // readability". The game has one sky colour per map, so the sky follows the share of the map's sky that the
            // pall covers. A grass fire's own bank leaves the map readable (his early look, 2026-12-04, measured on 1.6: a
            // local bank turned the whole map's sky 98% red and hid the grey smoke in the tint); the staged broad pall of
            // sc_red_sun reads amber-to-red at its thick sample and clears after. Real plume kernel, real sky kernel.
            t.RunCase("sky/a_fire_bank_leaves_the_sky_readable_a_broad_pall_reddens_it", () =>
            {
                const double readable = 0.25;   // Tint: a = 2 x redness, so under 0.25 the light moves less than half the way to amber
                const double warm = 0.50;       // Tint: at 0.5 the light has gone the whole way to amber (red follows)
                double worstLocal = 0.0;
                string worstLine = "";
                // winds: near calm, ordinary, a gale (RM_WindKernel strengths; the sky reads the whole plume however far it runs)
                foreach (double ws in new[] { 2.0, 8.0, 18.0 })
                    foreach ((int fw, int fh) in new[] { (3, 3), (10, 8) })
                        foreach (int steps in new[] { 13, 23, 40, 90 })   // 90 air steps: past the thinning-away of a fire's oldest puffs (RM_PlumeKernel.DiluteFloor), the steady bank
                        {
                            double r = LocalBankRedness(fw, fh, steps, out double cv, ws);
                            Console.WriteLine($"  local_bank {fw}x{fh} wind {ws} after {steps} steps: cover {cv:G3}, redness {r:F3}");
                            if (r > worstLocal) { worstLocal = r; worstLine = $"{fw}x{fh} wind {ws} at {steps} steps"; }
                        }
                // a bigger fire warms the sky more (a grass fire of 400 cells: the smoke thickens, the sky follows)
                double big = LocalBankRedness(20, 20, 23, out double bigCover);
                Console.WriteLine($"  local_bank 20x20 after 23 steps: cover {bigCover:G3}, redness {big:F3} (must exceed the 10x8 bank's)");
                TestRunner.AssertTrue(big > LocalBankRedness(10, 8, 23, out _), "a bigger fire's smoke warms the sky more");
                const double clearTolerance = 0.025; // The tint moves at most 5% of the way to amber.
                double minThickRedness = double.PositiveInfinity;
                string pallLine = "";
                foreach (double ws in new[] { 2.0, 8.0, 18.0 })
                {
                    double[] rw = StagedPallRedness(PallLowAmount, PallHighAmount, PallSide, out double[] cw, ws);
                    Console.WriteLine($"  staged_pall {PallSide}x{PallSide} wind {ws} low {PallLowAmount} high {PallHighAmount}: redness clear {rw[0]:F3} mid {rw[1]:F3} thick {rw[2]:F3} dispersed {rw[3]:F3} (cover {cw[2]:G3} thick)");
                    TestRunner.AssertTrue(rw[0] < rw[1] && rw[1] < rw[2] && rw[3] < rw[2],
                        $"wind {ws}: the sky warms clear < mid < thick and clears after ({rw[0]:F3}, {rw[1]:F3}, {rw[2]:F3}, {rw[3]:F3})");
                    TestRunner.AssertNear(rw[0], rw[3], clearTolerance,
                        $"wind {ws}: the dispersed sky returns to its clear colour");
                    if (rw[2] < minThickRedness) { minThickRedness = rw[2]; pallLine = $"wind {ws}"; }
                }
                Console.WriteLine($"  worst local bank {worstLine}: redness {worstLocal:F3} (limit {readable}); staged thick {minThickRedness:F3} at {pallLine} (limit {warm}); cases 24 banks + 1 big + 3 winds x 4 samples");
                TestRunner.AssertTrue(worstLocal < readable, $"a grass fire's own bank must leave the map readable: {worstLine} reads {worstLocal:F3} (limit {readable})");
                TestRunner.AssertTrue(minThickRedness >= warm, $"the staged broad pall must read warm at its thick sample: {minThickRedness:F3} (limit {warm})");
            });
            // plan.md §Red sun: "Move sunlight ... toward amber then red with density" along the light path; the Conductor's
            // reading of his early look (act ct_000614, 2026-12-04): make the smoke readable and keep a red glow near the
            // fire. The sunlight on the ground under a thick local bank goes amber-to-red; clear ground keeps its colour;
            // no sunlight (roof, shade, night), no tint; red sun off, no tint. Real plume kernel for the bank.
            t.RunCase("sky/sunlight_under_a_thick_bank_glows_red_clear_ground_does_not", () =>
            {
                var on = new RM_IgnitionSettingsData();
                TestRunner.AssertEqual(0.0, RM_SkyKernel.GroundTint(0.0, 0.9, on), "clear air: no tint");
                TestRunner.AssertEqual(0.0, RM_SkyKernel.GroundTint(2.0, 0.0, on), "no sunlight (roof, shade, night): no tint");
                TestRunner.AssertEqual(0.0, RM_SkyKernel.GroundTint(2.0, 0.9, new RM_IgnitionSettingsData { RedSunEnabled = false }), "red sun off: no tint");
                TestRunner.AssertTrue(RM_SkyKernel.GroundTint(0.1, 0.9, on) < RM_SkyKernel.GroundTint(0.6, 0.9, on) &&
                                      RM_SkyKernel.GroundTint(0.6, 0.9, on) <= 1.0, "thicker smoke, redder light, bounded");
                const int M = 200;
                var k = new RM_PlumeKernel();
                FuelCatalog.TryGetProfile(FuelKind.Dry, out FuelProfile dry);
                double[] col = PlumeColumn(M, M, st => RectEmission(60, 100, 10, 8, dry.Smoke * 80, SmokeMaterialKind.Grass), 1, 40,
                    new WindSample(8.0, 90.0), k);
                double atFire = 0.0;
                for (int z = 100; z < 108; z++) for (int x = 60; x < 70; x++) atFire = Math.Max(atFire, RM_SkyKernel.GroundTint(col[z * M + x], 0.9, on));
                double upwind = RM_SkyKernel.GroundTint(col[104 * M + 30], 0.9, on), far = RM_SkyKernel.GroundTint(col[20 * M + 180], 0.9, on);
                Console.WriteLine($"  ground_tint 10x8 bank: at the fire {atFire:F3} (limit >= 0.5), 30 cells off it {upwind:F3}, far {far:F3} (limit 0)");
                TestRunner.AssertTrue(atFire >= 0.5, $"the light under the fire's own bank glows amber-to-red ({atFire:F3}, limit 0.5)");
                TestRunner.AssertEqual(0.0, far, "ground far from any smoke keeps its colour");
                TestRunner.AssertTrue(upwind < 0.05, $"ground well off the bank keeps its colour ({upwind:F3})");
            });
            // The owner disliked smoke cut in straight lines along the cell grid; a blind judge of the drift frames (2026-12-05)
            // saw the reddened ground as "an orange-brown rectangular halo with a stepped outline", steps of 2 to 2.6
            // brightness every cell (one alpha bucket, 0.22/15, over ground at 70). The drawn tint must not step at a cell
            // edge (limit: one byte of vertex colour, 1/255, the draw's own resolution), must keep the tint's total (limit 1%:
            // the midpoint-sampling error, measured) and must keep a broad bank's inside at its value (limit 1e-9).
            t.RunCase("sky/ground_tint_has_no_cell_steps", () =>
            {
                const int M = 200;
                var on = new RM_IgnitionSettingsData();
                var k = new RM_PlumeKernel();
                FuelCatalog.TryGetProfile(FuelKind.Dry, out FuelProfile dry);
                double[] col = PlumeColumn(M, M, st => RectEmission(60, 100, 10, 8, dry.Smoke * 80, SmokeMaterialKind.Grass), 1, 40,
                    new WindSample(8.0, 90.0), k);
                var fields = new List<(string name, Func<int, int, double> u, int x0, int z0, int x1, int z1, double inside, int ix, int iz)>
                {
                    ("plume", (x, z) => x < 0 || z < 0 || x >= M || z >= M ? 0.0 : RM_SkyKernel.GroundTint(col[z * M + x], 0.9, on),
                        40, 80, 200, 130, -1, 0, 0),
                    ("one cell", (x, z) => x == 10 && z == 10 ? 1.0 : 0.0, 6, 6, 15, 15, -1, 0, 0),
                    ("block 0.6", (x, z) => x >= 10 && x < 20 && z >= 10 && z < 18 ? 0.6 : 0.0, 6, 6, 24, 22, 0.6, 15, 14),
                    ("1.0 beside 0.3", (x, z) => z >= 10 && z < 18 && x >= 10 && x < 30 ? (x < 20 ? 1.0 : 0.3) : 0.0, 6, 6, 34, 22, 1.0, 14, 14),
                };
                const double eps = 1e-7;
                const int S = 8, Q = 16;
                double worstJump = 0.0, worstMass = 0.0, worstInside = 0.0;
                string jumpAt = "", massAt = "";
                int edges = 0;
                foreach (var f in fields)
                {
                    for (int z = f.z0; z < f.z1; z++)
                        for (int x = f.x0; x <= f.x1; x++)
                            for (int s = 0; s < S; s++)
                            {
                                double along = z + (s + 0.5) / S;
                                double jx = Math.Abs(RM_SkyKernel.GroundTintDrawn(f.u, x - eps, along) - RM_SkyKernel.GroundTintDrawn(f.u, x + eps, along));
                                double jz = Math.Abs(RM_SkyKernel.GroundTintDrawn(f.u, x + (s + 0.5) / S, z - eps) - RM_SkyKernel.GroundTintDrawn(f.u, x + (s + 0.5) / S, z + eps));
                                edges += 2;
                                if (jx > worstJump) { worstJump = jx; jumpAt = $"{f.name} x-edge {x},{along:F2}"; }
                                if (jz > worstJump) { worstJump = jz; jumpAt = $"{f.name} z-edge {x + (s + 0.5) / S:F2},{z}"; }
                            }
                    double want = 0.0, got = 0.0;
                    for (int z = f.z0 - 2; z < f.z1 + 2; z++)
                        for (int x = f.x0 - 2; x < f.x1 + 2; x++)
                        {
                            want += f.u(x, z);
                            for (int a = 0; a < Q; a++)
                                for (int b = 0; b < Q; b++)
                                    got += RM_SkyKernel.GroundTintDrawn(f.u, x + (a + 0.5) / Q, z + (b + 0.5) / Q) / (Q * Q);
                        }
                    double rel = want > 0 ? Math.Abs(got - want) / want : 0.0;
                    if (rel > worstMass) { worstMass = rel; massAt = $"{f.name} drawn {got:F3} of {want:F3}"; }
                    if (f.inside >= 0)
                        worstInside = Math.Max(worstInside, Math.Abs(RM_SkyKernel.GroundTintDrawn(f.u, f.ix + 0.5, f.iz + 0.5) - f.inside));
                }
                Console.WriteLine($"  ground_tint steps: worst edge jump {worstJump:F4} at {jumpAt} (limit {1.0 / 255:F4}); " +
                                  $"worst total {worstMass:P2} ({massAt}, limit 1%); worst inside {worstInside:E1} (limit 1e-9); " +
                                  $"cases {fields.Count} fields, {edges} edge reads");
                TestRunner.AssertTrue(worstJump <= 1.0 / 255, $"the ground tint steps at a cell edge: {worstJump:F4} at {jumpAt} (limit 1/255)");
                TestRunner.AssertTrue(worstMass <= 0.01, $"the drawn ground tint loses or adds tint: {worstMass:P2} ({massAt})");
                TestRunner.AssertTrue(worstInside <= 1e-9, $"a broad bank's inside is not its value: {worstInside:E1}");
            });
            t.RunCase("sky/shimmer_from_a_hot_wall_face", () =>
            {
                // plan.md §Hot walls: "Show a local heat cue with the shimmer on"; §Heat shimmer: "A hot wall radiates from
                // its hot face". Weak heat shows nothing; a fierce wall shimmers; the switch and the strength apply.
                var on = new RM_IgnitionSettingsData();
                TestRunner.AssertNear(0.0, RM_ShimmerKernel.WallFace(0.0, on), 1e-12, "a cold wall: no shimmer");
                TestRunner.AssertNear(0.0, RM_ShimmerKernel.WallFace(RM_ShimmerKernel.WallCueHeat * 0.9, on), 1e-12, "weak heat: no cue");
                TestRunner.AssertTrue(RM_ShimmerKernel.WallFace(60.0, on) > 0.0, "a fierce wall's face shimmers");
                TestRunner.AssertTrue(RM_ShimmerKernel.WallFace(100.0, on) > RM_ShimmerKernel.WallFace(60.0, on), "hotter shimmers more");
                TestRunner.AssertTrue(RM_ShimmerKernel.WallFace(100.0, on) <= 1.0, "bounded");
                var off = new RM_IgnitionSettingsData { ShimmerEnabled = false };
                TestRunner.AssertNear(0.0, RM_ShimmerKernel.WallFace(100.0, off), 1e-12, "shimmer off: no cue");
                var half = new RM_IgnitionSettingsData { ShimmerStrength = 0.5f };
                TestRunner.AssertNear(0.5 * RM_ShimmerKernel.WallFace(100.0, on), RM_ShimmerKernel.WallFace(100.0, half), 1e-9, "the strength control scales it");
            });
            t.RunCase("sky/one_opaque_cell_covers_only_its_own_share", () =>
            {
                var column = new double[24 * 24];
                column[8 * 24 + 2] = 100.0;
                double one = RM_SkyKernel.PallCover(column, 24, 24);
                TestRunner.AssertTrue(one > 0.0 && one <= 1.0 / (24 * 24) + 1e-12, $"an opaque cell covers at most its own share ({one:G3})");
                column[8 * 24 + 14] = 100.0;
                TestRunner.AssertNear(2.0 * one, RM_SkyKernel.PallCover(column, 24, 24), 1e-12, "two cells cover twice the share");
            });
            t.RunCase("sky/density_grows_with_the_pall_and_falls_after", () =>
            {
                double clear = RM_SkyKernel.PallCover(new double[W * H], W, H);
                double thin = RM_SkyKernel.PallCover(Pall(20, 20, 0.05, 4), W, H);
                double thick = RM_SkyKernel.PallCover(Pall(20, 20, 0.6, 6), W, H);
                double gone = RM_SkyKernel.PallCover(Pall(20, 20, 0.01, 2), W, H);
                TestRunner.AssertEqual(0.0, clear, "clear air has no cover");
                TestRunner.AssertTrue(clear < thin && thin < thick && gone < thick, $"cover orders with the pall ({thin:G3}, {thick:G3}, {gone:G3})");
            });
            t.RunCase("sky/one_wisp_is_not_a_pall", () =>
            {
                var wisp = new double[W * H];
                wisp[20 * W + 20] = 0.6;
                double one = RM_SkyKernel.PallCover(wisp, W, H);
                double pall = RM_SkyKernel.PallCover(Pall(20, 20, 0.6, 6), W, H);
                TestRunner.AssertTrue(one < pall / 10.0, $"a single smoky cell barely reddens the sky ({one:G3} vs {pall:G3})");
            });
            t.RunCase("sky/redness_follows_density_and_clears", () =>
            {
                var s = new RM_IgnitionSettingsData();
                double r0 = RM_SkyKernel.Redness(0.0, s), r1 = RM_SkyKernel.Redness(0.1, s), r2 = RM_SkyKernel.Redness(0.6, s);
                TestRunner.AssertEqual(0.0, r0, "clear air is not red");
                TestRunner.AssertTrue(r0 < r1 && r1 < r2 && r2 <= 1.0, $"redness grows with density ({r1:G3}, {r2:G3})");
                TestRunner.AssertEqual(0.0, RM_SkyKernel.Redness(0.6, new RM_IgnitionSettingsData { RedSunEnabled = false }), "red sun off: no tint");
            });
            t.RunCase("sky/tint_goes_amber_then_red_and_keeps_light", () =>
            {
                RM_SkyKernel.Tint(0.8, 0.85, 1.0, 0.0, out double r0, out double g0, out double b0);
                TestRunner.AssertTrue(r0 == 0.8 && g0 == 0.85 && b0 == 1.0, "no redness keeps the colour");
                RM_SkyKernel.Tint(0.8, 0.85, 1.0, 0.35, out double ra, out double ga, out double ba);
                RM_SkyKernel.Tint(0.8, 0.85, 1.0, 1.0, out double rr, out double gr, out double br);
                TestRunner.AssertTrue(ra > ga && ga > ba, $"part way it is amber ({ra:F2},{ga:F2},{ba:F2})");
                TestRunner.AssertTrue(rr > 2 * gr && rr > 2 * br, $"full is red ({rr:F2},{gr:F2},{br:F2})");
                TestRunner.AssertTrue(rr > 0.5, "the map stays readable: the light keeps its strength");
            });
            t.RunCase("sky/a_hue_change_the_eye_can_see_always_shows_its_sign", () =>
            {
                // the whole range of the tint: redness 0..1 (cover 0..1 of the map's sky), each from sign off and from on
                var s = new RM_IgnitionSettingsData();
                double worstUnsigned = 0.0, worstUnsignedR = 0.0, leastSigned = double.MaxValue;
                int n = 0, bad = 0;
                for (int i = 0; i <= 100000; i++)
                {
                    double cover = i / 100000.0, red = RM_SkyKernel.Redness(cover, s), shift = RM_SkyKernel.TintShift(red);
                    foreach (bool before in new[] { false, true })
                    {
                        n++;
                        bool on = RM_SkyKernel.PallSign(red, before);
                        if (!on && shift > worstUnsigned) { worstUnsigned = shift; worstUnsignedR = red; }
                        if (on && shift < leastSigned) leastSigned = shift;
                        if (shift >= RM_SkyKernel.PallSignOn && !on) bad++;     // a visible hue with no sign
                        if (shift < RM_SkyKernel.PallSignOff && on) bad++;      // a sign with no visible hue
                    }
                }
                double coverOn = -RM_SkyKernel.CoverScale * Math.Log(1.0 - RM_SkyKernel.PallSignOn / 1.44);
                Console.WriteLine($"  sky sign: largest hue shift with no sign {worstUnsigned:F4} at redness {worstUnsignedR:F4} (limit < {RM_SkyKernel.PallSignOn}); " +
                                  $"least shift with a sign {(leastSigned == double.MaxValue ? "none" : leastSigned.ToString("F4"))} (limit >= {RM_SkyKernel.PallSignOff}); {bad} wrong of {n} cases; the sign comes on at a pall over {coverOn:P2} of the sky");
                TestRunner.AssertEqual(0, bad, $"{bad} of {n} states show a hue with no sign or a sign with no hue");
                TestRunner.AssertTrue(!RM_SkyKernel.PallSign(0.0, true), "clear sky: the sign goes");
                TestRunner.AssertTrue(!RM_SkyKernel.PallSign(RM_SkyKernel.Redness(0.6, new RM_IgnitionSettingsData { RedSunEnabled = false }), false),
                    "red sun off: no tint and no sign");
                TestRunner.AssertTrue(RM_SkyKernel.PallSign(RM_SkyKernel.Redness(0.6, s), false), "a broad pall: the sign shows");
            });
            t.RunCase("sky/the_sign_does_not_blink_at_the_edge", () =>
            {
                // a pall hovering at the edge: redness that wobbles between the off and on steps keeps the sign as it was
                double mid = (RM_SkyKernel.PallSignOn + RM_SkyKernel.PallSignOff) / 2.0 / 1.44;   // blue moves 1.44 x redness below 0.5
                double mid2 = mid * 1.2;
                int flips = 0, n = 0;
                foreach (bool start in new[] { false, true })
                {
                    bool on = start;
                    for (int k = 0; k < 1000; k++)
                    {
                        bool next = RM_SkyKernel.PallSign(k % 2 == 0 ? mid : mid2, on);
                        if (next != on) flips++;
                        on = next; n++;
                    }
                }
                Console.WriteLine($"  sky sign edge: {flips} flips in {n} wobbling steps between shift {RM_SkyKernel.TintShift(mid):F4} and {RM_SkyKernel.TintShift(mid2):F4} (limit 0)");
                TestRunner.AssertEqual(0, flips, "the sign blinks at the edge");
            });
            t.RunCase("sky/water_tint_only_where_the_sun_lights_water", () =>
            {
                TestRunner.AssertNear(0.5, RM_SkyKernel.WaterTint(0.5, true, 0.8), 1e-9, "sunlit water takes the sky's redness");
                TestRunner.AssertEqual(0.0, RM_SkyKernel.WaterTint(0.5, true, 0.0), "shaded water keeps its colour");
                TestRunner.AssertEqual(0.0, RM_SkyKernel.WaterTint(0.5, false, 0.8), "dry ground takes no water tint");
            });
            t.RunCase("sky/direct_sun_is_geometry", () =>
            {
                TestRunner.AssertNear(0.9, RM_SkyKernel.DirectSun(0.9, false, false), 1e-9, "open ground by day");
                TestRunner.AssertEqual(0.0, RM_SkyKernel.DirectSun(0.9, true, false), "under a roof");
                TestRunner.AssertEqual(0.0, RM_SkyKernel.DirectSun(0.9, false, true), "under a canopy's shade");
                TestRunner.AssertEqual(0.0, RM_SkyKernel.DirectSun(0.0, false, false), "at night");
            });
            t.RunCase("shimmer/hot_sources_waver_cold_ones_do_not", () =>
            {
                var s = new RM_IgnitionSettingsData();
                TestRunner.AssertTrue(RM_ShimmerKernel.At(1.0, true, 0.8, false, s) > 0, "a hot sunlit surface");
                TestRunner.AssertEqual(0.0, RM_ShimmerKernel.At(1.0, true, 0.0, false, s), "a hot surface in shade");
                TestRunner.AssertEqual(0.0, RM_ShimmerKernel.At(0.0, true, 0.8, false, s), "a cool sunlit surface");
                TestRunner.AssertTrue(RM_ShimmerKernel.At(0.4, false, 0.0, false, s) > 0, "a fire or a working stove, indoors");
                TestRunner.AssertEqual(0.0, RM_ShimmerKernel.At(0.0, false, 0.0, false, s), "an idle stove");
                TestRunner.AssertEqual(0.0, RM_ShimmerKernel.At(1.0, false, 0.8, true, s), "never over a pawn");
                TestRunner.AssertEqual(0.0, RM_ShimmerKernel.At(1.0, false, 0.8, false, new RM_IgnitionSettingsData { ShimmerEnabled = false }), "shimmer off");
                TestRunner.AssertTrue(RM_ShimmerKernel.At(1.0, false, 0, false, new RM_IgnitionSettingsData { ShimmerStrength = 0.5f })
                                      < RM_ShimmerKernel.At(1.0, false, 0, false, s), "the strength control scales it");
            });
            t.RunCase("shimmer/edge_is_narrow", () =>
            {
                var field = new double[W * H];
                var heat = new List<(int, double)> { (10 * W + 10, 1.0) };
                RM_ShimmerKernel.Spread(field, W, H, heat);
                TestRunner.AssertTrue(field[10 * W + 10] > 0, "over the source");
                TestRunner.AssertTrue(field[10 * W + 11] > 0 && field[10 * W + 11] < field[10 * W + 10], "a soft edge one cell out");
                TestRunner.AssertEqual(0.0, field[10 * W + 12], "nothing two cells out");
                TestRunner.AssertEqual(0.0, field[13 * W + 10], "nothing three cells out");
            });
        }
    }
}
