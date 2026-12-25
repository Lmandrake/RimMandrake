// Selftest for SOLAR_HEAT_EXPOSURE_1 (sun heat, mandrake.rm.creaturebehaviors).
//
// REAL, compiled straight from production source: RM_SunHeatMath — the
// exposure rule for each heat kind, the body-size factor, the felt-heat
// offset, the per-cell path cost and the directional shadow cast. Every live
// caller (RM_MapComponent_ShadeGrid, RM_SunHeatPatches) goes through it.
//
// REAL, read from Assembly-CSharp: vanilla HediffGiver_Heat's
// TemperatureOverageAdjustmentCurve. The per-interval severity step below is
// a transcription of HediffGiver_Heat.OnIntervalPassed (decompiled 1.6, via
// RimSage): over the safe max, max(curve(over) × 6.45e-5, 0.000375). That is
// the vanilla Heatstroke path sun heat feeds, so "sun vs shade vs roofed"
// is asserted as the Heatstroke gain each actually produces.
//
// SHADE_GEAR_FAMILY_1: the parasol and shade tent, with their numbers READ
// from the shipped EnvironmentalHazards RM_ShadeGear.xml and mirrak hide's
// bonus from LongShade's RM_LongShade_Mirrak.xml — each piece cuts Direct Sun
// at every sun elevation, and mirrak hide casts deepest. The sun shield is
// gone (DIRECT_SUN_UNIFY_GEOMETRY_ALONE_DECIDES spec 5).
//
// SOLAR_HEAT_EXPOSURE_1 tranche 2 (§5/§6), REAL from RM_ShadePatchGraph.cs:
// patch labelling (flecks dropped), rims, the distance-to-shade field, edges
// between patches (cost, cap, walls cut them), the dash-range math driven
// by vanilla's Heatstroke curve (bigger = further, already hot = nowhere,
// the strictness dial), and the §6 go-and-return ring.
//
// DIRECT_SUN_SELFTEST_BUILD_EVERY_BIOME_EQUAL: Direct Sun is a pure function
// of geometry. The model takes no biome input; at E in {0, 5, 14, 21, 31, 45,
// 56, 79, 90} the offset and the exposure of an open, a roofed, a parasol and
// a lee cell come out of the shipped functions alone; intensity is
// 55 x sin E (0 at E <= 0); a caster of height h throws h / tan E cells
// (capped), none beside a wall at E = 85, about 4 h at E = 14; roofs,
// tents and parasols cover at every E; weather and the strength dial
// multiply Direct Sun only. The defs half (no BiomeDef carries a sun field,
// air heat is a vanilla condition) is selftest_direct_sun.py.
//
// NOT covered, and why: anything that needs a live Map — the room test
// (UsesOutdoorTemperature), roof/thing scans, the Harmony postfixes and the
// NativeArray customizer. Those are the quicktest criteria on the item.
//
// Run:
//   "%USERPROFILE%\.dotnet\dotnet.exe" run --project D:\Luke\dev\RimMandrake\src\RimMandrake\CreatureBehaviors\Source\SelfTest\RimMandrakeCreatureBehaviors.SunHeat.SelfTest.csproj -c Release

using System;
using System.Collections.Generic;
using Verse;

namespace RimMandrake.CreatureBehaviors.SelfTest
{
    internal static class Program
    {
        private static readonly List<string> Pass = new List<string>();
        private static readonly List<string> Fail = new List<string>();

        // A human's vanilla comfortable max is 26 °C; SafeTemperatureRange
        // widens the comfortable range by 10 each side.
        private const float HumanSafeMax = 36f;
        private const float OutdoorC = 30f;

        private static void Case(string name, Action fn)
        {
            try
            {
                fn();
                Pass.Add(name);
            }
            catch (Exception ex)
            {
                Fail.Add(name + ": " + ex.Message);
            }
        }

        private static void Assert(bool cond, string msg)
        {
            if (!cond)
            {
                throw new Exception(msg);
            }
        }

        /// <summary>Heatstroke severity added per HediffGiver interval at felt
        /// temperature t (transcribed from HediffGiver_Heat.OnIntervalPassed).</summary>
        private static float HeatstrokeStep(float feltC, float safeMax)
        {
            if (feltC <= safeMax)
            {
                return 0f;
            }
            float x = HediffGiver_Heat.TemperatureOverageAdjustmentCurve.Evaluate(feltC - safeMax);
            return Math.Max(x * 6.45E-05f, 0.000375f);
        }

        private static float Felt(bool outdoors, float roof, float cast, float bodySize = 1f)
        {
            float ex = RM_SunHeatMath.Exposure(outdoors, roof, cast);
            float f = RM_SunHeatMath.BodySizeFactor(bodySize, 0.5f, 0.25f, 2.5f);
            return OutdoorC + RM_SunHeatMath.HeatOffset(ex, 30f, 1f, f, 70f);
        }

        // STILLSAND_NATIVE_CRASH_1: a model of vanilla 1.6's path job lifecycle against a
        // customizer retirement policy. Tick T: MapPreTick completes the jobs scheduled at T-1,
        // then schedules jobs for every request pushed during T-1 (each reading its request's
        // customizer on a worker thread until T+1's MapPreTick); then pawns push requests
        // carrying the CURRENT customizer; then MapPostTick runs `rebuildsAt(T)` rebuilds.
        // Returns how many times a running job's customizer was disposed under it.
        private sealed class FakeCustomizer : IDisposable
        {
            public bool Disposed;
            public void Dispose() { Disposed = true; }
        }

        private static int UseAfterFreeCount(Func<int, int> rebuildsAt, bool oldPolicy, int ticks)
        {
            var current = new FakeCustomizer();
            var deferred = new RM_DeferredDisposal<FakeCustomizer>();
            var oldRetired = new List<FakeCustomizer>();
            var pushed = new List<FakeCustomizer>();
            var running = new List<FakeCustomizer>();
            int hits = 0;
            for (int t = 1; t <= ticks; t++)
            {
                running.Clear();                 // PathFinderTick: ForceCompleteScheduledJobs
                running.AddRange(pushed);        // ...then schedule last tick's requests
                pushed.Clear();
                pushed.Add(current);             // pawns tick: requests carry the current grid
                if (!oldPolicy) deferred.DisposeDue(t); // MapComponentTick head
                for (int r = 0; r < rebuildsAt(t); r++)  // MapPostTick: RebuildHeatLayers
                {
                    if (oldPolicy)
                    {
                        foreach (var c in oldRetired) c.Dispose();
                        oldRetired.Clear();
                        oldRetired.Add(current);
                    }
                    else
                    {
                        deferred.Retire(current, t);
                    }
                    current = new FakeCustomizer();
                    foreach (var j in running) if (j.Disposed) hits++;
                }
                foreach (var j in running) if (j.Disposed) hits++;
            }
            return hits;
        }

