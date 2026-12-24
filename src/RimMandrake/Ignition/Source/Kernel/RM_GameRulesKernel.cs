// Pure rules the game-side code of Ignition calls (no Verse, no Unity). Each decision the game makes lives here or in the
// other kernels, so an offline test runs the shipped decision (Source/SelfTest/GameRulesTests.cs).
using System;
using System.Collections.Generic;

namespace RimMandrake.Ignition
{
    /// <summary>Named wind strengths in the kernel's strength unit (the engine proof's scale: 6 strong, 22 very hard).</summary>
    public static class RM_WindLevels
    {
        /// <summary>Ordinary wind: a crew can hold a prepared break (engine proof: dry grass runs from about 4).</summary>
        public const double Ordinary = 3.0;
        /// <summary>A strong wind: from here dry grass runs before it (engine proof, about 4). The wind row says "strong" from here.</summary>
        public const double Strong = 4.0;
        /// <summary>A gust: about twice ordinary.</summary>
        public const double Gust = 7.0;
        /// <summary>A hard dry gale: past the fightable window of the engine proof.</summary>
        public const double Gale = 18.0;
        /// <summary>Vanilla WindManager reads 0.04..2 before weather; Ignition's unit reaches much harder wind.</summary>
        public const double VanillaFactor = 4.0;

        public static double FromVanillaWindSpeed(double vanilla) => Math.Max(0.0, vanilla) * VanillaFactor;
    }

    /// <summary>One piece of a registered weather forcing, in ticks after the forcing began. To -1: open-ended.</summary>
    public struct WindForcingSegment
    {
        public int From;
        public int To;
        public double StrengthFrom;
        public double StrengthTo;
        public double Bearing;

        public WindForcingSegment(int from, int to, double strengthFrom, double strengthTo, double bearing)
        {
            From = from;
            To = to;
            StrengthFrom = strengthFrom;
            StrengthTo = strengthTo;
            Bearing = bearing;
        }
    }

    public static class RM_WindForcing
    {
        /// <summary>The forced weather at relTick: the last segment that covers it (a linear ramp inside it).</summary>
        public static bool Evaluate(IReadOnlyList<WindForcingSegment> segments, int relTick, out double strength, out double bearing)
        {
            strength = 0.0;
            bearing = 0.0;
            bool found = false;
            if (segments == null) return false;
            for (int i = 0; i < segments.Count; i++)
            {
                WindForcingSegment s = segments[i];
                if (relTick < s.From || (s.To >= 0 && relTick >= s.To)) continue;
                double f = s.To > s.From ? (double)(relTick - s.From) / (s.To - s.From) : 0.0;
                strength = Math.Max(0.0, s.StrengthFrom + (s.StrengthTo - s.StrengthFrom) * f);
                bearing = WindSample.WrapDegrees(s.Bearing);
                found = true;
            }
            return found;
        }
    }

    /// <summary>Wandering weather bearing: a slow random walk that a registered prevailing bearing biases.</summary>
    public static class RM_WeatherWander
    {
        public const double StepSigmaPer60 = 3.0;   // degrees of random walk per 60 ticks
        public const double PullPer60 = 0.004;      // share of the gap to the prevailing bearing closed per 60 ticks, per unit bias

        public static double Step(double bearing, PrevailingWindSpec prevailing, ref ulong rng, int deltaTicks)
        {
            if (deltaTicks <= 0) return WindSample.WrapDegrees(bearing);
            double k = deltaTicks / 60.0;
            double u1 = Math.Max(1e-12, DeterministicRng.RawToUnit(DeterministicRng.NextRaw(ref rng)));
            double u2 = DeterministicRng.RawToUnit(DeterministicRng.NextRaw(ref rng));
            double gauss = Math.Sqrt(-2.0 * Math.Log(u1)) * Math.Cos(2.0 * Math.PI * u2);
            gauss = IgnitionMath.Clamp(gauss, -3.0, 3.0);
            double b = bearing + gauss * StepSigmaPer60 * Math.Sqrt(k);
            if (prevailing.Enabled && prevailing.Bias > 0.0)
            {
                double gap = RM_WindKernel.AngularDiffDegrees(b, prevailing.BearingDegrees);
                b += gap * Math.Min(1.0, PullPer60 * prevailing.Bias / 0.35 * k);
            }
            return WindSample.WrapDegrees(b);
        }
    }

