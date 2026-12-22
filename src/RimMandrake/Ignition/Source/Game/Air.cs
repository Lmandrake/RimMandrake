// Air (contracts SmokeSource and AirWave): outdoor plumes (RM_PlumeKernel), the roof/head/floor store of each closed
// roofed room (RM_RoomExchangeKernel) with its ports, and the ONE head-height sample (smokeHead) that draw, breath, eyes
// and sight read. Overhead and under-deck layers are separate plumes of the same kernel.
using System;
using System.Collections.Generic;
using RimWorld;
using Verse;

namespace RimMandrake.Ignition
{
    public enum SmokeLayer { Head = 0, Overhead = 1, UnderDeck = 2 }

    /// <summary>A declared smoke source (contract SmokeSource): identity, material, amount per air step, cells, layer, heat.</summary>
    public sealed class DeclaredSmokeSource
    {
        public string Id;
        public SmokeMaterialKind Material = SmokeMaterialKind.OrdinaryFire;
        public double AmountPerStep;
        public List<IntVec3> Cells = new List<IntVec3>();
        public SmokeLayer Layer = SmokeLayer.Head;
        public double Heat;
    }

    /// <summary>The SmokeSource contract for a weather: a WeatherDef carrying this extension emits visible weather smoke
    /// banks across the map while it holds (Ignition 0.2.0: one lung harm and visible smoke banks). Ignition names no other mod's weather.</summary>
    public class RM_IgnitionWeatherSmoke : DefModExtension
    {
        public float amount = 0.65f;
        public int spacing = 18;
    }

    public partial class RM_IgnitionMapComponent
    {
        // Raised to 0.95 so a lone campfire's near downwind plume reads clearly over dawn firelit soil as well as noon
        // soil while still thinning and ending downwind (selftest_campfire_plume_reads.py).
        public const double CampfireSmokePerStep = 0.95;

        internal RM_GameIgnitionMap gameMap;
        internal RM_PlumeKernel plumes;
        internal RM_PlumeKernel overheadPlumes;
        internal RM_PlumeKernel underDeckPlumes;
        internal RM_RoomExchangeKernel rooms;
        internal readonly List<RoomDescriptor> roomDescs = new List<RoomDescriptor>();
        // vanilla Room.ID -> the stable key of that closed room's store (Room.ID changes on save and load: never a key)
        private readonly Dictionary<int, int> roomKeyById = new Dictionary<int, int>();
        // every enclosed air space by key: a closed vanilla room (RM_RoomExchangeKernel.ClosedRoomKey: lowest cell index + 1)
        // or a roofed pocket open through a gap (a doorway with no door, an open side): key -(first cell index + 1)
        private readonly Dictionary<int, List<IntVec3>> spaceCells = new Dictionary<int, List<IntVec3>>();
        private readonly Dictionary<int, SmokeMaterialKind> spaceMaterial = new Dictionary<int, SmokeMaterialKind>();
        private int[] pocketOf;
        private readonly List<RoomDescriptor> pocketDescs = new List<RoomDescriptor>();
        private readonly Dictionary<int, List<IntVec3>> pocketCells = new Dictionary<int, List<IntVec3>>();
        private int pocketsBuiltTick = -999999;
        public const int PocketRebuildTicks = 250;
        public const int MaxSpaceCells = 4000;
        private readonly Dictionary<string, DeclaredSmokeSource> smokeSources = new Dictionary<string, DeclaredSmokeSource>();
        private readonly List<int> airDirty = new List<int>();
        private readonly List<int> portCells = new List<int>();
        private int[] airStamp;
        private int airStampGen;

        private void InitAir()
        {
            if (gameMap == null) gameMap = new RM_GameIgnitionMap(this);
            if (plumes == null) plumes = new RM_PlumeKernel();
            if (overheadPlumes == null) overheadPlumes = new RM_PlumeKernel();
            if (underDeckPlumes == null) underDeckPlumes = new RM_PlumeKernel();
            if (rooms == null) rooms = new RM_RoomExchangeKernel();
            if (airStamp == null || airStamp.Length != N) airStamp = new int[N];
            if (pocketOf == null || pocketOf.Length != N) pocketOf = new int[N];
        }

        // ------------------------------------------------------------ the public SmokeSource contract
        public void RegisterSmokeSource(DeclaredSmokeSource src) => smokeSources[src.Id] = src;
        public void UnregisterSmokeSource(string id) => smokeSources.Remove(id);
        public IEnumerable<DeclaredSmokeSource> SmokeSources => smokeSources.Values;

        /// <summary>The one head-height smoke sample at a cell (what draw, breath, eyes and sight read).</summary>
        public float SmokeHeadAt(IntVec3 c) => c.InBounds(map) ? smokeHead[Idx(c)] : 0f;

