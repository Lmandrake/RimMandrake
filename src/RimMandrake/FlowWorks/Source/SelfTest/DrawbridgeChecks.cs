// DRAWBRIDGE_BUILD_MOAT_WITH_MANNERS (design/RimMandrake/flowworks_drawbridge_design_2026-10-20.md §Ruled design): offline
// checks on the production leaf rules (RM_DrawbridgeMath) and the production call sites (RM_Drawbridges, the span base, the
// pocket grid). Phase 1 (core): leaves by material, tip-first raise state, per-leaf saved record, a forced pocket rebuild and
// repath on every toggle, and no Collapse on a raise. Each case has a can-fail. NOT proven here: a colonist re-routing at
// once in a live game (RAISE_PATH), a save made mid-raise reloading (SAVE_MIDRAISE): live rows, owed.
using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using RimMandrake.FlowWorks;

namespace RimMandrake.FlowWorks.SelfTest
{
    internal static class DrawbridgeChecks
    {
        private static void Assert(bool ok, string msg)
        {
            if (!ok) throw new Exception(msg);
        }

        private static string Src(params string[] rel) => RiverSwitchFlipChecks.Src(Path.Combine(rel));

        internal static string Body(string src, string signature)
        {
            int a = src.IndexOf(signature, StringComparison.Ordinal);
            Assert(a >= 0, "missing: " + signature);
            int open = src.IndexOf('{', a);
            int depth = 0;
            for (int i = open; i < src.Length; i++)
            {
                if (src[i] == '{') depth++;
                else if (src[i] == '}' && --depth == 0) return src.Substring(a, i - a + 1);
            }
            throw new Exception("unbalanced: " + signature);
        }

        /// <summary>Why this is not one taut hauling line, or null.</summary>
        private static string TautFault(List<DrawbridgeFrameMath.P> p, int fx, int fz, int sx, int sz, int w, int len, int sgn, double deg,
            DrawbridgeFrameMath.P drum, bool face, double x0, double z0, double x1, double z1)
        {
            DrawbridgeFrameMath.P tip = DrawbridgeFrameMath.Leaf(fx, fz, sx, sz, len, sgn * w / 2.0, deg);
            if (Math.Abs(p[0].X - tip.X) > 1e-6 || Math.Abs(p[0].Z - tip.Z) > 1e-6) return "does not start on the drawn tip edge";
            DrawbridgeFrameMath.P last = p[p.Count - 1];
            if (Math.Abs(last.X - drum.X) > 1e-6 || Math.Abs(last.Z - drum.Z) > 1e-6) return "does not end at the winch";
            for (int i = 0; face && i + 1 < p.Count; i++)
            {
                for (int k = 1; k < 200; k++)
                {
                    double t = k / 200.0, x = p[i].X + (p[i + 1].X - p[i].X) * t, z = p[i].Z + (p[i + 1].Z - p[i].Z) * t;
                    if (x > x0 + 1e-6 && x < x1 - 1e-6 && z > z0 + 1e-6 && z < z1 - 1e-6) return "crosses the doorway";
                }
            }
            return null;
        }

        private static double Dist(DrawbridgeFrameMath.P a, DrawbridgeFrameMath.P b) => Math.Sqrt((a.X - b.X) * (a.X - b.X) + (a.Z - b.Z) * (a.Z - b.Z));

        /// <summary>The bend at m of the run a, m, b in degrees (0: straight on).</summary>
        private static double Bend(DrawbridgeFrameMath.P a, DrawbridgeFrameMath.P m, DrawbridgeFrameMath.P b)
        {
            double ux = m.X - a.X, uz = m.Z - a.Z, vx = b.X - m.X, vz = b.Z - m.Z;
            double nu = Math.Sqrt(ux * ux + uz * uz), nv = Math.Sqrt(vx * vx + vz * vz);
            if (nu < 1e-12 || nv < 1e-12) return 0;
            double c = Math.Max(-1, Math.Min(1, (ux * vx + uz * vz) / (nu * nv)));
            return Math.Acos(c) * 180 / Math.PI;
        }

