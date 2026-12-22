// Pure C# shared types, deterministic RNG, and binary min-heap for RimMandrake.Ignition kernels.
// Zero Verse, RimWorld, or UnityEngine dependencies; compiles identically on net472 and net8.0.
using System;
using System.Collections.Generic;

namespace RimMandrake.Ignition
{
    public struct Cell2 : IEquatable<Cell2>, IComparable<Cell2>
    {
        public int X;
        public int Y;

        public Cell2(int x, int y)
        {
            X = x;
            Y = y;
        }

        public bool Equals(Cell2 other) => X == other.X && Y == other.Y;
        public override bool Equals(object obj) => obj is Cell2 c && Equals(c);
        public override int GetHashCode() => unchecked((X * 397) ^ Y);
        public int CompareTo(Cell2 other)
        {
            int cx = X.CompareTo(other.X);
            return cx != 0 ? cx : Y.CompareTo(other.Y);
        }

        public static bool operator ==(Cell2 a, Cell2 b) => a.X == b.X && a.Y == b.Y;
        public static bool operator !=(Cell2 a, Cell2 b) => !a.Equals(b);
        public override string ToString() => "(" + X + "," + Y + ")";
    }

    public struct Vec2 : IEquatable<Vec2>
    {
        public double X;
        public double Y;

        public Vec2(double x, double y)
        {
            X = x;
            Y = y;
        }

        public double Length => Math.Sqrt(X * X + Y * Y);
        public bool Equals(Vec2 other) => X.Equals(other.X) && Y.Equals(other.Y);
        public override bool Equals(object obj) => obj is Vec2 v && Equals(v);
        public override int GetHashCode() => unchecked((X.GetHashCode() * 397) ^ Y.GetHashCode());
        public static bool operator ==(Vec2 a, Vec2 b) => a.Equals(b);
        public static bool operator !=(Vec2 a, Vec2 b) => !a.Equals(b);
    }

    public struct WindSample : IEquatable<WindSample>
    {
        public double Strength;
        public double BearingDegrees;
        public double Vx;
        public double Vy;
        public bool IsCalm;

        public WindSample(double strength, double bearingDegrees)
        {
            Strength = strength < 0.0 ? 0.0 : strength;
            BearingDegrees = WrapDegrees(bearingDegrees);
            if (Strength <= 0.0)
            {
                Vx = 0.0;
                Vy = 0.0;
                IsCalm = true;
            }
            else
            {
                double rad = BearingDegrees * (Math.PI / 180.0);
                Vx = Strength * Math.Cos(rad);
                Vy = Strength * Math.Sin(rad);
                IsCalm = false;
            }
        }

        public WindSample(double strength, double bearingDegrees, double vx, double vy, bool isCalm)
        {
            Strength = strength;
            BearingDegrees = WrapDegrees(bearingDegrees);
            Vx = vx;
            Vy = vy;
            IsCalm = isCalm;
        }

        public Vec2 UnitVector
        {
            get
            {
                double rad = BearingDegrees * (Math.PI / 180.0);
                return new Vec2(Math.Cos(rad), Math.Sin(rad));
            }
        }

        public static double WrapDegrees(double deg)
        {
            double r = deg % 360.0;
            return r < 0.0 ? r + 360.0 : r;
        }

        public bool Equals(WindSample other)
        {
            return Strength.Equals(other.Strength)
                && BearingDegrees.Equals(other.BearingDegrees)
                && IsCalm == other.IsCalm;
        }

        public override bool Equals(object obj) => obj is WindSample w && Equals(w);
        public override int GetHashCode() => unchecked(((Strength.GetHashCode() * 397) ^ BearingDegrees.GetHashCode()) * 397 ^ (IsCalm ? 1 : 0));
        public static bool operator ==(WindSample a, WindSample b) => a.Equals(b);
        public static bool operator !=(WindSample a, WindSample b) => !a.Equals(b);
    }

    public enum FuelKind
    {
        Bare = 0,
        Dry = 1,
        Green = 2,
        Brush = 3,
        Wood = 4,
        Stone = 5,
        Water = 6,
        Wet = 7,
        Burned = 8,
        Door = 9,
    }

