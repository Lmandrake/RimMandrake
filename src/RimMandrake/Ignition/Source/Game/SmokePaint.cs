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
        }

        public override void Regenerate()
        {
            ClearSubMeshes(MeshParts.All);
            RM_IgnitionMapComponent comp = RM_IgnitionMapComponent.Of(Map);
            if (comp == null || comp.smokeHead == null || !RM_IgnitionSettings.smokeAndVentilationEnabled) return;
            float altitude = AltitudeLayer.Gas.AltitudeFor();
            CellRect own = section.CellRect;
            LayerSubMesh sm = GetSubMesh(Mat);
            // this section's cells and one ring around it, row by row (the one global order), each cloud clipped here
            for (int z = own.minZ - 1; z <= own.maxZ + 1; z++)
                for (int x = own.minX - 1; x <= own.maxX + 1; x++)
                {
                    if (!comp.InBounds(x, z)) continue;
                    if (!CellPaint(comp, x, z, out int m1, out double a1, out int m2, out double a2)) continue;
                    AddCloud(sm, x, z, own, altitude, ColorOf(m1, a1));
                    if (a2 > 0) AddCloud(sm, x, z, own, altitude, ColorOf(m2, a2));
                }
            if (sm.verts.Count > 0) sm.FinalizeMesh(MeshParts.All);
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
            // thin smoke paints as sparse wisps (his early look: "diffuse out and sparsify"), the mean kept
            double op = RM_SmokePaint.Wisp(RM_SmokePaint.Opacity(shown, thick, maxA), x, z);
            a1 = op * s1;
            a2 = m2 != m1 ? op * s2 : 0.0;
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