        private static int Main()
        {
            Case("path customizer retirement: no Burst grid job ever reads a disposed sun-cost array (STILLSAND_NATIVE_CRASH_1)", () =>
            {
                // Map open on Stillsand: our own requested rebuild plus a direct Recompute from
                // Solar Mirrors/LongShade in the same tick, then again the next tick.
                Func<int, int> burst = t => t <= 3 ? 2 : (t % 7 == 0 ? 1 : 0);
                Func<int, int> everyTick = t => 1;
                // Sanity probe: the model must SEE the bug under the old "one rebuild later" policy.
                Assert(UseAfterFreeCount(burst, true, 200) > 0,
                    "the model cannot see the old policy's use-after-free, so its zero below would prove nothing");
                Assert(UseAfterFreeCount(everyTick, true, 200) > 0,
                    "old policy with one rebuild per tick read no freed array: the model is blind");
                Assert(UseAfterFreeCount(burst, false, 500) == 0, "tick-based retirement freed an array a job was reading (burst)");
                Assert(UseAfterFreeCount(everyTick, false, 500) == 0, "tick-based retirement freed an array a job was reading (every tick)");
                Assert(UseAfterFreeCount(t => 5, false, 500) == 0, "tick-based retirement freed an array a job was reading (5 per tick)");
                var d = new RM_DeferredDisposal<FakeCustomizer>(1);
                Assert(d.RetireAfterTicks >= 2, "RetireAfterTicks below the 2-tick floor was accepted");
                var a = new FakeCustomizer();
                var q = new RM_DeferredDisposal<FakeCustomizer>();
                q.Retire(a, 100);
                q.DisposeDue(100 + q.RetireAfterTicks - 1);
                Assert(!a.Disposed, "disposed before RetireAfterTicks elapsed");
                q.DisposeDue(50);
                Assert(!a.Disposed && q.Count == 1, "a clock that went backwards disposed early");
                q.DisposeDue(100 + q.RetireAfterTicks);
                Assert(a.Disposed && q.Count == 0, "not disposed once RetireAfterTicks elapsed (leak)");
            });

            Case("wild leave: a Chill native (comfy -150..-30) on a 15 C map is TooWarm (CHILL_CREATURES_VANISH_1)", () =>
            {
                Assert(RM_WildLeaveMath.Classify(15f, -150f, -30f, 15f, -160f, -20f, false) == RM_WildLeaveReason.TooWarm,
                    "the Chill native's leave on a temperate map was not classed TooWarm");
                Assert(RM_WildLeaveMath.Classify(-60f, -150f, -30f, -60f, -160f, -20f, false) == RM_WildLeaveReason.None,
                    "a Chill native at home (-60 C) was given a temperature reason to leave");
                Assert(RM_WildLeaveMath.Classify(-40f, -10f, 55f, -40f, -20f, 65f, false) == RM_WildLeaveReason.TooCold,
                    "a Grey Sea native (-10..55) on a -40 C map was not classed TooCold");
                Assert(RM_WildLeaveMath.Classify(20f, -10f, 55f, 20f, -20f, 65f, true) == RM_WildLeaveReason.Starving,
                    "a starving animal in its season was not classed Starving");
                Assert(RM_WildLeaveMath.Classify(20f, -10f, 55f, 70f, -20f, 65f, false) == RM_WildLeaveReason.TooWarm,
                    "an in-season animal standing in dangerous heat was not classed TooWarm");
                Assert(RM_WildLeaveMath.ShouldNotify(100, -1, 2500) && !RM_WildLeaveMath.ShouldNotify(2000, 100, 2500)
                    && RM_WildLeaveMath.ShouldNotify(2600, 100, 2500), "the one-per-hour throttle is wrong");
                Assert(RM_WildLeaveMath.ShouldNotify(50, 2000, 2500),
                    "a throttle stamped in a later save silenced the notice after loading an earlier one");
            });

            Case("shade readout: a mast's lee reads lee, a tent's footprint shade tent (sc_readouts_name_cause)", () =>
            {
                // DirectSun visit 1 (Steve2 2026-12-11): the cell in a long-shade mast's lee read 'shade tent', because
                // lee-mode gear is stamped into the gear layer with the tents (RM_MapComponent_ShadeGrid.BuildGearLayer)
                string mast = RM_SunHeatMath.ShadeCauseWord(0f, 0f, 0f, 0f, 0.9f, true, 0f, 0f);
                string tent = RM_SunHeatMath.ShadeCauseWord(0f, 0f, 0f, 0f, 0.85f, false, 0f, 0f);
                string open = RM_SunHeatMath.ShadeCauseWord(0f, 0f, 0f, 0f, 0f, false, 0f, 0f);
                string wall = RM_SunHeatMath.ShadeCauseWord(0f, 0f, 0f, 1f, 0.9f, true, 0f, 0f);
                Assert(mast == "lee", "a mast's lee reads '" + mast + "', not 'lee'");
                Assert(tent == "shade tent", "a tent's footprint reads '" + tent + "'");
                Assert(open == null, "open sun reads '" + open + "'");
                Assert(wall == "lee", "a wall's lee under a mast's reads '" + wall + "'");
            });

            Case("direct sun: sun heats, a cast shadow and a roof both protect", () =>
            {
                float sun = HeatstrokeStep(Felt(true, 0f, 0f), HumanSafeMax);
                float shade = HeatstrokeStep(Felt(true, 0f, 1f), HumanSafeMax);
                float roofed = HeatstrokeStep(Felt(true, 1f, 0f), HumanSafeMax);
                Assert(sun > 0f, "a pawn in full sun gained no Heatstroke (" + sun + ")");
                Assert(shade == 0f, "a pawn in cast shade still gained Heatstroke (" + shade + ")");
                Assert(roofed == 0f, "a pawn under a roof still gained Heatstroke (" + roofed + ")");
            });

            Case("sun-scald exposure: shade grid decides when usable, InSunlight when not (WEBWORK_HEAT_SHADE_BUILD_1)", () =>
            {
                Assert(RM_SunHeatMath.ScaldExposed(true, true, 0.0f, 0.5f, true), "open clearing (ShadeAt 0) was not exposed");
                Assert(!RM_SunHeatMath.ScaldExposed(true, true, 0.9f, 0.5f, true), "under the canopy (ShadeAt 0.9) was exposed");
                Assert(RM_SunHeatMath.ScaldExposed(true, false, 0.9f, 0.5f, true), "grid off did not fall back to InSunlight (exposed)");
                Assert(!RM_SunHeatMath.ScaldExposed(true, false, 0.0f, 0.5f, false), "grid off, not in sunlight, still exposed");
                Assert(RM_SunHeatMath.ScaldExposed(false, true, 0.9f, 0.5f, true), "setting off: the canopy case did not scald again");
                Assert(!RM_SunHeatMath.ScaldExposed(true, true, 0.0f, 0.5f, false), "a roofed cell (InSunlight false) was exposed");
            });

            Case("an enclosed room is never exposed", () =>
            {
                Assert(RM_SunHeatMath.Exposure(false, 0f, 0f) == 0f, "exposed indoors");
                Assert(RM_SunHeatMath.Exposure(false, 0f, 0f, 0f) == 0f, "exposed indoors with gear");
            });

            Case("body size: small heats faster, large slower, clamped", () =>
            {
                float small = RM_SunHeatMath.BodySizeFactor(0.3f, 0.5f, 0.25f, 2.5f);
                float one = RM_SunHeatMath.BodySizeFactor(1f, 0.5f, 0.25f, 2.5f);
                float big = RM_SunHeatMath.BodySizeFactor(16f, 0.5f, 0.25f, 2.5f);
                float tiny = RM_SunHeatMath.BodySizeFactor(0.01f, 0.5f, 0.25f, 2.5f);
                Assert(small > one && one > big, "factor not monotone in size: " + small + " " + one + " " + big);
                Assert(Math.Abs(one - 1f) < 1e-5f, "size 1 is not 1x");
                Assert(tiny <= 2.5f && big >= 0.25f, "factor escaped its clamp");
                float stepSmall = HeatstrokeStep(Felt(true, 0f, 0f, 0.3f), HumanSafeMax);
                float stepBig = HeatstrokeStep(Felt(true, 0f, 0f, 4f), HumanSafeMax);
                Assert(stepSmall > stepBig, "a small pawn does not reach heatstroke sooner than a big one");
            });

            Case("heat offset: zero exposure or strength adds nothing; the cap holds", () =>
            {
                Assert(RM_SunHeatMath.HeatOffset(0f, 30f, 1f, 1f, 70f) == 0f, "shade added heat");
                Assert(RM_SunHeatMath.HeatOffset(1f, 30f, 0f, 1f, 70f) == 0f, "strength 0 added heat");
                Assert(RM_SunHeatMath.HeatOffset(1f, 30f, 3f, 2.5f, 70f) == 70f, "cap not applied");
            });

            Case("path slot: the sun cost, a routine hazard and a swim grid shape one request (colonists_keep_to_shade)", () =>
            {
                // One path request has one customizer. A row of 20 cells of open sun, and beside it a roofed strip of 16
                // cells reached by two sun cells at each end. The other kit's grid on the same request: a routine
                // hazard (impassable, 10000) on one strip cell in the second map, a deep-water offset on a far cell.
                // The offline math below also passes if the postfix skips a prefilled slot.
                // Verify the shipped request wiring without starting Harmony or a live map.
                string patches = MaskCode(ReadShipped("CreatureBehaviors", "Source", "RM_SunHeatPatches.cs"));
                int postfixStart = patches.IndexOf("public static void Postfix_GenerateNewPathRequest(", StringComparison.Ordinal);
                Assert(postfixStart >= 0, "path request postfix missing");
                int postfixEnd = patches.IndexOf("public static", postfixStart + 1, StringComparison.Ordinal);
                Assert(postfixEnd > postfixStart, "cannot locate the end of the path request postfix");
                string postfix = patches.Substring(postfixStart, postfixEnd - postfixStart);
                Assert(System.Text.RegularExpressions.Regex.IsMatch(postfix,
                    @"if\s*\(other != null && \(other is RM_SunPathCustomizer \|\| !OurKit\(other\)\)\)\s*\{\s*return;"),
                    "the path postfix does not let a prefilled RimMandrake slot reach composition");
                Assert(!System.Text.RegularExpressions.Regex.IsMatch(postfix,
                    @"if\s*\(\s*(?:other|__result\.customizer)\s*!=\s*null\s*\)\s*\{?\s*return;"),
                    "the path postfix returns for every prefilled slot");
                Assert(postfix.Contains("other == null ? customizer : grid.ComposedWith(other)") &&
                    postfix.Contains("__result.customizer = both;"),
                    "the path postfix does not install the composed customizer on the request");
                string shadeGrid = MaskCode(ReadShipped("CreatureBehaviors", "Source", "RM_MapComponent_ShadeGrid.cs"));
                Assert(shadeGrid.Contains("both[i] = RM_SunHeatMath.ComposeCost(theirs[i], ours[i]);"),
                    "the shipped grid does not combine the other kit's cell cost with the sun cost");
                ushort sun = RM_SunHeatMath.PathCost(1f, 20f, 1f);
                Assert(RM_SunHeatMath.ComposeCost(0, sun) == sun, "with the slot filled by an all-zero grid the sun cost is lost");
                Assert(RM_SunHeatMath.ComposeCost(0, 0) == 0, "a shaded cell with no other offset has a cost");
                Assert(RM_SunHeatMath.ComposeCost(300, sun) == 300 + sun, "a swim offset and the sun do not add");
                Assert(RM_SunHeatMath.ComposeCost((ushort)RM_SunHeatMath.ImpassableCustomCost, sun) >= RM_SunHeatMath.ImpassableCustomCost,
                    "a routine hazard cell became passable under the sun");
                Assert(RM_SunHeatMath.ComposeCost((ushort)RM_SunHeatMath.ImpassableCustomCost, 0) >= RM_SunHeatMath.ImpassableCustomCost,
                    "a routine hazard cell in shade became passable");
                Assert(RM_SunHeatMath.ComposeCost(9990, sun) < RM_SunHeatMath.ImpassableCustomCost, "two passable offsets summed to impassable");
                Assert(RM_SunHeatMath.ComposeCost(9990, sun) >= 9990, "a sum fell below the other kit's offset");
                // the walk: straight through the sun, or by the strip (4 sun cells, 16 shaded)
                int straight = 0, strip = 0;
                for (int i = 0; i < 20; i++) straight += RM_SunHeatMath.ComposeCost(0, sun);
                for (int i = 0; i < 4; i++) strip += RM_SunHeatMath.ComposeCost(0, sun);
                for (int i = 0; i < 16; i++) strip += RM_SunHeatMath.ComposeCost(0, 0);
                Assert(strip < straight, "with the slot filled the strip costs no less than the sun (" + strip + " vs " + straight + ")");
                // a routine hazard on the strip: the strip is closed, whatever the sun
                int hazardStrip = strip + RM_SunHeatMath.ComposeCost((ushort)RM_SunHeatMath.ImpassableCustomCost, 0);
                Assert(hazardStrip >= RM_SunHeatMath.ImpassableCustomCost && straight < RM_SunHeatMath.ImpassableCustomCost,
                    "the hazard on the strip does not send the walk back into the sun");
            });

            Case("path cost: sun cells cost, shade is free, never impassable", () =>
            {
                Assert(RM_SunHeatMath.PathCost(0f, 20f, 1f) == 0, "shade cell has a cost");
                Assert(RM_SunHeatMath.PathCost(1f, 20f, 1f) == 20, "full-sun cell cost is not 20");
                Assert(RM_SunHeatMath.PathCost(1f, 1e9f, 3f) < RM_SunHeatMath.ImpassableCustomCost, "sun cost reached impassable");
                Assert(RM_SunHeatMath.PathCost(1f, 20f, 0f) == 0, "path dial 0 still costs");
            });

            Case("path cost: a route goes shade-to-shade when the detour is short", () =>
            {
                // 21 × 5 grid. Row z=2 is open sun; row z=0 is a shaded lee strip.
                // Start (0,2) -> goal (20,2). Straight = 20 sun cells; the detour
                // drops two rows into the shade and back.
                const int w = 21, h = 5;
                float[] shade = new float[w * h];
                for (int x = 0; x < w; x++) { shade[0 * w + x] = 1f; shade[1 * w + x] = 1f; }
                ushort[] cost = new ushort[w * h];
                for (int i = 0; i < cost.Length; i++)
                {
                    float ex = RM_SunHeatMath.Exposure(true, 0f, shade[i]);
                    cost[i] = RM_SunHeatMath.PathCost(ex, 20f, 1f);
                }
                List<int> path = Dijkstra(w, h, cost, 0 + 2 * w, 20 + 2 * w);
                int sunCells = 0;
                foreach (int i in path) { if (shade[i] < 0.5f) sunCells++; }
                Assert(sunCells <= 4, "path crossed " + sunCells + " sun cells; expected it to hug the shade");
                List<int> flat = Dijkstra(w, h, new ushort[w * h], 0 + 2 * w, 20 + 2 * w);
                int flatSun = 0;
                foreach (int i in flat) { if (shade[i] < 0.5f) flatSun++; }
                Assert(flatSun > sunCells, "without sun cost the path was not the straight sunny one");
            });

            Case("directional cast: a strip along the sun vector, nothing behind or beside", () =>
            {
                const int w = 30, h = 30;
                float[] g = new float[w * h];
                float len = RM_SunHeatMath.ShadowLength(1f, 4f, 16f);
                Assert(Math.Abs(len - 4f) < 1e-5f, "a height-1 caster at cot 4 did not throw 4 cells");
                RM_SunHeatMath.CastInto(g, w, h, 10, 10, 1f, 0f, len, 0.6f);
                for (int x = 11; x <= 14; x++)
                {
                    Assert(g[10 * w + x] >= 0.6f, "cell (" + x + ",10) in the shadow is lit");
                }
                Assert(g[10 * w + 13] == 1f, "body of the shadow is not full shade");
                Assert(g[10 * w + 10] == 0f, "the caster's own cell was shaded");
                Assert(g[10 * w + 9] == 0f, "shade fell on the sun side");
                Assert(g[11 * w + 11] == 0f && g[9 * w + 11] == 0f, "shade spread sideways like the old ring");
                Assert(g[10 * w + 16] == 0f, "shadow ran past its length");
                RM_SunHeatMath.ShadowLength(1f, 100f, 16f);
                Assert(RM_SunHeatMath.ShadowLength(1f, 100f, 16f) == 16f, "shadow length cap not applied");
            });

            Case("directional cast: a diagonal shadow has no gaps", () =>
            {
                const int w = 30, h = 30;
                float[] g = new float[w * h];
                float d = (float)(1.0 / Math.Sqrt(2.0));
                RM_SunHeatMath.CastInto(g, w, h, 5, 5, d, d, 6f, 0.6f);
                for (int k = 1; k <= 4; k++)
                {
                    Assert(g[(5 + k) * w + (5 + k)] > 0f, "diagonal gap at step " + k);
                }
            });

            Case("directional cast: overlapping shadows never lighten each other", () =>
            {
                const int w = 20, h = 5;
                float[] g = new float[w * h];
                RM_SunHeatMath.CastInto(g, w, h, 2, 2, 1f, 0f, 8f, 0.6f);
                float before = g[2 * w + 9];
                Assert(before > 0.6f, "long shadow did not reach x=9");
                // A short shadow whose faint tip (not its full body) falls on x=9: first show that it does, alone.
                float[] alone = new float[w * h];
                RM_SunHeatMath.CastInto(alone, w, h, 7, 2, 1f, 0f, 1.6f, 0.1f);
                Assert(alone[2 * w + 9] > 0f && alone[2 * w + 9] < before, "the short shadow's tip does not fall faintly on x=9 ("
                    + alone[2 * w + 9] + ")");
                RM_SunHeatMath.CastInto(g, w, h, 7, 2, 1f, 0f, 1.6f, 0.1f);
                Assert(g[2 * w + 9] == before, "a short shadow's faint tip lightened a long shadow ("
                    + before + " -> " + g[2 * w + 9] + ")");
            });

            // ── SHADE_GEAR_FAMILY_1 — numbers read from the shipped XML ──
            Dictionary<string, GearSpec> gear = null;
            float mirrakBonus = -1f;
            Case("shade gear: shipped defs found and read", () =>
            {
                gear = ReadGear(out mirrakBonus);
                Assert(gear.ContainsKey("RM_Parasol") && gear.ContainsKey("RM_ShadeTent"),
                    "missing a piece; found " + string.Join(",", gear.Keys));
                Assert(!gear.ContainsKey("RM_SunShield"), "the sun shield is still shade gear (DIRECT_SUN_UNIFY_GEOMETRY_ALONE_DECIDES spec 5)");
                Assert(gear["RM_Parasol"].mode == "wearer" && gear["RM_ShadeTent"].mode == "footprint", "a piece has the wrong mode");
                Assert(mirrakBonus > 0f, "mirrak hide carries no shade-cloth bonus (" + mirrakBonus + ")");
            });

            if (gear != null)
            {
                foreach (string piece in new[] { "RM_Parasol", "RM_ShadeTent" })
                {
                    GearSpec g = gear[piece];
                    Case(piece + ": cuts Direct Sun the same at every sun elevation", () =>
                    {
                        float first = float.NaN;
                        foreach (float e in Elevations)
                        {
                            float cut = FeltWithGear(g, 0f, e) - FeltWithGear(g, 0f, e, true);
                            float rel = RM_SunHeatMath.WithCover(1f, RM_SunHeatMath.GearDepth(g.depth, 0f));
                            if (e > 0f)
                            {
                                Assert(cut > 0f, "no relief at E = " + e);
                            }
                            Assert(Math.Abs(ExposureUnderGear(g, 0f) - rel) < 1e-6f, "the cover changed with E = " + e);
                            if (float.IsNaN(first) && e > 0f)
                            {
                                first = ExposureUnderGear(g, 0f);
                            }
                        }
                        Console.WriteLine("  " + piece + ": exposure under it " + first.ToString("0.00") + " at every E; felt -"
                            + (FeltWithGear(g, 0f, 90f) - FeltWithGear(g, 0f, 90f, true)).ToString("0.0") + "C at E 90, -"
                            + (FeltWithGear(g, 0f, 14f) - FeltWithGear(g, 0f, 14f, true)).ToString("0.0") + "C at E 14");
                    });

                    Case(piece + ": mirrak hide casts deeper shade than plain cloth", () =>
                    {
                        float plain = RM_SunHeatMath.GearDepth(g.depth, 0f);
                        float hide = RM_SunHeatMath.GearDepth(g.depth, mirrakBonus);
                        Assert(hide > plain, "mirrak " + hide + " not deeper than plain " + plain);
                        Assert(FeltWithGear(g, mirrakBonus, 45f, true) < FeltWithGear(g, 0f, 45f, true),
                            "mirrak did not cool more than plain cloth");
                    });
                }

                Case("parasol: the wearer stops gaining Heatstroke faster, under a high and a low sun", () =>
                {
                    GearSpec g = gear["RM_Parasol"];
                    foreach (float e in new[] { 14f, 79f })
                    {
                        float open = HeatstrokeStep(FeltWithGear(g, 0f, e), HumanSafeMax);
                        float under = HeatstrokeStep(FeltWithGear(g, 0f, e, true), HumanSafeMax);
                        Assert(under < open, "parasol did not slow Heatstroke at E " + e + " (" + under + " vs " + open + ")");
                    }
                });

                Case("shade tent footprint: its cells and only its cells", () =>
                {
                    const int w = 10, h = 10;
                    float[] grid = new float[w * h];
                    RM_SunHeatMath.FillRect(grid, w, h, 3, 3, 5, 5, 0.85f);
                    Assert(grid[4 * w + 4] == 0.85f && grid[3 * w + 3] == 0.85f && grid[5 * w + 5] == 0.85f, "footprint cell unshaded");
                    Assert(grid[2 * w + 4] == 0f && grid[4 * w + 6] == 0f, "tent shaded outside its footprint");
                });

                Case("standing lee: away from the sun, depth-scaled; parasol neighbour along the shadow", () =>
                {
                    const int w = 20, h = 20;
                    float[] grid = new float[w * h];
                    RM_SunHeatMath.CastInto(grid, w, h, 10, 10, 0f, 1f, 3f, 0.6f, 0.5f);
                    Assert(grid[11 * w + 10] == 0.5f, "lee cell not at the caster's depth (" + grid[11 * w + 10] + ")");
                    Assert(grid[9 * w + 10] == 0f, "shade on the sun side of the caster");
                    Assert(RM_SunHeatMath.AdjacentShadowCell(5, 5, 0.9f, 0.1f, out int ax, out int az) && ax == 6 && az == 5,
                        "parasol neighbour not one step along the shadow");
                    Assert(!RM_SunHeatMath.AdjacentShadowCell(5, 5, 0f, 0f, out _, out _), "neighbour chosen with no direction");
                });
            }

            // ── tranche 2: shade-patch graph, dash range, ring ──────────
            Case("patch graph: two patches across 5 sun cells, one edge at the rim-to-rim cost", () =>
            {
                // 12 x 3 strip: shade at x=0..2 and x=8..11, sun between.
                const int w = 12, h = 3;
                bool[] sh = new bool[w * h], wk = new bool[w * h];
                for (int i = 0; i < w * h; i++) { wk[i] = true; int x = i % w; sh[i] = x <= 2 || x >= 8; }
                var g = RM_ShadePatchGraph.Build(w, h, sh, wk, 400, 2);
                Assert(g.PatchCount == 2, "patches " + g.PatchCount);
                Assert(g.EdgeCount == 1, "edges " + g.EdgeCount);
                var e = g.patches[g.patchOf[0]].edges[0];
                Assert(e.cost == 60, "hop cost " + e.cost + ", expected 6 cardinal steps = 60");
                Assert(e.fromCell % w == 2 && e.toCell % w == 8, "hop does not run rim to rim (" + e.fromCell % w + " -> " + e.toCell % w + ")");
                Assert(g.distToShade[1 * w + 5] == 30 && g.distToShade[1 * w + 1] == 0, "distance field wrong");
                Assert(g.patches[0].rim.Count == 3 && g.patches[1].rim.Count == 3, "rim is not the sun-facing column");
            });

            Case("patch graph: the cap cuts a long hop; a wall cuts any hop", () =>
            {
                const int w = 30, h = 3;
                bool[] sh = new bool[w * h], wk = new bool[w * h];
                for (int i = 0; i < w * h; i++) { wk[i] = true; int x = i % w; sh[i] = x == 0 || x == 29; }
                Assert(RM_ShadePatchGraph.Build(w, h, sh, wk, 200, 1).EdgeCount == 0, "a 28-cell hop passed a 20-cell cap");
                Assert(RM_ShadePatchGraph.Build(w, h, sh, wk, 400, 1).EdgeCount == 1, "a 28-cell hop failed a 40-cell cap");
                for (int z = 0; z < h; z++) wk[z * w + 15] = false;
                var walled = RM_ShadePatchGraph.Build(w, h, sh, wk, 400, 1);
                Assert(walled.EdgeCount == 0, "a hop went through a wall");
                Assert(walled.distToShade[1 * w + 20] == 90, "distance leaked through the wall (" + walled.distToShade[1 * w + 20] + ")");
            });

            Case("patch graph: flecks under minPatchCells are open sun", () =>
            {
                const int w = 10, h = 10;
                bool[] sh = new bool[w * h], wk = new bool[w * h];
                for (int i = 0; i < w * h; i++) wk[i] = true;
                sh[5 * w + 5] = true;                          // a one-cell fleck
                for (int x = 0; x < 3; x++) sh[0 * w + x] = true; // a 3-cell patch
                var g = RM_ShadePatchGraph.Build(w, h, sh, wk, 400, 2);
                Assert(g.PatchCount == 1, "fleck counted as a patch");
                Assert(g.patchOf[5 * w + 5] == RM_ShadePatchGraph.NoPatch && g.distToShade[5 * w + 5] > 0, "fleck cell is shade");
            });

            Case("patch graph: a herd dashing for one rim lands on distinct cells of that patch", () =>
            {
                // RIMMANDRAKE_SPREAD_SHADE_DASH_SEVEN_ANIMALS_ON_ONE_CELL: 12 x 3 strip,
                // shade patch A at x=0..2, patch B at x=8..11. Seven animals all
                // aim at B's rim cell (8,1), one after another, each seeing the
                // landings already claimed.
                const int w = 12, h = 3;
                bool[] sh = new bool[w * h], wk = new bool[w * h];
                for (int i = 0; i < w * h; i++) { wk[i] = true; int x = i % w; sh[i] = x <= 2 || x >= 8; }
                var g = RM_ShadePatchGraph.Build(w, h, sh, wk, 400, 2);
                int target = 1 * w + 8;
                var taken = new HashSet<int>();
                Assert(g.SpreadLanding(target, i => taken.Contains(i) ? 1 : 0, null, 24) == target, "a free target was not kept");
                for (int k = 0; k < 7; k++)
                {
                    int c = g.SpreadLanding(target, i => taken.Contains(i) ? 1 : 0, null, 24);
                    Assert(taken.Add(c), "animal " + k + " landed on taken cell " + c);
                    Assert(g.patchOf[c] == g.patchOf[target], "animal " + k + " landed outside the target's patch (x=" + c % w + ")");
                }
                // Nearest first: the first six landings lie within one step of
                // the rim cell's column pair x=8..9.
                foreach (int c in taken) Assert(c % w <= 10, "landing at x=" + c % w + " skipped nearer free cells");
                // Planted fault guard: a full patch, an unshaded target and a null predicate return the target.
                Assert(g.SpreadLanding(target, i => 1, null, 24) == target, "with every cell equally loaded it did not keep the target");
                Assert(g.SpreadLanding(1 * w + 5, i => 1, null, 24) == 1 * w + 5, "an open-sun target moved");
                Assert(g.SpreadLanding(target, null, null, 24) == target, "a null predicate moved the target");
            });

            Case("patch graph: a herd too big for a sliver patch spills into the next shade, never piles up", () =>
            {
                // Live 2026-11-25 (Pyrelands, Steve1): seven animals on a two-cell
                // patch. Here: two-cell slivers at x=2 and x=4 (z=1..2), sun between,
                // and a 3x3 patch at x=20..22 beyond a 10-cell radius.
                const int w = 30, h = 5;
                bool[] sh = new bool[w * h], wk = new bool[w * h];
                for (int i = 0; i < w * h; i++) wk[i] = true;
                foreach (int x in new[] { 2, 4 }) { sh[1 * w + x] = true; sh[2 * w + x] = true; }
                for (int z = 1; z <= 3; z++) for (int x = 20; x <= 22; x++) sh[z * w + x] = true;
                var g = RM_ShadePatchGraph.Build(w, h, sh, wk, 400, 2);
                Assert(g.PatchCount == 3, "patches " + g.PatchCount);
                int target = 1 * w + 2;
                var taken = new HashSet<int>();
                for (int k = 0; k < 4; k++)
                {
                    int c = g.SpreadLanding(target, i => taken.Contains(i) ? 1 : 0, null, 10);
                    Assert(g.patchOf[c] != RM_ShadePatchGraph.NoPatch, "animal " + k + " landed in the sun (x=" + c % w + ")");
                    Assert(taken.Add(c), "animal " + k + " landed on taken cell x=" + c % w + " z=" + c / w);
                }
                // Both slivers full: the far patch lies beyond radius 10, so the fifth shares the target.
                Assert(g.SpreadLanding(target, i => taken.Contains(i) ? 1 : 0, null, 10) == target, "the search went past its radius");
                int far = g.SpreadLanding(target, i => taken.Contains(i) ? 1 : 0, null, 24);
                Assert(far % w >= 20, "with radius 24 the fifth did not reach the far patch (x=" + far % w + ")");
            });

            Case("patch graph: on scarce shade a herd spreads evenly, never three to a cell, and skips blocked cells", () =>
            {
                // Live 2026-11-25 (Pyrelands, Steve1): eight shade cells within the dash cap, ten animals.
                // Here: one 3-cell sliver (x=5, z=1..3) and a blocked shade cell (5,4); six animals aim at (5,1).
                const int w = 12, h = 6;
                bool[] sh = new bool[w * h], wk = new bool[w * h];
                for (int i = 0; i < w * h; i++) wk[i] = true;
                for (int z = 1; z <= 4; z++) sh[z * w + 5] = true;
                var g = RM_ShadePatchGraph.Build(w, h, sh, wk, 400, 2);
                int target = 1 * w + 5, blockedCell = 4 * w + 5;
                var load = new Dictionary<int, int>();
                for (int k = 0; k < 6; k++)
                {
                    int c = g.SpreadLanding(target, i => load.TryGetValue(i, out int n) ? n : 0, i => i == blockedCell, 24);
                    Assert(c != blockedCell, "animal " + k + " landed on a blocked cell");
                    Assert(g.patchOf[c] != RM_ShadePatchGraph.NoPatch, "animal " + k + " landed in the sun");
                    load[c] = load.TryGetValue(c, out int m) ? m + 1 : 1;
                    Assert(load[c] <= 2, "animal " + k + " made a heap of " + load[c] + " at z=" + c / w);
                }
                Assert(load.Count == 3, "six animals used " + load.Count + " of the three free shade cells");
            });

            Case("patch graph: diagonal steps cost 14, and every edge is symmetric", () =>
            {
                const int w = 9, h = 9;
                bool[] sh = new bool[w * h], wk = new bool[w * h];
                for (int i = 0; i < w * h; i++) wk[i] = true;
                sh[0] = sh[1] = sh[w] = sh[w + 1] = true;                       // 2x2 at a corner
                sh[8 * w + 8] = sh[8 * w + 7] = sh[7 * w + 8] = sh[7 * w + 7] = true; // 2x2 at the far corner
                var g = RM_ShadePatchGraph.Build(w, h, sh, wk, 400, 2);
                Assert(g.EdgeCount == 1, "edges " + g.EdgeCount);
                var a0 = g.patches[0].edges[0]; var b0 = g.patches[1].edges[0];
                Assert(a0.cost == 6 * 14 && b0.cost == a0.cost, "diagonal hop cost " + a0.cost + " / " + b0.cost);
                Assert(a0.fromCell == b0.toCell && a0.toCell == b0.fromCell, "edge ends are not mirrored");
            });

            Case("dash range: bigger animals dash further, a hot one goes nowhere, cool = the cap", () =>
            {
                // Outdoor 30 C, safe max 40 C (an animal whose comfortable max is 30).
                Func<float, float, int> range = (bodySize, alreadyHot) =>
                {
                    float f = RM_SunHeatMath.BodySizeFactor(bodySize, 0.5f, 0.25f, 2.5f);
                    float felt = 30f + RM_SunHeatMath.HeatOffset(1f, 30f, 1f, f, 70f);
                    float curved = HediffGiver_Heat.TemperatureOverageAdjustmentCurve.Evaluate(Math.Max(0f, felt - 40f));
                    int ticks = RM_DashMath.ToleratedTicks(felt, 40f, curved, 0.012f - alreadyHot);
                    // Ticks per cell rise as size falls: 10 at size 1, like a smallish animal.
                    float tpc = RM_DashMath.TicksPerCell(10f / (float)Math.Sqrt(Math.Max(0.2f, bodySize)), 0.75f);
                    return RM_DashMath.DashRangeCost(ticks, tpc, 1f, 3f, 40f);
                };
                int small = range(0.3f, 0f), mid = range(1f, 0f), big = range(3f, 0f);
                Console.WriteLine("  dash range, cells: size 0.3 = " + small / 10f + ", size 1 = " + mid / 10f + ", size 3 = " + big / 10f);
                Assert(small < mid && mid <= big, "range not rising with size: " + small + " " + mid + " " + big);
                Assert(small >= 30 && big <= 400, "range escaped its [3, 40] cell clamp");
                Assert(range(1f, 0.02f) == 0, "an animal past its heatstroke budget still dashes");
                Assert(RM_DashMath.ToleratedTicks(35f, 40f, 0f, 0.012f) == int.MaxValue, "a cool sun limited the dash");
                Assert(RM_DashMath.DashRangeCost(int.MaxValue, 7.5f, 1f, 3f, 40f) == 400, "cool sun did not give the cap");
            });

            Case("dash range: the strictness dial scales it, and the step matches vanilla's heat giver", () =>
            {
                int full = RM_DashMath.DashRangeCost(1200, 10f, 1f, 3f, 40f);
                int half = RM_DashMath.DashRangeCost(1200, 10f, 0.5f, 3f, 40f);
                Assert(full == 400, "1200 ticks at 10/cell is 120 cells, clamped to 40 (" + full + ")");
                Assert(RM_DashMath.DashRangeCost(200, 10f, 1f, 3f, 40f) == 200 && RM_DashMath.DashRangeCost(200, 10f, 0.5f, 3f, 40f) == 100,
                    "dial did not halve a 20-cell dash");
                Assert(half <= full, "a stricter dial dashed further");
                Assert(RM_DashMath.DashRangeCost(10, 10f, 1f, 3f, 40f) == 30, "min clamp not applied");
                Assert(Math.Abs(RM_DashMath.SeverityPerInterval(0f) - 0.000375f) < 1e-9f, "floor step is not vanilla's 0.000375");
                Assert(Math.Abs(RM_DashMath.SeverityPerInterval(25f) - 25f * 6.45E-05f) < 1e-9f, "step is not curve x 6.45e-5");
                Assert(RM_DashMath.ToleratedTicks(60f, 40f, 20f, 0f) == 0, "no budget still tolerated sun");
            });

            Case("ring: from shade, reach a sun cell only if there and back fits the range", () =>
            {
                // 41 x 1 corridor: shade at x=0, sun beyond. From x=0 with a
                // 100 range (10 cells), the reachable sun cells are x <= 5.
                const int w = 41, h = 1;
                bool[] sh = new bool[w * h], wk = new bool[w * h];
                for (int i = 0; i < w; i++) wk[i] = true;
                sh[0] = true;
                var g = RM_ShadePatchGraph.Build(w, h, sh, wk, 600, 1);
                var cells = new List<int>();
                g.ReachableWithReturn(0, 100, cells);
                int far = 0; foreach (int c in cells) far = Math.Max(far, c);
                Assert(cells.Contains(5) && !cells.Contains(6) && far == 5, "ring edge at x=" + far + ", expected 5");
                // A pawn standing out at x=4 has used its outbound leg already.
                g.ReachableWithReturn(4, 100, cells);
                Assert(cells.Contains(0) && cells.Contains(5) && !cells.Contains(8), "ring from x=4 wrong");
                g.ReachableWithReturn(0, 0, cells);
                Assert(cells.Count == 0, "no budget still drew a ring");
            });

            // ── DIRECT_SUN_SELFTEST_BUILD_EVERY_BIOME_EQUAL ─────────────
            Case("direct sun: the model takes no biome input (same E, same offset and shade in every biome)", () =>
            {
                // The equality is structural: every public decision of the model is a static of RM_SunHeatMath or
                // RM_DirectSun whose parameters are geometry (E, cover, size) and planet numbers. Nothing a BiomeDef
                // carries can reach it; selftest_direct_sun.py every_biome shows no BiomeDef carries a sun field.
                foreach (Type t in new[] { typeof(RM_SunHeatMath), typeof(RM_DirectSun) })
                {
                    foreach (System.Reflection.MethodInfo m in t.GetMethods(System.Reflection.BindingFlags.Public | System.Reflection.BindingFlags.Static))
                    {
                        foreach (System.Reflection.ParameterInfo p in m.GetParameters())
                        {
                            string n = p.Name.ToLowerInvariant();
                            Assert(!n.Contains("biome") && !n.Contains("kind") && !n.Contains("floor") || n == "glarefloor",
                                t.Name + "." + m.Name + " takes a non-geometry input '" + p.Name + "'");
                            Assert(p.ParameterType.IsPrimitive || p.ParameterType.IsArray || p.ParameterType.IsByRef,
                                t.Name + "." + m.Name + " takes a " + p.ParameterType.Name + " (only numbers and grids are geometry)");
                        }
                    }
                    foreach (System.Reflection.FieldInfo fi in t.GetFields(System.Reflection.BindingFlags.Public | System.Reflection.BindingFlags.Static))
                    {
                        Assert(fi.IsLiteral, t.Name + "." + fi.Name + " is not a constant (a per-world value could hide there)");
                    }
                }
                // The table every biome gets at each E: open, roofed, parasol (shipped parasol depth 0.9 as a stand-in
                // cover), and the lee cell one step behind a height-1 wall.
                foreach (float e in Elevations)
                {
                    float full = RM_SunHeatMath.DirectSunOffsetC(RM_DirectSun.ZenithDefaultC, e);
                    float open = RM_SunHeatMath.Exposure(true, 0f, 0f);
                    float roofed = RM_SunHeatMath.Exposure(true, 1f, 0f);
                    float parasol = RM_SunHeatMath.WithCover(open, 0.9f);
                    float lee = RM_SunHeatMath.Exposure(true, 0f, LeeShadeBehindWall(e, 1));
                    Assert(open == 1f && roofed == 0f && Math.Abs(parasol - 0.1f) < 1e-6f, "cover differs at E " + e);
                    Console.WriteLine("  E " + e.ToString("0") + ": +" + full.ToString("0.0") + "C open, +"
                        + (full * roofed).ToString("0.0") + " roofed, +" + (full * parasol).ToString("0.0") + " parasol, +"
                        + (full * lee).ToString("0.0") + " one cell behind a wall");
                }
            });

            Case("direct sun: intensity is 55 x sin E at defaults, 0 at or below the horizon", () =>
            {
                Assert(RM_DirectSun.ZenithDefaultC == 55f, "the zenith default is " + RM_DirectSun.ZenithDefaultC);
                foreach (float e in Elevations)
                {
                    float want = e <= 0f ? 0f : 55f * (float)Math.Sin(e * Math.PI / 180.0);
                    float got = RM_SunHeatMath.DirectSunOffsetC(55f, e);
                    Assert(Math.Abs(got - want) < 0.01f, "E " + e + " gave " + got + ", want " + want);
                }
                Assert(RM_SunHeatMath.DirectSunOffsetC(55f, -10f) == 0f, "a sun below the horizon heats");
                Assert(RM_SunHeatMath.DirectSunOffsetC(55f, float.NaN) == 0f, "an unknown sun heats");
                Assert(Math.Abs(RM_SunHeatMath.DirectSunOffsetC(40f, 30f) - 20f) < 0.01f, "the zenith setting is not the scale");
                Assert(RM_SunHeatMath.DirectSunOffsetC(55f, 14f) < RM_SunHeatMath.DirectSunOffsetC(55f, 79f), "a low sun is not weaker");
                Assert(RM_SunHeatMath.ClampElevation(120f) == 90f && RM_SunHeatMath.ClampElevation(-5f) == 0f, "the one clamp is not [0, 90]");
            });

            Case("direct sun: a shadow is h / tan E long; none beside a wall at E 85, about 4 h at E 14", () =>
            {
                foreach (float e in new[] { 14f, 21f, 31f, 45f, 56f, 79f })
                {
                    float want = (float)(1.0 / Math.Tan(e * Math.PI / 180.0));
                    Assert(Math.Abs(RM_SunHeatMath.ShadowLengthPerHeight(e) - want) < 1e-3f, "cot E wrong at " + e);
                    Assert(Math.Abs(RM_SunHeatMath.ShadowLength(2f, RM_SunHeatMath.ShadowLengthPerHeight(e), 16f) - Math.Min(16f, 2f * want)) < 1e-3f,
                        "length of a height-2 caster wrong at E " + e);
                }
                Assert(RM_SunHeatMath.ShadowLength(1f, RM_SunHeatMath.ShadowLengthPerHeight(2f), 16f) == 16f, "the cap does not hold at a grazing sun");
                Assert(LeeShadeBehindWall(85f, 1) == 0f, "an open cell beside a wall is shaded at E 85 (" + LeeShadeBehindWall(85f, 1) + ")");
                int cells = 0;
                for (int k = 1; k <= 8; k++)
                {
                    if (LeeShadeBehindWall(14f, k) >= 0.6f) cells = k;
                }
                Assert(cells >= 3 && cells <= 5, "the lee at E 14 is " + cells + " cells for a height-1 wall, want about 4");
                Assert(LeeShadeBehindWall(14f, 5) == 0f, "the lee at E 14 reaches the fifth cell past its geometric tip");
                Assert(LeeShadeBehindWall(45f, 2) == 0f || LeeShadeBehindWall(14f, 2) > LeeShadeBehindWall(45f, 2), "shade does not grow as the sun drops");
                // Blind look LOOK-DirectSun-blind_round-1 (inv_wall_lee, solid_things_cast_lee): the same wall under the
                // same sun throws the same lee wherever it stands. It once depended on whether the wall's column or row
                // was even (Math.Round's halves-to-even), so a wall at an even column threw no lee from E 54 to E 70.
                for (int ei = 1; ei <= 89; ei++)
                {
                    float e = ei;
                    float[] want = LeeProfile(e, 20, 20, 1, 0);
                    foreach (int[] p in new[] { new[] { 21, 20, 1, 0 }, new[] { 20, 21, 1, 0 }, new[] { 20, 20, -1, 0 }, new[] { 21, 20, -1, 0 },
                                                new[] { 20, 20, 0, 1 }, new[] { 20, 21, 0, 1 }, new[] { 21, 21, 0, -1 }, new[] { 20, 20, 0, -1 } })
                    {
                        float[] got = LeeProfile(e, p[0], p[1], p[2], p[3]);
                        for (int k = 0; k < want.Length; k++)
                        {
                            Assert(Math.Abs(got[k] - want[k]) < 1e-6f, "the lee of the same wall at E " + e + " differs at (" + p[0] + "," + p[1]
                                + ") shadow (" + p[2] + "," + p[3] + ") cell " + (k + 1) + ": " + got[k] + " vs " + want[k] + " at (20,20) shadow (1,0)");
                        }
                    }
                    if (e <= 60f)
                    {
                        Assert(want[0] > 0f, "a wall throws no lee at E " + e + " (cot E = " + RM_SunHeatMath.ShadowLengthPerHeight(e) + ")");
                    }
                }
                Console.WriteLine("  lee of a height-1 wall: " + cells + " cells at E 14, " + (LeeShadeBehindWall(85f, 1) > 0f ? "some" : "none") + " at E 85");
            });

            Case("direct sun: a roof, a tent and a parasol cover at every E", () =>
            {
                foreach (float e in Elevations)
                {
                    float full = RM_SunHeatMath.DirectSunOffsetC(55f, e);
                    Assert(full * RM_SunHeatMath.Exposure(true, 1f, 0f) == 0f, "a roof let sun through at E " + e);
                    float[] t = new float[9];
                    RM_SunHeatMath.FillRect(t, 3, 3, 0, 0, 2, 2, RM_SunHeatMath.GearDepth(0.85f, 0f));
                    Assert(RM_SunHeatMath.Exposure(true, 0f, 0f, t[4]) <= 0.15f + 1e-6f, "a tent did not cover at E " + e);
                    Assert(RM_SunHeatMath.WithCover(RM_SunHeatMath.Exposure(true, 0f, 0f), RM_SunHeatMath.GearDepth(0.9f, 0f)) <= 0.1f + 1e-6f,
                        "a parasol did not cover at E " + e);
                }
            });

            Case("direct sun: worn sun-ward cuts only the sun's offset, robe and hood together to the cap (owner card 2026-12-23)", () =>
            {
                float sun = RM_DirectSun.FeltOffsetC(1f, RM_SunHeatMath.DirectSunOffsetC(55f, 35f), 1f, 1f);
                Assert(RM_DirectSun.WardedOffsetC(sun, 0f) == sun, "no ward changed the sun");
                Assert(Math.Abs(RM_DirectSun.WardedOffsetC(sun, 0.5f) - sun * 0.5f) < 1e-4f, "a robe of 0.5 did not halve it");
                float robed = RM_DirectSun.WardedOffsetC(sun, 0.6f + 0.25f);
                Assert(Math.Abs(robed - sun * (1f - RM_DirectSun.MaxSunWard)) < 1e-4f, "robe and hood did not reach the cap");
                Assert(RM_DirectSun.WardedOffsetC(sun, 5f) == robed, "the ward ran past its cap");
                Assert(RM_DirectSun.WardedOffsetC(0f, 0.85f) == 0f && RM_DirectSun.WardedOffsetC(-3f, 0.85f) == -3f, "the ward touched no sun or a negative offset");
                float air = 44f;   // hot air is not the sun's: the felt temperature in shade is the air, robed or not
                Assert(air + RM_DirectSun.WardedOffsetC(0f, 0.85f) == air, "the ward cooled the air");
            });

            Case("direct sun: weather and the strength dial scale Direct Sun only", () =>
            {
                // E 21: 55 x sin 21 = 19.7 C, so twice it stays under the 70 C cap.
                float full = RM_SunHeatMath.DirectSunOffsetC(55f, 21f);
                float bare = RM_DirectSun.FeltOffsetC(1f, full, 1f, 1f);
                Assert(Math.Abs(RM_DirectSun.FeltOffsetC(0.5f, full, 1f, 1f) - bare * 0.5f) < 0.01f, "a weather factor of 0.5 did not halve it");
                Assert(Math.Abs(RM_DirectSun.FeltOffsetC(1f, full, 2f, 1f) - bare * 2f) < 0.01f, "strength 2 did not double it");
                Assert(RM_DirectSun.FeltOffsetC(0f, full, 1f, 1f) == 0f && RM_DirectSun.FeltOffsetC(1f, full, 0f, 1f) == 0f, "zero still heats");
                Assert(RM_DirectSun.FeltOffsetC(1f, full, 3f, 0.05f) == RM_DirectSun.MaxOffsetC, "the cap does not hold");
                // Only Direct Sun: the air temperature is an input the model adds to, never scales.
                float air = 40f;
                Assert(Math.Abs((air + RM_DirectSun.FeltOffsetC(0f, full, 1f, 1f)) - air) < 1e-6f, "the dial reached the air temperature");
            });

            Case("air heat: a native plant's upper growth bounds rise by the offset, never below its loaded band", () =>
            {
                RM_AirHeatNatives.Fit(42f, 58f, 12f, out float mo, out float mx);
                Assert(mo == 54f && mx == 70f, "a 12 C offset fitted 42/58 to " + mo + "/" + mx);
                RM_AirHeatNatives.Fit(42f, 58f, 0f, out mo, out mx);
                Assert(mo == 42f && mx == 58f, "no offset moved the band to " + mo + "/" + mx);
                RM_AirHeatNatives.Fit(42f, 58f, -5f, out mo, out mx);
                Assert(mo == 42f && mx == 58f, "a negative offset narrowed the band to " + mo + "/" + mx);
            });

            Case("direct sun: sand glare floors exposure in shade; paved shade is fully cool", () =>
            {
                float floor = RM_DirectSun.SandGlareExposureFloor;
                float shadeOnSand = RM_SunHeatMath.WithGlareFloor(RM_SunHeatMath.Exposure(true, 0f, 1f), floor);
                float shadeOnPaving = RM_SunHeatMath.WithGlareFloor(RM_SunHeatMath.Exposure(true, 0f, 1f), 0f);
                Assert(Math.Abs(shadeOnSand - floor) < 1e-5f, "sand shade exposure " + shadeOnSand);
                Assert(shadeOnPaving == 0f, "paved shade exposure " + shadeOnPaving);
                Assert(RM_SunHeatMath.WithGlareFloor(1f, floor) == 1f, "glare lowered full sun");
                float parasol = RM_SunHeatMath.WithGlareFloor(RM_SunHeatMath.WithCover(1f, 0.9f), floor);
                Assert(Math.Abs(parasol - floor) < 1e-5f, "parasol beat the glare floor: " + parasol);
                float felt = OutdoorC + RM_SunHeatMath.HeatOffset(shadeOnSand, 35f, 1f, 1f, 70f);
                float paved = OutdoorC + RM_SunHeatMath.HeatOffset(shadeOnPaving, 35f, 1f, 1f, 70f);
                Assert(HeatstrokeStep(felt, HumanSafeMax) > HeatstrokeStep(paved, HumanSafeMax), "sand shade no hotter than a shade yard");
            });

            // ── OLLOPOM_OUTDOOR_BEAUTY ──────────────────────────────────
            Case("perceived beauty: a pretty creature adds beauty outdoors only, alive only, scaled, and nothing when off (shipped ollopom)", () =>
            {
                string root = FindModsRoot();
                var doc = new System.Xml.XmlDocument();
                doc.Load(System.IO.Path.Combine(root, "..", "RimStarWars", "SWBestiary", "Defs", "ThingDefs_Races", "RSW_Ollopom.xml"));
                System.Xml.XmlNode ext = doc.SelectSingleNode("//ThingDef[defName='RSW_Ollopom']/modExtensions/li[contains(@Class,'RM_PerceivedBeautyExtension')]");
                Assert(ext != null, "RSW_Ollopom carries no RM_PerceivedBeautyExtension");
                Assert(ext.Attributes["MayRequire"]?.Value == "mandrake.rm.biomes",
                    "the extension is not MayRequire-guarded on mandrake.rm.biomes (CreatureBehaviors ships folded into it, so its own id never loads; an unguarded missing Class discards the def)");
                Assert(doc.SelectSingleNode("//ThingDef[defName='RSW_Ollopom']/statBases/PawnBeauty") == null,
                    "PawnBeauty is back on the ollopom: it is inert for animals (humanlike-only thoughts) and only inflates market value");
                float b = float.Parse(ext.SelectSingleNode("beautyOutdoors").InnerText, System.Globalization.CultureInfo.InvariantCulture);
                Assert(b > 0f && b < 14f, "ollopom beautyOutdoors " + b + " is not a SMALL bonus (0 < b < a rose's 14)");
                // Sanity probe: the rule must be able to say yes before its zeros mean anything.
                Assert(RM_PerceivedBeautyMath.Contribution(true, 1f, b, false, true) == b, "outdoors, alive, on: not the full value");
                Assert(RM_PerceivedBeautyMath.Contribution(true, 2f, b, false, true) == 2f * b, "multiplier not applied");
                Assert(RM_PerceivedBeautyMath.Contribution(true, 1f, b, false, false) == 0f, "indoors added beauty (owner asked for OUTDOOR beauty)");
                Assert(RM_PerceivedBeautyMath.Contribution(true, 1f, b, true, true) == 0f, "a dead creature added beauty");
                Assert(RM_PerceivedBeautyMath.Contribution(false, 1f, b, false, true) == 0f, "the setting off still added beauty");
                Assert(RM_PerceivedBeautyMath.Contribution(true, 0f, b, false, true) == 0f, "multiplier 0 still added beauty");
            });

            // ── STILLSAND_GLARE_BLIND_GOGGLES_1 ─────────────────────────
            Case("glare-blind: full sun blinds, sand shade and protected eyes do not (shipped numbers)", () =>
            {
                string root = FindModsRoot();
                var biome = new System.Xml.XmlDocument();
                biome.Load(System.IO.Path.Combine(root, "Stillsand", "Defs", "BiomeDefs", "RM_Stillsand_Biome.xml"));
                System.Xml.XmlNode ext = biome.SelectSingleNode("//li[contains(@Class,'RM_SunHeatExtension')]");
                Assert(ext != null, "Stillsand has no RM_SunHeatExtension");
                // The walked Stillsand (passed 2026-12-24) leaves glare-blindness and the mirage unwired: the numbers here are
                // the ones it named before, and its own again when it names them.
                float min = F(ext, "glareBlindExposureMin", 0.6f);
                float perDay = F(ext, "glareBlindSeverityPerDay", 4f);
                float floor = F(ext, "sandGlareExposureFloor", 0f);
                var hd = new System.Xml.XmlDocument();
                hd.Load(System.IO.Path.Combine(root, "CreatureBehaviors", "Defs", "HediffDefs", "RM_GlareBlind_Hediffs.xml"));
                float decay = F(hd.SelectSingleNode("//HediffDef[defName='RM_GlareBlind']/comps/li[@Class='HediffCompProperties_SeverityPerDay']"), "severityPerDay", 0f);
                Assert(decay < 0f, "RM_GlareBlind has no recovery");
                int iv = 250;
                float sun = RM_SunHeatMath.GlareBlindGain(1f, min, perDay, 1f, iv, false);
                float netPerDay = sun * 60000f / iv + decay;
                Assert(netPerDay > 0f, "full glare nets " + netPerDay + "/day, never blinds");
                Assert(RM_SunHeatMath.GlareBlindGain(RM_SunHeatMath.WithGlareFloor(0f, floor), min, perDay, 1f, iv, false) == 0f, "shade on sand blinds");
                Assert(RM_SunHeatMath.GlareBlindGain(1f, min, perDay, 1f, iv, true) == 0f, "protected eyes blinded");
                Assert(RM_SunHeatMath.GlareBlindGain(1f, min, perDay, 0f, iv, false) == 0f, "rate dial 0 still blinds");
                Console.WriteLine("  glare-blind: full glare nets +" + netPerDay.ToString("0.00") + "/day; reaches 0.35 in "
                    + (0.35f / netPerDay * 24f).ToString("0.0") + " h; clears at " + (-decay).ToString("0.0") + "/day");
            });

            // SOLAR_MIRRORS_MOD_DESIGN_1 §2.3, REAL from RM_SunHeatMath.cs (the light hook's two folds).
            Case("light hook: light un-shades up to full sun, never past it; zero light changes nothing", () =>
            {
                Assert(RM_SunHeatMath.WithLight(0.3f, 0f) == 0.3f, "zero light moved exposure");
                Assert(RM_SunHeatMath.ShadeWithLight(0.7f, 0f) == 0.7f, "zero light moved shade");
                Assert(RM_SunHeatMath.WithLight(0.3f, 0.6f) == 0.6f, "base 0.3 + light 0.6 should read 0.6");
                Assert(RM_SunHeatMath.WithLight(0.8f, 0.6f) == 0.8f, "light lowered exposure");
                Assert(RM_SunHeatMath.WithLight(0.2f, 2.5f) == 1f, "concentration pushed exposure past 1");
                Assert(System.Math.Abs(RM_SunHeatMath.ShadeWithLight(1f, 0.6f) - 0.4f) < 1e-6f, "full shade + 0.6 light should be 0.4");
                Assert(RM_SunHeatMath.ShadeWithLight(0.2f, 0.6f) == 0.2f, "light raised shade");
                // ShadeAt and exposure agree (the design's one-source-of-truth fix): shade = 1 - lit exposure.
                float ex = RM_SunHeatMath.WithLight(0.3f, 0.6f);
                float sh = RM_SunHeatMath.ShadeWithLight(0.7f, 0.6f);
                Assert(System.Math.Abs(ex + sh - 1f) < 1e-6f, "shade " + sh + " and exposure " + ex + " disagree");
                // A parasol in a beam still shades you: cover applies after the light.
                Assert(System.Math.Abs(RM_SunHeatMath.WithCover(RM_SunHeatMath.WithLight(0f, 1f), 0.5f) - 0.5f) < 1e-6f, "parasol lost in a beam");
            });

            Case("glare-blind: immunity is a gene on the Jawa, goggles carry the tag", () =>
            {
                string root = FindModsRoot();
                var gene = new System.Xml.XmlDocument();
                gene.Load(System.IO.Path.Combine(root, "CreatureBehaviors", "Defs", "GeneDefs", "RM_GlareAdapted.xml"));
                Assert(gene.SelectSingleNode("//GeneDef[defName='RM_GlareAdapted']/modExtensions/li[contains(@Class,'RM_GlareProtectionExtension')]") != null, "gene lacks the protection extension");
                var jawa = new System.Xml.XmlDocument();
                jawa.Load(System.IO.Path.Combine(root, "..", "RimStarWars", "StarWarsRaces", "Patches", "RSW_Jawa_GlareAdapted.xml"));
                System.Xml.XmlNode op = jawa.SelectSingleNode("//match[contains(xpath,'RSW_RimMandrakeJawa')]");
                Assert(op != null && op.SelectSingleNode("value/li")?.InnerText == "RM_GlareAdapted", "Jawa patch does not add RM_GlareAdapted");
                var gog = new System.Xml.XmlDocument();
                gog.Load(System.IO.Path.Combine(root, "Stillsand", "Defs", "ThingDefs_Apparel", "RM_SunGoggles.xml"));
                Assert(gog.SelectSingleNode("//ThingDef[defName='RM_SunGoggles']/apparel/tags/li[.='" + "RM_GlareProtection" + "']") != null, "goggles lack the tag");
                Assert(gog.SelectSingleNode("//ThingDef[defName='RM_SunGoggles']/apparel/layers/li[.='EyeCover']") != null, "goggles not eyes-layer");
            });

            // ── STILLSAND_MIRAGE_CONDITION_1 ────────────────────────────
            Case("mirage: held only at/above the sun threshold", () =>
            {
                Assert(RM_SunHeatMath.MirageActive(60f, 45f), "60 deg no mirage");
                Assert(RM_SunHeatMath.MirageActive(45f, 45f), "45 deg no mirage");
                Assert(!RM_SunHeatMath.MirageActive(30f, 45f), "30 deg mirage");
                Assert(!RM_SunHeatMath.MirageActive(float.NaN, 45f), "unknown sun mirage");
                Assert(!RM_SunHeatMath.MirageActive(80f, -1f), "threshold off still mirage");
            });

            Case("mirage: the band lies on the sun-ward edge, opposite the shadows", () =>
            {
                // Shadow vector = -(sin b, cos b) for sun bearing b from north.
                Assert(RM_SunHeatMath.MirageEdge(0f, -1f) == 0, "sun north -> not north edge");
                Assert(RM_SunHeatMath.MirageEdge(-1f, 0f) == 1, "sun east -> not east edge");
                Assert(RM_SunHeatMath.MirageEdge(0f, 1f) == 2, "sun south -> not south edge");
                Assert(RM_SunHeatMath.MirageEdge(1f, 0f) == 3, "sun west -> not west edge");
                Assert(RM_SunHeatMath.MirageEdge(-0.9f, -0.4f) == 1, "sun ENE -> not east edge");
                Assert(RM_SunHeatMath.MirageEdge(0f, 0f) == 0, "no direction -> not north");
            });

            Case("mirage: heat shimmer cuts accuracy only in full sun (shipped factors)", () =>
            {
                string root = FindModsRoot();
                var patch = new System.Xml.XmlDocument();
                patch.Load(System.IO.Path.Combine(root, "CreatureBehaviors", "Patches", "RM_Mirage_ThinkTree.xml"));
                System.Xml.XmlNode lng = patch.SelectSingleNode("//Operation[contains(xpath,'ShootingAccuracyFactor_Long')]/nomatch/value/parts/li");
                System.Xml.XmlNode med = patch.SelectSingleNode("//Operation[contains(xpath,'ShootingAccuracyFactor_Medium')]/nomatch/value/parts/li");
                Assert(lng != null && med != null, "shimmer stat parts not patched on Medium and Long");
                float fl = F(lng, "factor", 1f), fm = F(med, "factor", 1f);
                Assert(fl < fm && fm < 1f, "long " + fl + " not harsher than medium " + fm);
                Assert(RM_SunHeatMath.MirageShimmerFactor(1f, 0.6f, fl) == fl, "full sun not cut");
                Assert(RM_SunHeatMath.MirageShimmerFactor(0.35f, 0.6f, fl) == 1f, "sand shade cut");
                var biome = new System.Xml.XmlDocument();
                biome.Load(System.IO.Path.Combine(root, "Stillsand", "Defs", "BiomeDefs", "RM_Stillsand_Biome.xml"));
                System.Xml.XmlNode ext = biome.SelectSingleNode("//li[contains(@Class,'RM_SunHeatExtension')]");
                Assert(ext.SelectSingleNode("mirageCondition") == null || ext.SelectSingleNode("mirageMentalState")?.InnerText == "RM_ChasingWater", "Stillsand names a mirage and not RM_ChasingWater");
                var think = patch.SelectSingleNode("//Operation[contains(xpath,'MentalStateNonCritical')]");
                Assert(think != null && think.SelectSingleNode("order")?.InnerText == "Prepend"
                       && think.SelectSingleNode("value/li/state")?.InnerText == "RM_ChasingWater", "think-tree node missing");
            });

            // ── STILLSAND_WIND_SUN_BEARING_1 ────────────────────────────
            Case("wind lock: the dune engine's bearing IS the pinned sun's (shipped DLL)", () =>
            {
                // Reflection into the BUILT CreatureBehaviors assembly: the dunes engine
                // cannot reference it, so this is what keeps the two formulas one.
                string dll = System.IO.Path.Combine(FindModsRoot(), "CreatureBehaviors", "Assemblies", "RimMandrake.CreatureBehaviors.dll");
                var asm = System.Reflection.Assembly.UnsafeLoadFrom(dll);   // not LoadFrom: from an ext4 clone the path is \\wsl.localhost, a "remote source" LoadFrom refuses
                var geo = asm.GetType("RimMandrake.CreatureBehaviors.RM_MapComponent_PinnedSun").GetMethod("SunGeometry");
                float[][] tiles = { new[] { 20f, -30f }, new[] { -40f, 10f }, new[] { 5f, 80f }, new[] { -60f, -120f }, new[] { 0f, 45f } };
                foreach (float[] t in tiles)
                {
                    object[] args = { t[0], t[1], 0f, 0f, 0f, 0f };
                    geo.Invoke(null, args);
                    float pinned = (float)args[4];
                    float dune = RimMandrake.MovingDunes.DuneWindBearing.SunBearingDegrees(t[0], t[1], 0f, 0f);
                    float diff = Math.Abs(((pinned - dune) % 360f + 540f) % 360f - 180f);
                    Assert(diff < 0.01f, "tile " + t[0] + "," + t[1] + ": pinned " + pinned + " vs dune " + dune);
                }
            });

            Case("wind lock: the wind blows along the shadows; lees fall shadow-side", () =>
            {
                // A tile due west of the substellar point sees the sun due east (90).
                float b = RimMandrake.MovingDunes.DuneWindBearing.SunBearingDegrees(0f, -40f, 0f, 0f);
                Assert(Math.Abs(b - 90f) < 0.01f, "sun bearing " + b + ", expected 90");
                Assert(RimMandrake.MovingDunes.DuneWindBearing.WindDirFromSunBearing(b, false) == 6, "wind not toward W (6)");
                Assert(RimMandrake.MovingDunes.DuneWindBearing.WindDirFromSunBearing(b, true) == 2, "toward-sun wind not E (2)");
                // Wind index 6 = (-1,0): the same way RM_MapComponent_ShadeGrid casts shadows, -(sin b, cos b).
                float sx = -(float)Math.Sin(b * Math.PI / 180), sz = -(float)Math.Cos(b * Math.PI / 180);
                Assert(sx < -0.99f && Math.Abs(sz) < 0.01f, "shadow not west");
                Assert(RimMandrake.MovingDunes.DuneWindBearing.WindDirFromSunBearing(-135f, false) == 1, "sun SW -> wind not NE");
                Assert(RimMandrake.MovingDunes.DuneWindBearing.SunBearingDegrees(0f, 0f, 0f, 0f) == 0f, "substellar tile not 0");
            });

            Case("wind lock: Stillsand's dune binding locks the bearing at the pinned sun's point", () =>
            {
                var doc = new System.Xml.XmlDocument();
                doc.Load(System.IO.Path.Combine(FindModsRoot(), "MovingDunes", "Patches", "BiomeBindings.xml"));
                System.Xml.XmlNode li = doc.SelectSingleNode("//match[xpath='Defs/BiomeDef[defName=\"RM_Stillsand\"]']/value/li");
                Assert(li != null, "no Stillsand dune binding");
                Assert(li.SelectSingleNode("lockBearingToSubstellar")?.InnerText == "true", "Stillsand wind not locked");
                Assert(F(li, "substellarLatitude", 0f) == 0f && F(li, "substellarLongitude", 0f) == 0f, "substellar point not 0,0");
            });

            // LONGSHADE_GPT_ENRICHMENT_1 §2, REAL from RM_MovingShadeMath.cs.
            Case("moving shade: body footprint shaded, shadow runs along the sun, nothing upsun", () =>
            {
                int w = 40, h = 40;
                float[] g = new float[w * h];
                RM_MovingShadeMath.CastBody(g, w, h, 20, 20, 1, true, 1f, 0f, 6f, 0.6f, 1f);
                for (int dz = -1; dz <= 1; dz++)
                    for (int dx = -1; dx <= 1; dx++)
                        Assert(g[(20 + dz) * w + 20 + dx] == 1f, "body cell " + dx + "," + dz + " not shaded");
                Assert(g[20 * w + 25] > 0.5f, "no shadow 4 cells down-sun of the body edge");
                Assert(g[20 * w + 17] == 0f, "shade appeared up-sun of the body");
                Assert(g[23 * w + 20] == 0f, "shade appeared beside the body, off the sun line");
            });

            Case("moving shade: every written cell lies inside ShadowBounds", () =>
            {
                int w = 50, h = 50;
                foreach (var dir in new[] { (1f, 0f), (-0.6f, 0.8f), (0.3f, -0.95f), (0f, 0f) })
                {
                    bool directional = dir.Item1 != 0f || dir.Item2 != 0f;
                    float[] g = new float[w * h];
                    RM_MovingShadeMath.CastBody(g, w, h, 25, 25, 2, directional, dir.Item1, dir.Item2, 9f, 0.6f, 0.8f);
                    Assert(RM_MovingShadeMath.ShadowBounds(w, h, 25, 25, 2, directional, dir.Item1, dir.Item2, 9f,
                        out int x0, out int z0, out int x1, out int z1), "bounds empty");
                    for (int z = 0; z < h; z++)
                        for (int x = 0; x < w; x++)
                            if (g[z * w + x] > 0f)
                                Assert(x >= x0 && x <= x1 && z >= z0 && z <= z1,
                                    "cell " + x + "," + z + " written outside bounds for dir " + dir);
                }
            });

            Case("world stars: still within a day, 6 degrees a day, one turn a year, frozen when drift is off (WORLD_STARS_REPAIR_STILL_SPINNING_FOR_NOBODY)", () =>
            {
                const int day = 60000;
                long t0 = 3L * RM_WorldStarsMath.TicksPerYear + 17 * day;
                float a = RM_WorldStarsMath.DriftDegrees(t0, true), b = RM_WorldStarsMath.DriftDegrees(t0 + day, true);
                Assert(Math.Abs((b - a) - 6f) < 1e-3f, "one day turns the stars " + (b - a) + " degrees, not 6");
                Assert(Math.Abs(RM_WorldStarsMath.DriftDegrees(t0 + day / 2, true) - a) < 3.01f,
                    "half a day turned the stars more than 3 degrees: they still wheel daily");
                Assert(Math.Abs(RM_WorldStarsMath.DriftDegrees(t0 + RM_WorldStarsMath.TicksPerYear, true) - a) < 1e-3f,
                    "a year later the stars are not back where they were");
                Assert(RM_WorldStarsMath.DriftDegrees(t0, false) == 0f && RM_WorldStarsMath.DriftDegrees(t0 + 12345, false) == 0f,
                    "drift off: the stars still move");
                for (long t = -5L * day; t < 70L * day; t += 7919)
                {
                    float d = RM_WorldStarsMath.DriftDegrees(t, true);
                    Assert(d >= 0f && d < 360f, "drift out of [0,360) at tick " + t + ": " + d);
                }
            });
            Case("world sun: pinned toward the substellar point, identical at any two ticks, vanilla at the main menu (WORLD_STARS_REPAIR_STILL_SPINNING_FOR_NOBODY)", () =>
            {
                // Vanilla's daily sun (GenCelestial.SunPositionUnmodified at latitude 0, equinox): (0,0,-1) turned about +Y
                // by (dayPercent - 0.5) * 360. The postfix replaces it, while playing, with the substellar direction.
                Func<long, float[]> vanilla = t =>
                {
                    double a = ((t % 60000) / 60000.0 - 0.5) * 2.0 * Math.PI;
                    return new[] { (float)(-Math.Sin(a)), 0f, (float)(-Math.Cos(a)) };
                };
                Func<long, bool, bool, float[]> sun = (t, on, playing) =>
                {
                    if (!RM_WorldStarsMath.PinsWorldSun(on, playing)) return vanilla(t);
                    RM_WorldStarsMath.SubstellarDirection(0.0, 0.0, out float x, out float y, out float z);
                    return new[] { x, y, z };
                };
                const long t1 = 7L * 60000 + 3000, t2 = t1 + 60000 + 17777;   // a day and a bit apart, different hour
                float[] a1 = sun(t1, true, true), a2 = sun(t2, true, true);
                Assert(a1[0] == a2[0] && a1[1] == a2[1] && a1[2] == a2[2], "pinned sun differs between two ticks");
                float[] v1 = vanilla(t1), v2 = vanilla(t2);
                Assert(Math.Abs(v1[0] - v2[0]) + Math.Abs(v1[2] - v2[2]) > 0.1f, "probe: vanilla's sun did not move between the ticks");
                Assert(Math.Abs(a1[0]) < 1e-6f && Math.Abs(a1[1]) < 1e-6f && Math.Abs(a1[2] + 1f) < 1e-6f,
                    "substellar (0,0) is not (0,0,-1), the vector Alien Worlds freezes the sun at");
                float[] e = sun(t1, true, false), o = sun(t2, false, true);
                Assert(e[0] == v1[0] && e[2] == v1[2], "main menu (Entry) does not keep vanilla's sun");
                Assert(o[0] == v2[0] && o[2] == v2[2], "setting off does not keep vanilla's sun");
                // Round trip through PlanetLayer.LongLatOf's formula: the direction points AT the substellar tile.
                for (double lat = -80; lat <= 80; lat += 20)
                    for (double lon = -170; lon <= 170; lon += 34)
                    {
                        RM_WorldStarsMath.SubstellarDirection(lat, lon, out float x, out float y, out float z);
                        double lon2 = Math.Atan2(x, -z) * 180.0 / Math.PI, lat2 = Math.Asin(y) * 180.0 / Math.PI;
                        Assert(Math.Abs(lat2 - lat) < 1e-3 && Math.Abs(lon2 - lon) < 1e-3,
                            "direction for (" + lat + "," + lon + ") reads back as (" + lat2 + "," + lon2 + ")");
                        Assert(Math.Abs(x * x + y * y + z * z - 1f) < 1e-5f, "substellar direction not unit length");
                    }
            });
            Case("tidal sun glow: day side reads day, night side night, west = east, home tile full (SUN_GLOW_DECIDE_WEST_TERMINATOR_SUNBATHING)", () =>
            {
                const float band = RM_TidalSunGlowMath.DefaultTwilightBandDegrees;
                float prev = -1f;
                for (double e = -90.0; e <= 90.0; e += 0.05)
                {
                    float g = RM_TidalSunGlowMath.GlowFromElevation(e, band);
                    Assert(g >= prev - 1e-6f, "glow not monotone in elevation at " + e);
                    Assert(g >= 0f && g <= 1f, "glow out of [0,1] at " + e + ": " + g);
                    if (e > 1e-6) Assert(g > RM_TidalSunGlowMath.DayNightThreshold, "sun up " + e + " deg reads night: " + g);
                    else Assert(g <= RM_TidalSunGlowMath.DayNightThreshold, "sun down " + e + " deg reads day: " + g);
                    if (e <= -band) Assert(g == 0f, "below the dusk band (" + e + ") glow " + g + " is not 0");
                    prev = g;
                }
                for (double lat = -85; lat <= 85; lat += 5)
                    for (double lon = 0; lon <= 180; lon += 5)
                        Assert(RM_TidalSunGlowMath.GlowAt(lat, lon, band) == RM_TidalSunGlowMath.GlowAt(lat, -lon, band)
                            && RM_TidalSunGlowMath.GlowAt(lat, lon, band) == RM_TidalSunGlowMath.GlowAt(-lat, lon, band),
                            "glow not symmetric at lat " + lat + " lon " + lon);
                Assert(RM_TidalSunGlowMath.GlowFromElevation(35.4, band) > 0.99f, "home tile 17011 (sun 35.4 deg) not full day");
                Assert(RM_TidalSunGlowMath.GlowAt(0, 90, band) <= 0.6f && RM_TidalSunGlowMath.GlowAt(0, -90, band) <= 0.6f,
                    "a terminator reads day");
                Assert(RM_TidalSunGlowMath.GlowAt(0, 80, band) > 0.6f && RM_TidalSunGlowMath.GlowAt(0, -80, band) > 0.6f,
                    "arc 80 (sun 10 deg up) reads night");
                Assert(RM_TidalSunGlowMath.GlowFromElevation(-3.0, 0f) == 0f, "dusk band 0: below the horizon is not dark");
                // TWILIGHT_BAND_DECIDE_HOW_FAR_DUSK_REACHES: owner, by card 2026-10-20 -> "12 degrees" (nautical).
                Assert(band == 12f, "default dusk band is " + band + ", the owner's card says 12");
                // Continuous across the band at every slider width: no step at the horizon or at -band.
                foreach (float w in new[] { 1f, 6f, 12f, 18f })
                {
                    float last = RM_TidalSunGlowMath.GlowFromElevation(-90.0, w);
                    for (double e = -90.0 + 0.01; e <= 90.0; e += 0.01)
                    {
                        float g = RM_TidalSunGlowMath.GlowFromElevation(e, w);
                        // smoothstep's steepest slope is 1.5 * 0.6 / band per degree; the day side's is ~0.014
                        Assert(Math.Abs(g - last) < 0.01f * 0.9f / w + 0.0005f, "glow jumps " + (g - last) + " at " + e + " deg, band " + w);
                        last = g;
                    }
                }
                Assert(Math.Abs(RM_TidalSunGlowMath.GlowFromElevation(-6.0, 12f) - 0.3f) < 1e-4f, "mid-band (-6 of 12) is not half of 0.6");
            });
            Case("tidal lock preset guard: restores only a locked save with no preset on Worldbuilder (TIDAL_LOCK_FIX_PRESET_NAME_WAS_MISSING)", () =>
            {
                string[] presets = { null, "", "TidallyLocked", "Default", "SomeOtherPreset" };
                string[] saved = { null, "", "TidallyLocked", "Default", "Unknown", "tidallylocked" };
                int restored = 0;
                foreach (bool on in new[] { false, true })
                    foreach (bool wb in new[] { false, true })
                        foreach (string p in presets)
                            foreach (string s in saved)
                            {
                                string r = RM_TidalLockPresetKernel.PresetToRestore(on, wb, p, s);
                                bool want = on && wb && string.IsNullOrEmpty(p) && s == "TidallyLocked";
                                Assert(want ? r == "TidallyLocked" : r == null,
                                    "on=" + on + " wb=" + wb + " preset=" + (p ?? "null") + " saved=" + (s ?? "null") + " -> " + (r ?? "null"));
                                if (r != null) restored++;
                            }
                Assert(restored == 2, "expected exactly 2 restoring inputs (preset null and empty), got " + restored);
            });
            Case("moving shade: clearing the old rectangle and casting the new leaves no trail", () =>
            {
                int w = 40, h = 40;
                float[] g = new float[w * h];
                RM_MovingShadeMath.CastBody(g, w, h, 10, 10, 1, true, 0f, 1f, 5f, 0.6f, 1f);
                RM_MovingShadeMath.ShadowBounds(w, h, 10, 10, 1, true, 0f, 1f, 5f, out int a0, out int b0, out int a1, out int b1);
                RM_MovingShadeMath.ClearRect(g, w, h, a0, b0, a1, b1);
                RM_MovingShadeMath.CastBody(g, w, h, 30, 10, 1, true, 0f, 1f, 5f, 0.6f, 1f);
                for (int z = 0; z < h; z++)
                    for (int x = 0; x < 20; x++)
                        Assert(g[z * w + x] == 0f, "stale shade left at " + x + "," + z);
                Assert(g[10 * w + 30] == 1f, "new body cell not shaded");
            });

            Case("moving shade: the gloomcast is a moving caster, the shadow cools like a rock's", () =>
            {
                var doc = new System.Xml.XmlDocument();
                doc.Load(System.IO.Path.Combine(FindModsRoot(), "LongShade", "Defs", "ThingDefs_Races", "RM_LongShade_Gloomcast.xml"));
                System.Xml.XmlNode td = doc.SelectSingleNode("//ThingDef[defName='RM_Gloomcast']");
                Assert(td != null, "RM_Gloomcast missing");
                float hgt = F(td, "comps/li[@Class='RimMandrake.CreatureBehaviors.RM_CompProperties_ShadowCaster']/castShadeHeight", 0f);
                float depth = F(td, "comps/li[@Class='RimMandrake.CreatureBehaviors.RM_CompProperties_ShadowCaster']/castShadeDepth", 1f);
                Assert(hgt > 0f, "RM_Gloomcast casts no moving shade");
                float ex = RM_SunHeatMath.WithCover(RM_SunHeatMath.Exposure(true, 0f, 0f), depth);
                Assert(HeatstrokeStep(OutdoorC + RM_SunHeatMath.HeatOffset(ex, 30f, 1f, 1f, 70f), HumanSafeMax) == 0f,
                    "a pawn in the gloomcast's shadow still gains Heatstroke");
            });

            // ── TREE_SHADE_SELFTEST_PROVE_FOREST_IS_SHADE (design tree_shade_model_2026-10-19.md §6) ──
            // The raster below (ForestRaster) is the loop of RM_MapComponent_ShadeGrid.Recompute for trees, through the
            // same shipped calls: trunk strip = CastInto(ShadowLength(hc, cot E, 16)), crown = CastCrown, merged by max.
            Case("tree crowns: the same tree at the same E casts the same footprint in every biome", () =>
            {
                foreach (Type t in new[] { typeof(RM_TreeCrown) })
                {
                    foreach (System.Reflection.MethodInfo m in t.GetMethods(System.Reflection.BindingFlags.Public | System.Reflection.BindingFlags.Static))
                    {
                        foreach (System.Reflection.ParameterInfo p in m.GetParameters())
                        {
                            Assert(p.ParameterType.IsPrimitive && !p.Name.ToLowerInvariant().Contains("biome"),
                                t.Name + "." + m.Name + " takes a non-geometry input '" + p.Name + "'");
                        }
                    }
                }
                float[] first = null;
                foreach (string biome in new[] { "RM_Greentide", "RM_Miasma", "RM_FeverWood", "RM_Webwork", "RM_Contagion", "RM_Stillsand" })
                {
                    float[] g = ForestRaster(41, 41, new List<Tree> { new Tree(20, 30, 1.5f, 3.8f, 1f) }, 39f, 0f, -1f, true, 1f);
                    if (first == null) first = g;
                    Assert(SameGrid(first, g), "the footprint differs for " + biome);
                }
            });

            Case("tree crowns: at E 90 the disc lies under the crown; at E 14 it moves hc x cot 14, capped at 16", () =>
            {
                float hc = RM_TreeCrown.Height(4f, RM_TreeCrown.HeightFactorDefault);
                RM_SunHeatMath.CrownFootprint(10, 10, hc, 0f, -1f, RM_SunHeatMath.ShadowLengthPerHeight(90f), 16f, out float ox, out float oz);
                Assert(Math.Abs(ox - 10f) < 1e-4f && Math.Abs(oz - 10f) < 1e-3f, "at E 90 the disc is at " + ox + "," + oz);
                float cot14 = RM_SunHeatMath.ShadowLengthPerHeight(14f);
                RM_SunHeatMath.CrownFootprint(10, 40, hc, 0f, -1f, cot14, 16f, out ox, out oz);
                Assert(Math.Abs((40f - oz) - hc * cot14) < 1e-3f && Math.Abs(ox - 10f) < 1e-4f, "at E 14 the offset is " + (40f - oz) + ", want " + hc * cot14);
                float hcGiant = RM_TreeCrown.Height(16f, 0.79f);
                RM_SunHeatMath.CrownFootprint(10, 40, hcGiant, 0f, -1f, cot14, 16f, out ox, out oz);
                Assert(Math.Abs((40f - oz) - 16f) < 1e-3f, "a giant's crown at E 14 lands " + (40f - oz) + " cells away, not the cap 16");
                // The disc under the crown at E 90: every cell within r of the root, and none beyond. r is the bar's
                // r = 0.8 x s / 2 (inv_tree_crowns, design §4.2), with k = 0.8 written here and read neither from
                // RM_TreeCrown.RadiusFactorDefault nor from RM_TreeCrown.Radius, so a wrong default factor or a wrong
                // kernel radius moves the cast disc away from it (blind look LOOK-DirectSun-blind_round-1-9c9562).
                float r = 0.8f * 4f / 2f;
                Assert(RM_TreeCrown.RadiusFactorDefault == 0.8f, "the default crown radius factor is " + RM_TreeCrown.RadiusFactorDefault + ", the bar's is 0.8");
                Assert(Math.Abs(RM_TreeCrown.Radius(4f, RM_TreeCrown.RadiusFactorDefault) - r) < 1e-4f, "the crown radius of a 4-cell tree is " + RM_TreeCrown.Radius(4f, RM_TreeCrown.RadiusFactorDefault) + ", want 0.8 x s / 2 = " + r);
                float[] g = ForestRaster(21, 21, new List<Tree> { new Tree(10, 10, 4f, 4f, 1f) }, 90f, 0f, -1f, true, 1f);
                for (int z = 0; z < 21; z++)
                    for (int x = 0; x < 21; x++)
                    {
                        bool inside = (x - 10) * (x - 10) + (z - 10) * (z - 10) <= r * r;
                        Assert(inside == (g[z * 21 + x] >= 0.999f), "cell " + x + "," + z + " at E 90: shade " + g[z * 21 + x] + ", inside the disc " + inside);
                    }
                // The trunk strip is about 4 x hc at E 14.
                float strip = RM_SunHeatMath.ShadowLength(hc, cot14, 16f);
                Assert(Math.Abs(strip - 4.01f * hc) < 0.1f * hc, "the trunk strip at E 14 is " + strip + " for hc " + hc);
                Console.WriteLine("  E 14: crown offset " + (hc * cot14).ToString("0.0") + " cells for a 4-cell tree, the giant's capped at 16");
            });

            Case("drawn crown shadow: the greatbole's soft disc sits on the cells its crown shades, down-sun, and only with a sun vector", () =>
            {
                // RIMMANDRAKE_TRY_RENDERED_CROWN_SHADOW_ON_ONE_GIANT_TREE. A grown greatbole (drawn 12 to 16, factors 0.97 /
                // 0.79 from Patches/RM_TreeCrowns_Giants.xml) at E 14 and E 40 with the sun from four bearings.
                foreach (float drawn in new[] { 12f, 16f })
                    foreach (float elev in new[] { 14f, 40f, 89f })
                        foreach (var dir in new[] { (0f, -1f), (1f, 0f), (-0.6f, 0.8f), (0.7071f, 0.7071f) })
                        {
                            const int W = 81;
                            float r = RM_TreeCrown.Radius(drawn, 0.97f);
                            float hc = RM_TreeCrown.Height(drawn, 0.79f);
                            float cot = RM_SunHeatMath.ShadowLengthPerHeight(elev);
                            float[] g = new float[W * W];
                            RM_SunHeatMath.CastCrown(g, W, W, 40, 40, r, hc, dir.Item1, dir.Item2, cot, 16f, 1f, null, 0);
                            RM_SunHeatMath.CrownShadowQuad(40, 40, r, hc, dir.Item1, dir.Item2, cot, 16f, out float sx, out float sz, out float half);
                            int raised = 0;
                            for (int z = 0; z < W; z++)
                                for (int x = 0; x < W; x++)
                                {
                                    if (g[z * W + x] < 0.999f) continue;
                                    raised++;
                                    float dx = x + 0.5f - sx, dz = z + 0.5f - sz;
                                    float d = (float)Math.Sqrt(dx * dx + dz * dz) / half;
                                    Assert(RM_SunHeatMath.CrownShadowAlpha(d, RM_SunHeatMath.CrownShadowCore) >= 0.999f,
                                        "drawn " + drawn + " E " + elev + ": shaded cell " + x + "," + z + " is outside the drawn shadow's dark core (d " + d + ")");
                                }
                            Assert(raised > 0, "no cell shaded");
                            // The drawn disc fades within one cell outside the shaded cells: its edge is no more than the
                            // penumbra beyond the crown radius.
                            Assert(Math.Abs(half - r - RM_SunHeatMath.CrownShadowPenumbra) < 1e-4f, "half side " + half + " for r " + r);
                            // Down-sun: the drawn centre moved along the shadow vector, by the same offset the grid casts.
                            RM_SunHeatMath.CrownFootprint(40, 40, hc, dir.Item1, dir.Item2, cot, 16f, out float ox, out float oz);
                            Assert(Math.Abs(sx - (ox + 0.5f)) < 1e-4f && Math.Abs(sz - (oz + 0.5f)) < 1e-4f, "drawn centre " + sx + "," + sz + " vs footprint " + ox + "," + oz);
                            float along = (sx - 40.5f) * dir.Item1 + (sz - 40.5f) * dir.Item2;
                            Assert(elev > 80f || along > 1f, "E " + elev + ": the drawn shadow is not down-sun (" + along + ")");
                        }
                // The soft edge: full inside the core, falling, 0 at the edge and beyond.
                Assert(RM_SunHeatMath.CrownShadowAlpha(0f, 0.85f) == 1f && RM_SunHeatMath.CrownShadowAlpha(0.85f, 0.85f) == 1f, "core not full");
                Assert(RM_SunHeatMath.CrownShadowAlpha(1f, 0.85f) == 0f && RM_SunHeatMath.CrownShadowAlpha(1.3f, 0.85f) == 0f, "edge not clear");
                float prev = 1f;
                for (float d = 0.85f; d <= 1f; d += 0.01f)
                {
                    float a = RM_SunHeatMath.CrownShadowAlpha(d, 0.85f);
                    Assert(a <= prev + 1e-6f, "the edge is not falling at " + d);
                    prev = a;
                }
                // Overlapping shadows make one shadow, not a darker one: the drawn layer keeps the max of the discs (a real
                // shadow is the union of what blocks the sun). Two greatbole discs 6 cells apart, 3 texels per cell.
                {
                    const int TW = 120, TH = 90;
                    const float T = 3f;
                    float[] a = new float[TW * TH];
                    RM_SunHeatMath.StampCrownShadow(a, TW, TH, T, 17f, 15f, 6.8f, RM_SunHeatMath.CrownShadowCore, 1f);
                    float[] one = (float[])a.Clone();
                    RM_SunHeatMath.StampCrownShadow(a, TW, TH, T, 23f, 15f, 6.8f, RM_SunHeatMath.CrownShadowCore, 1f);
                    float maxA = 0f;
                    int grew = 0;
                    for (int k = 0; k < a.Length; k++)
                    {
                        if (a[k] > maxA) maxA = a[k];
                        if (a[k] > one[k] + 1e-6f) grew++;
                    }
                    Assert(maxA <= 1f + 1e-6f, "two overlapping discs reach alpha " + maxA + ": they stack");
                    Assert(grew > 0, "the second disc added nothing");
                    int mid = (int)(15f * T) * TW + (int)(20f * T);
                    Assert(Math.Abs(a[mid] - 1f) < 1e-6f, "the overlap's centre reads " + a[mid] + ", want exactly one shadow (1)");
                    // The stamp agrees with the quad: inside the core 1, beyond the half side 0, scaled by opacity.
                    float[] b = new float[TW * TH];
                    RM_SunHeatMath.StampCrownShadow(b, TW, TH, T, 17f, 15f, 6.8f, RM_SunHeatMath.CrownShadowCore, 0.3f);
                    int c0 = (int)(15f * T) * TW + (int)(17f * T);
                    int far = (int)(15f * T) * TW + (int)((17f + 7f) * T);
                    Assert(Math.Abs(b[c0] - 0.3f) < 1e-6f && b[far] == 0f, "opacity 0.3: centre " + b[c0] + ", outside " + b[far]);
                    // A disc off the edge of the map writes only inside it (no index fault).
                    RM_SunHeatMath.StampCrownShadow(b, TW, TH, T, -3f, 28f, 6.8f, RM_SunHeatMath.CrownShadowCore, 1f);
                    RM_SunHeatMath.StampCrownShadow(b, TW, TH, T, 39f, 29f, 6.8f, RM_SunHeatMath.CrownShadowCore, 1f);
                }
                // The gate: tree crowns on, a sun vector, the flagged species, a crown that casts. Each missing one: no draw.
                Assert(RM_SunHeatMath.DrawsCrownShadow(true, true, true, 1f), "the greatbole under a fixed sun draws no shadow");
                Assert(!RM_SunHeatMath.DrawsCrownShadow(false, true, true, 1f), "crowns off still draw");
                Assert(!RM_SunHeatMath.DrawsCrownShadow(true, false, true, 1f), "no sun vector still draws");
                Assert(!RM_SunHeatMath.DrawsCrownShadow(true, true, false, 1f), "an unflagged species draws");
                Assert(!RM_SunHeatMath.DrawsCrownShadow(true, true, true, 0f), "a crown that casts nothing draws");
            });

            Case("tree crowns: a seedling casts by its drawn size, leafless thins it, the dial scales it, off casts only the trunk", () =>
            {
                float sSeed = RM_SunHeatMath.DrawnSize(1f, 3f, 12f, 0.1f);
                float sFull = RM_SunHeatMath.DrawnSize(1f, 3f, 12f, 1f);
                Assert(Math.Abs(sSeed - 3.9f) < 1e-4f && Math.Abs(sFull - 12f) < 1e-4f, "drawn size " + sSeed + " / " + sFull);
                Assert(Math.Abs(RM_SunHeatMath.DrawnSize(2f, 3f, 12f, 1f) - 24f) < 1e-4f, "drawSize.x does not scale the drawn size");
                int seed = Covered(ForestRaster(61, 61, new List<Tree> { new Tree(30, 50, 3f, 12f, 0.1f) }, 45f, 0f, -1f, true, 1f));
                int full = Covered(ForestRaster(61, 61, new List<Tree> { new Tree(30, 50, 3f, 12f, 1f) }, 45f, 0f, -1f, true, 1f));
                Assert(seed > 0 && full > 4 * seed, "a seedling covers " + seed + " cells and the grown tree " + full);
                Assert(Math.Abs(RM_SunHeatMath.CrownOpacity(1f, true, RM_TreeCrown.LeaflessFactor, 1f) - 0.3f) < 1e-6f, "leafless is not x 0.3");
                Assert(Math.Abs(RM_SunHeatMath.CrownOpacity(1f, false, RM_TreeCrown.LeaflessFactor, 0.5f) - 0.5f) < 1e-6f, "the dial does not scale");
                Assert(RM_SunHeatMath.CrownOpacity(1f, false, RM_TreeCrown.LeaflessFactor, 0f) == 0f, "dial 0 still shades");
                float[] off = ForestRaster(61, 61, new List<Tree> { new Tree(30, 50, 3f, 12f, 1f) }, 45f, 0f, -1f, false, 1f);
                int offCells = 0;
                for (int i = 0; i < off.Length; i++) if (off[i] > 0f) offCells++;
                float hcFull = RM_TreeCrown.Height(12f, RM_TreeCrown.HeightFactorDefault);
                Assert(offCells > 0 && offCells <= (int)Math.Ceiling(hcFull) + 1, "canopy off still casts " + offCells + " cells (want the trunk strip)");
                Console.WriteLine("  seedling " + seed + " cells, grown " + full + " cells, canopy off " + offCells + " (the trunk)");
            });

            Case("tree crowns: a synthetic dense Greentide forest is mostly shade, at least 60%", () =>
            {
                // Design §6 T2 (ruling option (a) of RIMMANDRAKE_RULE_TREE_SHADE_T2_MIASMA_MUD_GROWS_NO_FOREST): a dense
                // forest map is mostly shade. The stand-in is the design §2.2 estimate's ordinary-tree forest, 3.8-cell
                // trees at 0.70, growth uniform 0.3-1, at the Greentide's E 45. The live census
                // (design/specs/2026-11-26-tree-crowns/canopy_census_2026-11-26.md) measured a real Greentide map at
                // 0.974. No Miasma clause and no estimate clause: the estimate puts trees on every cell, and the
                // Miasma's mud grows few (0.274 measured).
                var greentide = SyntheticForest(200, 200, 0.70, new[] { new Spec(1f, 1.5f, 3.8f) }, 1);
                double g = Covered(ForestRaster(200, 200, greentide, 45f, 0f, -1f, true, 1f)) / 40000.0;
                Console.WriteLine("  covered: Greentide stand-in " + g.ToString("0.00"));
                Assert(g >= 0.60, "a dense forest is not mostly shade: " + g);
            });

            Case("tree crowns: a 7x7 clearing is sunlit at its centre once hc x cot E + r falls short of its edge", () =>
            {
                // Full-grown 3.8-cell trees on every cell outside a 7x7 clearing. The edge tree up-sun stands 4 cells from
                // the centre; its crown disc (r 1.52) lands hc x cot E (hc 1.9) closer. Geometry gives sun at the centre
                // iff 4 - 1.9 cot E > 1.52, that is E > 37.5 degrees (design §6 T2 guessed 30).
                const int n = 41, c = 20;
                var trees = new List<Tree>();
                for (int z = 0; z < n; z++)
                    for (int x = 0; x < n; x++)
                        if (Math.Abs(x - c) > 3 || Math.Abs(z - c) > 3) trees.Add(new Tree(x, z, 3.8f, 3.8f, 1f));
                foreach (float e in new[] { 38f, 45f, 60f, 75f, 90f })
                {
                    float centre = ForestRaster(n, n, trees, e, 0f, -1f, true, 1f)[c * n + c];
                    Assert(centre == 0f, "the clearing's centre is shaded " + centre + " at E " + e);
                }
                float at30 = ForestRaster(n, n, trees, 30f, 0f, -1f, true, 1f)[c * n + c];
                Assert(at30 > 0.99f, "at E 30 the up-sun edge tree's crown should cover the centre (geometry), shade " + at30);
                Console.WriteLine("  clearing centre: full sun at E >= 38, shaded at E 30 by the up-sun edge crown");
            });

            Case("tree crowns: removing a tree and recomputing clears its footprint; growing it widens it", () =>
            {
                var trees = new List<Tree> { new Tree(10, 40, 1.5f, 3.8f, 1f), new Tree(40, 40, 3f, 12f, 0.3f) };
                float[] both = ForestRaster(61, 61, trees, 45f, 0f, -1f, true, 1f);
                float[] one = ForestRaster(61, 61, trees.GetRange(0, 1), 45f, 0f, -1f, true, 1f);
                float[] alone = ForestRaster(61, 61, trees.GetRange(1, 1), 45f, 0f, -1f, true, 1f);
                for (int i = 0; i < both.Length; i++)
                {
                    Assert(!(alone[i] > 0f && one[i] == 0f && both[i] == 0f), "the felled tree's cell was never shaded");
                    Assert(one[i] == 0f || both[i] > 0f, "a cell lost its shade from the tree that stayed");
                    if (alone[i] > 0f && i % 61 > 25) Assert(one[i] == 0f, "the felled tree's shade remains at cell " + i);
                }
                trees[1] = new Tree(40, 40, 3f, 12f, 1f);
                int grown = Covered(ForestRaster(61, 61, trees.GetRange(1, 1), 45f, 0f, -1f, true, 1f));
                Assert(grown > Covered(alone), "growth did not widen the shade: " + Covered(alone) + " -> " + grown);
            });

            Case("tree crowns: a 275x275 raster at Greentide density stays within the cell work of the 15 ms bar", () =>
            {
                // T5 (design/RimMandrake/tree_shade_model_2026-10-19.md: Recompute on a 275x275 map at full Greentide
                // density takes at most 15 ms). Danger: a raster whose work grows (a lost cap, a disc or lee too big, a
                // tree cast twice) makes every shade-grid Recompute a hitch. This case once gated on a Stopwatch: 7.2 ms
                // here at 706b847a97e, then 15.12..23.13 ms in 7 of 13 runs on SteveDesktop (bundle_0_1_0.md) and 17.1..19.8
                // ms on a host at load 12 (blind look LOOK-DirectSun-blind_round-1-ef6539), so every selftest_sun_heat.py
                // row read red whatever the mod did. It now counts the raster's work, which no host's load changes: the
                // cells that each tree's lee (CastInto) and crown disc (CastCrown) write, each tree cast alone by the shipped
                // kernels on a scratch grid. Budget: this forest's work at the 7.2 ms reading, scaled to the bar's 15 ms
                // (WorkAtSevenPointTwoMs x 15 / 7.2). The per-cell cost (a slower inner loop) is not counted here; the live
                // check C_tick_cost (jawa/map_comp_timing) times the real Recompute in game.
                // RM_Greentide stand-in: 0.79 caster cells, 3% greatbole 12-16 (factors 0.97 / 0.79), 10% veluthar and
                // kaddrath 8-11.5, the rest 1.5-3.8.
                // This forest's work at fe348b3ba24: lee 158941 + crown 851947. The kernels are those of the 7.2 ms reading
                // (706b847a97e) but for CastInto's rounding (76258dc84e6), which moves at most one lee cell a tree.
                const long WorkAtSevenPointTwoMs = 1010888;
                long budget = (long)Math.Floor(WorkAtSevenPointTwoMs * 15.0 / 7.2);
                var forest = SyntheticForest(275, 275, 0.79, new[] { new Spec(0.03f, 12f, 16f, 0.97f, 0.79f), new Spec(0.10f, 8f, 11.5f), new Spec(0.87f, 1.5f, 3.8f) }, 3);
                const int S = 97, C = 48;   // a lee and a crown reach at most 16 + 16 + r < 26 cells from the trunk
                var scratch = new float[S * S];
                float cot = RM_SunHeatMath.ShadowLengthPerHeight(45f);
                long lee = 0, crown = 0;
                int edge = 0;
                Func<long> sweep = () =>
                {
                    long n = 0;
                    for (int i = 0; i < scratch.Length; i++)
                    {
                        if (scratch[i] == 0f) continue;
                        n++;
                        int x = i % S, z = i / S;
                        if (x == 0 || z == 0 || x == S - 1 || z == S - 1) edge++;
                        scratch[i] = 0f;
                    }
                    return n;
                };
                for (int k = 0; k < forest.Count; k++)
                {
                    Tree t = forest[k];
                    float sz = RM_SunHeatMath.DrawnSize(1f, t.vmin, t.vmax, t.growth);
                    float hc = RM_TreeCrown.Height(sz, t.hf);
                    RM_SunHeatMath.CastInto(scratch, S, S, C, C, 0f, -1f, RM_SunHeatMath.ShadowLength(hc, cot, 16f), 0.6f);
                    lee += sweep();
                    float o = RM_SunHeatMath.CrownOpacity(t.opacity, t.leafless, RM_TreeCrown.LeaflessFactor, 1f);
                    RM_SunHeatMath.CastCrown(scratch, S, S, C, C, RM_TreeCrown.Radius(sz, t.rf), hc, 0f, -1f, cot, 16f, o, null, k);
                    crown += sweep();
                }
                long work = lee + crown;
                // Information only, never a gate: the wall time of the whole raster (best of 3 after a warm-up).
                ForestRaster(275, 275, forest, 45f, 0f, -1f, true, 1f);
                double best = double.MaxValue;
                for (int k = 0; k < 3; k++)
                {
                    var sw = System.Diagnostics.Stopwatch.StartNew();
                    ForestRaster(275, 275, forest, 45f, 0f, -1f, true, 1f);
                    sw.Stop();
                    best = Math.Min(best, sw.Elapsed.TotalMilliseconds);
                }
                Console.WriteLine("  T5 WORK: " + forest.Count + " trees on 275x275, lee " + lee + " + crown " + crown + " = " + work
                                  + " cells (budget " + budget + "); wall time " + best.ToString("0.00") + " ms on this host (read, not judged)");
                Assert(edge == 0, edge + " cell(s) of a single tree's lee or crown reached " + C + " cells from its trunk (the cap is 16)");
                Assert(work <= budget, "the raster writes " + work + " cells, over the " + budget + " that the 15 ms bar allows");
            });

            Case("tree crowns: a rebuilt grid from the same trees is bit-identical, in any order", () =>
            {
                var forest = SyntheticForest(120, 120, 0.6, new[] { new Spec(0.1f, 7f, 12f), new Spec(0.9f, 1.5f, 3.8f) }, 4);
                // Every third tree leafless (crown 0.3): overlapping crowns of two depths, so only a max is order-free.
                for (int i = 0; i < forest.Count; i += 3) { Tree t = forest[i]; t.leafless = true; forest[i] = t; }
                float[] a = ForestRaster(120, 120, forest, 41f, 0.6f, -0.8f, true, 1f);
                float[] b = ForestRaster(120, 120, forest, 41f, 0.6f, -0.8f, true, 1f);
                var shuffled = new List<Tree>(forest);
                var rng = new Random(9);
                for (int i = shuffled.Count - 1; i > 0; i--) { int j = rng.Next(i + 1); Tree t = shuffled[i]; shuffled[i] = shuffled[j]; shuffled[j] = t; }
                float[] c = ForestRaster(120, 120, shuffled, 41f, 0.6f, -0.8f, true, 1f);
                Assert(SameGrid(a, b), "two rebuilds differ");
                Assert(SameGrid(a, c), "a rebuild in another order differs (a loaded save iterates its things in its own order)");
            });

            // DirectSun 0.1.0 (design/concepts/DirectSun/version/bundle_0_1_0.md step 2; tree.json checks
            // C_settings_defaults and C_no_condition_lengthens). Read from the shipped settings file: its field
            // initialisers ARE the shipped behaviour (RM_CreatureBehaviorsSettings.SnapshotDefaults reads them for every
            // Reset), so each row's Scribe default must say the same, or a player who never touched the row loads
            // another value than a fresh install runs.
            Case("C_settings_defaults", () =>
            {
                string src = ReadShipped("CreatureBehaviors", "Source", "RM_CreatureBehaviorsMod.cs");
                List<string> rows = GroupNames(src, "Direct Sun");
                Assert(rows.Count > 0, "no settings group titled \"Direct Sun\"");
                // rule R_new_rows: two plain on/off rows, default on, in the Direct Sun group
                foreach (string nw in new[] { "mountainShadeEnabled", "shadeTakesLightEnabled" })
                {
                    Assert(rows.Contains(nw), "the Direct Sun group lists no row " + nw + " (rule R_new_rows)");
                }
                // Direct Sun's rows outside its group: the shade gear (plan.md structure) and the shade grid's switches
                foreach (string other in new[] { "parasolShadeEnabled", "shadeTentEnabled", "decoyShadeEnabled", "sunShieldEnabled",
                                                 "shadeGridEnabled", "movingShadeEnabled" })
                {
                    if (!rows.Contains(other)) rows.Add(other);
                }
                foreach (string f in rows)
                {
                    string init = FieldInit(src, f), scribe = ScribeDefault(src, f);
                    Assert(init != null, f + ": no public static field with an initialiser");
                    Assert(scribe != null, f + ": not saved under its own key (no Scribe_Values.Look(ref " + f + ", \"" + f + "\", ...))");
                    Assert(init == scribe, f + ": the field ships " + init + " but a save without the row loads " + scribe);
                    Assert(HasWidget(src, f), f + ": no row on the settings screen (no checkbox or slider writes it)");
                }
                // inv_settings: "In the group 'Direct Sun', all shipped on", and the parasol, shade tent, shade grid and
                // moving shade rows ship on. The field = Scribe check above is blind to a row shipped off in both
                // (blind look LOOK-DirectSun-blind_round-1-387495: sandGlareEnabled and shadeHopEnabled planted off
                // passed), so the shipped value of every such on/off row is pinned here.
                {
                    var shipOn = new List<string>();
                    foreach (string f in GroupNames(src, "Direct Sun"))
                    {
                        if (System.Text.RegularExpressions.Regex.IsMatch(src, "public static bool " + f + "\\s*=")) shipOn.Add(f);
                    }
                    Assert(shipOn.Count > 0, "no on/off row read in the Direct Sun group (renamed? read the file; the check is blind to it)");
                    shipOn.AddRange(new[] { "parasolShadeEnabled", "shadeTentEnabled", "shadeGridEnabled", "movingShadeEnabled" });
                    foreach (string f in shipOn)
                    {
                        Assert(FieldInit(src, f) == "true", f + ": the row ships " + (FieldInit(src, f) ?? "no initialiser")
                            + " (inv_settings: it ships on)");
                    }
                }
                Assert(FieldInit(src, "decoyShadeEnabled") == "false", "the decoy tarp ships on (next version: off as shipped)");
                Assert(FieldInit(src, "mountainShadeEnabled") == "true", "mountain shade ships off (R_new_rows: default on)");
                Assert(FieldInit(src, "shadeTakesLightEnabled") == "true", "shade taking light ships off (R_new_rows: default on)");
                Assert(RowText(src, "decoyShadeEnabled", labelOnly: true).Contains("(next version)"), "the decoy row's label does not say next version");
                Assert(RowText(src, "mountainShadeEnabled").Contains("next rebuild"),
                       "the mountain row does not say it acts on a loaded map at its next rebuild (R_new_rows)");
                Console.WriteLine("  C_settings_defaults READ: " + rows.Count + " Direct Sun rows, field = Scribe default and a screen row each");
            });

            Case("C_no_condition_lengthens", () =>
            {
                string grid = ReadShipped("CreatureBehaviors", "Source", "RM_MapComponent_ShadeGrid.cs");
                // every write of the length per height: the geometry alone
                int writes = 0;
                foreach (System.Text.RegularExpressions.Match m in System.Text.RegularExpressions.Regex.Matches(grid,
                         @"\bsunLengthPerHeight\s*([*/+-]?=)(?!=)\s*([^;]+);"))
                {
                    string w = m.Groups[1].Value + " " + m.Groups[2].Value.Trim();
                    Assert(w == "= RM_SunHeatMath.ShadowLengthPerHeight(sunElevationDeg)",
                           "the shadow length per height is written by something other than the sun's height: sunLengthPerHeight " + w);
                    writes++;
                }
                Assert(writes > 0, "no write of sunLengthPerHeight found in RM_MapComponent_ShadeGrid.cs (renamed? read the file)");
                // Every way a shipped shadow's length is fed (blind look LOOK-DirectSun-blind_round-1-63b88a: a rain factor
                // put on the length-per-height ARGUMENT of a ShadowLength call passed the write check above). In every shipped
                // C# file of the mod (the kernels' own bodies left out: they pass their parameters on), each length-per-height
                // argument of a cast kernel is the sun's sunLengthPerHeight or the crown's cot read from it, each cast length
                // is len, and len and cot are written only from those.
                {
                    var kernels = new HashSet<string> { "RM_SunHeatMath.cs", "RM_MountainShadeMath.cs", "RM_MovingShadeMath.cs" };
                    // (method, argument index, the one argument allowed)
                    var rules = new[]
                    {
                        Tuple.Create("ShadowLength", 1, "sunLengthPerHeight"), Tuple.Create("CastBand", 6, "sunLengthPerHeight"),
                        Tuple.Create("moving.Refresh", 8, "sunLengthPerHeight"), Tuple.Create("CastCrown", 9, "cot"),
                        Tuple.Create("CrownShadowQuad", 6, "cot"), Tuple.Create("CrownFootprint", 5, "cot"),
                        Tuple.Create("CastInto", 7, "len"), Tuple.Create("CastBody", 9, "len"), Tuple.Create("ShadowBounds", 8, "len"),
                    };
                    // the fewest calls of each that the shipped grid and moving layer hold (a rename reads as blind, not green)
                    var least = new Dictionary<string, int> { { "ShadowLength", 4 }, { "CastBand", 1 }, { "moving.Refresh", 1 }, { "CastCrown", 2 },
                                                              { "CrownShadowQuad", 2 }, { "CastInto", 3 }, { "CastBody", 1 }, { "ShadowBounds", 1 } };
                    var count = new Dictionary<string, int>();
                    var lenForms = new HashSet<string> { "SL", "directional ? SL : 0f", "p.fallbackLeeCells", "Mathf.Max(len, 1f)" };
                    string dir = System.IO.Path.Combine(FindModsRoot(), "CreatureBehaviors", "Source");
                    int files = 0;
                    foreach (string f in System.IO.Directory.GetFiles(dir, "*.cs", System.IO.SearchOption.TopDirectoryOnly))
                    {
                        string name = System.IO.Path.GetFileName(f);
                        if (kernels.Contains(name)) continue;
                        string code = MaskCode(System.IO.File.ReadAllText(f));
                        files++;
                        bool casts = false;
                        foreach (var r in rules)
                        {
                            foreach (List<string> args in CallArgs(code, r.Item1))
                            {
                                casts = true;
                                count[r.Item1] = (count.TryGetValue(r.Item1, out int c) ? c : 0) + 1;
                                Assert(args.Count > r.Item2, name + ": " + r.Item1 + "(" + string.Join(", ", args) + ") has no argument " + r.Item2);
                                // the grid's read-only property is the same number, 0 with no sun direction
                                Assert((args[r.Item2] == "grid.SunLengthPerHeight" ? "sunLengthPerHeight" : args[r.Item2]) == r.Item3, name + ": " + r.Item1 + " is fed '" + args[r.Item2] + "' where only " + r.Item3
                                    + " may stand (a shadow's length is the sun's height and the caster's, nothing else)");
                            }
                        }
                        foreach (System.Text.RegularExpressions.Match m in System.Text.RegularExpressions.Regex.Matches(code,
                                 @"\bsunLengthPerHeight\s*([*/+-]?=)(?!=)\s*([^;]+);"))
                        {
                            string w = m.Groups[1].Value + " " + System.Text.RegularExpressions.Regex.Replace(m.Groups[2].Value.Trim(), @"\s+", " ");
                            Assert(w == "= RM_SunHeatMath.ShadowLengthPerHeight(sunElevationDeg)",
                                   name + ": the shadow length per height is written by something other than the sun's height: sunLengthPerHeight " + w);
                        }
                        if (!casts) continue;
                        foreach (System.Text.RegularExpressions.Match m in System.Text.RegularExpressions.Regex.Matches(code,
                                 @"(?<![\w.])(len|cot)\s*([*/+-]?=)(?!=)\s*([^;]+);"))
                        {
                            string op = m.Groups[2].Value;
                            string rhs = System.Text.RegularExpressions.Regex.Replace(m.Groups[3].Value.Trim(), @"\s+", " ");
                            if (m.Groups[1].Value == "cot")
                            {
                                Assert(op == "=" && rhs == "directional ? sunLengthPerHeight : 0f", name + ": cot is written as 'cot " + op + " " + rhs + "'");
                                continue;
                            }
                            string form = rhs;
                            foreach (List<string> a in CallArgs(rhs, "RM_SunHeatMath.ShadowLength"))
                                form = form.Replace("RM_SunHeatMath.ShadowLength(" + string.Join(", ", a) + ")", "SL");
                            Assert(op == "=" && lenForms.Contains(form), name + ": len is written as 'len " + op + " " + rhs + "' (allowed: "
                                + string.Join(" | ", lenForms) + ", SL = a ShadowLength call)");
                        }
                    }
                    foreach (var kv in least)
                    {
                        int got = count.TryGetValue(kv.Key, out int c) ? c : 0;
                        Assert(got >= kv.Value, "only " + got + " call(s) of " + kv.Key + " found in the shipped files (at least " + kv.Value
                            + "): renamed or moved? read the files; the lint is blind to it");
                    }
                    Console.WriteLine("  C_no_condition_lengthens READ: " + files + " shipped files; " + string.Join(", ",
                        new List<string>(count.Keys).ConvertAll(k => k + " " + count[k])) + " calls, each fed only the sun's length per height");
                }
                // the geometry itself: cot E, from the shipped function
                foreach (float e in new[] { 1f, 5f, 14f, 30f, 45f, 60f, 85f, 89f })
                {
                    double cot = 1.0 / Math.Tan(e * Math.PI / 180.0);
                    Assert(Math.Abs(RM_SunHeatMath.ShadowLengthPerHeight(e) - cot) < 1e-3 * Math.Max(1.0, cot),
                           "ShadowLengthPerHeight(" + e + ") = " + RM_SunHeatMath.ShadowLengthPerHeight(e) + ", cot E = " + cot);
                }
                Console.WriteLine("  C_no_condition_lengthens READ: " + writes + " writes of the length per height, each the geometry");
            });


            // ── DirectSun 0.1.0, bundle step 1: the mountain layer and the light share, run on the SHIPPED kernels
            // (RM_MountainShadeMath.cs) against a hand-made roof grid. The range of situations: E 1..89 degrees, the
            // shadow's bearing at the 8 octants and 8 off-axis bearings, lone ridges 3..8 cells wide and massifs 30 and 40 wide,
            // an edge of one cell (a wall's height), a roof strip removed mid-edge, a mass running off the map. Left out:
            // real generated terrain and the drawing (sc_mountain_bulk_and_height, mountain_band_drawn: live), the
            // live roof grid's write path (RoofGrid.SetRoof patch: live, sc_mountain_mined_and_unroofed).
            Case("C_mountain_fake_map", () =>
            {
                const int W = 200, H = 140;
                float tip = 0.6f; // the shade grid's ShadowTipShade
                Func<bool[]> fresh = () => new bool[W * H];
                Action<bool[], int, int, int, int> roof = (m, x0, x1, z0, z1) =>
                {
                    for (int z = z0; z <= z1; z++) for (int x = x0; x <= x1; x++) m[z * W + x] = true;
                };
                // ridge x 20..22, z 10..40; massif x 20..59, z 60..110; an unroofed outcrop is not in the mask at all.
                bool[] mass = fresh();
                roof(mass, 20, 22, 10, 40);
                roof(mass, 20, 59, 60, 110);
                Func<bool[], float, float, float, float[]> band = (m, e, dx, dz) =>
                {
                    var hts = new float[W * H];
                    RM_MountainShade.Heights(m, W, H, RM_MountainShade.DefaultSteepness, RM_MountainShade.DefaultPeak, hts);
                    var b = new float[W * H];
                    RM_MountainShade.CastBand(hts, m, W, H, dx, dz, RM_SunHeatMath.ShadowLengthPerHeight(e), tip, b);
                    return b;
                };
                // The bar, read where the band exists (blind look LOOK-DirectSun-blind_round-1-63b88a): at EVERY integer
                // sun height, a lone ridge 3..8 cells wide that throws any band throws fewer cells than a massif 30 or
                // 40 wide. The rule is the bar's own, fixed here, and takes nothing from the kernel's tuning constants:
                // the earlier sweep sampled 9 suns and took its strict region from atan(DefaultSlope), so a flatter
                // default relaxed it, and it stepped over E 55..70 where the shipped massif tied a ridge. A strip map
                // (the mass fills every row, so its depth runs along x alone) long enough that no band reaches its edge.
                {
                    const int SW = 1600, SH = 3, SX = 20;
                    Func<int, float, int> strip = (wide, e) =>
                    {
                        bool[] m = new bool[SW * SH];
                        for (int z = 0; z < SH; z++) for (int x = SX; x < SX + wide; x++) m[z * SW + x] = true;
                        var hts = new float[SW * SH]; var b = new float[SW * SH];
                        RM_MountainShade.Heights(m, SW, SH, RM_MountainShade.DefaultSteepness, RM_MountainShade.DefaultPeak, hts);
                        RM_MountainShade.CastBand(hts, m, SW, SH, 1f, 0f, RM_SunHeatMath.ShadowLengthPerHeight(e), tip, b);
                        int len = RM_MountainShade.RunLength(b, SW, SH, SX + wide - 1, 1, 1, 0);
                        Assert(SX + wide - 1 + len < SW - 1, "the strip map is too short: a " + wide + "-wide mass's band reaches its edge at E " + e);
                        return len;
                    };
                    int rows = 0, worst = int.MaxValue; string worstAt = "";
                    var prev = new Dictionary<int, int>();
                    for (int ei = 1; ei <= 89; ei++)
                    {
                        var now = new Dictionary<int, int>();
                        foreach (int wide in new[] { 3, 4, 5, 6, 7, 8, 30, 40 }) now[wide] = strip(wide, ei);
                        foreach (int massif in new[] { 30, 40 })
                        {
                            for (int wide = 3; wide <= 8; wide++)
                            {
                                if (now[wide] == 0) continue;
                                rows++;
                                Assert(now[massif] > now[wide], "at E " + ei + " a lone ridge " + wide + " wide throws " + now[wide]
                                    + " band cells and a massif " + massif + " wide " + now[massif] + ": the massif's band is not longer than the ridge's");
                                if (now[massif] - now[wide] < worst) { worst = now[massif] - now[wide]; worstAt = "E " + ei + ", massif " + massif + " vs ridge " + wide; }
                            }
                        }
                        // longer where the sun stands lower: no band grows as the sun rises
                        if (ei > 1)
                            foreach (var kv in now)
                                Assert(kv.Value <= prev[kv.Key], "a " + kv.Key + "-wide mass's band grows from " + prev[kv.Key] + " to " + kv.Value + " cells as the sun rises to E " + ei);
                        prev = now;
                    }
                    Assert(rows > 100, "only " + rows + " (E, ridge) rows where a ridge throws a band: the sweep is blind");
                    Console.WriteLine("  C_mountain_fake_map WORST: massif band less ridge band " + worst + " cell(s) at " + worstAt
                        + ", over " + rows + " (E 1..89, ridge 3..8, massif 30/40) rows where the ridge throws a band (limit: > 0)");
                }
                foreach (float e in new[] { 3f, 10f, 20f, 30f, 45f, 60f, 70f, 75f, 85f })
                {
                    float[] b = band(mass, e, 1f, 0f);
                    int ridge = RM_MountainShade.RunLength(b, W, H, 22, 25, 1, 0);
                    int massif = RM_MountainShade.RunLength(b, W, H, 59, 85, 1, 0);
                    // the same rule on the square map (the massif's band may stop at the map's edge, at E 3)
                    Assert(ridge == 0 || massif > ridge, "at E " + e + " the massif's band (" + massif + ") is not longer than the ridge's (" + ridge + ")");
                    // the up-sun side reads no band
                    Assert(!(b[85 * W + 19] > 0f), "at E " + e + " the up-sun side of the massif reads band shade");
                    Console.WriteLine("  C_mountain_fake_map READ: E " + e + " ridge band " + ridge + " cells, massif band " + massif + " cells");
                }
                // each band longer at E 10 than at E 30
                float[] b10 = band(mass, 10f, 1f, 0f), b30 = band(mass, 30f, 1f, 0f);
                Assert(RM_MountainShade.RunLength(b10, W, H, 22, 25, 1, 0) > RM_MountainShade.RunLength(b30, W, H, 22, 25, 1, 0), "the ridge's band is not longer at E 10 than at E 30");
                Assert(RM_MountainShade.RunLength(b10, W, H, 59, 85, 1, 0) > RM_MountainShade.RunLength(b30, W, H, 59, 85, 1, 0), "the massif's band is not longer at E 10 than at E 30");
                // the same over every bearing: a massif and a ridge as discs, so each bearing sees the same shape
                int bearings = 0;
                foreach (float deg in new[] { 0f, 45f, 90f, 135f, 180f, 225f, 270f, 315f, 20f, 70f, 110f, 160f, 200f, 250f, 290f, 340f })
                {
                    float r = (float)(deg * Math.PI / 180.0);
                    float dx = (float)Math.Cos(r), dz = (float)Math.Sin(r);
                    bool[] discs = fresh();
                    for (int z = 0; z < H; z++) for (int x = 0; x < W; x++)
                    {
                        float a = (x - 50) * (x - 50) + (z - 70) * (z - 70), c = (x - 150) * (x - 150) + (z - 70) * (z - 70);
                        if (a <= 18 * 18 || c <= 2.2f * 2.2f) discs[z * W + x] = true;
                    }
                    foreach (float e in new[] { 10f, 30f })
                    {
                        float[] b = band(discs, e, dx, dz);
                        int big = RayRun(b, discs, W, H, 50, 70, dx, dz), small = RayRun(b, discs, W, H, 150, 70, dx, dz);
                        Assert(big > small, "bearing " + deg + " E " + e + ": the massif's band (" + big + ") is not longer than the ridge's (" + small + ")");
                        Assert(small > 0, "bearing " + deg + " E " + e + ": the small mass throws no band");
                    }
                    bearings++;
                }
                Console.WriteLine("  C_mountain_fake_map READ: " + bearings + " bearings x 2 E, the massif longer than the ridge at each");
                // an edge one cell deep stands a wall's height: it throws the cells a wall's lee throws (RM_SunHeatMath.CastInto),
                // and an unroofed outcrop is not in the mask: the layer writes nothing near it (its lee is the thing path's,
                // a wall's height, R_outcrop_is_rock).
                int edgeWorst = 0;
                foreach (float e in new[] { 10f, 20f, 30f, 45f, 60f, 80f })
                {
                    bool[] edge = fresh();
                    roof(edge, 100, 100, 30, 30);
                    float[] b = band(edge, e, 1f, 0f);
                    var wall = new float[W * H];
                    RM_SunHeatMath.CastInto(wall, W, H, 100, 30, 1f, 0f,
                        RM_SunHeatMath.ShadowLength(1f, RM_SunHeatMath.ShadowLengthPerHeight(e), 16f), tip);
                    int bl = RM_MountainShade.RunLength(b, W, H, 100, 30, 1, 0), wl = RM_MountainShade.RunLength(wall, W, H, 100, 30, 1, 0);
                    // The wall's cast fades its tip to nothing past 0.75 of its length (CastInto), the band's ends at the
                    // shadow's near edge: the two agree within that one tip cell.
                    Assert(Math.Abs(bl - wl) <= 1, "at E " + e + " a one-cell mass throws " + bl + " cells, a wall's lee " + wl + " (more than the one tip cell apart)");
                    edgeWorst = Math.Max(edgeWorst, Math.Abs(bl - wl));
                }
                Console.WriteLine("  C_mountain_fake_map WORST: a one-cell mass against a wall's lee, " + edgeWorst + " cell(s) apart over 6 E (limit: 1, the tip cell)");
                {
                    float[] none = band(fresh(), 10f, 1f, 0f);
                    int any = 0; foreach (float v in none) if (v > 0f) any++;
                    Assert(any == 0, "with no mountain roof (an unroofed outcrop) the layer wrote " + any + " cells");
                }
                // a massif mined out under its roof: the roof is the only input, so the band is the unmined band. Model the mine
                // as the roof grid read again after the rock is gone: the same roof, the same band, cell by cell.
                {
                    float[] before = band(mass, 20f, 1f, 0f);
                    bool[] mined = (bool[])mass.Clone(); // the rock is not an input; the roof stays
                    float[] after = band(mined, 20f, 1f, 0f);
                    for (int i = 0; i < W * H; i++) Assert(before[i] == after[i], "the mined massif's band differs at cell " + i);
                }
                // a strip of edge cells with its roof removed stops counting: the band behind the strip is shorter, the rest unchanged
                {
                    float[] before = band(mass, 20f, 1f, 0f);
                    bool[] cut = (bool[])mass.Clone();
                    for (int z = 80; z <= 90; z++) for (int x = 50; x <= 59; x++) cut[z * W + x] = false;
                    float[] after = band(cut, 20f, 1f, 0f);
                    int behindBefore = 0; for (int x = 60; x < W; x++) if (before[85 * W + x] > 0f) behindBefore++;
                    int beyondStrip = 0; for (int x = 60; x < W; x++) if (after[85 * W + x] > 0f) beyondStrip++;
                    Assert(beyondStrip < behindBefore, "the band behind the unroofed strip is not shorter (" + beyondStrip + " vs " + behindBefore + ")");
                    // rows far from the strip are unchanged
                    for (int z = 60; z <= 70; z++) for (int x = 60; x < W; x++)
                        Assert(before[z * W + x] == after[z * W + x], "a band cell far from the strip changed at (" + x + "," + z + ")");
                    Console.WriteLine("  C_mountain_fake_map READ: roof strip removed, the band behind it " + behindBefore + " -> " + beyondStrip + " cells, rows 60-70 unchanged");
                }
                // no cast cap: at E 3 the massif's band reaches the map edge (12 x cot 3 = 229 cells > the 140 left)
                {
                    float[] b3 = band(mass, 3f, 1f, 0f);
                    int run = RM_MountainShade.RunLength(b3, W, H, 59, 85, 1, 0);
                    Assert(run == W - 1 - 59, "at E 3 the massif's band stops at " + run + " cells, not the map edge (" + (W - 1 - 59) + ")");
                    Console.WriteLine("  C_mountain_fake_map READ: E 3 band " + run + " cells, to the map edge (no cap; the thing path caps at 16)");
                }
                // R_drawn_band_one_layer: StampBandShadow stamps band cells at cell centres and max-joins with crowns
                {
                    const int sw = 30, sh = 20, tpc = 3;
                    bool[] sm = new bool[sw * sh];
                    for (int z = 5; z <= 14; z++) for (int x = 2; x <= 7; x++) sm[z * sw + x] = true;
                    var shh = new float[sw * sh];
                    var sb = new float[sw * sh];
                    RM_MountainShade.Heights(sm, sw, sh, RM_MountainShade.DefaultSteepness, RM_MountainShade.DefaultPeak, shh);
                    int bCells = RM_MountainShade.CastBand(shh, sm, sw, sh, 1f, 0f, RM_SunHeatMath.ShadowLengthPerHeight(30f), tip, sb);
                    Assert(bCells > 0, "small massif cast no band");
                    var alpha = new float[sw * tpc * sh * tpc];
                    // Stamp a crown overlapping the band first; max-join must never exceed 1.
                    RM_SunHeatMath.StampCrownShadow(alpha, sw * tpc, sh * tpc, tpc, 10.5f, 10.5f, 3f, RM_SunHeatMath.CrownShadowCore, 0.9f);
                    int stamped = RM_MountainShade.StampBandShadow(alpha, sw * tpc, sh * tpc, tpc, sb, sw, sh);
                    Assert(stamped == bCells, "StampBandShadow counted " + stamped + " cells, band had " + bCells);
                    int bandHit = 0, openZero = 0;
                    for (int z = 0; z < sh; z++) for (int x = 0; x < sw; x++)
                    {
                        float a = alpha[(z * tpc + tpc / 2) * (sw * tpc) + (x * tpc + tpc / 2)];
                        Assert(a >= 0f && a <= 1f + 1e-6f, "drawn shadow alpha out of [0,1]: " + a);
                        if (sb[z * sw + x] > 0f) { Assert(a >= sb[z * sw + x] - 1e-5f, "band cell (" + x + "," + z + ") not drawn"); bandHit++; }
                        else if (Math.Abs(x - 10) > 4 || Math.Abs(z - 10) > 4) { Assert(a == 0f, "open cell (" + x + "," + z + ") drew " + a); openZero++; }
                    }
                    Assert(bandHit == bCells && openZero > 0, "drawn band coverage mismatch");
                    // Empty band stamps 0 cells and leaves alpha untouched.
                    var emptyAlpha = new float[sw * tpc * sh * tpc];
                    Assert(RM_MountainShade.StampBandShadow(emptyAlpha, sw * tpc, sh * tpc, tpc, new float[sw * sh], sw, sh) == 0, "empty band stamped cells");
                    Console.WriteLine("  C_mountain_fake_map READ: StampBandShadow matched " + bandHit + "/" + bCells + " band cells, max-joined with crown <= 1");
                }
            });

            Case("StampBandShadow_even_cell_centres", () =>
            {
                foreach (int tpc in new[] { 2, 4 })
                {
                    int size = 3 * tpc;
                    var band = new float[9];
                    band[4] = 1f;
                    var alpha = new float[size * size];
                    RM_MountainShade.StampBandShadow(alpha, size, size, tpc, band, 3, 3);
                    int mid = size / 2;
                    for (int z = mid - 1; z <= mid; z++)
                    for (int x = mid - 1; x <= mid; x++)
                    {
                        float a = alpha[z * size + x];
                        Assert(a == 1f, "isolated centre at " + tpc + " texels per cell drew " + a);
                    }

                    band[5] = 0.45f;
                    Array.Clear(alpha, 0, alpha.Length);
                    int tip = mid * size + mid + tpc;
                    alpha[tip] = 0.8f;
                    RM_MountainShade.StampBandShadow(alpha, size, size, tpc, band, 3, 3);
                    Assert(alpha[tip - 1] == 0.45f, "full shade bled into tip centre");
                    Assert(alpha[tip] == 0.8f, "tip overwrote stronger crown");
                }
            });

            Case("StampBandShadow_edge_is_crisp_not_a_two_cell_fade", () =>
            {
                // Walk look D2 (2026-12-15): raw bilinear interpolation of the band fades linearly over a full cell
                // (leaving a 1-2 cell smoke-like edge where the band end cannot be read). The edge must transition
                // crisply (< 0.5 cells between alpha 0.05 and 0.95) while matching band[cell] at every cell centre.
                const int sw = 12, sh = 6, tpc = 10;
                var sb = new float[sw * sh];
                for (int z = 0; z < sh; z++)
                    for (int x = 0; x < 6; x++)
                        sb[z * sw + x] = 1f;
                // Also include a tip-shade cell on row z=3 at x=6 to verify exact tip value at cell centre.
                sb[3 * sw + 6] = 0.45f;
                var alpha = new float[sw * tpc * sh * tpc];
                int n = RM_MountainShade.StampBandShadow(alpha, sw * tpc, sh * tpc, tpc, sb, sw, sh);
                Assert(n == 6 * sh + 1, "expected " + (6 * sh + 1) + " cells, got " + n);
                int row = (1 * tpc + tpc / 2) * (sw * tpc);
                int midTexels = 0;
                for (int tx = 5 * tpc + tpc / 2; tx <= 6 * tpc + tpc / 2; tx++)
                {
                    float a = alpha[row + tx];
                    if (a > 0.05f && a < 0.95f) midTexels++;
                }
                float widthCells = (float)midTexels / tpc;
                Assert(widthCells < 0.5f, "band edge fade spans " + widthCells.ToString("F2") + " cells (want < 0.50)");
                float tipCentre = alpha[(3 * tpc + tpc / 2) * (sw * tpc) + (6 * tpc + tpc / 2)];
                Assert(Math.Abs(tipCentre - 0.45f) < 1e-4f, "tip cell centre alpha " + tipCentre + ", want 0.45");
                float openCentre = alpha[(1 * tpc + tpc / 2) * (sw * tpc) + (7 * tpc + tpc / 2)];
                Assert(openCentre == 0f, "open cell centre alpha " + openCentre + ", want 0");
            });

            Case("C_band_rebuild_equal", () =>
            {
                // A band rebuilt from the same roof grid, after a save and a reload (the roof grid round-tripped through its
                // def names), in any order of other work, equals the first band cell by cell. The layer saves nothing.
                const int W = 160, H = 120;
                var rnd = new Random(20261205);
                int cases = 0;
                for (int trial = 0; trial < 12; trial++)
                {
                    bool[] mass = new bool[W * H];
                    int blobs = 3 + rnd.Next(5);
                    for (int k = 0; k < blobs; k++)
                    {
                        int cx = rnd.Next(W), cz = rnd.Next(H), r = 2 + rnd.Next(25);
                        for (int z = 0; z < H; z++) for (int x = 0; x < W; x++)
                            if ((x - cx) * (x - cx) + (z - cz) * (z - cz) <= r * r) mass[z * W + x] = true;
                    }
                    string[] saved = new string[W * H];
                    for (int i = 0; i < W * H; i++) saved[i] = mass[i] ? (rnd.Next(2) == 0 ? "RoofRockThick" : "RoofRockThin") : (rnd.Next(4) == 0 ? "RoofConstructed" : "");
                    bool[] loaded = new bool[W * H];
                    for (int i = 0; i < W * H; i++) loaded[i] = saved[i] == "RoofRockThick" || saved[i] == "RoofRockThin";
                    float e = 2f + (float)rnd.NextDouble() * 80f;
                    float deg = (float)rnd.NextDouble() * 360f;
                    float dx = (float)Math.Cos(deg * Math.PI / 180.0), dz = (float)Math.Sin(deg * Math.PI / 180.0);
                    float lph = RM_SunHeatMath.ShadowLengthPerHeight(e);
                    var h1 = new float[W * H]; var b1 = new float[W * H];
                    RM_MountainShade.Heights(mass, W, H, RM_MountainShade.DefaultSteepness, RM_MountainShade.DefaultPeak, h1);
                    RM_MountainShade.CastBand(h1, mass, W, H, dx, dz, lph, 0.6f, b1);
                    // other work between: a band at another sun into the same buffers, then the rebuild
                    var h2 = new float[W * H]; var b2 = new float[W * H];
                    RM_MountainShade.Heights(loaded, W, H, RM_MountainShade.DefaultSteepness, RM_MountainShade.DefaultPeak, h2);
                    RM_MountainShade.CastBand(h2, loaded, W, H, -dz, dx, RM_SunHeatMath.ShadowLengthPerHeight(45f), 0.6f, b2);
                    RM_MountainShade.Heights(loaded, W, H, RM_MountainShade.DefaultSteepness, RM_MountainShade.DefaultPeak, h2);
                    RM_MountainShade.CastBand(h2, loaded, W, H, dx, dz, lph, 0.6f, b2);
                    for (int i = 0; i < W * H; i++)
                        Assert(b1[i] == b2[i], "trial " + trial + ": the rebuilt band differs at cell " + i + " (" + b1[i] + " vs " + b2[i] + ")");
                    cases++;
                }
                // Spread recompute slicing (RIMMANDRAKE_SPREAD_SHADE_GRID_RECOMPUTE_OVER_ITS_INTERVAL): every cell
                // visited exactly once across DefaultSlices, and a sliced cast produces the exact same grid.
                foreach (int total in new[] { 1, 63, 64, 65, 14400, 62500, 75625 })
                {
                    var seen = new int[total];
                    for (int s = 0; s < RM_ShadeSweepKernel.DefaultSlices; s++)
                    {
                        RM_ShadeSweepKernel.SliceRange(total, s, RM_ShadeSweepKernel.DefaultSlices, out int a, out int b);
                        Assert(a >= 0 && b >= a && b <= total, "invalid slice range [" + a + "," + b + ") for " + total);
                        for (int i = a; i < b; i++) seen[i]++;
                    }
                    for (int i = 0; i < total; i++) Assert(seen[i] == 1, "cell " + i + " of " + total + " visited " + seen[i] + " times");
                }
                Console.WriteLine("  C_band_rebuild_equal READ: " + cases + " random roof grids, E 2..82, any bearing: rebuild equals the first, cell by cell; 7 map sizes sliced cleanly across " + RM_ShadeSweepKernel.DefaultSlices + " slices");
            });

            Case("C_light_share", () =>
            {
                // R_light_share on the shipped RM_LightShare, with vanilla's own light curve (PlantUtility.GrowthRateFactorFor_Light
                // is GenMath.InverseLerp(growMinGlow, growOptimalGlow, glow), read via RimSage 2026-12-05).
                Func<float, float, float, float> F = (min, opt, glow) => GenMath.InverseLerp(min, opt, glow);
                float floor = RM_LightShare.DefaultDiffuseFloor;
                // the sun's share: 1 in the open, falls with shade, never under the floor
                foreach (float fl in new[] { 0f, 0.2f, floor, 0.8f, 1f })
                {
                    float prev = 2f;
                    for (int k = 0; k <= 20; k++)
                    {
                        float s = k / 20f, sh = RM_LightShare.SunShare(s, fl);
                        Assert(sh <= prev + 1e-6f, "the share rises with shade at floor " + fl + " shade " + s);
                        Assert(sh >= fl - 1e-6f, "the share " + sh + " falls under the floor " + fl);
                        prev = sh;
                    }
                    Assert(Math.Abs(RM_LightShare.SunShare(0f, fl) - 1f) < 1e-6f, "open ground does not keep the whole sun");
                    Assert(Math.Abs(RM_LightShare.SunShare(1f, fl) - fl) < 1e-6f, "full shade does not read the floor");
                }
                // a crop that grows in the sun grows slower in shade and never stops, at every sky glow it grows by
                int read = 0; float worst = 1f; string worstAt = "";
                foreach (var crop in new[] { new[] { 0.51f, 1f }, new[] { 0.3f, 1f }, new[] { 0.7f, 1f } })
                {
                    for (float sky = 0.3f; sky <= 1.0001f; sky += 0.05f)
                    {
                        float sun = F(crop[0], crop[1], sky);
                        if (!(sun > 0f)) continue;
                        for (int k = 1; k <= 10; k++)
                        {
                            float s = k / 10f;
                            float lamp = 0f;
                            float v = RM_LightShare.PlantLightFactor(sun, sun, F(crop[0], crop[1], lamp), s, floor, true);
                            Assert(v < sun, "a shaded crop (min " + crop[0] + ", sky " + sky + ", shade " + s + ") grows as fast as in the sun");
                            Assert(v > 0f, "a shaded crop stops (min " + crop[0] + ", sky " + sky + ", shade " + s + ")");
                            if (v / sun < worst) { worst = v / sun; worstAt = "min " + crop[0] + " sky " + sky.ToString("0.00") + " shade " + s; }
                            read++;
                        }
                    }
                }
                Console.WriteLine("  C_light_share READ: " + read + " crop x sky x shade cases; worst shaded/sun factor " + worst.ToString("0.000") + " at " + worstAt + " (limit: > 0 and < 1; the floor " + floor + ")");
                // a lamp's light above the share wins: a sun lamp (glow 1) feeds a shaded crop as the sun does
                {
                    float sun = F(0.51f, 1f, 1f), lamp = F(0.51f, 1f, 1f);
                    float v = RM_LightShare.PlantLightFactor(Math.Max(sun, lamp), sun, lamp, 1f, floor, true);
                    Assert(Math.Abs(v - sun) < 1e-6f, "a sun-lamp crop in full shade reads " + v + ", the sun row " + sun);
                    float dim = F(0.51f, 1f, 0.5f); // a plain lamp (vanilla caps lamp glow at 0.5) gives a 0.51 crop nothing
                    float v2 = RM_LightShare.PlantLightFactor(sun, sun, dim, 0.5f, floor, true);
                    Assert(Math.Abs(v2 - sun * RM_LightShare.SunShare(0.5f, floor)) < 1e-6f, "a dim lamp under the share changed the shaded light");
                }
                // off: vanilla's light exactly, whatever the shade; no shade: vanilla's light exactly
                foreach (float s in new[] { 0f, 0.3f, 1f })
                {
                    Assert(RM_LightShare.PlantLightFactor(0.77f, 0.77f, 0f, s, floor, false) == 0.77f, "off, the light is not vanilla's at shade " + s);
                }
                Assert(RM_LightShare.PlantLightFactor(0.77f, 0.77f, 0f, 0f, floor, true) == 0.77f, "with no shade the light is not vanilla's");
                // a tree's own crown is left out: where its own crown tops the cell it reads the shade without crowns
                Assert(RM_LightShare.ShadeForSelf(0.9f, 0.2f, true) == 0.2f, "a tree reads its own crown");
                Assert(RM_LightShare.ShadeForSelf(0.9f, 0.2f, false) == 0.9f, "a tree under another tree's crown does not read it");
                // a panel: in sun 1, wholly in the band the floor, partly shaded between
                Assert(RM_LightShare.PanelFactor(new[] { 0f, 0f, 0f, 0f }, 4, floor, true) == 1f, "a panel in sun loses output");
                float band = RM_LightShare.PanelFactor(new[] { 1f, 1f, 1f, 1f }, 4, floor, true);
                float part = RM_LightShare.PanelFactor(new[] { 1f, 1f, 0f, 0f }, 4, floor, true);
                Assert(Math.Abs(band - floor) < 1e-6f && part > band && part < 1f, "panel factors: band " + band + ", part " + part);
                Assert(RM_LightShare.PanelFactor(new[] { 1f, 1f, 1f, 1f }, 4, floor, false) == 1f, "off, a shaded panel loses output");
                // the glow grid is never written, and the switch is read: the shipped patch file
                string patch = ReadShipped("CreatureBehaviors", "Source", "RM_LightSharePatches.cs");
                foreach (System.Text.RegularExpressions.Match m in System.Text.RegularExpressions.Regex.Matches(patch, @"glowGrid\s*\.\s*(\w+)"))
                {
                    Assert(m.Groups[1].Value == "GroundGlowAt", "the light share calls glowGrid." + m.Groups[1].Value + " (R_glow_untouched: the glow grid is only read)");
                }
                Assert(!System.Text.RegularExpressions.Regex.IsMatch(patch, @"glowGrid\s*="), "the light share assigns the glow grid");
                Assert(patch.Contains("RM_CreatureBehaviorsSettings.shadeTakesLightEnabled"), "the light share does not read its row");
                string grid = ReadShipped("CreatureBehaviors", "Source", "RM_MapComponent_ShadeGrid.cs");
                Assert(System.Text.RegularExpressions.Regex.IsMatch(grid, @"RM_LightShare\.ShadeForSelf\(castShade\[i\], castNoCrowns\[i\], own\)"),
                       "the shade grid's light shade does not leave a plant's own crown out (RM_LightShare.ShadeForSelf)");
                Assert(System.Text.RegularExpressions.Regex.IsMatch(patch, @"LightShadeAt\(__instance\.Position, __instance|LightShadeAt\(plant\.Position, plant"),
                       "the plant's light does not pass the plant itself to the shade grid (its own crown cannot be left out)");
                Console.WriteLine("  C_light_share READ: share floor " + floor + ", lamp wins, off = vanilla, own crown out, panel band/part/sun " + band.ToString("0.00") + "/" + part.ToString("0.00") + "/1, glow grid only read");
            });

            Case("sun dash: reads weather sun factor and skips gentle or cold sun", () =>
            {
                // RIMMANDRAKE_FIX_SUNDASH_READ_WEATHER_COVER_HEAT_ALREADY_DOES + bar animals_dash_shade:
                // open sun under heavy weather (sunExposureFactor 0.2) or gentle E or cold air does not exceed safeMax.
                float clearFelt = 30f + RM_DirectSun.FeltOffsetC(1f, RM_SunHeatMath.DirectSunOffsetC(55f, 75f), 1f, 1f);
                float bloomFelt = 30f + RM_DirectSun.FeltOffsetC(0.2f, RM_SunHeatMath.DirectSunOffsetC(55f, 75f), 1f, 1f);
                float gentleFelt = 30f + RM_DirectSun.FeltOffsetC(1f, RM_SunHeatMath.DirectSunOffsetC(55f, 5f), 1f, 1f);
                float coldFelt = -10f + RM_DirectSun.FeltOffsetC(1f, RM_SunHeatMath.DirectSunOffsetC(55f, 20f), 1f, 1f);
                Assert(RM_DashMath.NeedsShadeInSun(clearFelt, 45f), "hot high sun did not trigger dash");
                Assert(!RM_DashMath.NeedsShadeInSun(bloomFelt, 45f), "Contagion Bloom (0.2 weather factor) still triggered dash (" + bloomFelt + " C)");
                Assert(!RM_DashMath.NeedsShadeInSun(gentleFelt, 45f), "gentle terminator sun triggered dash (" + gentleFelt + " C)");
                Assert(!RM_DashMath.NeedsShadeInSun(coldFelt, 45f), "cold map triggered dash (" + coldFelt + " C)");
                string hop = ReadShipped("CreatureBehaviors", "Source", "RM_ShadeHop.cs");
                Assert(hop.Contains("RM_WeatherSenseExtension.SunFactor"), "RM_ShadeHop.cs does not read RM_WeatherSenseExtension.SunFactor");
                Assert(hop.Contains("RM_DashMath.NeedsShadeInSun"), "RM_ShadeHop.cs does not gate Eligible on RM_DashMath.NeedsShadeInSun");
                string glare = ReadShipped("CreatureBehaviors", "Source", "RM_GlareBlind.cs");
                Assert(glare.Contains("RM_CreatureBehaviorsSettings.sandGlareEnabled"), "RM_GlareBlind.cs does not check sandGlareEnabled");
                Assert(glare.Contains("grid.GlareFloorAt("), "RM_GlareBlind.cs does not gate glare on natural sand (GlareFloorAt)");
                Assert(glare.Contains("DefaultGlareHediff()"), "RM_GlareBlind.cs does not fall back to RM_GlareBlind on sunlit maps without a biome extension");
                Console.WriteLine("  sun dash READ: clear " + clearFelt.ToString("0.0") + " C (dash), bloom " + bloomFelt.ToString("0.0") + " C / gentle " + gentleFelt.ToString("0.0") + " C / cold " + coldFelt.ToString("0.0") + " C (graze)");
            });

            // ── RIMMANDRAKE_DIRECTSUN_THIS_VERSION_DRAW_THE_REAL_SHADE_FOR (his card of 2026-12-15): the drawn real shade.
            // Geometry first solved in design/concepts/DirectSun/version/evidence/drawn_shade_geometry.py.
            Case("drawn_shade_vector_points_where_the_grid_casts", () =>
            {
                // Every sun: the game's pinned shadow vector is the grid's own shadow direction (the grid's ResolveSun:
                // (-sin b, -cos b)) times cot E clamped. A vector that is off by more than a hundredth of a degree, or
                // of another length, would draw a pawn's shadow where no shade is.
                int suns = 0;
                for (int e = 1; e <= 89; e++)
                {
                    for (int b = 0; b < 360; b += 5)
                    {
                        double rad = b * Math.PI / 180.0;
                        float dx = (float)-Math.Sin(rad), dz = (float)-Math.Cos(rad);
                        float lph = RM_SunHeatMath.ShadowLengthPerHeight(e);
                        Assert(RM_SunHeatMath.PinnedShadowVector(dx, dz, lph, out float vx, out float vz), "no vector at E " + e + " b " + b);
                        double len = Math.Sqrt(vx * vx + vz * vz);
                        double want = Math.Min(RM_SunHeatMath.PinnedShadowMaxLength, Math.Max(RM_SunHeatMath.PinnedShadowMinLength, lph));
                        Assert(Math.Abs(len - want) < 1e-4, "E " + e + " b " + b + ": length " + len + ", want " + want);
                        // sin of the angle between them (cross / len, dx dz unit) under sin 0.01 deg, and the same side
                        double cross = Math.Abs((double)vx * dz - (double)vz * dx) / len;
                        double dot = ((double)vx * dx + (double)vz * dz) / len;
                        Assert(dot > 0 && cross < Math.Sin(0.01 * Math.PI / 180.0), "E " + e + " b " + b + ": vector off the grid's direction");
                        suns++;
                    }
                }
                Assert(!RM_SunHeatMath.PinnedShadowVector(0f, 0f, 1f, out _, out _), "a zero direction gave a vector");
                Assert(!RM_SunHeatMath.PinnedShadowVector(1f, 0f, float.NaN, out _, out _), "an unknown sun gave a vector");
                Console.WriteLine("  drawn shade READ: " + suns + " suns, the pinned vector lies on the grid's direction at cot E within ["
                    + RM_SunHeatMath.PinnedShadowMinLength + ", " + RM_SunHeatMath.PinnedShadowMaxLength + "]");
            });

            Case("drawn_shade_lee_equals_the_grid_at_every_cell_centre", () =>
            {
                // RIMMANDRAKE_DIRECT_SUN_THE_DRAWN_REAL_SHADE_IS_STAIR_STEPPED. A wall, a mast's lee (gear, depth 0.8, 3 cells),
                // a 3x3 tent footprint and a roofed cell in the wall's lee, at every other E and every 15 degrees of bearing,
                // drawn by the shipped StampDrawnShade (each caster's swept footprint) and cast by the shipped CastInto and
                // FillRect (the same shape at cell centres). PASS reads: a shaded cell whose eight neighbours are shaded
                // draws within 0.05 of the grid's shade at its centre; every shaded cell draws visibly (above 0.05); a lit
                // cell beside a shade draws under half the caster's darkness (it is outside the drawn outline), a lit cell
                // with no shaded neighbour draws nothing; a roofed cell draws nothing. FAIL reads: a shade drawn where the
                // grid has none, or none where it has one.
                const int W = 30, H = 30, tpc = RM_SunHeatMath.DrawnTexelsPerCell, TW = W * tpc, TH = H * tpc;
                int suns = 0, shadedCells = 0, interiorCells = 0;
                var lengths = new float[W * H];
                var hard = new float[TW * TH];
                for (int e = 1; e <= 89; e += 2)
                {
                    for (int b = 0; b < 360; b += 15)
                    {
                        double rad = b * Math.PI / 180.0;
                        float dx = (float)-Math.Sin(rad), dz = (float)-Math.Cos(rad);
                        float lph = RM_SunHeatMath.ShadowLengthPerHeight(e);
                        float wl = RM_SunHeatMath.ShadowLength(1f, lph, 16f), ml = Math.Max(1f, RM_SunHeatMath.ShadowLength(3.5f, lph, 16f));
                        var solid = new float[W * H];
                        var gear = new float[W * H];
                        var roof = new float[W * H];
                        var caster = new bool[W * H];
                        var solids = new List<RM_DrawnCaster>();
                        var lee = new List<RM_DrawnCaster>();
                        var rects = new List<RM_DrawnRect>();
                        RM_SunHeatMath.CastInto(solid, W, H, 9, 15, dx, dz, wl, 0.6f);
                        solids.Add(new RM_DrawnCaster(9, 15, wl, 1f));
                        caster[15 * W + 9] = true;
                        for (int k = 0; k < 3; k++)
                        {
                            RM_SunHeatMath.CastInto(gear, W, H, 18 + k, 15, dx, dz, ml, 0.6f, 0.8f);
                            lee.Add(new RM_DrawnCaster(18 + k, 15, ml, 0.8f));
                            caster[15 * W + 18 + k] = true;
                        }
                        RM_SunHeatMath.FillRect(gear, W, H, 13, 3, 15, 5, 0.8f);
                        rects.Add(new RM_DrawnRect(13, 3, 15, 5, 0.8f));
                        int rx = 9 + (int)Math.Round(dx, MidpointRounding.AwayFromZero), rz = 15 + (int)Math.Round(dz, MidpointRounding.AwayFromZero);
                        roof[rz * W + rx] = 1f;
                        int drawn = RM_SunHeatMath.StampDrawnShade(hard, TW, TH, tpc, W, H, solids.ToArray(), lee.ToArray(), rects.ToArray(), dx, dz, 0.6f, roof, lengths,
                            out _, out _, out _, out _);
                        Assert(drawn == 5, "E " + e + " b " + b + ": " + drawn + " casters drawn, want 5");
                        Func<int, int, float> g = (x, z) => Math.Max(solid[z * W + x], gear[z * W + x]);
                        for (int z = 1; z < H - 1; z++) for (int x = 1; x < W - 1; x++)
                        {
                            int i = z * W + x;
                            if (caster[i]) continue;
                            float a = hard[(z * tpc + tpc / 2) * TW + x * tpc + tpc / 2];
                            string at = "E " + e + " b " + b + " cell (" + x + "," + z + "): drawn " + a + ", grid " + g(x, z);
                            if (roof[i] > 0f)
                            {
                                Assert(a == 0f, at + ": a roofed cell is drawn");
                                continue;
                            }
                            bool inner = true, beside = false;
                            for (int nz = -1; nz <= 1; nz++) for (int nx = -1; nx <= 1; nx++)
                            {
                                int j = (z + nz) * W + x + nx;
                                bool shaded = g(x + nx, z + nz) > 0f;
                                if (!(shaded && roof[j] <= 0f) && !caster[j]) inner = false;
                                if (shaded || caster[j]) beside = true;
                            }
                            if (g(x, z) > 0f)
                            {
                                shadedCells++;
                                Assert(a > 0.05f, at + ": a shaded cell is not drawn");
                                if (inner)
                                {
                                    interiorCells++;
                                    Assert(Math.Abs(a - g(x, z)) <= 0.05f, at + ": the inside of a shade is drawn at another darkness");
                                }
                            }
                            else if (beside)
                            {
                                Assert(a < 0.5f, at + ": a lit cell is drawn inside the outline");
                            }
                            else
                            {
                                Assert(a <= 1e-6f, at + ": a lit cell far from any shade is drawn");
                            }
                        }
                        suns++;
                    }
                }
                Assert(RM_SunHeatMath.StampDrawnShade(null, 1, 1, 5, 1, 1, null, null, null, 1f, 0f, 0.6f, null, new float[1], out _, out _, out _, out _) == 0,
                    "a null layer drew casters");
                Console.WriteLine("  drawn shade READ: " + suns + " suns, " + shadedCells + " shaded cells all drawn, " + interiorCells
                    + " inside cells drawn at the grid's shade; roofed and lit cells draw outside the outline");
            });

            Case("drawn_shade_edges_are_straight_and_cover_the_footprint", () =>
            {
                // His look of 2026-12-15 at the drawn shade: "the bizarre stair-step shade". A wall, a 3-cell mast (lee
                // height 4.5, depth 0.9) and a 3x3 tent, at E 14, 35 and 60 and ten bearings (eight and two off the
                // 45-degree lattice), drawn by the shipped StampDrawnShade with the tip taper off (the outline, not the
                // darkness). Two readings (src/RimMandrake/Utils/two_readings.py; decide by the same third):
                //   edge: the farthest a point of the drawn outline (where the layer reads half the caster's darkness,
                //   sampled bilinearly as the GPU does) stands from the caster's projected footprint's outline, away from
                //   its corners (a soft edge rounds a corner; a step does not stand at a corner). Works: what an outline
                //   on the cell grid reads (the tent, in the same run: cells and outline coincide). Fails: half a cell,
                //   where a step of a cell's size stands off a slanted edge.
                //   area: |drawn area / projected footprint area - 1|. Works 0; fails a quarter of the footprint.
                // The control: the old cell route (the half-step ray's cells, bilinear between cell centres, 3 texels a
                // cell) read in the same run must read FAIL on both, or the check cannot see a staircase.
                float edgeNew = 0f, areaNew = 0f, edgeOld = 0f, areaOld = 0f, edgeGrid = 0f;
                string worstAt = "";
                foreach (string kind in new[] { "tent", "wall", "mast" })
                {
                    foreach (int e in new[] { 14, 35, 60 })
                    {
                        foreach (int b in new[] { 0, 45, 90, 135, 180, 225, 270, 315, 20, 110 })
                        {
                            double rad = b * Math.PI / 180.0;
                            float dx = (float)-Math.Sin(rad), dz = (float)-Math.Cos(rad);
                            float lph = RM_SunHeatMath.ShadowLengthPerHeight(e);
                            float len = kind == "tent" ? 0f : kind == "wall" ? RM_SunHeatMath.ShadowLength(1f, lph, 16f)
                                : Math.Max(1f, RM_SunHeatMath.ShadowLength(4.5f, lph, 16f));
                            float depth = kind == "wall" ? 1f : 0.9f;
                            int W = kind == "mast" && e == 14 ? 40 : 26, H = W;
                            int cx = W / 2 - (int)Math.Round(len * dx / 2f), cz = H / 2 - (int)Math.Round(len * dz / 2f);
                            var cells = new List<int[]>();
                            if (kind == "wall") cells.Add(new[] { cx, cz });
                            if (kind == "mast") for (int k = -1; k <= 1; k++) cells.Add(new[] { cx + k, cz });
                            if (kind == "tent") for (int i = -1; i <= 1; i++) for (int j = -1; j <= 1; j++) cells.Add(new[] { cx + i, cz + j });
                            // new: the shipped drawer
                            int tpc = RM_SunHeatMath.DrawnTexelsPerCell;
                            var hard = new float[W * tpc * H * tpc];
                            var solids = new List<RM_DrawnCaster>();
                            var lee = new List<RM_DrawnCaster>();
                            var rects = new List<RM_DrawnRect>();
                            if (kind == "wall") solids.Add(new RM_DrawnCaster(cx, cz, len, 1f));
                            if (kind == "mast") foreach (int[] c in cells) lee.Add(new RM_DrawnCaster(c[0], c[1], len, depth));
                            if (kind == "tent") rects.Add(new RM_DrawnRect(cx - 1, cz - 1, cx + 1, cz + 1, depth));
                            RM_SunHeatMath.StampDrawnShade(hard, W * tpc, H * tpc, tpc, W, H, solids.ToArray(), lee.ToArray(), rects.ToArray(), dx, dz, 1f, null,
                                new float[W * H], out _, out _, out _, out _);
                            // old: the cell route this replaces
                            var oldCells = new float[W * H];
                            if (kind == "tent") foreach (int[] c in cells) oldCells[c[1] * W + c[0]] = depth;
                            else foreach (int[] c in cells) OldRayCast(oldCells, W, H, c[0], c[1], dx, dz, len, 1f, depth);
                            var oldAlpha = new float[W * 3 * H * 3];
                            RM_MountainShade.StampBandShadow(oldAlpha, W * 3, H * 3, 3, oldCells, W, H);
                            double[] rn = OutlineReadings(hard, tpc, W, H, cells, dx, dz, len, depth, kind == "tent");
                            double[] ro = OutlineReadings(oldAlpha, 3, W, H, cells, dx, dz, len, depth, kind == "tent");
                            if (kind == "tent")
                            {
                                edgeGrid = Math.Max(edgeGrid, (float)rn[0]);
                                continue;
                            }
                            if (rn[0] > edgeNew) { edgeNew = (float)rn[0]; worstAt = kind + " E " + e + " b " + b; }
                            areaNew = Math.Max(areaNew, (float)rn[1]);
                            edgeOld = Math.Max(edgeOld, (float)ro[0]);
                            areaOld = Math.Max(areaOld, (float)ro[1]);
                        }
                    }
                }
                const float EdgeFails = 0.5f, AreaWorks = 0f, AreaFails = 0.25f;
                string eNew = ThirdRule(edgeNew, edgeGrid, EdgeFails), aNew = ThirdRule(areaNew, AreaWorks, AreaFails);
                string eOld = ThirdRule(edgeOld, edgeGrid, EdgeFails), aOld = ThirdRule(areaOld, AreaWorks, AreaFails);
                Console.WriteLine(string.Format(System.Globalization.CultureInfo.InvariantCulture,
                    "  drawn shade READ: edge {0:0.00} cells ({1}, worst {2}), area off {3:0.0%} ({4}); works: an outline on the grid reads {5:0.00}; "
                    + "control, the old cell drawing: edge {6:0.00} cells ({7}), area off {8:0.0%} ({9})",
                    edgeNew, eNew, worstAt, areaNew, aNew, edgeGrid, edgeOld, eOld, areaOld, aOld));
                Assert(eOld == "FAIL" && aOld == "FAIL", "the check cannot see the old staircase: edge " + eOld + ", area " + aOld);
                Assert(eNew == "PASS", "the drawn shade's outline is not straight: " + eNew + " at " + edgeNew + " cells (" + worstAt + ")");
                Assert(aNew == "PASS", "the drawn shade does not cover the projected footprint: " + aNew + " at " + areaNew);
            });

            Case("drawn_shade_parasol_falls_where_the_grid_shades", () =>
            {
                // The second disc lies on the one cell RefreshParasolLayer shades (AdjacentShadowCell from the wearer).
                for (int b = 0; b < 360; b += 5)
                {
                    double rad = b * Math.PI / 180.0;
                    float dx = (float)-Math.Sin(rad), dz = (float)-Math.Cos(rad);
                    Assert(RM_SunHeatMath.ParasolDiscs(dx, dz, 0.75f, 0.4f, out int sx, out int sz, out float wa, out float aa), "no disc at b " + b);
                    Assert(RM_SunHeatMath.AdjacentShadowCell(40, 40, dx, dz, out int ax, out int az), "no adjacent cell at b " + b);
                    Assert(sx == ax - 40 && sz == az - 40, "b " + b + ": disc step (" + sx + "," + sz + ") is not the grid's cell (" + (ax - 40) + "," + (az - 40) + ")");
                    Assert(Math.Abs(wa - 0.75f) < 1e-6f && Math.Abs(aa - 0.3f) < 1e-6f, "b " + b + ": alphas " + wa + ", " + aa);
                }
                Assert(!RM_SunHeatMath.ParasolDiscs(0f, 0f, 0.75f, 0.4f, out _, out _, out _, out _), "a parasol with no sun drew a disc");
            });

            Case("drawn_shade_parasol_tracks_the_cells_that_receive_cover", () =>
            {
                // Walking east from (40,40) to (41,40) before the next refresh moves worn cover to
                // (41,40). The grid still protects (41,40) beside the old position, not (42,40).
                string grid = MaskCode(ReadShipped("CreatureBehaviors", "Source", "RM_MapComponent_ShadeGrid.cs"));
                string drawer = MaskCode(ReadShipped("CreatureBehaviors", "Source", "RM_ShadeOverlay.cs"));
                Assert(drawer.Contains("DrawDisc(w.pawn.Position.ToVector3ShiftedWithAltitude(y), ParasolDiscSize, wearerAlpha)"),
                    "the wearer disc must stay centred on the cell ExposureFor reads during interpolation");
                Assert(grid.Contains("positionAtRefresh = pawn.Position;") &&
                    drawer.Contains("IntVec3 adjacent = w.positionAtRefresh + new IntVec3(sx, 0, sz);") &&
                    System.Text.RegularExpressions.Regex.IsMatch(drawer,
                        @"if\s*\(adjacent\.InBounds\(map\)\)\s*\{\s*DrawDisc\(adjacent\.ToVector3ShiftedWithAltitude\(y\), ParasolDiscSize, adjacentAlpha\)"),
                    "the adjacent disc must stay on the last in-bounds cell stamped by RefreshParasolLayer");
            });

            Case("drawn_shade_wiring_in_the_shipped_files", () =>
            {
                // The map-side wiring that only a live game runs: the pin goes live on a shadow-only map, the base game's
                // building shadows are hidden there, and the drawer stamps the lee. The live check is sc_drawn_shade.
                string pin = ReadShipped("CreatureBehaviors", "Source", "RM_MapComponent_PinnedSun.cs");
                Assert(pin.Contains("if (PinsShadow)"), "the pinned sun event is not made live on a shadow-only map");
                Assert(pin.Contains("RM_SunHeatMath.PinnedShadowVector("), "the shadow-only vector is not the grid's");
                string patches = ReadShipped("CreatureBehaviors", "Source", "RM_PinnedSunPatches.cs");
                Assert(patches.Contains("\"Verse.SectionLayer_SunShadows\"") && patches.Contains("grid.DrawsRealShade"),
                    "the base game's building shadows are not hidden where the real shade is drawn");
                Assert(patches.Contains("AccessTools.PropertyGetter(layer, \"Visible\")") &&
                    MaskCode(patches).Contains("harmony.Patch(visible, postfix: new HarmonyMethod(typeof(RM_PinnedSunPatches), nameof(Postfix_SunShadowsVisible)));"),
                    "SectionLayer_SunShadows.Visible has no registered hide postfix");
                string drawer = ReadShipped("CreatureBehaviors", "Source", "RM_ShadeOverlay.cs");
                Assert(drawer.Contains("RM_SunHeatMath.StampDrawnShade(leeLayer, tw, th, TexelsPerCell, map.Size.x, map.Size.z,")
                    && drawer.Contains("grid.DrawnSolids.ToArray(), grid.DrawnGearLee.ToArray(), grid.DrawnGearRects.ToArray(), dir.x, dir.y, grid.CastTipShade,"),
                    "the drawer does not draw the solids' and the gear's own footprints");
                string gridSrc = MaskCode(ReadShipped("CreatureBehaviors", "Source", "RM_MapComponent_ShadeGrid.cs"));
                Assert(System.Text.RegularExpressions.Regex.Matches(gridSrc, @"[dD]rawnSolids\.Add\(new RM_DrawnCaster\(cell\.x, cell\.z, len, 1f\)\)").Count == 2
                    && gridSrc.Contains("drawnGearLee.Add(new RM_DrawnCaster(c.x, c.z, len, depth));")
                    && gridSrc.Contains("drawnGearRects.Add(new RM_DrawnRect(r.minX, r.minZ, r.maxX, r.maxZ, depth));"),
                    "the grid does not hand every cast it makes to the drawn layer");
            });

            Case("pinned_sun_event_syncs_on_map_update", () =>
            {
                // Toggling drawnShadeEnabled or pinnedSunEnabled off (letting WeatherEventHandler drop the expired
                // event) and back on while paused or mid-interval must re-insert RM_WeatherEvent_PinnedSun on the
                // next frame rather than waiting for TicksGame % CheckIntervalTicks == 0.
                string pin = MaskCode(ReadShipped("CreatureBehaviors", "Source", "RM_MapComponent_PinnedSun.cs"));
                Assert(System.Text.RegularExpressions.Regex.IsMatch(pin,
                    @"public\s+override\s+void\s+MapComponentUpdate\s*\(\s*\)\s*\{[^{}]*if\s*\(\s*Find\.CurrentMap\s*==\s*map\s*\)\s*\{\s*EnsureEventState\s*\(\s*\)\s*;\s*\}"),
                    "RM_MapComponent_PinnedSun.MapComponentUpdate does not call EnsureEventState() on the current map");
            });

            Case("sense_web_detects_carried_and_inventory_eggs", () =>
            {
                // A pawn hauling an egg holds it in pawn.carryTracker.CarriedThing rather than
                // pawn.inventory.innerContainer; ScanAndMark must detect both so egg-haulers are marked.
                string src = MaskCode(ReadShipped("CreatureBehaviors", "Source", "RM_MapComponent_SenseWeb.cs"));
                var m = System.Text.RegularExpressions.Regex.Match(src, @"private\s+void\s+ScanAndMark\s*\(\s*\)\s*\{");
                Assert(m.Success, "RM_MapComponent_SenseWeb.ScanAndMark not found");
                int open = m.Index + m.Length - 1, depth = 0, end = open;
                for (int i = open; i < src.Length; i++)
                {
                    if (src[i] == '{') depth++;
                    else if (src[i] == '}' && --depth == 0) { end = i; break; }
                }
                string body = src.Substring(open, end - open + 1);
                var assign = System.Text.RegularExpressions.Regex.Match(body, @"\bbool\s+carriesEgg\s*=\s*(?<rhs>[^;]+);");
                Assert(assign.Success, "RM_MapComponent_SenseWeb.ScanAndMark has no carriesEgg assignment");
                string rhs = assign.Groups["rhs"].Value;
                Assert(System.Text.RegularExpressions.Regex.IsMatch(rhs, @"pawn\.carryTracker\?\.CarriedThing\?\.def\s*==\s*eggDef"),
                    "carriesEgg does not check pawn.carryTracker?.CarriedThing?.def == eggDef");
                Assert(System.Text.RegularExpressions.Regex.IsMatch(rhs, @"pawn\.inventory\?\.innerContainer\s*!=\s*null\s*&&\s*pawn\.inventory\.innerContainer\.Contains\(\s*eggDef\s*\)"),
                    "carriesEgg does not check pawn.inventory?.innerContainer.Contains(eggDef)");
                Assert(rhs.Contains("||"), "carriesEgg does not combine carried and inventory egg checks with ||");
            });

            // ── shade in the shape of the thing (his walk of 2026-12-24) ──
            // A test picture: an arch, two feet and a bar over a hole (rows 0.25..0.75 of the square).
            float[] archA = new float[RM_SilMask.N * RM_SilMask.N];
            for (int y = 0; y < RM_SilMask.N; y++)
                for (int x = 0; x < RM_SilMask.N; x++)
                {
                    float u = (x + 0.5f) / RM_SilMask.N, v = (y + 0.5f) / RM_SilMask.N;
                    archA[y * RM_SilMask.N + x] = v > 0.25f && v < 0.75f && u > 0.1f && u < 0.9f && (v > 0.6f || u < 0.3f || u > 0.7f) ? 1f : 0f;
                }
            RM_SilMask arch = new RM_SilMask(archA);
            Func<float, float, float, RM_SilCast> archCast = (dx, dz, cot) =>
            {
                RM_SilCast c = new RM_SilCast { mask = arch, quadX = 18f, quadZ = 18f, sizeX = 4f, sizeZ = 4f, depth = 1f, tip = 0.65f };
                RM_SilhouetteShade.Shear(dx, dz, cot, 2f, RM_SilhouetteShade.HeightPerPicture, RM_SilhouetteShade.DepthPerPicture, 16f,
                    out c.kx, out c.kz, out c.flown);
                return c;
            };
            const int SW = 40, ST = 5;
            Func<RM_SilCast[], byte[]> lay = cs =>
            {
                byte[] t = new byte[SW * SW * ST * ST];
                foreach (RM_SilCast c in cs) RM_SilhouetteShade.Stamp(t, SW * ST, SW * ST, ST, 0, 0, c, null);
                return t;
            };
            Action<float, float, float, string> Near = (a, b, e, what) => Assert(Math.Abs(a - b) <= e, what + ": " + a + ", wanted " + b);
            Func<byte[], float, float, float> at = (t, x, z) => t[(int)(z * ST) * SW * ST + (int)(x * ST)] / 255f;

            Case("shape_cover_shades_under_its_cloth_and_down_sun_never_toward_the_sun", () =>
            {
                // a tent's picture, 3 x 3 cells at (20, 20): the cloth is half the square wide, its guy-ropes run to the corners
                float[] a = new float[RM_SilMask.N * RM_SilMask.N];
                for (int i = 0; i < a.Length; i++)
                {
                    float u = (i % RM_SilMask.N + 0.5f) / RM_SilMask.N, v = (i / RM_SilMask.N + 0.5f) / RM_SilMask.N;
                    a[i] = u > 0.25f && u < 0.75f && v > 0.35f && v < 0.7f || Math.Abs(u - v) < 0.02f && v > 0.05f && v < 0.95f ? 1f : 0f;
                }
                RM_SilMask tent = new RM_SilMask(a);
                foreach (float dir in new[] { 1f, -1f })
                {
                    RM_SilCast c = new RM_SilCast { mask = tent, depth = 0.85f, quadX = 20f, quadZ = 20f, sizeX = 3f, sizeZ = 3f };
                    RM_SilhouetteShade.FitCover(ref c, dir, 0f, 20f, 20f, 3f, 3f);
                    byte[] t = lay(new[] { c });
                    // the cloth is drawn from x 20.75 to 22.25
                    Assert(at(t, 21.5f, 21.6f) > 0.8f && at(t, 21.5f, 20.7f) > 0.6f, "the ground under the cloth is not in shade");
                    float sunward = dir > 0f ? 20.4f : 22.6f, away = dir > 0f ? 22.7f : 20.3f;
                    for (float z = 19.1f; z < 24f; z += 0.2f) Assert(at(t, sunward, z) < 0.05f, "shade toward the sun, at z " + z + ": " + at(t, sunward, z));
                    Assert(at(t, away, 21.4f) > 0.6f, "the shade does not reach the down-sun edge of its ground: " + at(t, away, 21.4f));
                    Assert(at(t, 20.3f, 19.9f) < 0.05f && at(t, 22.7f, 22.8f) < 0.05f, "a guy-rope throws a smudge");
                }
            });

            Case("shape_parasol_is_one_shadow_from_the_feet_over_the_next_cell", () =>
            {
                Func<float, float, float> p = (a, b) => RM_SilhouetteShade.ParasolShadeAt(a, b, 0.4f);
                Assert(p(0f, 0f) > 0.95f, "the bearer's feet are not in full cover: " + p(0f, 0f));
                for (float a = 0f; a <= 1.2f; a += 0.1f) Assert(p(a, 0f) > 0.3f, "a gap in the shadow " + a + " cells down-sun: two discs, not one");
                Near(p(1f, 0f), 0.4f, 0.02f, "the next cell");
                Assert(p(-0.75f, 0f) == 0f && p(0.5f, 0.75f) == 0f && p(1.9f, 0f) == 0f, "shade toward the sun, beside or beyond the cloth");
            });

            Case("shape_shadow_stands_on_the_foot_and_falls_away_from_the_sun", () =>
            {
                // foot row at z = 19, feet at x 18.4..19.2 and 20.8..21.6; a tenth of a cell back the shape has gone 0.67 west. The bar's middle (1.7 up) lands 1.7 x 2 x cot west
                byte[] t = lay(new[] { archCast(-1f, 0f, 1f) });
                Assert(at(t, 18.1f, 19.1f) > 0.9f && at(t, 20.5f, 19.1f) > 0.9f, "the shadow is not dark at the two feet");
                Assert(at(t, 20f - 3.4f, 19f + 0.51f) > 0.5f, "the bar's shadow is not 2 x height x cot E down-sun");
                Assert(at(t, 23f, 19.4f) == 0f && at(t, 20f, 18.5f) == 0f, "shade on the sunward side or in front of the foot");
                Assert(at(t, 19.3f, 19.1f) < 0.1f, "the hole between the feet is filled: a stain, not the shape");
            });

            Case("shape_shadow_grows_as_the_sun_drops_and_is_capped", () =>
            {
                RM_SilCast hi = archCast(-1f, 0f, 0.58f), lo = archCast(-1f, 0f, 1.43f), dusk = archCast(-1f, 0f, 50f);
                Near(hi.flown * 2f, 2f * 2f * 0.58f, 1e-4f, "60 degrees"); Near(lo.flown * 2f, 2f * 2f * 1.43f, 1e-4f, "35 degrees");
                Near(dusk.flown * 2f, 16f, 1e-4f, "the cap");
            });

            Case("shape_shadow_never_folds_to_a_line_whatever_the_sun", () =>
            {
                for (int a = 0; a < 360; a += 5)
                    for (float cot = 0f; cot < 6f; cot += 0.25f)
                    {
                        RM_SilCast c = archCast((float)Math.Sin(a * Math.PI / 180), (float)Math.Cos(a * Math.PI / 180), cot);
                        Assert(Math.Abs(c.kz) >= RM_SilhouetteShade.DepthPerPicture - 1e-4f, "folded at bearing " + a + " cot " + cot);
                    }
            });

            Case("two_shape_shadows_join_without_a_darker_overlap", () =>
            {
                RM_SilCast a = archCast(-1f, 0.4f, 0.6f), b = a;
                b.quadX += 0.6f; b.quadZ -= 0.4f;
                byte[] ta = lay(new[] { a }), tb = lay(new[] { b }), both = lay(new[] { a, b });
                for (int i = 0; i < both.Length; i++) Assert(both[i] == Math.Max(ta[i], tb[i]), "texel " + i + " is not the darker of the two");
            });

            Case("shape_shade_felt_is_the_shade_drawn", () =>
            {
                byte[] t = lay(new[] { archCast(-0.92f, 0.39f, 0.58f) });
                float[] cells = new float[SW * SW];
                RM_SilhouetteShade.CellMeans(t, SW * ST, ST, cells, SW, SW);
                int shaded = 0;
                for (int z = 0; z < SW; z++)
                    for (int x = 0; x < SW; x++)
                    {
                        float sum = 0f;
                        for (int i = 0; i < ST * ST; i++) sum += t[(z * ST + i / ST) * SW * ST + x * ST + i % ST] / 255f;
                        sum /= ST * ST;
                        if (sum > 0.021f) { Near(cells[z * SW + x], sum, 0.001f, "cell " + x + "," + z); shaded++; }
                        else Assert(cells[z * SW + x] <= 0.021f, "shade felt where none is drawn");
                    }
                Assert(shaded >= 4, "the arch shades only " + shaded + " cells");
            });

            Case("shape_shadow_is_sharp_at_the_foot_and_soft_at_the_tip", () =>
            {
                Assert(arch.Sample(0.1f + 0.03f, 0.5f, 0.0f) > arch.Sample(0.1f + 0.03f, 0.5f, 0.1f) + 0.1f, "blur does not soften the edge");
                RM_SilCast c = archCast(-1f, 0f, 1f);
                byte[] t = lay(new[] { c });
                Assert(at(t, 18.1f, 19.1f) > at(t, 20f - 3.6f, 19f + 0.54f) + 0.1f, "the tip is as dark as the foot");
            });

            Case("a_click_hits_the_picture_and_not_the_sand_in_its_holes", () =>
            {
                RM_SilCast c = archCast(-1f, 0f, 1f);
                Assert(RM_SilhouetteShade.PictureHit(c, 18.6f, 19.5f) && RM_SilhouetteShade.PictureHit(c, 20f, 20.7f), "a painted part is missed");
                Assert(!RM_SilhouetteShade.PictureHit(c, 20f, 19.5f) && !RM_SilhouetteShade.PictureHit(c, 18.2f, 21.8f)
                    && !RM_SilhouetteShade.PictureHit(c, 30f, 20f), "bare sand is taken for the plant");
                RM_SilCast f = c; f.flip = true;
                Assert(RM_SilhouetteShade.PictureHit(f, 21.4f, 19.5f), "a mirrored picture is not mirrored for the click");
            });

            foreach (string p in Pass) Console.WriteLine("PASS " + p);
            foreach (string f in Fail) Console.WriteLine("FAIL " + f);
            Console.WriteLine(Pass.Count + "/" + (Pass.Count + Fail.Count) + " passed");
            return Fail.Count == 0 ? 0 : 1;
        }