        // ------------------------------------------------------------ the step
        // per-step scratch (TickAir is not re-entrant; the kernels read these lists during the step and keep none of them)
        private readonly List<SmokeEmission> airHeadScratch = new List<SmokeEmission>();
        private readonly List<SmokeEmission> airOverScratch = new List<SmokeEmission>();
        private readonly List<SmokeEmission> airUnderScratch = new List<SmokeEmission>();
        private readonly Dictionary<int, KeyValuePair<SmokeMaterialKind, double>> spaceBestScratch = new Dictionary<int, KeyValuePair<SmokeMaterialKind, double>>();
        private Func<double, double, WindSample> puffWindFn, risingPuffWindFn;

        private static long P(string n, long m) => RM_IgnitionProf.On ? RM_IgnitionProf.AddNamed(n, m) : 0;
        private void TickAir(int t)
        {
            if (airApplyTick >= 0 && t >= airApplyTick) FinishAirWrite();
            if (t % IgnitionMath.AirStepTicks != 0) return;
            FinishAirWrite();   // the step moves the puffs: a write still pending lands first
            List<SmokeEmission> head = airHeadScratch, over = airOverScratch, under = airUnderScratch;
            head.Clear(); over.Clear(); under.Clear();
            if (puffWindFn == null) { puffWindFn = PuffWind; risingPuffWindFn = RisingPuffWind; }
            long pm = RM_IgnitionProf.On ? RM_IgnitionProf.Mem() : 0;
            CollectFireEmissions(head);
            CollectWeatherSmokeEmissions(t, head); pm = P("air.collect", pm);
            foreach (DeclaredSmokeSource s in smokeSources.Values)
            {
                if (s.AmountPerStep <= 0 || s.Cells.Count == 0) continue;
                double each = s.AmountPerStep / s.Cells.Count;
                List<SmokeEmission> into = s.Layer == SmokeLayer.Overhead ? over : s.Layer == SmokeLayer.UnderDeck ? under : head;
                foreach (IntVec3 c in s.Cells)
                {
                    if (!c.InBounds(map)) continue;
                    // a grated deck exchanges upward: half of the smoke under it rises through to head height
                    if (s.Layer == SmokeLayer.UnderDeck && TryGetDeck(Idx(c), out DeckKind dk) && dk == DeckKind.Grated)
                    {
                        under.Add(new SmokeEmission(C2(c), each * 0.5, s.Material));
                        head.Add(new SmokeEmission(C2(c), each * 0.5, s.Material));
                        continue;
                    }
                    into.Add(new SmokeEmission(C2(c), each, s.Material));
                }
            }
            BuildRooms(t); pm = P("air.BuildRooms", pm);
            RebuildBlockSum(); pm = P("air.BlockSum", pm);
            NoteSpaceMaterials(head); pm = P("air.NoteSpace", pm);
            rooms.StepWithPlumes(gameMap, t, WeatherWind, roomDescs, head, plumes, S, puffWindFn, risingPuffWindFn); pm = P("air.StepWithPlumes", pm);
            overheadPlumes.Step(t, WeatherWind, over, S);
            underDeckPlumes.Step(t, WeatherWind, under, S); pm = P("air.overUnder", pm);
            WriteAirFieldsDeferred(t); pm = P("air.WriteAirFields", pm);
            TickGasAdapter(t);
            TickGasDrift(t); pm = P("air.gas", pm);
            WriteHazard(); pm = P("air.WriteHazard", pm);   // after the gas sample. With a deferred smoke write (a big burn) the hazard is one air step behind the smoke
            head.Clear(); over.Clear(); under.Clear();
        }

        /// <summary>The local vector at a puff's position (head-height puffs move with fire inflow and fans).</summary>
        private WindSample PuffWind(double x, double z) => WindAt(new IntVec3((int)System.Math.Round(x), 0, (int)System.Math.Round(z)));

        /// <summary>The vector that the flame-born share of a puff rides: above every fire's ground inflow.</summary>
        private WindSample RisingPuffWind(double x, double z) => WindAboveInflowAt(new IntVec3((int)System.Math.Round(x), 0, (int)System.Math.Round(z)));

