using System.Collections.Generic;
using System.Diagnostics;
using System.Globalization;
using UnityEngine;
using UnityEngine.Rendering;
using Verse;
using K = RimMandrake.SouthDrawsFront.CrownsOverFogKernel;
using Quad = RimMandrake.SouthDrawsFront.SouthernPlantsOverAnimals.Quad;
using SectionQuads = RimMandrake.SouthDrawsFront.SouthernPlantsOverAnimals.SectionQuads;

namespace RimMandrake.SouthDrawsFront
{
    // A large plant beside unexplored rock (owner, 2026-12-25: "There are some drawing things to work out when "mountain" conceals
    // part of the map and a big tree stands beside or below it."). The game lays the fog of war over every plant, one cell at a
    // time, so a crown that hangs over fogged cells was cut along the cells' edges.
    //   * The plant is not drawn again. A second mesh in its outline, which paints nothing, takes the fog's place there
    //     (RM_PlantFogMask). What is seen is the plant as it was printed, so its light, snow, sway and any dark layer another mod
    //     laid over it are its own and there is no seam.
    //   * The game also darkens every cell under a mountain's roof. The part of the crown over the mountain gets the light of the
    //     open ground before it instead (RM_PlantRelight), or the crown would show a dark band along the rock.
    // A plant whose own cell is fogged is never printed (SectionLayer_Things.Regenerate) and gets neither.
    // Per map section, from the quads SouthernPlantsOverAnimals records. A section's meshes are made again when it is looked at
    // after its plants, or the fog or light within their reach, were drawn anew; that is before the same frame is shown.
    // Everything runs on the main thread. RimWorld 1.7 only: 1.6 has no shader of a mod without an asset bundle.
    [StaticConstructorOnStartup]
    public static class CrownsOverFog
    {
        internal class Parts
        {
            public bool maskStale = true, lightStale = true;
            public int lightReach;
            public readonly Layer mask = new Layer(), light = new Layer();
        }

        internal class Layer
        {
            public readonly List<KeyValuePair<Material, Mesh>> drawn = new List<KeyValuePair<Material, Mesh>>();
            public readonly List<Mesh> spare = new List<Mesh>();
        }

        private static Shader maskShader, lightShader;
        private static bool looked;
        private static readonly Dictionary<Material, Material> maskMats = new Dictionary<Material, Material>(), lightMats = new Dictionary<Material, Material>();
        private static readonly Dictionary<Material, PlantParts> batches = new Dictionary<Material, PlantParts>();
        private static Color skyGiven;
        private static bool skyKnown;

        /// <summary>False on a game version that cannot do it.</summary>
        public static bool Available
        {
            get
            {
                if (!looked)
                {
                    looked = true;
                    maskShader = PlantParts.Ours("RM_PlantFogMask");
                    lightShader = PlantParts.Ours("RM_PlantRelight");
                }
                return maskShader != null && lightShader != null;
            }
        }

        public static bool On => SouthDrawsFrontSettings.crownsOverFog && Available;

        // ---- what makes a section's meshes stale ----

        public static void FogPostfix(Section ___section) => Touch(___section, true);

        public static void LightPostfix(Section ___section) => Touch(___section, false);

        private static void Touch(Section section, bool fog)
        {
            if (section?.map == null || !SouthernPlantsOverAnimals.TryFor(section.map, out SectionQuads[] all))
                return;
            float x0 = section.botLeft.x - 1f, z0 = section.botLeft.z - 1f, x1 = x0 + Section.Size + 2f, z1 = z0 + Section.Size + 2f;
            foreach (SectionQuads s in all)
            {
                if (s == null)
                    continue;
                int m = s.parts.lightReach;
                if (s.x0 - m >= x1 || s.x1 + m <= x0 || s.z0 - m >= z1 || s.z1 + m <= z0)
                    continue;
                s.parts.lightStale = true;
                if (fog && s.x0 < x1 && s.x1 > x0 && s.z0 < z1 && s.z1 > z0)
                    s.parts.maskStale = true;
            }
        }

