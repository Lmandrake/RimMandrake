using System.Collections.Generic;
using System.Runtime.CompilerServices;
using RimWorld;
using UnityEngine;
using UnityEngine.Rendering;
using Verse;

namespace RimMandrake.SouthDrawsFront
{
    // A large animal behind a large plant (owner, 2026-12-22: "all plants and animals ... south draws before north for overlap
    // purposes"). Pawns sit on a layer above every printed plant, so an animal north of a tree was drawn over the tree.
    // Lifting the trees over the pawns would hide people and cover the buildings south of a tree. So the tree stays where it is,
    // and the part of it that lies inside the animal's picture is drawn once more, just above that one animal:
    //   * Record keeps every large plant quad the map mesh prints, per map section, and drops it when that section is printed
    //     again, so the copies are always the quads on screen;
    //   * PawnDrawPostfix, after a large animal is drawn, copies the parts of the southern plants inside its picture;
    //   * Flush sends one mesh per material when the map's moving things are done.
    // Everything here runs on the main thread (MapDrawer's regeneration, DrawPhase.Draw).
    public static class SouthernPlantsOverAnimals
    {
        private struct Quad
        {
            public float x0, x1, z0, z1;      // the quad's sides
            public float plantZ;              // the plant's cell centre: where it stands
            public float printedY;            // the altitude it printed at (Probe)
            public bool overlay;              // the snow quad over the plant's own
            public Material mat;
            public Vector2 uvBL, uvTL, uvTR, uvBR;
            public Color32 cBL, cTL, cTR, cBR;
            public float payload;             // the plant's sway phase
            public Thing plant;
        }

        private class SectionQuads
        {
            public readonly List<Quad> quads = new List<Quad>();
            public float x0, x1, z0, z1, southmost;
        }

        private class MapQuads
        {
            public SectionQuads[] sections;
            public int across;
        }

        private class Batch
        {
            public readonly List<Vector3> verts = new List<Vector3>();
            public readonly List<Vector3> uvs = new List<Vector3>();
            public readonly List<Color32> colors = new List<Color32>();
            public readonly List<int> tris = new List<int>();
            // One mesh per flush of a frame: Graphics.DrawMesh reads the mesh when the frame renders.
            public readonly List<Mesh> meshes = new List<Mesh>();
        }

        private static readonly ConditionalWeakTable<Map, MapQuads> byMap = new ConditionalWeakTable<Map, MapQuads>();
        private static readonly Dictionary<Material, Batch> batches = new Dictionary<Material, Batch>();
        private static int flushFrame = -1, flushIndex;
        private static readonly Color32 White = new Color32(255, 255, 255, 255);

        private static MapQuads For(Map map)
        {
            if (!byMap.TryGetValue(map, out MapQuads m))
            {
                m = new MapQuads { across = (map.Size.x + Section.Size - 1) / Section.Size };
                m.sections = new SectionQuads[m.across * ((map.Size.z + Section.Size - 1) / Section.Size)];
                byMap.Add(map, m);
            }
            return m;
        }

        public static void RegeneratePrefix(SectionLayer_Things __instance, Section ___section)
        {
            if (!(__instance is SectionLayer_ThingsGeneral) || ___section?.map == null || !byMap.TryGetValue(___section.map, out MapQuads m))
                return;
            m.sections[___section.botLeft.z / Section.Size * m.across + ___section.botLeft.x / Section.Size]?.quads.Clear();
        }