        /// <summary>Burning cells and lit fire-overlay buildings (a campfire's small plume) emit ordinary smoke.</summary>
        private void CollectFireEmissions(List<SmokeEmission> into)
        {
            List<Thing> fires = map.listerThings.ThingsOfDef(ThingDefOf.Fire);
            for (int k = 0; k < fires.Count; k++)
            {
                var f = (Fire)fires[k];
                if (!f.Spawned) continue;
                int i = Idx(f.Position);
                SmokeMaterialKind mat = SmokeMaterialKind.OrdinaryFire;
                double amt = 0.28 * Math.Min(1.0, f.fireSize);
                if (fireEdge != null && fireEdge.Fires.TryGetValue(C2(f.Position), out BurnRecord br)
                    && FuelCatalog.TryGetProfile(br.Fuel, out FuelProfile prof))
                {
                    amt = prof.Smoke;
                    if (br.Fuel == FuelKind.Dry || br.Fuel == FuelKind.Green || br.Fuel == FuelKind.Brush) mat = SmokeMaterialKind.Grass;
                }
                if (RM_IgnitionSettings.fireKindsBehaviourEnabled)
                {
                    // each kind its own smoke: black and thick from fuel and tar, hardly any from gas
                    RM_FireKindProfile kp = RM_FireKindKernel.Of(CompRM_IgnitionFireKind.KindOf(f));
                    if (kp != null)
                    {
                        if (kp.Kind != RM_FireKind.Grass) amt = kp.Smoke * Math.Min(1.0, 0.35 + 0.65 * f.fireSize / kp.MaxFireSize);
                        mat = kp.SmokeMaterial;
                    }
                }
                // smoke born in flame rises with the air its fire draws in (SmokeEmission.Rise): no fire's inflow holds it
                into.Add(new SmokeEmission(C2(f.Position), amt, mat, 1.0));
            }
            List<Thing> lit = map.listerThings.ThingsInGroup(ThingRequestGroup.BuildingArtificial);
            for (int k = 0; k < lit.Count; k++)
            {
                Thing b = lit[k];
                var overlay = b.TryGetComp<CompFireOverlay>();
                if (overlay == null) continue;
                var refuel = b.TryGetComp<CompRefuelable>();
                if (refuel != null && !refuel.HasFuel) continue;
                var power = b.TryGetComp<CompPowerTrader>();
                if (power != null && !power.PowerOn) continue;
                double size = overlay.Props.fireSize;
                if (size < 0.5) continue;   // torches and lamps: no plume of their own
                into.Add(new SmokeEmission(C2(b.Position), CampfireSmokePerStep * Math.Min(1.5, size), SmokeMaterialKind.OrdinaryFire));
            }
        }

        /// <summary>When the active weather declares RM_IgnitionWeatherSmoke, emit visible rolling weather smoke banks
        /// across the map on a moving grid so they read at play zoom over the whole map.</summary>
        private void CollectWeatherSmokeEmissions(int t, List<SmokeEmission> into)
        {
            if (!S.SmokeAndVentilationEnabled) return;
            RM_IgnitionWeatherSmoke ws = map?.weatherManager?.curWeather?.GetModExtension<RM_IgnitionWeatherSmoke>();
            if (ws == null || ws.amount <= 0f) return;
            int step = Math.Max(8, ws.spacing);
            int phase = (t / IgnitionMath.AirStepTicks) % step;
            for (int x = phase; x < Width; x += step)
            {
                for (int z = (phase * 7) % step; z < Height; z += step)
                {
                    var c = new IntVec3(x, 0, z);
                    if (!c.InBounds(map) || c.Roofed(map)) continue;
                    into.Add(new SmokeEmission(C2(c), ws.amount, SmokeMaterialKind.Weather));
                }
            }
        }

        /// <summary>Closed roofed rooms become room stores; open doors, chimneys and smoke holes are their ports.</summary>
        /// <summary>The material an enclosed space's smoke shows: its largest source this step (kept while it has none).</summary>
        private void NoteSpaceMaterials(List<SmokeEmission> head)
        {
            Dictionary<int, KeyValuePair<SmokeMaterialKind, double>> best = spaceBestScratch;
            best.Clear();
            for (int k = 0; k < head.Count; k++)
            {
                SmokeEmission e = head[k];
                int id = SpaceIdAt(IV(e.Cell));
                if (id == 0) continue;
                if (!best.TryGetValue(id, out var cur) || e.Amount > cur.Value)
                    best[id] = new KeyValuePair<SmokeMaterialKind, double>(e.Material, e.Amount);
            }
            foreach (var kv in best) spaceMaterial[kv.Key] = kv.Value.Key;
            best.Clear();
        }

        /// <summary>The enclosed space a cell belongs to (a closed room or a roofed pocket), or 0 outdoors.</summary>
        public int SpaceIdAt(IntVec3 c)
        {
            if (!c.InBounds(map)) return 0;
            int p = pocketOf[Idx(c)];
            if (p != 0) return p;
            Room room = c.GetRoom(map);
            return room != null && roomKeyById.TryGetValue(room.ID, out int key) ? key : 0;
        }

        /// <summary>Whether a cell blocks air at pawn height (a solid wall or a closed door).</summary>
        internal bool BlocksAirAt(int x, int z) => gameMap != null && gameMap.BlocksAir(new Cell2(x, z));

