// Pure C# continuous ember flight and landing kernel ported from
// design/specs/2026-12-01-ignition-engine-proof/sim/embers.py.
// Every active fire sheds embers in calm and wind; flights track live wind, survive source extinction
// and save/load round-trips, and resolve ignition once on touchdown using current target fuel & dryness.
// Zero Verse/UnityEngine dependencies.
using System;
using System.Collections.Generic;

namespace RimMandrake.Ignition
{
    public struct EmberFlight
    {
        public long Serial;
        public Cell2 Source;
        public int LaunchedTick;
        public int LandsTick;
        public double Heat;
        public double ScatterX;
        public double ScatterY;
        public double WindXAtLaunch;
        public double WindYAtLaunch;
        public double Roll;
        public string Cause;
        public string ActorId;
        /// <summary>The flight's own drift beyond the shared weather drift: what the local flow over the flight
        /// (fire inflow, a fan) added. 0 when the flight met no local flow.</summary>
        public double LocalX;
        public double LocalY;
        /// <summary>The fire weather column's loft over the source at launch (0 none). The column carries the ember above
        /// the surface flow for the lofted part of its flight (Launch: aloft (1 + Loft) times as long), so only the plain
        /// hop's share of the flight, 1 / (1 + Loft), meets the surface flow (the column's own inflow, a fan).</summary>
        public double Loft;
        /// <summary>What the local flow added to LocalX/LocalY at the last kernel step (cells per step). Not saved: only
        /// the draw reads it, to carry the flight on smoothly between steps (DrawPositionOf); 0 after a load until the
        /// next step.</summary>
        public double LastLocalX;
        public double LastLocalY;

        public double RemainingHeat => Heat * Math.Exp(-(LandsTick - LaunchedTick) / (120.0 + 60.0 * Heat));
    }

    public struct EmberPosition
    {
        public double X;
        public double Y;
        public double Height;

        public EmberPosition(double x, double y, double height)
        {
            X = x;
            Y = y;
            Height = height;
        }
    }

    public struct EmberLanding
    {
        public EmberFlight Flight;
        public Cell2 Target;
        public bool Lit;

        public bool CanLight(double flammability)
        {
            return Flight.Roll < RM_EmberKernel.IgnitionChance(Flight.RemainingHeat, flammability);
        }
    }

    public struct EmberSourceSchedule
    {
        public int WhenTick;
        public Cell2 Cell;
        public double BornTick;
    }

    public struct EmberSnapshot
    {
        public double DriftScale;
        public double WindX;
        public double WindY;
        public long NextSerial;
        public ulong RngState;
        public List<EmberFlight> Flights;
        public List<EmberSourceSchedule> Sources;
    }

    public sealed class RM_EmberKernel
    {
        public const int EmissionIntervalTicks = IgnitionMath.TicksPerSecond;

        public double DriftScale { get; private set; }
        public double WindX { get; set; }
        public double WindY { get; set; }
        public DeterministicRng Rng { get; private set; }
        /// <summary>The tick of the last Step and the shared wind drift it added to WindX/WindY. Not saved: only the draw
        /// reads them (DrawPositionOf). Step moves the shared drift every StepTicks ticks; a draw that read WindX alone
        /// showed every ember still for StepTicks ticks and then a jump of the whole step's drift (1.75 cells at wind 24),
        /// the user's "lurch and stutter forward" (2026-12-15).</summary>
        public int LastStepTick { get; private set; } = int.MinValue;
        public double LastDriftX { get; private set; }
        public double LastDriftY { get; private set; }
        public Dictionary<long, EmberFlight> Flights { get; } = new Dictionary<long, EmberFlight>();
        public HashSet<Cell2> Spots { get; } = new HashSet<Cell2>();

        private readonly MinHeap<EmberSourceSchedule> _sources;
        private readonly MinHeap<ArrivalEntry> _arrivals;
        private long _nextSerial;

        private struct ArrivalEntry
        {
            public int LandsTick;
            public long Serial;
        }

        public RM_EmberKernel(ulong seed = 10011UL, double driftScale = 1.0)
        {
            DriftScale = driftScale;
            Rng = new DeterministicRng(seed);
            _sources = new MinHeap<EmberSourceSchedule>(CompareSource);
            _arrivals = new MinHeap<ArrivalEntry>(CompareArrival);
        }