        /// <summary>From the print hook: one quad of a plant that is larger than one cell, as it goes into the map mesh.</summary>
        public static void Record(Thing plant, Vector3 center, Vector2 size, Material mat, bool flipUv, Vector2[] uvs, Color32[] colors,
            float payload, bool overlay)
        {
            Map map = plant.Map;
            if (map == null || mat == null)
                return;
            MapQuads m = For(map);
            IntVec3 pos = plant.Position;
            int index = pos.z / Section.Size * m.across + pos.x / Section.Size;
            SectionQuads s = m.sections[index] ?? (m.sections[index] = new SectionQuads());
            var q = new Quad
            {
                x0 = center.x - 0.5f * size.x, x1 = center.x + 0.5f * size.x, z0 = center.z - 0.5f * size.y, z1 = center.z + 0.5f * size.y,
                plantZ = pos.z + 0.5f, printedY = center.y, overlay = overlay, mat = mat, payload = payload, plant = plant,
                cBL = White, cTL = White, cTR = White, cBR = White,
            };
            if (uvs != null)
            {
                q.uvBL = uvs[0]; q.uvTL = uvs[1]; q.uvTR = uvs[2]; q.uvBR = uvs[3];
            }
            else
            {
                float left = flipUv ? 1f : 0f;   // Printer_Plane's default corners
                q.uvBL = new Vector2(left, 0f); q.uvTL = new Vector2(left, 1f); q.uvTR = new Vector2(1f - left, 1f); q.uvBR = new Vector2(1f - left, 0f);
            }
            if (colors != null)
            {
                q.cBL = colors[0]; q.cTL = colors[1]; q.cTR = colors[2]; q.cBR = colors[3];
            }
            if (s.quads.Count == 0)
            {
                s.x0 = q.x0; s.x1 = q.x1; s.z0 = q.z0; s.z1 = q.z1; s.southmost = q.plantZ;
            }
            else
            {
                s.x0 = Mathf.Min(s.x0, q.x0); s.x1 = Mathf.Max(s.x1, q.x1);
                s.z0 = Mathf.Min(s.z0, q.z0); s.z1 = Mathf.Max(s.z1, q.z1);
                s.southmost = Mathf.Min(s.southmost, q.plantZ);
            }
            s.quads.Add(q);
        }

        /// <summary>Where a large animal is drawn and by what depth it is ordered; false when no plant may cover it (small, a
        /// person, flying, hidden, not on a map).</summary>
        private static bool Stands(Pawn pawn, out Map map, out Vector3 body, out float standZ, out float half)
        {
            map = null; body = default; standZ = 0f; half = 0f;
            float cells = LargeAnimals.Cells(pawn);
            if (cells <= SouthDrawsFrontKernel.LargeSize)
                return false;
            Corpse corpse = pawn.Spawned ? null : pawn.Corpse;
            if (!pawn.Spawned && (corpse == null || !corpse.Spawned))
                return false;
            if ((pawn.flight != null && pawn.flight.Flying) || pawn.IsHiddenFromPlayer())
                return false;
            map = pawn.Spawned ? pawn.Map : corpse.Map;
            body = pawn.Drawer.renderer.SilhouettePos;   // the body position RenderPawnAt just drew at
            standZ = pawn.Spawned ? pawn.Drawer.tweener.TweenedPos.z : corpse.DrawPos.z;
            // Lying, the picture turns by any angle: the circle around it.
            half = 0.5f * cells * (pawn.Spawned && pawn.GetPosture() == PawnPosture.Standing ? 1f : 1.4143f);
            return true;
        }

        public static void PawnDrawPostfix(Pawn __instance, DrawPhase phase)
        {
            if (phase != DrawPhase.Draw || !SouthDrawsFrontSettings.southDrawsFront
                || !Stands(__instance, out Map map, out Vector3 body, out float standZ, out float half)
                || !byMap.TryGetValue(map, out MapQuads m))
                return;
            float x0 = body.x - half, x1 = body.x + half, z0 = body.z - half, z1 = body.z + half;
            foreach (SectionQuads s in m.sections)
            {
                if (s == null || s.quads.Count == 0 || s.x0 >= x1 || s.x1 <= x0 || s.z0 >= z1 || s.z1 <= z0
                    || !SouthDrawsFrontKernel.PlantCovers(s.southmost, standZ))
                    continue;
                List<Quad> quads = s.quads;
                for (int i = 0; i < quads.Count; i++)
                {
                    Quad q = quads[i];
                    if (!SouthDrawsFrontKernel.PlantCovers(q.plantZ, standZ)
                        || !SouthDrawsFrontKernel.Crop(q.x0, q.x1, x0, x1, out float u0, out float u1)
                        || !SouthDrawsFrontKernel.Crop(q.z0, q.z1, z0, z1, out float v0, out float v1))
                        continue;
                    Emit(q, u0, u1, v0, v1, SouthDrawsFrontKernel.OverPlantAltitude(body.y, q.plantZ, standZ, q.overlay, map.Size.z));
                }
            }
        }

        private static void Emit(in Quad q, float u0, float u1, float v0, float v1, float y)
        {
            if (!batches.TryGetValue(q.mat, out Batch b))
                batches[q.mat] = b = new Batch();
            int n = b.verts.Count;
            Corner(b, q, u0, v0, y);
            Corner(b, q, u0, v1, y);
            Corner(b, q, u1, v1, y);
            Corner(b, q, u1, v0, y);
            b.tris.Add(n); b.tris.Add(n + 1); b.tris.Add(n + 2);
            b.tris.Add(n); b.tris.Add(n + 2); b.tris.Add(n + 3);
        }

