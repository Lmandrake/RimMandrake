// The ten kinds of fire (0.2.0, the owner 2026-12-22: "several kinds of fire in the game depending on what's burning";
// "they should all burn differently in intensity/brightness/color, duration, size, heat"). This file holds every number of
// every kind in one table, the order of fierceness, and the pure rules (drawn size, great flames of a pool, a splash of fuel
// burning off). Which thing is which kind is Game/FireKinds.cs. Zero Verse/UnityEngine dependencies.
using System;

namespace RimMandrake.Ignition
{
    /// <summary>What a fire burns. The numbers are saved: never renumber.</summary>
    public enum RM_FireKind : byte
    {
        None = 0,
        Grass = 1,
        Wood = 2,
        Flesh = 3,
        Cloth = 4,
        Chemfuel = 5,
        Oil = 6,
        Gas = 7,
        Electrical = 8,
        Strange = 9,
        Exotic = 10,
    }

    /// <summary>One kind's look and behaviour.</summary>
    public sealed class RM_FireKindProfile
    {
        public RM_FireKind Kind;
        /// <summary>The folder of its four frames, under Textures/RM_Ignition/Fire/.</summary>
        public string Look;

        // the look
        /// <summary>Drawn width in cells of the smallest flame and of a full one (fireSize 1.2 and up).</summary>
        public double SizeMin, SizeFull;
        /// <summary>Drawn height over drawn width.</summary>
        public double Aspect = 1.0;
        /// <summary>Ticks each frame of the flicker stands.</summary>
        public int FrameTicks = 15;
        /// <summary>How far the flame hops about its cell (vanilla 1).</summary>
        public double Jitter = 1.0;
        /// <summary>How far a flame's foot stands off its cell's middle line (cells, up and down): a field of flames makes no rows.</summary>
        public double Scatter = 0.12;
        /// <summary>How much the drawn size swells and sinks (0..1), and over how many ticks; uneven = by jumps, not a wave.</summary>
        public double Flare;
        public int FlareTicks = 60;
        public bool FlareUneven;
        public double LightRadius = 4.0;
        public int LightR = 184, LightG = 136, LightB = 83;
        /// <summary>The colour and the strength of the smoke puffs drawn over a small fire.</summary>
        public double PuffShade = 0.55, PuffAlpha = 0.6, PuffScale = 1.0;

        // the behaviour (each a factor on today's burning unless it says otherwise)
        public double Growth = 1.0;
        /// <summary>The largest fireSize it reaches (vanilla 1.75).</summary>
        public double MaxFireSize = 1.75;
        public double Heat = 1.0;
        /// <summary>The damage a flame does each 150 ticks: a small factor is a long burn of the thing it burns.</summary>
        public double Damage = 1.0;
        /// <summary>The smoke of one burning cell (grass 0.28), and which smoke it is.</summary>
        public double Smoke = 0.28;
        public SmokeMaterialKind SmokeMaterial = SmokeMaterialKind.OrdinaryFire;
        /// <summary>A front cell of this fuel: how readily it catches, and its duration (FuelProfile's own units).</summary>
        public double Catch = 1.0;
        public int Duration = 4800;
        /// <summary>The share of the ordinary embers it throws.</summary>
        public double Embers = 1.0;
    }

    public static class RM_FireKindKernel
    {
        public const int Count = 11;   // None and the ten

        /// <summary>The fiercest first (the owner's list of 2026-12-22): of several fuels in one cell the first here wins.</summary>
        public static readonly RM_FireKind[] Fiercest =
        {
            RM_FireKind.Chemfuel, RM_FireKind.Exotic, RM_FireKind.Strange, RM_FireKind.Gas, RM_FireKind.Oil,
            RM_FireKind.Electrical, RM_FireKind.Wood, RM_FireKind.Grass, RM_FireKind.Cloth, RM_FireKind.Flesh,
        };

        private static readonly int[] Rank = MakeRank();
        private static readonly RM_FireKindProfile[] Table = MakeTable();

        private static int[] MakeRank()
        {
            var r = new int[Count];
            r[0] = int.MaxValue;
            for (int i = 0; i < Fiercest.Length; i++) r[(int)Fiercest[i]] = i;
            return r;
        }