    public struct FuelProfile
    {
        public double Flammability;
        public int Duration;
        public double Smoke;

        public FuelProfile(double flammability, int duration, double smoke)
        {
            Flammability = flammability;
            Duration = duration;
            Smoke = smoke;
        }
    }

    public static class FuelCatalog
    {
        public static bool TryGetProfile(FuelKind kind, out FuelProfile profile)
        {
            switch (kind)
            {
                case FuelKind.Dry:
                    profile = new FuelProfile(1.00, 4800, 0.28);
                    return true;
                case FuelKind.Green:
                    profile = new FuelProfile(0.65, 3900, 0.38);
                    return true;
                case FuelKind.Brush:
                    profile = new FuelProfile(1.00, 6000, 0.52);
                    return true;
                case FuelKind.Wood:
                    profile = new FuelProfile(1.00, 7500, 0.78);
                    return true;
                case FuelKind.Door:
                    profile = new FuelProfile(1.00, 7500, 0.78);
                    return true;
                default:
                    profile = default(FuelProfile);
                    return false;
            }
        }

        public static bool IsCombustible(FuelKind kind)
        {
            return TryGetProfile(kind, out _);
        }
    }

    public struct BurnRecord
    {
        public double Born;
        public double StartsAt;
        public double Ends;
        public FuelKind Fuel;
        public string Cause;
        public string ActorId;

        public BurnRecord(double born, double startsAt, double ends, FuelKind fuel, string cause = "unknown", string actorId = "unknown")
        {
            Born = born;
            StartsAt = startsAt;
            Ends = ends;
            Fuel = fuel;
            Cause = string.IsNullOrEmpty(cause) ? "unknown" : cause;
            ActorId = string.IsNullOrEmpty(actorId) ? "unknown" : actorId;
        }
    }

    public enum SmokeMaterialKind
    {
        OrdinaryFire = 0,
        Grass = 1,
        Tar = 2,
        Blast = 3,
        Weather = 4,
    }

    public struct SmokeEmission
    {
        public Cell2 Cell;
        public double Amount;
        public SmokeMaterialKind Material;
        /// <summary>The share of this smoke that is born in flame (0..1): it rises with the air its fire draws in, so
        /// no fire's ground inflow carries it (RM_PlumeKernel.Step). 0: cold smoke, which rides the whole local flow.</summary>
        public double Rise;

        public SmokeEmission(Cell2 cell, double amount, SmokeMaterialKind material = SmokeMaterialKind.OrdinaryFire, double rise = 0.0)
        {
            Cell = cell;
            Amount = amount;
            Material = material;
            Rise = rise;
        }
    }

    /// <summary>Abstract map surface consumed by pure Ignition kernels (fake map in tests, RimWorld map adapter in game).</summary>
    public interface IIgnitionMap
    {
        int Width { get; }
        int Height { get; }
        double GlobalDryness { get; }
        bool InBounds(Cell2 cell);
        FuelKind FuelAt(Cell2 cell);
        void SetFuel(Cell2 cell, FuelKind fuel);
        double DrynessAt(Cell2 cell);
        bool BlocksAir(Cell2 cell);
        bool IsSubmerged(Cell2 cell);
        bool HasFirefoam(Cell2 cell);
        void RecordBreach(Cell2 cell);
    }

    public static class IgnitionMath
    {
        public const int StepTicks = 10;
        public const int TicksPerSecond = 60;
        public const int AirStepTicks = 60;
        public const double HarmThreshold = 0.18;
        public const double VisibleThreshold = 0.013;

        public static double Clamp(double v, double lo, double hi) => v < lo ? lo : (v > hi ? hi : v);

        public static int FloorDiv(int a, int b)
        {
            int q = a / b;
            int r = a % b;
            if (r != 0 && ((a < 0) ^ (b < 0))) q--;
            return q;
        }

        public static double FlammabilityAt(IIgnitionMap map, Cell2 cell)
        {
            if (!map.InBounds(cell) || map.IsSubmerged(cell) || map.HasFirefoam(cell))
                return 0.0;
            if (!FuelCatalog.TryGetProfile(map.FuelAt(cell), out FuelProfile profile))
                return 0.0;
            return profile.Flammability * (0.12 + 0.88 * map.DrynessAt(cell));
        }

