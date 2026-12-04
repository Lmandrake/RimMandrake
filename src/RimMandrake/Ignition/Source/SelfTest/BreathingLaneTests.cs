// Offline tests of sc_breathing lane 0's air (bar breathing: "a refuge in clean air lets the lungs clear"; the scene's
// staged_refuge_held row). Live pass 3 dn_calm_air (run 20261203T235708, build d762a805) read lane 0's refuge (28,3) at
// harm 8.6 near tick 37000, far above RM_BreathingRule.AvoidHarm 0.05, while the same 7x5 SmokeField in lane 4 (no roofs)
// read 0.35 on the bank. These cases run the shipped kernels (RM_RoomExchangeKernel, RM_PlumeKernel) on that lane:
//  - a sealed lane (one closed room fed by the field) keeps its smoke, losing only the store decay: conserved and bounded;
//  - the lane with the 49 cells that colonists roofed in pass 3 (trace BuildRoof reserves, tools/roofs.py) keeps its
//    refuge under the avoid level over the whole live clock.
using System;
using System.Collections.Generic;

namespace RimMandrake.Ignition.SelfTest
{
    internal static class BreathingLaneTests
    {
        private const int W = 40;
        private const double FieldPerStep = 1.2;   // Defs/Fixtures/RM_IgnitionFixtures.xml RM_IgnitionFixture_SmokeField <amount>
        private const double AvoidHarm = 0.05;     // RM_BreathingRule.AvoidHarm (the scene's AVOID_HARM)
        private const double StoreKeep = 0.9996;   // RM_RoomExchangeKernel.ExchangeRoom decay per air step (smoke on)

        // lane 0 local cells that pass 3's colonists roofed (BuildRoof reserves, all trace files; last at tick 3381)
        private static readonly int[,] LiveRoofs =
        {
            {2,2},{2,4},{3,4},{4,2},{4,4},{5,1},{5,2},{6,3},{6,5},{7,1},{7,3},{8,3},{8,5},{9,1},{9,3},{11,2},{11,3},{11,4},
            {11,5},{13,4},{14,2},{15,1},{15,5},{16,1},{16,2},{16,3},{17,5},{18,2},{18,4},{18,5},{19,2},{19,4},{19,5},{21,1},
            {21,4},{22,4},{23,1},{24,3},{24,4},{24,5},{25,1},{27,1},{27,2},{27,3},{27,4},{28,1},{28,2},{29,2},{29,4},
        };

        public static void Run(TestRunner t)
        {
            foreach (int ticks in new[] { 20000, 36000 })
            {
                t.RunCase("breathing_lane/sealed_lane_store_conserved_and_bounded_" + ticks, () =>
                {
                    // lane 0's interior, 29 x 5 = 145 cells, as one closed room with no open port: every field cell is inside
                    var room = new RoomDescriptor { RoomId = 1, Area = 145, ContainsCell = _ => true };
                    var rooms = new RM_RoomExchangeKernel();
                    double volume = room.Area / 6.0, mass = 0.0, worstErr = 0.0, worstMass = 0.0;
                    double bound = FieldPerStep * StoreKeep / (1.0 - StoreKeep);   // the fixed point of m' = (m + in) x keep
                    int steps = 0;
                    for (int tick = IgnitionMath.AirStepTicks; tick <= ticks; tick += IgnitionMath.AirStepTicks)
                    {
                        rooms.ExchangeRoom(room, FieldPerStep, _ => 0.0, (_, a) => 0.0);
                        RoomSmokeStore s = rooms.GetOrCreateStore(1);
                        double now = (s.Floor + s.Head + s.Roof) * volume;
                        double expected = (mass + FieldPerStep) * StoreKeep;
                        worstErr = Math.Max(worstErr, Math.Abs(now - expected) / Math.Max(1.0, expected));
                        worstMass = Math.Max(worstMass, now);
                        mass = now;
                        steps++;
                    }
                    RoomSmokeStore end = rooms.GetOrCreateStore(1);
                    Console.WriteLine($"  sealed_lane {ticks}: steps={steps} worst_rel_err={worstErr:G3} (limit 1e-9) mass_end={mass:F1} "
                        + $"worst_mass={worstMass:F1} bound={bound:F1} head_end={end.Head:F2} roof_end={end.Roof:F2} floor_end={end.Floor:F2}");
                    TestRunner.AssertTrue(worstErr <= 1e-9, $"sealed store not conserved: relative error {worstErr:G6} beyond input and decay");
                    TestRunner.AssertTrue(worstMass <= bound + 1e-9, $"sealed store {worstMass:F3} above its fixed point {bound:F3}");
                });
            }

            foreach (var lc in new[]
            {
                new { Name = "live_pass3_roofs", Roofs = true },
                new { Name = "no_roofs", Roofs = false },
            })
            {
                t.RunCase("breathing_lane/refuge_clear_37000_" + lc.Name, () =>
                {
                    LaneResult r = RunLane(lc.Roofs, 37000);
                    Console.WriteLine($"  lane0 {lc.Name}: pockets={r.Pockets} steps={r.Steps} refuge_reads={r.RefugeReads} "
                        + $"refuge_worst={r.RefugeWorst:F4} at tick {r.RefugeWorstTick} (limit {AvoidHarm}) worst_mass_gain={r.WorstGain:G3} (limit 1e-9) "
                        + $"bank_u_6_2 at 1200={r.BankAt1200:F4} worst={r.BankWorst:F3}");
                    TestRunner.AssertTrue(r.WorstGain <= 1e-9, $"lane smoke not conserved: a step added {r.WorstGain:G6} beyond its sources");
                    TestRunner.AssertTrue(r.BankWorst > 0.001, "the active field must produce measurable smoke at the bank");
                    TestRunner.AssertTrue(r.RefugeWorst < AvoidHarm, $"refuge head {r.RefugeWorst:F4} at tick {r.RefugeWorstTick} >= {AvoidHarm}");
                });
            }
        }

