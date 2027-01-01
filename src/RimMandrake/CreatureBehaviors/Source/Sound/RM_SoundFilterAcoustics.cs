using System.Collections.Generic;
using System.Reflection;
using HarmonyLib;
using RimWorld.Planet;
using UnityEngine;
using Verse;
using Verse.Sound;

namespace RimMandrake.CreatureBehaviors
{
    // The acoustics of a biome. The game sets up the filters of a sound after it has given the sound its place and before it plays
    // (SampleOneShot.TryMakeAndPlay, SampleSustainer.TryMakeAndPlay, 1.7), so one filter, added to each sound at the start, reaches
    // every sound of a map with no patch.
    //
    // Two kinds of sound:
    // - a voice of the place (a call of a beast, a liquid, an unseen thing, a carried sound): heard as far as it carries. The
    //   filter replaces the distance range of its def by the loss of the biome.
    // - any other sound (a shot, a machine): keeps its own distance range, and only its tones and its ring change.
    [StaticConstructorOnStartup]
    public static class RM_Acoustics
    {
        /// <summary>A voice that lasts (a loop): its form follows the camera.</summary>
        private class Lasting
        {
            public AudioSource source;
            public SoundDef def;
            public AudioLowPassFilter tones;
            public AudioReverbFilter ring;
            public float ownTones;
        }

        private static readonly List<Lasting> lasting = new List<Lasting>();
        private static readonly Dictionary<AudioClip, AudioClip> padded = new Dictionary<AudioClip, AudioClip>();
        private const int PaddedAtMost = 64;
        private const float LongestPadded = 14f;      // seconds: a longer clip is a bed or a song, not a call
        // The game holds 32 voices for the sounds of a map and drops a sound when none is free. A ring holds its voice longer, so
        // no ring is given while this many voices are in use.
        private const int BusyVoices = 20;
        private static readonly PropertyInfo clipSound = AccessTools.Property(typeof(AudioClip), "Sound"),
            clipGain = AccessTools.Property(typeof(AudioClip), "NormalizeGain");
        private static PropertyInfo residentBytes;

        /// <summary>Set by RM_BiomeSound while it starts a voice: how far this one carries. 0: no voice of ours starts now.</summary>
        public static float voiceCarry;
        /// <summary>The source and the form of the voice that started last (for the caller, which stops it when the beast dies).</summary>
        public static AudioSource lastSource;
        public static RM_SoundForm lastForm;
        public static int filtersAdded, paddedClips, unreadableClips;

        static RM_Acoustics()
        {
            foreach (SoundDef def in DefDatabase<SoundDef>.AllDefsListForReading)
            {
                if (def.context != SoundContext.MapOnly && def.context != SoundContext.Any || def.subSounds == null) continue;
                foreach (SubSoundDef sub in def.subSounds)
                {
                    if (sub.filters == null) sub.filters = new List<SoundFilter>();
                    sub.filters.Add(new RM_SoundFilterAcoustics { sub = sub, def = def });
                    filtersAdded++;
                }
            }
        }

        public static bool On => RM_CreatureBehaviorsSettings.biomeAcousticsEnabled;

        /// <summary>Cells from a place to the edge of the picture: 0 when it is in the picture.</summary>
        public static float OutsideBy(Vector3 at)
        {
            CellRect r = Find.CameraDriver.CurrentViewRect;
            return RM_BiomeSoundKernel.OutsideBy(at.x, at.z, r.minX, r.minZ, r.maxX + 1, r.maxZ + 1);
        }

        public static RM_SoundForm FormAt(RM_BiomeSoundExtension place, float outside, float carry) =>
            RM_BiomeSoundKernel.Form(outside, carry, place.acoustics.Numbers, On ? RM_CreatureBehaviorsSettings.biomeAcousticsStrength : 0f);