        private static RM_FireKindProfile[] MakeTable()
        {
            var t = new RM_FireKindProfile[Count];
            void Add(RM_FireKindProfile p) => t[(int)p.Kind] = p;

            // 1 grass and brush: low, wide, fast, brief. Pace, duration and smoke of a grass front are exactly today's
            // (GroundProfile leaves the front's own numbers alone), so the Pyrelands' front and firebreaks do not move.
            Add(new RM_FireKindProfile { Kind = RM_FireKind.Grass, Look = "Grass", Scatter = 0.75,
                SizeMin = 0.75, SizeFull = 1.55, Aspect = 0.8, FrameTicks = 12,
                LightRadius = 3.6, LightR = 190, LightG = 122, LightB = 58, PuffShade = 0.62, PuffAlpha = 0.5,
                Growth = 1.0, MaxFireSize = 1.2, Heat = 1.0, Damage = 1.2,
                Smoke = 0.28, SmokeMaterial = SmokeMaterialKind.Grass, Catch = 1.0, Duration = 4800 });
            // 2 wood: slow to catch, robust, long, hot
            Add(new RM_FireKindProfile { Kind = RM_FireKind.Wood, Look = "Wood",
                SizeMin = 1.25, SizeFull = 2.35, Aspect = 1.05, FrameTicks = 15,
                LightRadius = 5.5, LightR = 222, LightG = 146, LightB = 70, PuffShade = 0.45, PuffAlpha = 0.6, PuffScale = 1.2,
                Growth = 0.7, MaxFireSize = 1.75, Heat = 1.4, Damage = 0.6,
                Smoke = 0.78, Catch = 0.7, Duration = 10500, Embers = 1.4 });
            // 3 flesh and green plants: small, reluctant, the weakest heat, greasy smoke
            Add(new RM_FireKindProfile { Kind = RM_FireKind.Flesh, Look = "Flesh", Scatter = 0.3,
                SizeMin = 0.75, SizeFull = 1.0, Aspect = 1.1, FrameTicks = 18, Jitter = 0.6,
                LightRadius = 2.8, LightR = 176, LightG = 96, LightB = 48, PuffShade = 0.3, PuffAlpha = 0.55, PuffScale = 0.9,
                Growth = 0.5, MaxFireSize = 0.8, Heat = 0.5, Damage = 0.8,
                Smoke = 0.38, Catch = 0.6, Duration = 3600, Embers = 0.4 });
            // 4 cloth and paper: flares up bright yellow, gone quickly
            Add(new RM_FireKindProfile { Kind = RM_FireKind.Cloth, Look = "Cloth", Scatter = 0.4,
                SizeMin = 0.8, SizeFull = 1.35, Aspect = 1.2, FrameTicks = 9, Flare = 0.12, FlareTicks = 30,
                LightRadius = 4.6, LightR = 240, LightG = 206, LightB = 104, PuffShade = 0.7, PuffAlpha = 0.35, PuffScale = 0.7,
                Growth = 2.5, MaxFireSize = 1.4, Heat = 0.7, Damage = 3.0,
                Smoke = 0.18, Catch = 1.4, Duration = 2200, Embers = 0.8 });
            // 5 chemfuel: the special one. Sizes are a flame on its own; a pool's great flames are PoolSize.
            Add(new RM_FireKindProfile { Kind = RM_FireKind.Chemfuel, Look = "Chemfuel",
                SizeMin = 2.0, SizeFull = 2.55, Aspect = 1.2, FrameTicks = 8, Jitter = 2.0, Flare = 0.10, FlareTicks = 34,
                LightRadius = 9.5, LightR = 330, LightG = 190, LightB = 84, PuffShade = 0.08, PuffAlpha = 0.85, PuffScale = 2.4,
                Growth = 4.0, MaxFireSize = 1.75, Heat = 3.0, Damage = 2.0,
                Smoke = 0.95, SmokeMaterial = SmokeMaterialKind.Tar, Catch = 2.5, Duration = 3600, Embers = 1.5 });
            // 6 oil and tar: dark red, slow, the longest burn, thick black smoke
            Add(new RM_FireKindProfile { Kind = RM_FireKind.Oil, Look = "Oil",
                SizeMin = 1.1, SizeFull = 1.85, Aspect = 1.0, FrameTicks = 24, Jitter = 0.5, Flare = 0.06, FlareTicks = 120,
                LightRadius = 3.8, LightR = 210, LightG = 70, LightB = 20, PuffShade = 0.05, PuffAlpha = 0.9, PuffScale = 2.0,
                Growth = 0.5, MaxFireSize = 1.4, Heat = 1.6, Damage = 0.3,
                Smoke = 1.6, SmokeMaterial = SmokeMaterialKind.Tar, Catch = 0.5, Duration = 19000, Embers = 0.3 });
            // 7 gas: blue jet, very hot, almost no smoke
            Add(new RM_FireKindProfile { Kind = RM_FireKind.Gas, Look = "Gas",
                SizeMin = 1.05, SizeFull = 1.6, Aspect = 1.2, FrameTicks = 6, Jitter = 0.2,
                LightRadius = 5.0, LightR = 60, LightG = 130, LightB = 255, PuffAlpha = 0.0,
                Growth = 4.0, MaxFireSize = 1.6, Heat = 2.5, Damage = 1.8,
                Smoke = 0.02, Catch = 3.0, Duration = 2600, Embers = 0.0 });
            // 8 electrical: white-blue sparks, little flame, acrid smoke
            Add(new RM_FireKindProfile { Kind = RM_FireKind.Electrical, Look = "Electrical",
                SizeMin = 0.85, SizeFull = 1.3, Aspect = 1.0, FrameTicks = 5, Jitter = 1.0, Flare = 0.25, FlareTicks = 20, FlareUneven = true,
                LightRadius = 4.2, LightR = 110, LightG = 160, LightB = 255, PuffShade = 0.4, PuffAlpha = 0.6, PuffScale = 1.1,
                Growth = 0.8, MaxFireSize = 0.9, Heat = 0.6, Damage = 0.8,
                Smoke = 0.45, Catch = 0.5, Duration = 6000, Embers = 0.0 });
            // 9 strange: acid green, spits and flares unevenly
            Add(new RM_FireKindProfile { Kind = RM_FireKind.Strange, Look = "Strange",
                SizeMin = 0.9, SizeFull = 1.6, Aspect = 1.1, FrameTicks = 9, Jitter = 1.5, Flare = 0.38, FlareTicks = 26, FlareUneven = true,
                LightRadius = 5.4, LightR = 130, LightG = 255, LightB = 50, PuffShade = 0.45, PuffAlpha = 0.4,
                Growth = 1.6, MaxFireSize = 1.6, Heat = 1.9, Damage = 1.3,
                Smoke = 0.24, Catch = 1.5, Duration = 5200, Embers = 0.5 });
            // 10 exotic technology: violet-white, eerie and steady, long, hardly any smoke
            Add(new RM_FireKindProfile { Kind = RM_FireKind.Exotic, Look = "Exotic",
                SizeMin = 1.15, SizeFull = 1.75, Aspect = 1.1, FrameTicks = 40, Jitter = 0.0, Flare = 0.05, FlareTicks = 240,
                LightRadius = 6.2, LightR = 170, LightG = 80, LightB = 255, PuffAlpha = 0.0,
                Growth = 0.6, MaxFireSize = 1.5, Heat = 2.1, Damage = 0.5,
                Smoke = 0.03, Catch = 0.4, Duration = 14000, Embers = 0.0 });
            return t;
        }

