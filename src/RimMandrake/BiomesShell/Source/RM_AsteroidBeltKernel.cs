using System;
using System.Collections.Generic;

namespace RimMandrake.Biomes
{
    // Where the rubble of the belt round the terminator lies, with no game type in it. Page: design/specs/2026-12-30-asteroid-line/belt.md.
    // Test: selftest_asteroid_belt.py compiles this file and measures what comes out. Bench: bench_world_asteroids.py draws it.
    //
    // The frame of the belt: x and y lie on the plane of the terminator, z goes to the sun. All lengths are in units of the world (the planet has a radius of 100).
    // The first n pieces of a thick belt are the pieces of a thin one: the slider of Mod Settings adds rocks and moves none.
    public sealed class RM_AsteroidBeltKernel
    {
        public enum Kind { Rock, Gravel, Dust }

        public struct Piece
        {
            public float x, y, z, size;          // size = from the middle to the farthest point
            public float turnX, turnY, turnZ;    // of a quaternion whose w is not less than 0
            public int shape;                    // 0 to shapes - 1
            public float light, warm;            // how the stone differs from the common one, each from -1 to 1; for dust: how thick it is, 0 to 1
        }

        const int Steps = 1440;                  // the ring in steps of a quarter degree
        readonly double middle, wide, high;
        readonly double[] share = new double[Steps + 1], spread = new double[Steps], lift = new double[Steps], sway = new double[Steps], thick = new double[Steps];
        readonly int seed;

        /// <summary>middle = radius of the belt; wide and high = how far most of the rubble lies from there, outward and toward the sun, where the belt is widest.</summary>
        public RM_AsteroidBeltKernel(int seed, double middle, double wide, double high, int clumps, int gaps)
        {
            this.seed = seed; this.middle = middle; this.wide = wide; this.high = high;
            var dice = new Dice(seed, 0);
            double[] a = Wave(dice, 2, 7), b = Wave(dice, 1, 6), c = Wave(dice, 2, 9), d = Wave(dice, 5, 23);
            for (int i = 0; i < Steps; i++)
            {
                spread[i] = 0.28 + 0.72 * Math.Pow(0.5 + 0.5 * a[i], 1.4);
                lift[i] = 0.55 * b[i];
                sway[i] = 0.80 * c[i];
                thick[i] = 0.42 + 0.30 * d[i];
            }
            // knots of rubble, and holes that something flew through
            for (int k = 0; k < clumps; k++) Bump(dice.Next() * Steps, Steps * (0.006 + 0.022 * dice.Next()), 1.0 + 2.6 * dice.Next());
            for (int k = 0; k < gaps; k++) Hole((k + 0.15 + 0.7 * dice.Next()) / gaps * Steps, Steps * (0.008 + 0.024 * dice.Next()), 0.03 + 0.10 * dice.Next());
            for (int i = 0; i < Steps; i++) share[i + 1] = share[i] + thick[i];
        }

        void Bump(double at, double reach, double much)
        {
            for (int i = 0; i < Steps; i++) { double x = Off(i, at) / reach; thick[i] += much * Math.Exp(-x * x); }
        }

        void Hole(double at, double reach, double left)
        {
            for (int i = 0; i < Steps; i++) { double x = Off(i, at) / reach; thick[i] *= 1.0 - (1.0 - left) * Math.Exp(-x * x * x * x); }
        }

        static double Off(int i, double at)
        {
            double x = Math.Abs(i - at);
            return Math.Min(x, Steps - x);
        }

        // An uneven wave round the ring that closes on itself, from -1 to 1.
        static double[] Wave(Dice dice, int slow, int fast)
        {
            var w = new double[Steps];
            double most = 1e-9;
            for (int f = slow; f <= fast; f++)
            {
                double turn = dice.Next() * 2.0 * Math.PI, much = (0.5 + dice.Next()) / Math.Sqrt(f - slow + 1);
                for (int i = 0; i < Steps; i++) w[i] += much * Math.Sin(2.0 * Math.PI * f * i / Steps + turn);
            }
            foreach (double x in w) most = Math.Max(most, Math.Abs(x));
            for (int i = 0; i < Steps; i++) w[i] /= most;
            return w;
        }

        /// <summary>How much rubble lies at each quarter degree of the ring; 1 = as much as in an even belt.</summary>
        public double Thickness(int step) => (share[step + 1] - share[step]) * Steps / share[Steps];

