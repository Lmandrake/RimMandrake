using System;

namespace RimMandrake.CreatureBehaviors
{
    // The motion of a floating creature, with no Verse and no Unity: SelfTestFloat compiles this file alone. The game side is
    // RM_Floating.cs. Time is the game tick, so a paused game stands still, and the same tick always gives the same pose.
    // Each creature's phases and period come from its own number, never from its place on the map: nothing moves in step and
    // no wave runs over a herd.
    public enum RM_FloatMedium { Air, Water, Space }

    /// <summary>Where the body is drawn, away from where the creature stands: cells east, cells north (up on the screen), degrees
    /// clockwise. rise: -1 low to 1 high, for the shadow.</summary>
    public struct RM_FloatPose { public float dx, dz, tilt, rise; }

    /// <summary>Measures for a creature drawn one cell wide: height, bob and wander in cells (each way), tilt in degrees (each
    /// way), period in seconds at normal speed, shadow as darkness 0 to 1.</summary>
    public class RM_FloatTuning
    {
        public float height, bob, wander, tilt, period, shadow;
        /// <summary>How much slower the sideways drift and the tilt are than the bob.</summary>
        public float wanderSlow, tiltSlow;
        /// <summary>The body leans the way it drifts.</summary>
        public bool leans;

        public static RM_FloatTuning Default(RM_FloatMedium m)
        {
            switch (m)
            {
                case RM_FloatMedium.Water:
                    return new RM_FloatTuning { height = 0.18f, bob = 0.06f, wander = 0.10f, tilt = 5f, period = 10f, shadow = 0.32f, wanderSlow = 1.4f, tiltSlow = 1.4f, leans = true };
                case RM_FloatMedium.Space:
                    return new RM_FloatTuning { height = 0f, bob = 0.10f, wander = 0.12f, tilt = 14f, period = 16f, shadow = 0f, wanderSlow = 1.3f, tiltSlow = 2.5f };
                default:
                    return new RM_FloatTuning { height = 0.30f, bob = 0.09f, wander = 0.07f, tilt = 2.5f, period = 7f, shadow = 0.45f, wanderSlow = 1.9f, tiltSlow = 1.6f };
            }
        }
    }

    public static class RM_FloatMotion
    {
        /// <summary>Ticks from the full height to the ground, and back.</summary>
        public const int SettleTicks = 100;

        /// <summary>A larger body moves farther and hangs higher, by the square root of its drawn size.</summary>
        public static float SizeScale(float cells) => Clamp((float)Math.Sqrt(Math.Max(0f, cells)), 0.6f, 2.2f);

        /// <summary>Seconds of one bob: longer for a large body, and 0.8 to 1.25 times that by the creature's own number.</summary>
        public static float PeriodSeconds(RM_FloatTuning t, int id, float cells)
            => t.period * Clamp((float)Math.Sqrt(Math.Max(0f, cells)), 0.8f, 2.4f) * (0.8f + 0.45f * (float)Part(id, 1));

        /// <summary>How high the body hangs without its bob. Real flight already lifts it, so the two share.</summary>
        public static float HeightNow(RM_FloatTuning t, float cells, float aloft, float flight)
            => t.height * SizeScale(cells) * Smooth(aloft) * (1f - Clamp(flight, 0f, 1f));

        /// <param name="strength">the player's dial, 1 as shipped: how far it moves, never how high it hangs</param>
        /// <param name="aloft">1 floating, 0 lying on the ground (Approach)</param>
        /// <param name="settle">0 to 1: another feature lowers the body itself; the motion quiets and the shadow tightens</param>
        /// <param name="flight">0 to 1: the game's own lift of a pawn in flight</param>
        public static RM_FloatPose Pose(RM_FloatTuning t, int id, int tick, float cells, float strength, float aloft, float settle, float flight)
        {
            RM_FloatPose p = default(RM_FloatPose);
            float s = SizeScale(cells), up = Smooth(aloft);
            if (up <= 0f) return p;
            settle = Clamp(settle, 0f, 1f);
            float move = strength * up * (1f - 0.85f * settle);
            double turns = tick / 60.0 / PeriodSeconds(t, id, cells);
            float bobSize = t.bob * s * move;
            // A body in air or water never bobs into the ground, whatever the dial says.
            if (t.height > 0f) bobSize = Math.Min(bobSize, t.height * s * up);
            float bob = bobSize * Wave(turns, Part(id, 2), Part(id, 3), 0.25);
            double side = turns / t.wanderSlow;
            p.dx = t.wander * s * move * Wave(side, Part(id, 4), Part(id, 5), 0.25);
            // A leaning body tilts with the speed of its drift, a quarter turn ahead of its place.
            p.tilt = t.tilt * move * (t.leans ? Wave(side, Part(id, 4) + 0.25, Part(id, 5) + 0.25, 0.25)
                : Wave(turns / t.tiltSlow, Part(id, 6), Part(id, 7), 0.25));
            p.dz = HeightNow(t, cells, aloft, flight) + bob;
            p.rise = Clamp((t.height > 0f ? bob / (t.height * s) : 0f) - settle, -1f, 1f);
            return p;
        }

        /// <summary>The next step of `aloft`, after some ticks.</summary>
        public static float Approach(float now, bool up, int ticks)
        {
            float step = Math.Max(0, ticks) / (float)SettleTicks;
            return up ? Math.Min(1f, now + step) : Math.Max(0f, now - step);
        }

        public static float Smooth(float a)
        {
            a = Clamp(a, 0f, 1f);
            return a * a * (3f - 2f * a);
        }

        public static bool Aloft(RM_FloatMedium m, bool dead, bool downed, bool inWater)
            => !dead && !downed && (m != RM_FloatMedium.Water || inWater);

        public static float ShadowAlpha(float basis, float rise, float aloft) => basis * (1f - 0.45f * rise) * Smooth(aloft);

        public static float ShadowWidth(float basis, float rise) => basis * (1f + 0.25f * rise);

        /// <summary>The soft disc: its darkness at r, from 0 the middle to 1 the edge.</summary>
        public static float ShadowDisc(float r)
        {
            float a = 1f - Clamp(r * r, 0f, 1f);
            return a * a * (3f - 2f * a);
        }

        /// <param name="overWater">the cell is water</param>
        /// <param name="bottomSeen">the ground under that water can be seen (shallow water)</param>
        public static bool CastsShadow(RM_FloatMedium m, bool overWater, bool bottomSeen)
            => m != RM_FloatMedium.Space && (!overWater || bottomSeen);

        // Two sines of unlike speed, so a creature's own motion does not repeat to the eye. Between -1 and 1.
        private static float Wave(double turns, double phaseA, double phaseB, double second)
            => (float)((1 - second) * Math.Sin(2 * Math.PI * (turns + phaseA)) + second * Math.Sin(2 * Math.PI * (turns * 1.618 + phaseB)));

        // 0 to 1 from the creature's number. Numbers that follow each other (a herd that arrived together) come out unlike.
        private static double Part(int id, uint salt)
        {
            uint h = unchecked((uint)id * 2654435761u + salt * 3266489917u);
            unchecked
            {
                h ^= h >> 16; h *= 2246822507u;
                h ^= h >> 13; h *= 3266489909u;
                h ^= h >> 16;
            }
            return h / 4294967296.0;
        }

        private static float Clamp(float v, float lo, float hi) => v < lo ? lo : (v > hi ? hi : v);
    }
}
