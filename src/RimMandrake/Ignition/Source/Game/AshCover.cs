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
                    double c = Op(comp, depth, x, z);
                    double opW = Op(comp, depth, x - 1, z), opE = Op(comp, depth, x + 1, z);
                    double opS = Op(comp, depth, x, z - 1), opN = Op(comp, depth, x, z + 1);
                    double opSW = Op(comp, depth, x - 1, z - 1), opNW = Op(comp, depth, x - 1, z + 1);
                    double opNE = Op(comp, depth, x + 1, z + 1), opSE = Op(comp, depth, x + 1, z - 1);
                    if (c <= 0 && opW <= 0 && opE <= 0 && opS <= 0 && opN <= 0
                        && opSW <= 0 && opNW <= 0 && opNE <= 0 && opSE <= 0)
                        continue;

                    double vSW = RM_AshCoverLook.CornerOpacity(opSW, opS, opW, c);
                    double vS = RM_AshCoverLook.EdgeOpacity(opS, c);
                    double vSE = RM_AshCoverLook.CornerOpacity(opS, opSE, c, opE);
                    double vW = RM_AshCoverLook.EdgeOpacity(opW, c);
                    double vE = RM_AshCoverLook.EdgeOpacity(c, opE);
                    double vNW = RM_AshCoverLook.CornerOpacity(opW, c, opNW, opN);
                    double vN = RM_AshCoverLook.EdgeOpacity(c, opN);
                    double vNE = RM_AshCoverLook.CornerOpacity(c, opE, opN, opNE);

                    // Four half-cell bilinear sub-quads: the center follows this cell (so a swept cell uncovers),
                    // straight patch edges fade uniformly over half a cell with no sawtooth comb, and bare strips
                    // between patches stay bare along their centerline with no X-blots or horizontal seams.
                    AddSubQuad(sm, x, z, x + 0.5f, z + 0.5f, altitude, vSW, vW, c, vS);
                    AddSubQuad(sm, x, z + 0.5f, x + 0.5f, z + 1f, altitude, vW, vNW, vN, c);
                    AddSubQuad(sm, x + 0.5f, z + 0.5f, x + 1f, z + 1f, altitude, c, vN, vNE, vE);
                    AddSubQuad(sm, x + 0.5f, z, x + 1f, z + 0.5f, altitude, vS, c, vE, vSE);
                }
            if (sm.verts.Count > 0) sm.FinalizeMesh(MeshParts.All);
        }

        private static void AddSubQuad(LayerSubMesh sm, float x0, float z0, float x1, float z1, float altitude,
            double a00, double a01, double a11, double a10)
        {
            if (a00 <= 0 && a01 <= 0 && a11 <= 0 && a10 <= 0) return;
            int v = sm.verts.Count;
            sm.verts.Add(new Vector3(x0, altitude, z0));
            sm.verts.Add(new Vector3(x0, altitude, z1));
            sm.verts.Add(new Vector3(x1, altitude, z1));
            sm.verts.Add(new Vector3(x1, altitude, z0));
            RM_AshCoverLook.SubQuadUV(x0, x1, out double du0, out double du1);
            RM_AshCoverLook.SubQuadUV(z0, z1, out double dw0, out double dw1);
            float u0 = (float)du0, u1 = (float)du1;
            float w0 = (float)dw0, w1 = (float)dw1;
            sm.uvs.Add(new Vector3(u0, w0, 0f));
            sm.uvs.Add(new Vector3(u0, w1, 0f));
            sm.uvs.Add(new Vector3(u1, w1, 0f));
            sm.uvs.Add(new Vector3(u1, w0, 0f));
            sm.colors.Add(CoverColor(a00));
            sm.colors.Add(CoverColor(a01));
            sm.colors.Add(CoverColor(a11));
            sm.colors.Add(CoverColor(a10));
            sm.tris.Add(v);
            sm.tris.Add(v + 1);
            sm.tris.Add(v + 2);
            sm.tris.Add(v);
            sm.tris.Add(v + 2);
            sm.tris.Add(v + 3);
        }

        private static Color32 CoverColor(double opacity) =>
            new Color32(255, 255, 255, (byte)Math.Round(255 * Math.Max(0.0, Math.Min(1.0, opacity))));

        /// <summary>A cell's cover opacity; off the map, none.</summary>
        private static double Op(RM_IgnitionMapComponent comp, float[] depth, int x, int z) =>
            comp.InBounds(x, z) ? RM_AshKernel.CoverOpacity(depth[comp.Idx(x, z)], RM_IgnitionMapComponent.AshVisibleDepth) : 0.0;
    }
}