        public static void MapDrawerDisposePostfix(Map ___map)
        {
            if (___map == null || !SouthernPlantsOverAnimals.TryFor(___map, out SectionQuads[] all))
                return;
            foreach (SectionQuads s in all)
            {
                if (s == null)
                    continue;
                foreach (Layer l in new[] { s.parts.mask, s.parts.light })
                {
                    foreach (KeyValuePair<Material, Mesh> d in l.drawn)
                        Object.Destroy(d.Value);
                    foreach (Mesh m in l.spare)
                        Object.Destroy(m);
                    l.drawn.Clear();
                    l.spare.Clear();
                }
            }
        }

        // ---- every frame ----

        public static void DrawPostfix(Map ___map)
        {
            if (!On || ___map == null || ___map != Find.CurrentMap || !SouthernPlantsOverAnimals.TryFor(___map, out SectionQuads[] all))
                return;
            long t0 = Stopwatch.GetTimestamp();
            CellRect view = Find.CameraDriver.CurrentViewRect;
            float x0 = view.minX - 1f, z0 = view.minZ - 1f, x1 = view.maxX + 2f, z1 = view.maxZ + 2f;
            bool mask = DebugViewSettings.drawFog, light = DebugViewSettings.drawLightingOverlay;
            if (light)
                GiveSky();
            foreach (SectionQuads s in all)
            {
                if (s == null || s.quads.Count == 0 || s.x0 >= x1 || s.x1 <= x0 || s.z0 >= z1 || s.z1 <= z0)
                    continue;
                if (mask)
                {
                    if (s.parts.maskStale)
                    {
                        s.parts.maskStale = false;
                        long t = Stopwatch.GetTimestamp();
                        BuildMask(___map, s);
                        Took(t);
                    }
                    Draw(s.parts.mask);
                }
                if (light)
                {
                    if (s.parts.lightStale)
                    {
                        s.parts.lightStale = false;
                        long t = Stopwatch.GetTimestamp();
                        BuildLight(___map, s);
                        Took(t);
                    }
                    Draw(s.parts.light);
                }
            }
            frames++;
            frameTicks += Stopwatch.GetTimestamp() - t0;
        }

        private static void Draw(Layer l)
        {
            Band.asIs = true;
            for (int i = 0; i < l.drawn.Count; i++)
                Graphics.DrawMesh(l.drawn[i].Value, Matrix4x4.identity, l.drawn[i].Key, 0);
            Band.asIs = false;
        }

        // The light overlay's colour is the sky's and moves with the hour.
        private static void GiveSky()
        {
            Color sky = MatBases.LightOverlay.color;
            if (skyKnown && sky.r == skyGiven.r && sky.g == skyGiven.g && sky.b == skyGiven.b)
                return;
            skyGiven = sky;
            skyKnown = true;
            foreach (Material m in lightMats.Values)
                m.color = sky;
        }

        private static Material MatFor(Material of, bool mask)
        {
            Dictionary<Material, Material> mats = mask ? maskMats : lightMats;
            if (!mats.TryGetValue(of, out Material m))
            {
                m = new Material(of) { name = of.name + (mask ? " fog mask" : " relight") };
                m.shader = mask ? maskShader : lightShader;
                m.renderQueue = mask ? MatBases.FogOfWar.renderQueue : MatBases.LightOverlay.renderQueue + 1;
                m.color = skyKnown ? skyGiven : Color.white;
                if (PlantParts.Sways(of))
                    WindManager.Notify_PlantMaterialCreated(m);   // the wind then moves it with its plant
                mats[of] = m;
            }
            return m;
        }

        // ---- the cells within a section's reach, one section at a time ----

