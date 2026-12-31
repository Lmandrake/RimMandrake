using System;
using System.Collections;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Reflection;
using System.Xml;
using HarmonyLib;
using RimWorld;
using RimWorld.IO;
using RimWorld.Planet;
using UnityEngine;
using Verse;
using K = RimMandrake.Biomes.RM_WorldNamesKernel;

namespace RimMandrake.Biomes
{
    // The names of lands and seas on the world map, set as a map maker sets them: letters of our own sheet (WorldNames/letters.dds),
    // each name along a bow through its land (WorldNames/names.xml), sized to the land and never taller than a small share of the
    // screen, dark ink on lit ground and light ink in the dark, a sea in italic. A name leaves the place of a settlement free and is
    // gone from orbit. The game's own names (white, three tenths strong, each about ten tiles tall) are not drawn while this is on.
    // The names themselves are the regions of the save (WorldFeatures): a region with no row in names.xml gets a plain level line.
    // The rules are RM_WorldNamesKernel.cs; the page is design/specs/2026-12-31-world-region-names/boundary.md.
    [StaticConstructorOnStartup]   // it holds a Material: the game asks for this of such a type
    public static class RM_WorldNames
    {
        public static int queue = 3548;               // over the paper of a look (3546), under the marks of the game (3550) and the seals (3611)
        public static float lift = 0.055f;            // over the ground of a town (0.05), under the living effects (0.06)
        public static float strength = 0.86f;
        public static float lightGlow = 0.32f, darkGlow = 0.42f;       // the glow round dark ink, and round light ink
        public static float plainHeight = 1.1f, plainGap = 0.38f;      // a region with no row: tile widths, letter heights
        public static string state = "not asked yet";
        public static float frameMs;
        public static float layMs = -1f;              // the last frame that laid the letters again, not smoothed; under 0: none yet
        static bool laid;
        static bool failed;

        static readonly Color DarkInk = Rgb(46, 30, 18), DarkSea = Rgb(20, 52, 62), LightInk = Rgb(226, 212, 180), LightSea = Rgb(178, 200, 216);
        static readonly Color LightGlow = Rgb(250, 243, 224), DarkGlow = Rgb(22, 16, 12);
        static Color Rgb(int r, int g, int b) => new Color(r / 255f, g / 255f, b / 255f, 1f);

        sealed class Letter { public float w; public bool drawn; public Vector4 cell, uv; }
        sealed class Row { public string kind; public int tier; public float height; public bool light; public double[][] line; }
        sealed class Name
        {
            public WorldFeature f; public Row row; public K.Bow bow; public Letter[] letters; public float[] sizes; public double[] widths;
            public Vector3 mid; public float half; public readonly List<double[]> near = new List<double[]>(); public double[][] marks = new double[0][];
        }

        static Dictionary<string, Dictionary<char, Letter>> faces;
        static Dictionary<string, Row> rows;
        static readonly List<Name> names = new List<Name>();
        static Material mat;
        static Mesh mesh;
        static WorldFeatures followedOf;
        static long followed = -1, marked = -1;
        static Vector4 drawnFor; static Vector3 drawnFrom; static int drawnLetters, drawnInk;
        static readonly List<Vector3> V = new List<Vector3>();
        static readonly List<Color> C = new List<Color>();
        static readonly List<Vector4> A = new List<Vector4>(), B = new List<Vector4>();
        static readonly List<int> T = new List<int>();
        static readonly double[] place = new double[3], along = new double[3], up = new double[3], eye = new double[3];
        static FieldInfo textsField, createdField;

        public static bool On => RM_BiomesSettings.worldNames && !failed && (VersionControl.CurrentMajor > 1 || VersionControl.CurrentMinor >= 7);
        public static string Folder => Path.Combine(RM_BiomesMod.Instance.Content.RootDir, "WorldNames");

        public static void Patch(Harmony h)
        {
            textsField = AccessTools.Field(typeof(WorldFeatures), "texts");
            createdField = AccessTools.Field(typeof(WorldFeatures), "textsCreated");
            h.Patch(AccessTools.Method(typeof(WorldRenderer), nameof(WorldRenderer.DrawWorldLayers)), postfix: new HarmonyMethod(typeof(RM_WorldNames), nameof(DrawPostfix)));
            h.Patch(AccessTools.Method(typeof(WorldFeatures), nameof(WorldFeatures.UpdateFeatures)), prefix: new HarmonyMethod(typeof(RM_WorldNames), nameof(GameNamesPrefix)));
        }

