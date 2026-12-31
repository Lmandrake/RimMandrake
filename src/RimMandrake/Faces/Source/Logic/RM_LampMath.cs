// Living faces: what a machine's lamp does. Plain arithmetic, as RM_FaceMath: no Unity, no Rand, no state.
// Several "languages" say the same states in different ways, and each family of machine has its own manner, so
// the owner can look at them side by side and pick (ANSWERS.md 4).
using System;

namespace RM_Faces
{
    /// <summary>The states a machine can be in. The first 15 are the ones Droidworks names; the last three are
    /// for mechanoids.</summary>
    public enum RM_LampState
    {
        Off = 0, Standby, Waking, Calm, Attentive, Working, Talking, Pleased, Afraid, Angry, Hurt, LowPower, Bolted,
        Wiped, BrokenLamp,
        Dormant, Searching, Aiming
    }

    /// <summary>How a state is spoken. Rhythm is the default ("rhythm speaks, colour stays").</summary>
    public enum RM_LampLanguage { Rhythm = 0, Level = 1, Sweep = 2, Colour = 3, LoudMoments = 4 }

    public enum RM_LampFamily { Labour = 0, Protocol, Astromech, Battle, Heavy, Probe, Power, Primitive, Mechanoid }

    public struct RM_LampIn
    {
        public int seed;
        public RM_LampState state;
        public float tState;        // when this state began
        public bool hasTarget;      // a real target: only then may the lamp go hard and steady
        public float aimX;          // -1..1: where the target is across the lamp's room (screen right = +1)
        public int lampIndex;       // 0,1,2: which lamp of the machine
        public int lampCount;
        public bool brokenThis;     // this one lamp is the broken one
        public RM_LampFamily family;
        public RM_LampLanguage language;
    }

    public struct RM_LampPose
    {
        public float bright;        // 0 dark .. 1 the painting's own light .. up to 1.6 for a flash
        public float size;          // 1 = the record's size
        public float slide;         // -1..1 across the lamp's room
        public float white;         // 0 the lamp's own colour .. 1 white
        public float red;           // 0 .. 1 toward red (the Colour language only)
        public bool dark;           // draw the dark lens over the painted lamp
    }

    public static class RM_LampMath
    {
        const float TAU = 6.2831853f;
        static float Sin(float x) { return (float)Math.Sin(x); }
        static float Frac(float x) { return x - (float)Math.Floor(x); }
        static float C01(float x) { return RM_FaceMath.Clamp01(x); }

        /// <summary>How fast this family speaks (1 = a labour droid).</summary>
        public static float Tempo(RM_LampFamily f)
        {
            switch (f)
            {
                case RM_LampFamily.Protocol: return 1.15f;
                case RM_LampFamily.Astromech: return 1.7f;
                case RM_LampFamily.Battle: return 1.35f;
                case RM_LampFamily.Heavy: return 0.8f;
                case RM_LampFamily.Probe: return 1.0f;
                case RM_LampFamily.Power: return 0.5f;
                case RM_LampFamily.Primitive: return 0.9f;
                case RM_LampFamily.Mechanoid: return 0.42f;
                default: return 1f;
            }
        }

        /// <summary>How hard the edges of this family's light are: 0 a soft sine, 1 a square step.</summary>
        public static float Hardness(RM_LampFamily f)
        {
            switch (f)
            {
                case RM_LampFamily.Protocol: return 0.15f;
                case RM_LampFamily.Astromech: return 0.6f;
                case RM_LampFamily.Battle: return 1f;
                case RM_LampFamily.Heavy: return 0.85f;
                case RM_LampFamily.Probe: return 0.3f;
                case RM_LampFamily.Power: return 0.1f;
                case RM_LampFamily.Primitive: return 0.75f;
                case RM_LampFamily.Mechanoid: return 0f;
                default: return 0.45f;
            }
        }

        /// <summary>A wave 0..1 of the family's own shape.</summary>
        static float Wave(float phase, float hard)
        {
            float s = 0.5f + 0.5f * Sin(phase * TAU);
            if (hard <= 0f) return s;
            float edge = 0.5f - 0.5f * hard * 0.96f;         // the harder, the steeper
            float sq = C01((s - edge) / Math.Max(0.02f, 1f - 2f * edge));
            return sq;
        }

        static float Breath(float t, float period, float lo, float hi, float hard)
        {
            return lo + (hi - lo) * Wave(t / period, hard * 0.35f);
        }

        /// <summary>Uneven quick flicker: the look of a machine that thinks.</summary>
        static float Flicker(int seed, float t, float rate, float lo, float hi)
        {
            int k = (int)Math.Floor(t * rate);
            float h = RM_FaceMath.Hash01(seed, k * 7 + 3);
            return h < 0.5f ? lo + (hi - lo) * h : hi - (hi - lo) * (h - 0.5f) * 0.4f;
        }

