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
    }
}
