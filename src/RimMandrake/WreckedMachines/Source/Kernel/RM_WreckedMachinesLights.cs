// Verse-free kernel of the lights (0.2.0 bar "Lights tell the story") and of the wealth rule (bar "A relic brings no raids").
// His words, 2026-11-30: "Lights should turn on when power is connected not as part of permanent art"; "it would be very cool if
// the light flickered and erratically shone in the kludged and held solid in the refurbished with occasional pulses of power from
// within"; "The smelter's lights don't come from bulbs... It's the presence of (or malfunctioning levels of) flame and smoke
// within." His pick of 2026-12-01: "Row 2: gutter and surge". The numbers are that row's (art_smelter_lights_2026-11-30.md).
//
// Everything here is a pure function of (level, state, time, seed, channel): nothing is saved, nothing ticks. RM_Lights.cs draws
// with it; SelfTest/LightsCheck.cs checks it offline. Keep it free of Verse/RimWorld/UnityEngine.
using System;

namespace RimMandrake.WreckedMachines
{
    public static class RM_WreckedMachinesLights
    {
        /// <summary>What the machine is doing: no power (or a wreck, or broken down); powered and waiting; powered and at work.</summary>
        public const int Dark = 0, Idle = 1, Working = 2;

        /// <summary>How a light moves: Gutter (Kludged), Surge (Refurbished), Steady (the Original).</summary>
        public const int Gutter = 0, Surge = 1, Steady = 2;

        /// <summary>A fire that waits burns at this part of its working strength (a lamp does not dim when idle).</summary>
        public const float IdleFire = 0.45f;

        // Gutter (Kludged): the level drifts between 0.1 and 1.0 every 2.2 s; noise 5 Hz, amplitude 0.15; drop-outs about one in
        // 4 s, 0.5 to 1.5 s long, to 0..0.12; flares about one in 8 s, 0.2 to 0.5 s, to 1.0..1.3. Each channel goes its own way.
        public const float GutterLo = 0.1f, GutterHi = 1.0f, GutterDrift = 2.2f, GutterNoiseHz = 5f, GutterNoiseAmp = 0.15f;
        public const float DropWindow = 4f, DropMin = 0.5f, DropMax = 1.5f, DropChance = 0.75f, DropTo = 0.12f;
        public const float FlareWindow = 8f, FlareMin = 0.2f, FlareMax = 0.5f, FlareTo = 1.3f;
        // Surge (Refurbished): hold 0.8; every 4 to 6 s a swell, 0.5 s up and 0.8 s down, to 2.0. One power source: all channels together.
        public const float SurgeHold = 0.8f, SurgeWindow = 5f, SurgeJitter = 1f, SurgeRise = 0.5f, SurgeFall = 0.8f, SurgePeak = 2.0f;

        /// <summary>The style a level moves by, unless its def names another.</summary>
        public static int StyleOf(int level)
        {
            return level == RM_WreckedMachinesKernel.Kludged ? Gutter : level == RM_WreckedMachinesKernel.Refurbished ? Surge : Steady;
        }

        /// <summary>The rule of bar 8: a wreck never lights; no power, a switch off or a breakdown is dark; with power the machine
        /// is lit, and it is Working when it has a process running (a machine with no process comp works whenever it is powered).</summary>
        public static int State(int level, bool enabled, bool powered, bool brokenDown, bool hasProcess, bool processRunning)
        {
            if (!enabled || level <= RM_WreckedMachinesKernel.Wrecked || !powered || brokenDown) return Dark;
            return !hasProcess || processRunning ? Working : Idle;
        }

        /// <summary>Strength of one channel at time t (seconds). About 1 is the working picture; above 1 is a bloom; 0 is dark.
        /// `fire` channels dim to IdleFire when the machine waits; lamp channels do not.</summary>
        public static float Strength(int style, int state, double t, int seed, int channel, bool fire)
        {
            if (state == Dark) return 0f;
            float s;
            switch (style)
            {
                case Gutter: s = GutterAt(t, Mix(seed, channel)); break;
                case Surge: s = SurgeAt(t, seed); break;
                default: s = 1f; break;
            }
            if (state == Idle && fire) s *= IdleFire;
            return s < 0f ? 0f : s > 2f ? 2f : s;
        }

