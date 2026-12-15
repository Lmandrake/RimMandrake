// jawa/artboard_variants: the instrument of RIMMANDRAKE_REPAIR_ARTBOARD_TEXTURE_CUTTING_SMOKE_AT_SECTIONS. The off-screen
// capture (jawa/artboard_capture target 'texture') used Camera.Render(), which on RimWorld 1.7 (Waylith) draws the frame's
// pending draws in raw submission order, map section by map section; the game's own frame sorts them (JawaFrameOrderRender
// names the order). In raw order Ignition's smoke and vanilla gas were cut off on 17-cell section lines and the light
// overlay's tint was missing (design/concepts/ExplosiveKnockback/version/in_game/visit_6/evidence/ignition_smoke_seam_probe.md).
// This tool arms the capture's view-rect override, waits the same frames, and renders one rect each way in one call, one PNG
// each, so any layer that looks wrong in a capture can be read against the raw order:
//   base      Camera.Render(): raw submission order (the capture before the repair; WaterDepth subcamera first)
//   nowater   as base, without the WaterDepth subcamera render
//   sorted    the queued draws opaque first, then by render queue, then submission order
//   framesort as sorted, the transparent draws of one queue far to near by the frame's depth rank: the capture's own path
//   withgrab  as framesort, with the scene-grab draws kept that sorted and framesort leave out (JawaFrameOrderRender: they paint
//             a patch of the main frame's last grab; RIMMANDRAKE_FIX_ARTBOARD_CAPTURE_HIDES_CAMPFIRE_UNDER_A_BLOCK)
// Measured on Steve2 2026-12-14 (scene_artboard_smoke_sections.py): base, nowater and three more variants since removed (the
// camera rendered twice, the smoke sub-meshes queued again at the end, the render at end of frame) cut the smoke; sorted and
// framesort drew it whole. It changes nothing in the game and puts the camera and the subcamera back.
using System;
using System.Collections;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using RimBridgeServer.Sdk;
using RimWorld;
using RimWorld.Planet;
using UnityEngine;
using Verse;

namespace JawaBench.BridgeTools
{
    public sealed partial class JawaBenchTerrainTools
    {
        private static readonly string[] ArtboardVariantNames = { "base", "nowater", "sorted", "framesort", "withgrab" };

