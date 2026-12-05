// The painted smoke (plan.md §Plumes: "Paint the same sampled density used by breath, eye effects and sight"). One section
// layer reads smokeHead (with a fainter share of the overhead puffs and a room's roof layer, RM_SmokePaint.Shown) and the
// head-height material of every cell, and draws a soft cloud quad per smoky cell: neutral greys, pale for grass, dark for
// tar (RM_SmokePaint). The air step marks the sections whose smoke changed (RM_IgnitionMapComponent.MarkSmokePaint), so a
// section is rebuilt only when its smoke moved. Off (smokeAndVentilationEnabled): nothing is painted.
// Second-look repair: the clouds are drawn after the game's light (TransparentPostLight) and dimmed by the sky's glow
// only, so the red-sun sky and firelight never tint them; each section draws its own cells and one ring of its neighbours'
// cells, every cloud clipped to the section (RM_SmokePaint.Clip), as ONE mesh in one global cell order with the colour
// and opacity in vertex colours, so two sections paint their shared edge alike; a cell at the meeting of two kinds of
// smoke paints both (RM_SmokePaint.Mix).
using System;
using System.Collections.Generic;
using RimWorld;
using UnityEngine;
using Verse;

namespace RimMandrake.Ignition
{
    public class SectionLayer_RMSmoke : SectionLayer
    {
        private const string CloudTex = "Things/Gas/GasCloudThickA";   // vanilla's soft gas cloud
        // ONE material for all smoke (drawn after the light): each cloud's colour and opacity ride in its vertex colours,
        // as vanilla prints a static thing's colour; the material's own colour carries only the sky's brightness
        // (SetBrightness). One sub-mesh per section, its clouds in one global cell order: two sections paint the pixels
        // beside their shared edge from the same clouds in the same order (the cut seams of the second-look staging came
        // from per-level materials that each section drew in its own order over a texture whose grey varies)
        private static Material mat;
        private static float brightness = 1f;
        private static readonly int[] nbMat = new int[9];
        private static readonly double[] nbShown = new double[9];

        public SectionLayer_RMSmoke(Section section) : base(section)
        {
            relevantChangeTypes = MapMeshFlagDefOf.Gas;
        }

        private static Material Mat
        {
            get
            {
                if (mat != null) return mat;
                mat = new Material(MaterialPool.MatFrom(CloudTex, ShaderDatabase.TransparentPostLight, Color.white));
                mat.name = "RM_IgnitionSmoke";
                mat.renderQueue = RM_SmokePaint.RenderQueue;
                mat.color = new Color(brightness, brightness, brightness, 1f);
                return mat;
            }
        }

        /// <summary>Dim the smoke to the sky's glow (drawn after the light, the smoke takes brightness here and never hue).
        /// Called every frame; changes the material only when the brightness moved by a visible step.</summary>
        public static void SetBrightness(float skyGlow)
        {
            float b = (float)RM_SmokePaint.Brightness(skyGlow);
            if (Mathf.Abs(b - brightness) < 0.01f) return;
            brightness = b;
            if (mat != null) mat.color = new Color(b, b, b, 1f);
            for (int j = 0; j < 2; j++)
            {
                if (sheetMat[j] != null) sheetMat[j].color = new Color(b, b, b, 1f);
            }
        }

        // ---- tar (his words at the second look, 2026-12-05: "tar smoke really should be extremely black at all times";
        // the fresh judge: tar sat "like dark stains or mould"): a dissolve of two panned noise textures, one cutout
        // material per layer whose texture alpha is the noise's rank (RM_SmokePaint.TarCut*); the corner vertex alpha sets
        // the share shown, so the threshold runs smoothly across a cell and every texel shown is tar black; the lobes drift
        // with the wind on their own pans (their tiles are longer than the flow sheets')
        private static readonly double[] tarPanX = new double[2], tarPanZ = new double[2];
        private static readonly Material[] tarCutMat = new Material[2];