        /// <summary>What the names do now, for a test: how many names and letters are drawn, how many names of the game show, and why none.</summary>
        public static string Report()
        {
            int game = -1;                                             // -1: the game has made no names of its own yet
            WorldFeatures wf = Find.World == null ? null : Find.WorldFeatures;
            if (wf != null && createdField != null && textsField != null && (bool)createdField.GetValue(createdField.IsStatic ? null : wf)
                && textsField.GetValue(textsField.IsStatic ? null : wf) is IList texts)
            {
                game = 0;
                foreach (WorldFeatureTextMesh t in texts) if (t != null && t.Active) game++;
            }
            return "on=" + On + " names=" + names.Count + " letters=" + drawnLetters + " game=" + game + " ms=" + frameMs.ToString("0.000", CultureInfo.InvariantCulture)
                + " lay=" + layMs.ToString("0.000", CultureInfo.InvariantCulture)
                + " for=" + drawnFor.ToString("0.###") + " | " + state;
        }

        /// <summary>"on" with "true" or "false", "size" with a number: the two rows of Mod Settings, for a test. Not saved until the settings are written.</summary>
        public static string Switch(string what, string value)
        {
            if (what == "on") RM_BiomesSettings.worldNames = bool.Parse(value);
            else if (what == "size") RM_BiomesSettings.worldNamesSize = float.Parse(value, CultureInfo.InvariantCulture);
            else return "no switch " + what;
            return Report();
        }

        // While our names are on, the game writes none of its own. Switched off, the game takes its names up again by itself.
        static bool GameNamesPrefix(WorldFeatures __instance)
        {
            if (!On) return true;
            try
            {
                if (createdField != null && textsField != null && (bool)createdField.GetValue(createdField.IsStatic ? null : __instance)
                    && textsField.GetValue(textsField.IsStatic ? null : __instance) is IList texts)
                    foreach (WorldFeatureTextMesh t in texts) if (t != null && t.Active) t.SetActive(false);
            }
            catch (Exception e) { Fail("the names of the game cannot be put away", e); return true; }
            return false;
        }

        static void Fail(string what, Exception e)
        {
            failed = true;                                             // the names of the game come back
            state = "failed: " + what + ": " + e;
            Log.ErrorOnce(RM_BiomesMod.LogPrefix + what + ", the game's own names stay: " + e, 0x524D574E);
        }

        static void DrawPostfix()
        {
            if (!On || WorldRendererUtility.WorldBackgroundNow || Find.World == null || !Find.PlaySettings.showWorldFeatures) return;
            long start = System.Diagnostics.Stopwatch.GetTimestamp();
            laid = false;
            try { Draw(); }
            catch (Exception e) { Fail("the names of lands and seas cannot be drawn", e); }
            float ms = (System.Diagnostics.Stopwatch.GetTimestamp() - start) * 1000f / System.Diagnostics.Stopwatch.Frequency;
            if (laid) layMs = ms;
            frameMs = Mathf.Lerp(frameMs, ms, 0.05f);
        }

        // ---------------------------------------------------------------- the files
        static float F(string s) => float.Parse(s, CultureInfo.InvariantCulture);
        static Vector4 Four(string s) { string[] c = s.Split(','); return new Vector4(F(c[0]), F(c[1]), F(c[2]), F(c[3])); }

