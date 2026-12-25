using System;
using System.Collections.Generic;
using System.Threading.Tasks;
using RimMandrake.CreatureBehaviors;
using RimWorld;
using UnityEngine;
using Verse;

namespace RimMandrake.Stillsand
{
    // ════════════════════════════════════════════════════════════════════
    // review_003 SR3-7: the base game draws unseen solid rock as flat dark fog, so the one rock of the plain was a black
    // shape from any height that shows the whole of it. While "The carved top of the rock" is on, the fogged part of the
    // island is covered by a top drawn in code: wind terraces and flutes along the rock's long axis, blown sand in the
    // hollows, lit from where the pinned sun stands.
    //   - One picture per map (Texels a cell), worked out on a worker thread after the map is up, so nothing stutters.
    //   - RM_SectionLayer_RockTop lays it over FOGGED island cells only, above the fog, and is rebuilt when fog changes.
    //     Rock that is seen (its rim, a mined tunnel, an opened cave) is drawn by the base game as before.
    //   - It gives nothing away: the cave is covered exactly like the solid rock round it.
    // Look only: no state, nothing saved.
    // ════════════════════════════════════════════════════════════════════
    public class RM_MapComponent_RockTop : MapComponent
    {
        public const int Texels = 12;

        public Material mat;
        public CellRect rect;
        public bool[] island;          // by cell index
        private Texture2D tex;
        private Task<Color32[]> work;
        private bool tried;
        public string note = "not started";
        public static int sectionsBuilt;

        public RM_MapComponent_RockTop(Map map) : base(map) { }

        public static bool On(Map map) => RM_StillsandScope.RockTop && RM_StillsandScope.IsStillsand(map);

        public override void MapComponentUpdate()
        {
            if (mat != null) { Tint(); return; }
            if (!On(map)) return;
            if (!tried) { tried = true; Start(); return; }
            if (work == null || !work.IsCompleted) return;
            Task<Color32[]> done = work;
            work = null;
            if (done.IsFaulted)
            {
                note = "failed: " + done.Exception?.GetBaseException().Message;
                Log.Warning("[Stillsand] the rock's top could not be drawn; it keeps the base game's dark look: " + note);
                return;
            }
            int w = rect.Width * Texels, h = rect.Height * Texels;
            tex = new Texture2D(w, h, TextureFormat.RGBA32, true)
                { wrapMode = TextureWrapMode.Clamp, filterMode = FilterMode.Trilinear, anisoLevel = 4, name = "RM_Stillsand_RockTop" };
            tex.SetPixels32(done.Result);
            tex.Apply(true, true);
            mat = new Material(ShaderDatabase.Transparent) { name = "RM_Stillsand_RockTop", mainTexture = tex, color = Color.white };
            mat.renderQueue = Mathf.Max(3000, MatBases.FogOfWar.renderQueue) + 1;
            note = "drawn " + w + "x" + h + " queue " + mat.renderQueue;
            map.mapDrawer?.WholeMapChanged((ulong)MapMeshFlagDefOf.FogOfWar);
        }

        // review_004 SR4-5: the top is drawn unlit above the fog, so with ordinary days the night never reached it. It takes the
        // sky's own colour, the one the game lays over the ground; white under the pinned sun, where it is always day.
        private void Tint()
        {
            if (Find.CurrentMap != map) return;
            Color c = Color.white;
            if (!RM_StillsandScope.PinnedSun)
            {
                Color sky = MatBases.LightOverlay.color;
                c = new Color(Mathf.Clamp01(sky.r), Mathf.Clamp01(sky.g), Mathf.Clamp01(sky.b), 1f);
            }
            if (mat.color != c) mat.color = c;
        }

        public override void MapRemoved()
        {
            base.MapRemoved();
            if (mat != null) UnityEngine.Object.Destroy(mat);
            if (tex != null) UnityEngine.Object.Destroy(tex);
            mat = null; tex = null;
        }