        private static Material TarCutMat(int layer)
        {
            if (tarCutMat[layer] != null) return tarCutMat[layer];
            int n = RM_SmokePaint.TarTexSize;
            double[] alpha = RM_SmokePaint.TarCutAlpha(layer);
            string name = "RM_IgnitionSmokeTarCut" + layer;
            RM_SmokePaint.ColorOf(TarKind, out double r, out double g, out double b);
            var tex = new Texture2D(n, n, TextureFormat.RGBA32, true) { wrapMode = TextureWrapMode.Repeat, filterMode = FilterMode.Bilinear, name = name };
            var px = new Color32[n * n];
            for (int i = 0; i < px.Length; i++)
                px[i] = new Color32((byte)Math.Round(255 * r), (byte)Math.Round(255 * g), (byte)Math.Round(255 * b), (byte)Math.Round(255 * alpha[i]));
            tex.SetPixels32(px);
            tex.Apply(true, true);
            var m = new Material(ShaderDatabase.Cutout) { name = name, mainTexture = tex };
            if (m.HasProperty("_Cutoff")) m.SetFloat("_Cutoff", (float)RM_SmokePaint.TarCutoff);
            ApplyTarPan(m, layer);
            return tarCutMat[layer] = m;
        }

        private static void ApplyTarPan(Material m, int layer)
        {
            RM_SmokePaint.TarOffset(tarPanX[layer], tarPanZ[layer], layer, out double ou, out double ov);
            m.mainTextureOffset = new Vector2((float)ou, (float)ov);
        }

        // ---- the flow (his second look, 2026-12-05: "unchanging"): two soft noise sheets over the smoky cells, panned with
        // the wind every frame by the material's texture offset (RM_SmokePaint.Flow*), so the billows drift and re-form
        // between rebuilds; the cloud quads under them keep the cell's opacity on average (BlobAlphaUnderFlow)
        private static readonly Material[] sheetMat = new Material[2];
        private static readonly double[] panX = new double[2], panZ = new double[2];
        private static int panTick = -1;

        private static Material SheetMat(int layer)
        {
            if (sheetMat[layer] != null) return sheetMat[layer];
            int n = RM_SmokePaint.FlowTexSize;
            double[] noise = RM_SmokePaint.FlowNoise(layer);
            var tex = new Texture2D(n, n, TextureFormat.RGBA32, true) { wrapMode = TextureWrapMode.Repeat, filterMode = FilterMode.Bilinear, name = "RM_IgnitionSmokeFlow" + layer };
            var px = new Color32[n * n];
            for (int i = 0; i < px.Length; i++) px[i] = new Color32(255, 255, 255, (byte)Math.Round(255 * noise[i]));
            tex.SetPixels32(px);
            tex.Apply(true, true);
            var m = new Material(ShaderDatabase.TransparentPostLight) { name = "RM_IgnitionSmokeFlow" + layer, mainTexture = tex };
            m.renderQueue = RM_SmokePaint.RenderQueue;
            m.color = new Color(brightness, brightness, brightness, 1f);
            ApplyPan(m, layer);
            return sheetMat[layer] = m;
        }

        private static void ApplyPan(Material m, int layer)
        {
            RM_SmokePaint.FlowOffset(panX[layer], panZ[layer], layer, out double ou, out double ov);
            m.mainTextureOffset = new Vector2((float)ou, (float)ov);
        }

        /// <summary>Pan the two sheets by the game ticks since the last frame (paused: none) under the map's weather wind.
        /// Called every frame from MapComponentUpdate.</summary>
        public static void UpdateFlow(WindSample wind)
        {
            int now = Find.TickManager?.TicksGame ?? 0;
            if (panTick < 0 || now < panTick || now - panTick > 60000) panTick = now;   // a load or a jump: start here
            long dt = now - panTick;
            if (dt <= 0) return;
            for (int j = 0; j < 2; j++)
            {
                RM_SmokePaint.FlowAdvance(ref panX[j], ref panZ[j], j, wind.Vx, wind.Vy, panTick, dt);
                if (sheetMat[j] != null) ApplyPan(sheetMat[j], j);
                RM_SmokePaint.FlowAdvance(ref tarPanX[j], ref tarPanZ[j], j, wind.Vx, wind.Vy, panTick, dt, RM_SmokePaint.TarTileCells[j]);
                if (tarCutMat[j] != null) ApplyTarPan(tarCutMat[j], j);
            }
            panTick = now;
        }

