using System.Collections.Generic;
using UnityEngine;
using Verse;
using K = RimMandrake.SouthDrawsFront.CrownsOverFogKernel;
using Quad = RimMandrake.SouthDrawsFront.SouthernPlantsOverAnimals.Quad;

namespace RimMandrake.SouthDrawsFront
{
    // Parts of printed plant quads as one mesh for the shaders of this mod (1.7/Shaders/RM_PlantPart.vert.glsl, RM_PlantCopy.vert.glsl).
    // Each vertex carries its place in the quad it was cut from, so the wind moves the part exactly as it moves the plant.
    internal class PlantParts
    {
        /// <summary>What a vertex carries beside its place in the quad: a light (texcoord 3) and a colour.</summary>
        public delegate void Light(float x, float z, out Vector4 here, out Color colour);

        public readonly List<Vector3> verts = new List<Vector3>();
        public readonly List<Vector4> uv = new List<Vector4>(), quad = new List<Vector4>(), wind = new List<Vector4>(), here = new List<Vector4>();
        public readonly List<Color32> colours = new List<Color32>();
        public readonly List<int> tris = new List<int>();

        /// <summary>A convex polygon inside the quad, clockwise from above, cut along the diagonal of the printed quad (see
        /// CornerWeights). scratch: any other list. uvPart: the part of the plant's texture that a texture of its own shows.
        /// shown: cut the part so that it ends at this box where the wind has moved it to. Each plant moves by its own height and
        /// place, so parts of two plants cut at one line before the wind end at two, and a line of the rear one shows between.</summary>
        public void Add(in Quad q, List<K.Pt> poly, List<K.Pt> scratch, float y, float tilt, float lift, Light light, Rect? uvPart = null,
            SouthernPlantsOverAnimals.Box? shown = null)
        {
            float w = q.x1 - q.x0, h = q.z1 - q.z0;
            bool sways = (q.cBL.a | q.cTL.a | q.cTR.a | q.cBR.a) != 0 && Sways(q.mat);
            for (int side = 0; side < 2; side++)
            {
                bool over = side == 0;
                float sign = over ? 1f : -1f;
                K.Clip(poly, -sign / w, sign / h, sign * (q.x0 / w - q.z0 / h), scratch);
                if (shown is SouthernPlantsOverAnimals.Box box && scratch.Count >= 3)
                    CutMoved(q, scratch, over, sways, box);
                if (scratch.Count < 3)
                    continue;
                int n = verts.Count;
                for (int i = 0; i < scratch.Count; i++)
                {
                    K.Pt p = scratch[i];
                    float u = (p.x - q.x0) / w, v = (p.z - q.z0) / h;
                    verts.Add(new Vector3(p.x, y + tilt * v, p.z));
                    Vector2 at = SouthernPlantsOverAnimals.UvAt(q, u, v);
                    if (uvPart is Rect r)
                        at = new Vector2((at.x - r.x) / r.width, (at.y - r.y) / r.height);
                    uv.Add(new Vector4(at.x, at.y, lift, q.payload));
                    quad.Add(new Vector4(q.x0, q.x1, q.z0, q.z1));
                    K.CornerWeights(u, v, over, out float bl, out float tl, out float tr, out float br);
                    wind.Add(sways ? new Vector4(bl * q.cBL.a / 255f, tl * q.cTL.a / 255f, tr * q.cTR.a / 255f, br * q.cBR.a / 255f) : new Vector4(0f, 0f, 0f, 0f));
                    Vector4 lies = default;
                    Color c = Color.white;
                    if (light != null)
                        light(p.x, p.z, out lies, out c);
                    here.Add(lies);
                    colours.Add(c);
                }
                for (int i = 1; i + 1 < scratch.Count; i++)
                {
                    tris.Add(n);
                    tris.Add(n + i);
                    tris.Add(n + i + 1);
                }
            }
        }

        private static readonly List<K.Pt> cut = new List<K.Pt>();

        private static void CutMoved(in Quad q, List<K.Pt> part, bool over, bool sways, in SouthernPlantsOverAnimals.Box box)
        {
            float amp = sways ? K.SwayAmp / 255f : 0f, head = sways ? q.mat.GetFloat(ShaderPropertyIDs.SwayHead) * K.SwayFreq : 0f;
            float west = amp * Mathf.Sin(head + q.x0 * K.SwayWave), east = amp * Mathf.Sin(head + q.x1 * K.SwayWave);
            float south = amp * Mathf.Sin(head + q.z0 * K.SwayWave), north = amp * Mathf.Sin(head + q.z1 * K.SwayWave);
            K.Moved(q.x0, q.x1, q.z0, q.z1, over, west * q.cBL.a, west * q.cTL.a, east * q.cTR.a, east * q.cBR.a, 0, out float a, out float b, out float c);
            K.Clip(part, a, b, c - box.x0, cut);
            K.Clip(cut, -a, -b, box.x1 - c, part);
            K.Moved(q.x0, q.x1, q.z0, q.z1, over, south * q.cBL.a, north * q.cTL.a, north * q.cTR.a, south * q.cBR.a, 1, out a, out b, out c);
            K.Clip(part, a, b, c - box.z0, cut);
            K.Clip(cut, -a, -b, box.z1 - c, part);
        }

        public void Fill(Mesh mesh)
        {
            mesh.SetVertices(verts);
            mesh.SetUVs(0, uv);
            mesh.SetUVs(1, quad);
            mesh.SetUVs(2, wind);
            mesh.SetUVs(3, here);
            mesh.SetColors(colours);
            mesh.SetTriangles(tris, 0);
        }

        public void Clear()
        {
            verts.Clear(); uv.Clear(); quad.Clear(); wind.Clear(); here.Clear(); colours.Clear(); tris.Clear();
        }

        public static void Rectangle(List<K.Pt> poly, float x0, float x1, float z0, float z1)
        {
            poly.Clear();
            poly.Add(new K.Pt(x0, z0));
            poly.Add(new K.Pt(x0, z1));
            poly.Add(new K.Pt(x1, z1));
            poly.Add(new K.Pt(x1, z0));
        }

        /// <summary>Is this one of the two plant shaders that the wind moves?</summary>
        public static bool Sways(Material m)
        {
            Shader s = m.shader;
            return s != null && (s == ShaderDatabase.CutoutPlant || s == ShaderDatabase.TransparentPlant);
        }

        /// <summary>A picture that the shader draws see-through: it leaves no depth, so nothing can be hidden behind it.</summary>
        public static bool IsSeeThrough(Material m)
        {
            return m?.shader == null || m.shader == ShaderDatabase.Transparent || m.shader == ShaderDatabase.TransparentPlant;
        }

        /// <summary>A shader of this mod by its ShaderDef, or null: RimWorld 1.6 has no shader of a mod without an asset bundle.</summary>
        public static Shader Ours(string name)
        {
            return RimWorld.VersionControl.CurrentMajor > 1 || RimWorld.VersionControl.CurrentMinor >= 7 ? ShaderDatabase.LoadShader("Map/" + name) : null;
        }
    }
}
