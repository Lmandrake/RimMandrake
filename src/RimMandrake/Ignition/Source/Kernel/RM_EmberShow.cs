// The Ember look he approved (his words, 11:00 AM PST 2026-12-15: "As far as the animated embers outside yourself. Those
// are superb!"), ported from its specification, src/RimMandrake/Ignition/ember_mockup.py. Pure C#, draw only: nothing here
// changes the fire. RM_IgnitionDraw.EmberGlow turns the pieces into meshes; EmberLookTests reads the same numbers.
//
// Three kinds of drawn ember (ember_mockup.py's model, which he approved):
//   rise  leaves the flame top in the fire's updraft, lifts, takes the air's speed within Tau seconds, wanders on smooth
//         noise (sums of sines: no per-tick jumps) and winks out in the air. A kernel flight that will not touch down
//         (EmberFlightKind.Rise) draws as one, and a fire's trickle and log pops (decoration, Trickle and Pops) add more.
//   arc   a kernel flight that lands (EmberFlightKind.Lands): it rides the kernel's own path to its touchdown point, so it
//         touches down exactly where the kernel rolls, lifted on a parabola with a wander that dies at both ends. At its
//         touchdown it glows on the ground 0.35 to 0.75 s; if the roll lit the cell, a short flare.
//   dud   two or three per arc fly toward cells at risk near the arc's cell and wink out on the way: they never touch
//         down, so "an ember landed there" always means "that cell was rolled".
// Every ember: an orange body, a yellow-white core, a soft additive glow, a streak along the path of the last tenth of a
// second, and on about 65% a pale smoke trail of the last 0.4 s, widening and fading.
// The air an ember rides: AirCellsPerSecondPerStrength cells per second per unit of Ignition's wind strength (the
// mock-up's 0.38: at speed 1 one game second is one real second, so the same number reads the same); none indoors.
using System;
using System.Collections.Generic;

namespace RimMandrake.Ignition
{
    public enum EmberLookKind : byte { Rise = 1, Arc = 2, Dud = 3 }

    public enum EmberPieceKind : byte
    {
        Smoke,       // a smoke trail segment (lit by the scene)
        Streak,      // the path of the last tenth of a second (glowing)
        Halo,        // the soft glow around a flying ember (additive)
        Body,        // the orange body (glowing)
        Core,        // the yellow-white core (glowing)
        GroundHalo,  // a touched-down ember's glow (additive)
        GroundBody,
        GroundCore,
        Flare,       // the flash of a catch (additive)
    }

    /// <summary>One quad to draw: a round piece centred at (X, Z) Width cells wide, or a streak or smoke segment from
    /// (X2, Z2) (its tail) to (X, Z) (its head) Width cells wide. Colour R, G, B in 0..1 and opacity Alpha in 0..1 (for an
    /// additive piece the light added is colour times Alpha). Id names the drawn ember (one id per ember for its life).</summary>
    public struct EmberPiece
    {
        public EmberPieceKind Kind;
        public long Id;
        public double X, Z, X2, Z2, Width, Alpha, R, G, B;
    }

    public sealed class RM_EmberShow
    {
        // ------------------------------------------------------------ the numbers of ember_mockup.py
        public const double AirCellsPerSecondPerStrength = 0.38;
        public const double Tau = 0.25;
        public const double FlameTop = 0.45;
        public const double HeightToScreen = 0.6;
        /// <summary>Cells per pixel of the mock-up's gaussian sizes: between its close zoom (56 px a cell, 0.018) and its play
        /// zoom (28 px a cell drawn at sqrt(0.5) size, 0.025).</summary>
        public const double CellsPerPixel = 0.022;
        public const double HaloSigma = 5.0 * CellsPerPixel, BodySigma = 1.9 * CellsPerPixel, CoreSigma = 0.95 * CellsPerPixel;
        public const double StreakSigma = 1.0 * CellsPerPixel;
        /// <summary>A drawn round piece is SigmaToWidth sigmas wide (the picture's gaussian reaches its edge at 3 sigma).</summary>
        public const double SigmaToWidth = 6.0;
        public const double StreakSeconds = 0.055, SmokeSeconds = 0.4, SmokyShare = 0.65;
        public const double CoreR = 1.0, CoreG = 244.0 / 255.0, CoreB = 205.0 / 255.0;
        public const double HaloR = 1.0, HaloG = 120.0 / 255.0, HaloB = 20.0 / 255.0;
        public const double SmokeR = 222.0 / 255.0, SmokeG = 216.0 / 255.0, SmokeB = 206.0 / 255.0;
        private const double SecondsPerTick = 1.0 / IgnitionMath.TicksPerSecond;

