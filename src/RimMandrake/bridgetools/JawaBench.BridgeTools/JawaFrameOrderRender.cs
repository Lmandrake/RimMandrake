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
// Instanced draws (flecks: a campfire's smoke and glow): the texture renderer's MeshBatchRenderer.RecordBatch sends EVERY draw
// to DrawBatch, while the frame's RecordPass sends a draw with Instancing to DrawBatchInstanced; so an instanced draw rendered
// as one quad with no per-instance data, a flat dark block over the campfire (24,21,16 on ArchBig, 2026-12-15). JawaInstancedRoute
// patches RecordBatch to route them as the frame does, only while this render runs
// (RIMMANDRAKE_FIX_ARTBOARD_CAPTURE_HIDES_CAMPFIRE_UNDER_A_BLOCK).
using System;
using System.Collections.Generic;
using System.Reflection;
using System.Reflection.Emit;
using HarmonyLib;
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
            JawaInstancedRoute.Install();
            var cmds = new List<MeshDrawCommand>();
            MeshDrawSubmission.CopyPendingCommands(cmds, c.cullingMask);
            int instanced = 0;
            foreach (var cmd in cmds) if (cmd.Instancing != null) instanced++;
            LastInstanced = instanced;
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
            JawaInstancedRoute.Active = true;
            try { renderer.Render(c.targetTexture, sorted, view, c.rect, clear); }
            finally { JawaInstancedRoute.Active = false; }
            return sorted.Count;
        }

        /// <summary>The instanced draws (MeshDrawCommand.Instancing set) among the last Render's draws.</summary>
        internal static int LastInstanced;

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

    /// <summary>Routes an instanced draw of the texture renderer to MeshBatchRenderer.DrawBatchInstanced, as the frame's RecordPass
    /// does, while Active (JawaFrameOrderRender.Render only). A transpiler on MeshBatchRenderer.RecordBatch: its one call of
    /// DrawBatch(in FrameContext, VkDescriptorSet, VkDescriptorSet, FinalDrawItem, string) becomes "DrawBatchInstanced when
    /// UseInstanced(draw), else DrawBatch" with the same arguments (the two methods share their parameter list). The game's
    /// own frame never calls RecordBatch, and outside the capture the route is off, so nothing else changes.</summary>
    internal static class JawaInstancedRoute
    {
        internal static bool Active;
        internal static bool Installed;
        internal static string InstallError;
        private static bool _attempted;
        private static MethodInfo _plain, _instanced;
        private static int _sites;

        /// <summary>The routing decision: the route is on and the draw carries instancing.</summary>
        public static bool UseInstanced(FinalDrawItem draw) => Active && draw != null && draw.Instancing != null;

        /// <summary>The engine's two draw methods the transpiler swaps between -> null when either is missing.</summary>
        internal static string Resolve()
        {
            var t = typeof(MeshBatchRenderer);
            foreach (var m in t.GetMethods(BindingFlags.Instance | BindingFlags.NonPublic))
            {
                var ps = m.GetParameters();
                if (m.Name == "DrawBatch" && ps.Length == 5 && ps[3].ParameterType == typeof(FinalDrawItem) && ps[4].ParameterType == typeof(string)) _plain = m;
                if (m.Name == "DrawBatchInstanced" && ps.Length == 5 && ps[3].ParameterType == typeof(FinalDrawItem)) _instanced = m;
            }
            if (_plain == null) return "MeshBatchRenderer.DrawBatch(.., FinalDrawItem, string) not found";
            if (_instanced == null) return "MeshBatchRenderer.DrawBatchInstanced(.., FinalDrawItem, string) not found";
            return null;
        }

        internal static void Install()
        {
            if (_attempted) return;
            _attempted = true;
            try
            {
                string why = Resolve();
                if (why != null) { InstallError = why; return; }
                MethodInfo record = AccessTools.Method(typeof(MeshBatchRenderer), "RecordBatch");
                if (record == null) { InstallError = "MeshBatchRenderer.RecordBatch not found"; return; }
                new Harmony("mandrake.jawabench.artboard.instanced").Patch(record,
                    transpiler: new HarmonyMethod(typeof(JawaInstancedRoute).GetMethod(nameof(Transpiler), BindingFlags.Static | BindingFlags.NonPublic)));
                Installed = _sites == 1;
                if (!Installed && InstallError == null) InstallError = "RecordBatch had " + _sites + " DrawBatch call sites, not 1: left unrouted";
            }
            catch (Exception e) { InstallError = e.GetType().Name + ": " + e.Message; }
        }

        /// <summary>The state a capture reports: "installed", or "not installed: why".</summary>
        internal static string State => Installed ? "installed" : "not installed: " + (InstallError ?? "never attempted");

        private static IEnumerable<CodeInstruction> Transpiler(IEnumerable<CodeInstruction> code, ILGenerator il)
        {
            var list = new List<CodeInstruction>(code);
            try
            {
                int sites = 0;
                foreach (var ci in list) if (ci.Calls(_plain)) sites++;
                _sites = sites;
                if (sites != 1) return list;        // an engine whose RecordBatch changed: leave it whole, Install reports it
                var outList = new List<CodeInstruction>(list.Count + 12);
                foreach (var ci in list)
                {
                    if (!ci.Calls(_plain)) { outList.Add(ci); continue; }
                    // stack: this, &frameContext, frameSet, globalSet, draw, diagnosticPrefix
                    LocalBuilder diag = il.DeclareLocal(typeof(string)), draw = il.DeclareLocal(typeof(FinalDrawItem));
                    Label plain = il.DefineLabel(), end = il.DefineLabel();
                    var first = new CodeInstruction(OpCodes.Stloc, diag);
                    first.labels.AddRange(ci.labels);
                    first.blocks.AddRange(ci.blocks);
                    outList.Add(first);
                    outList.Add(new CodeInstruction(OpCodes.Stloc, draw));
                    outList.Add(new CodeInstruction(OpCodes.Ldloc, draw));
                    outList.Add(new CodeInstruction(OpCodes.Call, typeof(JawaInstancedRoute).GetMethod(nameof(UseInstanced))));
                    outList.Add(new CodeInstruction(OpCodes.Brfalse, plain));
                    outList.Add(new CodeInstruction(OpCodes.Ldloc, draw));
                    outList.Add(new CodeInstruction(OpCodes.Ldloc, diag));
                    outList.Add(new CodeInstruction(OpCodes.Call, _instanced));
                    outList.Add(new CodeInstruction(OpCodes.Br, end));
                    var p = new CodeInstruction(OpCodes.Ldloc, draw);
                    p.labels.Add(plain);
                    outList.Add(p);
                    outList.Add(new CodeInstruction(OpCodes.Ldloc, diag));
                    outList.Add(new CodeInstruction(OpCodes.Call, _plain));
                    var e = new CodeInstruction(OpCodes.Nop);
                    e.labels.Add(end);
                    outList.Add(e);
                }
                return outList;
            }
            catch (Exception e)
            {
                // a transpiler that throws leaves RecordBatch whole: the capture reports the route not installed
                _sites = -1;
                InstallError = "transpiler threw " + e.GetType().Name + ": " + e.Message;
                return list;
            }
        }
    }
}
