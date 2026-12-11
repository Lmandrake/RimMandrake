// T_PUMP_LIFT_OFFLINE (FlowWorks 0.2.0, bar bigger_pump_serves_more): "A larger pump keeps more outlets running at once and
// lifts from a deeper pool than a small pump ... A sprinkler that is due to spray is served before other ends take the rest."
// Owner ruling (OWNER:1796105717630665211, "Agreed, no hydraulics pressure"): the gain is a RATE shared among the ends plus a
// LIFT depth, not a pressure simulation.
//
// These cases drive the SHIPPED pump methods (Tick, TryDraw, Sources, Drawable and the rate helpers, extracted whole from
// LiquidTypes/Building_LiquidPump.cs by PumpOutflowHarness.targets) and the shipped Verse-free kernel RM_PumpRate.cs against
// the fake map and clock of PumpOutflowHarness.cs. The defs are read from Defs/ (the numbers the game loads).
//
// THE RANGE OF SITUATIONS THE GAME CAN PRODUCE FOR THIS BAR
// What the game varies:
//   - the pump: the small RM_LiquidPump (no RM_PumpExtension: the defaults), the Kludged and the Refurbished (Repaired)
//     pumping station (their RM_PumpExtension); the Wrecked station is a ruin and pumps nothing (no Building_LiquidPump).
//   - what it draws from: a dug square (its floor 1..40 notches deep, RM_DigDepthMath.MaxDigCeiling = 40 = 20 m, any fill
//     from a thin sheet of 1 dL to brim-full), or a natural body (a limited pond of 1..many squares whose ONE surface falls as
//     its stock is drawn; a limitless body reads surface 0, the brim, always). Reached through the pump's own reach or an
//     Intake end on its net.
//   - the intake's state: dry (no water), immersed (surface at or near the brim), exposed (drawn down past the lift).
//   - the demand: 0..many Outflow ends, each with its own room; the net's tanks with no, part or ample room; due sprinkler
//     heads whose pulse needs 1 dL .. more than the whole rate.
//   - power and switches: powered/unpowered, flick, liquidPumpEnabled, the new pumpRateEnabled; pour mode (pours are not
//     charged against the rate, they drain the net).
//   - time: the pump's hash tick inside each 250-tick cycle against each head's tick ((now + thingIDNumber) % 250 == 0)
//     and its nextPulseTick (-1 before the first pulse); any cycle number.
// The regimes these make:
//   R1 surface within the lift (draws), R2 surface past the lift (refuses, status RMFlow_PumpTooDeep), R3 dry (nothing to
//   draw), R4 draining across the lift (stops within one draw of it), R5 demand below the rate (every end fed every cycle),
//   R6 demand above the rate (the rate is shared, a small pump feeds one end a cycle), R7 a due head (its need is reserved
//   from the rate before the ends take the rest; paid whole or not at all), R8 no power / full tanks (nothing moves),
//   R9 the switch off (0.1.0: a flag, no rate, no lift).
// Left out, and why:
//   - the outlet's own kind (channel, spill, body) and hose filling: PumpOutflowChecks owns them; the rate cap sits above them.
//   - the reach radius and footprint of a station: bar works_on_approved_footprints owns them (scope_proposal_0.2.0.md).
//   - real power-grid wiring and the sprinkler's own cell cover: Verse; RM_Sprinkle's use of the kernel is pinned by text
//     (PumpLift_sprinkler_wired) and the live scene sc_pump_station_gain reads it in play.
//   - a pressure simulation: ruled out by the owner (above).
using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Xml.Linq;

namespace RimMandrake.FlowWorks.SelfTest.PumpHarness
{
    internal static class PumpLiftChecks
    {
        const int U = RM_PumpMath.TankUnitsPerLevel;
        // a metre of surface in dL of a one-square column (RM_LevelSolve: 0.5 m per notch of U dL)
        static readonly long DlPerMetre = (long)Math.Round(1.0 / RM_LevelSolve.MetresPerUnit);

        static void Assert(bool ok, string message)
        {
            if (!ok) throw new Exception(message);
        }

