// The fallen ash as grey cover (bar ash; his words at the 0.2.0 walk, ArchBig, 2026-12-12: "the ash on the ground is so
// sparse ... WAY more ash needs to stack up on the map and cover things"). One section layer draws the map's ash depth:
// four triangles per cell that touches ash, with depth at the center and shared corner opacity (RM_AshCoverLook), the
// opacity of a cell RM_AshKernel.CoverOpacity (faint at a dusting, whole at burial depth, at most
// RM_AshKernel.CoverOverPlantOpacity where a plant stands drawn, review 020 F6), over a powdery grey texture in
// world space. It draws over the ground and floors and under the ash clumps, the mound, plants, things and pawns
// (FloorEmplacement), lit by the game like the ground. It follows the depth alone, so it stays until a sweep or the rain
// takes the ash down. RM_AshShow marks a cell when its cover step changes; HeatAshSky.FlushAshCover marks those cells'
// sections once each air step (flag RM_AshCover, Defs/MapMeshFlagDefs). Relief (finding N2 of the Moving Dunes 0.2.5
// review, 2026-12-19): the steep foot of a bank of deep ash is darkened through the vertex colour
// (RM_AshCoverLook.ReliefShade, from the raw depth); flat ash stays white. RM_AshShow also marks a cell when
// its depth above burial depth crosses a relief step (RM_AshKernel.ReliefStep).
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
            long pm = RM_IgnitionProf.On ? RM_IgnitionProf.Mem() : 0;
            ClearSubMeshes(MeshParts.All);
            RM_IgnitionMapComponent comp = RM_IgnitionMapComponent.Of(Map);
            float[] depth = comp?.ashDepth;
            if (depth == null) return;
            float altitude = AltitudeLayer.FloorEmplacement.AltitudeFor();
            CellRect own = section.CellRect;
            LayerSubMesh sm = GetSubMesh(Mat);
            // the relief shade of every cell of the section and the ring around it (a vertex takes the mean of the
            // shades of the cells that meet there, read the same from either side of a section border)
            int w = own.Width + 2, h = own.Height + 2;
            double[] shade = new double[w * h];
            for (int z = own.minZ - 1; z <= own.maxZ + 1; z++)
                for (int x = own.minX - 1; x <= own.maxX + 1; x++)
                    shade[(z - own.minZ + 1) * w + (x - own.minX + 1)] =
                        RM_AshCoverLook.ReliefShadeAt(depth, comp.Width, comp.Height, x, z, comp.AshHolds);
            double Sh(int x, int z) => shade[(z - own.minZ + 1) * w + (x - own.minX + 1)];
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

                    // Even cover (the cell and its eight neighbours alike, as on ground buried whole): every corner and
                    // edge value is c, so one quad draws what the four sub-quads would, with a quarter of the vertices
                    // (in this game build every vertex handed to a mesh is copied on the managed heap).
                    double s = Sh(x, z), sW = Sh(x - 1, z), sE = Sh(x + 1, z), sS = Sh(x, z - 1), sN = Sh(x, z + 1);
                    double sSW = Sh(x - 1, z - 1), sSE = Sh(x + 1, z - 1), sNW = Sh(x - 1, z + 1), sNE = Sh(x + 1, z + 1);
                    // (and no relief shade on the cell or round it: a shaded vertex needs the sub-quads)
                    if (!RM_IgnitionProf.NoFix && s == 0 && sW == 0 && sE == 0 && sS == 0 && sN == 0
                        && sSW == 0 && sSE == 0 && sNW == 0 && sNE == 0 && c == opW && c == opE && c == opS && c == opN && c == opSW && c == opNW && c == opNE && c == opSE
                        && RM_AshCoverLook.CornerOpacity(c, c, c, c) == c && RM_AshCoverLook.EdgeOpacity(c, c) == c)
                    {
                        AddSubQuad(sm, x, z, x + 1f, z + 1f, altitude, c, c, c, c, 255, 255, 255, 255);
                        continue;
                    }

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
                    byte lC = RM_AshCoverLook.ReliefChannel(s);
                    byte lSW = RM_AshCoverLook.ReliefChannel(RM_AshCoverLook.ReliefCorner(sSW, sS, sW, s));
                    byte lS = RM_AshCoverLook.ReliefChannel(RM_AshCoverLook.ReliefEdge(sS, s));
                    byte lSE = RM_AshCoverLook.ReliefChannel(RM_AshCoverLook.ReliefCorner(sS, sSE, s, sE));
                    byte lW = RM_AshCoverLook.ReliefChannel(RM_AshCoverLook.ReliefEdge(sW, s));
                    byte lE = RM_AshCoverLook.ReliefChannel(RM_AshCoverLook.ReliefEdge(s, sE));
                    byte lNW = RM_AshCoverLook.ReliefChannel(RM_AshCoverLook.ReliefCorner(sW, s, sNW, sN));
                    byte lN = RM_AshCoverLook.ReliefChannel(RM_AshCoverLook.ReliefEdge(s, sN));
                    byte lNE = RM_AshCoverLook.ReliefChannel(RM_AshCoverLook.ReliefCorner(s, sE, sN, sNE));

                    AddSubQuad(sm, x, z, x + 0.5f, z + 0.5f, altitude, vSW, vW, c, vS, lSW, lW, lC, lS);
                    AddSubQuad(sm, x, z + 0.5f, x + 0.5f, z + 1f, altitude, vW, vNW, vN, c, lW, lNW, lN, lC);
                    AddSubQuad(sm, x + 0.5f, z + 0.5f, x + 1f, z + 1f, altitude, c, vN, vNE, vE, lC, lN, lNE, lE);
                    AddSubQuad(sm, x + 0.5f, z, x + 1f, z + 0.5f, altitude, vS, c, vE, vSE, lS, lC, lE, lSE);
                }
            if (RM_IgnitionProf.On) pm = RM_IgnitionProf.AddNamed("ashcover.build", pm);
            if (sm.verts.Count > 0) sm.FinalizeMesh(MeshParts.All);
            if (RM_IgnitionProf.On) RM_IgnitionProf.AddNamed("ashcover.finalize", pm);
        }

        private static void AddSubQuad(LayerSubMesh sm, float x0, float z0, float x1, float z1, float altitude,
            double a00, double a01, double a11, double a10, byte l00, byte l01, byte l11, byte l10)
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
            sm.colors.Add(CoverColor(a00, l00));
            sm.colors.Add(CoverColor(a01, l01));
            sm.colors.Add(CoverColor(a11, l11));
            sm.colors.Add(CoverColor(a10, l10));
            sm.tris.Add(v);
            sm.tris.Add(v + 1);
            sm.tris.Add(v + 2);
            sm.tris.Add(v);
            sm.tris.Add(v + 2);
            sm.tris.Add(v + 3);
        }

        /// <summary>The vertex colour: grey level `light` (255 where no relief shade falls) and the cover's opacity.</summary>
        private static Color32 CoverColor(double opacity, byte light) =>
            new Color32(light, light, light, (byte)Math.Round(255 * Math.Max(0.0, Math.Min(1.0, opacity))));

        /// <summary>A cell's cover opacity, thinned where a plant stands drawn (RM_AshKernel.CoverOverPlantOpacity); off the
        /// map, none. The standing plant is the drawn ash book's (RM_AshShow.PlantStands): a change of it marks the section
        /// through CoverChanged like a change of depth.</summary>
        private static double Op(RM_IgnitionMapComponent comp, float[] depth, int x, int z)
        {
            if (!comp.InBounds(x, z)) return 0.0;
            int i = comp.Idx(x, z);
            return RM_AshKernel.CoverOpacity(depth[i], RM_IgnitionMapComponent.AshVisibleDepth,
                comp.AshPlantStandsAt(i));
        }
    }
}