        static void Ready()
        {
            if (mat != null) return;
            Shader sh = RM_WorldSeaLooks.Ours("RM_WorldNames") ?? throw new InvalidOperationException("no shader RM_WorldNames");
            var doc = new XmlDocument();
            doc.Load(Path.Combine(Folder, "letters.xml"));
            var fs = new Dictionary<string, Dictionary<char, Letter>>();
            foreach (XmlElement face in doc.DocumentElement.SelectNodes("face"))
            {
                var ls = fs[face.GetAttribute("name")] = new Dictionary<char, Letter>();
                foreach (XmlElement l in face.SelectNodes("l"))
                {
                    var x = new Letter { w = F(l.GetAttribute("w")), drawn = l.HasAttribute("uv") };
                    if (x.drawn)
                    {
                        x.cell = Four(l.GetAttribute("cell"));
                        Vector4 uv = Four(l.GetAttribute("uv"));          // left, top, right, bottom, with the top row of the picture at 0
                        x.uv = new Vector4(uv.x, 1f - uv.y, uv.z, 1f - uv.w);      // the game puts the top row of a DDS at v = 1 (seen in the game, 2026-12-31)
                    }
                    ls[(char)int.Parse(l.GetAttribute("c").Substring(2), NumberStyles.HexNumber)] = x;
                }
            }
            if (!fs.ContainsKey("roman") || !fs.ContainsKey("italic")) throw new InvalidDataException("letters.xml has no face roman or no face italic");
            var rs = new Dictionary<string, Row>();
            doc = new XmlDocument();
            doc.Load(Path.Combine(Folder, "names.xml"));
            foreach (XmlElement n in doc.DocumentElement.SelectNodes("name"))
                rs[n.GetAttribute("text")] = new Row
                {
                    kind = n.GetAttribute("kind"), tier = int.Parse(n.GetAttribute("tier")), height = F(n.GetAttribute("height")), light = n.GetAttribute("ink") == "light",
                    line = n.GetAttribute("line").Split(' ').Select(p => p.Split(',').Select(c => double.Parse(c, CultureInfo.InvariantCulture)).ToArray()).ToArray()
                };
            string path = Path.Combine(Folder, "letters.dds");
            VirtualFile vf = AbstractFilesystem.GetDirectory(Folder).GetFiles("letters.dds", SearchOption.TopDirectoryOnly).FirstOrDefault();
            Texture2D tex = vf == null ? null : ModContentLoader<Texture2D>.LoadItem(vf)?.contentItem;
            if (tex == null || tex == BaseContent.BadTex) throw new InvalidDataException("no sheet of letters at " + path);
            tex.name = "RM_WorldNames/letters";
            tex.filterMode = FilterMode.Trilinear;
            tex.anisoLevel = 4;                                        // a name near the edge of the globe is seen at a flat angle
            tex.wrapMode = TextureWrapMode.Clamp;
            mesh = new Mesh();
            mesh.MarkDynamic();
            faces = fs; rows = rs;
            mat = new Material(sh) { renderQueue = queue, color = Color.white, mainTexture = tex };
            state = rs.Count + " names with a line, a sheet of " + tex.width + "x" + tex.height + " with " + tex.mipmapCount + " sizes";
        }

        // ---------------------------------------------------------------- which names there are
        static void Follow(PlanetLayer pl)
        {
            WorldFeatures wf = Find.WorldFeatures;
            List<WorldFeature> fs = wf?.features ?? new List<WorldFeature>();
            long now = 17;
            for (int i = 0; i < fs.Count; i++) unchecked { now = (now * 31 + (fs[i].name?.GetHashCode() ?? 0)) * 31 + fs[i].uniqueID; }
            if (now == followed && followedOf == wf) return;
            followed = now; followedOf = wf; marked = -1; drawnFor = Vector4.zero;
            names.Clear();
            int plain = 0;
            foreach (WorldFeature f in fs)
            {
                if (f.name.NullOrEmpty() || (f.layer != null && f.layer != pl)) continue;
                if (!rows.TryGetValue(f.name, out Row row)) { row = Plain(f, pl); plain++; }
                bool sea = row.kind == "sea";
                Dictionary<char, Letter> face = faces[sea ? "italic" : "roman"];
                var n = new Name { f = f, row = row, bow = new K.Bow(row.line[0], row.line[1], row.line[2]) };
                var ls = new List<Letter>(); var ss = new List<float>();
                foreach (char c0 in f.name)
                {
                    char c = sea ? c0 : char.ToUpperInvariant(c0);
                    if (!face.TryGetValue(c, out Letter l) && !face.TryGetValue(char.ToUpperInvariant(c0), out l)) continue;      // a letter that the sheet does not hold is left out
                    ls.Add(l);
                    ss.Add(sea || char.IsUpper(c0) || !char.IsLetter(c0) ? 1f : (float)K.SmallCapital);
                }
                if (ls.Count == 0) continue;
                n.letters = ls.ToArray(); n.sizes = ss.ToArray();
                n.widths = new double[ls.Count];
                for (int i = 0; i < ls.Count; i++) n.widths[i] = ls[i].w * ss[i];
                n.bow.At(n.bow.Length / 2.0, place, along, up);
                n.mid = new Vector3((float)place[0], (float)place[1], (float)place[2]);
                n.half = (float)(n.bow.Length / 2.0);
                names.Add(n);
            }
            state = names.Count + " names of the save, " + plain + " of them with no row in names.xml";
        }

