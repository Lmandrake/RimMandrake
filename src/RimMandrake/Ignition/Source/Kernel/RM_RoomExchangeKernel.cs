// Pure C# three-layer indoor room smoke stratification and port exchange kernel.
// Exact port of design/specs/2026-12-01-ignition-engine-proof/sim/rooms.py, extended cleanly
// to multiple rooms and optional roof vents (chimney / smoke hole) while preserving exact
// simulator parity for doors and breaches.
// Zero Verse/UnityEngine dependencies.
using System;
using System.Collections.Generic;

namespace RimMandrake.Ignition
{
    public struct RoomPort
    {
        public Cell2 OutsideCell;
        public double Share; // 1.0 for open/burned door, 0.25 for wall breach, >0 for roof vent/chimney
        public bool ExchangesFromRoof; // true for chimney / smoke hole, false for head-height door/breach

        public RoomPort(Cell2 outsideCell, double share, bool exchangesFromRoof = false)
        {
            OutsideCell = outsideCell;
            Share = share;
            ExchangesFromRoof = exchangesFromRoof;
        }
    }

    public sealed class RoomDescriptor
    {
        public int RoomId;
        public int Area;
        public Func<Cell2, bool> ContainsCell;
        public List<RoomPort> OpenPorts = new List<RoomPort>();
    }

    public sealed class RoomSmokeStore
    {
        public int RoomId;
        public double Floor;
        public double Head;
        public double Roof;

        public RoomSmokeStore(int roomId, double floor = 0.0, double head = 0.0, double roof = 0.0)
        {
            RoomId = roomId;
            Floor = floor;
            Head = head;
            Roof = roof;
        }

        public RoomSmokeStore Clone() => new RoomSmokeStore(RoomId, Floor, Head, Roof);
    }

    public struct RoomExchangeSnapshot
    {
        public List<RoomSmokeStore> Stores;
    }

    public sealed class RM_RoomExchangeKernel
    {
        private readonly Dictionary<int, RoomSmokeStore> _stores = new Dictionary<int, RoomSmokeStore>();

        // StepWithPlumes scratch, reused so a step allocates nothing once warm (fire cost, 2026-12-18). Main thread only.
        private readonly List<SmokeEmission> _expandedScratch = new List<SmokeEmission>();
        private readonly List<SmokeEmission> _outsideScratch = new List<SmokeEmission>();
        private readonly Dictionary<int, double> _roomInputScratch = new Dictionary<int, double>();
        private IIgnitionMap _blocksAirMap;
        private Func<Cell2, bool> _blocksAir;

        public RoomSmokeStore GetOrCreateStore(int roomId)
        {
            if (!_stores.TryGetValue(roomId, out RoomSmokeStore store))
            {
                store = new RoomSmokeStore(roomId);
                _stores[roomId] = store;
            }
            return store;
        }

        public bool TryGetStore(int roomId, out RoomSmokeStore store) => _stores.TryGetValue(roomId, out store);

        /// <summary>The store key of a closed room: its lowest cell index + 1, so the key is positive (0 is outdoors; a
        /// roofed pocket's key is -(lowest cell index + 1)). Vanilla's Room.ID is not stable across save and load, so it
        /// never keys a store; the room's own cells do (blind round 2 of Ignition 0.1.0, shelter).</summary>
        public static int ClosedRoomKey(int vanillaRoomId, IEnumerable<Cell2> cells, int mapWidth)
        {
            int lowest = int.MaxValue;
            foreach (Cell2 c in cells)
            {
                int i = c.Y * mapWidth + c.X;
                if (i < lowest) lowest = i;
            }
            return lowest == int.MaxValue ? 0 : lowest + 1;
        }

        /// <summary>Drops each store whose enclosed space no longer stands (called after the spaces are rebuilt).</summary>
        public void RetainStores(ICollection<int> liveKeys)
        {
            if (_stores.Count == 0) return;
            var gone = new List<int>();
            foreach (int key in _stores.Keys) if (liveKeys == null || !liveKeys.Contains(key)) gone.Add(key);
            for (int i = 0; i < gone.Count; i++) _stores.Remove(gone[i]);
        }

        public void SplitSources(
            IReadOnlyList<RoomDescriptor> rooms,
            IReadOnlyList<SmokeEmission> emitters,
            out Dictionary<int, double> roomInputs,
            out List<SmokeEmission> outsideEmissions)
        {
            roomInputs = new Dictionary<int, double>();
            outsideEmissions = new List<SmokeEmission>();
            SplitSourcesInto(rooms, emitters, roomInputs, outsideEmissions);
        }

