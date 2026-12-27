using System;
using System.Collections.Generic;
using System.Linq;

namespace RimMandrake.PaintedClothes
{
    // What the player said about the clothes of each other mod: take the black outline off them, or leave them as drawn.
    // As shipped nobody has answered, and a mod without an answer stays as drawn. No game type here: the self-test runs this file.
    public static class OutlineAnswers
    {
        public static HashSet<string> answered = new HashSet<string>(), off = new HashSet<string>();     // `off`: the outline comes off

        // The Workshop copy of a mod that also stands in the Mods folder has "_steam" behind its id. It is the same mod.
        private static string Key(string packageId)
        {
            string id = packageId.ToLowerInvariant();
            return id.EndsWith("_steam") ? id.Substring(0, id.Length - 6) : id;
        }

        public static bool Ours(string packageId) => packageId.StartsWith("mandrake.", StringComparison.OrdinalIgnoreCase);

        public static bool On(string packageId) => off.Contains(Key(packageId));

        public static List<string> Unasked(IEnumerable<string> packageIds) => packageIds.Where(id => !Ours(id) && !answered.Contains(Key(id))).ToList();

        public static void Answer(IEnumerable<string> packageIds, bool takeOff)
        {
            foreach (string id in packageIds)
            {
                answered.Add(Key(id));
                if (takeOff) off.Add(Key(id)); else off.Remove(Key(id));
            }
        }
    }
}