        // ── TREE_SHADE_SELFTEST_PROVE_FOREST_IS_SHADE helpers ──

        private struct Tree
        {
            public int x, z;
            public float vmin, vmax, growth, rf, hf, opacity;
            public bool leafless;

            public Tree(int x, int z, float vmin, float vmax, float growth, float rf = RM_TreeCrown.RadiusFactorDefault,
                float hf = RM_TreeCrown.HeightFactorDefault)
            {
                this.x = x; this.z = z; this.vmin = vmin; this.vmax = vmax; this.growth = growth;
                this.rf = rf; this.hf = hf; opacity = RM_TreeCrown.OpacityDefault; leafless = false;
            }
        }

        private struct Spec
        {
            public float share, vmin, vmax, rf, hf;

            public Spec(float share, float vmin, float vmax, float rf = RM_TreeCrown.RadiusFactorDefault, float hf = RM_TreeCrown.HeightFactorDefault)
            {
                this.share = share; this.vmin = vmin; this.vmax = vmax; this.rf = rf; this.hf = hf;
            }
        }

        /// <summary>The tree part of RM_MapComponent_ShadeGrid.Recompute on a bare grid at sun elevation E along
        /// (dirX, dirZ): each tree's trunk strip (CastInto, height hc, cap 16, tip 0.6) into the cast layer and its crown
        /// (CastCrown) into the canopy layer, merged by max. canopyOn false = the setting off.</summary>
        private static float[] ForestRaster(int w, int h, List<Tree> trees, float e, float dirX, float dirZ, bool canopyOn, float strength)
        {
            float[] cast = new float[w * h];
            float[] canopy = new float[w * h];
            int[] owner = new int[w * h];
            float cot = RM_SunHeatMath.ShadowLengthPerHeight(e);
            for (int k = 0; k < trees.Count; k++)
            {
                Tree t = trees[k];
                float s = RM_SunHeatMath.DrawnSize(1f, t.vmin, t.vmax, t.growth);
                float hc = RM_TreeCrown.Height(s, t.hf);
                RM_SunHeatMath.CastInto(cast, w, h, t.x, t.z, dirX, dirZ, RM_SunHeatMath.ShadowLength(hc, cot, 16f), 0.6f);
                if (canopyOn)
                {
                    float o = RM_SunHeatMath.CrownOpacity(t.opacity, t.leafless, RM_TreeCrown.LeaflessFactor, strength);
                    RM_SunHeatMath.CastCrown(canopy, w, h, t.x, t.z, RM_TreeCrown.Radius(s, t.rf), hc, dirX, dirZ, cot, 16f, o, owner, k);
                }
            }
            for (int i = 0; i < cast.Length; i++)
            {
                if (canopy[i] > cast[i]) cast[i] = canopy[i];
            }
            return cast;
        }