        public static void Run(Action<string, Action> Case)
        {
            // ISLAND_RAIDERS_NEVER_CROSS_LOWERED_LEAF (test pilot 2026-11-21): grenadiers sent at a winch by
            // JobGiver_RM_DrawbridgeWinch also blew up the hinge anchor beside it (always inside the blast) and a deck, the
            // span collapsed, and they were marooned over the channel they meant to cross. The attack spares its own bridge.
            Case("Drawbridge_R5_winch_attack_spares_the_leaf_it_would_cross", () =>
            {
                int w = RM_DrawbridgeMath.WinchAttackSpareTicks;
                Assert(RM_DrawbridgeMath.WinchAttackSpares(7, 100, 7, 100), "the attacker's own blast spares the bridge of the winch it attacks");
                Assert(RM_DrawbridgeMath.WinchAttackSpares(7, 100, 7, 100 + w), "a grenade still in flight when the winch dies is spared too");
                Assert(!RM_DrawbridgeMath.WinchAttackSpares(7, 100, 7, 101 + w), "can-fail: past the window the bridge is hurt as any building is");
                Assert(!RM_DrawbridgeMath.WinchAttackSpares(7, 100, 8, 100), "can-fail: another bridge is never spared");
                Assert(!RM_DrawbridgeMath.WinchAttackSpares(-1, 0, 7, 100), "can-fail: no winch attack, no sparing (a colonist's or a trasher's blast)");
                Assert(!RM_DrawbridgeMath.WinchAttackSpares(7, 100, 7, 99), "can-fail: a stamp from the future (a loaded game) spares nothing");
                string raid = Src("Pits", "Drawbridge", "RM_DrawbridgeRaid.cs");
                string job = Body(raid, "public static Job WinchJob(Pawn pawn, Building_DrawbridgeWinch winch)");
                Assert(job.Split(new[] { "StampWinchAttack(pawn, winch);" }, StringSplitOptions.None).Length == 3,
                    "both attack jobs (melee and shot) stamp the attacker");
                string deck = Src("Pits", "Suspension", "Building_SuspensionDeck.cs");
                Assert(deck.Split(new[] { "absorbed = RM_DrawbridgeRaid.SparesBridge(this, dinfo);" }, StringSplitOptions.None).Length == 3,
                    "the deck and the anchor both ask before they take damage");
            });
            Case("Drawbridge_P1_materials_timber_and_steel_only", () =>
            {
                Assert(RM_DrawbridgeMath.IsDrawbridgeTier(SuspensionTier.Timber) && RM_DrawbridgeMath.IsDrawbridgeTier(SuspensionTier.Steel),
                    "timber and steel are drawbridges");
                Assert(!RM_DrawbridgeMath.IsDrawbridgeTier(SuspensionTier.Rope) && !RM_DrawbridgeMath.IsDrawbridgeTier(SuspensionTier.Heavy),
                    "can-fail: rope and heavy are not (answer 8)");
                Assert(RM_DrawbridgeMath.DefaultMaxLeaf(SuspensionTier.Timber) == 4 && RM_DrawbridgeMath.DefaultMaxLeaf(SuspensionTier.Steel) == 8
                    && RM_DrawbridgeMath.DefaultMaxLeaf(SuspensionTier.Rope) == 0, "leaf length by material: timber 4, steel 8");
                Assert(!RM_DrawbridgeMath.IsSteel(SuspensionTier.Timber) && RM_DrawbridgeMath.IsSteel(SuspensionTier.Steel),
                    "timber ropes, steel cables (material only: power is the winch's, his walk of 2026-12-12)");
            });

            Case("Drawbridge_P1_one_leaf_on_the_colony_bank_never_two", () =>
            {
                // RIMMANDRAKE_PRUNE_FLOWWORKS_DRAWBRIDGE_TO_HIS_NOV_THIRD_RULINGS (his rulings of 2026-11-03): no double
                // drawbridges; a span over the longest leaf is not a drawbridge (it stays an ordinary bridge), and the winch and
                // hinge are always on the friendly bank.
                List<LeafSpan> one = RM_DrawbridgeMath.SplitLeaves(1, 4, 4, true);
                Assert(one != null && one.Count == 1 && one[0].First == 1 && one[0].Last == 4 && one[0].HingeAtFirst, "4 squares of timber: one leaf on bank A");
                List<LeafSpan> rev = RM_DrawbridgeMath.SplitLeaves(1, 4, 4, false);
                Assert(rev != null && rev.Count == 1 && rev[0].First == 1 && rev[0].Last == 4 && !rev[0].HingeAtFirst, "colony on bank B: the one leaf hinges on B");
                Assert(RM_DrawbridgeMath.SplitLeaves(1, 5, 4, true) == null, "can-fail: 5 squares of timber is longer than one leaf, so not a drawbridge (no two-leaf bridge)");
                Assert(RM_DrawbridgeMath.SplitLeaves(1, 7, 4, false) == null, "can-fail: no far-bank leaf, from either bank");
                Assert(RM_DrawbridgeMath.SplitLeaves(1, 8, 8, true).Count == 1 && RM_DrawbridgeMath.SplitLeaves(1, 9, 8, true) == null, "steel: one leaf up to 8");
                Assert(RM_DrawbridgeMath.SplitLeaves(1, 4, 0, true) == null, "no leaf length: not a drawbridge");
            });

            Case("Drawbridge_P1_leaf_is_rigid_off_its_seat_and_reversible", () =>
            {
                LeafSpan a = new LeafSpan(1, 4, true);
                int full = RM_DrawbridgeMath.FullTicks(SuspensionTier.Timber, 4, 1, 1f);
                Assert(full == 4 * RM_DrawbridgeMath.HandTicksPerSquare, "timber: about 4 s per square");
                Assert(RM_DrawbridgeMath.FullTicks(SuspensionTier.Steel, 8, 1, 1f) == RM_DrawbridgeMath.PoweredTicksPerLeaf, "steel: about 2 s per leaf");
                // DRAWBRIDGE_WIDEN_FOUR_LANES_TO_MATCH: 1 to 3 lanes lift at the plain speed; a 4-lane leaf takes 4/3 the time
                Assert(RM_DrawbridgeMath.FullTicks(SuspensionTier.Timber, 4, 3, 1f) == full
                    && RM_DrawbridgeMath.FullTicks(SuspensionTier.Steel, 8, 3, 1f) == RM_DrawbridgeMath.PoweredTicksPerLeaf, "up to 3 lanes: unchanged");
                Assert(RM_DrawbridgeMath.FullTicks(SuspensionTier.Timber, 4, 4, 1f) == 1280
                    && RM_DrawbridgeMath.FullTicks(SuspensionTier.Steel, 8, 4, 1f) == 160, "can-fail: a 4-lane leaf is heavier (4/3 the time)");
                Assert(RM_DrawbridgeMath.FullTicks(SuspensionTier.Timber, 4, 4, 2f) == 640, "the speed setting still divides it");
                for (int i = 1; i <= 4; i++) Assert(!RM_DrawbridgeMath.IsRaised(a, i, 0, full), "lowered: nothing raised");
                for (int i = 1; i <= 4; i++) Assert(RM_DrawbridgeMath.IsRaised(a, i, 1, full),
                    "can-fail (phase 2): one tick off its seat, EVERY square of the leaf has stopped being ground (a tilted plank)");
                Assert(!RM_DrawbridgeMath.IsRaised(a, 5, full, full) && !RM_DrawbridgeMath.IsRaised(a, 0, full, full), "only the leaf's own squares");
                Assert(RM_DrawbridgeMath.Step(0, true, full, 5) == 5 && RM_DrawbridgeMath.Step(full - 2, true, full, 5) == full
                    && RM_DrawbridgeMath.Step(3, false, full, 5) == 0, "steps clamp");
                Assert(RM_DrawbridgeMath.AtTarget(0, false, full) && !RM_DrawbridgeMath.AtTarget(0, true, full), "at target");
                Assert(RM_DrawbridgeMath.StateLine(0, false, full, false) == "lowered" && RM_DrawbridgeMath.StateLine(full, true, full, false) == "raised"
                    && RM_DrawbridgeMath.StateLine(720, false, 960, false) == "lowering 25%"
                    && RM_DrawbridgeMath.StateLine(full / 2, true, full, true) == "raising 50% (held)", "readout");
            });

            Case("Drawbridge_P2_tip_order_nearest_hinge_then_cell", () =>
            {
                var order = RM_DrawbridgeMath.TipOrder(new[]
                {
                    new RM_DrawbridgeMath.Rider(1, 3, 50), new RM_DrawbridgeMath.Rider(2, 0, 90), new RM_DrawbridgeMath.Rider(3, 0, 10),
                    new RM_DrawbridgeMath.Rider(4, 2, 7),
                });
                Assert(order[0].Id == 3 && order[1].Id == 2 && order[2].Id == 4 && order[3].Id == 1, "can-fail: hinge-near first, ties by cell");
                LeafSpan far = new LeafSpan(5, 7, false);
                Assert(far.FromHinge(7) == 0 && far.FromHinge(5) == 2, "a far-bank leaf counts from ITS hinge (review answer 2)");
            });

            Case("Drawbridge_P2_six_riders_one_free_square_one_lands_five_fall", () =>
            {
                // a 7x7 bank, x along, z across; the anchor at (3,0); walls everywhere but the anchor and one square beside it
                const int W = 7;
                Func<int, IEnumerable<int>> nb = i => Nbrs(i, W, W);
                var open = new HashSet<int> { 3, 3 + W };   // the anchor square and the square behind it
                var occupied = new HashSet<int> { 3 };      // a guard already stands on the anchor square
                List<int> landings = RM_DrawbridgeMath.BankLandings(new[] { 3 }, nb, i => open.Contains(i), i => !occupied.Contains(i), RM_DrawbridgeMath.TipReach);
                Assert(landings.Count == 1 && landings[0] == 3 + W, "one free legal square");
                var riders = new List<RM_DrawbridgeMath.Rider>();
                for (int k = 0; k < 6; k++) riders.Add(new RM_DrawbridgeMath.Rider(100 + k, k / 3, 200 + k));
                Dictionary<int, int> to = RM_DrawbridgeMath.AssignTips(riders, landings);
                int landed = 0, fell = 0;
                foreach (var kv in to) { if (kv.Value >= 0) landed++; else fell++; }
                Assert(landed == 1 && fell == 5, "can-fail: six riders, one free bank square: one lands, five fall (RAISE_TIPS_RIDERS)");
                Assert(to[100] == 3 + W, "the rider nearest the hinge (lowest cell) gets it");
            });

            Case("Drawbridge_P2_landings_never_through_a_wall_and_within_reach", () =>
            {
                const int W = 9;
                Func<int, IEnumerable<int>> nb = i => Nbrs(i, W, W);
                // a wall row at z=1 except nothing: the free ground beyond it is unreachable
                Func<int, bool> pass = i => i / W != 1;
                List<int> l = RM_DrawbridgeMath.BankLandings(new[] { 4 }, nb, pass, i => i != 4, RM_DrawbridgeMath.TipReach);
                foreach (int c in l) Assert(c / W == 0, "can-fail: nobody is moved through a wall");
                Assert(l.Count == 6, "z=0 row within 3 steps of x=4, minus the anchor: x=1..3, 5..7");
                Assert(l[0] == 3 || l[0] == 5, "nearest first");
                List<int> wide = RM_DrawbridgeMath.BankLandings(new[] { 4 }, nb, i => true, i => i != 4, RM_DrawbridgeMath.TipReach);
                foreach (int c in wide) Assert(Math.Abs(c % W - 4) + c / W <= RM_DrawbridgeMath.TipReach, "no landing past the reach");
            });

            Case("Drawbridge_P2_tip_wiring_once_per_raise_band_aware_overflow_falls", () =>
            {
                string db = Src("Pits", "Drawbridge", "RM_Drawbridges.cs");
                string tick = Body(db, "public static void Tick(RM_MapComponent_SuspensionBridges comp, int now)");
                int tip = tick.IndexOf("fallers = Tip(comp.map, r, l);"), apply = tick.IndexOf("Apply(comp.map, r, l);", Math.Max(tip, 0)), fall = tick.IndexOf("Fall(comp.map, r, fallers);");
                Assert(tip > 0 && apply > tip && fall > apply, "can-fail: riders tip BEFORE the squares open, the overflow falls AFTER");
                Assert(tick.Contains("if (l.progress > 0 && !l.tipCommitted)") && tick.Contains("l.tipCommitted = true;"), "the tip is committed once per raise");
                string t = Body(db, "public static List<Pawn> Tip(Map map, SuspensionBridgeRecord r, DrawbridgeLeaf l, int[] preview = null)");
                Assert(t.Contains("RM_MapComponent_SuspensionBridges.PawnsOn(map, c)"), "riders by band (PawnsOn skips the floor band underneath)");
                Assert(t.Contains("int hinge = HingeIndex(l);") && Body(db, "public static int HingeIndex(DrawbridgeLeaf l)").Contains("l.hingeAtFirst ? l.first - 1 : l.last + 1"),
                    "each leaf tips toward its OWN hinge");
                Assert(t.Contains("!door.Open") && t.Contains("bridgeDeck.Contains(c)"), "never through a closed gate or across the bridge");
                Assert(t.Contains("p.Notify_Teleported(true, true);") && !t.Contains("SetFaction") && !t.Contains("TakeDamage"),
                    "tipped riders keep faction and take no landing damage");
                Assert(t.Contains("colonyBank && p.HostileTo(Faction.OfPlayer)") && t.Contains("pulled++"), "hostiles tipped onto the colony bank count as pulled inside");
                string f = Body(db, "public static void Fall(Map map, SuspensionBridgeRecord r, List<Pawn> fallers)");
                Assert(f.Contains("RM_SuperdeepTrap.OnForcedDescent(p, p.Position, state, drop);"), "the overflow falls through the ordinary descent event");
            });

            Case("Drawbridge_P3_sides_raise_either_lower_winch_only", () =>
            {
                Assert(RM_DrawbridgeMath.MayWorkFrom(true, true) && RM_DrawbridgeMath.MayWorkFrom(false, true), "a raise works from either bank");
                Assert(RM_DrawbridgeMath.MayWorkFrom(true, false) && !RM_DrawbridgeMath.MayWorkFrom(false, false),
                    "can-fail: a lower works only from the winch bank (LOWER_ONLY_FROM_WINCH)");
                string c = Src("Pits", "Drawbridge", "RM_DrawbridgeControl.cs");
                string db = Src("Pits", "Drawbridge", "RM_Drawbridges.cs");
                string tick = Body(db, "public static void Tick(");
                string workCredit = Body(db, "public bool WorkedAt(int now)");
                Assert(tick.Contains("l.WorkedAt(now)") && workCredit.Contains("worker?.CurJob == workJob")
                    && workCredit.Contains("RM_DrawbridgeMath.MayWorkFrom(workJob.targetA.Thing is Building_DrawbridgeWinch, targetRaised)")
                    && c.Contains("work.AddFinishAction(() => workedLeaf?.EndWork(job))"),
                    "a far-bank raise contributes no hand work after reversal or after its work toil ends");
                string job = Body(c, "public override Job JobOnThing(Pawn pawn, Thing t, bool forced = false)");
                Assert(job.Contains("RM_DrawbridgeMath.MayWorkFrom(t is Building_DrawbridgeWinch, raise)"), "the work giver offers a lower only at the winch");
                string spots = Body(c, "private static IEnumerable<(SuspensionBridgeRecord r, DrawbridgeLeaf l, Thing spot)> Spots(Map map)");
                Assert(spots.Contains("raise ? FarAnchor(map, r, l) : null"), "the far anchor is a work spot for a raise only");
                Assert(c.Contains("|| !RM_DrawbridgeMath.MayWorkFrom(job.targetA.Thing is Building_DrawbridgeWinch, raise))"),
                    "the driver re-checks the side when the colonist arrives (the order commits there)");
            });

            // His walk of 2026-12-12: "If ANY of the winches are powered, the bridge can open/close itself on command without a worker.
            // If it has no power, then clicking it creates a worker job to do so." The same for every material and look.
            Case("Drawbridge_P3_drive_any_winch_powered_moves_itself_else_hands", () =>
            {
                Assert(RM_DrawbridgeMath.DriveMoves(false, true, true, false), "can-fail: a powered winch moves the leaf with nobody at it");
                Assert(!RM_DrawbridgeMath.DriveMoves(false, true, false, false) && RM_DrawbridgeMath.DriveMoves(false, true, false, true),
                    "can-fail: with no power it moves only while a colonist works the winch");
                Assert(!RM_DrawbridgeMath.DriveMoves(false, false, true, true), "no winch house: nothing moves it");
                Assert(!RM_DrawbridgeMath.DriveMoves(true, true, true, true), "can-fail: held, nothing moves it, powered or worked");
                Assert(RM_DrawbridgeMath.NeedsWorker(false, true, false, false) && !RM_DrawbridgeMath.NeedsWorker(false, true, true, false)
                    && !RM_DrawbridgeMath.NeedsWorker(false, true, false, true) && !RM_DrawbridgeMath.NeedsWorker(true, true, false, false),
                    "a worker job only with no power, short of target, not held");
                Assert(RM_DrawbridgeMath.MovesByItself(true, true) && !RM_DrawbridgeMath.MovesByItself(true, false) && !RM_DrawbridgeMath.MovesByItself(false, true), "moves by itself");
                Assert(RM_DrawbridgeMath.PowerLine(true, true) == "Moves by itself: a winch has power"
                    && RM_DrawbridgeMath.PowerLine(true, false) == "Needs a worker at the winch: no winch has power", "the inspect text (the brief's words)");
                // travel: powered about 2 s a leaf, by hand about 4 s a square, the same for timber and steel
                Assert(RM_DrawbridgeMath.TravelTicks(true, 4, 1, 1f) == RM_DrawbridgeMath.PoweredTicksPerLeaf
                    && RM_DrawbridgeMath.TravelTicks(false, 4, 1, 1f) == 4 * RM_DrawbridgeMath.HandTicksPerSquare, "travel by power and by hand");
                const int TickInterval = 5;   // RM_Drawbridges.TickInterval (game side; pinned below)
                foreach (SuspensionTier t in new[] { SuspensionTier.Timber, SuspensionTier.Steel })
                {
                    for (int len = 1; len <= 8; len++)
                    {
                        foreach (bool pow in new[] { true, false })
                        {
                            int full = RM_DrawbridgeMath.FullTicks(t, len, 2, 1f), travel = RM_DrawbridgeMath.TravelTicks(pow, len, 2, 1f);
                            long sum = 0;
                            int steps = travel / TickInterval;
                            for (long i = 0; i < steps; i++) sum += RM_DrawbridgeMath.StepUnits(full, travel, TickInterval, i);
                            Assert(Math.Abs(sum - full) <= full * TickInterval / (double)travel + 1,
                                "can-fail: " + t + " L" + len + (pow ? " powered" : " by hand") + " crosses its whole travel in its travel time (" + sum + " of " + full + ")");
                        }
                    }
                }
                Assert(RM_DrawbridgeMath.StepUnits(960, 0, 4, 1) == 0 && RM_DrawbridgeMath.StepUnits(960, 120, 4, -1) == 0, "bad input moves nothing");
                string db = Src("Pits", "Drawbridge", "RM_Drawbridges.cs");
                string tick = Body(db, "public static void Tick(RM_MapComponent_SuspensionBridges comp, int now)");
                Assert(db.Contains("public const int TickInterval = 5;"), "the drive's step, as summed above");
                Assert(tick.Contains("AnyWinchPowered(r)") && !tick.Contains("IsSteel") && !tick.Contains("r.tier"),
                    "can-fail: the drive reads any winch's power, never the material");
                Assert(tick.Contains("RM_DrawbridgeMath.DriveMoves(l.held, HasWinch(l), powered, l.WorkedAt(now))"), "the hand winch moves only while worked");
                string drive = System.Text.RegularExpressions.Regex.Replace(tick, @"\s+", " ");
                Assert(drive.Contains("int step = RM_DrawbridgeMath.StepUnits(full, RM_DrawbridgeMath.TravelTicks(powered, l.Span.Length, r.width, SpeedMultiplier), TickInterval, now / TickInterval);")
                    && drive.Contains("l.progress = RM_DrawbridgeMath.Step(l.progress, l.targetRaised, full, step);"),
                    "can-fail: the live drive uses powered or hand travel time to convert each interval into progress units");
                Assert(Body(db, "public static bool AnyWinchPowered(SuspensionBridgeRecord r)").Contains("any |= w.Powered;"), "any winch of the bridge");
                string ctl = Src("Pits", "Drawbridge", "RM_DrawbridgeControl.cs");
                Assert(Body(ctl, "public static bool NeedsHands(").Contains("RM_DrawbridgeMath.NeedsWorker(l.held, RM_Drawbridges.HasWinch(l), RM_Drawbridges.AnyWinchPowered(r)"),
                    "can-fail: the work giver offers the job only by the same rule");
                string xml = File.ReadAllText(Path.Combine(Path.GetDirectoryName(RiverSwitchFlipChecks.SrcPath("RM_SpanMath.cs")), "..", "Defs", "Pits", "ThingDefs", "RM_Drawbridge.xml"));
                int timber = xml.IndexOf("<defName>RM_DrawbridgeWinch_Timber</defName>"), steel = xml.IndexOf("<defName>RM_DrawbridgeWinch_Steel</defName>");
                string timberDef = timber < 0 ? "" : xml.Substring(timber, (steel > timber ? steel : xml.Length) - timber);
                Assert(timberDef.Contains("CompProperties_Power") && timberDef.Contains("CompPowerTrader"), "can-fail: the timber winch takes power too");
            });

            Case("Drawbridge_P3_winch_lost_crashes_down_and_hits", () =>
            {
                Assert(RM_DrawbridgeMath.WinchLossCrashes(1) && !RM_DrawbridgeMath.WinchLossCrashes(0), "a leaf off its seat crashes; a lowered one has nothing to crash");
                string db = Src("Pits", "Drawbridge", "RM_Drawbridges.cs");
                string lost = Body(db, "public static void Notify_WinchLost(Map map, Building_DrawbridgeWinch w)");
                Assert(lost.Contains("Crash(map, r, l);") && !lost.Contains("frozen = true"),
                    "can-fail: owner follow-up: a destroyed winch CRASHES the leaf (the withdrawn rule froze it)");
                string crash = Body(db, "public static void Crash(Map map, SuspensionBridgeRecord r, DrawbridgeLeaf l)");
                Assert(crash.Contains("l.progress = 0;") && crash.Contains("Apply(map, r, l);") && crash.Contains("p.TakeDamage(dinfo);"),
                    "it slams down to lowered and hits anything under it");
                string c = Src("Pits", "Drawbridge", "RM_DrawbridgeControl.cs");
                Assert(Body(c, "public override void DeSpawn(DestroyMode mode = DestroyMode.Vanish)").Contains("RM_Drawbridges.Notify_WinchLost(map, this);"),
                    "the winch house reports its loss");
            });

            Case("Drawbridge_P3_winch_gone_any_way_crashes_and_unlinks", () =>
            {
                // the review (7d97084652): only Destroy reported; a gravship launch DeSpawns (WillReplace) without destroying,
                // leaving a stale leaf.winch and no crash. Every despawn now reports; destroy reaches it through DeSpawn.
                Assert(RM_DrawbridgeMath.WinchDepartureCrashes(5, false), "flown off / deconstructed / any despawn while up: crash (ruled general rule)");
                Assert(!RM_DrawbridgeMath.WinchDepartureCrashes(0, false), "a lowered leaf has nothing to crash");
                Assert(!RM_DrawbridgeMath.WinchDepartureCrashes(5, true), "can-fail: a bridge torn loose at the same launch already fell; no second crash");
                string c = Src("Pits", "Drawbridge", "RM_DrawbridgeControl.cs");
                Assert(!c.Contains("public override void Destroy(DestroyMode mode"), "can-fail: the loss hook sits on Destroy only (a gravship despawn never fires it)");
                string despawn = Body(c, "public override void DeSpawn(DestroyMode mode = DestroyMode.Vanish)");
                Assert(despawn.Contains("base.DeSpawn(mode);") && !despawn.Contains("mode ==") && !despawn.Contains("Destroyed"),
                    "every despawn mode reports, not just a kill or a destroy");
                string db = Src("Pits", "Drawbridge", "RM_Drawbridges.cs");
                string lost = Body(db, "public static void Notify_WinchLost(Map map, Building_DrawbridgeWinch w)");
                int unlink = lost.IndexOf("l.winch = null;", StringComparison.Ordinal);
                Assert(lost.Contains("if (l.winch != w)") && unlink >= 0 && unlink < lost.IndexOf("Crash(map, r, l);", StringComparison.Ordinal),
                    "idempotent: the link is cleared before the crash, and a second call finds no leaf on this winch");
                Assert(lost.Contains("RM_DrawbridgeMath.WinchDepartureCrashes(l.progress, tornLoose)")
                    && lost.Contains("GravshipUtility.generatingGravship && RM_Patch_GravshipLaunch_Bridges.TornLoose.Contains(r)"),
                    "the launch exception is read only during the launch, from the bridges that launch tore loose");
                string g = Src("Pits", "Drawbridge", "RM_DrawbridgeGravship.cs");
                string pre = Body(g, "public static void Prefix(Building_GravEngine engine)");
                int added = pre.IndexOf("TornLoose.Add(r);", StringComparison.Ordinal);
                Assert(pre.IndexOf("TornLoose.Clear();", StringComparison.Ordinal) >= 0
                    && added >= 0 && added < pre.IndexOf("comp.CollapseSpan(d,", StringComparison.Ordinal),
                    "each launch refills the torn-loose set before collapsing");
                string swap = Body(c, "public override void PostSwapMap()");
                Assert(swap.Contains("!RM_Drawbridges.LeafOfWinch(this, out _, out _)") && swap.Contains("RM_Drawbridges.LinkWinch(this);"),
                    "a winch that landed re-keys to a leaf beside it on the landing map, as a new one does (GSS GS-1 PostSwapMap)");
            });

            Case("Drawbridge_P1_tower_mid_span_refused", () =>
            {
                Assert(RM_DrawbridgeMath.TowerMayJoin(false) && !RM_DrawbridgeMath.TowerMayJoin(true), "can-fail: a drawbridge takes no tower");
                Assert(RM_DrawbridgeMath.TowerOnDrawbridgeRefused.Contains("cannot stand on towers"), "the rejection says why");
                string pw = Body(Src("Pits", "Suspension", "Designator_SuspensionBridge.cs"), "public class PlaceWorker_SuspensionOverHole : PlaceWorker");
                Assert(pw.Contains("RM_DrawbridgeMath.TowerMayJoin(RM_MapComponent_SuspensionBridges.Of(map)?.RecordAt(loc)?.IsDrawbridge ?? false)")
                    && pw.Contains("return RM_DrawbridgeMath.TowerOnDrawbridgeRefused;"),
                    "can-fail: placement over a drawbridge (a raised leaf is not decked) is refused");
                string built = Body(Src("Pits", "Suspension", "RM_MapComponent_SuspensionBridges.cs"), "public void Notify_TowerBuilt(Building_SuspensionTower t)");
                int refuse = built.IndexOf("!RM_DrawbridgeMath.TowerMayJoin(r.IsDrawbridge)", StringComparison.Ordinal);
                Assert(refuse >= 0 && refuse < built.IndexOf("r.towers.Add(i);", StringComparison.Ordinal),
                    "can-fail: a frame completed or a rebuild finished on a drawbridge is not added to its supports");
                // review pass 2 (2026-10-21): the refused tower, deconstructed, still swung the whole drawbridge down
                // (Notify_SupportLost re-added it with WithTower and queued both sides)
                Assert(Body(Src("Pits", "Suspension", "RM_MapComponent_SuspensionBridges.cs"), "public void Notify_SupportLost(IntVec3 c)")
                    .Contains("if (!r.towers.Remove(i))"), "can-fail: losing a tower that never held the bridge swings nothing down");
                Assert(Body(Src("Pits", "Drawbridge", "RM_Drawbridges.cs"), "public static bool CanBeDrawbridge(SuspensionBridgeRecord r, out string why)")
                    .Contains("a drawbridge cannot stand on towers"), "the forming rule still refuses a bridge on towers");
            });

            Case("Drawbridge_P3_one_winch_per_leaf_on_its_own_bank", () =>
            {
                string db = Src("Pits", "Drawbridge", "RM_Drawbridges.cs");
                string link = Body(db, "public static void LinkWinch(Building_DrawbridgeWinch w)");
                Assert(link.Contains("HasLiveWinch = l.winch != null && l.winch.Spawned") && link.Contains("int hinge = HingeIndex(l);")
                    && link.Contains("IntVec3 h = r.Cell(lane, hinge);") && link.Contains("beside |= w.Position.AdjacentToCardinal(h);"),
                    "can-fail: a winch takes only a leaf with no winch, beside THAT leaf's hinge anchor");
                Assert(RM_DrawbridgeMath.PickWinchLeaf(new[] { new RM_DrawbridgeMath.WinchCandidate { Beside = true, Current = true, HasLiveWinch = true } }) == -1,
                    "can-fail: a leaf already on a live winch never takes a second");
                Assert(db.Contains("Scribe_References.Look(ref winch, \"winch\");"), "the leaf keeps a stable reference to its winch (R9)");
            });

            Case("Drawbridge_P3_peace_auto_lowers_free_hostiles_lock", () =>
            {
                Assert(RM_DrawbridgeMath.IsFreeHostile(true, false, false), "a free hostile");
                Assert(!RM_DrawbridgeMath.IsFreeHostile(true, true, false) && !RM_DrawbridgeMath.IsFreeHostile(true, false, true),
                    "can-fail: a hostile trapped in a pit or held prisoner does not lock (review answer 3)");
                Assert(RM_DrawbridgeMath.ShouldAutoLower(false, false, true, false), "peace: a raised leaf lowers itself");
                Assert(!RM_DrawbridgeMath.ShouldAutoLower(true, false, true, false), "can-fail: locked: it never lowers by itself");
                Assert(!RM_DrawbridgeMath.ShouldAutoLower(false, true, true, false), "hold raised keeps it up in peace");
                bool explicitLowerBecomesAutomatic = RM_DrawbridgeMath.ShouldAutoLower(false, false, false, false);
                Assert(!explicitLowerBecomesAutomatic && !RM_DrawbridgeMath.ShouldCancelAutoLower(true, explicitLowerBecomesAutomatic),
                    "an explicit lower stays ordered in peace and continues when a new hostile locks the map");
                Assert(RM_DrawbridgeMath.ShouldCancelAutoLower(true, true) && !RM_DrawbridgeMath.ShouldCancelAutoLower(true, false),
                    "locking cancels a pending automatic lower (HOSTILE_LOCKS)");
                Assert(RM_DrawbridgeMath.HoldAfterOrder(true, false, false) && !RM_DrawbridgeMath.HoldAfterOrder(true, true, false)
                    && !RM_DrawbridgeMath.HoldAfterOrder(false, false, true), "a peacetime raise holds; a locked raise comes down after; lower clears");
                Assert(RM_DrawbridgeMath.LockLine(true, 2, false).StartsWith("Locked: 2 free hostiles"), "the readout says why it is locked");
                string db = Src("Pits", "Drawbridge", "RM_Drawbridges.cs");
                string mode = Body(db, "private static void Mode(Map map, SuspensionBridgeRecord r, DrawbridgeLeaf l, int now)");
                Assert(mode.Contains("FreeHostileCount(map, true) == 0"), "can-fail: the hostile check is made again when the lower commits (atomic)");
                Assert(!mode.Contains("l.targetRaised = true; l.autoLowering = true") && !mode.Contains("OrderRaise;"),
                    "a hostile's arrival never raises a leaf by itself");
                string count = Body(db, "public static int FreeHostileCount(Map map, bool fresh)");
                Assert(count.Contains("RM_SuperdeepTrap.IsTrapped(p)") && count.Contains("p.IsPrisoner") && count.Contains("GenHostility.IsActiveThreatTo"),
                    "the pit engine's own trapped test and prisoners");
            });

            Case("Drawbridge_P4_raid_plank_fits_and_commits_once", () =>
            {
                Assert(RM_DrawbridgeMath.RaidPlankFits(new[] { 0, 6, 6, 6, 0 }, 4), "a 3-square moat between level banks takes a plank");
                Assert(!RM_DrawbridgeMath.RaidPlankFits(new[] { 0, 6, 6, 6, 6, 6, 0 }, 4), "can-fail: 5 squares is past the span limit");
                Assert(!RM_DrawbridgeMath.RaidPlankFits(new[] { 0, 6, 6, 2 }, 4), "can-fail: banks at different heights");
                Assert(!RM_DrawbridgeMath.RaidPlankFits(new[] { 0, 0, 0 }, 4) && !RM_DrawbridgeMath.RaidPlankFits(new[] { 0, 0 }, 4), "no hole, no plank");
                Assert(RM_DrawbridgeMath.RaidPlankCount(1) == 1 && RM_DrawbridgeMath.RaidPlankCount(8) == 2 && RM_DrawbridgeMath.RaidPlankCount(0) == 0,
                    "one plank per four raiders");
                var led = new RM_DrawbridgeMath.PlankLedger();
                long line = RM_DrawbridgeMath.PlankLedger.LineKey(40, 10);
                Assert(line == RM_DrawbridgeMath.PlankLedger.LineKey(10, 40), "a line is the same from either end");
                Assert(led.TryCommit(7, line) && led.Laid == 1, "the first commit lays it");
                Assert(!led.TryCommit(7, RM_DrawbridgeMath.PlankLedger.LineKey(1, 2)), "can-fail: the same plank is never laid twice (RAID_PLANK)");
                Assert(!led.TryCommit(8, line), "can-fail: a second plank on a planked line is refused");
                Assert(led.Laid == 1, "counted exactly once");
            });

            Case("Drawbridge_P4_raiders_trench_hand_off_and_winch", () =>
            {
                string db = Src("Pits", "Drawbridge", "RM_Drawbridges.cs");
                string repath = Body(db, "public static void RepathOver(Map map, List<IntVec3> changed)");
                Assert(repath.Contains("p.jobs.EndCurrentJob(JobCondition.InterruptForced);"), "can-fail: a raider's job over the leaf is ended (GPT #12)");
                string raid = Src("Pits", "Drawbridge", "RM_DrawbridgeRaid.cs");
                string give = Body(raid, "protected override Job TryGiveJob(Pawn pawn)");
                Assert(give.Contains("TraverseMode.PassAllDestroyableThings") && give.Contains("return null; // the colony is reachable"),
                    "the winch giver acts only when the colony is cut off");
                Assert(give.Contains("RM_RaiderTrench.IsSiege(pawn)"), "sieges never");
                string wj = Body(raid, "public static Job WinchJob(Pawn pawn, Building_DrawbridgeWinch winch)");
                Assert(wj.Contains("DigUtility.PassBlockerJob") && wj.Contains("JobDefOf.AttackMelee") && wj.Contains("CastPositionFinder.TryFindCastPosition"),
                    "walk and dig to it, hit it; from the far bank only shoot it");
                string patch = File.ReadAllText(Path.Combine(Path.GetDirectoryName(RiverSwitchFlipChecks.SrcPath("RM_SpanMath.cs")), "..", "Patches", "RaiderTrench", "FlowWorks_RaiderTrenchDuties.xml"));
                Assert(patch.Contains("<li Class=\"RimMandrake.FlowWorks.Pits.JobGiver_RM_DrawbridgeWinch\" />")
                    && patch.Split("JobGiver_RM_DrawbridgeWinch").Length - 1 == 2, "in the Sapper and Breaching duties only");
                string trench = Src("Superdeep", "RM_RaiderTrench.cs");
                string cross = Body(trench, "public static Job TryCross(Pawn p)");
                Assert(cross.IndexOf("RM_RaidPlanks.PlankJob(p, plan.cells, plan.depths)") > 0
                    && cross.IndexOf("RM_RaidPlanks.PlankJob") < cross.IndexOf("JumpJob(p, plan, k)"), "a carried plank is tried before the jump");
                string lay = Body(raid, "public static bool TryLay(Pawn p, IntVec3 lip, IntVec3 far)");
                int commit = lay.IndexOf("TryCommit(plank.thingIDNumber, line)");
                Assert(commit >= 0 && commit < lay.IndexOf("plank.Destroy(") && lay.Contains("raidPlank = true"),
                    "commit first, then the plank is used up and a raid-plank span is laid");
                string drv = Body(raid, "protected override IEnumerable<Toil> MakeNewToils()");
                int wait = drv.IndexOf("Toils_General.Wait");
                Assert(wait >= 0 && wait < drv.IndexOf("RM_RaidPlanks.TryLay"), "the commit is the job's last step: an interrupted carrier lays nothing");
            });

            Case("Drawbridge_P5_hoses_on_a_leaf_cut_while_raised_rejoin_lowered", () =>
            {
                string ends = Src("Hose", "HoseEnds.cs");
                string read = Body(ends, "public static HoseFreeEnd Read(CompHoseReel r)");
                Assert(read.Contains("if (Pits.RM_Drawbridges.HoseCut(r)) return e;"), "can-fail: a hose over a raised leaf has no end (disconnected)");
                Assert(read.IndexOf("HoseCut(r)") < read.IndexOf("e.Cell = r.far;"), "the cut is read before the end is joined");
                string db = Src("Pits", "Drawbridge", "RM_Drawbridges.cs");
                string cut = Body(db, "public static bool LineCutAt(Map map, IEnumerable<IntVec3> cells)");
                Assert(cut.Contains("StructuralDeckAt(map, c)") && cut.Contains("d.Raised"), "cut = a raised leaf square under the line; lowered, it rejoins");
                Assert(Body(db, "public static void NotifyToggled(Map map, List<IntVec3> changed)").Contains("InvalidateEnds()"),
                    "a toggle re-reads every hose end at once");
                string hoses = Src("Hose", "RM_MapComponent_Hoses.cs");
                Assert(Body(hoses, "public void InvalidateEnds()").Contains("ends.Clear();"), "the 60-tick end cache is dropped");
                Assert(!db.Contains("RouteCells("), "a cut hose never re-routes across the opened moat");
            });

            // DRAWBRIDGE_HOSE_FIX_STAYS_LINKED_RAISED (GPT review FA_core_sim_1.3 / FB_hose_gss_1.4): the liquid net built its links
            // from the relay index and rebuilt a null end as a free Intake/Outflow port, so a hose over a raised leaf kept moving liquid
            Case("Drawbridge_hose_cut_by_a_raised_leaf_carries_no_liquid", () =>
            {
                string net = Src("Machinery", "RM_LiquidNet.cs");
                string ends = Body(net, "private static bool Ends(RM_MapComponent_Hoses comp, CompHoseReel r, out object inlet, out object far, out Thing bodyPort, out Thing endPort)");
                int cut = ends.IndexOf("RM_Drawbridges.HoseCut(r)", StringComparison.Ordinal);
                Assert(cut >= 0, "can-fail: the net's link builder reads the leaf cut");
                Assert(cut < ends.IndexOf("comp.FeedsInto(r)", StringComparison.Ordinal) && cut < ends.IndexOf("r.FreeEnd()", StringComparison.Ordinal),
                    "the cut is read before the relay and before a null end becomes a free Intake/Outflow port");
                Assert(Body(net, "public bool Live(RM_NetLink l)").Contains("RM_Drawbridges.HoseCut(r)"),
                    "a route's link re-checked at transfer time drops the moment the leaf goes up");
            });

            // RAID_PLANK_FIX_SURFACE_HEIGHT_SUNKEN (GPT review FC_pits_superdeep_1.9): a plank between two sunken banks was registered
            // with deckNotches 0, a surface deck
            Case("Drawbridge_raid_plank_between_sunken_banks_lies_at_their_depth", () =>
            {
                string raid = Src("Pits", "Drawbridge", "RM_DrawbridgeRaid.cs");
                string lay = Body(raid, "public static bool TryLay(Pawn p, IntVec3 lip, IntVec3 far)");
                Assert(lay.Contains("deckNotches = RM_SuspensionMath.DeckNotchesFor(depths[0], depths[n], RM_SuspensionSettings.sunkenBridges)"),
                    "can-fail: the plank's record carries the banks' depth, read the way a built bridge reads it");
                string free = Body(raid, "public static bool LineFree(Map map, List<IntVec3> cells, int[] depths)");
                Assert(free.Contains("RM_SuspensionMath.DeckNotchesFor(depths[0], depths[depths.Length - 1], RM_SuspensionSettings.sunkenBridges) < 0"),
                    "a line whose banks no bridge could stand on (sunken, sunken bridges off) is refused before the commit");
                Assert(RM_SuspensionMath.DeckNotchesFor(4, 4, true) == 4 && RM_SuspensionMath.DeckNotchesFor(4, 4, false) < 0
                    && RM_SuspensionMath.DeckNotchesFor(0, 0, false) == 0, "the shared height rule: equal banks, sunken only when allowed");
            });

            Case("Drawbridge_P5_gravship_edge_bridge_collapses_at_launch", () =>
            {
                string g = Src("Pits", "Drawbridge", "RM_DrawbridgeGravship.cs");
                Assert(g.Contains("[HarmonyPatch(typeof(GravshipUtility), nameof(GravshipUtility.GenerateGravship))]") && g.Contains("[HarmonyPrefix]"),
                    "can-fail: runs before the ship's things are gathered");
                string pre = Body(g, "public static void Prefix(Building_GravEngine engine)");
                Assert(pre.Contains("comp.CollapseSpan(d,") && pre.Contains("TouchesShip(r, ship)"), "a bridge touching the ship collapses, riders fall");
                Assert(Body(g, "public static bool TouchesShip(SuspensionBridgeRecord r, HashSet<IntVec3> ship)").Contains("for (int lane = 0; lane < r.width; lane++)"),
                    "every lane and both anchors count");
            });

            Case("Drawbridge_P5_length_by_material_from_settings", () =>
            {
                string db = Src("Pits", "Drawbridge", "RM_Drawbridges.cs");
                string max = Body(db, "public static int MaxLeaf(SuspensionTier t)");
                Assert(max.Contains("RM_DrawbridgeSettings.maxLeafTimber") && max.Contains("RM_DrawbridgeSettings.maxLeafSteel") && max.Contains("default: return 0;"),
                    "can-fail: leaf length is the material's setting; rope and heavy have none");
                string set = Src("Pits", "Drawbridge", "RM_DrawbridgeSettings.cs");
                Assert(set.Contains("public static int maxLeafTimber = 4;") && set.Contains("public static int maxLeafSteel = 8;"), "defaults timber 4, steel 8");
                Assert(Body(db, "public static bool CanBeDrawbridge(SuspensionBridgeRecord r, out string why)").Contains("SplitLeaves(1, r.length - 2, MaxLeaf(r.tier), true) == null"),
                    "a bridge longer than one leaf of its material is refused");
            });

            Case("Drawbridge_P6_gate_never_open_on_a_raised_leaf_locked_only_by_order", () =>
            {
                Assert(RM_DrawbridgeMath.GateOpensFor(false, false, false), "peace, leaf down: a door for its people");
                Assert(!RM_DrawbridgeMath.GateOpensFor(false, true, true) && !RM_DrawbridgeMath.GateOpensFor(true, true, true),
                    "can-fail: never while the leaf is up, even held open");
                Assert(!RM_DrawbridgeMath.GateOpensFor(true, false, false) && RM_DrawbridgeMath.GateOpensFor(true, false, true),
                    "can-fail: locked, it opens for nobody automatically, only by the player's hold-open order");
                string c = Src("Pits", "Drawbridge", "RM_DrawbridgeControl.cs");
                Assert(c.Contains("public class Building_DrawbridgeGate : Building_Door"), "a custom door (R7), not vanilla semantics");
                string open = Body(c, "public override bool PawnCanOpen(Pawn p)");
                int baseRule = open.IndexOf("base.PawnCanOpen(p)");
                Assert(baseRule >= 0 && baseRule < open.IndexOf("GateOpensFor("), "the door's own faction rules first, then the bridge's mode");
                string db = Src("Pits", "Drawbridge", "RM_Drawbridges.cs");
                Assert(Body(db, "private static void Mode(Map map, SuspensionBridgeRecord r, DrawbridgeLeaf l, int now)").Contains("map.reachability?.ClearCache();"),
                    "a lock or unlock re-reads reachability (gates change)");
            });

            Case("Drawbridge_P6_real_build_buttons", () =>
            {
                string d = Src("Pits", "Suspension", "Designator_SuspensionBridge.cs");
                Assert(d.Contains("public class Designator_Drawbridge_Timber : Designator_Drawbridge") && d.Contains("public class Designator_Drawbridge_Steel : Designator_Drawbridge"),
                    "timber and steel drawbridge buttons");
                Assert(!d.Contains("Designator_Drawbridge_Rope") && !d.Contains("Designator_Drawbridge_Heavy"), "can-fail: no rope or heavy drawbridge");
                Assert(d.Contains("if (why == null && Drawbridge && !RM_Drawbridges.MakeDrawbridge(r, HingeBankAtFirst(map, r), out string dwhy))"),
                    "can-fail: the drag is cut into leaves BEFORE it is placed, or refused");
                Assert(Body(d, "public abstract class Designator_Drawbridge : Designator_SuspensionBridge").Contains("RM_DrawbridgeSettings.drawbridgesEnabled"),
                    "the buttons follow \"Drawbridges can be built\"");
                string patch = File.ReadAllText(Path.Combine(Path.GetDirectoryName(RiverSwitchFlipChecks.SrcPath("RM_SpanMath.cs")), "..", "Patches", "Pits", "RM_SuspensionBridges.xml"));
                Assert(patch.Contains("<li>RimMandrake.FlowWorks.Pits.Designator_Drawbridge_Timber</li>") && patch.Contains("<li>RimMandrake.FlowWorks.Pits.Designator_Drawbridge_Steel</li>"),
                    "in the Structure tab");
            });

            Case("Drawbridge_P6_art_contract_paths_with_stand_ins", () =>
            {
                string a = Src("Pits", "Drawbridge", "RM_DrawbridgeArt.cs");
                Assert(DrawbridgeArtPaths.Dir == "Things/Building/FlowWorks/Drawbridge/" && a.Contains("DrawbridgeArtPaths.LeafUp("),
                    "the design doc's contract paths");
                Assert(a.Contains("ContentFinder<Texture2D>.Get(p, false)") && !a.Contains("Get(p, true)"), "can-fail: looked up silently (no red error before install)");
                Assert(a.Contains("\"Things/Building/FlowWorks/SuspensionBridge/RM_SuspensionDeck_\" + Material(t)"), "a stand-in that exists on disk");
                // DRAWBRIDGE_UP_FIX_RAISED_LOOKS_LOWERED: every direction draws the leaf's top (Face), turned by DrawbridgeLeafPose
                Assert(!a.Contains("ViewFor(") && Body(a, "public static void DrawLeafUp(").Contains("LeafView.Face"),
                    "can-fail: the raised leaf shows its painted top in every direction (owner's build spec 2026-11-04)");
                string xml = File.ReadAllText(Path.Combine(Path.GetDirectoryName(RiverSwitchFlipChecks.SrcPath("RM_SpanMath.cs")), "..", "Defs", "Pits", "ThingDefs", "RM_Drawbridge.xml"));
                // every Drawbridge/ texPath a def names is installed: selftest_flowworks_drawbridge_art.py (this staging has no Textures/)
                Assert(!xml.Contains("MinifiedThing") && !xml.Contains("<defName>RM_DrawbridgePlanks"), "the art planks are never an item (answer 1)");
            });

            Case("Drawbridge_Pose_raised_leaf_no_longer_reads_lowered", () =>
            {
                // DRAWBRIDGE_UP_FIX_RAISED_LOOKS_LOWERED (owner 2026-11-03: "The north-south bridge looks as though it's down, yet
                // it says it's up"): the old draw stood a picture of full leaf length up the screen, so a north-running leaf
                // covered 100% of its gap. Holds per the owner's 2026-11-04 build spec.
                Assert(DrawbridgeLeafPose.HoldDegrees(0, -1) == 55 && DrawbridgeLeafPose.HoldDegrees(0, 1) == 85
                    && DrawbridgeLeafPose.HoldDegrees(1, 0) == 75 && DrawbridgeLeafPose.HoldDegrees(-1, 0) == 75, "can-fail: the ruled holds");
                int[][] dirs = { new[] { 0, 1 }, new[] { 0, -1 }, new[] { 1, 0 }, new[] { -1, 0 } };
                foreach (int[] d in dirs)
                {
                    for (int len = 1; len <= 14; len++)
                    {
                        double hold = DrawbridgeLeafPose.AngleDegrees(d[0], d[1], 1.0);
                        Assert(DrawbridgeLeafPose.GapOpen(d[0], d[1], len, hold) >= 0.40, "can-fail: a raised leaf (" + d[0] + "," + d[1] + ") L" + len
                            + " still covers the gap: open " + DrawbridgeLeafPose.GapOpen(d[0], d[1], len, hold));
                        Assert(DrawbridgeLeafPose.TopShows(d[0], d[1], hold), "the hold shows the painted top, never edge-on or the underside");
                        DrawbridgeLeafPose.TipVector(d[0], d[1], len, 0, out double fx, out double fz);
                        Assert(Math.Abs(fx - d[0] * len) < 1e-9 && Math.Abs(fz - d[1] * len) < 1e-9, "can-fail: angle 0 draws the flat deck footprint (no pop)");
                        Assert(DrawbridgeLeafPose.GapOpen(d[0], d[1], len, 0) == 0, "lowered covers the whole gap");
                        double prev = -1;
                        for (int t = 0; t <= 100; t++)
                        {
                            double open = DrawbridgeLeafPose.GapOpen(d[0], d[1], len, DrawbridgeLeafPose.AngleDegrees(d[0], d[1], t / 100.0));
                            Assert(open >= prev - 1e-9, "the gap only opens as the leaf rises (a north-running tip overreaches first: clamped, true geometry)");
                            prev = open;
                        }
                        // true length constant: every cell is one picture slice, root at the hinge, tip at the tip
                        Assert(DrawbridgeLeafPose.SliceFor(0, len) == 0 && (len == 1 || DrawbridgeLeafPose.SliceFor(len - 1, len) == DrawbridgeLeafPose.Slices - 1),
                            "root slice at the hinge, tip slice at the tip");
                        for (int i = 0; i < len; i++)
                        {
                            int sl = DrawbridgeLeafPose.SliceFor(i, len);
                            Assert(sl >= 0 && sl < DrawbridgeLeafPose.Slices && (i == 0 || i == len - 1 || (sl != 0 && sl != DrawbridgeLeafPose.Slices - 1)),
                                "a middle cell repeats a middle slice");
                        }
                    }
                }
                Assert(DrawbridgeLeafPose.AngleDegrees(0, 1, 2.0) == 85 && DrawbridgeLeafPose.AngleDegrees(0, 1, -1.0) == 0, "rise clamps");
                Assert(!DrawbridgeLeafPose.TopShows(0, -1, 70), "can-fail: south-running past edge-on (63.43) would show the underside");
            });

            // RIMMANDRAKE_PRUNE_FLOWWORKS_DRAWBRIDGE_TO_HIS_NOV_THIRD_RULINGS: his 2026-11-03 rulings on the lines and the frame, over
            // every direction, both ends a leaf may hinge at, widths 1-4, lengths 1-8, both winch sides (no material: one path)
            Case("Drawbridge_Frame_near_lines_taut_far_side_bare_doorway_clear", () =>
            {
                foreach (int[] d in new[] { new[] { 0, 1 }, new[] { 0, -1 }, new[] { 1, 0 }, new[] { -1, 0 } })
                {
                    foreach (int turn in new[] { -1, 1 })
                    {
                        int fx = d[0], fz = d[1], sx = turn * fz, sz = -turn * fx;
                        double hold = DrawbridgeLeafPose.HoldDegrees(fx, fz);
                        for (int w = 1; w <= 4; w++)
                        {
                            bool face = DrawbridgeFrameMath.Doorway(fx, fz, sx, sz, w, out double x0, out double z0, out double x1, out double z1);
                            Assert(face == (fx == 0) && (!face || (x1 - x0 >= w - 0.05 && z1 - z0 >= 0.8)), "the doorway is as wide as its lanes");
                            for (int len = 1; len <= 8; len++)
                            {
                                foreach (int ws in new[] { -1, 1 })
                                {
                                    DrawbridgeFrameMath.P drum = DrawbridgeFrameMath.At(fx, fz, sx, sz, -0.5, ws * (w / 2.0 + 0.5), DrawbridgeFrameMath.DrumZ);
                                    foreach (int sgn in new[] { -1, 1 })
                                    {
                                        string why = TautFault(DrawbridgeFrameMath.NearLine(fx, fz, sx, sz, w, len, sgn, hold, ws, drum),
                                            fx, fz, sx, sz, w, len, sgn, hold, drum, face, x0, z0, x1, z1);
                                        Assert(why == null, "near line " + fx + "," + fz + " w" + w + " L" + len + " side " + sgn + ": " + why);
                                        Assert(!DrawbridgeFrameMath.Hitch(fx, fz, sx, sz, w, len, sgn, hold, out _, out _), "at the hold the far bank draws no line");
                                        Assert(DrawbridgeFrameMath.Hitch(fx, fz, sx, sz, w, len, sgn, 0, out _, out _), "lowered, the tip is hitched to its mooring post");
                                    }
                                }
                            }
                        }
                    }
                }
                // can-fail: a slack line (it stops short of the winch), and one through the doorway
                DrawbridgeFrameMath.P dr = DrawbridgeFrameMath.At(0, 1, 1, 0, -0.5, 1.0, DrawbridgeFrameMath.DrumZ);
                List<DrawbridgeFrameMath.P> slack = DrawbridgeFrameMath.NearLine(0, 1, 1, 0, 1, 4, 1, 85, 1, dr);
                slack.RemoveAt(slack.Count - 1);
                DrawbridgeFrameMath.Doorway(0, 1, 1, 0, 1, out double a0, out double b0, out double a1, out double b1);
                Assert(TautFault(slack, 0, 1, 1, 0, 1, 4, 1, 85, dr, true, a0, b0, a1, b1) != null, "can-fail: a line that stops short of the winch is refused");
                List<DrawbridgeFrameMath.P> cross = DrawbridgeFrameMath.NearLine(0, 1, 1, 0, 1, 4, -1, 85, 1, dr);
                cross.RemoveAt(2);
                Assert(TautFault(cross, 0, 1, 1, 0, 1, 4, -1, 85, dr, true, a0, b0, a1, b1) != null, "can-fail: a line across the doorway is refused");
            });

            Case("Drawbridge_Frame_wired_at_the_draw_sites", () =>
            {
                string a = Src("Pits", "Drawbridge", "RM_DrawbridgeArt.cs");
                string d = Src("Pits", "Suspension", "Building_SuspensionDeck.cs");
                string print = Body(d.Substring(d.IndexOf("public class Building_SuspensionAnchor")), "public override void Print(SectionLayer layer)");
                Assert(print.IndexOf("RM_DrawbridgeArt.PrintDrawbridgeEnd(layer, this)") > 0
                    && print.IndexOf("RM_DrawbridgeArt.PrintDrawbridgeEnd(layer, this)") < print.IndexOf("RM_DrawbridgeArt.AnchorPrintFor(this)"),
                    "can-fail: a drawbridge's anchor prints its frame or mooring before any rope or suspension tower, on both materials");
                Assert(Body(a, "public static void DrawLeaves(Map map, IReadOnlyList<SuspensionBridgeRecord> bridges)").Contains("DrawLines(map, r, l);"), "the lines are drawn each frame");
                Assert(Body(d, "public override void Print(SectionLayer layer)").Contains("RM_DrawbridgeArt.PrintLeafDeck(layer, this, Record)"), "the lowered leaf prints the raised leaf's picture");
                Assert(Body(d.Substring(d.IndexOf("public class Building_SuspensionRailing")), "public override void Print(SectionLayer layer)").Contains("RM_Drawbridges.RaisedAt(map, Position)"),
                    "a raised leaf's railing does not hang in the gap");
            });

            // His walk of 2026-12-12: "Weird cable attachment angles when the bridge is down to the grounding pegs"; "More thought
            // needs to be given to where the drawn rope or cables or chains actually connect to the winch." Swept over every winch
            // picture a drawbridge can draw, every direction, both hinge ends, widths 1-4, lengths 1-8, both winch sides, both line
            // sides, lowered, part way and at the hold.
            Case("Drawbridge_Ends_drum_pulley_ring_every_look_facing_and_state", () =>
            {
                var pictures = new[] { "Timber", "Timber_Scrapper", "Timber_Industrial", "Timber_Modern", "Timber_Futuristic", "Steel", "Steel_Futuristic", "Steel_Industrial", "Steel_Modern" };
                double worstBend = 0, oldBend = 0;
                int n = 0;
                foreach (string pic in pictures)
                {
                    foreach (int[] d in new[] { new[] { 0, 1 }, new[] { 0, -1 }, new[] { 1, 0 }, new[] { -1, 0 } })
                    {
                        int fx = d[0], fz = d[1], rot = fz == 1 ? 0 : fx == 1 ? 1 : fz == -1 ? 2 : 3;
                        Assert(DrawbridgeWinchDrums.TryGet(pic, rot, out DrawbridgeWinchDrums.Drum drum, out bool flip), "a measured drum: " + pic + " rot " + rot);
                        Assert(flip == (rot == 3), "west is east mirrored");
                        foreach (int turn in new[] { -1, 1 })
                        {
                            int sx = turn * fz, sz = -turn * fx;
                            double hold = DrawbridgeLeafPose.HoldDegrees(fx, fz);
                            for (int w = 1; w <= 4; w++)
                            {
                                for (int len = 1; len <= 8; len++)
                                {
                                    foreach (int ws in new[] { -1, 1 })
                                    {
                                        DrawbridgeFrameMath.P centre = DrawbridgeFrameMath.At(fx, fz, sx, sz, -0.5, ws * (w / 2.0 + 0.5), 0);
                                        DrawbridgeFrameMath.P pulley = DrawbridgeFrameMath.Sheave(fx, fz, sx, sz, w, ws);
                                        DrawbridgeFrameMath.P a = DrawbridgeWinchDrums.Anchor(drum, flip, centre, pulley);
                                        DrawbridgeFrameMath.P c = DrawbridgeWinchDrums.Centre(drum, flip, centre);
                                        double r = drum.R * DrawbridgeWinchDrums.DrawSize;
                                        if (drum.FixedAnchor)
                                        {
                                            DrawbridgeFrameMath.P expected = new DrawbridgeFrameMath.P {
                                                X = centre.X + (flip ? -1 : 1) * (drum.AttachU - 0.5) * DrawbridgeWinchDrums.DrawSize,
                                                Z = centre.Z + (drum.AttachV - 0.5) * DrawbridgeWinchDrums.DrawSize };
                                            Assert(Dist(a, expected) < 1e-9, "the line meets the measured visible surface, mirrored with the picture: " + pic);
                                        }
                                        else
                                        {
                                            Assert(Math.Abs(Dist(a, c) - r) < 1e-6, "the line meets the clear drum rim: " + pic);
                                            if (drum.EndOn && Dist(pulley, c) > r)
                                            {
                                                double dot = (a.X - c.X) * (pulley.X - a.X) + (a.Z - c.Z) * (pulley.Z - a.Z);
                                                Assert(Math.Abs(dot) < 1e-6, "an end-on drum lets the line leave tangentially: " + pic + " rot " + rot);
                                                Assert(a.Z >= c.Z - 1e-6 || pulley.Z < c.Z, "it leaves over the top");
                                            }
                                            else Assert(Math.Abs(a.X - c.X) < 1e-9 && a.Z > c.Z, "a drum seen across its axis gives the line its top");
                                        }
                                        foreach (double deg in new[] { 0.0, hold / 2, hold })
                                        {
                                            foreach (int sgn in new[] { -1, 1 })
                                            {
                                                List<DrawbridgeFrameMath.P> line = DrawbridgeFrameMath.NearLine(fx, fz, sx, sz, w, len, sgn, deg, ws, a);
                                                DrawbridgeFrameMath.P last = line[line.Count - 1], before = line[line.Count - 2];
                                                Assert(Dist(last, a) < 1e-9 && Dist(before, pulley) < 1e-9, "can-fail: the line runs pulley to drum and ends on the drum");
                                                Assert(Dist(line[1], DrawbridgeFrameMath.Sheave(fx, fz, sx, sz, w, sgn)) < 1e-9, "it passes its own pulley");
                                                n++;
                                            }
                                        }
                                    }
                                    foreach (int sgn in new[] { -1, 1 })
                                    {
                                        DrawbridgeFrameMath.P eye = DrawbridgeFrameMath.Eye(fx, fz, sx, sz, w, len, sgn, 0), sheave = DrawbridgeFrameMath.Sheave(fx, fz, sx, sz, w, sgn);
                                        Assert(DrawbridgeFrameMath.Hitch(fx, fz, sx, sz, w, len, sgn, 0, out DrawbridgeFrameMath.P ring, out DrawbridgeFrameMath.P tip), "lowered: hitched");
                                        Assert(Dist(tip, eye) < 1e-9 && Math.Abs(Dist(ring, eye) - DrawbridgeFrameMath.MoorU) < 1e-9, "the hitch runs from the ring to the tip's eye");
                                        worstBend = Math.Max(worstBend, Bend(sheave, eye, ring));
                                        DrawbridgeFrameMath.P old = DrawbridgeFrameMath.At(fx, fz, sx, sz, len + DrawbridgeFrameMath.MoorU, sgn * (w / 2.0 - 0.1), 0.12);
                                        oldBend = Math.Max(oldBend, Bend(sheave, eye, old));
                                        Assert(!DrawbridgeFrameMath.Hitch(fx, fz, sx, sz, w, len, sgn, hold, out _, out _), "at the hold the far bank draws no line");
                                        foreach (string peg in new[] { "Timber", "Scrapper", "Industrial", "Modern", "Futuristic" })
                                        {
                                            DrawbridgeArtPaths.FrameArt pegArt = DrawbridgeArtPaths.Frame(peg == "Timber" ? SuspensionTier.Timber : SuspensionTier.Steel, peg);
                                            double up = pegArt.RingUp;
                                            DrawbridgeFrameMath.P foot = DrawbridgeFrameMath.PegFoot(ring, up);
                                            Assert(Math.Abs(foot.X - ring.X) < 1e-9 && Math.Abs(ring.Z - foot.Z - up) < 1e-9, "the peg canvas stands under its measured ring");
                                        }
                                    }
                                }
                            }
                        }
                    }
                }
                Assert(worstBend < 0.01, "can-fail: lowered, the line runs pulley, tip, peg with no bend (worst " + worstBend.ToString("0.00000") + " deg)");
                Assert(oldBend > 5, "can-fail: the peg point before his walk bent the line (worst " + oldBend.ToString("0.0") + " deg), so this sweep can see a bend");
                Assert(n > 10000, "the sweep ran (" + n + " lines)");
            });

            Case("Drawbridge_Ends_styled_peg_rings_use_the_measured_pixels", () =>
            {
                // The new files are whole 256x384 peg pictures, not suspension-anchor crops.
                var points = new[] { ("Timber", 128.0, 183.0), ("Scrapper", 125.0, 192.0),
                    ("Industrial", 128.0, 177.0), ("Modern", 128.0, 182.0), ("Futuristic", 128.0, 164.0) };
                var rightField = typeof(DrawbridgeArtPaths.FrameArt).GetField("RingRight");
                foreach (var point in points)
                {
                    bool timber = point.Item1 == "Timber";
                    DrawbridgeArtPaths.FrameArt art = DrawbridgeArtPaths.Frame(timber ? SuspensionTier.Timber : SuspensionTier.Steel, timber ? "Modern" : point.Item1);
                    Assert(art.Moor.Path == DrawbridgeArtPaths.Dir + "RM_DrawbridgePeg_" + point.Item1,
                        "the far bank uses its own material/style ring peg: " + point.Item1);
                    Assert(Math.Abs(art.MoorW - 0.225) < 1e-6 && Math.Abs(art.MoorH - 0.3375) < 1e-6,
                        "the whole peg canvas has uniform scale");
                    Assert(art.Moor.U0 == 0 && art.Moor.V0 == 0 && art.Moor.U1 == 1 && art.Moor.V1 == 1,
                        "the full dedicated peg picture is drawn");
                    Assert(rightField != null, "the off-centre Scrapper ring needs a horizontal print offset");
                    double right = Convert.ToDouble(rightField.GetValue(art));
                    double ringUp = (1 - point.Item3 / 384) * 0.3375;
                    double ringRight = (point.Item2 / 256 - 0.5) * 0.225;
                    Assert(Math.Abs(art.RingUp - ringUp) < 1e-6 && Math.Abs(right - ringRight) < 1e-6,
                        "the peg print uses its measured ring, including horizontal offset: " + point.Item1);
                    foreach (var ring in new[] { new DrawbridgeFrameMath.P { X = -3, Z = 7 }, new DrawbridgeFrameMath.P { X = 12, Z = -4 } })
                    {
                        DrawbridgeFrameMath.P foot = DrawbridgeFrameMath.PegFoot(ring, art.RingUp);
                        double centreX = foot.X - right, centreZ = foot.Z + art.MoorH / 2;
                        Assert(Math.Abs(centreX + ringRight - ring.X) < 1e-6
                            && Math.Abs(centreZ + (0.5 - point.Item3 / 384) * art.MoorH - ring.Z) < 1e-6,
                            "the painted ring lands exactly on the line endpoint");
                    }
                }
                Assert(DrawbridgeArtPaths.Frame(SuspensionTier.Steel, null).Moor.Path.EndsWith("RM_DrawbridgePeg_Industrial"),
                    "unstyled steel uses the steel Industrial peg");
            });

            Case("Drawbridge_Ends_every_winch_picture_has_its_drum_inside_the_picture", () =>
            {
                var seen = new HashSet<string>();
                foreach (SuspensionTier t in new[] { SuspensionTier.Timber, SuspensionTier.Steel })
                {
                    foreach (string look in new string[] { null }.Concat(DrawbridgeArtPaths.Looks))
                    {
                        string[] cands = DrawbridgeArtPaths.Winch(t, look);
                        bool any = false;
                        foreach (string path in cands)
                        {
                            string pic = DrawbridgeWinchDrums.PictureOf(path);
                            Assert(pic != null, "the picture name reads from " + path);
                            if (DrawbridgeWinchDrums.Table.ContainsKey(pic + "/south"))
                            {
                                any = true;
                                seen.Add(pic);
                            }
                        }
                        Assert(any, "can-fail: " + t + " look " + (look ?? "none") + " has a measured drum among its pictures");
                    }
                }
                foreach (var kv in DrawbridgeWinchDrums.Table)
                {
                    DrawbridgeWinchDrums.Drum dr = kv.Value;
                    Assert(dr.R > 0.05 && dr.U - dr.R >= 0 && dr.U + dr.R <= 1 && dr.V - dr.R >= 0 && dr.V + dr.R <= 1, "the drum lies inside its picture: " + kv.Key);
                    Assert(!dr.FixedAnchor || (dr.AttachU >= 0 && dr.AttachU <= 1 && dr.AttachV >= 0 && dr.AttachV <= 1), "the explicit contact lies inside its picture: " + kv.Key);
                    Assert(dr.EndOn == kv.Key.EndsWith("/east"), "the side picture shows the drum end on: " + kv.Key);
                    string pic = kv.Key.Substring(0, kv.Key.IndexOf('/'));
                    foreach (string facing in new[] { "south", "north", "east" })
                    {
                        Assert(DrawbridgeWinchDrums.Table.ContainsKey(pic + "/" + facing), "every facing measured: " + pic + "/" + facing);
                    }
                }
                Assert(DrawbridgeWinchDrums.PictureOf("Things/Building/FlowWorks/Drawbridge/RM_DrawbridgeWinch_Steel_Modern") == "Steel_Modern"
                    && DrawbridgeWinchDrums.PictureOf("Things/Other/Thing") == null && DrawbridgeWinchDrums.PictureOf(null) == null, "picture names");
                Assert(!DrawbridgeWinchDrums.TryGet("Nope", 0, out _, out _), "can-fail: an unmeasured picture has no drum (the art falls back to DrumZ)");
                string art = Src("Pits", "Drawbridge", "RM_DrawbridgeArt.cs");
                Assert(Body(art, "public static void DrawLines(").Contains("DrumAnchor(w,") && Body(art, "public static DrawbridgeFrameMath.P DrumAnchor(").Contains("DrawbridgeWinchDrums.Anchor(d, flip, centre, pulley)"),
                    "can-fail: the drawn line ends at the drum of the picture shown");
                Assert(art.Contains("DrawbridgeFrameMath.PegFoot(DrawbridgeFrameMath.Ring(") && art.Contains("(float)p.X - art.RingRight"), "the peg is printed with both offsets of its measured ring");
            });

            // DRAWBRIDGE_BUTTON_FIX_CLICK_SEEMS_DEAD (owner 2026-11-03: "When I clicked on a button to raise/lower it, nothing happened";
            // test pilot 16eff7aa52: the order was taken and waited, unseen, for a colonist 50 cells away)
            Case("Drawbridge_Order_shows_itself_and_its_worker_until_done", () =>
            {
                string S(bool held, bool target, int prog, string who, bool at, bool winch, bool power, bool any)
                    => RM_DrawbridgeMath.OrderStatus(held, target, prog, 960, winch, power, who, at, any);
                Assert(S(false, false, 0, null, false, true, false, true) == null, "a leaf at rest says nothing");
                Assert(S(false, false, 960, "Nel", false, true, false, true) == "Lowering 0%: Nel is on the way to the winch", "the owner's case: who is coming");
                Assert(S(false, true, 0, null, false, true, false, true) == "Raising 0%: waiting for a colonist at the winch", "nobody yet");
                Assert(S(false, true, 0, null, false, true, false, false) == "Raising 0%: no colonist here can do basic work", "nobody ever");
                Assert(S(false, true, 0, null, false, false, false, true) == "Raising 0%: stopped, there is no winch house", "no winch");
                Assert(S(false, true, 480, "Nel", true, true, false, true) == "Raising 50%: Nel is at the winch", "a hand on it, until it is done");
                Assert(S(false, false, 480, null, false, true, true, true) == "Lowering 50%", "can-fail: a powered leaf needs nobody, any material");
                Assert(S(true, true, 480, "Nel", true, true, true, true) == "Raising 50%: held where it is", "can-fail: held, it says so before anything else");
                Assert(S(false, true, 960, null, false, true, false, true) == null, "done: nothing left to show");
                string db = Src("Pits", "Drawbridge", "RM_Drawbridges.cs");
                Assert(Body(db, "public static string InspectLine(").Contains("OrderStatusLine(map, r, l)")
                    && Body(db, "public static string InspectLine(").Contains("RM_DrawbridgeMath.PowerLine("), "can-fail: the readout names the move, its worker and the power rule");
                Assert(Body(db, "public static void OrderByClick(").Contains("Messages.Message("), "can-fail: a click answers at once");
                Assert(Body(Src("Pits", "Drawbridge", "RM_DrawbridgeArt.cs"), "public static void DrawLeaves(Map map, IReadOnlyList<SuspensionBridgeRecord> bridges)").Contains("DrawOrderMark(map, r, l);"),
                    "can-fail: the leaf itself shows that it waits for hands until it is done");

                // With the drive disabled, an order on a lowered leaf must never start work.
                const string off = "if (!RM_DrawbridgeSettings.drawbridgesEnabled)";
                string order = Body(db, "public static void Order(");
                int refuse = order.IndexOf("!RM_DrawbridgeSettings.drawbridgesEnabled", StringComparison.Ordinal);
                Assert(refuse >= 0 && refuse < order.IndexOf("l.targetRaised = raise;", StringComparison.Ordinal),
                    "an order is refused with drawbridges disabled, so a colonist never takes work the drive cannot finish");
                string control = Src("Pits", "Drawbridge", "RM_DrawbridgeControl.cs");
                Assert(Body(Body(control, "public static bool NeedsHands("), off).Contains("return false;"),
                    "no work is offered while disabled, even before the next bridge tick");
                string driver = control.Substring(control.IndexOf("public class JobDriver_WorkDrawbridge", StringComparison.Ordinal));
                Assert(Body(driver, "protected override IEnumerable<Toil> MakeNewToils()").Contains("this.FailOn(() => !RM_DrawbridgeSettings.drawbridgesEnabled);"),
                    "queued or active work is refused during travel and at the winch");
            });


            // His walk of 2026-12-12: "There should be a single order clickable anywhere on the bridge: Raise (if lowered) or Lower (if
            // raised)... If the bridge is in the process of raising or lowering, clicking the Raise/Lower button again reverses the motion."
            Case("Drawbridge_OneOrder_raise_or_lower_reverses_anywhere_on_the_bridge", () =>
            {
                Assert(RM_DrawbridgeMath.OneOrderRaises(false) && !RM_DrawbridgeMath.OneOrderRaises(true), "lowered or lowering: Raise; raised or raising: Lower");
                Assert(RM_DrawbridgeMath.OrderLabel(true) == "Raise" && RM_DrawbridgeMath.OrderLabel(false) == "Lower", "the two labels");
                // a click while moving: target flips, so the second click reverses and its label names the new direction
                bool target = false;
                target = RM_DrawbridgeMath.OneOrderRaises(target);   // click 1 on a lowered leaf: raising
                Assert(target && RM_DrawbridgeMath.OrderLabel(RM_DrawbridgeMath.OneOrderRaises(target)) == "Lower", "raising: the button offers Lower");
                target = RM_DrawbridgeMath.OneOrderRaises(target);   // click 2 mid-raise: lowering
                Assert(!target && RM_DrawbridgeMath.OrderLabel(RM_DrawbridgeMath.OneOrderRaises(target)) == "Raise", "can-fail: a second click reverses the motion");
                Assert(RM_DrawbridgeMath.Step(480, target, 960, 5) == 475, "it turns back from where it is");
                Assert(RM_DrawbridgeMath.MigrateOrder(RM_DrawbridgeMath.OrderRaise, false) && !RM_DrawbridgeMath.MigrateOrder(RM_DrawbridgeMath.OrderLower, true)
                    && RM_DrawbridgeMath.MigrateOrder(RM_DrawbridgeMath.OrderNone, true) && !RM_DrawbridgeMath.MigrateOrder(RM_DrawbridgeMath.OrderNone, false),
                    "a save with an order waiting loads with that order as its target");
                string db = Src("Pits", "Drawbridge", "RM_Drawbridges.cs");
                string giz = Body(db, "public static IEnumerable<Gizmo> Gizmos(");
                Assert(giz.Split(new[] { "new Command_Action" }, StringSplitOptions.None).Length == 2 && giz.Split(new[] { "new Command_Toggle" }, StringSplitOptions.None).Length == 2,
                    "can-fail: one order and one Hold (the winch house's placement comes from WinchGizmo)");
                Assert(giz.Contains("defaultLabel = RM_DrawbridgeMath.OrderLabel(raise)") && giz.Contains("RM_DrawbridgeMath.OneOrderRaises(l.targetRaised)")
                    && giz.Contains("action = () => OrderByClick(map, r, l)"), "the one order's label and action");
                foreach (string gone in new[] { "Hold raised", "Raise drawbridge", "Lower drawbridge", "Raise ordered", "Lower ordered", "OrderPointless", "OrderButton" })
                {
                    Assert(!db.Contains(gone), "can-fail: the old button or label is gone: " + gone);
                }
                Assert(Body(db, "public static void OrderByClick(").Contains("Order(map, r, l, RM_DrawbridgeMath.OneOrderRaises(l.targetRaised));"), "the click sends the other way");
                string order = Body(db, "public static void Order(");
                Assert(order.Contains("l.targetRaised = raise;") && !order.Contains("pendingOrder"), "the order sets the target at once (no waiting order)");
                // anywhere on the bridge: its deck, its frame (the anchors) and its winch house
                string deck = Src("Pits", "Suspension", "Building_SuspensionDeck.cs");
                string deckGiz = Body(deck.Substring(deck.IndexOf("public class Building_SuspensionDeck")), "public override IEnumerable<Gizmo> GetGizmos()");
                Assert(deckGiz.Contains("RM_Drawbridges.DeckGizmos(Map, Record, Position)") && deckGiz.Contains("RM_MapComponent_SuspensionBridges.RailingGizmo(Map, Record)"),
                    "the deck: the order, Hold and the Railings switch");
                string anchorGiz = Body(deck.Substring(deck.IndexOf("public class Building_SuspensionAnchor")), "public override IEnumerable<Gizmo> GetGizmos()");
                Assert(anchorGiz.Contains("RM_Drawbridges.AnchorGizmos(Map, b?.RecordAt(Position), Position)"), "can-fail: the frame carries the order too");
                Assert(Body(db, "public static IEnumerable<Gizmo> AnchorGizmos(").Contains("Gizmos(map, r, near)"), "the frame's leaf");
                Assert(Body(Src("Pits", "Drawbridge", "RM_DrawbridgeControl.cs"), "public override IEnumerable<Gizmo> GetGizmos()").Contains("RM_Drawbridges.Gizmos(Map, r, l)"), "the winch house");
            });

            // His walk of 2026-12-12: "The Hold toggle should literally freeze the bridge where it is, whether raised, lowered, or
            // in-between and not allow anyone to raise or lower it until the toggle is released."
            Case("Drawbridge_Hold_freezes_where_it_is_until_released", () =>
            {
                Assert(RM_DrawbridgeMath.OrderRefusal(true, true, true) == "Held" && RM_DrawbridgeMath.HeldReason == "Held", "can-fail: held, the order shows disabled: Held");
                Assert(RM_DrawbridgeMath.OrderRefusal(true, false, true) == null, "free: the order is live");
                Assert(RM_DrawbridgeMath.OrderRefusal(false, true, true) == "Drawbridges are disabled.", "settings off comes first");
                foreach (bool power in new[] { true, false })
                {
                    foreach (bool worked in new[] { true, false })
                    {
                        Assert(!RM_DrawbridgeMath.DriveMoves(true, true, power, worked), "can-fail: held: the drive never moves it (power " + power + ", worked " + worked + ")");
                    }
                    Assert(!RM_DrawbridgeMath.NeedsWorker(true, true, power, false), "held: no worker job");
                }
                Assert(RM_DrawbridgeMath.StateLine(480, true, 960, true) == "raising 50% (held)", "the readout says it is held");
                string db = Src("Pits", "Drawbridge", "RM_Drawbridges.cs");
                Assert(Body(db, "public static void Order(").Contains("|| l.held)"), "can-fail: an order on a held leaf does nothing");
                string mode = Body(db, "private static void Mode(Map map, SuspensionBridgeRecord r, DrawbridgeLeaf l, int now)");
                int heldAt = mode.IndexOf("if (l.held)", StringComparison.Ordinal);
                Assert(heldAt > 0 && heldAt < mode.IndexOf("ShouldCancelAutoLower", StringComparison.Ordinal) && heldAt < mode.IndexOf("ShouldAutoLower(", StringComparison.Ordinal),
                    "can-fail: no automatic rule (peace lowering, a lock) changes a held leaf's target");
                string tick = Body(db, "public static void Tick(RM_MapComponent_SuspensionBridges comp, int now)");
                int skip = tick.IndexOf("if (l.held) { continue;", StringComparison.Ordinal);
                Assert(skip > 0 && skip < tick.IndexOf("RM_DrawbridgeMath.Step(", StringComparison.Ordinal), "the tick skips a held leaf before any step");
                string giz = Body(db, "public static IEnumerable<Gizmo> Gizmos(");
                Assert(giz.Contains("defaultLabel = \"Hold\"") && giz.Contains("isActive = () => l.held") && giz.Contains("toggleAction = () => l.held = !l.held"), "one toggle, Hold");
                Assert(giz.Contains("RM_DrawbridgeMath.OrderRefusal(RM_DrawbridgeSettings.drawbridgesEnabled, l.held, HasWinch(l))") && giz.Contains("order.Disable(refused)"),
                    "the order button greys with the reason");
                Assert(db.Contains("Scribe_Values.Look(ref held, \"held\""), "Hold is saved");
                string driver = Src("Pits", "Drawbridge", "RM_DrawbridgeControl.cs");
                Assert(driver.Contains("!WorkGiver_Drawbridge.NeedsHands(r, l, out bool want)"), "a colonist at the winch stops when Hold goes on (NeedsHands reads held)");
            });

            // His walk of 2026-12-12: "The DEV: raise leaf 1 doesn't seem to do anything." It set a target that nothing moved; removed.
            Case("Drawbridge_Dev_raise_leaf_gizmo_gone", () =>
            {
                string db = Src("Pits", "Drawbridge", "RM_Drawbridges.cs");
                string dev = Body(db, "public static IEnumerable<Gizmo> DevGizmos(");
                Assert(!dev.Contains("raise leaf") && !dev.Contains("lower leaf") && !db.Contains("\"DEV: \" + (l.targetRaised"), "can-fail: no DEV raise/lower leaf");
                Assert(dev.Contains("\"DEV: make drawbridge\""), "the make tool stays");
            });

            // DRAWBRIDGE_LOWER_FIX_LIFTS_OCCUPANTS_BENEATH: a raider swimming the moat under a raised leaf was promoted onto the deck
            Case("Drawbridge_Lower_leaves_whoever_is_beneath_beneath", () =>
            {
                string apply = Body(Src("Pits", "Drawbridge", "RM_Drawbridges.cs"), "public static void Apply(Map map, SuspensionBridgeRecord r, DrawbridgeLeaf l)");
                int flip = apply.IndexOf("d.leafRaised = up;"), settle = apply.IndexOf("SettleUnder(d)");
                Assert(flip > 0 && settle > flip && apply.Substring(flip, settle - flip).Contains("if (!up)"), "can-fail: a square that becomes ground again settles its occupants under it");
                string comp = Src("Pits", "Suspension", "RM_MapComponent_SuspensionBridges.cs");
                Assert(Body(comp, "public void Notify_DeckBuilt(Building_SuspensionDeck d)").Contains("SettleUnder(d);"), "the rule a newly built deck uses, not a second copy");
                string s = Body(comp, "public void SettleUnder(Building_SuspensionDeck d)");
                Assert(s.Contains("SetBand(p, true)") && s.Contains("!p.Flying") && s.Contains("FloorBandPassesUnder"), "walkers below join the floor band; flyers and shallow holes do not");
            });

            // TIMBER_WINCH_FIX_POWERS_STEEL_BRIDGE, after his power rule of 2026-12-12: power comes from any winch; a winch still
            // takes only a leaf of its own material (a steel leaf is never linked to a timber winch).
            Case("Drawbridge_Timber_winch_never_links_a_steel_leaf", () =>
            {
                RM_DrawbridgeMath.WinchCandidate other = new RM_DrawbridgeMath.WinchCandidate { Beside = true, Current = true, OtherMaterial = true };
                Assert(RM_DrawbridgeMath.PickWinchLeaf(new[] { other }) == -1, "can-fail: a winch takes no leaf of another material");
                Assert(RM_DrawbridgeMath.PickWinchLeaf(new[] { other, new RM_DrawbridgeMath.WinchCandidate { Beside = true, Current = true } }) == 1, "it takes the leaf of its own");
                string db = Src("Pits", "Drawbridge", "RM_Drawbridges.cs");
                Assert(Body(db, "public static void LinkWinch(").Contains("OtherMaterial = w.Tier != r.tier,"), "the link reads both materials");
                Assert(!Src("Pits", "Drawbridge", "RM_DrawbridgeControl.cs").Contains("PowersTier"), "can-fail: no material gate on power any more");
            });

            Case("Drawbridge_Looks_paths_look_first_then_material", () =>
            {
                // REPAIRED 2026-12-05 for the 0.2.0 bar drawbridge_clean_shores_and_looks: this case pinned the card of 2026-10-22
                // ("Material picks win", material first, look second); the owner's later words replace it (README "The steel
                // drawbridge draws its look": "All option A's shown for each 4 styles approved and preferred"; "The timber bridge
                // has no look choice"). The exact file names it pins are unchanged; only the order and timber's look are new.
                string D = DrawbridgeArtPaths.Dir;
                foreach (string look in DrawbridgeArtPaths.Looks)
                {
                    // steel: the look's picture first, the material's as its stand-in
                    string[] leaf = DrawbridgeArtPaths.LeafUp(SuspensionTier.Steel, look, "Face");
                    Assert(leaf.Length == 2 && leaf[0] == D + "RM_DrawbridgeLeafUp_Face_" + look && leaf[1] == D + "RM_DrawbridgeLeafUp_Steel_Face",
                        "can-fail: steel leaf look first, then material: " + string.Join(",", leaf));
                    Assert(DrawbridgeArtPaths.Planks(SuspensionTier.Steel, look)[0] == D + "RM_DrawbridgePlanks_" + look
                        && DrawbridgeArtPaths.Planks(SuspensionTier.Steel, look)[1] == D + "RM_DrawbridgePlanks_Steel", "can-fail: steel planks look first, then material");
                    string[] winch = DrawbridgeArtPaths.Winch(SuspensionTier.Steel, look);
                    Assert(winch.Length == 3 && winch[0] == D + "RM_DrawbridgeWinch_Steel_" + look && winch[1] == D + "RM_DrawbridgeWinch_Timber_" + look
                        && winch[2] == D + "RM_DrawbridgeWinch_Steel",
                        "can-fail: steel winch: the look's steel winch, else its rope winch (Scrapper hauls with rope), else the material's: " + string.Join(",", winch));
                    Assert(DrawbridgeArtPaths.Gate(SuspensionTier.Steel, look, false)[0] == D + "RM_DrawbridgeGate_Closed_" + look
                        && DrawbridgeArtPaths.Gate(SuspensionTier.Steel, look, false)[1] == D + "RM_DrawbridgeGate_Steel_Closed"
                        && DrawbridgeArtPaths.Gate(SuspensionTier.Steel, look, true)[0] == D + "RM_DrawbridgeGate_Open_" + look, "can-fail: steel gate look then material");
                    // timber: its own look only, whatever look its bridge record carries
                    Assert(DrawbridgeArtPaths.LeafUp(SuspensionTier.Timber, look, "Face").SequenceEqual(new[] { D + "RM_DrawbridgeLeafUp_Timber_Face" })
                        && DrawbridgeArtPaths.Planks(SuspensionTier.Timber, look).SequenceEqual(new[] { D + "RM_DrawbridgePlanks_Timber" })
                        && DrawbridgeArtPaths.Winch(SuspensionTier.Timber, look).SequenceEqual(new[] { D + "RM_DrawbridgeWinch_Timber" })
                        && DrawbridgeArtPaths.Gate(SuspensionTier.Timber, look, false).SequenceEqual(new[] { D + "RM_DrawbridgeGate_Timber_Closed" })
                        && DrawbridgeArtPaths.Gate(SuspensionTier.Timber, look, true).SequenceEqual(new[] { D + "RM_DrawbridgeGate_Timber_Open" }),
                        "can-fail: a timber drawbridge asks only its material's pictures");
                }
                foreach (SuspensionTier t in new[] { SuspensionTier.Timber, SuspensionTier.Steel })
                {
                    Assert(DrawbridgeArtPaths.LeafUp(t, null, "Edge").Length == 1, "no looks loaded: the material's picture only");
                }
                Assert(DrawbridgeArtPaths.GateFacing(false) == "_south" && DrawbridgeArtPaths.GateFacing(true) == "_east",
                    "a door turned North (east-west wall) shows its face (north reuses south); turned East, its edge");
            });

            Case("Drawbridge_Looks_raid_plank_pieces", () =>
            {
                // record: lip 0, planks 1..length-2, far bank length-1
                Assert(DrawbridgeArtPaths.PieceAt(0, 6) == DrawbridgeArtPaths.RaidPlankPiece.None && DrawbridgeArtPaths.PieceAt(5, 6) == DrawbridgeArtPaths.RaidPlankPiece.None,
                    "can-fail: the banks draw nothing");
                Assert(DrawbridgeArtPaths.PieceAt(1, 6) == DrawbridgeArtPaths.RaidPlankPiece.EndNear && DrawbridgeArtPaths.PieceAt(4, 6) == DrawbridgeArtPaths.RaidPlankPiece.EndFar,
                    "an end piece on each bank end");
                Assert(DrawbridgeArtPaths.PieceAt(2, 6) == DrawbridgeArtPaths.RaidPlankPiece.Mid && DrawbridgeArtPaths.PieceAt(3, 6) == DrawbridgeArtPaths.RaidPlankPiece.Mid, "mid pieces between");
                Assert(DrawbridgeArtPaths.PieceAt(1, 3) == DrawbridgeArtPaths.RaidPlankPiece.EndNear, "a one-square plank hooks the lip");
                Assert(DrawbridgeArtPaths.TopTowardLip(DrawbridgeArtPaths.RaidPlankPiece.EndNear) && !DrawbridgeArtPaths.TopTowardLip(DrawbridgeArtPaths.RaidPlankPiece.EndFar),
                    "can-fail: each end's hooks point at its own bank");
            });

            Case("Drawbridge_Looks_wired_at_the_draw_sites", () =>
            {
                string a = Src("Pits", "Drawbridge", "RM_DrawbridgeArt.cs");
                Assert(Body(a, "public static void DrawLeafUp(").Contains("LeafUp(r.tier, LookOf(r), LeafView.Face, out string path)"), "can-fail: the raised leaf reads its bridge's look");
                Assert(!a.Contains("DrawPlanks(") && !Body(a, "public static void DrawLeaves(").Contains("Planks"),
                    "can-fail: no plank stack is drawn beside the hinge (his rulings of 2026-11-03; raid planks untouched)");
                Assert(Body(a, "public static string LookOf(").Contains("r.look"), "the look is the bridge's own");
                string c = Src("Pits", "Drawbridge", "RM_DrawbridgeControl.cs");
                Assert(c.Contains("lookGraphic = RM_DrawbridgeArt.Winch(Tier, look) ?? base.Graphic;"), "can-fail: the winch house draws its look");
                string gate = Body(c, "public class Building_DrawbridgeGate : Building_Door");
                Assert(gate.Contains("RM_DrawbridgeArt.DrawGate(this, drawLoc, artTier, artLook, artSideways, OpenPct)") && gate.Contains("base.DrawAt(drawLoc, flip);"),
                    "can-fail: the gate draws its art, the vanilla door only where none exists");
                string d = Src("Pits", "Suspension", "Building_SuspensionDeck.cs");
                string print = Body(d, "public override void Print(SectionLayer layer)");
                Assert(print.IndexOf("RM_DrawbridgeArt.PrintRaidPlank(layer, this, Record)") > 0
                    && print.IndexOf("RM_DrawbridgeArt.PrintRaidPlank(layer, this, Record)") < print.IndexOf("RM_SuspensionDeckLink.Print"),
                    "can-fail: a laid raid plank draws its own pieces, not the deck atlas");
                Assert(Body(a, "public static bool PrintRaidPlank(").Contains("r.raidPlank"), "only a raid plank record");
            });

            Case("Drawbridge_P1_decked_reads_raised_and_only_drawbridge_decks_raise", () =>
            {
                string b = Src("Pits", "Building_SpanDeck.cs");
                Assert(b.Contains("public bool Decked => !collapsed && Spawned && !Raised;"), "can-fail: a raised square is not ground (R13.2)");
                Assert(b.Contains("public virtual bool Raised => false;"), "the base never raises");
                string d = Src("Pits", "Suspension", "Building_SuspensionDeck.cs");
                Assert(d.Contains("public override bool Raised => leafRaised;"), "a suspension deck reads its leaf");
                Assert(d.Contains("leafRaised = RM_Drawbridges.RaisedAt(map, Position);"), "a reload reads the leaf record on spawn");
                Assert(!d.Contains("Scribe_Values.Look(ref leafRaised"), "the deck never saves its own raised flag (one saved state: the leaf)");
                string print = Body(d, "public override void Print(SectionLayer layer)");
                Assert(print.IndexOf("if (leafRaised)") >= 0 && print.IndexOf("if (leafRaised)") < print.IndexOf("RM_SuspensionDeckLink.Print"),
                    "a raised square draws empty (R12)");
            });

            Case("Drawbridge_raised_leaf_draws_without_its_winch", () =>
            {
                // TIMBER_LEAF_DIAGNOSE_UP_AND_INVISIBLE: a raised leaf with no winch house drew nothing (drawn from the winch's DrawAt)
                string c = Src("Pits", "Suspension", "RM_MapComponent_SuspensionBridges.cs");
                string upd = Body(c, "public override void MapComponentUpdate()");
                Assert(upd.Contains("RM_DrawbridgeArt.DrawLeaves(map, bridges);"), "can-fail: the bridges' map component draws every leaf");
                Assert(upd.IndexOf("RM_DrawbridgeArt.DrawLeaves(map, bridges);") < upd.IndexOf("if (floorBand.Count == 0)"),
                    "can-fail: leaves draw even with nobody under a deck");
                string a = Src("Pits", "Drawbridge", "RM_DrawbridgeArt.cs");
                string leaves = Body(a, "public static void DrawLeaves(Map map, IReadOnlyList<SuspensionBridgeRecord> bridges)");
                Assert(leaves.Contains("DrawLeafUp(map, r, l);") && !leaves.Contains("l.winch"),
                    "can-fail: the raised leaf is not gated on a winch (nothing in the leaf loop waits on one since the plank stack left)");
                string w = Body(Src("Pits", "Drawbridge", "RM_DrawbridgeControl.cs"), "protected override void DrawAt(Vector3 drawLoc, bool flip = false)");
                Assert(!w.Contains("DrawLeafUp") && !w.Contains("DrawPlanks"), "can-fail: the winch must not draw the leaf a second time");
            });

            Case("Drawbridge_P1_structure_reads_see_a_raised_leaf", () =>
            {
                string c = Src("Pits", "Suspension", "RM_MapComponent_SuspensionBridges.cs");
                string span = Body(c, "public List<Building_SpanDeck> SpanDecks(IntVec3 c)");
                Assert(span.Contains("StructuralDeckAt(map, cell)"), "a span giving way takes its raised squares too (R6)");
                Assert(!span.Contains(" DeckAt(map, cell)"), "can-fail: the walking read would leave raised squares standing after a collapse");
                string tick = Body(c, "public override void MapComponentTick()");
                Assert(tick.Contains("StructuralDeckAt(map, c)") && tick.Contains("d.DropAlone();"), "a swing-down drops raised squares too");
                Assert(tick.Contains("RM_Drawbridges.Tick(this, now);"), "leaves move from the bridges tick");
                Assert(Body(c, "public static Building_SuspensionDeck StructuralDeckAt(Map map, IntVec3 c)").Contains("!d.Collapsed"), "structure = intact");
            });

            Case("Drawbridge_P1_toggle_forces_pocket_rebuild_and_repath", () =>
            {
                string db = Src("Pits", "Drawbridge", "RM_Drawbridges.cs");
                string notify = Body(db, "public static void NotifyToggled(Map map, List<IntVec3> changed)");
                foreach (string must in new[] { "RecalculatePerceivedPathCostAt(c)", "reachability?.ClearCache()", "BumpClimbGeneration(RM_MapComponent_Excavation.Gen",
                    "RM_SwimPathing.Bump(map)", "RM_PocketGrid.ForceRebuild(map)", "RepathOver(map, changed)" })
                {
                    Assert(notify.Contains(must), "can-fail: a toggle must " + must + " (R8)");
                }
                string apply = Body(db, "public static void Apply(Map map, SuspensionBridgeRecord r, DrawbridgeLeaf l)");
                Assert(apply.Contains("NotifyToggled(map, changed)") && apply.Contains("if (changed != null)"), "every toggle that changed a square notifies");
                string repath = Body(db, "public static void RepathOver(Map map, List<IntVec3> changed)");
                Assert(repath.Contains("pf.curPathRequest != null") && repath.Contains("pf.StopDead();") && repath.Contains("pf.StartPath(dest, pe);"),
                    "a pending request (old generation) or a path over a changed square is re-pathed");
                string pg = Src("Superdeep", "RM_PocketGrid.cs");
                string force = Body(pg, "public static void ForceRebuild(Map map)");
                Assert(force.Contains("RebuildIfStale(map, RM_SuperdeepTrap.EngineOf(map), true)"), "can-fail: the forced rebuild bypasses the 60-tick limit");
            });

            Case("Drawbridge_P1_raise_never_collapses", () =>
            {
                // the RAW file (Src collapses whitespace, which would leave no line ends for the comment strip)
                string raw = File.ReadAllText(RiverSwitchFlipChecks.SrcPath(Path.Combine("Pits", "Drawbridge", "RM_Drawbridges.cs")));
                string code = StripComments(raw.Replace(Body(raw, "public static void Fall(Map map, SuspensionBridgeRecord r, List<Pawn> fallers)"), ""));
                Assert(code.Contains("public static void Tick(") && code.Contains("NotifyToggled("), "the strip kept the code (can-fail guard on the guard)");
                Assert(!code.Contains("OnForcedDescent("), "only the overflow (Fall) ever descends");
                foreach (string bad in new[] { "Collapse(", "CollapseSpan(", "DropAlone(", ".Destroy(", "LandWreck(" })
                {
                    Assert(!code.Contains(bad), "can-fail: a raise or lower must never call " + bad + " (R3)");
                }
            });

            Case("Drawbridge_P1_leaf_record_saves_per_leaf_versioned", () =>
            {
                string db = Src("Pits", "Drawbridge", "RM_Drawbridges.cs");
                string ex = Body(db, "public void ExposeData()");
                foreach (string key in new[] { "\"v\"", "\"first\"", "\"last\"", "\"hingeAtFirst\"", "\"controlAtFirst\"", "\"targetRaised\"",
                    "\"progress\"", "\"held\"", "\"holdRaised\"", "\"tipCommitted\"" })
                {
                    Assert(ex.Contains(key), "can-fail: the leaf record saves " + key + " (R9)");
                }
                string c = Src("Pits", "Suspension", "RM_MapComponent_SuspensionBridges.cs");
                Assert(c.Contains("Scribe_Collections.Look(ref leaves, \"rmDrawbridgeLeaves\", LookMode.Deep);"), "leaves are saved on their bridge");
                Assert(c.Contains("public bool IsDrawbridge => leaves != null && leaves.Count > 0;"), "an old save (no leaves) is a plain bridge, lowered");
                Assert(!c.Contains("raisedSquares"), "the withdrawn single raisedSquares int is gone (GPT #11)");
                string make = Body(db, "public static bool MakeDrawbridge(SuspensionBridgeRecord r, bool colonyBankAtFirst, out string why)");
                Assert(make.Contains("hingeAtFirst = s.HingeAtFirst, controlAtFirst = s.HingeAtFirst"), "each leaf is worked from its own winch bank");
                string can = Body(db, "public static bool CanBeDrawbridge(SuspensionBridgeRecord r, out string why)");
                Assert(can.Contains("IsDrawbridgeTier(r.tier)") && can.Contains("r.jetty") && can.Contains("r.towers"), "timber/steel, no jetty, no towers");
            });

            DrawbridgeCableChecks.Run(Case);   // DRAWBRIDGE_CABLES_FIX_STOP_SHORT

            // ── DRAWBRIDGE_BUILD_ONE_DRAG_DOES_IT_ALL (owner ruling 2026-10-25, "Drawbridges: A: one drag") ──────────────

            Case("Drawbridge_OneDrag_hinge_bank_is_where_the_drag_started", () =>
            {
                Assert(RM_DrawbridgePackageMath.HingeAtFirstFromDragStart(0, 8) == true, "started on anchor A: hinged on A");
                Assert(RM_DrawbridgePackageMath.HingeAtFirstFromDragStart(7, 8) == false, "started on anchor B: hinged on B");
                Assert(RM_DrawbridgePackageMath.HingeAtFirstFromDragStart(2, 8) == true && RM_DrawbridgePackageMath.HingeAtFirstFromDragStart(5, 8) == false,
                    "a start inside the span takes the nearer bank");
                Assert(RM_DrawbridgePackageMath.HingeAtFirstFromDragStart(3, 7) == null, "can-fail: the exact middle has no bank (colony guess)");
                Assert(RM_DrawbridgePackageMath.HingeAtFirstFromDragStart(-1, 8) == null && RM_DrawbridgePackageMath.HingeAtFirstFromDragStart(8, 8) == null,
                    "can-fail: a start off the bridge has no bank");
            });

            Case("Drawbridge_OneDrag_every_planned_winch_is_beside_its_own_hinge", () =>
            {
                // every legal deck length and width (one leaf: his rulings of 2026-11-03), both banks, both sides: the planned winch stands where the
                // old adjacency link would also find it (a save from before keeps working), never on a deck or anchor square, on
                // the leaf's own hinge bank; gates sit one square further onto that bank, one per lane
                int checkedLeaves = 0;
                for (int maxLeaf = 2; maxLeaf <= 8; maxLeaf++)
                for (int length = 3; length <= 2 * maxLeaf + 2; length++)
                for (int width = 1; width <= 3; width++)
                foreach (bool startA in new[] { true, false })
                {
                    var leaves = RM_DrawbridgeMath.SplitLeaves(1, length - 2, maxLeaf, startA);
                    if (leaves == null) continue;
                    var winchSquares = new HashSet<(int, int)>();
                    foreach (LeafSpan l in leaves)
                    foreach (bool other in new[] { false, true })
                    {
                        int h = RM_DrawbridgePackageMath.HingeAnchorIndex(l);
                        Assert(h == 0 || h == length - 1, "the hinge is an anchor square (" + h + " of " + length + ")");
                        Assert((h == 0) == l.HingeAtFirst, "the hinge anchor is on the leaf's own bank");
                        int lane = RM_DrawbridgePackageMath.WinchLane(width, other);
                        Assert(lane < 0 || lane >= width, "can-fail: the winch is never on a deck lane");
                        Assert(RM_DrawbridgePackageMath.BesideHinge(l, width, lane, h), "the winch is beside its hinge anchor (old link agrees)");
                        int g = RM_DrawbridgePackageMath.GateIndex(l);
                        Assert(g < 0 || g > length - 1, "can-fail: a gate is never on the bridge");
                        Assert(System.Math.Abs(g - h) == 1, "a gate is right behind its hinge anchor");
                        for (int gl = 0; gl < width; gl++)
                            Assert(RM_DrawbridgePackageMath.BesideHinge(l, width, gl, g), "the gate is beside its hinge anchor (LeafOfGate agrees)");
                        if (!other) Assert(winchSquares.Add((lane, h)), "can-fail: two leaves never share a winch square");
                        checkedLeaves++;
                    }
                    if (leaves.Count == 2)
                        Assert(leaves[0].HingeAtFirst != leaves[1].HingeAtFirst, "two leaves: one winch on each bank");
                    else
                        Assert(leaves[0].HingeAtFirst == startA, "one leaf: hinged on the bank the drag started on");
                }
                Assert(checkedLeaves >= 420, "the sweep saw " + checkedLeaves + " leaves (instrument check: 12 per leaf length, lengths 2 to 8)");
                Assert(!RM_DrawbridgePackageMath.BesideHinge(new LeafSpan(1, 4, true), 2, 1, 0), "can-fail: the far anchor's lane is not beside");
                Assert(RM_DrawbridgePackageMath.OtherSideFromRotation(0) == false && RM_DrawbridgePackageMath.OtherSideFromRotation(2) == true,
                    "Q/E flips the winch side");
            });

            Case("Drawbridge_OneDrag_designator_plans_and_places_the_whole_package", () =>
            {
                string d = Src("Pits", "Suspension", "Designator_SuspensionBridge.cs");
                string des = Body(d, "public abstract class Designator_Drawbridge : Designator_SuspensionBridge");
                Assert(des.Contains("AccessTools.FieldRefAccess<DesignationDragger, IntVec3>(\"startDragCell\")"), "reads where the drag started");
                Assert(Body(des, "protected override bool HingeBankAtFirst(Map map, SuspensionBridgeRecord r)").Contains("HingeAtFirstFromDragStart"),
                    "the hinge bank comes from the drag start");
                Assert(Body(des, "protected override string PlanExtras(Map map, SuspensionBridgeRecord r)").Contains("RM_DrawbridgePackage.PlanParts("),
                    "the drag plans winches and gates with the deck");
                Assert(Body(des, "protected override void PlaceExtras(Map map, SuspensionBridgeRecord r)").Contains("RM_DrawbridgePackage.PlacePart("),
                    "and places them with it");
                string td = Body(d, "public string TryDesignate(List<IntVec3> cells)");
                Assert(td.IndexOf("PlanDragAll(") >= 0 && td.IndexOf("PlanDragAll(") < td.IndexOf("Place(Map, r);") && td.IndexOf("Place(Map, r);") < td.IndexOf("PlaceExtras(Map, r);"),
                    "can-fail: plan everything, then deck (registers the record), then the parts (so a god-mode winch finds its leaf)");
                string plan = Body(d, "public string PlanDragAll(List<IntVec3> cells, out List<SuspensionBridgeRecord> planned)");
                Assert(plan.Contains("dz >= dx || Drawbridge") && plan.Contains("dx >= dz || Drawbridge"),
                    "a 4-lane drawbridge over a 1-cell trench still tries the short axis in both orientations");
                Assert(!plan.Contains("Place(") && plan.Contains("why = why ?? PlanExtras(map, p);"), "can-fail: planning (the preview) never places");
                Assert(Body(des, "public override void SelectedUpdate()").Contains("GenDraw.DrawFieldEdges"), "the drag outlines the winch and gate squares");

                string pk = Src("Pits", "Drawbridge", "RM_DrawbridgePackage.cs");
                string pp = Body(pk, "public static bool PlanParts(");
                Assert(pp.Contains("l.plannedWinch = w;"), "the plan is the link (plannedWinch)");
                Assert(pp.Contains("IsResearchFinished"), "can-fail: a steel winch before Electricity refuses the drag");
                Assert(pp.Contains("skippedGates++"), "a blocked gate square is skipped, not refused");

                string db = Src("Pits", "Drawbridge", "RM_Drawbridges.cs");
                string link = Body(db, "public static void LinkWinch(Building_DrawbridgeWinch w)");
                Assert(link.Contains("Planned = l.plannedWinch == w.Position,") && link.Contains("RM_DrawbridgeMath.PickWinchLeaf(cands)"),
                    "the planned square is the link, read through PickWinchLeaf");
                RM_DrawbridgeMath.WinchCandidate oldSave = new RM_DrawbridgeMath.WinchCandidate { Beside = true, Current = true };
                RM_DrawbridgeMath.WinchCandidate plannedLeaf = new RM_DrawbridgeMath.WinchCandidate { Planned = true, Current = true };
                Assert(RM_DrawbridgeMath.PickWinchLeaf(new[] { oldSave, plannedLeaf }) == 1 && RM_DrawbridgeMath.PickWinchLeaf(new[] { oldSave }) == 0,
                    "the planned square links first; adjacency is the old-save fallback");
                Assert(db.Contains("Scribe_Values.Look(ref plannedWinch, \"plannedWinch\", IntVec3.Invalid);"), "saved; old saves load Invalid");
                Assert(Body(db, "public static IEnumerable<Gizmo> Gizmos(Map map, SuspensionBridgeRecord r, DrawbridgeLeaf l)").Contains("RM_DrawbridgePackage.WinchGizmo("),
                    "a leaf without its winch offers to place one");

                string defs = File.ReadAllText(Path.Combine(Path.GetDirectoryName(RiverSwitchFlipChecks.SrcPath("RM_SpanMath.cs")), "..", "Defs", "Pits", "ThingDefs", "RM_Drawbridge.xml"));
                foreach (string name in new[] { "RM_DrawbridgeWinch_Timber", "RM_DrawbridgeWinch_Steel", "RM_DrawbridgeGate" })
                {
                    int at = defs.IndexOf("<defName>" + name + "</defName>");
                    int end = defs.IndexOf("</ThingDef>", at);
                    Assert(at >= 0 && defs.Substring(at, end - at).Contains("<canGenerateDefaultDesignator>false</canGenerateDefaultDesignator>"),
                        "can-fail: " + name + " has no Architect button of its own (one way to build a drawbridge)");
                }
            });
        }

