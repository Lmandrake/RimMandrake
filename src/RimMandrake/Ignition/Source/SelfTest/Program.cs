// CLI entrypoint for RimMandrake: Ignition offline pure-C# kernel tests.
// Usage:
//   dotnet run --project RimMandrakeIgnition.SelfTest.csproj -c Release [-- --cases <dir>] [--only <suite>] [--defs <Defs dir>]
using System;
using System.IO;

namespace RimMandrake.Ignition.SelfTest
{
    internal static class Program
    {
        private static int Main(string[] args)
        {
            string caseDir = Path.Combine(AppContext.BaseDirectory, "..", "..", "..", "CaseTables");
            string only = null;

            for (int i = 0; i < args.Length; i++)
            {
                if (args[i] == "--cases" && i + 1 < args.Length)
                    caseDir = args[++i];
                else if (args[i] == "--only" && i + 1 < args.Length)
                    only = args[++i].Trim().ToLowerInvariant();
                else if (args[i] == "--defs" && i + 1 < args.Length)
                {
                    string defs = args[++i];
                    SootTests.DefsDir = defs;
                    FoamPathTests.DefsDir = defs;
                    FireSenseTests.DefsDir = defs;
                    FireStartMarkTests.DefsDir = defs;
                }
            }

            if (!Directory.Exists(caseDir))
            {
                // Fallback relative to CWD when launched via `dotnet run --project ...`
                string fallback = Path.GetFullPath(Path.Combine("src", "RimMandrake", "Ignition", "Source", "SelfTest", "CaseTables"));
                if (Directory.Exists(fallback)) caseDir = fallback;
            }

            if (!Directory.Exists(caseDir))
            {
                Console.Error.WriteLine($"ERROR: CaseTables directory not found: {caseDir}");
                return 2;
            }

            var runner = new TestRunner();
            bool Run(string name) => string.IsNullOrEmpty(only) || only == name;

            if (Run("wind")) KernelTests.RunWindSuite(runner, caseDir);
            if (Run("fire_edge")) KernelTests.RunFireEdgeSuite(runner, caseDir);
            if (Run("embers")) KernelTests.RunEmberSuite(runner, caseDir);
            if (Run("embers") || Run("ember_look")) EmberLookTests.Run(runner);
            if (Run("plumes")) KernelTests.RunPlumeSuite(runner, caseDir);
            if (Run("rooms")) KernelTests.RunRoomExchangeSuite(runner, caseDir);
            if (Run("contracts")) KernelTests.RunContractsSuite(runner);
            if (Run("settings")) KernelTests.RunSettingsSuite(runner);
            if (Run("game_rules")) GameRulesTests.Run(runner);
            if (Run("ash")) { AshTests.Run(runner); AshShowTests.Run(runner); }
            if (Run("black")) BlackTests.Run(runner);
            if (Run("blast")) BlastTests.Run(runner);
            if (Run("sky")) SkyTests.Run(runner);
            if (Run("smoke_flow")) SmokeFlowTests.Run(runner);
            if (Run("breathing_lane")) BreathingLaneTests.Run(runner);
            if (Run("soot")) SootTests.Run(runner);
            if (Run("blast_show")) BlastShowTests.Run(runner);
            if (Run("violent_fire")) ViolentFireTests.Run(runner);
            if (Run("fire_kinds")) FireKindTests.Run(runner);
            if (Run("ash_storm")) AshStormTests.Run(runner);
            if (Run("foam_path")) FoamPathTests.Run(runner);
            if (Run("fire_sense")) FireSenseTests.Run(runner);
            if (Run("incoming_fire")) IncomingFireTests.Run(runner);
            if (Run("fire_start_mark")) FireStartMarkTests.Run(runner);

            int total = runner.Passed + runner.Failed;
            if (total == 0)
            {
                Console.Error.WriteLine($"ERROR: No tests matched --only '{only}'");
                return 2;
            }

            string scope = string.IsNullOrEmpty(only) ? "all" : only;
            Console.WriteLine($"IGNITION_KERNELS ({scope}): {(runner.Failed == 0 ? "PASS" : "FAIL")} ({runner.Passed}/{total} passed, {runner.Failed} failed)");
            return runner.Failed == 0 ? 0 : 1;
        }
    }
}