        internal static void SetUp(RM_SoundFilterAcoustics f, AudioSource source)
        {
            if (!f.sub.onCamera) source.rolloffMode = AudioRolloffMode.Linear;   // a pooled source: undo our last use of it (the engine lets nobody read it)
            if (Current.ProgramState != ProgramState.Playing || WorldRendererUtility.WorldSelected) return;
            RM_BiomeSoundExtension place = RM_BiomeSoundExtension.Of(Find.CurrentMap);
            if (place == null) return;
            if (f.def.sustain) { Remember(f, source, place); if (!f.sub.onCamera) Follow(lasting[lasting.Count - 1], place); return; }
            if (f.sub.onCamera) return;
            float carry = voiceCarry > 0f ? voiceCarry : place.CarryOf(f.def);
            bool voice = carry > 0f;
            if (!voice && !(On && RM_CreatureBehaviorsSettings.biomeAcousticsAllSounds)) return;
            float outside = OutsideBy(source.transform.position);
            RM_SoundForm form = FormAt(place, outside, voice ? carry : 1f);
            float near = voice ? Carry(source, form.gain) : f.sub.distRange.min;
            if (form.far)
            {
                SetTones(source, form.lowPass);
                bool ring = form.ring > 0.03f || form.echo > 0.03f;
                if (ring && VoicesInUse() < BusyVoices)
                {
                    AudioClip longer = Padded(source.clip, place.acoustics.ringSeconds + (form.echo > 0.03f ? place.acoustics.echoSeconds : 0f));
                    if (longer != null) source.clip = longer;
                }
                if (form.echo > 0.03f) SetEcho(source, form.echo, place.acoustics);
                if (form.ring > 0.03f) SetRing(source, form.ring, place.acoustics);
            }
            if (voiceCarry > 0f) { lastSource = source; lastForm = form; }
            RM_BiomeSoundLog.Sound(f.def, source, near, outside, form, voice);
        }

        // ---- loops ----

        private static void Remember(RM_SoundFilterAcoustics f, AudioSource source, RM_BiomeSoundExtension place)
        {
            AudioLowPassFilter tones = source.gameObject.GetComponent<AudioLowPassFilter>();
            float own = tones != null && tones.enabled ? tones.cutoffFrequency : RM_BiomeSoundKernel.AllTones;
            if (tones == null) { tones = source.gameObject.AddComponent<AudioLowPassFilter>(); tones.cutoffFrequency = own; }
            Lasting l = new Lasting { source = source, def = f.def, tones = tones, ownTones = own };
            if (!f.sub.onCamera && place.CarryOf(f.def) > 0f && place.acoustics.ring > 0f && source.gameObject.GetComponent<AudioReverbFilter>() == null)
                l.ring = SetRing(source, 0.001f, place.acoustics);
            lasting.Add(l);
        }

        /// <summary>A few times a second: each loop of the map takes the form of where it is now. A loop on the camera is a ground
        /// voice; RM_MapComponent_BiomeSound sets its tones (SetLoopTones).</summary>
        public static void FollowTheCamera(RM_BiomeSoundExtension place)
        {
            for (int i = lasting.Count - 1; i >= 0; i--)
            {
                if (lasting[i].source == null) lasting.RemoveAt(i);
                else if (lasting[i].source.gameObject.transform.parent != Find.Camera.gameObject.transform) Follow(lasting[i], place);
            }
        }

        private static void Follow(Lasting l, RM_BiomeSoundExtension place)
        {
            float carry = place.CarryOf(l.def);
            bool touch = carry > 0f || On && RM_CreatureBehaviorsSettings.biomeAcousticsAllSounds;
            float outside = OutsideBy(l.source.transform.position);
            RM_SoundForm form = touch ? FormAt(place, outside, Mathf.Max(carry, 1f)) : RM_BiomeSoundKernel.Form(0f, 1f, place.acoustics.Numbers);
            float tones = Mathf.Min(l.ownTones, form.lowPass);
            if (Mathf.Abs(l.tones.cutoffFrequency - tones) > 1f) l.tones.cutoffFrequency = tones;
            if (carry <= 0f) return;
            float near = Carry(l.source, form.gain);
            RM_BiomeSoundLog.Moving(l.def, l.source, near, tones, form.ring);
            if (l.ring != null) l.ring.room = RoomFor(form.ring);
        }

        public static void SetLoopTones(SoundDef def, float lowPass)
        {
            for (int i = 0; i < lasting.Count; i++)
                if (lasting[i].def == def && lasting[i].source != null) lasting[i].tones.cutoffFrequency = Mathf.Min(lasting[i].ownTones, lowPass);
        }

        public static int LastingCount => lasting.Count;

        // ---- one voice ----

        /// <summary>Gives the voice this loudness here; from now on it follows the camera by the engine's own distance rule.</summary>
        private static float Carry(AudioSource source, float gain)
        {
            source.rolloffMode = AudioRolloffMode.Logarithmic;
            float near = RM_BiomeSoundKernel.NearFieldFor(gain, Vector3.Distance(source.transform.position, Find.Camera.transform.position));
            source.minDistance = near;
            source.maxDistance = 10000f;
            return near;
        }

