// Miasma pure kernel: the rules of the warden mother's creche (young ledger, succession), the mother's price (betrayal,
// returns), the rotting bed, the flotsam yard, the nearest-thing pickers, the attar balm and the
// biome score. Each used to be an inline expression in a comp, hediff comp or map component tangled with Verse/Unity calls; they live
// here so an offline fuzz (Source/MiasmaFuzz) can drive the SAME code the game runs. NO `using Verse;` / `using UnityEngine;` may ever
// land in this file: the fuzz project compiles it on plain net8.0 and the build breaks - the guard rail working.
// Mathf.RoundToInt is restated with its Unity definition (RoundToInt is Math.Round, round-half-even).
using System;
using System.Collections.Generic;

namespace RimMandrake.Miasma
{
    public static class RM_MiasmaKernel
    {
        // ================================================================= nearest-thing pickers (three flavours the code already had)

        /// <summary>First strictly-closest within max (distSq &lt;= maxSq): the creche marker search. -1 when none.</summary>
        public static int NearestFirstInclusive(IList<float> distSq, float maxSq)
        {
            int best = -1; float bestD = float.MaxValue;
            for (int i = 0; i < distSq.Count; i++)
                if (distSq[i] <= maxSq && distSq[i] < bestD) { best = i; bestD = distSq[i]; }
            return best;
        }

        /// <summary>First closest strictly inside max (distSq &lt; maxSq): the young call's mother search.</summary>
        public static int NearestFirstStrict(IList<float> distSq, float maxSq)
        {
            int best = -1; float bestD = maxSq;
            for (int i = 0; i < distSq.Count; i++)
                if (distSq[i] < bestD) { best = i; bestD = distSq[i]; }
            return best;
        }

        /// <summary>LAST of the closest within max (distSq &lt;= the running best): the plant predator's prey pick.</summary>
        public static int NearestLastInclusive(IList<float> distSq, float maxSq)
        {
            int best = -1; float bestD = maxSq;
            for (int i = 0; i < distSq.Count; i++)
                if (distSq[i] <= bestD) { best = i; bestD = distSq[i]; }
            return best;
        }

        // ================================================================= the creche: young ledger + succession

        public sealed class CrecheLedger<T> where T : class
        {
            public List<T> young = new List<T>();
            public bool successionDone, betrayed;
            public T heir;
            public int returnedCount;

            public void Register(T y) { if (y != null && !young.Contains(y)) young.Add(y); }

            /// <summary>The player sold a young: succession is void for good.</summary>
            public void Betray()
            {
                betrayed = true;
                successionDone = true;
                heir = null;
            }

            /// <summary>A young was carried back to its mother: no longer owed.</summary>
            public void NoteReturned(T y)
            {
                returnedCount++;
                young.Remove(y);
            }

            /// <summary>How many registered young are still owed to her (alive, and not the player's).</summary>
            public int YoungOwed(Func<T, bool> owed)
            {
                int n = 0;
                for (int i = 0; i < young.Count; i++)
                    if (young[i] != null && owed(young[i])) n++;
                return n;
            }

            /// <summary>The comp polls for the mother's death only while a succession is still possible and the option is on.</summary>
            public bool PollDue(bool settingOn) { return !successionDone && settingOn; }

            /// <summary>
            /// The mother has died: the first registered young that is still alive and the player's becomes heir. One attempt per creche,
            /// ever: with no such young the attempt is spent and nothing is inherited.
            /// </summary>
            public T TryPromote(Func<T, bool> eligible)
            {
                T chosen = null;
                for (int i = 0; i < young.Count; i++)
                {
                    if (young[i] == null || !eligible(young[i])) continue;
                    chosen = young[i];
                    break;
                }
                successionDone = true;
                if (chosen != null) heir = chosen;
                return chosen;
            }
        }

        /// <summary>
        /// Whether RM_CompCrecheYoungLedger must re-search for its cached warden mother.
        /// A dead mother whose corpse was already destroyed before the poll must stay cached so Dead=true still triggers succession.
        /// </summary>
        public static bool MotherNeedsLookup(bool hasMother, bool motherDead, bool motherDestroyed)
        {
            return !hasMother || (motherDestroyed && !motherDead);
        }

        // ================================================================= the mother's price

        public const float DefaultReach = 16f;

        /// <summary>RM_MothersPrice.ReachOf: the anchor's radius if it reads as a positive float, else 16.</summary>
        public static float ReachOrDefault(float? read) { return read.HasValue && read.Value > 0f ? read.Value : DefaultReach; }

        /// <summary>A young is taken back when it stands in water within the mother's reach.</summary>
        public static bool ReturnInReach(bool inWater, float distance, float reach) { return inWater && distance <= reach; }

        /// <summary>Selling is ignored with the option off or for a young that is not stranded; a betrayed mother refuses every return.</summary>
        public static bool SaleCounts(bool enabled, bool strandedYoung) { return enabled && strandedYoung; }

        public static bool ReturnRefused(bool motherBetrayed) { return motherBetrayed; }

        /// <summary>ATTAR_FIX_QUEUED_BILL_IGNORES_SWITCH: an attar bill already queued may not start while attar is off.</summary>
        public static bool AttarBillBlocked(bool attarEnabled, bool isAttarRecipe) { return !attarEnabled && isAttarRecipe; }

