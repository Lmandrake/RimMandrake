// Verse-free kernel of the smother-craft (RM_SmotherCraft.cs): the claim clock, the maturation gate, the dead-wood yield and
// its stack split. SelfTest/LeaningScrubFuzz.cs compiles this file alone: no Verse/RimWorld/UnityEngine.
using System;
using System.Collections.Generic;

namespace RimMandrake.LeaningScrub
{
    // Current-schema frozen claim. No historical start-only import.
    public sealed class RM_SmotherClaim
    {
        public const int DefaultDays = 120, MinimumDays = 120, MaximumDays = 600;
        public int Start = -1;
        public int Duration;
        public int ScheduledDuration;
        public long Due = -1;
        public bool Valid => Start >= 0 && Duration >= MinimumDays * RM_SmotherKernel.TicksPerDay
            && Duration <= MaximumDays * RM_SmotherKernel.TicksPerDay && ScheduledDuration > 0 && ScheduledDuration <= Duration
            && Due <= int.MaxValue && Due == (long)Start + ScheduledDuration;
        public static RM_SmotherClaim Begin(int start, float days, double proofClockScale=1)
        {
            if(float.IsNaN(days) || float.IsInfinity(days))days=DefaultDays;
            int duration=RM_SmotherKernel.ClaimTicks(Math.Max(MinimumDays,Math.Min(MaximumDays,days)));
            if(double.IsNaN(proofClockScale) || double.IsInfinity(proofClockScale) || proofClockScale<=0 || proofClockScale>1)proofClockScale=1;
            int scheduled=(int)Math.Max(1,Math.Round(duration*proofClockScale));
            return new RM_SmotherClaim {Start=start,Duration=duration,ScheduledDuration=scheduled,Due=(long)start+scheduled};
        }
        // The actual game consumer uses this decision. Rejected clocks and
        // duplicate claims invoke neither installation nor blanket consumption.
        public static bool Commit(RM_SmotherClaim claim,bool alreadyClaimed,Action<RM_SmotherClaim> install,Action consume=null)
        {
            if(alreadyClaimed || claim==null || !claim.Valid || install==null)return false;
            install(claim);
            consume?.Invoke();
            return true;
        }
        public int Remaining(long now)
        {
            if(!Valid)return int.MaxValue;
            long left=Due-now; return (int)Math.Max(int.MinValue,Math.Min(int.MaxValue,left));
        }
    }

    public static class RM_SmotherKernel
    {
        public const int TicksPerDay = 60000;
        public const int CheckInterval = 2500;

        // Claim length in ticks: the setting floored at 0.1 day, rounded, saturated below int.MaxValue / 2 so that
        // start + claim cannot wrap (a float-to-int cast of a huge value is undefined and wraps negative).
        public static int ClaimTicks(float days)
        {
            double t = Math.Round((double)(Math.Max(0.1f, days) * (float)TicksPerDay));
            if (double.IsNaN(t) || t < 1) return 1;
            return t > int.MaxValue / 2 ? int.MaxValue / 2 : (int)t;
        }

        public static bool Smothered(int startTick) { return startTick >= 0; }

        // The first StartSmother wins; a second changes nothing.
        public static int Start(int startTick, int now) { return startTick >= 0 ? startTick : now; }

        public static int TicksRemaining(int startTick, int claimTicks, int now)
        {
            return startTick >= 0 ? (int)Math.Max(int.MinValue, Math.Min(int.MaxValue, (long)startTick + claimTicks - now)) : -1;
        }

        // MapComponentTick: the pass runs only on the interval, with claims on file, and only while the feature is on.
        public static bool PassRuns(int claimCount, int tick, bool featureOn)
        {
            // The final native int tick is the last chance to honor a due
            // after the last regular interval; no shortened duration is used.
            return claimCount != 0 && featureOn && (tick % CheckInterval == 0 || tick == int.MaxValue);
        }

        public static bool Due(bool spawned, int remaining) { return spawned && remaining <= 0; }

        public static int YieldCount(int yieldCount, float growth, float yieldFactor)
        {
            return Math.Max(1, (int)Math.Round(yieldCount * Math.Max(0.3f, growth) * yieldFactor));
        }

        // Splits a yield into stacks of at most stackLimit (a limit under 1 is treated as 1: the loop must end).
        public static void Stacks(int count, int stackLimit, List<int> outSizes)
        {
            if (stackLimit < 1) stackLimit = 1;
            while (count > 0)
            {
                int n = Math.Min(count, stackLimit);
                outSizes.Add(n);
                count -= n;
            }
        }
    }
}