        private static int CompareSource(EmberSourceSchedule a, EmberSourceSchedule b)
        {
            int c = a.WhenTick.CompareTo(b.WhenTick);
            if (c != 0) return c;
            c = a.Cell.CompareTo(b.Cell);
            if (c != 0) return c;
            return a.BornTick.CompareTo(b.BornTick);
        }

        private static int CompareArrival(ArrivalEntry a, ArrivalEntry b)
        {
            int c = a.LandsTick.CompareTo(b.LandsTick);
            return c != 0 ? c : a.Serial.CompareTo(b.Serial);
        }

        public bool HasAirborneFlights => Flights.Count > 0;

        /// <summary>Exact port of sim/embers.py::source_heat.</summary>
        public static double SourceHeat(BurnRecord burn, double dryness, double tick)
        {
            FuelCatalog.TryGetProfile(burn.Fuel, out FuelProfile profile);
            FuelCatalog.TryGetProfile(FuelKind.Dry, out FuelProfile dryProfile);
            double maturity = -IgnitionMath.ExpM1(-(tick - burn.Born) / 1500.0);
            double fuelHeat = 0.6 + 0.4 * profile.Duration / dryProfile.Duration;
            double remainingFuel = -IgnitionMath.ExpM1(-(burn.Ends - tick) / 240.0);
            double size = burn.StartsAt + (1.75 - burn.StartsAt) * maturity;
            return fuelHeat * (0.08 + 0.92 * dryness) * size * remainingFuel;
        }

        /// <summary>Exact port of sim/embers.py::ember_rate.</summary>
        public static double EmberRate(double heat, double windStrength)
        {
            return (0.45 + 0.55 * heat) * (1.0 + 0.055 * windStrength);
        }

        /// <summary>Exact port of sim/embers.py::flight_seconds.</summary>
        public static double FlightSeconds(double heat)
        {
            return 0.15 + 0.73 * heat;
        }

        /// <summary>Exact port of sim/embers.py::drift_speed.</summary>
        public static double DriftSpeed(double windStrength)
        {
            if (windStrength <= 0.0) return 0.0;
            return 10.5 * Math.Pow(windStrength / 24.0, 3.1);
        }

        /// <summary>Exact port of sim/embers.py::drift.</summary>
        public static Vec2 DriftStep(WindSample wind)
        {
            double speed = DriftSpeed(wind.Strength) * IgnitionMath.StepTicks / IgnitionMath.TicksPerSecond;
            Vec2 wv = wind.UnitVector;
            return new Vec2(wv.X * speed, wv.Y * speed);
        }

        /// <summary>Exact port of sim/embers.py::ignition_chance.</summary>
        public static double IgnitionChance(double heat, double flammability)
        {
            if (heat <= 0.0 || flammability <= 0.0) return 0.0;
            double h2 = heat * heat;
            return -IgnitionMath.ExpM1(-0.95 * h2 * h2 * flammability);
        }

        /// <summary>Exact port of sim/embers.py::EmberField.coordinates.</summary>
        public static EmberPosition Coordinates(EmberFlight flight, double tick, double windX, double windY)
        {
            double span = flight.LandsTick - flight.LaunchedTick;
            double part = span > 0.0 ? (tick - flight.LaunchedTick) / span : 1.0;
            double height = (1.0 - part) * (0.15 + 4.0 * part * (0.25 + 0.7 * flight.Heat));
            double x = flight.Source.X + windX - flight.WindXAtLaunch + flight.LocalX + part * flight.ScatterX;
            double y = flight.Source.Y + windY - flight.WindYAtLaunch + flight.LocalY + part * flight.ScatterY;
            return new EmberPosition(x, y, height);
        }

        public EmberPosition PositionOf(EmberFlight flight, double tick)
        {
            return Coordinates(flight, tick, WindX, WindY);
        }

        /// <summary>Where a flight draws at a fractional <paramref name="tick"/> (the game tick plus the share of the next tick
        /// already elapsed in real time). Between two steps the flight goes on at the drift the last step added (shared and
        /// local), so the drawn point moves every frame; at the next step the kernel's own drift takes over at the same point
        /// while the wind holds. The kernel's flight, landing and saved state are untouched.</summary>
        public EmberPosition DrawPositionOf(EmberFlight flight, double tick)
        {
            double k = DrawStepShare(tick);
            return Coordinates(flight, tick, WindX + k * (LastDriftX + flight.LastLocalX), WindY + k * (LastDriftY + flight.LastLocalY));
        }