        private static IEnumerable<int> Nbrs(int i, int w, int h)
        {
            int x = i % w, z = i / w;
            if (x > 0) yield return i - 1;
            if (x < w - 1) yield return i + 1;
            if (z > 0) yield return i - w;
            if (z < h - 1) yield return i + w;
        }

        private static string StripComments(string s)
        {
            var sb = new System.Text.StringBuilder();
            foreach (string line in s.Split('\n'))
            {
                int i = line.IndexOf("//", StringComparison.Ordinal);
                string l = i >= 0 ? line.Substring(0, i) : line;
                if (l.TrimStart().StartsWith("///")) continue;
                sb.Append(l).Append('\n');
            }
            return sb.ToString();
        }
    }

    /// <summary>
    /// DRAWBRIDGE_CABLES_FIX_STOP_SHORT (owner 2026-10-23: "bridges have gaps in their support cables"; raised: "Ropes should
    /// now be slack and disconnected"). The anchors' rope geometry (RM_DrawbridgeCableMath) graded against the art's own
    /// attachment points, measured from the PNGs' alpha by art_source/Drawbridge/measure_cable_art.py into
    /// anchor_cable_art.json (selftest_flowworks_drawbridge_art.py proves that fixture is current). The expected world
    /// positions below are derived here from the fixture's picture frame, not from the math under test.
    /// </summary>
    internal static class DrawbridgeCableChecks
    {
        private const double Px = 1.0 / 256.0;