        private void BuildRooms(int t)
        {
            roomDescs.Clear();
            roomKeyById.Clear();
            spaceCells.Clear();
            // the rooms' cell lists are reused from step to step (a new list per room per step was 0.6 MB a step)
            for (int k = 0; k < roomCellLists.Count; k++) { roomCellLists[k].Clear(); roomCellPool.Add(roomCellLists[k]); }
            roomCellLists.Clear();
            for (int k = 0; k < portCells.Count; k++) portShare[portCells[k]] = -1f;
            portCells.Clear();
            IReadOnlyList<Room> all = map.regionGrid.AllRooms;
            for (int r = 0; r < all.Count; r++)
            {
                Room room = all[r];
                if (room == null || room.TouchesMapEdge || room.UsesOutdoorTemperature || room.IsDoorway) continue;
                if (room.CellCount <= 0 || room.CellCount > 4000) continue;
                Room captured = room;
                List<IntVec3> cells;
                if (roomCellPool.Count > 0) { cells = roomCellPool[roomCellPool.Count - 1]; roomCellPool.RemoveAt(roomCellPool.Count - 1); }
                else cells = new List<IntVec3>();
                cells.AddRange(room.Cells);
                roomCellLists.Add(cells);
                int key = RM_RoomExchangeKernel.ClosedRoomKey(room.ID, CellsAs2(cells), Width);
                var desc = new RoomDescriptor { RoomId = key, Area = room.CellCount, ContainsCell = c => captured.ContainsCell(IV(c)) };
                foreach (IntVec3 b in room.BorderCells)
                {
                    if (!b.InBounds(map)) continue;
                    Building_Door door = b.GetDoor(map);
                    if (door == null) continue;
                    IntVec3 outside = OutsideOf(b, room);
                    double share = DoorOpenNow(door) ? 1.0 : 0.0;
                    if (portShare[Idx(b)] < 0f) portCells.Add(Idx(b));
                    portShare[Idx(b)] = (float)share;
                    if (share > 0 && outside.IsValid) desc.OpenPorts.Add(new RoomPort(C2(outside), share, false));
                }
                foreach (IntVec3 c in cells)
                {
                    List<Thing> things = c.GetThingList(map);
                    for (int k = 0; k < things.Count; k++)
                    {
                        var vent = things[k].TryGetComp<RM_CompRoomVent>();
                        if (vent == null) continue;
                        double share = vent.Share;
                        if (portShare[Idx(c)] < 0f) portCells.Add(Idx(c));
                        portShare[Idx(c)] = (float)share;
                        if (share > 0) desc.OpenPorts.Add(new RoomPort(C2(c), share, true));
                    }
                }
                roomDescs.Add(desc);
                roomKeyById[room.ID] = key;
                spaceCells[key] = cells;
            }
            if (t - pocketsBuiltTick >= PocketRebuildTicks) BuildPockets(t);
            foreach (RoomDescriptor d in pocketDescs)
            {
                roomDescs.Add(d);
                spaceCells[d.RoomId] = pocketCells[d.RoomId];
                foreach (RoomPort port in d.OpenPorts)
                {
                    int pi = Idx(port.OutsideCell.X, port.OutsideCell.Y);
                    if (portShare[pi] < 0f) portCells.Add(pi);
                    portShare[pi] = (float)port.Share;
                }
            }
            // a store whose space is gone (a breached or unroofed room, a pocket that closed) is dropped
            liveRoomKeys.Clear();
            foreach (RoomDescriptor d in roomDescs) liveRoomKeys.Add(d.RoomId);
            rooms.RetainStores(liveRoomKeys);
        }
        private readonly List<List<IntVec3>> roomCellLists = new List<List<IntVec3>>(), roomCellPool = new List<List<IntVec3>>();
        private readonly HashSet<int> liveRoomKeys = new HashSet<int>();

        private static IEnumerable<Cell2> CellsAs2(List<IntVec3> cells)
        {
            for (int k = 0; k < cells.Count; k++) yield return new Cell2(cells[k].x, cells[k].z);
        }

        /// <summary>A door is an open port while it stands open (a pawn in it, or swinging) or is held open.</summary>
        public static bool DoorOpenNow(Building_Door door) => door.Open || door.HoldOpen;

