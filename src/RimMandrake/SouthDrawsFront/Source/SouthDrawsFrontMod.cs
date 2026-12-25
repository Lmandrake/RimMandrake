using UnityEngine;
using Verse;

namespace RimMandrake.SouthDrawsFront
{
    public class SouthDrawsFrontSettings : ModSettings
    {
        // RIMMASTER_FIX_SOUTH_DRAWS_FRONT_SAID_MANY_TIMES (owner 2026-10-16, 2026-11-08): more south draws in front.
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
                "Where two big things overlap, the one standing further south (lower on screen) is drawn in front, on every map: "
                + "animals and people among themselves, standing, asleep or dead; buildings and plants among themselves; and a "
                + "plant larger than one cell in front of a large animal that stands north of it. People and small animals still "
                + "draw over plants and buildings, as in vanilla, so you can see them. Off = vanilla order. Takes effect at once.");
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
