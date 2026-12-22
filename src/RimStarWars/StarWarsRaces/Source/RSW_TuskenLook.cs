using System.Collections.Generic;
using HarmonyLib;
using RimWorld;
using UnityEngine;
using Verse;

namespace RimMandrake.StarWars.Races
{
    /// <summary>What a Tusken wears as part of its body: `texRoot` + a name chosen by sex, age and build, and one cloth dye a
    /// pawn from the list for its kind. The textures' masks (…m.png) hold the cloth only, so leather and metal keep their paint.</summary>
    public class RSW_TuskenNodeProperties : PawnRenderNodeProperties
    {
        public string texRoot;
        public bool head;
        /// <summary>How many male masks there are (Head_MaleA, Head_MaleB, ...).</summary>
        public int maleMasks = 1;
        public List<Color> maleCloth;
        public List<Color> femaleCloth;
        public List<Color> childCloth;
    }

    /// <summary>The Tusken mask (head) or wraps (body). A pawn keeps its mask and its dye for life: both come from its id.</summary>
    public class RSW_TuskenNode : PawnRenderNode
    {
        private RSW_TuskenNodeProperties TP => (RSW_TuskenNodeProperties)props;

        public RSW_TuskenNode(Pawn pawn, PawnRenderNodeProperties props, PawnRenderTree tree) : base(pawn, props, tree) { }

        /// <summary>The mask is painted on the head's own canvas, so it takes the head's mesh (a child's is smaller).</summary>
        public override GraphicMeshSet MeshSetFor(Pawn pawn)
        {
            return TP.head ? HumanlikeMeshPoolUtility.GetHumanlikeHeadSetForPawn(pawn) : base.MeshSetFor(pawn);
        }

        public override Graphic GraphicFor(Pawn pawn) => Look(pawn, TP);

        /// <summary>The mask or wraps this pawn wears; null for the mask of a pawn with no head.</summary>
        public static Graphic Look(Pawn pawn, RSW_TuskenNodeProperties TP)
        {
            if (TP.head && !pawn.health.hediffSet.HasHead) return null;
            return GraphicDatabase.Get<Graphic_Multi>(PathFor(pawn, TP), ShaderDatabase.CutoutComplex, Vector2.one, DyeFor(pawn, TP));
        }

        /// <summary>The look the pawn's active genes give its head or its body; null when none of them is a Tusken's.</summary>
        public static Graphic FromGenes(Pawn pawn, bool head)
        {
            RSW_TuskenNodeProperties p = PropsOf(pawn, head);
            return p == null ? null : Look(pawn, p);
        }

        public static bool IsTusken(Pawn pawn) => PropsOf(pawn, false) != null;

        private static RSW_TuskenNodeProperties PropsOf(Pawn pawn, bool head)
        {
            if (pawn?.genes == null) return null;
            foreach (Gene gene in pawn.genes.GenesListForReading)
            {
                if (gene.def.renderNodeProperties == null || !gene.Active) continue;
                foreach (PawnRenderNodeProperties p in gene.def.renderNodeProperties)
                {
                    if (p is RSW_TuskenNodeProperties t && t.head == head) return t;
                }
            }
            return null;
        }

        /// <summary>A Tusken wears a shirt, trousers, desert wraps, a hat or a gas mask UNDER its own wraps and mask, so none is drawn. A
        /// coat, armour or a pack worn over everything is drawn, and so are a man's Tusken robe (the Tusken masks and robes are cut
        /// for men) and a helmet that replaces the whole head. Nothing is drawn over a swaddled baby.</summary>
        public static bool WornBeneath(Apparel apparel)
        {
            Pawn wearer = apparel?.Wearer;
            if (!IsTusken(wearer)) return false;
            ApparelProperties a = apparel.def.apparel;
            if (WornOnHead(apparel))
                return IsTuskenMade(apparel) || !a.renderSkipFlags.NotNullAndContains(RenderSkipFlagDefOf.Head);
            if (IsTuskenMade(apparel)) return wearer.gender == Gender.Female || IsYoung(wearer);
            return wearer.DevelopmentalStage.Baby() || a.LastLayer == ApparelLayerDefOf.OnSkin || a.LastLayer == ApparelLayerDefOf.Middle;
        }

        private static bool IsTuskenMade(Apparel apparel) => Tagged(apparel, "SaV_apparel_tusken") || Tagged(apparel, "ORTusken");

        private static bool WornOnHead(Apparel apparel) =>
            apparel.def.apparel.LastLayer == ApparelLayerDefOf.Overhead || apparel.def.apparel.LastLayer == ApparelLayerDefOf.EyeCover;

        private static bool Tagged(Apparel apparel, string tag) => apparel.def.apparel.tags.NotNullAndContains(tag);