        /// <summary>Roofed spaces that vanilla counts as outdoors because a gap (a doorway with no door, an open side)
        /// joins them to the outside: each connected roofed component is an enclosed space whose open ports are the
        /// unroofed walkable cells beside it. Natural (mountain) roofs and spaces over MaxSpaceCells are left outdoors.</summary>
        private void BuildPockets(int t)
        {
            pocketsBuiltTick = t;
            for (int i = 0; i < N; i++) pocketOf[i] = 0;
            pocketDescs.Clear();
            pocketCells.Clear();
            RoofGrid roofs = map.roofGrid;
            var queue = new Queue<int>();
            for (int i0 = 0; i0 < N; i0++)
            {
                if (pocketOf[i0] != 0 || !IsPocketCell(i0, roofs)) continue;
                int id = -(i0 + 1);
                var cells = new List<IntVec3>();
                var set = new HashSet<int> { i0 };
                pocketOf[i0] = id;
                queue.Enqueue(i0);
                while (queue.Count > 0)
                {
                    int i = queue.Dequeue();
                    IntVec3 c = CellOf(i);
                    cells.Add(c);
                    for (int k = 0; k < 4; k++)
                    {
                        IntVec3 n = c + GenAdj.CardinalDirections[k];
                        if (!n.InBounds(map)) continue;
                        int ni = Idx(n);
                        if (pocketOf[ni] != 0 || !IsPocketCell(ni, roofs)) continue;
                        pocketOf[ni] = id;
                        set.Add(ni);
                        queue.Enqueue(ni);
                    }
                }
                if (cells.Count > MaxSpaceCells)
                {
                    foreach (IntVec3 c in cells) pocketOf[Idx(c)] = int.MinValue;   // seen, too large: outdoors
                    continue;
                }
                var desc = new RoomDescriptor { RoomId = id, Area = cells.Count, ContainsCell = c2 => set.Contains(Idx(c2.X, c2.Y)) };
                var seenPort = new HashSet<int>();
                foreach (IntVec3 c in cells)
                    for (int k = 0; k < 4; k++)
                    {
                        IntVec3 n = c + GenAdj.CardinalDirections[k];
                        if (!n.InBounds(map) || set.Contains(Idx(n)) || roofs.Roofed(n) || !n.Walkable(map)) continue;
                        if (seenPort.Add(Idx(n))) desc.OpenPorts.Add(new RoomPort(C2(n), 1.0, false));
                    }
                if (desc.OpenPorts.Count == 0)
                {
                    // no open side: not a pocket (fresh read of 24a25f5b: a kept id read as indoors with no store, zero smoke)
                    foreach (IntVec3 c in cells) pocketOf[Idx(c)] = int.MinValue;
                    continue;
                }
                pocketDescs.Add(desc);
                pocketCells[id] = cells;
            }
            for (int i = 0; i < N; i++) if (pocketOf[i] == int.MinValue) pocketOf[i] = 0;
        }

        private bool IsPocketCell(int i, RoofGrid roofs)
        {
            IntVec3 c = CellOf(i);
            RoofDef roof = roofs.RoofAt(c);
            if (roof == null || roof.isNatural || !c.Walkable(map)) return false;
            Room room = c.GetRoom(map);
            return room != null && (room.TouchesMapEdge || room.UsesOutdoorTemperature) && !room.IsDoorway;
        }

        private IntVec3 OutsideOf(IntVec3 door, Room room)
        {
            for (int k = 0; k < 4; k++)
            {
                IntVec3 n = door + GenAdj.CardinalDirections[k];
                if (n.InBounds(map) && !room.ContainsCell(n) && n.Walkable(map)) return n;
            }
            return IntVec3.Invalid;
        }

        private void MarkAir(int i)
        {
            if (airStamp[i] == airStampGen) return;
            airStamp[i] = airStampGen;
            airDirty.Add(i);
        }

        /// <summary>A cell that air cannot cross at pawn height (a wall, a closed door): head-height smoke stops at it.</summary>
        private Func<Cell2, bool> blocksAirAt;

        // The count of air-blocking cells in every rectangle from the map's corner (a summed-area table), rebuilt each
        // air step: a puff and a cell with no blocker in the rectangle between them need no wall walk (fire cost,
        // 2026-12-18: the walk per puff per cell was 7 of 18 ms a tick under a 3,600-cell front).
        private int[] blockSum;
        private double[] sumOutdoor, sumOverhead;
        private SmokeMaterialKind[] sumMat;
        private bool[] sumAny;

        private void RebuildBlockSum()
        {
            int w1 = Width + 1;
            if (blockSum == null || blockSum.Length != w1 * (Height + 1)) blockSum = new int[w1 * (Height + 1)];
            for (int z = 0; z < Height; z++)
            {
                int row = 0;
                for (int x = 0; x < Width; x++)
                {
                    if (gameMap.BlocksAir(new Cell2(x, z))) row++;
                    blockSum[(z + 1) * w1 + x + 1] = blockSum[z * w1 + x + 1] + row;
                }
            }
            if (plumes.ClearBetween == null) plumes.ClearBetween = ClearBetween;
        }