        private sealed class LaneResult
        {
            public int Pockets, Steps, RefugeReads, RefugeWorstTick;
            public double WorstGain = double.NegativeInfinity, RefugeWorst, BankAt1200, BankWorst;
        }

        /// <summary>Lane 0 (granite x 0 / 30, z 0 / 6; field x 5..11, z 1..5) in calm air; with roofs, the live roofed cells
        /// are grouped into pockets as Air.BuildPockets groups them (flood fill in cell-index order, id -(first index + 1),
        /// ports the distinct unroofed walkable N/E/S/W neighbours, share 1, no port: no pocket).</summary>
        private static LaneResult RunLane(bool withRoofs, int ticks)
        {
            var map = new FakeMap(W, FuelKind.Bare);
            for (int x = 0; x <= 30; x++) { map.SetFuel(new Cell2(x, 0), FuelKind.Stone); map.SetFuel(new Cell2(x, 6), FuelKind.Stone); }
            for (int z = 0; z <= 6; z++) { map.SetFuel(new Cell2(0, z), FuelKind.Stone); map.SetFuel(new Cell2(30, z), FuelKind.Stone); }
            var roofed = new HashSet<Cell2>();
            if (withRoofs) for (int i = 0; i < LiveRoofs.GetLength(0); i++) roofed.Add(new Cell2(LiveRoofs[i, 0], LiveRoofs[i, 1]));
            var dirs = new[] { new Cell2(0, 1), new Cell2(1, 0), new Cell2(0, -1), new Cell2(-1, 0) };
            var descs = new List<RoomDescriptor>();
            var pocketAt = new Dictionary<Cell2, RoomDescriptor>();
            var seen = new HashSet<Cell2>();
            for (int z0 = 0; z0 <= 6; z0++)
                for (int x0 = 0; x0 <= 30; x0++)
                {
                    var start = new Cell2(x0, z0);
                    if (!roofed.Contains(start) || !seen.Add(start)) continue;
                    var cells = new List<Cell2>();
                    var set = new HashSet<Cell2> { start };
                    var queue = new Queue<Cell2>();
                    queue.Enqueue(start);
                    while (queue.Count > 0)
                    {
                        Cell2 c = queue.Dequeue();
                        cells.Add(c);
                        foreach (Cell2 dv in dirs)
                        {
                            var n = new Cell2(c.X + dv.X, c.Y + dv.Y);
                            if (!roofed.Contains(n) || !seen.Add(n)) continue;
                            set.Add(n); queue.Enqueue(n);
                        }
                    }
                    var d = new RoomDescriptor { RoomId = -(z0 * W + x0 + 1), Area = cells.Count, ContainsCell = c => set.Contains(c) };
                    var ports = new HashSet<Cell2>();
                    foreach (Cell2 c in cells)
                        foreach (Cell2 dv in dirs)
                        {
                            var n = new Cell2(c.X + dv.X, c.Y + dv.Y);
                            if (set.Contains(n) || roofed.Contains(n) || map.BlocksAir(n)) continue;
                            if (ports.Add(n)) d.OpenPorts.Add(new RoomPort(n, 1.0, false));
                        }
                    if (d.OpenPorts.Count == 0) continue;
                    descs.Add(d);
                    foreach (Cell2 c in cells) pocketAt[c] = d;
                }
            var settings = RM_IgnitionSettingsData.ShippedDefaults();
            var plumes = new RM_PlumeKernel();
            var rooms = new RM_RoomExchangeKernel();
            var calm = new WindSample(0.0, 0.0);
            var r = new LaneResult { Pockets = descs.Count };
            double Total()
            {
                double m = 0.0;
                foreach (SmokePuff p in plumes.Puffs) m += p.Mass;
                foreach (RoomDescriptor d in descs)
                    if (rooms.TryGetStore(d.RoomId, out RoomSmokeStore s)) m += (s.Floor + s.Head + s.Roof) * d.Area / 6.0;
                return m;
            }
            double Head(Cell2 c) => pocketAt.TryGetValue(c, out RoomDescriptor pd)
                ? (rooms.TryGetStore(pd.RoomId, out RoomSmokeStore s) ? s.Head : 0.0)
                : plumes.OutdoorDensityAndMaterial(c, out _, out _, map.BlocksAir);
            double prev = 0.0;
            var refuge = new[] { new Cell2(28, 3), new Cell2(28, 4) };
            for (int tick = IgnitionMath.AirStepTicks; tick <= ticks; tick += IgnitionMath.AirStepTicks)
            {
                var em = new List<SmokeEmission>();
                for (int z = 1; z <= 5; z++)
                    for (int x = 5; x <= 11; x++) em.Add(new SmokeEmission(new Cell2(x, z), FieldPerStep / 35.0, SmokeMaterialKind.OrdinaryFire));
                rooms.StepWithPlumes(map, tick, calm, descs, em, plumes, settings);
                r.Steps++;
                double now = Total();
                r.WorstGain = Math.Max(r.WorstGain, now - prev - FieldPerStep);
                prev = now;
                foreach (Cell2 c in refuge)
                {
                    double h = Head(c);
                    r.RefugeReads++;
                    if (h > r.RefugeWorst) { r.RefugeWorst = h; r.RefugeWorstTick = tick; }
                }
                double bank = Head(new Cell2(6, 2));
                if (tick == 1200) r.BankAt1200 = bank;
                r.BankWorst = Math.Max(r.BankWorst, bank);
            }
            return r;
        }
    }
}
