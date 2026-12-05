// Pure C# outdoor plume puff advection, spatial indexing, door withdrawal, and bounded mass-conserving merge kernel.
// Exact port of design/specs/2026-12-01-ignition-engine-proof/sim/plumes.py.
// Zero Verse/UnityEngine dependencies.
using System;
using System.Collections.Generic;

namespace RimMandrake.Ignition
{
    public sealed class SmokePuff
    {
        public double X;
        public double Y;
        public double Mass;
        public double Variance;
        public double Age;
        public SmokeMaterialKind Material;
        /// <summary>The share of the puff's mass that was born in flame (SmokeEmission.Rise), 0..1.</summary>
        public double Rise;

        public SmokePuff(double x, double y, double mass, double variance, double age = 0.0, SmokeMaterialKind material = SmokeMaterialKind.OrdinaryFire, double rise = 0.0)
        {
            X = x;
            Y = y;
            Mass = mass;
            Variance = variance;
            Age = age;
            Material = material;
            Rise = rise;
        }

        public double Spread => Variance + RM_PlumeKernel.SpreadGrowth(Age);

        public SmokePuff Clone() => new SmokePuff(X, Y, Mass, Variance, Age, Material, Rise);
    }

    public struct PlumeSnapshot
    {
        public List<SmokePuff> Puffs;
    }

    public sealed class RM_PlumeKernel
    {
        public const int ClusterSize = 6;
        public const int BinSize = 8;
        /// <summary>A backstop on a puff's age (bounds the puff count); a puff ends by thinning (DiluteFloor) well before.</summary>
        public const double LifetimeSteps = 120.0;
        /// <summary>The spread (cells squared) a puff gains with age: a diffusive part and a turbulent part that grows with
        /// age, so an aging cloud widens as it thins (his early look, 2026-12-04: it should "diffuse out and sparsify"
        /// rather than "shrink into a circle").</summary>
        public const double DiffusiveGrowth = 0.20;
        public const double TurbulentGrowth = 0.02;
        /// <summary>A puff whose peak head density falls below this ends: it is too thin to add a visible share even where
        /// many puffs overlap (a cloud ends by thinning away, not by its puffs reaching an age at once).</summary>
        public const double DiluteFloor = 0.0005;

        public static double SpreadGrowth(double age) => DiffusiveGrowth * age + TurbulentGrowth * age * age;

        /// <summary>The density at a puff's centre.</summary>
        public static double PeakDensity(SmokePuff p) => p.Mass / (2.0 * Math.PI * p.Spread);
        public const int PuffBudget = 4096;

        public List<SmokePuff> Puffs { get; private set; } = new List<SmokePuff>();

        private struct PuffView
        {
            public SmokePuff Puff;
            public double Factor;
            public double Inverse;
            public double Limit;
        }

        private readonly Dictionary<Cell2, List<PuffView>> _bins = new Dictionary<Cell2, List<PuffView>>();

        /// <summary>Exact port of sim/gas.py::sources: a burning wall emits equally into passable 4-neighbors.</summary>
        public static List<SmokeEmission> ExpandWallEmissions(IIgnitionMap map, IEnumerable<SmokeEmission> rawEmitters)
        {
            var result = new List<SmokeEmission>();
            foreach (SmokeEmission em in rawEmitters)
            {
                if (map.BlocksAir(em.Cell))
                {
                    Cell2[] candidates =
                    {
                        new Cell2(em.Cell.X - 1, em.Cell.Y),
                        new Cell2(em.Cell.X + 1, em.Cell.Y),
                        new Cell2(em.Cell.X, em.Cell.Y - 1),
                        new Cell2(em.Cell.X, em.Cell.Y + 1),
                    };
                    var open = new List<Cell2>(4);
                    for (int i = 0; i < candidates.Length; i++)
                    {
                        if (map.InBounds(candidates[i]) && !map.BlocksAir(candidates[i]))
                            open.Add(candidates[i]);
                    }
                    if (open.Count > 0)
                    {
                        double share = em.Amount / open.Count;
                        for (int i = 0; i < open.Count; i++)
                            result.Add(new SmokeEmission(open[i], share, em.Material, em.Rise));
                    }
                }
                else
                {
                    result.Add(em);
                }
            }
            return result;
        }