        private bool ClearBetween(int ax, int az, int bx, int bz)
        {
            int x0 = ax < bx ? ax : bx, x1 = ax < bx ? bx : ax, z0 = az < bz ? az : bz, z1 = az < bz ? bz : az;
            if (RM_IgnitionProf.NoFix || x0 < 0 || z0 < 0 || x1 >= Width || z1 >= Height) return false;   // off the map reads blocked: walk it
            int w1 = Width + 1;
            return blockSum[(z1 + 1) * w1 + x1 + 1] - blockSum[z0 * w1 + x1 + 1] - blockSum[(z1 + 1) * w1 + x0] + blockSum[z0 * w1 + x0] == 0;
        }

        // The write of the air fields in three parts, so the air step can leave the costly middle one (the sum over
        // puffs at every smoky cell) to the other cores and go on: under a 2,000-cell front that sum held one tick in
        // every sixty for 15 ms, and at 3x a frame that long loses the ticks it could not run (review 021, N2,
        // measured 2026-12-19). The fields then follow the step by AirApplyDelayTicks. Nothing changes the puffs in
        // between: the air step and a blast's smoke both finish a pending write first, and so do a save and a pause.
        public const int AirApplyDelayTicks = 9;
        private readonly List<int> airOld = new List<int>();   // the cells of the write before: cleared when the new one lands
        private System.Threading.Tasks.Task airSumTask;
        private int airApplyTick = -1;
        private int airSumCount, airSumReach;
        private Action airSumAction;
        private Action<int> airSumChunk;
        private const int AirSumChunkCells = 512;

        private void WriteAirFields()
        {
            FinishAirWrite();
            BeginAirWrite();
            SumAir();
            ApplyAirWrite();
        }

        /// <summary>The air step's write: at once when it is small or the old paths are asked for, else summed on the
        /// other cores and applied AirApplyDelayTicks later.</summary>
        private void WriteAirFieldsDeferred(int t)
        {
            FinishAirWrite();
            BeginAirWrite();
            if (RM_IgnitionProf.NoFix || airSumCount < 2 * AirSumChunkCells)
            {
                SumAir();
                ApplyAirWrite();
                return;
            }
            if (airSumAction == null) airSumAction = SumAir;
            airSumTask = System.Threading.Tasks.Task.Run(airSumAction);
            airApplyTick = t + AirApplyDelayTicks;
        }

        /// <summary>Lands a pending write now (waiting for its sum if it still runs). Cheap when none is pending.</summary>
        internal void FinishAirWrite()
        {
            if (airApplyTick < 0) return;
            airApplyTick = -1;
            System.Threading.Tasks.Task task = airSumTask;
            airSumTask = null;
            try { task?.Wait(); }
            catch (Exception e)
            {
                Log.ErrorOnce("[Ignition] the smoke sum failed off the main thread; summed again on it: " + e, 0x1A9177);
                SumAir();
            }
            ApplyAirWrite();
        }

        private void BeginAirWrite()
        {
            if (blocksAirAt == null) blocksAirAt = c => gameMap.BlocksAir(c);
            airOld.Clear();
            airOld.AddRange(airDirty);
            airDirty.Clear();
            airStampGen++;
            MarkPuffCells(plumes);
            MarkPuffCells(overheadPlumes);
            MarkPuffCells(underDeckPlumes);
            foreach (RoomDescriptor d in roomDescs)
            {
                if (!rooms.TryGetStore(d.RoomId, out RoomSmokeStore st) || st.Head + st.Roof + st.Floor <= 0) continue;
                if (spaceCells.TryGetValue(d.RoomId, out List<IntVec3> cells)) foreach (IntVec3 c in cells) MarkAir(Idx(c));
            }
            // no puff reaches farther than three of its own spreads: a cell with no air-blocking cell (and no map edge)
            // inside that reach has no wall between it and any puff that reaches it, so none is looked for
            double maxSpread = 0.0;
            List<SmokePuff> headPuffs = plumes.Puffs;
            for (int k = 0; k < headPuffs.Count; k++) if (headPuffs[k].Spread > maxSpread) maxSpread = headPuffs[k].Spread;
            airSumReach = (int)Math.Ceiling(3.0 * Math.Sqrt(maxSpread)) + 1;
            airSumCount = airDirty.Count;
            if (sumOutdoor == null || sumOutdoor.Length < airSumCount)
            {
                sumOutdoor = new double[N]; sumOverhead = new double[N]; sumMat = new SmokeMaterialKind[N]; sumAny = new bool[N];
            }
        }

        private void SumAirCell(int k)
        {
            int ci = airDirty[k];
            int cx = ci % Width, cz = ci / Width;
            var cc = new Cell2(cx, cz);
            int reach = airSumReach;
            bool open = blockSum != null && ClearBetween(cx - reach, cz - reach, cx + reach, cz + reach);
            sumOutdoor[k] = plumes.OutdoorDensityAndMaterial(cc, out SmokeMaterialKind m1, out bool a1, open ? null : blocksAirAt);
            sumMat[k] = m1;
            sumAny[k] = a1;
            sumOverhead[k] = overheadPlumes.OutdoorDensity(cc);
        }

