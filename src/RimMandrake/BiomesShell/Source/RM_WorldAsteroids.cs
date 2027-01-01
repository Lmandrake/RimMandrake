using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Text;
using HarmonyLib;
using RimWorld;
using RimWorld.Planet;
using UnityEngine;
using Verse;

namespace RimMandrake.Biomes
{
    /// <summary>How an asteroid looks on the world map, by the ore that is mined there. A row with no ores is for every other ore.</summary>
    public class RM_AsteroidLookDef : Def
    {
        public List<string> ores = new List<string>();      // defNames; an ore of a mod that is not loaded does nothing
        public Color stone = new Color(0.47f, 0.44f, 0.41f);
        public Color? ore;                                  // none: the colour of what is mined
        public float much = 0.75f;                          // how much of the ore shows, 0 to 1
        public float shine;                                 // 0 dusty stone, 1 bare metal
        public List<int> shapes = new List<int>();          // numbers of the rocks on the sheet of Tools/bake_asteroids.py

        public override IEnumerable<string> ConfigErrors()
        {
            foreach (string e in base.ConfigErrors()) yield return e;
            if (shapes.Count == 0 || shapes.Any(s => s < 0 || s >= RM_WorldAsteroids.Rocks)) yield return "shapes must name rocks from 0 to " + (RM_WorldAsteroids.Rocks - 1);
            if (much < 0f || much > 1f || shine < 0f || shine > 1f) yield return "much and shine go from 0 to 1";
        }
    }

    // The asteroids of the world map as solid rocks in the light of the real sun (his words, 2026-12-30: "Yes the asteroids should be made to look gorgeous and
    // realistic, and they should have a day and night side for sure."). Page: design/specs/2026-12-30-asteroid-line/look.md.
    //
    // Looks only. The game keeps its asteroids; this file leaves out their icons, draws ours, and tells the game how large each one is on the screen, so that a
    // click finds it. The rock itself, its light and its shadows are worked out in RM_WorldAsteroid.frag.glsl.
    [StaticConstructorOnStartup]   // it holds a Material
    public static class RM_WorldAsteroids
    {
        public const int Rocks = 10;
        // the planet has a radius of 100, the asteroids stand at 130
        public static float sizeSmall = 4.2f, sizeLarge = 6.4f;       // from the middle of a rock to its farthest point
        public static float leastPixels = 11.5f;                       // it is never drawn smaller than this, half its width, in points of the interface
        public static float leastClick = 15f;                         // half the width of the place that the mouse finds: that of a small icon of the game
        public static float markDay = 0.10f, markNight = 0.95f;       // among the rubble of the belt the light of the night on each has the colour of its ore: seen from its day side, from its night side
        public static float turnSeconds = 420f;                       // one that has left the line turns once in this time
        public static int queue = 3705;                               // over the rings (3545) and the clouds of the game (3700): they lie far under an asteroid

        static readonly int ClockId = Shader.PropertyToID("_RMTime"), RingsId = Shader.PropertyToID("_Rings");

        sealed class Rock
        {
            public WorldObject o;
            public Vector3 at;
            public float size, shape;
            public Quaternion turn;
            public Vector3 axis;
            public bool loose, lamp;                                  // loose = it has left the line and turns slowly
            public Color stone, ore;
            public float shine, much;
            // for this camera
            public float depth, half, seen, show;                     // half = from its middle to its farthest point, seen = half its width as it is turned now, in pixels; show = how strong it is, 0 to 1
        }

        static readonly Dictionary<WorldObject, Rock> rocks = new Dictionary<WorldObject, Rock>();
        static readonly List<Rock> order = new List<Rock>();
        static WorldObjectsHolder drawnWorld;
        static long drawnRocks;
        static Material mat;
        static Mesh mesh;
        static bool failed;
        static bool inIcons;                                          // the game draws its icons now
        static WorldObject under;                                     // under the mouse
        static int underFrame = -1;
        static float frameMs;
        static string state = "never drawn", sheets = "";
        static Texture2D shapeSheet, groundSheet;
        static Vector3[][] outline = new Vector3[0][];                // points on the ground of each shape: how wide a rock is hangs on the side that it shows, 0.54 to 0.96 of its farthest point

