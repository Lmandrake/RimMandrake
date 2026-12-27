using System.Collections.Generic;
using System.Linq;
using RimWorld;
using UnityEngine;
using Verse;

namespace RimMandrake.PaintedClothes
{
    public class PaintedClothesSettings : ModSettings
    {
        public const float FoldDefault = .35f, RoundDefault = .3f;

        public static bool painted = true;                  // owner, 2026-12-26: "Paint the game's own, program for the rest"
        public static bool takeLinesOff = true;
        public static float fold = FoldDefault;
        public static float round = RoundDefault;
        public static HashSet<string> leftAlone = new HashSet<string>();      // package ids of mods whose clothes stay as drawn

        public override void ExposeData()
        {
            base.ExposeData();
            Scribe_Values.Look(ref painted, "painted", true);
            Scribe_Values.Look(ref takeLinesOff, "takeLinesOff", true);
            Scribe_Values.Look(ref fold, "fold", FoldDefault);
            Scribe_Values.Look(ref round, "round", RoundDefault);
            Scribe_Collections.Look(ref leftAlone, "leftAlone", LookMode.Value);
            if (leftAlone == null) leftAlone = new HashSet<string>();
        }
    }

    public class PaintedClothesMod : Mod
    {
        public static ModContentPack Pack;
        private Vector2 scroll;
        private float height = 600f;
        private float pendingFold, pendingRound;
        private List<ModContentPack> wardrobes;

        public PaintedClothesMod(ModContentPack content) : base(content)
        {
            Pack = content;
            GetSettings<PaintedClothesSettings>();
            pendingFold = PaintedClothesSettings.fold;
            pendingRound = PaintedClothesSettings.round;
        }

        public override string SettingsCategory() => "RimMandrake Painted Clothes";

        // The mods whose clothes people wear.
        private List<ModContentPack> Wardrobes => wardrobes ??= DefDatabase<ThingDef>.AllDefsListForReading
            .Where(d => d.IsApparel && d.modContentPack != null && !d.modContentPack.IsOfficialMod).Select(d => d.modContentPack).Distinct()
            .OrderBy(m => m.Name).ToList();

        public override void DoSettingsWindowContents(Rect inRect)
        {
            var view = new Rect(0f, 0f, inRect.width - 20f, height);
            Widgets.BeginScrollView(inRect, ref scroll, view);
            var l = new Listing_Standard { maxOneColumn = true };
            l.Begin(view);
            bool painted = PaintedClothesSettings.painted, lines = PaintedClothesSettings.takeLinesOff;
            int alone = PaintedClothesSettings.leftAlone.Count;
            l.CheckboxLabeled("Painted clothes", ref PaintedClothesSettings.painted,
                "The clothes, armour, hats and packs of the base game and its expansions wear our painted pictures. A mod that brings its own "
                + "pictures for them goes first. Off = the game's own drawings. Takes effect at once.");
            l.CheckboxLabeled("Take the black outline off all other clothes", ref PaintedClothesSettings.takeLinesOff,
                "A garment that has no painted picture, most often one of another mod, loses its thick black outline: the line takes the colour of "
                + "the cloth beside it, inner lines become soft folds and the flat drawing gets a round shade. It is made in memory when "
                + "somebody first wears the garment; no file of another mod changes. A garment that was drawn without an outline stays as it is. "
                + "Off = as drawn. Takes effect at once.");
            if (PaintedClothesSettings.takeLinesOff)
            {
                l.Label("Folds where inner lines were: " + pendingFold.ToStringPercent());
                pendingFold = Mathf.Round(l.Slider(pendingFold, 0f, 1f) * 20f) / 20f;
                l.Label("Round shade: " + pendingRound.ToStringPercent());
                pendingRound = Mathf.Round(l.Slider(pendingRound, 0f, .6f) * 20f) / 20f;
                l.Label("New values show when you close this window.");
                if (l.ButtonText("Back to the first values"))
                {
                    pendingFold = PaintedClothesSettings.FoldDefault;
                    pendingRound = PaintedClothesSettings.RoundDefault;
                }
                if (Wardrobes.Count > 0)
                {
                    l.GapLine();
                    l.Label("Take the outline off the clothes of these mods:");
                    foreach (ModContentPack m in Wardrobes)
                    {
                        bool on = !PaintedClothesSettings.leftAlone.Contains(m.PackageId), was = on;
                        l.CheckboxLabeled("  " + m.Name, ref on);
                        if (on && !was) PaintedClothesSettings.leftAlone.Remove(m.PackageId);
                        if (!on && was) PaintedClothesSettings.leftAlone.Add(m.PackageId);
                    }
                }
            }
            l.GapLine();
            l.Label(Wardrobe.Status);
            height = l.CurHeight + 20f;
            l.End();
            Widgets.EndScrollView();
            if (painted != PaintedClothesSettings.painted || lines != PaintedClothesSettings.takeLinesOff || alone != PaintedClothesSettings.leftAlone.Count)
                Wardrobe.Changed(false);
        }

        // The window closes. The program makes its pictures again once, and not at every step of a slider.
        public override void WriteSettings()
        {
            bool valuesMoved = pendingFold != PaintedClothesSettings.fold || pendingRound != PaintedClothesSettings.round;
            PaintedClothesSettings.fold = pendingFold;
            PaintedClothesSettings.round = pendingRound;
            base.WriteSettings();
            if (valuesMoved) Wardrobe.Changed(true);
        }
    }
}
