// Fake tick clock, fake 250x250 map, fake wet line, and fake room topology for offline Ignition kernel testing.
using System;
using System.Collections.Generic;

namespace RimMandrake.Ignition.SelfTest
{
    internal sealed class FakeRoom
    {
        public int RoomId;
        public Cell2 Lo;
        public Cell2 Hi;
        public Cell2 Door;
        public Cell2 Outside;
        public bool DoorOpen;
        public bool HasChimney;
        public Cell2 ChimneyOutside;
        public double ChimneyShare = 2.0;

        public int Area => (Hi.X - Lo.X) * (Hi.Y - Lo.Y);

        public bool Contains(Cell2 c)
        {
            return c.X >= Lo.X && c.X < Hi.X && c.Y >= Lo.Y && c.Y < Hi.Y;
        }

        public RoomDescriptor ToDescriptor(FakeMap map)
        {
            var desc = new RoomDescriptor
            {
                RoomId = RoomId,
                Area = Area,
                ContainsCell = Contains,
            };

            if (DoorOpen || map.Breaches.Contains(Door))
            {
                desc.OpenPorts.Add(new RoomPort(Outside, 1.0, exchangesFromRoof: false));
            }

            var sortedBreaches = new List<Cell2>(map.Breaches);
            sortedBreaches.Sort();
            Cell2[] dirs = { new Cell2(-1, 0), new Cell2(1, 0), new Cell2(0, -1), new Cell2(0, 1) };
            for (int i = 0; i < sortedBreaches.Count; i++)
            {
                Cell2 b = sortedBreaches[i];
                if (b == Door) continue;
                for (int d = 0; d < dirs.Length; d++)
                {
                    var inner = new Cell2(b.X - dirs[d].X, b.Y - dirs[d].Y);
                    var outer = new Cell2(b.X + dirs[d].X, b.Y + dirs[d].Y);
                    if (Contains(inner) && map.InBounds(outer) && !map.BlocksAir(outer))
                        desc.OpenPorts.Add(new RoomPort(outer, 0.25, exchangesFromRoof: false));
                }
            }

            if (HasChimney)
            {
                desc.OpenPorts.Add(new RoomPort(ChimneyOutside, ChimneyShare, exchangesFromRoof: true));
            }

            return desc;
        }
    }

    internal sealed class FakeMap : IIgnitionMap
    {
        public int Width { get; }
        public int Height { get; }
        public double GlobalDryness { get; set; }

        private readonly FuelKind[] _grid;
        public readonly Dictionary<Cell2, double> LocalDryness = new Dictionary<Cell2, double>();
        public readonly HashSet<Cell2> Submerged = new HashSet<Cell2>();
        public readonly HashSet<Cell2> Firefoam = new HashSet<Cell2>();
        public readonly HashSet<Cell2> Breaches = new HashSet<Cell2>();
        public readonly Dictionary<Cell2, double> Hearths = new Dictionary<Cell2, double>();
        public readonly List<FakeRoom> Rooms = new List<FakeRoom>();

        public FakeMap(int size = 250, FuelKind defaultFuel = FuelKind.Dry, double dryness = 1.0)
        {
            Width = size;
            Height = size;
            GlobalDryness = dryness;
            _grid = new FuelKind[size * size];
            for (int i = 0; i < _grid.Length; i++)
                _grid[i] = defaultFuel;
        }

        public bool InBounds(Cell2 cell) => cell.X >= 0 && cell.X < Width && cell.Y >= 0 && cell.Y < Height;

        public FuelKind FuelAt(Cell2 cell) => _grid[cell.Y * Width + cell.X];

        public void SetFuel(Cell2 cell, FuelKind fuel) => _grid[cell.Y * Width + cell.X] = fuel;

        public void Fill(int x0, int y0, int x1, int y1, FuelKind fuel)
        {
            for (int y = y0; y < y1; y++)
                for (int x = x0; x < x1; x++)
                    _grid[y * Width + x] = fuel;
        }

        public double DrynessAt(Cell2 cell)
        {
            return LocalDryness.TryGetValue(cell, out double d) ? d : GlobalDryness;
        }

        public bool BlocksAir(Cell2 cell)
        {
            FuelKind f = FuelAt(cell);
            if (f == FuelKind.Stone || f == FuelKind.Wood) return true;
            if (f == FuelKind.Door)
            {
                for (int i = 0; i < Rooms.Count; i++)
                {
                    if (Rooms[i].Door == cell && Rooms[i].DoorOpen)
                        return false;
                }
                return true;
            }
            return false;
        }

        public bool IsSubmerged(Cell2 cell) => Submerged.Contains(cell);
        public bool HasFirefoam(Cell2 cell) => Firefoam.Contains(cell);
        public void RecordBreach(Cell2 cell) => Breaches.Add(cell);

        public List<RoomDescriptor> BuildRoomDescriptors()
        {
            var list = new List<RoomDescriptor>(Rooms.Count);
            for (int i = 0; i < Rooms.Count; i++)
                list.Add(Rooms[i].ToDescriptor(this));
            return list;
        }