        static readonly List<Vector3> V = new List<Vector3>();
        static readonly List<Color> C = new List<Color>();
        static readonly List<Vector4> A = new List<Vector4>(), B = new List<Vector4>(), D = new List<Vector4>(), E = new List<Vector4>();
        static readonly List<int> T = new List<int>();

        static bool On => RM_BiomesSettings.worldAsteroids && !failed && RM_WorldLooks.CanDraw;

        /// <summary>An asteroid: the two of the game's generator and the one of the mining quest. A wreck, a platform or a satellite keeps its icon.</summary>
        static bool IsRock(WorldObject o) => (o is BasicAsteroidMapParent || o is ResourceAsteroidMapParent) && o.Tile.Valid && o.Tile.LayerDef.isSpace;

        internal static bool Ours(WorldObject o) => On && IsRock(o);

        // ---------------------------------------------------------------- patches
        public static void Patch(Harmony h)
        {
            if (!RM_WorldLooks.CanDraw) return;                                                             // RimWorld 1.6 keeps its icons
            HarmonyMethod M(string n) => new HarmonyMethod(typeof(RM_WorldAsteroids), n);
            h.Patch(AccessTools.Method(typeof(WorldRenderer), nameof(WorldRenderer.DrawWorldLayers)), postfix: M(nameof(DrawPostfix)));
            h.Patch(AccessTools.Method(typeof(ExpandableWorldObjectsUtility), nameof(ExpandableWorldObjectsUtility.ExpandableWorldObjectsOnGUI)),
                prefix: M(nameof(IconsPrefix)), finalizer: M(nameof(IconsFinalizer)));
            h.Patch(AccessTools.Method(typeof(ExpandableWorldObjectsUtility), nameof(ExpandableWorldObjectsUtility.TransitionPct)), postfix: M(nameof(IconSharePostfix)));
            h.Patch(AccessTools.Method(typeof(ExpandableWorldObjectsUtility), "IsHighlighted"), postfix: M(nameof(HighlightPostfix)));
            h.Patch(AccessTools.Method(typeof(ExpandableWorldObjectsUtility), nameof(ExpandableWorldObjectsUtility.ExpandedIconScreenRect)), postfix: M(nameof(IconRectPostfix)));
            h.Patch(AccessTools.Method(typeof(WorldSelectionDrawer), "DrawSelectionBracketOnGUIFor"), prefix: M(nameof(BracketPrefix)));
        }

        // The game goes on to look for the icon under the mouse; only its picture is left out. What a search has found gets a yellow light from us.
        static void IconsPrefix() => inIcons = true;

        static Exception IconsFinalizer(Exception __exception)
        {
            inIcons = false;
            return __exception;
        }

        static void IconSharePostfix(WorldObject wo, ref float __result)
        {
            if (inIcons && __result != 0f && Ours(wo)) __result = 0f;
        }

        static void HighlightPostfix(WorldObject wo, ref bool __result)
        {
            if (inIcons && __result && Ours(wo)) __result = false;
        }

        static void IconRectPostfix(WorldObject o, float factor, ref Rect __result)
        {
            if (!Ours(o) || !rocks.TryGetValue(o, out Rock r) || r.half <= 0f) return;
            float s = 2f * Mathf.Max(leastClick, r.seen * 0.92f / Prefs.UIScale) * factor;
            __result = new Rect(__result.center.x - s / 2f, __result.center.y - s / 2f, s, s);
        }

