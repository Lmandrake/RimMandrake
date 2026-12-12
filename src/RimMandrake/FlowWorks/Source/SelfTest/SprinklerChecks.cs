// SPRINKLER_HEADS_BUILD_PUMP_REQUIRED (design/RimMandrake/sprinklers_design_2026-10-16.md §6 step 1, OQ-S1..S7 ruled 2026-10-16).
// Offline halves: the production kernel (Sprinklers/RM_SprinklerKernel.cs, compiled in) and the shipped XML (head def, styles,
// spray droplet flecks, the VFE FindMod patch) plus the call sites that carry the rulings. Each case has a can-fail.
// NOT proven here (live, owed; FlowWorks.md walk rows): a head on a pump net drawing cells x 0.5 L per hour, drying when
// starved, clogging on tar, the liquid key of a slime, No pressure without a pump, the VFE boost skipped in our biomes.
using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Xml.Linq;
using RimMandrake.FlowWorks.Sprinklers;

namespace RimMandrake.FlowWorks.SelfTest
{
    internal static class SprinklerChecks
    {
        private static void Assert(bool ok, string msg)
        {
            if (!ok) throw new Exception(msg);
        }

        private static string ModRoot => Path.GetDirectoryName(Path.GetDirectoryName(ContainerMatFixture.Root()));
        private static string Src(string rel) => File.ReadAllText(Path.Combine(ModRoot, "Source", rel));

        private const int UPL = 10;   // RM_Volume.UnitsPerLitre (decilitres)