    /// <summary>What a wind reader (sock, vane, turbine, plume, spray) shows for the local wind vector.</summary>
    public static class RM_WindReaderRule
    {
        /// <summary>The strength at which a reader shows half lean.</summary>
        public const double HalfLeanStrength = RM_WindLevels.Ordinary;

        public static double Lean(double strength) => strength <= 0.0 ? 0.0 : strength / (strength + HalfLeanStrength);

        /// <summary>A reader faces the way the air moves; in true calm it keeps where it last pointed.</summary>
        public static double Facing(double previousFacing, WindSample local)
        {
            if (local.IsCalm || local.Strength <= 0.0) return previousFacing;
            return WindSample.WrapDegrees(Math.Atan2(local.Vy, local.Vx) * (180.0 / Math.PI));
        }

        /// <summary>The lean below which a reader hangs still.</summary>
        public const double StillLean = 0.001;

        /// <summary>The pane's three states for a lean: Calm, Light, or Hard from the strength at which a fire runs.</summary>
        public static string PaneState(double lean)
        {
            if (lean <= StillLean) return "Calm";
            return lean < Lean(RM_WindLevels.Strong) ? "Light" : "Hard";
        }

        private static readonly string[] PointNames =
            { "East", "Northeast", "North", "Northwest", "West", "Southwest", "South", "Southeast" };

        /// <summary>Which of the eight compass points a bearing (degrees anticlockwise from east) lies nearest; 0 is east.</summary>
        public static int PointIndex(double bearing) => (int)Math.Floor((WindSample.WrapDegrees(bearing) + 22.5) / 45.0) % 8;

        /// <summary>The end of the word key for the point a bearing blows toward.</summary>
        public static string PointName(double bearing) => PointNames[PointIndex(bearing)];
    }

    /// <summary>The runtime surface's SmokeMaterialKind ordinals (runtime_surface.md: Grass 0, Tar 1, OrdinaryFire 2,
    /// Blast 3, Weather 4), which differ from the kernel enum's order.</summary>
    public static class RM_SmokeMaterialSurface
    {
        public static int Ordinal(SmokeMaterialKind kind)
        {
            switch (kind)
            {
                case SmokeMaterialKind.Grass: return 0;
                case SmokeMaterialKind.Tar: return 1;
                case SmokeMaterialKind.OrdinaryFire: return 2;
                case SmokeMaterialKind.Blast: return 3;
                case SmokeMaterialKind.Weather: return 4;
                default: return -1;
            }
        }
    }
    /// <summary>Where a pawn stands to light a target: the neighbour sides in order of safety, the most upwind first
    /// (smallest dot product of the offset with the wind's unit vector); in calm every side is equal (cardinals first).</summary>
    public static class RM_FireOrderRule
    {
        private static readonly Cell2[] Sides =
        {
            new Cell2(-1, 0), new Cell2(1, 0), new Cell2(0, -1), new Cell2(0, 1),
            new Cell2(-1, -1), new Cell2(1, -1), new Cell2(-1, 1), new Cell2(1, 1),
        };

        public static List<Cell2> SafeSides(WindSample wind)
        {
            var list = new List<Cell2>(Sides);
            if (wind.Strength <= 0.0) return list;
            Vec2 u = wind.UnitVector;
            double Score(Cell2 c) => (c.X * u.X + c.Y * u.Y) / Math.Sqrt(c.X * c.X + c.Y * c.Y);
            var idx = new Dictionary<Cell2, int>();
            for (int k = 0; k < Sides.Length; k++) idx[Sides[k]] = k;
            list.Sort((a, b) =>
            {
                int c = Score(a).CompareTo(Score(b));
                return c != 0 ? c : idx[a].CompareTo(idx[b]);
            });
            return list;
        }
    }
    /// <summary>Whether a cell's fuel is spent: the front burned it and no new fuel came after. A plant that sprouted after
    /// the burn, or an edifice built after it (a wooden wall raised on the scar), is new fuel.</summary>
    public static class RM_SpentFuelRule
    {
        /// <param name="burnedTick">the tick the front spent the cell; -1 never</param>
        /// <param name="plantRegrown">a plant that sprouted after the burn stands in the cell</param>
        /// <param name="edificeSpawnedTick">the spawn tick of the cell's edifice; -1 no edifice</param>
        public static bool Spent(int burnedTick, bool plantRegrown, int edificeSpawnedTick)
            => burnedTick >= 0 && !plantRegrown && edificeSpawnedTick <= burnedTick;
    }
    /// <summary>Where a pawn throws a burning rag from: within Reach of the aim. A pawn out of reach walks first, to the
    /// in-reach stand cell nearest itself (never a throw across the map).</summary>
    public static class RM_RagThrowRule
    {
        /// <summary>The rag's throwing range in cells.</summary>
        public const double Range = 7.9;