        // per rebuild: the section and its ring, each cell's paint (index (z - minZ + 1) * w + (x - minX + 1))
        private static int[] bufM1 = new int[0], bufM2 = new int[0];
        private static double[] bufA1 = new double[0], bufA2 = new double[0], bufT = new double[0];
        private static readonly System.Diagnostics.Stopwatch watch = new System.Diagnostics.Stopwatch();

        public override void Regenerate()
        {
            ClearSubMeshes(MeshParts.All);
            RM_IgnitionMapComponent comp = RM_IgnitionMapComponent.Of(Map);
            if (comp == null || comp.smokeHead == null || !RM_IgnitionSettings.smokeAndVentilationEnabled) return;
            watch.Restart();
            float altitude = AltitudeLayer.Gas.AltitudeFor();
            CellRect own = section.CellRect;
            int w = own.Width + 2, h = own.Height + 2;
            if (bufM1.Length < w * h) { bufM1 = new int[w * h]; bufM2 = new int[w * h]; bufA1 = new double[w * h]; bufA2 = new double[w * h]; bufT = new double[w * h]; }
            LayerSubMesh sm = GetSubMesh(Mat);
            bool any = false;
            // this section's cells and one ring around it, row by row (the one global order), each cloud clipped here
            for (int z = own.minZ - 1; z <= own.maxZ + 1; z++)
                for (int x = own.minX - 1; x <= own.maxX + 1; x++)
                {
                    int b = (z - own.minZ + 1) * w + (x - own.minX + 1);
                    bufM1[b] = bufM2[b] = -1; bufA1[b] = bufA2[b] = bufT[b] = 0;
                    if (!comp.InBounds(x, z)) continue;
                    if (!CellPaint(comp, x, z, out int m1, out double a1, out int m2, out double a2)) continue;
                    any = true;
                    // tar paints by its masks (below), never by the cloud and sheets of the other smokes
                    double tarOp = 0.0;
                    if (m1 == TarKind) { tarOp += a1; a1 = 0.0; }
                    if (m2 == TarKind && m2 != m1) { tarOp += a2; a2 = 0.0; }
                    bufM1[b] = m1; bufA1[b] = a1; bufM2[b] = m2; bufA2[b] = a2; bufT[b] = tarOp;
                    // the cloud under the sheets keeps the cell's opacity on average (RM_SmokePaint.BlobAlphaUnderFlow)
                    double op = a1 + a2, floor = (a1 * RM_SmokePaint.FlowFloorOf(m1) + a2 * RM_SmokePaint.FlowFloorOf(m2)) / Math.Max(op, 1e-9);
                    double keep = op > 0 ? RM_SmokePaint.BlobAlphaUnderFlow(op, floor) / op : 0.0;
                    if (a1 > 0) AddCloud(sm, x, z, own, altitude, ColorOf(m1, a1 * keep));
                    if (a2 > 0) AddCloud(sm, x, z, own, altitude, ColorOf(m2, a2 * keep));
                    if (!(tarOp > 0)) continue;
                    double core = RM_SmokePaint.TarCoreAlpha(tarOp);
                    if (core > 0) AddCloud(sm, x, z, own, altitude, ColorOf(TarKind, core));
                }
            int blobVerts = sm.verts.Count;
            if (blobVerts > 0) sm.FinalizeMesh(MeshParts.All);
            long blobTicks = watch.ElapsedTicks;
            int flowVerts = AddTarCut(own, w, altitude);
            if (any)
                for (int j = 0; j < 2; j++)
                {
                    LayerSubMesh fm = GetSubMesh(SheetMat(j));
                    AddSheet(fm, own, w, altitude, j);
                    flowVerts += fm.verts.Count;
                    if (fm.verts.Count > 0) fm.FinalizeMesh(MeshParts.All);
                }
            watch.Stop();
            comp.paintRebuilds++;
            comp.paintBlobVerts += blobVerts;
            comp.paintFlowVerts += flowVerts;
            comp.paintBlobMs += (float)(blobTicks * 1000.0 / System.Diagnostics.Stopwatch.Frequency);
            comp.paintFlowMs += (float)((watch.ElapsedTicks - blobTicks) * 1000.0 / System.Diagnostics.Stopwatch.Frequency);
        }

