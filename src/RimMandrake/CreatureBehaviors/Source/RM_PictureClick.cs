using System;
using System.Collections.Generic;
using HarmonyLib;
using RimWorld;
using UnityEngine;
using Verse;

namespace RimMandrake.CreatureBehaviors
{
    /// <summary>
    /// His walk of 2026-12-24: "I cannot select the white plant that casts shade (fix this)". The game finds a plant only on its
    /// one root cell, however wide it is drawn: an ollim is drawn 4 to 10 cells wide, so nearly every click on it hit bare
    /// sand. Now a click on any painted part of a big plant, or of a standing piece drawn past its own cells (a skeleton, a
    /// wreck), finds it, and one on bare sand past its own cells does not (RM_SilhouetteShade.PictureHit, the same shape that
    /// throws its shadow). Its selection brackets wrap its picture. A def that already brings its own click box (Huge
    /// Things) is left to that box.
    /// </summary>
    [StaticConstructorOnStartup]
    public static class RM_PictureClick
    {
        /// <summary>A plant drawn smaller than this is found on its own cell.</summary>
        private const float MinDrawn = 1.5f;
        /// <summary>The widest picture looked for: half of it to each side, all of it to the south of the click.</summary>
        private const int Reach = 16;

        static RM_PictureClick()
        {
            try
            {
                Harmony h = new Harmony("mandrake.rm.creaturebehaviors.pictureclick");
                h.Patch(AccessTools.Method(typeof(GenUI), nameof(GenUI.ThingsUnderMouse)),
                    postfix: new HarmonyMethod(typeof(RM_PictureClick), nameof(Postfix_ThingsUnderMouse)));
                h.Patch(AccessTools.PropertyGetter(typeof(Thing), nameof(Thing.CustomRectForSelector)),
                    postfix: new HarmonyMethod(typeof(RM_PictureClick), nameof(Postfix_SelectorRect)));
            }
            catch (Exception e)
            {
                Log.Warning("[RM CreatureBehaviors] clicking a big plant by its picture is off: " + e.Message);
            }
        }

        private static bool On => RM_CreatureBehaviorsSettings.pictureClickEnabled && RM_SilhouetteMasks.CanRead;

        private static bool TryPicture(Thing t, out RM_SilCast c)
        {
            c = default(RM_SilCast);
            ThingDef d = t.def;
            if (!d.selectable || d.hasCustomRectForSelector || d.graphicData == null) return false;
            if (t is Plant p)
            {
                return d.plant.maxMeshCount == 1 && RM_MapComponent_ShadeGrid.DrawnSizeNow(p) >= MinDrawn && RM_SilhouetteMasks.TryPlant(p, out c);
            }
            return t is Building && d.HasComp(typeof(RM_CompShadeGear)) && RM_SilhouetteMasks.TryBuilding(t, out c);
        }

        public static void Postfix_ThingsUnderMouse(Vector3 clickPos, TargetingParameters clickParams, ITargetingSource source, List<Thing> __result)
        {
            Map map = Find.CurrentMap;
            if (!On || map == null || __result == null) return;
            IntVec3 at = clickPos.ToIntVec3();
            CellRect look = CellRect.FromLimits(at.x - Reach / 2, at.z - Reach, at.x + Reach / 2, at.z + 2).ClipInsideMap(map);
            // North to south: each hit goes in front of the last, so the most southern picture, drawn in front, is first.
            for (int z = look.maxZ; z >= look.minZ; z--)
            {
                for (int x = look.minX; x <= look.maxX; x++)
                {
                    List<Thing> here = map.thingGrid.ThingsListAtFast(new IntVec3(x, 0, z));
                    for (int i = 0; i < here.Count; i++)
                    {
                        Thing t = here[i];
                        if (!(t is Plant) && !(t is Building) || t.Position.x != x || t.Position.z != z) continue;
                        if (!TryPicture(t, out RM_SilCast c) || __result.Contains(t) || !clickParams.CanTarget(t, source)) continue;
                        if (!RM_SilhouetteShade.PictureHit(c, clickPos.x, clickPos.z)) continue;
                        int put = 0;
                        while (put < __result.Count && (__result[put] is Pawn || __result[put].def.category == ThingCategory.Item
                            || __result[put].Position.z < z)) put++;
                        __result.Insert(put, t);
                    }
                }
            }
        }

        public static void Postfix_SelectorRect(Thing __instance, ref CellRect? __result)
        {
            if (__result.HasValue || !(__instance is Plant) || !__instance.Spawned || !On || !TryPicture(__instance, out RM_SilCast c)) return;
            float u0 = c.flip ? 1f - c.mask.u1 : c.mask.u0, u1 = c.flip ? 1f - c.mask.u0 : c.mask.u1;
            __result = CellRect.FromLimits(Mathf.FloorToInt(c.quadX + u0 * c.sizeX), Mathf.FloorToInt(c.quadZ + c.mask.v0 * c.sizeZ),
                Mathf.CeilToInt(c.quadX + u1 * c.sizeX) - 1, Mathf.CeilToInt(c.quadZ + c.mask.v1 * c.sizeZ) - 1);
        }
    }
}