        public static void Run(Action<string, Action> Case)
        {
            Case("Sprinkler_ruled_cost", () =>
            {
                Assert(RM_SprinklerKernel.UnitsFor(29, 0.5f, UPL) == 145, "OQ-S1: 29 cells x 0.5 L = 14.5 L = 145 units");
                Assert(RM_SprinklerKernel.UnitsFor(1, 0.05f, UPL) == 1, "rounds up, never free");
                Assert(RM_SprinklerKernel.UnitsFor(0, 0.5f, UPL) == 0 && RM_SprinklerKernel.UnitsFor(29, 0f, UPL) == 0, "nothing costs nothing");
                Assert(Math.Abs(RM_SprinklerKernel.UnitsFor(29, 0.5f, UPL) * 24 / 10f - 348f) < 0.01f, "~350 L a day for a native head");
                Assert(RM_SprinklerKernel.UnitsFor(29, 0.5f, UPL) != 290, "can-fail: not a litre per cell");
            });
            Case("Sprinkler_pulse_all_or_nothing", () =>
            {
                Assert(RM_SprinklerKernel.Decide(true, true, true, true, false, 29, 145, 145) == RM_SprinklerState.Spraying, "exactly enough sprays");
                Assert(RM_SprinklerKernel.Decide(true, true, true, true, false, 29, 145, 144) == RM_SprinklerState.Dry, "one unit short is Dry, not a part spray");
                Assert(RM_SprinklerKernel.Decide(true, true, true, false, false, 29, 145, 0) == RM_SprinklerState.NoLiquid, "empty net");
            });
            Case("Sprinkler_needs_a_pump", () =>
            {
                Assert(RM_SprinklerKernel.Decide(true, true, false, true, false, 29, 145, 99999) == RM_SprinklerState.NoPressure, "OQ-S2: no pump, no spray however full");
                Assert(RM_SprinklerKernel.Decide(true, true, true, true, false, 29, 145, 99999) == RM_SprinklerState.Spraying, "can-fail: a pump flips it");
                Assert(RM_SprinklerKernel.Decide(false, true, true, true, false, 29, 145, 99999) == RM_SprinklerState.Disabled, "setting off");
                Assert(RM_SprinklerKernel.Decide(true, false, true, true, false, 29, 145, 99999) == RM_SprinklerState.SwitchedOff, "flick off");
            });
            Case("Sprinkler_thick_liquid_clogs", () =>
            {
                Assert(RM_SprinklerKernel.Decide(true, true, true, true, true, 29, 145, 99999) == RM_SprinklerState.Clogged, "tar clogs");
                Assert(RM_SprinklerKernel.Sprays(false) && !RM_SprinklerKernel.Sprays(true), "thin sprays, thick not");
            });
            Case("Sprinkler_expiry_one_pulse_plus_grace", () =>
            {
                int until = RM_SprinklerKernel.WetUntil(1000);
                Assert(until == 1000 + 2500 + 250, "wet until next pulse + grace");
                Assert(RM_SprinklerKernel.IsWet(until, 1000 + 2749) && !RM_SprinklerKernel.IsWet(until, 1000 + 2750), "dry within 2,750 ticks");
            });
            Case("Sprinkler_spend_dries_until_next_pulse", () =>
            {
                var g = new RM_SprinkledGrid(10);
                g.Wet(3, "RM_Fluid_Water", RM_SprinklerKernel.WetUntil(0), 7);
                Assert(g.WetBy(3, 100) == "RM_Fluid_Water", "wet with its liquid key");
                Assert(g.Spend(3, 100) && g.WetBy(3, 101) == null, "EC3: spent is dry");
                Assert(!g.Spend(3, 102), "can-fail: a dry cell spends nothing");
                g.Wet(3, "RM_Fluid_Water", RM_SprinklerKernel.WetUntil(2500), 7);
                Assert(g.WetBy(3, 2600) != null, "the next paid pulse re-wets it");
                Assert(!g.WetByOther(3, 7, 2600) && g.WetByOther(3, 8, 2600), "owner tracked per head");
            });
            Case("Sprinkler_liquid_key_per_cell", () =>
            {
                var g = new RM_SprinkledGrid(4);
                g.Wet(0, "RM_Fluid_Water", 100, 1);
                g.Wet(1, "RM_Fluid_GreenSlime", 100, 2);
                Assert(g.WetBy(0, 0) == "RM_Fluid_Water" && g.WetBy(1, 0) == "RM_Fluid_GreenSlime", "each cell keeps its liquid");
                Assert(g.LiveCells(0) == 2 && g.LiveCells(100) == 0, "live count and expiry");
            });
            Case("Sprinkler_picks_most_held_liquid", () =>
            {
                var held = new[] { KV("B", 50), KV("A", 30), KV("A", 30) };
                Assert(RM_SprinklerKernel.PickLiquid(held) == "A", "sums across tanks");
                Assert(RM_SprinklerKernel.PickLiquid(new[] { KV("B", 10), KV("A", 10) }) == "A", "ties by name");
                Assert(RM_SprinklerKernel.PickLiquid(new KeyValuePair<string, int>[0]) == null, "nothing held");
            });
            Case("Sprinkler_sealed_cells_never_charged", () =>
            {
                var cells = new List<RM_ValveCell>
                {
                    new RM_ValveCell(0, 0f, false, false, false, false, false),
                    new RM_ValveCell(1, 1f, true, true, false, true, false),
                    new RM_ValveCell(2, 1f, true, false, false, true, false),
                };
                List<int> n = RM_SprinklerKernel.NativeCharge(cells);
                Assert(n.SequenceEqual(new[] { 0, 2 }), "native: every cell but the sealed one (dark and bare cells too)");
                List<int> v = RM_SprinklerKernel.Valve(cells, 0.5f, UPL, -1, 0, 0, out _);
                Assert(v.SequenceEqual(new[] { 2 }), "valve: only the lit, unsealed plant");
            });
            Case("Sprinkler_valve_budget_and_reserve", () =>
            {
                var cells = new List<RM_ValveCell>();
                for (int i = 0; i < 10; i++) cells.Add(new RM_ValveCell(i, 10 - i, true, false, i == 9, true, i == 8));
                List<int> all = RM_SprinklerKernel.Valve(cells, 0.5f, UPL, -1, 0, 0, out bool t0);
                Assert(all.Count == 8 && !t0, "skips already-wet and exempt cells");
                List<int> b = RM_SprinklerKernel.Valve(cells, 0.5f, UPL, 15, 0, 0, out bool t1);
                Assert(b.Count == 3 && t1 && b[0] == 7, "15 units pays 3 cells, nearest first (got " + string.Join(",", b) + ")");
                List<int> r = RM_SprinklerKernel.Valve(cells, 0.5f, UPL, -1, 1020, 1000, out bool t2);
                Assert(r.Count == 4 && t2, "reserve floor: 20 units above the floor pays 4 cells");
                Assert(RM_SprinklerKernel.Valve(cells, 0.5f, UPL, 0, 0, 0, out _).Count == 0, "budget spent: nothing");
                Assert(RM_SprinklerKernel.BudgetLeft(0, 50, UPL) == -1 && RM_SprinklerKernel.BudgetLeft(10, 50, UPL) == 50, "budget arithmetic");
                Assert(RM_SprinklerKernel.Saved(10, 4, 0.5f, UPL) == 30, "saved litres");
            });
            Case("Sprinkler_max_cells_exact_fit", () =>
            {
                Assert(RM_SprinklerKernel.MaxCellsFor(7, 0.1f, UPL) == 7, "7 units pays exactly 7 cells at 0.1 L (got " + RM_SprinklerKernel.MaxCellsFor(7, 0.1f, UPL) + ")");
                for (int step = 2; step <= 100; step++)
                {
                    float l = step * 0.05f;   // the slider: 0.1 .. 5 L, step 0.05
                    for (int units = 0; units <= 400; units++)
                    {
                        int n = RM_SprinklerKernel.MaxCellsFor(units, l, UPL);
                        Assert(n >= 0 && RM_SprinklerKernel.UnitsFor(n, l, UPL) <= units && RM_SprinklerKernel.UnitsFor(n + 1, l, UPL) > units,
                            "MaxCellsFor(" + units + ", " + l + ") = " + n + " is not the largest payable count");
                    }
                }
            });
            Case("Sprinkler_conserves_litres", () =>
            {
                string s = Src("Sprinklers/RM_Sprinkle.cs");
                Assert(s.Contains("RM_LiquidTransfer.Move(r.need, source, sink, out RM_MoveOutcome _) == r.need)"), "the draw is one conserving Move, all-or-nothing");
                Assert(s.Contains("RM_LiquidNet.DrawPlan(head, liquid, r.need)"), "drawn by the net's draw plan");
                Assert(s.Contains("p.Working"), "OQ-S2: a WORKING pump");
                Assert(Src("Machinery/RM_LiquidNet.cs").Contains("GetComp<Sprinklers.CompRM_SprinklerBase>()"), "a head is a machine on the net");
            });
            Case("Sprinkler_walls_and_effects_wired", () =>
            {
                string s = Src("Sprinklers/RM_Sprinkle.cs");
                Assert(s.Contains("GenSight.LineOfSight(o, c, map, true)"), "OQ-S7: line of sight from the head");
                Assert(s.Contains("damageOnContact") && s.Contains("liquid.hot") && s.Contains("liquid.flammable") && s.Contains("RM_LiquidSpill.Spill"), "OQ-S5 effects");
            });
            Case("Sprinkler_shipped_defs", () =>
            {
                XDocument d = XDocument.Load(Path.Combine(ModRoot, "Defs", "Sprinklers", "RM_Sprinklers.xml"));
                XElement head = d.Descendants("ThingDef").FirstOrDefault(e => (string)e.Element("defName") == "RM_SprinklerHead");
                Assert(head != null, "RM_SprinklerHead ships");
                Assert(head.Descendants("li").Any(l => l.Value == "RimMandrake.FlowWorks.Sprinklers.PlaceWorker_RM_OnPipe"), "on-pipe placeworker");
                Assert(!head.Descendants("li").Any(l => ((string)l.Attribute("Class") ?? "").Contains("CompProperties_Power")), "OQ-S2: no electrical power");
                Assert((string)head.Element("costList")?.Element("Steel") == "5", "5 steel");
                foreach (string look in new[] { "Scrapper", "Industrial", "Modern", "Futuristic" })
                {
                    XElement st = d.Descendants("ThingStyleDef").FirstOrDefault(e => (string)e.Element("defName") == "RM_SprinklerHead_" + look);
                    Assert(st != null, "style " + look);
                    string tex = (string)st.Element("graphicData")?.Element("texPath");
                    Assert(tex == "RimMandrake/FlowWorks/Sprinkler/" + look + "/RM_SprinklerHead", "art path for " + look + ": " + tex);
                }
                Assert(!d.Descendants("ThingDef").Any(e => (string)e.Element("defName") == "RM_Mote_SprinklerSpray"), "the burst-ring spray mote is gone");
            });
            Case("Sprinkler_vfe_patch_findmod", () =>
            {
                XDocument p = XDocument.Load(Path.Combine(ModRoot, "Patches", "Compat", "RM_VFEFarming_Sprinkler.xml"));
                XElement op = p.Root.Element("Operation");
                Assert((string)op.Attribute("Class") == "PatchOperationFindMod", "FindMod, never a top-level MayRequire");
                Assert(op.Element("mods").Elements("li").Any(l => l.Value == "Vanilla Furniture Expanded - Farming"), "the VFE mod name");
                Assert(op.ToString().Contains("VFE_Sprinkler") && op.ToString().Contains("CompProperties_RM_SmartSprinkler"), "adds our comp to VFE_Sprinkler");
                string c = Src("Sprinklers/CompRM_SmartSprinkler.cs");
                Assert(c.Contains("\"VFEF.VFEF_SprinklersManager\"") && c.Contains("\"BoostPlantAt\", new[] { typeof(IntVec3) }"), "OQ-S3: prefix target by name");
                Assert(c.Contains("WaterRuleApplies(__instance?.map)") && c.Contains("return true;"), "0.2.0 conversion: gated by water rule, not biome");
                Assert(!c.Contains("InOurBiomes") && !c.Contains("BiomeInScope"), "can-fail: no biome check in VFE sprinkler adapter");
                Assert(!c.Contains("using VFEF"), "can-fail: no compile reference to VFEF");
            });

            Case("Sprinkler_review_fixes_B1_P1_in_source", () =>
            {
                string m = Src("Sprinklers/RM_MapComponent_Sprinklers.cs");
                Assert(m.Contains("Scribe.mode == LoadSaveMode.LoadingVars && cells != null"), "B1: the wet grid is rebuilt in LoadingVars, where the lists are filled");
                Assert(!m.Contains("LoadSaveMode.PostLoadInit"), "can-fail: PostLoadInit sees fresh null locals, so the rebuild never ran");
                Assert(m.Contains("cachedMap") && m.Contains("cachedComp.map == map"), "P1: Of() keeps a one-slot map-component cache");
            });

            // SPRINKLER_HEAD_FIX_FLOATS_OFF_CURVE: the head sits on the pipe's drawn centreline (pixels: Tools/selftest_pipe_seat.py)
            Case("Sprinkler_seat_on_the_drawn_bend", () =>
            {
                string[] looks = { "Scrapper", "Industrial", "Modern", "Futuristic" };
                foreach (string look in looks)
                {
                    Assert(RM_PipeSeatMath.ElbowArc(look, out float k, out float r), "arc known for " + look);
                    for (int mask = 0; mask < 16; mask++)
                    {
                        RM_PipeSeatMath.Seat(mask, look, out float x, out float z);
                        if (RM_PipeSeatMath.IsElbow(mask))
                        {
                            float sx = (mask & 2) != 0 ? 1f : -1f, sz = (mask & 1) != 0 ? 1f : -1f;
                            double toCorner = Math.Sqrt((k * sx - x) * (k * sx - x) + (k * sz - z) * (k * sz - z));
                            Assert(Math.Abs(toCorner - r) < 1e-4, look + " mask " + mask + ": seat on the elbow arc");
                            Assert(Math.Abs(x * sz - z * sx) < 1e-6 && x * sx > 0.1f, look + " mask " + mask + ": seat on the diagonal, toward the bend");
                        }
                        else if (mask != 0)
                        {
                            Assert(x == 0f && z == 0f, look + " mask " + mask + ": a straight, tee, cross or end sits at the centre");
                        }
                    }
                }
                RM_PipeSeatMath.Seat(0, "Scrapper", out float lx, out float lz);
                // the flange's pixel offset is measured on the atlas by Tools/selftest_pipe_seat.py (v2 atlas 4 px SE, v3 centred)
                float stub = RM_PipeSeatMath.LoneStubScrapperPx / RM_PipeSeatMath.ShownCellPx;
                Assert(Math.Abs(lx - stub) < 1e-6 && Math.Abs(lz + stub) < 1e-6, "Scrapper lone flange: LoneStubScrapperPx east and south");
                RM_PipeSeatMath.Seat(3, "Scrapper", out float sx3, out _);
                RM_PipeSeatMath.Seat(3, "Modern", out float mx3, out _);
                Assert(Math.Abs(sx3 * Math.Sqrt(2) - 0.2071) < 1e-3 && Math.Abs(mx3 * Math.Sqrt(2) - 0.2071) < 1e-3, "measured diagonal seats (every look on the shown-cell arc since PIPE_ATLAS_REBUILD_OTHER_LOOKS_KINK)");
                RM_PipeSeatMath.Seat(3, "Rusty", out float ux, out float uz);
                Assert(ux == 0f && uz == 0f && !RM_PipeSeatMath.ElbowArc(null, out _, out _), "can-fail: an unknown look is never guessed");
                Assert(RM_PipeSeatMath.IsElbow(3) && RM_PipeSeatMath.IsElbow(12) && !RM_PipeSeatMath.IsElbow(5) && !RM_PipeSeatMath.IsElbow(7), "elbow masks");

                XDocument st = XDocument.Load(Path.Combine(ModRoot, "Defs", "Machinery", "RM_UniversalPipeStyles.xml"));
                var tex = st.Descendants("texPath").Select(e => e.Value).Where(v => v.Contains("UniversalPipe_Atlas")).ToList();
                Assert(tex.Count == 4 && tex.Select(RM_PipeSeatMath.LookOfTexPath).OrderBy(v => v).SequenceEqual(looks.OrderBy(v => v)), "each pipe style atlas names its look");
                Assert(RM_PipeSeatMath.LookOfTexPath("RimMandrake/FlowWorks/Sprinkler/Scrapper/RM_SprinklerHead") == null, "can-fail: a non-pipe path names no look");
            });
            Case("Sprinkler_seat_wired_to_head_and_faucet", () =>
            {
                XDocument d = XDocument.Load(Path.Combine(ModRoot, "Defs", "Sprinklers", "RM_Sprinklers.xml"));
                XElement head = d.Descendants("ThingDef").First(e => (string)e.Element("defName") == "RM_SprinklerHead");
                Assert((string)head.Element("thingClass") == "RimMandrake.FlowWorks.Sprinklers.Building_RM_SprinklerHead", "the head prints through the seat");
                string b = Src("Sprinklers/Building_RM_SprinklerHead.cs");
                Assert(b.Contains("gl.ShouldLinkWith(c, pipe)") && b.Contains("GenAdj.CardinalDirections[i]"), "the mask is the one the pipe is drawn with");
                Assert(b.Contains("comp.DontDrawParent()") && b.Contains("comp.PostPrintOnto(layer)") && b.Contains("ShadowGraphic"), "the rest of ThingWithComps.Print is kept");
                Assert(Src("Thirst/Building_RM_PipeFaucet.cs").Contains("override void Print(SectionLayer layer) => Sprinklers.RM_PipeSeat.Print(layer, this)"), "the faucet sits on the bend too");
            });

            // SPRINKLER_SPRAY_REDRAW_REAL_THROW: the droplets land exactly on the watered cells (Sprinklers/RM_SprayPlan.cs)
            Case("Sprinkler_spray_lands_on_the_watered_cells", () =>
            {
                var rng = new Random(20261023);
                var sets = new List<KeyValuePair<string, List<int[]>>>();
                foreach (float r in new[] { 1.9f, 2.9f, 3.9f }) sets.Add(new KeyValuePair<string, List<int[]>>("disc " + r, Disc(r, c => true)));
                sets.Add(new KeyValuePair<string, List<int[]>>("wall east", Disc(2.9f, c => c[0] < 2)));
                sets.Add(new KeyValuePair<string, List<int[]>>("random", Disc(3.9f, c => rng.NextDouble() < 0.6)));
                sets.Add(new KeyValuePair<string, List<int[]>>("far lone", new List<int[]> { new[] { 40, 0 }, new[] { 0, 0 } }));
                foreach (var set in sets)
                {
                    List<int[]> cells = set.Value;
                    List<RM_SprayDrop>[] plan = RM_SprayPlan.Plan(cells.Select(c => c[0]).ToList(), cells.Select(c => c[1]).ToList());
                    Assert(plan.Length == RM_SprayPlan.Steps && plan.All(st => st != null), set.Key + ": a list per step");
                    var landed = new HashSet<int>();
                    foreach (List<RM_SprayDrop> step in plan)
                    {
                        foreach (RM_SprayDrop dr in step)
                        {
                            int[] c = cells[dr.cell];
                            landed.Add(dr.cell);
                            float lim = 0.5f - RM_SprayPlan.CellMargin + 1e-4f;
                            Assert(Math.Abs(dr.landX - c[0]) <= lim && Math.Abs(dr.landZ - c[1]) <= lim, set.Key + ": lands inside its cell, off its edges");
                            int cx = (int)Math.Round(dr.landX), cz = (int)Math.Round(dr.landZ);
                            Assert(cx == c[0] && cz == c[1], set.Key + ": the landing point's cell is the watered cell");
                            Assert(dr.band == RM_SprayPlan.BandOf((float)Math.Sqrt(dr.landX * dr.landX + dr.landZ * dr.landZ)), set.Key + ": band by distance");
                        }
                    }
                    Assert(landed.Count == cells.Count, set.Key + ": every watered cell gets droplets (" + landed.Count + " of " + cells.Count + ")");
                }
                // can-fail: a cell outside the set is never a landing; a ray never runs backwards through a cell
                List<int[]> half = Disc(2.9f, c => c[0] < 2);
                List<RM_SprayDrop>[] hp = RM_SprayPlan.Plan(half.Select(c => c[0]).ToList(), half.Select(c => c[1]).ToList());
                Assert(!hp.SelectMany(st => st).Any(dr => Math.Round(dr.landX) >= 2), "can-fail: nothing lands behind the wall");
                Assert(!RM_SprayPlan.RayThroughCell(1, 0, -2, 0, out _, out _) && RM_SprayPlan.RayThroughCell(1, 0, 2, 0, out double t0, out double t1) && Math.Abs(t0 - 1.5) < 1e-9 && Math.Abs(t1 - 2.5) < 1e-9, "ray slab arithmetic");
                Assert(RM_SprayPlan.Plan(new List<int>(), new List<int>()).All(st => st.Count == 0), "no cells, no droplets");
                Assert(RM_SprayPlan.StepAt(8, 0) == 2 && RM_SprayPlan.StepAt(9, 0) == -1 && RM_SprayPlan.StepAt(RM_SprayPlan.RevolutionTicks, 0) == 0, "rotor clock");
            });
            Case("Sprinkler_spray_flight_matches_its_fleck", () =>
            {
                XDocument d = XDocument.Load(Path.Combine(ModRoot, "Defs", "Sprinklers", "RM_Sprinklers.xml"));
                for (int b = 0; b < RM_SprayPlan.BandTicks.Length; b++)
                {
                    int ticks = RM_SprayPlan.BandTicks[b];
                    XElement f = d.Descendants("FleckDef").FirstOrDefault(e => (string)e.Element("defName") == RM_SprayPlan.BandDefName(b));
                    Assert(f != null && (string)f.Attribute("ParentName") == "FleckBase_RandomGraphic_Thrown", "band " + b + " fleck ships, thrown");
                    Assert(Math.Abs(float.Parse((string)f.Element("archDuration")) - ticks / 60f) < 1e-3f, "band " + b + ": arc time = flight time");
                    Assert(Math.Abs(float.Parse((string)f.Element("archHeight")) - RM_SprayPlan.BandArch[b]) < 1e-4f, "band " + b + ": arch height");
                    Assert(f.Descendants("texPath").Select(e => e.Value).SequenceEqual(new[] { "A", "B", "C", "D" }.Select(x => "Things/Mote/DustVeryFine" + x)), "band " + b + ": vanilla droplet art");
                    float fin = float.Parse((string)f.Element("fadeInTime")), fout = float.Parse((string)f.Element("fadeOutTime"));
                    float life = fin + RM_SprayPlan.SolidSeconds(ticks, fin, fout) + fout;
                    // vanilla FleckStatic.TimeInterval: EndOfLife (age >= life) is checked BEFORE it ages and moves a tick
                    int moves = 0;
                    for (float age = 0f; age < life; age += 1f / 60f) moves++;
                    Assert(moves == ticks, "band " + b + ": the droplet moves exactly its flight ticks (" + moves + " of " + ticks + ")");
                    float sx = 0.1f, sz = 0.3f, lx = -2.35f, lz = 1.6f;
                    RM_SprayPlan.Velocity(sx, sz, lx, lz, ticks, out float vx, out float vz);
                    Assert(Math.Abs(sx + vx * ticks / 60f - lx) < 1e-4f && Math.Abs(sz + vz * ticks / 60f - lz) < 1e-4f, "band " + b + ": nozzle + v * flight = landing");
                    int over = 0;
                    for (float age = 0f; age < life + 2f / 60f; age += 1f / 60f) over++;
                    Assert(over != ticks, "can-fail: two ticks more life overshoots the landing");
                }
                Assert(Src("Sprinklers/RM_Sprinkle.cs").IndexOf("ThrowSpray", StringComparison.Ordinal) < 0
                    && Src("Sprinklers/CompRM_SprinklerHead.cs").IndexOf("ThrowSpray", StringComparison.Ordinal) < 0, "the burst-ring throw is gone");
                string fx = Src("Sprinklers/RM_SprinklerSprayFx.cs");
                Assert(fx.Contains("RM_SprinklerSettings.sprinklerSprayEffects && map == Find.CurrentMap") && fx.Contains("CurrentViewRect")
                    && fx.Contains("MaxFlecksPerTick"), "bounded: setting, shown map, camera view, per-tick cap");
                Assert(fx.Contains("\"GroundWaterSplash\"") && fx.Contains("h.SprayPlan()"), "splashes on vanilla GroundWaterSplash; droplets from the watered-cell plan");
                Assert(Src("Sprinklers/RM_MapComponent_Sprinklers.cs").Contains("RM_SprinklerSprayFx.Tick(map, heads, now)"), "the map's tick drives the spray");
                Assert(Src("Sprinklers/CompRM_SprinklerHead.cs").Contains("sprayCells = r.state == RM_SprinklerState.Spraying ? cells : null"), "the plan is the pulse's own cells");
            });
            // design §6 step 2 + §8.1: the `sprinkler:x,z` probe verb (state, pump, litres last pulse, cells, wetUntil sample)
            Case("Sprinkler_probe_row_reads_the_head", () =>
            {
                var prior = System.Globalization.CultureInfo.CurrentCulture;
                var hostile = (System.Globalization.CultureInfo)System.Globalization.CultureInfo.InvariantCulture.Clone();
                hostile.NumberFormat.NumberDecimalSeparator = ",";   // hostile decimal comma without a host locale dependency
                hostile.NumberFormat.NegativeSign = "\u2212";   // a non-ASCII minus (GPT review 1): the -1 sentinels must stay "-1"
                System.Globalization.CultureInfo.CurrentCulture = hostile;
                string json;
                RM_SprinklerProbeRow row;
                try
                {
                    row = new RM_SprinklerProbeRow
                    {
                        cmd = "sprinkler:5,7", id = 42, def = "RM_SprinklerHead", x = 5, z = 7, now = 1000, state = "NoPressure",
                        status = "No \"pressure\"\n\\ tab\t\u0001", featureEnabled = true, switchOn = true, pumpOnNet = false, radius = 2.9f,
                        liquid = null, lastUnits = 145, lastCells = 29, sprayCells = 20, wetOwnCells = 3, nextPulseTick = -1,
                    };
                    for (int i = 0; i < 20; i++)
                        row.AddSample(new RM_SprinkledSample { x = i, z = 0, wetUntil = i == 0 ? 1001 : i == 1 ? 1000 : 0, owner = 42, liquid = "RM_Fluid_Water" });
                    json = row.ToJson();
                }
                finally { System.Globalization.CultureInfo.CurrentCulture = prior; }
                System.Text.Json.JsonElement d;
                try { d = System.Text.Json.JsonDocument.Parse(json).RootElement; }
                catch (Exception e) { throw new Exception("probe row is not valid JSON: " + e.Message + " :: " + json); }
                Assert(d.GetProperty("success").GetBoolean() && d.GetProperty("state").GetString() == "NoPressure", "state as its enum name");
                Assert(d.GetProperty("status").GetString() == row.status, "hostile status text round-trips");
                Assert(d.GetProperty("pumpOnNet").ValueKind == System.Text.Json.JsonValueKind.False, "pump read carried");
                Assert(d.GetProperty("liquid").ValueKind == System.Text.Json.JsonValueKind.Null, "no liquid is JSON null");
                Assert(d.GetProperty("lastLitres").GetDouble() == 14.5 && d.GetProperty("lastUnits").GetInt32() == 145, "145 dL reads 14.5 L");
                Assert(d.GetProperty("radius").GetDouble() == 2.9, "invariant decimal point under a decimal-comma culture");
                var s = d.GetProperty("sample");
                Assert(s.GetArrayLength() == RM_SprinklerProbeRow.MaxSample && RM_SprinklerProbeRow.MaxSample == 8, "sample capped at 8 of 20");
                Assert(s[0].GetProperty("wet").GetBoolean() && !s[1].GetProperty("wet").GetBoolean(), "wet = now < wetUntil (expiry tick itself is dry)");
                Assert(s[0].GetProperty("wetUntil").GetInt32() == 1001 && s[0].GetProperty("liquid").GetString() == "RM_Fluid_Water", "sample carries tick and key");
                Assert(d.GetProperty("nextPulseTick").GetInt32() == -1, "negative ints in ASCII under a culture with a non-ASCII minus");
                Assert(d.GetProperty("sprayCells").GetInt32() == 20 && d.GetProperty("wetOwnCells").GetInt32() == 3, "counts are not the capped sample");
                string probe = Src("Hose/HoseNetProbe.cs");
                Assert(probe.Contains("case \"sprinkler\":") && probe.Contains("SprinklerRow(map, h, cmd).ToJson()"), "verb wired on the hose probe channel");
                int a = probe.IndexOf("RM_SprinklerProbeRow SprinklerRow(", StringComparison.Ordinal);
                int b = a < 0 ? -1 : probe.IndexOf("private static string Fail(", a, StringComparison.Ordinal);
                Assert(a >= 0 && b > a, "SprinklerRow found");
                string body = probe.Substring(a, b - a);
                Assert(!body.Contains("DoPulse") && !body.Contains("CellsForPulse") && !body.Contains("SprayPlan("), "the probe is read only: it never pulses or recomputes cells");
                Assert(body.Contains("RM_Sprinkle.HasPressure(p)") && body.Contains("mc.Sample(c)"), "pump and grid read from the live state");
                Assert(body.Contains("h.lastPaidCells") && !body.Contains("h.sprayCells"),
                    "the sample is the last PAID pulse's cells, never SprayPlan's post-load rebuild (GPT review 1)");
                string comp = Src("Sprinklers/CompRM_SprinklerHead.cs");
                int dp = comp.IndexOf("public RM_Sprinkle.Result DoPulse()", StringComparison.Ordinal);
                string doPulse = dp < 0 ? "" : comp.Substring(dp, comp.IndexOf("return r;", dp, StringComparison.Ordinal) - dp);
                Assert(doPulse.Contains("if (sprayCells != null) lastPaidCells = sprayCells;"),
                    "only a paid pulse replaces it, so a later No pressure / Dry pulse keeps the sample (GPT review 2)");
                Assert(System.Text.RegularExpressions.Regex.Matches(comp, @"lastPaidCells\s*=").Count == 1, "nothing else writes it");
            });
        }

        /// <summary>Offsets (dx, dz) within <paramref name="r"/> of the head, kept by <paramref name="keep"/>.</summary>
        private static List<int[]> Disc(float r, Func<int[], bool> keep)
        {
            var list = new List<int[]>();
            int n = (int)Math.Ceiling(r);
            for (int x = -n; x <= n; x++)
                for (int z = -n; z <= n; z++)
                    if (x * x + z * z <= r * r && keep(new[] { x, z })) list.Add(new[] { x, z });
            return list;
        }

        private static KeyValuePair<string, int> KV(string k, int v) => new KeyValuePair<string, int>(k, v);
    }
}
