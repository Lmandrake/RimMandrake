// set_liquid_per_tank_and_outlet + monitor_opens_network_panel (FlowWorks 0.2.0, offline decider T_LIQUID_PICKER_OFFLINE, prefix LiquidPicker):
// "Water and fuel stay apart on one shared pipe network when tanks and outlets choose their liquid; an outlet gets only
// its chosen liquid or waits (never falls back to largest stock); empty tanks can be set or cleared, unset tanks take
// first fill; a central monitor opens the network panel showing stock, in/out flows, and each end's choice, and no panel
// opens without a monitor on the network."
//
// THE RANGE (what the game can vary for these two bars), written before runtime wiring:
//   - Tanks: empty unset, empty set to water/fuel, stocked water/fuel, changing choice empty vs non-empty.
//   - Outlets: water fountain, chemfuel hose, water sprinkler with water empty (fuel stocked!), drinking reserve guard,
//     competing outlets, pre-0.2.0 unset save fallback, picker switch off.
//   - Network split/join & monitor gating: no monitor -> null panel; with monitor -> panel lists stock, in/out flows,
//     endpoints, and edits choices; split network drops monitor from the unmonitored half.
// LEFT OUT, and why: RimWorld Window GUI layout & click interaction (live scenes scene_two_liquids_one_network, scene_network_panel).
using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Xml.Linq;
using RimMandrake.FlowWorks.Machinery;

namespace RimMandrake.FlowWorks.SelfTest
{
    internal static class LiquidPickerChecks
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
            // set_liquid_per_tank_and_outlet, the outflow hose (blind cycle 2, RIMMANDRAKE_ADD_OUTFLOW_HOSE_LIQUID_CHOICE):
            // "an Outflow hose end set to water lets no chemfuel out; unset keeps 0.1.0 behaviour".
            Case("LiquidPicker_outflow_hose_end_choice", () =>
            {
                const string Water = "RM_Liquid_FreshWater", Fuel = "RM_Liquid_Chemfuel";
                int bad = 0, n = 0;
                string first = null;
                void Need(bool ok, string why) { n++; if (!ok) { bad++; first ??= why; } }
                foreach (bool pickerOn in new[] { true, false })
                foreach (string chosen in new string[] { null, "", Water, Fuel })
                foreach (string liquid in new string[] { null, Water, Fuel })
                {
                    bool expect = !pickerOn || string.IsNullOrEmpty(chosen) || chosen == liquid;
                    Need(RM_LiquidPickerMath.OutflowAllows(pickerOn, chosen, liquid) == expect,
                        $"picker {pickerOn} chosen '{chosen}' liquid '{liquid}': expected {expect}");
                }
                // the three outflow paths ask: the pump's draw and pour (its Outlet) and the Dump tank's drain
                string pump = RiverSwitchFlipChecks.Src(Path.Combine("LiquidTypes", "Building_LiquidPump.cs"));
                Need(System.Text.RegularExpressions.Regex.IsMatch(pump, @"private RM_OutletKind Outlet\([^{]*\{[^}]*RM_LiquidNet\.OutflowAllows\("), "the pump's Outlet does not ask the end's liquid choice");
                string net = RiverSwitchFlipChecks.Src(Path.Combine("Machinery", "RM_LiquidNet.cs"));
                int drain = net.IndexOf("private static void DumpDrain(", StringComparison.Ordinal);
                Need(drain >= 0 && net.IndexOf("OutflowAllows(", drain, StringComparison.Ordinal) > drain, "DumpDrain does not ask the end's liquid choice");
                Need(net.Contains("public static bool OutflowAllows(RM_NetPort"), "RM_LiquidNet has no OutflowAllows for a port");
                string reel = RiverSwitchFlipChecks.Src(Path.Combine("Hose", "CompHoseReel.cs"));
                Need(reel.Contains("public LiquidDef chosenLiquid") && reel.Contains("\"rmOutflowLiquid\""), "CompHoseReel does not keep a saved liquid choice");
                Need(reel.Contains("RM_NetworkMonitor.OpenLiquidPickerMenu"), "CompHoseReel has no liquid picker on its Outflow end");
                Report("outflow hose end liquid choice", bad, 0, n, first);
            });