        private static int rx, rz, rw, rh;             // the cells the section's plants can hang over
        private static int mapX, mapZ;
        private static bool[] marked = new bool[0];    // fogged (mask) or under the mountain (light); one cell more on each side
        private static int[] sum = new int[0];         // how many cells of the region, up to here, are marked or beside one
        private static Color32[] here = new Color32[0], want = new Color32[0];   // light at the cells' corners
        private static int[] steps = new int[0];       // from a corner to the nearest one with an open cell round it; -1 not known
        private static readonly List<int> front = new List<int>(), frontNext = new List<int>();
        private static readonly System.Func<int, int, bool> MarkedAt = Marked;

        private static bool Marked(int x, int z)
        {
            int i = x - rx + 1, j = z - rz + 1;
            return i >= 0 && j >= 0 && i < rw + 2 && j < rh + 2 && marked[j * (rw + 2) + i];
        }

        private static bool Region(Map map, SectionQuads s, bool fogOnly, int more = 0)
        {
            mapX = map.Size.x;
            mapZ = map.Size.z;
            rx = Mathf.Max(0, Mathf.FloorToInt(s.x0) - more);
            rz = Mathf.Max(0, Mathf.FloorToInt(s.z0) - more);
            rw = Mathf.Min(mapX, Mathf.CeilToInt(s.x1) + more) - rx;
            rh = Mathf.Min(mapZ, Mathf.CeilToInt(s.z1) + more) - rz;
            if (rw <= 0 || rh <= 0)
                return false;
            int w = rw + 2, n = w * (rh + 2);
            if (marked.Length < n)
                marked = new bool[n];
            bool any = false;
            for (int j = 0; j < rh + 2; j++)
                for (int i = 0; i < w; i++)
                {
                    int x = rx + i - 1, z = rz + j - 1;
                    bool m = x >= 0 && z >= 0 && x < mapX && z < mapZ && (fogOnly ? map.fogGrid.IsFogged(z * mapX + x) : Mountain(map, z * mapX + x));
                    marked[j * w + i] = m;
                    any |= m;
                }
            if (!any)
                return false;
            if (sum.Length < (rw + 1) * (rh + 1))
                sum = new int[(rw + 1) * (rh + 1)];
            for (int i = 0; i <= rw; i++)
                sum[i] = 0;
            for (int j = 0; j < rh; j++)
            {
                int row = 0;
                sum[(j + 1) * (rw + 1)] = 0;
                for (int i = 0; i < rw; i++)
                {
                    int a = j * w + i, b = a + w, c = b + w;
                    if (marked[a] || marked[a + 1] || marked[a + 2] || marked[b] || marked[b + 1] || marked[b + 2] || marked[c] || marked[c + 1] || marked[c + 2])
                        row++;
                    sum[(j + 1) * (rw + 1) + i + 1] = sum[j * (rw + 1) + i + 1] + row;
                }
            }
            return true;
        }

        private static bool Reaches(in Quad q)
        {
            int x0 = Mathf.Clamp(Mathf.FloorToInt(q.x0) - rx, 0, rw), x1 = Mathf.Clamp(Mathf.CeilToInt(q.x1) - rx, 0, rw);
            int z0 = Mathf.Clamp(Mathf.FloorToInt(q.z0) - rz, 0, rh), z1 = Mathf.Clamp(Mathf.CeilToInt(q.z1) - rz, 0, rh);
            int w = rw + 1;
            return sum[z1 * w + x1] - sum[z0 * w + x1] - sum[z1 * w + x0] + sum[z0 * w + x0] > 0;
        }

        // Unexplored, or rock, or under a roof that nature made.
        private static bool Mountain(Map map, int cell)
        {
            if (map.fogGrid.IsFogged(cell))
                return true;
            Building e = map.edificeGrid.InnerArray[cell];
            if (e?.def.building != null && e.def.building.isNaturalRock)
                return true;
            RoofDef roof = map.roofGrid.RoofAt(cell);
            return roof != null && roof.isNatural;
        }

        // ---- the mask ----