        /// <summary>One flow sheet over this section's cells: a cell-sized quad per cell that touches smoke, each corner's
        /// opacity the mean sheet opacity (RM_SmokePaint.FlowSheetAlpha) of the four cells that meet there and its colour
        /// theirs weighted by opacity, so the sheet fades out at the plume's edge and meets the next section with no seam;
        /// texture coordinates in world space (RM_SmokePaint.FlowUV), panned by the material's offset.</summary>
        private static void AddSheet(LayerSubMesh sm, CellRect own, int w, float altitude, int layer)
        {
            var ca = new double[4];
            var cc = new Color32[4];
            for (int z = own.minZ; z <= own.maxZ; z++)
                for (int x = own.minX; x <= own.maxX; x++)
                {
                    bool lit = false;
                    for (int k = 0; k < 4; k++)
                    {
                        int cx = x + (k == 2 || k == 3 ? 1 : 0), cz = z + (k == 1 || k == 2 ? 1 : 0);   // corners in AddCloud's order
                        double sa = 0, r = 0, g = 0, bl = 0, wsum = 0;
                        for (int dz = -1; dz <= 0; dz++)
                            for (int dx = -1; dx <= 0; dx++)
                            {
                                int b = (cz + dz - own.minZ + 1) * w + (cx + dx - own.minX + 1);
                                double a1 = bufA1[b], a2 = bufA2[b], op = a1 + a2;
                                if (!(op > 0)) continue;
                                sa += RM_SmokePaint.FlowSheetAlpha(op);
                                RM_SmokePaint.ColorOf(bufM1[b], out double r1, out double g1, out double b1);
                                r += a1 * r1; g += a1 * g1; bl += a1 * b1; wsum += a1;
                                if (a2 > 0)
                                {
                                    RM_SmokePaint.ColorOf(bufM2[b], out double r2, out double g2, out double b2);
                                    r += a2 * r2; g += a2 * g2; bl += a2 * b2; wsum += a2;
                                }
                            }
                        ca[k] = sa / 4.0;
                        if (ca[k] > 0) lit = true;
                        cc[k] = wsum > 0
                            ? new Color32((byte)Math.Round(255 * r / wsum), (byte)Math.Round(255 * g / wsum), (byte)Math.Round(255 * bl / wsum),
                                          (byte)Math.Round(255 * Math.Min(1.0, ca[k])))
                            : new Color32(0, 0, 0, 0);
                    }
                    if (!lit) continue;
                    int v = sm.verts.Count;
                    sm.verts.Add(new Vector3(x, altitude, z));
                    sm.verts.Add(new Vector3(x, altitude, z + 1));
                    sm.verts.Add(new Vector3(x + 1, altitude, z + 1));
                    sm.verts.Add(new Vector3(x + 1, altitude, z));
                    sm.uvs.Add(new Vector3((float)RM_SmokePaint.FlowUV(x, layer), (float)RM_SmokePaint.FlowUV(z, layer), 0f));
                    sm.uvs.Add(new Vector3((float)RM_SmokePaint.FlowUV(x, layer), (float)RM_SmokePaint.FlowUV(z + 1, layer), 0f));
                    sm.uvs.Add(new Vector3((float)RM_SmokePaint.FlowUV(x + 1, layer), (float)RM_SmokePaint.FlowUV(z + 1, layer), 0f));
                    sm.uvs.Add(new Vector3((float)RM_SmokePaint.FlowUV(x + 1, layer), (float)RM_SmokePaint.FlowUV(z, layer), 0f));
                    for (int k = 0; k < 4; k++) sm.colors.Add(cc[k]);
                    sm.tris.Add(v); sm.tris.Add(v + 1); sm.tris.Add(v + 2);
                    sm.tris.Add(v); sm.tris.Add(v + 2); sm.tris.Add(v + 3);
                }
        }