        /// <summary>The orange of an ember's body at glow g (0..1): the mock-up's BODY_HOT * g + BODY_COOL * (1 - g).</summary>
        public static void BodyColour(double g, out double r, out double gr, out double b)
        {
            g = IgnitionMath.Clamp(g, 0.0, 1.0);
            r = (255.0 * g + 240.0 * (1 - g)) / 255.0;
            gr = (150.0 * g + 105.0 * (1 - g)) / 255.0;
            b = (30.0 * g + 18.0 * (1 - g)) / 255.0;
        }

        /// <summary>The air a drawn ember rides, cells per second: the wind's direction at AirCellsPerSecondPerStrength
        /// per unit of strength; none in a closed roofed room or in still air.</summary>
        public static Vec2 AirOf(WindSample wind, bool sheltered)
        {
            if (sheltered || wind.Strength <= 0.0) return new Vec2(0.0, 0.0);
            Vec2 u = wind.UnitVector;
            double s = AirCellsPerSecondPerStrength * wind.Strength;
            return new Vec2(u.X * s, u.Y * s);
        }

        // ------------------------------------------------------------ state
        // a struct held inline in its Ember (five per drawn ember): built once, then only read
        private struct Smooth
        {
            private readonly double f0, f1, f2, p0, p1, p2, w0, w1, w2;
            public Smooth(DeterministicRng rng, double fmin, double fmax, int n = 3)
            {
                f0 = rng.Uniform(fmin, fmax); f1 = rng.Uniform(fmin, fmax); f2 = n > 2 ? rng.Uniform(fmin, fmax) : 0.0;
                p0 = rng.Uniform(0, 2 * Math.PI); p1 = rng.Uniform(0, 2 * Math.PI); p2 = rng.Uniform(0, 2 * Math.PI);
                w0 = rng.Uniform(0.5, 1.0); w1 = rng.Uniform(0.5, 1.0); w2 = n > 2 ? rng.Uniform(0.5, 1.0) : 0.0;
                double sum = w0 + w1 + w2;
                w0 /= sum; w1 /= sum; w2 /= sum;
            }
            public double At(double t) => w0 * Math.Sin(2 * Math.PI * f0 * t + p0) + w1 * Math.Sin(2 * Math.PI * f1 * t + p1)
                + w2 * Math.Sin(2 * Math.PI * f2 * t + p2);
        }

        private sealed class Ember
        {
            public long Id;
            public EmberLookKind Kind;
            public long Serial = -1;
            public double Birth;              // tick
            public double SrcX, SrcY;         // the source's centre (cells)
            public double AirX, AirY;         // cells per second
            public double Life;               // seconds (rise: its life; dud: its whole flight)
            public double DudAt;              // share of a dud's flight where it winks out
            public double TargetX, TargetY;   // a dud's target, an arc's projected end (cells)
            public double Lift, LiftT, Wander, KickX, KickY, OffX, OffY, Apex, Base, Size;
            public bool Smoky;
            public Smooth Nx, Ny, Nh, Fl1, Fl2;

            public double End => Kind == EmberLookKind.Rise ? Life : Kind == EmberLookKind.Dud ? Life * DudAt : Life;

            /// <summary>Back to the state `new Ember()` has (a pooled ember is reused only after this).</summary>
            public void Reset()
            {
                Id = 0; Kind = default(EmberLookKind); Serial = -1; Birth = 0;
                SrcX = 0; SrcY = 0; AirX = 0; AirY = 0; Life = 0; DudAt = 0; TargetX = 0; TargetY = 0;
                Lift = 0; LiftT = 0; Wander = 0; KickX = 0; KickY = 0; OffX = 0; OffY = 0; Apex = 0; Base = 0; Size = 0;
                Smoky = false;
                Nx = default(Smooth); Ny = default(Smooth); Nh = default(Smooth); Fl1 = default(Smooth); Fl2 = default(Smooth);
            }
        }