        // A region that names.xml does not know (another planet, a name given by hand): a level line through its middle.
        static Row Plain(WorldFeature f, PlanetLayer pl)
        {
            Vector3 c = (f.drawCenter - pl.Origin).normalized;
            Vector3 east = Vector3.Cross(c, Vector3.up);
            east = east.sqrMagnitude < 1e-6f ? Vector3.right : east.normalized;
            float tiles = f.name.Length * (0.85f + plainGap) * plainHeight;
            float a = tiles * pl.AverageTileSize / pl.Radius / 2f;
            Vector3 p0 = c * Mathf.Cos(a) - east * Mathf.Sin(a), p2 = c * Mathf.Cos(a) + east * Mathf.Sin(a);
            bool dark = Vector3.Dot(c, GenCelestial.CurSunPositionInWorldSpace().normalized) < 0.07f;
            return new Row { kind = "land", tier = 2, height = plainHeight, light = dark, line = new[] { D(p0), D(c), D(p2) } };
        }
        static double[] D(Vector3 v) => new double[] { v.x, v.y, v.z };

        // The settlements and the other marks of the map near each name: a letter gives way to them.
        static void Marks(PlanetLayer pl)
        {
            List<WorldObject> all = Find.WorldObjects.AllWorldObjects;
            long now = all.Count;
            for (int i = 0; i < all.Count; i++) unchecked { now = now * 31 + all[i].ID * 7 + all[i].Tile.tileId; }
            if (now == marked) return;
            marked = now; drawnFor = Vector4.zero;
            float tile = pl.AverageTileSize / pl.Radius;
            foreach (Name n in names) n.near.Clear();
            foreach (WorldObject o in all)
            {
                if (o.Tile.Layer != pl) continue;
                Vector3 at = (o.DrawPos - pl.Origin).normalized;
                foreach (Name n in names)
                    if (Vector3.Dot(at, n.mid) > Mathf.Cos(Mathf.Min(3f, n.half + 4f * tile))) n.near.Add(D(at));
            }
            foreach (Name n in names) n.marks = n.near.ToArray();
        }

        // ---------------------------------------------------------------- the letters of this frame
        static void Draw()
        {
            Ready();
            PlanetLayer pl = Find.WorldGrid.Surface;
            Follow(pl);
            Marks(pl);
            Camera camera = Find.WorldCamera;
            Vector3 origin = pl.Origin, from = camera.transform.position - origin;
            float height = from.magnitude, radius = pl.Radius, size = RM_BiomesSettings.worldNamesSize;
            float byHeight = (float)K.ByHeight(height);
            if (byHeight <= 0.004f || names.Count == 0) { drawnLetters = 0; drawnFor = Vector4.zero; return; }
            float span = 2f * Mathf.Tan(camera.fieldOfView * Mathf.Deg2Rad / 2f) * Mathf.Max(1f, height - radius);      // the ground under the camera that the height of the screen holds
            var key = new Vector4(height, Screen.height, size, camera.fieldOfView);
            if (key != drawnFor || from != drawnFrom || drawnInk != RM_WorldLookNames.Version)
            {
                drawnFor = key; drawnFrom = from; drawnInk = RM_WorldLookNames.Version;
                Letters(pl, origin, from / height, height, radius, span, size, byHeight);
                laid = true;
            }
            if (drawnLetters > 0) Graphics.DrawMesh(mesh, Vector3.zero, Quaternion.identity, mat, WorldCameraManager.WorldLayer);
        }