        // the sum over puffs at each smoky cell is the costly part and each cell's sum reads nothing another writes
        // (puffs, their index, the edifice grid): the cells are summed on every core, then written in order (ApplyAirWrite)
        private void SumAir()
        {
            int dirtyCount = airSumCount;
            if (RM_IgnitionProf.NoFix || dirtyCount < 2 * AirSumChunkCells)
            {
                for (int k = 0; k < dirtyCount; k++) SumAirCell(k);
                return;
            }
            if (airSumChunk == null)
                airSumChunk = ch =>
                {
                    int end = Math.Min(airSumCount, (ch + 1) * AirSumChunkCells);
                    for (int k = ch * AirSumChunkCells; k < end; k++) SumAirCell(k);
                };
            System.Threading.Tasks.Parallel.For(0, (dirtyCount + AirSumChunkCells - 1) / AirSumChunkCells, airSumChunk);
        }

        private void ApplyAirWrite()
        {
            groundTintStamp++;   // the smoke over the lit ground changes: the tint's mesh follows
            for (int k = 0; k < airOld.Count; k++)
            {
                int i = airOld[k];
                if (smokeHead[i] > 0f || smokeOverhead[i] > 0f || smokeRoofLayer[i] > 0f) MarkSmokePaint(i);
                smokeHead[i] = 0f;
                smokeOverhead[i] = 0f;
                smokeUnderDeck[i] = 0f;
                smokeRoofLayer[i] = 0f;
                smokeMaterial[i] = -1;
            }
            airOld.Clear();
            for (int k = 0; k < airDirty.Count; k++)
            {
                int i = airDirty[k];
                IntVec3 c = CellOf(i);
                var c2 = new Cell2(c.x, c.z);
                int space = SpaceIdAt(c);
                bool indoor = space != 0;
                double outdoor = sumOutdoor[k];
                SmokeMaterialKind mat = sumMat[k];
                bool any = sumAny[k];
                double overhead = sumOverhead[k];
                if (indoor)
                {
                    rooms.TryGetStore(space, out RoomSmokeStore st);
                    smokeHead[i] = st != null ? (float)st.Head : 0f;
                    smokeRoofLayer[i] = st != null ? (float)st.Roof : 0f;
                    smokeOverhead[i] = (float)(outdoor + overhead);   // outdoor puffs pass over the roof
                    SmokeMaterialKind sm = spaceMaterial.TryGetValue(space, out SmokeMaterialKind m0) ? m0 : SmokeMaterialKind.OrdinaryFire;
                    smokeMaterial[i] = smokeHead[i] > IgnitionMath.VisibleThreshold ? RM_SmokeMaterialSurface.Ordinal(sm) : -1;
                }
                else if (c.Roofed(map))
                {
                    // under an open-sided roof the head layer still mixes with the outdoor air
                    smokeHead[i] = (float)outdoor;
                    smokeOverhead[i] = (float)overhead;
                    smokeMaterial[i] = any && outdoor > IgnitionMath.VisibleThreshold ? RM_SmokeMaterialSurface.Ordinal(mat) : -1;
                }
                else
                {
                    smokeHead[i] = (float)outdoor;
                    smokeOverhead[i] = (float)overhead;
                    smokeMaterial[i] = any && outdoor > IgnitionMath.VisibleThreshold ? RM_SmokeMaterialSurface.Ordinal(mat) : -1;
                }
                if (HasDeckAt(i)) smokeUnderDeck[i] = (float)underDeckPlumes.OutdoorDensity(c2);
                if (smokeHead[i] > 0f || smokeOverhead[i] > 0f || smokeRoofLayer[i] > 0f) MarkSmokePaint(i);
            }
            layerFlushPending = true;   // the paint follows at the next frame, or later at speed (FlushLayersPaced)
            WriteHazard();
        }

        /// <summary>A loaded game: rebuild the painted and breathed fields (smokeHead, smokeMaterial, the roof and overhead
        /// layers, the hazard) from the saved puffs and room stores at once, so a paused, freshly loaded save shows its
        /// smoke (second-look staging fault 1: nothing showed until the first air step, 60 ticks later). The save keeps
        /// only the puffs and stores; this is the same write the air step does, with no step of the air.</summary>
        internal void RebuildAirFieldsAfterLoad()
        {
            int keepPockets = pocketsBuiltTick;
            BuildRooms(Now);
            RebuildBlockSum();
            pocketsBuiltTick = keepPockets;   // the pocket schedule of the air step stays as it was saved
            WriteAirFields();
        }