        /// <summary>Embers the frame dropped, kept for reuse (allocation clean-up: one object per drawn ember otherwise).
        /// An ember enters only once nothing refers to it (out of _embers and _arcBySerial); capped so it never holds much.</summary>
        private readonly Stack<Ember> _pool = new Stack<Ember>();
        private const int PoolCap = 16384;

        private void Recycle(Ember e)
        {
            if (_pool.Count < PoolCap) _pool.Push(e);
        }

        private struct Glow
        {
            public double X, Y, Birth, Life;
            public long Id;
        }

        private readonly DeterministicRng _rng;
        private readonly List<Ember> _embers = new List<Ember>();
        private readonly Dictionary<long, Ember> _arcBySerial = new Dictionary<long, Ember>();
        private readonly List<Glow> _glows = new List<Glow>();
        private readonly List<Glow> _flares = new List<Glow>();
        private long _nextId = 1;
        /// <summary>SeeFlight's cells at risk near an arc's end (reused: SeeFlight is not re-entrant).</summary>
        private readonly List<Cell2> _nearScratch = new List<Cell2>(9);

        /// <summary>Counts since this show began: landing arcs, duds, and ground glows (one per touchdown).</summary>
        public int Arcs { get; private set; }
        public int Duds { get; private set; }
        public int Touchdowns { get; private set; }
        public int Count => _embers.Count;

        public RM_EmberShow(ulong seed = 20261215UL) { _rng = new DeterministicRng(seed); }

        private double Normal(double sd)
        {
            double u1 = Math.Max(1e-12, _rng.NextDouble()), u2 = _rng.NextDouble();
            return sd * Math.Sqrt(-2.0 * Math.Log(u1)) * Math.Cos(2 * Math.PI * u2);
        }

        private double Exponential(double mean) => -mean * Math.Log(Math.Max(1e-12, 1.0 - _rng.NextDouble()));

        private int Poisson(double mean)
        {
            if (mean <= 0.0) return 0;
            double stop = Math.Exp(-mean), p = _rng.NextDouble();
            int n = 0;
            while (p > stop) { n++; p *= _rng.NextDouble(); }
            return n;
        }

        private Ember NewEmber(EmberLookKind kind, double birth, double sx, double sy, Vec2 air)
        {
            Ember e;
            if (_pool.Count > 0) { e = _pool.Pop(); e.Reset(); }
            else e = new Ember();
            // the same assignments, in the same order (and so the same draws), as the object initializer this replaced
            e.Id = _nextId++; e.Kind = kind; e.Birth = birth; e.SrcX = sx; e.SrcY = sy; e.AirX = air.X; e.AirY = air.Y;
            e.Nx = new Smooth(_rng, 0.8, 3.2); e.Ny = new Smooth(_rng, 0.8, 3.2); e.Nh = new Smooth(_rng, 1.0, 3.5);
            e.Fl1 = new Smooth(_rng, 4.0, 9.0, 2); e.Fl2 = new Smooth(_rng, 9.0, 15.0, 2);
            e.Base = _rng.Uniform(0.80, 1.0); e.Size = _rng.Uniform(0.85, 1.25); e.Smoky = _rng.NextDouble() < SmokyShare;
            e.OffX = Normal(0.12); e.OffY = Normal(0.06);
            return e;
        }

        // ------------------------------------------------------------ births
        private Ember BuildRise(double birthTick, double x, double y, Vec2 air)
        {
            Ember e = NewEmber(EmberLookKind.Rise, birthTick, x, y, air);
            double speed = Math.Sqrt(air.X * air.X + air.Y * air.Y);
            // many short lives, a few long: the wink-out along the way
            e.Life = Math.Min(2.4, 0.30 + Exponential(speed < 0.5 ? 0.65 : 0.55));
            e.Lift = _rng.Uniform(2.2, 5.0) / (1.0 + 0.15 * speed);   // a strong wind lays the updraft over
            e.LiftT = _rng.Uniform(0.5, 0.9);
            e.Wander = _rng.Uniform(0.25, 0.45) + 0.02 * speed;
            e.KickX = Normal(0.35);                                    // the pop out of the wood
            e.KickY = Normal(0.25);
            return e;
        }