        private static List<Tree> SyntheticForest(int w, int h, double density, Spec[] specs, int seed)
        {
            var rng = new Random(seed);
            var trees = new List<Tree>();
            float total = 0f;
            foreach (Spec sp in specs) total += sp.share;
            for (int z = 0; z < h; z++)
                for (int x = 0; x < w; x++)
                {
                    if (rng.NextDouble() > density) continue;
                    double r = rng.NextDouble() * total, acc = 0;
                    Spec pick = specs[specs.Length - 1];
                    foreach (Spec sp in specs) { acc += sp.share; if (r <= acc) { pick = sp; break; } }
                    float g = 0.3f + 0.7f * (float)rng.NextDouble();
                    trees.Add(new Tree(x, z, pick.vmin, pick.vmax, g, pick.rf, pick.hf));
                }
            return trees;
        }

        /// <summary>Cells at full shade (the estimate's "covered").</summary>
        private static int Covered(float[] g)
        {
            int n = 0;
            for (int i = 0; i < g.Length; i++) if (g[i] >= 0.99f) n++;
            return n;
        }

        private static bool SameGrid(float[] a, float[] b)
        {
            if (a.Length != b.Length) return false;
            for (int i = 0; i < a.Length; i++) if (BitConverter.ToInt32(BitConverter.GetBytes(a[i]), 0) != BitConverter.ToInt32(BitConverter.GetBytes(b[i]), 0)) return false;
            return true;
        }