        private static void BuildMask(Map map, SectionQuads s)
        {
            if (Region(map, s, true))
                foreach (Quad q in s.quads)
                {
                    if (!Reaches(q) || map.fogGrid.IsFogged(q.plant.Position))
                        continue;
                    PlantParts b = null;
                    int hx0 = Mathf.FloorToInt(q.x0 * 2f), hx1 = Mathf.CeilToInt(q.x1 * 2f), hz1 = Mathf.CeilToInt(q.z1 * 2f);
                    // Rows of half cells; the same single stretch in the next row makes the rectangle taller.
                    int openA = 0, openB = 0, openZ = 0;
                    for (int hz = Mathf.FloorToInt(q.z0 * 2f); hz <= hz1; hz++)
                    {
                        int from = -1, stretches = 0, a = 0, e = 0;
                        for (int hx = hx0; hx <= hx1; hx++)
                        {
                            bool fog = hz < hz1 && hx < hx1 && K.FogReaches(MarkedAt, hx, hz);
                            if (fog && from < 0)
                                from = hx - hx0;
                            else if (!fog && from >= 0)
                            {
                                if (stretches++ > 0)
                                    MaskRect(ref b, q, hx0 + a, hx0 + e, hz, hz + 1, map);
                                a = from;
                                e = hx - hx0;
                                from = -1;
                            }
                        }
                        // a, e: the row's last stretch (its only one in most rows)
                        if (openB > openA && stretches > 0 && a == openA && e == openB)
                            continue;
                        if (openB > openA)
                            MaskRect(ref b, q, hx0 + openA, hx0 + openB, openZ, hz, map);
                        openA = a;
                        openB = stretches > 0 ? e : a;
                        openZ = hz;
                    }
                }
            Finish(s.parts.mask, true);
        }

        private static void MaskRect(ref PlantParts b, in Quad q, int hx0, int hx1, int hz0, int hz1, Map map)
        {
            if (b == null)
                b = BatchFor(q.mat);
            PlantParts.Rectangle(poly, Mathf.Max(q.x0, hx0 * 0.5f), Mathf.Min(q.x1, hx1 * 0.5f), Mathf.Max(q.z0, hz0 * 0.5f), Mathf.Min(q.z1, hz1 * 0.5f));
            lit = false;
            Add(b, q, AltitudeLayer.FogOfWar.AltitudeFor() - K.MaskUnderFog, 0f, K.MaskLift);
        }

        // ---- the light ----

        private static void BuildLight(Map map, SectionQuads s)
        {
            int reach = Reach(s);
            s.parts.lightReach = reach;
            if (Region(map, s, false, reach))
            {
                bool corners = false;
                foreach (Quad q in s.quads)
                {
                    // One that stands under the mountain's roof itself keeps its shade.
                    if (!Reaches(q) || Mountain(map, q.plant.Position.z * mapX + q.plant.Position.x))
                        continue;
                    if (!corners)
                    {
                        corners = true;
                        Corners(map);
                        Spread();
                    }
                    LightQuad(map, q);
                }
            }
            Finish(s.parts.light, false);
        }

        // How far a plant's picture goes from the ground it stands on. No corner under a picture is further than that from open
        // ground, so with this much more on each side Spread gives a corner the same light from every section.
        private static int Reach(SectionQuads s)
        {
            float most = 0f;
            foreach (Quad q in s.quads)
            {
                IntVec3 root = q.plant.Position;
                most = Mathf.Max(most, Mathf.Max(Mathf.Max(root.x - q.x0, q.x1 - root.x), Mathf.Max(root.z - q.z0, q.z1 - root.z)));
            }
            return Mathf.CeilToInt(most) + 1;
        }

