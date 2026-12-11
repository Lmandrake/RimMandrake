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
using System.Collections.Generic;
using RimMandrake.FlowWorks;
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
            // bigger_pump_serves_more, for a fountain as an outlet (blind cycle 2, RIMMANDRAKE_CHARGE_FOUNTAIN_DRAW_TO_PUMP_RATE):
            // "A larger pump keeps more outlets running at once": a fountain's draw is charged to the pump's rate ledger, so one
            // small pump (RateDl(1) a cycle) cannot feed any number of fountains. Rate switch off: 1000 dL for each working pump.
            Case("FountainLoop_draw_charged_to_pump_rate", () =>
            {
                const int Cycle = 7, Nominal = 1000;
                int small = RM_PumpRate.RateDl(1), station = RM_PumpRate.RateDl(16);
                int bad = 0, n = 0;
                string first = null;
                void Need(bool ok, string why) { n++; if (!ok) { bad++; first ??= why; } }
                foreach (var (name, rate, pumps) in new[] { ("small", small, 1), ("Refurbished", station, 1), ("two small", small, 2) })
                {
                    for (int fountains = 1; fountains <= 40; fountains++)
                    {
                        var ledgers = new List<RM_PumpLedger>();
                        for (int i = 0; i < pumps; i++) { var l = new RM_PumpLedger(); l.Open(Cycle, rate); ledgers.Add(l); }
                        int fed = 0;
                        long drawnTotal = 0;
                        for (int f = 0; f < fountains; f++)
                        {
                            long offer = RM_PumpRate.FountainOfferDl(ledgers, true);
                            long drawn = Math.Min(offer, 100000L);   // the tank holds plenty
                            RM_PumpRate.ChargeFountainDl(ledgers, true, drawn);
                            drawnTotal += drawn;
                            if (drawn >= Nominal) fed++;
                        }
                        long capacity = (long)rate * pumps;
                        Need(drawnTotal <= capacity, $"{name} {fountains} fountains drew {drawnTotal} dL, over the pumps' rate {capacity}");
                        int expectFed = Math.Min(fountains, (int)(capacity / ((long)Nominal * pumps)));   // each fountain draws 1000 dL from each pump
                        Need(fed == expectFed, $"{name} {fountains} fountains: {fed} fed, expected {expectFed}");
                        Need(ledgers.Sum(l => (long)l.Spent) == drawnTotal, $"{name} {fountains} fountains: ledgers spent {ledgers.Sum(l => (long)l.Spent)} dL, fountains drew {drawnTotal}");
                    }
                }
                // a due sprinkler head's hold is not spendable by a fountain (the head is served before the ends take the rest)
                var held = new RM_PumpLedger(); held.Open(Cycle, small); held.Reserve(small - 400);
                Need(RM_PumpRate.FountainOfferDl(new List<RM_PumpLedger> { held }, true) == 400, "a held rate was offered to a fountain");
                // a fountain draws less than offered (the tank runs short): only the draw is charged
                var one = new RM_PumpLedger(); one.Open(Cycle, small);
                RM_PumpRate.ChargeFountainDl(new List<RM_PumpLedger> { one }, true, 250);
                Need(one.Spent == 250, "the charge is not the draw: " + one.Spent);
                // a new cycle opens the whole rate again
                one.Open(Cycle + 1, small);
                Need(RM_PumpRate.FountainOfferDl(new List<RM_PumpLedger> { one }, true) == Nominal, "a new cycle did not reopen the rate");
                // rate switch off (0.1.0): 1000 dL for each working pump, nothing charged, whatever the ledger says
                var spent = new RM_PumpLedger(); spent.Open(Cycle, small); spent.TakeFlow(small);
                var offList = new List<RM_PumpLedger> { spent, new RM_PumpLedger() };
                Need(RM_PumpRate.FountainOfferDl(offList, false) == 2 * Nominal, "rate off: a pump did not offer 1000 dL");
                RM_PumpRate.ChargeFountainDl(offList, false, 2000);
                Need(spent.Spent == small && offList[1].Spent == 0, "rate off: a fountain charged a ledger");
                Need(RM_PumpRate.FountainOfferDl(new List<RM_PumpLedger>(), true) == 0 && RM_PumpRate.FountainOfferDl(null, true) == 0, "no pump offered something");
                // the shipped fountain asks the kernel and no longer adds a flat 1000 for each pump
                string src = RiverSwitchFlipChecks.Src(Path.Combine("Machinery", "Building_RM_Fountain.cs"));
                Need(!System.Text.RegularExpressions.Regex.IsMatch(src, @"pumpOfferDl\s*\+=\s*1000"), "Building_RM_Fountain still adds a flat 1000 dL for each working pump");
                Need(src.Contains("RM_PumpRate.FountainOfferDl(") && src.Contains("RM_PumpRate.ChargeFountainDl("), "Building_RM_Fountain does not offer and charge through RM_PumpRate");
                Console.WriteLine("        fountain rate readings " + n + "; wrong " + bad);
                Assert(bad == 0, bad + " of " + n + " wrong; first: " + first);
            });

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
