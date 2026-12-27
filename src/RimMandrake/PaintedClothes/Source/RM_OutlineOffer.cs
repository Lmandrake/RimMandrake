using System;
using System.Collections.Generic;
using System.Linq;
using Verse;

namespace RimMandrake.PaintedClothes
{
    // The one question about clothing mods that this player has not been asked about: shown in a running game, new or loaded,
    // when no other window holds the game. Its answer stands in the mod settings, so the question never comes back, and no
    // save holds anything of it.
    public static class OutlineOffer
    {
        private static bool settled;                               // nothing left to ask before the next start of the game: mods change only then

        // Every frame, from Wardrobe.AfterUpdate.
        public static void Look()
        {
            if (settled || !PaintedClothesSettings.ask || Current.ProgramState != ProgramState.Playing || Find.WindowStack.WindowsForcePause
                || LongEventHandler.AnyEventNowOrWaiting) return;
            try
            {
                List<ModContentPack> mods = New();
                if (mods.Count == 0) settled = true; else Find.WindowStack.Add(Question(mods));
            }
            catch (Exception e)                                    // else it would stop every frame of the game
            {
                settled = true;
                Log.Error(Wardrobe.LogTag + " could not ask about the clothes of other mods; they stay as drawn: " + e);
            }
        }

        private static List<ModContentPack> New()
        {
            var ids = new HashSet<string>(OutlineAnswers.Unasked(Wardrobe.ClothingMods.Select(m => m.PackageId)));
            return Wardrobe.ClothingMods.Where(m => ids.Contains(m.PackageId)).ToList();
        }

        private static Dialog_MessageBox Question(List<ModContentPack> mods)
        {
            bool one = mods.Count == 1;
            string text = (one ? "New here: the clothes of the mod " + mods[0].Name + "." : "New here: the clothes of these mods.\n\n" + string.Join("\n", mods.Select(m => "  - " + m.Name)))
                + "\n\nPainted Clothes can take the black outline off " + (one ? "its" : "their")
                + " clothes, so that they sit better beside the painted ones. The result is rougher than a true repaint."
                + "\n\nYou can change this for each mod at any time: Options, Mod options, RimMandrake Painted Clothes.";
            return new Dialog_MessageBox(text, "Take the outline off", () => Say(mods, true), "Leave them as drawn", () => Say(mods, false), "Clothes of another mod");
        }

        private static void Say(List<ModContentPack> mods, bool takeOff)
        {
            OutlineAnswers.Answer(mods.Select(m => m.PackageId), takeOff);
            LoadedModManager.GetMod<PaintedClothesMod>().GetSettings<PaintedClothesSettings>().Write();
            if (takeOff) Wardrobe.Changed(false);
        }

        // For the live test: which mods the question would name now.
        public static string Asks(string _) => (settled ? "settled; " : "") + string.Join(", ", New().Select(m => m.Name));
    }
}
