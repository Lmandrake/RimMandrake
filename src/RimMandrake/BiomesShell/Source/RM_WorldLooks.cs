using System;
using System.Collections;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Reflection;
using System.Text;
using HarmonyLib;
using RimWorld;
using RimWorld.IO;
using RimWorld.Planet;
using UnityEngine;
using Verse;

namespace RimMandrake.Biomes
{
    // The chosen look of the world map: From orbit, Low sun, Painted relief, Explorer's chart. Page:
    // design/specs/2026-12-29-world-map-look/boundary.md. "Today" is the look of RM_WorldLook, and then nothing here runs.
    //
    // One code for all looks. What differs is data: WorldLooks/looks.xml (numbers) and WorldLooks/<Look>/ (pictures). Both stand outside
    // Textures/, because RimWorld takes in every file of Textures/ at start, for every look; here only the chosen look is ever loaded.
    //
    // The ground is one mesh. Its triangles join the centres of three tiles that touch, so no border can follow the edge of a hex. Each
    // vertex carries the share of each biome, of the sea, of hills, of mountains, and its place on flat charts of the planet; the shaders
    // (TerminalBiomes/1.7/Shaders/RM_WorldLook*.glsl) do the rest. On every chart north is up and east is right,
    // as on the screen, so each picture stands upright and is lit from the left everywhere (RM_NorthUp). RM_WorldLook appends these meshes to the surface terrain layer.
    //
    // Looks only: tiles, links, landmarks and saved games are read and never written. RimWorld 1.6 cannot compile the shaders and keeps
    // the look of today.
    [StaticConstructorOnStartup]   // it holds Materials
    public static class RM_WorldLooks
    {
        public const string Today = "Today";
        public static float lift = 0.02f;            // a flat triangle between tile centres dips 0.012 under the sphere; this keeps it clear
        public static float formLift = 0.03f;
        public static float summitLift = 0.04f;
        public static int seaQueue = 3503;           // where the sea films of today draw; under the boil, the milk and the glass of the seas
        public static int groundQueue = 3508;        // over the glass (3506), so that no sea look lies on the ragged coast
        public static int steamQueue = 3509;         // the steam of the Scald drifts over the coast
        public static int cityQueue = 3511;          // on its ground, under the landforms, the rivers and the roads that cross it
        public static int formQueue = 3512;
        public static int summitQueue = 3543;        // over the rivers (3520, 3521) and the roads (3540, 3541): both go behind the mountain
        public static int paperQueue = 3546;         // over the roads, under the marks of settlements and the names
        const int Charts = RM_NorthUp.Charts;
        const int Room = 39000;                      // vertices in one mesh

        static RM_WorldLookTable table;
        static string failed;                        // the look that could not be drawn: the planet keeps the look of today
        static readonly List<Material> mats = new List<Material>(), snowed = new List<Material>();   // snowed: those that draw the thin snow
        static readonly Dictionary<BiomeDef, Color> shownColour = new Dictionary<BiomeDef, Color>();
        static long drawnSignature;
        public static string lastInfo = "never built";

        public static bool CanDraw => VersionControl.CurrentMajor > 1 || VersionControl.CurrentMinor >= 7;
        /// <summary>A look whose pictures do not ship yet is shown grey in Mod Settings and cannot be chosen there.</summary>
        public static bool Ready(string key) => CanDraw && Directory.Exists(Path.Combine(Folder, key));
        public static string Folder => Path.Combine(RM_BiomesMod.Instance.Content.RootDir, "WorldLooks");

        public static RM_WorldLookTable Table
        {
            get
            {
                if (table != null) return table;
                try { table = RM_WorldLookTable.Read(Folder); }
                catch (Exception e)
                {
                    table = new RM_WorldLookTable();
                    Log.Error("[RimMandrake.Biomes] the looks of the world map cannot be read, the planet keeps today's look: " + e.Message);
                }
                return table;
            }
        }

        /// <summary>The look to draw, or null for the look of today.</summary>
        public static RM_WorldLookTable.Look Chosen()
        {
            string k = RM_BiomesSettings.worldMapLook;
            if (k == Today || k == failed || !CanDraw) return null;
            return Table.Find(k);
        }

        /// <summary>The look could not be drawn. Today's look comes back, once, with one message that names the cause.</summary>
        public static void Fail(Exception e)
        {
            failed = RM_BiomesSettings.worldMapLook;
            lastInfo = "failed: " + e;
            Log.Error("[RimMandrake.Biomes] the world map look " + failed + " cannot be drawn, the planet keeps today's look: " + e);
            Leave();
            if (Current.ProgramState == ProgramState.Playing) Find.World?.renderer?.SetAllLayersDirty();
        }

        // ---------------------------------------------------------------- the pictures of the chosen look, and of no other
        sealed class Picture
        {
            public Texture2D tex;
            public RM_DdsStats.Result stats;
            public long bytes;
        }
        static readonly Dictionary<string, Picture> pictures = new Dictionary<string, Picture>();
        static string picturesOf;

        static Picture Get(string look, string name, int grid = 1)
        {
            if (pictures.TryGetValue(name, out Picture p)) return p;
            string path = Path.Combine(Path.Combine(Folder, look), name.Replace('/', Path.DirectorySeparatorChar) + ".dds");
            if (File.Exists(path))
            {
                VirtualFile vf = AbstractFilesystem.GetDirectory(Path.GetDirectoryName(path)).GetFiles(Path.GetFileName(path), SearchOption.TopDirectoryOnly).FirstOrDefault();
                Texture2D tex = vf == null ? null : ModContentLoader<Texture2D>.LoadItem(vf)?.contentItem;
                if (tex != null && tex != BaseContent.BadTex)
                {
                    tex.name = "RM_WorldLook/" + look + "/" + name;
                    tex.filterMode = FilterMode.Trilinear;
                    tex.anisoLevel = 4;              // the globe is seen at a flat angle; a .dds gets no such filter from the game
                    tex.wrapMode = grid > 1 ? TextureWrapMode.Clamp : TextureWrapMode.Repeat;
                    byte[] file = File.ReadAllBytes(path);
                    p = new Picture { tex = tex, stats = RM_DdsStats.Read(file, grid), bytes = file.Length };
                }
            }
            pictures[name] = p;                      // a missing picture is remembered too
            return p;
        }

        /// <summary>Frees the pictures and the materials of the look that was drawn last.</summary>
        public static void Leave()
        {
            foreach (Material m in mats) if (m != null) UnityEngine.Object.Destroy(m);
            mats.Clear(); snowed.Clear();
            foreach (Picture p in pictures.Values) if (p?.tex != null) UnityEngine.Object.Destroy(p.tex);
            pictures.Clear();
            picturesOf = null;
            RM_WorldLookNames.Forget();
        }

        static Picture Must(string look, string name) => Get(look, name) ?? throw new FileNotFoundException("no picture " + look + "/" + name + ".dds in " + Folder);

        // ---------------------------------------------------------------- materials
        public static Material NewMaterial(string shader, int queue)
        {
            Shader sh = RM_WorldSeaLooks.Ours(shader) ?? throw new InvalidOperationException("no shader " + shader);
            var m = new Material(sh) { renderQueue = queue };
            mats.Add(m);
            return m;
        }

        public static Vector4 V(float[] c, float w) => c == null ? new Vector4(0f, 0f, 0f, w) : new Vector4(c[0], c[1], c[2], w);

