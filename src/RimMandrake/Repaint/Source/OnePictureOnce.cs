using System;
using System.Collections.Generic;
using HarmonyLib;
using Verse;

namespace RimMandrake.Repaint
{
    /// The game reads a folder of pictures (the sizes of a stack, the kinds of a meal, the variants of a rock) from every mod AND from its own data, and
    /// keeps both pictures of one name. A folder of 9 meal pictures that this mod paints again counts 18: Graphic_MealVariants then throws
    /// NotImplementedException, and a stack of three sizes shows the size for one item when it holds more. Each picture counts once here.
    public class RepaintMod : Mod
    {
        public RepaintMod(ModContentPack content) : base(content)
        {
            new Harmony("mandrake.rm.repaint").PatchAll();
        }
    }

    [HarmonyPatch(typeof(Graphic_Collection), nameof(Graphic_Collection.Init))]
    public static class OnePictureOnce
    {
        public static void Postfix(ref Graphic[] ___subGraphics)
        {
            if (___subGraphics == null || ___subGraphics.Length < 2)
                return;
            var seen = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
            var once = new List<Graphic>(___subGraphics.Length);
            foreach (Graphic g in ___subGraphics)
                if (g == null || g.path == null || seen.Add(g.GetType().FullName + "|" + g.path))
                    once.Add(g);
            if (once.Count < ___subGraphics.Length)
                ___subGraphics = once.ToArray();
        }

        /// For repaint_live.py: "def=drawn/found" of each named thing, where drawn is how many pictures its graphic holds and found is how many the game finds in the folder.
        public static string Count(string defNames)
        {
            var said = new List<string>();
            foreach (string name in defNames.Split(' '))
            {
                GraphicData data = DefDatabase<ThingDef>.GetNamedSilentFail(name)?.graphicData;
                Graphic g = data?.Graphic;
                while (g is Graphic_RandomRotated turned)
                    g = AccessTools.Field(typeof(Graphic_RandomRotated), "subGraphic").GetValue(turned) as Graphic;
                var held = g is Graphic_Collection ? AccessTools.Field(typeof(Graphic_Collection), "subGraphics").GetValue(g) as Graphic[] : null;
                int found = 0;
                if (held != null)
                    foreach (UnityEngine.Texture2D _ in ContentFinder<UnityEngine.Texture2D>.GetAllInFolder(data.texPath))
                        found++;
                said.Add(name + "=" + (held == null ? "none" : held.Length + "/" + found));
            }
            return string.Join(" ", said);
        }
    }
}