        /// <summary>The farthest a thrower stands from the aim: 0.95 of the range, so the throw is never at its limit.</summary>
        public const double Reach = Range * 0.95;

        public static bool InReach(Cell2 from, Cell2 aim)
        {
            double dx = from.X - aim.X, dz = from.Y - aim.Y;
            return dx * dx + dz * dz <= Reach * Reach;
        }

        /// <summary>The indices of the candidates in reach of the aim, nearest the thrower first (ties keep list order).</summary>
        public static List<int> StandOrder(IList<Cell2> candidates, Cell2 thrower, Cell2 aim)
        {
            var order = new List<int>();
            for (int k = 0; k < candidates.Count; k++) if (InReach(candidates[k], aim)) order.Add(k);
            long D(int k)
            {
                long dx = candidates[k].X - thrower.X, dz = candidates[k].Y - thrower.Y;
                return dx * dx + dz * dz;
            }
            order.Sort((a, b) => { int c = D(a).CompareTo(D(b)); return c != 0 ? c : a.CompareTo(b); });
            return order;
        }
    }
    /// <summary>One burning cell's input to local fire weather: its heat now and whether a roof covers it.</summary>
    public struct FireWeatherCell
    {
        public Cell2 Cell;
        public double Heat;
        public bool Roofed;
        public FireWeatherCell(Cell2 cell, double heat, bool roofed) { Cell = cell; Heat = heat; Roofed = roofed; }
    }

    /// <summary>One fire's local column: heat-weighted centre, strength, the extent of the burning area and the inflow
    /// speed it draws at its edge.</summary>
    public struct FireWeatherColumn
    {
        public double CentreX;
        public double CentreY;
        public double ExposedHeat;
        public double Strength;
        public double Coherence;
        public double Extent;
        public double Inflow;
        public List<Cell2> Cells;
    }

    /// <summary>Local fire weather (plan.md §Local fire weather): burning cells within two cells of each other are one
    /// fire. Its exposed heat (a roofed cell keeps RoofKeeps of its heat) drives everything continuously: the coherence
    /// n/(n+HalfCoherence) grows with the burning area, the column strength is exposed heat times coherence, and the inflow
    /// speed saturates toward MaxInflow. No threshold: a cooling front weakens smoothly, no heat makes no column.</summary>
    public static class RM_FireWeatherRule
    {
        public const double RoofKeeps = 0.2;
        public const double HalfCoherence = 24.0;
        public const double MaxInflow = 4.0;
        public const double HalfInflowStrength = 12.0;
        public const double ReachBeyondEdge = 10.0;

        public static double Exposed(double heat, bool roofed) => Math.Max(0.0, heat) * (roofed ? RoofKeeps : 1.0);

        /// <summary>Reusable buffers for Columns (an allocation clean-up for the per-step caller). The columns it returns,
        /// and each column's Cells, belong to the scratch and are overwritten by its next use.</summary>
        public sealed class ColumnsScratch
        {
            internal readonly List<FireWeatherColumn> Result = new List<FireWeatherColumn>();
            internal readonly Dictionary<Cell2, int> ByCell = new Dictionary<Cell2, int>();
            internal readonly HashSet<Cell2> Seen = new HashSet<Cell2>();
            internal readonly List<Cell2> Keys = new List<Cell2>();
            internal readonly Queue<Cell2> Queue = new Queue<Cell2>();
            internal readonly List<List<Cell2>> Groups = new List<List<Cell2>>();
        }