        static Building_LiquidPump Fresh()
        {
            RM_LiquidSpill.throwOnRoom = false;
            RM_LiquidSpill.ports.Clear();
            RM_LiquidSpill.attempts.Clear();
            RimMandrakeFlowWorksSettings.liquidPumpEnabled = true;
            RimMandrakeFlowWorksSettings.pumpRateEnabled = true;
            var p = new Building_LiquidPump();
            p.Map.pump = p;
            Find.CurrentMap = p.Map;
            DefDatabase<LiquidDef>.AllDefsListForReading = new() { new() { canalFluid = p.Map.engine.ActiveFluid } };
            return p;
        }

        enum Via { DugReach, DugIntake, PondReach, PondIntake }

        /// <summary>One source square at x = 3: a dug square <paramref name="floorNotches"/> deep holding <paramref name="fillDl"/>
        /// (per square), or a pond of <paramref name="squares"/> squares with that floor and fill per square.</summary>
        static void AddSource(Building_LiquidPump p, Via via, int floorNotches, long fillDl, int squares = 1)
        {
            const int c = 3;
            if (via == Via.DugReach || via == Via.DugIntake)
            {
                p.Map.engine.water[c] = fillDl;
                p.Map.engine.depth[c] = floorNotches;
            }
            else
            {
                p.Map.engine.Stock.body[c] = fillDl * squares;
                p.Map.engine.Stock.bodies[c] = new RM_LiquidBody { cell = c, squares = squares, brimDl = (long)floorNotches * U * squares };
            }
            if (via == Via.DugReach || via == Via.PondReach) p.reach.Add(new(c));
            else p.intakes.Add(new RM_NetPort { Cell = new IntVec3(c) });
        }

        static void AddOutflows(Building_LiquidPump p, int n, long room)
        {
            for (int i = 0; i < n; i++)
            {
                var port = new RM_NetPort { Cell = new IntVec3(100 + i), room = room };
                p.outflows.Add(port);
                RM_LiquidSpill.ports[port.Cell.Value.x] = port;
            }
        }

        static long Held(Building_LiquidPump p) => p.Map.engine.water.Values.Sum() + p.Map.engine.Stock.body.Values.Sum();
        static long Delivered(Building_LiquidPump p) => p.tank.stored + p.hoseStored + p.outflows.Sum(o => o.received);

        /// <summary>The source square's surface below the brim, in dL of a one-square column (0 = brim).</summary>
        static long BelowDl(Building_LiquidPump p)
        {
            const int c = 3;
            if (p.Map.engine.water.ContainsKey(c)) return p.Map.engine.depth[c] * (long)U - p.Map.engine.water[c];
            RM_LiquidBody b = p.Map.engine.Stock.bodies[c];
            return (b.brimDl - p.Map.engine.Stock.body[c]) / b.squares;
        }

        static bool Dry(Building_LiquidPump p) => Held(p) <= 0;

        /// <summary>Read a pump's RM_PumpExtension field from the shipped defs; null when the def has no extension.</summary>
        static string ExtField(string file, string defName, string field)
        {
            string path = Path.Combine(Path.GetDirectoryName(RiverSwitchFlipChecks.SrcPath("RM_PumpMath.cs")), "..", "Defs", file);
            XElement def = XDocument.Load(path).Root.Elements("ThingDef").FirstOrDefault(d => (string)d.Element("defName") == defName);
            Assert(def != null, "def " + defName + " in " + file);
            XElement ext = def.Element("modExtensions")?.Elements("li").FirstOrDefault(li => ((string)li.Attribute("Class") ?? "").EndsWith(".RM_PumpExtension"));
            return ext == null ? null : (string)ext.Element(field) ?? "";
        }

        static (int levels, float lift) Shipped(string file, string defName)
        {
            string lv = ExtField(file, defName, "levelsPerCycle"), lf = ExtField(file, defName, "liftMetres");
            // a def with no extension (or no field) runs on RM_PumpExtension's defaults: 1 level, the small pump's lift
            return (string.IsNullOrEmpty(lv) ? 1 : int.Parse(lv),
                    string.IsNullOrEmpty(lf) ? RM_PumpRate.SmallPumpLiftMetres : float.Parse(lf, System.Globalization.CultureInfo.InvariantCulture));
        }

        const string SmallFile = "LiquidTypes/ThingDefs/RM_LiquidPump.xml", StationFile = "Machinery/RM_PumpingStation.xml";