        private static void Assert(bool ok, string msg)
        {
            if (!ok) throw new Exception(msg);
        }

        internal sealed class Measured
        {
            public double Lateral, Thick, Attach, End;
        }

        internal static Dictionary<string, List<Measured>> Anchors(out Dictionary<string, double[]> leafBody)
        {
            string src = RiverSwitchFlipChecks.SrcPath("RM_DrawbridgeMath.cs");
            string path = Path.Combine(Path.GetDirectoryName(src), "..", "art_source", "Drawbridge", "anchor_cable_art.json");
            Assert(File.Exists(path), "fixture missing: " + path + " (run art_source/Drawbridge/measure_cable_art.py)");
            using var doc = System.Text.Json.JsonDocument.Parse(File.ReadAllText(path));
            var res = new Dictionary<string, List<Measured>>();
            foreach (var kv in doc.RootElement.GetProperty("anchors").EnumerateObject())
            {
                var l = new List<Measured>();
                foreach (var r in kv.Value.EnumerateArray())
                {
                    l.Add(new Measured
                    {
                        Lateral = r.GetProperty("lateral").GetDouble(),
                        Thick = r.GetProperty("thick").GetDouble(),
                        Attach = r.GetProperty("attach").GetDouble(),
                        End = r.GetProperty("end").GetDouble(),
                    });
                }
                res[kv.Name] = l;
            }
            leafBody = new Dictionary<string, double[]>();
            foreach (var kv in doc.RootElement.GetProperty("leafEdges").EnumerateObject())
            {
                var b = kv.Value.GetProperty("body");
                leafBody[kv.Name] = new[] { b[0].GetDouble(), b[1].GetDouble(), kv.Value.GetProperty("eyeTop").GetDouble() };
            }
            return res;
        }