        /// <summary>The light of the look. part: a sea, rivers or roads with graded="0" stand in the table in the colours they are drawn in.</summary>
        public static void Grade(Material m, RM_WorldLookTable.Look look, RM_WorldLookTable.Node part = null)
        {
            RM_WorldLookTable.Node g = look["grade"];
            bool plain = part != null && part.Num("graded", 1f) == 0f;
            m.SetVector("_Grade", plain ? new Vector4(1f, 1f, 0f, 1f) : new Vector4(g.Num("saturation"), g.Num("contrast"), g.Num("lift"), g.Num("gain")));
            m.SetVector("_Cast", plain ? Vector4.one : V(g.Triple("cast"), 1f));
            m.SetVector("_Dark", plain ? Vector4.one : V(g.Triple("dark"), g.Num("depth")));
        }

        /// <summary>The strength of the thin snow from Mod Settings, 0 to 2, at once and with no redraw.</summary>
        public static string Snow(string strength)
        {
            RM_BiomesSettings.worldThinSnow = Mathf.Clamp(float.Parse(strength, System.Globalization.CultureInfo.InvariantCulture), 0f, 2f);
            foreach (Material m in snowed)
            {
                if (m == null) continue;
                Vector4 v = m.GetVector("_Snow");
                v.w = RM_BiomesSettings.worldThinSnow;
                m.SetVector("_Snow", v);
            }
            return "thin snow " + RM_BiomesSettings.worldThinSnow.ToString(System.Globalization.CultureInfo.InvariantCulture) + " on " + snowed.Count + " materials";
        }

        // ---------------------------------------------------------------- the planet, read once for one drawing
        public sealed class Globe
        {
            public PlanetLayer layer;
            public RM_WorldLookTable.Look look;
            public int n;
            public float radius, tile;               // tile = width of a tile, centre to centre, on a planet of radius 1
            public Vector3[] at;                     // centre of a tile, length 1
            public int[][] near;
            public BiomeDef[] biome;
            public bool[] sea;
            public int[] high;                       // Hilliness: 1 flat ... 5 impassable

            /// <summary>The two directions on the ground at a place: to the east and to the north, as they stand on the screen.</summary>
            public void Frame(Vector3 up, out Vector3 east, out Vector3 north)
            {
                east = Vector3.Cross(up, Vector3.up);
                if (east.sqrMagnitude < 1e-7f) east = Vector3.right;
                east.Normalize();
                north = Vector3.Cross(east, up);
            }
        }

        static Globe ReadGlobe(PlanetLayer pl, RM_WorldLookTable.Look look)
        {
            var g = new Globe { layer = pl, look = look, n = pl.TilesCount };
            g.at = new Vector3[g.n]; g.near = new int[g.n][]; g.biome = new BiomeDef[g.n]; g.sea = new bool[g.n]; g.high = new int[g.n];
            var nbs = new List<PlanetTile>();
            var corners = new List<Vector3>();
            for (int i = 0; i < g.n; i++)
            {
                g.at[i] = pl.GetTileCenter(i).normalized;
                pl.GetTileNeighbors(i, nbs);
                var a = new int[nbs.Count];
                for (int k = 0; k < a.Length; k++) a[k] = nbs[k].tileId;
                g.near[i] = a;
                Tile t = pl[i];
                g.biome[i] = t.PrimaryBiome;
                g.sea[i] = t.PrimaryBiome == null || t.PrimaryBiome.isWaterBiome;
                g.high[i] = Mathf.Clamp((int)t.hilliness, 1, 5);
            }
            pl.GetTileVertices(0, corners);
            g.radius = corners[0].magnitude;
            double sum = 0; int links = 0;
            for (int i = 0; i < g.n; i++) foreach (int b in g.near[i]) { sum += (g.at[i] - g.at[b]).magnitude; links++; }
            g.tile = links > 0 ? (float)(sum / links) : 0.026f;
            return g;
        }

        // ---------------------------------------------------------------- charts: flat pieces of the planet on which pictures lie
        sealed class ChartSet
        {
            readonly Vector2[] move = new Vector2[Charts];
            readonly float tile;
            public readonly int[] of;                // the chart of a tile: the nearest one

            public ChartSet(Globe g)
            {
                tile = g.tile;
                var mid = new Vector3[Charts];
                for (int i = 0; i < Charts; i++)
                {
                    RM_NorthUp.Middle(i, out double x, out double y, out double z);
                    mid[i] = new Vector3((float)x, (float)y, (float)z);
                    move[i] = new Vector2(i * 17.17f % 61f, i * 29.3f % 67f);      // two charts never show the same part of a picture side by side
                }
                of = new int[g.n];
                for (int i = 0; i < g.n; i++)
                {
                    float best = -2f;
                    for (int k = 0; k < Charts; k++) { float d = Vector3.Dot(g.at[i], mid[k]); if (d > best) { best = d; of[i] = k; } }
                }
            }

            public Vector2 Place(Vector3 p, int chart)
            {
                RM_NorthUp.Place(chart, p.x, p.y, p.z, out double u, out double v);
                return new Vector2((float)u / tile + move[chart].x, (float)v / tile + move[chart].y);
            }
        }

        // ---------------------------------------------------------------- meshes with four channels of four numbers
        public sealed class Sheet
        {
            readonly Material mat;
            readonly List<LayerSubMesh> mine;
            public readonly List<Vector3> v = new List<Vector3>();
            public readonly List<Color32> c = new List<Color32>();
            public readonly List<Vector4> a = new List<Vector4>(), b = new List<Vector4>(), s = new List<Vector4>(), h = new List<Vector4>();
            public readonly List<int> t = new List<int>();
            public Sheet(Material mat, List<LayerSubMesh> mine) { this.mat = mat; this.mine = mine; }
            public bool Full => v.Count > Room;

            public void Close()
            {
                if (t.Count == 0) return;
                var mesh = new Mesh();
                mesh.SetVertices(v);
                if (c.Count > 0) mesh.SetColors(c);
                mesh.SetUVs(0, a);
                mesh.SetUVs(1, b);
                if (s.Count > 0) mesh.SetUVs(2, s);
                if (h.Count > 0) mesh.SetUVs(3, h);
                mesh.SetTriangles(t, 0);
                mesh.RecalculateBounds();
                mine.Add(new LayerSubMesh(mesh, mat) { finalized = true });
                vertices += v.Count;
                v.Clear(); c.Clear(); a.Clear(); b.Clear(); s.Clear(); h.Clear(); t.Clear();
            }
        }
        static long vertices;

        // A corner of a ground triangle: a place, and its shares of the three tiles of the triangle.
        struct Corner { public Vector3 p; public float s0, s1, s2; }

        sealed class Triangle
        {
            public int a, b, c;
            public Corner x, y, z;
        }

