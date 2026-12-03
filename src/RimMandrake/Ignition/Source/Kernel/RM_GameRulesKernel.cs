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

        public static List<FireWeatherColumn> Columns(IList<FireWeatherCell> cells)
        {
            var result = new List<FireWeatherColumn>();
            var byCell = new Dictionary<Cell2, int>();
            for (int k = 0; k < cells.Count; k++) if (cells[k].Heat > 0.0) byCell[cells[k].Cell] = k;
            var seen = new HashSet<Cell2>();
            var keys = new List<Cell2>(byCell.Keys);
            keys.Sort();
            foreach (Cell2 start in keys)
            {
                if (!seen.Add(start)) continue;
                var group = new List<Cell2>();
                var queue = new Queue<Cell2>();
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
                foreach (Cell2 c in group)
                {
                    FireWeatherCell fc = cells[byCell[c]];
                    double w = Exposed(fc.Heat, fc.Roofed);
                    e += w; sx += w * c.X; sy += w * c.Y;
                }
                if (e <= 0.0) continue;
                double cx = sx / e, cy = sy / e, ext = 0;
                foreach (Cell2 c in group) ext = Math.Max(ext, Math.Sqrt((c.X - cx) * (c.X - cx) + (c.Y - cy) * (c.Y - cy)));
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
}
