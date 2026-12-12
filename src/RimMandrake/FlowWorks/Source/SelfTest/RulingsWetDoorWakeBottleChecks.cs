// Owner rulings #18 and #19 (2026-10-11, cards) and the bottle-loop fix from the code review. Offline checks on the
// production verdicts (RM_PitTrapMath.FlowDoorStandsOn, RM_WakeMath, RM_TankBottleRules, RM_LiquidNetKernel.SettlePlan),
// the shipped XML and the production source (not copies). Each case has a can-fail.
// NOT proven here: placing a door on a wet cell in game, a frame surviving a live flood, a pawn's wake on screen, a
// colonist's job choice. Those are the live checks owed after deploy.
using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Xml.Linq;
using RimMandrake.FlowWorks.Machinery;

namespace RimMandrake.FlowWorks.SelfTest
{
    internal static class RulingsWetDoorWakeBottleChecks
    {
        private static void Assert(bool ok, string msg)
        {
            if (!ok) throw new Exception(msg);
        }

        private static string Src(params string[] rel) => RiverSwitchFlipChecks.Src(Path.Combine(rel));

        private static string Between(string src, string start, string end)
        {
            int a = src.IndexOf(start, StringComparison.Ordinal);
            Assert(a >= 0, "can-fail: '" + start + "' not found");
            int b = src.IndexOf(end, a + start.Length, StringComparison.Ordinal);
            Assert(b >= 0, "can-fail: '" + end + "' not found after '" + start + "'");
            return src.Substring(a, b - a);
        }

        private static readonly RM_TankMode[] Modes = { RM_TankMode.Store, RM_TankMode.Fill, RM_TankMode.Empty, RM_TankMode.Dump };

