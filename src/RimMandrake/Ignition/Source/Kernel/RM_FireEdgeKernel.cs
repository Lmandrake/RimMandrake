// Pure C# moving fuel-edge fire kernel ported from design/specs/2026-12-01-ignition-engine-proof/sim/kernel.py.
// Maintains sparse heated links on an event queue, preserves accumulated link credit across wind turns,
// handles wet/bare/foam/submerged barriers, exposes safe upwind-edge ignition query (Pyrelands fire clock contract),
// and tracks burn cause/actor lineage through spread and expiration.
// Zero Verse/UnityEngine dependencies.
using System;
using System.Collections.Generic;

namespace RimMandrake.Ignition
{
    public struct HeatLink
    {
        public double Began;
        public double Duration;
        public double Credit;

        public HeatLink(double began, double duration, double credit)
        {
            Began = began;
            Duration = duration;
            Credit = credit;
        }

        public double Due => Began + (1.0 - Credit) * Duration;
    }

    public struct CellPair : IEquatable<CellPair>
    {
        public Cell2 Source;
        public Cell2 Target;

        public CellPair(Cell2 source, Cell2 target)
        {
            Source = source;
            Target = target;
        }

        public bool Equals(CellPair other) => Source.Equals(other.Source) && Target.Equals(other.Target);
        public override bool Equals(object obj) => obj is CellPair p && Equals(p);
        public override int GetHashCode() => unchecked((Source.GetHashCode() * 397) ^ Target.GetHashCode());
    }

    public struct FireEdgeEvent
    {
        public double When;
        public int Action; // 0 = Expire, 1 = Arrive
        public long Serial;
        public Cell2 Source;
        public Cell2 Target;
    }

    public struct FireEdgeSavedLink
    {
        public Cell2 Source;
        public Cell2 Target;
        public HeatLink Link;
    }

    public struct FireEdgeSavedBurn
    {
        public Cell2 Cell;
        public BurnRecord Burn;
    }

    public struct FireEdgeSnapshot
    {
        public double Pace;
        public bool HasWind;
        public WindSample LastWind;
        public long NextSerial;
        public List<FireEdgeSavedBurn> ActiveFires;
        public List<FireEdgeSavedLink> PendingLinks;
        public List<Cell2> IgnitedHistory;
    }

    public sealed class RM_FireEdgeKernel
    {
        public const int ActionExpire = 0;
        public const int ActionArrive = 1;

        public static readonly Cell2[] NearOffsets =
        {
            new Cell2(0, -1), new Cell2(1, 0), new Cell2(0, 1), new Cell2(-1, 0),
            new Cell2(1, -1), new Cell2(1, 1), new Cell2(-1, 1), new Cell2(-1, -1),
        };

        public double Pace { get; private set; }
        public Dictionary<Cell2, BurnRecord> Fires { get; } = new Dictionary<Cell2, BurnRecord>();
        public HashSet<Cell2> Ignited { get; } = new HashSet<Cell2>();
        public Dictionary<CellPair, HeatLink> Links { get; } = new Dictionary<CellPair, HeatLink>();
        public Dictionary<Cell2, BurnRecord> BurnHistory { get; } = new Dictionary<Cell2, BurnRecord>();

        private readonly MinHeap<FireEdgeEvent> _queue;
        private bool _hasWind;
        private WindSample _wind;
        private long _nextSerial;

        public RM_FireEdgeKernel(double pace = 1.0)
        {
            Pace = pace;
            _queue = new MinHeap<FireEdgeEvent>(CompareEvents);
        }

        private static int CompareEvents(FireEdgeEvent a, FireEdgeEvent b)
        {
            int c = a.When.CompareTo(b.When);
            if (c != 0) return c;
            c = a.Action.CompareTo(b.Action);
            if (c != 0) return c;
            return a.Serial.CompareTo(b.Serial);
        }

        /// <summary>Exact port of sim/kernel.py::travel.</summary>
        public static double TravelTicks(WindSample wind, double dryness, double flammability, int dx, int dy, double pace = 1.0)
        {
            Vec2 wv = wind.UnitVector;
            double length = Math.Sqrt((double)(dx * dx + dy * dy));
            double dot = (dx * wv.X + dy * wv.Y) / length;
            double slow = dryness * (0.065 + 0.13 * dryness * dryness);
            slow /= 1.0 + wind.Strength * (0.025 + 0.16 * Math.Max(0.0, -dot));
            double posDot = Math.Max(0.0, dot);
            double fast = 0.048 * Math.Pow(wind.Strength, 1.67) * dryness * dryness * (posDot * posDot * posDot);
            double speed = Math.Min(6.0, (slow + fast) * pace * flammability);
            return speed > 0.0 ? IgnitionMath.TicksPerSecond * length / speed : double.PositiveInfinity;
        }

