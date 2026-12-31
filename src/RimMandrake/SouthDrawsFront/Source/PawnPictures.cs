using System;
using System.Collections.Generic;
using UnityEngine;
using Verse;
using K = RimMandrake.SouthDrawsFront.SouthDrawsFrontKernel;

namespace RimMandrake.SouthDrawsFront
{
    // A pawn's own pictures. Vanilla spreads them over 110 node layers and tilts each mesh. In a row there is room for about forty
    // heights that the graphics card can tell apart, so they are numbered from the body up: same order, one node layer apart, flat.
    public static class PawnPictures
    {
        /// <summary>How many cells a pawn's picture is across.</summary>
        public static float Cells(Pawn pawn)
        {
            if (pawn?.RaceProps == null)
                return 0f;
            if (pawn.RaceProps.Humanlike)
                return 1.5f;   // MeshPool.HumanlikeBodyWidth
            if (pawn.ageTracker == null || pawn.kindDef?.lifeStages.NullOrEmpty() != false)
                return 0f;
            PawnKindLifeStage stage = pawn.ageTracker.CurKindLifeStage;
            GraphicData g = pawn.gender == Gender.Female && stage?.femaleGraphicData != null ? stage.femaleGraphicData : stage?.bodyGraphicData;
            return g == null ? 0f : Mathf.Max(g.drawSize.x, g.drawSize.y);
        }


        [ThreadStatic] private static float[] heights;

        /// <summary>Runs in the parallel draw phase, once per pawn in view: arithmetic only. The list goes back to front too, because
        /// pictures that lie so close are painted in the order they are sent.</summary>
        public static void ParallelPreDrawPostfix(PawnDrawParms parms, List<PawnGraphicDrawRequest> ___drawRequests)
        {
            int n = ___drawRequests.Count;
            if (!SouthDrawsFrontSettings.southDrawsFront || parms.Portrait || parms.DrawNow || n == 0)
                return;
            // Insertion sort: the list is short and nearly in order; equal heights keep their order.
            for (int i = 1; i < n; i++)
            {
                PawnGraphicDrawRequest r = ___drawRequests[i];
                float y = r.preDrawnComputedMatrix.m13;
                int j = i - 1;
                for (; j >= 0 && ___drawRequests[j].preDrawnComputedMatrix.m13 > y; j--)
                    ___drawRequests[j + 1] = ___drawRequests[j];
                if (j + 1 != i)
                    ___drawRequests[j + 1] = r;
            }
            float body = parms.matrix.m13;
            if (heights == null || heights.Length < n)
                heights = new float[n + 16];
            int zero = 0;   // the first picture that does not lie under the body
            while (zero < n && ___drawRequests[zero].preDrawnComputedMatrix.m13 < body - Same)
                zero++;
            Number(___drawRequests, zero, n, body);
            int below = 0;
            for (int i = zero - 1; i >= 0; i--)
            {
                float y = ___drawRequests[i].preDrawnComputedMatrix.m13;
                if (i == zero - 1 || ___drawRequests[i + 1].preDrawnComputedMatrix.m13 - y > Same)
                    below--;
                heights[i] = body + below * K.NodeUnit;
            }
            for (int i = 0; i < n; i++)
            {
                PawnGraphicDrawRequest r = ___drawRequests[i];
                r.preDrawnComputedMatrix.m13 = heights[i];
                r.preDrawnComputedMatrix.m11 *= K.FlatMesh;
                ___drawRequests[i] = r;
            }
        }

        private const float Same = K.NodeUnit * 0.02f;

        private static void Number(List<PawnGraphicDrawRequest> requests, int from, int n, float body)
        {
            int rank = 0;
            for (int i = from; i < n; i++)
            {
                float y = requests[i].preDrawnComputedMatrix.m13;
                if (i == from)
                    rank = y > body + Same ? 1 : 0;
                else if (y - requests[i - 1].preDrawnComputedMatrix.m13 > Same)
                    rank++;
                heights[i] = body + rank * K.NodeUnit;
            }
        }
    }
}