        // SectionLayer_LightingOverlay.GenerateLightingOverlay, for the corners of the region's cells: as the game has it, and as it
        // would be if only the open cells round a corner counted.
        private static void Corners(Map map)
        {
            int w = rw + 1, n = w * (rh + 1);
            if (here.Length < n)
            {
                here = new Color32[n];
                want = new Color32[n];
                steps = new int[n];
            }
            Building[] edifices = map.edificeGrid.InnerArray;
            for (int j = 0; j <= rh; j++)
                for (int i = 0; i <= rw; i++)
                {
                    int r = 0, g = 0, b = 0, a = 0, k = 0, r2 = 0, g2 = 0, b2 = 0, a2 = 0, k2 = 0;
                    bool roof = false, roof2 = false, open = false;
                    for (int c = 0; c < 4; c++)
                    {
                        int x = rx + i - (c & 1), z = rz + j - (c >> 1);
                        if (x < 0 || z < 0 || x >= mapX || z >= mapZ)
                            continue;
                        int cell = z * mapX + x;
                        bool mountain = Marked(x, z);
                        open |= !mountain;
                        Building e = edifices[cell];
                        RoofDef d = map.roofGrid.RoofAt(cell);
                        if (d != null && (d.isThickRoof || e == null || !e.def.holdsRoof || e.def.altitudeLayer == AltitudeLayer.DoorMoveable))
                        {
                            roof = true;
                            roof2 |= !mountain;
                        }
                        if (e == null || !e.def.blockLight)
                        {
                            Color32 glow = map.glowGrid.VisualGlowAt(cell);
                            r += glow.r; g += glow.g; b += glow.b; a += glow.a; k++;
                            if (!mountain)
                            {
                                r2 += glow.r; g2 += glow.g; b2 += glow.b; a2 += glow.a; k2++;
                            }
                        }
                    }
                    int at = j * w + i;
                    here[at] = Mean(r, g, b, a, k, roof);
                    want[at] = Mean(r2, g2, b2, a2, k2, roof2);
                    steps[at] = open ? 0 : -1;
                }
        }

        // Over the mountain the light of the open ground at its edge goes on, one corner after another: each takes the mean of its
        // neighbours that are a step nearer, and a lamp's part fades as it does over open ground. It hangs on the place alone, so
        // two crowns over one place agree. (The light at each plant's own root made one crown bright beside its neighbours, where
        // a lamp stood near that root: the walk of the Greentide, 2026-12-25.)
        private static void Spread()
        {
            int w = rw + 1, h = rh + 1;
            front.Clear();
            for (int at = 0; at < w * h; at++)
                if (steps[at] == 0)
                    front.Add(at);
            for (int step = 1; front.Count > 0; step++)
            {
                frontNext.Clear();
                foreach (int at in front)
                    for (int k = 0; k < 9; k++)
                    {
                        int i = at % w + k % 3 - 1, j = at / w + k / 3 - 1, to = j * w + i;
                        if (i >= 0 && j >= 0 && i < w && j < h && steps[to] < 0)
                        {
                            steps[to] = step;
                            frontNext.Add(to);
                        }
                    }
                foreach (int at in frontNext)
                {
                    int r = 0, g = 0, b = 0, a = 0, n = 0;
                    for (int k = 0; k < 9; k++)
                    {
                        int i = at % w + k % 3 - 1, j = at / w + k / 3 - 1, from = j * w + i;
                        if (i < 0 || j < 0 || i >= w || j >= h || steps[from] != step - 1)
                            continue;
                        Color32 c = want[from];
                        r += c.r; g += c.g; b += c.b; a += c.a; n++;
                    }
                    want[at] = new Color32(K.LampOn(r, n), K.LampOn(g, n), K.LampOn(b, n), (byte)((a + n / 2) / n));
                }
                front.Clear();
                front.AddRange(frontNext);
            }
        }

        private static Color32 Mean(int r, int g, int b, int a, int k, bool roof)
        {
            var c = k > 0 ? new Color32((byte)(r / k), (byte)(g / k), (byte)(b / k), (byte)(a / k)) : new Color32(0, 0, 0, 0);
            if (roof && c.a < K.RoofSkyCover)
                c.a = K.RoofSkyCover;
            return c;
        }

        private static readonly Color32[] hereAt = new Color32[5], wantAt = new Color32[5];   // south-west, north-west, north-east, south-east, middle
        private static bool lit;                       // the polygon carries light
        private static int litX, litZ;                 // the cell it lies in