        public static List<FireWeatherColumn> Columns(IList<FireWeatherCell> cells) => Columns(cells, null);

        /// <summary>Columns with reused buffers (null: fresh ones, the plain Columns). Same columns, same order.</summary>
        public static List<FireWeatherColumn> Columns(IList<FireWeatherCell> cells, ColumnsScratch scratch)
        {
            List<FireWeatherColumn> result;
            Dictionary<Cell2, int> byCell;
            HashSet<Cell2> seen;
            List<Cell2> keys;
            Queue<Cell2> queue;
            int groupsUsed = 0;
            if (scratch != null)
            {
                result = scratch.Result; result.Clear();
                byCell = scratch.ByCell; byCell.Clear();
                seen = scratch.Seen; seen.Clear();
                keys = scratch.Keys; keys.Clear();
                queue = scratch.Queue; queue.Clear();
            }
            else
            {
                result = new List<FireWeatherColumn>();
                byCell = new Dictionary<Cell2, int>();
                seen = new HashSet<Cell2>();
                keys = new List<Cell2>();
                queue = null;
            }
            for (int k = 0; k < cells.Count; k++) if (cells[k].Heat > 0.0) byCell[cells[k].Cell] = k;
            keys.AddRange(byCell.Keys);
            keys.Sort();
            for (int ki = 0; ki < keys.Count; ki++)
            {
                Cell2 start = keys[ki];
                if (!seen.Add(start)) continue;
                List<Cell2> group;
                if (scratch != null)
                {
                    if (groupsUsed == scratch.Groups.Count) scratch.Groups.Add(new List<Cell2>());
                    group = scratch.Groups[groupsUsed++];
                    group.Clear();
                }
                else
                {
                    group = new List<Cell2>();
                    queue = new Queue<Cell2>();
                }
                queue.Enqueue(start);
                while (queue.Count > 0)
                {
                    Cell2 c = queue.Dequeue();
                    group.Add(c);
                    for (int dz = -2; dz <= 2; dz++)
                        for (int dx = -2; dx <= 2; dx++)
                        {
                            var n = new Cell2(c.X + dx, c.Y + dz);
                            if (byCell.ContainsKey(n) && seen.Add(n)) queue.Enqueue(n);
                        }
                }
                double e = 0, sx = 0, sy = 0;
                for (int gi = 0; gi < group.Count; gi++)
                {
                    Cell2 c = group[gi];
                    FireWeatherCell fc = cells[byCell[c]];
                    double w = Exposed(fc.Heat, fc.Roofed);
                    e += w; sx += w * c.X; sy += w * c.Y;
                }
                if (e <= 0.0) continue;
                double cx = sx / e, cy = sy / e, ext = 0;
                for (int gi = 0; gi < group.Count; gi++)
                {
                    Cell2 c = group[gi];
                    ext = Math.Max(ext, Math.Sqrt((c.X - cx) * (c.X - cx) + (c.Y - cy) * (c.Y - cy)));
                }
                double coh = group.Count / (group.Count + HalfCoherence);
                double strength = e * coh;
                result.Add(new FireWeatherColumn
                {
                    CentreX = cx, CentreY = cy, ExposedHeat = e, Strength = strength, Coherence = coh, Extent = ext,
                    Inflow = MaxInflow * strength / (strength + HalfInflowStrength), Cells = group,
                });
            }
            return result;
        }

        /// <summary>Column strength at which the burning area's sound is half crackle, half roar: about a broad grass
        /// patch of twenty-odd burning cells at full heat (the fire_weather_columns case's broad patch reads about 45).</summary>
        public const double HalfRoarStrength = 30.0;
        /// <summary>How much a hard wind fans the roar: a gale adds this share of the remaining headroom.</summary>
        public const double WindFansRoar = 0.35;

