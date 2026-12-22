// Verse-free kernel of the brood ransom (FEVERWOOD_BROOD_RANSOM_1) and the ambient limb roll: the emergence chance, the
// ambient limb table, the gift roll, the young-cask trader gates and the display-tank gates. RM_BroodRansom.cs and RM_MapComponent_TentacleWatch.cs call these with the same
// expressions; SelfTest/FeverWoodFuzz.cs compiles this file alone, so it must stay free of Verse/RimWorld/UnityEngine.
// (Math.Min/Max/Round here match Mathf.Min/Max/RoundToInt for every non-NaN input; no setting can be NaN.)
using System;
using System.Collections.Generic;

namespace RimMandrake.FeverWood
{
    public static class RM_BroodKernel
    {
        public const int AmbientCheckIntervalTicks = 2500; // 1 in-game hour
        public const float TicksPerHour = 2500f;

        public static float EffectiveAmbientMtbHours(float settingMtbHours)
        {
            return Math.Max(0.1f, settingMtbHours);
        }

        // Per-check chance Rand.MTBEventOccurs is asked for: checkDuration / (mtb * mtbUnit), capped at 1.
        public static float EmergenceChancePerCheck(float effectiveMtbHours)
        {
            return Math.Min(1f, AmbientCheckIntervalTicks / (effectiveMtbHours * TicksPerHour));
        }

        // ---- the ambient limb table ------------------------------------------------------------------
        // Weighted pick over the table with some rows skipped; roll is uniform in [0, total). -1 when nothing can be picked.
        // A row of zero weight is never picked (the old loop picked one when the roll landed on exactly 0).
        public static int PickLimb(float[] weights, bool[] skipped, float roll)
        {
            float total = 0f;
            for (int i = 0; i < weights.Length; i++)
            {
                if (skipped != null && skipped[i]) continue;
                total += weights[i];
            }
            if (total <= 0f) return -1;
            float r = roll;
            int last = -1;
            for (int i = 0; i < weights.Length; i++)
            {
                if (skipped != null && skipped[i]) continue;
                if (weights[i] <= 0f) continue;
                last = i;
                r -= weights[i];
                if (r <= 0f) return i;
            }
            return last;
        }

        // ---- the deep's gift -------------------------------------------------------------------------
        public static float GiftWeight(float weight, bool hasMultiplier, float multiplier)
        {
            return Math.Max(0f, weight * (hasMultiplier ? multiplier : 1f));
        }

        // RandomElementByWeight over the candidate indices (u in [0,1)); the last candidate absorbs rounding.
        public static int PickByWeight(IList<float> weights, IList<int> candidates, float u)
        {
            if (candidates.Count == 0) return -1;
            double sum = 0;
            for (int i = 0; i < candidates.Count; i++) sum += weights[candidates[i]];
            double r = u * sum;
            for (int i = 0; i < candidates.Count; i++)
            {
                r -= weights[candidates[i]];
                if (r < 0) return candidates[i];
            }
            return candidates[candidates.Count - 1];
        }

        // RollAndPlace: candidates are the rows with a positive weight; a row that finds no footprint drops out and the
        // roll is retried. Returns the placed row, or -1 when none could be placed. rolls() yields uniform [0,1).
        public static int RollGift(IList<float> weights, Func<int, bool> tryPlace, Func<float> rolls)
        {
            var candidates = new List<int>();
            for (int i = 0; i < weights.Count; i++)
            {
                if (weights[i] > 0f) candidates.Add(i);
            }
            while (candidates.Count > 0)
            {
                int e = PickByWeight(weights, candidates, rolls());
                if (tryPlace(e)) return e;
                candidates.Remove(e);
            }
            return -1;
        }

        // ---- the young-cask trader -------------------------------------------------------------------
        public static float StockChance(float fixedChance, float settingChance)
        {
            float c = fixedChance >= 0f ? fixedChance : settingChance;
            return c < 0f ? 0f : c > 1f ? 1f : c;
        }

        // Empty onlyFactions: any trader. Otherwise only a listed faction's trader.
        public static bool StocksFor(int onlyFactionCount, bool factionKnown, bool factionListed)
        {
            if (onlyFactionCount == 0) return true;
            return factionKnown && factionListed;
        }

        public static bool StocksCask(bool ransomOn, bool stocksFor) { return ransomOn && stocksFor; }

        // ---- the display tank ------------------------------------------------------------------------
        public static bool DisplayTankApplies(bool hasSettlement, bool hasFaction, bool factionMatches, bool nameFilterEmpty, bool nameMatches)
        {
            if (!hasSettlement || !hasFaction || !factionMatches) return false;
            return nameFilterEmpty || nameMatches;
        }

        public static bool PlaceDisplayTank(bool ransomOn, bool tankOn, bool hasTankDef, bool applies, bool alreadyFreed)
        {
            return ransomOn && tankOn && hasTankDef && applies && !alreadyFreed;
        }

        // ---- the pending-gift queue (three parallel lists, scribed separately) -----------------------
        // Removes and returns the due entries, scanning from the end exactly as the tick does.
        public static List<KeyValuePair<T, int>> CollectDue<T>(List<int> ticks, List<T> cells, List<int> rolls, int now)
        {
            var due = new List<KeyValuePair<T, int>>();
            for (int i = ticks.Count - 1; i >= 0; i--)
            {
                if (now < ticks[i]) continue;
                T cell = cells[i];
                int r = i < rolls.Count ? rolls[i] : 1;
                ticks.RemoveAt(i);
                cells.RemoveAt(i);
                if (i < rolls.Count) rolls.RemoveAt(i);
                due.Add(new KeyValuePair<T, int>(cell, r));
            }
            return due;
        }

        // After load: mismatched tick/cell lists are dropped together; mismatched rolls fall back to one roll each.
        public static void RepairQueues<T>(ref List<int> ticks, ref List<T> cells, ref List<int> rolls)
        {
            if (ticks == null || cells == null || ticks.Count != cells.Count)
            {
                ticks = new List<int>();
                cells = new List<T>();
            }
            if (rolls == null || rolls.Count != ticks.Count)
            {
                rolls = new List<int>();
                for (int i = 0; i < ticks.Count; i++) rolls.Add(1);
            }
        }
    }
}