        /// <summary>SplitSources into a caller's dictionary and list (added to; neither is cleared).</summary>
        public void SplitSourcesInto(
            IReadOnlyList<RoomDescriptor> rooms,
            IReadOnlyList<SmokeEmission> emitters,
            Dictionary<int, double> roomInputs,
            List<SmokeEmission> outsideEmissions)
        {
            if (emitters == null) return;

            for (int i = 0; i < emitters.Count; i++)
            {
                SmokeEmission em = emitters[i];
                int matchedRoom = 0;
                bool matched = false;       // a pocket's id is negative (Air.BuildPockets): no id is a "none" sentinel
                if (rooms != null)
                {
                    for (int r = 0; r < rooms.Count; r++)
                    {
                        if (rooms[r].ContainsCell(em.Cell))
                        {
                            matchedRoom = rooms[r].RoomId;
                            matched = true;
                            break;
                        }
                    }
                }
                if (matched)
                {
                    roomInputs.TryGetValue(matchedRoom, out double prev);
                    roomInputs[matchedRoom] = prev + em.Amount;
                }
                else
                {
                    outsideEmissions.Add(em);
                }
            }
        }

        /// <summary>
        /// Advance one room's three stores (floor, head, roof) and exchange through open ports.
        /// Exact port of sim/rooms.py::RoomSmoke.exchange when settings are defaults and ports are head-height doors/breaches.
        /// When <see cref="RM_IgnitionSettingsData.SmokeAndVentilationEnabled"/> is false, adds no new room input
        /// and safely decays residual layers.
        /// </summary>
        public List<SmokeEmission> ExchangeRoom(
            RoomDescriptor room,
            double internalAmount,
            Func<Cell2, double> exteriorDensity,
            Func<Cell2, double, double> withdrawExterior,
            RM_IgnitionSettingsData settings = null)
        {
            var flux = new List<SmokeEmission>();
            ExchangeAtPorts(room, internalAmount, exteriorDensity, withdrawExterior, null, null, settings, flux);
            return flux;
        }

        /// <summary>The outside air at a port: the caller's function, or (plumes set) the head-height plume read that
        /// StepWithPlumes uses (a roof vent reads unwalled, a head-height port through blocksAir).</summary>
        private static double PortDensity(RoomPort port, Func<Cell2, double> exteriorDensity, RM_PlumeKernel plumes, Func<Cell2, bool> blocksAir)
        {
            if (plumes == null) return exteriorDensity(port.OutsideCell);
            return port.ExchangesFromRoof
                ? plumes.OutdoorDensity(port.OutsideCell)
                : plumes.OutdoorDensityAndMaterial(port.OutsideCell, out _, out _, blocksAir);
        }

        private static double PortWithdraw(RoomPort port, double amount, Func<Cell2, double, double> withdrawExterior, RM_PlumeKernel plumes, Func<Cell2, bool> blocksAir)
        {
            if (plumes == null) return withdrawExterior(port.OutsideCell, amount);
            return plumes.Withdraw(port.OutsideCell, amount, port.ExchangesFromRoof ? null : blocksAir);
        }

        /// <summary>One room's exchange; its port fluxes are appended to flux. The outside air comes from plumes when
        /// set (no delegate per room), else from the two functions.</summary>
        private void ExchangeAtPorts(
            RoomDescriptor room,
            double internalAmount,
            Func<Cell2, double> exteriorDensity,
            Func<Cell2, double, double> withdrawExterior,
            RM_PlumeKernel plumes,
            Func<Cell2, bool> blocksAir,
            RM_IgnitionSettingsData settings,
            List<SmokeEmission> flux)
        {
            if (room == null || room.Area <= 0)
                return;

            RoomSmokeStore store = GetOrCreateStore(room.RoomId);
            bool smokeOn = settings == null || settings.SmokeAndVentilationEnabled;
            double ventScale = settings != null ? Math.Max(0.0, (double)settings.VentilationScale) : 1.0;

            double floor = store.Floor;
            double head = store.Head;
            double roof = store.Roof;
            double volume = room.Area / 6.0;

            if (smokeOn && internalAmount > 0.0)
            {
                roof += internalAmount / volume;
            }

            // Downward mixing accelerates as the upper store fills.
            double down = Math.Max(0.0, roof - head) * (0.025 + 0.10 * Math.Min(1.0, roof));
            double low = (head - floor) * 0.021;
            floor += low;
            head += down - low;
            roof -= down;

            if (smokeOn && room.OpenPorts != null)
            {
                for (int i = 0; i < room.OpenPorts.Count; i++)
                {
                    RoomPort port = room.OpenPorts[i];
                    if (port.Share <= 0.0) continue;

                    double outside = 0.20 * PortDensity(port, exteriorDensity, plumes, blocksAir);
                    // A port moves at most one store volume per step: it can bring the store to its outside target, never
                    // past it. Without this cap a store whose volume (area / 6) is under 2 x share x vent (under 12 cells
                    // for a door at vent 1: a small roofed pocket, Air.BuildPockets) overshoots: a one-cell pocket read 2.4x
                    // the outdoor density beside a smoke bank (pass 2 dn_calm_air sc_breathing lane 0;
                    // rooms/calm_pocket_lane_*). Every larger store keeps the sim's exact rate, bit for bit.
                    bool capped = 2.0 * port.Share * ventScale > volume;
                    if (port.ExchangesFromRoof)
                    {
                        // Chimney / smoke hole vents from the roof layer (never creates negative mass).
                        double exRoof = Math.Min(roof * volume, capped ? (roof - outside) * volume : (roof - outside) * 2.0 * port.Share * ventScale);
                        if (exRoof < 0.0)
                            exRoof = -PortWithdraw(port, -exRoof, withdrawExterior, plumes, blocksAir);
                        roof -= exRoof / volume;
                        if (exRoof > 0.0)
                            flux.Add(new SmokeEmission(port.OutsideCell, exRoof, SmokeMaterialKind.OrdinaryFire));
                    }
                    else
                    {
                        double exchange = Math.Min(head * volume, capped ? (head - outside) * volume : (head - outside) * 2.0 * port.Share * ventScale);
                        if (exchange < 0.0)
                            exchange = -PortWithdraw(port, -exchange, withdrawExterior, plumes, blocksAir);
                        head -= exchange / volume;
                        if (exchange > 0.0)
                            flux.Add(new SmokeEmission(port.OutsideCell, exchange, SmokeMaterialKind.OrdinaryFire));
                    }
                }
            }

            double decay = smokeOn ? 0.9996 : 0.95; // faster safe clearing when switched off
            store.Floor = floor * decay;
            store.Head = head * decay;
            store.Roof = roof * decay;
        }

