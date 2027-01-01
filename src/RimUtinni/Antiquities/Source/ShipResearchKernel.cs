using System;

namespace RimMandrake.Utinni.Antiquities
{
    /// <summary>The arithmetic of the ship's own research, with no game in it (Source/SelfTest runs it offline).
    /// The law: HanSolo concepts/WholeGame/normalization_2026-12/THREAT_AND_PROGRESS/THE_LAW.md section 5.4, the fast
    /// curve that the user ruled on 2027-01-01 ("S doubled, cap 1.5").</summary>
    public static class ShipResearchKernel
    {
        public const int TicksPerDay = 60000;
        /// <summary>Research points that one Jawa makes in a day at a simple bench (THE_LAW section 5.2).</summary>
        public const float JawaPointsPerDay = 140f;

        /// <summary>S: how much of two Jawa's research the ship does, from the base share of the last stage read.</summary>
        public static float Share(float stageShare, float speed, float cap)
        {
            return Math.Max(0f, Math.Min(cap, stageShare * speed));
        }

        /// <summary>Research points that the ship makes in <paramref name="ticks"/> ticks.</summary>
        public static float Points(float share, float fullPointsPerDay, int ticks)
        {
            return share * fullPointsPerDay * ticks / TicksPerDay;
        }
    }
}