        /// <summary>One rising ember born at <paramref name="birthTick"/> over the source centre (x, y).</summary>
        public void AddRise(double birthTick, double x, double y, Vec2 air)
        {
            _embers.Add(BuildRise(birthTick, x, y, air));
        }

        /// <summary>Seeds draw-only rising embers from the past <paramref name="historyTicks"/> (capped at max Rise life
        /// 2.4 s) for a fire already burning when a save loads paused: exact stationary Poisson thinning of AddRise so a
        /// paused loaded save immediately shows glowing embers and wispy smoke trails without touching kernel state.</summary>
        public int WarmStart(double nowTick, double historyTicks, double x, double y, double perSecond, Vec2 air, double minAgeTicks = 0.0)
        {
            double maxHistory = Math.Min(historyTicks, 2.4 * IgnitionMath.TicksPerSecond);
            if (perSecond <= 0.0 || maxHistory <= minAgeTicks) return 0;
            double window = maxHistory - minAgeTicks;
            int candidates = Poisson(perSecond * window * SecondsPerTick);
            int alive = 0;
            for (int i = 0; i < candidates; i++)
            {
                double ageTicks = minAgeTicks + _rng.NextDouble() * window;
                Ember e = BuildRise(nowTick - ageTicks, x, y, air);
                if (ageTicks * SecondsPerTick <= e.End)
                {
                    _embers.Add(e);
                    alive++;
                }
                else Recycle(e);
            }
            return alive;
        }

        /// <summary>A fire's steady trickle of rising embers: a Poisson count at <paramref name="perSecond"/> over the
        /// <paramref name="ticks"/> ticks from <paramref name="tick"/>, each born at its own moment inside them (never all on
        /// one step tick). Returns the count.</summary>
        public int Trickle(int tick, int ticks, double x, double y, double perSecond, Vec2 air)
        {
            int n = Poisson(perSecond * ticks * SecondsPerTick);
            for (int i = 0; i < n; i++) AddRise(tick + _rng.NextDouble() * ticks, x, y, air);
            return n;
        }

        /// <summary>Log pops: a Poisson count of pops at <paramref name="perSecond"/> over the ticks; each pop throws 4 to 8
        /// rising embers within 0.06 s. Returns the embers thrown.</summary>
        public int Pops(int tick, int ticks, double x, double y, double perSecond, Vec2 air)
        {
            int pops = Poisson(perSecond * ticks * SecondsPerTick), n = 0;
            for (int p = 0; p < pops; p++)
            {
                double at = tick + _rng.NextDouble() * ticks;
                int k = 4 + (int)Math.Floor(_rng.NextDouble() * 5.0);
                for (int i = 0; i < k; i++) AddRise(at + _rng.NextDouble() * 0.06 * IgnitionMath.TicksPerSecond, x, y, air);
                n += k;
            }
            return n;
        }