        private void Start()
        {
            RM_MapComponent_PreciousCave cave = RM_MapComponent_PreciousCave.For(map);
            if (cave == null || cave.islandCellCount <= 0) { note = "no island"; return; }
            rect = cave.islandRect.ExpandedBy(1).ClipInsideMap(map);
            island = new bool[map.cellIndices.NumGridCells];
            HashSet<IntVec3> caveSet = new HashSet<IntVec3>(cave.caveCells ?? new List<IntVec3>());
            Color stone = new Color(0.60f, 0.50f, 0.385f);
            int w = rect.Width, h = rect.Height, n = 0;
            bool[] mask = new bool[w * h];
            Color rockColor = stone;
            foreach (IntVec3 c in rect)
            {
                Building e = c.GetEdifice(map);
                bool rock = RM_RockIsland.IsNaturalRock(e);
                RoofDef roof = c.GetRoof(map);
                // mined ground keeps its natural roof, so the carving does not move as the rock is dug out
                if (!rock && !(roof != null && roof.isNatural) && !caveSet.Contains(c)) continue;
                if (rock && e.def.graphicData != null && e.def.IsNonResourceNaturalRock) rockColor = e.def.graphicData.color;
                island[map.cellIndices.CellToIndex(c)] = true;
                mask[(c.z - rect.minZ) * w + (c.x - rect.minX)] = true;
                n++;
            }
            if (n < 60) { note = "island too small: " + n; return; }
            stone = Color.Lerp(stone, rockColor, 0.25f);

            // the pinned sun: the light comes from against the shadow; kept low enough to show relief under any sun
            Vector2 dir = new Vector2(0.55f, -0.45f);
            float elev = 35f;
            RM_MapComponent_ShadeGrid grid = RM_MapComponent_ShadeGrid.For(map);
            if (grid != null && grid.SunShadowDirection.sqrMagnitude > 1e-4f)
            {
                dir = grid.SunShadowDirection.normalized;
                elev = Mathf.Clamp(Mathf.Atan2(1f, Mathf.Max(0.01f, grid.SunLengthPerHeight)) * Mathf.Rad2Deg, 28f, 45f);
            }
            Vector3 light = new Vector3(-dir.x * Mathf.Cos(elev * Mathf.Deg2Rad), -dir.y * Mathf.Cos(elev * Mathf.Deg2Rad), Mathf.Sin(elev * Mathf.Deg2Rad));
            int seed = Gen.HashCombineInt(map.Tile.GetHashCode(), map.uniqueID) & 0xFFFF;
            note = "working on " + n + " cells";
            work = Task.Run(() => Paint(mask, w, h, stone, light, seed));
        }

        // ── the picture (worker thread: plain arithmetic only) ──

        private static float Lat(int x, int y, int s)
        {
            uint h = (uint)(x * 374761393) ^ (uint)(y * 668265263) ^ (uint)(s * 1442695041);
            h = (h ^ (h >> 13)) * 1274126177u;
            return ((h ^ (h >> 16)) & 0xFFFF) / 65535f;
        }

        private static float Noise(float x, float y, int s)
        {
            int ix = (int)Math.Floor(x), iy = (int)Math.Floor(y);
            float fx = x - ix, fy = y - iy;
            fx = fx * fx * (3f - 2f * fx); fy = fy * fy * (3f - 2f * fy);
            float a = Lat(ix, iy, s) * (1f - fx) + Lat(ix + 1, iy, s) * fx;
            float b = Lat(ix, iy + 1, s) * (1f - fx) + Lat(ix + 1, iy + 1, s) * fx;
            return a * (1f - fy) + b * fy;
        }

        private static float Step(float a, float b, float x)
        {
            float q = (x - a) / (b - a);
            q = q < 0f ? 0f : q > 1f ? 1f : q;
            return q * q * (3f - 2f * q);
        }

        private static float Ridge(float v) => 1f - Math.Abs(2f * v - 1f);