        private static float GutterAt(double t, int seed)
        {
            // drifting level: smooth between hashed knots
            double k = t / GutterDrift;
            long k0 = (long)Math.Floor(k);
            float f = (float)(k - k0);
            f = f * f * (3f - 2f * f);
            float a = GutterLo + (GutterHi - GutterLo) * Hash(seed, k0, 1);
            float b = GutterLo + (GutterHi - GutterLo) * Hash(seed, k0 + 1, 1);
            float s = a + (b - a) * f;
            // noise
            double w = 2 * Math.PI * GutterNoiseHz * t;
            float p0 = Hash(seed, 0, 2) * 6.2832f, p1 = Hash(seed, 0, 3) * 6.2832f, p2 = Hash(seed, 0, 4) * 6.2832f;
            s += GutterNoiseAmp * (float)(Math.Sin(w + p0) + 0.6 * Math.Sin(1.73 * w + p1) + 0.4 * Math.Sin(0.47 * w + p2)) / 2f;
            if (s < 0f) s = 0f;
            if (s > 1f) s = 1f;
            // flares, then drop-outs (a drop-out wins)
            long fw = (long)Math.Floor(t / FlareWindow);
            float flen = FlareMin + (FlareMax - FlareMin) * Hash(seed, fw, 5);
            float fat = Hash(seed, fw, 6) * (FlareWindow - flen);
            double ft = t - fw * (double)FlareWindow;
            if (ft >= fat && ft < fat + flen) s = 1f + (FlareTo - 1f) * Hash(seed, fw, 7);
            long dw = (long)Math.Floor(t / DropWindow);
            if (Hash(seed, dw, 8) < DropChance)
            {
                float dlen = DropMin + (DropMax - DropMin) * Hash(seed, dw, 9);
                float dat = Hash(seed, dw, 10) * (DropWindow - dlen);
                double dt = t - dw * (double)DropWindow;
                if (dt >= dat && dt < dat + dlen) s = DropTo * Hash(seed, dw, 11);
            }
            return s;
        }

        private static float SurgeAt(double t, int seed)
        {
            long w = (long)Math.Floor(t / SurgeWindow);
            float at = Hash(seed, w, 12) * SurgeJitter;
            double x = t - w * (double)SurgeWindow - at;
            float s = SurgeHold;
            if (x >= 0 && x < SurgeRise)
            {
                double q = Math.Sin(0.5 * Math.PI * x / SurgeRise);
                s += (SurgePeak - SurgeHold) * (float)(q * q);
            }
            else if (x >= SurgeRise && x < SurgeRise + SurgeFall)
            {
                double q = Math.Cos(0.5 * Math.PI * (x - SurgeRise) / SurgeFall);
                s += (SurgePeak - SurgeHold) * (float)(q * q);
            }
            return s;
        }

        private static int Mix(int seed, int channel)
        {
            unchecked { return seed * 486187739 + channel * 16777619 + 0x5bd1e995; }
        }

        /// <summary>A hash of (seed, n, salt) in [0, 1).</summary>
        public static float Hash(int seed, long n, int salt)
        {
            unchecked
            {
                ulong h = (ulong)seed * 0x9E3779B97F4A7C15UL ^ (ulong)n * 0xC2B2AE3D27D4EB4FUL ^ (ulong)salt * 0x165667B19E3779F9UL;
                h ^= h >> 33; h *= 0xFF51AFD7ED558CCDUL; h ^= h >> 33; h *= 0xC4CEB9FE1A85EC53UL; h ^= h >> 33;
                return (h >> 40) / 16777216f;
            }
        }

        // ── A lamp on a flipped picture. ──

        /// <summary>A rotatable machine that faces west with no lamps authored for the west borrows the east ones; when its west
        /// picture is the east one flipped, the borrowed lamps are flipped with it.</summary>
        public static bool MirrorsSpots(bool facingWest, bool westAuthored, bool westFlipped) => facingWest && !westAuthored && westFlipped;

        /// <summary>A spot's place across the picture (0..1), on the flipped picture when mirrored.</summary>
        public static float SpotX(float x, bool mirrored) => mirrored ? 1f - x : x;

        /// <summary>A spot's turn in degrees, on the flipped picture when mirrored.</summary>
        public static float SpotAngle(float angle, bool mirrored) => mirrored ? -angle : angle;

        // ── The wealth rule (bar "A relic brings no raids"). ──

        /// <summary>A machine of a line at Wrecked, Kludged or Refurbished is a relic: its value is left out of the colony wealth
        /// that raids are sized by. The Original counts as the base game counts it. The switch off: everything counts.</summary>
        public static bool OutOfWealth(bool switchOn, bool ofALine, int level)
        {
            return switchOn && ofALine && level >= RM_WreckedMachinesKernel.Wrecked && level <= RM_WreckedMachinesKernel.Refurbished;
        }
    }
}