        /// <summary>A print setup per rotation, as Graphic.Print prints the anchor: a styled (Graphic_Multi) picture is printed
        /// unturned from its facing file, west = the east file mirrored; the unstyled single is turned to the rotation.</summary>
        internal static IEnumerable<(string rotName, string facing, bool flip, double angle, int fx, int fz)> Setups(bool styled)
        {
            if (styled)
            {
                yield return ("N", "north", false, 0, 0, 1);
                yield return ("E", "east", false, 0, 1, 0);
                yield return ("S", "south", false, 0, 0, -1);
                yield return ("W", "east", true, 0, -1, 0);
            }
            else
            {
                yield return ("N", "single", false, 0, 0, 1);
                yield return ("E", "single", false, 90, 1, 0);
                yield return ("S", "single", false, 180, 0, -1);
                yield return ("W", "single", false, 270, -1, 0);
            }
        }

        /// <summary>Where the picture's own frame puts (along, lateral) in the world, derived from the fixture's frame: along
        /// runs toward the deck (f), +lateral is left of f, mirrored when the print mirrors.</summary>
        internal static (double X, double Z) Expected(int fx, int fz, bool flip, double a, double l)
        {
            double lx = -fz, lz = fx;   // left of f
            if (flip)
            {
                lx = -lx;
                lz = -lz;
            }
            return ((a - 0.5) * fx + l * lx, (a - 0.5) * fz + l * lz);
        }

