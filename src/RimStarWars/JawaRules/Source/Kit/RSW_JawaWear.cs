using RimWorld;
using UnityEngine;
using Verse;

namespace RimMandrake.StarWars.JawaRules
{
    /// <summary>The Jawa robe and hood fit only a Jawa, and the tool rack fits only a small body.</summary>
    public static class Patch_CutForSmall
    {
        public const float LargestBody = 0.8f;

        public static void Postfix(Thing thing, Pawn pawn, ref string cantReason, ref bool __result)
        {
            if (!__result || pawn == null || !thing.def.IsApparel) return;
            bool jawaOnly = JawaKit.IsKit(thing.def);
            if (!jawaOnly && JawaKit.KindOf(thing.def) != JawaGear.Rack) return;
            if (JawaKit.IsJawa(pawn) || !jawaOnly && pawn.BodySize <= LargestBody) return;
            cantReason = (jawaOnly ? "RSW_JawaKit_CutForSmall" : "RSW_JawaKit_RackTooSmall").Translate();
            __result = false;
        }
    }

    /// <summary>A robe or a hood on a kit layer has no worn picture of its own on a Jawa: the kit draws him whole. The Armoury's hood was made for the
    /// game's headgear layer, which has one picture for every body: on a tall person the game would now ask for one for each body, and there is none.</summary>
    public static class Patch_KitDrawsIt
    {
        public static bool Prefix(Apparel apparel, bool forStatue, ref ApparelGraphicRecord rec, ref bool __result)
        {
            ApparelLayerDef layer = apparel.def.apparel.LastLayer;
            if (layer != JawaKitDefOf.RSW_JawaRobeLayer && layer != JawaKitDefOf.RSW_JawaHoodLayer) return true;
            rec = new ApparelGraphicRecord(null, null);
            __result = false;
            if (apparel.Wearer != null && JawaKit.IsJawa(apparel.Wearer)) return false;
            if (layer == JawaKitDefOf.RSW_JawaRobeLayer || apparel.WornGraphicPath.NullOrEmpty()) return true;
            Shader shader = !forStatue && apparel.def.apparel.useWornGraphicMask ? ShaderDatabase.CutoutComplex : ShaderDatabase.Cutout;
            rec = new ApparelGraphicRecord(GraphicDatabase.Get<Graphic_Multi>(apparel.WornGraphicPath, shader, apparel.def.graphicData.drawSize, apparel.DrawColor), apparel);
            __result = true;
            return false;
        }
    }

    /// <summary>The game puts a statue's clothes on its figure without saying whose they are. A Jawa's are told, so that the kit draws him whole, in
    /// the statue's own stone or metal.</summary>
    public static class Patch_StatueWearer
    {
        public static void Prefix(Pawn ___pawn)
        {
            if (___pawn?.apparel == null || !JawaKit.IsJawa(___pawn)) return;
            ThingOwner own = ___pawn.apparel.GetDirectlyHeldThings();
            foreach (Apparel a in ___pawn.apparel.WornApparel) if (a.holdingOwner == null) a.holdingOwner = own;
        }
    }

    /// <summary>Nobody who is no Jawa comes into the world in a Jawa's robe or hood.</summary>
    public static class Patch_BornInJawaCloth
    {
        public static void Postfix(ThingStuffPair pair, Pawn pawn, ref bool __result)
        {
            if (__result && JawaKit.IsKit(pair.thing) && !JawaKit.IsJawa(pawn)) __result = false;
        }
    }

    /// <summary>Nobody picks a garment that is not cut for him, and nobody straps on a tool rack that he was not told to wear: it slows him.</summary>
    public static class Patch_NotByHimself
    {
        public static void Postfix(Pawn pawn, Apparel ap, ref float __result)
        {
            if (ap == null || pawn == null) return;
            if (JawaKit.KindOf(ap.def) == JawaGear.Rack || (JawaKit.IsKit(ap.def) && !JawaKit.IsJawa(pawn))) __result = -1000f;
        }
    }
}