        private sealed class GearSpec
        {
            public string mode;
            public float depth;
        }

        /// <summary>The sun elevations the item names (DIRECT_SUN_SELFTEST_BUILD_EVERY_BIOME_EQUAL).</summary>
        private static readonly float[] Elevations = { 0f, 5f, 14f, 21f, 31f, 45f, 56f, 79f, 90f };

        /// <summary>Cast shade at the k-th cell down-sun of a height-1 wall at elevation E, through the shipped
        /// ShadowLengthPerHeight, ShadowLength (cap 16, RM_MapComponent_ShadeGrid.MaxCastCells) and CastInto (tip 0.6).</summary>
        /// <summary>The lee of a height-1 wall at (cx, cz) under a sun at E, shadow along the axis (dx, dz): the shade of
        /// the 16 cells behind it, nearest first, on a 48 x 48 grid.</summary>
        private static float[] LeeProfile(float e, int cx, int cz, int dx, int dz)
        {
            const int w = 48;
            float[] grid = new float[w * w];
            float len = RM_SunHeatMath.ShadowLength(1f, RM_SunHeatMath.ShadowLengthPerHeight(e), 16f);
            RM_SunHeatMath.CastInto(grid, w, w, cx, cz, dx, dz, len, 0.6f);
            float[] lee = new float[16];
            for (int k = 1; k <= 16; k++)
            {
                lee[k - 1] = grid[(cz + dz * k) * w + cx + dx * k];
            }
            return lee;
        }