        private static readonly int TarKind = RM_SmokeMaterialSurface.Ordinal(SmokeMaterialKind.Tar);
        /// <summary>This section's tar (bufT, with its ring) as one quad a cell in each layer's dissolve material, laid
        /// RM_SmokePaint.TarCutPasses times (the cutout shader blends a shown texel by the alpha it clipped on, so the
        /// passes stack it to tar black), each a hair above the last so no depth test drops one. Each corner's vertex alpha
        /// is the mean share of the four cells meeting there (RM_SmokePaint.TarCutCornerShare, TarCutVertexByte), so the
        /// lobes thin out smoothly toward the plume's edge with no cut. Texture coordinates in world space
        /// (RM_SmokePaint.TarUV), panned by the material's offset. Returns the vertices laid.</summary>
        private int AddTarCut(CellRect own, int w, float altitude)
        {
            int verts = 0, passes = RM_SmokePaint.TarCutPasses;
            var cb = new byte[4];
            for (int j = 0; j < 2; j++)
            {
                LayerSubMesh tm = GetSubMesh(TarCutMat(j));
                for (int z = own.minZ; z <= own.maxZ; z++)
                    for (int x = own.minX; x <= own.maxX; x++)
                    {
                        bool lit = false;
                        for (int k = 0; k < 4; k++)
                        {
                            int ci = x - own.minX + 1 + (k == 2 || k == 3 ? 1 : 0), ck = z - own.minZ + 1 + (k == 1 || k == 2 ? 1 : 0);   // AddCloud's corner order
                            cb[k] = RM_SmokePaint.TarCutVertexByte(RM_SmokePaint.TarCutCornerShare(bufT, w, ci, ck));
                            if (cb[k] > RM_SmokePaint.TarCutClosedByte) lit = true;   // a quad of closed corners shows nothing
                        }
                        if (!lit) continue;
                        for (int p = 0; p < passes; p++)
                            verts += AddTarQuad(tm, x, z, altitude + p * TarPassLift, j, cb);
                    }
                if (tm.verts.Count > 0) tm.FinalizeMesh(MeshParts.All);
            }
            return verts;
        }

        // the lift between tar passes: a thousandth of a cell, far under the gap to the next altitude layer
        private const float TarPassLift = 0.001f;

        private static int AddTarQuad(LayerSubMesh tm, int x, int z, float altitude, int layer, byte[] cornerAlpha)
        {
            int v = tm.verts.Count;
            tm.verts.Add(new Vector3(x, altitude, z));
            tm.verts.Add(new Vector3(x, altitude, z + 1));
            tm.verts.Add(new Vector3(x + 1, altitude, z + 1));
            tm.verts.Add(new Vector3(x + 1, altitude, z));
            float u0 = (float)RM_SmokePaint.TarUV(x, layer), u1 = (float)RM_SmokePaint.TarUV(x + 1, layer);
            float v0 = (float)RM_SmokePaint.TarUV(z, layer), v1 = (float)RM_SmokePaint.TarUV(z + 1, layer);
            tm.uvs.Add(new Vector3(u0, v0, 0f));
            tm.uvs.Add(new Vector3(u0, v1, 0f));
            tm.uvs.Add(new Vector3(u1, v1, 0f));
            tm.uvs.Add(new Vector3(u1, v0, 0f));
            for (int c = 0; c < 4; c++) tm.colors.Add(new Color32(255, 255, 255, cornerAlpha[c]));
            tm.tris.Add(v); tm.tris.Add(v + 1); tm.tris.Add(v + 2);
            tm.tris.Add(v); tm.tris.Add(v + 2); tm.tris.Add(v + 3);
            return 4;
        }

