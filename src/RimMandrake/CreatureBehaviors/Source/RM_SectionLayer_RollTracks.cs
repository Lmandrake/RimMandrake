using System.Collections.Generic;
using System.Diagnostics;
using RimWorld;
using UnityEngine;
using UnityEngine.Rendering;
using Verse;

namespace RimMandrake.CreatureBehaviors
{
    /// <summary>Draws the grid's rolled tracks: strips of ground whose corners carry the light (RM_RollLay), one mesh a
    /// section, one material for all. Just above the footprints.</summary>
    [StaticConstructorOnStartup]
    public class RM_SectionLayer_RollTracks : SectionLayer
    {
        private const float SnowDepth = 0.25f;      // as RM_SectionLayer_TrackPrints

        private static Material material;
        private static RM_RollLay lay;
        private static Vector2 layLight;
        private static readonly List<RM_RollVert> verts = new List<RM_RollVert>(4096);
        private static readonly List<int> tris = new List<int>(16384);
        private static readonly List<RM_RollItem> items = new List<RM_RollItem>(256);
        private static readonly RM_RollRecord[] here = new RM_RollRecord[RM_RollPool.PerCell];

        // Each section keeps the marks it has worked out, so a step costs the marks round it and not the whole section.
        // danger: memory, on a big map with traffic everywhere: only the sections drawn last keep theirs.
        private const int SectionsKept = 24;
        // danger: a section of a game that is gone holds its whole map in memory, so it is only pointed at
        private static readonly List<System.WeakReference<RM_RollCache>> keepers = new List<System.WeakReference<RM_RollCache>>();
        private readonly RM_RollCache cache = new RM_RollCache();
        private long shown = -1L;                   // what the mesh shows now (RM_RollLay.Whole and the light)

        public RM_SectionLayer_RollTracks(Section section) : base(section)
        {
            relevantChangeTypes = (ulong)RM_TrackDefOf.RM_TrackPrints | (ulong)MapMeshFlagDefOf.Snow;
        }

        public override bool Visible => RM_CreatureBehaviorsSettings.tracksEnabled && RM_CreatureBehaviorsSettings.rollTracksEnabled;

        public override void Regenerate()
        {
            RM_MapComponent_TrackGrid grid = RM_MapComponent_TrackGrid.For(Map);
            RM_RollPool rolls = grid?.Rolls;
            if (rolls == null || rolls.Count == 0) { Nothing(); return; }
            long started = Stopwatch.GetTimestamp();

            Vector2 light = RM_SandReliefBaker.LightOf(Map);
            float strength = Mathf.Clamp01(RM_CreatureBehaviorsSettings.trackPrintOpacity);
            int now = Find.TickManager.TicksGame, records = 0;
            CellIndices indices = Map.cellIndices;
            CellRect inner = section.CellRect;
            items.Clear();
            foreach (IntVec3 c in inner.ExpandedBy(1).ClipInsideMap(Map))
            {
                int n = rolls.At(indices.CellToIndex(c), here);
                if (n == 0) continue;
                bool around = !inner.Contains(c), snow = Map.snowGrid.GetDepth(c) >= SnowDepth;
                for (int i = 0; i < n; i++)
                {
                    if (!grid.TryGetRollStyle(here[i].style, out RM_GaitSpec spec)) continue;
                    int step = RM_TrackLay.AgeStep(now - here[i].tick), inDir = here[i].inDir, outDir = here[i].outDir;
                    if (spec.Rolls)
                    {
                        // where the next piece is gone (wiped, blown away, pushed out of a full cell) the track runs out
                        // softly in this cell; at the edge of hard ground it runs up to the edge
                        if (outDir >= 0 && Ends(rolls, c, outDir, here[i].style)) outDir = -1;
                        if (inDir >= 0 && Ends(rolls, c, (inDir + 4) & 7, here[i].style)) inDir = -1;
                    }
                    items.Add(new RM_RollItem
                    {
                        spec = spec, x = c.x, z = c.z, inDir = inDir, outDir = outDir, tick = here[i].tick,
                        snow = snow, old = step >= 2, around = around, opacity = strength * RM_TrackLay.AgeOpacity[step]
                    });
                    if (!around) records++;
                }
            }
            if (items.Count == 0) { Nothing(); return; }
            long whole = RM_RollLay.Whole(items) * 31L + light.GetHashCode();
            // boot prints and melting snow call for a redraw as well: the same tracks need none
            if (whole == shown && (subMeshes.Count == 0 || subMeshes[0].finalized && subMeshes[0].mesh != null)) return;
            if (lay == null || light != layLight)
            {
                lay = new RM_RollLay(verts, tris, light.x, light.y, false);
                layLight = light;
            }
            if (cacheLight != light) { cache.Clear(); cacheLight = light; }
            ClearSubMeshes(MeshParts.All);
            verts.Clear();
            tris.Clear();
            cache.made = 0;
            long read = Stopwatch.GetTimestamp();
            RM_TrackGridDiag.rollReadTicks += read - started;
            lay.LayAll(items, cache);
            RM_TrackGridDiag.rollLayTicks += Stopwatch.GetTimestamp() - read;
            if (tris.Count > 0) Fill();
            shown = whole;
            KeepLast();
            RM_TrackGridDiag.NotedRollMesh(records, cache.made, verts.Count, Stopwatch.GetTimestamp() - started);
        }

        private bool Ends(RM_RollPool rolls, IntVec3 c, int dir, ushort style)
        {
            IntVec3 n = new IntVec3(c.x + RM_RollLay.StepX(dir), 0, c.z + RM_RollLay.StepZ(dir));
            if (!n.InBounds(Map) || rolls.GoesOn(Map.cellIndices.CellToIndex(n), dir, style)) return false;
            return RM_TrackGridPatches.SurfaceAt(n, Map) != null;
        }

        private Vector2 cacheLight;

        private void Nothing()
        {
            if (shown == 0L) return;
            ClearSubMeshes(MeshParts.All);
            cache.Clear();
            shown = 0L;
        }

        private void KeepLast()
        {
            keepers.RemoveAll(k => !k.TryGetTarget(out RM_RollCache other) || other == cache);
            keepers.Add(new System.WeakReference<RM_RollCache>(cache));
            if (keepers.Count <= SectionsKept) return;
            if (keepers[0].TryGetTarget(out RM_RollCache first)) first.Clear();
            keepers.RemoveAt(0);
        }

        private void Fill()
        {
            if (material == null) material = SolidColorMaterials.SimpleSolidColorMaterial(Color.white, careAboutVertexColors: true);
            long copy = Stopwatch.GetTimestamp();
            LayerSubMesh mesh = GetSubMesh(material);
            mesh.mesh.indexFormat = IndexFormat.UInt32;
            float y = AltitudeLayer.Filth.AltitudeFor(5.5f);
            for (int i = 0; i < verts.Count; i++)
            {
                RM_RollVert v = verts[i];
                mesh.verts.Add(new Vector3(v.x, y, v.z));
                mesh.colors.Add(new Color32(v.r, v.g, v.b, v.a));
            }
            mesh.tris.AddRange(tris);
            long upload = Stopwatch.GetTimestamp();
            RM_TrackGridDiag.rollCopyTicks += upload - copy;
            FinalizeMesh(MeshParts.Verts | MeshParts.Tris | MeshParts.Colors);
            RM_TrackGridDiag.rollUploadTicks += Stopwatch.GetTimestamp() - upload;
        }
    }
}