        /// <summary>Whether the line from (x, y) to the target crosses a blocking cell other than its endpoints.
        /// A line that only touches a cell's corner does not enter the cell.</summary>
        public static bool WallBetween(double x, double y, Cell2 to, Func<Cell2, bool> blocksAir)
        {
            var cell = new Cell2((int)Math.Round(x, MidpointRounding.ToEven), (int)Math.Round(y, MidpointRounding.ToEven));
            double dx = to.X - x, dy = to.Y - y;
            int stepX = Math.Sign(dx), stepY = Math.Sign(dy);
            while (cell != to)
            {
                double nextX = cell.X == to.X ? double.PositiveInfinity : (cell.X + stepX * 0.5 - x) / dx;
                double nextY = cell.Y == to.Y ? double.PositiveInfinity : (cell.Y + stepY * 0.5 - y) / dy;
                if (nextX <= nextY) cell.X += stepX;
                if (nextY <= nextX) cell.Y += stepY;
                if (cell != to && blocksAir(cell)) return true;
            }
            return false;
        }

        public double OutdoorDensity(Cell2 cell)
        {
            var binKey = new Cell2(IgnitionMath.FloorDiv(cell.X, BinSize), IgnitionMath.FloorDiv(cell.Y, BinSize));
            if (!_bins.TryGetValue(binKey, out List<PuffView> views))
                return 0.0;

            double result = 0.0;
            for (int i = 0; i < views.Count; i++)
            {
                PuffView v = views[i];
                double dx = cell.X - v.Puff.X;
                double dy = cell.Y - v.Puff.Y;
                double distSq = dx * dx + dy * dy;
                if (distSq <= v.Limit)
                    result += v.Puff.Mass * v.Factor * Math.Exp(-distSq * v.Inverse);
            }
            return result;
        }

        /// <summary>OutdoorDensity, and the material of the puff that contributes most at the cell (any: a puff reaches).
        /// blocksAir (optional): a cell that air cannot cross at pawn height; a puff whose centre lies behind such a cell
        /// (on the straight line to this cell) adds nothing here. Without it, the plain port.</summary>
        public double OutdoorDensityAndMaterial(Cell2 cell, out SmokeMaterialKind material, out bool any,
            Func<Cell2, bool> blocksAir = null)
        {
            material = SmokeMaterialKind.OrdinaryFire;
            any = false;
            var binKey = new Cell2(IgnitionMath.FloorDiv(cell.X, BinSize), IgnitionMath.FloorDiv(cell.Y, BinSize));
            if (!_bins.TryGetValue(binKey, out List<PuffView> views))
                return 0.0;
            double result = 0.0, best = 0.0;
            for (int i = 0; i < views.Count; i++)
            {
                PuffView v = views[i];
                double dx = cell.X - v.Puff.X;
                double dy = cell.Y - v.Puff.Y;
                double distSq = dx * dx + dy * dy;
                if (distSq > v.Limit) continue;
                if (blocksAir != null && WallBetween(v.Puff.X, v.Puff.Y, cell, blocksAir)) continue;
                double c = v.Puff.Mass * v.Factor * Math.Exp(-distSq * v.Inverse);
                result += c;
                if (!any || c > best)
                {
                    best = c;
                    material = v.Puff.Material;
                    any = true;
                }
            }
            return result;
        }

        public void RebuildIndex()
        {
            _bins.Clear();
            for (int i = 0; i < Puffs.Count; i++)
            {
                SmokePuff puff = Puffs[i];
                double variance = puff.Spread;
                double limit = 9.0 * variance;
                double radius = Math.Sqrt(limit);
                var view = new PuffView
                {
                    Puff = puff,
                    Factor = 1.0 / (2.0 * Math.PI * variance),
                    Inverse = 0.5 / variance,
                    Limit = limit,
                };
                int minY = (int)Math.Floor((puff.Y - radius) / BinSize);
                int maxY = (int)Math.Floor((puff.Y + radius) / BinSize);
                int minX = (int)Math.Floor((puff.X - radius) / BinSize);
                int maxX = (int)Math.Floor((puff.X + radius) / BinSize);
                for (int by = minY; by <= maxY; by++)
                {
                    for (int bx = minX; bx <= maxX; bx++)
                    {
                        var key = new Cell2(bx, by);
                        if (!_bins.TryGetValue(key, out List<PuffView> list))
                        {
                            list = new List<PuffView>();
                            _bins[key] = list;
                        }
                        list.Add(view);
                    }
                }
            }
        }

