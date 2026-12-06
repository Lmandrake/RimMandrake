// tank_side_shows_fill_and_liquid (FlowWorks 0.2.0, offline decider T_TANK_GAUGE_OFFLINE, prefix TankGauge):
// "Every tank look shows its fill and liquid on its side (sight glass on Scrapper and Industrial, inset window on Modern
// and Futuristic); drawn fill follows stock (empty, partial, full) and colour follows the stored liquid."
//
// THE RANGE (what the game can vary for this bar), written before runtime wiring:
//   - All 4 tank looks: Scrapper, Industrial, Modern, Futuristic.
//   - Fill states: empty (0), 25%, 50%, 75%, full (100%), overfull (>100% clamped to 1).
//   - Liquid colours: water (blue), tar (near-black), chemfuel (amber), slime (green).
//   - Setting switch: tankGaugeEnabled on vs off.
// LEFT OUT, and why: live Unity mesh rendering at play zoom (live scene scene_tank_gauges).
using System;
using System.IO;
using RimMandrake.FlowWorks.Machinery;

namespace RimMandrake.FlowWorks.SelfTest
{
    internal static class TankGaugeChecks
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
            Case("TankGauge_looks_fill_and_liquid_colour_sweep", () =>
            {
                int bad = 0, n = 0;
                string first = null;
                void Need(bool ok, string why) { n++; if (!ok) { bad++; first ??= why; } }

                var looks = new[]
                {
                    ("Scrapper",   TankGaugeKind.SightGlass),
                    ("Industrial", TankGaugeKind.SightGlass),
                    ("Modern",     TankGaugeKind.InsetWindow),
                    ("Futuristic", TankGaugeKind.InsetWindow),
                };
                var liquids = new[]
                {
                    ("Water",    0.20f, 0.55f, 0.90f),
                    ("Tar",      0.08f, 0.08f, 0.09f),
                    ("Chemfuel", 0.90f, 0.65f, 0.15f),
                    ("Slime",    0.30f, 0.85f, 0.25f),
                };
                int cap = 160000;
                int[] stocks = { 0, 40000, 80000, 120000, 160000, 180000 };

                foreach (var (look, wantKind) in looks)
                foreach (var (liqName, r, g, b) in liquids)
                {
                    float prevFill = -1f;
                    foreach (int stock in stocks)
                    {
                        var q = RM_TankGaugeMath.Compute(true, look, stock, cap, r, g, b, 1f);
                        float wantFill = Math.Min(1f, Math.Max(0f, (float)stock / cap));
                        Need(q.Visible && q.Kind == wantKind, $"{look}/{liqName}: kind={q.Kind} visible={q.Visible}");
                        Need(Math.Abs(q.Fill - wantFill) < 1e-5f, $"{look}/{liqName} stock={stock}: fill={q.Fill} != {wantFill}");
                        Need(Math.Abs(q.FillHeight - q.FrameHeight * wantFill) < 1e-5f, $"{look}/{liqName} stock={stock}: FillHeight mismatch");
                        Need(q.Fill >= prevFill - 1e-6f, $"{look}/{liqName}: fill regressed");
                        if (stock > 0)
                        {
                            Need(Math.Abs(q.R - r) < 1e-5f && Math.Abs(q.G - g) < 1e-5f && Math.Abs(q.B - b) < 1e-5f,
                                $"{look}/{liqName}: colour ({q.R},{q.G},{q.B}) != ({r},{g},{b})");
                        }
                        prevFill = q.Fill;
                    }

                    var off = RM_TankGaugeMath.Compute(false, look, 80000, cap, r, g, b, 1f);
                    Need(!off.Visible && off.Fill == 0f, $"{look}/{liqName}: disabled gauge still visible");
                }

                Report("tank gauge look geometry, fill fraction, and liquid colour", bad, 0, n, first);
            });

            Case("TankGauge_runtime_wiring", () =>
            {
                int bad = 0, n = 0;
                string first = null;
                void Need(bool ok, string why) { n++; if (!ok) { bad++; first ??= why; } }

                string settings = RiverSwitchFlipChecks.Src(Path.Combine("Machinery", "RM_MachinerySettings.cs"));
                Need(settings.Contains("tankGaugeEnabled"), "RM_MachinerySettings missing tankGaugeEnabled");

                string tank = RiverSwitchFlipChecks.Src(Path.Combine("LiquidTypes", "Building_LiquidTank.cs"));
                Need(tank.Contains("RM_TankGaugeMath.Compute"), "Building_LiquidTank does not call RM_TankGaugeMath.Compute");
                Need(tank.Contains("ProofTankGauges"), "Building_LiquidTank missing ProofTankGauges");

                string csproj = RiverSwitchFlipChecks.Src("RimMandrake_FlowWorks.csproj");
                Need(csproj.Contains("Machinery\\RM_TankGaugeMath.cs"), "RM_TankGaugeMath.cs missing from mod csproj");

                Report("tank gauge runtime wiring", bad, 0, n, first);
            });
        }
    }
}