            // monitor_opens_network_panel, fountain and hose ends (RIMMANDRAKE_LIST_FOUNTAIN_ENDS_ON_NETWORK_PANEL):
            // "reads in one panel ... every end's chosen liquid, and can change an end's choice there".
            Case("LiquidPicker_panel_lists_fountain_and_hose_ends", () =>
            {
                const string Water = "RM_Liquid_FreshWater", Fuel = "RM_Liquid_Chemfuel";
                int bad = 0, n = 0;
                string first = null;
                void Need(bool ok, string why) { n++; if (!ok) { bad++; first ??= why; } }
                var eps = new List<RM_LiquidPickerMath.PanelEndpoint>
                {
                    RM_LiquidPickerMath.FountainEndpoint(11, "Fountain", Water),
                    RM_LiquidPickerMath.HoseEndpoint(12, "Hose reel", null),
                    new RM_LiquidPickerMath.PanelEndpoint { Id = 13, Label = "Tank", Kind = "Tank", StoredLiquid = Fuel, StoredUnits = 500 },
                };
                var model = RM_LiquidPickerMath.BuildPanelModel(true, true, eps);
                Need(model != null && model.Endpoints.Any(e => e.Kind == "Fountain" && e.ChosenLiquid == Water), "the panel lists no fountain with its choice");
                Need(model != null && model.Endpoints.Any(e => e.Kind == "Hose" && e.ChosenLiquid == null), "the panel lists no hose end");
                Need(RM_LiquidPickerMath.PanelKindEditable("Fountain") && RM_LiquidPickerMath.PanelKindEditable("Hose")
                    && RM_LiquidPickerMath.PanelKindEditable("Sprinkler") && RM_LiquidPickerMath.PanelKindEditable("Tank")
                    && !RM_LiquidPickerMath.PanelKindEditable("Pump") && !RM_LiquidPickerMath.PanelKindEditable("Monitor"), "which kinds the panel edits");
                Need(RM_LiquidPickerMath.TrySetEndpointChoice(eps, 11, Fuel) && eps[0].ChosenLiquid == Fuel, "a fountain's choice was not changed in the panel model");
                Need(RM_LiquidPickerMath.TrySetEndpointChoice(eps, 12, Water) && eps[1].ChosenLiquid == Water, "a hose end's choice was not changed in the panel model");
                Need(!RM_LiquidPickerMath.TrySetEndpointChoice(eps, 13, Water), "a stocked tank's choice changed");
                string mon = RiverSwitchFlipChecks.Src(Path.Combine("Machinery", "RM_NetworkMonitor.cs"));
                Need(mon.Contains("RM_LiquidPickerMath.FountainEndpoint(") && mon.Contains("RM_LiquidPickerMath.HoseEndpoint("), "BuildModelFor does not list fountain and hose ends");
                int apply = mon.IndexOf("public static bool ApplyChoiceById(", StringComparison.Ordinal);
                Need(apply >= 0 && mon.IndexOf("Building_RM_Fountain", apply, StringComparison.Ordinal) > apply && mon.IndexOf("CompHoseReel", apply, StringComparison.Ordinal) > apply, "ApplyChoiceById does not set a fountain's or a hose end's choice");
                Need(mon.Contains("RM_LiquidPickerMath.PanelKindEditable(ep.Kind)"), "the panel's Set liquid button is not offered on fountain and hose rows");
                Report("network panel fountain and hose ends", bad, 0, n, first);
            });

            Case("LiquidPicker_panel_attributes_measured_hose_discharge", () =>
            {
                const string Water = "RM_Liquid_FreshWater", Fuel = "RM_Liquid_Chemfuel";
                var unset = RM_LiquidPickerMath.HoseEndpoint(1, "Unset reel", null);
                unset.OutFlowLiquid = Water;
                unset.OutFlowPerDay = 100;
                var configured = RM_LiquidPickerMath.HoseEndpoint(2, "Configured reel", Fuel);
                configured.OutFlowLiquid = Water;
                configured.OutFlowPerDay = 200;
                var panel = RM_LiquidPickerMath.BuildPanelModel(true, true, new[] { unset, configured });
                Assert(panel.OutFlowByLiquid.TryGetValue(Water, out int total) && total == 300,
                    "committed water from both hoses must appear in the water total");
                Assert(!panel.OutFlowByLiquid.ContainsKey(Fuel) && panel.Endpoints[1].ChosenLiquid == Fuel,
                    "the displayed choice must not relabel the measured discharge");
            });

