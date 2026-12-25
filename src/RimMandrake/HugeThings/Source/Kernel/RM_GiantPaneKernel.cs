using System;

namespace RimMandrake.HugeThings
{
    /// <summary>What a huge creature is doing, as its one-click text says it. One mood at a time; the order of the values is the
    /// order of precedence in <see cref="GiantPane.Mood"/> read backwards (an act beats a temper).</summary>
    public enum GiantMood { Calm, Uneasy, Restless, Unbound, Breaking, Squeezing, Held }

    /// <summary>
    /// The one-click text of a huge creature (the user's words, 2026-12-24: "keep atmospherics more close at hand and only a
    /// sprinkling of critical information in the one-click description. If they press &lt;I&gt; for more information they can
    /// get the breakdown"). The pane holds one mood's line in the creature's own voice; the numbers are stat rows on the card
    /// (CompTitanicWake.SpecialDisplayStats). Pure: no Verse, tested offline by WallsSlotsFuzz "pane".
    ///
    /// The contract with a giant's own mod: a keyed text named <c>RM_GiantVoice_&lt;race defName&gt;_&lt;Mood&gt;</c> in that mod's
    /// Languages folder is the giant's own line for that mood; {0} is the thickness of wall that holds it, as a word. A mood
    /// with no such key falls back to this mod's <c>RM_GiantPane_&lt;Mood&gt;</c>; a line that is only "-" shows nothing.
    /// Huge Things names no race.
    /// </summary>
    public static class GiantPane
    {
        /// <summary>The meter value from which the pane says the creature is uneasy (the meter itself is on the card).</summary>
        public const float UneasyFrom = 0.5f;

        /// <summary>The most lines of ours, and the most numbers, one pane text may hold (field_guide/one_click_text.md).</summary>
        public const int MaxLines = 2, MaxNumbers = 2;

        /// <summary>An act it is doing now beats a temper; a temper beats calm. `roused`: 100% restless, fleeing, enraged or hunting.
        /// With the temperament switch off there is no meter, and a creature that breaks walls breaks them in any mood: its line is
        /// Unbound, never Restless and never the calm line's "it goes round" (the Conductor, 2026-12-24).</summary>
        public static GiantMood Mood(bool breaking, bool squeezing, bool held, bool temperamentOn, bool breaksWalls, bool roused, float restless)
        {
            if (breaking) return GiantMood.Breaking;
            if (squeezing) return GiantMood.Squeezing;
            if (held) return GiantMood.Held;
            if (!temperamentOn && breaksWalls) return GiantMood.Unbound;
            if (roused) return GiantMood.Restless;
            if (temperamentOn && !float.IsNaN(restless) && restless >= UneasyFrom) return GiantMood.Uneasy;
            return GiantMood.Calm;
        }

        /// <summary>The giant's own key for a mood.</summary>
        public static string OwnKey(string raceDefName, GiantMood mood) => "RM_GiantVoice_" + raceDefName + "_" + mood;

        /// <summary>This mod's key for a mood. A creature that breaks no built wall (breadth 2 with that switch off) has its own
        /// calm and restless lines: "only a wall N deep holds it" would be false of it.</summary>
        public static string GenericKey(GiantMood mood, bool breaksWalls)
            => "RM_GiantPane_" + mood + (!breaksWalls && (mood == GiantMood.Calm || mood == GiantMood.Restless) ? "_NoBreak" : "");

        /// <summary>A giant's own line that is only "-" (or blank) means: no line in this mood. A swimmer under the sand shows
        /// no body, and a line about walls would not fit what is on the screen.</summary>
        public static bool IsNoLine(string ownLine) => string.IsNullOrWhiteSpace(ownLine) || ownLine.Trim() == "-";

        private static readonly string[] Words =
            { "zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven", "twelve" };

        /// <summary>A small count as speech ("a wall six deep"); a count past twelve stays a figure.</summary>
        public static string NumberWord(int n) => n >= 0 && n < Words.Length ? Words[n] : n.ToString();

        /// <summary>The count of lines of a pane text (0 for none).</summary>
        public static int Lines(string text)
        {
            if (string.IsNullOrEmpty(text)) return 0;
            int n = 0;
            foreach (string part in text.Split('\n')) if (part.Trim().Length > 0) n++;
            return n;
        }

        /// <summary>The count of numbers written as figures in a pane text ("600", "6", "40%" each count one).</summary>
        public static int Numbers(string text)
        {
            if (string.IsNullOrEmpty(text)) return 0;
            int n = 0;
            bool inNum = false;
            foreach (char c in text)
            {
                bool d = c >= '0' && c <= '9';
                if (d && !inNum) n++;
                inNum = d || (inNum && (c == '.' || c == ','));
            }
            return n;
        }

        /// <summary>True when a text may stand in the pane: at most MaxLines lines, at most MaxNumbers figures, no rule in brackets,
        /// no dot between facts, no exclamation mark.</summary>
        public static bool Fits(string text)
            => string.IsNullOrEmpty(text)
               || (Lines(text) <= MaxLines && Numbers(text) <= MaxNumbers && text.IndexOf('·') < 0 && text.IndexOf('(') < 0
                   && text.IndexOf('!') < 0);
    }
}