        /// <summary>Exact port of sim/kernel.py::KernelFire.lifetime.</summary>
        public static int LifetimeTicks(FuelProfile profile, double dryness)
        {
            return (int)(profile.Duration * (0.26 + 0.20 * dryness));
        }

        public bool IsAvailable(IIgnitionMap map, Cell2 cell)
        {
            return map.InBounds(cell)
                && !Fires.ContainsKey(cell)
                && !map.IsSubmerged(cell)
                && !map.HasFirefoam(cell)
                && FuelCatalog.IsCombustible(map.FuelAt(cell));
        }

        public bool CanLink(IIgnitionMap map, Cell2 source, Cell2 target)
        {
            if (!IsAvailable(map, target)) return false;
            if (source.X == target.X || source.Y == target.Y) return true;
            return FuelCatalog.IsCombustible(map.FuelAt(new Cell2(target.X, source.Y)))
                || FuelCatalog.IsCombustible(map.FuelAt(new Cell2(source.X, target.Y)));
        }

        public bool Light(
            IIgnitionMap map,
            Cell2 cell,
            double bornTick,
            WindSample currentWind,
            double startSize = 0.1,
            string cause = "unknown",
            string actorId = "unknown",
            Action<Cell2, BurnRecord> onIgnited = null)
        {
            if (!IsAvailable(map, cell)) return false;
            FuelKind fuel = map.FuelAt(cell);
            FuelCatalog.TryGetProfile(fuel, out FuelProfile profile);
            int lifetime = LifetimeTicks(profile, map.GlobalDryness);
            var burn = new BurnRecord(bornTick, startSize, bornTick + lifetime, fuel, cause, actorId);
            Fires[cell] = burn;
            Ignited.Add(cell);
            BurnHistory[cell] = burn;

            Push(burn.Ends, ActionExpire, cell, default(Cell2));
            WindSample windToUse = _hasWind ? _wind : currentWind;
            for (int i = 0; i < NearOffsets.Length; i++)
            {
                var target = new Cell2(cell.X + NearOffsets[i].X, cell.Y + NearOffsets[i].Y);
                if (CanLink(map, cell, target))
                    Plan(map, cell, target, bornTick, windToUse, 0.0);
            }

            onIgnited?.Invoke(cell, burn);
            return true;
        }

        public bool Expire(IIgnitionMap map, Cell2 cell)
        {
            if (!Fires.TryGetValue(cell, out BurnRecord burn)) return false;
            Fires.Remove(cell);
            map.SetFuel(cell, FuelKind.Burned);
            if (burn.Fuel == FuelKind.Wood || burn.Fuel == FuelKind.Door)
                map.RecordBreach(cell);
            for (int i = 0; i < NearOffsets.Length; i++)
            {
                var target = new Cell2(cell.X + NearOffsets[i].X, cell.Y + NearOffsets[i].Y);
                Links.Remove(new CellPair(cell, target));
            }
            return true;
        }

        /// <summary>A crew (or rain, foam, water) put the fire out before its fuel was spent: the cell keeps its fuel and
        /// its links end, so nothing spreads from it. Returns false when the cell is not burning.</summary>
        public bool Extinguish(Cell2 cell)
        {
            if (!Fires.Remove(cell)) return false;
            for (int i = 0; i < NearOffsets.Length; i++)
            {
                var target = new Cell2(cell.X + NearOffsets[i].X, cell.Y + NearOffsets[i].Y);
                Links.Remove(new CellPair(cell, target));
            }
            return true;
        }

        public void FuelCovered(Cell2 target)
        {
            for (int i = 0; i < NearOffsets.Length; i++)
            {
                var source = new Cell2(target.X + NearOffsets[i].X, target.Y + NearOffsets[i].Y);
                Links.Remove(new CellPair(source, target));
            }
        }

        public void FuelExposed(IIgnitionMap map, Cell2 target, double currentTick, WindSample currentWind)
        {
            WindSample windToUse = _hasWind ? _wind : currentWind;
            for (int i = 0; i < NearOffsets.Length; i++)
            {
                var source = new Cell2(target.X + NearOffsets[i].X, target.Y + NearOffsets[i].Y);
                if (Fires.ContainsKey(source) && CanLink(map, source, target))
                    Plan(map, source, target, currentTick, windToUse, 0.0);
            }
        }

        public bool IsFlameVisible(IIgnitionMap map, Cell2 cell, double currentTick)
        {
            if (!Fires.TryGetValue(cell, out BurnRecord burn)) return false;
            if (currentTick - burn.Born <= 210.0) return true;
            for (int i = 0; i < NearOffsets.Length; i++)
            {
                var n = new Cell2(cell.X + NearOffsets[i].X, cell.Y + NearOffsets[i].Y);
                if (IsAvailable(map, n)) return true;
            }
            return false;
        }