        private static Color32 ColorOf(int material, double alpha)
        {
            RM_SmokePaint.ColorOf(material, out double r, out double g, out double b);
            return new Color32((byte)Math.Round(255 * r), (byte)Math.Round(255 * g), (byte)Math.Round(255 * b),
                               (byte)Math.Round(255 * Math.Max(0.0, Math.Min(1.0, alpha))));
        }

        /// <summary>What one cell paints: up to two materials (RM_SmokePaint.Mix), each with its opacity.</summary>
        internal static bool CellPaint(RM_IgnitionMapComponent comp, int x, int z, out int m1, out double a1, out int m2, out double a2)
        {
            m1 = m2 = -1; a1 = a2 = 0;
            int i = comp.Idx(x, z);
            if (i < 0 || i >= comp.smokeHead.Length) return false;
            double shown = RM_SmokePaint.Shown(comp.smokeHead[i], comp.smokeOverhead[i], comp.smokeRoofLayer[i]);
            if (!(shown > IgnitionMath.VisibleThreshold)) return false;
            for (int dz = -1; dz <= 1; dz++)
                for (int dx = -1; dx <= 1; dx++)
                {
                    int k = (dz + 1) * 3 + dx + 1;
                    int nx = x + dx, nz = z + dz;
                    if (!comp.InBounds(nx, nz)) { nbMat[k] = -1; nbShown[k] = 0; continue; }
                    int j = comp.Idx(nx, nz);
                    nbMat[k] = comp.smokeMaterial[j];
                    nbShown[k] = RM_SmokePaint.Shown(comp.smokeHead[j], comp.smokeOverhead[j], comp.smokeRoofLayer[j]);
                }
            nbMat[4] = comp.smokeMaterial[i];
            nbShown[4] = shown;
            RM_SmokePaint.Mix(nbMat, nbShown, out m1, out double s1, out m2, out double s2);
            double thick = s1 * RM_SmokePaint.Thickness(m1) + s2 * RM_SmokePaint.Thickness(m2);
            double maxA = s1 * RM_SmokePaint.MaxAlphaOf(m1) + s2 * RM_SmokePaint.MaxAlphaOf(m2);
            double raw = RM_SmokePaint.Opacity(shown, thick, maxA);
            bool t1 = m1 == TarKind, t2 = m2 != m1 && m2 == TarKind;
            if (!t1 && !t2)
            {
                // thin smoke paints as sparse wisps (his early look: "diffuse out and sparsify"), the mean kept
                double wispA = s1 * RM_SmokePaint.WispAlphaOf(m1) + s2 * RM_SmokePaint.WispAlphaOf(m2);
                double op = RM_SmokePaint.Wisp(raw, x, z, wispA);
                a1 = op * s1;
                a2 = m2 != m1 ? op * s2 : 0.0;
                return a1 > 0 || a2 > 0;
            }
            // tar paints its whole opacity through its dissolve, which thins it by fewer, smaller black lobes
            // (RM_SmokePaint.TarCutLayerShare); the other smoke of the cell keeps its own wisps
            int other = t1 ? (m2 != m1 ? m2 : -1) : m1;
            double otherShare = t1 ? (m2 != m1 ? s2 : 0.0) : s1, tarShare = t1 ? s1 : s2;
            double tarOp = raw * tarShare;
            double otherOp = other >= 0 && otherShare > 0 ? RM_SmokePaint.Wisp(raw, x, z, RM_SmokePaint.WispAlphaOf(other)) * otherShare : 0.0;
            a1 = t1 ? tarOp : otherOp;
            a2 = m2 == m1 ? 0.0 : t2 ? tarOp : otherOp;
            return a1 > 0 || a2 > 0;
        }