        static void Letters(PlanetLayer pl, Vector3 origin, Vector3 toEye, float height, float radius, float span, float size, float byHeight)
        {
            V.Clear(); C.Clear(); A.Clear(); B.Clear(); T.Clear();
            float tile = pl.AverageTileSize, horizon = radius / height;
            eye[0] = toEye.x; eye[1] = toEye.y; eye[2] = toEye.z;
            foreach (Name n in names)
            {
                float a = strength * byHeight * (float)K.ByTier(n.row.tier, tile / span);
                if (a < 0.004f || Vector3.Dot(n.mid, toEye) < Mathf.Cos(Mathf.Min(3.1f, Mathf.Acos(horizon) + n.half))) continue;      // not yet in, or behind the planet
                double length = n.bow.Length * radius;
                K.Lay(n.widths, n.row.height * tile * size, length, K.MostTall[Mathf.Clamp(n.row.tier, 1, 3)] * size * span, n.bow.Nearest(eye) * radius,
                    n.row.kind == "sea" ? K.AimItalic : K.AimCapitals, out double h, out double gap, out double at);
                a *= (float)K.BySmall(h / span * Screen.height);
                if (a < 0.004f) continue;
                a *= (float)K.Clear(n.bow, n.widths, h / radius, gap / radius, at / radius, n.bow.Length, n.marks, n.marks.Length, K.Reach(h, span) / radius, out double clear);      // off the seals, or gone whole
                if (a < 0.004f) continue;
                at = clear * radius;
                a *= (float)K.ByLimbOfName(n.bow, n.widths, h / radius, gap / radius, at / radius, eye, horizon);      // a name is read whole or not at all
                if (a < 0.004f) continue;
                Color ink = n.row.light ? (n.row.kind == "sea" ? LightSea : LightInk) : (n.row.kind == "sea" ? DarkSea : DarkInk);
                if (RM_WorldLookNames.TryInk(n.f, out Color ofLook, out bool overBiome) && (overBiome || !n.row.light)) ink = ofLook;      // the look knows its own lit ground
                bool darkInk = ink.r * 0.299f + ink.g * 0.587f + ink.b * 0.114f < 0.45f;
                Color glow = darkInk ? LightGlow : DarkGlow;
                var more = new Vector4(glow.r, glow.g, glow.b, darkInk ? lightGlow : darkGlow);
                for (int i = 0; i < n.letters.Length; i++)
                {
                    double w = n.widths[i] * h;
                    Letter l = n.letters[i];
                    if (l.drawn)
                    {
                        n.bow.At((at + w / 2.0) / radius, place, along, up);
                        var p = new Vector3((float)place[0], (float)place[1], (float)place[2]);
                        float show = a;
                        if (show >= 0.004f)
                        {
                            var x = new Vector3((float)along[0], (float)along[1], (float)along[2]);
                            var y = new Vector3((float)up[0], (float)up[1], (float)up[2]);
                            float k = (float)h * n.sizes[i];
                            Vector3 foot = origin + p * (radius + lift) - x * (float)(w / 2.0) - y * ((float)h / 2f);      // where the letter starts, on the line that the letters stand on
                            int v0 = V.Count;
                            V.Add(foot + x * (l.cell.x * k) + y * (l.cell.y * k)); A.Add(new Vector4(l.uv.x, l.uv.w, 0f, 0f));
                            V.Add(foot + x * (l.cell.x * k) + y * (l.cell.w * k)); A.Add(new Vector4(l.uv.x, l.uv.y, 0f, 0f));
                            V.Add(foot + x * (l.cell.z * k) + y * (l.cell.w * k)); A.Add(new Vector4(l.uv.z, l.uv.y, 0f, 0f));
                            V.Add(foot + x * (l.cell.z * k) + y * (l.cell.y * k)); A.Add(new Vector4(l.uv.z, l.uv.w, 0f, 0f));
                            var c = new Color(ink.r, ink.g, ink.b, show);
                            for (int q = 0; q < 4; q++) { C.Add(c); B.Add(more); }
                            T.Add(v0); T.Add(v0 + 1); T.Add(v0 + 2); T.Add(v0); T.Add(v0 + 2); T.Add(v0 + 3);
                        }
                    }
                    at += w + gap;
                }
            }
            drawnLetters = V.Count / 4;
            mesh.Clear();
            if (drawnLetters == 0) return;
            mesh.SetVertices(V); mesh.SetColors(C); mesh.SetUVs(0, A); mesh.SetUVs(1, B); mesh.SetTriangles(T, 0);
            mesh.RecalculateBounds();
        }
    }
}
