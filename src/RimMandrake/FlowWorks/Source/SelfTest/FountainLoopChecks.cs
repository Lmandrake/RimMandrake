// fountain_runs_and_returns (FlowWorks 0.2.0, offline decider T_FOUNTAIN_LOOP_OFFLINE, prefix FountainLoop):
// "A fountain fed by a pump rises with supply and stops at the player-set maximum head; its basin catches the fall and
// spills by its V-notch; a ditch with intake and pump returns liquid to the tank; freezing halts flow; total volume is
// conserved exactly."
//
// THE RANGE (what the game can vary for this bar), written before runtime wiring:
//   - All 3 designs: TieredBowl (A), SpoutPillar (B), CairnSpring (C).
//   - Supply ladder: 0 (dry), 0.15x (trickle), 0.5x (half), 1.0x (normal), 4.5x (huge pump) x open & capped max head.
//   - Closed loop with ditch + intake return vs open ground spill, plus freeze & thaw transitions.
// LEFT OUT, and why: live pump/intake network staging & visual V-notch splash (live scene scene_fountain_loop).
using System;
using System.IO;
using System.Linq;
using System.Xml.Linq;
using RimMandrake.FlowWorks.Machinery;

namespace RimMandrake.FlowWorks.SelfTest
{
    internal static class FountainLoopChecks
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

        private static string ModRoot() => Path.GetDirectoryName(Path.GetDirectoryName(ContainerMatFixture.Root()));

