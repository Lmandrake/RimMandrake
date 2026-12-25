using System;
namespace RimMandrake.CreatureBehaviors
{
    /// <summary>
    /// STILLSAND_SAND_SWIM_KIT_1, the decision half of RM_CompSandSwim.Evaluate, extracted so the offline fuzz
    /// (Source/SelfTestFuzz, Utils/selftest_creaturebehaviors_fuzz.py) compiles this exact file. System only.
    /// The comp supplies the live facts and effects through IRM_SwimEnv (a private struct, so no allocation);
    /// the order of every read and effect below is the order Evaluate always had, including that the storm
    /// roll and the melee-threat read happen only when reached.
    /// </summary>
    public interface IRM_SwimEnv
    {
        int Now { get; }
        int SurfacedUntil { get; }
        bool Submerged { get; }
        bool DroidImmunity { get; }
        float StrikeRange { get; }
        bool OnSwimTerrain();
        /// <summary>The current melee/hunt target. False when there is none. distSq is the horizontal squared
        /// distance from the swimmer.</summary>
        bool TryGetTarget(out bool isPawn, out bool hasWater, out int distSq);
        /// <summary>True when the weather's sense chance is below 1 and the roll failed (evaluated lazily).</summary>
        bool StormBlindsStrike();
        bool MeleeThreat();
        void EndJob();
        void Surface(bool breach);
        void Submerge();
    }

    public static class RM_SandSwimKernel
    {
        /// <summary>A swimmer of the new fight kinds strikes only inside an act, and an act begins only under the sand. One that
        /// stands off its swim ground with no act running has neither, and strikes like an animal that walks.</summary>
        public static bool FightsAsWalker(bool actRunning, bool submerged, bool onSwimGround)
        {
            return !actRunning && !submerged && !onSwimGround;
        }

        public static void Evaluate<TE>(ref TE env) where TE : struct, IRM_SwimEnv
        {
            bool onSwim = env.OnSwimTerrain();
            bool submerged = env.Submerged;

            if (!onSwim)
            {
                env.Surface(submerged); // reached hard ground: breaches out onto it
                return;
            }

            bool hasTarget = env.TryGetTarget(out bool isPawn, out bool hasWater, out int distSq);
            if (submerged && hasTarget && isPawn && env.DroidImmunity && !hasWater)
            {
                // nothing under the sand senses a pawn with no water in it: drop the attack rather than surface
                env.EndJob();
                hasTarget = false;
            }

            if (submerged && hasTarget && env.StormBlindsStrike())
            {
                env.EndJob();
                hasTarget = false;
            }

            if (hasTarget)
            {
                float range = env.StrikeRange;
                if (distSq <= range * range)
                {
                    env.Surface(submerged); // the strike
                    return;
                }
            }

            if (env.MeleeThreat())
            {
                env.Surface(submerged); // in melee: never fights from under the sand
                return;
            }

            if (env.Now < env.SurfacedUntil)
            {
                return; // just breached - stays up
            }

            env.Submerge();
        }

        /// <summary>The tick until which a swimmer that just breached stays surfaced.</summary>
        public static int BreachUntil(int now, int surfacedTicks)
        {
            return now + surfacedTicks;
        }

        /// <summary>Body size at and above which the trough is two cells wide on each flank.</summary>
        public const float WideTroughBodySize = 2.5f;

        /// <summary>
        /// The wake trough beside a submerged swimmer's path (STILLSAND_SAND_SWIM_REMAINDER_1 §1):
        /// cell offsets from the cell it just entered, lateral to the step (dx, dz) it took. The
        /// path cell itself is not included (the track grid's cell-entry postfix records it).
        /// Under 0.5 body size there is no trough; 0.5 up to WideTroughBodySize gives one cell on
        /// each flank; at and above it, two. A zero step gives none. Diagonal steps use the
        /// perpendicular diagonal, so the trough stays a straight band either side of the path.
        /// Returns the number of (x, z) pairs written into <paramref name="xs"/>/<paramref name="zs"/>.
        /// </summary>
        public static int WakeTroughOffsets(int dx, int dz, float bodySize, int[] xs, int[] zs)
        {
            int sx = Math.Sign(dx), sz = Math.Sign(dz);
            if ((sx == 0 && sz == 0) || bodySize < 0.5f) return 0;
            int reach = bodySize >= WideTroughBodySize ? 2 : 1;
            int lx = -sz, lz = sx;   // perpendicular to the step
            int n = 0;
            for (int k = 1; k <= reach && n + 1 < xs.Length && n + 1 < zs.Length; k++)
            {
                xs[n] = lx * k; zs[n] = lz * k; n++;
                xs[n] = -lx * k; zs[n] = -lz * k; n++;
            }
            return n;
        }

