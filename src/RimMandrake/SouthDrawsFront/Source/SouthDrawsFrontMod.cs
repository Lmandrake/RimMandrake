using UnityEngine;
using Verse;

namespace RimMandrake.SouthDrawsFront
{
    public class SouthDrawsFrontSettings : ModSettings
    {
        // Owner 2026-10-16, 2026-11-08, 2026-12-31 ("for ALL objects in the game"): more south draws in front.
        public static bool southDrawsFront = true;
        // Owner, 2026-12-25: unexplored rock cut the crowns of the big trees beside it (CrownsOverFog.cs).
        public static bool crownsOverFog = true;

        public override void ExposeData()
        {
            base.ExposeData();
            Scribe_Values.Look(ref southDrawsFront, "southDrawsFront", true);
            Scribe_Values.Look(ref crownsOverFog, "crownsOverFog", true);
        }
    }

    public class SouthDrawsFrontMod : Mod
    {
        public SouthDrawsFrontMod(ModContentPack content) : base(content)
        {
            GetSettings<SouthDrawsFrontSettings>();
        }

        public override string SettingsCategory() => "RimMandrake South Draws Front";

        public override void DoSettingsWindowContents(Rect inRect)
        {
            var l = new Listing_Standard { maxOneColumn = true };
            l.Begin(inRect);
            bool before = SouthDrawsFrontSettings.southDrawsFront, fogBefore = SouthDrawsFrontSettings.crownsOverFog;
            l.CheckboxLabeled("Southern things draw in front", ref SouthDrawsFrontSettings.southDrawsFront,
                "Where two things overlap, the one standing further south (lower on screen) is drawn in front, on every map: people, "
                + "animals, plants, buildings, items and corpses of every size, with all their parts. So a person behind a tree or a tall "
                + "machine is hidden by it. What flies, marks and icons, floors and the weather keep their place. "
                + "Off = vanilla order (people over items over buildings and plants). Takes effect at once.");
            l.CheckboxLabeled("Big plants stay whole beside unexplored rock", ref SouthDrawsFrontSettings.crownsOverFog,
                "The dark of unexplored rock no longer cuts the crown of a tree that stands beside it in square steps: a plant larger "
                + "than one cell that you can see is drawn whole, in the light it stands in. A plant that still stands in the dark "
                + "stays hidden whole, and nothing else of the unexplored ground shows. Needs RimWorld 1.7. Off = the dark covers "
                + "whatever hangs over it, as in vanilla. Takes effect at once.");
            l.Label(SouthDrawsFrontPatches.Status);
            l.End();
            if (SouthDrawsFrontSettings.southDrawsFront != before || SouthDrawsFrontSettings.crownsOverFog != fogBefore)
                SouthDrawsFrontPatches.Reprint();
        }
    }
}