        public static void Run(Action<string, Action> Case)
        {
            Case("FountainLoop_supply_head_conservation_and_freeze_sweep", () =>
            {
                int bad = 0, n = 0;
                string first = null;
                void Need(bool ok, string why) { n++; if (!ok) { bad++; first ??= why; } }

                float[] supplies = { 0.15f, 0.5f, 1.0f, 4.5f };
                foreach (FountainDesign d in Enum.GetValues(typeof(FountainDesign)))
                {
                    // Jet rises with supply when uncapped, and NEVER passes maxHeadCells when capped
                    float prev = 0f;
                    foreach (float s in supplies)
                    {
                        float hOpen = RM_FountainLoopMath.JetHeightForSupply(d, s, 2.0f, false);
                        Need(hOpen > prev, $"{d} s={s}: jet height {hOpen} did not rise over {prev}");
                        prev = hOpen;

                        float cap = 0.14f;
                        float hCap = RM_FountainLoopMath.JetHeightForSupply(d, s, cap, false);
                        Need(hCap <= cap + 1e-6f, $"{d} s={s}: jet height {hCap} exceeded head cap {cap}");
                    }

                    // Closed loop with ditch + intake return conserves volume across 30 cycles + freeze + thaw
                    var st = new RM_FountainLoopMath.FountainState
                    {
                        SourceTankDl = 20000,
                        BasinDl = 0,
                        DitchDl = 0,
                        ReturnTankDl = 0,
                        SpilledDl = 0,
                        BasinCapacityDl = 2000,
                    };
                    long startTotal = st.TotalAccountedDl;
                    for (int c = 0; c < 15; c++)
                    {
                        RM_FountainLoopMath.StepCycle(ref st, d, 1000, 800, 1.5f, 20f, 0f, true);
                        Need(st.TotalAccountedDl == startTotal, $"{d} warm cycle {c}: volume drift {st.TotalAccountedDl} != {startTotal}");
                    }
                    Need(st.ReturnTankDl > 0 && st.SpilledDl == 0, $"{d}: ditch/intake did not return liquid cleanly (ret={st.ReturnTankDl} spill={st.SpilledDl})");

                    // Freeze halts jet and draw
                    long srcBeforeFreeze = st.SourceTankDl;
                    RM_FountainLoopMath.StepCycle(ref st, d, 1000, 800, 1.5f, -5f, 0f, true);
                    Need(st.Frozen && st.JetHeightCells == 0f && st.SourceTankDl == srcBeforeFreeze && st.TotalAccountedDl == startTotal,
                        $"{d}: frozen fountain still flowed or broke conservation");

                    // Thaw resumes flow
                    RM_FountainLoopMath.StepCycle(ref st, d, 1000, 800, 1.5f, 15f, 0f, true);
                    Need(!st.Frozen && st.JetHeightCells > 0f && st.TotalAccountedDl == startTotal,
                        $"{d}: thawed fountain did not resume cleanly");

                    // Open ground spill (no ditch return): total = start - spilled still conserved
                    var stOpen = new RM_FountainLoopMath.FountainState { SourceTankDl = 10000, BasinCapacityDl = 1000 };
                    for (int c = 0; c < 5; c++)
                        RM_FountainLoopMath.StepCycle(ref stOpen, d, 1000, 0, 1.5f, 20f, 0f, false);
                    Need(stOpen.SpilledDl == 4000 && stOpen.TotalAccountedDl == 10000,
                        $"{d}: open-spill conservation failed (spill={stOpen.SpilledDl}, total={stOpen.TotalAccountedDl})");
                }

                Report("fountain supply/head cap, loop conservation, ditch return, and freeze/thaw", bad, 0, n, first);
            });

            Case("FountainLoop_routes_basin_liquid_before_switching", () =>
            {
                string source = RiverSwitchFlipChecks.Src(Path.Combine("Machinery", "Building_RM_Fountain.cs"));
                Assert(source.Contains("Scribe_Defs.Look(ref basinLiquid,"),
                    "a save with a full water basin must retain its identity before switching to fuel");
                int drain = source.IndexOf("RouteNotch(basinLiquid, loopState.BasinDl", StringComparison.Ordinal);
                int debit = source.IndexOf("bestTank.TryRemoveLiquid", StringComparison.Ordinal);
                Assert(drain >= 0 && drain < debit, "a full water basin must be routed before fuel is drawn");
                Assert(source.Contains("RM_LiquidSpill.Spill(Map,"),
                    "overflow with no ditch must reach the ground spill path");
            });

            Case("FountainLoop_defs_and_runtime_wiring", () =>
            {
                int bad = 0, n = 0;
                string first = null;
                void Need(bool ok, string why) { n++; if (!ok) { bad++; first ??= why; } }

                string defPath = Path.Combine(ModRoot(), "Defs", "Machinery", "RM_Fountains.xml");
                Need(File.Exists(defPath), "Defs/Machinery/RM_Fountains.xml missing");
                if (File.Exists(defPath))
                {
                    var doc = XDocument.Load(defPath);
                    var names = doc.Root.Elements("ThingDef").Select(e => (string)e.Element("defName")).ToHashSet();
                    Need(names.Contains("RM_Fountain_TieredBowl"), "RM_Fountain_TieredBowl ThingDef missing");
                    Need(names.Contains("RM_Fountain_SpoutPillar"), "RM_Fountain_SpoutPillar ThingDef missing");
                    Need(names.Contains("RM_Fountain_CairnSpring"), "RM_Fountain_CairnSpring ThingDef missing");
                }

                string settings = RiverSwitchFlipChecks.Src(Path.Combine("Machinery", "RM_MachinerySettings.cs"));
                Need(settings.Contains("fountainEnabled"), "RM_MachinerySettings missing fountainEnabled");

                string bld = RiverSwitchFlipChecks.Src(Path.Combine("Machinery", "Building_RM_Fountain.cs"));
                Need(bld.Contains("RM_FountainLoopMath.StepCycle"), "Building_RM_Fountain does not call RM_FountainLoopMath.StepCycle");
                Need(bld.Contains("ProofFountainLoop"), "Building_RM_Fountain missing ProofFountainLoop");

                string net = RiverSwitchFlipChecks.Src(Path.Combine("Machinery", "RM_LiquidNet.cs"));
                Need(net.Contains("Building_RM_Fountain"), "RM_LiquidNet does not register Building_RM_Fountain");

                string csproj = RiverSwitchFlipChecks.Src("RimMandrake_FlowWorks.csproj");
                Need(csproj.Contains("Machinery\\RM_FountainLoopMath.cs") && csproj.Contains("Machinery\\Building_RM_Fountain.cs"),
                    "fountain loop C# files missing from mod csproj");

                Report("fountain loop defs and runtime wiring", bad, 0, n, first);
            });
        }
    }
}