        /// <summary>A kernel flight, first seen (after the Step that decided its kind): a Lands flight draws as an arc with two
        /// or three duds toward cells at risk near its end; any other as a rising ember born within the step after its
        /// launch. When <paramref name="maxBirthTick"/> is finite (on paused load), births stay at or before it.</summary>
        public void SeeFlight(EmberFlight f, Vec2 air, RM_EmberKernel kernel, Func<Cell2, bool> atRisk,
            double maxBirthTick = double.PositiveInfinity)
        {
            double sx = f.Source.X + 0.5, sy = f.Source.Y + 0.5;
            if (f.Kind != EmberFlightKind.Lands || kernel == null)
            {
                double span = double.IsPositiveInfinity(maxBirthTick)
                    ? IgnitionMath.StepTicks
                    : Math.Max(0.0, Math.Min(IgnitionMath.StepTicks, maxBirthTick - f.LaunchedTick));
                AddRise(f.LaunchedTick + _rng.NextDouble() * span, sx, sy, air);
                return;
            }
            double speed = Math.Sqrt(air.X * air.X + air.Y * air.Y);
            var wind = new WindSample(speed / AirCellsPerSecondPerStrength, Math.Atan2(air.Y, air.X) * 180.0 / Math.PI);
            EmberPosition end = kernel.ProjectLanding(f, f.LaunchedTick, wind);
            Ember arc = NewEmber(EmberLookKind.Arc, f.LaunchedTick, sx, sy, air);
            arc.Serial = f.Serial;
            arc.TargetX = end.X + 0.5;
            arc.TargetY = end.Y + 0.5;
            double d = Math.Sqrt(Math.Pow(arc.TargetX - sx, 2) + Math.Pow(arc.TargetY - sy, 2));
            arc.Life = Math.Max(1, f.LandsTick - f.LaunchedTick) * SecondsPerTick;
            arc.Apex = 0.55 + 0.22 * d * _rng.Uniform(0.8, 1.2);
            arc.Wander = _rng.Uniform(0.10, 0.20) + 0.025 * d;
            _embers.Add(arc);
            _arcBySerial[f.Serial] = arc;
            Arcs++;

            // the duds: toward a cell at risk near the arc's cell (its own when none other is)
            var endCell = new Cell2((int)Math.Round(end.X, MidpointRounding.ToEven), (int)Math.Round(end.Y, MidpointRounding.ToEven));
            List<Cell2> near = _nearScratch;
            near.Clear();
            for (int dx = -1; dx <= 1; dx++)
                for (int dy = -1; dy <= 1; dy++)
                {
                    var c = new Cell2(endCell.X + dx, endCell.Y + dy);
                    if (atRisk == null || atRisk(c)) near.Add(c);
                }
            if (near.Count == 0) near.Add(endCell);
            int duds = 2 + (_rng.NextDouble() < 0.5 ? 1 : 0);
            for (int i = 0; i < duds; i++)
            {
                Cell2 c = near[(int)Math.Floor(_rng.NextDouble() * near.Count) % near.Count];
                double dudSpan = double.IsPositiveInfinity(maxBirthTick)
                    ? 30.0
                    : Math.Max(0.0, Math.Min(30.0, maxBirthTick - f.LaunchedTick));
                Ember dud = NewEmber(EmberLookKind.Dud, f.LaunchedTick + _rng.NextDouble() * dudSpan, sx, sy, air);
                dud.TargetX = c.X + 0.5 + _rng.Uniform(-0.3, 0.3);
                dud.TargetY = c.Y + 0.5 + _rng.Uniform(-0.3, 0.3);
                double dd = Math.Sqrt(Math.Pow(dud.TargetX - sx, 2) + Math.Pow(dud.TargetY - sy, 2));
                double v = Math.Max(1.2, 0.85 * speed);
                dud.Life = IgnitionMath.Clamp(dd / v, 0.45, 1.8) * _rng.Uniform(0.9, 1.15);
                dud.Apex = 0.55 + 0.22 * dd * _rng.Uniform(0.8, 1.2);
                dud.Wander = _rng.Uniform(0.10, 0.20) + 0.025 * dd;
                dud.DudAt = _rng.Uniform(0.2, 0.9);
                _embers.Add(dud);
                Duds++;
            }
        }

        /// <summary>The Id of the drawn arc of a landing flight (the Id its pieces carry), false when the flight draws no arc
        /// (a rising flight, or an arc already ended).</summary>
        public bool TryArcId(long serial, out long id)
        {
            if (_arcBySerial.TryGetValue(serial, out Ember arc)) { id = arc.Id; return true; }
            id = 0;
            return false;
        }

