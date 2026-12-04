// Gimme Some Slack core: Verse-free (see CordMath.cs header).
// RIMMANDRAKE_FIX_GIMMESOMESLACK_GROUND_CORDS_FLAT_ON_ONE_SEVEN (owner, ArchBig, RimWorld 1.7.5028, 2026-12-04: "Those are scrapper cables, and
// now they read industrial"). A cord strand tiles its strip picture along its length: u runs from S0 * 4 up past 1, and the picture repeats.
// RimWorld 1.6 honoured the texture's wrapMode Repeat that CordMaterials sets. RimWorld 1.7 draws through Waylith, and its Map/Transparent
// ShaderDef declares `_MainTex` wrap Clamp (Defs/Core/ShaderDefs/Shaders.Map.xml, textureWrapOverrides); a wrap that the shader declares
// overrides the texture's own (UnityStubs Material.CurrentShaderDeclaresWrap). Then every u past 1 samples the picture's last column, and the
// whole cord draws as one flat line. So a ribbon never asks the sampler to wrap: it is cut where u crosses a whole number, and each run carries
// its own u in [0, 1]. The same texels are drawn under Repeat (1.6) and under Clamp (1.7), whatever the shader declares.
using System;
using System.Collections.Generic;

namespace RimMandrake.GimmeSomeSlack.Core
{
    internal static class UvRun
    {
        /// <summary>One vertex pair of a cut ribbon: on segment I (from point I-1 to point I) at fraction T (T = 1 is point I; the first
        /// station is point 0), with U the run's own u in [0, 1]. Opens = the pair starts a new run (no quad joins it to the pair before).</summary>
        internal struct Station
        {
            public int I;
            public double T, U;
            public bool Opens;
        }

        /// <summary>A crossing nearer to a point than this (in u) is taken at the point itself.</summary>
        public const double Eps = 1e-9;

        /// <summary>The stations of a ribbon whose points carry u (u[i] is never less than u[i - 1]): every point, plus a closing pair
        /// (U = 1) and an opening pair (U = 0) at each whole number that u crosses. Every station's U is in [0, 1].</summary>
        public static void Stations(IList<double> u, List<Station> res)
        {
            res.Clear();
            int n = u.Count;
            if (n == 0) return;
            double runBase = Math.Floor(u[0]);
            res.Add(new Station { I = 0, T = 1, U = Clamp01(u[0] - runBase), Opens = true });
            for (int i = 1; i < n; i++)
            {
                double u0 = u[i - 1], u1 = u[i];
                // every whole number past the run's start that this segment reaches or passes before its end point
                while (u1 > runBase + 1 + Eps)
                {
                    double k = runBase + 1;
                    double t = u1 - u0 > Eps ? (k - u0) / (u1 - u0) : 1;
                    if (t < 0) t = 0;
                    else if (t > 1) t = 1;
                    // the run before closes at u = 1 (skipped when the point before already sat on the whole number)
                    if (k - u0 > Eps) res.Add(new Station { I = i, T = t, U = 1, Opens = false });
                    runBase = k;
                    res.Add(new Station { I = i, T = t, U = 0, Opens = true });
                }
                res.Add(new Station { I = i, T = 1, U = Clamp01(u1 - runBase), Opens = false });
            }
        }

        private static double Clamp01(double v) => v < 0 ? 0 : v > 1 ? 1 : v;
    }
}