        private static void LightQuad(Map map, in Quad q)
        {
            PlantParts b = null;
            int x0 = Mathf.Max(rx, Mathf.FloorToInt(q.x0)), x1 = Mathf.Min(rx + rw, Mathf.CeilToInt(q.x1));
            int z0 = Mathf.Max(rz, Mathf.FloorToInt(q.z0)), z1 = Mathf.Min(rz + rh, Mathf.CeilToInt(q.z1));
            for (int z = z0; z < z1; z++)
            {
                int from = -1;                         // the first cell of a stretch of one and the same light
                Color32 evenHere = default, evenWant = default;
                for (int x = x0; x <= x1; x++)
                {
                    bool differs = x < x1 && Cell(map, x, z);
                    bool even = differs && Even(hereAt) && Even(wantAt);
                    if (from >= 0 && (!even || !Same(hereAt[4], evenHere) || !Same(wantAt[4], evenWant)))
                    {
                        EvenRect(ref b, q, from, x, z, evenHere, evenWant);
                        if (differs)
                            Cell(map, x, z);     // EvenRect wrote over the five
                        from = -1;
                    }
                    if (even && from < 0)
                    {
                        from = x;
                        evenHere = hereAt[4];
                        evenWant = wantAt[4];
                    }
                    if (differs && !even)
                        Fan(ref b, q, x, z);
                }
            }
        }

        /// <summary>The light of one cell into hereAt and wantAt; false when the two are the same.</summary>
        private static bool Cell(Map map, int x, int z)
        {
            int i = x - rx, j = z - rz, w = rw + 1;
            for (int k = 0; k < 4; k++)
            {
                int at = (j + (k == 1 || k == 2 ? 1 : 0)) * w + i + (k >= 2 ? 1 : 0);
                hereAt[k] = here[at];
                wantAt[k] = want[at];
            }
            int cell = z * mapX + x;
            Building e = map.edificeGrid.InnerArray[cell];
            bool shut = map.roofGrid.RoofAt(cell) != null && (e == null || !e.def.holdsRoof);
            hereAt[4] = Middle(hereAt, shut);
            wantAt[4] = Middle(wantAt, shut && !Marked(x, z));
            for (int k = 0; k < 5; k++)
                if (!Same(hereAt[k], wantAt[k]))
                    return true;
            return false;
        }

        private static Color32 Middle(Color32[] c, bool shut)
        {
            var m = new Color32((byte)((c[0].r + c[1].r + c[2].r + c[3].r) / 4), (byte)((c[0].g + c[1].g + c[2].g + c[3].g) / 4),
                (byte)((c[0].b + c[1].b + c[2].b + c[3].b) / 4), (byte)((c[0].a + c[1].a + c[2].a + c[3].a) / 4));
            if (shut && m.a < K.RoofSkyCover)
                m.a = K.RoofSkyCover;
            return m;
        }

        private static bool Same(Color32 a, Color32 b) => a.r == b.r && a.g == b.g && a.b == b.b && a.a == b.a;

        private static bool Even(Color32[] c) => Same(c[0], c[4]) && Same(c[1], c[4]) && Same(c[2], c[4]) && Same(c[3], c[4]);

        private static void EvenRect(ref PlantParts b, in Quad q, int x0, int x1, int z, Color32 h, Color32 w)
        {
            for (int k = 0; k < 5; k++)
            {
                hereAt[k] = h;
                wantAt[k] = w;
            }
            if (b == null)
                b = BatchFor(q.mat);
            PlantParts.Rectangle(poly, Mathf.Max(q.x0, x0), Mathf.Min(q.x1, x1), Mathf.Max(q.z0, z), Mathf.Min(q.z1, z + 1f));
            lit = true;
            litX = x0;
            litZ = z;
            Add(b, q, q.printedY + K.RelightLift, q.tilt, 0f);
        }