        /// <summary>The roar share (0..1) of one burning area's sound (plan.md: "Mix a nearby crackle up to a sustained
        /// roar with the same heat and wind"). Zero with no column; rises continuously with the column's strength; the wind
        /// fans it toward 1 but never makes a roar without a fire.</summary>
        public static double RoarOf(double columnStrength, double windStrength)
        {
            if (!(columnStrength > 0.0)) return 0.0;
            double heat = columnStrength / (columnStrength + HalfRoarStrength);
            double fan = WindFansRoar * Math.Min(1.0, Math.Max(0.0, windStrength) / RM_WindLevels.Gale);
            return Math.Min(1.0, heat + (1.0 - heat) * heat * fan);
        }

        /// <summary>The crackle share: the rest of the same mix.</summary>
        public static double CrackleOf(double columnStrength, double windStrength) => 1.0 - RoarOf(columnStrength, windStrength);

        /// <summary>The upward loft over one burning cell of a column.</summary>
        public static double LoftOf(double heat, bool roofed, FireWeatherColumn col) => Exposed(heat, roofed) * col.Coherence;

        /// <summary>The column's inflow as a local wind source: toward the centre, reaching ReachBeyondEdge past the fire's
        /// extent, falling off linearly (RM_WindKernel's FireInflow kind; the wind switch and the fire weather switch apply).</summary>
        public static LocalWindSource InflowSource(string id, FireWeatherColumn col)
        {
            double radius = col.Extent + ReachBeyondEdge;
            // the kernel's linear falloff is 1 - d/R; scale so that the edge of the fire draws at the full inflow speed
            double atEdge = Math.Max(0.05, 1.0 - col.Extent / radius);
            return new LocalWindSource(id, LocalWindSourceKind.FireInflow,
                new Cell2((int)Math.Round(col.CentreX), (int)Math.Round(col.CentreY)), radius, col.Inflow / atEdge, 0.0, col.Inflow > 0.0);
        }
    }
    /// <summary>Hot walls (plan.md §Hot walls): a stone or metal wall cell holds one heat state 0..100 (its far-face heat).
    /// It moves toward the heat of the fire touching its near face (100 at a fully grown open fire, FullHeat) at the
    /// material's conduction rate and sheds heat at its cooling rate once the fire weakens, so heat crosses over time, stays
    /// bounded and recedes. The far face radiates to the next cells (falling with the square of the distance, nothing past
    /// RadiantReach) and lights fuel touching it after IgniteHoldSeconds at or above IgniteHeat. The wall stays sealed: air
    /// never reads this state.</summary>
    public static class RM_HotWallRule
    {
        public const double FullHeat = 1.5;
        public const double StoneConduction = 0.03;   // per second, toward the near-face target
        public const double MetalConduction = 0.06;
        public const double StoneCooling = 0.02;      // per second, toward the (lower) target
        public const double MetalCooling = 0.03;
        public const double IgniteHeat = 55.0;
        public const double IgniteHoldSeconds = 8.0;
        public const double RadiantReach = 2.0;

        public const double StressGain = 0.08;   // per second at full radiant heat
        public const double StressShed = 0.85;   // kept per second, always: stress settles where gain and shed meet
        public const double StressFloor = 0.01;  // below it a pawn carries no stress

        /// <summary>A pawn's heat stress after `seconds` under radiant wall heat: it sheds every second and builds with the
        /// heat, so it settles where the two meet and a cooled wall's trace leaves none.</summary>
        public static double StressStep(double stress, double radiant, double seconds)
        {
            double s = stress * Math.Pow(StressShed, seconds) + Math.Max(0.0, radiant) * StressGain * seconds;
            s = Math.Min(1.0, s);
            return s < StressFloor ? 0.0 : s;
        }

        public static double Target(double nearHeat) => 100.0 * Math.Min(1.0, Math.Max(0.0, nearHeat) / FullHeat);

        public static double Step(double farHeat, double nearHeat, bool metal, double seconds)
        {
            double target = Target(nearHeat);
            double rate = target > farHeat ? (metal ? MetalConduction : StoneConduction) : (metal ? MetalCooling : StoneCooling);
            double next = target + (farHeat - target) * Math.Exp(-rate * seconds);
            if (next < 0.05) next = 0.0;
            return Math.Max(0.0, Math.Min(100.0, next));
        }

        /// <summary>The radiant heat a cell receives from a far face at a distance (cells), 0..1.</summary>
        public static double Radiant(double farHeat, double distance)
        {
            if (farHeat <= 0.0 || distance > RadiantReach) return 0.0;
            double d = Math.Max(1.0, distance);
            return farHeat / 100.0 / (d * d);
        }