        private static T On1<T>(AudioSource source) where T : Behaviour
        {
            T f = source.gameObject.GetComponent<T>() ?? source.gameObject.AddComponent<T>();
            f.enabled = true;
            return f;
        }

        private static void SetTones(AudioSource source, float lowPass)
        {
            AudioLowPassFilter own = source.gameObject.GetComponent<AudioLowPassFilter>();
            if (own != null && own.enabled) { own.cutoffFrequency = Mathf.Min(own.cutoffFrequency, lowPass); return; }
            own = On1<AudioLowPassFilter>(source);
            own.cutoffFrequency = lowPass;
            own.lowpassResonanceQ = 1f;
        }

        private static void SetEcho(AudioSource source, float amount, RM_BiomeAcoustics place)
        {
            AudioEchoFilter e = On1<AudioEchoFilter>(source);
            e.delay = place.echoSeconds * 1000f;
            e.decayRatio = place.echoDecay;
            e.wetMix = amount;
            e.dryMix = 1f;
        }

        private static float RoomFor(float ring) => 2000f * Mathf.Log10(Mathf.Max(ring, 0.001f));

        private static AudioReverbFilter SetRing(AudioSource source, float amount, RM_BiomeAcoustics place)
        {
            AudioReverbFilter r = On1<AudioReverbFilter>(source);
            r.reverbPreset = AudioReverbPreset.User;
            r.dryLevel = 0f;
            r.room = RoomFor(amount);
            r.reverbLevel = 900f;
            r.decayTime = place.ringSeconds;
            r.decayHFRatio = Mathf.Clamp(place.ringBright, 0.1f, 1f);
            r.diffusion = 100f;
            r.density = 100f;
            return r;
        }

        private static int VoicesInUse() => (Find.SoundRoot.oneShotManager.PlayingOneShots as ICollection<SampleOneShot>)?.Count ?? 0;

        /// <summary>The engine ends a voice, and its ring with it, where the clip ends. This is the clip with silence after it. Null
        /// when the clip cannot be read (not WAV, or streamed): then the ring stops with the clip.</summary>
        private static AudioClip Padded(AudioClip clip, float seconds)
        {
            if (clip == null || clip.length > LongestPadded) return null;
            if (padded.TryGetValue(clip, out AudioClip have)) return have;
            if (padded.Count >= PaddedAtMost) ForgetPadded();
            AudioClip longer = null;
            if (Readable(clip))
            {
                int channels = clip.channels, frames = clip.samples, rate = clip.frequency;
                float[] data = new float[frames * channels];
                if (clip.GetData(data, 0))
                {
                    float gain = clipGain == null ? 1f : (float)clipGain.GetValue(clip);
                    if (gain != 1f) for (int i = 0; i < data.Length; i++) data[i] = Mathf.Clamp(data[i] * gain, -1f, 1f);
                    longer = AudioClip.Create(clip.name, frames + Mathf.CeilToInt(Mathf.Min(seconds, 8f) * rate), channels, rate, false);
                    longer.SetData(data, 0);
                    paddedClips++;
                }
            }
            if (longer == null) unreadableClips++;
            padded[clip] = longer;
            return longer;
        }

        private static void ForgetPadded()
        {
            HashSet<AudioClip> playing = new HashSet<AudioClip>();
            foreach (SampleOneShot s in Find.SoundRoot.oneShotManager.PlayingOneShots) if (s.source != null) playing.Add(s.source.clip);
            foreach (AudioClip c in padded.Values) if (c != null && !playing.Contains(c)) Object.Destroy(c);
            padded.Clear();
        }

        /// <summary>GetData writes an error in the log for a clip that the engine holds compressed, so ask first: a clip held as
        /// plain samples has all its samples in memory.</summary>
        private static bool Readable(AudioClip clip)
        {
            object sound = clipSound?.GetValue(clip);
            if (sound == null) return false;
            if (residentBytes == null) residentBytes = sound.GetType().GetProperty("ResidentBytes");
            return residentBytes != null && (long)residentBytes.GetValue(sound) >= (long)clip.samples * clip.channels * 2;
        }
    }

    public class RM_SoundFilterAcoustics : SoundFilter
    {
        [Unsaved(false)] public SubSoundDef sub;
        [Unsaved(false)] public SoundDef def;

        public override void SetupOn(AudioSource source) => RM_Acoustics.SetUp(this, source);
    }
}