        private static float LeeShadeBehindWall(float e, int k)
        {
            const int w = 40, h = 3;
            float[] grid = new float[w * h];
            float len = RM_SunHeatMath.ShadowLength(1f, RM_SunHeatMath.ShadowLengthPerHeight(e), 16f);
            RM_SunHeatMath.CastInto(grid, w, h, 2, 1, 1f, 0f, len, 0.6f);
            return grid[1 * w + 2 + k];
        }

        /// <summary>Exposure in the cell the piece shades: worn (parasol) or stood under (tent).</summary>
        private static float ExposureUnderGear(GearSpec g, float stuffBonus)
        {
            float d = RM_SunHeatMath.GearDepth(g.depth, stuffBonus);
            if (g.mode == "wearer")
            {
                return RM_SunHeatMath.WithCover(RM_SunHeatMath.Exposure(true, 0f, 0f), d);
            }
            float[] t = new float[9];
            RM_SunHeatMath.FillRect(t, 3, 3, 0, 0, 2, 2, d);
            return RM_SunHeatMath.Exposure(true, 0f, 0f, t[4]);
        }

        /// <summary>Felt temperature on an open, unroofed cell under a sun at E (55 x sin E), optionally with the
        /// piece in use: worn (parasol) or stood under (tent), through the same RM_SunHeatMath calls
        /// RM_MapComponent_ShadeGrid makes.</summary>
        private static float FeltWithGear(GearSpec g, float stuffBonus, float e, bool withGear = false)
        {
            float ex = withGear ? ExposureUnderGear(g, stuffBonus) : RM_SunHeatMath.Exposure(true, 0f, 0f);
            return OutdoorC + RM_DirectSun.FeltOffsetC(ex, RM_SunHeatMath.DirectSunOffsetC(55f, e), 1f, 1f);
        }

