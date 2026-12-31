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

        public static string Start()
        {
            lines.Clear();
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

        internal static void Sound(SoundDef def, AudioSource s, float outside, RM_SoundForm f, bool voice)
        {
            if (!on || lines.Count >= AtMost) return;
            Vector3 at = s.transform.position, ear = Find.Camera.transform.position;
            lines.Add("{\"t\":" + N(Time.realtimeSinceStartup) + ",\"tick\":" + Find.TickManager.TicksGame + ",\"kind\":\"" + (kind ?? (voice ? "carried" : "other"))
                + "\",\"def\":\"" + def.defName + "\",\"who\":\"" + (who ?? "") + "\",\"clip\":\"" + (s.clip == null ? "" : s.clip.name.Replace("\\", "/")) + "\",\"x\":" + N(at.x) + ",\"z\":" + N(at.z)
                + ",\"camx\":" + N(ear.x) + ",\"camy\":" + N(ear.y) + ",\"camz\":" + N(ear.z) + ",\"outside\":" + N(outside) + ",\"far\":" + (f.far ? "true" : "false")
                + ",\"gain\":" + N(f.gain) + ",\"tones\":" + N(f.lowPass) + ",\"echo\":" + N(f.echo) + ",\"ring\":" + N(f.ring)
                + ",\"near\":" + N(s.minDistance) + ",\"volume\":" + N(s.volume) + ",\"pitch\":" + N(s.pitch) + ",\"length\":" + N(s.clip == null ? 0f : s.clip.length) + "}");
        }

        internal static void Loop(SoundDef def, float loudness, float wind, float nearness, float lowPass)
        {
            if (!on || lines.Count >= AtMost) return;
            lines.Add("{\"t\":" + N(Time.realtimeSinceStartup) + ",\"tick\":" + Find.TickManager.TicksGame + ",\"kind\":\"loop\",\"def\":\"" + def.defName
                + "\",\"loudness\":" + N(loudness) + ",\"wind\":" + N(wind) + ",\"nearness\":" + N(nearness) + ",\"tones\":" + N(lowPass) + "}");
        }

        internal static void Note(string what, string text)
        {
            if (on && lines.Count < AtMost)
                lines.Add("{\"t\":" + N(Time.realtimeSinceStartup) + ",\"tick\":" + Find.TickManager.TicksGame + ",\"kind\":\"" + what + "\",\"who\":\"" + text + "\"}");
        }

        private static string N(float v) => v.ToString("0.####", CultureInfo.InvariantCulture);
    }
}