        // Three tiles that touch give one triangle between their centres. Where the planet ends (a world with less than full coverage)
        // a tile has a side with no neighbour: the rest of its hex is filled from its own corners, so that no old ground shows.
        static List<Triangle> Triangles(Globe g)
        {
            var o = new List<Triangle>(g.n * 2);
            var cs = new List<Vector3>(); var cb = new List<Vector3>();
            for (int a = 0; a < g.n; a++)
            {
                int[] na = g.near[a];
                foreach (int b in na)
                {
                    if (b <= a) continue;
                    foreach (int c in na)
                        if (c > b && Array.IndexOf(g.near[b], c) >= 0)
                            o.Add(new Triangle { a = a, b = b, c = c, x = new Corner { p = g.at[a], s0 = 1f }, y = new Corner { p = g.at[b], s1 = 1f }, z = new Corner { p = g.at[c], s2 = 1f } });
                }
                g.layer.GetTileVertices(a, cs);
                if (na.Length >= cs.Count) continue;
                var owner = new List<int>[cs.Count];
                for (int j = 0; j < cs.Count; j++) owner[j] = new List<int>();
                foreach (int b in na)
                {
                    g.layer.GetTileVertices(b, cb);
                    for (int j = 0; j < cs.Count; j++) if (cb.Contains(cs[j])) owner[j].Add(b);
                }
                for (int j = 0; j < cs.Count; j++)
                {
                    int k = (j + 1) % cs.Count;
                    Vector3 pj = cs[j].normalized, pk = cs[k].normalized;
                    if (owner[j].Count == 1 && owner[j][0] > a)
                        o.Add(new Triangle { a = a, b = owner[j][0], c = owner[j][0], x = new Corner { p = g.at[a], s0 = 1f }, y = new Corner { p = g.at[owner[j][0]], s1 = 1f }, z = new Corner { p = pj, s0 = 0.5f, s1 = 0.5f } });
                    if (owner[j].Any(b => owner[k].Contains(b))) continue;
                    int bj = owner[j].Count > 0 ? owner[j][0] : a, bk = owner[k].Count > 0 ? owner[k][0] : a;
                    o.Add(new Triangle { a = a, b = bj, c = bk, x = new Corner { p = g.at[a], s0 = 1f }, y = new Corner { p = pj, s0 = 0.5f, s1 = 0.5f }, z = new Corner { p = pk, s0 = 0.5f, s2 = 0.5f } });
                }
            }
            return o;
        }

        // ---------------------------------------------------------------- a biome in this look
        public sealed class Ground
        {
            public Vector4 mean, tint, hillTone, mountainTone, kind;
            public Color shown;                      // the mean colour of its ground as drawn
            public Texture2D tex;
        }

        static Ground GroundOf(BiomeDef b, RM_WorldLookTable.Look look, Picture hills, Picture mountains)
        {
            look.biome.TryGetValue(b.defName, out RM_WorldLookTable.Node node);
            node = node ?? new RM_WorldLookTable.Node(b.defName, null);
            Picture p = Get(look.key, "Ground/" + b.defName);
            float[] tint; float mix;
            if (p != null) { tint = node.Colour("tint"); mix = node.Num("mix", 0.95f); }
            else
            {
                if (node.Has("uses")) p = Get(look.key, "Ground/" + node.Text("uses"));
                p = p ?? Must(look.key, "Ground/RM_Rockland");
                tint = node.Colour("colour"); mix = 0.95f;
                if (tint == null) tint = OwnColour(b);
            }
            float[] m = p.stats.mean, t = { 1f, 1f, 1f }, seen = new float[3];
            if (tint != null) for (int i = 0; i < 3; i++) t[i] = 1f - mix + mix * tint[i] / Mathf.Max(0.02f, m[i]);
            for (int i = 0; i < 3; i++) seen[i] = m[i] * t[i];
            float[] rock = node.Colour("rock"); float share = rock != null ? node.Num("rockMix", 0.7f) : look["relief"].Num("groundTone");
            rock = rock ?? seen;
            return new Ground
            {
                tex = p.tex, mean = V(m, p.stats.spread), tint = V(t, tint != null ? 0.65f * mix : 0f), shown = new Color(seen[0], seen[1], seen[2]),
                hillTone = V(Tone(rock, share, hills), 1f), mountainTone = V(Tone(rock, share, mountains), 1f),
                kind = new Vector4(node.Num("tiles", look["ground"].Num("tiles")), node.Num("woods", 0f), RM_PlaceNoise.Seed(b.defName), node.Num("orbitCalm", 0f)),
            };
        }

        static float[] Tone(float[] rock, float share, Picture range)
        {
            var o = new float[3];
            for (int i = 0; i < 3; i++) o[i] = 1f - share + share * rock[i] / Mathf.Max(0.02f, range.stats.mean[i]);
            return o;
        }

        // A biome that the table does not know (a biome of another mod) takes the mean colour of its own world picture.
        static float[] OwnColour(BiomeDef b)
        {
            try
            {
                if (b.DrawMaterial?.mainTexture is Texture2D t)
                {
                    Color32[] px = t.GetPixels32(Mathf.Max(0, t.mipmapCount - 4));
                    float r = 0f, g = 0f, bl = 0f;
                    foreach (Color32 c in px) { r += c.r; g += c.g; bl += c.b; }
                    if (px.Length > 0) return new[] { r / px.Length / 255f, g / px.Length / 255f, bl / px.Length / 255f };
                }
            }
            catch (Exception) { }                    // a picture that cannot be read back: the plain rock colour below
            return new[] { 0.55f, 0.50f, 0.42f };
        }

        // ---------------------------------------------------------------- building
        public static string Build(WorldDrawLayer_Terrain layer, List<LayerSubMesh> mine, RM_WorldLookTable.Look look)
        {
            var sw = System.Diagnostics.Stopwatch.StartNew();
            if (picturesOf != look.key) { Leave(); picturesOf = look.key; }
            foreach (Material m in mats) if (m != null) UnityEngine.Object.Destroy(m);
            mats.Clear(); snowed.Clear();
            vertices = 0;
            Picture hills = Must(look.key, "Hills"), mountains = Must(look.key, "Mountains");
            Must(look.key, "Ground/RM_Rockland");
            Globe g = ReadGlobe(layer.planetLayer, look);
            var charts = new ChartSet(g);
            List<Triangle> tris = Triangles(g);
            var grounds = new Dictionary<BiomeDef, Ground>();
            for (int i = 0; i < g.n; i++)
                if (!g.sea[i] && !grounds.ContainsKey(g.biome[i])) grounds[g.biome[i]] = GroundOf(g.biome[i], look, hills, mountains);
            shownColour.Clear();
            foreach (KeyValuePair<BiomeDef, Ground> kv in grounds) shownColour[kv.Key] = kv.Value.shown;
            long read = sw.ElapsedMilliseconds;

            var order = grounds.Keys.OrderBy(b => b.defName, StringComparer.Ordinal).ToList();
            var slot = new Dictionary<BiomeDef, int>();
            for (int i = 0; i < order.Count; i++) slot[order[i]] = i;
            RM_WorldLookTable.Node hn = look["hills"], mn = look["mountains"], dn = look["dust"], wn = look["snow"];
            float snowFrom = wn.Num("from"), snowFull = wn.Num("full");
            var hillShare = new float[6]; var mountainShare = new float[6]; var dustShare = new float[6];
            for (int h = 1; h <= 5; h++)
            {
                hillShare[h] = h < 2 ? hn.Num("h1", 0f) : hn.Num("h" + h);
                mountainShare[h] = h < 2 ? 0f : mn.Num("h" + h);
                dustShare[h] = dn.Num(h < 2 ? "flat" : h == 2 ? "small" : "high", 0f);
            }

            // the ground: one material for each set of biomes that meet in a triangle
            var sheets = new Dictionary<long, Sheet>();
            var sets = new Dictionary<long, int[]>();
            Vector4[] high = new Vector4[g.n];
            for (int i = 0; i < g.n; i++) high[i] = new Vector4(hillShare[g.high[i]], mountainShare[g.high[i]], dustShare[g.high[i]],
                g.sea[i] ? 0f : RM_ThinSnow.Cold(g.layer[i].temperature, snowFrom, snowFull));
            foreach (Triangle t in tris)
            {
                int[] set = SetOf(g, slot, t);
                if (set.Length == 0) continue;
                long key = 0;
                foreach (int s in set) key = key * 1000 + s + 1;
                if (!sheets.TryGetValue(key, out Sheet sh))
                {
                    sets[key] = set;
                    sheets[key] = sh = new Sheet(GroundMaterial(g, look, set, order, grounds, hills, mountains), mine);
                }
                if (sh.Full) sh.Close();
                Emit(sh, g, charts, t, i => ShareOf(g, slot, set, i), high, true);
            }
            foreach (Sheet sh in sheets.Values) sh.Close();

            string sea = BuildSea(g, look, charts, tris, mine);
            string forms = BuildCity(g, look, tris, mine) + BuildForms(g, look, grounds, high, hills, mountains, mine) + BuildSummits(g, look, mine);
            string paths = RM_WorldLookPaths.Build(g, mine);
            string paper = BuildPaper(g, look, charts, tris, mine), names = RM_WorldLookNames.Read(g);
            drawnSignature = Signature(layer.planetLayer);
            long bytes = 0; int count = 0;
            foreach (Picture p in pictures.Values) if (p != null) { bytes += p.bytes; count++; }
            lastInfo = "look " + look.key + ": " + tris.Count + " triangles, " + sheets.Count + " sets of " + order.Count + " biomes, " + sea + ", " + forms + ", " + paths + paper + ", " + names
                       + "; " + count + " pictures of " + (bytes / 1048576f).ToString("0.0") + " MB, " + vertices + " vertices, " + mats.Count + " materials; redraw "
                       + sw.ElapsedMilliseconds + " ms, of it " + read + " ms before the meshes";
            return lastInfo;
        }