        /// <summary>n short pulses at the start of a state, then nothing: 0..1.</summary>
        static float Pulses(float since, int n, float each)
        {
            if (since < 0f || since >= n * each) return 0f;
            float u = Frac(since / each);
            return u < 0.55f ? 1f : 0f;
        }

        public static RM_LampPose Pose(ref RM_LampIn i, float t)
        {
            var p = new RM_LampPose { size = 1f };
            float tempo = Tempo(i.family), hard = Hardness(i.family);
            bool mech = i.family == RM_LampFamily.Mechanoid;
            // A mechanoid's lamps act as one; a droid's lamps are a little out of step with each other.
            float tt = t * tempo + (mech ? 0f : i.lampIndex * 0.07f) + RM_FaceMath.Hash01(i.seed, 41) * 9f;
            float since = (t - i.tState) * tempo;
            RM_LampState s = i.state;

            // The hard steady stare needs a real target. Without one it is only attention.
            if ((s == RM_LampState.Angry || s == RM_LampState.Aiming) && !i.hasTarget)
                s = mech ? RM_LampState.Searching : RM_LampState.Attentive;

            // States that every language says alike, because they are facts and not manners.
            if (s == RM_LampState.Off) { p.dark = true; p.bright = 0f; return p; }
            if (i.brokenThis || s == RM_LampState.BrokenLamp && i.lampIndex == 0)
            {   // one lamp stutters; the others go on as if calm
                float h = RM_FaceMath.Hash01(i.seed, (int)Math.Floor(t * 9f));
                p.bright = h < 0.55f ? 0f : (h < 0.8f ? 0.35f : 1f);
                p.dark = p.bright <= 0f;
                return p;
            }
            if (s == RM_LampState.BrokenLamp) s = RM_LampState.Calm;
            if (s == RM_LampState.Wiped)
            {   // white and empty: the one state that changes colour, with no motion at all
                p.white = 1f; p.bright = 0.8f; return p;
            }

            switch (i.language)
            {
                case RM_LampLanguage.Level: Level(ref p, s, tt, since, hard); break;
                case RM_LampLanguage.Sweep: SweepLang(ref p, ref i, s, tt, since, hard); break;
                case RM_LampLanguage.Colour: ColourLang(ref p, s, tt, since, hard); break;
                case RM_LampLanguage.LoudMoments: Loud(ref p, s, tt, since, hard); break;
                default: Rhythm(ref p, ref i, s, tt, since, hard); break;
            }
            if (p.bright <= 0.02f) { p.bright = 0f; p.dark = true; }
            return p;
        }

        // ---- Rhythm: the time pattern says it; brightness only follows ---------------------------------------------
        static void Rhythm(ref RM_LampPose p, ref RM_LampIn i, RM_LampState s, float tt, float since, float hard)
        {
            switch (s)
            {
                case RM_LampState.Dormant:      // a very faint slow pulse: it can wake
                    p.bright = 0.05f + 0.20f * C01(Wave(tt / 9f, 0f) * 3f - 2f); break;
                case RM_LampState.Standby:      // one short blink, then long dark
                    p.bright = Frac(tt / 5f) < 0.07f ? 0.8f : 0f; break;
                case RM_LampState.Waking:       // flickers twice, then holds
                    p.bright = since < 0.9f ? Pulses(since, 2, 0.45f) : 1f; break;
                case RM_LampState.Calm:         // slow breathing
                    p.bright = Breath(tt, 4f, 0.3f, 0.6f, hard); break;
                case RM_LampState.Attentive:    // steady, and it slides toward who it attends to
                    p.bright = 0.95f; p.slide = i.aimX * 0.6f; break;
                case RM_LampState.Working:      // quick uneven flicker
                    p.bright = Flicker(i.seed, tt, 9f, 0.7f, 1.25f); p.size = 1.25f; break;
                case RM_LampState.Talking:      // blinks with its own syllables
                    p.bright = 0.35f + 0.85f * RM_FaceMath.TalkOpen(i.seed, tt); break;
                case RM_LampState.Pleased:      // two quick bright pulses, again and again with a rest
                    { float u = Frac(tt / 2.4f) * 2.4f; p.bright = 0.7f + 0.7f * Pulses(u, 2, 0.28f); p.size = 1f + 0.25f * Pulses(u, 2, 0.28f); break; }
                case RM_LampState.Afraid:       // fast shallow tremble
                    p.bright = 0.62f + 0.22f * Sin(tt * TAU * 8f); p.size = 0.9f; break;
                case RM_LampState.Angry:
                case RM_LampState.Aiming:       // hard and steady, a little larger: follow it to the target
                    p.bright = 1.35f; p.size = 1.3f; p.slide = i.aimX; break;
                case RM_LampState.Hurt:         // dips in jolts
                    { float h = RM_FaceMath.Hash01(i.seed, (int)Math.Floor(tt * 3.3f)); p.bright = h < 0.4f ? 0.15f : 0.9f; break; }
                case RM_LampState.LowPower:     // dim and slow, with a sag at the end of each breath
                    p.bright = Breath(tt, 8f, 0.08f, 0.38f, 0f); p.size = 0.85f; break;
                case RM_LampState.Bolted:       // steady and dull: never to be taken for the stare
                    p.bright = 0.32f; p.size = 0.8f; break;
                case RM_LampState.Searching:    // a sweep, with a short hold at each end
                    p.slide = SweepPos(tt, 2.6f); p.bright = SearchLight(p.slide); break;
                default: p.bright = 0.8f; break;
            }
        }

