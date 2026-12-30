using System.Collections.Generic;
using System.Linq;
using UnityEngine;
using Verse;

namespace RimMandrake.PaintedClothes
{
    public class PaintedClothesSettings : ModSettings
    {
        public const float FoldDefault = .35f, RoundDefault = .3f;

        public static bool painted = true;                  // owner, 2026-12-26: "Paint the game's own, program for the rest"
        public static bool ask = true;                      // owner, 2026-12-27: the black line off other mods' clothes is an offer, once for each new mod
        public static bool fuller = true, closedHelmets = true, hatsMustFit = true;
        public static bool hairUnderHats = true;            // owner, 2026-12-30: large hair is "pressed under" hats and helmets
        public static float fold = FoldDefault;
        public static float round = RoundDefault;

        public override void ExposeData()
        {
            base.ExposeData();
            Scribe_Values.Look(ref painted, "painted", true);
            Scribe_Values.Look(ref ask, "ask", true);
            Scribe_Values.Look(ref fuller, "fuller", true);
            Scribe_Values.Look(ref closedHelmets, "closedHelmets", true);
            Scribe_Values.Look(ref hatsMustFit, "hatsMustFit", true);
            Scribe_Values.Look(ref hairUnderHats, "hairUnderHats", true);
            Scribe_Values.Look(ref fold, "fold", FoldDefault);
            Scribe_Values.Look(ref round, "round", RoundDefault);
            Scribe_Collections.Look(ref OutlineAnswers.answered, "outlineAnswered", LookMode.Value);
            Scribe_Collections.Look(ref OutlineAnswers.off, "outlineOff", LookMode.Value);
            OutlineAnswers.answered ??= new HashSet<string>();
            OutlineAnswers.off ??= new HashSet<string>();
        }
    }

    public class PaintedClothesMod : Mod
    {
        public static ModContentPack Pack;
        private Vector2 scroll;
        private float height = 600f;
        private float pendingFold, pendingRound;

        public PaintedClothesMod(ModContentPack content) : base(content)
        {
            Pack = content;
            GetSettings<PaintedClothesSettings>();
            pendingFold = PaintedClothesSettings.fold;
            pendingRound = PaintedClothesSettings.round;
        }

        public override string SettingsCategory() => "RimMandrake Painted Clothes";

        public override void DoSettingsWindowContents(Rect inRect)
        {
            var view = new Rect(0f, 0f, inRect.width - 20f, height);
            Widgets.BeginScrollView(inRect, ref scroll, view);
            var l = new Listing_Standard { maxOneColumn = true };
            l.Begin(view);
            bool painted = PaintedClothesSettings.painted; int off = OutlineAnswers.off.Count;
            l.CheckboxLabeled("Painted clothes", ref PaintedClothesSettings.painted,
                "The clothes, armour, hats and packs of the base game and its expansions wear our painted pictures. A mod that brings its own "
                + "pictures for them goes first. Off = the game's own drawings. Takes effect at once.");
            bool fuller = PaintedClothesSettings.fuller, closed = PaintedClothesSettings.closedHelmets, hair = PaintedClothesSettings.hairUnderHats;
            l.CheckboxLabeled("Fuller women and thin people", ref PaintedClothesSettings.fuller,
                "The painted women and thin people of the mod Faces are drawn a little wider, together with everything they wear, so that the body "
                + "carries its head. So is the lean body of a people with a great head, the Rakatan. Off = as slim as they were painted. Takes effect at once.");
            l.CheckboxLabeled("A closed helmet hides the head", ref PaintedClothesSettings.closedHelmets,
                "Ears, snouts and long skulls do not come through the shell of a helmet that shuts the whole head in. Off = the head is drawn "
                + "under it. Only for helmets that say they are closed. Takes effect at once.");
            l.CheckboxLabeled("A hat needs a head that it can sit on", ref PaintedClothesSettings.hatsMustFit,
                "A Rakatan with his tall cone and a Gungan with his eyes on top of the skull put on no hat, only a helmet that shuts the whole head in, "
                + "and nobody with a snout, a trunk or tusks puts on a mask that lies over the mouth. Off = everybody can. Takes effect at once; "
                + "nobody takes off a hat that is already on.");
            l.CheckboxLabeled("Hair shows below a hat", ref PaintedClothesSettings.hairUnderHats,
                "Every hairstyle is pressed under the hat or helmet that lies on it: nothing stands out beside the shell, long hair hangs down close to "
                + "the neck, and out of a closed helmet only long hair shows, at the nape. The pictures are made in memory when somebody first wears the two "
                + "together. Off = the game's way, no hair at all under a hat. Takes effect at once.");
            l.GapLine();
            l.Label("Take the black outline off the clothes of these mods:", tooltip:
                "The thick black line takes the colour of the cloth beside it, inner lines become soft folds and the flat drawing gets a round "
                + "shade. The clothes sit better beside the painted ones, but the result is rougher than a true repaint. It is made in memory "
                + "when somebody first wears the garment; no file of another mod changes. A garment that was drawn without an outline stays as "
                + "it is. Takes effect at once.");
            List<ModContentPack> mods = Wardrobe.ClothingMods;
            foreach (ModContentPack m in mods)
            {
                bool on = OutlineAnswers.On(m.PackageId), was = on;
                l.CheckboxLabeled("  " + m.Name, ref on);
                if (on != was) OutlineAnswers.Answer(new[] { m.PackageId }, on);
            }
            if (mods.Count == 0) l.Label("  No other mod with clothes is loaded.");
            else
            {
                if (l.ButtonText("All of them")) OutlineAnswers.Answer(mods.Select(m => m.PackageId), true);
                if (l.ButtonText("None of them")) OutlineAnswers.Answer(mods.Select(m => m.PackageId), false);
            }
            l.CheckboxLabeled("Ask me when a new mod with clothes joins the game", ref PaintedClothesSettings.ask,
                "One question for all new mods together, in the next game that you play. Off = new mods stay as drawn, and you choose here.");
            if (mods.Any(m => OutlineAnswers.On(m.PackageId)))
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
            }
            l.GapLine();
            l.Label(Wardrobe.Status);
            height = l.CurHeight + 20f;
            l.End();
            Widgets.EndScrollView();
            if (painted != PaintedClothesSettings.painted || fuller != PaintedClothesSettings.fuller || closed != PaintedClothesSettings.closedHelmets || hair != PaintedClothesSettings.hairUnderHats || off != OutlineAnswers.off.Count)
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
