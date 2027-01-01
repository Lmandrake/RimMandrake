using System.Collections.Generic;
using UnityEngine;
using Verse;

namespace RimMandrake.CreatureBehaviors
{
    /// <summary>The voice and the nature of a beast, on its ThingDef. A beast without it calls with the soundCall of its race, by
    /// the common nature that the fields below have when nothing is written.</summary>
    public class RM_VoiceExtension : DefModExtension
    {
        /// <summary>The call, the answer to a call of its own kind, the alarm. Not written: the race's soundCall, the call, and the
        /// race's soundAngry.</summary>
        public SoundDef call, answer, alarm;
        /// <summary>Mean time between two calls of one animal alone. 0 or less: it never calls by itself.</summary>
        public float meanSeconds = 70f;
        /// <summary>Weight by hour of the day (0 to 24). None: all hours that it is awake.</summary>
        public SimpleCurve hours;
        public float answerChance = 0.35f;
        public FloatRange answerSeconds = new FloatRange(0.8f, 3.2f);
        public float answerReach = 70f;
        /// <summary>How far the voice carries. Not written: by body size.</summary>
        public float carry = -1f;
        public float volume = 1f;
        /// <summary>When the map falls silent (RM_MapComponent_SilenceCue), one such beast cries its alarm first.</summary>
        public bool criesBeforeHush;
        /// <summary>It calls also while it swims under the sand. Not set: under the sand it is silent.</summary>
        public bool fromUnderSand;

        public static readonly RM_VoiceExtension Common = new RM_VoiceExtension();

        public static RM_VoiceExtension Of(ThingDef def) => def.GetModExtension<RM_VoiceExtension>() ?? Common;

        public float CarryOf(Pawn pawn) => carry > 0f ? carry : Mathf.Clamp(0.6f + 0.5f * pawn.BodySize, 0.7f, 3f);

        public float HourWeight(float hour) => hours == null ? 1f : Mathf.Max(0f, hours.Evaluate(hour));

        public override IEnumerable<string> ConfigErrors()
        {
            foreach (string e in base.ConfigErrors()) yield return e;
            foreach (SoundDef s in new[] { call, answer, alarm })
                if (s != null && s.sustain) yield return "RM_VoiceExtension: " + s.defName + " is a loop; a call is a one-shot sound.";
        }
    }
}
