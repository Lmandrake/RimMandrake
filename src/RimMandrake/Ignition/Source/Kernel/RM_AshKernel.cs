// Ash (contract AshAndBurn, bar ash): lofted ash rides the local wind like the smoke it leaves with, settles a share of
// itself on each cell it crosses, never on a roofed cell, and builds a sparse saved depth. The kernel reports each cell
// whose depth crosses the burial depth; the game buries that cell's loose supplies under a mound and gives them back
// when ShouldReveal holds (a sweep or the rain took the ash down). Verse-free: SelfTest/AshTests.cs compiles it.
using System;
using System.Collections.Generic;

namespace RimMandrake.Ignition
{
    public struct AshParcel
    {
        public double X;
        public double Y;
        public double Mass;

        public AshParcel(double x, double y, double mass)
        {
            X = x;
            Y = y;
            Mass = mass;
        }
    }

    public struct AshSnapshot
    {
        public List<AshParcel> Parcels;
        public double LostMass;
    }

    public sealed class RM_AshKernel
    {
        /// <summary>Cells per air step per unit of wind strength: the same drift as RM_PlumeKernel's puffs, because ash
        /// leaves a fire in its smoke and must land where that smoke is seen to go.</summary>
        public const double DriftPerStrength = 0.36;
        /// <summary>Share of a parcel's mass that settles on the cell under it each air step. At ordinary wind (about one
        /// cell a step) most ash lands within about four cells, so a path beside a fire takes it and the far map does not.</summary>
        public const double SettleShare = 0.25;
        /// <summary>A parcel lighter than this lands whole where it is: it would add nothing a player can see, and it keeps
        /// the parcel list from growing with dust.</summary>
        public const double LandWholeMass = 0.002;
        /// <summary>Ash depth (sand depth units) that covers a loose stack: Moving Dunes buries at 0.6 of sand; ash is
        /// lighter and drifts over a stack sooner, and at this depth a dropped steel stack no longer shows through.</summary>
        public const double BuryDepth = 0.35;
        /// <summary>Depth at or below which a buried stack shows again. Well below BuryDepth, so a thin new dusting over a
        /// just-recovered stack does not bury it again at once.</summary>
        public const double RevealDepth = 0.12;
        /// <summary>Depth the rain washes off an exposed cell per air step at full rain rate: a heavy rain clears burial
        /// depth in about half a game hour, a drizzle in hours.</summary>
        public const double RainClearPerStep = 0.012;

        private readonly int width;
        private readonly int height;
        private List<AshParcel> parcels = new List<AshParcel>();
        private readonly HashSet<int> cells = new HashSet<int>();

        public RM_AshKernel(int width, int height)
        {
            this.width = width;
            this.height = height;
        }

        public IReadOnlyList<AshParcel> Parcels => parcels;
        public IEnumerable<int> AshCells => cells;
        public int AshCellCount => cells.Count;
        /// <summary>Ash that fell on a roof or a wall top, or left the map (cumulative; kept for the mass balance).</summary>
        public double LostMass { get; private set; }

        public double AirborneMass
        {
            get
            {
                double s = 0;
                for (int i = 0; i < parcels.Count; i++) s += parcels[i].Mass;
                return s;
            }
        }

        public void Emit(double x, double y, double mass)
        {
            if (mass > 0 && !double.IsNaN(mass)) parcels.Add(new AshParcel(x, y, mass));
        }

        /// <summary>One air step: move each parcel with the local wind, settle its share on the exposed cell under it,
        /// merge parcels that share a cell, and wash exposed ash with the rain. Returns the cells (y * width + x) that
        /// reached BuryDepth in this step. Off: the airborne residual is dropped and nothing lands; rain still washes.</summary>
        public List<int> Step(float[] depth, Func<int, int, bool> exposed, Func<double, double, WindSample> windAt, bool enabled,
                              double rainRate)
        {
            var crossed = new List<int>();
            if (!enabled)
            {
                parcels.Clear();
            }
            else
            {
                var merged = new Dictionary<int, int>();
                var next = new List<AshParcel>(parcels.Count);
                for (int k = 0; k < parcels.Count; k++)
                {
                    AshParcel p = parcels[k];
                    WindSample w = windAt(p.X, p.Y);
                    p.X += DriftPerStrength * w.Vx;
                    p.Y += DriftPerStrength * w.Vy;
                    int x = (int)Math.Round(p.X), y = (int)Math.Round(p.Y);
                    if (x < 0 || y < 0 || x >= width || y >= height)
                    {
                        LostMass += p.Mass;
                        continue;
                    }
                    double settle = p.Mass < LandWholeMass ? p.Mass : p.Mass * SettleShare;
                    p.Mass -= settle;
                    if (exposed(x, y)) Lay(depth, y * width + x, settle, crossed);
                    else LostMass += settle;
                    if (p.Mass <= 0) continue;
                    int i = y * width + x;
                    if (merged.TryGetValue(i, out int at))
                    {
                        AshParcel q = next[at];
                        double m = q.Mass + p.Mass;
                        next[at] = new AshParcel((q.X * q.Mass + p.X * p.Mass) / m, (q.Y * q.Mass + p.Y * p.Mass) / m, m);
                    }
                    else
                    {
                        merged[i] = next.Count;
                        next.Add(p);
                    }
                }
                parcels = next;
            }
            if (rainRate > 0 && cells.Count > 0)
            {
                double wash = RainClearPerStep * Math.Min(1.0, rainRate);
                var dry = new List<int>();
                foreach (int i in cells)
                {
                    if (!exposed(i % width, i / width)) continue;
                    depth[i] = (float)Math.Max(0.0, depth[i] - wash);
                    if (depth[i] <= 0f) dry.Add(i);
                }
                foreach (int i in dry) cells.Remove(i);
            }
            return crossed;
        }

        private void Lay(float[] depth, int i, double amount, List<int> crossed)
        {
            if (amount <= 0) return;
            float before = depth[i];
            depth[i] = (float)(before + amount);
            cells.Add(i);
            if (before < BuryDepth && depth[i] >= BuryDepth) crossed.Add(i);
        }

        /// <summary>A sweep takes all the ash off a cell. Returns the depth removed (0 off the map).</summary>
        public double Sweep(float[] depth, int x, int y)
        {
            if (x < 0 || y < 0 || x >= width || y >= height) return 0;
            int i = y * width + x;
            double d = depth[i];
            depth[i] = 0f;
            cells.Remove(i);
            return d;
        }

        public static bool ShouldReveal(double depth) => depth <= RevealDepth;

        /// <summary>What ash buries: a spawned, haulable item lying in the open. Never a pawn, plant or building, a thing
        /// that vanishes when dropped, a stack a pawn has reserved (it is being carried off), or anything under a roof.</summary>
        public static bool IsBurialCandidate(bool spawned, bool isItem, bool haulable, bool destroyOnDrop, bool reserved, bool roofed)
        {
            return spawned && isItem && haulable && !destroyOnDrop && !reserved && !roofed;
        }

        public AshSnapshot SaveState() => new AshSnapshot { Parcels = new List<AshParcel>(parcels), LostMass = LostMass };

        public void LoadState(AshSnapshot snap)
        {
            parcels = snap.Parcels != null ? new List<AshParcel>(snap.Parcels) : new List<AshParcel>();
            LostMass = snap.LostMass;
        }

        /// <summary>After a load: the sparse set of ash cells from the saved depth.</summary>
        public void RebuildCells(float[] depth)
        {
            cells.Clear();
            for (int i = 0; i < depth.Length; i++) if (depth[i] > 0f) cells.Add(i);
        }
    }
}