        /// <summary>Jointly step room exchange + outdoor plumes on the shared AIR_STEP clock (matches PlumeSmoke.step).</summary>
        public void StepWithPlumes(
            IIgnitionMap map,
            int currentTick,
            WindSample wind,
            IReadOnlyList<RoomDescriptor> rooms,
            IEnumerable<SmokeEmission> rawEmitters,
            RM_PlumeKernel plumes,
            RM_IgnitionSettingsData settings = null,
            Func<double, double, WindSample> localWind = null,
            Func<double, double, WindSample> risingWind = null)
        {
            if (currentTick % IgnitionMath.AirStepTicks != 0)
                return;

            List<SmokeEmission> expanded = _expandedScratch;
            List<SmokeEmission> outside = _outsideScratch;
            Dictionary<int, double> roomInputs = _roomInputScratch;
            expanded.Clear(); outside.Clear(); roomInputs.Clear();
            RM_PlumeKernel.ExpandWallEmissions(map, rawEmitters, expanded);
            SplitSourcesInto(rooms, expanded, roomInputs, outside);

            if (rooms != null)
            {
                // one delegate per map, not one per step
                if (!ReferenceEquals(_blocksAirMap, map))
                {
                    _blocksAirMap = map;
                    _blocksAir = map.BlocksAir;
                }
                Func<Cell2, bool> blocksAir = _blocksAir;
                for (int i = 0; i < rooms.Count; i++)
                {
                    RoomDescriptor room = rooms[i];
                    roomInputs.TryGetValue(room.RoomId, out double input);
                    // a room's port fluxes join the outside emissions right after the ones before them, as AddRange did
                    ExchangeAtPorts(room, input, null, null, plumes, blocksAir, settings, outside);
                }
            }

            plumes.Step(currentTick, wind, outside, settings, localWind, risingWind);
            expanded.Clear(); outside.Clear(); roomInputs.Clear();
        }

        public double SampleHeadDensity(Cell2 cell, IReadOnlyList<RoomDescriptor> rooms, RM_PlumeKernel plumes)
        {
            if (rooms != null)
            {
                for (int i = 0; i < rooms.Count; i++)
                {
                    if (rooms[i].ContainsCell(cell))
                    {
                        return _stores.TryGetValue(rooms[i].RoomId, out RoomSmokeStore store) ? store.Head : 0.0;
                    }
                }
            }
            return plumes.OutdoorDensity(cell);
        }

        public RoomExchangeSnapshot SaveState()
        {
            var list = new List<RoomSmokeStore>(_stores.Count);
            foreach (RoomSmokeStore s in _stores.Values)
                list.Add(s.Clone());
            list.Sort((a, b) => a.RoomId.CompareTo(b.RoomId));
            return new RoomExchangeSnapshot { Stores = list };
        }

        public void LoadState(RoomExchangeSnapshot snap)
        {
            _stores.Clear();
            if (snap.Stores != null)
            {
                for (int i = 0; i < snap.Stores.Count; i++)
                {
                    RoomSmokeStore s = snap.Stores[i].Clone();
                    _stores[s.RoomId] = s;
                }
            }
        }
    }
}