        static readonly Vector2[] bracket = new Vector2[4];
        static bool BracketPrefix(WorldObject obj)
        {
            if (!Ours(obj) || !rocks.TryGetValue(obj, out Rock r) || r.half <= 0f) return true;
            Texture2D tex = SelectionDrawerUtility.SelectedTexGUI;
            float s = Mathf.Max(35f, 2.2f * r.seen / Prefs.UIScale);
            Vector2 mid = obj.ScreenPos();
            SelectionDrawerUtility.CalculateSelectionBracketPositionsUI(bracket, obj, new Rect(mid.x - s / 2f, mid.y - s / 2f, s, s),
                WorldSelectionDrawer.SelectTimes, new Vector2(tex.width, tex.height) * 0.4f, 25f);
            GUI.color = obj.HiddenBehindTerrainNow() ? new Color(1f, 1f, 1f, 0.35f) : Color.white;
            for (int i = 0; i < 4; i++) Widgets.DrawTextureRotated(bracket[i], tex, 90 + 90 * i, 0.4f);
            GUI.color = Color.white;
            return false;
        }

        // ---------------------------------------------------------------- the sheets: loaded once, when the first asteroid is drawn
        static Texture2D Sheet(string name)
        {
            // Not in Textures/: the game would press them there, and a pressed height throws steps into the shadows.
            string path = RM_BiomesMod.Instance.Content.foldersToLoadDescendingOrder.Select(f => Path.Combine(Path.Combine(f, "WorldAsteroids"), name + ".png")).FirstOrDefault(File.Exists)
                ?? throw new FileNotFoundException("no WorldAsteroids/" + name + ".png in the mod");
            var file = new Texture2D(2, 2, TextureFormat.RGBA32, mipChain: false, linear: true);
            if (!file.LoadImage(File.ReadAllBytes(path))) throw new InvalidDataException("not a picture: " + path);
            // The 1.7 game drops the small copies of a texture that a picture is read into: far rocks were grey noise. So the numbers go into one of our own.
            var t = new Texture2D(file.width, file.height, TextureFormat.RGBA32, mipChain: true, linear: true) { name = "RM_Asteroids_" + name };
            t.wrapMode = TextureWrapMode.Clamp;
            t.filterMode = FilterMode.Trilinear;
            Color32[] numbers = file.GetPixels32();
            if (name == "Shape") outline = Outlines(numbers, t.width, t.height);
            t.SetPixels32(numbers);
            t.Apply(updateMipmaps: true, makeNoLongerReadable: true);
            UnityEngine.Object.Destroy(file);
            sheets += " " + name + "=" + t.width + "x" + t.height + " with " + t.mipmapCount + " sizes";
            return t;
        }

        const int Cell = 512, Gutter = 8, Across = 5, Points = 160;     // the first three and Low: the same numbers as in bake_asteroids.py
        const float Low = 0.15f;

        /// <summary>Points on the ground of each shape of the sheet, spread evenly over all directions. The way from a direction to its place on the sheet is that of the shader (placeOf).</summary>
        static Vector3[][] Outlines(Color32[] sheet, int wide, int high)
        {
            var all = new Vector3[Across * (high / Cell)][];
            for (int k = 0; k < all.Length; k++)
            {
                all[k] = new Vector3[Points];
                for (int i = 0; i < Points; i++)
                {
                    float z = 1f - (2f * i + 1f) / Points, flat = Mathf.Sqrt(1f - z * z), turn = i * 2.3999632f;
                    var d = new Vector3(flat * Mathf.Cos(turn), flat * Mathf.Sin(turn), z);
                    float sum = Mathf.Abs(d.x) + Mathf.Abs(d.y) + Mathf.Abs(d.z), px = d.x / sum, py = d.y / sum;
                    if (d.z < 0f) (px, py) = ((1f - Mathf.Abs(py)) * (px >= 0f ? 1f : -1f), (1f - Mathf.Abs(px)) * (py >= 0f ? 1f : -1f));
                    int x = k % Across * Cell + Gutter + (int)((px * 0.5f + 0.5f) * (Cell - 2 * Gutter)), y = k / Across * Cell + Gutter + (int)((py * 0.5f + 0.5f) * (Cell - 2 * Gutter));
                    all[k][i] = d * Mathf.Lerp(Low, 1f, sheet[(high - 1 - y) * wide + x].a / 255f);         // the numbers begin with the lowest row of the picture, the shader with the highest
                }
            }
            return all;
        }