        /// <summary>A kernel flight ended at <paramref name="tick"/>. A touchdown glows on the ground where the kernel rolled
        /// (0.35 to 0.75 s); a touchdown that lit the cell flares. An ember that winked out leaves nothing.</summary>
        public void Landed(EmberLanding landing, int tick)
        {
            if (_arcBySerial.TryGetValue(landing.Flight.Serial, out Ember arc))
            {
                _arcBySerial.Remove(landing.Flight.Serial);
                arc.Life = 0.0;   // ended: pruned at the next frame
            }
            if (!landing.TouchedDown) return;
            Touchdowns++;
            _glows.Add(new Glow { X = landing.X + 0.5, Y = landing.Y + 0.5, Birth = tick, Life = _rng.Uniform(0.35, 0.75), Id = _nextId++ });
            if (landing.Lit) _flares.Add(new Glow { X = landing.X + 0.5, Y = landing.Y + 0.5, Birth = tick, Life = 0.6, Id = _nextId++ });
        }

        // ------------------------------------------------------------ motion
        /// <summary>An ember's ground point (x, y) and height h at <paramref name="age"/> seconds; false when it cannot be
        /// placed (an arc whose kernel flight is gone).</summary>
        private bool Pos(Ember e, RM_EmberKernel kernel, double age, out double x, out double y, out double h)
        {
            double t = Math.Max(0.0, age);
            if (e.Kind == EmberLookKind.Rise)
            {
                double drift = t - Tau * (1.0 - Math.Exp(-t / Tau));
                double kick = (1.0 - Math.Exp(-t / 0.15)) * 0.25;
                double env = t / (t + 0.25);
                x = e.SrcX + e.OffX + e.AirX * drift + e.KickX * kick + e.Wander * env * e.Nx.At(t);
                y = e.SrcY + e.OffY + e.AirY * drift + e.KickY * kick + e.Wander * env * e.Ny.At(t);
                h = FlameTop + e.Lift * (1.0 - Math.Exp(-t / e.LiftT)) + 0.12 * env * e.Nh.At(t);
                return true;
            }
            double u = e.Life > 0 ? IgnitionMath.Clamp(t / e.Life, 0.0, 1.0) : 1.0;
            double bx, by, lx, ly;
            if (e.Kind == EmberLookKind.Arc)
            {
                if (kernel == null || !kernel.Flights.TryGetValue(e.Serial, out EmberFlight f)) { x = y = h = 0; return false; }
                double tick = e.Birth + t * IgnitionMath.TicksPerSecond;
                EmberPosition p = kernel.DrawPositionOf(f, tick);
                bx = p.X + 0.5 + e.OffX * (1.0 - u);
                by = p.Y + 0.5 + e.OffY * (1.0 - u);
                lx = e.TargetX - e.SrcX; ly = e.TargetY - e.SrcY;
            }
            else
            {
                double ease = Math.Pow(u, 1.15);     // the wind speeds it up a little after the lift-off
                lx = e.TargetX - e.SrcX - e.OffX; ly = e.TargetY - e.SrcY - e.OffY;
                bx = e.SrcX + e.OffX + lx * ease;
                by = e.SrcY + e.OffY + ly * ease;
            }
            double len = Math.Max(1e-6, Math.Sqrt(lx * lx + ly * ly));
            double px = -ly / len, py = lx / len, dx = lx / len, dy = ly / len;
            double envA = Math.Sin(Math.PI * u);
            double a = e.Wander * envA * e.Nx.At(t), b = 0.4 * e.Wander * envA * e.Ny.At(t);
            x = bx + px * a + dx * b;
            y = by + py * a + dy * b;
            h = Math.Max(0.0, FlameTop * (1.0 - u) + 4.0 * e.Apex * u * (1.0 - u) + 0.10 * envA * e.Nh.At(t));
            return true;
        }

        /// <summary>0..1 in flight: hot at launch, cooling, flickering on smooth noise; an ember that does not touch down
        /// flicks brighter and is gone in its last 0.1 s.</summary>
        private static double GlowOf(Ember e, double age)
        {
            double end = e.End;
            if (age < 0.0 || age > end || end <= 0.0) return 0.0;
            double fadeIn = Math.Min(1.0, age / 0.05);
            double cool = 1.0 - 0.30 * (age / end);
            double flick = 1.0 + 0.16 * e.Fl1.At(age) + 0.08 * e.Fl2.At(age);
            double wink = 1.0;
            if (e.Kind != EmberLookKind.Arc)
            {
                double left = end - age;
                if (left < 0.10) wink = left < 0.07 ? 1.15 * Math.Pow(left / 0.10, 0.7) : 1.15;
            }
            return IgnitionMath.Clamp(e.Base * fadeIn * cool * flick * wink, 0.0, 1.0);
        }

