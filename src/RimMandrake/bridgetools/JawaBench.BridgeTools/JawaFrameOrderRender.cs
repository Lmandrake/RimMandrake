// The off-screen render of jawa/artboard_capture (target 'texture'), in the order the game's own frame draws.
// RimWorld 1.7 runs on Waylith. Its Camera.Render() (UnityStubs) hands the frame's pending draws to the texture renderer
// (RimWorld.dll CameraTextureBaker -> Waylith MeshBatchRenderer.RecordBatch) in RAW submission order: map section by map
// section, every layer of one section before the next. The game's frame (RimWorldWaylith.Rendering.MapRenderFeature) sorts
// the same draws by Waylith.Rendering.DrawSortKey: opaque before transparent, then render queue, then (transparent) a far-to-
// near depth rank (TransparentDepthOrder), then submission order. Measured 2026-12-14 on Steve2 (scene_artboard_smoke_sections.py,
// run 20261214T083006): in raw order Ignition's smoke and vanilla BlindSmoke were cut off on 17-cell section lines and the
// light overlay's tint was missing; in this order every section matched the frame
// (RIMMANDRAKE_REPAIR_ARTBOARD_TEXTURE_CUTTING_SMOKE_AT_SECTIONS).
// Not in this render, as not in Camera.Render()'s: what the camera's OnPreCull/OnPreRender messages queue (weather), and the
// frame's screen-grab and post passes (distortion flecks).
using System;
using System.Collections.Generic;
using UnityEngine;
using Waylith.Rendering;

namespace JawaBench.BridgeTools
{
    internal static class JawaFrameOrderRender
    {
        /// <summary>The render queue the frame sorts a queued draw by (DrawItemFactory.TryMake: the override, else the material's).</summary>
        internal static int QueueOf(in MeshDrawCommand c) => c.RenderQueueOverride > 0 ? c.RenderQueueOverride : c.Material.RenderQueue;

        /// <summary>Render the camera's pending draws (its culling mask's layers) into its target texture in the frame's order.
        /// -> the number of draws handed over. depthRank false: queue then submission order only (the variants' 'sorted').
        /// Throws when there is no texture renderer or no target, where Camera.Render() silently drew nothing.</summary>
        internal static int Render(Camera c, bool depthRank = true)
        {
            var renderer = UnityStubs.Rendering.CameraTextureRenderer.Current;
            if (renderer == null) throw new InvalidOperationException("CameraTextureRenderer.Current is null: no texture renderer");
            if (c.targetTexture == null) throw new InvalidOperationException("the camera has no target texture");
            var cmds = new List<MeshDrawCommand>();
            MeshDrawSubmission.CopyPendingCommands(cmds, c.cullingMask);
            var view = UnityStubs.Rendering.CameraViewFactory.GetView(c);
            int[] rank = depthRank ? DepthRanks(cmds, view.View) : new int[cmds.Count];
            var keys = new long[cmds.Count];
            var idx = new int[cmds.Count];
            for (int i = 0; i < cmds.Count; i++)
            {
                int q = QueueOf(cmds[i]);
                keys[i] = ((q > 2500 ? 1L : 0L) << 62) | ((long)(q & 0x1FFF) << 48) | ((long)(rank[i] & 0xFFFF) << 32) | (uint)i;
                idx[i] = i;
            }
            Array.Sort(keys, idx);
            var sorted = new List<MeshDrawCommand>(cmds.Count);
            foreach (int i in idx) sorted.Add(cmds[i]);
            Color? clear = (c.clearFlags == CameraClearFlags.Skybox || c.clearFlags == CameraClearFlags.Color) ? (Color?)c.backgroundColor : null;
            renderer.Render(c.targetTexture, sorted, view, c.rect, clear);
            return sorted.Count;
        }

        /// <summary>The frame's depth rank of each transparent draw (queue over 2500), as RimWorldWaylith.Rendering.
        /// TransparentDepthOrder computes it: the view-space depth of the draw's sort centre (its instancing centre, else its
        /// sub-mesh bounds' centre, a section sub-mesh whose y range differs from its mesh's at its lowest y), farthest first,
        /// equal depths (to 1/4096) one rank. Opaque draws rank 0.</summary>
        internal static int[] DepthRanks(List<MeshDrawCommand> cmds, System.Numerics.Matrix4x4 view)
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
                    // TransparentDepthOrder.TransformPoint is M11*x + M12*y + M13*z + M14: the transpose of Vector3.Transform's
                    p = System.Numerics.Vector3.Transform(new System.Numerics.Vector3((b.MinX + b.MaxX) * 0.5f,
                        section ? b.MinY : (b.MinY + b.MaxY) * 0.5f, (b.MinZ + b.MaxZ) * 0.5f), System.Numerics.Matrix4x4.Transpose(cmd.Matrix));
                }
                float d = Math.Abs(System.Numerics.Vector3.Transform(p, System.Numerics.Matrix4x4.Transpose(view)).Z);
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
    }
}
