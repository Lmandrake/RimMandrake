// Complete shipping Tick/TryDraw/TryPour/source-selection methods are extracted at build time.
// Doubles below model engine boundaries only: fixed reach/adjacency, excavation/body ledgers,
// outlet capacity/refusal, tank capacity and hose storage. Production PumpNext, PumpMath and
// LiquidTransfer run unchanged. This does not simulate terrain, topology discovery, Unity or scheduling.
using System;
using System.Collections.Generic;
using System.Linq;
using RimMandrake.FlowWorks.Machinery;

namespace RimMandrake.FlowWorks.SelfTest.PumpHarness
{
    internal record struct IntVec3(int x, int z = 0)
    {
        public IntVec3(int x, int y, int z) : this(x, z) { }
        public Building GetFirstBuilding(Map map) => map.pump;
        public static readonly IntVec3 Invalid = new(-1);
        public bool InBounds(Map map) => x >= 0;
    }
    internal class CellIndices
    {
        public int CellToIndex(IntVec3 cell) => cell.x;
    }
    internal class Map
    {
        public Building_LiquidPump pump;
        public CellIndices cellIndices = new();
        public EdificeGrid edificeGrid = new();
        public RM_MapComponent_Excavation engine;
        public Map() => engine = new RM_MapComponent_Excavation(this);
    }
    internal class EdificeGrid
    {
        public readonly HashSet<IntVec3> shutSluices = new();
        public bool this[IntVec3 cell] => shutSluices.Contains(cell);
    }
    internal static class RM_FlowDoorRules
    {
        public static bool SealsLiquid(bool edifice) => edifice;
    }
    internal class FluidDef
    {
        public string label = "water";
    }
    internal class LiquidDef
    {
        public FluidDef canalFluid;
        public string label = "water";
        public string defName = "water";
    }
    internal static class DefDatabase<T>
    {
        public static List<T> AllDefsListForReading = new();
    }
    internal static class Translation
    {
        public static string Translate(this string text, params object[] args) => text;
    }
    internal static class Messages
    {
        public static void Message(string text, Building thing, object type, bool historical) { }
    }
    internal static class MessageTypeDefOf
    {
        public static readonly object NeutralEvent = new();
    }
    internal static class Find
    {
        public static Map CurrentMap;
        internal class Clock { public int TicksGame; }
        public static Clock TickManager = new();
    }
    internal class Building
    {
        protected virtual void Tick() { }
    }
    internal static class TickBoundary
    {
        public static bool IsHashIntervalTick(this Building_LiquidPump pump, int interval) => true;
    }
    internal static class RimMandrakeFlowWorksSettings
    {
        public static bool liquidPumpEnabled = true;
        public static bool pumpRateEnabled = true;   // bigger_pump_serves_more (PumpLiftChecks)
        public static bool liquidPickerEnabled = true;   // set_liquid_per_tank_and_outlet: the production switch is RM_MachinerySettings.liquidPickerEnabled
    }
    internal static class Hose
    {
        internal static class RM_HoseSettings
        {
            public static int DumpUnitsPerCycle;
            public static bool tankModesEnabled = true;
        }
    }
    internal class Power
    {
        internal class Properties { public float PowerConsumption = 10; }
        public Properties Props = new();
        public float PowerOutput;
    }
    internal class Extension { public int levelsPerCycle = 1; public float liftMetres = RM_PumpRate.SmallPumpLiftMetres; }
    // PumpLiftChecks: a pond of `squares` squares whose stock is `brimDl` when brim-full; its one surface (dL per square,
    // 0 = brim, negative below) is what the stock lacks of the brim spread over its squares (RM_LiquidStock.SurfaceHeightOf)
    internal class RM_LiquidBody { public FluidDef fluid; public int cell, squares = 1; public long brimDl; }
    internal class Stock
    {
        public Dictionary<int, long> body = new();
        public FluidDef fluid;
        public long SupplyDl(Map map, IntVec3 cell, int units, RM_MapComponent_Excavation ex) => Math.Min(units, body.GetValueOrDefault(cell.x));
        public Dictionary<int, RM_LiquidBody> bodies = new();
        public RM_LiquidBody BodyAt(Map map, IntVec3 cell, RM_MapComponent_Excavation ex) => bodies.GetValueOrDefault(cell.x);
        public double SurfaceHeightOf(Map map, RM_LiquidBody b, RM_MapComponent_Excavation owner) => b == null ? 0.0 : (body.GetValueOrDefault(b.cell) - b.brimDl) / (double)b.squares;
        public bool TryDebitDl(Map map, IntVec3 cell, int amount, RM_MapComponent_Excavation ex)
        {
            if (body.GetValueOrDefault(cell.x) < amount) return false;
            body[cell.x] -= amount;
            return true;
        }
        public long CreditDl(Map map, IntVec3 cell, int amount, RM_MapComponent_Excavation ex)
        {
            body[cell.x] = body.GetValueOrDefault(cell.x) + amount;
            return amount;
        }
    }
    internal class RM_MapComponent_Excavation
    {
        private readonly Map map;
        public Dictionary<int, long> water = new();
        public Dictionary<int, long> capacity = new();
        public Dictionary<int, FluidDef> fluids = new();
        public HashSet<int> refuseTake = new();
        public int takeCalls;
        public FluidDef ActiveFluid = new();
        public Stock Stock = new();
        public RM_MapComponent_Excavation(Map map) => this.map = map;
        public bool IsExcavated(IntVec3 cell) => water.ContainsKey(cell.x);
        public bool IsSourceCell(IntVec3 cell) => Stock.body.ContainsKey(cell.x);
        public long WaterDlAt(IntVec3 cell) => water.GetValueOrDefault(cell.x);
        // PumpLiftChecks: a dug square's floor in notches; its surface as the engine reads it (0 = brim, negative below, NaN dry)
        public Dictionary<int, int> depth = new();
        public float WaterSurfaceMetresAt(IntVec3 cell) => WaterDlAt(cell) <= 0 ? float.NaN
            : (float)RM_LevelSolve.Metres(WaterDlAt(cell) - depth.GetValueOrDefault(cell.x) * (long)RM_LevelSolve.U);
        public FluidDef FluidAt(IntVec3 cell) => fluids.GetValueOrDefault(cell.x, ActiveFluid);
        public long TryTakeDl(IntVec3 cell, int amount, out FluidDef fluid)
        {
            fluid = ActiveFluid;
            takeCalls++;
            if (amount <= 0) return 0;
            if (refuseTake.Contains(cell.x) || WaterDlAt(cell) < amount) return 0;
            water[cell.x] -= amount;
            return amount;
        }
        public long RoomDlAt(IntVec3 cell) => capacity.GetValueOrDefault(cell.x, long.MaxValue) - WaterDlAt(cell);
        // as PlanPour: a shut sluice's square takes a pour (its panel seals one edge, RIMMANDRAKE_SEAL_SLUICE_AT_ITS_PANEL_NOT_ITS_SQUARE)
        public long PourRoomDl(IntVec3 cell, FluidDef fluid, long want) =>
            !RM_StockMath.FluidsCompatible(WaterDlAt(cell) > 0, FluidAt(cell), fluid)
                ? 0 : Math.Min(want, Math.Max(0, RoomDlAt(cell)));
        public bool TryPourLevel(IntVec3 cell, FluidDef fluid) => TryPourDl(cell, fluid, RM_PumpMath.TankUnitsPerLevel);
        public void NoteDriverBackedUp(IntVec3 cell) { }
        public bool TryPourDl(IntVec3 cell, FluidDef fluid, long amount)
        {
            if (PourRoomDl(cell, fluid, amount) != amount) return false;
            deliveredFluid = fluid;
            fluids[cell.x] = fluid;
            water[cell.x] = WaterDlAt(cell) + amount;
            return true;
        }
        public FluidDef deliveredFluid;
    }
    internal static class RM_SuperdeepTrap
    {
        public static RM_MapComponent_Excavation EngineOf(Map map) => map.engine;
    }
    internal record TargetInfo(IntVec3 cell, Map map);
    internal static class GenAdj
    {
        public static IntVec3[] IntakeNeighbors = Array.Empty<IntVec3>();
        public static IEnumerable<IntVec3> CellsAdjacent8Way(TargetInfo target) => IntakeNeighbors;
    }
    internal enum RM_FreeEndRole { Intake, Outflow }
    internal enum RM_OutletKind { Blocked, Channel, Body }
    internal enum RM_TankMode { Store, Dump }
    internal class RM_NetPort
    {
        public object Reel = new object();
        public IntVec3? Cell;
        public long room = 10000, received;
        public bool refuse;
        public string chosen;   // the hose end's liquid choice (CompHoseReel.chosenLiquid's defName); null = unset
    }
    internal class Building_LiquidTank
    {
        public int room, storedUnits;
        public int stored => storedUnits;
        public LiquidDef storedLiquid;
        public RM_TankMode EffectiveMode;
        public object mutationActor;
        public bool CanAccept(LiquidDef liquid, int amount) => room >= amount;
        public bool CanProvide(int amount) => storedLiquid != null && amount > 0 && storedUnits >= amount;
        public bool TryAddLiquid(LiquidDef liquid, int amount)
        {
            if (!CanAccept(liquid, amount)) return false;
            mutationActor = RM_LiquidTheft.Current;
            room -= amount;
            storedLiquid = liquid;
            storedUnits += amount;
            return true;
        }
        public bool TryRemoveLiquid(int amount)
        {
            if (!CanProvide(amount)) return false;
            mutationActor = RM_LiquidTheft.Current;
            storedUnits -= amount;
            if (storedUnits == 0) storedLiquid = null;
            room += amount;
            return true;
        }
    }
    internal static class Sheet
    {
        internal static class RM_MapComponent_Sheet
        {
            public static bool PumpSpillOutlet(Map map, List<IntVec3> cells, List<(int, bool, FluidDef)> data,
                int units, FluidDef fluid, out IntVec3 outlet)
            {
                outlet = IntVec3.Invalid;
                return false;
            }
            public static RM_TransferLeg SpillLeg(Map map, IntVec3 outlet, FluidDef fluid, RM_SheetMath.Source source)
                => throw new InvalidOperationException("No sheet outlet in this fixture");
        }
    }
    internal static class RM_LiquidSpill
    {
        public static Dictionary<int, RM_NetPort> ports = new();
        public static List<string> attempts = new();
        public static bool throwOnRoom;
        public static RM_OutletKind Outlet(Map map, RM_MapComponent_Excavation ex, IntVec3 end, LiquidDef liquid, FluidDef fluid, out IntVec3 cell)
        {
            cell = end;
            return RM_OutletKind.Channel;
        }
        public static long OutletRoomDl(RM_MapComponent_Excavation ex, RM_OutletKind kind, IntVec3 cell, FluidDef fluid, int units)
        {
            if (throwOnRoom) throw new InvalidOperationException("injected engine failure");
            attempts.Add("room:" + cell.x);
            return Math.Min(units, ports[cell.x].room);
        }
        public static bool WholeLevels(RM_OutletKind kind) => false;
        public static RM_TransferLeg OutletLeg(Map map, RM_MapComponent_Excavation ex, RM_OutletKind kind, IntVec3 cell, LiquidDef liquid, FluidDef fluid)
        {
            var port = ports[cell.x];
            return RM_TransferLeg.World(k => port.room >= k, k =>
            {
                if (port.refuse) return false;
                port.room -= k;
                port.received += k;
                return true;
            });
        }
    }
    internal static class RM_LiquidNet
    {
        public static List<RM_NetPort> PortsOf(Building_LiquidPump pump, RM_FreeEndRole role) => Machinery.RM_LiquidNet.PortsOf(pump, role);
        public static bool TooLarge(Building_LiquidPump pump) => false;
        /// <summary>The double of RM_LiquidNet.OutflowAllows: the end's choice, the real kernel's rule.</summary>
        public static bool OutflowAllows(RM_NetPort port, LiquidDef liquid) =>
            RM_LiquidPickerMath.OutflowAllows(RimMandrakeFlowWorksSettings.liquidPickerEnabled, port?.chosen, liquid?.defName);
        public static int HoseNeed(Building_LiquidPump pump, IEnumerable<object> ports, LiquidDef liquid) => pump.hoseNeed;
        public static bool FillRoutes(Building_LiquidPump pump, object[] ports, LiquidDef liquid, int amount)
        {
            pump.hoseStored += amount;
            pump.hoseNeed = Math.Max(0, pump.hoseNeed - amount);
            return true;
        }
    }
    internal partial class Building_LiquidPump : Building
    {
        public Map Map = new();
        public List<IntVec3> reach = new();
        public List<RM_NetPort> intakes = new(), outflows = new();
        public Building_LiquidTank tank = new();
        public readonly List<Building_LiquidTank> connectedTanks = new();
        public int Moved, lastMovedUnits, hoseNeed, hoseStored;
        public bool pourMode, on = true;
        // bigger_pump_serves_more: the rate ledger and the too-deep flag are production fields; DueReserveDl reads the
        // sprinkler heads on the net (Verse), so the fixture sets the due reservation directly
        public readonly RM_PumpLedger ledger = new();
        public bool tooDeep;
        public int dueReserve;
        private int DueReserveDl() => dueReserve;
        public void Lift(float metres) => Ext.liftMetres = metres;
        private bool Running => on && RimMandrakeFlowWorksSettings.liquidPumpEnabled;
        private Power power = new();
        private Extension Ext = new();
        private readonly HashSet<int> usedOutflows = new(), deadSources = new();
        private int cycle;
        private bool filledPastOutflow, circle;
        private string lastLiquidLabel, lastStatus, warning;
        private static readonly System.Runtime.CompilerServices.ConditionalWeakTable<Map, object> toldPourNeedsDump = new();
        private string LabelCap => "pump";
        public string Status => lastStatus;
        private IEnumerable<IntVec3> ReachCells() => reach;
        private List<Building_LiquidTank> NetTanks() => new[] { tank }.Concat(connectedTanks).ToList();
        private void Stamp(int amount, LiquidDef liquid) => lastMovedUnits = amount;
        private void NoteNeighbours() { }
        private string PourToPond(RM_MapComponent_Excavation ex, List<Building_LiquidTank> tanks, int units) => null;
        private string PourToOutflow(RM_MapComponent_Excavation ex, List<Building_LiquidTank> tanks, int units) => null;
        public void Pulse(int atCycle = 0, int levels = 1)
        {
            Ext.levelsPerCycle = levels;
            Find.TickManager.TicksGame = atCycle * RM_PumpMath.CycleTicks;
            Tick();
        }
        public void SeedRetirement()
        {
            cycle = 17;
            deadSources.Add(99);
            usedOutflows.Add(99);
        }
        public int CycleForTest => cycle;
        public string Candidates() => string.Join(",", Sources(Map.engine).Select(s => s.cell.x + ":" + Map.engine.WaterDlAt(s.cell)));
        public string Retired => "sources=" + string.Join(",", deadSources.Order()) + ";outflows=" + string.Join(",", usedOutflows.Order());
    }
    namespace Machinery
    {
        internal static class RM_LiquidNet
        {
            public static List<RM_NetPort> PortsOf(Building_LiquidPump pump, RM_FreeEndRole role) => role == RM_FreeEndRole.Intake ? pump.intakes : pump.outflows;
            public static int Room(Building_LiquidPump pump, LiquidDef liquid) => pump.tank.room;
            public static List<(Building_LiquidTank tank, int units)> FillPlan(Building_LiquidPump pump, LiquidDef liquid, int take) => new() { (pump.tank, take) };
            public static void CreditTo(Building_LiquidPump pump, object port, LiquidDef liquid, int amount, int ticks, object from = null) { }
            public static void Credit(Building_LiquidPump pump, object tank, LiquidDef liquid, int amount, int ticks) { }
            public static object FillFrom(object tank, LiquidDef liquid) => null;
        }
    }
    internal static class PumpOutflowChecks
    {
        static void Assert(bool ok, string message)
        {
            if (!ok) throw new Exception(message);
        }
        static Building_LiquidPump Site(long first = 900, long second = 20000, params long[] rooms)
        {
            RM_LiquidSpill.throwOnRoom = false;
            RM_LiquidSpill.ports.Clear();
            RM_LiquidSpill.attempts.Clear();
            var pump = new Building_LiquidPump();
            pump.Map.pump = pump;
            Find.CurrentMap = pump.Map;
            pump.Map.engine.water[0] = first;
            pump.Map.engine.water[1] = second;
            pump.reach.Add(new(0));
            pump.reach.Add(new(1));
            DefDatabase<LiquidDef>.AllDefsListForReading = new() { new() { canalFluid = pump.Map.engine.ActiveFluid } };
            foreach (long room in rooms.Length == 0 ? new long[] { 20000 } : rooms)
            {
                var port = new RM_NetPort { Cell = new IntVec3(10 + pump.outflows.Count), room = room };
                pump.outflows.Add(port);
                RM_LiquidSpill.ports[port.Cell.Value.x] = port;
            }
            return pump;
        }
        static long Total(Building_LiquidPump pump) => pump.Map.engine.water.Values.Sum() + pump.Map.engine.Stock.body.Values.Sum() + pump.tank.stored + pump.hoseStored + pump.outflows.Sum(p => p.received);
        static void CheckMove(Building_LiquidPump pump, int amount, long first, long second, int cycle = 0)
        {
            long total = Total(pump);
            string before = pump.Candidates();
            pump.Pulse(cycle);
            Console.WriteLine("    candidates=" + before + " cycle=" + cycle + " after=" + pump.Candidates() + " moved=" + pump.lastMovedUnits + " " + pump.Retired + " total=" + Total(pump));
            Assert(pump.Moved == (amount > 0 ? 1 : 0) && pump.lastMovedUnits == amount, "expected move " + amount + ", got " + pump.lastMovedUnits);
            Assert(pump.Map.engine.WaterDlAt(new(0)) == first && pump.Map.engine.WaterDlAt(new(1)) == second, "source deltas");
            Assert(Total(pump) == total, "conservation");
        }
        public static void Run(Action<string, Action> Case)
        {
            Case("PumpOutflow_exposed_fixed_intake_stops", () =>
            {
                var p = Site(0, 20000);
                p.reach.Clear();
                p.intakes.Add(new RM_NetPort { Cell = new IntVec3(0), Reel = null });
                GenAdj.IntakeNeighbors = new[] { new IntVec3(1) };
                try
                {
                    p.Pulse();
                    Assert(p.Moved == 0 && p.Map.engine.WaterDlAt(new(1)) == 20000,
                        "an exposed fixed intake drew from a wet neighbor");
                    p.intakes[0].Reel = new object();
                    p.Pulse(1);
                    Assert(p.Moved == 1 && p.Map.engine.WaterDlAt(new(1)) == 10000,
                        "a hose intake must still reach its wet neighbor");
                }
                finally { GenAdj.IntakeNeighbors = Array.Empty<IntVec3>(); }
            });
            Case("Pump_pour_moves_one_tar_barrel", () =>
            {
                var p = Site(0, 0);
                p.pourMode = true;
                p.outflows.Clear();
                p.reach.RemoveAt(1);
                p.Map.engine.capacity[0] = 10000;
                p.tank.EffectiveMode = RM_TankMode.Dump;
                var tar = new FluidDef { label = "tar" };
                p.tank.storedLiquid = new LiquidDef { canalFluid = tar, label = "tar" };
                p.tank.storedUnits = 2080;

                p.Pulse();
                Assert(p.lastMovedUnits == 2080 && p.tank.stored == 0 && p.Map.engine.WaterDlAt(new(0)) == 2080
                    && p.Map.engine.deliveredFluid == tar && p.Status == "RMFlow_PumpPoured",
                    $"2080 dL tar: tank={p.tank.stored}, channel={p.Map.engine.WaterDlAt(new(0))}, status={p.Status}");
                p.Pulse(1);
                Assert(p.Status == "RMFlow_PumpTankEmpty", "the next cycle reports the depleted tank");
            });

            Case("Pump_pour_respects_fractional_channel_room", () =>
            {
                var p = Site(9700, 0);
                p.pourMode = true;
                p.outflows.Clear();
                p.reach.RemoveAt(1);
                p.Map.engine.capacity[0] = 10000;
                p.tank.EffectiveMode = RM_TankMode.Dump;
                p.tank.storedLiquid = DefDatabase<LiquidDef>.AllDefsListForReading[0];
                p.tank.storedUnits = 12000;

                p.Pulse();
                Assert(p.lastMovedUnits == 300 && p.tank.stored == 11700 && p.Map.engine.WaterDlAt(new(0)) == 10000,
                    $"300 dL room: tank={p.tank.stored}, channel={p.Map.engine.WaterDlAt(new(0))}, status={p.Status}");
            });

            // RIMMANDRAKE_SEAL_SLUICE_AT_ITS_PANEL_NOT_ITS_SQUARE: was Pump_pour_skips_shut_sluice_for_next_dump_tank (the gate's
            // square sealed whole). A shut sluice seals its panel edge only; its square is a square of its body, so the pump's
            // first dump tank pours its tar there and the water tank keeps its level.
            Case("Pump_pour_takes_a_shut_sluice_square_as_a_square_of_its_body", () =>
            {
                var p = Site(5000, 5000);
                p.pourMode = true;
                p.outflows.Clear();
                var ex = p.Map.engine;
                ex.capacity[0] = ex.capacity[1] = 20000;
                var tar = new FluidDef { label = "tar" };
                ex.fluids[0] = tar;
                p.Map.edificeGrid.shutSluices.Add(new(0));
                p.tank.EffectiveMode = RM_TankMode.Dump;
                p.tank.storedLiquid = new LiquidDef { canalFluid = tar, label = "tar" };
                p.tank.storedUnits = 2080;
                var water = new Building_LiquidTank
                {
                    EffectiveMode = RM_TankMode.Dump,
                    storedLiquid = DefDatabase<LiquidDef>.AllDefsListForReading[0],
                    storedUnits = RM_PumpMath.TankUnitsPerLevel
                };
                p.connectedTanks.Add(water);

                p.Pulse();
                long tarMoved = 2080 - p.tank.stored;
                Assert(tarMoved > 0 && ex.WaterDlAt(new(0)) == 5000 + tarMoved && ex.deliveredFluid == tar,
                    $"the tar tank pours into the shut sluice's tar square: moved {tarMoved}, square {ex.WaterDlAt(new(0))} dL ({p.Status})");
                Assert(water.stored == RM_PumpMath.TankUnitsPerLevel && ex.WaterDlAt(new(1)) == 5000, "the water tank keeps its level");
            });

            Case("TankTheft_actual_pump_entry_supplies_and_restores_actor", () =>
            {
                var p = Site(20000, 20000);
                p.outflows.Clear(); p.tank.room = 10000;
                var previous = new object();
                using (RM_LiquidTheft.As(previous))
                {
                    Building_LiquidPump.ProofDrawCycle("0,0;step");
                    Assert(p.Moved == 1 && p.tank.stored == 10000 && p.tank.mutationActor == p, "actual draw did not carry pump actor to tank mutation");
                    Assert(RM_LiquidTheft.Current == previous, "draw scope did not restore caller actor");
                }
                Assert(RM_LiquidTheft.Current == null, "outer scope leaked actor");
                p = Site(); RM_LiquidSpill.throwOnRoom = true;
                try { Building_LiquidPump.ProofDrawCycle("0,0;step"); } catch (InvalidOperationException) {}
                finally { RM_LiquidSpill.throwOnRoom = false; }
                Assert(RM_LiquidTheft.Current == null, "actual failing draw leaked actor");
            });
            Case("PumpOutflow_proof_arguments_and_state_restore", () =>
            {
                var p = Site();
                p.SeedRetirement();
                string retired = p.Retired;
                foreach (string arg in new[] { "", "bad;step", "0,0;bogus", "0,0;step;extra" })
                    Assert(Building_LiquidPump.ProofDrawCycle(arg).StartsWith("REFUSED"), "invalid argument must refuse");
                Assert(p.Moved == 0 && p.Retired == retired, "invalid args mutate nothing");
                string read = Building_LiquidPump.ProofDrawCycle("0,0;read");
                Assert(read.Contains("sources=[0,0:900;1,0:20000]") && p.Moved == 0, "read actual source ordering without transfer");
                p.on = false;
                Assert(Building_LiquidPump.ProofDrawCycle("0,0;step").Contains("units=0") && p.Moved == 0, "off control");
                p.on = true;
                string step = Building_LiquidPump.ProofDrawCycle("0,0;step");
                Assert(step.Contains("units=900") && p.Moved == 1 && p.Retired == retired && p.CycleForTest == 17, "step actual draw and restore state");
                RM_LiquidSpill.throwOnRoom = true;
                try
                {
                    Building_LiquidPump.ProofDrawCycle("0,0;step");
                    throw new Exception("injection did not throw");
                }
                catch (InvalidOperationException)
                {
                    Assert(p.Retired == retired && p.CycleForTest == 17, "failure restores cycle and candidate state");
                }
                finally { RM_LiquidSpill.throwOnRoom = false; }
            });
            Case("PumpOutflow_body_rollback_and_contact_order", () =>
            {
                var p = Site(20000, 20000);
                p.Map.engine.water.Remove(0);
                p.Map.engine.Stock.body[0] = 20000;
                p.outflows[0].refuse = true;
                long total = Total(p);
                int putBacks = RM_LiquidTransfer.PutBacks;
                p.Pulse();
                Assert(p.Moved == 0 && p.Map.engine.Stock.body[0] == 20000 && Total(p) == total, "natural body credit rollback");
                Assert(RM_LiquidTransfer.PutBacks == putBacks + 1, "actual transfer rollback counter");
                p = Site(9999, 20000);
                p.Map.engine.water.Remove(0);
                p.Map.engine.Stock.body[0] = 9999;
                CheckMove(p, 9999, 0, 20000);
                Assert(p.Map.engine.Stock.body[0] == 0, "a natural body short of a level is drawn as it is");
                p = Site();
                p.reach.RemoveAt(1);
                p.intakes.Add(new RM_NetPort { Cell = new IntVec3(1) });
                CheckMove(p, 900, 0, 20000);
                p = Site(900, 900);
                CheckMove(p, 900, 0, 900);
                p = Site(900, 20000, 900, 20000);
                CheckMove(p, 900, 0, 20000);
                Assert(p.outflows[0].received == 900 && p.outflows[1].received == 0, "a short source fills a short outlet exactly");
            });
            Case("PumpOutflow_live_driver_restoration_offline", () =>
            {
                string source = RiverSwitchFlipChecks.SrcPath("RM_PumpMath.cs");
                string driver = System.IO.Path.GetFullPath(System.IO.Path.Combine(System.IO.Path.GetDirectoryName(source), "..", "northstar", "pump_outflow_live.py"));
                var start = new System.Diagnostics.ProcessStartInfo(System.OperatingSystem.IsWindows() ? "python.exe" : "python3")
                {
                    RedirectStandardOutput = true,
                    RedirectStandardError = true,
                    UseShellExecute = false
                };
                start.ArgumentList.Add(driver);
                start.ArgumentList.Add("--selftest");
                using var process = System.Diagnostics.Process.Start(start);
                string output = process.StandardOutput.ReadToEnd();
                string error = process.StandardError.ReadToEnd();
                Assert(process.WaitForExit(30000), "Python proof selftest timeout");
                Assert(process.ExitCode == 0 && output.Contains("PASS pump outflow"), output + error);
            });
            Case("PumpOutflow_short_first_real_TryDraw", () => CheckMove(Site(), 900, 0, 20000));
            Case("PumpOutflow_room_short_and_rotation", () =>
            {
                var p = Site(20000, 20000, 900, 20000);
                CheckMove(p, 900, 19100, 20000);
                Assert(p.outflows[0].received == 900 && p.outflows[1].received == 0, "a short outlet room takes what fits");
                p = Site(20000, 20000, 20000, 20000);
                CheckMove(p, 10000, 10000, 20000, 1);
                Assert(p.outflows[1].received == 10000 && p.outflows[0].received == 0, "actual PumpNext cycle rotation");
            });
            Case("PumpOutflow_both_short_zero_and_exact", () =>
            {
                CheckMove(Site(900, 20000, 900), 900, 0, 20000);
                CheckMove(Site(0, 20000), 10000, 0, 10000);
                CheckMove(Site(900, 20000), 900, 0, 20000);
                CheckMove(Site(20000, 20000, 900), 900, 19100, 20000);
                CheckMove(Site(900, 20000, 500), 500, 400, 20000);
                CheckMove(Site(900, 20000, 0), 0, 900, 20000);
                var p = Site();
                p.reach.Add(new(0));
                CheckMove(p, 900, 0, 20000);
            });
            Case("PumpOutflow_tank_fallback_and_hose_fill", () =>
            {
                var p = Site(900, 20000);
                p.outflows.Clear();
                p.tank.room = 500;
                CheckMove(p, 500, 400, 20000);
                Assert(p.tank.stored == 500, "exact partial tank fallback");
                p = Site(20000, 20000, 0);
                p.tank.room = 10000;
                CheckMove(p, 10000, 10000, 20000);
                Assert(p.tank.stored == 10000, "outlet with no room falls back to tanks");
                p = Site(900, 20000, 0);
                p.hoseNeed = 10000;
                CheckMove(p, 900, 0, 20000);
                Assert(p.hoseStored == 900 && p.outflows[0].received == 0, "hose fill bypasses outlet room but not source supply");
            });
            Case("PumpOutflow_failure_rollback_and_cycle_reset", () =>
            {
                var p = Site(20000, 20000, 20000, 20000);
                p.outflows[0].refuse = true;
                CheckMove(p, 10000, 10000, 20000);
                Assert(p.outflows[0].received == 0 && p.outflows[1].received == 10000, "refused world destination rolled back then next outlet");
                p = Site(20000, 20000);
                p.Map.engine.refuseTake.Add(0);
                CheckMove(p, 0, 20000, 20000);
                p = Site();
                p.Pulse();
                Assert(p.Moved == 1, "first cycle");
                p.Map.engine.water[0] = 10000;
                p.Pulse(1);
                Assert(p.Moved == 2 && p.Map.engine.water[0] == 0 && p.outflows[0].received == 10900, "source/outflow retirement resets next cycle");
                p = Site(20000, 20000);
                p.Pulse(0, 3);
                Assert(p.Moved == 1 && p.outflows[0].received == 10000, "one outflow turn per multi-level cycle");
                p = Site();
                p.on = false;
                CheckMove(p, 0, 900, 20000);
            });
        }
    }
}
