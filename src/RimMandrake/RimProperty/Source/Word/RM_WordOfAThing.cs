// The word of a thing: the contract. Its page is ../../WORD_OF_A_THING.md. A mod declares a class of things and who wants to hear of
// them; this mod notices, carries the word, and tells the mod that it has arrived. Every type in this contract is the game's or
// .NET's own, so the other mod's assembly loads also when this mod is absent.
using System;
using System.Collections.Generic;
using System.Linq;
using Verse;

namespace RimMandrake.Property
{
    public static partial class RM_WordOfAThing
    {
        internal class Topic
        {
            public string key, things, who;
            public Func<Thing, bool> covers;
            public Action<List<Thing>, int> seen;
            public Action<List<Thing>, int, string> arrived;
        }

        internal static readonly List<Topic> Topics = new List<Topic>();

        /// <summary>Call it once, when the game starts. The same key again replaces the first declaration.</summary>
        /// <param name="key">Names the topic in the save. Never change it.</param>
        /// <param name="things">What the things are, for the settings screen: "beskar".</param>
        /// <param name="who">Who wants to hear of them, for the settings screen.</param>
        /// <param name="covers">Is this thing, where it is now, one that they want to hear of?</param>
        /// <param name="seen">Somebody noticed these things at this tick. May be null. A thing that is a stack can be split or joined
        /// before the word arrives: a mod that must know it again marks it here.</param>
        /// <param name="arrived">The word is there: the things that were noticed (those destroyed since are left out), the tick when
        /// they were noticed, and one sentence on how it was heard: "You were seen wearing it in Mos Eisley."</param>
        public static void Declare(string key, string things, string who, Func<Thing, bool> covers, Action<List<Thing>, int> seen, Action<List<Thing>, int, string> arrived)
        {
            Topics.RemoveAll(t => t.key == key);
            Topics.Add(new Topic { key = key, things = things, who = who, covers = covers, seen = seen, arrived = arrived });
        }

        internal static string WhoWantsToHear()
        {
            return Topics.Count == 0 ? "No mod that is loaded has people who want to hear of a thing."
                : "Who wants to hear: " + string.Join("; ", Topics.Select(t => t.who + ", of " + t.things)) + ".";
        }
    }
}