        private static void Corner(Batch b, in Quad q, float u, float v, float y)
        {
            b.verts.Add(new Vector3(q.x0 + (q.x1 - q.x0) * u, y, q.z0 + (q.z1 - q.z0) * v));
            Vector2 uv = Vector2.LerpUnclamped(Vector2.LerpUnclamped(q.uvBL, q.uvBR, u), Vector2.LerpUnclamped(q.uvTL, q.uvTR, u), v);
            b.uvs.Add(new Vector3(uv.x, uv.y, q.payload));
            // The alpha is how far the wind moves this height of the plant, so the copy sways with its plant.
            b.colors.Add(Color32.LerpUnclamped(Color32.LerpUnclamped(q.cBL, q.cBR, u), Color32.LerpUnclamped(q.cTL, q.cTR, u), v));
        }

        public static void Flush()
        {
            if (batches.Count == 0)
                return;
            if (flushFrame != Time.frameCount)
            {
                flushFrame = Time.frameCount;
                flushIndex = 0;
            }
            else
                flushIndex++;
            foreach (KeyValuePair<Material, Batch> kv in batches)
            {
                Batch b = kv.Value;
                if (b.verts.Count == 0)
                    continue;
                if (kv.Key != null)
                {
                    while (b.meshes.Count <= flushIndex)
                    {
                        var made = new Mesh { name = "SouthernPlantsOverAnimals", indexFormat = IndexFormat.UInt32 };
                        made.MarkDynamic();
                        b.meshes.Add(made);
                    }
                    Mesh mesh = b.meshes[flushIndex];
                    mesh.Clear();
                    mesh.SetVertices(b.verts);
                    mesh.SetUVs(0, b.uvs);
                    mesh.SetColors(b.colors);
                    mesh.SetTriangles(b.tris, 0);
                    Graphics.DrawMesh(mesh, Matrix4x4.identity, kv.Key, 0);
                }
                b.verts.Clear(); b.uvs.Clear(); b.colors.Clear(); b.tris.Clear();
            }
        }

        /// <summary>For the live probe: the altitude the plant's largest quad printed at, or null when none is on record.</summary>
        internal static float? PrintedAltitude(Thing plant, out float x0, out float x1, out float z0, out float z1)
        {
            x0 = x1 = z0 = z1 = 0f;
            float? y = null;
            foreach (Quad q in QuadsOf(plant))
                if (!q.overlay && (y == null || q.x1 - q.x0 > x1 - x0))
                {
                    x0 = q.x0; x1 = q.x1; z0 = q.z0; z1 = q.z1;
                    y = q.printedY;
                }
            return y;
        }

        /// <summary>For the live probe: the altitude this plant draws at where it meets this animal (its copy over the animal
        /// when it stands south of it, else its printed quad), and the animal's own. False when their pictures do not meet.</summary>
        internal static bool Meets(Thing plant, Pawn animal, out float plantY, out float animalY, out float animalZ)
        {
            plantY = animalY = animalZ = 0f;
            if (!Stands(animal, out Map map, out Vector3 body, out animalZ, out float half) || map != plant.Map)
                return false;
            animalY = body.y;
            bool met = false;
            foreach (Quad q in QuadsOf(plant))
            {
                if (q.overlay || !SouthDrawsFrontKernel.Crop(q.x0, q.x1, body.x - half, body.x + half, out _, out _)
                    || !SouthDrawsFrontKernel.Crop(q.z0, q.z1, body.z - half, body.z + half, out _, out _))
                    continue;
                float y = SouthDrawsFrontKernel.PlantCovers(q.plantZ, animalZ)
                    ? SouthDrawsFrontKernel.OverPlantAltitude(body.y, q.plantZ, animalZ, false, map.Size.z) : q.printedY;
                plantY = met ? Mathf.Min(plantY, y) : y;
                met = true;
            }
            return met;
        }

        private static IEnumerable<Quad> QuadsOf(Thing plant)
        {
            if (plant?.Map == null || !byMap.TryGetValue(plant.Map, out MapQuads m))
                yield break;
            SectionQuads s = m.sections[plant.Position.z / Section.Size * m.across + plant.Position.x / Section.Size];
            if (s == null)
                yield break;
            foreach (Quad q in s.quads)
                if (q.plant == plant)
                    yield return q;
        }
    }
}