        /// <summary>The least alignment (cosine, seen from the query centre) of a cell with the upwind direction that still
        /// puts it on the upwind edge: about 46 degrees either side of straight upwind. On the square map (or a square
        /// query area) about the centre this arc holds the whole edge that faces the wind and no cell of a side edge,
        /// whose cells all lie 45 degrees or more off upwind. Bar incoming_fire_from_upwind: "the player sees it come in
        /// from the upwind edge ... With no safe upwind edge the fire waits." The former 0.25 (a 151-degree arc) lit side
        /// edges near the upwind corners when the upwind edge was bare (judge look LOOK-Ignition-blind_round-1).</summary>
        public const double UpwindEdgeMinAlignment = 0.70;

        /// <summary>
        /// Safe ignition query for Pyrelands fire clock (plan.md §Moving edge):
        /// Selects a fuelled upwind edge cell for the given wind, returning false (leave incident waiting)
        /// when no upwind edge cell is eligible; in calm, the first eligible edge cell may serve.
        /// </summary>
        public bool TrySelectSafeEdgeIgnition(IIgnitionMap map, WindSample wind, IReadOnlyList<Cell2> candidateEdgeCells, out Cell2 selected)
        {
            return TrySelectSafeEdgeIgnition(map, wind, candidateEdgeCells,
                new Cell2((int)Math.Round((map.Width - 1) * 0.5), (int)Math.Round((map.Height - 1) * 0.5)), out selected);
        }

        /// <summary>As above, with "upwind" measured from the query's own centre (a Burn query over a small area).</summary>
        public bool TrySelectSafeEdgeIgnition(IIgnitionMap map, WindSample wind, IReadOnlyList<Cell2> candidateEdgeCells, Cell2 centre, out Cell2 selected)
        {
            selected = default(Cell2);
            if (candidateEdgeCells == null || candidateEdgeCells.Count == 0) return false;

            if (wind.IsCalm || wind.Strength <= 0.0)
            {
                for (int i = 0; i < candidateEdgeCells.Count; i++)
                {
                    if (IsAvailable(map, candidateEdgeCells[i]))
                    {
                        selected = candidateEdgeCells[i];
                        return true;
                    }
                }
                return false;
            }

            // Upwind edge lies opposite the wind blow direction: dot(edge_from_center, -wind) >= UpwindEdgeMinAlignment
            double cx = centre.X;
            double cy = centre.Y;
            Vec2 wv = wind.UnitVector;
            double bestScore = double.NegativeInfinity;
            bool found = false;
            for (int i = 0; i < candidateEdgeCells.Count; i++)
            {
                Cell2 c = candidateEdgeCells[i];
                if (!IsAvailable(map, c)) continue;
                double rx = c.X - cx;
                double ry = c.Y - cy;
                double rlen = Math.Sqrt(rx * rx + ry * ry);
                if (rlen < 1e-6) continue;
                double upwindAlignment = (rx * (-wv.X) + ry * (-wv.Y)) / rlen;
                if (upwindAlignment >= UpwindEdgeMinAlignment && upwindAlignment > bestScore)
                {
                    bestScore = upwindAlignment;
                    selected = c;
                    found = true;
                }
            }
            return found;
        }

        public void Step(
            IIgnitionMap map,
            double currentTick,
            WindSample wind,
            RM_IgnitionSettingsData settings = null,
            Action<Cell2, BurnRecord> onIgnited = null,
            Action<Cell2, Cell2> onSpread = null)
        {
            // When moving fire is switched OFF, do not advance the custom moving edge (vanilla fire takes over).
            if (settings != null && !settings.MovingFireEnabled)
                return;

            bool paceChanged = false;
            if (settings != null)
            {
                double nextPace = RM_MovingFireKernel.EffectiveFirePace(settings);
                if (Math.Abs(nextPace - Pace) > 1e-6)
                {
                    Pace = nextPace;
                    paceChanged = true;
                }
            }

            if (!_hasWind)
            {
                _wind = wind;
                _hasWind = true;
            }
            if (paceChanged)
            {
                Replan(map, currentTick, _wind);
            }

            while (_queue.Count > 0 && _queue.Peek().When <= currentTick)
            {
                FireEdgeEvent ev = _queue.Pop();
                if (!Fires.TryGetValue(ev.Source, out BurnRecord sourceBurn))
                    continue;

                if (ev.Action == ActionExpire)
                {
                    // the expiry of an earlier fire on a cell that a crew put out and that later relit is stale
                    if (sourceBurn.Ends == ev.When)
                        Expire(map, ev.Source);
                }
                else
                {
                    var key = new CellPair(ev.Source, ev.Target);
                    if (Links.TryGetValue(key, out HeatLink link) && ev.When == link.Due)
                    {
                        Links.Remove(key);
                        if (IsAvailable(map, ev.Target))
                        {
                            bool lit = Light(map, ev.Target, ev.When, _wind, 0.1, sourceBurn.Cause, sourceBurn.ActorId, onIgnited);
                            if (lit)
                                onSpread?.Invoke(ev.Source, ev.Target);
                            else
                                Plan(map, ev.Source, ev.Target, ev.When, _wind, 0.0);
                        }
                    }
                }
            }

            if (!_wind.Equals(wind))
            {
                Replan(map, currentTick, wind);
            }
        }