        private static Color32[] Paint(bool[] mask, int w, int h, Color stone, Vector3 light, int seed)
        {
            // how deep inside the rock each cell lies
            List<int> outside = new List<int>();
            double mx = 0, mz = 0; int n = 0;
            for (int i = 0; i < mask.Length; i++)
            {
                int x = i % w, z = i / w;
                if (mask[i]) { mx += x; mz += z; n++; continue; }
                bool edge = (x > 0 && mask[i - 1]) || (x < w - 1 && mask[i + 1]) || (z > 0 && mask[i - w]) || (z < h - 1 && mask[i + w]);
                if (edge) outside.Add(i);
            }
            mx /= n; mz /= n;
            double sxx = 0, szz = 0, sxz = 0;
            float[] depth = new float[mask.Length];
            for (int i = 0; i < mask.Length; i++)
            {
                if (!mask[i]) continue;
                int x = i % w, z = i / w;
                sxx += (x - mx) * (x - mx); szz += (z - mz) * (z - mz); sxz += (x - mx) * (z - mz);
                int best = int.MaxValue;
                for (int k = 0; k < outside.Count; k++)
                {
                    int dx = outside[k] % w - x, dz = outside[k] / w - z, d2 = dx * dx + dz * dz;
                    if (d2 < best) best = d2;
                }
                depth[i] = outside.Count == 0 ? 6f : (float)Math.Sqrt(best);
            }
            float[] soft = new float[mask.Length];
            for (int z = 0; z < h; z++)
                for (int x = 0; x < w; x++)
                {
                    float sum = 0f, ws = 0f;
                    for (int dz = -2; dz <= 2; dz++)
                        for (int dx = -2; dx <= 2; dx++)
                        {
                            int xx = Math.Min(w - 1, Math.Max(0, x + dx)), zz = Math.Min(h - 1, Math.Max(0, z + dz));
                            float g = (float)Math.Exp(-(dx * dx + dz * dz) / 1.3f);
                            sum += g * depth[zz * w + xx]; ws += g;
                        }
                    soft[z * w + x] = sum / ws;
                }
            double ang = 0.5 * Math.Atan2(2 * sxz, sxx - szz);          // the long axis: the wind's own line
            float ax = (float)Math.Cos(ang), az = (float)Math.Sin(ang);

            int tw = w * Texels, th = h * Texels;
            float[] ht = new float[tw * th];
            for (int j = 0; j < th; j++)
            {
                float z = (j + 0.5f) / Texels;
                for (int i = 0; i < tw; i++)
                {
                    float x = (i + 0.5f) / Texels;
                    float d = Bilinear(soft, w, h, x - 0.5f, z - 0.5f);
                    float u = (x - (float)mx) * ax + (z - (float)mz) * az, v = -(x - (float)mx) * az + (z - (float)mz) * ax;
                    float q = d + 2.2f * (Noise(x * 0.16f, z * 0.16f, seed + 1) - 0.5f) + 0.9f * (Noise(x * 0.55f, z * 0.55f, seed + 2) - 0.5f);
                    float e = Step(0.7f, 1.5f, q) + 0.8f * Step(2.8f, 3.5f, q) + 0.8f * Step(5.2f, 6f, q) + 0.7f * Step(8f, 9.2f, q);
                    float vw = v + 3.2f * (Noise(u * 0.12f, v * 0.12f, seed + 3) - 0.5f);
                    float f1 = Ridge(Noise(u * 0.055f, vw * 0.62f, seed + 4)), f2 = Ridge(Noise(u * 0.13f, vw * 1.5f, seed + 5));
                    e += (0.75f * f1 * f1 + 0.22f * f2 * f2) * Step(0.5f, 3f, d);
                    e += 0.10f * Noise(x * 1.3f, z * 1.3f, seed + 6) + 0.05f * Noise(x * 3.1f, z * 3.1f, seed + 7);
                    ht[j * tw + i] = e;
                }
            }
            Color pale = new Color(0.80f, 0.735f, 0.62f), sand = new Color(0.86f, 0.80f, 0.69f);
            Color32[] px = new Color32[tw * th];
            for (int j = 0; j < th; j++)
            {
                float z = (j + 0.5f) / Texels;
                int j0 = Math.Max(0, j - 1), j1 = Math.Min(th - 1, j + 1);
                for (int i = 0; i < tw; i++)
                {
                    float x = (i + 0.5f) / Texels;
                    int i0 = Math.Max(0, i - 1), i1 = Math.Min(tw - 1, i + 1);
                    float gx = (ht[j * tw + i1] - ht[j * tw + i0]) * Texels * 0.5f, gz = (ht[j1 * tw + i] - ht[j0 * tw + i]) * Texels * 0.5f;
                    float slope = (float)Math.Sqrt(gx * gx + gz * gz);
                    float dif = Math.Max(0f, (-gx * light.x - gz * light.y + light.z) / (float)Math.Sqrt(slope * slope + 1f));
                    float strata = 0.5f + 0.5f * (float)Math.Sin(ht[j * tw + i] * 7f + 1.2f * Noise(x * 0.3f, z * 0.3f, seed + 8));
                    float t = 0.25f + 0.45f * strata * Step(0.3f, 1.2f, slope);
                    float s = (1f - Step(0.12f, 0.55f, slope)) * Step(0.45f, 0.65f, Noise(x * 0.22f, z * 0.22f, seed + 9)) * 0.8f;
                    float lit = (0.36f + 0.86f * dif) * (0.97f + 0.06f * Lat(i, j, seed + 10));
                    px[j * tw + i] = new Color32(Byte(stone.r, pale.r, sand.r, t, s, lit), Byte(stone.g, pale.g, sand.g, t, s, lit),
                        Byte(stone.b, pale.b, sand.b, t, s, lit), 255);
                }
            }
            return px;
        }