        // ── C_settings_defaults / C_no_condition_lengthens: reads of the shipped settings source ──

        /// <summary>The band run along a ray from a disc's centre: the count of band cells met after the ray leaves the
        /// mass, until the first open cell past the band (half-cell steps, the nearest cell).</summary>
        private static int RayRun(float[] band, bool[] mass, int w, int h, int cx, int cz, float dx, float dz)
        {
            int run = 0, last = -1;
            bool left = false;
            for (int s = 1; s < 4 * (w + h); s++)
            {
                int x = (int)Math.Round(cx + dx * s * 0.5f), z = (int)Math.Round(cz + dz * s * 0.5f);
                if (x < 0 || z < 0 || x >= w || z >= h) break;
                int i = z * w + x;
                if (i == last) continue;
                last = i;
                if (mass[i]) { if (left) break; continue; }
                left = true;
                if (!(band[i] > 0f)) break;
                run++;
            }
            return run;
        }

        // ── RIMMANDRAKE_DIRECT_SUN_THE_DRAWN_REAL_SHADE_IS_STAIR_STEPPED helpers ──

        /// <summary>The cast this line replaced (CastInto before 2026-12-15): a half-step ray keeping one whole cell a
        /// step. The control of drawn_shade_edges_are_straight_and_cover_the_footprint.</summary>
        private static void OldRayCast(float[] grid, int width, int height, int cx, int cz, float dirX, float dirZ,
            float length, float tipShade, float depth)
        {
            float norm = (float)Math.Sqrt(dirX * dirX + dirZ * dirZ);
            if (depth <= 0f || length <= 0f || norm < 1e-4f) return;
            dirX /= norm; dirZ /= norm;
            int steps = (int)Math.Ceiling(length * 2f), last = -1;
            for (int s = 1; s <= steps; s++)
            {
                float t = Math.Min(s * 0.5f, length);
                int x = cx + (int)Math.Round(dirX * t, MidpointRounding.AwayFromZero);
                int z = cz + (int)Math.Round(dirZ * t, MidpointRounding.AwayFromZero);
                if (x < 0 || z < 0 || x >= width || z >= height) return;
                if (x == cx && z == cz) continue;
                int idx = z * width + x;
                if (idx == last) continue;
                last = idx;
                float v = RM_SunHeatMath.CastTaper(t / length, tipShade) * depth;
                if (v > grid[idx]) grid[idx] = v;
            }
        }