        /// <summary>A search is a lighthouse: bright where it looks (the ends of its sweep), nearly out as it passes the
        /// middle. A slide of a pixel cannot be seen; this can (review 001, FA1-7).</summary>
        static float SearchLight(float slide) { float a = slide < 0f ? -slide : slide; return 0.12f + 1.18f * a * a; }

        static float SweepPos(float tt, float period)
        {
            float u = Frac(tt / period);                 // 0..1: right, hold, left, hold
            float tri = u < 0.5f ? u * 2f : 2f - u * 2f;  // 0..1..0
            return (RM_FaceMath.Smooth(C01((tri - 0.1f) / 0.8f)) * 2f - 1f);
        }

        // ---- Level: no blinking at all; each state is a brightness and a size ---------------------------------------
        static void Level(ref RM_LampPose p, RM_LampState s, float tt, float since, float hard)
        {
            float b, z = 1f;
            switch (s)
            {
                case RM_LampState.Dormant: b = 0.10f; z = 0.7f; break;
                case RM_LampState.Standby: b = 0.18f; z = 0.6f; break;
                case RM_LampState.LowPower: b = 0.18f; z = 0.85f; break;
                case RM_LampState.Bolted: b = 0.30f; z = 0.8f; break;
                case RM_LampState.Hurt: b = 0.40f; z = 0.7f; break;
                case RM_LampState.Afraid: b = 0.60f; z = 0.7f; break;
                case RM_LampState.Calm: b = 0.45f; break;       // busy or idle is what a player asks of a droid first: the two stand far apart (review 013, FA13-6)
                case RM_LampState.Talking: b = 0.70f; z = 1.1f; break;
                case RM_LampState.Working: b = 1.10f; z = 1.3f; break;
                case RM_LampState.Attentive: b = 0.85f; z = 1.15f; break;
                case RM_LampState.Searching: b = 0.80f + 0.35f * Sin(tt * TAU / 2.6f); z = 1.05f + 0.15f * Sin(tt * TAU / 2.6f); break;     // a slow swell, never a step
                case RM_LampState.Pleased: b = 1.15f; z = 1.2f; break;
                case RM_LampState.Waking: b = RM_FaceMath.Lerp(0.1f, 0.9f, since / 1.5f); z = RM_FaceMath.Lerp(0.6f, 1f, since / 1.5f); break;
                case RM_LampState.Angry: case RM_LampState.Aiming: b = 1.55f; z = 1.6f; break;
                default: b = 0.7f; break;
            }
            // a change of state eases in, so that the eye catches the step
            bool stare = s == RM_LampState.Angry || s == RM_LampState.Aiming;
            p.bright = stare ? b : b * (0.96f + 0.04f * Sin(tt * TAU / 5f)); p.size = z;
        }

        // ---- Sweep: the lamp's place and its speed say it -----------------------------------------------------------
        static void SweepLang(ref RM_LampPose p, ref RM_LampIn i, RM_LampState s, float tt, float since, float hard)
        {
            p.bright = 0.9f;
            switch (s)
            {
                case RM_LampState.Dormant: p.bright = 0.12f; break;
                case RM_LampState.Standby: p.bright = 0.25f; p.slide = 0f; break;
                case RM_LampState.Waking: p.slide = SweepPos(since, 0.8f) * C01(1.6f - since); break;
                case RM_LampState.Calm: p.slide = SweepPos(tt, 7f) * 0.35f; p.bright = 0.45f; break;
                case RM_LampState.Attentive: p.slide = i.aimX * 0.8f; break;
                case RM_LampState.Working: p.slide = SweepPos(tt, 1.1f) * 0.5f; p.bright = 1.1f; p.size = 1.25f; break;
                case RM_LampState.Talking: p.slide = (RM_FaceMath.TalkOpen(i.seed, tt) - 0.4f) * 0.5f; break;
                case RM_LampState.Pleased: p.slide = Sin(tt * TAU * 1.5f) * 0.3f; p.bright = 1.1f; break;
                case RM_LampState.Afraid: p.slide = Sin(tt * TAU * 6f) * 0.25f - 0.5f * Math.Sign(i.aimX); p.bright = 0.55f; p.size = 0.8f; break;
                case RM_LampState.Hurt: p.slide = (RM_FaceMath.Hash01(i.seed, (int)Math.Floor(tt * 4f)) - 0.5f) * 1.2f; p.bright = 0.6f; break;
                case RM_LampState.LowPower: p.slide = SweepPos(tt, 14f) * 0.2f; p.bright = 0.3f; break;
                case RM_LampState.Bolted: p.slide = 0f; p.bright = 0.35f; break;
                case RM_LampState.Searching: p.slide = SweepPos(tt, 2.2f); p.bright = SearchLight(p.slide); break;
                case RM_LampState.Angry: case RM_LampState.Aiming: p.slide = i.aimX; p.bright = 1.35f; p.size = 1.3f; break;
            }
        }