        /// <summary>Half the width of a rock as it is seen, as a share of the way to its farthest point: the middle of how far it reaches to eight sides.</summary>
        static float Wide(Rock r, Quaternion q, Vector3 right, Vector3 up)
        {
            if (r.shape >= outline.Length) return 0.75f;
            Quaternion back = Quaternion.Inverse(q);
            Vector3 a = back * right, b = back * up, c = (a + b) * 0.70710678f, d = (a - b) * 0.70710678f;
            float a1 = 0f, a2 = 0f, b1 = 0f, b2 = 0f, c1 = 0f, c2 = 0f, d1 = 0f, d2 = 0f;
            foreach (Vector3 p in outline[(int)r.shape])
            {
                float v = Vector3.Dot(p, a); if (v > a1) a1 = v; else if (v < a2) a2 = v;
                v = Vector3.Dot(p, b); if (v > b1) b1 = v; else if (v < b2) b2 = v;
                v = Vector3.Dot(p, c); if (v > c1) c1 = v; else if (v < c2) c2 = v;
                v = Vector3.Dot(p, d); if (v > d1) d1 = v; else if (v < d2) d2 = v;
            }
            return (a1 - a2 + b1 - b2 + c1 - c2 + d1 - d2) / 8f;
        }

        /// <summary>Gives a material of the rock shader the two sheets. The belt of RM_WorldBelt.cs wears the same ones.</summary>
        internal static void Dress(Material m)
        {
            if (shapeSheet == null) shapeSheet = Sheet("Shape");
            if (groundSheet == null) groundSheet = Sheet("Ground");
            m.SetTexture("_Shape", shapeSheet);
            m.SetTexture("_Ground", groundSheet);
        }

        static void Ready()
        {
            if (mat != null) return;
            Shader sh = RM_WorldSeaLooks.Ours("RM_WorldAsteroid") ?? throw new InvalidOperationException("no shader RM_WorldAsteroid");
            var sw = System.Diagnostics.Stopwatch.StartNew();
            var m = new Material(sh) { renderQueue = queue, color = Color.white };
            Dress(m);
            mesh = new Mesh();
            mesh.MarkDynamic();
            mat = m;
            state = "sheets loaded in " + sw.ElapsedMilliseconds + " ms:" + sheets;
        }

        // ---------------------------------------------------------------- which rocks there are
        static RM_AsteroidLookDef LookOf(ThingDef ore)
        {
            List<RM_AsteroidLookDef> all = DefDatabase<RM_AsteroidLookDef>.AllDefsListForReading;
            return (ore == null ? null : all.FirstOrDefault(d => d.ores.Contains(ore.defName))) ?? all.FirstOrDefault(d => d.ores.Count == 0) ?? new RM_AsteroidLookDef { shapes = { 0 } };
        }

