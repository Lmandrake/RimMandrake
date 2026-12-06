// fountain_liquid_reads_by_motion (FlowWorks 0.2.0, offline decider T_FOUNTAIN_LOOK_OFFLINE, prefix FountainLook):
// "Each liquid selects its own fountain motion (water arc, chemfuel fine spray, mucus clump/splatter, tar ooze/sputter);
// the frozen winter state follows each liquid's own freezing point; motion off selects the painted-frame fallback; and
// frames are stateless and periodic."
//
// THE RANGE (what the game can vary for this bar), written before runtime wiring:
//   - Liquids: RM_Liquid_FreshWater, RM_Liquid_Chemfuel, RM_Liquid_SlimeGreen (mucus), RM_Liquid_Tar.
//   - Temperatures: -45C, -20C, -10C, 0C, +20C (testing per-liquid freeze points: water 0C, mucus -5C, tar -15C, chemfuel -40C).
//   - Motion switch on vs off; fountain switch on vs off; supply 0 vs >0; periodicity tick t == t + k*60.
// LEFT OUT, and why: live play-zoom particle/ribbon rendering screenshots (live scene scene_fountain_liquids).
using System;
using System.IO;
using RimMandrake.FlowWorks.Machinery;

namespace RimMandrake.FlowWorks.SelfTest
{
    internal static class FountainLookChecks
    {
        private static void Assert(bool ok, string msg)
        {
            if (!ok) throw new Exception(msg);
        }

        private static void Report(string what, int worst, int limit, int count, string first)
        {
            Console.WriteLine("        " + what + ": worst " + worst + ", limit " + limit + ", cases " + count + (first == null ? "" : "; first: " + first));
            Assert(worst <= limit, what + ": worst " + worst + " over limit " + limit + " in " + count + " cases" + (first == null ? "" : "; first: " + first));
        }

