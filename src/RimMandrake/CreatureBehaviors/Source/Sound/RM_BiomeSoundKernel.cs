using System;
using System.Collections.Generic;

namespace RimMandrake.CreatureBehaviors
{
    // The numbers of a biome's sound (design/specs/2026-12-31-sources-and-acoustics/boundary.md). This file names no game type:
    // selftest_biome_sound.py compiles it alone. Distances are in cells, times in seconds of the listener, gains are factors of loudness.

    /// <summary>How a place changes a sound with distance. The data of a biome (RM_BiomeAcoustics) fills it.</summary>
    public struct RM_AcousticNumbers
    {
        public float farDistance;      // here the far form is complete
        public float farLowPass;       // Hz: the tones above it are gone at the far distance
        public float lossPerDoubling;  // dB
        public float lossStart;        // cells outside the picture until the first loss counts as one doubling
        public float echo;             // 0 to 1 at the far distance
        public float ring;             // 0 to 1 at the far distance
    }

    /// <summary>What happens to one sound: this is what the filter sets on its voice.</summary>
    public struct RM_SoundForm
    {
        public bool far;
        public float gain, lowPass, echo, ring;
        public override string ToString() => (far ? "far" : "near") + " gain " + gain.ToString("0.000") + " tones to " + lowPass.ToString("0")
            + " Hz echo " + echo.ToString("0.00") + " ring " + ring.ToString("0.00");
    }

    public static class RM_BiomeSoundKernel
    {
        public const float AllTones = 20000f;
        private const float SoftestGain = 0.008f;      // -42 dB: under the wind and the crown nobody hears it
        private const float NearerMoreOften = 30f;     // cells: at this distance a beast is chosen half as often as one in the picture

        /// <summary>Cells from the place to the nearest edge of the picture; 0 inside it.</summary>
        public static float OutsideBy(float x, float z, float minX, float minZ, float maxX, float maxZ)
        {
            float dx = Math.Max(0f, Math.Max(minX - x, x - maxX)), dz = Math.Max(0f, Math.Max(minZ - z, z - maxZ));
            return (float)Math.Sqrt(dx * dx + dz * dz);
        }

        /// <param name="carry">how far the voice carries: 1 a common beast, 3 a giant</param>
        /// <param name="strength">the acoustics slider of Mod Settings, for tones, echo and ring; the loss by distance stays</param>
        public static RM_SoundForm Form(float outside, float carry, RM_AcousticNumbers place, float strength = 1f)
        {
            RM_SoundForm f = new RM_SoundForm { gain = 1f, lowPass = AllTones };
            if (outside <= 0f) return f;
            f.far = true;
            // the first cells outside the picture count most, so that a beast just out of sight sounds out of sight
            float t = (float)Math.Pow(Clamp01(outside / Math.Max(1f, place.farDistance)), 0.6) * Math.Max(0f, strength);
            f.lowPass = (float)(AllTones * Math.Pow(place.farLowPass / AllTones, t));
            f.echo = Clamp01(place.echo * t);
            f.ring = Clamp01(place.ring * t);
            double doublings = Math.Log(1.0 + outside / Math.Max(0.1f, carry) / Math.Max(1f, place.lossStart), 2.0);
            f.gain = (float)Math.Pow(10.0, -place.lossPerDoubling * doublings / 20.0);
            return f;
        }

        public static bool TooSoft(float gain) => gain < SoftestGain;

        /// <summary>The engine plays a sound at near / distance beyond its near field, so this near field gives the wanted loudness here
        /// and goes on following the camera.</summary>
        public static float NearFieldFor(float gain, float distance) => Math.Max(0.01f, gain * distance);

        /// <summary>Seconds between two calls of one kind. Sixteen animals call four times as often as one, not sixteen times.</summary>
        public static float KindInterval(float meanSecondsOfOne, int animals, float hourWeight)
        {
            if (animals <= 0 || hourWeight <= 0f) return float.PositiveInfinity;
            return meanSecondsOfOne / ((float)Math.Sqrt(animals) * hourWeight);
        }

        /// <summary>Which of the callers, by how far each stands outside the picture. -1 when there is none.</summary>
        public static int Choose(List<float> outside, double random01)
        {
            double sum = 0;
            for (int i = 0; i < outside.Count; i++) sum += Weight(outside[i]);
            double at = random01 * sum;
            for (int i = 0; i < outside.Count; i++)
            {
                at -= Weight(outside[i]);
                if (at <= 0) return i;
            }
            return outside.Count - 1;
        }

        private static double Weight(float outside) => 1.0 / (1.0 + outside / NearerMoreOften);
        private static float Clamp01(float v) => v < 0f ? 0f : v > 1f ? 1f : v;
    }

    /// <summary>The calls that a place bears: so many in a minute, never two at once.</summary>
    public class RM_CallPace
    {
        public const float Gap = 0.35f;
        private const float AlarmGap = 1.7f;
        private readonly float perSecond, most;
        private float held, at = -1f, lastCall = -99f, lastAlarm = -99f;

        public RM_CallPace(float callsPerMinute)
        {
            perSecond = callsPerMinute / 60f;
            most = Math.Max(2f, callsPerMinute / 8f);
            held = most;
        }

        public bool Take(float now, bool alarm)
        {
            if (now < at) { lastCall = lastAlarm = now - 99f; at = now; }     // a new game: the clock of the last one is over
            if (at >= 0f) held = Math.Min(most, held + (now - at) * perSecond);
            at = now;
            if (alarm)
            {
                if (now - lastAlarm < AlarmGap) return false;
                lastAlarm = lastCall = now;
                held = Math.Max(-1f, held - 1f);
                return true;
            }
            if (held < 1f || now - lastCall < Gap) return false;
            lastCall = now;
            held -= 1f;
            return true;
        }
    }

    /// <summary>How much of one kind of ground stands near the camera, from cells looked at one by one.</summary>
    public struct RM_GroundCount
    {
        private readonly float reach;
        private float all, hit, best;

        public RM_GroundCount(float reach) { this.reach = reach; all = hit = best = 0f; }

        public void Look(float distance, bool match)
        {
            float w = 1f - distance / reach;
            if (w <= 0f) return;
            all += w;
            if (!match) return;
            hit += w;
            if (w > best) best = w;
        }

        /// <summary>0 to 1: the part of the ground near the camera that is this ground, near cells counting more.</summary>
        public float Share => all <= 0f ? 0f : hit / all;

        /// <summary>0 to 1: how near the nearest such cell is. A puddle is less than half as loud as a water that fills a third of the view.</summary>
        public float Nearness => best * (0.4f + 0.6f * Math.Min(1f, Share * 3f));
    }
}