        public FireEdgeSnapshot SaveState()
        {
            var fires = new List<FireEdgeSavedBurn>(Fires.Count);
            foreach (var kv in Fires)
                fires.Add(new FireEdgeSavedBurn { Cell = kv.Key, Burn = kv.Value });

            var links = new List<FireEdgeSavedLink>(Links.Count);
            foreach (var kv in Links)
                links.Add(new FireEdgeSavedLink { Source = kv.Key.Source, Target = kv.Key.Target, Link = kv.Value });

            return new FireEdgeSnapshot
            {
                Pace = Pace,
                HasWind = _hasWind,
                LastWind = _wind,
                NextSerial = _nextSerial,
                ActiveFires = fires,
                PendingLinks = links,
                IgnitedHistory = new List<Cell2>(Ignited),
            };
        }

        public void LoadState(FireEdgeSnapshot snap)
        {
            Fires.Clear();
            Links.Clear();
            Ignited.Clear();
            _queue.Clear();

            Pace = snap.Pace > 0.0 ? snap.Pace : 1.0;
            _hasWind = snap.HasWind;
            _wind = snap.LastWind;
            _nextSerial = snap.NextSerial;

            if (snap.IgnitedHistory != null)
            {
                for (int i = 0; i < snap.IgnitedHistory.Count; i++)
                    Ignited.Add(snap.IgnitedHistory[i]);
            }

            if (snap.ActiveFires != null)
            {
                for (int i = 0; i < snap.ActiveFires.Count; i++)
                {
                    var item = snap.ActiveFires[i];
                    Fires[item.Cell] = item.Burn;
                    BurnHistory[item.Cell] = item.Burn;
                    Push(item.Burn.Ends, ActionExpire, item.Cell, default(Cell2));
                }
            }

            if (snap.PendingLinks != null)
            {
                for (int i = 0; i < snap.PendingLinks.Count; i++)
                {
                    var item = snap.PendingLinks[i];
                    Links[new CellPair(item.Source, item.Target)] = item.Link;
                    Push(item.Link.Due, ActionArrive, item.Source, item.Target);
                }
            }
        }

        private void Push(double when, int action, Cell2 source, Cell2 target)
        {
            _queue.Push(new FireEdgeEvent
            {
                When = when,
                Action = action,
                Serial = _nextSerial++,
                Source = source,
                Target = target,
            });
        }

        private void Plan(IIgnitionMap map, Cell2 source, Cell2 target, double when, WindSample wind, double credit)
        {
            int dx = target.X - source.X;
            int dy = target.Y - source.Y;
            if (!FuelCatalog.TryGetProfile(map.FuelAt(target), out FuelProfile profile))
                return;
            double duration = TravelTicks(wind, map.GlobalDryness, profile.Flammability, dx, dy, Pace);
            if (double.IsPositiveInfinity(duration))
                return;
            var link = new HeatLink(when, duration, Math.Min(1.0, credit));
            Links[new CellPair(source, target)] = link;
            Push(link.Due, ActionArrive, source, target);
        }

        private void Replan(IIgnitionMap map, double currentTick, WindSample newWind)
        {
            var oldLinks = new List<KeyValuePair<CellPair, HeatLink>>(Links);
            Links.Clear();

            var kept = new List<FireEdgeEvent>();
            foreach (FireEdgeEvent ev in _queue.SnapshotItems())
            {
                if (ev.Action != ActionArrive)
                    kept.Add(ev);
            }
            _queue.RebuildFrom(kept);
            _wind = newWind;

            for (int i = 0; i < oldLinks.Count; i++)
            {
                CellPair pair = oldLinks[i].Key;
                HeatLink link = oldLinks[i].Value;
                if (IsAvailable(map, pair.Target))
                {
                    double elapsed = currentTick - link.Began;
                    double accumulated = link.Credit + elapsed / link.Duration;
                    Plan(map, pair.Source, pair.Target, currentTick, newWind, accumulated);
                }
            }
        }
    }
}
