using System;
using System.Reflection;
using HarmonyLib;
using RimWorld;
using UnityEngine;
using Verse;

namespace RimMandrake.Stillsand
{
    // ════════════════════════════════════════════════════════════════════
    // The look of the plain (the design: the ship comes down onto a plain "the colour of old bone under a white sky").
    // The base game's sand is a mid brown-tan (about 126,109,86 on screen under this sky) and MovingDunes' dunes are
    // gold: a handsome desert, but not that one. On a Stillsand map, while the "Bone-pale ground" switch is on:
    //
    //  1. RM_SectionLayer_BoneGround lays a pale wash over every natural sand cell (Sand, soft sand, FlowWorks' deep
    //     sand), under the dunes and under everything that stands or is printed on the ground. The wash is a vertex
    //     grid, one vertex per cell corner: its strength falls to nothing across the last cell before stone or floor,
    //     and its tone slides between firm sand (old bone) and deep sand (paler, flour-fine) over about two cells, so
    //     deep sand reads as soft pale shoals and never as square patches. Two slow noises move the tone a few percent
    //     so the plain is not one flat colour.
    //  2. The dunes take a bone tint in place of gold while their section is rebuilt (a prefix and finalizer round
    //     MovingDunes' own SectionLayer_DuneSand.Regenerate, found by name: MovingDunes itself is not changed, and its
    //     material def keeps its gold for every other biome).
    //
    // Nothing here is state: switch it off and the next mesh rebuild (asked for at once by RM_StillsandScope.ApplyNow)
    // shows the base game's sand again.
    // ════════════════════════════════════════════════════════════════════
    [StaticConstructorOnStartup]
    public static class RM_BoneGround
    {
        // firm sand: old bone. deep sand: paler and a touch cooler. Alpha is how much of the base sand the wash hides.
        public static readonly Color SandWash = new Color(0.945f, 0.905f, 0.815f, 0.64f);
        public static readonly Color DeepWash = new Color(0.975f, 0.955f, 0.895f, 0.74f);
        public static readonly Color DuneTint = new Color(0.985f, 0.94f, 0.83f, 1f);

        private static Material mat;
        private static Texture2D tex;
        public static int sectionsBuilt, duneRetints;
        public static string hook = "not armed";

        private static FieldInfo tintField;
        private static MethodInfo registryGet;
        private static PropertyInfo fieldMaterial;
        private static AccessTools.FieldRef<SectionLayer, Section> sectionRef;

        static RM_BoneGround()
        {
            try
            {
                Type layer = AccessTools.TypeByName("RimMandrake.MovingDunes.SectionLayer_DuneSand");
                Type registry = AccessTools.TypeByName("RimMandrake.MovingDunes.DuneFieldRegistry");
                Type matDef = AccessTools.TypeByName("RimMandrake.MovingDunes.RM_DuneMaterialDef");
                Type field = AccessTools.TypeByName("RimMandrake.MovingDunes.MapComponent_DuneField");
                if (layer == null || registry == null || matDef == null || field == null) { hook = "MovingDunes not found"; return; }
                tintField = AccessTools.Field(matDef, "tint");
                registryGet = AccessTools.Method(registry, "Get", new[] { typeof(Map) });
                fieldMaterial = AccessTools.Property(field, "Material");
                sectionRef = AccessTools.FieldRefAccess<SectionLayer, Section>("section");
                MethodInfo regen = AccessTools.Method(layer, "Regenerate");
                if (tintField == null || registryGet == null || fieldMaterial == null || regen == null) { hook = "MovingDunes members not found"; return; }
                new Harmony("mandrake.rm.stillsand.boneground").Patch(regen,
                    prefix: new HarmonyMethod(typeof(RM_BoneGround), nameof(DuneRegenPrefix)),
                    finalizer: new HarmonyMethod(typeof(RM_BoneGround), nameof(DuneRegenFinalizer)));
                hook = "armed";
                // standing shade (crowns, lee of bones and wrecks, the rock's band) in the dunes' own warm shade
                RimMandrake.CreatureBehaviors.RM_ShadeOverlayDrawers.ShadowToneFor = m => On(m) ? new Color(0.27f, 0.20f, 0.11f) : (Color?)null;
                // review_003 SR3-7: the lee of bones and wrecks was a hard-edged box
                RimMandrake.CreatureBehaviors.RM_ShadeOverlayDrawers.ShadowSoftCellsFor = m => On(m) ? 1.4f : 0f;
            }
            catch (Exception e)
            {
                hook = "failed: " + e.Message;
                Log.Warning("[Stillsand] bone ground: the dune tint hook failed, dunes keep their own colour: " + e.Message);
            }
        }

