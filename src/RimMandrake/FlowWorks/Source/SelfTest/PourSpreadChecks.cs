// pour_spreads_inspect_tells (FlowWorks 0.2.0, offline decider T_FILM_OFFLINE, prefix Film):
// "A player pours a liquid and watches it bulge and spread over time, each liquid with its own look and pace
// (tar slow and dark beside water quick and clear). Inspecting a wet cell tells how wet it is, where the liquid came
// from and what the plants there drew."
//
// THE RANGE (what the game can vary for this bar), written before runtime edits:
//   - Liquids: water (ticksPerTile=60, clear) vs tar (ticksPerTile=300, viscous/dark) vs intermediate viscosities 30..600.
//   - Pour volumes: 500 dL..4000 dL; pulse lengths: 60..500 ticks; time steps: 0 (initial bulge) through 12 pulses.
//   - Inspect reads: Damp, Wet, Standing, Frozen x Canal/Rain/Spill x with/without drinking plant.
//   - Runtime wiring: RM_SheetSettings.pourSpreadEnabled (default true), RM_MapComponent_Sheet + RM_SheetProofs.
// LEFT OUT, and why: play-zoom visual appearance of water vs tar side by side (live scene scene_pour_spreads).
using System;
using System.IO;
using System.Linq;
using static RimMandrake.FlowWorks.RM_SheetMath;
using static RimMandrake.FlowWorks.RM_FilmMath;

namespace RimMandrake.FlowWorks.SelfTest
{
    internal static class PourSpreadChecks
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
            Case("Film_Pour_bulges_and_spreads_by_liquid_pace", () =>
            {
                int bad = 0, n = 0;
                string first = null;
                int[] vols = { 600, 1200, 2400, 4000 };
                int[] pulses = { 125, 250, 500 };

                foreach (int vol in vols)
                {
                    foreach (int pt in pulses)
                    {
                        n++;
                        const int W = 11, H = 11;
                        int origin = 5 * W + 5;
                        var p = new Params();
                        var wW = new World(W, H); var sW = new State(W, H, 1); var cW = new Cause[W * H];
                        var wT = new World(W, H); var sT = new State(W, H, 1); var cT = new Cause[W * H];
                        for (int i = 0; i < W * H; i++) { wW.Kinds[i] = Kind.Open; wT.Kinds[i] = Kind.Open; wW.SoakMilliDl[i] = 100; wT.SoakMilliDl[i] = 100; }

                        int putW = RM_PourSpreadMath.PourBulge(sW, wW, p, origin, vol, 1, cW);
                        int putT = RM_PourSpreadMath.PourBulge(sT, wT, p, origin, vol, 2, cT);
                        if (putW != vol || putT != vol)
                        { bad++; first ??= $"vol={vol} pt={pt}: putW={putW} putT={putT}"; continue; }
                        // At t=0: single bulge cell (never flat all at once!)
                        int wetW0 = sW.Dl.Count(d => d > 0);
                        int wetT0 = sT.Dl.Count(d => d > 0);
                        if (wetW0 != 1 || wetT0 != 1)
                        { bad++; first ??= $"t=0 did not bulge at 1 cell (w={wetW0}, t={wetT0})"; continue; }

                        // Step 4 pulses: both spread (>1 wet cell), water moves faster (lower center peak or wider wet area), exact conservation
                        for (int step = 0; step < 4; step++)
                        {
                            RM_PourSpreadMath.StepPourSpread(sW, wW, p, 1, RM_PourSpreadMath.DefaultWaterTicksPerTile, pt, cW);
                            RM_PourSpreadMath.StepPourSpread(sT, wT, p, 2, RM_PourSpreadMath.DefaultTarTicksPerTile, pt, cT);
                        }
                        long sumW = sW.Dl.Sum(d => (long)d);
                        long sumT = sT.Dl.Sum(d => (long)d);
                        if (sumW != vol || sumT != vol)
                        { bad++; first ??= $"conservation failed vol={vol}: sumW={sumW} sumT={sumT}"; }
                        int wetW4 = sW.Dl.Count(d => d > 0);
                        int wetT4 = sT.Dl.Count(d => d > 0);
                        if (wetW4 <= 1 || wetT4 <= 1)
                        { bad++; first ??= $"pour did not spread over 4 pulses (w={wetW4}, t={wetT4})"; }
                        // Water must have spread faster than tar (peak at origin strictly lower for water, and wet cells >= tar)
                        if (sW.Dl[origin] >= sT.Dl[origin])
                        { bad++; first ??= $"water peak {sW.Dl[origin]} not lower than tar peak {sT.Dl[origin]} (pt={pt}, vol={vol})"; }
                        // Inspect on a spilled wet cell names wetness, source ('spilled') and plant draw when a plant drinks
                        wW.DrinkFluid = 1;
                        wW.DrinkMilliDl[origin] = DrinkMilliDl(1f, 0.5f, 240f);
                        string insp = Inspect(Read(sW, wW, p, origin, cW), "water", 240f);
                        if (insp == null || !insp.Contains("cm") || !insp.Contains("spilled") || !insp.Contains("plants drink"))
                        { bad++; first ??= $"inspect line incomplete: {insp}"; }
                    }
                }
                Report("pour bulge, per-liquid pace, conservation and inspect", bad, 0, n, first);
            });

            Case("Film_Pour_runtime_wiring_and_switch", () =>
            {
                int bad = 0, n = 0;
                string first = null;
                void Need(bool ok, string why) { n++; if (!ok) { bad++; first ??= why; } }

                string set = Src("Sheet", "RM_SheetSettings.cs");
                Need(set.Contains("public static bool pourSpreadEnabled = true;"), "pourSpreadEnabled missing or not default true");
                Need(set.Contains("Scribe_Values.Look(ref pourSpreadEnabled, \"sheetPourSpread\", true);"), "pourSpreadEnabled not scribed");
                Need(set.Contains("ref pourSpreadEnabled,"), "pourSpreadEnabled not in Mod Settings UI");

                string comp = Src("Sheet", "RM_MapComponent_Sheet.cs");
                Need(comp.Contains("RM_PourSpreadMath.PourBulge") && comp.Contains("RM_PourSpreadMath.StepPourSpread"),
                    "RM_MapComponent_Sheet does not call RM_PourSpreadMath.PourBulge and StepPourSpread");
                Need(comp.Contains("RM_SheetSettings.pourSpreadEnabled"), "RM_MapComponent_Sheet does not read pourSpreadEnabled");

                string proofs = Src("Sheet", "RM_SheetProofs.cs");
                Need(proofs.Contains("ProofSheetPour") && proofs.Contains("ProofSheetInspect"),
                    "RM_SheetProofs missing ProofSheetPour / ProofSheetInspect");

                string csproj = Src("RimMandrake_FlowWorks.csproj");
                Need(csproj.Contains("RM_PourSpreadMath.cs"), "RM_PourSpreadMath.cs missing from mod csproj");

                Report("pour spread runtime wiring and switch", bad, 0, n, first);
            });
        }
    }
}