        /// <summary>MOTHERSPRICE_FIX_REFUSAL_NAGS_EVERY_POLL: quiet window after a refusal, per young.</summary>
        public const int RefusalQuietTicks = 60000;

        /// <summary>
        /// Whether CheckReturns may try a refused young again (and so repeat the refusal message, which vanilla re-flashes with its sound
        /// on every live duplicate): never refused, its window passed, or the clock went backwards (another game).
        /// </summary>
        public static bool RefusalMaySpeak(bool refusedBefore, int refusedAt, int now)
        {
            return !refusedBefore || now < refusedAt || now - refusedAt >= RefusalQuietTicks;
        }

        // ================================================================= rotting bed

        public const int TickRareInterval = 250;

        /// <summary>Ticks to rot a corpse down: the setting's days, never under one rare tick of ten (2500).</summary>
        public static int RotDownTicks(float days, int ticksPerDay)
        {
            return Math.Max(2500, (int)Math.Round(days * ticksPerDay));
        }

        public static int BonesFor(float bodySize, float perBodySize)
        {
            return Math.Max(1, (int)Math.Round(bodySize * perBodySize));
        }

        /// <summary>The bone stacks for n bones at a stack limit: full stacks and a remainder.</summary>
        public static List<int> StackSplit(int n, int stackLimit)
        {
            var stacks = new List<int>();
            while (n > 0)
            {
                int s = Math.Min(n, stackLimit);
                stacks.Add(s);
                n -= s;
            }
            return stacks;
        }

        /// <summary>
        /// RM_Building_RottingBed.TickRare for the corpse being rotted (target &gt;= 0): a missing or moved corpse restarts the clock on whatever
        /// is stored now (candidate, -1 for none); each rare tick adds 250; at the setting's length the corpse rots down. done=true then.
        /// </summary>
        public static void RotStep(ref int target, ref int rotTicks, bool targetStillValid, int candidate, int rotDown, out bool done)
        {
            done = false;
            if (target < 0 || !targetStillValid)
            {
                target = candidate;
                rotTicks = 0;
                if (target < 0) return;
            }
            rotTicks += TickRareInterval;
            if (rotTicks >= rotDown)
            {
                done = true;
                target = -1;
                rotTicks = 0;
            }
        }

        // ================================================================= flotsam yard

        public const int SeedStacks = 24, RestockStacks = 14, CapStacks = 70;

        /// <summary>
        /// The yard seeds once, then restocks each time the gradient axis's recede-completed tick moves forward. Returns the base stack count
        /// to place now (0 for nothing).
        /// </summary>
        public static int FlotsamStep(ref bool seeded, ref int lastRecedeSeen, int recedeTickNow)
        {
            if (!seeded)
            {
                seeded = true;
                lastRecedeSeen = recedeTickNow;
                return SeedStacks;
            }
            if (recedeTickNow > lastRecedeSeen)
            {
                lastRecedeSeen = recedeTickNow;
                return RestockStacks;
            }
            return 0;
        }

        /// <summary>How many stacks one placement may make: the amount-scaled request, held under the amount-scaled cap less what is already out.</summary>
        public static int FlotsamWant(int baseStacks, float amount, int placedCount)
        {
            int want = (int)Math.Round(baseStacks * amount);
            int room = (int)Math.Round(CapStacks * amount) - placedCount;
            return Math.Min(want, room);
        }

        /// <summary>The table row a roll picks (weights in order; roll01 in [0,1)). Falls back to the first row.</summary>
        public static int FlotsamPick(IList<float> weights, float roll01)
        {
            float total = 0f;
            for (int i = 0; i < weights.Count; i++) total += weights[i];
            float roll = roll01 * total;
            for (int i = 0; i < weights.Count; i++)
            {
                roll -= weights[i];
                if (roll <= 0f) return i;
            }
            return 0;
        }

        // ================================================================= attar

        public const float GlazeBonus = 3f;

        /// <summary>Balm on a permanent scar: 3 off the severity, gone at or under 0.01.</summary>
        public static float BalmScar(float severity, out bool removed)
        {
            float s = Math.Max(0f, severity - 3f);
            removed = s <= 0.01f;
            return s;
        }

        // ================================================================= the biome worker

        public struct BiomeRanges
        {
            public float tempMin, tempMax, rainMin, rainMax, elevMin, elevMax, baseScore, degreeWeight, rainfallDivisor, riverOrCoastBonus, spawnChance;
        }

        public static float BiomeScore(bool tileNull, bool waterCovered, bool hillsBlock, bool hasRiver, float rarity, float temperature, float rainfall, float elevation,
            in BiomeRanges r, Func<float, bool> seededChance)
        {
            if (tileNull || waterCovered) return -100f;
            if (rarity <= 0.001f) return -100f;
            if (temperature < r.tempMin || temperature > r.tempMax) return 0f;
            if (rainfall < r.rainMin || rainfall >= r.rainMax) return 0f;
            if (elevation < r.elevMin || elevation > r.elevMax) return 0f;
            if (hillsBlock) return 0f;
            if (!hasRiver) return 0f;
            float gate = r.spawnChance * rarity;
            if (gate < 1f && !seededChance(gate)) return 0f;
            float divisor = (r.rainfallDivisor > 0.0001f) ? r.rainfallDivisor : 1f;
            return r.baseScore + (temperature - r.tempMin) * r.degreeWeight + (rainfall - r.rainMin) / divisor + r.riverOrCoastBonus;
        }
    }
}
