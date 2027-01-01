using System.Collections.Generic;
using System.Globalization;
using System.Text;
using UnityEngine;
using Verse;

namespace RimMandrake.CreatureBehaviors
{
    /// <summary>What was played, from whom, and in which form: the evidence of a live test and the source of a recording for the
    /// ear (src/RimMandrake/Utils/sound/call_log.py). Off in play. A test starts and reads it by jawa/static_call.</summary>
    public static class RM_BiomeSoundLog
    {
        public static bool on;
        private const int AtMost = 20000;
        private static readonly List<string> lines = new List<string>();
        private static int read;
        /// <summary>What the next sound is, when a voice of ours starts it.</summary>
        internal static string kind, who;

        // What the engine gave out for a voice after its filters: read from the voice itself, so it is also true in a game with no
        // sound device. The engine applies the distance after this point, so it is not in it. One line "heard" when the voice has ended.
        private class Ear
        {
            public AudioSource source; public AudioClip clip; public string who, def; public float until;
            public float loudest; public double power, rise; public int windows;
        }
        private static readonly List<Ear> ears = new List<Ear>();
        private static readonly float[] window = new float[2048];

        public static string Start()
        {
            lines.Clear();
            ears.Clear();
            read = 0;
            on = true;
            return "log on";
        }

        public static string Stop() { on = false; return lines.Count + " lines"; }

        /// <summary>The lines since the last read, one JSON object each.</summary>
        public static string Read()
        {
            StringBuilder b = new StringBuilder();
            for (; read < lines.Count; read++) b.Append(lines[read]).Append('\n');
            return b.ToString();
        }

        /// <summary>How many loops of the biome's own bed play now.</summary>
        public static string Beds()
        {
            int n = 0;
            List<SoundDef> beds = Find.CurrentMap?.Biome?.soundsAmbient;
            if (beds != null) foreach (Verse.Sound.Sustainer s in Find.SoundRoot.sustainerManager.AllSustainers) if (!s.Ended && beds.Contains(s.def)) n++;
            return n.ToString();
        }

        internal static void Sound(SoundDef def, AudioSource s, float near, float outside, RM_SoundForm f, bool voice)
        {
            if (!on || lines.Count >= AtMost) return;
            if (ears.Count < 24) ears.Add(new Ear { source = s, clip = s.clip, who = who ?? "", def = def.defName, until = Time.realtimeSinceStartup + 20f });
            Vector3 at = s.transform.position, ear = Find.Camera.transform.position;
            lines.Add("{\"t\":" + N(Time.realtimeSinceStartup) + ",\"tick\":" + Find.TickManager.TicksGame + ",\"kind\":\"" + (kind ?? (voice ? "carried" : "other"))
                + "\",\"def\":\"" + def.defName + "\",\"who\":\"" + (who ?? "") + "\",\"clip\":\"" + (s.clip == null ? "" : s.clip.name.Replace("\\", "/")) + "\",\"x\":" + N(at.x) + ",\"z\":" + N(at.z)
                + ",\"camx\":" + N(ear.x) + ",\"camy\":" + N(ear.y) + ",\"camz\":" + N(ear.z) + ",\"outside\":" + N(outside) + ",\"far\":" + (f.far ? "true" : "false")
                + ",\"gain\":" + N(f.gain) + ",\"tones\":" + N(f.lowPass) + ",\"echo\":" + N(f.echo) + ",\"ring\":" + N(f.ring)
                + ",\"near\":" + N(near) + ",\"volume\":" + N(s.volume) + ",\"pitch\":" + N(s.pitch) + ",\"length\":" + N(s.clip == null ? 0f : s.clip.length) + "}");
        }

        /// <summary>Each frame while the log is on.</summary>
        internal static void Listen()
        {
            for (int i = ears.Count - 1; i >= 0; i--)
            {
                Ear e = ears[i];
                bool gone = e.source == null || !e.source.isPlaying || e.source.clip != e.clip || Time.realtimeSinceStartup > e.until;
                if (!gone)
                {
                    double power = 0, rise = 0;
                    for (int channel = 0; channel < 2; channel++)
                    {
                        e.source.GetOutputData(window, channel);
                        for (int j = 1; j < window.Length; j++)
                        {
                            power += window[j] * window[j];
                            rise += (window[j] - window[j - 1]) * (double)(window[j] - window[j - 1]);
                        }
                    }
                    e.power += power;
                    e.rise += rise;
                    e.windows++;
                    e.loudest = Mathf.Max(e.loudest, Mathf.Sqrt((float)(power / (2 * window.Length))));
                    continue;
                }
                ears.RemoveAt(i);
                if (lines.Count >= AtMost) continue;
                // the middle of the tones: of a pure tone, its own frequency
                double middle = e.power <= 0 ? 0 : System.Math.Asin(System.Math.Min(1.0, System.Math.Sqrt(e.rise / e.power) / 2)) * AudioSettings.outputSampleRate / System.Math.PI;
                lines.Add("{\"t\":" + N(Time.realtimeSinceStartup) + ",\"tick\":" + Find.TickManager.TicksGame + ",\"kind\":\"heard\",\"def\":\"" + e.def + "\",\"who\":\"" + e.who
                    + "\",\"loudest\":" + N(e.loudest * 1000f) + ",\"middle\":" + N((float)middle) + ",\"windows\":" + e.windows + "}");
            }
        }

        internal static void Loop(SoundDef def, float loudness, float wind, float nearness, float lowPass)
        {
            if (!on || lines.Count >= AtMost) return;
            lines.Add("{\"t\":" + N(Time.realtimeSinceStartup) + ",\"tick\":" + Find.TickManager.TicksGame + ",\"kind\":\"loop\",\"def\":\"" + def.defName
                + "\",\"loudness\":" + N(loudness) + ",\"wind\":" + N(wind) + ",\"nearness\":" + N(nearness) + ",\"tones\":" + N(lowPass) + "}");
        }

        /// <summary>A loop that has a place on the map (a swimmer under the sand), a few times a second.</summary>
        internal static void Moving(SoundDef def, AudioSource s, float near, float tones, float ring)
        {
            if (!on || lines.Count >= AtMost || !s.isPlaying) return;
            Vector3 at = s.transform.position, ear = Find.Camera.transform.position;
            lines.Add("{\"t\":" + N(Time.realtimeSinceStartup) + ",\"tick\":" + Find.TickManager.TicksGame + ",\"kind\":\"moving\",\"def\":\"" + def.defName + "\",\"voice\":" + s.GetInstanceID()
                + ",\"clip\":\"" + (s.clip == null ? "" : s.clip.name.Replace("\\", "/")) + "\",\"x\":" + N(at.x) + ",\"z\":" + N(at.z) + ",\"camx\":" + N(ear.x) + ",\"camy\":" + N(ear.y) + ",\"camz\":" + N(ear.z)
                + ",\"near\":" + N(near) + ",\"volume\":" + N(s.volume) + ",\"pitch\":" + N(s.pitch) + ",\"tones\":" + N(tones) + ",\"ring\":" + N(ring) + "}");
        }

        internal static void Note(string what, string text)
        {
            if (on && lines.Count < AtMost)
                lines.Add("{\"t\":" + N(Time.realtimeSinceStartup) + ",\"tick\":" + Find.TickManager.TicksGame + ",\"kind\":\"" + what + "\",\"who\":\"" + text + "\"}");
        }

        private static string N(float v) => v.ToString("0.####", CultureInfo.InvariantCulture);
    }
}
