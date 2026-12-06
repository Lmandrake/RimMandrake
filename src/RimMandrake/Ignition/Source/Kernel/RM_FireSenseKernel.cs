// Pure C# decision logic for Fire sense and Meal before fire duty (Game/FireSense.cs, bar fire_sense, Ignition 0.2.0).
// Bar: "A person steps off ground that the fire has reached or is about to reach instead of standing in it, and a
// starving colonist eats before taking fire duty."
// Works on any map by physical conditions (fire present on map, never gated by biome) with two plain Mod Settings switches:
// fireSenseEnabled and mealBeforeFireDutyEnabled. Zero Verse/UnityEngine dependencies.
using System;
using System.Collections.Generic;

namespace RimMandrake.Ignition
{
    public enum RM_StepAwayVerdict
    {
        StepAway,
        CrawlAway,
        SkipDisabled,
        SkipNoFire,
        SkipNotHumanlike,
        SkipDrafted,
        SkipCannotCrawl,
        SkipHostileOrFactionless,
        SkipExemptJob,
        SkipCarryingPawn,
        SkipPlayerForced,
        SkipAimingSprayer,
        SkipNoThreat,
    }

    public static class RM_FireSenseKernel
    {
        /// <summary>Wander and walk destinations stay at least this many cells clear of any fire.</summary>
        public const double WanderClear = 6.0;

        /// <summary>Step-away destination clearance from fire for a walking person.</summary>
        public const double SafeClear = 3.0;

        /// <summary>Step-away destination clearance from fire for a downed crawler (cannot outrun grass fire).</summary>
        public const double CrawlerSafeClear = 1.5;

        /// <summary>Vanilla relaxes soft wander constraints after 20 attempts so wander still finds a cell.</summary>
        public const int WanderRelaxAfterTry = 20;

        /// <summary>Wind strength above which a fire two cells upwind on the same side of a wall counts as "about to reach".</summary>
        public const double UpwindApproachWind = 1.0;

        private static readonly double[] FanAnglesDeg = { 0.0, 30.0, -30.0, 60.0, -60.0, 90.0, -90.0, 120.0, -120.0 };

        /// <summary>Whether idle wander or walk-for-joy should reject a candidate cell near fire.</summary>
        public static bool ShouldBlockWander(
            bool fireSenseEnabled,
            bool mapHasFire,
            bool humanlike,
            int tryIndex,
            bool fireWithinWanderClear)
        {
            if (!fireSenseEnabled || !mapHasFire || !humanlike) return false;
            if (tryIndex >= WanderRelaxAfterTry) return false;
            return fireWithinWanderClear;
        }

        /// <summary>Whether a fire at (fx, fz) in room fireRoom threatens a person at (px, pz) in room pawnRoom:
        ///   - same cell or 8-neighbour on the same side of any wall (fire has reached or touches them), OR
        ///   - 2 cells upwind along wind (when wind >= UpwindApproachWind) on the same side of any wall with clear line
        ///     of sight (fire is about to reach them).
        /// A wall between pawn and fire (different room ids OR blocked line of sight for freestanding walls) shields the pawn.</summary>
        public static bool IsThreateningFire(
            int px, int pz, int pawnRoom,
            int fx, int fz, int fireRoom,
            WindSample wind,
            bool lineClear = true)
        {
            if (!lineClear || fireRoom != pawnRoom) return false;
            int dx = px - fx;
            int dz = pz - fz;
            int cheb = Math.Max(Math.Abs(dx), Math.Abs(dz));
            if (cheb <= 1) return true;
            if (cheb == 2 && !wind.IsCalm && wind.Strength >= UpwindApproachWind)
            {
                // Vector from fire toward pawn is (dx, dz); if aligned with wind blow vector, fire is blowing straight onto pawn.
                double len = Math.Sqrt(dx * dx + dz * dz);
                Vec2 wv = wind.UnitVector;
                double dot = (dx * wv.X + dz * wv.Y) / len;
                if (dot >= 0.7) return true;
            }
            return false;
        }