        public override Color ColorFor(Pawn pawn) => DyeFor(pawn, TP);

        private static string PathFor(Pawn pawn, RSW_TuskenNodeProperties TP)
        {
            bool young = IsYoung(pawn), woman = pawn.gender == Gender.Female;
            if (TP.head)
            {
                if (young) return TP.texRoot + "Head_Child";
                if (woman) return TP.texRoot + "Head_Female";
                return TP.texRoot + "Head_Male" + (char)('A' + Roll(pawn, 7919, TP.maleMasks));
            }
            if (young) return TP.texRoot + (pawn.DevelopmentalStage.Baby() ? "Body_Baby" : "Body_Child");
            string build = pawn.story?.bodyType?.defName;
            if (build != "Thin" && build != "Fat" && build != "Hulk") build = woman || build == "Female" ? "Female" : "Male";
            return TP.texRoot + (woman ? "Shroud_" : "Wraps_") + build;
        }

        private static Color DyeFor(Pawn pawn, RSW_TuskenNodeProperties TP)
        {
            if (pawn.Drawer.renderer.StatueColor is Color stone) return stone;
            List<Color> dyes = IsYoung(pawn) ? TP.childCloth : pawn.gender == Gender.Female ? TP.femaleCloth : TP.maleCloth;
            Color c = dyes.NullOrEmpty() ? Color.white : dyes[Roll(pawn, 104729, dyes.Count)];
            if (!TP.head && pawn.apparel != null)
            {
                // The wraps take the dye of the robe worn over them, or they show as a rim of another colour.
                foreach (Apparel worn in pawn.apparel.WornApparel)
                    if (IsTuskenMade(worn) && !WornOnHead(worn) && pawn.gender != Gender.Female && !IsYoung(pawn)) c = worn.DrawColor;
            }
            return pawn.Drawer.renderer.CurRotDrawMode == RotDrawMode.Rotting ? PawnRenderUtility.GetRottenColor(c) : c;
        }

        private static bool IsYoung(Pawn pawn) => !pawn.DevelopmentalStage.Adult();

        private static int Roll(Pawn pawn, int salt, int count)
        {
            return count < 2 ? 0 : (Gen.HashCombineInt(pawn.thingIDNumber, salt) & 0x7fffffff) % count;
        }
    }

    /// <summary>A Tusken's body and head ARE its wraps and mask: the bare body's outline is wider than the cloth in some
    /// facings and showed as a black rim behind it, and a skeleton showed through. Nothing of the pawn beneath is drawn.</summary>
    [HarmonyPatch(typeof(PawnRenderNode_Body), nameof(PawnRenderNode_Body.GraphicFor))]
    internal static class RSW_TuskenBody
    {
        private static void Postfix(Pawn pawn, ref Graphic __result)
        {
            if (__result != null) __result = RSW_TuskenNode.FromGenes(pawn, false) ?? __result;
        }
    }

    /// <summary>The head's half of RSW_TuskenBody.</summary>
    [HarmonyPatch(typeof(PawnRenderNode_Head), nameof(PawnRenderNode_Head.GraphicFor))]
    internal static class RSW_TuskenHead
    {
        private static void Postfix(Pawn pawn, ref Graphic __result)
        {
            if (__result != null) __result = RSW_TuskenNode.FromGenes(pawn, true) ?? __result;
        }
    }

    /// <summary>A body gene (RSW_Body_gaunt) paints a bare body as "fur" under the clothes: not on a Tusken.</summary>
    [HarmonyPatch(typeof(PawnRenderNode_Fur), nameof(PawnRenderNode_Fur.GraphicFor))]
    internal static class RSW_TuskenFur
    {
        private static void Postfix(Pawn pawn, ref Graphic __result)
        {
            if (__result != null && RSW_TuskenNode.IsTusken(pawn)) __result = null;
        }
    }

    /// <summary>A Tusken baby has its own swaddling (Body_Baby), so vanilla's coloured cloth is not drawn over it.</summary>
    [HarmonyPatch(typeof(ChildcareUtility), nameof(ChildcareUtility.SwaddleBaby))]
    internal static class RSW_TuskenSwaddle
    {
        private static void Postfix(Pawn baby, ref bool __result)
        {
            if (__result && RSW_TuskenNode.IsTusken(baby)) __result = false;
        }
    }

    /// <summary>What a Tusken wears beneath its wraps is not drawn (RSW_TuskenNode.WornBeneath).</summary>
    [HarmonyPatch(typeof(ApparelGraphicRecordGetter), nameof(ApparelGraphicRecordGetter.TryGetGraphicApparel))]
    internal static class RSW_TuskenApparel
    {
        private static void Postfix(Apparel apparel, ref bool __result)
        {
            if (__result && RSW_TuskenNode.WornBeneath(apparel)) __result = false;
        }
    }
}
