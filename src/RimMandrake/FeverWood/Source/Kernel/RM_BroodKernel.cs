// Verse-free kernel of the brood ransom (FEVERWOOD_BROOD_RANSOM_1) and the ambient limb roll: the emergence chance, the
// ambient limb table, the gift roll, the young-cask trader gates, the display-tank gates and the released young's
// water-walk search. RM_BroodRansom.cs, RM_CompEscapedCaptive.cs and RM_MapComponent_TentacleWatch.cs call these with
// the same expressions; SelfTest/FeverWoodFuzz.cs compiles this file alone, so it must stay free of Verse/RimWorld/UnityEngine.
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

        // ---- released young walk-target search (RM_CompEscapedCaptive) -------------------------------
        public struct WaterCell : IEquatable<WaterCell>
        {
            public readonly int X;
            public readonly int Z;
            public WaterCell(int x, int z) { X = x; Z = z; }
            public bool Equals(WaterCell other) { return X == other.X && Z == other.Z; }
            public override bool Equals(object obj) { return obj is WaterCell other && Equals(other); }
            public override int GetHashCode() { unchecked { return (X * 397) ^ Z; } }
        }

        public const int MaxWalkCandidates = 24;
        public const int MaxFloodCells = 4000;

        private static readonly int[] CardDx = { 0, 1, 0, -1 };
        private static readonly int[] CardDz = { 1, 0, -1, 0 };
        private static readonly int[] Adj8Dx = { 0, 1, 1, 1, 0, -1, -1, -1 };
        private static readonly int[] Adj8Dz = { 1, 1, 0, -1, -1, -1, 0, 1 };

        // A diagonal neighbour only counts when both orthogonal corner cells are walkable (matches a pawn's diagonal step).
        public static bool CellsTouch(int fromX, int fromZ, int toX, int toZ, Func<int, int, bool> isWalkable)
        {
            if (fromX == toX || fromZ == toZ) return true;
            return isWalkable(toX, fromZ) && isWalkable(fromX, toZ);
        }

        // Nearest reachable standable cell on or beside water, Fever Wood pools first. Returns true with out dest when found.
        public static bool FindWaterWalkTarget(
            WaterCell from,
            List<WaterCell> pools,
            List<WaterCell> others,
            Func<int, int, bool> inBounds,
            Func<int, int, bool> isWater,
            Func<int, int, bool> isStandable,
            Func<int, int, bool> isWalkable,
            Func<int, int, bool> canReach,
            out WaterCell dest)
        {
            foreach (List<WaterCell> list in new[] { pools, others })
            {
                list.Sort((a, b) =>
                {
                    long da = (long)(a.X - from.X) * (a.X - from.X) + (long)(a.Z - from.Z) * (a.Z - from.Z);
                    long db = (long)(b.X - from.X) * (b.X - from.X) + (long)(b.Z - from.Z) * (b.Z - from.Z);
                    return da.CompareTo(db);
                });
                var ruledOut = new HashSet<WaterCell>();
                int tried = 0;
                for (int i = 0; i < list.Count && tried < MaxWalkCandidates; i++)
                {
                    WaterCell target = list[i];
                    if (ruledOut.Contains(target))
                    {
                        continue;
                    }
                    bool targetStandable = isStandable(target.X, target.Z);
                    bool tested = false;
                    if (targetStandable)
                    {
                        tested = true;
                        if (canReach(target.X, target.Z))
                        {
                            dest = target;
                            return true;
                        }
                    }
                    for (int d = 0; d < 8; d++)
                    {
                        int cx = target.X + Adj8Dx[d];
                        int cz = target.Z + Adj8Dz[d];
                        if (inBounds(cx, cz) && isStandable(cx, cz) && CellsTouch(cx, cz, target.X, target.Z, isWalkable))
                        {
                            tested = true;
                            if (canReach(cx, cz))
                            {
                                dest = new WaterCell(cx, cz);
                                return true;
                            }
                        }
                    }
                    if (!tested)
                    {
                        continue; // unstandable water with no standable touching neighbour (walled or interior deep water)
                    }
                    tried++;
                    // Only flood-exclude across standable water: reachability is equivalent only across passable cells,
                    // so unstandable deep water or an impassable barrier must never rule out reachable shores beyond it.
                    if (targetStandable)
                    {
                        FloodStandableWater(target, inBounds, isWater, isStandable, ruledOut);
                    }
                }
            }
            dest = default(WaterCell);
            return false;
        }

        private static void FloodStandableWater(WaterCell start, Func<int, int, bool> inBounds,
            Func<int, int, bool> isWater, Func<int, int, bool> isStandable, HashSet<WaterCell> into)
        {
            var queue = new Queue<WaterCell>();
            if (into.Add(start))
            {
                queue.Enqueue(start);
            }
            while (queue.Count > 0 && into.Count < MaxFloodCells)
            {
                WaterCell c = queue.Dequeue();
                for (int d = 0; d < 4; d++)
                {
                    int nx = c.X + CardDx[d];
                    int nz = c.Z + CardDz[d];
                    var n = new WaterCell(nx, nz);
                    if (inBounds(nx, nz) && isWater(nx, nz) && isStandable(nx, nz) && into.Add(n))
                    {
                        queue.Enqueue(n);
                    }
                }
            }
        }
    }
}