        static void Follow()
        {
            long now = 17;
            List<WorldObject> all = Find.WorldObjects.AllWorldObjects;
            for (int i = 0; i < all.Count; i++)
                if (IsRock(all[i])) unchecked { now = ((now * 31 + all[i].ID) * 31 + all[i].Tile.tileId) * 31 + (((SpaceMapParent)all[i]).preciousResource?.shortHash ?? 0); }
            if (now == drawnRocks && drawnWorld == Find.WorldObjects) return;
            drawnWorld = Find.WorldObjects;
            drawnRocks = now;
            under = null;
            rocks.Clear(); order.Clear();
            foreach (WorldObject o in all)
            {
                if (!IsRock(o)) continue;
                ThingDef ore = ((SpaceMapParent)o).preciousResource;
                RM_AsteroidLookDef l = LookOf(ore);
                ThingDef mined = ore?.building?.mineableThing;
                Rand.PushState(Gen.HashCombineInt(o.ID, 0x524d4153));                                       // the same rock after each load
                try
                {
                    var r = new Rock
                    {
                        o = o, at = o.Tile.Layer.Origin + o.Tile.Layer.GetTileCenter(o.Tile), shape = l.shapes[Rand.Range(0, l.shapes.Count)],
                        size = Mathf.Lerp(sizeSmall, sizeLarge, Rand.Value), turn = Quaternion.AngleAxis(Rand.Value * 360f, Rand.UnitVector3), axis = Rand.UnitVector3,
                        loose = !RM_AsteroidLine.InLine(o), lamp = !o.isGeneratedLocation,
                        stone = l.stone, shine = l.shine, much = l.much,
                        ore = l.ore ?? (mined?.stuffProps != null ? mined.stuffProps.color : ore?.graphicData?.colorTwo ?? new Color(0.8f, 0.8f, 0.8f)),
                    };
                    rocks[o] = r; order.Add(r);
                }
                finally { Rand.PopState(); }
            }
        }

        // ---------------------------------------------------------------- each drawn frame of the planet
        static void DrawPostfix()
        {
            if (!On || WorldRendererUtility.WorldBackgroundNow || !DebugViewSettings.drawWorldObjects) return;     // the game shows no mark behind a map in space
            long start = System.Diagnostics.Stopwatch.GetTimestamp();
            try { Draw(); }
            catch (Exception e)
            {
                failed = true;                                                                              // the icons of the game come back
                state = "failed: " + e;
                Log.ErrorOnce(RM_BiomesMod.LogPrefix + "the asteroids of the world map cannot be drawn, the game's own icons stay: " + e, 0x52574153);
            }
            frameMs = Mathf.Lerp(frameMs, (System.Diagnostics.Stopwatch.GetTimestamp() - start) * 1000f / System.Diagnostics.Stopwatch.Frequency, 0.05f);
        }