        // ════════════════════════════════════════════════════════════════════
        // SAND_SWIMMING (Stillsand 0.2.0): the stage of a swimmer as one value, and the arithmetic of its attack.
        // Pure: the stage table of concept/SAND_SWIMMING.md is tested with no game.
        // ════════════════════════════════════════════════════════════════════

        /// <summary>
        /// What a swimmer shows now. act: the attack act in progress (RM_SwimAct as int: 0 none, 1 still, 2 ring,
        /// 3 dome, 4 air, 5 hold, 6 sink). An act decides alone; with none, a surfaced body is Out, a body under the
        /// sand is Deep while it rests (deepUntil) or stands, Committed with a target inside commitRange, Showing
        /// with a target farther off, else Cruising.
        /// </summary>
        public static RM_SwimStage Stage(int act, bool submerged, bool moving, bool hasTarget, int targetDistSq,
            float commitRange, int now, int deepUntil)
        {
            switch (act)
            {
                case 1: return RM_SwimStage.Still;
                case 2: return RM_SwimStage.Still;      // the ring rises round the victim: the body shows nothing yet
                case 3: return RM_SwimStage.Breach;
                case 4: return RM_SwimStage.Out;
                case 5: return RM_SwimStage.Out;
                case 6: return RM_SwimStage.GoingUnder;
            }
            if (!submerged) return RM_SwimStage.Out;
            if (now < deepUntil || !moving) return RM_SwimStage.Deep;
            if (hasTarget) return targetDistSq <= commitRange * commitRange ? RM_SwimStage.Committed : RM_SwimStage.Showing;
            return RM_SwimStage.Cruising;
        }

        /// <summary>Height of a leaping body above the sand, in cells, at t in 0..1: a parabola, 0 at both ends.</summary>
        public static float LeapHeight(float t, float peak)
        {
            if (t <= 0f || t >= 1f) return 0f;
            return peak * 4f * t * (1f - t);
        }

        /// <summary>Where along a leap (0..1) the body passes closest to its aim: the moment of the strike.
        /// fromToAim and fromToEnd are lengths in cells. Kept inside 0.15..0.85 so the strike is never at lift-off or landing.</summary>
        public static float StrikeAt(float fromToAim, float fromToEnd)
        {
            if (fromToEnd <= 0.001f) return 0.5f;
            float t = fromToAim / fromToEnd;
            return t < 0.15f ? 0.15f : t > 0.85f ? 0.85f : t;
        }

        /// <summary>The drum's limp (drazzik): two beats beatGap apart, then rest, period ticks in all. True on a beat tick.</summary>
        public static bool DrumBeat(int phaseTick, int period, int beatGap)
        {
            if (period <= 0) return false;
            int k = ((phaseTick % period) + period) % period;
            return k == 0 || k == beatGap;
        }

        /// <summary>How far a waist-deep body has sunk, 0 (as high as it stands in its hole) to 1 (gone), from the ticks
        /// since it began to rise and the ticks left before it is under.</summary>
        public static float SinkFraction(int sinceRise, int riseTicks, int untilUnder, int sinkTicks)
        {
            float up = riseTicks <= 0 ? 1f : sinceRise / (float)riseTicks;
            if (up < 0f) up = 0f; else if (up > 1f) up = 1f;
            float down = sinkTicks <= 0 ? 0f : 1f - untilUnder / (float)sinkTicks;
            if (down < 0f) down = 0f; else if (down > 1f) down = 1f;
            float gone = 1f - up;
            return gone > down ? gone : down;
        }
    }

    /// <summary>What the player can read of a swimmer (concept/SAND_SWIMMING.md, "The stages, common to all").</summary>
    public enum RM_SwimStage { Deep, Cruising, Showing, Committed, Still, Breach, Out, GoingUnder }

    /// <summary>How a swimmer fights. Surface: as before 0.2.0 (it breaches and walks). WaistDeep: it stays in its hole
    /// and holds. Leaps: out and under again, over the victim. OneArc: the same, once, for the very big.</summary>
    public enum RM_SwimFight { Surface, WaistDeep, Leaps, OneArc }

    /// <summary>The warning before the breach. Still: the sign stops dead and the sand lies smooth. Arrive: the part
    /// that shows comes all the way in.</summary>
    public enum RM_SwimWarning { None, Still, Arrive }
}