        /// <summary>Where the drawn flight was <paramref name="ticksBack"/> ticks before <paramref name="tick"/> on the same
        /// drawn path (never before its launch): the trail behind the drawn point.</summary>
        public EmberPosition DrawTrailOf(EmberFlight flight, double tick, double ticksBack)
        {
            double back = Math.Max(0.0, Math.Min(ticksBack, tick - flight.LaunchedTick));
            double k = DrawStepShare(tick);
            double perTick = 1.0 / IgnitionMath.StepTicks;
            double dx = LastDriftX + flight.LastLocalX, dy = LastDriftY + flight.LastLocalY;
            return Coordinates(flight, tick - back, WindX + (k - back * perTick) * dx, WindY + (k - back * perTick) * dy);
        }

        private double DrawStepShare(double tick)
        {
            if (LastStepTick == int.MinValue) return 0.0;
            return IgnitionMath.Clamp((tick - LastStepTick) / IgnitionMath.StepTicks, 0.0, 1.0);
        }

        /// <summary>The share of a flight that meets the surface flow: 1 / (1 + Loft) (1 for a flight no column lofted).</summary>
        public static double SurfaceShare(EmberFlight flight) => 1.0 / (1.0 + Math.Max(0.0, flight.Loft));

        /// <summary>The flight's ground velocity (cells per tick) in the wind that blows over it: the wind drift the
        /// kernel adds each step plus the flight's own scatter. weather: the shared weather wind of the step; with it, a
        /// lofted flight takes the surface flow over it at its SurfaceShare, as Step moves it.</summary>
        public Vec2 VelocityOf(EmberFlight flight, double tick, WindSample windOver, WindSample? weather = null)
        {
            double span = flight.LandsTick - flight.LaunchedTick;
            Vec2 d = DriftStep(windOver);
            if (weather.HasValue && flight.Loft > 0.0)
            {
                Vec2 w = DriftStep(weather.Value);
                double share = SurfaceShare(flight);
                d = new Vec2(w.X + share * (d.X - w.X), w.Y + share * (d.Y - w.Y));
            }
            double sx = span > 0.0 ? flight.ScatterX / span : 0.0;
            double sy = span > 0.0 ? flight.ScatterY / span : 0.0;
            return new Vec2(d.X * DriftScale / IgnitionMath.StepTicks + sx, d.Y * DriftScale / IgnitionMath.StepTicks + sy);
        }

        /// <summary>Exact port of sim/embers.py::EmberField.project.</summary>
        public EmberPosition ProjectLanding(EmberFlight flight, double currentTick, WindSample steadyWind)
        {
            Vec2 d = DriftStep(steadyWind);
            double steps = (flight.LandsTick - currentTick) / IgnitionMath.StepTicks * DriftScale;
            return Coordinates(flight, flight.LandsTick, WindX + steps * d.X, WindY + steps * d.Y);
        }

        public void RegisterFireSource(int currentTick, Cell2 cell, BurnRecord burn)
        {
            int phases = EmissionIntervalTicks / IgnitionMath.StepTicks;
            int raw = (53 * cell.X + 97 * cell.Y) % phases;
            if (raw < 0) raw += phases;
            int phase = 1 + raw;
            _sources.Push(new EmberSourceSchedule
            {
                WhenTick = currentTick + phase * IgnitionMath.StepTicks,
                Cell = cell,
                BornTick = burn.Born,
            });
        }

        /// <summary>One flight from a source. loft: the fire weather column's loft over the source (0 none): the column
        /// carries the ember higher, so it stays aloft (1 + loft) times as long. With loft 0 this is the plain port.</summary>
        public EmberFlight Launch(int currentTick, Cell2 source, double heat, string cause = "ember", string actorId = "unknown",
            double loft = 0.0)
        {
            double duration = FlightSeconds(heat) * (1.0 + Math.Max(0.0, loft)) * Rng.Uniform(0.70, 1.30);
            int durationTicks = (int)Math.Ceiling(duration * IgnitionMath.TicksPerSecond / IgnitionMath.StepTicks) * IgnitionMath.StepTicks;
            if (durationTicks < IgnitionMath.StepTicks) durationTicks = IgnitionMath.StepTicks;

            long serial = _nextSerial++;
            var flight = new EmberFlight
            {
                Serial = serial,
                Source = source,
                LaunchedTick = currentTick,
                LandsTick = currentTick + durationTicks,
                Heat = heat,
                ScatterX = Rng.Uniform(-0.88, 0.88),
                ScatterY = Rng.Uniform(-0.88, 0.88),
                WindXAtLaunch = WindX,
                WindYAtLaunch = WindY,
                Roll = Rng.NextDouble(),
                Cause = string.IsNullOrEmpty(cause) ? "ember" : cause,
                ActorId = string.IsNullOrEmpty(actorId) ? "unknown" : actorId,
                Loft = Math.Max(0.0, loft),
            };
            Flights[serial] = flight;
            _arrivals.Push(new ArrivalEntry { LandsTick = flight.LandsTick, Serial = serial });
            return flight;
        }