        public static bool Ignites(double farHeat, double heldSeconds) => farHeat >= IgniteHeat && heldSeconds >= IgniteHoldSeconds;
    }

    /// <summary>One pawn's breathing state between samples (saved by RM_CompBreathingWatch).</summary>
    public struct BreathingState
    {
        public double Dose;
        public double GasDose;
        public double Eye;
        public bool EpisodeOpen;
        public bool Warned;
        public int Stage;
    }

    /// <summary>What one breathing sample decided (a pawn's one exposure decision per sample).</summary>
    public struct BreathingEvents
    {
        public bool Warn;
        public bool Collapsed;
        public bool Died;
        public bool DiedOfGas;
        public bool Recovered;
    }

    /// <summary>Breathing and eyes (plan.md §Plumes, rooms, cover and health): the lung dose rises with the harmful air at
    /// head height (Ignition smoke and harmful native gas; BlindSmoke adds none) less what worn gear stops, and clears in
    /// clean air; the eyes read the current irritant and ease at once in clean air. Stages escalate cough, eye sting,
    /// choking, collapse; a warning goes out once per episode at WarnDose, early enough to retreat before collapse; the
    /// episode latches until true recovery; a lethal dose kills, recorded by its larger cause. A lungless pawn takes no dose.</summary>
    public static class RM_BreathingRule
    {
        public const double InhaleRate = 0.010;     // dose per second per unit of harmful air
        public const double ClearRate = 0.012;      // dose cleared per second in clean air
        public const double CleanAir = 0.005;
        public const double EyeRate = 0.35;         // per second toward the current irritant
        public const double CoughDose = 0.05;
        public const double WarnDose = 0.20;
        public const double ChokeDose = 0.28;
        public const double CollapseDose = 0.85;
        public const double LethalDose = 1.0;
        public const double StingEye = 0.2;
        public const double RecoveredBelow = 0.02;
        public const double SightLossAtFullSting = 0.5;

        public static int StageOf(double dose, double eye)
        {
            if (dose >= CollapseDose) return 4;
            if (dose >= ChokeDose) return 3;
            if (dose >= CoughDose && eye >= StingEye) return 2;
            if (dose >= CoughDose || eye >= CoughDose) return 1;
            return 0;
        }

        public const double AvoidHarm = 0.05;

        /// <summary>Whether an uncommanded pawn's own AI leaves the harmful air it stands in now. Never over a player's
        /// order, running or queued; never a second move while one is under way; humanlike, able, undrafted pawns only.</summary>
        public static bool ShouldAvoid(double harm, int stage, bool drafted, bool downed, bool humanlike,
            bool runningPlayerOrder, bool queuedPlayerOrder, bool alreadyLeaving)
        {
            if (harm < AvoidHarm || stage < 1 || drafted || downed || !humanlike) return false;
            return !runningPlayerOrder && !queuedPlayerOrder && !alreadyLeaving;
        }

        /// <summary>Whether an idle wander refuses a cell of harmful air (harm at or over AvoidHarm), as vanilla's wander
        /// refuses RotStink in its early tries: humanlike, undrafted pawns only.</summary>
        public static bool WanderRefuses(double harm, bool drafted, bool humanlike, int tryIndex) =>
            harm >= AvoidHarm && !drafted && humanlike && tryIndex < 20;

        /// <summary>Shut eyelids keep most irritant off the eye (a sleeping or unconscious pawn).</summary>
        public const double ClosedEyeProtection = 0.8;

        /// <summary>A worn piece that covers the eyes but declares no protection shades them (goggles, a visor).</summary>
        public const double CoveredEyeProtection = 0.5;
        /// <summary>A native seal (immuneToToxGasExposure) keeps irritant out of the eyes as it keeps it out of the mouth.</summary>
        public const double SealedEyeProtection = 0.95;

        /// <summary>Whether a native body part group holds the eyes: Eyes, or FullHead (the whole head, eyes included).</summary>
        public static bool GroupHoldsEyes(string groupDefName) => groupDefName == "Eyes" || groupDefName == "FullHead";

