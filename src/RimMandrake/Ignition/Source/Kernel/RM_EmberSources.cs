// Which flame buildings throw embers: his rulings of 2026-12-15 as one rule of physical condition. Pure C#.
//   9:42 AM: embers come "from any wood fire (not from oil lamps or other "civilized" flame, but yes from campfires or other
//            wood fires)".
//   9:54 AM: "All four of those cases should generate embers. But not a fireplace or wood stove." (a torch lamp, a brazier,
//            a burning wooden wall or furniture, a burning pawn)
//   10:57 AM: "Yes effigy and pyres should make them."
// The rule: an OPEN fire that burns wood, plant matter, cloth or a body throws embers; a fire ENCLOSED in a stove,
// fireplace, oven, forge or furnace throws none; a lamp, lantern or candle (a civilized flame) throws none, but a torch is
// an open wood flame. Every vanilla Fire thing (a burning plant, wall, piece of furniture, item or pawn) burns such matter
// in the open, so every Fire throws embers; this file decides only the buildings that show a flame of their own.
// Cases the rule still leaves to judgment: a darklight flame (Darktorch, DarklightBrazier: wood burning in a dark flame;
// throws, by the rule), the Burnbong and the sacrificial flag (plant matter and cloth burnt in a ritual; throw, by the rule).
using System;

namespace RimMandrake.Ignition
{
    public static class RM_EmberSources
    {
        /// <summary>Words that mark a flame enclosed in a firebox or a civilized flame (no embers).</summary>
        private static readonly string[] Enclosed =
        {
            "stove", "fireplace", "hearth", "oven", "furnace", "forge", "smithy", "kiln", "smelter", "crematorium",
            "lantern", "candle", "oil", "chemfuel", "gas",
        };

        /// <summary>The flame overlay comps of vanilla and its expansions (CompFireOverlay: campfire, torch, brazier;
        /// CompDarklightOverlay: darktorch, darklight brazier; CompRitualFireOverlay: pyre, effigy, burnbong, sacrificial
        /// flag, lit while their ritual burns them).</summary>
        public static readonly string[] FlameComps = { "CompFireOverlay", "CompDarklightOverlay", "CompRitualFireOverlay" };

        /// <summary>A building with the flame comp <paramref name="flameComp"/> (null: none) throws embers when its flame is
        /// an open fire of wood or plant matter (the rule above), read from its defName and label.</summary>
        public static bool HearthThrows(string defName, string label, string flameComp)
        {
            if (string.IsNullOrEmpty(flameComp) || Array.IndexOf(FlameComps, flameComp) < 0) return false;
            string text = ((defName ?? "") + " " + (label ?? "")).ToLowerInvariant();
            foreach (string w in Enclosed)
                if (text.Contains(w)) return false;
            // A wood torch may be named a lamp. It still has to pass the fuel and enclosure checks.
            return !text.Contains("lamp") || text.Contains("torch");
        }
    }
}