        static void Draw()
        {
            Follow();
            if (order.Count == 0) return;
            Ready();
            Camera camera = Find.WorldCamera;
            Transform cam = camera.transform;
            Vector3 eye = cam.position, right = cam.right, up = cam.up, ahead = cam.forward;
            float focal = Screen.height / 2f / Mathf.Tan(camera.fieldOfView * Mathf.Deg2Rad / 2f), clock = RM_WorldSeaLooks.Now;
            Mouse();
            foreach (Rock r in order) r.depth = Vector3.Dot(r.at - eye, ahead);
            order.Sort((a, b) => b.depth.CompareTo(a.depth));                                               // the far ones first
            WorldTargeter targeter = Find.WorldTargeter;
            Vector3 sun = GenCelestial.CurSunPositionInWorldSpace().normalized;
            Dialog_WorldSearch search = Find.WindowStack.WindowOfType<Dialog_WorldSearch>();
            V.Clear(); C.Clear(); A.Clear(); B.Clear(); D.Clear(); E.Clear(); T.Clear();
            foreach (Rock r in order)
            {
                r.half = r.seen = 0f;
                // whichever layer is chosen, it is whole and grows until the camera is about to go through it (RM_WorldZoom), so nothing jumps where the wheel changes the layer
                float share = ExpandableWorldObjectsUtility.TransitionPct(r.o), show = Mathf.Min(share, (float)RM_WorldZoomKernel.Space(r.depth));
                Color halo = Halo(r.o, targeter, search);
                // A faint rock over a sea looks like a stain or an island. The game makes it faint while a target is picked on the ground: then it is seen beside the globe
                // only, unless it is called for by its light.
                if (halo.a <= 0f && share < 0.5f) show *= Mathf.InverseLerp(100f, 106f, Vector3.Cross((r.at - eye).normalized, eye).magnitude);
                r.show = show;
                if (show <= 0.003f) continue;
                float size = Mathf.Max(r.size, leastPixels * (r.size / sizeLarge + 0.25f) * Prefs.UIScale * r.depth / focal);   // far off, a small one is still the smaller
                r.half = size * focal / r.depth;
                bool marked = halo.a <= 0f && RM_BiomesSettings.asteroidBelt;
                if (marked) halo = Mark(r, Vector3.Dot((eye - r.at).normalized, sun));
                Quaternion q = r.loose ? Quaternion.AngleAxis(clock / turnSeconds * 360f % 360f, r.axis) * r.turn : r.turn;
                if (q.w < 0f) q = new Quaternion(-q.x, -q.y, -q.z, -q.w);
                r.seen = r.half * Wide(r, q, right, up);
                bool lit = halo.a > 0f && !marked;
                if (lit) halo.a *= show;                                                                    // the light goes before the rock does
                float reach = size * (lit || r.half > 9f ? 1.76f : 1.10f);                                  // room for its light, and for its shadow on the ground
                int at = V.Count;
                var ball = new Vector4(r.at.x, r.at.y, r.at.z, size);
                var turn = new Vector4(q.x, q.y, q.z, show);
                var stone = new Vector4(r.stone.r, r.stone.g, r.stone.b, r.shape + r.shine * 0.8f);          // the fraction carries the shine: under 1
                var ore = new Vector4(r.ore.r, r.ore.g, r.ore.b, r.much * 0.98f + (r.lamp ? 2f : 0f) + (marked ? 4f : 0f) + 8f);                    // 8: it throws a shadow on the ground, which the rubble does not
                for (int k = 0; k < 4; k++)
                {
                    V.Add(r.at + (right * (k == 0 || k == 3 ? -1f : 1f) + up * (k < 2 ? -1f : 1f)) * reach);
                    C.Add(halo); A.Add(ball); B.Add(turn); D.Add(stone); E.Add(ore);
                }
                T.Add(at); T.Add(at + 1); T.Add(at + 2); T.Add(at); T.Add(at + 2); T.Add(at + 3);
            }
            if (T.Count == 0) return;
            mesh.Clear();
            mesh.SetVertices(V); mesh.SetColors(C); mesh.SetUVs(0, A); mesh.SetUVs(1, B); mesh.SetUVs(2, D); mesh.SetUVs(3, E); mesh.SetTriangles(T, 0);
            mesh.RecalculateBounds();
            mat.SetFloat(ClockId, clock);
            mat.SetVector(RingsId, RM_WorldEffects.RingsNow());
            Graphics.DrawMesh(mesh, Vector3.zero, Quaternion.identity, mat, WorldCameraManager.WorldLayer);
        }

        // The light round a rock. The game paints its icon instead: yellow for a search, green for an open map, a slow beat while a ship takes aim at it.
        static Color Halo(WorldObject o, WorldTargeter targeter, Dialog_WorldSearch search)
        {
            if (targeter.IsTargeting && o == under) return new Color(1f, 0.92f, 0.70f, 0.75f + 0.25f * Mathf.Sin(Time.realtimeSinceStartup * 8f));
            if (Find.WorldSelector.IsSelected(o)) return new Color(0.80f, 0.90f, 1f, 0.85f);
            if (search != null && search.CommonSearchWidget.filter.Text.Length >= 1 && search.IsListed(o)) return new Color(1f, 0.85f, 0.15f, 1f);
            if (((MapParent)o).HasMap) return new Color(0.25f, 0.95f, 0.35f, 0.8f);
            return o == under ? new Color(0.80f, 0.90f, 1f, 1f) : Color.clear;
        }

        // Dark rubble lies round a dark rock: this light on its stone says which one can be flown to. Round it, as a halo, it looked like an empty ring.
        static Color Mark(Rock r, float day)
        {
            Color c = Color.Lerp(r.ore, Color.white, 0.35f);
            c.a = Mathf.Lerp(markNight, markDay, 0.5f + 0.5f * day);
            return c;
        }

        /// <summary>The mouse is on an asteroid, which lies before everything on the ground.</summary>
        public static bool UnderMouse => On && under != null && Time.frameCount - underFrame < 6;