        /// <summary>The eye protection of one worn piece that declares none, read from the native def apart from its lung
        /// read (contracts.md BreathingHarm: "Independently read eye coverage for eye effects").</summary>
        public static double NativeGearEyeProtection(bool coversEyes, bool sealedAgainstGas) =>
            sealedAgainstGas ? SealedEyeProtection : coversEyes ? CoveredEyeProtection : 0.0;

        /// <summary>The eye protection of one sample: the worn gear's, or the shut eyelids' when the eyes are closed.</summary>
        public static double EyeProtection(double gear, bool eyesOpen) =>
            eyesOpen ? Math.Max(0.0, gear) : Math.Max(Math.Max(0.0, gear), ClosedEyeProtection);

        /// <summary>The dose Ignition's own lung hediff carries: the smoke share only. Native harmful gas keeps its vanilla
        /// harm (ToxGasExposure); Ignition counts it for the episode, the warning, the stage and the route, never twice.</summary>
        public static double HarmDose(BreathingState s) => Math.Max(0.0, s.Dose - s.GasDose);

        public static double SightFactor(double eye) => 1.0 - SightLossAtFullSting * Math.Max(0.0, Math.Min(1.0, eye));

        public static BreathingEvents Step(ref BreathingState s, double lungSmoke, double lungGas, double eyeIrritant,
            double breathProtection, double eyeProtection, bool lungless, double seconds)
        {
            var ev = new BreathingEvents();
            double bp = Math.Max(0.0, Math.Min(1.0, breathProtection)), ep = Math.Max(0.0, Math.Min(1.0, eyeProtection));
            double smoke = Math.Max(0.0, lungSmoke) * (1.0 - bp), gas = Math.Max(0.0, lungGas) * (1.0 - bp);
            if (lungless) { smoke = 0.0; gas = 0.0; s.Dose = 0.0; s.GasDose = 0.0; }
            double harmBefore = HarmDose(s);
            double inhaled = (smoke + gas) * InhaleRate * seconds;
            // breathable air (under AvoidHarm, the level a pawn's own AI does not leave) lets the lungs clear faster than a
            // thin haze adds; harmful air only adds (live pass 1: a refuge at 0.032 kept the dose rising)
            if (smoke + gas < AvoidHarm) s.Dose = Math.Max(0.0, s.Dose + inhaled - ClearRate * seconds);
            else s.Dose += inhaled;
            s.GasDose = s.Dose <= 0.0 ? 0.0 : Math.Min(s.Dose, s.GasDose + gas * InhaleRate * seconds);
            double eyeTarget = Math.Max(0.0, eyeIrritant) * (1.0 - ep);
            s.Eye = eyeTarget + (s.Eye - eyeTarget) * Math.Exp(-EyeRate * seconds);
            if (s.Eye < 1e-4) s.Eye = 0.0;
            int before = s.Stage;
            s.Stage = StageOf(s.Dose, s.Eye);
            if (s.Stage >= 1) s.EpisodeOpen = true;
            if (s.EpisodeOpen && !s.Warned && s.Dose >= WarnDose) { s.Warned = true; ev.Warn = true; }
            // the harm Ignition itself does reads the smoke share only (HarmDose): a native gas keeps its own vanilla harm
            double harm = HarmDose(s);
            if (harm >= CollapseDose && harmBefore < CollapseDose) ev.Collapsed = true;
            if (harm >= LethalDose)
            {
                ev.Died = true;
                ev.DiedOfGas = false;
            }
            if (s.EpisodeOpen && s.Dose < RecoveredBelow && s.Eye < RecoveredBelow)
            {
                s.EpisodeOpen = false;
                s.Warned = false;
                ev.Recovered = true;
            }
            return ev;
        }
    }