        /// <summary>Exact port of sim/plumes.py::PlumeSmoke.withdraw. Immediately updates puff mass visible through index.</summary>
        public double Withdraw(Cell2 cell, double requested, Func<Cell2, bool> blocksAir = null)
        {
            if (requested <= 0.0) return 0.0;
            var binKey = new Cell2(IgnitionMath.FloorDiv(cell.X, BinSize), IgnitionMath.FloorDiv(cell.Y, BinSize));
            if (!_bins.TryGetValue(binKey, out List<PuffView> views))
                return 0.0;

            var weighted = new List<KeyValuePair<SmokePuff, double>>();
            double total = 0.0;
            for (int i = 0; i < views.Count; i++)
            {
                PuffView v = views[i];
                double dx = cell.X - v.Puff.X;
                double dy = cell.Y - v.Puff.Y;
                double distSq = dx * dx + dy * dy;
                if (distSq <= v.Limit && v.Puff.Mass > 0.0)
                {
                    if (blocksAir != null && WallBetween(v.Puff.X, v.Puff.Y, cell, blocksAir)) continue;
                    double w = v.Puff.Mass * v.Factor * Math.Exp(-distSq * v.Inverse);
                    weighted.Add(new KeyValuePair<SmokePuff, double>(v.Puff, w));
                    total += w;
                }
            }

            if (total <= 0.0) return 0.0;
            double removed = 0.0;
            for (int i = 0; i < weighted.Count; i++)
            {
                SmokePuff puff = weighted[i].Key;
                double weight = weighted[i].Value;
                double amount = Math.Min(puff.Mass, requested * weight / total);
                puff.Mass -= amount;
                removed += amount;
            }
            return removed;
        }

        private struct MergeKey : IEquatable<MergeKey>
        {
            public int X;
            public int Y;
            public int AgeBucket;

            public bool Equals(MergeKey other) => X == other.X && Y == other.Y && AgeBucket == other.AgeBucket;
            public override bool Equals(object obj) => obj is MergeKey k && Equals(k);
            public override int GetHashCode() => unchecked(((X * 397) ^ Y) * 397 ^ AgeBucket);
        }

        private sealed class MergeAcc
        {
            public double Mass;
            public double SumX;
            public double SumY;
            public double Moment;
            public double SumAge;
            public double SumRise;
            public SmokeMaterialKind DominantMaterial;
            public double DominantMass;
        }

        /// <summary>Exact port of sim/plumes.py::PlumeSmoke.merge_puffs: bounds storage while conserving mass and centroid.</summary>
        public void MergePuffs()
        {
            int stride = 4;
            while (Puffs.Count > PuffBudget)
            {
                var clusters = new Dictionary<MergeKey, MergeAcc>();
                for (int i = 0; i < Puffs.Count; i++)
                {
                    SmokePuff p = Puffs[i];
                    var key = new MergeKey
                    {
                        X = (int)Math.Floor(p.X / stride),
                        Y = (int)Math.Floor(p.Y / stride),
                        AgeBucket = (int)Math.Floor(p.Age / stride),
                    };
                    if (!clusters.TryGetValue(key, out MergeAcc acc))
                    {
                        acc = new MergeAcc();
                        clusters[key] = acc;
                    }
                    acc.Mass += p.Mass;
                    acc.SumX += p.Mass * p.X;
                    acc.SumY += p.Mass * p.Y;
                    acc.Moment += p.Mass * (p.Spread + (p.X * p.X + p.Y * p.Y) * 0.5);
                    acc.SumAge += p.Mass * p.Age;
                    acc.SumRise += p.Mass * p.Rise;
                    if (p.Mass > acc.DominantMass)
                    {
                        acc.DominantMass = p.Mass;
                        acc.DominantMaterial = p.Material;
                    }
                }

                var next = new List<SmokePuff>(clusters.Count);
                foreach (MergeAcc acc in clusters.Values)
                {
                    if (acc.Mass <= 0.0) continue;
                    double x = acc.SumX / acc.Mass;
                    double y = acc.SumY / acc.Mass;
                    double age = acc.SumAge / acc.Mass;
                    double variance = Math.Max(0.72, acc.Moment / acc.Mass - (x * x + y * y) * 0.5 - SpreadGrowth(age));
                    next.Add(new SmokePuff(x, y, acc.Mass, variance, age, acc.DominantMaterial, acc.SumRise / acc.Mass));
                }
                Puffs = next;
                stride *= 2;
            }
        }

        private sealed class EmitAcc
        {
            public double Mass;
            public double SumX;
            public double SumY;
            public double SumR;
            public double SumRise;
            public SmokeMaterialKind DominantMaterial;
            public double DominantMass;
        }

