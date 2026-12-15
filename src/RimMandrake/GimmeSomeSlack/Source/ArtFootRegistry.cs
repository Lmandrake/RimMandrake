using System;
using System.Collections.Concurrent;
using System.Collections.Generic;
using System.Runtime.CompilerServices;
using System.Globalization;
using System.Linq;
using System.Text;
using RimMandrake.GimmeSomeSlack.Core;
using RimWorld;
using UnityEngine;
using Verse;

namespace RimMandrake.GimmeSomeSlack
{
    /// <summary>The game side of Core/ArtFoot.cs: reads the opaque pixels of the graphic a thing draws now (its look, its
    /// rotation), with that graphic's draw size and draw offset, once per graphic and rotation, and answers where a cord ends
    /// on it. A loaded texture is not readable on the CPU, so the picture is copied through a RenderTexture (main thread only;
    /// off the main thread a graphic not yet measured reads as unmeasured and keeps the footprint centre).</summary>
    public static class ArtFootRegistry
    {
        /// <summary>The longest side a picture is read at, px. Danger it guards: a 2048 px picture read whole at load.
        /// The bands measured are a tenth of a cell and more; 256 px is 1/256 cell on a one-cell picture.</summary>
        private const int ReadSide = 256;

        // Each graphic owns its facing measurements. A discarded graphic can leave with its readings.
        private static readonly ConditionalWeakTable<Graphic, ConcurrentDictionary<Rot4, ArtBase>> cache =
            new ConditionalWeakTable<Graphic, ConcurrentDictionary<Rot4, ArtBase>>();
        private static int readFailures;

        /// <summary>The cord end's z offset from the footprint centre for a one-cell floor building: the middle of its drawn
        /// base when the art stands on one (a standing lamp), else 0.</summary>
        public static double EndDz(Thing th) => ArtFoot.EndDz(For(th));

        public static ArtBase For(Thing th)
        {
            if (th == null) return default;
            Graphic g;
            try { g = th.Graphic; } catch { return default; }
            return For(g, th.Rotation, th);
        }

        private static ArtBase For(Graphic g, Rot4 rot, Thing th)
        {
            if (g == null) return default;
            if (cache.TryGetValue(g, out var facings) && facings.TryGetValue(rot, out ArtBase b)) return b;
            if (!UnityData.IsInMainThread) return default;
            b = Measure(g, rot, th);
            cache.GetOrCreateValue(g)[rot] = b;
            return b;
        }

        private static ArtBase Measure(Graphic g, Rot4 rot, Thing th)
        {
            Texture tex;
            try { tex = g.MatAt(rot, th)?.mainTexture; }
            catch { tex = null; }
            if (tex == null || tex.width <= 0 || tex.height <= 0) return default;
            float scale = Mathf.Min(1f, ReadSide / (float)Mathf.Max(tex.width, tex.height));
            int w = Mathf.Max(1, Mathf.RoundToInt(tex.width * scale)), h = Mathf.Max(1, Mathf.RoundToInt(tex.height * scale));
            Color32[] px;
            RenderTexture prev = RenderTexture.active;
            RenderTexture rt = RenderTexture.GetTemporary(w, h, 0, RenderTextureFormat.ARGB32, RenderTextureReadWrite.Linear);
            Texture2D read = null;
            try
            {
                Graphics.Blit(tex, rt);
                RenderTexture.active = rt;
                read = new Texture2D(w, h, TextureFormat.ARGB32, false);
                read.ReadPixels(new Rect(0, 0, w, h), 0, 0);
                read.Apply();
                px = read.GetPixels32();
            }
            catch (Exception e)
            {
                if (readFailures++ == 0) Log.Warning("[GimmeSomeSlack] could not read a building's picture to find its base (" + tex.name + "): " + e.Message + "; its cord ends at the footprint centre");
                return default;
            }
            finally
            {
                RenderTexture.active = prev;
                RenderTexture.ReleaseTemporary(rt);
                if (read != null) UnityEngine.Object.Destroy(read);
            }
            // Unity's rows run bottom first; ArtFoot counts from the top. A picture drawn flipped (west drawn as east) keeps its rows.
            Vector2 size = g.drawSize;
            Vector3 quad = default;
            try
            {
                Mesh mesh = g.MeshAt(rot);
                if (mesh != null) quad = mesh.bounds.size;
            }
            catch (Exception)
            {
                // A graphic can support Print alone. MeasureFacing falls back to Print's dimensions.
            }
            float offZ = 0f;
            try { if (g.data != null) offZ = g.data.DrawOffsetForRot(rot).z; } catch { offZ = 0f; }
            Color32[] p = px;
            return ArtFoot.MeasureFacing((x, y) => p[(h - 1 - y) * w + x].a >= 128,
                                         w, h, size.x, size.y, offZ, rot.AsInt, g.ShouldDrawRotated, quad.x, quad.z);
        }

        /// <summary>State read (bridge static_call): every one-cell powered floor building and each of its looks, with where
        /// its drawn base stands and where its cord ends. One line each: def[/look] rot foot base-middle top base-width
        /// stem-width standing end. Main thread.</summary>
        public static string Census()
        {
            var sb = new StringBuilder();
            string F(double d) => d.ToString("0.000", CultureInfo.InvariantCulture);
            var styleByDef = new Dictionary<ThingDef, List<ThingStyleDef>>();
            foreach (StyleCategoryDef c in DefDatabase<StyleCategoryDef>.AllDefsListForReading)
                if (c.thingDefStyles != null)
                    foreach (ThingDefStyle s in c.thingDefStyles)
                        if (s?.ThingDef != null && s.StyleDef != null)
                        {
                            if (!styleByDef.TryGetValue(s.ThingDef, out var l)) styleByDef[s.ThingDef] = l = new List<ThingStyleDef>();
                            if (!l.Contains(s.StyleDef)) l.Add(s.StyleDef);
                        }
            foreach (ThingDef d in DefDatabase<ThingDef>.AllDefsListForReading.OrderBy(x => x.defName))
            {
                if (d.building == null || d.building.isAttachment || d.graphicData == null || d.size.x != 1 || d.size.z != 1) continue;
                if (d.GetCompProperties<CompProperties_Power>() == null) continue;
                var gs = new List<(string, Graphic)> { (d.defName, d.graphic) };
                foreach (ThingStyleDef s in DefDatabase<ThingStyleDef>.AllDefsListForReading)
                    if (s.Graphic != null && s.defName.StartsWith(d.defName + "_", StringComparison.Ordinal)) gs.Add((d.defName + "/" + s.defName, s.Graphic));
                if (styleByDef.TryGetValue(d, out var more))
                    foreach (ThingStyleDef s in more) if (s.Graphic != null && !gs.Any(x => x.Item2 == s.Graphic)) gs.Add((d.defName + "/" + s.defName, s.Graphic));
                foreach ((string name, Graphic g) in gs)
                {
                    ArtBase b = For(g, Rot4.South, null);
                    sb.Append(name).Append(" size=").Append(F(g.drawSize.x)).Append('x').Append(F(g.drawSize.y))
                      .Append(b.Measured ? " foot=" + F(b.FootDz) + " base=" + F(b.CentreDz) + " top=" + F(b.TopDz) + " baseW=" + F(b.BaseHalfWidth * 2) + " stemW=" + F(b.StemHalfWidth * 2) + " standing=" + b.Standing : " UNMEASURED")
                      .Append(" end=").Append(F(ArtFoot.EndDz(b))).Append('\n');
                }
            }
            sb.Append("readFailures=").Append(readFailures);
            return sb.ToString();
        }
    }
}