        private void MarkPuffCells(RM_PlumeKernel k)
        {
            List<SmokePuff> puffs = k.Puffs;
            for (int p = 0; p < puffs.Count; p++)
            {
                SmokePuff puff = puffs[p];
                int r = (int)Math.Ceiling(3.0 * Math.Sqrt(puff.Spread));
                int cx = (int)Math.Round(puff.X), cz = (int)Math.Round(puff.Y);
                for (int z = Math.Max(0, cz - r); z <= Math.Min(Height - 1, cz + r); z++)
                    for (int x = Math.Max(0, cx - r); x <= Math.Min(Width - 1, cx + r); x++)
                        MarkAir(Idx(x, z));
            }
        }

        private void ExposeAir()
        {
            if (Scribe.mode == LoadSaveMode.Saving) FinishAirWrite();
            List<SmokePuff> head = plumes?.Puffs, over = overheadPlumes?.Puffs, under = underDeckPlumes?.Puffs;
            LookPuffs(ref head, "airPuffs");
            LookPuffs(ref over, "airPuffsOverhead");
            LookPuffs(ref under, "airPuffsUnderDeck");
            List<RoomSmokeStore> stores = rooms?.SaveState().Stores;
            List<string> packed = null;
            if (Scribe.mode == LoadSaveMode.Saving && stores != null)
            {
                packed = new List<string>();
                foreach (RoomSmokeStore s in stores)
                {
                    string entry = s.RoomId + ";" + RM_IgnitionSave.D(s.Floor) + ";" + RM_IgnitionSave.D(s.Head) + ";" + RM_IgnitionSave.D(s.Roof);
                    if (spaceMaterial.TryGetValue(s.RoomId, out SmokeMaterialKind material))
                        entry += ";" + (int)material;
                    packed.Add(entry);
                }
            }
            Scribe_Collections.Look(ref packed, "airRoomStores", LookMode.Value);
            if (Scribe.mode == LoadSaveMode.LoadingVars)
            {
                plumes.LoadState(new PlumeSnapshot { Puffs = head ?? new List<SmokePuff>() });
                overheadPlumes.LoadState(new PlumeSnapshot { Puffs = over ?? new List<SmokePuff>() });
                underDeckPlumes.LoadState(new PlumeSnapshot { Puffs = under ?? new List<SmokePuff>() });
                var list = new List<RoomSmokeStore>();
                spaceMaterial.Clear();
                if (packed != null)
                    foreach (string p in packed)
                    {
                        string[] f = p.Split(';');
                        if (f.Length != 4 && f.Length != 5) continue;
                        int key = int.Parse(f[0]);
                        list.Add(new RoomSmokeStore(key, RM_IgnitionSave.P(f[1]), RM_IgnitionSave.P(f[2]), RM_IgnitionSave.P(f[3])));
                        // Older stores have no material and use the ordinary-smoke fallback.
                        if (f.Length == 5 && int.TryParse(f[4], out int material) && Enum.IsDefined(typeof(SmokeMaterialKind), material))
                            spaceMaterial[key] = (SmokeMaterialKind)material;
                    }
                rooms.LoadState(new RoomExchangeSnapshot { Stores = list });
            }
        }

        private static void LookPuffs(ref List<SmokePuff> puffs, string label)
        {
            List<string> packed = null;
            if (Scribe.mode == LoadSaveMode.Saving && puffs != null)
            {
                packed = new List<string>(puffs.Count);
                foreach (SmokePuff p in puffs)
                    packed.Add(string.Join(";", RM_IgnitionSave.D(p.X), RM_IgnitionSave.D(p.Y), RM_IgnitionSave.D(p.Mass), RM_IgnitionSave.D(p.Variance), RM_IgnitionSave.D(p.Age), ((int)p.Material).ToString(), RM_IgnitionSave.D(p.Rise)));
            }
            Scribe_Collections.Look(ref packed, label, LookMode.Value);
            if (Scribe.mode == LoadSaveMode.LoadingVars)
            {
                puffs = new List<SmokePuff>();
                if (packed == null) return;
                foreach (string s in packed)
                {
                    string[] f = s.Split(';');
                    if (f.Length < 6) continue;
                    puffs.Add(new SmokePuff(RM_IgnitionSave.P(f[0]), RM_IgnitionSave.P(f[1]), RM_IgnitionSave.P(f[2]), RM_IgnitionSave.P(f[3]), RM_IgnitionSave.P(f[4]), (SmokeMaterialKind)int.Parse(f[5]),
                        f.Length > 6 ? RM_IgnitionSave.P(f[6]) : 0.0));   // a save from before the rising share: cold smoke
                }
            }
        }
    }
}