        /// <summary>The mean colour of the ground of a biome in the look that was drawn last, before its grade. White when no look is drawn.</summary>
        public static Color Shown(BiomeDef b) => b != null && shownColour.TryGetValue(b, out Color c) ? c : Color.white;

        static int[] SetOf(Globe g, Dictionary<BiomeDef, int> slot, Triangle t)
        {
            int a = g.sea[t.a] ? -1 : slot[g.biome[t.a]], b = g.sea[t.b] ? -1 : slot[g.biome[t.b]], c = g.sea[t.c] ? -1 : slot[g.biome[t.c]];
            var o = new List<int>(3);
            if (a >= 0) o.Add(a);
            if (b >= 0 && !o.Contains(b)) o.Add(b);
            if (c >= 0 && !o.Contains(c)) o.Add(c);
            o.Sort();
            return o.ToArray();
        }

        static Vector4 ShareOf(Globe g, Dictionary<BiomeDef, int> slot, int[] set, int tile)
        {
            if (g.sea[tile]) return new Vector4(0f, 0f, 0f, 1f);
            int k = Array.IndexOf(set, slot[g.biome[tile]]);
            return new Vector4(k == 0 ? 1f : 0f, k == 1 ? 1f : 0f, k == 2 ? 1f : 0f, 0f);
        }

        // One triangle: the place on up to three charts, the share of each chart, the share of each biome, the high ground.
        static void Emit(Sheet sh, Globe g, ChartSet charts, Triangle t, Func<int, Vector4> share, Vector4[] high, bool landOnly)
        {
            int ca = charts.of[t.a], cb = charts.of[t.b], cc = charts.of[t.c];
            int bTo = cb == ca ? 0 : 1, cTo = cc == ca ? 0 : cc == cb ? bTo : 2;          // equal charts share one place in the list
            Vector4 sa = share(t.a), sb = share(t.b), sc = share(t.c), ha = high[t.a], hb = high[t.b], hc = high[t.c];
            if (landOnly && (g.sea[t.a] || g.sea[t.b] || g.sea[t.c]))                      // the relief runs up to the coast as the land has it
            {
                Vector4 sum = Vector4.zero; int k = 0;
                if (!g.sea[t.a]) { sum += ha; k++; }
                if (!g.sea[t.b]) { sum += hb; k++; }
                if (!g.sea[t.c]) { sum += hc; k++; }
                sum /= Mathf.Max(1, k);
                if (g.sea[t.a]) ha = sum;
                if (g.sea[t.b]) hb = sum;
                if (g.sea[t.c]) hc = sum;
            }
            int at = sh.v.Count;
            for (int i = 0; i < 3; i++)
            {
                Corner q = i == 0 ? t.x : i == 1 ? t.y : t.z;
                Vector2 A = charts.Place(q.p, ca), B = charts.Place(q.p, cb), C = charts.Place(q.p, cc);
                float w1 = (bTo == 1 ? q.s1 : 0f) + (cTo == 1 ? q.s2 : 0f), w2 = cTo == 2 ? q.s2 : 0f;
                sh.v.Add(q.p * (g.radius + lift));
                sh.a.Add(new Vector4(A.x, A.y, B.x, B.y));
                sh.b.Add(new Vector4(C.x, C.y, w1, w2));
                sh.s.Add(sa * q.s0 + sb * q.s1 + sc * q.s2);
                sh.h.Add(ha * q.s0 + hb * q.s1 + hc * q.s2);
                sh.t.Add(at + i);
            }
        }

        static Material GroundMaterial(Globe g, RM_WorldLookTable.Look look, int[] set, List<BiomeDef> order, Dictionary<BiomeDef, Ground> grounds, Picture hills, Picture mountains)
        {
            Material m = NewMaterial("RM_WorldLookGround", groundQueue);
            RM_WorldLookTable.Node e = look["ground"], r = look["relief"], hn = look["hills"], mn = look["mountains"], f = look["foot"], d = look["dust"], c = look["coast"], w = look["snow"];
            m.SetVector("_Tile", new Vector4(g.tile * g.radius, hn.Num("tiles"), mn.Num("tiles"), e.Num("sharp")));
            m.SetVector("_Edge", new Vector4(e.Num("ragged"), e.Num("bite"), e.Num("crisp"), e.Num("patches")));
            m.SetVector("_Relief", new Vector4(r.Num("heightShare"), r.Num("strength"), r.Num("start"), r.Num("full")));
            m.SetVector("_Slope", new Vector4(r.Num("woodsShade"), hn.Num("bareInWoods"), mn.Num("bareInWoods"), r.Num("crest")));
            m.SetVector("_RockEdge", new Vector4(r.Num("rockBite"), r.Num("rockCrisp"), e.Num("orbitCalm", 0f), e.Num("orbitPatches", 0f)));
            m.SetVector("_Foot", V(f.Colour("colour"), f.Num("strength")));
            m.SetVector("_FootAt", new Vector4(f.Num("far"), f.Num("level"), e.Num("detail"), e.Num("farScale", 1f)));
            m.SetVector("_Dust", V(d.Colour("colour"), d.Num("strength", 0f)));
            m.SetVector("_Beach", V(c.Colour("beach"), c.Num("strength")));
            m.SetVector("_Coast", new Vector4(c.Num("start"), c.Num("ragged"), c.Num("width"), w.Num("flat")));
            m.SetVector("_Snow", V(w.Colour("colour"), RM_BiomesSettings.worldThinSnow));
            snowed.Add(m);
            Grade(m, look);
            m.SetVector("_HillsMean", V(hills.stats.mean, w.Num("cover")));
            m.SetVector("_MountainsMean", V(mountains.stats.mean, w.Num("bare")));
            m.SetTexture("_Hills", hills.tex);
            m.SetTexture("_Mountains", mountains.tex);
            for (int i = 0; i < 3; i++)
            {
                Ground b = grounds[order[set[i < set.Length ? i : 0]]];
                m.SetTexture("_Ground" + i, b.tex);
                m.SetVector("_Mean" + i, b.mean);
                m.SetVector("_Tint" + i, b.tint);
                m.SetVector("_HillTone" + i, b.hillTone);
                m.SetVector("_MountainTone" + i, b.mountainTone);
                m.SetVector("_Kind" + i, b.kind);
            }
            return m;
        }