        // ------------------------------------------------------------ the frame
        /// <summary>The pieces of every ember, ground glow and flare at the fractional <paramref name="tick"/>, appended to
        /// <paramref name="into"/>; embers past their end are dropped. <paramref name="kernel"/> places the arcs (null: no arcs
        /// drawn).</summary>
        public void Frame(RM_EmberKernel kernel, double tick, List<EmberPiece> into)
        {
            Frame(kernel, tick, into, double.NegativeInfinity, double.NegativeInfinity, double.PositiveInfinity, double.PositiveInfinity);
        }

        /// <summary>The same frame for a view: an ember, glow or flare whose place lies outside the given bounds (the
        /// caller's view plus a margin wider than a trail) adds no pieces. Its life is kept as in the whole frame.</summary>
        public void Frame(RM_EmberKernel kernel, double tick, List<EmberPiece> into, double minX, double minZ, double maxX, double maxZ)
        {
            _minX = minX; _minZ = minZ; _maxX = maxX; _maxZ = maxZ;
            _inView = 0;
            int keep = 0;
            for (int i = 0; i < _embers.Count; i++)
            {
                Ember e = _embers[i];
                double age = (tick - e.Birth) * SecondsPerTick;
                bool gone = age > e.End + 0.05 || (e.Kind == EmberLookKind.Arc && (e.Life <= 0.0 || (kernel != null && !kernel.Flights.ContainsKey(e.Serial))));
                if (gone)
                {
                    if (e.Kind == EmberLookKind.Arc) _arcBySerial.Remove(e.Serial);
                    // nothing refers to it now (out of _embers below, and out of _arcBySerial)
                    Recycle(e);
                    continue;
                }
                _embers[keep++] = e;
                if (age >= 0.0) Draw(e, kernel, age, into);
            }
            _embers.RemoveRange(keep, _embers.Count - keep);
            InViewLast = _inView;

            keep = 0;
            for (int i = 0; i < _glows.Count; i++)
            {
                Glow gl = _glows[i];
                double ga = (tick - gl.Birth) * SecondsPerTick;
                if (ga > gl.Life) continue;
                _glows[keep++] = gl;
                if (ga < 0.0 || gl.X < minX || gl.X > maxX || gl.Y < minZ || gl.Y > maxZ) continue;
                double q = ga / gl.Life;
                double g = Math.Pow(1.0 - q, 1.5) * (1.0 + 0.6 * Math.Exp(-ga / 0.05));
                into.Add(Round(EmberPieceKind.GroundHalo, gl.Id, gl.X, gl.Y, 3.2 * CellsPerPixel, 0.10 * g, HaloR, HaloG, HaloB));
                double r = (255.0 * (1 - q) + 240.0 * q) / 255.0, gg = (150.0 * (1 - q) + 105.0 * q) / 255.0, b = (30.0 * (1 - q) + 18.0 * q) / 255.0;
                into.Add(Round(EmberPieceKind.GroundBody, gl.Id, gl.X, gl.Y, 1.7 * CellsPerPixel, Math.Min(1.0, 0.95 * g), r, gg, b));
                into.Add(Round(EmberPieceKind.GroundCore, gl.Id, gl.X, gl.Y, 0.9 * CellsPerPixel, Math.Min(1.0, 0.8 * g * (1 - q)), CoreR, CoreG, CoreB));
            }
            _glows.RemoveRange(keep, _glows.Count - keep);

            keep = 0;
            for (int i = 0; i < _flares.Count; i++)
            {
                Glow fl = _flares[i];
                double dt = (tick - fl.Birth) * SecondsPerTick;
                if (dt > fl.Life) continue;
                _flares[keep++] = fl;
                if (dt < 0.0 || fl.X < minX || fl.X > maxX || fl.Y < minZ || fl.Y > maxZ) continue;
                into.Add(Round(EmberPieceKind.Flare, fl.Id, fl.X, fl.Y, 5.0 * CellsPerPixel * 1.6, 0.35 * Math.Exp(-dt / 0.12), HaloR, HaloG, HaloB));
            }
            _flares.RemoveRange(keep, _flares.Count - keep);
        }

