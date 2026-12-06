// rain_fills_open_moat_and_tank (FlowWorks 0.2.0, offline decider T_RAIN_COLLECT_OFFLINE, prefix RainCollect):
// "Heavy rain and black rain raise open moats, cuts and open water/unset tanks up to the last space before spill;
// roofs block collection; a tank set to or holding a non-water liquid takes no rain; elapsed time accumulates without
// intermediate rounding, rounding only at the drawing boundary."
//
// THE RANGE (what the game can vary for this bar), written before runtime wiring:
//   - Weathers: Clear (0), light drizzle (0.3), HeavyRain (1.0), RainyThunderstorm (1.2), RM_BlackRain (0.8 / 1.0).
//   - Roofed vs unroofed moats, cuts, and tanks.
//   - Tanks: unset/empty, holding fresh water, set to chemfuel, holding chemfuel, near-full (last space before spill).
//   - Elapsed time slicing: 1 day in 1 chunk vs 240 x 250-tick pulses vs 6000 x 10-tick slices (zero rounding drift).
// LEFT OUT, and why: RimWorld weather rendering & live map-gen black rain storm (live scene scene_rain_fills_moat).
using System;
using System.IO;
using RimMandrake.FlowWorks.Sheet;

namespace RimMandrake.FlowWorks.SelfTest
{
    internal static class RainCollectChecks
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

        private static string Src(params string[] rel) => RiverSwitchFlipChecks.Src(Path.Combine(rel));