        // ---------------------------------------------------------------- the sea
        static string BuildSea(Globe g, RM_WorldLookTable.Look look, ChartSet charts, List<Triangle> tris, List<LayerSubMesh> mine)
        {
            RM_WorldLookTable.Node s = look["sea"], c = look["coast"];
            Material m = NewMaterial("RM_WorldLookSea", seaQueue);
            m.SetVector("_Tile", new Vector4(g.tile * g.radius, 0f, 0f, 0f));
            m.SetVector("_Near", V(s.Colour("near"), s.Num("nearCover")));
            m.SetVector("_Deep", V(s.Colour("deep"), s.Num("deepCover")));
            m.SetVector("_Surf", V(s.Colour("surf"), s.Num("surfStrength")));
            m.SetVector("_Lines", V(s.Colour("lines"), s.Num("linesStrength", 0f)));
            m.SetVector("_Glint", V(s.Colour("glint"), s.Num("glintStrength", 0f)));
            m.SetVector("_Shape", new Vector4(s.Num("linesPerTile", 7f), s.Num("swell"), s.Num("reach"), s.Num("waves", 0f)));
            m.SetVector("_Coast", new Vector4(c.Num("start"), c.Num("ragged"), c.Num("width"), 0f));
            Grade(m, look, s);

            RM_WorldSeaLooks.lookSea = m;            // its surf moves where the sea boils

            // steps to the nearest land, then evened out twice so that no ring of hexes shows
            var far = new float[g.n];
            var queue = new Queue<int>();
            for (int i = 0; i < g.n; i++) { far[i] = g.sea[i] ? 99f : 0f; if (!g.sea[i]) queue.Enqueue(i); }
            while (queue.Count > 0)
            {
                int i = queue.Dequeue();
                if (far[i] >= 8f) continue;
                foreach (int b in g.near[i]) if (far[b] > far[i] + 1f) { far[b] = far[i] + 1f; queue.Enqueue(b); }
            }
            for (int i = 0; i < g.n; i++) far[i] = Mathf.Min(far[i], 8f);
            for (int pass = 0; pass < 2; pass++)
            {
                var next = new float[g.n];
                for (int i = 0; i < g.n; i++)
                {
                    if (!g.sea[i]) continue;
                    float sum = far[i] * 2f; foreach (int b in g.near[i]) sum += far[b];
                    next[i] = sum / (g.near[i].Length + 2f);
                }
                far = next;
            }
            float[] deep = s.Colour("deep");
            var high = new Vector4[g.n];
            for (int i = 0; i < g.n; i++)
            {
                float[] w = g.sea[i] && g.biome[i] != null && look.water.TryGetValue(g.biome[i].defName, out float[] own) ? own : deep;
                high[i] = new Vector4(Mathf.Clamp01(Mathf.Max(0f, far[i] - 0.5f) / 6f), w[0], w[1], w[2]);
            }
            for (int i = 0; i < g.n; i++)            // the land tiles at a coast carry the colour of the sea beside them
            {
                if (g.sea[i]) continue;
                Vector4 sum = Vector4.zero; int k = 0;
                foreach (int b in g.near[i]) if (g.sea[b]) { sum += high[b]; k++; }
                if (k > 0) { sum /= k; high[i] = new Vector4(0f, sum.y, sum.z, sum.w); }
            }
            var boils = new float[g.n];
            if (RM_BiomesSettings.worldScaldBoils) for (int i = 0; i < g.n; i++) if (g.sea[i] && RM_WorldSeaLooks.Boils(g.biome[i])) boils[i] = 1f;
            for (int i = 0; i < g.n; i++) if (!g.sea[i]) foreach (int b in g.near[i]) if (g.sea[b] && boils[b] > 0f) boils[i] = 1f;
            var sh = new Sheet(m, mine);
            int n = 0;
            foreach (Triangle t in tris)
            {
                if (!g.sea[t.a] && !g.sea[t.b] && !g.sea[t.c]) continue;
                if (sh.Full) sh.Close();
                Emit(sh, g, charts, t, i => new Vector4(boils[i], 0f, 0f, g.sea[i] ? 1f : 0f), high, false);
                n++;
            }
            sh.Close();
            return n + " sea triangles";
        }

        static string BuildPaper(Globe g, RM_WorldLookTable.Look look, ChartSet charts, List<Triangle> tris, List<LayerSubMesh> mine)
        {
            if (!look.Has("paper")) return "";
            Picture p = Get(look.key, "Paper");
            if (p == null) return ", no paper picture";
            Material m = NewMaterial("RM_WorldLookPaper", paperQueue);
            m.SetTexture("_MainTex", p.tex);
            m.SetVector("_Paper", V(p.stats.mean, look["paper"].Num("tiles")));
            m.color = new Color(1f, 1f, 1f, look["paper"].Num("strength"));
            var none = new Vector4[g.n];
            var sh = new Sheet(m, mine);
            foreach (Triangle t in tris)
            {
                if (sh.Full) sh.Close();
                Emit(sh, g, charts, t, i => Vector4.zero, none, false);
            }
            sh.Close();
            return ", paper";
        }

        // ---------------------------------------------------------------- landforms: one picture for one landmark
        /// <summary>The mean colour of the land of a tile as RM_WorldLookGround.frag.glsl shows it, before its grade: the ground of its biome, the rock of its hills
        /// over that, thin snow over both. A form takes this colour, or it lies on cold rock as a patch of sand.</summary>
        static Color LandAt(Ground b, Vector4 high, RM_WorldLookTable.Look look, Picture hills, Picture mountains)
        {
            RM_WorldLookTable.Node r = look["relief"], w = look["snow"];
            Color c = b.shown;
            float slab = 0f;
            for (int k = 0; k < 2; k++)
            {
                float amount = k == 0 ? high.x : high.y, bare = look[k == 0 ? "hills" : "mountains"].Num("bareInWoods");
                float[] mean = (k == 0 ? hills : mountains).stats.mean;
                Vector4 tone = k == 0 ? b.hillTone : b.mountainTone;
                float al = Step(r.Num("start"), r.Num("full"), amount) * r.Num("strength") * Step(0.40f, 0.72f, amount) * (1f - b.kind.y * (1f - bare * Step(0.75f, 1.15f, amount * 0.85f)));
                c = Color.Lerp(c, new Color(mean[0] * tone.x, mean[1] * tone.y, mean[2] * tone.z), al);
                slab = Mathf.Lerp(slab, 1f, al);
            }
            if (high.w <= 0f || RM_BiomesSettings.worldThinSnow <= 0f) return c;
            float where = Step(w.Num("bare") - 0.3f, w.Num("bare") + 0.3f, 0.5f + 0.45f * (Mathf.Sqrt(high.w) - 1f) + 0.16f * (RM_BiomesSettings.worldThinSnow - 1f));
            float[] snow = w.Colour("colour");
            return Color.Lerp(c, new Color(snow[0], snow[1], snow[2]), Mathf.Lerp(0.5f * w.Num("flat"), 0.25f, slab) * where * w.Num("cover") * RM_BiomesSettings.worldThinSnow);
        }