        /// <summary>`count` pieces of one kind, from `least` to `most` in size. The larger the power, the fewer the large ones.</summary>
        public Piece[] Pieces(Kind kind, int count, double least, double most, double power, int shapes)
        {
            var dice = new Dice(seed, 1 + (int)kind);
            var all = new Piece[count];
            for (int n = 0; n < count; n++)
            {
                double sort = dice.Next(), near = dice.Next(), far = dice.Next(), broke = dice.Next(), out_ = dice.Bell(), up = dice.Bell();
                double size = Math.Min(most, least * Math.Pow(1.0 - sort * (1.0 - Math.Pow(least / most, power)), -1.0 / power));
                double x, y, z;
                int kin = (int)(broke * 3.0 * n);
                if (kind != Kind.Dust && kin < n && size < 0.6 * all[kin].size)
                {
                    // a piece that broke off a larger one and still flies beside it
                    double off = all[kin].size * (1.3 + 2.2 * far);
                    double p = dice.Bell(), q = dice.Bell(), r = dice.Bell(), l = Math.Sqrt(p * p + q * q + r * r) + 1e-9;
                    x = all[kin].x + p / l * off; y = all[kin].y + q / l * off; z = all[kin].z + r / l * off;
                }
                else
                {
                    double at = Step(near);
                    int i = Math.Min(Steps - 1, (int)at);
                    double loose = far > 0.96 ? 2.4 : 1.0, s = spread[i] * loose, turn = at / Steps * 2.0 * Math.PI;
                    double radius = middle + Hold(wide * (sway[i] + s * out_), 2.2 * wide);
                    x = Math.Cos(turn) * radius; y = Math.Sin(turn) * radius; z = Hold(high * (lift[i] + s * up), 2.6 * high);
                    for (int skip = 0; skip < 3; skip++) dice.Bell();
                }
                double a = dice.Bell(), b = dice.Bell(), c = dice.Bell(), w = dice.Bell(), len = Math.Sqrt(a * a + b * b + c * c + w * w) + 1e-9;
                if (w < 0.0) len = -len;
                all[n] = new Piece
                {
                    x = (float)x, y = (float)y, z = (float)z, size = (float)size, turnX = (float)(a / len), turnY = (float)(b / len), turnZ = (float)(c / len),
                    shape = Math.Min(shapes - 1, (int)(dice.Next() * shapes)), light = (float)(2.0 * dice.Next() - 1.0), warm = (float)(2.0 * dice.Next() - 1.0),
                };
                if (kind == Kind.Dust) all[n].light = (float)Math.Min(1.0, 0.35 + 0.35 * Thickness(Math.Min(Steps - 1, (int)(Turn(x, y) * Steps))));
            }
            return all;
        }

        // never as far as `most`, so that nothing lies in the broken rings or on the planet
        static double Hold(double off, double most) => most * Math.Tanh(off / most);

        static double Turn(double x, double y)
        {
            double t = Math.Atan2(y, x) / (2.0 * Math.PI);
            return t < 0.0 ? t + 1.0 : t;
        }

        // The place on the ring, in steps, below which this share of the rubble lies.
        double Step(double part)
        {
            double want = part * share[Steps];
            int lo = 0, hi = Steps;
            while (hi - lo > 1) { int m = (lo + hi) / 2; if (share[m] <= want) lo = m; else hi = m; }
            return lo + (want - share[lo]) / Math.Max(1e-9, share[lo + 1] - share[lo]);
        }

        /// <summary>The numbers of the pieces, the far ones first, for a camera that stands on this side of the planet, `far` from its middle.</summary>
        public static int[] FarFirst(Piece[] all, double x, double y, double z, double far)
        {
            double l = far / Math.Sqrt(x * x + y * y + z * z);
            x *= l; y *= l; z *= l;
            var order = new int[all.Length];
            var away = new double[all.Length];
            for (int i = 0; i < all.Length; i++)
            {
                order[i] = i;
                away[i] = -((all[i].x - x) * (all[i].x - x) + (all[i].y - y) * (all[i].y - y) + (all[i].z - z) * (all[i].z - z));
            }
            Array.Sort(away, order);
            return order;
        }

        // Dice of our own: the same belt on each machine, and the dice of the game are not moved.
        sealed class Dice
        {
            ulong state;

            public Dice(int seed, int stream) => state = (ulong)(uint)seed * 0x9E3779B97F4A7C15UL + (ulong)stream * 0xD1B54A32D192ED03UL + 0x632BE59BD9B4E019UL;

            public double Next()
            {
                unchecked
                {
                    ulong z = state += 0x9E3779B97F4A7C15UL;
                    z = (z ^ (z >> 30)) * 0xBF58476D1CE4E5B9UL;
                    z = (z ^ (z >> 27)) * 0x94D049BB133111EBUL;
                    return ((z ^ (z >> 31)) >> 11) / 9007199254740992.0;
                }
            }

            public double Bell()
            {
                double a = Next(), b = Next();
                return Math.Sqrt(-2.0 * Math.Log(1.0 - a)) * Math.Cos(2.0 * Math.PI * b);
            }
        }
    }
}
