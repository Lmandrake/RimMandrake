using System;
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
    //   * PawnDrawPostfix, after a large animal is drawn, copies the parts of the southern plants inside its picture, each a
    //     level above the plants that it covers there (Covering), in the order the map mesh gives them;
    //   * Flush sends one mesh per material when the map's moving things are done.
    // Everything here runs on the main thread (MapDrawer's regeneration, DrawPhase.Draw).
    [StaticConstructorOnStartup]
    public static class SouthernPlantsOverAnimals
    {
        /// <summary>For a mod that lays a veil of its own over the printed plants and under the pawns (the Dark of the Abyss):
        /// the veil's colour and, as alpha, its opacity at a point (x, z) of the map; alpha 0 for none. The copies drawn here lie
        /// over the animal and so over that veil; without this the copied part of the plant stood out as a bright square the size
        /// of the animal's picture (Abyss review 001, ABY1-12). The veil is laid on the copy too, in the plant's own outline.
        /// Set by reflection or directly; called on the main thread while drawing, only where a copy is drawn.</summary>
        public static Func<Map, float, float, Color> VeilAt;
        /// <summary>The render queue of that mod's own veil, so the copy's veil meets the light overlay in the same order and has
        /// the same tint; 0 when it is not known. Read once per plant picture.</summary>
        public static int VeilQueue;

        private static readonly Dictionary<(Texture, Rect), Material> veilMats = new Dictionary<(Texture, Rect), Material>();
        private static readonly List<float> cutsX = new List<float>(), cutsZ = new List<float>();
        private static readonly List<Color32> veilColors = new List<Color32>();

        internal struct Quad
        {
            public float x0, x1, z0, z1;      // the quad's sides
            public float plantZ;              // the plant's cell centre: where it stands
            public float printedY;            // the altitude it printed at
            public float tilt;                // how much higher its north edge printed (0 while this mod orders the plants)
            public bool overlay;              // the snow quad over the plant's own
            public Material mat;
            public Vector2 uvBL, uvTL, uvTR, uvBR;
            public Color32 cBL, cTL, cTR, cBR;
            public float payload;             // the plant's sway phase
            public Thing plant;
        }

        // One quad to copy over the animal at hand: its part inside the animal's picture, and its level above the animal.
        private struct Cover
        {
            public Quad q;
            public float x0, x1, z0, z1;
            public int block;                 // how many plants lie under it there; -1 when it is left out
            public float y;
        }

        // Back to front, as printed; a plant's snow right after it.
        private class PrintOrder : IComparer<Cover>
        {
            public int Compare(Cover a, Cover b)
            {
                int c = a.q.printedY.CompareTo(b.q.printedY);
                if (c == 0) c = a.q.x0.CompareTo(b.q.x0);
                return c != 0 ? c : a.q.overlay.CompareTo(b.q.overlay);
            }
        }

        internal struct Box
        {
            public float x0, x1, z0, z1;
        }

        // An animal whose copies are in this frame's batches: its picture.
        private struct Covered
        {
            public Map map;
            public float standZ;
            public Box box;
        }

        private static readonly List<Covered> coveredAnimals = new List<Covered>();
        private static readonly List<Box> parts = new List<Box>(), partsNext = new List<Box>();
        private const float SameRow = 0.1f;       // cells between two animals of one row
        private const float CutMargin = 0.0002f;  // cells
        private static readonly List<Cover> covers = new List<Cover>();
        private static readonly PrintOrder printOrder = new PrintOrder();

        internal class SectionQuads
        {
            public readonly List<Quad> quads = new List<Quad>();
            public float x0, x1, z0, z1, southmost;
            public readonly CrownsOverFog.Parts parts = new CrownsOverFog.Parts();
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
            public PlantParts parts;          // instead of the lists above where this mod's own shaders draw it (RimWorld 1.7)
            // One mesh per flush of a frame: Graphics.DrawMesh reads the mesh when the frame renders.
            public readonly List<Mesh> meshes = new List<Mesh>();
        }

        private static readonly ConditionalWeakTable<Map, MapQuads> byMap = new ConditionalWeakTable<Map, MapQuads>();
        private static readonly Dictionary<Material, Batch> batches = new Dictionary<Material, Batch>();
        private static int flushFrame = -1, flushIndex;
        // The copy and its veil in this mod's own shaders, which move a part of a plant as the wind moves the whole plant. Null on
        // RimWorld 1.6 and for a plant with a shader of its own: there a copy moves by its own corners.
        private static Shader copyShader, copyVeilShader;
        private static bool looked;
        private static readonly Dictionary<Material, Material> copyMats = new Dictionary<Material, Material>();
        private static readonly List<CrownsOverFogKernel.Pt> poly = new List<CrownsOverFogKernel.Pt>(), polyHalf = new List<CrownsOverFogKernel.Pt>();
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
            SectionQuads s = m.sections[___section.botLeft.z / Section.Size * m.across + ___section.botLeft.x / Section.Size];
            if (s == null)
                return;
            s.quads.Clear();
            s.parts.maskStale = s.parts.lightStale = true;
        }

        /// <summary>The recorded sections of a map (null where nothing large was printed); false when it has none.</summary>
        internal static bool TryFor(Map map, out SectionQuads[] sections)
        {
            sections = byMap.TryGetValue(map, out MapQuads m) ? m.sections : null;
            return sections != null;
        }

        /// <summary>From the print hook: one quad of a plant that is larger than one cell, as it goes into the map mesh.</summary>
        public static void Record(Thing plant, Vector3 center, Vector2 size, Material mat, bool flipUv, Vector2[] uvs, Color32[] colors,
            float payload, bool overlay, float tilt = 0f)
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
                plantZ = pos.z + 0.5f, printedY = center.y, tilt = tilt, overlay = overlay, mat = mat, payload = payload, plant = plant,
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

        /// <summary>Where a large animal is drawn, by what depth it is ordered, and the altitude of the lowest animal of its row; false when no plant may cover it (small, a
        /// person, flying, hidden, not on a map).</summary>
        private static bool Stands(Pawn pawn, out Map map, out Vector3 body, out float standZ, out float rowY, out float half)
        {
            map = null; body = default; standZ = rowY = half = 0f;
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
            rowY = body.y - SouthDrawsFrontKernel.PawnColumn(pawn.Spawned ? pawn.Drawer.tweener.TweenedPos.x : corpse.DrawPos.x, map.Size.z);
            // Lying, the picture turns by any angle: the circle around it.
            half = 0.5f * cells * (pawn.Spawned && pawn.GetPosture() == PawnPosture.Standing ? 1f : 1.4143f);
            return true;
        }

        public static void PawnDrawPostfix(Pawn __instance, DrawPhase phase)
        {
            if (phase != DrawPhase.Draw || !SouthDrawsFrontSettings.southDrawsFront || !Covering(__instance, out Map map, out float veilLift, out Covered here))
                return;
            // Behind the same plants, the copies over an animal of this row that is drawn already lie over this animal too: only the
            // rest of the picture is copied. Each animal counts its own levels, so two sets over one place would mix, and another
            // mod's veil would lie there twice.
            parts.Clear();
            parts.Add(here.box);
            foreach (Covered other in coveredAnimals)
                if (other.map == map && Mathf.Abs(other.standZ - here.standZ) < SameRow)
                    CutOut(other.box);
            coveredAnimals.Add(here);
            foreach (Box part in parts)
                for (int i = 0; i < covers.Count; i++)
                {
                    Cover c = covers[i];
                    // Each block is cut a hair wider than the one under it, so rounding shows no line of the plant behind there.
                    float wider = c.block * CutMargin, reach = Exact(c.q.mat) ? CrownsOverFogKernel.SwayAmp : 0f;
                    var shown = new Box { x0 = part.x0 - wider, x1 = part.x1 + wider, z0 = part.z0 - wider, z1 = part.z1 + wider };
                    if (c.block < 0 || c.x0 >= part.x1 || c.x1 <= part.x0 || c.z0 >= part.z1 || c.z1 <= part.z0
                        || !SouthDrawsFrontKernel.Crop(c.q.x0, c.q.x1, shown.x0 - reach, shown.x1 + reach, out float u0, out float u1)
                        || !SouthDrawsFrontKernel.Crop(c.q.z0, c.q.z1, shown.z0 - reach, shown.z1 + reach, out float v0, out float v1))
                        continue;
                    // A veiled copy stands still where the veil cannot sway with it: a copy blown a hair aside showed a bright line.
                    bool veiled = VeilAt != null && EmitVeil(c.q, map, u0, u1, v0, v1, c.y + veilLift, shown);
                    Emit(c.q, u0, u1, v0, v1, c.y, shown, still: veiled && !Exact(c.q.mat));
                }
        }

        // Takes the box out of parts: what is left of a part lies left, right, south and north of it.
        private static void CutOut(Box cut)
        {
            partsNext.Clear();
            foreach (Box p in parts)
            {
                if (cut.x0 >= p.x1 || cut.x1 <= p.x0 || cut.z0 >= p.z1 || cut.z1 <= p.z0)
                {
                    partsNext.Add(p);
                    continue;
                }
                float x0 = Mathf.Max(p.x0, cut.x0), x1 = Mathf.Min(p.x1, cut.x1);
                if (p.x0 < x0) partsNext.Add(new Box { x0 = p.x0, x1 = x0, z0 = p.z0, z1 = p.z1 });
                if (x1 < p.x1) partsNext.Add(new Box { x0 = x1, x1 = p.x1, z0 = p.z0, z1 = p.z1 });
                if (p.z0 < cut.z0) partsNext.Add(new Box { x0 = x0, x1 = x1, z0 = p.z0, z1 = cut.z0 });
                if (cut.z1 < p.z1) partsNext.Add(new Box { x0 = x0, x1 = x1, z0 = cut.z1, z1 = p.z1 });
            }
            parts.Clear();
            parts.AddRange(partsNext);
        }

        /// <summary>Fills covers with the southern plants inside this animal's picture, back to front, and gives each its
        /// altitude. A copy lies one block above the highest copy under it, so no two that overlap share a height; a block holds
        /// the plant, then its snow, then another mod's veil. When the animal's row has no room for so many blocks, plant and
        /// snow share a height, and then the rearmost plants are left out: the ones before them hide most of them.</summary>
        private static bool Covering(Pawn pawn, out Map map, out float veilLift, out Covered here)
        {
            covers.Clear();
            veilLift = 0f;
            here = default;
            if (!Stands(pawn, out map, out Vector3 body, out float standZ, out float rowY, out float half) || !byMap.TryGetValue(map, out MapQuads m))
                return false;
            float x0 = body.x - half, x1 = body.x + half, z0 = body.z - half, z1 = body.z + half;
            bool snow = false;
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
                        || q.x0 >= x1 || q.x1 <= x0 || q.z0 >= z1 || q.z1 <= z0)
                        continue;
                    snow |= q.overlay;
                    covers.Add(new Cover
                    {
                        q = q,
                        x0 = Mathf.Max(q.x0, x0), x1 = Mathf.Min(q.x1, x1), z0 = Mathf.Max(q.z0, z0), z1 = Mathf.Min(q.z1, z1),
                    });
                }
            }
            if (covers.Count == 0)
                return false;
            covers.Sort(printOrder);
            int most = 0;
            for (int i = 0; i < covers.Count; i++)
            {
                Cover c = covers[i];
                if (c.q.overlay && i > 0 && covers[i - 1].q.plant == c.q.plant && covers[i - 1].q.x0 == c.q.x0 && covers[i - 1].q.z0 == c.q.z0)
                    c.block = covers[i - 1].block;
                else
                    for (int j = 0; j < i; j++)
                    {
                        Cover under = covers[j];
                        if (under.block >= c.block && under.x0 < c.x1 && under.x1 > c.x0 && under.z0 < c.z1 && under.z1 > c.z0)
                            c.block = under.block + 1;
                    }
                most = Mathf.Max(most, c.block);
                covers[i] = c;
            }
            int levels = SouthDrawsFrontKernel.OverPlantLevels(map.Size.z), veil = VeilAt != null ? 1 : 0;
            snow &= (most + 1) * (2 + veil) <= levels;   // else a plant and its snow share a height, as one outline may
            int perBlock = 1 + (snow ? 1 : 0) + veil, blocks = Mathf.Max(1, levels / perBlock);
            int tooMany = Mathf.Max(0, most + 1 - blocks);
            here = new Covered { map = map, standZ = standZ, box = new Box { x0 = x0, x1 = x1, z0 = z0, z1 = z1 } };
            for (int i = 0; i < covers.Count; i++)
            {
                Cover c = covers[i];
                c.block -= tooMany;
                if (c.block >= 0)
                    c.y = SouthDrawsFrontKernel.OverPlantAltitude(rowY, c.block * perBlock + (snow && c.q.overlay ? 1 : 0), map.Size.z);
                covers[i] = c;
            }
            veilLift = SouthDrawsFrontKernel.OverPlantAltitude(0f, perBlock - 1, map.Size.z) - SouthDrawsFrontKernel.OverPlantAltitude(0f, 0, map.Size.z);
            return true;
        }

        private static bool Exact(Material mat)
        {
            if (!looked)
            {
                looked = true;
                copyShader = PlantParts.Ours("RM_PlantCopy");
                copyVeilShader = PlantParts.Ours("RM_PlantCopyVeil");
            }
            return copyShader != null && copyVeilShader != null && mat.shader == ShaderDatabase.CutoutPlant;
        }

        private static PlantParts PartsFor(Material mat)
        {
            if (!batches.TryGetValue(mat, out Batch b))
                batches[mat] = b = new Batch();
            return b.parts ?? (b.parts = new PlantParts());
        }

        private static void Emit(in Quad q, float u0, float u1, float v0, float v1, float y, in Box shown, bool still)
        {
            if (Exact(q.mat))
            {
                if (!copyMats.TryGetValue(q.mat, out Material copy))
                {
                    copyMats[q.mat] = copy = new Material(q.mat) { name = q.mat.name + " copy" };
                    copy.shader = copyShader;
                    copy.renderQueue = q.mat.renderQueue;
                    WindManager.Notify_PlantMaterialCreated(copy);
                }
                float w = q.x1 - q.x0, h = q.z1 - q.z0;
                PlantParts.Rectangle(poly, q.x0 + w * u0, q.x0 + w * u1, q.z0 + h * v0, q.z0 + h * v1);
                PartsFor(copy).Add(q, poly, polyHalf, y, 0f, 0f, null, null, shown);
                return;
            }
            if (!batches.TryGetValue(q.mat, out Batch b))
                batches[q.mat] = b = new Batch();
            int n = b.verts.Count;
            // Without this mod's shader a corner on a cut edge stands still. The wind moves the top of a plant further than its foot, so where a swaying leaf was
            // cut above a trunk behind it, a line of the trunk showed under the leaf (Steve4, 2026-12-25).
            bool west = still || u0 > 0f, east = still || u1 < 1f, south = v0 > 0f, north = v1 < 1f;
            Corner(b, q, u0, v0, y, west || south);
            Corner(b, q, u0, v1, y, west || north);
            Corner(b, q, u1, v1, y, east || north);
            Corner(b, q, u1, v0, y, east || south);
            b.tris.Add(n); b.tris.Add(n + 1); b.tris.Add(n + 2);
            b.tris.Add(n); b.tris.Add(n + 2); b.tris.Add(n + 3);
        }

        // The other mod's veil over one copied part, in the plant's outline, cut at cell borders and centres so the veil shades as it
        // does on the map mesh.
        // True when a veil lies there.
        private static bool EmitVeil(in Quad q, Map map, float u0, float u1, float v0, float v1, float y, in Box shown)
        {
            Texture tex = q.mat.mainTexture;
            if (tex == null)
                return false;
            float w = q.x1 - q.x0, h = q.z1 - q.z0;
            SouthDrawsFrontKernel.VeilCuts(q.x0 + w * u0, q.x0 + w * u1, cutsX);
            SouthDrawsFrontKernel.VeilCuts(q.z0 + h * v0, q.z0 + h * v1, cutsZ);
            veilColors.Clear();
            bool any = false;
            for (int j = 0; j < cutsZ.Count; j++)
                for (int i = 0; i < cutsX.Count; i++)
                {
                    Color32 c = VeilAt(map, cutsX[i], cutsZ[j]);
                    any |= c.a > 1;
                    veilColors.Add(c);
                }
            if (!any || q.overlay)   // the plant's own veil lies over its snow too
                return any;
            // After every plant copy: in one queue Unity orders whole meshes by their middles, and a veil drawn before its copy is
            // lost (bright squares that came and went, Steve4 2026-12-23). The copies write depth, so no veil reaches a plant in front.
            Rect uv = Rect.MinMaxRect(Mathf.Min(q.uvBL.x, q.uvTR.x), Mathf.Min(q.uvBL.y, q.uvTR.y), Mathf.Max(q.uvBL.x, q.uvTR.x), Mathf.Max(q.uvBL.y, q.uvTR.y));
            bool exact = Exact(q.mat);
            if (!veilMats.TryGetValue((tex, uv), out Material mat))
            {
                veilMats[(tex, uv)] = mat = new Material(exact ? copyVeilShader : ShaderDatabase.Transparent)
                {
                    name = "SouthernPlantsOverAnimals veil", mainTexture = Outline(tex, uv), color = Color.white,
                    renderQueue = Mathf.Max(VeilQueue, q.mat.renderQueue + 1),
                };
                if (exact)
                {
                    mat.SetFloat(ShaderPropertyIDs.SwayHead, q.mat.GetFloat(ShaderPropertyIDs.SwayHead));   // till the wind's next tick
                    WindManager.Notify_PlantMaterialCreated(mat);
                }
            }
            if (exact)
            {
                PlantParts parts = PartsFor(mat);
                int wide = cutsX.Count;
                for (int j = 0; j + 1 < cutsZ.Count; j++)
                    for (int i = 0; i + 1 < wide; i++)
                    {
                        veilX0 = cutsX[i]; veilX1 = cutsX[i + 1]; veilZ0 = cutsZ[j]; veilZ1 = cutsZ[j + 1];
                        veilSW = veilColors[j * wide + i]; veilSE = veilColors[j * wide + i + 1];
                        veilNW = veilColors[(j + 1) * wide + i]; veilNE = veilColors[(j + 1) * wide + i + 1];
                        PlantParts.Rectangle(poly, veilX0, veilX1, veilZ0, veilZ1);
                        parts.Add(q, poly, polyHalf, y, 0f, 0f, VeilOfPoly, uv, shown);
                    }
                return true;
            }
            if (!batches.TryGetValue(mat, out Batch b))
                batches[mat] = b = new Batch();
            int n = b.verts.Count, across = cutsX.Count;
            for (int j = 0; j < cutsZ.Count; j++)
                for (int i = 0; i < across; i++)
                {
                    float u = (cutsX[i] - q.x0) / w, v = (cutsZ[j] - q.z0) / h;
                    b.verts.Add(new Vector3(cutsX[i], y, cutsZ[j]));
                    Vector2 at = UvAt(q, u, v);
                    b.uvs.Add(new Vector3((at.x - uv.x) / uv.width, (at.y - uv.y) / uv.height, 0f));
                    b.colors.Add(veilColors[j * across + i]);
                }
            for (int j = 0; j + 1 < cutsZ.Count; j++)
                for (int i = 0; i + 1 < across; i++)
                {
                    int k = n + j * across + i;
                    b.tris.Add(k); b.tris.Add(k + across); b.tris.Add(k + across + 1);
                    b.tris.Add(k); b.tris.Add(k + across + 1); b.tris.Add(k + 1);
                }
            return true;
        }

        private static float veilX0, veilX1, veilZ0, veilZ1;       // the piece of the veil being cut, and the veil at its corners
        private static Color32 veilSW, veilSE, veilNW, veilNE;
        private static readonly PlantParts.Light VeilOfPoly = VeilIn;

        private static void VeilIn(float x, float z, out Vector4 none, out Color veil)
        {
            float u = (x - veilX0) / (veilX1 - veilX0), v = (z - veilZ0) / (veilZ1 - veilZ0);
            float sw = (1f - u) * (1f - v) / 255f, se = u * (1f - v) / 255f, nw = (1f - u) * v / 255f, ne = u * v / 255f;
            none = default;
            veil = new Color(veilSW.r * sw + veilSE.r * se + veilNW.r * nw + veilNE.r * ne, veilSW.g * sw + veilSE.g * se + veilNW.g * nw + veilNE.g * ne,
                veilSW.b * sw + veilSE.b * se + veilNW.b * nw + veilNE.b * ne, veilSW.a * sw + veilSE.a * se + veilNW.a * nw + veilNE.a * ne);
        }

        // A white picture with the plant's outline (part uv of its texture, which may be an atlas): the Transparent shader multiplies
        // the texture into the colour, so over the plant's own picture the veil would lose its tint. Full wherever the cutout
        // shader draws the plant (alpha from one half up). Made once per plant picture; the game's textures cannot be read directly.
        private static Texture2D Outline(Texture tex, Rect uv)
        {
            int w = Mathf.Max(1, Mathf.RoundToInt(tex.width * uv.width)), h = Mathf.Max(1, Mathf.RoundToInt(tex.height * uv.height));
            RenderTexture rt = RenderTexture.GetTemporary(w, h, 0, RenderTextureFormat.ARGB32), was = RenderTexture.active;
            Graphics.Blit(tex, rt, uv.size, uv.position);
            RenderTexture.active = rt;
            var made = new Texture2D(w, h, TextureFormat.RGBA32, true) { name = "SouthernPlantsOverAnimals outline", wrapMode = TextureWrapMode.Clamp, filterMode = tex.filterMode };
            made.ReadPixels(new Rect(0f, 0f, w, h), 0, 0);
            RenderTexture.active = was;
            RenderTexture.ReleaseTemporary(rt);
            Color32[] px = made.GetPixels32();
            for (int i = 0; i < px.Length; i++)
                px[i] = new Color32(255, 255, 255, (byte)Mathf.Min(255, px[i].a * 2));
            made.SetPixels32(px);
            made.Apply(true, true);
            return made;
        }

        internal static Vector2 UvAt(in Quad q, float u, float v)
        {
            return Vector2.LerpUnclamped(Vector2.LerpUnclamped(q.uvBL, q.uvBR, u), Vector2.LerpUnclamped(q.uvTL, q.uvTR, u), v);
        }

        private static void Corner(Batch b, in Quad q, float u, float v, float y, bool still)
        {
            b.verts.Add(new Vector3(q.x0 + (q.x1 - q.x0) * u, y, q.z0 + (q.z1 - q.z0) * v));
            Vector2 uv = UvAt(q, u, v);
            b.uvs.Add(new Vector3(uv.x, uv.y, q.payload));
            // The alpha is how far the wind moves this height of the plant, so an uncut side sways with its plant.
            Color32 c = Color32.LerpUnclamped(Color32.LerpUnclamped(q.cBL, q.cBR, u), Color32.LerpUnclamped(q.cTL, q.cTR, u), v);
            if (still)
                c.a = 0;
            b.colors.Add(c);
        }

        public static void Flush()
        {
            coveredAnimals.Clear();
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
                if (b.verts.Count == 0 && (b.parts == null || b.parts.verts.Count == 0))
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
                    if (b.parts != null)
                        b.parts.Fill(mesh);
                    else
                    {
                        mesh.SetVertices(b.verts);
                        mesh.SetUVs(0, b.uvs);
                        mesh.SetColors(b.colors);
                        mesh.SetTriangles(b.tris, 0);
                    }
                    Graphics.DrawMesh(mesh, Matrix4x4.identity, kv.Key, 0);
                }
                b.verts.Clear(); b.uvs.Clear(); b.colors.Clear(); b.tris.Clear();
                b.parts?.Clear();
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
            if (!Stands(animal, out Map map, out Vector3 body, out animalZ, out _, out float half) || map != plant.Map)
                return false;
            animalY = body.y;
            bool met = false;
            foreach (Quad q in QuadsOf(plant))
            {
                if (q.overlay || SouthDrawsFrontKernel.PlantCovers(q.plantZ, animalZ)
                    || !SouthDrawsFrontKernel.Crop(q.x0, q.x1, body.x - half, body.x + half, out _, out _)
                    || !SouthDrawsFrontKernel.Crop(q.z0, q.z1, body.z - half, body.z + half, out _, out _))
                    continue;
                plantY = met ? Mathf.Min(plantY, q.printedY) : q.printedY;
                met = true;
            }
            if (Covering(animal, out _, out _, out _))
                foreach (Cover c in covers)
                    if (c.q.plant == plant && !c.q.overlay && c.block >= 0)
                    {
                        plantY = met ? Mathf.Min(plantY, c.y) : c.y;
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