        /// <summary>The heat of a contained steady flame (a lit campfire, a fueled stove): it rises with the building's
        /// heat output up to a campfire's 21/s and stays below an open ground fire's young flame, so its sparks rise and
        /// settle close by in calm and a gale carries them, while the touchdown heat decides any ignition.</summary>
        public static double HearthHeat(double heatPerSecond)
        {
            double h = Math.Max(0.0, heatPerSecond) / 21.0;
            return 0.15 + 0.05 * Math.Min(1.0, h);
        }

        /// <summary>A hearth's sparks are many and small: its launch rate is this multiple of a front cell's at the same
        /// heat, so a lit campfire shows sparks most of the time while each small spark lands cool (its touchdown heat,
        /// not a rule, keeps a calm hearth from lighting the grass beside it in all but rare landings).</summary>
        public const double HearthSparkRate = 6.0;

        /// <summary>One emission draw of a steady source (a lit hearth): the same Poisson draw as a front cell's, at a fixed
        /// heat. Call once per EmissionIntervalTicks. Returns the number of flights launched (0 when disabled).</summary>
        public int EmitSteady(int currentTick, Cell2 cell, double heat, double windStrength, bool enabled, string cause, string actorId,
            int intervalTicks = EmissionIntervalTicks, double rateFactor = 1.0)
        {
            if (!enabled || heat <= 0.0) return 0;
            double stop = Math.Exp(-EmberRate(heat, windStrength) * rateFactor * intervalTicks / IgnitionMath.TicksPerSecond);
            double draw = Rng.NextDouble();
            int n = 0;
            while (draw > stop)
            {
                Launch(currentTick, cell, heat, cause, actorId);
                n++;
                draw *= Rng.NextDouble();
            }
            return n;
        }

        /// <summary>Inject a specific flight (used by tests and reload fixtures).</summary>
        public void AddFlight(EmberFlight flight)
        {
            if (flight.Serial >= _nextSerial) _nextSerial = flight.Serial + 1;
            Flights[flight.Serial] = flight;
            _arrivals.Push(new ArrivalEntry { LandsTick = flight.LandsTick, Serial = flight.Serial });
        }