        /// <summary>Gate for JobGiver_RM_IgnitionStepAwayFromFire.</summary>
        public static RM_StepAwayVerdict StepAwayGate(
            bool fireSenseEnabled,
            bool mapHasFire,
            bool humanlike,
            bool drafted,
            bool downed,
            bool canCrawl,
            bool friendlyToPlayer,
            bool exemptCurrentJob,
            bool carryingPawn,
            bool playerForcedSoon,
            bool aimingSprayer,
            bool hasThreateningFire)
        {
            if (!fireSenseEnabled) return RM_StepAwayVerdict.SkipDisabled;
            if (!mapHasFire) return RM_StepAwayVerdict.SkipNoFire;
            if (!humanlike) return RM_StepAwayVerdict.SkipNotHumanlike;
            if (drafted) return RM_StepAwayVerdict.SkipDrafted;
            if (downed && !canCrawl) return RM_StepAwayVerdict.SkipCannotCrawl;
            if (!friendlyToPlayer) return RM_StepAwayVerdict.SkipHostileOrFactionless;
            if (exemptCurrentJob) return RM_StepAwayVerdict.SkipExemptJob;
            if (carryingPawn) return RM_StepAwayVerdict.SkipCarryingPawn;
            if (playerForcedSoon) return RM_StepAwayVerdict.SkipPlayerForced;
            if (aimingSprayer) return RM_StepAwayVerdict.SkipAimingSprayer;
            if (!hasThreateningFire) return RM_StepAwayVerdict.SkipNoThreat;
            return downed ? RM_StepAwayVerdict.CrawlAway : RM_StepAwayVerdict.StepAway;
        }

        /// <summary>Choose a reachable, fire-clear cell away from the threatening fires (6..10 cells for walking,
        /// 2..4 cells for a crawler). Fans out away from the fire centroid to the flanks.</summary>
        public static bool PickStepAwayDest(
            int px,
            int pz,
            IReadOnlyList<Cell2> nearFires,
            bool crawl,
            Func<int, int, double, bool> clearAndReachable,
            out Cell2 dest)
        {
            dest = default(Cell2);
            if (nearFires == null || nearFires.Count == 0 || clearAndReachable == null) return false;

            double ax = 0.0, az = 0.0;
            for (int i = 0; i < nearFires.Count; i++)
            {
                ax += px - nearFires[i].X;
                az += pz - nearFires[i].Y;
            }
            double baseRad = (ax * ax + az * az < 1e-4) ? 0.0 : Math.Atan2(az, ax);
            double clear = crawl ? CrawlerSafeClear : SafeClear;
            int minDist = crawl ? 2 : 6;
            int maxDist = crawl ? 4 : 10;
            int step = crawl ? 1 : 2;

            for (int d = minDist; d <= maxDist; d += step)
            {
                for (int k = 0; k < FanAnglesDeg.Length; k++)
                {
                    double rad = baseRad + FanAnglesDeg[k] * Math.PI / 180.0;
                    int cx = px + (int)Math.Round(Math.Cos(rad) * d);
                    int cz = pz + (int)Math.Round(Math.Sin(rad) * d);
                    if ((cx != px || cz != pz) && clearAndReachable(cx, cz, clear))
                    {
                        dest = new Cell2(cx, cz);
                        return true;
                    }
                }
            }
            return false;
        }

        /// <summary>Meal before fire duty: an urgently hungry undrafted player colonist on ANY map where fire burns
        /// eats before taking emergency fire duty. No biome check.</summary>
        public static bool ShouldEatBeforeFireDuty(
            bool mealBeforeFireDutyEnabled,
            bool mapHasFire,
            bool isColonist,
            bool drafted,
            bool urgentlyHungry)
        {
            return mealBeforeFireDutyEnabled && mapHasFire && isColonist && !drafted && urgentlyHungry;
        }
    }
}