        private static byte Byte(float a, float b, float c, float t, float s, float lit)
        {
            float v = a + (b - a) * t;
            v = (v + (c - v) * s) * lit * 255f;
            return (byte)(v < 0f ? 0f : v > 255f ? 255f : v);
        }

        private static float Bilinear(float[] a, int w, int h, float x, float y)
        {
            x = Math.Max(0f, Math.Min(w - 1.001f, x)); y = Math.Max(0f, Math.Min(h - 1.001f, y));
            int ix = (int)x, iy = (int)y; float fx = x - ix, fy = y - iy;
            return (a[iy * w + ix] * (1f - fx) + a[iy * w + ix + 1] * fx) * (1f - fy)
                + (a[(iy + 1) * w + ix] * (1f - fx) + a[(iy + 1) * w + ix + 1] * fx) * fy;
        }
    }

    public class RM_SectionLayer_RockTop : SectionLayer
    {
        public RM_SectionLayer_RockTop(Section section) : base(section)
        {
            relevantChangeTypes = (ulong)MapMeshFlagDefOf.FogOfWar;
        }

        public override bool Visible => RM_MapComponent_RockTop.On(Map);

        public override void Regenerate()
        {
            Map map = Map;
            ClearSubMeshes(MeshParts.All);
            RM_MapComponent_RockTop comp = map.GetComponent<RM_MapComponent_RockTop>();
            if (comp?.mat == null || !RM_MapComponent_RockTop.On(map)) return;
            CellRect r = section.CellRect;
            if (!r.Overlaps(comp.rect)) return;
            LayerSubMesh sm = GetSubMesh(comp.mat);
            float y = AltitudeLayer.FogOfWar.AltitudeFor() + 0.05f;
            int vx = r.Width + 1, vz = r.Height + 1;
            bool any = false;
            for (int j = 0; j < vz; j++)
            {
                for (int i = 0; i < vx; i++)
                {
                    int x = r.minX + i, z = r.minZ + j, covered = 0;
                    for (int dz = -1; dz <= 0; dz++)
                        for (int dx = -1; dx <= 0; dx++)
                        {
                            IntVec3 c = new IntVec3(x + dx, 0, z + dz);
                            if (!c.InBounds(map)) continue;
                            int k = map.cellIndices.CellToIndex(c);
                            if (comp.island[k] && map.fogGrid.IsFogged(k)) covered++;
                        }
                    if (covered > 0) any = true;
                    sm.verts.Add(new Vector3(x, y, z));
                    sm.uvs.Add(new Vector3((x - comp.rect.minX) / (float)comp.rect.Width, (z - comp.rect.minZ) / (float)comp.rect.Height, 0f));
                    // full wherever half the corner is covered, so the fog's own dark rim does not show through
                    sm.colors.Add(new Color32(255, 255, 255, (byte)(covered >= 2 ? 255 : covered * 128)));
                }
            }
            if (!any) { sm.Clear(MeshParts.All); sm.disabled = true; return; }
            for (int j = 0; j < r.Height; j++)
                for (int i = 0; i < r.Width; i++)
                {
                    int a = j * vx + i, b = a + 1, c = a + vx, d = c + 1;
                    if (sm.colors[a].a + sm.colors[b].a + sm.colors[c].a + sm.colors[d].a == 0) continue;
                    sm.tris.Add(a); sm.tris.Add(c); sm.tris.Add(d);
                    sm.tris.Add(a); sm.tris.Add(d); sm.tris.Add(b);
                }
            sm.disabled = false;
            sm.FinalizeMesh(MeshParts.All);
            RM_MapComponent_RockTop.sectionsBuilt++;
        }
    }

    /// <summary>Probe: what the rock's top is doing.</summary>
    public static class RM_RockTopProbe
    {
        public static string State(string _)
        {
            RM_MapComponent_RockTop c = Find.CurrentMap?.GetComponent<RM_MapComponent_RockTop>();
            return c == null ? "no component" : "on=" + RM_MapComponent_RockTop.On(Find.CurrentMap) + " " + c.note + " rect=" + c.rect + " sectionsBuilt=" + RM_MapComponent_RockTop.sectionsBuilt;
        }
    }
}