        public static bool On(Map map) => RM_StillsandScope.PaleGround && RM_StillsandScope.IsStillsand(map);

        public struct TintState { public object def; public Color old; }

        public static void DuneRegenPrefix(SectionLayer __instance, out TintState __state)
        {
            __state = default(TintState);
            try
            {
                Map map = sectionRef(__instance)?.map;
                if (map == null || !On(map)) return;
                object field = registryGet.Invoke(null, new object[] { map });
                object def = field == null ? null : fieldMaterial.GetValue(field, null);
                if (def == null) return;
                __state.def = def;
                __state.old = (Color)tintField.GetValue(def);
                tintField.SetValue(def, DuneTint);
                duneRetints++;
            }
            catch (Exception)
            {
                __state = default(TintState);
            }
        }

        public static void DuneRegenFinalizer(TintState __state)
        {
            if (__state.def != null) tintField.SetValue(__state.def, __state.old);
        }

        /// <summary>The wash's material: a near-white fine grain, repeated every eight cells; tone and strength ride the vertex colours.</summary>
        public static Material Mat()
        {
            if (mat != null) return mat;
            const int n = 256;
            tex = new Texture2D(n, n, TextureFormat.RGBA32, true)
                { wrapMode = TextureWrapMode.Repeat, filterMode = FilterMode.Trilinear, anisoLevel = 4, name = "RM_Stillsand_BoneGround" };
            Color32[] px = new Color32[n * n];
            for (int y = 0; y < n; y++)
            {
                for (int x = 0; x < n; x++)
                {
                    // tileable: two wrapped value noises (grain and a soft mottle)
                    float g = Hash(x, y) * 0.035f + Wrapped(x, y, n, 32) * 0.03f + Wrapped(x + 91, y + 37, n, 8) * 0.03f;
                    byte v = (byte)Mathf.Clamp(Mathf.RoundToInt(255f * (0.905f + g)), 0, 255);
                    px[y * n + x] = new Color32(v, v, v, 255);
                }
            }
            tex.SetPixels32(px);
            tex.Apply(true, false);
            mat = new Material(ShaderDatabase.Transparent) { name = "RM_Stillsand_BoneGround", mainTexture = tex, color = Color.white };
            // under MovingDunes' dunes (Snow - 1) and under snow
            mat.renderQueue = MatBases.Snow.renderQueue - 2;
            return mat;
        }

        private static float Hash(int x, int y)
        {
            uint h = (uint)(x * 374761393) ^ (uint)(y * 668265263);
            h = (h ^ (h >> 13)) * 1274126177u;
            return ((h ^ (h >> 16)) & 0xFFFF) / 65535f;
        }

        /// <summary>Smooth value noise on a lattice of `cells` that wraps at n.</summary>
        private static float Wrapped(int x, int y, int n, int cells)
        {
            float fx = x * cells / (float)n, fy = y * cells / (float)n;
            int ix = Mathf.FloorToInt(fx), iy = Mathf.FloorToInt(fy);
            float tx = fx - ix, ty = fy - iy;
            tx = tx * tx * (3f - 2f * tx); ty = ty * ty * (3f - 2f * ty);
            int x0 = ((ix % cells) + cells) % cells, y0 = ((iy % cells) + cells) % cells, x1 = (x0 + 1) % cells, y1 = (y0 + 1) % cells;
            float a = Hash(x0 + cells * 7, y0), b = Hash(x1 + cells * 7, y0), c = Hash(x0 + cells * 7, y1), d = Hash(x1 + cells * 7, y1);
            return Mathf.Lerp(Mathf.Lerp(a, b, tx), Mathf.Lerp(c, d, tx), ty);
        }

        /// <summary>0 = not natural sand, 1 = firm sand, 2 = deep sand.</summary>
        public static int Kind(Map map, int x, int z)
        {
            IntVec3 size = map.Size;
            if (x < 0) x = 0; else if (x >= size.x) x = size.x - 1;
            if (z < 0) z = 0; else if (z >= size.z) z = size.z - 1;
            TerrainDef t = map.terrainGrid.TerrainAt(map.cellIndices.CellToIndex(x, z));
            if (t == null) return 0;
            if (t == TerrainDefOf.Sand) return 1;
            string n = t.defName;
            if (n == "RM_DeepSand") return 2;
            return n == "SoftSand" ? 1 : 0;
        }