        // The game spreads light over a cell in four triangles round its middle.
        private static void Fan(ref PlantParts b, in Quad q, int x, int z)
        {
            if (b == null)
                b = BatchFor(q.mat);
            lit = true;
            litX = x;
            litZ = z;
            for (int k = 0; k < 4; k++)
            {
                poly.Clear();
                poly.Add(CornerOf(x, z, k));
                poly.Add(CornerOf(x, z, (k + 1) & 3));
                poly.Add(new K.Pt(x + 0.5f, z + 0.5f));
                if (q.x0 > x) { K.Clip(poly, 1f, 0f, -q.x0, half); Swap(); }
                if (q.x1 < x + 1f) { K.Clip(poly, -1f, 0f, q.x1, half); Swap(); }
                if (q.z0 > z) { K.Clip(poly, 0f, 1f, -q.z0, half); Swap(); }
                if (q.z1 < z + 1f) { K.Clip(poly, 0f, -1f, q.z1, half); Swap(); }
                Add(b, q, q.printedY + K.RelightLift, q.tilt, 0f);
            }
        }

        private static K.Pt CornerOf(int x, int z, int k) => new K.Pt(x + (k >= 2 ? 1f : 0f), z + (k == 1 || k == 2 ? 1f : 0f));

        // ---- the meshes ----

        private static List<K.Pt> poly = new List<K.Pt>(), half = new List<K.Pt>();

        private static void Swap()
        {
            List<K.Pt> t = poly;
            poly = half;
            half = t;
        }

        private static PlantParts BatchFor(Material mat)
        {
            if (!batches.TryGetValue(mat, out PlantParts b))
                batches[mat] = b = new PlantParts();
            return b;
        }

        private static readonly PlantParts.Light LightOfPoly = LightAt;

        private static void Add(PlantParts b, in Quad q, float y, float tilt, float lift)
        {
            b.Add(q, poly, half, y, tilt, lift, lit ? LightOfPoly : null);
        }

        private static void LightAt(float x, float z, out Vector4 h, out Color w)
        {
            float sw = 0f, nw = 0f, ne = 0f, se = 0f, mid = 1f;
            if (!Even(hereAt) || !Even(wantAt))
                K.LightWeights(x - litX, z - litZ, out sw, out nw, out ne, out se, out mid);
            h = Weigh(hereAt, sw, nw, ne, se, mid);
            Vector4 v = Weigh(wantAt, sw, nw, ne, se, mid);
            w = new Color(v.x, v.y, v.z, v.w);
        }

        private static Vector4 Weigh(Color32[] c, float sw, float nw, float ne, float se, float mid)
        {
            return new Vector4(
                (c[0].r * sw + c[1].r * nw + c[2].r * ne + c[3].r * se + c[4].r * mid) / 255f,
                (c[0].g * sw + c[1].g * nw + c[2].g * ne + c[3].g * se + c[4].g * mid) / 255f,
                (c[0].b * sw + c[1].b * nw + c[2].b * ne + c[3].b * se + c[4].b * mid) / 255f,
                (c[0].a * sw + c[1].a * nw + c[2].a * ne + c[3].a * se + c[4].a * mid) / 255f);
        }

        private static void Finish(Layer l, bool mask)
        {
            foreach (KeyValuePair<Material, Mesh> d in l.drawn)
                l.spare.Add(d.Value);
            l.drawn.Clear();
            foreach (KeyValuePair<Material, PlantParts> kv in batches)
            {
                PlantParts b = kv.Value;
                if (b.tris.Count == 0)
                    continue;
                Mesh mesh;
                if (l.spare.Count > 0)
                {
                    mesh = l.spare[l.spare.Count - 1];
                    l.spare.RemoveAt(l.spare.Count - 1);
                    mesh.Clear();
                }
                else
                    mesh = new Mesh { name = "CrownsOverFog", indexFormat = IndexFormat.UInt32 };
                b.Fill(mesh);
                mesh.RecalculateBounds();              // the engine orders the draw by the middle of these
                l.drawn.Add(new KeyValuePair<Material, Mesh>(MatFor(kv.Key, mask), mesh));
                triangles += b.tris.Count / 3;
                b.Clear();
            }
        }