        /// <summary>Draw-side thinning for a view crowded with embers (the caller sets these from InViewLast; the
        /// defaults draw everything): of 1,024 embers in view KeepOf1024 make pieces (chosen by id, so an ember is
        /// drawn for its whole flight or not at all), and SkipSmoke leaves out the pale trails.</summary>
        public int KeepOf1024 = 1024;
        public bool SkipSmoke;
        /// <summary>Flying embers inside the bounds of the last Frame, before any thinning.</summary>
        public int InViewLast { get; private set; }
        private int _inView;

        private double _minX = double.NegativeInfinity, _minZ = double.NegativeInfinity, _maxX = double.PositiveInfinity, _maxZ = double.PositiveInfinity;

        private static EmberPiece Round(EmberPieceKind kind, long id, double x, double z, double sigma, double alpha, double r, double g, double b)
        {
            return new EmberPiece { Kind = kind, Id = id, X = x, Z = z, X2 = x, Z2 = z, Width = sigma * SigmaToWidth, Alpha = alpha, R = r, G = g, B = b };
        }

        private void Draw(Ember e, RM_EmberKernel kernel, double age, List<EmberPiece> into)
        {
            double g = GlowOf(e, age);
            if (g <= 0.0) return;
            if (!Pos(e, kernel, age, out double x, out double y, out double h)) return;
            double hx = x, hz = y + h * HeightToScreen;
            if (hx < _minX || hx > _maxX || hz < _minZ || hz > _maxZ) return;
            _inView++;
            if (KeepOf1024 < 1024 && (((e.Id * 0x9E3779B1L) >> 9) & 1023) >= KeepOf1024) return;

            // the pale smoke trail: the path of the last SmokeSeconds, widening and fading behind (four segments)
            if (e.Smoky && !SkipSmoke)
            {
                double prevX = hx, prevZ = hz;
                for (int k = 1; k <= 4; k++)
                {
                    double back = age - SmokeSeconds * k / 4.0;
                    if (back < 0.0) break;
                    if (!Pos(e, kernel, back, out double sx, out double sy, out double sh)) break;
                    double sz = sy + sh * HeightToScreen;
                    double q = (k - 0.5) / 4.0;
                    into.Add(new EmberPiece
                    {
                        Kind = EmberPieceKind.Smoke, Id = e.Id, X = prevX, Z = prevZ, X2 = sx, Z2 = sz,
                        Width = (0.9 + 2.6 * q) * CellsPerPixel * SigmaToWidth * 0.5, Alpha = 0.30 * (1.0 - q) * Math.Min(1.0, g * 1.3),
                        R = SmokeR, G = SmokeG, B = SmokeB,
                    });
                    prevX = sx; prevZ = sz;
                }
            }
            BodyColour(g, out double br, out double bg, out double bb);
            // the streak: the path over the last tenth of a second, bright at the head
            double tb = Math.Max(0.0, age - StreakSeconds);
            if (Pos(e, kernel, tb, out double tx, out double ty, out double th))
                into.Add(new EmberPiece
                {
                    Kind = EmberPieceKind.Streak, Id = e.Id, X = hx, Z = hz, X2 = tx, Z2 = ty + th * HeightToScreen,
                    Width = StreakSigma * SigmaToWidth * e.Size, Alpha = Math.Min(1.0, 0.55 * g), R = br, G = bg, B = bb,
                });
            into.Add(Round(EmberPieceKind.Halo, e.Id, hx, hz, HaloSigma * e.Size, 0.15 * g, HaloR, HaloG, HaloB));
            into.Add(Round(EmberPieceKind.Body, e.Id, hx, hz, BodySigma * e.Size, Math.Min(1.0, 1.05 * g), br, bg, bb));
            into.Add(Round(EmberPieceKind.Core, e.Id, hx, hz, CoreSigma * e.Size, Math.Min(1.0, 1.1 * g * g), CoreR, CoreG, CoreB));
        }
    }
}