        /// <summary>Exp(x) - 1 helper matching Python's math.expm1 for small arguments.</summary>
        public static double ExpM1(double x)
        {
            if (Math.Abs(x) < 1e-5)
                return x + 0.5 * x * x + (x * x * x) / 6.0;
            return Math.Exp(x) - 1.0;
        }
    }

    /// <summary>Deterministic saveable SplitMix64 PRNG so RNG state round-trips identically across save/load.</summary>
    public sealed class DeterministicRng
    {
        public ulong State;

        public DeterministicRng(ulong seed)
        {
            State = seed;
        }

        public static ulong NextRaw(ref ulong state)
        {
            state = unchecked(state + 0x9E3779B97F4A7C15UL);
            ulong z = state;
            z = unchecked((z ^ (z >> 30)) * 0xBF58476D1CE4E5B9UL);
            z = unchecked((z ^ (z >> 27)) * 0x94D049BB133111EBUL);
            return z ^ (z >> 31);
        }

        public static double RawToUnit(ulong raw)
        {
            return (raw >> 11) * (1.0 / (1UL << 53));
        }

        public ulong NextU64()
        {
            return NextRaw(ref State);
        }

        /// <summary>Uniform in [0, 1).</summary>
        public double NextDouble()
        {
            return RawToUnit(NextU64());
        }

        public double Uniform(double lo, double hi)
        {
            return lo + (hi - lo) * NextDouble();
        }
    }

    /// <summary>Simple binary min-heap compatible with net472 and net8.0.</summary>
    public sealed class MinHeap<T>
    {
        private readonly List<T> _items = new List<T>();
        private readonly Comparison<T> _compare;

        public MinHeap(Comparison<T> compare)
        {
            _compare = compare ?? throw new ArgumentNullException(nameof(compare));
        }

        public int Count => _items.Count;

        public T Peek() => _items[0];

        public void Push(T item)
        {
            _items.Add(item);
            SiftUp(_items.Count - 1);
        }

        public T Pop()
        {
            T top = _items[0];
            int last = _items.Count - 1;
            _items[0] = _items[last];
            _items.RemoveAt(last);
            if (_items.Count > 0) SiftDown(0);
            return top;
        }

        public void RebuildFrom(IEnumerable<T> items)
        {
            _items.Clear();
            _items.AddRange(items);
            for (int i = (_items.Count / 2) - 1; i >= 0; i--)
                SiftDown(i);
        }

        public List<T> SnapshotItems() => new List<T>(_items);

        /// <summary>Keeps only the items <paramref name="keep"/> accepts, in their present array order, then restores the
        /// heap: the same result as RebuildFrom(the kept items of SnapshotItems()) without the two copies.</summary>
        public void KeepOnly(Predicate<T> keep)
        {
            int n = 0;
            for (int i = 0; i < _items.Count; i++)
            {
                T item = _items[i];
                if (keep(item)) _items[n++] = item;
            }
            if (n < _items.Count) _items.RemoveRange(n, _items.Count - n);
            for (int i = (_items.Count / 2) - 1; i >= 0; i--)
                SiftDown(i);
        }

        public void Clear() => _items.Clear();

        private void SiftUp(int idx)
        {
            while (idx > 0)
            {
                int parent = (idx - 1) >> 1;
                if (_compare(_items[idx], _items[parent]) >= 0) break;
                T tmp = _items[idx];
                _items[idx] = _items[parent];
                _items[parent] = tmp;
                idx = parent;
            }
        }

        private void SiftDown(int idx)
        {
            int n = _items.Count;
            while (true)
            {
                int left = (idx << 1) + 1;
                int right = left + 1;
                int smallest = idx;
                if (left < n && _compare(_items[left], _items[smallest]) < 0) smallest = left;
                if (right < n && _compare(_items[right], _items[smallest]) < 0) smallest = right;
                if (smallest == idx) break;
                T tmp = _items[idx];
                _items[idx] = _items[smallest];
                _items[smallest] = tmp;
                idx = smallest;
            }
        }
    }
}
