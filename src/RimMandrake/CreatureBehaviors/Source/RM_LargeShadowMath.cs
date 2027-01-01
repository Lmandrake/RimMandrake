using System;

namespace RimMandrake.CreatureBehaviors
{
    /// <summary>A shadow on the ground, in squares from the middle of the drawn picture: the disc's middle, its sides, its
    /// darkness (0 to 1).</summary>
    public struct RM_LargeShadow { public float x, z, wide, deep, alpha; }

    /// <summary>What a shadow needs of one picture, as shares of its side: the row of the lowest foot, the columns that the feet
    /// and the whole body hold.</summary>
    public sealed class RM_LargeShape { public bool empty; public float foot, feetLeft, feetRight, left, right; }

    // Where the shadow of a very large animal lies, with no Verse and no Unity: SelfTestFloat compiles this file. The game side
    // is RM_LargeShadowPatch.cs.
    public static class RM_LargeShadowMath
    {
        /// <summary>The game's own shadow is a box of at most one square near the middle of the picture, and a dot of 0.75 square
        /// in flight. The game's own animals have boxes set by hand to their pictures (the thrumbo, its largest on a map, is drawn
        /// on 4.8 squares). Of a mod's animal the box hangs above the feet, and the dot is lost in flight, from about 2.4 squares
        /// (seen live: bogwing 3.4, thranta 4, bulwark 2.5).</summary>
        public const float LeastOfTheGame = 4.9f, Least = 2.4f;
        public static bool Takes(float squares, bool gamesOwn) => squares >= (gamesOwn ? LeastOfTheGame : Least);
        /// <summary>The share of the beast's height that counts as its feet.</summary>
        public const float FeetShare = 0.2f;
        public const float Standing = 0.42f, Aloft = 0.30f;

        /// <summary>alpha: n x n, 0 to 1, row 0 the picture's bottom.</summary>
        public static RM_LargeShape Read(float[] alpha, int n)
        {
            int bottom = n, top = -1, left = n, right = -1;
            for (int y = 0; y < n; y++)
                for (int x = 0; x < n; x++)
                {
                    if (alpha[y * n + x] <= 0.5f) continue;
                    bottom = Math.Min(bottom, y); top = Math.Max(top, y);
                    left = Math.Min(left, x); right = Math.Max(right, x);
                }
            if (top < 0) return new RM_LargeShape { empty = true };
            int feetTop = bottom + Math.Max(1, (int)((top + 1 - bottom) * FeetShare));
            int a = n, b = -1;
            for (int y = bottom; y < feetTop; y++)
                for (int x = 0; x < n; x++)
                    if (alpha[y * n + x] > 0.5f) { a = Math.Min(a, x); b = Math.Max(b, x); }
            float side = n;
            return new RM_LargeShape { foot = bottom / side, feetLeft = a / side, feetRight = (b + 1) / side,
                left = left / side, right = (right + 1) / side };
        }

        /// <summary>squares: the side of the drawn picture. lift: squares that flight holds the picture above its place.
        /// flight: 0 on the ground to 1 at full height.</summary>
        public static RM_LargeShadow Of(RM_LargeShape m, float squares, bool flip, float lift, float flight)
        {
            RM_LargeShadow s = default(RM_LargeShadow);
            if (m.empty) return s;
            // On the ground the shadow joins the feet; in the air it is the whole body's, smaller and lower the higher it flies.
            float feet = m.feetRight - m.feetLeft, body = m.right - m.left;
            float feetMid = (m.feetLeft + m.feetRight) / 2f - 0.5f, bodyMid = (m.left + m.right) / 2f - 0.5f;
            s.wide = squares * Mix(Math.Max(feet * 1.1f, body * 0.3f), body * 0.7f, flight);
            s.deep = s.wide * Mix(0.3f, 0.35f, flight);
            s.x = squares * Mix(feetMid, bodyMid, flight) * (flip ? -1f : 1f);
            float foot = squares * (m.foot - 0.5f) - lift;
            s.z = foot + s.deep * Mix(0.3f, -0.1f, flight);
            s.alpha = Mix(Standing, Aloft, flight);
            return s;
        }

        private static float Mix(float a, float b, float t) => a + (b - a) * (t < 0f ? 0f : t > 1f ? 1f : t);
    }
}