        private static double Dist((double X, double Z) p, (double X, double Z) q) => Math.Sqrt((p.X - q.X) * (p.X - q.X) + (p.Z - q.Z) * (p.Z - q.Z));

        /// <summary>The whole grade for one table against the measured art; returns the failures (empty = pass). The can-fail
        /// cases feed it a perturbed table.</summary>
        internal static List<string> Grade(Dictionary<string, RM_DrawbridgeCableMath.RopeArt[]> table, Dictionary<string, List<Measured>> measured)
        {
            var bad = new List<string>();
            foreach (var kv in measured)
            {
                string[] parts = kv.Key.Split('/');
                bool styled = parts[parts.Length - 1] != "single";   // base anchors are upright per-facing bollards too
                string key = table.ContainsKey(kv.Key) ? kv.Key : parts[0] + "/" + parts[1];   // per-facing entry first (upright bollards)
                if (!table.TryGetValue(key, out RM_DrawbridgeCableMath.RopeArt[] ropes) || ropes.Length != kv.Value.Count)
                {
                    bad.Add(kv.Key + ": no rope table");
                    continue;
                }
                foreach (Measured m in kv.Value)
                {
                    RM_DrawbridgeCableMath.RopeArt r = ropes[0];
                    foreach (var c in ropes) if (Math.Abs(c.Lateral - m.Lateral) < Math.Abs(r.Lateral - m.Lateral)) r = c;
                    if (Math.Abs(r.Lateral - m.Lateral) > 1.5 * Px || Math.Abs(r.Attach - m.Attach) > 1.5 * Px || Math.Abs(r.End - m.End) > 1.0 * Px)
                    {
                        bad.Add($"{kv.Key}: table rope (lat {r.Lateral:F4}, attach {r.Attach:F4}, end {r.End:F4}) != art (lat {m.Lateral:F4}, attach {m.Attach:F4}, end {m.End:F4})");
                        continue;
                    }
                    foreach (var su in Setups(styled))
                    {
                        if (styled && su.facing != parts[2]) continue;   // each facing file grades the rotations printed from it
                        string where = kv.Key + " rot " + su.rotName;
                        // LOWERED: painted run + drawn run cover the art's attachment point to past the deck edge, gapless, on the rope's line
                        List<RM_DrawbridgeCableMath.Piece> taut = RM_DrawbridgeCableMath.Taut(r);
                        taut.Sort((x, y) => Math.Min(x.A0, x.A1).CompareTo(Math.Min(y.A0, y.A1)));
                        (double X, double Z) startW = RM_DrawbridgeCableMath.ToWorld(su.facing, su.flip, su.angle, taut[0].A0, taut[0].L0);
                        (double X, double Z) startE = Expected(su.fx, su.fz, su.flip, m.Attach, m.Lateral);
                        if (Dist(startW, startE) > 1.5 * Px) bad.Add(where + $": lowered rope starts {Dist(startW, startE) / Px:F1}px from the bollard's attachment point");
                        double reach = Math.Min(taut[0].A0, taut[0].A1);
                        bool painted = false, drawn = false;
                        foreach (var pc in taut)
                        {
                            double a0 = Math.Min(pc.A0, pc.A1), a1 = Math.Max(pc.A0, pc.A1);
                            if (a0 > reach + 0.25 * Px) bad.Add(where + $": gap in the lowered rope at along {reach:F3}..{a0:F3}");
                            reach = Math.Max(reach, a1);
                            if (Math.Abs(pc.L0 - m.Lateral) > 1.5 * Px || Math.Abs(pc.L1 - m.Lateral) > 1.5 * Px) bad.Add(where + ": a lowered rope piece leaves the rope's line");
                            if (pc.Painted)
                            {
                                painted = true;
                                if (Math.Abs(a1 - m.End) > 1.0 * Px) bad.Add(where + ": the painted run is not the art's painted run");
                            }
                            else drawn = true;
                        }
                        (double X, double Z) endW = RM_DrawbridgeCableMath.ToWorld(su.facing, su.flip, su.angle, reach, m.Lateral);
                        double endAlong = endW.X * su.fx + endW.Z * su.fz;
                        if (endAlong < 0.5 - 1e-6) bad.Add(where + $": the lowered rope stops {(0.5 - endAlong) / Px:F1}px short of the deck edge");
                        if (endAlong > 0.5 + 0.08) bad.Add(where + ": the lowered rope runs too far onto the deck");
                        if (!painted || (m.End < 1.0 - 0.5 * Px && !drawn)) bad.Add(where + ": the art stops short and nothing is drawn on");
                        // RAISED: slack, from the attachment point, never over the pit, sagging, the two loops apart
                        double foot = RM_DrawbridgeCableMath.SlackFoot(parts[0] + "/" + parts[1], su.facing);
                        List<(double A, double L)> sl = RM_DrawbridgeCableMath.Slack(r, su.fz != 0, foot);
                        string flat = FlatOnGround(sl, su.facing, su.flip, su.angle);
                        if (flat != null) bad.Add(where + ": " + flat);
                        string grounded = AtFoot(sl, foot);
                        if (grounded != null) bad.Add(where + ": " + grounded);
                        double toDeck = sl[sl.Count - 1].A - sl[sl.Count - 3].A;   // the loose end: from the coil's last turn out
                        if (toDeck > 0.01) bad.Add(where + $": the coil's loose end points toward the deck (+{toDeck:F3} along): reads as still tied on");
                        (double X, double Z) s0 = RM_DrawbridgeCableMath.ToWorld(su.facing, su.flip, su.angle, sl[0].A, sl[0].L);
                        if (Dist(s0, startE) > 1.5 * Px) bad.Add(where + ": the slack rope does not start at the bollard's attachment point");
                        double sag = 0, maxAlong = -1;
                        foreach (var pt in sl)
                        {
                            (double X, double Z) w = RM_DrawbridgeCableMath.ToWorld(su.facing, su.flip, su.angle, pt.A, pt.L);
                            double along = w.X * su.fx + w.Z * su.fz;
                            maxAlong = Math.Max(maxAlong, along);
                            (double X, double Z) onLine = Expected(su.fx, su.fz, su.flip, pt.A, m.Lateral);
                            sag = Math.Max(sag, Dist(w, onLine));
                            if (Math.Abs(w.X) > 0.5 || Math.Abs(w.Z) > 0.5) bad.Add(where + ": the slack rope leaves its own square");
                        }
                        if (maxAlong > 0.5 - 0.05) bad.Add(where + $": the slack rope reaches {maxAlong:F3} toward the pit (must stay on the bank)");
                        if (sag < 0.08) bad.Add(where + $": the raised rope is not slack (sag {sag:F3})");
                    }
                }
                // the two slack loops never touch, in either screen orientation
                foreach (bool vertical in new[] { true, false })
                {
                    double foot = vertical && parts.Length == 3 ? RM_DrawbridgeCableMath.SlackFoot(parts[0] + "/" + parts[1], parts[2]) : -1;
                    List<(double A, double L)> p0 = RM_DrawbridgeCableMath.Slack(ropes[0], vertical, foot), p1 = RM_DrawbridgeCableMath.Slack(ropes[1], vertical, foot);
                    double gap = 9;
                    foreach (var a in p0) foreach (var b in p1) gap = Math.Min(gap, Math.Sqrt((a.A - b.A) * (a.A - b.A) + (a.L - b.L) * (a.L - b.L)));
                    if (gap < Math.Max(ropes[0].Thick, ropes[1].Thick) * 1.2) bad.Add(kv.Key + $": the two slack loops touch (gap {gap:F3}, vertical {vertical})");
                }
            }
            return bad;
        }

