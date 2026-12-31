using System.Collections.Generic;
using Verse;

namespace RimMandrake.CreatureBehaviors
{
    // The data of a biome's sound (design/specs/2026-12-31-sources-and-acoustics/boundary.md). A new biome writes this on its
    // BiomeDef and no C#.

    /// <summary>What the air and the ground of a place do to a sound that comes from afar.</summary>
    public class RM_BiomeAcoustics
    {
        /// <summary>Cells outside the picture where the far form is complete.</summary>
        public float farDistance = 60f;
        /// <summary>Hz: from the far distance on, the tones above it are gone.</summary>
        public float farLowPass = 1200f;
        /// <summary>dB lost each time the distance doubles, and the cells outside the picture that count as the first doubling.</summary>
        public float lossPerDoubling = 5f, lossStart = 12f;
        /// <summary>Single echoes (trees, a dune face): how much of them, 0 to 1, after how many seconds, and how fast they die.</summary>
        public float echo = 0f, echoSeconds = 0.3f, echoDecay = 0.4f;
        /// <summary>The ring that stays in the place after a call: how much of it, 0 to 1, for how many seconds, and how much of
        /// its high tones lasts (0 dull, 1 bright).</summary>
        public float ring = 0.4f, ringSeconds = 2.5f, ringBright = 0.4f;

        public RM_AcousticNumbers Numbers => new RM_AcousticNumbers
        {
            farDistance = farDistance, farLowPass = farLowPass, lossPerDoubling = lossPerDoubling, lossStart = lossStart, echo = echo, ring = ring
        };
    }

    /// <summary>A voice of the ground near the camera: a wind by what it meets, or a liquid. A loop (sustain) sounds as long as its
    /// ground is near; a one-shot sound comes from one of its own cells every meanSeconds.</summary>
    public class RM_GroundVoice
    {
        public SoundDef sound;
        /// <summary>Loudness follows the real wind of the map. Not set: a liquid, which follows nearness.</summary>
        public bool wind;
        /// <summary>Loudness by wind speed (0 calm, 1 a good wind, 2 a gale). Used only with wind.</summary>
        public SimpleCurve byWind = new SimpleCurve { new CurvePoint(0.12f, 0f), new CurvePoint(0.5f, 0.25f), new CurvePoint(1f, 0.6f), new CurvePoint(2f, 1f) };
        public float volume = 1f;
        /// <summary>One-shot sounds: the mean time between two when the ground fills the view.</summary>
        public float meanSeconds = -1f;
        /// <summary>How far from the camera the ground is looked for.</summary>
        public float reach = 36f;
        // What the voice belongs to. Any one of them is enough; with none of them it is heard everywhere.
        public List<TerrainDef> terrains;
        public bool trees, rock, buildings;

        public bool Everywhere => terrains.NullOrEmpty() && !trees && !rock && !buildings;
        public bool Loop => sound != null && sound.sustain;
    }

    /// <summary>A thing that is heard and never seen, for what no beast and no ground of the map makes.</summary>
    public class RM_UnseenVoice
    {
        public SoundDef sound;
        public float meanSeconds = 90f;
        /// <summary>Weight by hour of the day (0 to 24). None: at all hours.</summary>
        public SimpleCurve hours;
        /// <summary>A living thing falls silent in the hush.</summary>
        public bool living = true;
        /// <summary>Cells outside the picture.</summary>
        public FloatRange outside = new FloatRange(20f, 70f);
        public FloatRange wind = new FloatRange(0f, 99f);
        public float carry = 1f;
        public float volume = 1f;
    }

    /// <summary>A sound that other code plays for a beast (a drum, a rumble) and that is a voice of the place: it is heard as far
    /// as it carries, not only near the picture.</summary>
    public class RM_CarriedSound
    {
        public SoundDef sound;
        public float carry = 1f;
    }

    public class RM_BiomeSoundExtension : DefModExtension
    {
        public RM_BiomeAcoustics acoustics = new RM_BiomeAcoustics();
        /// <summary>No wind blows here: the wind speed of the map is 0, except beside a machine that makes wind.</summary>
        public bool stillAir;
        /// <summary>The most calls that the beasts of the map make in a minute, all together. Alarms come on top.</summary>
        public float callsPerMinute = 24f;
        /// <summary>Loops of the weather that give way to the biome's own wind.</summary>
        public List<SoundDef> mutedWeatherSounds = new List<SoundDef>();
        public List<RM_GroundVoice> groundVoices = new List<RM_GroundVoice>();
        public List<RM_UnseenVoice> unseen = new List<RM_UnseenVoice>();
        public List<RM_CarriedSound> carried = new List<RM_CarriedSound>();

        public static RM_BiomeSoundExtension Of(Map map) => map?.Biome?.GetModExtension<RM_BiomeSoundExtension>();

        /// <summary>How far a sound of other code carries here; 0 when it is an ordinary sound.</summary>
        public float CarryOf(SoundDef def)
        {
            for (int i = 0; i < carried.Count; i++) if (carried[i].sound == def) return carried[i].carry;
            return 0f;
        }

        public override IEnumerable<string> ConfigErrors()
        {
            foreach (string e in base.ConfigErrors()) yield return e;
            for (int i = 0; i < groundVoices.Count; i++)
            {
                RM_GroundVoice v = groundVoices[i];
                if (v.sound == null) yield return "RM_BiomeSoundExtension: ground voice " + i + " has no sound.";
                else if (v.Loop == v.meanSeconds > 0f) yield return "RM_BiomeSoundExtension: " + v.sound.defName + " must be a loop, or name meanSeconds, and not both.";
                if (stillAir && v.wind) yield return "RM_BiomeSoundExtension: a voice of wind in still air is never heard.";
            }
            foreach (RM_UnseenVoice v in unseen)
                if (v.sound == null || v.sound.sustain) yield return "RM_BiomeSoundExtension: an unseen voice needs a one-shot sound.";
        }
    }
}
