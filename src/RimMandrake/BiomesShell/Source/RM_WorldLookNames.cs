using System;
using System.Collections.Generic;
using HarmonyLib;
using RimWorld.Planet;
using UnityEngine;

namespace RimMandrake.Biomes
{
    // The names of lands and seas over a chosen look. The game writes them in white at three tenths strength: on paper, and on the pale
    // turquoise of the Scald, nobody can read that. A look says the ink of its names in <names>, and of the names over one biome in <over>.
    // The names of today's look, and of a look with no <names>, stay the game's own. Looks only: no name, place or size changes.
    public static class RM_WorldLookNames
    {
        static readonly Dictionary<WorldFeature, Color> ink = new Dictionary<WorldFeature, Color>();
        static Func<WorldFeatures, WorldFeature, bool> goodAltitude;

        public static void Patch(Harmony h)
        {
            goodAltitude = AccessTools.MethodDelegate<Func<WorldFeatures, WorldFeature, bool>>(AccessTools.Method(typeof(WorldFeatures), "GoodCameraAltitudeFor"));
            h.Patch(AccessTools.Method(typeof(WorldFeatures), "UpdateAlpha"), prefix: new HarmonyMethod(typeof(RM_WorldLookNames), nameof(AlphaPrefix)));
        }

        public static void Forget() => ink.Clear();

        /// <summary>Which name takes which ink: the biome under the middle of the name decides. Once at each redraw of the planet.</summary>
        public static string Read(RM_WorldLooks.Globe g)
        {
            ink.Clear();
            RM_WorldLookTable.Look look = g.look;
            RM_WorldLookTable.Node names = look["names"];
            foreach (WorldFeature f in RimWorldNames())
            {
                if (f.layer != g.layer) continue;
                int at = -1; float best = -2f;
                Vector3 mid = f.drawCenter.normalized;
                for (int i = 0; i < g.n; i++) { float d = Vector3.Dot(g.at[i], mid); if (d > best) { best = d; at = i; } }
                RM_WorldLookTable.Node n = null;
                if (at >= 0 && g.biome[at] != null) look.nameOver.TryGetValue(g.biome[at].defName, out n);
                if (n == null && names.Has("colour")) n = names;
                if (n != null) ink[f] = RM_WorldLooks.V(n.Colour("colour"), n.Num("strength"));
            }
            return ink.Count + " names in the ink of the look";
        }

        static List<WorldFeature> RimWorldNames() => Verse.Find.WorldFeatures?.features ?? new List<WorldFeature>();

        // The game's own UpdateAlpha with another colour. A colour set after the game's would throw away the bend of the letters round the
        // planet, so a name that has an ink takes this way alone.
        static bool AlphaPrefix(WorldFeatures __instance, WorldFeatureTextMesh text, WorldFeature feature)
        {
            if (ink.Count == 0 || !ink.TryGetValue(feature, out Color c)) return true;
            c.a *= feature.alpha;
            if (text.Color != c)
            {
                text.Color = c;
                text.WrapAroundPlanetSurface(feature.layer);
            }
            feature.alpha = Mathf.Clamp01(feature.alpha + (goodAltitude(__instance, feature) ? 5f : -5f) * Time.deltaTime);
            return false;
        }
    }
}