        public static RM_FireKindProfile Of(RM_FireKind k) => (int)k > 0 && (int)k < Count ? Table[(int)k] : null;

        /// <summary>The fiercer of two kinds; None loses to any.</summary>
        public static RM_FireKind Fiercer(RM_FireKind a, RM_FireKind b) => RankOf(b) < RankOf(a) ? b : a;

        private static int RankOf(RM_FireKind k) => (int)k < Count ? Rank[(int)k] : int.MaxValue;

        /// <summary>A kind by its name in a def ("Chemfuel", any case); None when the name is not one.</summary>
        public static RM_FireKind Parse(string name) =>
            !string.IsNullOrEmpty(name) && Enum.TryParse(name.Trim(), true, out RM_FireKind k) && Of(k) != null ? k : RM_FireKind.None;

        // ------------------------------------------------------------ the front
        /// <summary>The numbers a front cell burns by. Grass keeps the front's own (dry grass and brush burn as they always
        /// did); every other kind has its own.</summary>
        public static FuelProfile GroundProfile(RM_FireKind kind, FuelProfile today, double durationScale = 1.0)
        {
            RM_FireKindProfile p = Of(kind);
            if (p == null || kind == RM_FireKind.Grass) return today;
            return new FuelProfile(p.Catch, Math.Max(200, (int)(p.Duration * durationScale)), p.Smoke);
        }

