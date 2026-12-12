using System;

namespace RimMandrake.LeaningScrub
{
    // plan.md: one engine day, 250-tick pulses, .01 per pulse are initial agent tuning.
    public static class RM_HealingKernel
    {
        public const int PulseTicks = 250;

        public static int Refresh(int remaining, int duration) => Math.Max(remaining, Math.Max(0, duration));

        public static int Advance(ref int remaining, ref int carry, int delta, bool enabled, float rate)
        {
            int active = Math.Min(Math.Max(0, remaining), Math.Max(0, delta));
            remaining = Math.Max(0, remaining - active);
            if (active == 0) return 0;
            int total = carry + active;
            carry = total % PulseTicks;
            return enabled && rate > 0f ? total / PulseTicks : 0;
        }

        public static float Reduce(float severity, float amount, float floor, bool eligible, out bool remove)
        {
            remove = false;
            if (!eligible || amount <= 0f) return severity;
            float next = Math.Max(0f, severity - amount);
            remove = next <= Math.Max(0f, floor);
            return remove ? 0f : next;
        }
    }
}