        // ---- Colour: the hue says it; the rhythm stays calm ---------------------------------------------------------
        static void ColourLang(ref RM_LampPose p, RM_LampState s, float tt, float since, float hard)
        {
            p.bright = Breath(tt, 4f, 0.7f, 0.9f, 0f);
            switch (s)
            {
                case RM_LampState.Calm: p.bright = Breath(tt, 4f, 0.4f, 0.55f, 0f); break;
                case RM_LampState.Dormant: p.bright = 0.12f; break;
                case RM_LampState.Standby: p.bright = 0.15f; p.size = 0.7f; break;
                case RM_LampState.Waking: p.white = C01(1f - since / 1.2f); p.bright = 1.1f; break;
                case RM_LampState.Attentive: p.white = 0.25f; p.bright = 1f; break;
                case RM_LampState.Working: p.white = 0.12f + 0.12f * Sin(tt * TAU * 2f); p.bright = 1.1f; p.size = 1.25f; break;
                case RM_LampState.Talking: p.white = 0.35f * RM_FaceMath.TalkOpen(1, tt); break;
                case RM_LampState.Pleased: p.white = 0.45f; p.bright = 1.15f; break;
                case RM_LampState.Afraid: p.white = 0.7f; p.bright = 0.6f; break;
                case RM_LampState.Hurt: p.red = 0.5f; p.bright = 0.5f; break;
                case RM_LampState.LowPower: p.red = 0.3f; p.bright = 0.25f; break;
                case RM_LampState.Bolted: p.bright = 0.38f; break;
                case RM_LampState.Searching: p.white = 0.35f + 0.35f * Sin(tt * TAU / 2.6f); p.bright = 0.75f + 0.35f * Sin(tt * TAU / 2.6f); break;
                case RM_LampState.Angry: case RM_LampState.Aiming: p.red = 1f; p.bright = 1.4f; p.size = 1.25f; break;
            }
        }

        // ---- Loud moments: quiet and steady almost always; only a change shouts -------------------------------------
        static void Loud(ref RM_LampPose p, RM_LampState s, float tt, float since, float hard)
        {
            float flash = C01(1f - since / 0.5f);            // every change of state begins with one flash
            float b;
            switch (s)
            {
                case RM_LampState.Dormant: b = 0.1f; flash = 0f; break;
                case RM_LampState.Standby: b = 0.2f; flash *= 0.3f; break;
                case RM_LampState.LowPower: b = 0.2f; p.size = 0.7f; flash *= 0.3f; break;
                case RM_LampState.Bolted: b = 0.35f; flash = 0f; break;
                case RM_LampState.Waking: b = 0.8f; flash = Pulses(since, 3, 0.3f); break;
                case RM_LampState.Hurt: b = 0.42f; p.size = 0.9f; flash = Pulses(Frac(since / 2.2f) * 2.2f, 3, 0.18f); break;
                case RM_LampState.Pleased: b = 0.8f; flash = Pulses(since, 2, 0.3f); break;
                case RM_LampState.Angry: case RM_LampState.Aiming: b = 1.3f; p.size = 1.3f; break;
                case RM_LampState.Working: b = 1.1f - 0.6f * Pulses(Frac(tt / 1.3f) * 1.3f, 1, 0.16f); p.size = 1.2f; break;   // a tick
                case RM_LampState.Searching: p.slide = SweepPos(tt, 3.2f); b = SearchLight(p.slide); break;
                case RM_LampState.Afraid: b = 0.5f; p.size = 0.8f; break;
                case RM_LampState.Calm: b = 0.48f; break;
                default: b = 0.75f; break;
            }
            p.bright = b + 0.6f * flash; p.size *= 1f + 0.3f * flash;
        }
    }
}