            Case("LiquidPicker_routing_reserve_split_join_and_panel_sweep", () =>
            {
                int bad = 0, n = 0;
                string first = null;
                void Need(bool ok, string why) { n++; if (!ok) { bad++; first ??= why; } }

                const string Water = "RM_Liquid_FreshWater";
                const string Fuel = "RM_Liquid_Chemfuel";

                // Tank acceptance & choice rules
                Need(RM_LiquidPickerMath.TankAccepts(null, null, 0, Water), "unset empty tank refused first fill");
                Need(RM_LiquidPickerMath.TankAccepts(null, null, 0, Fuel), "unset empty tank refused fuel first fill");
                Need(RM_LiquidPickerMath.TankAccepts(Water, null, 0, Water), "water-set empty tank refused water");
                Need(!RM_LiquidPickerMath.TankAccepts(Water, null, 0, Fuel), "water-set empty tank accepted fuel");
                Need(!RM_LiquidPickerMath.TankAccepts(null, Water, 500, Fuel), "water-stocked tank accepted fuel");
                Need(RM_LiquidPickerMath.TankAccepts(null, Water, 500, Water), "water-stocked tank refused water");
                Need(RM_LiquidPickerMath.CanChangeTankChoice(0), "empty tank could not change choice");
                Need(!RM_LiquidPickerMath.CanChangeTankChoice(100), "non-empty tank allowed changing choice");

                // Shared network with water + chemfuel: each outlet gets ONLY its chosen liquid or waits (NEVER falls back!)
                var bothStock = new Dictionary<string, int> { { Water, 5000 }, { Fuel, 80000 } };
                var fuelOnly = new Dictionary<string, int> { { Water, 0 }, { Fuel, 80000 } };
                Need(RM_LiquidPickerMath.ResolveOutletLiquid(true, Water, bothStock, Fuel) == Water,
                    "water outlet on shared net did not get water when fuel had larger stock");
                Need(RM_LiquidPickerMath.ResolveOutletLiquid(true, Fuel, bothStock, Water) == Fuel,
                    "fuel outlet on shared net did not get fuel");
                Need(RM_LiquidPickerMath.ResolveOutletLiquid(true, Water, fuelOnly, Fuel) == null,
                    "water outlet fell back to fuel (largest stock) instead of waiting when water empty");

                // Drinking reserve blocks non-drinker water outlet when water <= reserve, allows drinker
                var lowWater = new Dictionary<string, int> { { Water, 1500 }, { Fuel, 80000 } };
                Need(RM_LiquidPickerMath.ResolveOutletLiquid(true, Water, lowWater, Fuel, false, 2000) == null,
                    "water outlet ignored drinking reserve");
                Need(RM_LiquidPickerMath.ResolveOutletLiquid(true, Water, lowWater, Fuel, true, 2000) == Water,
                    "drinker blocked from drinking reserve");

                // Saves from before kinds (chosenLiquid == null) keep legacy fallback
                Need(RM_LiquidPickerMath.ResolveOutletLiquid(true, null, fuelOnly, Fuel) == Fuel,
                    "pre-0.2.0 unset outlet lost legacy fallback");

                // Monitor panel: null without monitor; lists stock, in/out flows, and endpoints with monitor
                var eps = new List<RM_LiquidPickerMath.PanelEndpoint>
                {
                    new RM_LiquidPickerMath.PanelEndpoint { Id = 1, Label = "Water Tank", Kind = "Tank", ChosenLiquid = Water, StoredLiquid = Water, StoredUnits = 5000, Capacity = 160000, InFlowPerDay = 12000 },
                    new RM_LiquidPickerMath.PanelEndpoint { Id = 2, Label = "Fuel Tank",  Kind = "Tank", ChosenLiquid = Fuel,  StoredLiquid = Fuel,  StoredUnits = 80000, Capacity = 160000, InFlowPerDay = 6000 },
                    new RM_LiquidPickerMath.PanelEndpoint { Id = 3, Label = "Empty Tank", Kind = "Tank", ChosenLiquid = null,  StoredLiquid = null,  StoredUnits = 0,     Capacity = 160000 },
                    new RM_LiquidPickerMath.PanelEndpoint { Id = 4, Label = "Sprinkler",  Kind = "Sprinkler", ChosenLiquid = Water, OutFlowPerDay = 4000 },
                    new RM_LiquidPickerMath.PanelEndpoint { Id = 5, Label = "Hose",       Kind = "Hose",      ChosenLiquid = Fuel,  OutFlowPerDay = 2000 },
                };
                Need(RM_LiquidPickerMath.BuildPanelModel(true, false, eps) == null, "panel opened without a monitor on the network");
                Need(RM_LiquidPickerMath.BuildPanelModel(false, true, eps) == null, "panel opened when monitor switch off");

                var panel = RM_LiquidPickerMath.BuildPanelModel(true, true, eps);
                Need(panel != null && panel.HasMonitor, "panel failed to build with monitor present");
                if (panel != null)
                {
                    Need(panel.StockByLiquid[Water] == 5000 && panel.StockByLiquid[Fuel] == 80000, "panel stock totals mismatch");
                    Need(panel.InFlowByLiquid[Water] == 12000 && panel.InFlowByLiquid[Fuel] == 6000, "panel inflow totals mismatch");
                    Need(panel.OutFlowByLiquid[Water] == 4000 && panel.OutFlowByLiquid[Fuel] == 2000, "panel outflow totals mismatch");
                    Need(panel.Endpoints.Count == 5, "panel endpoint count mismatch");

                    // Panel edits choices: empty tank and sprinkler succeed, stocked tank refused
                    Need(RM_LiquidPickerMath.TrySetEndpointChoice(panel.Endpoints, 3, Fuel) && panel.Endpoints[2].ChosenLiquid == Fuel,
                        "failed to set empty tank choice from panel");
                    Need(!RM_LiquidPickerMath.TrySetEndpointChoice(panel.Endpoints, 1, Fuel),
                        "panel allowed changing liquid of a stocked tank");
                    Need(RM_LiquidPickerMath.TrySetEndpointChoice(panel.Endpoints, 4, Fuel) && panel.Endpoints[3].ChosenLiquid == Fuel,
                        "failed to change sprinkler choice from panel");
                }

                // Network split: unmonitored half has no panel, monitored half retains only its own stock
                var halfA = eps.Take(2).ToList();
                var halfB = eps.Skip(2).ToList();
                Need(RM_LiquidPickerMath.BuildPanelModel(true, false, halfB) == null, "split unmonitored half opened panel");
                var panelA = RM_LiquidPickerMath.BuildPanelModel(true, true, halfA);
                Need(panelA != null && panelA.Endpoints.Count == 2, "split monitored half panel wrong");

                Report("liquid picker routing, drinking reserve, split/join, and monitor panel model", bad, 0, n, first);
            });