        [Tool(
            "jawa/artboard_variants",
            Description =
                "DIAGNOSTIC of the off-screen capture (jawa/artboard_capture target 'texture'). Arms the same view-rect override " +
                "as artboard_capture, waits 'frames' frames, then renders the cell rect x,z,w,h of the CURRENT map at ppc in each " +
                "named variant to <dir>/<prefix>_<variant>.png: base (Camera.Render(): the queued draws in raw submission order, " +
                "the capture before RIMMANDRAKE_REPAIR_ARTBOARD_TEXTURE_CUTTING_SMOKE_AT_SECTIONS), nowater (base without the " +
                "WaterDepth subcamera), sorted (opaque first, then by render queue), framesort (as sorted, the transparent draws " +
                "of one queue far to near as the game's frame ranks them: artboard_capture's own path; sorted and framesort leave out " +
                "the draws that sample a scene grab, and name them in grabSkipped), withgrab (as framesort with those draws kept). " +
                "Also returns the main " +
                "camera's state and how many queued draws raw order puts after a draw the frame sorts later. Changes nothing.",
            ResultDescription = "success, rect, ppc, renders[] of {variant, path, ok, error, draws, grabSkipped, frame}, camera{clearFlags, " +
                "cullingMask, orthographic, nearClipPlane, farClipPlane, position, rotation, queue{pending, outOfOrder, perQueue}}, " +
                "frameArmed, ticksGame.")]
        public static async Task<object> ArtboardVariants(
            IRimBridgeContext ctx,
            CancellationToken cancellationToken,
            [ToolParameter(Description = "Rect min cell x.")] int x = 0,
            [ToolParameter(Description = "Rect min cell z.")] int z = 0,
            [ToolParameter(Description = "Rect width in cells.")] int w = 0,
            [ToolParameter(Description = "Rect height in cells.")] int h = 0,
            [ToolParameter(Description = "Pixels per cell (8..256). Default 32.")] int ppc = 32,
            [ToolParameter(Description = "Absolute output folder (Windows).")] string dir = null,
            [ToolParameter(Description = "File name prefix. Default 'variant'.")] string prefix = "variant",
            [ToolParameter(Description = "Comma list of variants; blank: all of base,nowater,sorted,framesort.")] string variants = null,
            [ToolParameter(Description = "Frames to run armed before rendering (2..600). Default 4.")] int frames = 4,
            [ToolParameter(Description = "Give up after this many ms (1000..120000). Default 30000.")] int timeoutMs = 30000)
        {
            if (string.IsNullOrWhiteSpace(dir)) return Fail("Give an absolute output folder in 'dir'.");
            if (w <= 0 || h <= 0) return Fail("w and h must be positive.");
            if (ppc < 8 || ppc > 256) return Fail("ppc must be 8..256.");
            int W = w * ppc, H = h * ppc;
            if (W > 8192 || H > 8192) return Fail("frame " + W + "x" + H + " exceeds 8192 px.");
            List<string> wanted = string.IsNullOrWhiteSpace(variants)
                ? ArtboardVariantNames.ToList()
                : variants.Split(',').Select(v => v.Trim()).Where(v => v.Length > 0).ToList();
            string unknown = string.Join(",", wanted.Where(v => !ArtboardVariantNames.Contains(v)));
            if (unknown.Length > 0) return Fail("unknown variant(s) " + unknown + "; known: " + string.Join(",", ArtboardVariantNames));
            frames = Math.Max(2, Math.Min(600, frames));
            timeoutMs = Math.Max(1000, Math.Min(120000, timeoutMs));
            var tcs = new TaskCompletionSource<object>();
            object armErr = await ctx.OnMain<object>(() =>
            {
                Map map = Find.CurrentMap;
                if (map == null) return Fail("No current map.");
                if (Current.ProgramState != ProgramState.Playing) return Fail("ProgramState is " + Current.ProgramState + ", need Playing.");
                if (!WorldRendererUtility.DrawingMap) return Fail("The world view is open; the map is not being drawn.");
                var rect = new CellRect(x, z, w, h);
                if (!rect.InBounds(map)) return Fail("rect is not inside the map.");
                if (artboardBusy) return Fail("another artboard_capture is in progress.");
                JawaArtboardCapture.Install();
                if (!JawaArtboardCapture.Installed) return Fail("view-rect patch not installed: " + JawaArtboardCapture.InstallError);
                try { Directory.CreateDirectory(dir); }
                catch (Exception e) { return Fail("Cannot create the output folder: " + e.Message); }
                Find.Selector?.ClearSelection();
                artboardBusy = true;
                int token = ++JawaArtboardCapture.Token;
                JawaArtboardCapture.Rect = rect;
                JawaArtboardCapture.Armed = true;
                JawaArtboardCapture.ToFrame = false;
                Find.CameraDriver.StartCoroutine(ArtboardVariantsCo(token, map, rect, W, H, ppc, dir, prefix, wanted, frames, tcs));
                return null;
            }, cancellationToken).ConfigureAwait(false);
            if (armErr != null) return armErr;
            Task done = await Task.WhenAny(tcs.Task, Task.Delay(timeoutMs, cancellationToken)).ConfigureAwait(false);
            if (done != tcs.Task)
            {
                // as artboard_capture: disarm from this thread; the coroutine, if it resumes, sees a stale token and quits
                Interlocked.Increment(ref JawaArtboardCapture.Token);
                JawaArtboardCapture.Armed = false;
                artboardBusy = false;
                return Fail("Timed out after " + timeoutMs + " ms waiting for frames; nothing was rendered.");
            }
            return tcs.Task.Result;
        }

