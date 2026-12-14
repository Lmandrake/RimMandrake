// jawa/artboard_variants: the instrument of RIMMANDRAKE_REPAIR_ARTBOARD_TEXTURE_CUTTING_SMOKE_AT_SECTIONS. The off-screen
// capture (jawa/artboard_capture target 'texture', one manual cam.Render() into a RenderTexture after Update) drew
// Ignition's smoke in the first section of the rect only (MapDrawer order), where the game's own frame draws it whole
// (design/concepts/ExplosiveKnockback/version/in_game/visit_6/evidence/ignition_smoke_seam_probe.md). This tool arms the
// same view-rect override, waits the same frames, and renders the same rect several ways in one call, one PNG each, so one
// live run tells the suspects apart:
//   base      the capture's own path (WaterDepth subcamera, then the main camera into a RenderTexture)
//   nowater   the main camera only
//   twice     the main camera rendered twice, the second read
//   sorted    the same queued draws handed to the engine's texture renderer in the order the game's own frame draws
//             them (opaque first, then by render queue, then submission order). RimWorld 1.7 runs on Waylith: its
//             Camera.Render() hands the pending draws to CameraTextureBaker in raw submission order, with no sort,
//             where the frame sorts them by DrawSortKey (Waylith.Rendering.DrawSortKey: transparent bit, render queue,
//             submission order)
//   framesort as sorted, and inside one render queue the transparent draws far to near by the depth rank the frame gives
//             them (RimWorldWaylith.Rendering.TransparentDepthOrder: the view depth of each draw's sort centre, a section
//             sub-mesh at its lowest y), as Waylith's DrawSortKey orders queue, rank, submission order
//   explicit  each finalized sub-mesh of the 'layer' layers of the rect's sections queued again at the end
//             (Waylith's Graphics.DrawMesh ignores its camera argument, so these also draw once in the game's frame)
//   endframe  the base path at WaitForEndOfFrame of the same frame, after the game's own render
// uniqueMaterials: from the arm to the end, each of those sub-meshes draws with its own copy of its material (put back
// after), so no two sections share a material and no dynamic batch can join them.
// It also returns the main camera's state the frame's own render may differ in. Diagnostic: it changes what is drawn for
// the capture frames only, and puts every camera, material and buffer back.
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
        private static readonly string[] ArtboardVariantNames = { "base", "nowater", "twice", "sorted", "framesort", "explicit", "endframe" };

        [Tool(
            "jawa/artboard_variants",
            Description =
                "DIAGNOSTIC of the off-screen capture (jawa/artboard_capture target 'texture'). Arms the same view-rect override " +
                "as artboard_capture, waits 'frames' frames, then renders the cell rect x,z,w,h of the CURRENT map at ppc in each " +
                "named variant to <dir>/<prefix>_<variant>.png: base (the capture's own path), nowater (main camera only), twice " +
                "(rendered twice), sorted (the queued draws rendered opaque first, then by render queue), framesort (as sorted, " +
                "and the transparent draws of one queue far to near as the frame ranks them), explicit (the 'layer' " +
                "layers' sub-meshes of the rect's sections queued again at the end), endframe (the base path at end of the " +
                "same frame); renders run in that order. " +
                "uniqueMaterials gives each of those sub-meshes its own material copy from the arm to the end (put back after). " +
                "Returns each PNG and the main camera's render state. Puts every camera, material and buffer back.",
            ResultDescription = "success, rect, ppc, renders[] of {variant, path, ok, error, subMeshes, frame}, camera{...}, " +
                "swappedMaterials, ticksGame.")]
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
            [ToolParameter(Description = "Comma list of variants; blank: all of base,nowater,twice,sorted,framesort,explicit,endframe.")] string variants = null,
            [ToolParameter(Description = "Substring of the section layer type name whose sub-meshes explicit and uniqueMaterials take. Default RMSmoke.")] string layer = "RMSmoke",
            [ToolParameter(Description = "Give each of those sub-meshes its own material copy for the capture frames.")] bool uniqueMaterials = false,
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
                var swaps = new List<KeyValuePair<LayerSubMesh, Material>>();
                if (uniqueMaterials)
                    foreach (LayerSubMesh sm in VariantSubMeshes(map, rect, layer))
                    {
                        swaps.Add(new KeyValuePair<LayerSubMesh, Material>(sm, sm.material));
                        sm.material = new Material(sm.material) { name = sm.material.name + "_artboardCopy" };
                    }
                artboardBusy = true;
                int token = ++JawaArtboardCapture.Token;
                JawaArtboardCapture.Rect = rect;
                JawaArtboardCapture.Armed = true;
                JawaArtboardCapture.ToFrame = false;
                Find.CameraDriver.StartCoroutine(ArtboardVariantsCo(token, map, rect, W, H, ppc, dir, prefix, wanted, layer, swaps, frames, tcs));
                return null;
            }, cancellationToken).ConfigureAwait(false);
            if (armErr != null) return armErr;
            Task done = await Task.WhenAny(tcs.Task, Task.Delay(timeoutMs, cancellationToken)).ConfigureAwait(false);
            if (done != tcs.Task)
            {
                Interlocked.Increment(ref JawaArtboardCapture.Token);
                JawaArtboardCapture.Armed = false;
                artboardBusy = false;
                return Fail("Timed out after " + timeoutMs + " ms waiting for frames; material copies (if any) are put back when the coroutine resumes.");
            }
            return tcs.Task.Result;
        }

        /// <summary>The finalized, enabled sub-meshes of the layers whose type name holds 'layer', in the sections over rect.</summary>
        private static List<LayerSubMesh> VariantSubMeshes(Map map, CellRect rect, string layer)
        {
            var outList = new List<LayerSubMesh>();
            var all = SectionsField?.GetValue(map.mapDrawer) as Section[,];
            if (all == null || SectionLayersField == null || string.IsNullOrEmpty(layer)) return outList;
            for (int sx = 0; sx < all.GetLength(0); sx++)
                for (int sz = 0; sz < all.GetLength(1); sz++)
                {
                    Section s = all[sx, sz];
                    if (s == null || !s.CellRect.Overlaps(rect)) continue;
                    if (!(SectionLayersField.GetValue(s) is List<SectionLayer> list)) continue;
                    foreach (SectionLayer l in list)
                    {
                        if (l.GetType().Name.IndexOf(layer, StringComparison.OrdinalIgnoreCase) < 0) continue;
                        foreach (LayerSubMesh m in l.subMeshes)
                            if (m.finalized && !m.disabled && m.mesh != null && m.material != null) outList.Add(m);
                    }
                }
            return outList;
        }

        private static IEnumerator ArtboardVariantsCo(int token, Map map, CellRect rect, int W, int H, int ppc, string dir, string prefix,
            List<string> wanted, string layer, List<KeyValuePair<LayerSubMesh, Material>> swaps, int frames, TaskCompletionSource<object> tcs)
        {
            int armed = Time.frameCount;
            while (Time.frameCount < armed + frames)
            {
                yield return null;
                if (token != JawaArtboardCapture.Token) { PutBackMaterials(swaps); yield break; }
            }
            var renders = new List<object>();
            object camera = null;
            try { camera = CameraState(Find.Camera); } catch (Exception e) { camera = "could not read: " + Inner(e); }
            foreach (string v in ArtboardVariantNames.Where(v => v != "endframe" && wanted.Contains(v)))
                renders.Add(RenderVariant(map, rect, W, H, ppc, dir, prefix, v, layer));
            if (wanted.Contains("endframe"))
            {
                yield return new WaitForEndOfFrame();
                renders.Add(RenderVariant(map, rect, W, H, ppc, dir, prefix, "endframe", layer));
            }
            PutBackMaterials(swaps);
            if (token == JawaArtboardCapture.Token) { JawaArtboardCapture.Armed = false; artboardBusy = false; }
            tcs.TrySetResult(new
            {
                success = renders.All(r => (bool)r.GetType().GetProperty("ok").GetValue(r)),
                rect = RectObj(rect), ppc, renders, camera, swappedMaterials = swaps.Count, frameArmed = armed, ticksGame = TicksGameSafe()
            });
        }

        private static void PutBackMaterials(List<KeyValuePair<LayerSubMesh, Material>> swaps)
        {
            foreach (var kv in swaps)
            {
                Material copy = kv.Key.material;
                kv.Key.material = kv.Value;
                if (copy != null && copy != kv.Value) UnityEngine.Object.Destroy(copy);
            }
        }

        /// <summary>The render queue Waylith's frame sorts a queued draw by (DrawItemFactory.TryMake: the override, else the material's).</summary>
        private static int QueueOf(in Waylith.Rendering.MeshDrawCommand c) => c.RenderQueueOverride > 0 ? c.RenderQueueOverride : c.Material.RenderQueue;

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
                int q = QueueOf(cmds[i]);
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
                targetTexture = c.targetTexture != null ? c.targetTexture.name : null,
                position = new[] { c.transform.position.x, c.transform.position.y, c.transform.position.z },
                rotation = new[] { c.transform.eulerAngles.x, c.transform.eulerAngles.y, c.transform.eulerAngles.z },
                queue,
            };
        }

        /// <summary>Render the camera's pending draws into its target texture in the game frame's order: opaque (queue 2500
        /// and under) before transparent, then by render queue, then by submission order (Waylith.Rendering.DrawSortKey).
        /// The texture renderer of Camera.Render() takes them in raw submission order.</summary>
        private static int RenderSorted(Camera c, bool depthRank)
        {
            var renderer = UnityStubs.Rendering.CameraTextureRenderer.Current;
            if (renderer == null) throw new InvalidOperationException("CameraTextureRenderer.Current is null");
            var cmds = new List<Waylith.Rendering.MeshDrawCommand>();
            Waylith.Rendering.MeshDrawSubmission.CopyPendingCommands(cmds, c.cullingMask);
            var view = UnityStubs.Rendering.CameraViewFactory.GetView(c);
            int[] rank = depthRank ? DepthRanks(cmds, view.View) : new int[cmds.Count];
            var keys = new long[cmds.Count];
            for (int i = 0; i < cmds.Count; i++)
            {
                int q = QueueOf(cmds[i]);
                keys[i] = ((q > 2500 ? 1L : 0L) << 62) | ((long)(q & 0x1FFF) << 48) | ((long)(rank[i] & 0xFFFF) << 32) | (uint)i;
            }
            var idx = Enumerable.Range(0, cmds.Count).ToArray();
            Array.Sort(keys, idx);
            var sorted = new List<Waylith.Rendering.MeshDrawCommand>(cmds.Count);
            foreach (int i in idx) sorted.Add(cmds[i]);
            Color? clear = (c.clearFlags == CameraClearFlags.Skybox || c.clearFlags == CameraClearFlags.Color) ? (Color?)c.backgroundColor : null;
            renderer.Render(c.targetTexture, sorted, view, c.rect, clear);
            return sorted.Count;
        }

        /// <summary>The frame's depth rank of each transparent draw (queue over 2500), as RimWorldWaylith.Rendering.
        /// TransparentDepthOrder computes it: the view-space depth of the draw's sort centre (its instancing centre, else its
        /// sub-mesh bounds' centre, a section sub-mesh whose y range differs from its mesh's at its lowest y), farthest first,
        /// equal depths (to 1/4096) one rank. Opaque draws rank 0.</summary>
        private static int[] DepthRanks(List<Waylith.Rendering.MeshDrawCommand> cmds, System.Numerics.Matrix4x4 view)
        {
            var rank = new int[cmds.Count];
            var keyed = new List<KeyValuePair<float, int>>();
            for (int i = 0; i < cmds.Count; i++)
            {
                var cmd = cmds[i];
                if (QueueOf(cmd) <= 2500) continue;
                System.Numerics.Vector3 p;
                if (cmd.Instancing?.SortCentre is System.Numerics.Vector3 centre) p = centre;
                else
                {
                    var mesh = cmd.Mesh;
                    var b = mesh.Bounds;
                    bool section = false;
                    var subs = mesh.CpuStorage?.SubMeshes;
                    if (subs != null && (uint)cmd.SubmeshIndex < (uint)subs.Length)
                    {
                        var sb = subs[cmd.SubmeshIndex].Bounds;
                        if (!sb.IsEmpty && (sb.MinX != 0f || sb.MinY != 0f || sb.MinZ != 0f || sb.MaxX != 0f || sb.MaxY != 0f || sb.MaxZ != 0f))
                        {
                            section = mesh.Bounds.MinY != sb.MinY || mesh.Bounds.MaxY != sb.MaxY;
                            b = sb;
                        }
                    }
                    p = System.Numerics.Vector3.Transform(new System.Numerics.Vector3((b.MinX + b.MaxX) * 0.5f,
                        section ? b.MinY : (b.MinY + b.MaxY) * 0.5f, (b.MinZ + b.MaxZ) * 0.5f), System.Numerics.Matrix4x4.Transpose(cmd.Matrix));
                }
                var v = System.Numerics.Vector3.Transform(p, System.Numerics.Matrix4x4.Transpose(view));
                float d = Math.Abs(v.Z);
                if (!float.IsFinite(d)) continue;
                keyed.Add(new KeyValuePair<float, int>(-(float)(Math.Round(d * 4096f) / 4096f), i));
            }
            keyed.Sort((a, b) => a.Key != b.Key ? a.Key.CompareTo(b.Key) : a.Value.CompareTo(b.Value));
            int r = 0;
            for (int k = 0; k < keyed.Count; k++)
            {
                if (k > 0 && keyed[k].Key != keyed[k - 1].Key) r++;
                rank[keyed[k].Value] = Math.Min(r, 0xFFFF);
            }
            return rank;
        }

        private static object RenderVariant(Map map, CellRect rect, int W, int H, int ppc, string dir, string prefix, string variant, string layer)
        {
            string path = Path.Combine(dir, prefix + "_" + variant + ".png");
            Camera cam = Find.Camera;
            if (cam == null) return new { variant, path, ok = false, error = "Find.Camera is null", subMeshes = 0, draws = -1, frame = Time.frameCount };
            Camera water = null;
            try { water = Current.SubcameraDriver?.GetSubcamera(SubcameraDefOf.WaterDepth); } catch { }
            Vector3 camPos = cam.transform.position;
            float camSize = cam.orthographicSize;
            RenderTexture camTarget = cam.targetTexture;
            Vector3 wPos = water != null ? water.transform.position : Vector3.zero;
            float wSize = water != null ? water.orthographicSize : 0f;
            float cx = rect.minX + rect.Width / 2f, cz = rect.minZ + rect.Height / 2f;
            List<LayerSubMesh> subs = variant == "explicit" ? VariantSubMeshes(map, rect, layer) : new List<LayerSubMesh>();
            var rt = new RenderTexture(W, H, 24, RenderTextureFormat.ARGB32) { antiAliasing = 1 };
            rt.Create();
            RenderTexture prevActive = RenderTexture.active;
            Texture2D tex = null;
            string error = null;
            int draws = -1;
            try
            {
                if (water != null && variant != "nowater")
                {
                    water.transform.position = new Vector3(cx, wPos.y, cz);
                    water.orthographicSize = rect.Height / 2f;
                    water.aspect = (float)W / H;
                    water.Render();
                }
                cam.transform.position = new Vector3(cx, camPos.y, cz);
                cam.orthographicSize = rect.Height / 2f;
                cam.targetTexture = rt;
                if (variant == "explicit")
                    foreach (LayerSubMesh sm in subs)
                        Graphics.DrawMesh(sm.mesh, Matrix4x4.identity, sm.material, sm.renderLayer);
                if (variant == "sorted" || variant == "framesort") draws = RenderSorted(cam, variant == "framesort");
                else cam.Render();
                if (variant == "twice") cam.Render();
                tex = new Texture2D(W, H, TextureFormat.RGB24, false);
                RenderTexture.active = rt;
                tex.ReadPixels(new Rect(0, 0, W, H), 0, 0);
                tex.Apply(false);
            }
            catch (Exception e) { error = "render threw " + Inner(e); }
            finally
            {
                RenderTexture.active = prevActive;
                cam.targetTexture = camTarget;
                cam.transform.position = camPos;
                cam.orthographicSize = camSize;
                cam.ResetAspect();
                if (water != null)
                {
                    water.transform.position = wPos;
                    water.orthographicSize = wSize;
                    water.ResetAspect();
                }
                rt.Release();
                UnityEngine.Object.Destroy(rt);
            }
            if (error == null && tex != null)
            {
                try { File.WriteAllBytes(path, tex.EncodeToPNG()); }
                catch (Exception e) { error = "PNG write threw " + Inner(e); }
            }
            if (tex != null) UnityEngine.Object.Destroy(tex);
            return new { variant, path, ok = error == null, error, subMeshes = subs.Count, draws, frame = Time.frameCount };
        }
    }
}