            Case("LiquidPicker_fountain_never_fed_unchosen_fuel", () =>
            {
                // blind cycle 1 (judge-1796584913): "A fountain is never fed a fuel that the player did not choose." A fountain with
                // no choice (or with the picker off) falls back to the largest stock that is not a fuel, or to its own chosen fuel.
                int bad = 0, n = 0;
                string first = null;
                void Need(bool ok, string why) { n++; if (!ok) { bad++; first ??= why; } }
                const string W = "RM_Liquid_FreshWater", F = "RM_Liquid_Chemfuel", A = "RM_Liquid_Astrofuel", T = "RM_Liquid_Tar";
                Func<string, bool> fuel = s => s == F || s == A || s == T;
                var rng = new Random(1796584913);
                string[] all = { W, F, A, T, "RM_Liquid_Brine" };
                for (int i = 0; i < 4000; i++)
                {
                    var stock = new Dictionary<string, int>();
                    foreach (string x in all) if (rng.Next(3) > 0) stock[x] = 1 + rng.Next(5000);
                    string chosen = rng.Next(3) == 0 ? null : all[rng.Next(all.Length)];
                    bool pickerOn = rng.Next(4) > 0;
                    string fb = RM_LiquidPickerMath.FountainFallback(stock, chosen, fuel);
                    string got = RM_LiquidPickerMath.ResolveOutletLiquid(pickerOn, chosen, stock, fb);
                    Need(got == null || !fuel(got) || got == chosen, $"seed 1796584913 case {i}: chose {chosen ?? "nothing"}, picker {pickerOn}, fed {got}");
                    string bestSafe = stock.Where(kv => !fuel(kv.Key) || kv.Key == chosen).OrderByDescending(kv => kv.Value).Select(kv => kv.Key).FirstOrDefault();
                    Need(fb == null ? bestSafe == null : bestSafe != null && stock[fb] == stock[bestSafe], $"case {i}: fallback {fb} not the largest allowed stock {bestSafe}");
                }
                string bld = RiverSwitchFlipChecks.Src(Path.Combine("Machinery", "Building_RM_Fountain.cs"));
                Need(bld.Contains("RM_LiquidPickerMath.FountainFallback("), "Building_RM_Fountain does not take its fallback from FountainFallback");
                Report("a fountain is never fed a fuel the player did not choose", bad, 0, n, first);
            });