        /// <summary>PASS, FAIL or UNDECIDED by the third rule of src/RimMandrake/Utils/two_readings.py: PASS within the
        /// third of the way from `works` to `fails` nearest `works`, FAIL within the third nearest `fails`.</summary>
        private static string ThirdRule(double reading, double works, double fails)
        {
            double p = (reading - works) / (fails - works);
            return p <= 1.0 / 3 ? "PASS" : p >= 2.0 / 3 ? "FAIL" : "UNDECIDED";
        }

        /// <summary>-> { edge, area } of a drawn layer (tpc texels a cell, W × H cells) against the projected footprint
        /// of `cells` swept along (dx, dz) for len (a rectangle when rect): the drawn shape is where the layer, sampled
        /// bilinearly ten times a cell, reads at least half of depth; the caster's own cells count as the exact shape
        /// (they lie under the caster). edge: the farthest point of the drawn outline from the footprint's outline,
        /// leaving out points within 0.75 of a cell of its corners; area: |drawn / exact - 1|.</summary>
        private static double[] OutlineReadings(float[] layer, int tpc, int W, int H, List<int[]> cells, float dx, float dz,
            float len, float depth, bool rect)
        {
            const int S = 10;
            int SW = W * S, SH = H * S, TW = W * tpc, TH = H * tpc;
            float norm = (float)Math.Sqrt(dx * dx + dz * dz);
            float ux = dx / norm, uz = dz / norm;
            var drawn = new bool[SW * SH];
            var exact = new bool[SW * SH];
            var own = new HashSet<int>();
            foreach (int[] c in cells) own.Add(c[1] * W + c[0]);
            for (int j = 0; j < SH; j++)
            {
                double pz = (j + 0.5) / S;
                double fz = pz * tpc - 0.5;
                int iz = Math.Max(0, Math.Min(TH - 2, (int)Math.Floor(fz)));
                double az = Math.Max(0, Math.Min(1, fz - iz));
                for (int i = 0; i < SW; i++)
                {
                    double px = (i + 0.5) / S;
                    bool ex = false;
                    foreach (int[] c in cells)
                    {
                        if (rect ? (px >= c[0] && px < c[0] + 1 && pz >= c[1] && pz < c[1] + 1)
                                 : RM_SunHeatMath.SweptEntry((float)(px - c[0] - 0.5), (float)(pz - c[1] - 0.5), ux, uz, len, out _))
                        {
                            ex = true;
                            break;
                        }
                    }
                    exact[j * SW + i] = ex;
                    if (own.Contains((int)pz * W + (int)px))
                    {
                        drawn[j * SW + i] = ex;
                        continue;
                    }
                    double fx = px * tpc - 0.5;
                    int ix = Math.Max(0, Math.Min(TW - 2, (int)Math.Floor(fx)));
                    double ax = Math.Max(0, Math.Min(1, fx - ix));
                    double top = layer[iz * TW + ix] * (1 - ax) + layer[iz * TW + ix + 1] * ax;
                    double bot = layer[(iz + 1) * TW + ix] * (1 - ax) + layer[(iz + 1) * TW + ix + 1] * ax;
                    drawn[j * SW + i] = top * (1 - az) + bot * az >= 0.5 * depth;
                }
            }
            // the footprint's outline: the hull of the caster cells' corners at 0 and at len along the sun
            var pts = new List<double[]>();
            int minX = int.MaxValue, minZ = int.MaxValue, maxX = int.MinValue, maxZ = int.MinValue;
            foreach (int[] c in cells) { minX = Math.Min(minX, c[0]); minZ = Math.Min(minZ, c[1]); maxX = Math.Max(maxX, c[0] + 1); maxZ = Math.Max(maxZ, c[1] + 1); }
            foreach (double sh in rect ? new[] { 0.0 } : new[] { 0.0, (double)len })
                foreach (int[] k in new[] { new[] { minX, minZ }, new[] { maxX, minZ }, new[] { maxX, maxZ }, new[] { minX, maxZ } })
                    pts.Add(new[] { Math.Round(k[0] + sh * ux, 6), Math.Round(k[1] + sh * uz, 6) });
            List<double[]> hull = Hull(pts);
            int nd = 0, ne = 0;
            double edge = 0;
            for (int j = 0; j < SH; j++) for (int i = 0; i < SW; i++)
            {
                if (exact[j * SW + i]) ne++;
                if (!drawn[j * SW + i]) continue;
                nd++;
                bool rim = i == 0 || j == 0 || i == SW - 1 || j == SH - 1 || !drawn[j * SW + i - 1] || !drawn[j * SW + i + 1]
                    || !drawn[(j - 1) * SW + i] || !drawn[(j + 1) * SW + i];
                if (!rim) continue;
                double px = (i + 0.5) / S, pz = (j + 0.5) / S, corner = double.MaxValue, side = double.MaxValue;
                for (int k = 0; k < hull.Count; k++)
                {
                    double[] a = hull[k], b = hull[(k + 1) % hull.Count];
                    corner = Math.Min(corner, Math.Sqrt((px - a[0]) * (px - a[0]) + (pz - a[1]) * (pz - a[1])));
                    double ex = b[0] - a[0], ez = b[1] - a[1], l2 = ex * ex + ez * ez;
                    double t = l2 == 0 ? 0 : Math.Max(0, Math.Min(1, ((px - a[0]) * ex + (pz - a[1]) * ez) / l2));
                    double qx = px - a[0] - t * ex, qz = pz - a[1] - t * ez;
                    side = Math.Min(side, Math.Sqrt(qx * qx + qz * qz));
                }
                if (corner >= 0.75) edge = Math.Max(edge, side);
            }
            return new[] { edge, ne == 0 ? double.NaN : Math.Abs((double)nd / ne - 1) };
        }

        private static List<double[]> Hull(List<double[]> pts)
        {
            pts.Sort((a, b) => a[0] != b[0] ? a[0].CompareTo(b[0]) : a[1].CompareTo(b[1]));
            Func<double[], double[], double[], double> cross = (o, a, b) => (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0]);
            var lo = new List<double[]>();
            var up = new List<double[]>();
            foreach (double[] p in pts)
            {
                while (lo.Count >= 2 && cross(lo[lo.Count - 2], lo[lo.Count - 1], p) <= 1e-9) lo.RemoveAt(lo.Count - 1);
                lo.Add(p);
            }
            for (int k = pts.Count - 1; k >= 0; k--)
            {
                double[] p = pts[k];
                while (up.Count >= 2 && cross(up[up.Count - 2], up[up.Count - 1], p) <= 1e-9) up.RemoveAt(up.Count - 1);
                up.Add(p);
            }
            lo.RemoveAt(lo.Count - 1);
            up.RemoveAt(up.Count - 1);
            lo.AddRange(up);
            return lo;
        }


        /// <summary>C# source with every comment and the inside of every string and char literal blanked to spaces, so a
        /// call or a write is read only from code. Handles "...", verbatim @"...", interpolated $"..." and '...'.</summary>
        private static string MaskCode(string src)
        {
            var o = src.ToCharArray();
            int k = 0, n = src.Length;
            Action<int, int> blank = (a, b) => { for (int j = a; j < b && j < n; j++) if (o[j] != '\n') o[j] = ' '; };
            while (k < n)
            {
                if (k + 1 < n && src[k] == '/' && src[k + 1] == '/') { int e = src.IndexOf('\n', k); e = e < 0 ? n : e; blank(k, e); k = e; }
                else if (k + 1 < n && src[k] == '/' && src[k + 1] == '*') { int e = src.IndexOf("*/", k + 2, StringComparison.Ordinal); e = e < 0 ? n : e + 2; blank(k, e); k = e; }
                else if (src[k] == '"' || src[k] == '\'')
                {
                    char q = src[k];
                    bool verbatim = q == '"' && k > 0 && (src[k - 1] == '@' || (k > 1 && src[k - 2] == '@'));
                    int j = k + 1;
                    while (j < n)
                    {
                        if (verbatim && src[j] == '"' && j + 1 < n && src[j + 1] == '"') j += 2;
                        else if (!verbatim && src[j] == '\\') j += 2;
                        else if (src[j] == q) break;
                        else j++;
                    }
                    blank(k + 1, j);
                    k = j + 1;
                }
                else k++;
            }
            return new string(o);
        }

        /// <summary>The argument lists (each argument trimmed, inner whitespace folded to one space) of every call of
        /// `name(` in code, where `name` is not the tail of a longer identifier (a definition `float name(` is a call to
        /// this reader too: keep kernel files out).</summary>
        private static List<List<string>> CallArgs(string code, string name)
        {
            var calls = new List<List<string>>();
            int at = 0;
            while ((at = code.IndexOf(name + "(", at, StringComparison.Ordinal)) >= 0)
            {
                bool tail = at > 0 && (char.IsLetterOrDigit(code[at - 1]) || code[at - 1] == '_');
                int open = at + name.Length;
                at = open + 1;
                if (tail) continue;
                var args = new List<string>();
                int depth = 0, start = open + 1, i = open;
                for (; i < code.Length; i++)
                {
                    char c = code[i];
                    if (c == '(' || c == '[' || c == '{') depth++;
                    else if (c == ')' || c == ']' || c == '}')
                    {
                        depth--;
                        if (depth == 0) { args.Add(code.Substring(start, i - start)); break; }
                    }
                    else if (c == ',' && depth == 1) { args.Add(code.Substring(start, i - start)); start = i + 1; }
                }
                for (int j = 0; j < args.Count; j++) args[j] = System.Text.RegularExpressions.Regex.Replace(args[j].Trim(), @"\s+", " ");
                if (args.Count == 1 && args[0] == "") args.Clear();
                calls.Add(args);
            }
            return calls;
        }

        private static string ReadShipped(params string[] parts)
        {
            string p = FindModsRoot();
            foreach (string s in parts) p = System.IO.Path.Combine(p, s);
            return System.IO.File.ReadAllText(p);
        }

        /// <summary>The field names a `Group(list, "title", new[] { ... }` call lists.</summary>
        private static List<string> GroupNames(string src, string title)
        {
            var m = System.Text.RegularExpressions.Regex.Match(src,
                "Group\\(list, \"" + System.Text.RegularExpressions.Regex.Escape(title) + "\", new\\[\\] \\{([^}]*)\\}");
            var o = new List<string>();
            if (!m.Success) return o;
            foreach (System.Text.RegularExpressions.Match n in System.Text.RegularExpressions.Regex.Matches(m.Groups[1].Value, "\"(\\w+)\""))
                o.Add(n.Groups[1].Value);
            return o;
        }

        private static string Norm(string v)
        {
            return v == null ? null : System.Text.RegularExpressions.Regex.Replace(v.Trim(), "\\s+", " ");
        }

        private static string FieldInit(string src, string f)
        {
            var m = System.Text.RegularExpressions.Regex.Match(src, "public static (?:bool|float|int) " + f + "\\s*=\\s*([^;]+);");
            return m.Success ? Norm(m.Groups[1].Value) : null;
        }

        private static string ScribeDefault(string src, string f)
        {
            var m = System.Text.RegularExpressions.Regex.Match(src, "Scribe_Values\\.Look\\(ref " + f + ", \"" + f + "\", ([^;]+)\\);");
            return m.Success ? Norm(m.Groups[1].Value) : null;
        }

        private static bool HasWidget(string src, string f)
        {
            return System.Text.RegularExpressions.Regex.IsMatch(src, "CheckboxLabeled\\([^;]*ref " + f + "\\b")
                || System.Text.RegularExpressions.Regex.IsMatch(src, "\\b" + f + " = [^;]*Slider\\(" + f + "\\b");
        }

        /// <summary>The label literals, optionally followed by the tooltip literals, of the checkbox that writes `f`.</summary>
        private static string RowText(string src, string f, bool labelOnly = false)
        {
            var m = System.Text.RegularExpressions.Regex.Match(src, "CheckboxLabeled\\(([^;]*?)ref " + f + "\\b");
            if (!m.Success) return "";
            // the call ends at the first `;` outside a string literal (a tooltip may hold a `;`)
            int i = m.Index + m.Length;
            bool inStr = false;
            for (; !labelOnly && i < src.Length; i++)
            {
                char c = src[i];
                if (inStr && c == '\\') { i++; continue; }
                if (c == '"') inStr = !inStr;
                else if (!inStr && c == ';') break;
            }
            string call = m.Groups[1].Value + src.Substring(m.Index + m.Length, i - m.Index - m.Length);
            var sb = new System.Text.StringBuilder();
            foreach (System.Text.RegularExpressions.Match l in System.Text.RegularExpressions.Regex.Matches(call, "\"((?:[^\"\\\\]|\\\\.)*)\""))
                sb.Append(l.Groups[1].Value);
            return sb.ToString();
        }

        private static string FindModsRoot()
        {
            string dir = AppDomain.CurrentDomain.BaseDirectory;
            while (!string.IsNullOrEmpty(dir))
            {
                string cand = System.IO.Path.Combine(dir, "src", "RimMandrake");
                if (System.IO.Directory.Exists(System.IO.Path.Combine(cand, "EnvironmentalHazards")))
                {
                    return cand;
                }
                dir = System.IO.Path.GetDirectoryName(dir.TrimEnd('\\', '/'));
            }
            throw new Exception("src/RimMandrake not found above " + AppDomain.CurrentDomain.BaseDirectory);
        }

        private static float F(System.Xml.XmlNode n, string name, float dflt)
        {
            System.Xml.XmlNode c = n.SelectSingleNode(name);
            return c == null ? dflt : float.Parse(c.InnerText, System.Globalization.CultureInfo.InvariantCulture);
        }

        /// <summary>The pieces' RM_CompProperties_ShadeGear, and mirrak
        /// hide's shadeBonus, read from the shipped def files.</summary>
        private static Dictionary<string, GearSpec> ReadGear(out float mirrakBonus)
        {
            string root = FindModsRoot();
            var doc = new System.Xml.XmlDocument();
            doc.Load(System.IO.Path.Combine(root, "EnvironmentalHazards", "Defs", "ThingDefs_Buildings", "RM_ShadeGear.xml"));
            var result = new Dictionary<string, GearSpec>();
            foreach (System.Xml.XmlNode def in doc.SelectNodes("/Defs/ThingDef"))
            {
                System.Xml.XmlNode comp = def.SelectSingleNode("comps/li[contains(@Class,'RM_CompProperties_ShadeGear')]");
                if (comp == null)
                {
                    continue;
                }
                // Defaults mirror RM_CompProperties_ShadeGear's field initialisers.
                result[def.SelectSingleNode("defName").InnerText] = new GearSpec
                {
                    mode = comp.SelectSingleNode("mode")?.InnerText ?? "footprint",
                    depth = F(comp, "shadeDepth", 0.8f),
                };
            }
            var hide = new System.Xml.XmlDocument();
            hide.Load(System.IO.Path.Combine(root, "LongShade", "Defs", "ThingDefs_Races", "RM_LongShade_Mirrak.xml"));
            System.Xml.XmlNode ext = hide.SelectSingleNode(
                "/Defs/ThingDef[defName='RM_Leather_Mirrak']/modExtensions/li[contains(@Class,'RM_ShadeClothExtension')]");
            mirrakBonus = ext == null ? -1f : F(ext, "shadeBonus", 0.25f);
            return result;
        }

        /// <summary>8-connected Dijkstra with vanilla step costs (13 cardinal,
        /// 18 diagonal) plus the custom offset of the cell entered — the same
        /// addition PathGridJob makes.</summary>
        private static List<int> Dijkstra(int w, int h, ushort[] custom, int start, int goal)
        {
            int n = w * h;
            int[] dist = new int[n];
            int[] prev = new int[n];
            bool[] done = new bool[n];
            for (int i = 0; i < n; i++) { dist[i] = int.MaxValue; prev[i] = -1; }
            dist[start] = 0;
            for (int iter = 0; iter < n; iter++)
            {
                int u = -1;
                for (int i = 0; i < n; i++)
                {
                    if (!done[i] && dist[i] != int.MaxValue && (u < 0 || dist[i] < dist[u])) u = i;
                }
                if (u < 0 || u == goal) break;
                done[u] = true;
                int ux = u % w, uz = u / w;
                for (int dz = -1; dz <= 1; dz++)
                {
                    for (int dx = -1; dx <= 1; dx++)
                    {
                        if (dx == 0 && dz == 0) continue;
                        int vx = ux + dx, vz = uz + dz;
                        if (vx < 0 || vz < 0 || vx >= w || vz >= h) continue;
                        int v = vz * w + vx;
                        int step = (dx != 0 && dz != 0 ? 18 : 13) + custom[v];
                        if (dist[u] + step < dist[v]) { dist[v] = dist[u] + step; prev[v] = u; }
                    }
                }
            }
            List<int> path = new List<int>();
            for (int c = goal; c >= 0; c = prev[c]) path.Add(c);
            path.Reverse();
            return path;
        }
    }
}
