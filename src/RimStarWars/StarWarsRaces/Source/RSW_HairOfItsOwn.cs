using System.Collections.Generic;
using HarmonyLib;
using RimWorld;
using Verse;

namespace RimMandrake.StarWars.Races
{
    /// <summary>On a gene of a people whose head no human hairstyle fits: a part of them grows hair of its own, painted for that head, and nobody else can wear it.
    /// The game draws lots among all hairstyles by the taste of a faith and a culture, which say nothing of these, so the share stands here.</summary>
    public class RSW_HairOfItsOwn : DefModExtension
    {
        public string styleTag;                                     // every hairstyle with this tag is theirs
        public float share = .35f;                                  // so many of them have hair; the others are bald

        public override IEnumerable<string> ConfigErrors()
        {
            if (styleTag.NullOrEmpty()) yield return "RSW_HairOfItsOwn: no styleTag";
            if (share < 0f || share > 1f) yield return "RSW_HairOfItsOwn: share is no part of one";
        }
    }

    [StaticConstructorOnStartup]
    internal static class RSW_HairOfItsOwnRule
    {
        private static readonly Dictionary<GeneDef, RSW_HairOfItsOwn> genes = new Dictionary<GeneDef, RSW_HairOfItsOwn>();
        private static readonly Dictionary<string, List<HairDef>> styles = new Dictionary<string, List<HairDef>>();

        static RSW_HairOfItsOwnRule()
        {
            foreach (GeneDef g in DefDatabase<GeneDef>.AllDefsListForReading)
                if (g.GetModExtension<RSW_HairOfItsOwn>() is RSW_HairOfItsOwn own && !own.styleTag.NullOrEmpty())
                {
                    genes[g] = own;
                    styles[own.styleTag] = DefDatabase<HairDef>.AllDefsListForReading.FindAll(h => h.styleTags.NotNullAndContains(own.styleTag));
                }
        }

        private static RSW_HairOfItsOwn Of(Pawn pawn)
        {
            if (pawn?.genes == null || genes.Count == 0) return null;
            List<Gene> all = pawn.genes.GenesListForReading;
            for (int i = 0; i < all.Count; i++) if (all[i].Active && genes.TryGetValue(all[i].def, out RSW_HairOfItsOwn own)) return own;
            return null;
        }

        /// <summary>The hair a new person of such a people gets; null when the rule has nothing to say.</summary>
        internal static HairDef Drawn(Pawn pawn)
        {
            RSW_HairOfItsOwn own = pawn.kindDef?.forcedHair == null ? Of(pawn) : null;
            if (own == null) return null;
            return RSW_StarWarsRacesSettings.rakataHair && Rand.Chance(own.share) && styles[own.styleTag].TryRandomElement(out HairDef hair) ? hair : HairDefOf.Bald;
        }

        internal static bool Owned(HairDef hair)
        {
            if (hair?.styleTags == null || styles.Count == 0) return false;
            for (int i = 0; i < hair.styleTags.Count; i++) if (styles.ContainsKey(hair.styleTags[i])) return true;
            return false;
        }

        internal static bool Fits(Pawn pawn, StyleItemDef item)
        {
            if (!(item is HairDef) || item.styleTags == null) return true;
            foreach (string tag in item.styleTags) if (styles.ContainsKey(tag)) return Of(pawn)?.styleTag == tag;
            return true;
        }
    }

    [HarmonyPatch(typeof(PawnStyleItemChooser), nameof(PawnStyleItemChooser.RandomHairFor))]
    internal static class RSW_DrawsItsOwnHair
    {
        private static void Postfix(Pawn pawn, ref HairDef __result) => __result = RSW_HairOfItsOwnRule.Drawn(pawn) ?? __result;
    }

    [HarmonyPatch(typeof(Pawn_GeneTracker), nameof(Pawn_GeneTracker.StyleItemAllowed))]
    internal static class RSW_NobodyElsesHair
    {
        private static void Postfix(Pawn ___pawn, StyleItemDef styleItem, ref bool __result) => __result = __result && RSW_HairOfItsOwnRule.Fits(___pawn, styleItem);
    }

    /// <summary>A mod that paints people anew draws its own human hairstyle for each one it does not know: long human hair lay round the cone of a Rakatan. This runs after it.</summary>
    [HarmonyPatch(typeof(PawnRenderNode_Hair), nameof(PawnRenderNode_Hair.GraphicFor))]
    internal static class RSW_KeepsItsOwnHair
    {
        [HarmonyPriority(Priority.Last)]
        private static void Postfix(PawnRenderNode_Hair __instance, Pawn pawn, ref Graphic __result)
        {
            if (__result != null && RSW_HairOfItsOwnRule.Owned(pawn.story?.hairDef)) __result = pawn.story.hairDef.GraphicFor(pawn, __instance.ColorFor(pawn));
        }
    }
}