        public static void Run(Action<string, Action> Case)
        {
            Case("FountainLook_liquid_motion_freeze_and_fallback_sweep", () =>
            {
                int bad = 0, n = 0;
                string first = null;
                void Need(bool ok, string why) { n++; if (!ok) { bad++; first ??= why; } }

                var water = RM_FountainLookMath.ProfileForLiquid("RM_Liquid_FreshWater");
                var fuel = RM_FountainLookMath.ProfileForLiquid("RM_Liquid_Chemfuel");
                var mucus = RM_FountainLookMath.ProfileForLiquid("RM_Liquid_SlimeGreen");
                var tar = RM_FountainLookMath.ProfileForLiquid("RM_Liquid_Tar");

                // Every liquid selects its own distinct motion kind & viscosity ordering: chemfuel < water < mucus < tar
                Need(water.Kind == FountainMotionKind.WaterArc
                    && fuel.Kind == FountainMotionKind.ChemfuelFineSpray
                    && mucus.Kind == FountainMotionKind.MucusClumpSplatter
                    && tar.Kind == FountainMotionKind.TarOozeSputter,
                    $"distinct motion kinds broken: water={water.Kind} fuel={fuel.Kind} mucus={mucus.Kind} tar={tar.Kind}");
                Need(fuel.Viscosity < water.Viscosity && water.Viscosity < mucus.Viscosity && mucus.Viscosity < tar.Viscosity,
                    $"viscosity ordering broken: fuel={fuel.Viscosity} water={water.Viscosity} mucus={mucus.Viscosity} tar={tar.Viscosity}");
                Need(fuel.RibbonWidthScale < water.RibbonWidthScale && fuel.DropSizeScale < water.DropSizeScale,
                    "chemfuel must have thinner ribbon and finer drops than water");

                // Freeze point follows each liquid's own freezing point
                Need(RM_FountainLookMath.ResolveRenderMode(true, true, 1f, 0f, water.FreezePointC) == FountainRenderMode.FrozenIce,
                    "water not frozen at 0C");
                Need(RM_FountainLookMath.ResolveRenderMode(true, true, 1f, -20f, fuel.FreezePointC) == FountainRenderMode.AnimatedMotion,
                    "chemfuel froze prematurely at -20C (freeze point -40C)");
                Need(RM_FountainLookMath.ResolveRenderMode(true, true, 1f, -45f, fuel.FreezePointC) == FountainRenderMode.FrozenIce,
                    "chemfuel did not freeze at -45C");
                Need(RM_FountainLookMath.ResolveRenderMode(true, true, 1f, -15f, tar.FreezePointC) == FountainRenderMode.FrozenIce,
                    "tar did not freeze at -15C");

                // Motion off selects painted fallback; dry / disabled selects Dry
                Need(RM_FountainLookMath.ResolveRenderMode(true, false, 1f, 20f, water.FreezePointC) == FountainRenderMode.PaintedFallback,
                    "motion off did not select painted fallback");
                Need(RM_FountainLookMath.ResolveRenderMode(true, true, 0f, 20f, water.FreezePointC) == FountainRenderMode.Dry,
                    "zero supply did not select Dry");
                Need(RM_FountainLookMath.ResolveRenderMode(false, true, 1f, 20f, water.FreezePointC) == FountainRenderMode.Dry,
                    "fountain disabled did not select Dry");

                // Stateless periodicity: t == t + 60 == t + 420
                for (int t = 0; t < 60; t++)
                {
                    int p0 = RM_FountainLookMath.FramePhase(t);
                    int p1 = RM_FountainLookMath.FramePhase(t + 60);
                    int p7 = RM_FountainLookMath.FramePhase(t + 420);
                    int f0 = RM_FountainLookMath.PaintedFrameIndex(t);
                    Need(p0 == p1 && p1 == p7 && f0 >= 1 && f0 <= 3, $"periodicity mismatch at t={t}");
                }

                Report("fountain per-liquid motion profiles, freezing points, painted fallback, and periodicity", bad, 0, n, first);
            });

            Case("FountainLook_frozen_fed_fountain_reads_frozen", () =>
            {
                // blind cycle 1 (judge-1796584913): "When its liquid freezes, the fountain shows snow, icicles on its lip and glazed
                // water." A frozen cycle draws nothing, so the look must read the supply the fountain is fed, not the frozen draw.
                int bad = 0, n = 0;
                string first = null;
                void Need(bool ok, string why) { n++; if (!ok) { bad++; first ??= why; } }
                foreach (FountainDesign d in Enum.GetValues(typeof(FountainDesign)))
                {
                    foreach (long offer in new long[] { 150, 1000, 4500 })
                    {
                        var st = new RM_FountainLoopMath.FountainState { SourceTankDl = 50000, BasinCapacityDl = 5000 };
                        long before = st.SourceTankDl;
                        RM_FountainLoopMath.StepCycle(ref st, d, offer, 0, 1.5f, -10f, 0f, false);
                        long drawn = before - st.SourceTankDl;
                        float ratio = RM_FountainLoopMath.LookSupplyRatio(st.Frozen, drawn, Math.Min(offer, before));
                        var mode = RM_FountainLookMath.ResolveRenderMode(true, true, ratio, -10f, 0f);
                        Need(drawn == 0 && mode == FountainRenderMode.FrozenIce, $"{d} offer {offer} at -10 C: drew {drawn}, look {mode}");
                        // thawed, the look reads the real draw
                        var warm = new RM_FountainLoopMath.FountainState { SourceTankDl = 50000, BasinCapacityDl = 5000 };
                        RM_FountainLoopMath.StepCycle(ref warm, d, offer, 0, 1.5f, 20f, 0f, false);
                        long dw = 50000 - warm.SourceTankDl;
                        Need(Math.Abs(RM_FountainLoopMath.LookSupplyRatio(warm.Frozen, dw, offer) - dw / 1000f) < 1e-6, $"{d} warm ratio not the draw");
                    }
                    // frozen with nothing on hand: dry, not ice
                    Need(RM_FountainLookMath.ResolveRenderMode(true, true, RM_FountainLoopMath.LookSupplyRatio(true, 0, 0), -10f, 0f) == FountainRenderMode.Dry, $"{d} frozen and unfed not dry");
                }
                string bld = RiverSwitchFlipChecks.Src(Path.Combine("Machinery", "Building_RM_Fountain.cs"));
                Need(bld.Contains("RM_FountainLoopMath.LookSupplyRatio(loopState.Frozen"), "Building_RM_Fountain does not feed its look through LookSupplyRatio");
                Report("a frozen fed fountain reads frozen", bad, 0, n, first);
            });

            Case("FountainLook_runtime_wiring", () =>
            {
                int bad = 0, n = 0;
                string first = null;
                void Need(bool ok, string why) { n++; if (!ok) { bad++; first ??= why; } }

                string settings = RiverSwitchFlipChecks.Src(Path.Combine("Machinery", "RM_MachinerySettings.cs"));
                Need(settings.Contains("fountainMotionEnabled"), "RM_MachinerySettings missing fountainMotionEnabled");

                string bld = RiverSwitchFlipChecks.Src(Path.Combine("Machinery", "Building_RM_Fountain.cs"));
                Need(bld.Contains("RM_FountainLookMath.ProfileForLiquid"), "Building_RM_Fountain does not call ProfileForLiquid");
                Need(bld.Contains("RM_FountainLookMath.ResolveRenderMode"), "Building_RM_Fountain does not call ResolveRenderMode");
                Need(bld.Contains("ProofFountainLiquids"), "Building_RM_Fountain missing ProofFountainLiquids");

                string csproj = RiverSwitchFlipChecks.Src("RimMandrake_FlowWorks.csproj");
                Need(csproj.Contains("Machinery\\RM_FountainLookMath.cs"), "RM_FountainLookMath.cs missing from mod csproj");

                Report("fountain look runtime wiring", bad, 0, n, first);
            });
        }
    }
}