        static float Step(float from, float to, float x) => Mathf.SmoothStep(0f, 1f, Mathf.InverseLerp(from, to, x));

        static string BuildForms(Globe g, RM_WorldLookTable.Look look, Dictionary<BiomeDef, Ground> grounds, Vector4[] high, Picture hills, Picture mountains, List<LayerSubMesh> mine)
        {
            if (Find.World?.landmarks?.landmarks == null) return "no landmarks";
            RM_WorldLookTable.Node f = look["landforms"];
            float size = f.Num("size"), strength = f.Num("strength"), blend = f.Num("blend"), land = f.Num("land"), tint = f.Num("tint");
            int grid = Table.grid, n = 0, without = 0, signs = 0;
            var sheets = new Dictionary<string, Sheet>();
            foreach (KeyValuePair<PlanetTile, Landmark> kv in RM_KnownPlaces.ShownAll(Find.World.landmarks))
            {
                if (kv.Key.Layer != g.layer || kv.Value?.def == null) continue;
                if (RM_KnownPlaces.Marks(kv.Value.def) && RM_PlaceSigns.Paints(kv.Key)) { signs++; continue; }      // its painted sign lies there
                int t = kv.Key.tileId;
                if (!Table.forms.TryGetValue(kv.Value.def.defName, out List<RM_WorldLookTable.Form> list)) { without++; continue; }
                RM_WorldLookTable.Form form = list[t % list.Count];
                if (form.land && (g.at[t] - (Vector3)mountAt).sqrMagnitude < mountAt.w * mountAt.w) continue;      // no crater in the side of the great mount
                if (g.sea[t] && !form.coast) continue;           // an island or a dune field in open water has no ground to lie on
                Picture p = Get(look.key, "Landforms/" + form.sheet, grid);
                if (p == null) { without++; continue; }
                if (!sheets.TryGetValue(form.sheet, out Sheet sh))
                {
                    Material m = NewMaterial("RM_WorldLookLandform", formQueue);
                    m.SetTexture("_MainTex", p.tex);
                    m.SetVector("_Cut", new Vector4(f.Num("cutFrom") / 255f, f.Num("cutTo") / 255f, f.Num("gain"), g.tile * g.radius));
                    Grade(m, look);
                    sheets[form.sheet] = sh = new Sheet(m, mine);
                }
                if (sh.Full) sh.Close();
                Vector3 up = g.at[t], e1, e2;
                g.Frame(up, out e1, out e2);
                e2 = -e2;                                        // the top row of a sheet stands at v = 0: v runs south
                float turn = (RM_RiverGraph.LinkHash(t, 900001) - 0.5f) * 0.2f;       // it stands upright, with a tilt of 6 degrees at most
                float big = form.ownColour ? Mathf.Lerp(0.70f, 1.05f, RM_RiverGraph.LinkHash(t, 900003)) : Mathf.Lerp(0.85f, 1.15f, RM_RiverGraph.LinkHash(t, 900003));
                Vector3 mid = up + (e1 * (RM_RiverGraph.LinkHash(t, 900004) - 0.5f) + e2 * (RM_RiverGraph.LinkHash(t, 900005) - 0.5f)) * (0.2f * g.tile);
                Vector3 toSea = Vector3.zero;
                if (form.coast) foreach (int b in g.near[t]) if (g.sea[b] != g.sea[t]) toSea += g.sea[t] ? g.at[t] - g.at[b] : g.at[b] - g.at[t];
                toSea -= Vector3.Dot(toSea, up) * up;
                if (toSea.sqrMagnitude > 1e-9f)                  // its bottom edge looks to the sea
                {
                    e2 = toSea.normalized;
                    Vector3 side = Vector3.Cross(e2, up);
                    e1 = Vector3.Dot(side, e1) >= 0f ? side : -side;
                    mid = up; big = 1.15f;
                }
                else
                {
                    float cs = Mathf.Cos(turn), sn = Mathf.Sin(turn);
                    Vector3 a1 = e1 * cs + e2 * sn;
                    e2 = e2 * cs - e1 * sn; e1 = a1;
                }
                float half = g.tile * size * big * 0.5f, inset = 0.01f;
                int cx = form.cell % grid, cy = form.cell / grid;
                Color ground = !g.sea[t] ? LandAt(grounds[g.biome[t]], high[t], look, hills, mountains) : new Color(0.5f, 0.5f, 0.45f);
                int at = sh.v.Count;
                for (int k = 0; k < 4; k++)
                {
                    float sx = k == 0 || k == 3 ? -1f : 1f, sy = k < 2 ? -1f : 1f;
                    float u = (sx + 1f) * 0.5f, v = (sy + 1f) * 0.5f;
                    sh.v.Add((mid + (e1 * sx + e2 * sy) * half) * (g.radius + formLift));
                    sh.c.Add(ground);
                    sh.a.Add(new Vector4((cx + Mathf.Lerp(inset, 1f - inset, u)) / grid, (cy + Mathf.Lerp(inset, 1f - inset, v)) / grid, p.stats.cellLight[form.cell], strength));
                    sh.b.Add(new Vector4(form.ownColour ? 0f : form.land ? land : blend, form.ownColour ? 0f : tint, 0f, 0f));
                }
                sh.t.Add(at); sh.t.Add(at + 1); sh.t.Add(at + 2); sh.t.Add(at); sh.t.Add(at + 2); sh.t.Add(at + 3);
                n++;
            }
            foreach (Sheet sh in sheets.Values) sh.Close();
            return n + " landforms and " + signs + " left to the signs of marked places" + (without > 0 ? " and " + without + " without a picture" : "");
        }

        // ---------------------------------------------------------------- the one city that covers a land
        // The land of <city biome> is one city, laid out as a wheel. Its ground picture shows streets and says nothing from afar, so from orbit the plan of the whole city
        // lies over that ground: `size` tiles from side to side, round the hub, inside the border of its biome and nowhere else. Near by the plan fades and the streets
        // show; the great mount in the middle, `mount` tiles wide, is a picture of its own and stays at every height. Both keep their size on the planet.
        static Vector4 mountAt;                      // the way to the middle of the great mount, w = how far its foot reaches on a planet of radius 1; 0 = there is none

