// pool_intake_feeds_pump (FlowWorks 0.2.0, offline decider T_PUMP_LIFT_OFFLINE, prefix PumpLift):
// "A player builds an intake in a deep pool and connects it to a pump on its network. The pump fills a tank from the pool,
// and the pool visibly drops as the tank fills. The draw stops when the pool falls below what the pump can lift or the
// intake stands exposed, and the intake says why it stopped. Without a pump on its network the intake draws nothing."
//
// THE RANGE (what the game can vary for this bar), written before runtime wiring:
//   - Placement: hasLiquid (true/false) x hasAdjacentStandable (true/false) x poolIntakeEnabled (true/false).
//   - Pump state on network: no working pump (control: draws nothing!), small pump (lift 8 m), refurbished station (lift 20 m).
//   - Pool surface depth: 0 m (brim) to 20 m in 0.5 m steps, plus exposed/dry (no liquid).
//   - Inspect string: must name the stop reason whenever CanDraw is false (no pump, exposed, below lift, switch off).
//   - Def & runtime wiring: RM_PoolIntake ThingDef (no terrainAffordanceNeeded so deep water allows it), PlaceWorker_PoolIntake,
//     RM_LiquidNet.RoleOfKind + PortsOf fixed intake port, RM_MachinerySettings.poolIntakeEnabled.
// LEFT OUT, and why: live visual pool recession and inspect pane capture in play (live scene scene_pool_intake_lift).
using System;
using System.IO;
using System.Linq;
using System.Xml.Linq;
using RimMandrake.FlowWorks.Machinery;

namespace RimMandrake.FlowWorks.SelfTest
{
    internal static class PoolIntakeChecks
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
        private static string Defs => Path.GetDirectoryName(ContainerMatFixture.Root());

        public static void Run(Action<string, Action> Case)
        {
            Case("PumpLift_PoolIntake_placement_and_status_sweep", () =>
            {
                int bad = 0, n = 0;
                string first = null;
                foreach (bool on in new[] { true, false })
                {
                    foreach (bool liq in new[] { true, false })
                    {
                        foreach (bool shore in new[] { true, false })
                        {
                            n++;
                            string why = RM_PoolIntakeMath.PlacementRefusal(liq, shore, on);
                            bool expectOk = on && liq && shore;
                            if ((why == null) != expectOk)
                            { bad++; first ??= $"place(on={on},liq={liq},shore={shore})={(why ?? "ok")}"; }
                        }
                    }
                }
                // Sweep working pump x liquid x lift x surface depth
                float[] lifts = { 0f, RM_PumpRate.SmallPumpLiftMetres, 20f };
                for (int notch = 0; notch <= 40; notch++)
                {
                    double surf = -notch * 0.5; // RM_PumpRate.CanLift takes negative-below-brim surface metres (0 = brim, -8 = 8 m down)
                    foreach (bool on in new[] { true, false })
                    {
                        foreach (bool pump in new[] { false, true })
                        {
                            foreach (bool liq in new[] { false, true })
                            {
                                foreach (float lift in lifts)
                                {
                                    n++;
                                    bool can = RM_PoolIntakeMath.CanDraw(on, pump, liq, lift, surf);
                                    string stop = RM_PoolIntakeMath.StopReason(on, pump, liq, lift, surf);
                                    string insp = RM_PoolIntakeMath.InspectLine(on, pump, liq, lift, surf);
                                    // Control law: without a working pump on the network, intake draws NOTHING!
                                    if (!pump && can)
                                    { bad++; first ??= $"intake drew with no working pump at surf={surf}"; }
                                    if (!liq && can)
                                    { bad++; first ??= $"exposed intake drew at surf={surf}"; }
                                    if (can != (stop == null))
                                    { bad++; first ??= $"CanDraw={can} vs StopReason={(stop ?? "null")}"; }
                                    if (string.IsNullOrWhiteSpace(insp))
                                    { bad++; first ??= "blank inspect line"; }
                                    if (!can && !liq && on && pump && !insp.Contains("exposed"))
                                    { bad++; first ??= $"exposed stop reason missing 'exposed': {insp}"; }
                                    if (!can && liq && on && pump && lift > 0f && !insp.Contains("lift"))
                                    { bad++; first ??= $"past-lift stop reason missing 'lift': {insp}"; }
                                }
                            }
                        }
                    }
                }
                Report("pool intake placement and status sweep", bad, 0, n, first);
            });

            Case("PumpLift_PoolIntake_def_and_runtime_wiring", () =>
            {
                int bad = 0, n = 0;
                string first = null;
                void Need(bool ok, string why) { n++; if (!ok) { bad++; first ??= why; } }

                string logPath = Path.Combine(Defs, "Machinery", "RM_LiquidLogistics.xml");
                XDocument doc = XDocument.Load(logPath);
                XElement def = doc.Descendants("ThingDef").FirstOrDefault(t => (string)t.Element("defName") == RM_PoolIntakeMath.DefName);
                Need(def != null, "RM_PoolIntake ThingDef missing from RM_LiquidLogistics.xml");
                if (def != null)
                {
                    Need((string)def.Element("thingClass") == "RimMandrake.FlowWorks.Machinery.Building_RM_PoolIntake", "RM_PoolIntake thingClass wrong");
                    Need(def.Element("terrainAffordanceNeeded") == null, "RM_PoolIntake must omit terrainAffordanceNeeded so deep water allows placement");
                    Need(def.Descendants("placeWorkers").Elements("li").Any(e => e.Value.Contains("PlaceWorker_PoolIntake")), "RM_PoolIntake missing PlaceWorker_PoolIntake");
                }

                string net = Src("Machinery", "RM_LiquidNet.cs");
                Need(net.Contains("Building_RM_PoolIntake"), "RM_LiquidNet does not register Building_RM_PoolIntake");
                string set = Src("Machinery", "RM_MachinerySettings.cs");
                Need(set.Contains("public static bool poolIntakeEnabled = true;"), "poolIntakeEnabled missing or not default true");
                Need(set.Contains("Scribe_Values.Look(ref poolIntakeEnabled, \"poolIntakeEnabled\", true);"), "poolIntakeEnabled not scribed");
                Need(set.Contains("ref poolIntakeEnabled,"), "poolIntakeEnabled not in Mod Settings UI");
                string rt = Src("Machinery", "RM_PoolIntake.cs");
                Need(rt.Contains("RM_PoolIntakeMath.PlacementRefusal") && rt.Contains("RM_PoolIntakeMath.InspectLine"), "RM_PoolIntake.cs does not call RM_PoolIntakeMath");
                string csproj = Src("RimMandrake_FlowWorks.csproj");
                Need(csproj.Contains("Machinery\\RM_PoolIntakeMath.cs") && csproj.Contains("Machinery\\RM_PoolIntake.cs"), "RM_PoolIntake files missing from mod csproj");

                Report("pool intake def and runtime wiring", bad, 0, n, first);
            });
        }
    }
}