        static void Mouse()
        {
            if (Time.frameCount - underFrame < 3 && Time.frameCount >= underFrame) return;                   // the search of the game looks at each object of the world
            underFrame = Time.frameCount;
            under = null;
            if (PlanetLayer.Selected == null || Find.WindowStack.GetWindowAt(UI.MousePositionOnUIInverted) != null) return;
            Vector2 m = UI.MousePositionOnUIInverted;
            float near = float.MaxValue;
            foreach (Rock r in order)
            {
                if (r.half <= 0f || r.depth >= near || !ExpandableWorldObjectsUtility.IsExpanded(r.o) || !ExpandableWorldObjectsUtility.ExpandedIconScreenRect(r.o).Contains(m) || r.o.HiddenBehindTerrainNow()) continue;
                under = r.o; near = r.depth;
            }
        }

        // ---------------------------------------------------------------- bridge helpers (jawa/static_call)
        /// <summary>"on" with "true" or "false": the switch in Mod Settings. "where" with a tile: where its rock is on the screen, and which way the sun is there. "find"
        /// with a tile: the tile of what the game itself finds there under a mouse, in the middle and toward the edge. "select" with a tile: its asteroid is selected. Not saved until the settings are written.</summary>
        public static string Switch(string what, string value)
        {
            if (what == "on") { RM_BiomesSettings.worldAsteroids = bool.Parse(value); return Info(); }
            Rock r = order.Find(x => x.o.Tile.tileId.ToString(CultureInfo.InvariantCulture) == value);
            if (r == null) return "no asteroid of ours on tile " + value;
            Rect at = ExpandableWorldObjectsUtility.ExpandedIconScreenRect(r.o);
            if (what == "where")
            {
                Vector3 sun = GenCelestial.CurSunPositionInWorldSpace().normalized;
                Transform cam = Find.WorldCamera.transform;
                return string.Format(CultureInfo.InvariantCulture, "x={0:0.0} y={1:0.0} half={2:0.0} sunx={3:0.000} suny={4:0.000} hidden={5} shape={6} loose={7} show={8:0.000} seen={9:0.0} name={10}",
                    at.center.x * Prefs.UIScale, at.center.y * Prefs.UIScale, r.half, Vector3.Dot(sun, cam.right), Vector3.Dot(sun, cam.up), r.o.HiddenBehindTerrainNow(), r.shape,
                    r.loose, r.show, r.seen, r.o.LabelCap);
            }
            if (what == "select") { Find.WorldSelector.ClearSelection(); Find.WorldSelector.Select(r.o, playSound: false); return "selected " + r.o.LabelCap; }
            if (what != "find") return "no such switch: " + what + ". " + Info();
            string Found(float x)
            {
                List<WorldObject> l = GenWorldUI.WorldObjectsUnderMouse(new Vector2(at.center.x + x * at.width, UI.screenHeight - at.center.y));
                return l.Count == 0 ? "nothing" : l[0].Tile.tileId.ToString(CultureInfo.InvariantCulture);
            }
            return value + " | " + Found(0f) + " | " + Found(0.4f);
        }

        /// <summary>One line for the state, then one for each asteroid: tile, half its width in pixels, shape, ore.</summary>
        public static string Info()
        {
            var s = new StringBuilder(string.Format(CultureInfo.InvariantCulture, "on={0} rocks={1} loose={2} lamps={3} processor={4:0.000} ms | {5}", RM_BiomesSettings.worldAsteroids,
                order.Count, order.Count(r => r.loose), order.Count(r => r.lamp), frameMs, state));
            foreach (Rock r in order)
                s.Append(string.Format(CultureInfo.InvariantCulture, "\n{0} {1:0.0} {2} {3}", r.o.Tile.tileId, r.half, r.shape, ((SpaceMapParent)r.o).preciousResource?.defName ?? "none"));
            return s.ToString();
        }
    }
}