        static string BuildCity(Globe g, RM_WorldLookTable.Look look, List<Triangle> tris, List<LayerSubMesh> mine)
        {
            mountAt = Vector4.zero;
            if (!look.Has("city")) return "";
            RM_WorldLookTable.Node f = look["city"];
            string def = f.Text("biome");
            var city = new bool[g.n];
            for (int i = 0; i < g.n; i++) city[i] = g.biome[i]?.defName == def;
            int hub = RM_WheelHub.Find(g.near, city, out int[] depth);
            if (hub < 0) return "no city, ";
            Picture plan = Get(look.key, "City"), mount = Get(look.key, "CityMount");
            if (plan == null || mount == null) return "a city without a picture, ";
            float size = f.Num("size"), wide = f.Num("mount"), strength = f.Num("strength");
            Material m = NewMaterial("RM_WorldLookCity", cityQueue);
            m.SetTexture("_MainTex", plan.tex);
            m.SetTexture("_Mount", mount.tex);
            m.SetVector("_Edge", new Vector4(f.Num("edge"), f.Num("edgeWidth"), f.Num("edgeRagged"), f.Num("gain")));
            m.SetVector("_Dust", V(f.Colour("dust"), f.Num("drift")));
            m.SetVector("_Far", new Vector4(g.tile * g.radius, f.Num("nearGone"), f.Num("farWhole"), size / wide));
            Grade(m, look);
            // the share of the city at each tile, smoothed over its neighbours: the border runs round the corners of the hexes
            float Share(int t)
            {
                float s = 0f;
                foreach (int o in g.near[t]) if (depth[o] > 0) s += 1f;
                return 0.5f * (depth[t] > 0 ? 1f : 0f) + 0.5f * s / Mathf.Max(1, g.near[t].Length);
            }
            g.Frame(g.at[hub], out Vector3 east, out Vector3 north);
            mountAt = new Vector4(g.at[hub].x, g.at[hub].y, g.at[hub].z, (0.25f * wide + 0.5f) * g.tile);      // the foot is half as wide as the picture (the rest is its shadow), and a form reaches half a tile
            var sh = new Sheet(m, mine);
            foreach (Triangle t in tris)
            {
                float a = Share(t.a), b = Share(t.b), c = Share(t.c);
                if (a + b + c <= 0f) continue;
                if (sh.Full) sh.Close();
                for (int i = 0; i < 3; i++)
                {
                    Corner q = i == 0 ? t.x : i == 1 ? t.y : t.z;
                    // the place on the plan: the way and the distance from the hub, so that rings stay round on the round ground
                    float e = Vector3.Dot(q.p, east), n = Vector3.Dot(q.p, north), flat = Mathf.Sqrt(e * e + n * n);
                    float far = flat < 1e-6f ? 1f : Mathf.Atan2(flat, Vector3.Dot(q.p, g.at[hub])) / flat;
                    sh.t.Add(sh.v.Count);
                    sh.v.Add(q.p * (g.radius + formLift));
                    sh.c.Add(Color.white);
                    sh.a.Add(new Vector4(0.5f + e * far / (g.tile * size), 0.5f - n * far / (g.tile * size), a * q.s0 + b * q.s1 + c * q.s2, strength));   // the top row of a picture stands at v = 0
                    sh.b.Add(Vector4.zero);
                }
            }
            sh.Close();
            return "a city round tile " + hub + ", ";
        }

        // ---------------------------------------------------------------- the one tallest mountain
        // A tile at least <summit from> metres high is no range among ranges: it carries one great mountain, with a shadow that shows its height.
        // Unlike a landform it does not fade out from orbit. atX, atY: the place of the tile on the picture, from its left and its top edge.
        // It keeps its place and its size on the planet at every height of the camera. It bends with the planet.
        const int SummitCells = 8;                   // a net: one flat square would sink under the round ground

        static readonly List<Vector4> summitAt = new List<Vector4>();          // the way to the middle of each great mountain, w = how far its slopes reach on a planet of radius 1
        static readonly Color SummitRock = new Color(0.17f, 0.15f, 0.16f);     // its black slopes

        /// <summary>The colour of the ground that is seen at a place: that of its biome, or the black slope of the great mountain that is painted over it.</summary>
        public static Color Shown(BiomeDef b, Vector3 at)
        {
            foreach (Vector4 s in summitAt) if ((at.normalized - (Vector3)s).sqrMagnitude < s.w * s.w) return SummitRock;
            return Shown(b);
        }

        static string BuildSummits(Globe g, RM_WorldLookTable.Look look, List<LayerSubMesh> mine)
        {
            summitAt.Clear();
            if (!look.Has("summit")) return "";
            RM_WorldLookTable.Node f = look["summit"];
            float from = f.Num("from"), size = f.Num("size") * g.tile, strength = f.Num("strength"), atX = f.Num("atX"), atY = f.Num("atY");
            var tops = new List<int>();
            for (int i = 0; i < g.n; i++) if (!g.sea[i] && g.layer[i].elevation >= from) tops.Add(i);
            if (tops.Count == 0) return ", no summit";
            Picture p = Get(look.key, "Summit");
            if (p == null) return ", " + tops.Count + " summits without a picture";
            Material m = NewMaterial("RM_WorldLookLandform", summitQueue);
            m.SetTexture("_MainTex", p.tex);
            m.SetVector("_Cut", new Vector4(0f, 1f, f.Num("gain"), 0f));       // w = 0: seen from any height
            Grade(m, look);
            var sh = new Sheet(m, mine);
            foreach (int t in tops)
            {
                g.Frame(g.at[t], out Vector3 east, out Vector3 north);
                Vector3 middle = (g.at[t] + (east * (0.5f - atX) + north * (atY - 0.5f)) * size).normalized;
                summitAt.Add(new Vector4(middle.x, middle.y, middle.z, 0.36f * size));
                int at = sh.v.Count;
                for (int y = 0; y <= SummitCells; y++) for (int x = 0; x <= SummitCells; x++)
                {
                    float u = Mathf.Lerp(0.003f, 0.997f, x / (float)SummitCells), v = Mathf.Lerp(0.003f, 0.997f, y / (float)SummitCells);   // the top row of a picture stands at v = 0
                    sh.v.Add((g.at[t] + (east * (u - atX) + north * (atY - v)) * size).normalized * (g.radius + summitLift));
                    sh.c.Add(Color.white);
                    sh.a.Add(new Vector4(u, v, 0.5f, strength));
                    sh.b.Add(Vector4.zero);          // it keeps its own colours
                    if (x == SummitCells || y == SummitCells) continue;
                    int c = at + y * (SummitCells + 1) + x, d = c + SummitCells + 1;
                    sh.t.Add(c); sh.t.Add(c + 1); sh.t.Add(d + 1); sh.t.Add(c); sh.t.Add(d + 1); sh.t.Add(d);
                }
            }
            sh.Close();
            return ", " + tops.Count + (tops.Count == 1 ? " summit" : " summits");
        }

        /// <summary>True when the chosen look has its own picture for this landmark: the drawn icon of the game stands down.</summary>
        static bool Draws(LandmarkDef d) => Table.forms.ContainsKey(d.defName);

        // ---------------------------------------------------------------- the layers of the game that stand down
        static readonly FieldInfo SubMeshesField = AccessTools.Field(typeof(WorldDrawLayerBase), "subMeshes");

        public static void Patch(Harmony h)
        {
            foreach (Type t in new[] { typeof(WorldDrawLayer_Hills), typeof(WorldDrawLayer_Roads), typeof(WorldDrawLayer_Rivers), typeof(WorldDrawLayer_Landmarks) })
                h.Patch(AccessTools.Method(t, "Regenerate"), postfix: new HarmonyMethod(typeof(RM_WorldLooks), nameof(StandDownPostfix)) { priority = Priority.Last });
            h.Patch(AccessTools.Method(typeof(WorldDrawLayer_Landmarks), "DrawStandard"), prefix: new HarmonyMethod(typeof(RM_WorldLooks), nameof(DrawStandardPrefix)));
        }