        /// <summary>
        /// Advance outdoor plumes one AIR_STEP (60 ticks).
        /// When <see cref="RM_IgnitionSettingsData.SmokeAndVentilationEnabled"/> is false, emits no new puffs
        /// and lets existing puffs disperse/clear safely.
        /// </summary>
        public void Step(
            int currentTick,
            WindSample wind,
            IReadOnlyList<SmokeEmission> outsideEmissions,
            RM_IgnitionSettingsData settings = null,
            Func<double, double, WindSample> localWind = null,
            Func<double, double, WindSample> risingWind = null)
        {
            if (currentTick % IgnitionMath.AirStepTicks != 0)
                return;

            bool smokeOn = settings == null || settings.SmokeAndVentilationEnabled;

            Vec2 wv = wind.UnitVector;
            double distance = 0.36 * wind.Strength;
            // switched off: the residual clears visibly fast (plan.md §Settings: "lets its residual effect clear")
            double keep = smokeOn ? 0.946 : 0.70;
            var remaining = new List<SmokePuff>(Puffs.Count);
            for (int i = 0; i < Puffs.Count; i++)
            {
                SmokePuff puff = Puffs[i];
                if (localWind != null)
                {
                    // the one local vector at the puff (weather plus fire inflow and fans), never a separate drift
                    WindSample lw = localWind(puff.X, puff.Y);
                    Vec2 lu = lw.UnitVector;
                    double ld = 0.36 * lw.Strength;
                    double dx = ld * lu.X, dy = ld * lu.Y;
                    if (risingWind != null && puff.Rise > 0.0)
                    {
                        // smoke born in flame rises with the air its fire draws in: that share of the puff rides the
                        // flow above every fire's ground inflow, so a broad fire's plume leaves the fire (seen live
                        // 2026-12-04: the inflow held the whole plume over a 262-cell grass fire)
                        WindSample rw = risingWind(puff.X, puff.Y);
                        Vec2 ru = rw.UnitVector;
                        double rd = 0.36 * rw.Strength;
                        double r = Math.Min(1.0, puff.Rise);
                        dx = (1.0 - r) * dx + r * rd * ru.X;
                        dy = (1.0 - r) * dy + r * rd * ru.Y;
                    }
                    puff.X += dx;
                    puff.Y += dy;
                }
                else
                {
                    puff.X += distance * wv.X;
                    puff.Y += distance * wv.Y;
                }
                puff.Mass *= keep;
                puff.Age += 1.0;
                if (puff.Age < LifetimeSteps && puff.Mass >= 0.008 && PeakDensity(puff) >= DiluteFloor)
                    remaining.Add(puff);
            }
            Puffs = remaining;

            if (smokeOn && outsideEmissions != null && outsideEmissions.Count > 0)
            {
                var clusters = new Dictionary<Cell2, EmitAcc>();
                for (int i = 0; i < outsideEmissions.Count; i++)
                {
                    SmokeEmission em = outsideEmissions[i];
                    if (em.Amount <= 0.0) continue;
                    var key = new Cell2(IgnitionMath.FloorDiv(em.Cell.X, ClusterSize), IgnitionMath.FloorDiv(em.Cell.Y, ClusterSize));
                    if (!clusters.TryGetValue(key, out EmitAcc acc))
                    {
                        acc = new EmitAcc();
                        clusters[key] = acc;
                    }
                    acc.Mass += em.Amount;
                    acc.SumX += em.Cell.X * em.Amount;
                    acc.SumY += em.Cell.Y * em.Amount;
                    acc.SumR += (em.Cell.X * em.Cell.X + em.Cell.Y * em.Cell.Y) * em.Amount;
                    acc.SumRise += Math.Max(0.0, Math.Min(1.0, em.Rise)) * em.Amount;
                    if (em.Amount > acc.DominantMass)
                    {
                        acc.DominantMass = em.Amount;
                        acc.DominantMaterial = em.Material;
                    }
                }

                int segments = Math.Max(1, (int)Math.Ceiling(distance / 2.5));
                foreach (EmitAcc acc in clusters.Values)
                {
                    if (acc.Mass <= 0.0) continue;
                    double x = acc.SumX / acc.Mass;
                    double y = acc.SumY / acc.Mass;
                    double variance = 0.72 + Math.Max(0.0, (acc.SumR / acc.Mass - x * x - y * y) * 0.5);
                    for (int s = 0; s < segments; s++)
                    {
                        double along = s * distance / segments;
                        Puffs.Add(new SmokePuff(
                            x + along * wv.X,
                            y + along * wv.Y,
                            acc.Mass / segments,
                            variance,
                            0.0,
                            acc.DominantMaterial,
                            acc.SumRise / acc.Mass));
                    }
                }
            }

            MergePuffs();
            RebuildIndex();
        }

        public PlumeSnapshot SaveState()
        {
            var copy = new List<SmokePuff>(Puffs.Count);
            for (int i = 0; i < Puffs.Count; i++)
                copy.Add(Puffs[i].Clone());
            return new PlumeSnapshot { Puffs = copy };
        }

        public void LoadState(PlumeSnapshot snap)
        {
            Puffs = new List<SmokePuff>();
            if (snap.Puffs != null)
            {
                for (int i = 0; i < snap.Puffs.Count; i++)
                    Puffs.Add(snap.Puffs[i].Clone());
            }
            RebuildIndex();
        }
    }
}