        public static void Run(Action<string, Action> Case)
        {
            Case("RainCollect_moat_cut_tank_roof_and_elapsed_sweep", () =>
            {
                int bad = 0, n = 0;
                string first = null;
                void Need(bool ok, string why) { n++; if (!ok) { bad++; first ??= why; } }

                // Heavy rain and black rain fill identically; light drizzle/clear collect nothing
                double heavyDay = RM_RainCollectMath.CollectLitresExact(true, false, 1.0f, "Rain", 60000, 4);
                double blackDay = RM_RainCollectMath.CollectLitresExact(true, false, 0.8f, "RM_BlackRain", 60000, 4);
                double drizzleDay = RM_RainCollectMath.CollectLitresExact(true, false, 0.3f, "FoggyRain", 60000, 4);
                double roofedDay = RM_RainCollectMath.CollectLitresExact(true, true, 1.0f, "Rain", 60000, 4);
                double offDay = RM_RainCollectMath.CollectLitresExact(false, false, 1.0f, "Rain", 60000, 4);
                Need(heavyDay > 0.0 && Math.Abs(heavyDay - blackDay) < 1e-9, $"heavy={heavyDay} black={blackDay} must match");
                Need(drizzleDay == 0.0, $"light drizzle collected {drizzleDay}");
                Need(roofedDay == 0.0, $"roofed cell collected {roofedDay} (roof must block)");
                Need(offDay == 0.0, $"disabled switch collected {offDay}");

                // Fill into last space before spill on a moat/cut
                double filled = RM_RainCollectMath.FillCutExact(19500.0, 20000.0, 800.0, out double spilled);
                Need(Math.Abs(filled - 20000.0) < 1e-9 && Math.Abs(spilled - 300.0) < 1e-9,
                    $"last-space fill wrong: filled={filled} spilled={spilled}");
                Need(RM_RainCollectMath.DrawBoundaryDl(19999.9) == 19999L && RM_RainCollectMath.DrawBoundaryDl(20000.0) == 20000L,
                    "drawing boundary rounding mismatch");

                // Tanks: open unset and open water take rain; roofed tank and fuel tank take none
                foreach (var weather in new[] { (1.0f, "Rain"), (0.85f, "RM_BlackRain") })
                {
                    double remOpen = 0.0, remRoof = 0.0, remFuel = 0.0, remSetFuel = 0.0;
                    int addOpen = RM_RainCollectMath.FillTankUnits(true, false, null, null, 0, 160000, ref remOpen, weather.Item1, weather.Item2, 6000, 4);
                    int addRoof = RM_RainCollectMath.FillTankUnits(true, true, null, null, 0, 160000, ref remRoof, weather.Item1, weather.Item2, 6000, 4);
                    int addFuel = RM_RainCollectMath.FillTankUnits(true, false, "RM_Liquid_Chemfuel", null, 1000, 160000, ref remFuel, weather.Item1, weather.Item2, 6000, 4);
                    int addSetFuel = RM_RainCollectMath.FillTankUnits(true, false, null, "RM_Liquid_Chemfuel", 0, 160000, ref remSetFuel, weather.Item1, weather.Item2, 6000, 4);
                    Need(addOpen > 0, $"{weather.Item2}: open unset tank took {addOpen}");
                    Need(addRoof == 0, $"{weather.Item2}: roofed tank took {addRoof}");
                    Need(addFuel == 0, $"{weather.Item2}: fuel-holding tank took {addFuel}");
                    Need(addSetFuel == 0, $"{weather.Item2}: fuel-set tank took {addSetFuel}");

                    // Tank near full stops at capacity (last space before spill)
                    double remCap = 0.0;
                    int addCap = RM_RainCollectMath.FillTankUnits(true, false, "RM_Liquid_FreshWater", null, 159950, 160000, ref remCap, weather.Item1, weather.Item2, 6000, 4);
                    Need(addCap == 50, $"{weather.Item2}: near-full tank took {addCap}, expected 50");
                }

                // Elapsed-time invariance: 6000 x 10-tick slices == 240 x 250-tick pulses == 1 x 60000-tick day
                double rem1 = 0.0, rem240 = 0.0, rem6000 = 0.0;
                int tot1 = RM_RainCollectMath.FillTankUnits(true, false, null, null, 0, 160000, ref rem1, 1.0f, "Rain", 60000, 1);
                int tot240 = 0;
                for (int i = 0; i < 240; i++)
                    tot240 += RM_RainCollectMath.FillTankUnits(true, false, null, null, tot240, 160000, ref rem240, 1.0f, "Rain", 250, 1);
                int tot6000 = 0;
                for (int i = 0; i < 6000; i++)
                    tot6000 += RM_RainCollectMath.FillTankUnits(true, false, null, null, tot6000, 160000, ref rem6000, 1.0f, "Rain", 10, 1);
                Need(tot1 == tot240 && tot240 == tot6000 && tot1 == 20000,
                    $"elapsed-time rounding drift: tot1={tot1} tot240={tot240} tot6000={tot6000}");

                Report("rain collection over moats, cuts, tanks, roofs and elapsed slices", bad, 0, n, first);
            });

            Case("RainCollect_full_tank_spills_not_banked", () =>
            {
                // blind cycle 1 (judge-1796584913): "up to the last space before it spills": rain that falls on a full tank spills.
                // It is never banked in the remainder and poured in when the tank is next emptied.
                int bad = 0, n = 0;
                string first = null;
                void Need(bool ok, string why) { n++; if (!ok) { bad++; first ??= why; } }
                foreach (int cells in new[] { 1, 4, 12 })
                {
                    foreach (int cap in new[] { 100, 160000 })
                    {
                        double rem = 0;
                        int day = RM_RainCollectMath.FillTankUnits(true, false, null, null, cap - 1, cap, ref rem, 1f, "Rain", 60000, cells);
                        Need(day == 1, $"cap {cap} cells {cells}: a day of heavy rain on 1 dL of room added {day} dL");
                        Need(rem < 1.0, $"cap {cap} cells {cells}: {rem:0} dL of spilled rain kept in the remainder");
                        double oneTick = RM_RainCollectMath.CollectLitresExact(true, false, 1f, "Rain", 1, cells) * RM_RainCollectMath.DlPerLitre;
                        int after = RM_RainCollectMath.FillTankUnits(true, false, null, null, 0, cap, ref rem, 1f, "Rain", 1, cells);
                        Need(after <= Math.Ceiling(oneTick), $"cap {cap} cells {cells}: emptied, one tick of rain ({oneTick:0.00} dL) added {after} dL");
                    }
                }
                // a storm in slices into a tank with room: everything that fell is added (the fraction below 1 dL waits)
                double r2 = 0; long added = 0;
                for (int i = 0; i < 240; i++) added += RM_RainCollectMath.FillTankUnits(true, false, null, null, (int)added, 1000000, ref r2, 1f, "Rain", 250, 1);
                double fell = RM_RainCollectMath.CollectLitresExact(true, false, 1f, "Rain", 60000, 1) * RM_RainCollectMath.DlPerLitre;
                Need(Math.Abs(added + r2 - fell) < 1e-6, $"storm with room: fell {fell} dL, added {added} + held {r2}");
                Report("a full tank spills the rain it cannot hold", bad, 0, n, first);
            });

            Case("RainCollect_fraction_spills_at_capacity", () =>
            {
                double remainder = 0;
                int Fill(int ticks) => RM_RainCollectMath.FillTankUnits(true, false, null, null,
                    99, 100, ref remainder, 1f, "Rain", ticks, 1);

                Assert(Fill(4) == 1, "four ticks must fill the last unit");
                Assert(Fill(2) == 0, "rain that fell past capacity filled room opened later");
                Assert(Fill(1) == 1, "fractional rain while room is available must carry forward");
            });

            Case("RainCollect_runtime_wiring", () =>
            {
                int bad = 0, n = 0;
                string first = null;
                void Need(bool ok, string why) { n++; if (!ok) { bad++; first ??= why; } }

                string settings = Src("Sheet", "RM_SheetSettings.cs");
                Need(settings.Contains("rainCollectionEnabled"), "RM_SheetSettings missing rainCollectionEnabled");

                string comp = Src("Sheet", "RM_MapComponent_Sheet.cs");
                Need(comp.Contains("StepRainCollection"), "RM_MapComponent_Sheet missing StepRainCollection");
                Need(comp.Contains("RM_RainCollectMath.FillTankUnits"), "RM_MapComponent_Sheet does not call RM_RainCollectMath.FillTankUnits");

                string proofs = Src("Sheet", "RM_SheetProofs.cs");
                Need(proofs.Contains("ProofRainCollect"), "RM_SheetProofs missing ProofRainCollect");

                string csproj = Src("RimMandrake_FlowWorks.csproj");
                Need(csproj.Contains("Sheet\\RM_RainCollectMath.cs"), "RM_RainCollectMath.cs missing from mod csproj");

                Report("rain collection runtime wiring", bad, 0, n, first);
            });
        }
    }
}
