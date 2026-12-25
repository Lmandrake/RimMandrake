using System.Collections.Generic;
using RimWorld;
using UnityEngine;
using Verse;

namespace RimMandrake.SouthDrawsFront
{
    // Animals drawn larger than one cell, in the states vanilla gives no order (decompiled 1.6 and 1.7):
    //   * asleep or downed: PawnRenderer.GetBodyPos puts every one at AltitudeLayer.LayingPawn exactly, so two of them tie and
    //     every standing one covers them;
    //   * dead: Corpse.DynamicDrawPhaseAt adds the inner pawn's SeededYOffset, a random number, on a layer of its own.
    // Both take the altitude a standing pawn at the same place has. These hooks also run in the parallel draw phases: field
    // reads and arithmetic only.
    public static class LargeAnimals
    {
        /// <summary>A pawn of a non-humanlike race whose picture at its present life stage is larger than one cell.</summary>
        public static bool Is(Pawn pawn)
        {
            return Cells(pawn) > SouthDrawsFrontKernel.LargeSize;
        }

        public static float Cells(Pawn pawn)
        {
            if (pawn?.RaceProps == null || pawn.RaceProps.Humanlike || pawn.ageTracker == null || pawn.kindDef?.lifeStages.NullOrEmpty() != false)
                return 0f;
            PawnKindLifeStage stage = pawn.ageTracker.CurKindLifeStage;
            GraphicData g = pawn.gender == Gender.Female && stage?.femaleGraphicData != null ? stage.femaleGraphicData : stage?.bodyGraphicData;
            return g == null ? 0f : Mathf.Max(g.drawSize.x, g.drawSize.y);
        }

        public static void GetBodyPosPostfix(Pawn ___pawn, Vector3 drawLoc, PawnPosture posture, ref Vector3 __result)
        {
            if (posture == PawnPosture.Standing || !SouthDrawsFrontSettings.southDrawsFront || !___pawn.Spawned || !Is(___pawn))
                return;
            __result.y = drawLoc.y;   // Pawn_DrawTracker.DrawPos, already ordered
        }

        public static void CorpseDrawPrefix(Corpse __instance, ref Vector3 drawLoc)
        {
            if (!SouthDrawsFrontSettings.southDrawsFront || !__instance.Spawned)
                return;
            Pawn inner = __instance.InnerPawn;
            if (!Is(inner))
                return;
            // Vanilla adds SeededYOffset after this; take it out again.
            drawLoc.y = AltitudeLayer.Pawn.AltitudeFor() - inner.Drawer.SeededYOffset
                + SouthDrawsFrontKernel.PawnYOffset(drawLoc.x, drawLoc.z, __instance.Map.Size.z, 0f);
        }

        /// <summary>Squeeze an animal's picture into part of one row, so none of it draws over what stands in the next row
        /// south. Two things lift it: its own nodes (wounds on layer 3, a pack on 5, foam on 10), which one factor scales, so they
        /// keep their order; and the tilt of every pawn mesh, whose north edge is PawnMeshLift nearer the camera (1.5 rows of a
        /// 250-cell map), which is laid flat: two tilted pictures of different sizes in one row cross, and show stripes there.
        /// Animals of every size: beside a flat large one, a tilted small one would reach over it.
        /// </summary>
        public static void ParallelPreDrawPostfix(Pawn ___pawn, PawnDrawParms parms, List<PawnGraphicDrawRequest> ___drawRequests)
        {
            if (!SouthDrawsFrontSettings.southDrawsFront || parms.Portrait || parms.DrawNow || ___drawRequests.Count == 0 || Cells(___pawn) <= 0f)
                return;
            Map map = ___pawn.MapHeld;
            if (map == null)
                return;
            float baseY = parms.matrix.m13;
            for (int i = 0; i < ___drawRequests.Count; i++)
            {
                PawnGraphicDrawRequest r = ___drawRequests[i];
                r.preDrawnComputedMatrix.m11 *= SouthDrawsFrontKernel.FlatMesh;   // the mesh's own y
                ___drawRequests[i] = r;
            }
            float scale = SouthDrawsFrontKernel.StackScale(Height(___drawRequests, baseY), map.Size.z);
            if (scale >= 1f)
                return;
            for (int i = 0; i < ___drawRequests.Count; i++)
            {
                PawnGraphicDrawRequest r = ___drawRequests[i];
                r.preDrawnComputedMatrix.m13 = baseY + (r.preDrawnComputedMatrix.m13 - baseY) * scale;
                ___drawRequests[i] = r;
            }
        }

        /// <summary>How far the pictures of these nodes reach from baseY.</summary>
        internal static float Height(List<PawnGraphicDrawRequest> requests, float baseY)
        {
            float highest = 0f;
            for (int i = 0; i < requests.Count; i++)
                highest = Mathf.Max(highest, Mathf.Abs(requests[i].preDrawnComputedMatrix.m13 - baseY)
                    + SouthDrawsFrontKernel.PawnMeshLift * Mathf.Abs(requests[i].preDrawnComputedMatrix.m11));
            return highest;
        }
    }
}