        // Landmarks share icons: the game draws all that have the same icon in one mesh. So the icon is left out for each landmark that has a form of its own,
        // and not for a mesh: with one landmark without a form among them, the old icon lay under every painted chasm (the user, 2026-12-31: "cartoonish black/white blocks").
        static bool DrawStandardPrefix(Landmark landmark, WorldDrawLayer_Landmarks __instance)
        {
            PlanetLayer on = __instance.planetLayer;
            return on == null || !on.IsRootSurface || landmark?.def == null || Chosen() == null || !Draws(landmark.def);
        }

        static void StandDownPostfix(ref IEnumerable __result, WorldDrawLayer __instance)
        {
            __result = StandDown(__result, __instance);
        }

        // The layer builds as always, so that every other mod finds what it expects; then its meshes are not drawn.
        static IEnumerable StandDown(IEnumerable inner, WorldDrawLayer layer)
        {
            foreach (object o in inner) yield return o;
            if (layer.planetLayer == null || !layer.planetLayer.IsRootSurface || Chosen() == null) yield break;
            if (!(layer is WorldDrawLayer_Landmarks))                 // DrawStandardPrefix chooses among the landmarks one by one
                foreach (LayerSubMesh sm in (List<LayerSubMesh>)SubMeshesField.GetValue(layer)) sm.finalized = false;
            // a road, a river or a landmark that came or went while the game runs: our own meshes are old
            if (picturesOf != null && !(layer is WorldDrawLayer_Hills) && Signature(layer.planetLayer) != drawnSignature)
                Find.World.renderer.SetDirty<WorldDrawLayer_Terrain>(layer.planetLayer);
        }

        /// <summary>For the bridge: how many landmarks of the planet lie under an icon of the game, those that have a form of the chosen look too, and the kinds of
        /// landmark that have no form. Read from the meshes that are drawn, so it says what shows and not what was meant.</summary>
        public static string IconsLeft()
        {
            var layer = Find.World.renderer.AllDrawLayers.OfType<WorldDrawLayer_Landmarks>().FirstOrDefault(l => l.planetLayer != null && l.planetLayer.IsRootSurface);
            if (layer == null) return "no landmark layer";
            var at = new HashSet<Vector3Int>();
            Vector3Int Cell(Vector3 p) { p = p.normalized * 4000f; return new Vector3Int(Mathf.RoundToInt(p.x), Mathf.RoundToInt(p.y), Mathf.RoundToInt(p.z)); }
            foreach (LayerSubMesh sm in (List<LayerSubMesh>)SubMeshesField.GetValue(layer))
                for (int q = 0; sm.finalized && q + 3 < sm.verts.Count; q += 4) at.Add(Cell(sm.verts[q] + sm.verts[q + 1] + sm.verts[q + 2] + sm.verts[q + 3]));
            int left = 0, twice = 0;
            var kinds = new HashSet<string>();
            WorldLandmarks all = Find.World.landmarks;
            foreach (KeyValuePair<PlanetTile, Landmark> kv in RM_KnownPlaces.ShownAll(all))
            {
                if (kv.Key.Layer != layer.planetLayer || kv.Value?.def == null) continue;
                Vector3Int c = Cell(layer.planetLayer.GetTileCenter(kv.Key));
                bool here = false;
                for (int x = -1; x < 2; x++) for (int y = -1; y < 2; y++) for (int z = -1; z < 2; z++) here |= at.Contains(c + new Vector3Int(x, y, z));
                if (!here) continue;
                left++;
                if (Draws(kv.Value.def)) twice++; else kinds.Add(kv.Value.def.defName);
            }
            return "icons=" + left + " under_a_form=" + twice + " of kinds without a form: " + string.Join(",", kinds.OrderBy(k => k)) + " | loaded kinds without a form: "
                + string.Join(",", DefDatabase<LandmarkDef>.AllDefsListForReading.Where(d => !Draws(d)).Select(d => d.defName + (d.drawType == LandmarkDef.LandmarkDrawType.Standard ? "" : "(mask)")));
        }

        /// <summary>One number for every road, river and landmark of the planet.</summary>
        static long Signature(PlanetLayer pl)
        {
            long s = 17;
            unchecked
            {
                for (int i = 0; i < pl.TilesCount; i++)
                {
                    if (!(pl[i] is SurfaceTile t)) continue;
                    if (t.potentialRoads != null) foreach (SurfaceTile.RoadLink r in t.potentialRoads) s += (i * 31L + r.neighbor.tileId) * 2654435761L ^ (r.road?.shortHash ?? 0);
                    if (t.potentialRivers != null) foreach (SurfaceTile.RiverLink r in t.potentialRivers) s += (i * 37L + r.neighbor.tileId) * 3266489917L ^ (r.river?.shortHash ?? 0);
                }
                if (Find.World?.landmarks?.landmarks != null)
                    foreach (KeyValuePair<PlanetTile, Landmark> kv in Find.World.landmarks.landmarks)
                        if (kv.Value?.def != null) s += (kv.Key.tileId + 1L) * 668265263L ^ kv.Value.def.shortHash;
            }
            return s;
        }

        // ---------------------------------------------------------------- bridge helpers (jawa/static_call)
        /// <summary>The Mod Settings choice: "Today", "Orbit", "LowSun", "Relief" or "Chart". The planet redraws.</summary>
        public static string Choose(string key)
        {
            if (key != Today && Table.Find(key) == null) return "no look " + key + " (Today, " + string.Join(", ", Table.looks.Select(l => l.key)) + ")";
            RM_BiomesSettings.worldMapLook = key;
            failed = null;
            RM_BiomesMod.Instance?.WriteSettings();
            return "look " + key + "; the planet redraws";
        }

        /// <summary>Reads looks.xml again, and the pictures too when asked ("true"); the planet redraws.</summary>
        public static string Reload(string picturesToo)
        {
            table = null; failed = null;
            if (bool.Parse(picturesToo)) Leave();
            if (Current.ProgramState == ProgramState.Playing) Find.World?.renderer?.SetAllLayersDirty();
            return Table.looks.Count + " looks read";
        }

        public static string Info()
        {
            bool busy = LongEventHandler.AnyEventNowOrWaiting || Current.ProgramState == ProgramState.Playing && Find.World?.renderer != null
                        && Find.World.renderer.AllDrawLayers.Any(l => l.Dirty && l.Visible);
            var sb = new StringBuilder("busy=" + busy + " chosen=" + RM_BiomesSettings.worldMapLook + " drawn=" + (Chosen()?.key ?? Today) + " loaded=" + (picturesOf ?? "none"));
            long bytes = 0; int n = 0;
            foreach (KeyValuePair<string, Picture> kv in pictures) if (kv.Value != null) { n++; bytes += kv.Value.bytes; }
            return sb.Append(" pictures=").Append(n).Append(" bytes=").Append(bytes).Append(" materials=").Append(mats.Count).Append(" snow=")
                .Append(RM_BiomesSettings.worldThinSnow.ToString(System.Globalization.CultureInfo.InvariantCulture)).Append(" | ").Append(lastInfo).ToString();
        }
    }
}