        public IEnumerable<SmokeEmission> CollectEmissions(RM_FireEdgeKernel fireEdge)
        {
            if (fireEdge != null)
            {
                foreach (var kv in fireEdge.Fires)
                {
                    if (FuelCatalog.TryGetProfile(kv.Value.Fuel, out FuelProfile prof))
                        yield return new SmokeEmission(kv.Key, prof.Smoke, SmokeMaterialKind.OrdinaryFire);
                }
            }
            foreach (var kv in Hearths)
            {
                yield return new SmokeEmission(kv.Key, kv.Value, SmokeMaterialKind.OrdinaryFire);
            }
        }

        /// <summary>Matches sim/scenarios.py::barn geometry exactly.</summary>
        public static FakeMap CreateBarn(bool doorOpen, int hearths = 1)
        {
            var map = new FakeMap(250, FuelKind.Dry, 1.0);
            int x0 = 86, y0 = 107, x1 = 110, y1 = 128;
            map.Fill(x0 - 1, y0 - 1, x1 + 1, y1 + 1, FuelKind.Wood);
            map.Fill(x0, y0, x1, y1, FuelKind.Bare);
            var door = new Cell2(x1, 117);
            map.SetFuel(door, FuelKind.Door);
            map.Rooms.Add(new FakeRoom
            {
                RoomId = 1,
                Lo = new Cell2(x0, y0),
                Hi = new Cell2(x1, y1),
                Door = door,
                Outside = new Cell2(x1 + 1, 117),
                DoorOpen = doorOpen,
            });
            if (hearths > 0)
            {
                map.Hearths[new Cell2(99, 116)] = 0.24 * hearths;
            }
            return map;
        }
    }

    internal sealed class FakeWetLine
    {
        private readonly Dictionary<Cell2, FuelKind> _covered = new Dictionary<Cell2, FuelKind>();

        public FakeWetLine(FakeMap map, RM_FireEdgeKernel fireEdge, int x0, int y0, int x1, int y1)
        {
            for (int y = y0; y < y1; y++)
            {
                for (int x = x0; x < x1; x++)
                {
                    var cell = new Cell2(x, y);
                    if (fireEdge.IsAvailable(map, cell))
                    {
                        _covered[cell] = map.FuelAt(cell);
                        map.SetFuel(cell, FuelKind.Wet);
                        fireEdge.FuelCovered(cell);
                    }
                }
            }
        }

        public void Drain(FakeMap map, RM_FireEdgeKernel fireEdge, double currentTick, WindSample currentWind)
        {
            foreach (var kv in _covered)
                map.SetFuel(kv.Key, kv.Value);
            foreach (var kv in _covered)
                fireEdge.FuelExposed(map, kv.Key, currentTick, currentWind);
            _covered.Clear();
        }
    }

    internal sealed class FakeSimulation
    {
        public FakeMap Map;
        public RM_FireEdgeKernel FireEdge;
        public RM_EmberKernel Embers;
        public RM_PlumeKernel Plumes;
        public RM_RoomExchangeKernel Rooms;
        public Func<int, WindSample> WindAtTick;
        public RM_IgnitionSettingsData Settings;
        public int Tick;

        public FakeSimulation(
            FakeMap map,
            RM_FireEdgeKernel fireEdge = null,
            RM_EmberKernel embers = null,
            RM_PlumeKernel plumes = null,
            RM_RoomExchangeKernel rooms = null,
            Func<int, WindSample> windAtTick = null,
            RM_IgnitionSettingsData settings = null)
        {
            Map = map;
            FireEdge = fireEdge;
            Embers = embers;
            Plumes = plumes;
            Rooms = rooms;
            WindAtTick = windAtTick ?? (_ => new WindSample(0.0, 0.0));
            Settings = settings;
            Tick = 0;
        }

        public bool Light(Cell2 cell, double startSize = 1.35, string cause = "test", string actorId = "tester")
        {
            if (FireEdge == null) return false;
            return FireEdge.Light(
                Map,
                cell,
                Tick,
                WindAtTick(Tick),
                startSize,
                cause,
                actorId,
                (c, burn) => Embers?.RegisterFireSource(Tick, c, burn));
        }

        public void AdvanceTo(
            int endTick,
            Action<EmberLanding> onLanding = null,
            Func<EmberFlight, double, double> ignitionChanceOverride = null)
        {
            if (endTick < Tick || endTick % IgnitionMath.StepTicks != 0)
                throw new ArgumentException("endTick must be a future multiple of StepTicks");

            WindSample wind = WindAtTick(Tick);
            while (Tick < endTick)
            {
                Tick += IgnitionMath.StepTicks;
                WindSample prev = wind;
                wind = WindAtTick(Tick);

                FireEdge?.Step(
                    Map,
                    Tick,
                    wind,
                    Settings,
                    onIgnited: (c, burn) => Embers?.RegisterFireSource(Tick, c, burn));

                Embers?.Step(Map, FireEdge, Tick, prev, wind, Settings, onLanding, ignitionChanceOverride);

                if (Plumes != null && Rooms != null)
                {
                    Rooms.StepWithPlumes(Map, Tick, wind, Map.BuildRoomDescriptors(), Map.CollectEmissions(FireEdge), Plumes, Settings);
                }
                else if (Plumes != null)
                {
                    var expanded = RM_PlumeKernel.ExpandWallEmissions(Map, Map.CollectEmissions(FireEdge));
                    Plumes.Step(Tick, wind, expanded, Settings);
                }
            }
        }
    }
}
