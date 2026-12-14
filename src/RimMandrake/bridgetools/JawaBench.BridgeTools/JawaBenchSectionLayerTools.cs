// jawa/section_layers: read the map's drawing sections (Verse.MapDrawer.sections, a private Section[,] that
// jawa/read_paths cannot index: "Array was not a one-dimensional array", Steve2 2026-12-14) and, for each section that
// overlaps a cell rect, its layers' dirty state and sub-meshes (vertex count, finalized, disabled, material, render queue,
// mesh bounds). Built for RIMMANDRAKE_TRACE_IGNITION_SMOKE_STOPPING_AT_SECTION_EDGES: the off-screen texture capture drew
// Ignition's smoke in one section of the rect only, and the set-down asked for each section's smoke sub-mesh at render time.
// READ ONLY: it reads fields and Unity mesh properties; it regenerates, dirties and draws nothing.
using System;
using System.Collections.Generic;
using System.Reflection;
using System.Threading;
using System.Threading.Tasks;
using RimBridgeServer.Sdk;
using UnityEngine;
using Verse;

namespace JawaBench.BridgeTools
{
    public sealed partial class JawaBenchTerrainTools
    {
        private static readonly FieldInfo SectionsField = typeof(MapDrawer).GetField("sections", BindingFlags.Instance | BindingFlags.NonPublic);
        private static readonly FieldInfo SectionLayersField = typeof(Section).GetField("layers", BindingFlags.Instance | BindingFlags.NonPublic);
        private static readonly FieldInfo SectionAnyDirtyField = typeof(Section).GetField("anyLayerDirty", BindingFlags.Instance | BindingFlags.NonPublic);

        [Tool(
            "jawa/section_layers",
            Description =
                "READ ONLY. The map's drawing sections (17x17 cells) that overlap the cell rect x,z,w,h on the CURRENT map, and for " +
                "each section the layers whose type name contains 'layer' (blank: every layer): the layer's Dirty and Visible, and " +
                "each sub-mesh's vertex count (the built mesh and the pending list), finalized, disabled, material name, render queue, " +
                "render layer and mesh bounds. Also the section's CellRect, draw Bounds, dirtyFlags and anyLayerDirty. Reads " +
                "Verse.MapDrawer.sections (private Section[,]), which jawa/read_paths cannot index. Regenerates, dirties and draws nothing.",
            ResultDescription = "success, sections[] of {sx, sz, cellRect, bounds, dirtyFlags, anyLayerDirty, layers[] of {type, dirty, " +
                "visible, subMeshes[] of {material, renderQueue, renderLayer, finalized, disabled, meshVerts, pendingVerts, boundsCenter, " +
                "boundsSize}}}, missing[] (a field this game build does not have), ticksGame, frame.")]
        public static async Task<object> SectionLayers(
            IRimBridgeContext ctx,
            CancellationToken cancellationToken,
            [ToolParameter(Description = "Rect min cell x.")] int x = 0,
            [ToolParameter(Description = "Rect min cell z.")] int z = 0,
            [ToolParameter(Description = "Rect width in cells (1 or more).")] int w = 1,
            [ToolParameter(Description = "Rect height in cells (1 or more).")] int h = 1,
            [ToolParameter(Description = "Substring of the layer type name, e.g. RMSmoke; blank reads every layer.")] string layer = null)
        {
            if (w < 1 || h < 1) return Fail("w and h must be 1 or more.");
            return await ctx.OnMain(() =>
            {
                Map map = Find.CurrentMap;
                if (map == null) return Fail("No current map.");
                var missing = new List<string>();
                if (SectionsField == null) missing.Add("MapDrawer.sections");
                if (SectionLayersField == null) missing.Add("Section.layers");
                if (SectionAnyDirtyField == null) missing.Add("Section.anyLayerDirty");
                if (SectionsField == null || SectionLayersField == null)
                    return Fail("this game build lacks a field the read needs: " + string.Join(", ", missing));
                var all = SectionsField.GetValue(map.mapDrawer) as Section[,];
                if (all == null) return Fail("MapDrawer.sections is null (the map is not drawn yet).");
                var rect = new CellRect(x, z, w, h);
                var outList = new List<object>();
                for (int sx = 0; sx < all.GetLength(0); sx++)
                    for (int sz = 0; sz < all.GetLength(1); sz++)
                    {
                        Section s = all[sx, sz];
                        if (s == null || !s.CellRect.Overlaps(rect)) continue;
                        var layers = new List<object>();
                        var list = SectionLayersField.GetValue(s) as List<SectionLayer>;
                        if (list != null)
                            foreach (SectionLayer l in list)
                            {
                                string tn = l.GetType().Name;
                                if (!string.IsNullOrEmpty(layer) && tn.IndexOf(layer, StringComparison.OrdinalIgnoreCase) < 0) continue;
                                var subs = new List<object>();
                                foreach (LayerSubMesh m in l.subMeshes)
                                {
                                    Bounds b = m.mesh != null ? m.mesh.bounds : new Bounds();
                                    subs.Add(new
                                    {
                                        material = m.material != null ? m.material.name : null,
                                        renderQueue = m.material != null ? m.material.renderQueue : -1,
                                        renderLayer = m.renderLayer,
                                        m.finalized,
                                        m.disabled,
                                        meshVerts = m.mesh != null ? m.mesh.vertexCount : -1,
                                        pendingVerts = m.verts.Count,
                                        boundsCenter = new[] { b.center.x, b.center.y, b.center.z },
                                        boundsSize = new[] { b.size.x, b.size.y, b.size.z },
                                    });
                                }
                                layers.Add(new { type = tn, dirty = l.Dirty, visible = l.Visible, subMeshes = subs });
                            }
                        CellRect cr = s.CellRect, bd = s.Bounds;
                        outList.Add(new
                        {
                            sx, sz,
                            cellRect = new[] { cr.minX, cr.minZ, cr.Width, cr.Height },
                            bounds = new[] { bd.minX, bd.minZ, bd.Width, bd.Height },
                            dirtyFlags = s.dirtyFlags.ToString(),
                            anyLayerDirty = SectionAnyDirtyField != null ? (object)(bool)SectionAnyDirtyField.GetValue(s) : null,
                            layers,
                        });
                    }
                return (object)new { success = true, sections = outList, missing, ticksGame = TicksGameSafe(), frame = Time.frameCount };
            }, cancellationToken);
        }
    }
}