        /// <summary>Probe: "x,z" -> what the wash does there.</summary>
        public static string Probe(string arg)
        {
            Map map = Find.CurrentMap;
            if (map == null) return "no map";
            string s = "paleGround=" + RM_StillsandScope.PaleGround + " on=" + On(map) + " hook=" + hook + " sectionsBuilt=" + sectionsBuilt
                       + " duneRetints=" + duneRetints + " queue=" + (mat == null ? -1 : mat.renderQueue);
            string[] a = (arg ?? "").Split(',');
            if (a.Length == 2 && int.TryParse(a[0], out int x) && int.TryParse(a[1], out int z)) s += " kind(" + x + "," + z + ")=" + Kind(map, x, z);
            return s;
        }
    }

    public class RM_SectionLayer_BoneGround : SectionLayer
    {
        public RM_SectionLayer_BoneGround(Section section) : base(section)
        {
            relevantChangeTypes = (ulong)MapMeshFlagDefOf.Terrain;
        }

        public override bool Visible => RM_BoneGround.On(Map);

        public override void Regenerate()
        {
            Map map = Map;
            if (!RM_BoneGround.On(map))
            {
                ClearSubMeshes(MeshParts.All);
                return;
            }
            LayerSubMesh sm = GetSubMesh(RM_BoneGround.Mat());
            if (sm == null) return;
            sm.Clear(MeshParts.All);
            CellRect rect = section.CellRect;
            int x0 = rect.minX, z0 = rect.minZ, sx = rect.Width, sz = rect.Height, vx = sx + 1, vz = sz + 1;
            float y = AltitudeLayer.Terrain.AltitudeFor();
            Color sand = RM_BoneGround.SandWash, deep = RM_BoneGround.DeepWash;
            bool any = false;
            for (int j = 0; j < vz; j++)
            {
                for (int i = 0; i < vx; i++)
                {
                    int wx = x0 + i, wz = z0 + j;   // the corner between cells (wx-1..wx, wz-1..wz)
                    int near = 0;
                    for (int dz = -1; dz <= 0; dz++)
                        for (int dx = -1; dx <= 0; dx++)
                            if (RM_BoneGround.Kind(map, wx + dx, wz + dz) != 0) near++;
                    int sandy = 0, deepN = 0;
                    for (int dz = -2; dz <= 1; dz++)
                    {
                        for (int dx = -2; dx <= 1; dx++)
                        {
                            int k = RM_BoneGround.Kind(map, wx + dx, wz + dz);
                            if (k != 0) sandy++;
                            if (k == 2) deepN++;
                        }
                    }
                    float d = sandy == 0 ? 0f : deepN / (float)sandy;
                    d = d * d * (3f - 2f * d);
                    Color c = Color.Lerp(sand, deep, d);
                    // two slow swells of tone: the plain is never one flat colour (a pure function of the place: sections meet)
                    float tone = 1f + 0.035f * (Mathf.PerlinNoise(wx * 0.043f + 11.3f, wz * 0.043f + 4.7f) - 0.5f) * 2f
                                    + 0.018f * (Mathf.PerlinNoise(wx * 0.19f + 3.1f, wz * 0.19f + 8.9f) - 0.5f) * 2f;
                    float a = c.a * (near / 4f);
                    if (a > 0f) any = true;
                    sm.verts.Add(new Vector3(wx, y, wz));
                    sm.uvs.Add(new Vector3(wx / 8f, wz / 8f, 0f));
                    sm.colors.Add(new Color32(ToByte(c.r * tone), ToByte(c.g * tone), ToByte(c.b * tone), ToByte(a)));
                }
            }
            if (!any)
            {
                sm.Clear(MeshParts.All);
                sm.disabled = true;
                return;
            }
            for (int j = 0; j < sz; j++)
            {
                for (int i = 0; i < sx; i++)
                {
                    int a = j * vx + i, b = a + 1, c = a + vx, d = c + 1;
                    if (sm.colors[a].a == 0 && sm.colors[b].a == 0 && sm.colors[c].a == 0 && sm.colors[d].a == 0) continue;
                    sm.tris.Add(a); sm.tris.Add(c); sm.tris.Add(d);
                    sm.tris.Add(a); sm.tris.Add(d); sm.tris.Add(b);
                }
            }
            sm.disabled = false;
            sm.FinalizeMesh(MeshParts.All);
            RM_BoneGround.sectionsBuilt++;
        }

        private static byte ToByte(float v)
        {
            return (byte)Mathf.Clamp(Mathf.RoundToInt(v * 255f), 0, 255);
        }
    }
}
