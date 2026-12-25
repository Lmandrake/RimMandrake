using System.Collections.Generic;
using UnityEngine;
using Verse;

namespace RimMandrake.Watchers
{
    /// <summary>The watching eye, drawn in layers by code (owner, walk of 2026-12-24: the turning dome looked like the ground turning,
    /// nothing said "eye", and a nub that pulled down looked destroyed). The base never turns: a dark pupil with a glint slides under the
    /// glass toward what it watches, squeezed near the rim as on a ball; it blinks, widens when somebody is close, and when it hides a lid of
    /// sand closes, the dome goes down, sand runs in and a dimple with a faint glint stays. It comes up the same way backwards.
    /// A member opts in with RM_WatcherExtension.eyeTexPath and race/renderTree RM_WatcherEyeTree (which stops the engine's own body
    /// picture while the animal lives). RM_CompWatcher.PostDraw calls Draw, so only an eye on the screen is stepped or drawn.
    /// The numbers are RM_WatcherEyeKernel's; the layer list is the twin of eye_layers() in Stillsand/piinnok_eye.py.</summary>
    [StaticConstructorOnStartup]
    public static class RM_WatcherEyeDraw
    {
        // The sprite's geometry in its 256 px art (y down), measured from the dome picture: the face the pupil slides on, and the
        // point where the dome meets the sand (it sinks toward that point).
        private const float Art = 256f, FaceCx = 128f, FaceCy = 118f, FaceRx = 92f, FaceRy = 66f, BaseCx = 128f, BaseCy = 170f;
        private const float IrisR = 48f, PupilR = 25f, Flat = 0.82f;
        private const float Step = 0.0006f;   // altitude between layers

        private sealed class Mats
        {
            public Material baseMat, shine, iris, pupil, glint, dimple, run;
            public Material[] lids;
        }

        private static readonly Dictionary<string, Mats> cache = new Dictionary<string, Mats>();
        private static readonly MaterialPropertyBlock block = new MaterialPropertyBlock();

        private static Mats For(string path)
        {
            if (cache.TryGetValue(path, out Mats m))
            {
                return m;
            }
            m = new Mats
            {
                baseMat = Mat(path, "Base"), shine = Mat(path, "Shine"), iris = Mat(path, "Iris"), pupil = Mat(path, "Pupil"),
                glint = Mat(path, "Glint"), dimple = Mat(path, "Dimple"), run = Mat(path, "Run"),
                lids = new Material[RM_WatcherEyeKernel.LidFrames + 1],
            };
            for (int i = 1; i <= RM_WatcherEyeKernel.LidFrames; i++)
            {
                m.lids[i] = Mat(path, "Lid_" + i);
            }
            cache[path] = m;
            return m;
        }

        private static Material Mat(string path, string name)
        {
            return MaterialPool.MatFrom(path + "/" + name, ShaderDatabase.Transparent);
        }

        /// <summary>One quad: centre (art px), half-axis a along the picture's width and b along its height (art px, y DOWN), alpha.</summary>
        private static void Quad(Material mat, Vector3 origin, float cells, ref float y, float cx, float cy, float ax, float ay, float bx, float by, float alpha)
        {
            if (alpha <= 0.004f || mat == null)
            {
                return;
            }
            float k = cells / Art;
            // art (x right, y down) -> world (x east, z north). The mesh is a unit square: its +x is the picture's right, its +z the picture's top.
            Vector4 c0 = new Vector4(2f * ax * k, 0f, -2f * ay * k, 0f);
            Vector4 c2 = new Vector4(-2f * bx * k, 0f, 2f * by * k, 0f);
            if (c0.x * c2.z - c0.z * c2.x < 0f)
            {
                c2 = -c2;   // only the round layers (iris, pupil) can arrive mirrored, and a mirror of them is the same picture
            }
            Matrix4x4 m = Matrix4x4.identity;
            m.SetColumn(0, c0);
            m.SetColumn(2, c2);
            m.SetColumn(3, new Vector4(origin.x + (cx - Art / 2f) * k, y, origin.z - (cy - Art / 2f) * k, 1f));
            y += Step;
            block.SetColor(ShaderPropertyIDs.Color, new Color(1f, 1f, 1f, Mathf.Clamp01(alpha)));
            Graphics.DrawMesh(MeshPool.plane10, m, mat, 0, null, 0, block);
        }

