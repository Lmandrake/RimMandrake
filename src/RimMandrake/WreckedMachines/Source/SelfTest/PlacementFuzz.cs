// The seeded fuzz of where wrecks are found (../Kernel/RM_WreckedMachinesPlacement.cs, the shipped decision of RM_WreckPlacer) and of the
// hand-out filter (RM_WreckedMachinesPlacement.StripsHandout, the shipped decision of Patch_NoAncientHandouts). Two families:
//   found     the plan of one new map, over random tables (lines on or off, weights 0 or more, hand-edited rules), both switches, maps
//             with and without ruin rooms: a ruin map gets wrecks only in its rooms and never the ordinary wreck; an ordinary map gets at
//             most one wreck and never a component; a line that is off or weighs 0 is never placed; a switch that is off places nothing
//             of its kind; no ruin map gets more wrecks than its rooms or than the rules' top; the picks follow the weights; the
//             placement list (the proof's Placement) names exactly what the plan can place
//   handout   what the base game's generators may hand out: never an Ancient Component, never a Kludged or Refurbished level, an
//             Original only while its line is off, anything else untouched
// A failing case prints `family seed N: message`; --fuzz-seed N replays it.
// Range covered: tables of 0..8 lines, weights in {0, 0.01..5}, rules from the shipped def and from any hand-edited value (negative,
// inverted, chance above 1), room counts 0..12. Left out: whether a wreck FITS a room or a cell (the game's GenSpawn, read in the live
// scenes sc_ruin_holds_wrecks and sc_rare_wreck_ordinary_map), and which layouts count as an ancient ruin (data on the def).
using System;
using System.Collections.Generic;
using System.Linq;
using RimMandrake.WreckedMachines;

namespace RimMandrake.WreckedMachines.SelfTest
{
    internal static class PlacementFuzz
    {
        public static long RuinPlans, OrdinaryWrecks, Components, OffSkipped, WeightChecks;
        private static void Check(bool ok, string msg) { if (!ok) throw new Exception(msg); }

        private static List<RM_WreckedMachinesPlacement.Candidate> Table(Random r)
        {
            int n = r.Next(0, 9);
            var t = new List<RM_WreckedMachinesPlacement.Candidate>();
            for (int i = 0; i < n; i++)
                t.Add(new RM_WreckedMachinesPlacement.Candidate
                {
                    line = "line" + i,
                    on = r.Next(4) != 0,
                    weight = r.Next(6) == 0 ? 0f : r.Next(8) == 0 ? -(float)r.NextDouble() : 0.01f + (float)r.NextDouble() * 5f,
                });
            return t;
        }

        private static RM_WreckedMachinesPlacement.Rules Rules(Random r)
        {
            if (r.Next(3) == 0) return RM_WreckedMachinesPlacement.Rules.Shipped;
            return new RM_WreckedMachinesPlacement.Rules
            {
                wrecksPerRuinMapMin = r.Next(-2, 6),
                wrecksPerRuinMapMax = r.Next(-2, 9),
                componentChancePerRuinMap = (float)(r.NextDouble() * 3 - 1),
                ordinaryMapChance = (float)(r.NextDouble() * 3 - 1),
            };
        }