        // ------------------------------------------------------------ the drawn size
        /// <summary>The drawn width in cells of a fire of this size. body: the size of the creature it is on (1 for a person
        /// and for a fire on the ground); a burning creature is never drawn below SizeMin.</summary>
        public static double DrawnSize(RM_FireKindProfile p, double fireSize, double body = 1.0)
        {
            double t = Clamp01(fireSize / 1.2);
            return (p.SizeMin + (p.SizeFull - p.SizeMin) * t) * Math.Max(0.85, Math.Min(1.8, Math.Sqrt(Math.Max(0.0, body))));
        }

        /// <summary>The swell of a flame at a time: 1 +- Flare. Uneven: it jumps from height to height; else a slow wave.</summary>
        public static double FlareAt(RM_FireKindProfile p, int tick, int seed)
        {
            if (p.Flare <= 0) return 1.0;
            int period = Math.Max(2, p.FlareTicks);
            int step = FloorDiv(tick, period);
            double f = (tick - step * period) / (double)period;
            if (!p.FlareUneven) return 1.0 + p.Flare * Math.Sin(2 * Math.PI * (f + Unit(seed)));
            double a = Unit(Mix(seed, step)), b = Unit(Mix(seed, step + 1));
            f = f * f * (3 - 2 * f);
            return 1.0 + p.Flare * (2 * (a + (b - a) * f) - 1);
        }

        // ------------------------------------------------------------ a pool's great flames
        /// <summary>A pool of burning fuel is a few great flames, never a carpet of small ones: the cells of each block (3 wide, 2 deep)
        /// that burn as chemfuel are drawn as one flame. The rows of blocks are shifted against each other, so the great
        /// flames stand in no grid. Gives the block's west-south cell.</summary>
        public const int BlockWidth = 3, BlockCells = 6;

        public static void BlockOf(int x, int z, out int bx, out int bz)
        {
            int row = FloorDiv(z, 2);
            int shift = (row & 1);
            bx = FloorDiv(x + shift, BlockWidth) * BlockWidth - shift;
            bz = row * 2;
        }

        /// <summary>The drawn width of a block's great flame: 1 cell burning = a flame on its own, 6 = the greatest (about
        /// three cells). Each block has a size of its own, +-12 percent.</summary>
        public static double PoolSize(RM_FireKindProfile p, double meanFireSize, int cells, int seed)
        {
            double alone = DrawnSize(p, meanFireSize);
            double grown = alone * (1.0 + 0.045 * Math.Max(0, Math.Min(5, cells - 1)));
            return cells <= 1 ? grown : grown * (0.9 + 0.2 * Unit(seed));
        }

        // ------------------------------------------------------------ a splash of fuel on a creature
        /// <summary>A soaked creature burns its fuel off in this many ticks (a full soak), and dries in DryTicks unlit.</summary>
        public const int SplashBurnTicks = 900, SplashDryTicks = 5000;

        /// <summary>What is left of a soak (0..1) after some ticks.</summary>
        public static double SplashAfter(double soak, int ticks, bool burning, double durationScale = 1.0)
        {
            double full = (burning ? SplashBurnTicks : SplashDryTicks) * Math.Max(0.1, durationScale);
            return Math.Max(0.0, soak - ticks / full);
        }

        // ------------------------------------------------------------ helpers
        public static double Clamp01(double v) => v < 0 ? 0 : v > 1 ? 1 : v;
        public static int FloorDiv(int a, int b) => IgnitionMath.FloorDiv(a, b);
        public static int Mix(int a, int b) => unchecked((int)((uint)(a * 73856093) ^ (uint)(b * 19349663)) * 1274126177);
        public static double Unit(int seed)
        {
            uint h = unchecked((uint)seed);
            h ^= h >> 15; h = unchecked(h * 2246822519u); h ^= h >> 13; h = unchecked(h * 3266489917u); h ^= h >> 16;
            return h / 4294967296.0;
        }
    }

    /// <summary>A map that knows the kind of each cell's fuel (RM_FireKindKernel). A map without it burns as before 0.2.0.</summary>
    public interface IIgnitionKindMap
    {
        /// <summary>The numbers the cell's fuel burns by, given the front's own for its FuelKind.</summary>
        FuelProfile ProfileAt(Cell2 cell, FuelKind fuel, FuelProfile today);
    }
}