            Case("LiquidPicker_runtime_wiring", () =>
            {
                int bad = 0, n = 0;
                string first = null;
                void Need(bool ok, string why) { n++; if (!ok) { bad++; first ??= why; } }

                string settings = RiverSwitchFlipChecks.Src(Path.Combine("Machinery", "RM_MachinerySettings.cs"));
                Need(settings.Contains("liquidPickerEnabled"), "RM_MachinerySettings missing liquidPickerEnabled");
                Need(settings.Contains("networkMonitorEnabled"), "RM_MachinerySettings missing networkMonitorEnabled");

                string tank = RiverSwitchFlipChecks.Src(Path.Combine("LiquidTypes", "Building_LiquidTank.cs"));
                Need(tank.Contains("RM_LiquidPickerMath.TankAccepts"), "Building_LiquidTank does not enforce RM_LiquidPickerMath.TankAccepts");
                Need(tank.Contains("chosenLiquid"), "Building_LiquidTank missing chosenLiquid field");

                string sprinkle = RiverSwitchFlipChecks.Src(Path.Combine("Sprinklers", "RM_Sprinkle.cs"));
                Need(sprinkle.Contains("RM_LiquidPickerMath.ResolveOutletLiquid"), "RM_Sprinkle does not call RM_LiquidPickerMath.ResolveOutletLiquid");

                string mon = RiverSwitchFlipChecks.Src(Path.Combine("Machinery", "RM_NetworkMonitor.cs"));
                Need(mon.Contains("class Building_RM_CentralMonitor"), "RM_NetworkMonitor missing Building_RM_CentralMonitor");
                Need(mon.Contains("class Dialog_RM_NetworkPanel"), "RM_NetworkMonitor missing Dialog_RM_NetworkPanel");
                Need(mon.Contains("ProofTwoLiquids") && mon.Contains("ProofNetworkPanel"), "RM_NetworkMonitor missing live proof helpers");

                var logDoc = XDocument.Load(Path.Combine(ModRoot(), "Defs", "Machinery", "RM_LiquidLogistics.xml"));
                Need(logDoc.Root.Elements("ThingDef").Any(e => (string)e.Element("defName") == "RM_CentralMonitor"),
                    "RM_LiquidLogistics.xml missing RM_CentralMonitor ThingDef");

                string csproj = RiverSwitchFlipChecks.Src("RimMandrake_FlowWorks.csproj");
                Need(csproj.Contains("Machinery\\RM_LiquidPickerMath.cs"), "RM_LiquidPickerMath.cs missing from mod csproj");
                Need(csproj.Contains("Machinery\\RM_NetworkMonitor.cs"), "RM_NetworkMonitor.cs missing from mod csproj");

                Report("liquid picker and network monitor runtime wiring", bad, 0, n, first);
            });
        }
    }
}