    /// <summary>Native gas drift (plan.md: vanilla gas moves with local wind, conservative and direction-sensitive). Gas moves
    /// at the one air speed that carries Ignition's own smoke puffs (RM_PlumeKernel: 0.36 cells per air step per unit of
    /// local strength), so a fan or the weather carries native gas and Ignition smoke alike. A sample is split into
    /// sub-steps; in each, a share (at most MaxShare) of each kind in a cell moves one cell along each signed axis of the
    /// local vector, split by that axis's share of the flow, only into a cell gas can enter; what cannot move stays (a
    /// sealed outlet never makes mass vanish).
    /// Kinds move separately (identity kept).</summary>
    public static class RM_GasDriftRule
    {
        /// <summary>Cells per second per unit of local strength: RM_PlumeKernel's puff speed (0.36 cells per 60-tick air
        /// step), so native gas and Ignition smoke never part under one wind.</summary>
        public const double CellsPerSecondPerStrength = 0.36;
        /// <summary>The largest share of a cell's gas one sub-step moves (keeps the upwind step stable).</summary>
        public const double MaxShare = 0.4;

        /// <summary>Cells the gas travels in `seconds` at local strength `strength`.</summary>
        public static double Travel(double strength, double seconds) => Math.Max(0.0, strength) * CellsPerSecondPerStrength * Math.Max(0.0, seconds);

        /// <summary>One drift sample over one kind's densities (0..255). cells: the cells holding this kind. wind(i) gives the
        /// local vector; canEnter(i) whether gas can move into the cell; width, height: the grid. Returns the new density of
        /// every touched cell (index -> density, zeros included), conserving the total (a full cell keeps the overflow).</summary>
        public static Dictionary<int, int> Step(IReadOnlyList<int> cells, Func<int, int> density, Func<int, Vec2> wind,
            Func<int, bool> canEnter, int width, int height, double seconds)
        {
            var cur = new Dictionary<int, int>();
            double most = 0.0;
            foreach (int i in cells)
            {
                int d = density(i);
                if (d <= 0 || cur.ContainsKey(i)) continue;
                cur[i] = d;
                Vec2 w = wind(i);
                most = Math.Max(most, Travel(Math.Sqrt(w.X * w.X + w.Y * w.Y), seconds));
            }
            if (most <= 0.0 || cur.Count == 0) return new Dictionary<int, int>();
            int sub = Math.Max(1, (int)Math.Ceiling(most / MaxShare));
            double dt = seconds / sub;
            var moves = new List<(int From, int To, int Amount)>();
            var keys = new List<int>();
            var capacity = new Dictionary<int, int>();
            for (int k = 0; k < sub; k++)
            {
                moves.Clear();
                keys.Clear();
                keys.AddRange(cur.Keys);
                keys.Sort();
                foreach (int i in keys)
                {
                    int d = cur[i];
                    if (d <= 0) continue;
                    Vec2 w = wind(i);
                    double s = Math.Sqrt(w.X * w.X + w.Y * w.Y);
                    double share = Math.Min(MaxShare, Travel(s, dt));
                    int move = (int)Math.Round(d * share);
                    if (move <= 0) continue;
                    int x = i % width, z = i / width;
                    double ax = Math.Abs(w.X), az = Math.Abs(w.Y);
                    // the move splits over both signed axes by their share of the flow; a blocked share stays at its source
                    int moveX = (int)Math.Round(move * ax / (ax + az)), moveZ = move - moveX;
                    int tx = x + Math.Sign(w.X), tz = z + Math.Sign(w.Y);
                    if (moveX > 0 && tx >= 0 && tx < width)
                    {
                        int ti = z * width + tx;
                        if (canEnter(ti)) moves.Add((i, ti, moveX));
                    }
                    if (moveZ > 0 && tz >= 0 && tz < height)
                    {
                        int ti = tz * width + x;
                        if (canEnter(ti)) moves.Add((i, ti, moveZ));
                    }
                }
                // Allocate each target's starting free capacity in cell order. Overflow stays at its source.
                capacity.Clear();
                foreach (var move in moves)
                {
                    if (capacity.ContainsKey(move.To)) continue;
                    int have = cur.TryGetValue(move.To, out int v) ? v : density(move.To);
                    capacity.Add(move.To, Math.Max(0, 255 - have));
                }
                foreach ((int from, int to, int amount) in moves)
                {
                    int take = Math.Min(amount, capacity[to]);
                    if (take <= 0) continue;
                    int have = cur.TryGetValue(to, out int v) ? v : density(to);
                    capacity[to] -= take;
                    cur[from] -= take;
                    cur[to] = have + take;
                }
            }
            return cur;
        }
    }
}
