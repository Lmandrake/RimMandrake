using System.Collections.Generic;
using HarmonyLib;
using RimWorld;
using UnityEngine;
using Verse;

namespace RimMandrake.StarWars.Races
{
    /// <summary>Where the eyes are on a head picture of ours, in the units of BodyTypeDef.woundAnchors: the game puts an eye gene, a bionic
    /// eye and an eye wound at the anchors of the BODY type, which are made for a human face. `east` is the seen eye; west is its mirror.</summary>
    public class RSW_PaintedEyes : DefModExtension
    {
        public Vector3 southRight;
        public Vector3 southLeft;
        public Vector3 east;

        public override IEnumerable<string> ConfigErrors()
        {
            if (southRight.x >= southLeft.x) yield return "RSW_PaintedEyes: southRight must be left of southLeft on the picture";
            if (east == Vector3.zero) yield return "RSW_PaintedEyes: no east place";
        }
    }

    [HarmonyPatch(typeof(PawnDrawUtility), nameof(PawnDrawUtility.CalcAnchorData))]
    internal static class RSW_EyesOnPaintedHead
    {
        private static void Postfix(Pawn pawn, BodyTypeDef.WoundAnchor anchor, Rot4 pawnRot, ref Vector3 anchorOffset)
        {
            bool right = anchor.tag == "RightEye";
            if (!right && anchor.tag != "LeftEye") return;
            RSW_PaintedEyes eyes = pawn.story?.headType?.GetModExtension<RSW_PaintedEyes>();
            if (eyes == null || !pawn.DevelopmentalStage.Adult()) return;
            if (pawnRot == Rot4.South) anchorOffset = right ? eyes.southRight : eyes.southLeft;
            else if (pawnRot == Rot4.East) anchorOffset = eyes.east;
            else if (pawnRot == Rot4.West) anchorOffset = new Vector3(-eyes.east.x, eyes.east.y, eyes.east.z);
        }
    }

    /// <summary>The game's face tattoos are drawn for a flat human face: on an alien's painted head they lie across snout, eyes and mask.</summary>
    [HarmonyPatch(typeof(PawnRenderNode_Tattoo_Head), nameof(PawnRenderNode_Tattoo_Head.GraphicFor))]
    internal static class RSW_NoFaceTattooOnAlien
    {
        /// <summary>Every head picture of an alien race of this mod is under this folder; a human face is not.</summary>
        internal const string HeadFolder = "RimMandrakeSW/";

        private static void Postfix(Pawn pawn, ref Graphic __result)
        {
            if (__result == null || RSW_StarWarsRacesSettings.faceTattoosOnAliens) return;
            string path = pawn.story?.headType?.graphicPath;
            if (path != null && path.StartsWith(HeadFolder)) __result = null;
        }
    }
}