        public static List<string> Found(int cases, int seed0)
        {
            var fails = new List<string>();
            for (int c = 0; c < cases; c++)
            {
                int seed = seed0 + c; var r = new Random(seed); WreckedFuzz.Cases++;
                try
                {
                    if (c == 0)
                    {
                        var single = new[] { new RM_WreckedMachinesPlacement.Candidate { line = "smelter", on = true, weight = 1 } };
                        var shipped = RM_WreckedMachinesPlacement.Rules.Shipped;
                        Check(RM_WreckedMachinesPlacement.PlanFor(0, true, true, single, shipped, () => 0.1).ordinaryWreck == "smelter",
                            "draw 0.1 must place the ordinary wreck at the shipped chance");
                        Check(RM_WreckedMachinesPlacement.PlanFor(0, true, true, single, shipped, () => 0.3).ordinaryWreck == null,
                            "draw 0.3 must leave the ordinary map empty at the shipped chance");
                        var disabled = shipped;
                        disabled.ordinaryMapChance = 0;
                        disabled.wrecksPerRuinMapMin = disabled.wrecksPerRuinMapMax = 0;
                        Check(RM_WreckedMachinesPlacement.PlacementList(single, true, true, disabled)
                                .SequenceEqual(new[] { new KeyValuePair<string, string>(RM_WreckedMachinesPlacement.ComponentRow, "ruin") }),
                            "zero wreck counts and chance must leave only the component in the placement list");
                        disabled.componentChancePerRuinMap = 0;
                        Check(RM_WreckedMachinesPlacement.PlacementList(single, true, true, disabled).Count == 0,
                            "zero component chance must also remove the component from the placement list");
                    }
                    var table = Table(r);
                    var rules = Rules(r);
                    var norm = RM_WreckedMachinesPlacement.Normalize(rules);
                    Check(norm.wrecksPerRuinMapMin >= 0 && norm.wrecksPerRuinMapMin <= norm.wrecksPerRuinMapMax
                          && norm.wrecksPerRuinMapMax <= RM_WreckedMachinesPlacement.WrecksPerRuinMapCap, $"rules not normalized: {norm.wrecksPerRuinMapMin}..{norm.wrecksPerRuinMapMax}");
                    Check(norm.componentChancePerRuinMap >= 0 && norm.componentChancePerRuinMap <= 1 && norm.ordinaryMapChance >= 0 && norm.ordinaryMapChance <= 1,
                          "a chance left 0..1");
                    var eligible = new HashSet<string>(table.Where(x => x.on && x.weight > 0).Select(x => x.line));
                    for (int i = 0; i < 20; i++)
                    {
                        WreckedFuzz.Steps++;
                        bool inRuins = r.Next(4) != 0, onOrdinary = r.Next(4) != 0;
                        int rooms = r.Next(0, 13);
                        var plan = RM_WreckedMachinesPlacement.PlanFor(rooms, inRuins, onOrdinary, table, rules, r.NextDouble);
                        Check(plan.ruinWrecks != null, "plan has no ruin list");
                        foreach (string w in plan.ruinWrecks.Concat(plan.ordinaryWreck == null ? new string[0] : new[] { plan.ordinaryWreck }))
                            Check(eligible.Contains(w), $"placed {w}, which is off or weighs nothing");
                        if (table.Any(x => !x.on || x.weight <= 0)) OffSkipped++;
                        Check(plan.components >= 0 && plan.components <= 1, $"{plan.components} components on one map");
                        if (rooms > 0)
                        {
                            RuinPlans++;
                            Check(plan.ordinaryWreck == null, "a map with ruin rooms got the ordinary wreck");
                            Check(plan.ruinWrecks.Count <= rooms && plan.ruinWrecks.Count <= norm.wrecksPerRuinMapMax,
                                  $"{plan.ruinWrecks.Count} wrecks for {rooms} rooms (top {norm.wrecksPerRuinMapMax})");
                            if (!inRuins) Check(plan.ruinWrecks.Count == 0 && plan.components == 0, "ruin placement off, still placed in ruins");
                            if (inRuins && eligible.Count > 0)
                                Check(plan.ruinWrecks.Count >= Math.Min(rooms, norm.wrecksPerRuinMapMin), $"{plan.ruinWrecks.Count} wrecks, under the rules' least {norm.wrecksPerRuinMapMin}");
                            if (eligible.Count == 0) Check(plan.ruinWrecks.Count == 0 && plan.components == 0, "no line can be placed, still a wreck or a component");
                            if (norm.componentChancePerRuinMap >= 1 && inRuins && eligible.Count > 0) Check(plan.components == 1, "component chance 1 gave none");
                            if (norm.componentChancePerRuinMap <= 0) Check(plan.components == 0, "component chance 0 gave one");
                            Components += plan.components;
                        }
                        else
                        {
                            Check(plan.ruinWrecks.Count == 0 && plan.components == 0, "a map with no ruin room got ruin wrecks or a component");
                            if (!onOrdinary) Check(plan.ordinaryWreck == null, "ordinary placement off, still a wreck");
                            if (norm.ordinaryMapChance <= 0) Check(plan.ordinaryWreck == null, "ordinary chance 0 gave a wreck");
                            if (norm.ordinaryMapChance >= 1 && onOrdinary && eligible.Count > 0) Check(plan.ordinaryWreck != null, "ordinary chance 1 gave none");
                            if (plan.ordinaryWreck != null) OrdinaryWrecks++;
                        }
                        // the proof's placement list is the plan's reach, read from the switches now
                        var list = RM_WreckedMachinesPlacement.PlacementList(table, inRuins, onOrdinary, rules);
                        var ruinRows = new HashSet<string>(list.Where(x => x.Value == "ruin").Select(x => x.Key));
                        var ordRows = new HashSet<string>(list.Where(x => x.Value == "ordinary").Select(x => x.Key));
                        var wantRuin = inRuins && norm.wrecksPerRuinMapMax > 0 ? new HashSet<string>(eligible) : new HashSet<string>();
                        if (inRuins && eligible.Count > 0 && norm.componentChancePerRuinMap > 0) wantRuin.Add(RM_WreckedMachinesPlacement.ComponentRow);
                        Check(ruinRows.SetEquals(wantRuin), $"placement list ruin rows [{string.Join(",", ruinRows)}], want [{string.Join(",", wantRuin)}]");
                        Check(ordRows.SetEquals(onOrdinary && norm.ordinaryMapChance > 0 ? eligible : new HashSet<string>()), $"placement list ordinary rows [{string.Join(",", ordRows)}]");
                    }
                    // the picks follow the weights: two eligible lines, weights a and b, the share of the first near a/(a+b)
                    if (c % 50 == 0)
                    {
                        WeightChecks++;
                        float a = 0.2f + (float)r.NextDouble() * 4, b = 0.2f + (float)r.NextDouble() * 4;
                        var two = new List<RM_WreckedMachinesPlacement.Candidate>
                        {
                            new RM_WreckedMachinesPlacement.Candidate { line = "a", on = true, weight = a },
                            new RM_WreckedMachinesPlacement.Candidate { line = "off", on = false, weight = 9f },
                            new RM_WreckedMachinesPlacement.Candidate { line = "b", on = true, weight = b },
                        };
                        int na = 0, n = 4000;
                        for (int k = 0; k < n; k++) if (two[RM_WreckedMachinesPlacement.Pick(two, r.NextDouble())].line == "a") na++;
                        double share = na / (double)n, want = a / (a + b);
                        // 4000 draws: the standard error is at most 0.0079; 0.05 is over six of them
                        Check(Math.Abs(share - want) < 0.05, $"weights {a:0.00}/{b:0.00}: share {share:0.000}, want {want:0.000}");
                    }
                }
                catch (Exception e) { fails.Add($"found seed {seed}: {e.Message}"); }
            }
            return fails;
        }

        public static List<string> Handout(int cases, int seed0)
        {
            var fails = new List<string>();
            for (int c = 0; c < cases; c++)
            {
                int seed = seed0 + c; var r = new Random(seed); WreckedFuzz.Cases++;
                try
                {
                    WreckedFuzz.Steps++;
                    bool component = r.Next(5) == 0, ofLine = r.Next(4) != 0, on = r.Next(2) == 0;
                    int level = r.Next(-1, 4);
                    bool got = RM_WreckedMachinesPlacement.StripsHandout(component, ofLine, level, on);
                    bool want = component || (ofLine && (level == RM_WreckedMachinesKernel.Kludged || level == RM_WreckedMachinesKernel.Refurbished
                                                         || (level == RM_WreckedMachinesKernel.Original && on)));
                    Check(got == want, $"StripsHandout(component {component}, of a line {ofLine}, level {level}, on {on}) = {got}, spec {want}");
                }
                catch (Exception e) { fails.Add($"handout seed {seed}: {e.Message}"); }
            }
            return fails;
        }
    }
}