        /// <summary>SLACK_LOOP_REDRAW_STANDS_UP_IN_PROFILE (art brief C6, the true perspective plane): a rope lying on the ground
        /// is seen as a squashed ring, wider across the screen than up it. A loop whose screen-vertical extent passes 0.7 of its
        /// horizontal one reads as a hook standing up off the bollard. Null = flat.</summary>
        internal static string FlatOnGround(List<(double A, double L)> rope, string facing, bool flip, double angle)
        {
            double x0 = 9, x1 = -9, z0 = 9, z1 = -9;
            foreach (var pt in rope.Skip(1))   // the coil itself: point 0 is the attachment the rope drops from
            {
                (double X, double Z) w = RM_DrawbridgeCableMath.ToWorld(facing, flip, angle, pt.A, pt.L);
                x0 = Math.Min(x0, w.X); x1 = Math.Max(x1, w.X); z0 = Math.Min(z0, w.Z); z1 = Math.Max(z1, w.Z);
            }
            double wide = x1 - x0, tall = z1 - z0;
            if (wide < 0.15) return $"the slack coil is only {wide:F3} wide on screen (a dangling strand, not a coil)";
            return tall > 0.7 * wide ? $"the slack coil stands up: {tall:F3} tall on screen vs {wide:F3} wide (a ground coil is squashed, <= 0.7)" : null;
        }

        /// <summary>An upright post with the deck up the screen (foot >= 0): its head is drawn above its foot, so a coil that
        /// does not reach down to the foot floats at head height like a halo (art-eval run slack_coil_20261023, GPT K1/K2), and
        /// one reaching behind the foot draws its far arc over the post (run _r2, LAYER_ORDER). The coil's far edge must sit at
        /// the foot (±0.03). Null = on the ground in front of the post (or no foot rule for this print).</summary>
        internal static string AtFoot(List<(double A, double L)> rope, double foot)
        {
            if (foot < 0) return null;
            double a0 = 9, a1 = -9;
            foreach (var pt in rope.Skip(1)) { a0 = Math.Min(a0, pt.A); a1 = Math.Max(a1, pt.A); }
            if (a0 > foot) return $"the slack coil (along {a0:F3}..{a1:F3}) floats off the post's foot ({foot:F3}): a halo at head height, not rope on the ground";
            if (a1 > foot + 0.03) return $"the slack coil (along {a0:F3}..{a1:F3}) reaches behind the post's foot ({foot:F3}): its far arc would be drawn over the post";
            if (a1 < foot - 0.03) return $"the slack coil (along {a0:F3}..{a1:F3}) stops short of the post's foot ({foot:F3}): the rope never reaches the ground";
            return null;
        }

        /// <summary>The shipped raised loop before SLACK_LOOP_REDRAW_STANDS_UP_IN_PROFILE: a narrow U along the rope, the same in
        /// every rotation (copied, so the can-fail case keeps it after the code moved on).</summary>
        internal static List<(double A, double L)> OldSlack(RM_DrawbridgeCableMath.RopeArt r, int n = 14)
        {
            double s = r.Lateral >= 0 ? 1.0 : -1.0, reach = 0.9;
            double f = Math.Min(1.0, 0.8 * Math.Abs(r.Lateral) / 0.17);
            double[] A = { r.Attach, reach, reach, r.Attach + 0.3 * (reach - r.Attach) };
            double[] L = { r.Lateral, r.Lateral + 0.05 * s * f, r.Lateral - 0.13 * s * f, r.Lateral - 0.17 * s * f };
            var pts = new List<(double A, double L)>();
            for (int i = 0; i <= n; i++)
            {
                double t = (double)i / n, u = 1 - t;
                double b0 = u * u * u, b1 = 3 * u * u * t, b2 = 3 * u * t * t, b3 = t * t * t;
                pts.Add((b0 * A[0] + b1 * A[1] + b2 * A[2] + b3 * A[3], b0 * L[0] + b1 * L[1] + b2 * L[2] + b3 * L[3]));
            }
            return pts;
        }