        public static void Run(Action<string, Action> Case)
        {
            // R1/R2/R3: every source kind and route x weak and strong lift x every floor depth x fills at and around the lift
            Case("PumpLift_lift_sweep", () =>
            {
                int n = 0, bad = 0;
                double deepestDrawn = double.NegativeInfinity, shallowestRefused = double.PositiveInfinity;
                string first = null;
                foreach (float lift in new[] { RM_PumpRate.SmallPumpLiftMetres, 20f })
                foreach (Via via in Enum.GetValues(typeof(Via)))
                foreach (int squares in via == Via.PondReach || via == Via.PondIntake ? new[] { 1, 9 } : new[] { 1 })
                for (int floor = 1; floor <= RM_DigDepthMath.MaxDigCeiling; floor++)
                {
                    long full = (long)floor * U, edge = full - (long)Math.Round(lift * DlPerMetre);
                    foreach (long fill in new[] { 0L, 1L, U / 2, U, full / 2, full - 1, full, edge - 1, edge, edge + 1 }.Distinct())
                    {
                        if (fill < 0 || fill > full) continue;
                        var p = Fresh();
                        AddSource(p, via, floor, fill, squares);
                        p.tank.room = 100 * U;
                        p.Lift(lift);
                        long below = BelowDl(p), held = Held(p);
                        p.Pulse(0, 1);
                        n++;
                        bool wet = fill > 0, within = below * RM_LevelSolve.MetresPerUnit <= lift + 1e-6;
                        bool drew = p.Moved > 0;
                        string why = null;
                        if (drew != (wet && within)) why = "drew=" + drew + " expected " + (wet && within);
                        else if (wet && !within && p.Status != "RMFlow_PumpTooDeep") why = "status '" + p.Status + "' for a pool past the lift";
                        else if (!wet && p.Status != "RMFlow_PumpNothingToDraw") why = "status '" + p.Status + "' for a dry intake";
                        else if (held - Held(p) != Delivered(p)) why = "the pool fell " + (held - Held(p)) + " but the tank gained " + Delivered(p);
                        if (drew) deepestDrawn = Math.Max(deepestDrawn, below * RM_LevelSolve.MetresPerUnit - lift);
                        else if (wet) shallowestRefused = Math.Min(shallowestRefused, below * RM_LevelSolve.MetresPerUnit - lift);
                        if (why != null) { bad++; first ??= via + " sq" + squares + " lift " + lift + " floor " + floor + " fill " + fill + ": " + why; }
                    }
                }
                Console.WriteLine("    worst drawn depth past the lift " + deepestDrawn.ToString("0.#####") + " m (limit <= 0); shallowest refused "
                    + shallowestRefused.ToString("0.#####") + " m past (limit > 0); cases " + n + "; wrong " + bad);
                Assert(bad == 0, bad + " of " + n + " wrong; first: " + first);
            });

            // R4: an intake drained over many cycles stops within one draw past the lift, or runs the pool dry
            Case("PumpLift_exposed_stops", () =>
            {
                int n = 0, bad = 0;
                double worst = double.NegativeInfinity;
                string first = null;
                foreach (float lift in new[] { RM_PumpRate.SmallPumpLiftMetres, 20f })
                foreach (int levels in new[] { 1, 8, 16 })
                foreach (Via via in Enum.GetValues(typeof(Via)))
                foreach (int squares in via == Via.PondReach || via == Via.PondIntake ? new[] { 1, 4 } : new[] { 1 })
                foreach (int floor in new[] { 1, 10, 16, 17, 30, RM_DigDepthMath.MaxDigCeiling })
                {
                    var p = Fresh();
                    AddSource(p, via, floor, (long)floor * U, squares);
                    p.tank.room = int.MaxValue / 2;
                    p.Lift(lift);
                    long start = Held(p);
                    int cycle = 0, before;
                    do
                    {
                        before = p.Moved;
                        p.Pulse(cycle++, levels);
                    } while (p.Moved > before && cycle < 2000);
                    n++;
                    double past = BelowDl(p) * RM_LevelSolve.MetresPerUnit - lift;
                    double step = U * RM_LevelSolve.MetresPerUnit / squares;   // one draw lowers the surface this far
                    string why = null;
                    if (start - Held(p) != Delivered(p)) why = "not conserved";
                    else if (floor * U * RM_LevelSolve.MetresPerUnit <= lift + step + 1e-6)
                    {
                        // the floor lies within the lift, or within the one draw taken while the surface still stood within it
                        if (!Dry(p) || p.Status != "RMFlow_PumpNothingToDraw") why = "a pool within reach was not drawn dry (" + p.Status + ")";
                    }
                    else
                    {
                        worst = Math.Max(worst, past - step);
                        if (!(past > 1e-9 && past <= step + 1e-9)) why = "stopped " + past + " m past the lift (step " + step + ")";
                        else if (p.Status != "RMFlow_PumpTooDeep") why = "status '" + p.Status + "'";
                    }
                    if (why != null) { bad++; first = (first == null ? "" : first + " | ") + via + " sq" + squares + " lift " + lift + " levels " + levels + " floor " + floor + " cycles " + cycle + ": " + why; }
                }
                Console.WriteLine("    worst stop past (lift + one draw) " + worst.ToString("0.#####") + " m (limit <= 0); pools " + n + "; wrong " + bad);
                Assert(bad == 0, bad + " of " + n + " wrong; first: " + first);
            });

            // R5/R6 + the shipped numbers: the station feeds a set of outflows a small pump cannot, and draws from a pool too deep for it
            Case("PumpLift_station_serves_more_ends", () =>
            {
                Assert(ExtField(SmallFile, "RM_LiquidPump", "levelsPerCycle") == null, "the small pump runs on RM_PumpExtension's defaults");
                var small = Shipped(SmallFile, "RM_LiquidPump");
                var kludged = Shipped(StationFile, "RM_PumpingStation_Kludged");
                var refurb = Shipped(StationFile, "RM_PumpingStation_Repaired");
                // scope_proposal_0.2.0.md:211 (owner-approved): "Repaired moves 16 times the small pump. Kludged moves 8 times."
                Assert(refurb.levels == 16 * small.levels && kludged.levels == 8 * small.levels,
                    "rate ratio: Refurbished " + refurb.levels + ", Kludged " + kludged.levels + ", small " + small.levels + " (owner: 16x, 8x)");
                // the station lifts from the deepest dig (RM_DigDepthMath.MaxDigCeiling notches of 0.5 m)
                double deepest = RM_DigDepthMath.MaxDigCeiling * U * RM_LevelSolve.MetresPerUnit;
                Assert(Math.Abs(refurb.lift - deepest) < 1e-6 && Math.Abs(kludged.lift - deepest) < 1e-6 && small.lift < deepest,
                    "lift: Refurbished " + refurb.lift + ", Kludged " + kludged.lift + ", small " + small.lift + " m (deepest dig " + deepest + " m)");
                int n = 0, bad = 0, gapEnds = 0;
                string first = null;
                foreach (var (name, pump) in new[] { ("small", small), ("Kludged", kludged), ("Refurbished", refurb) })
                for (int ends = 1; ends <= 24; ends++)
                {
                    var p = Fresh();
                    AddSource(p, Via.PondReach, RM_DigDepthMath.MaxDigCeiling, (long)RM_DigDepthMath.MaxDigCeiling * U, 25);
                    AddOutflows(p, ends, 1000L * U);
                    p.Lift(pump.lift);
                    var fedEvery = new HashSet<int>(Enumerable.Range(0, ends));
                    for (int cycle = 0; cycle < 4; cycle++)
                    {
                        long[] before = p.outflows.Select(o => o.received).ToArray();
                        p.Pulse(cycle, pump.levels);
                        int fed = 0;
                        for (int i = 0; i < ends; i++)
                        {
                            if (p.outflows[i].received > before[i]) fed++;
                            else fedEvery.Remove(i);
                        }
                        n++;
                        if (fed != Math.Min(pump.levels, ends)) { bad++; first ??= name + " " + ends + " ends cycle " + cycle + ": fed " + fed; }
                    }
                    bool keeps = fedEvery.Count == ends;
                    if (keeps != (ends <= pump.levels)) { bad++; first ??= name + " " + ends + " ends: keeps every end fed=" + keeps; }
                    if (name == "Refurbished" && keeps && ends > small.levels) gapEnds++;
                }
                // a pool between the two lifts: the station draws, the small pump refuses
                int deep = 0;
                for (long belowDl = 0; belowDl <= RM_DigDepthMath.MaxDigCeiling * (long)U - 1; belowDl += U / 4)
                foreach (var (name, pump) in new[] { ("small", small), ("Refurbished", refurb) })
                {
                    var p = Fresh();
                    AddSource(p, Via.DugReach, RM_DigDepthMath.MaxDigCeiling, RM_DigDepthMath.MaxDigCeiling * (long)U - belowDl);
                    p.tank.room = 100 * U;
                    p.Lift(pump.lift);
                    p.Pulse(0, pump.levels);
                    n++;
                    bool expect = belowDl * RM_LevelSolve.MetresPerUnit <= pump.lift + 1e-6;
                    if ((p.Moved > 0) != expect) { bad++; first ??= name + " pool " + belowDl * RM_LevelSolve.MetresPerUnit + " m: drew " + (p.Moved > 0); }
                    if (name == "Refurbished" && expect && belowDl * RM_LevelSolve.MetresPerUnit > small.lift + 1e-6) deep++;
                }
                Console.WriteLine("    ends the Refurbished keeps fed past the small pump " + gapEnds + " (limit >= 1); pool depths only it draws " + deep
                    + " (limit >= 1); readings " + n + "; wrong " + bad);
                Assert(bad == 0 && gapEnds >= 1 && deep >= 1, bad + " of " + n + " wrong; first: " + first);
            });

            // R8: no power, the pump switched off in Mod Settings, full tanks: nothing moves and the pool keeps its stock
            Case("PumpLift_lost_power_and_full_tanks", () =>
            {
                int n = 0, bad = 0;
                long worstMoved = 0;
                string first = null;
                foreach (int levels in new[] { 1, 8, 16 })
                foreach (Via via in Enum.GetValues(typeof(Via)))
                foreach (string why in new[] { "unpowered", "setting off", "tanks full", "tank room 500" })
                {
                    var p = Fresh();
                    AddSource(p, via, 4, 4L * U);
                    p.tank.room = why == "tanks full" ? 0 : why == "tank room 500" ? 500 : 100 * U;
                    if (why == "unpowered") p.on = false;
                    if (why == "setting off") RimMandrakeFlowWorksSettings.liquidPumpEnabled = false;
                    long held = Held(p);
                    p.Pulse(0, levels);
                    RimMandrakeFlowWorksSettings.liquidPumpEnabled = true;
                    n++;
                    long moved = held - Held(p), expect = why == "tank room 500" ? 500 : 0;
                    worstMoved = Math.Max(worstMoved, Math.Abs(moved - expect));
                    string w = null;
                    if (moved != expect || Delivered(p) != expect) w = "moved " + moved + " delivered " + Delivered(p) + " expected " + expect;
                    else if (expect == 0 && why != "tanks full" && !string.IsNullOrEmpty(p.Status)) w = "an idle pump reports '" + p.Status + "'";
                    if (w != null) { bad++; first ??= via + " levels " + levels + " " + why + ": " + w; }
                }
                Console.WriteLine("    worst |moved - expected| " + worstMoved + " dL (limit 0); cases " + n + "; wrong " + bad);
                Assert(bad == 0, bad + " of " + n + " wrong; first: " + first);
            });

            // R7: a due head's need is reserved from the rate; the ends take only the rest; the head is then paid whole
            Case("PumpLift_due_sprinkler_first", () =>
            {
                int n = 0, bad = 0;
                long worst = long.MinValue;
                string first = null;
                foreach (int levels in new[] { 1, 2, 4, 8, 16 })
                foreach (bool headFirst in new[] { false, true })
                {
                    int rate = RM_PumpRate.RateDl(levels);
                    foreach (int need in new[] { 0, 1, 125, U / 2, U - 1, U, U + 1, 3 * U, rate - 1, rate, rate + 5 }.Distinct())
                    {
                        if (need < 0) continue;
                        var p = Fresh();
                        AddSource(p, Via.PondReach, RM_DigDepthMath.MaxDigCeiling, (long)RM_DigDepthMath.MaxDigCeiling * U, 25);
                        AddOutflows(p, 20, 1000L * U);
                        p.tank.room = 1000 * U;
                        p.Lift(20f);
                        bool paid;
                        if (headFirst)
                        {
                            // the head ticks before the pump in this cycle: it opens the cycle and pays first
                            p.ledger.Open(0, rate);
                            paid = RM_PumpRate.PayPulse(new[] { p.ledger }, need);
                            p.dueReserve = 0;
                            p.Pulse(0, levels);
                        }
                        else
                        {
                            p.dueReserve = RM_PumpRate.Reservable(need, rate);   // what DueReserveDl holds for this one head
                            p.Pulse(0, levels);
                            paid = RM_PumpRate.PayPulse(new[] { p.ledger }, need);
                        }
                        n++;
                        bool canPay = need <= rate;
                        // a head this pump can pay is served first; one it never can is not held for, and the ends take it all
                        long ends = Delivered(p), expect = canPay ? rate - need : rate;
                        worst = Math.Max(worst, ends - expect);
                        string w = null;
                        if (ends != expect) w = "the ends took " + ends + " dL, expected " + expect + " (rate " + rate + ")";
                        else if (paid != canPay) w = "the head was " + (paid ? "" : "not ") + "paid";
                        else if (paid && p.ledger.Spent != (headFirst ? need + ends : ends + need)) w = "ledger spent " + p.ledger.Spent;
                        else if (paid && p.ledger.Reserved != 0) w = "reservation left " + p.ledger.Reserved;
                        if (w != null) { bad++; first ??= "levels " + levels + " need " + need + (headFirst ? " head first" : " pump first") + ": " + w; }
                        // the next cycle opens a fresh rate: the ends get it all again
                        long before = Delivered(p);
                        p.dueReserve = 0;
                        p.Pulse(1, levels);
                        n++;
                        if (Delivered(p) - before != rate) { bad++; first ??= "levels " + levels + " need " + need + ": next cycle moved " + (Delivered(p) - before); }
                    }
                }
                Console.WriteLine("    worst (ends' take - (rate - payable due need)) " + worst + " dL (limit 0); cycles " + n + "; wrong " + bad);
                Assert(bad == 0, bad + " of " + n + " wrong; first: " + first);
            });

            // R7 timing: the due test the pump uses agrees with a tick-by-tick replay of RM_MapComponent_Sprinklers + RareTick
            Case("PumpLift_due_window_kernel", () =>
            {
                int n = 0, bad = 0;
                string first = null;
                const int C = RM_PumpMath.CycleTicks;
                for (int id = 0; id < 3 * C; id += 7)
                for (int now = 0; now < 3 * C; now += 11)
                foreach (int next in new[] { -1, 0, now - 300, now - 1, now, now + 1, now + 120, now + 249, now + 250, now + 2500 })
                {
                    int w0 = now / C * C;
                    bool oracle = false;
                    for (int t = now; t < w0 + C; t++)
                    {
                        if ((t + id) % C == 0 && (next < 0 || t >= next)) oracle = true;
                    }
                    n += 2;   // two reads per (id, now, next): the due test and the head's tick
                    if (RM_PumpRate.DueIn(now, id, next) != oracle) { bad++; first ??= "id " + id + " now " + now + " next " + next + ": oracle " + oracle; }
                    int t0 = RM_PumpRate.HeadTickIn(w0, id);
                    if (t0 < w0 || t0 >= w0 + C || (t0 + id) % C != 0) { bad++; first ??= "HeadTickIn(" + w0 + "," + id + ") = " + t0; }
                }
                Console.WriteLine("    mismatches " + bad + " (limit 0); reads " + n);
                Assert(bad == 0, bad + " of " + n + " wrong; first: " + first);
            });

            // R7 payment: whole or nothing, the home pump first, its reservation released
            Case("PumpLift_pulse_pay_split", () =>
            {
                int n = 0, bad = 0;
                string first = null;
                foreach (int homeRate in new[] { U, 4 * U })
                foreach (int homeSpent in new[] { 0, U / 2, homeRate })
                foreach (int reserved in new[] { 0, 125, U / 4 })
                foreach (int otherRate in new[] { -1, 0, U, 16 * U })
                foreach (int need in new[] { 0, 1, 125, U / 4, U / 2, U, 2 * U, 5 * U, 17 * U, 30 * U })
                {
                    var home = new RM_PumpLedger();
                    home.Open(7, homeRate);
                    home.Reserve(reserved);
                    home.TakeFlow(Math.Min(homeSpent, Math.Max(0, homeRate - reserved)));
                    var list = new List<RM_PumpLedger> { home };
                    if (otherRate >= 0)
                    {
                        var other = new RM_PumpLedger();
                        other.Open(7, otherRate);
                        list.Add(other);
                    }
                    long room = list.Sum(l => (long)Math.Max(0, l.Rate - l.Spent));
                    int[] spent0 = list.Select(l => l.Spent).ToArray();
                    int res0 = home.Reserved;
                    bool can = RM_PumpRate.CanPay(list, need), paid = RM_PumpRate.PayPulse(list, need);
                    n++;
                    string w = null;
                    if (can != (need <= room) || paid != can) w = "can " + can + " paid " + paid + " room " + room;
                    else if (!paid && (list.Select(l => l.Spent).Where((s, i) => s != spent0[i]).Any() || home.Reserved != res0)) w = "a refused pulse changed a ledger";
                    else if (paid && list.Sum(l => (long)l.Spent) - spent0.Sum(s => (long)s) != need) w = "charged " + (list.Sum(l => (long)l.Spent) - spent0.Sum(s => (long)s));
                    else if (paid && list.Any(l => l.Spent > l.Rate)) w = "a ledger overspent";
                    else if (paid && home.Reserved != Math.Max(0, res0 - need)) w = "home reservation " + home.Reserved;
                    else if (paid && list.Count > 1 && list[1].Spent > 0 && home.Spent < home.Rate) w = "charged the other pump before the home pump was spent";
                    if (w != null) { bad++; first ??= "home " + homeRate + "/" + homeSpent + "/" + reserved + " other " + otherRate + " need " + need + ": " + w; }
                }
                Console.WriteLine("    wrong payments " + bad + " (limit 0); cases " + n);
                Assert(bad == 0, bad + " of " + n + " wrong; first: " + first);
            });

            Case("PumpLift_other_pump_reservation_is_protected", () =>
            {
                var home = new RM_PumpLedger();
                var other = new RM_PumpLedger();
                home.Open(9, U);
                other.Open(9, U);
                other.Reserve(8000);
                other.TakeFlow(2000);
                var pair = new[] { home, other };
                Assert(!RM_PumpRate.CanPay(pair, 12000) && !RM_PumpRate.PayPulse(pair, 12000),
                    "the earlier head used capacity reserved for a different pump's head");
                Assert(home.Spent == 0 && other.Spent == 2000 && other.Reserved == 8000,
                    "a refused pulse changed the ledgers");
                Assert(RM_PumpRate.PayPulse(new[] { other }, 8000) && other.Spent == U,
                    "the later head could not spend its own reservation");
            });

            // R9: pumpRateEnabled off is 0.1.0: no lift, no reservation, levels x one notch a cycle
            Case("PumpLift_switch_off_is_010", () =>
            {
                int n = 0, bad = 0;
                string first = null;
                foreach (int levels in new[] { 1, 4, 16 })
                foreach (Via via in Enum.GetValues(typeof(Via)))
                foreach (int need in new[] { 0, U, 100 * U })
                {
                    var p = Fresh();
                    RimMandrakeFlowWorksSettings.pumpRateEnabled = false;
                    AddSource(p, via, RM_DigDepthMath.MaxDigCeiling, 100L * U / 2, 1);   // 2.5 m of water in a 20 m pit: past a small lift
                    p.tank.room = 1000 * U;
                    p.dueReserve = need;
                    long held = Held(p);
                    p.Pulse(0, levels);
                    n++;
                    if (held - Held(p) != (long)levels * U || p.Status == "RMFlow_PumpTooDeep") { bad++; first ??= via + " levels " + levels + " need " + need + ": moved " + (held - Held(p)) + " status " + p.Status; }
                    RimMandrakeFlowWorksSettings.pumpRateEnabled = true;
                }
                Console.WriteLine("    wrong " + bad + " (limit 0); cases " + n);
                Assert(bad == 0, bad + " of " + n + " wrong; first: " + first);
            });

            // the Verse-bound call sites that put the kernel in play (the decisions themselves are run above)
            // set_liquid_per_tank_and_outlet, the outflow hose (RIMMANDRAKE_ADD_OUTFLOW_HOSE_LIQUID_CHOICE): an Outflow end set to a liquid
            // lets no other liquid out; unset, or the picker switched off, is 0.1.0. The pump's complete shipped TryDraw runs.
            Case("PumpLift_outflow_end_liquid_choice", () =>
            {
                int n = 0, bad = 0;
                string first = null;
                foreach (bool pickerOn in new[] { true, false })
                foreach (string chosen in new string[] { null, "water", "chemfuel" })
                foreach (bool tankRoom in new[] { false, true })
                {
                    var p = Fresh();
                    RimMandrakeFlowWorksSettings.liquidPickerEnabled = pickerOn;
                    AddSource(p, Via.PondReach, RM_DigDepthMath.MaxDigCeiling, (long)RM_DigDepthMath.MaxDigCeiling * U, 25);
                    AddOutflows(p, 1, 1000L * U);
                    p.outflows[0].chosen = chosen;
                    p.tank.room = tankRoom ? 100 * U : 0;
                    p.Pulse(0, 1);
                    RimMandrakeFlowWorksSettings.liquidPickerEnabled = true;
                    bool allowed = !pickerOn || chosen == null || chosen == "water";
                    n++;
                    if ((p.outflows[0].received > 0) != allowed)
                    {
                        bad++;
                        first ??= $"picker {pickerOn} end '{chosen}' (water drawn): the end received {p.outflows[0].received} dL, expected " + (allowed ? "some" : "none");
                    }
                    // a refused end leaves the level to the tank when the tank has room; the pump never moves the wrong liquid out
                    if (!allowed && tankRoom && p.tank.stored <= 0) { bad++; first ??= $"end '{chosen}' refused water and the tank got nothing"; }
                    if (!allowed && !tankRoom && Delivered(p) != 0) { bad++; first ??= $"end '{chosen}' refused water yet {Delivered(p)} dL moved"; }
                }
                Console.WriteLine("    outflow-end readings " + n + "; wrong " + bad);
                Assert(bad == 0, bad + " of " + n + " wrong; first: " + first);
            });

            Case("PumpLift_sprinkler_wired", () =>
            {
                string sprinkle = RiverSwitchFlipChecks.Src("Sprinklers/RM_Sprinkle.cs");
                RiverSwitchFlipChecks.Has(sprinkle, @"pumpRateEnabled && !RM_PumpRate\.CanPay\(pumps, r\.need\)\)\s*\{?\s*r\.state = RM_SprinklerState\.PumpBusy",
                    "a head whose pumps cannot pay its whole pulse this cycle is PumpBusy (switch on only)");
                RiverSwitchFlipChecks.Has(sprinkle, @"RM_LiquidTransfer\.Move\(.*RM_PumpRate\.PayPulse\(pumps, r\.need\)", "a paid pulse is charged to its pumps after the move");
                string pump = RiverSwitchFlipChecks.Src("LiquidTypes/Building_LiquidPump.cs");
                RiverSwitchFlipChecks.Has(pump, @"ledger\.Reserve\(DueReserveDl\(\)\)", "the pump reserves its due heads before the ends take the rest");
                RiverSwitchFlipChecks.Has(pump, @"RM_PumpRate\.DueIn\(now, \w+\.parent\.thingIDNumber, \w+\.nextPulseTick\)", "the due test is the kernel's");
                RiverSwitchFlipChecks.Has(pump, @"public float liftMetres = RM_PumpRate\.SmallPumpLiftMetres;", "the extension's lift defaults to the small pump's");
                RiverSwitchFlipChecks.Has(RiverSwitchFlipChecks.Src("Sprinklers/CompRM_SprinklerHead.cs"), @"case RM_SprinklerState\.PumpBusy:", "the head says why it did not spray");
                string mod = RiverSwitchFlipChecks.Src("RimMandrakeFlowWorksMod.cs");
                RiverSwitchFlipChecks.Has(mod, @"public static bool pumpRateEnabled = true;", "the switch defaults on");
                RiverSwitchFlipChecks.Has(mod, @"Scribe_Values\.Look\(ref pumpRateEnabled, ""pumpRateEnabled"", true\)", "the switch is saved");
                RiverSwitchFlipChecks.Has(mod, @"CheckboxLabeled\(""[^""]+"", ref pumpRateEnabled,", "the switch has a checkbox");
                Console.WriteLine("    call sites missing 0 (limit 0); pins read 9");
            });
        }
    }
}
