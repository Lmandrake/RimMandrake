// The painted smoke (plan.md §Plumes: "Paint the same sampled density used by breath, eye effects and sight"). One section
// layer reads smokeHead (with a fainter share of the overhead puffs and a room's roof layer, RM_SmokePaint.Shown) and the
// head-height material of every cell, and draws a soft cloud quad per smoky cell in the colour of its material: pale for
// grass, black for tar. The air step marks the sections whose smoke changed (RM_IgnitionMapComponent.MarkSmokePaint), so
// a section is rebuilt only when its smoke moved. Off (smokeAndVentilationEnabled): nothing is painted.
using System.Collections.Generic;
using RimWorld;
using UnityEngine;
using Verse;

namespace RimMandrake.Ignition
{
    public class SectionLayer_RMSmoke : SectionLayer
    {
        private const string CloudTex = "Things/Gas/GasCloudThickA";   // vanilla's soft gas cloud
        private static readonly Dictionary<int, Material> mats = new Dictionary<int, Material>();

        public SectionLayer_RMSmoke(Section section) : base(section)
        {
            relevantChangeTypes = MapMeshFlagDefOf.Gas;
        }

        private static Material MatFor(int material, int level)
        {
            int key = (material + 1) * 64 + level;
            if (mats.TryGetValue(key, out Material m)) return m;
            RM_SmokePaint.ColorOf(material, out double r, out double g, out double b);
            m = MaterialPool.MatFrom(CloudTex, ShaderDatabase.Transparent,
                new Color((float)r, (float)g, (float)b, (float)RM_SmokePaint.AlphaOf(level)));
            mats[key] = m;
            return m;
        }

        public override void Regenerate()
        {
            ClearSubMeshes(MeshParts.All);
            RM_IgnitionMapComponent comp = RM_IgnitionMapComponent.Of(Map);
            if (comp == null || comp.smokeHead == null || !RM_IgnitionSettings.smokeAndVentilationEnabled) return;
            float altitude = AltitudeLayer.Gas.AltitudeFor();
            var used = new List<LayerSubMesh>();
            foreach (IntVec3 c in section.CellRect)
            {
                int i = comp.Idx(c);
                if (i < 0 || i >= comp.smokeHead.Length) continue;
                double shown = RM_SmokePaint.Shown(comp.smokeHead[i], comp.smokeOverhead[i], comp.smokeRoofLayer[i]);
                int level = RM_SmokePaint.Level(shown);
                if (level == 0) continue;
                LayerSubMesh sm = GetSubMesh(MatFor(comp.smokeMaterial[i], level));
                if (!used.Contains(sm)) used.Add(sm);
                AddCloud(sm, c, altitude);
            }
            foreach (LayerSubMesh sm in used) sm.FinalizeMesh(MeshParts.All);
        }

        /// <summary>One soft quad a little larger than the cell, its corners jittered by the cell (stable between rebuilds),
        /// so neighbouring clouds overlap into one bank instead of a grid.</summary>
        private static void AddCloud(LayerSubMesh sm, IntVec3 c, float altitude)
        {
            Rand.PushState(c.GetHashCode());
            float grow = Rand.Range(0.35f, 0.6f), ox = Rand.Range(-0.2f, 0.2f), oz = Rand.Range(-0.2f, 0.2f);
            float y = altitude + Rand.Range(-0.01f, 0.01f);
            bool flip = Rand.Bool;
            Rand.PopState();
            float x1 = c.x - grow + ox, x2 = c.x + 1 + grow + ox, z1 = c.z - grow + oz, z2 = c.z + 1 + grow + oz;
            int v = sm.verts.Count;
            sm.verts.Add(new Vector3(x1, y, z1));
            sm.verts.Add(new Vector3(x1, y, z2));
            sm.verts.Add(new Vector3(x2, y, z2));
            sm.verts.Add(new Vector3(x2, y, z1));
            float u0 = flip ? 1f : 0f, u1 = flip ? 0f : 1f;
            sm.uvs.Add(new Vector3(u0, 0f, 0f));
            sm.uvs.Add(new Vector3(u0, 1f, 0f));
            sm.uvs.Add(new Vector3(u1, 1f, 0f));
            sm.uvs.Add(new Vector3(u1, 0f, 0f));
            sm.tris.Add(v); sm.tris.Add(v + 1); sm.tris.Add(v + 2);
            sm.tris.Add(v); sm.tris.Add(v + 2); sm.tris.Add(v + 3);
        }
    }

    public partial class RM_IgnitionMapComponent
    {
        private readonly HashSet<int> paintSections = new HashSet<int>();

        /// <summary>The section of a cell whose painted smoke may have changed this air step.</summary>
        private void MarkSmokePaint(int i)
        {
            int x = i % Width, z = i / Width;
            paintSections.Add((z / 17) * 4096 + x / 17);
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