        // ---- the cost, for the live proof ----

        private static long buildTicks, buildMost, frameTicks;
        private static int builds, frames, triangles;

        private static void Took(long since)
        {
            long t = Stopwatch.GetTimestamp() - since;
            builds++;
            buildTicks += t;
            if (t > buildMost) buildMost = t;
        }

        /// <summary>Read-only live probe (jawa/static_call): what is drawn now, and what it cost since the last Reset.</summary>
        public static string Report()
        {
            int sections = 0, meshes = 0, recorded = 0;
            if (Find.CurrentMap != null && SouthernPlantsOverAnimals.TryFor(Find.CurrentMap, out SectionQuads[] all))
                foreach (SectionQuads s in all)
                    if (s != null)
                    {
                        recorded += s.quads.Count;
                        int n = s.parts.mask.drawn.Count + s.parts.light.drawn.Count;
                        meshes += n;
                        if (n > 0) sections++;
                    }
            CultureInfo inv = CultureInfo.InvariantCulture;
            double ms = 1000.0 / Stopwatch.Frequency;
            return "available=" + (Available ? 1 : 0) + ";on=" + (On ? 1 : 0) + ";quads=" + recorded + ";sections=" + sections + ";meshes=" + meshes
                + ";trianglesBuilt=" + triangles + ";builds=" + builds + ";buildMs=" + (buildTicks * ms).ToString("F2", inv) + ";buildMostMs=" + (buildMost * ms).ToString("F2", inv)
                + ";frames=" + frames + ";frameMs=" + (frames == 0 ? 0.0 : frameTicks * ms / frames).ToString("F4", inv);
        }

        /// <summary>For the live proof: the sections of the current map whose plants hang furthest over the fog, "x,z:vertices", most
        /// first; x, z is the middle of what is masked.</summary>
        public static string Places()
        {
            var found = new List<KeyValuePair<int, string>>();
            if (Find.CurrentMap != null && SouthernPlantsOverAnimals.TryFor(Find.CurrentMap, out SectionQuads[] all))
                foreach (SectionQuads s in all)
                    if (s != null)
                        foreach (KeyValuePair<Material, Mesh> d in s.parts.mask.drawn)
                        {
                            Bounds b = d.Value.bounds;
                            int n = d.Value.vertexCount;
                            found.Add(new KeyValuePair<int, string>(n, (int)b.center.x + "," + (int)b.center.z + ":" + n));
                        }
            found.Sort((x, y) => y.Key.CompareTo(x.Key));
            return string.Join(" ", found.ConvertAll(f => f.Value).GetRange(0, Mathf.Min(12, found.Count)).ToArray());
        }

        public static string Reset()
        {
            buildTicks = buildMost = frameTicks = 0;
            builds = frames = triangles = 0;
            return "reset";
        }

        /// <summary>For the live proof: the light by the game and the light a crown gets, at the south-west corners of the cells of a
        /// rectangle, "x,z here r,g,b,a want r,g,b,a steps n"; empty where no large plant reaches the mountain.</summary>
        public static string LightAt(int x, int z, int w, int h)
        {
            Map map = Find.CurrentMap;
            var s = new SectionQuads { x0 = x, x1 = x + w, z0 = z, z1 = z + h };
            if (map == null || !Region(map, s, false, 14))
                return "";
            Corners(map);
            Spread();
            var lines = new List<string>();
            for (int j = z; j < z + h; j++)
                for (int i = x; i < x + w; i++)
                {
                    int at = (j - rz) * (rw + 1) + i - rx;
                    Color32 a = here[at], b = want[at];
                    lines.Add(i + "," + j + " here " + a.r + "," + a.g + "," + a.b + "," + a.a + " want " + b.r + "," + b.g + "," + b.b + "," + b.a + " steps " + steps[at]);
                }
            return string.Join("\n", lines.ToArray());
        }
    }
}
