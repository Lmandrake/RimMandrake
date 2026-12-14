// The fallen ash as grey cover (bar ash; his words at the 0.2.0 walk, ArchBig, 2026-12-12: "the ash on the ground is so
// sparse ... WAY more ash needs to stack up on the map and cover things"). One section layer draws the map's ash depth:
// four triangles per cell that touches ash, with depth at the center and shared corner opacity (RM_AshCoverLook), the
// opacity of a cell RM_AshKernel.CoverOpacity (faint at a dusting, whole at burial depth), over a powdery grey texture in
// world space. It draws over the ground and floors and under the ash clumps, the mound, plants, things and pawns
// (FloorEmplacement), lit by the game like the ground. It follows the depth alone, so it stays until a sweep or the rain
// takes the ash down. RM_AshShow marks a cell when its cover step changes; HeatAshSky.FlushAshCover marks those cells'
// sections once each air step (flag RM_AshCover, Defs/MapMeshFlagDefs).
using System;
using RimWorld;
using UnityEngine;
using Verse;

namespace RimMandrake.Ignition
{
    [StaticConstructorOnStartup]
    public class SectionLayer_RMAshCover : SectionLayer
    {
        public const string FlagDefName = "RM_AshCover";
        private static MapMeshFlagDef flag;
        private static Material mat;

        /// <summary>Ignition's own map-mesh flag for the cover (Defs/MapMeshFlagDefs/RM_Ignition_MapMeshFlags.xml).</summary>
        public static MapMeshFlagDef Flag => flag ?? (flag = DefDatabase<MapMeshFlagDef>.GetNamed(FlagDefName));

        public SectionLayer_RMAshCover(Section section) : base(section)
        {
            relevantChangeTypes = Flag;
        }

        private static Material Mat
        {
            get
            {
                if (mat != null) return mat;
                int n = RM_AshCoverLook.TexSize;
                byte[] p = RM_AshCoverLook.Pixels();
                var px = new Color32[n * n];
                for (int i = 0; i < px.Length; i++) px[i] = new Color32(p[i * 4], p[i * 4 + 1], p[i * 4 + 2], p[i * 4 + 3]);
                var tex = new Texture2D(n, n, TextureFormat.RGBA32, true)
                    { wrapMode = TextureWrapMode.Repeat, filterMode = FilterMode.Bilinear, name = "RM_IgnitionAshCover" };
                tex.SetPixels32(px);
                tex.Apply(true, true);
                mat = new Material(ShaderDatabase.Transparent) { name = "RM_IgnitionAshCover", mainTexture = tex, color = Color.white };
                mat.renderQueue = RM_AshCoverLook.RenderQueue;
                return mat;
            }
        }

        private static readonly double[] corner = new double[4];

        public override void Regenerate()
        {
            ClearSubMeshes(MeshParts.All);
            RM_IgnitionMapComponent comp = RM_IgnitionMapComponent.Of(Map);
            float[] depth = comp?.ashDepth;
            if (depth == null) return;
            float altitude = AltitudeLayer.FloorEmplacement.AltitudeFor();
            CellRect own = section.CellRect;
            LayerSubMesh sm = GetSubMesh(Mat);
            for (int z = own.minZ; z <= own.maxZ; z++)
                for (int x = own.minX; x <= own.maxX; x++)
                {
                    bool any = false;
                    for (int k = 0; k < 4; k++)
                    {
                        int cx = x + (k == 2 || k == 3 ? 1 : 0), cz = z + (k == 1 || k == 2 ? 1 : 0);
                        corner[k] = RM_AshCoverLook.CornerOpacity(Op(comp, depth, cx - 1, cz - 1), Op(comp, depth, cx, cz - 1),
                                                                 Op(comp, depth, cx - 1, cz), Op(comp, depth, cx, cz));
                        if (corner[k] > 0) any = true;
                    }
                    if (!any) continue;
                    int v = sm.verts.Count;
                    sm.verts.Add(new Vector3(x, altitude, z));
                    sm.verts.Add(new Vector3(x, altitude, z + 1));
                    sm.verts.Add(new Vector3(x + 1, altitude, z + 1));
                    sm.verts.Add(new Vector3(x + 1, altitude, z));
                    sm.uvs.Add(new Vector3((float)RM_AshCoverLook.UV(x), (float)RM_AshCoverLook.UV(z), 0f));
                    sm.uvs.Add(new Vector3((float)RM_AshCoverLook.UV(x), (float)RM_AshCoverLook.UV(z + 1), 0f));
                    sm.uvs.Add(new Vector3((float)RM_AshCoverLook.UV(x + 1), (float)RM_AshCoverLook.UV(z + 1), 0f));
                    sm.uvs.Add(new Vector3((float)RM_AshCoverLook.UV(x + 1), (float)RM_AshCoverLook.UV(z), 0f));
                    // The center follows this cell even when its neighbours keep the corners covered.
                    sm.verts.Add(new Vector3(x + 0.5f, altitude, z + 0.5f));
                    sm.uvs.Add(new Vector3((float)(RM_AshCoverLook.UV(x) + RM_AshCoverLook.UV(x + 1)) * 0.5f,
                                           (float)(RM_AshCoverLook.UV(z) + RM_AshCoverLook.UV(z + 1)) * 0.5f, 0f));
                    for (int k = 0; k < 4; k++)
                        sm.colors.Add(CoverColor(corner[k]));
                    sm.colors.Add(CoverColor(Op(comp, depth, x, z)));
                    for (int k = 0; k < 4; k++)
                    {
                        sm.tris.Add(v + k);
                        sm.tris.Add(v + (k + 1) % 4);
                        sm.tris.Add(v + 4);
                    }
                }
            if (sm.verts.Count > 0) sm.FinalizeMesh(MeshParts.All);
        }

        private static Color32 CoverColor(double opacity) =>
            new Color32(255, 255, 255, (byte)Math.Round(255 * Math.Max(0.0, Math.Min(1.0, opacity))));

        /// <summary>A cell's cover opacity; off the map, none.</summary>
        private static double Op(RM_IgnitionMapComponent comp, float[] depth, int x, int z) =>
            comp.InBounds(x, z) ? RM_AshKernel.CoverOpacity(depth[comp.Idx(x, z)], RM_IgnitionMapComponent.AshVisibleDepth) : 0.0;
    }
}