        private static IEnumerator ArtboardVariantsCo(int token, Map map, CellRect rect, int W, int H, int ppc, string dir, string prefix,
            List<string> wanted, int frames, TaskCompletionSource<object> tcs)
        {
            int armed = Time.frameCount;
            while (Time.frameCount < armed + frames)
            {
                yield return null;
                if (token != JawaArtboardCapture.Token) yield break;
            }
            if (token != JawaArtboardCapture.Token) yield break;
            if (Find.CurrentMap != map || !WorldRendererUtility.DrawingMap)
            {
                JawaArtboardCapture.Armed = false;
                artboardBusy = false;
                tcs.TrySetResult(Fail("The current map or map view changed before rendering."));
                yield break;
            }
            var renders = new List<object>();
            object camera;
            try { camera = CameraState(Find.Camera); } catch (Exception e) { camera = "could not read: " + Inner(e); }
            foreach (string v in ArtboardVariantNames.Where(wanted.Contains))
                renders.Add(RenderVariant(rect, W, H, dir, prefix, v));
            if (token == JawaArtboardCapture.Token) { JawaArtboardCapture.Armed = false; artboardBusy = false; }
            tcs.TrySetResult(new
            {
                success = renders.All(r => (bool)r.GetType().GetProperty("ok").GetValue(r)),
                rect = RectObj(rect), ppc, renders, camera, frameArmed = armed, ticksGame = TicksGameSafe()
            });
        }

        /// <summary>The pending draws of this frame that the camera's culling mask takes, in raw submission order (what
        /// Camera.Render hands the texture renderer) -> count, and how many draws stand after a draw the frame sorts later.</summary>
        private static object QueueState(Camera c)
        {
            var cmds = new List<Waylith.Rendering.MeshDrawCommand>();
            Waylith.Rendering.MeshDrawSubmission.CopyPendingCommands(cmds, c.cullingMask);
            int outOfOrder = 0;
            long worst = long.MinValue;
            var queues = new SortedDictionary<int, int>();
            for (int i = 0; i < cmds.Count; i++)
            {
                int q = JawaFrameOrderRender.QueueOf(cmds[i]);
                long key = (q > 2500 ? 1L << 20 : 0L) + q;
                if (key < worst) outOfOrder++;
                worst = Math.Max(worst, key);
                queues[q] = queues.TryGetValue(q, out int n) ? n + 1 : 1;
            }
            return new { pending = cmds.Count, outOfOrder, perQueue = queues.Select(kv => new[] { kv.Key, kv.Value }).ToArray() };
        }

        private static object CameraState(Camera c)
        {
            if (c == null) return "Find.Camera is null";
            object queue;
            try { queue = QueueState(c); } catch (Exception e) { queue = "could not read: " + Inner(e); }
            return new
            {
                clearFlags = c.clearFlags.ToString(), c.cullingMask, c.orthographic, c.nearClipPlane, c.farClipPlane,
                position = new[] { c.transform.position.x, c.transform.position.y, c.transform.position.z },
                rotation = new[] { c.transform.eulerAngles.x, c.transform.eulerAngles.y, c.transform.eulerAngles.z },
                queue,
            };
        }

        private static object RenderVariant(CellRect rect, int W, int H, string dir, string prefix, string variant)
        {
            string path = Path.Combine(dir, prefix + "_" + variant + ".png");
            Camera cam = Find.Camera;
            if (cam == null) return new { variant, path, ok = false, error = "Find.Camera is null", draws = -1, frame = Time.frameCount };
            Camera water = null;
            try { water = Current.SubcameraDriver?.GetSubcamera(SubcameraDefOf.WaterDepth); } catch { }
            Func<Camera, int> render = variant == "sorted" || variant == "framesort" || variant == "withgrab"
                ? (Func<Camera, int>)(c => JawaFrameOrderRender.Render(c, variant != "sorted", variant == "withgrab"))
                : c => { c.Render(); return -1; };
            string error = null;
            int draws = -1;
            Texture2D tex = null;
            try { tex = RenderRectTexture(cam, water, rect, W, H, variant != "nowater", render, out draws, out bool _); }
            catch (Exception e) { error = "render threw " + Inner(e); }
            if (tex != null)
            {
                try { File.WriteAllBytes(path, tex.EncodeToPNG()); }
                catch (Exception e) { error = "PNG write threw " + Inner(e); }
                UnityEngine.Object.Destroy(tex);
            }
            List<string> grabSkipped = variant == "sorted" || variant == "framesort" ? JawaFrameOrderRender.LastGrabSkipped : null;
            return new { variant, path, ok = error == null, error, draws, grabSkipped, frame = Time.frameCount };
        }
    }
}