        /// <summary>The part of one cell's soft cloud that lies in this section (RM_SmokePaint.CloudQuad, .Clip).</summary>
        private static void AddCloud(LayerSubMesh sm, int x, int z, CellRect own, float altitude, Color32 colour)
        {
            RM_SmokePaint.CloudQuad(x, z, out double x1, out double z1, out double x2, out double z2, out bool fu, out bool fv);
            if (!RM_SmokePaint.Clip(x1, z1, x2, z2, fu, fv, own.minX, own.minZ, own.maxX + 1, own.maxZ + 1,
                    out double cx1, out double cz1, out double cx2, out double cz2, out double u0, out double u1, out double v0, out double v1))
                return;
            int v = sm.verts.Count;
            sm.verts.Add(new Vector3((float)cx1, altitude, (float)cz1));
            sm.verts.Add(new Vector3((float)cx1, altitude, (float)cz2));
            sm.verts.Add(new Vector3((float)cx2, altitude, (float)cz2));
            sm.verts.Add(new Vector3((float)cx2, altitude, (float)cz1));
            sm.uvs.Add(new Vector3((float)u0, (float)v0, 0f));
            sm.uvs.Add(new Vector3((float)u0, (float)v1, 0f));
            sm.uvs.Add(new Vector3((float)u1, (float)v1, 0f));
            sm.uvs.Add(new Vector3((float)u1, (float)v0, 0f));
            for (int k = 0; k < 4; k++) sm.colors.Add(colour);
            sm.tris.Add(v); sm.tris.Add(v + 1); sm.tris.Add(v + 2);
            sm.tris.Add(v); sm.tris.Add(v + 2); sm.tris.Add(v + 3);
        }
    }

    public partial class RM_IgnitionMapComponent
    {
        private readonly HashSet<int> paintSections = new HashSet<int>();

        /// <summary>The sections affected by a changed smoke sample: a cloud mixes samples from one cell away, and each
        /// section draws clipped clouds from one cell beyond its edge.</summary>
        private void MarkSmokePaint(int i)
        {
            int x = i % Width, z = i / Width;
            const int reach = 2;
            for (int dz = -reach; dz <= reach; dz += 2 * reach)
                for (int dx = -reach; dx <= reach; dx += 2 * reach)
                {
                    int nx = Math.Max(0, Math.Min(Width - 1, x + dx)), nz = Math.Max(0, Math.Min(Height - 1, z + dz));
                    paintSections.Add((nz / 17) * 4096 + nx / 17);
                }
        }

        private bool paintSwitch = true;

        /// <summary>The smoke switch changed (in Mod Settings, paused or not): repaint every section at once, so a bank never
        /// stays painted after the switch is off. Called every frame from MapComponentUpdate.</summary>
        private void CheckPaintSwitch()
        {
            bool on = RM_IgnitionSettings.smokeAndVentilationEnabled;
            if (on == paintSwitch) return;
            paintSwitch = on;
            for (int z = 0; z < Height; z += 17)
                for (int x = 0; x < Width; x += 17)
                    paintSections.Add((z / 17) * 4096 + x / 17);
            FlushSmokePaint();
        }

        /// <summary>Rebuild the painted smoke of every section whose smoke changed (one cell per section is enough).</summary>
        private void FlushSmokePaint()
        {
            if (paintSections.Count == 0 || map.mapDrawer == null) return;
            foreach (int s in paintSections)
            {
                var c = new IntVec3((s % 4096) * 17, 0, (s / 4096) * 17);
                if (c.InBounds(map)) map.mapDrawer.MapMeshDirty(c, MapMeshFlagDefOf.Gas);
            }
            paintSections.Clear();
        }
    }
}