        public static void Run(Action<string, Action> Case)
        {
            Case("Ruling18_flow_door_stands_on_a_wet_dug_cell_only", () =>
            {
                Assert(RM_PitTrapMath.FlowDoorStandsOn(false, true, 2, true), "a flow door on a dug cell holding liquid stands");
                Assert(RM_PitTrapMath.FlowDoorStandsOn(false, true, 4, true), "also a brim-full superdeep cut");
                Assert(!RM_PitTrapMath.FlowDoorStandsOn(false, true, 0, false), "can-fail: a natural lake (never dug) stays refused");
                Assert(!RM_PitTrapMath.FlowDoorStandsOn(false, true, 0, true), "can-fail: undug cell refused even if fill were reported");
                Assert(!RM_PitTrapMath.FlowDoorStandsOn(false, false, 2, true), "can-fail: any other building keeps vanilla's refusal");
                Assert(RM_PitTrapMath.FlowDoorStandsOn(true, false, 0, false), "vanilla's yes is never turned into a no");
            });

            Case("Ruling18_patch_reads_the_dug_grid_and_the_frame_seals_nothing", () =>
            {
                string doors = Src("Superdeep", "RM_FlowDoors.cs");
                string patch = Between(doors, "[HarmonyPatch(typeof(GenConstruct), nameof(GenConstruct.CanBuildOnTerrain))]", "public static class RM_FlowDoorRules");
                Assert(patch.Contains("if (__result ||"), "early-out on every call vanilla already allows");
                Assert(patch.Contains("IsFlowDoorDef(td) || StandsInWetPit(td)"), "only the flow-door defs, the ladders and the pit ramp are let through (WATERED_PIT_FIX_NO_WAY_IN)");
                Assert(patch.Contains("eng.ExcavatedDepthAt(cell)") && !patch.Contains("eng.DepthAt("),
                    "can-fail: the DUG depth, never DepthAt (which reads a natural lake as superdeep)");
                Assert(patch.Contains("RM_PitTrapMath.FlowDoorStandsOn("), "the selftested verdict decides");
                Assert(patch.Contains("HasTerrainOrder(cell, map, thingToIgnore)") && patch.Contains("entityDefToBuild is TerrainDef"),
                    "vanilla's other refusal (a floor order under the door) is never overridden");
                string through = Between(doors, "public static bool LetsLiquidThrough(", "public static bool CanOpen(");
                Assert(through.Contains("edifice is Frame") && through.Contains("IsFlowDoorDef(frame.def.entityDefToBuild"),
                    "a flow door's frame lets liquid through");
                string seals = Between(doors, "public static bool SealsLiquid(", "public static bool CanOpen(");
                Assert(seals.Contains("as Building_RM_FlowDoor"), "the kernel's seal reads only a finished door (a frame never seals)");
                string flood = Src("Flood_FlowWorks.cs");
                Assert(flood.Contains("!RM_FlowDoorRules.LetsLiquidThrough(edifice)"), "the legacy flood walk uses the same verdict");
                XDocument d = XDocument.Load(Path.Combine(ContainerMatFixture.Root(), "..", "Canals", "ThingDefs", "FlowWorks_Doors.xml"));
                foreach (string dn in new[] { "RM_Sluice", "RM_SecurityGrateDoor" })
                {
                    XElement t = d.Descendants("ThingDef").FirstOrDefault(e => (string)e.Element("defName") == dn);
                    Assert(t != null, dn + " shipped");
                    Assert((string)t.Element("thingClass") == "RimMandrake.FlowWorks.Building_RM_FlowDoor", dn + ": the patch keys on this thingClass");
                    Assert((string)t.Element("terrainAffordanceNeeded") == "Light", dn + ": dry placement unchanged (Light)");
                }
            });

            Case("PitRoute_picks_a_ladder_the_pawn_can_reach_not_just_the_nearest", () =>
            {
                // review 2026-10-11: PitFloorEnterable offered a pit floor via any ladder with lip ground beside it, but PlanRoute took
                // only the NEAREST ladder and gave up when that one had no standable lip. A 1-row pit x 0..9 at z 0; ladders at x 1
                // (nearest; its lip is walled off) and x 8 (open lip). The pawn stands at (1, 3), not beside either ladder.
                var pit = new HashSet<(int, int)>();
                for (int x = 0; x <= 9; x++) pit.Add((x, 0));
                bool IsPit(int x, int z) => pit.Contains((x, z));
                bool Ladder(int x, int z) => z == 0 && (x == 1 || x == 8);
                bool Lip(int x, int z) => !pit.Contains((x, z)) && !(x <= 3 && z >= -1 && z <= 1);
                bool Free(int x, int z) => false;
                Assert(RM_PitTrapMath.PitFloorEnterable(IsPit, Ladder, Lip, 0, 0, 4000), "sanity: the floor is enterable (down the x 8 ladder)");
                var r = RM_PitTrapMath.PlanRoute(IsPit, Free, Ladder, Lip, 1, 3, 0, 0, true, 4000);
                Assert(r.leg == RM_PitTrapMath.PitLeg.WalkToAvoidPits && r.x >= 7, "can-fail: routed to the x 8 ladder's lip, not refused at the walled-off nearest one (" + r.leg + " " + r.x + "," + r.z + ")");
                bool NoLip(int x, int z) => false;
                Assert(RM_PitTrapMath.PlanRoute(IsPit, Free, Ladder, NoLip, 1, 3, 0, 0, true, 4000).leg == RM_PitTrapMath.PitLeg.AvoidPits, "no reachable ladder: refused");
            });

            Case("Ruling19_every_liquid_has_a_wake_water_clear_tar_barely", () =>
            {
                Assert(Math.Abs(RM_WakeMath.Speed(1f) - 0.55f) < 1e-6, "water's V: 0.55 cells/s");
                Assert(RM_WakeMath.Speed(0.1f) < RM_WakeMath.Speed(0.4f) && RM_WakeMath.Speed(0.4f) < RM_WakeMath.Speed(1f), "speed rises with wake");
                Assert(RM_WakeMath.Size(1f, 0.1f) < RM_WakeMath.Size(1f, 1f), "a thick liquid's stir is smaller");
                Assert(RM_WakeMath.Speed(float.NaN) == 0f && RM_WakeMath.Speed(5f) == RM_WakeMath.Speed(1f), "clamped 0..1");
                Assert(Math.Abs(RM_WakeMath.Size(9f, 1f) - 0.7f) < 1e-6, "body size clamped at 2");
                string draw = Src("RM_LiquidSurface.cs");
                Assert(draw.Contains("RM_WakeMath.Size(p.BodySize, look.wake)") && draw.Contains("RM_WakeMath.Speed(look.wake)"), "the draw uses the verdicts");
                var wakes = new Dictionary<string, float>();
                foreach (string f in new[] { Path.Combine(ContainerMatFixture.Root(), "LiquidDefs", "RM_LiquidDefRegistry.xml"),
                                             Path.Combine(ContainerMatFixture.Root(), "..", "..", "Patches", "LiquidTypes", "RM_FluidSurfaceLooks.xml") })
                {
                    XDocument x = XDocument.Load(f);
                    foreach (XElement look in x.Descendants("surfaceLook"))
                    {
                        string owner = (string)look.Parent?.Element("defName") ?? "patch";
                        string w = (string)look.Element("wake");
                        Assert(w != null, "can-fail: a surfaceLook with no wake: " + owner);
                        wakes[owner + "#" + wakes.Count] = float.Parse(w, System.Globalization.CultureInfo.InvariantCulture);
                    }
                }
                Assert(wakes.Count >= 20, "sanity: found the shipped looks (" + wakes.Count + ")");
                Assert(wakes.Values.All(v => v > 0f && v <= 1f), "can-fail: every shipped wake in (0, 1]: " + string.Join(",", wakes.Where(kv => !(kv.Value > 0f && kv.Value <= 1f)).Select(kv => kv.Key)));
                Func<string, float> Row = dn => wakes.First(kv => kv.Key.StartsWith(dn + "#", StringComparison.Ordinal)).Value;
                Assert(Row("RM_Liquid_FreshWater") >= 0.9f, "water ripples clearly");
                Assert(Row("RM_Liquid_Tar") <= 0.15f, "tar barely moves");
                Assert(Row("RM_Liquid_Tar") < Row("RM_Liquid_SlimeRed") && Row("RM_Liquid_SlimeRed") < Row("RM_Liquid_FreshWater"), "slime in between");
            });

            // LIQUID_WAKES_FIX_FOOTPRINTS_GONE_QUIET (live 2026-10-29: LookFor(RM_WaterThin) == null, so dug fresh water never woke).
            // Not proven here: a pawn wading the terrain on a live map (row W1_wakes_terrain_walked, northstar/wakes_checks.py).
            Case("Wakes_dug_fresh_water_wears_the_water_look_and_is_counted", () =>
            {
                var R = RM_WaterLadder.Rung.Dry;
                Assert(!RM_WaterLadder.WearsLiquidLook(R) && !RM_WaterLadder.WearsLiquidLook(RM_WaterLadder.Rung.VeryShallow), "dry and the damp film wear no look");
                Assert(RM_WaterLadder.WearsLiquidLook(RM_WaterLadder.Rung.Thin), "can-fail: RM_WaterThin (where a dug strip settles) wears the water look");
                Assert(RM_WaterLadder.WearsLiquidLook(RM_WaterLadder.Rung.ChestDeep) && RM_WaterLadder.WearsLiquidLook(RM_WaterLadder.Rung.Deep), "deeper rungs too (vanilla ones skipped by AddOwned)");
                Assert(RM_WaterLadder.FreshwaterDefName(RM_WaterLadder.Rung.Thin) == "RM_WaterThin", "sanity: the Thin rung is RM_WaterThin");
                string s = Src("RM_LiquidSurface.cs");
                int af = s.IndexOf("private static void AddFluid(", StringComparison.Ordinal);
                int ao = s.IndexOf("private static void AddOwned(", StringComparison.Ordinal);
                Assert(af > 0 && ao > af, "sanity: AddFluid found");
                string body = s.Substring(af, ao - af);
                Assert(body.Contains("if (f.freshwaterLadder)") && body.Contains("RM_WaterLadder.WearsLiquidLook((RM_WaterLadder.Rung)r)")
                       && body.Contains("AddOwned(RM_WaterLadderDefs.Freshwater((RM_WaterLadder.Rung)r), look)"),
                       "can-fail: the look table registers the freshwater ladder's own rungs (AddOwned: never a vanilla lake)");
                int tick = s.IndexOf("public override void MapComponentTick()", StringComparison.Ordinal);
                int gate = s.IndexOf("!RimMandrakeFlowWorksSettings.liquidWakesEnabled", tick, StringComparison.Ordinal);
                int fleck = s.IndexOf("FleckDefOf.WaterRipple", tick, StringComparison.Ordinal);
                int note = s.IndexOf("RM_WakeCount.Note(under.defName)", tick, StringComparison.Ordinal);
                Assert(tick > 0 && gate > tick && fleck > gate && note > fleck, "can-fail: a wake is counted after the setting gate and the fleck, never before");
                Assert(s.IndexOf("RM_WakeCount.Note(", StringComparison.Ordinal) == note && s.LastIndexOf("RM_WakeCount.Note(", StringComparison.Ordinal) == note, "one count site only");
                RM_WakeCount.Reset();
                Assert(RM_WakeCount.Total() == 0 && RM_WakeCount.Render() == "" && RM_WakeCount.On("RM_WaterThin") == 0, "empty after Reset");
                RM_WakeCount.Note("RM_WaterThin"); RM_WakeCount.Note("RM_WaterThin"); RM_WakeCount.Note("RM_TarShallow");
                RM_WakeCount.Note(null); RM_WakeCount.Note("");
                Assert(RM_WakeCount.On("RM_WaterThin") == 2 && RM_WakeCount.On("RM_TarShallow") == 1 && RM_WakeCount.On(null) == 0, "can-fail: counted per terrain");
                Assert(RM_WakeCount.Render() == "RM_TarShallow=1;RM_WaterThin=2", "rendered sorted: " + RM_WakeCount.Render());
                Assert(RM_WakeCount.Reset() == 3 && RM_WakeCount.Total() == 0, "Reset returns what it cleared");
            });

            // RIMMANDRAKE_KEEP_WATER_PATTERNS_AND_RIPPLES_AT_EVERY_DEPTH (owner, 2026-12-12: "The water in pits no longer seems to have the
            // rippling effects of water? It should keep them, especially when things move through it."): the freshwater ladder's
            // vanilla rungs (WaterShallow 1 m, WaterDeep 2 m+) wear no look, so the terrain alone asked no wake in a pit there.
            // Not proven here: the V on screen in a live pit (judged beside the game).
            Case("Wakes_every_depth_in_pit_water_are_asked_for", () =>
            {
                foreach (double m in new[] { 0.5, 1.0, 1.5, 2.0, 3.0, 5.0, 10.0, 30.0 })
                {
                    long dl = (long)Math.Round(m / RM_LevelSolve.MetresPerUnit);
                    Assert(RM_WakeMath.Asked(false, true, 8, dl), "can-fail: a pawn moving in " + m + " m of pit water is asked for a wake (vanilla water terrain wears no look)");
                    Assert(!RM_WakeMath.Asked(false, false, 8, dl), "can-fail: non-water terrain over " + m + " m of pit water (ThinIce, Bridge) stirs nothing");
                    Assert(RM_WakeMath.Asked(true, false, 8, dl) && RM_WakeMath.Asked(true, false, 0, 0), "a terrain that wears a look always asks");
                }
                Assert(!RM_WakeMath.Asked(false, true, 8, 0), "can-fail: a dry pit floor stirs nothing");
                Assert(!RM_WakeMath.Asked(false, true, 0, (long)Math.Round(2.0 / RM_LevelSolve.MetresPerUnit)), "can-fail: no wake on a square that is not dug (a lake's own terrain decides there)");
                Assert(!RM_WakeMath.Asked(false, true, 8, (long)Math.Round(0.1 / RM_LevelSolve.MetresPerUnit)), "can-fail: the damp film thinner than the silt stirs nothing");
                string s = Src("RM_LiquidSurface.cs");
                int tick = s.IndexOf("public override void MapComponentTick()", StringComparison.Ordinal);
                int ask = s.IndexOf("RM_WakeMath.Asked(", tick, StringComparison.Ordinal);
                int fleck = s.IndexOf("FleckDefOf.WaterRipple", tick, StringComparison.Ordinal);
                int lookAt = ask > 0 ? s.IndexOf("RM_SubmergeDraw.LookAt(map, eng, p.Position)", ask, StringComparison.Ordinal) : -1;
                int isWater = ask > 0 ? s.IndexOf("under.IsWater", ask, StringComparison.Ordinal) : -1;
                Assert(tick > 0 && ask > tick && ask < fleck && isWater > ask && isWater < lookAt && lookAt < fleck,
                    "can-fail: the wake tick gates the pit fallback on under.IsWater and asks the pit's own water look before it throws the V");
            });

            Case("BottleLoop_no_tank_takes_bottles_unasked_and_gives_them_back", () =>
            {
                foreach (RM_TankMode m in Modes)
                {
                    Assert(!(RM_TankBottleRules.PoursInto(m, false) && RM_TankBottleRules.FillsFrom(m)), "can-fail: " + m + " both takes bottles unasked and refills them");
                }
                Assert(RM_TankBottleRules.FillsFrom(RM_TankMode.Store), "a player can fill bottles from an ordinary Store tank");
                Assert(RM_TankBottleRules.PoursInto(RM_TankMode.Store, true), "a player's order pours into a Store tank");
                Assert(!RM_TankBottleRules.PoursInto(RM_TankMode.Store, false), "unasked, never into a Store tank");
                Assert(RM_TankBottleRules.PoursInto(RM_TankMode.Fill, false), "a Fill tank takes bottles unasked");
                Assert(!RM_TankBottleRules.PoursInto(RM_TankMode.Empty, true) && !RM_TankBottleRules.PoursInto(RM_TankMode.Dump, true),
                    "Empty and Dump never take bottles (the task's accept set is Store/Fill)");
                Assert(RM_TankBottleRules.FillsFrom(RM_TankMode.Empty) && RM_TankBottleRules.FillsFrom(RM_TankMode.Dump) && !RM_TankBottleRules.FillsFrom(RM_TankMode.Fill),
                    "fills from Store/Empty/Dump, never Fill");

                // The loop across tanks: liquid edges are unasked bottle trips (a -> bottle -> b) plus the production settle's
                // tank-to-tank moves, derived by running SettlePlan on every ordered pair of modes. No cycle may exist.
                HashSet<(RM_TankMode, RM_TankMode)> Edges(Func<RM_TankMode, bool> pours, Func<RM_TankMode, bool> fills)
                {
                    var e = new HashSet<(RM_TankMode, RM_TankMode)>();
                    foreach (RM_TankMode a in Modes)
                    {
                        foreach (RM_TankMode b in Modes)
                        {
                            if (fills(a) && pours(b)) e.Add((a, b));
                            var pair = new List<RM_SettleTank> { new RM_SettleTank(1, 100, 300, "w", a), new RM_SettleTank(2, 0, 300, null, b) };
                            if (RM_LiquidNetKernel.SettlePlan(pair, RM_LiquidNetKernel.TankUnitsPerCycle, 0).Any(p => p.src == 0 && p.dst == 1)) e.Add((a, b));
                        }
                    }
                    return e;
                }
                bool Loops(HashSet<(RM_TankMode, RM_TankMode)> e, RM_TankMode m)
                {
                    var seen = new HashSet<RM_TankMode>();
                    var todo = new Stack<RM_TankMode>(new[] { m });
                    while (todo.Count > 0)
                    {
                        RM_TankMode from = todo.Pop();
                        foreach (var x in e.Where(x => x.Item1 == from))
                        {
                            if (x.Item2 == m) return true;
                            if (seen.Add(x.Item2)) todo.Push(x.Item2);
                        }
                    }
                    return false;
                }
                var edges = Edges(m => RM_TankBottleRules.PoursInto(m, false), RM_TankBottleRules.FillsFrom);
                Assert(edges.Contains((RM_TankMode.Store, RM_TankMode.Fill)), "sanity: the settle's Store -> Fill move is seen");
                foreach (RM_TankMode m in Modes)
                {
                    Assert(!Loops(edges, m), "can-fail: liquid leaving a " + m + " tank comes back to one (a loop)");
                }
                // can-fail witness: the OLD rule (every tank that could hold it took bottles unasked; every non-empty tank refilled
                // them) loops a single Store tank, and this same test sees it.
                Assert(Loops(new HashSet<(RM_TankMode, RM_TankMode)> { (RM_TankMode.Store, RM_TankMode.Fill), (RM_TankMode.Fill, RM_TankMode.Store) }, RM_TankMode.Store)
                    && !Loops(new HashSet<(RM_TankMode, RM_TankMode)> { (RM_TankMode.Store, RM_TankMode.Fill) }, RM_TankMode.Store),
                    "witness: a two-step Store -> Fill -> Store cycle is detected, and a one-way edge is not");
            });

            Case("BottleLoop_search_and_jobs_read_the_tank_job", () =>
            {
                string u = Src("LiquidTypes", "RM_LiquidTankUtility.cs");
                Assert(Between(u, "public static bool TryFindTankToFill(", "public static bool TryFindTankToDrain(").Contains("candidate.TakesBottles(playerOrdered) && candidate.CanAccept("),
                    "the pour search asks the tank's job first");
                Assert(Between(u, "public static bool TryFindTankToDrain(", "private delegate bool TankPredicate").Contains("!candidate.GivesToBottles"),
                    "the fill search skips tanks that do not give to bottles");
                string wg = Src("LiquidTypes", "WorkGiver_EmptyBottleIntoTank.cs");
                Assert(wg.Split(new[] { "TryFindTankToFill(pawn, ext.liquid, units, forced, out tank)" }, StringSplitOptions.None).Length == 3,
                    "both work-giver calls pass forced (a player's order) through");
                Assert(Src("LiquidTypes", "JobDriver_EmptyBottleIntoTank.cs").Contains("!Tank.TakesBottles(job.playerForced)"), "the pour job ends if the tank's job changes");
                Assert(Src("LiquidTypes", "JobDriver_FillBottleFromTank.cs").Contains("!Tank.GivesToBottles"), "the fill job ends if the tank's job changes");
                string tank = Src("LiquidTypes", "Building_LiquidTank.cs");
                Assert(tank.Contains("RM_TankBottleRules.PoursInto(EffectiveMode, playerOrdered)") && tank.Contains("RM_TankBottleRules.FillsFrom(EffectiveMode)"),
                    "the tank reads its EFFECTIVE job (Store when tank jobs are off or the tank is not ours)");
            });
        }
    }
}
