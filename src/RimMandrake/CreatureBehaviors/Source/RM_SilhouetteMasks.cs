using System.Collections.Generic;
using RimWorld;
using UnityEngine;
using Verse;

namespace RimMandrake.CreatureBehaviors
{
    /// <summary>The shapes that RM_SilhouetteShade throws, read from the pictures the game draws. Each picture is read once:
    /// drawn small into a render texture and read back (a mod's textures are not readable by themselves). Main thread only;
    /// a game with no graphics gets a filled ellipse and says so in Report.</summary>
    public static class RM_SilhouetteMasks
    {
        private static readonly Dictionary<Texture, RM_SilMask> masks = new Dictionary<Texture, RM_SilMask>();
        private static RM_SilMask ellipse;
        public static int read, standIns;

        public static bool CanRead => UnityData.IsInMainThread;

        public static string Report() => "masksRead=" + read + " standIns=" + standIns;

        public static RM_SilMask Of(Texture tex)
        {
            if (tex == null) return ellipse ??= RM_SilMask.Ellipse();
            if (masks.TryGetValue(tex, out RM_SilMask m)) return m;
            m = Read(tex);
            if (m == null || m.empty) { m = ellipse ??= RM_SilMask.Ellipse(); standIns++; }
            else read++;
            masks[tex] = m;
            return m;
        }

        private static RM_SilMask Read(Texture tex)
        {
            if (SystemInfo.graphicsDeviceType == UnityEngine.Rendering.GraphicsDeviceType.Null) return null;
            const int S = RM_SilMask.N * 4;
            RenderTexture rt = RenderTexture.GetTemporary(S, S, 0, RenderTextureFormat.ARGB32, RenderTextureReadWrite.Linear);
            RenderTexture was = RenderTexture.active;
            Texture2D copy = new Texture2D(S, S, TextureFormat.RGBA32, false, true);
            try
            {
                Graphics.Blit(tex, rt);
                RenderTexture.active = rt;
                copy.ReadPixels(new Rect(0, 0, S, S), 0, 0, false);
                Color32[] px = copy.GetPixels32();
                float[] a = new float[RM_SilMask.N * RM_SilMask.N];
                for (int y = 0; y < S; y++)
                    for (int x = 0; x < S; x++) a[y / 4 * RM_SilMask.N + x / 4] += px[y * S + x].a / (255f * 16f);
                return new RM_SilMask(a);
            }
            catch (System.Exception e)
            {
                Log.WarningOnce("[RM CreatureBehaviors] shade shape: could not read " + tex.name + ": " + e.Message, 0x51ade ^ tex.name.GetHashCode());
                return null;
            }
            finally
            {
                RenderTexture.active = was;
                RenderTexture.ReleaseTemporary(rt);
                Object.Destroy(copy);
            }
        }

        /// <summary>The picture Plant.Print draws for this plant, replayed from its own random draws (jitter, mirror, which of
        /// the pictures), as Huge Things' click box does.</summary>
        public static bool TryPlant(Plant p, out RM_SilCast c)
        {
            c = default(RM_SilCast);
            Graphic g = p.Graphic;
            if (g == null) return false;
            float visual = p.def.plant.visualSizeRange.LerpThroughRange(p.Growth);
            Rand.PushState();
            try
            {
                Rand.Seed = p.Position.GetHashCode();
                Vector3 j = Gen.RandomHorizontalVector(0.05f);
                c.flip = Rand.Bool;
                if (g is Graphic_Random gr && gr.SubGraphicsCount > 0) g = gr.SubGraphicAtIndex(Rand.Range(0, gr.SubGraphicsCount));
                Shared.DrawnQuad q = Shared.DrawnExtent.Quad(p.Position.x, p.Position.z, p.def.graphicData.drawSize.x, visual, j.x, j.z);
                c.quadX = q.MinX; c.quadZ = q.MinZ; c.sizeX = c.sizeZ = q.Size;
            }
            finally { Rand.PopState(); }
            c.mask = Of(g.MatSingle?.mainTexture);
            return true;
        }

        private static readonly Dictionary<RM_SilMask, Texture2D> softTex = new Dictionary<RM_SilMask, Texture2D>();

        /// <summary>A shape as a soft dark material, for a shadow that moves every frame.</summary>
        public static Material SoftMat(RM_SilMask m, Color color)
        {
            // MaterialPool keeps one material per picture and colour, so a map with its own shadow tone gets its own.
            if (softTex.TryGetValue(m, out Texture2D t)) return MaterialPool.MatFrom(t, ShaderDatabase.Transparent, color);
            const int n = RM_SilMask.N;
            t = new Texture2D(n, n, TextureFormat.RGBA32, false) { name = "RM_SilShadow", wrapMode = TextureWrapMode.Clamp, filterMode = FilterMode.Bilinear };
            Color32[] px = new Color32[n * n];
            for (int i = 0; i < px.Length; i++)
            {
                float f = Mathf.Clamp01((i / n / (float)n - m.v0) / Mathf.Max(0.01f, m.v1 - m.v0));
                px[i] = new Color32(255, 255, 255, (byte)(m.levels[1][i] * (1f - (1f - RM_SilhouetteShade.TipShade) * f * Mathf.Sqrt(f)) * 255f));
            }
            t.SetPixels32(px);
            t.Apply(false);
            softTex[m] = t;
            return MaterialPool.MatFrom(t, ShaderDatabase.Transparent, color);
        }

        /// <summary>The body picture an animal draws now, at its drawn place.</summary>
        public static bool TryPawn(Pawn p, out RM_SilCast c)
        {
            c = default(RM_SilCast);
            Graphic g = p.Drawer?.renderer?.BodyGraphic;
            if (g == null) return false;
            Rot4 rot = p.Rotation;
            Vector2 s = p.ageTracker?.CurKindLifeStage?.bodyGraphicData?.drawSize ?? g.drawSize;
            Vector3 at = p.DrawPos;
            c.quadX = at.x - s.x / 2f; c.quadZ = at.z - s.y / 2f; c.sizeX = s.x; c.sizeZ = s.y;
            c.flip = (rot == Rot4.West && g.WestFlipped) || (rot == Rot4.East && g.EastFlipped);
            c.mask = Of(g.MatAt(rot)?.mainTexture);
            return true;
        }

        /// <summary>The picture a standing building draws.</summary>
        public static bool TryBuilding(Thing t, out RM_SilCast c)
        {
            c = default(RM_SilCast);
            Graphic g = t.Graphic;
            if (g is Graphic_RandomRotated rr) g = rr.SubGraphic;
            if (g is Graphic_Random gr) g = gr.SubGraphicFor(t);
            if (g == null) return false;
            Vector2 s = g.drawSize;
            if (!g.ShouldDrawRotated && t.Rotation.IsHorizontal) s = s.Rotated();
            Vector3 at = t.DrawPos + g.DrawOffset(t.Rotation);
            c.quadX = at.x - s.x / 2f; c.quadZ = at.z - s.y / 2f; c.sizeX = s.x; c.sizeZ = s.y;
            c.flip = (t.Rotation == Rot4.West && g.WestFlipped) || (t.Rotation == Rot4.East && g.EastFlipped);
            c.mask = Of(g.MatAt(t.Rotation, t)?.mainTexture);
            return true;
        }
    }
}