        public void Step(
            IIgnitionMap map,
            RM_FireEdgeKernel fireEdge,
            int currentTick,
            WindSample windBefore,
            WindSample windNow,
            RM_IgnitionSettingsData settings = null,
            Action<EmberLanding> onLanding = null,
            Func<EmberFlight, double, double> ignitionChanceOverride = null,
            Func<double, double, WindSample> localWind = null,
            Func<Cell2, double> loftAt = null)
        {
            // Embers ride the movingFireEnabled switch (plan.md §Settings).
            // When OFF, launch no new embers and let any already-airborne flights clear safely without igniting.
            bool enabled = settings == null || settings.MovingFireEnabled;

            if (_sources.Count == 0 && _arrivals.Count == 0)
                return;

            Vec2 driftDelta = DriftStep(windBefore);
            WindX += driftDelta.X * DriftScale;
            WindY += driftDelta.Y * DriftScale;
            LastStepTick = currentTick;
            LastDriftX = driftDelta.X * DriftScale;
            LastDriftY = driftDelta.Y * DriftScale;

            // plan.md fire weather: the local flow (inflow, a fan) bends the flights over it. Each flight adds the
            // difference between the drift of the wind over it and the shared weather drift, for the share of its flight
            // that meets the surface flow (a flight the column lofted rides above it for the rest: sc_embers heat_changes_reach).
            if (localWind != null && Flights.Count > 0)
            {
                var serials = new List<long>(Flights.Keys);
                foreach (long serial in serials)
                {
                    EmberFlight f = Flights[serial];
                    EmberPosition at = PositionOf(f, currentTick);
                    Vec2 own = DriftStep(localWind(at.X, at.Y));
                    double share = SurfaceShare(f);
                    f.LastLocalX = share * (own.X - driftDelta.X) * DriftScale;
                    f.LastLocalY = share * (own.Y - driftDelta.Y) * DriftScale;
                    f.LocalX += f.LastLocalX;
                    f.LocalY += f.LastLocalY;
                    Flights[serial] = f;
                }
            }

            while (_arrivals.Count > 0 && _arrivals.Peek().LandsTick <= currentTick)
            {
                ArrivalEntry entry = _arrivals.Pop();
                if (!Flights.TryGetValue(entry.Serial, out EmberFlight flight))
                    continue;
                Flights.Remove(entry.Serial);

                EmberPosition pos = PositionOf(flight, currentTick);
                var target = new Cell2(
                    (int)Math.Round(pos.X, MidpointRounding.ToEven),
                    (int)Math.Round(pos.Y, MidpointRounding.ToEven));

                bool lit = false;
                if (enabled && fireEdge.IsAvailable(map, target))
                {
                    double flam = IgnitionMath.FlammabilityAt(map, target);
                    double chance = ignitionChanceOverride != null
                        ? ignitionChanceOverride(flight, flam)
                        : IgnitionChance(flight.RemainingHeat, flam);
                    if (flight.Roll < chance)
                    {
                        lit = fireEdge.Light(
                            map,
                            target,
                            currentTick,
                            windNow,
                            0.1,
                            flight.Cause,
                            flight.ActorId,
                            (cell, burn) => RegisterFireSource(currentTick, cell, burn));
                        if (lit)
                            Spots.Add(target);
                    }
                }

                onLanding?.Invoke(new EmberLanding { Flight = flight, Target = target, Lit = lit });
            }

            while (_sources.Count > 0 && _sources.Peek().WhenTick <= currentTick)
            {
                EmberSourceSchedule sched = _sources.Pop();
                if (!fireEdge.Fires.TryGetValue(sched.Cell, out BurnRecord burn) || burn.Born != sched.BornTick)
                    continue;

                if (enabled)
                {
                    double heat = SourceHeat(burn, map.DrynessAt(sched.Cell), sched.WhenTick);
                    double stop = Math.Exp(-EmberRate(heat, windNow.Strength) * EmissionIntervalTicks / IgnitionMath.TicksPerSecond);
                    double draw = Rng.NextDouble();
                    while (draw > stop)
                    {
                        Launch(currentTick, sched.Cell, heat, burn.Cause, burn.ActorId, loftAt != null ? loftAt(sched.Cell) : 0.0);
                        draw *= Rng.NextDouble();
                    }
                }

                if (sched.WhenTick + EmissionIntervalTicks < burn.Ends)
                {
                    _sources.Push(new EmberSourceSchedule
                    {
                        WhenTick = sched.WhenTick + EmissionIntervalTicks,
                        Cell = sched.Cell,
                        BornTick = sched.BornTick,
                    });
                }
            }
        }

        public EmberSnapshot SaveState()
        {
            var flights = new List<EmberFlight>(Flights.Values);
            flights.Sort((a, b) => a.Serial.CompareTo(b.Serial));
            return new EmberSnapshot
            {
                DriftScale = DriftScale,
                WindX = WindX,
                WindY = WindY,
                NextSerial = _nextSerial,
                RngState = Rng.State,
                Flights = flights,
                Sources = _sources.SnapshotItems(),
            };
        }

        public void LoadState(EmberSnapshot snap)
        {
            DriftScale = snap.DriftScale;
            WindX = snap.WindX;
            WindY = snap.WindY;
            _nextSerial = snap.NextSerial;
            Rng = new DeterministicRng(snap.RngState);

            Flights.Clear();
            _arrivals.Clear();
            if (snap.Flights != null)
            {
                for (int i = 0; i < snap.Flights.Count; i++)
                {
                    EmberFlight f = snap.Flights[i];
                    Flights[f.Serial] = f;
                    _arrivals.Push(new ArrivalEntry { LandsTick = f.LandsTick, Serial = f.Serial });
                }
            }

            _sources.Clear();
            if (snap.Sources != null)
                _sources.RebuildFrom(snap.Sources);
        }
    }
}
