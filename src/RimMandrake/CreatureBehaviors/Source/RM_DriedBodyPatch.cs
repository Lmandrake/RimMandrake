using System;
using HarmonyLib;
using UnityEngine;
using Verse;

namespace RimMandrake.CreatureBehaviors
{
    /// <summary>
    /// A dried animal body always shows. PawnRenderNode_AnimalPart.GraphicFor (read 2026-12-25) returns nothing for a
    /// dried body whose life stage names no dessicatedBodyGraphicData, so the corpse lies on the map unseen. Such a body
    /// is drawn with its dead picture (its living one if it has none) in a dried, leathery colour. A kind that names a
    /// dried picture is untouched. A missing target logs once and leaves the rule off.
    /// </summary>
    [StaticConstructorOnStartup]
    public static class RM_DriedBodyPatch
    {
        /// <summary>Paler and browner than the game's rotting colour, so the two stages read apart.</summary>
        public static readonly Color DriedTint = new Color(0.74f, 0.64f, 0.50f);

        static RM_DriedBodyPatch()
        {
            try
            {
                new Harmony("mandrake.rm.creaturebehaviors.driedbody").Patch(
                    AccessTools.Method(typeof(PawnRenderNode_AnimalPart), nameof(PawnRenderNode_AnimalPart.GraphicFor)),
                    postfix: new HarmonyMethod(typeof(RM_DriedBodyPatch), nameof(Postfix)));
            }
            catch (Exception e)
            {
                Log.Warning("[RimMandrake.CreatureBehaviors] 'a dried body always shows' is off, its patch failed: " + e.Message);
            }
        }

        public static void Postfix(Pawn pawn, ref Graphic __result)
        {
            if (__result != null || pawn == null || !pawn.Dead || !pawn.RaceProps.Animal
                || pawn.Drawer.renderer.CurRotDrawMode != RotDrawMode.Dessicated)
            {
                return;
            }
            PawnKindLifeStage stage = pawn.ageTracker.CurKindLifeStage;
            if (stage == null || stage.dessicatedBodyGraphicData != null)
            {
                return;
            }
            bool female = pawn.gender == Gender.Female;
            GraphicData body = (female ? stage.femaleCorpseGraphicData : null) ?? stage.corpseGraphicData
                ?? (female ? stage.femaleGraphicData : null) ?? stage.bodyGraphicData;
            Graphic g = body?.Graphic;
            if (g == null)
            {
                return;
            }
            Shader shader = g.Shader == ShaderDatabase.CutoutComplex ? ShaderDatabase.Cutout : g.Shader;
            __result = g.GetColoredVersion(shader, g.Color * DriedTint, g.ColorTwo * DriedTint);
        }
    }
}
