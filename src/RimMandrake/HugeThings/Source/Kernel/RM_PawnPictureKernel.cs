// Verse-free kernel of the creatures that are clicked on their picture because the picture is large: which races does the picture
// opt in. HugeThingsStartup (HugeThingsCore.cs) adapts this file to Verse; SelfTest/PawnPictureFuzz.cs tests it.
using System;
using System.Collections.Generic;

namespace RimMandrake.HugeThings
{
    public static class RM_PawnPictureKernel
    {
        /// <summary>A race with a picture (its drawSize, clear edges included) this long or longer, in cells, is clicked on its picture.
        /// The danger: the player cannot select a large animal by a click on its visible body. Body size alone decided the opt-in
        /// (4 or more), so a creature with a small body size and a large picture kept a click of one cell in the middle of it.
        /// The evidence: 22 creatures had a visible body of 3 cells or longer without this click, for example RSW_Silooth (body size 3, body
        /// 7.4 cells, drawSize 8) and RM_CrimsonOpee (1.7, 7.9, drawSize 9); HanSolo, concepts/WholeGame/normalization_2026-12/BEAST_BODY/tables/huge_things.csv.</summary>
        public const float MinDrawn = 3f;

        /// <summary>The races that their picture opts in, each once. pictures: one entry for each picture of each life stage of each
        /// kind, with its race and drawSize, in any order; the longest side of the largest picture decides. already: the race is
        /// opted in by something else (its tier, its XML), so it is left out.</summary>
        public static List<T> RacesToOptIn<T>(IEnumerable<(T race, float x, float y)> pictures, Func<T, bool> already)
        {
            var result = new List<T>();
            if (pictures == null) return result;
            var seen = new HashSet<T>();
            foreach ((T race, float x, float y) in pictures)
                if (LongestSide(x, y) >= MinDrawn && seen.Add(race) && !already(race)) result.Add(race);
            return result;
        }

        /// <summary>The longer side of a picture; 0 for a size that draws nothing (a side that is zero, negative, NaN or infinite).</summary>
        public static float LongestSide(float x, float y) => Drawn(x) && Drawn(y) ? Math.Max(x, y) : 0f;

        private static bool Drawn(float side) => side > 0f && !float.IsInfinity(side);
    }
}