        public static void Draw(RM_CompWatcher comp, Pawn pawn, RM_WatcherExtension ext)
        {
            Mats mats = For(ext.eyeTexPath);
            int now = Find.TickManager.TicksGame;
            int seed = pawn.thingIDNumber;
            // Under or up is the hidden hediff's to say. The two ticks only time the moving pictures: a state whose tick is not the
            // later one (a save from before the eye, a hediff put on by hand) is drawn as long settled.
            bool under = RM_WatcherUtility.IsHidden(pawn, ext);
            int sinceHide = comp.hideTick > comp.riseTick && now >= comp.hideTick ? now - comp.hideTick : 100000;
            int sinceRise = comp.riseTick >= comp.hideTick && now >= comp.riseTick ? now - comp.riseTick : 100000;
            bool rising = !under && sinceRise < RM_WatcherEyeKernel.OpenEnd;

            // --- step the eye up to now (only here: an eye that nobody sees does not move)
            EyePose pose = new EyePose { scale = 1.0, alpha = 1.0, run = -1.0, glance = double.NaN };
            if (under)
            {
                pose = RM_WatcherEyeKernel.HidePose(sinceHide);
            }
            else if (rising)
            {
                pose = RM_WatcherEyeKernel.RisePose(sinceRise);
            }
            Pawn seen = under ? null : comp.watched;
            bool has = seen != null && seen.Spawned && seen.Map == pawn.Map;
            Vector3 here = pawn.DrawPos;
            Vector3 to = has ? seen.DrawPos - here : Vector3.zero;
            int steps = now - comp.eyeTick;
            if (steps < 0 || steps > RM_WatcherEyeKernel.MaxCatchUp)
            {
                steps = RM_WatcherEyeKernel.MaxCatchUp;
            }
            for (int i = steps - 1; i >= 0; i--)
            {
                RM_WatcherEyeKernel.Step(ref comp.eye, seed, now - i, has, to.x, to.z, pose.glance);
            }
            comp.eyeTick = now;

            float cells = pawn.ageTracker?.CurKindLifeStage?.bodyGraphicData?.drawSize.x ?? 1f;
            float y = here.y;
            float H = Art / 2f;
            float lid = Mathf.Max((float)pose.lid, (float)RM_WatcherEyeKernel.Blink(ref comp.eye, now));
            float scale = (float)pose.scale, alpha = (float)pose.alpha;

            // the dimple, the running sand and the hidden one's glint lie ON the sand, under anybody who walks over them
            float ground = AltitudeLayer.Filth.AltitudeFor() + 0.02f;
            bool still = pawn.pather == null || !pawn.pather.MovingNow;   // a dimple does not travel with one that walks off as it rises
            Quad(mats.dimple, here, cells, ref ground, H, H, H, 0f, 0f, H, still ? (float)pose.dimple : 0f);
            if (pose.run >= 0.0 && still)
            {
                float s = 1f - 0.6f * (float)pose.run;
                Quad(mats.run, here, cells, ref ground, BaseCx + (H - BaseCx) * s, BaseCy + (H - BaseCy) * s, H * s, 0f, 0f, H * s,
                    Mathf.Sin(Mathf.PI * Mathf.Min(1f, (float)pose.run * 1.15f)) * 0.9f);
            }
            if (alpha <= 0.004f)
            {
                float tw = under ? (float)RM_WatcherEyeKernel.Twinkle(now, seed) : 0f;
                Quad(mats.glint, here, cells, ref ground, BaseCx - 2f, BaseCy - 1f, 13f * tw, 0f, 0f, 13f * tw, tw);
                return;
            }
            float wide = (float)RM_WatcherEyeKernel.SinkWidth(scale);
            float bx0 = BaseCx + (H - BaseCx) * wide, by0 = BaseCy + (H - BaseCy) * scale;
            Quad(mats.baseMat, here, cells, ref y, bx0, by0, H * wide, 0f, 0f, H * scale, alpha);
            if (lid < 0.999f)
            {
                RM_WatcherEyeKernel.PupilFrame(comp.eye.x, comp.eye.y, out double lx, out double ly, out double ax, out double ay, out double bx, out double by);
                float px = BaseCx + (FaceCx + (float)lx * FaceRx - BaseCx) * wide;
                float py = BaseCy + (FaceCy - (float)ly * FaceRy - BaseCy) * scale;
                float att = (float)comp.eye.attention, dil = (float)comp.eye.dilate;
                // the kernel's axes are (east, north); the art's y runs down
                float ri = IrisR;
                Quad(mats.iris, here, cells, ref y, px, py, (float)ax * ri * wide, -(float)ay * ri * Flat * scale, (float)bx * ri * wide, -(float)by * ri * Flat * scale,
                    (0.16f + 0.84f * att) * alpha);
                float rp = PupilR * dil;
                Quad(mats.pupil, here, cells, ref y, px, py, (float)ax * rp * wide, -(float)ay * rp * Flat * scale, (float)bx * rp * wide, -(float)by * rp * Flat * scale,
                    (0.30f + 0.70f * att) * alpha);
                Quad(mats.shine, here, cells, ref y, bx0, by0, H * wide, 0f, 0f, H * scale, alpha * 0.85f);
                float g = 9.5f * scale * (0.7f + 0.3f * dil);
                Quad(mats.glint, here, cells, ref y, px - 8f * scale, py - 7f * scale, g, 0f, 0f, g, (0.25f + 0.75f * att) * alpha);
            }
            int frame = RM_WatcherEyeKernel.LidFrame(lid);
            if (frame >= 1)
            {
                Quad(mats.lids[frame], here, cells, ref y, bx0, by0, H * wide, 0f, 0f, H * scale, alpha);
            }
        }
    }

    /// <summary>The Body worker of PawnRenderTreeDef RM_WatcherEyeTree: while an eye member lives on the map, the engine's body picture is
    /// not drawn (RM_WatcherEyeDraw draws the whole animal). A portrait, a corpse and a member without eyeTexPath are drawn as ever.</summary>
    public class RM_PawnRenderNodeWorker_WatcherEye : PawnRenderNodeWorker_AnimalBody
    {
        public override bool CanDrawNow(PawnRenderNode node, PawnDrawParms parms)
        {
            Pawn p = parms.pawn;
            if (p != null && !parms.Portrait && !p.Dead && p.Spawned && RM_CompWatcher.EyeOf(p) != null)
            {
                return false;
            }
            return base.CanDrawNow(node, parms);
        }
    }
}
