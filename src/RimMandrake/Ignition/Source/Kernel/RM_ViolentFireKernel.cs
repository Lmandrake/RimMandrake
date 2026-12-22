using System;
using System.Collections.Generic;

namespace RimMandrake.Ignition
{
    /// <summary>One flame tongue of a violent fire's look: where it starts inside its cell, which way it leaps (0 is up the
    /// screen, 90 east), how fast and how big; Glow = a pulse of heat glow with it, Roil = a puff of dark rolling smoke.</summary>
    public struct FlameTongue
    {
        public double OffsetX, OffsetZ, AngleDeg, Speed, Scale, RotationRateDeg;
        public bool Glow, Roil;
    }

    /// <summary>A violent fuel fire (0.1.5; contract: a flame ThingDef that carries RM_IgnitionViolentFlame, declared by the
    /// mod that burns the fuel, e.g. FlowWorks's burning chemfuel). The owner at the Explosive Knockback 0.4.4 walk
    /// (2026-12-21): "It feels like it should be a VIOLENT fire, twisting and roiling and massively heating the area
    /// around", not "the same fire behavior as a pile of wood burning". Three things, all built on what Ignition already
    /// does for any fire: (1) its cell is a source in Ignition's heat field at twice a full wood fire's heat (hot walls,
    /// shimmer and the black-ground safety read it as they read any fire); (2) it radiates heat on people round it, the
    /// hot-wall radiant read (RM_CompHeatExposure: heatstroke above HeatstrokeRadiant); (3) it is drawn as leaping, twisting
    /// tongues of flame with pulses of glow and dark rolling smoke over its own flame.</summary>
    public static class RM_ViolentFireKernel
    {
        /// <summary>The heat Ignition reads for a vanilla fire is its fireSize; a full wood fire is 1.75.</summary>
        public const double WoodFireHeat = 1.75;
        /// <summary>A violent fuel cell's heat at scale 1: twice a full wood fire.</summary>
        public const double ViolentHeat = 3.5;
        /// <summary>How far the radiant heat of a violent fire reaches at scale 1 (cells past a burning cell).</summary>
        public const double ReachCells = 6.0;
        /// <summary>One burning cell's radiant heat at its own edge; it falls with the square of (1 - distance / reach).</summary>
        public const double RadiantPerCell = 0.25;
        /// <summary>RM_CompHeatExposure builds heatstroke above this radiant read (the hot-wall rule's own threshold).</summary>
        public const double HeatstrokeRadiant = 0.3;
        /// <summary>The look is drawn once per this many ticks, on at most MaxCellsPerStep cells in view.</summary>
        public const int TongueStepTicks = 12;   // 8 piled additive glow into a white blob (seen live 2026-12-21)
        public const int MaxCellsPerStep = 70;

        /// <summary>Ground a violent flame burned on (and the ring round it) stays fuel-soaked this long: a vanilla fire on it
        /// in that time burns as the violent fire (the fire the fuel lit is what keeps burning after a chemfuel channel's own
        /// flame has burned down, often in under a second). One in-game hour.</summary>
        public const int SoakTicks = 2500;

        public static bool Soaked(int notedTick, int now) => notedTick >= 0 && now >= notedTick && now - notedTick <= SoakTicks;

        public static double CellHeat(double heatScale) => heatScale <= 0 ? 0 : ViolentHeat * heatScale;

        public static double Reach(double heatScale) => heatScale <= 0 ? 0 : ReachCells * Math.Sqrt(heatScale);

        /// <summary>The radiant heat at (px, pz) from burning cells, 0..1.</summary>
        public static double RadiantAt(IReadOnlyList<(int x, int z)> burning, int px, int pz, double heatScale)
        {
            double reach = Reach(heatScale);
            if (reach <= 0 || burning == null) return 0;
            double r = 0;
            for (int i = 0; i < burning.Count; i++)
            {
                double dx = burning[i].x - px, dz = burning[i].z - pz;
                if (Math.Abs(dx) >= reach || Math.Abs(dz) >= reach) continue;
                double d = Math.Sqrt(dx * dx + dz * dz);
                if (d >= reach) continue;
                double f = 1 - d / reach;
                r += RadiantPerCell * heatScale * f * f;
                if (r >= 1) return 1;
            }
            return r;
        }

        /// <summary>Every how many burning cells one is drawn this step, so a huge blaze stays a bounded cost.</summary>
        public static int Stride(int cells) => Math.Max(1, (cells + MaxCellsPerStep - 1) / MaxCellsPerStep);

        /// <summary>The look of one burning cell for one step: one or two tongues leaping up, each leaning its own way (the
        /// fire twists), sometimes with a glow pulse or a puff of dark smoke rolling off it.</summary>
        public static List<FlameTongue> Tongues(double violence, Random rng)
        {
            var list = new List<FlameTongue>(2);
            if (violence <= 0) return list;
            int n = rng.NextDouble() < 0.35 * Math.Min(1.0, violence) ? 2 : 1;
            for (int i = 0; i < n; i++)
            {
                double lean = (rng.NextDouble() * 2 - 1) * 45.0;   // the flames twist: each leaps its own way
                list.Add(new FlameTongue
                {
                    OffsetX = rng.NextDouble() - 0.5,
                    OffsetZ = rng.NextDouble() - 0.5,
                    AngleDeg = lean,
                    Speed = (0.8 + 1.4 * rng.NextDouble()) * Math.Min(1.5, violence),
                    Scale = 0.9 + 0.8 * rng.NextDouble(),
                    RotationRateDeg = (rng.NextDouble() < 0.5 ? -1 : 1) * (60 + 120 * rng.NextDouble()),
                    Glow = rng.NextDouble() < 0.12,
                    Roil = rng.NextDouble() < 0.4,
                });
            }
            return list;
        }
    }
}