        public static void Run(Action<string, Action> Case)
        {
            Case("Drawbridge_Cables_slack_coil_lies_flat_canfail_old_hook", () =>
            {
                int oldStood = 0, wrongStood = 0, setups = 0;
                foreach (var kv in RM_DrawbridgeCableMath.Art)
                {
                    bool styled = !kv.Key.EndsWith("/single");
                    string facingFile = kv.Key.Split('/').Length == 3 ? kv.Key.Split('/')[2] : null;
                    foreach (var su in Setups(styled))
                    {
                        if (facingFile != null && su.facing != facingFile) continue;
                        if (styled && facingFile == null && su.facing != "east") continue;   // shared Heavy table: graded once per print
                        bool vertical = su.fz != 0;
                        foreach (var r in kv.Value)
                        {
                            setups++;
                            string baseKey = kv.Key.Split('/').Length == 3 ? kv.Key.Substring(0, kv.Key.LastIndexOf('/')) : kv.Key;
                            string now = FlatOnGround(RM_DrawbridgeCableMath.Slack(r, vertical, RM_DrawbridgeCableMath.SlackFoot(baseKey, su.facing)), su.facing, su.flip, su.angle);
                            Assert(now == null, kv.Key + " rot " + su.rotName + ": " + now);
                            if (vertical && FlatOnGround(OldSlack(r), su.facing, su.flip, su.angle) != null) oldStood++;
                            if (vertical && FlatOnGround(RM_DrawbridgeCableMath.Slack(r, false), su.facing, su.flip, su.angle) != null) wrongStood++;
                        }
                    }
                }
                Assert(setups >= 30, "graded only " + setups + " rope prints");
                Assert(oldStood > 0, "can-fail: the shipped N/S hook loop must read as standing up");
                // the halo: a coil ahead of the head (no foot rule) on an upright _north print floats off the foot
                int halo = 0, ring = 0, north = 0;
                foreach (var kv in RM_DrawbridgeCableMath.Art)
                {
                    if (!kv.Key.EndsWith("/north")) continue;
                    double foot = RM_DrawbridgeCableMath.SlackFoot(kv.Key.Substring(0, kv.Key.Length - 6), "north");
                    Assert(foot >= 0, kv.Key + ": an upright _north print has no foot rule");
                    foreach (var r in kv.Value)
                    {
                        north++;
                        Assert(AtFoot(RM_DrawbridgeCableMath.Slack(r, true, foot), foot) == null, kv.Key + ": " + AtFoot(RM_DrawbridgeCableMath.Slack(r, true, foot), foot));
                        if (AtFoot(RM_DrawbridgeCableMath.Slack(r, true), foot) != null) halo++;
                        // the r2 ring centred ON the foot (its far arc over the post base): centre = (foot + ra) - ra
                        if (AtFoot(RM_DrawbridgeCableMath.Slack(r, true, foot + RM_DrawbridgeCableMath.CoilAspect * RM_DrawbridgeCableMath.CoilWide), foot) != null) ring++;
                    }
                }
                Assert(north >= 12, "graded only " + north + " upright _north ropes");
                Assert(halo == north, $"can-fail: every coil placed ahead of a _north head must float off the foot ({halo}/{north})");
                Assert(ring == north, $"can-fail: every coil ringed round a _north foot must reach behind the post ({ring}/{north})");
                Assert(RM_DrawbridgeCableMath.SlackFoot("Scrapper/Heavy", "east") < 0 && RM_DrawbridgeCableMath.SlackFoot("base/Rope", "single") < 0
                    && RM_DrawbridgeCableMath.SlackFoot("Scrapper/Timber", "east") < 0, "the foot rule is for upright _north prints only");
                Assert(wrongStood > 0, "can-fail: an E/W-shaped coil printed in N/S must read as standing up");
            });

            Case("Drawbridge_BaseAnchors_upright_multi_per_facing", () =>
            {
                // ANCHOR_BASE_REDRAW_STILL_LYING_FLAT: the unstyled anchors are upright bollards (per-facing files, per-facing rope table)
                string root = Path.Combine(Path.GetDirectoryName(RiverSwitchFlipChecks.SrcPath("RM_DrawbridgeMath.cs")), "..");
                string xml = File.ReadAllText(Path.Combine(root, "Defs", "Pits", "ThingDefs", "RM_SuspensionBridges.xml"));
                var measured = Anchors(out _);
                foreach (string m in new[] { "Rope", "Timber" })   // Steel/Heavy: opaque abutments, no rope table (below)
                {
                    var d = System.Text.RegularExpressions.Regex.Match(xml, "<defName>RM_SuspensionAnchor_" + m + "</defName>.*?<graphicClass>(\\w+)</graphicClass>", System.Text.RegularExpressions.RegexOptions.Singleline);
                    Assert(d.Success && d.Groups[1].Value == "Graphic_Multi", "RM_SuspensionAnchor_" + m + " is " + (d.Success ? d.Groups[1].Value : "missing") + ", an upright bollard needs Graphic_Multi");
                    foreach (string f in new[] { "south", "east", "north" })
                    {
                        Assert(measured.ContainsKey("base/" + m + "/" + f), m + " " + f + " picture not in the measured fixture (anchor_cable_art.json)");
                        Assert(RM_DrawbridgeCableMath.Art.ContainsKey("base/" + m + "/" + f), "no rope table base/" + m + "/" + f);
                    }
                    Assert(RM_DrawbridgeCableMath.KeyOf("Things/Building/FlowWorks/SuspensionBridge/RM_SuspensionAnchor_" + m, true) == "base/" + m, "KeyOf must key the upright base " + m + " as base/" + m);
                }
            });

            Case("Suspension_SteelHeavyAnchors_no_rope_table", () =>
            {
                // SUSPENSION_BRIDGE_REDRAW_HEAVY_JUST_PAINTED: the Steel and Heavy anchors are cement abutments that paint their own
                // cables (Heavy has none: owner 2026-10-24 "no cables"), so no rope is measured or drawn for them in any look; the
                // Timber and Rope anchors keep theirs. Fails on the old table, which held a rope pair for every Steel/Heavy print.
                foreach (string look in new[] { "base", "Scrapper", "Industrial", "Modern", "Futuristic" })
                {
                    foreach (string m in new[] { "Steel", "Heavy" })
                        foreach (string f in new[] { "south", "east", "north" })
                            Assert(!RM_DrawbridgeCableMath.Art.ContainsKey(look + "/" + m + "/" + f), "rope table " + look + "/" + m + "/" + f + " still draws ropes on the " + m + " anchor");
                    Assert(look == "base" || RM_DrawbridgeCableMath.Art.ContainsKey(look + "/Timber/north"), look + "/Timber lost its rope table");
                }
                foreach (string m in new[] { "Steel", "Heavy" })
                {
                    Assert(RM_DrawbridgeCableMath.KeyOf("Things/Building/FlowWorks/SuspensionBridge/RM_SuspensionAnchor_" + m, true) == null, "KeyOf keys the " + m + " anchor: its ropes would print");
                    Assert(RM_DrawbridgeCableMath.KeyOf("RimMandrake/FlowWorks/SuspensionBridge/Scrapper/RM_SuspensionAnchor_" + m, true) == null, "KeyOf keys the styled " + m + " anchor");
                }
            });

            Case("Drawbridge_Cables_lowered_reach_deck_raised_slack_vs_art", () =>
            {
                var measured = Anchors(out _);
                Assert(measured.Count >= 18, "the fixture measured " + measured.Count + " anchor pictures (expected 18: 4 looks x Timber x 3 facings + Rope and Timber base x 3 facings; Steel/Heavy paint their own cables)");
                List<string> bad = RM_DrawbridgeCableMath.Art.Count > 0 ? Grade(RM_DrawbridgeCableMath.Art, measured) : new List<string> { "empty table" };
                Assert(bad.Count == 0, bad.Count + " cable failures, first: " + string.Join(" | ", bad.GetRange(0, Math.Min(4, bad.Count))));
            });

            Case("Drawbridge_Cables_canfail_old_stop_short_and_moved_attach", () =>
            {
                var measured = Anchors(out _);
                // the shipped bug: the rope only as painted (no drawn run), reproduced by a table claiming the art reaches the edge
                var shortTable = new Dictionary<string, RM_DrawbridgeCableMath.RopeArt[]>();
                var movedTable = new Dictionary<string, RM_DrawbridgeCableMath.RopeArt[]>();
                foreach (var kv in RM_DrawbridgeCableMath.Art)
                {
                    shortTable[kv.Key] = Array.ConvertAll(kv.Value, r => new RM_DrawbridgeCableMath.RopeArt(r.Lateral, r.Thick, r.Attach, 1.0 + RM_DrawbridgeCableMath.DeckOverlap));
                    movedTable[kv.Key] = Array.ConvertAll(kv.Value, r => new RM_DrawbridgeCableMath.RopeArt(r.Lateral, r.Thick, r.Attach + 3 * Px, r.End));
                }
                Assert(Grade(shortTable, measured).Count > 0, "can-fail: a table that ignores the art's painted end must fail");
                Assert(Grade(movedTable, measured).Count > 0, "can-fail: an attachment point 3px off the art must fail");
            });

            Case("Drawbridge_Cables_raised_leaf_edge_crops_the_stiff_rope", () =>
            {
                Anchors(out Dictionary<string, double[]> body);
                Assert(body.Count == 6, "six edge pictures measured, got " + body.Count);
                foreach (var kv in body)
                {
                    Assert(RM_DrawbridgeCableMath.LeafEdgeBody.TryGetValue(kv.Key, out double[] crop), kv.Key + ": no crop, the painted rope stub draws");
                    Assert(crop.Length == 3 && Math.Abs(crop[0] - kv.Value[0]) <= 1.5 * Px && Math.Abs(crop[1] - kv.Value[1]) <= 1.5 * Px,
                        kv.Key + ": crop " + crop[0] + ".." + crop[1] + " is not the leaf body " + kv.Value[0] + ".." + kv.Value[1]);
                    Assert(Math.Abs(crop[2] - kv.Value[2]) <= 2.0 / 1024.0, kv.Key + ": the top cut " + crop[2] + " is not the hook eye's top " + kv.Value[2]
                        + " (above it the stiff rope stub draws)");
                }
            });

            Case("Drawbridge_Cables_ropes_for_unmeasured_print_is_null_not_throw", () =>
            {
                // DRAWBRIDGE_ROPES_FIX_DEAD_SINGLE_FACING: every rope table is per facing since the anchors stand upright; a print
                // with no measured table (a rotated single, an unknown key) gets null and prints as before, never KeyNotFound
                RM_DrawbridgeCableMath.RopeArt[] single = null, unknown = null;
                string threw = null;
                try
                {
                    single = RM_DrawbridgeCableMath.RopesFor("base/Timber", "single");
                    unknown = RM_DrawbridgeCableMath.RopesFor("NoLook/NoMat", "east");
                }
                catch (Exception e)
                {
                    threw = e.GetType().Name;
                }
                Assert(threw == null, "can-fail: RopesFor threw " + threw + " for a print with no per-facing table");
                Assert(single == null && unknown == null, "an unmeasured print must get no rope table");
                Assert(RM_DrawbridgeCableMath.RopesFor("base/Timber", "north") == RM_DrawbridgeCableMath.Art["base/Timber/north"], "a measured facing still finds its table");
                foreach (string k in RM_DrawbridgeCableMath.Art.Keys)
                    Assert(k.Split('/').Length == 3, "rope table " + k + " is not per facing (look/material/facing)");
                string art = RiverSwitchFlipChecks.Src(Path.Combine("Pits", "Drawbridge", "RM_DrawbridgeArt.cs"));
                Assert(art.Contains("if (p.ropes == null)"), "AnchorPrintFor prints as before when the print has no rope table");
            });

            Case("Drawbridge_Cables_call_sites", () =>
            {
                string deck = RiverSwitchFlipChecks.Src(Path.Combine("Pits", "Suspension", "Building_SuspensionDeck.cs"));
                string art = RiverSwitchFlipChecks.Src(Path.Combine("Pits", "Drawbridge", "RM_DrawbridgeArt.cs"));
                Assert(deck.Contains("RM_DrawbridgeArt.AnchorPrintFor(this)") && deck.Contains("RM_DrawbridgeArt.PrintBollards(layer, p)")
                    && deck.Contains("RM_DrawbridgeArt.PrintRopes(layer, p)"), "the anchor prints its ropes through the cable math");
                string up = DrawbridgeChecks.Body(art, "public static void DrawLeafUp(");
                Assert(up.Contains("Graphics.DrawMesh(LeafSlice(DrawbridgeLeafPose.SliceFor(i, length)), m, Shaded(path, mat, ") && !art.Contains("LeafMesh("),
                    "the raised leaf draws Face slices through the pose (the edge picture and its rope-stub crop are no longer drawn)");
                Assert(art.Contains("slack = deck.leafRaised"), "raised = the deck square the ropes face is a raised leaf");
            });

            Case("Drawbridge_Leaf_toggle_repaints_things_layer", () =>
            {
                // DRAWBRIDGE_LEAF_FIX_RAISED_STILL_DRAWN (live 2026-10-25): a raised leaf kept its lowered deck and taut ropes
                // drawn in every look until an unrelated build dirtied the section. Decks and anchors print in
                // SectionLayer_ThingsGeneral, which regenerates on the Things flag; the toggle dirtied Buildings only.
                const string both = "MapMeshDirty(c, (ulong)MapMeshFlagDefOf.Things | (ulong)MapMeshFlagDefOf.Buildings)";
                string notify = RiverSwitchFlipChecks.Src(Path.Combine("Pits", "Drawbridge", "RM_Drawbridges.cs"));
                string around = RiverSwitchFlipChecks.Src(Path.Combine("Pits", "Suspension", "RM_MapComponent_SuspensionBridges.cs"));
                Assert(notify.Contains("map.mapDrawer?." + both), "can-fail: a toggled square must dirty the Things layer its deck prints in");
                Assert(!notify.Contains("MapMeshDirty(c, MapMeshFlagDefOf.Buildings)") && !around.Contains("MapMeshDirty(n, MapMeshFlagDefOf.Buildings)"), "can-fail: Buildings alone never repaints the deck");
                Assert(around.Contains("MapMeshDirty(n, (ulong)MapMeshFlagDefOf.Things | (ulong)MapMeshFlagDefOf.Buildings)"),
                    "can-fail: the neighbours (anchors' ropes, linked decks) must be repainted on the Things layer too");
            });

            // DRAWBRIDGE_WINCH_DIAGNOSE_UNLINKED_REBUILT (live run6 2026-10-25): a steel one-drag drawbridge destroyed and dragged
            // again on the same squares read winches=1 linked=0: the torn-down record (pruned only every 600 ticks) sat first in
            // the list with the same planned winch square and its winch cleared, and LinkWinch gave it the new winch.
            Case("Drawbridge_WinchRelink_rebuilt_leaf_takes_the_winch", () =>
            {
                RM_DrawbridgeMath.WinchCandidate stale = new RM_DrawbridgeMath.WinchCandidate { Planned = true, Beside = true, Current = false };
                RM_DrawbridgeMath.WinchCandidate fresh = new RM_DrawbridgeMath.WinchCandidate { Planned = true, Beside = true, Current = true };
                Assert(RM_DrawbridgeMath.PickWinchLeaf(new[] { stale, fresh }) == 1, "the rebuilt (current) leaf takes the winch, not the stale one before it");
                // can-fail: the pre-fix rule (every record current) hands it to the first, stale leaf: the run6 linked=0
                RM_DrawbridgeMath.WinchCandidate staleAsOld = stale;
                staleAsOld.Current = true;
                Assert(RM_DrawbridgeMath.PickWinchLeaf(new[] { staleAsOld, fresh }) == 0, "can-fail: with no current test the stale leaf wins (the bug)");
                Assert(RM_DrawbridgeMath.PickWinchLeaf(new[] { stale }) == -1, "a winch beside only a torn-down leaf links nothing");
            });

            Case("Drawbridge_WinchRelink_planned_before_beside_and_live_winch_kept", () =>
            {
                RM_DrawbridgeMath.WinchCandidate beside = new RM_DrawbridgeMath.WinchCandidate { Beside = true, Current = true };
                RM_DrawbridgeMath.WinchCandidate planned = new RM_DrawbridgeMath.WinchCandidate { Planned = true, Current = true };
                RM_DrawbridgeMath.WinchCandidate taken = new RM_DrawbridgeMath.WinchCandidate { Planned = true, Beside = true, Current = true, HasLiveWinch = true };
                Assert(RM_DrawbridgeMath.PickWinchLeaf(new[] { beside, planned }) == 1, "the planned leaf wins over an earlier adjacent one");
                Assert(RM_DrawbridgeMath.PickWinchLeaf(new[] { taken, beside }) == 1, "a leaf already on a live winch is skipped; adjacency is the fallback");
                Assert(RM_DrawbridgeMath.PickWinchLeaf(new[] { taken }) == -1, "one winch per leaf");
                Assert(RM_DrawbridgeMath.PickWinchLeaf(new RM_DrawbridgeMath.WinchCandidate[0]) == -1, "no drawbridge: no link");
            });

            Case("Drawbridge_WinchRelink_shadowed_record_dropped_jetty_kept", () =>
            {
                int[] bridge = { 1, 2, 3, 4, 5, 6 };
                Assert(RM_DrawbridgeMath.ShadowedBy(bridge, new HashSet<int>(bridge)), "a rebuild over every square forgets the old record");
                Assert(RM_DrawbridgeMath.ShadowedBy(new[] { 2, 3 }, new HashSet<int>(bridge)), "a smaller torn-down record inside the new one is forgotten");
                Assert(!RM_DrawbridgeMath.ShadowedBy(bridge, new HashSet<int> { 1, 9, 10 }), "can-fail: a jetty rooted on the anchor shares one square and must not erase the live bridge");
                Assert(!RM_DrawbridgeMath.ShadowedBy(new int[0], new HashSet<int>(bridge)), "an empty record is not 'shadowed' (prune owns it)");
            });

            Case("Drawbridge_WinchRelink_call_sites", () =>
            {
                string db = RiverSwitchFlipChecks.Src(Path.Combine("Pits", "Drawbridge", "RM_Drawbridges.cs"));
                string comp = RiverSwitchFlipChecks.Src(Path.Combine("Pits", "Suspension", "RM_MapComponent_SuspensionBridges.cs"));
                string link = DrawbridgeChecks.Body(db, "public static void LinkWinch(Building_DrawbridgeWinch w)");
                Assert(link.Contains("RM_DrawbridgeMath.PickWinchLeaf(cands)") && link.Contains("current |= comp.RecordAt(h) == r;"),
                    "LinkWinch picks through PickWinchLeaf with Current = the map indexes the hinge anchor to this record");
                Assert(!link.Contains("l.winch = w;"), "can-fail: no first-match link left in LinkWinch");
                string reg = DrawbridgeChecks.Body(comp, "public SuspensionBridgeRecord Register(SuspensionBridgeRecord r)");
                int drop = reg.IndexOf("bridges.RemoveAll(old => RM_DrawbridgeMath.ShadowedBy(Cells(old), cover));", StringComparison.Ordinal);
                Assert(drop >= 0 && drop < reg.IndexOf("bridges.Add(r);", StringComparison.Ordinal), "Register forgets the shadowed records before adding the new one");
            });
        }
    }
}
