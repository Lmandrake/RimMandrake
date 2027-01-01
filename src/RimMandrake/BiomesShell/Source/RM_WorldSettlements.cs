using System;
using System.Collections.Generic;
using System.Globalization;
using System.Linq;
using System.Text;
using HarmonyLib;
using RimWorld;
using RimWorld.Planet;
using UnityEngine;
using Verse;

namespace RimMandrake.Biomes
{
    /// <summary>How the settlements of a people look on the world map. The mod that owns the faction writes the row and ships the pictures.</summary>
    public class RM_SettlementLookDef : Def
    {
        public List<string> factions = new List<string>();   // defNames
        public string town, ground, lamps, seal, sign;       // pictures; town, ground and lamps lie on each other, north up
        public float townSize = 0.8f, groundSize = 1.3f;     // in widths of a tile
        public float townLight = 1f, groundLight = 1f;
        public float fromLand = 0.22f;                       // how much of its colour the changed ground takes from the land
        public Color windows = new Color(1f, 0.7f, 0.4f);    // the light of the town in the dark
        public Color hologram = new Color(1f, 0.8f, 0.5f);
        public float firesByDay;                             // fires that are bright enough for daylight
        public float smokeGrey = 0.7f;
        public List<Vector2> chimneys = new List<Vector2>(); // at most three; 0 to 1 from the upper left of the picture of the town

        public override IEnumerable<string> ConfigErrors()
        {
            foreach (string e in base.ConfigErrors()) yield return e;
            if (factions.Count == 0) yield return "no factions";
            if (seal.NullOrEmpty() || sign.NullOrEmpty()) yield return "a people needs a seal and a sign";
            if (town.NullOrEmpty() != ground.NullOrEmpty() || town.NullOrEmpty() != lamps.NullOrEmpty()) yield return "a town needs its ground and its lamps";
            if (chimneys.Count > 3) yield return "more than three chimneys";
        }
    }

    // The settlements of the world map: a town close by, a worn metal seal from afar, a hologram with sign and name under the mouse (his words,
    // 2026-12-30: "I completely accept your proposal for the "blended solution" of how to show settlements on the worldmap, breathtaking. Make
    // sure the hologram text and symbol have some darkness behind them for contrast to help them be perceived.").
    // Page: design/specs/2026-12-30-world-map-settlements/boundary.md. The shaders: TerminalBiomes/1.7/Shaders/RM_WorldSettle*.
    //
    // Looks only. The game keeps its settlements; this file leaves out their two icons, draws ours, and tells the game where on the screen
    // each one is seen, so that a click finds it.
    [StaticConstructorOnStartup]   // it holds Materials
    public static class RM_WorldSettlements
    {
        // heights are distances of the camera from the middle of the planet, whose radius is 100; the closest is 125
        public static float townFrom = 180f, townGone = 200f;          // the town fades between these
        public static float sealFrom = 176f, sealWhole = 194f;         // and the seal comes
        public static float sealSize = 0.037f;                         // of the height of the screen, up to the middle height; farther out RM_WorldZoomKernel.Shrink
        public static float ownLeast = 13f;                            // half the least width of the player's own seal, in points of the interface: it is found at every height
        public static float signClose = 0.075f, signFar = 0.052f;
        public static float lift = 0.05f;                              // under the living effects (0.06), over landforms (0.03)
        public static int groundQueue = 3530, townQueue = 3541, sealQueue = 3611;    // rivers and roads 3540, marks of the game 3550, map names 3610: they do not run over a seal
        const int Rings = 2;                                           // of tiles under a town and its smoke
        const float SealQuad = 1.8f;                                   // the glow and the ring reach past the rim
        const float SignUp = 1.45f, NameAt = 2.18f;                    // the same numbers as in RM_WorldSettleHolo.frag.glsl
        const string Blank = "World/RM_Settlements/Blank";

        sealed class People
        {
            public RM_SettlementLookDef look;                          // null: the blank seal with the icon of the faction
            public Material ground, town, seal;
            public Texture sign;
            public Mesh tiles, seals;
            public readonly List<Town> towns = new List<Town>();
        }

        sealed class Town
        {
            public Settlement s;
            public People p;
            public Vector3 at;                                         // on a planet of radius 1
            public bool own, ring, built;                              // own = the player's; built = a town of ours stands there
            public float dark, number;
            public float parts;                                        // the reach at which its seal parts from its neighbours: it stands while the reach is smaller
            public double turn;                                        // when it goes on the way to the orbit: 0 the first, 1 the last. Of its tile, so it never changes
            public double faded;                                       // how strongly its seal was drawn last; below 0: not yet
            // on the screen, in points from its middle, y up
            public Vector2 spot;                                       // where its tile is; its seal stands there, nowhere else
            public float depth, seal, near;                            // near = 0 behind the rim of the planet, 1 a little inside
            public bool under;                                         // the seal of a neighbour lies over its place
        }

        static readonly int ShowId = Shader.PropertyToID("_Show"), NameId = Shader.PropertyToID("_Name"), HoloId = Shader.PropertyToID("_Holo");
        static readonly Dictionary<object, People> peoples = new Dictionary<object, People>();
        static readonly Dictionary<Settlement, Town> towns = new Dictionary<Settlement, Town>();
        static readonly List<Town> order = new List<Town>(), shown = new List<Town>();
        static System.WeakReference<WorldDrawLayer_Terrain> ground = new System.WeakReference<WorldDrawLayer_Terrain>(null);
        static bool ready, wasOn;                                      // shaders and the blank seal are there; what the icons of the game were last built for
        static bool tellGame;
        static long drawnTowns, hiddenFor;                             // the settlements drawn; which of them the game's button hid
        static float tileWidth, radius;
        static Vector4 placedFor;                                      // the camera and the screen that the marks were placed for
        static Quaternion placedTurn;
        static bool placedDown;                                        // the ground was the chosen layer, not the orbit
        static float height, focal, sealPx, ownPx, townShare, sealShare, townPx, tilePx;
        static bool fading;                                            // a seal comes or goes: the next frame places them again
        static Material holo;
        static Mesh holoMesh;
        static Town hover, holoOf;
        static float holoShow, signPx, holoSide = 1f, holoHalf, nameShift;
        static Vector2 holoAt;                                         // the foot of the hologram, in points of the screen from its middle
        static Vector2 nameSize;                                       // in points of the interface
        static string nameOf;
        static int forced = -1;                                        // a bridge session holds the hologram over this tile
        static float frameMs;                                          // what Draw() takes on the processor, a running mean
        static bool inIcons;                                           // the game draws its icons now
        static string lastBuild = "never built";

        static readonly List<Vector3> V = new List<Vector3>();
        static readonly List<Vector4> A = new List<Vector4>(), B = new List<Vector4>();
        static readonly List<Color> C = new List<Color>();
        static readonly List<int> T = new List<int>();

        // ---------------------------------------------------------------- what is ours
        static bool On => RM_BiomesSettings.worldSettlements && ready;

        static bool TryLayer(out WorldDrawLayer_Terrain layer) => ground.TryGetTarget(out layer) && layer.planetLayer != null && Find.World != null
            && Find.WorldGrid.PlanetLayers.Values.Contains(layer.planetLayer);

        /// <summary>True when this frame shows marks of ours: the ground or the orbit round it is the chosen layer. From orbit only the player's own is seen.</summary>
        public static bool Drawing => On && TryLayer(out WorldDrawLayer_Terrain layer) && PlanetLayer.Selected != null
            && (PlanetLayer.Selected == layer.planetLayer || PlanetLayer.Selected.Def.isSpace && PlanetLayer.Selected.Origin == layer.planetLayer.Origin)
            && !WorldRendererUtility.WorldBackgroundNow && layer.Visible && DebugViewSettings.drawWorldObjects;

        /// <summary>Our towns and seals are drawn, with a light of their own in the dark. Farther out, and in the view from orbit, RM_FxTowns lights every settlement.</summary>
        public static bool LightsOurs => Drawing && PlanetLayer.Selected.IsRootSurface && RM_WorldZoom.Height < RM_WorldZoomKernel.FadeGone;

        /// <summary>A settlement that we draw instead of the game.</summary>
        static bool Ours(WorldObject o) => On && o is Settlement s && s.Faction != null && TryLayer(out WorldDrawLayer_Terrain layer) && s.Tile.Layer == layer.planetLayer;

        /// <summary>A town of ours with its own windows: the lights of RM_FxTowns leave it out.</summary>
        public static bool LitByUs(Settlement s) => On && s.Faction != null && !s.Faction.IsPlayer && LookOf(s.Faction)?.town != null;

        static Dictionary<string, RM_SettlementLookDef> looks;
        static RM_SettlementLookDef LookOf(Faction f)
        {
            if (looks == null)
            {
                looks = new Dictionary<string, RM_SettlementLookDef>();
                foreach (RM_SettlementLookDef d in DefDatabase<RM_SettlementLookDef>.AllDefsListForReading) foreach (string n in d.factions) looks[n] = d;
            }
            return looks.TryGetValue(f.def.defName, out RM_SettlementLookDef l) ? l : null;
        }

        // ---------------------------------------------------------------- patches
        public static void Patch(Harmony h)
        {
            if (!RM_WorldLooks.CanDraw) return;                                                             // RimWorld 1.6 keeps its icons
            HarmonyMethod M(string n) => new HarmonyMethod(typeof(RM_WorldSettlements), n);
            h.Patch(AccessTools.Method(typeof(WorldRenderer), nameof(WorldRenderer.DrawWorldLayers)), postfix: M(nameof(DrawPostfix)));
            h.Patch(AccessTools.Method(typeof(WorldDrawLayer_WorldObjects_Expandable), "ShouldSkip"), postfix: M(nameof(SkipPostfix)));
            h.Patch(AccessTools.Method(typeof(ExpandableWorldObjectsUtility), nameof(ExpandableWorldObjectsUtility.ExpandableWorldObjectsOnGUI)),
                prefix: M(nameof(IconsPrefix)), finalizer: M(nameof(IconsFinalizer)));
            h.Patch(AccessTools.Method(typeof(ExpandableWorldObjectsUtility), nameof(ExpandableWorldObjectsUtility.TransitionPct)), postfix: M(nameof(IconSharePostfix)));
            h.Patch(AccessTools.Method(typeof(ExpandableWorldObjectsUtility), nameof(ExpandableWorldObjectsUtility.ExpandedIconScreenRect)), postfix: M(nameof(IconRectPostfix)));
            h.Patch(AccessTools.Method(typeof(WorldSelectionDrawer), "DrawSelectionBracketOnGUIFor"), prefix: M(nameof(BracketPrefix)));
        }

        // the flat icon on the ground
        static void SkipPostfix(WorldObject worldObject, ref bool __result)
        {
            if (!__result && Ours(worldObject)) __result = true;
        }

        // the icon that keeps its size: it is not drawn, but the game goes on to look for it under the mouse. A search still marks it.
        static void IconsPrefix() => inIcons = true;

        static void IconSharePostfix(WorldObject wo, ref float __result)
        {
            if (inIcons && __result != 0f && Ours(wo)) __result = 0f;
        }

        static Exception IconsFinalizer(Exception __exception)
        {
            inIcons = false;
            if (__exception == null && Event.current.type == EventType.Repaint) NameOnGUI();
            return __exception;
        }

        // where the game looks for it under the mouse
        static void IconRectPostfix(WorldObject o, float factor, ref Rect __result)
        {
            if (Seen(o, out float size)) __result = new Rect(__result.center.x - size * factor / 2f, __result.center.y - size * factor / 2f, size * factor, size * factor);
        }

        /// <summary>How wide the picture of a settlement is, in points of the interface: its seal, its town, or its bare tile when the seal of a neighbour stands
        /// for it. Under that seal it is nothing: the mouse finds the one that is seen.</summary>
        static bool Seen(WorldObject o, out float size)
        {
            size = 0f;
            if (!(o is Settlement s) || !Ours(o) || !towns.TryGetValue(s, out Town t) || placedFor == Vector4.zero) return false;
            size = (t.seal > 0.4f ? 2f * Radius(t) : t.built && townShare > 0.1f ? townPx * 0.85f : t.under ? 0f : tilePx * 0.8f) / Prefs.UIScale;
            return true;
        }

        // the brackets of a chosen settlement stand round what is seen
        static readonly Vector2[] bracket = new Vector2[4];
        static bool BracketPrefix(WorldObject obj)
        {
            if (!Drawing || !Seen(obj, out float size)) return true;
            Texture2D tex = SelectionDrawerUtility.SelectedTexGUI;
            size = Mathf.Max(35f, size * 1.06f);
            Vector2 mid = obj.ScreenPos();
            SelectionDrawerUtility.CalculateSelectionBracketPositionsUI(bracket, obj, new Rect(mid.x - size / 2f, mid.y - size / 2f, size, size),
                WorldSelectionDrawer.SelectTimes, new Vector2(tex.width, tex.height) * 0.4f, 25f);
            GUI.color = obj.HiddenBehindTerrainNow() ? new Color(1f, 1f, 1f, 0.35f) : Color.white;
            for (int i = 0; i < 4; i++) Widgets.DrawTextureRotated(bracket[i], tex, 90 + 90 * i, 0.4f);
            GUI.color = Color.white;
            return false;
        }

        // ---------------------------------------------------------------- once for each drawing of the ground
        public static void Build(WorldDrawLayer_Terrain layer)
        {
            var sw = System.Diagnostics.Stopwatch.StartNew();
            foreach (People p in peoples.Values) Free(p);
            peoples.Clear(); towns.Clear(); order.Clear(); looks = null;
            hover = holoOf = null;
            ground.SetTarget(layer);
            drawnTowns = 0; placedFor = Vector4.zero; tellGame = true;
            ready = false;
            try
            {
                if (!RM_WorldLooks.CanDraw) { lastBuild = "needs RimWorld 1.7"; return; }
                foreach (string n in new[] { "Ground", "Town", "Seal", "Holo" }) if (RM_WorldSeaLooks.Ours("RM_WorldSettle" + n) == null) { lastBuild = "no shader " + n; return; }
                if (ContentFinder<Texture2D>.Get(Blank, false) == null) { lastBuild = "no picture " + Blank; return; }
                var nbs = new List<PlanetTile>();
                double sum = 0; int links = 0;
                for (int i = 0; i < layer.planetLayer.TilesCount; i += 37)
                {
                    Vector3 c = layer.planetLayer.GetTileCenter(i);
                    radius = c.magnitude;
                    layer.planetLayer.GetTileNeighbors(i, nbs);
                    foreach (PlanetTile b in nbs) { sum += (c.normalized - layer.planetLayer.GetTileCenter(b).normalized).magnitude; links++; }
                }
                tileWidth = links > 0 ? (float)(sum / links) : 0.026f;
                ready = true;
                lastBuild = "ready in " + sw.ElapsedMilliseconds + " ms";
            }
            catch (Exception e) { Fail(e); }
        }

        // ours cannot be drawn: the icons of the game come back
        static void Fail(Exception e)
        {
            ready = false; tellGame = true;
            lastBuild = "failed: " + e;
            Log.ErrorOnce("[RimMandrake.Biomes] the settlements of the world map cannot be drawn, the game's own icons stay: " + e, 0x52575354);
        }

        static void Free(People p)
        {
            foreach (UnityEngine.Object o in new UnityEngine.Object[] { p.ground, p.town, p.seal, p.tiles, p.seals }) if (o != null) UnityEngine.Object.Destroy(o);
        }

        static Texture2D Must(string path) => ContentFinder<Texture2D>.Get(path, false) ?? throw new InvalidOperationException("no picture " + path);

        static Material NewMaterial(string shader, int queue) => new Material(RM_WorldSeaLooks.Ours(shader)) { renderQueue = queue, color = Color.white };

        static Vector4 Four(Color c, float w) => new Vector4(c.r, c.g, c.b, w);

        static People NewPeople(RM_SettlementLookDef l, Faction f, bool own)
        {
            var p = new People { look = l, sign = l != null ? Must(l.sign) : f.def.FactionIcon };
            p.seal = NewMaterial("RM_WorldSettleSeal", own ? sealQueue + 1 : sealQueue);
            p.seal.SetTexture("_MainTex", l != null ? Must(l.seal) : Must(Blank));
            p.seal.SetTexture("_Sign", p.sign);
            p.seal.SetVector("_Light", Four(l?.windows ?? Color.black, 0f));
            if (l?.town == null || own) return p;
            RM_WorldLookTable.Look look = RM_WorldLooks.Chosen();
            p.ground = NewMaterial("RM_WorldSettleGround", groundQueue);
            p.ground.SetTexture("_MainTex", Must(l.ground));
            p.town = NewMaterial("RM_WorldSettleTown", townQueue);
            p.town.SetTexture("_MainTex", Must(l.town));
            p.town.SetTexture("_Lamps", Must(l.lamps));
            foreach (Material m in new[] { p.ground, p.town })
            {
                m.SetVector("_Town", new Vector4(l.townSize, l.groundSize, l.townLight, l.groundLight));
                m.SetVector("_Land", new Vector4(l.fromLand, 0.16f, look != null ? 1f : 0f, 0f));
                m.SetVector("_Light", Four(l.windows, l.firesByDay));
                for (int i = 0; i < 3; i++)
                    m.SetVector("_Smoke" + i, i < l.chimneys.Count ? new Vector4(l.chimneys[i].x, l.chimneys[i].y, l.smokeGrey, 1f) : Vector4.zero);
                m.SetVector("_Coast", new Vector4(0.42f, 0f, 0.1f, 0f));                                  // today's look: the side of a hex
                if (look == null) continue;
                RM_WorldLooks.Grade(m, look);
                m.SetVector("_Coast", new Vector4(look["coast"].Num("start"), look["coast"].Num("ragged"), look["coast"].Num("width"), 0f));
                m.color = Color.Lerp(Color.white, RM_WorldLooks.V(look["grade"].Triple("cast"), 1f), 0.5f);     // the light of the look falls on the town too
            }
            return p;
        }

        // ---------------------------------------------------------------- they come, go and change hands while the planet stands
        static void Follow(PlanetLayer pl)
        {
            long now = 17;
            List<Settlement> all = Find.WorldObjects.Settlements;
            for (int i = 0; i < all.Count; i++)
            {
                Settlement s = all[i];
                if (s.Faction == null || s.Tile.Layer != pl) continue;
                unchecked { now = ((now * 31 + s.ID) * 31 + s.Tile.tileId) * 31 + s.Faction.loadID * 2 + (s.HasMap ? 1 : 0); }
            }
            if (now == drawnTowns) return;
            drawnTowns = now;
            foreach (People p in peoples.Values) Free(p);
            peoples.Clear(); towns.Clear(); order.Clear();
            hover = holoOf = null;
            placedFor = Vector4.zero;
            Vector3 sun = RM_WorldPeaks.SubstellarDir().normalized;
            foreach (Settlement s in all)
            {
                if (s.Faction == null || s.Tile.Layer != pl) continue;
                bool own = s.Faction.IsPlayer;
                RM_SettlementLookDef l = LookOf(s.Faction);
                object key = own ? "own" : (object)l ?? s.Faction.def.FactionIcon;
                if (!peoples.TryGetValue(key, out People p)) peoples[key] = p = NewPeople(l, s.Faction, own);
                var t = new Town
                {
                    s = s, p = p, at = pl.GetTileCenter(s.Tile).normalized, own = own, ring = own || s.HasMap, built = p.town != null,
                    number = s.Tile.tileId * 7919L % 9973 / 9973f, faded = -1.0,
                };
                float light = 0.5f + 0.5f * Vector3.Dot(t.at, sun);                                       // the same night as in the shaders
                t.dark = 1f - Mathf.SmoothStep(0f, 1f, Mathf.InverseLerp(0.44f, 0.54f, light));
                p.towns.Add(t); towns[s] = t; order.Add(t);
            }
            order.Sort((a, b) => a.s.ID.CompareTo(b.s.ID));
            Part();
            foreach (People p in peoples.Values) if (p.town != null) p.tiles = TilesOf(p, pl);
        }

        // From afar one seal stands for its neighbours of the same people, by the rule of the signs of marked places. The player's own, and one whose map
        // is open, always stand; the others give way to them.
        static void Part()
        {
            double[] At(Town t) => new double[] { t.at.x, t.at.y, t.at.z };
            List<Town> rest = order.Where(t => !t.ring).ToList();
            double[] parts = RM_KnownPlacesKernel.Part(rest.Select(At).ToList(), rest.Select(t => t.s.Faction.GetUniqueLoadID()).ToList(), order.Where(t => t.ring).Select(At).ToList());
            foreach (Town t in order) { t.parts = float.PositiveInfinity; t.turn = t.s.Tile.tileId * 0.6180339887498949 % 1.0; }      // the golden section spreads them evenly
            for (int i = 0; i < rest.Count; i++) rest[i].parts = (float)parts[i];
        }

        // the triangles between the centres of the tiles round each town
        static Mesh TilesOf(People p, PlanetLayer pl)
        {
            V.Clear(); A.Clear(); B.Clear(); C.Clear(); T.Clear();
            var nbs = new List<PlanetTile>();
            var near = new Dictionary<int, int[]>();
            int[] Near(int i)
            {
                if (near.TryGetValue(i, out int[] o)) return o;
                pl.GetTileNeighbors(i, nbs);
                return near[i] = nbs.Select(x => x.tileId).ToArray();
            }
            foreach (Town town in p.towns)
            {
                Vector3 up = town.at, east = Vector3.Cross(up, Vector3.up);                              // as they stand on the screen: RM_WorldLooks.Globe.Frame
                if (east.sqrMagnitude < 1e-7f) east = Vector3.right;
                east.Normalize();
                Vector3 north = Vector3.Cross(east, up);
                int mid = town.s.Tile.tileId;
                Color land = RM_WorldLooks.Shown(pl[mid].PrimaryBiome);
                var round = new List<int> { mid };
                var corner = new Dictionary<int, int> { { mid, V.Count } };
                for (int ring = 0, from = 0; ring < Rings; ring++)
                    for (int end = round.Count; from < end; from++)
                        foreach (int b in Near(round[from])) if (!corner.ContainsKey(b)) { corner[b] = V.Count + round.Count; round.Add(b); }
                foreach (int i in round)
                {
                    Vector3 n = pl.GetTileCenter(i).normalized;
                    float cos = Mathf.Clamp(Vector3.Dot(n, up), -1f, 1f), r = Mathf.Acos(cos) / tileWidth;
                    Vector3 way = (n - cos * up).normalized;
                    V.Add(n * (radius + lift));
                    A.Add(new Vector4(r * Vector3.Dot(way, east), r * Vector3.Dot(way, north), i == mid || !pl[i].WaterCovered ? 1f : 0f, 0f));
                    B.Add(new Vector4(town.number, 0f, 0f, 0f));
                    C.Add(land);
                    foreach (int a in Near(i))
                    {
                        if (a < i || !corner.ContainsKey(a)) continue;
                        foreach (int b in Near(i)) if (b > a && corner.ContainsKey(b) && Array.IndexOf(Near(a), b) >= 0) { T.Add(corner[i]); T.Add(corner[a]); T.Add(corner[b]); }
                    }
                }
            }
            return Fill(new Mesh());
        }

        static Mesh Fill(Mesh m)
        {
            m.Clear();
            m.SetVertices(V); m.SetColors(C); m.SetUVs(0, A); m.SetUVs(1, B); m.SetTriangles(T, 0);
            m.RecalculateBounds();
            return m;
        }

        // ---------------------------------------------------------------- each drawn frame of the planet
        static void DrawPostfix()
        {
            if (!RM_BiomesSettings.worldSettlements && !wasOn && !tellGame) return;
            if (On != wasOn || tellGame)                                                                    // the flat icons of the game come or go
            {
                wasOn = On; tellGame = false; placedFor = Vector4.zero;
                Find.World.renderer.Notify_StaticWorldObjectPosChanged();
            }
            if (!Drawing) { hover = holoOf = null; holoShow = 0f; return; }
            long start = System.Diagnostics.Stopwatch.GetTimestamp();
            try { Draw(); }
            catch (Exception e) { Fail(e); }
            frameMs = Mathf.Lerp(frameMs, (System.Diagnostics.Stopwatch.GetTimestamp() - start) * 1000f / System.Diagnostics.Stopwatch.Frequency, 0.05f);
        }

        static void Draw()
        {
            TryLayer(out WorldDrawLayer_Terrain layer);
            if (layer.Dirty) return;
            Follow(layer.planetLayer);
            Transform cam = Find.WorldCamera.transform;
            Vector3 from = cam.position - layer.Position;
            Town under = Under(layer.planetLayer);
            float step = Time.unscaledDeltaTime;
            bool changed = fading;
            long hidden = 0;                                           // a press of the game's button that hides the icons moves nothing else
            foreach (Town t in order) hidden = unchecked(hidden * 31 + (ExpandableWorldObjectsUtility.HiddenByRules(t.s) ? 2 : 1));
            if (hidden != hiddenFor) { hiddenFor = hidden; changed = true; }
            if (under != null && under != holoOf) { holoOf = under; holoShow = forced >= 0 ? 1f : 0.3f; changed = true; nameOf = null; }
            float want = under != null ? 1f : 0f, was = holoShow;
            holoShow = Mathf.MoveTowards(holoShow, want, step / 0.13f);
            if (holoShow <= 0f) holoOf = null;
            changed |= was != holoShow || under != hover;
            hover = under;
            var now = new Vector4(from.x, from.y, from.z, Screen.height * 10000f + Screen.width);
            bool down = PlanetLayer.Selected == layer.planetLayer;
            if (changed || down != placedDown || now != placedFor || Quaternion.Angle(cam.rotation, placedTurn) > 0.0001f) Place(from, cam, now, down, step);

            float clock = RM_WorldSeaLooks.Now, windows = RM_WorldEffects.TownLight();
            Vector3 at = layer.Position;
            foreach (People p in peoples.Values)
            {
                if (p.tiles != null && townShare > 0.003f)
                {
                    var show = new Vector4(townShare, clock, windows, 0f);
                    p.ground.SetVector(ShowId, show);
                    p.town.SetVector(ShowId, show);
                    Graphics.DrawMesh(p.tiles, at, Quaternion.identity, p.ground, WorldCameraManager.WorldLayer);
                    Graphics.DrawMesh(p.tiles, at, Quaternion.identity, p.town, WorldCameraManager.WorldLayer);
                }
                if (p.seals == null || p.seals.vertexCount == 0) continue;
                p.seal.SetVector(ShowId, new Vector4(1f, clock, windows, p.look == null ? 1f : 0f));
                Graphics.DrawMesh(p.seals, at, Quaternion.identity, p.seal, WorldCameraManager.WorldLayer);
            }
            if (holoOf == null || holoMesh == null) return;
            holo.SetVector(ShowId, new Vector4(Mathf.SmoothStep(0f, 1f, holoShow), clock, 0f, 0f));
            holo.SetVector(NameId, new Vector4(nameSize.x * Prefs.UIScale / 2f / signPx, nameSize.y * Prefs.UIScale / 2f / signPx, holoSide, nameShift));
            Graphics.DrawMesh(holoMesh, at, Quaternion.identity, holo, WorldCameraManager.WorldLayer);
        }

        static float Radius(Town t) => t.own ? ownPx : sealPx;
        static float Shape(Town t) => Radius(t) * (t.built ? Mathf.Lerp(0.6f, 1f, sealShare) : 1f);               // it grows as it comes

        // The marks of this camera: which seals stand, how large they are, and the meshes that face it. A seal stands on its tile and nowhere else. Which
        // ones stand hangs on the height and on how the ground faces the camera; a seal that comes or goes takes a fifth of a second and never rests between.
        static void Place(Vector3 from, Transform cam, Vector4 now, bool down, float step)
        {
            placedFor = now; placedTurn = cam.rotation; placedDown = down;
            height = Screen.height;
            focal = height / 2f / Mathf.Tan(Find.WorldCamera.fieldOfView * Mathf.Deg2Rad / 2f);
            float far = from.magnitude;
            townShare = down ? 1f - Smooth(townFrom, townGone, far) : 0f;
            sealShare = Smooth(sealFrom, sealWhole, far);
            float full = Mathf.Max(sealSize * height, 30f * Prefs.UIScale) / 2f * (float)RM_WorldZoomKernel.Shrink(far);
            sealPx = full;
            ownPx = Mathf.Max(full * 1.12f, ownLeast * Prefs.UIScale);
            tilePx = tileWidth * radius * focal / Mathf.Max(1f, far - radius);
            townPx = tilePx * 0.8f;
            double reach = RM_WorldZoomKernel.Reach(far);
            Vector3 toward = from / far, right = cam.right, up = cam.up, ahead = cam.forward;
            float rim = radius / far, disc = focal * Mathf.Tan(Mathf.Asin(Mathf.Min(0.999f, rim)));
            shown.Clear();
            fading = false;
            foreach (Town t in order)
            {
                Vector3 d = t.at * radius - from;
                t.depth = Vector3.Dot(d, ahead);
                t.near = t.seal = 0f;
                if (t.depth <= 1f || Vector3.Dot(t.at, toward) <= rim) { t.faded = -1.0; continue; }                    // behind the planet
                t.spot = new Vector2(Vector3.Dot(d, right), Vector3.Dot(d, up)) / t.depth * focal;
                t.near = Smooth(0.2f, 1.2f, (disc - t.spot.magnitude) / Radius(t));                                  // at the rim it goes: each is wholly on the planet
                // a seal is whole or gone: one that stands wholly on the planet, whose turn to go has not come, and that no neighbour stands for
                bool on = down && disc - t.spot.magnitude >= 1.05f * Radius(t) && RM_WorldZoomKernel.Stays(far, t.turn);
                double stands = t.own ? 1.0 : !on ? 0.0 : t.ring ? 1.0 : RM_KnownPlacesKernel.Shows(t.parts, reach, RM_WorldZoomKernel.Faces(Vector3.Dot(t.at, toward), far));
                t.faded = RM_KnownPlacesKernel.Fade(t.faded, stands, step);
                fading |= t.faded > 0.0 && t.faded < 1.0;
                float share = t.built ? sealShare : 1f;
                if (ExpandableWorldObjectsUtility.HiddenByRules(t.s)) share = t.built ? 0f : 1f - sealShare;     // the button of the game that hides them: from afar
                t.seal = share * (t.own ? t.near : 1f) * (float)t.faded;
                if (t.seal > 0.003f) shown.Add(t);
            }
            foreach (Town t in order) t.under = t.near > 0f && t.seal <= 0.4f && shown.Any(o => o.seal > 0.4f && (o.spot - t.spot).magnitude < Radius(o) + tilePx * 0.4f);
            PlaceHologram(far);

            foreach (People p in peoples.Values)
            {
                V.Clear(); A.Clear(); B.Clear(); C.Clear(); T.Clear();
                foreach (Town t in p.towns)
                {
                    float show = t.seal * (UnderHologram(t) ? 1f - holoShow : 1f);
                    if (show <= 0.003f) continue;
                    Quad(from, right, up, t, t.spot, Shape(t), new Rect(-SealQuad, -SealQuad, 2f * SealQuad, 2f * SealQuad),
                        show, t.dark, new Vector4(t.ring ? 1f : 0f, -t.spot.x / Shape(t), -t.spot.y / Shape(t), disc / Shape(t)), t.s.Faction.Color);
                }
                if (T.Count == 0 && p.seals == null) continue;
                p.seals = Fill(p.seals ?? new Mesh());
            }

            if (holoOf == null) return;
            if (holo == null) holo = NewMaterial("RM_WorldSettleHolo", sealQueue + 2);
            holo.SetTexture("_Sign", holoOf.p.sign != null ? holoOf.p.sign : BaseContent.WhiteTex);
            holo.SetVector(HoloId, Four(holoOf.p.look?.hologram ?? Color.Lerp(holoOf.s.Faction.Color, Color.white, 0.35f), 1f));
            V.Clear(); A.Clear(); B.Clear(); C.Clear(); T.Clear();
            float wide = Mathf.Max(1.05f, holoHalf * 1.90f + 0.35f) + Mathf.Abs(nameShift), foot = Shape(holoOf) * (holoOf.ring ? 1.22f : 1f) / signPx;
            Quad(from, right, up, holoOf, holoAt, signPx, new Rect(-wide, -0.6f, 2f * wide, NameAt + 1.40f), 1f, holoOf.dark, new Vector4(holoOf.seal, foot, 0f, 0f), Color.white, holoSide);
            holoMesh = Fill(holoMesh ?? new Mesh());
        }

        // Where the hologram stands: on the settlement, whether its town, its seal or nothing of it is seen there.
        static void PlaceHologram(float far)
        {
            if (holoOf == null) return;
            holoAt = holoOf.spot;
            signPx = Mathf.Max(height * Mathf.Lerp(signClose, signFar, Mathf.InverseLerp(140f, 400f, far)), 52f * Prefs.UIScale);
            if (nameOf == null) nameSize = new Vector2(holoOf.s.LabelCap.Length * 11f, 28f);                // until the interface has measured it
            holoHalf = nameSize.x * Prefs.UIScale / 2f / signPx;
            float side = Screen.width / 2f / signPx, x = holoAt.x / signPx;
            holoSide = holoAt.y + (NameAt + 0.45f) * signPx > height / 2f - 60f * Prefs.UIScale ? -1f : 1f;           // no room above it: it hangs below the town
            nameShift = Mathf.Clamp(x, -side + holoHalf + 0.2f, Mathf.Max(-side + holoHalf + 0.2f, side - holoHalf - 0.2f)) - x;   // the name stays on the screen
        }

        // A seal behind the sign or the name leaves while they are there: half a seal beside them reads as a fault. The mouse still finds it.
        static bool UnderHologram(Town t)
        {
            if (holoOf == null || t == holoOf || t.own) return false;
            return InHologram(t.spot, Radius(t));
        }

        // A round thing on the screen, of this radius, in the way of the sign, the name or the beam.
        static bool InHologram(Vector2 at, float r)
        {
            Vector2 d = (at - holoAt) / signPx;
            d.y *= holoSide;
            r /= signPx;
            return (d - new Vector2(0f, SignUp)).magnitude < 0.55f + 0.8f * r || Mathf.Abs(d.x - nameShift) < holoHalf + 0.8f * r && Mathf.Abs(d.y - NameAt) < 0.36f + 0.9f * r
                || Mathf.Abs(d.x) < 0.8f * r && d.y > 0f && d.y < SignUp;                                                   // the sign, the name, the beam
        }

        /// <summary>A sign of another kind on the globe (RM_PlaceSigns), which lies on the ground under everything of ours: it goes to the edge of the seal or
        /// town that it would cover. c = its middle and half = half its width, in points of the interface, y down. False: it has no room, or from afar a hologram
        /// stands there; then it is not drawn.</summary>
        public static bool StepAside(ref Vector2 c, float half)
        {
            if (!Drawing || placedFor == Vector4.zero) return true;
            float scale = Prefs.UIScale, w = Screen.width / 2f, h = Screen.height / 2f, r = half * scale;
            var p = new Vector2(c.x * scale - w, h - c.y * scale);
            if (townShare < 0.5f && holoOf != null && InHologram(p, r)) return false;                           // close by the hologram stands over it as over the land
            for (int round = 0; round < 5; round++)
            {
                bool calm = true;
                foreach (Town t in order)
                {
                    if (t.near <= 0.3f) continue;
                    bool seal = t.seal > 0.4f;
                    if (!seal && (!t.built || townShare < 0.1f)) continue;                                     // nothing of it is seen here
                    float keep = (seal ? Radius(t) * (t.ring ? 1.25f : 1.03f) : townPx * 0.45f) + r * 0.85f;
                    Vector2 d = p - t.spot;
                    if (d.x >= keep || d.x <= -keep || d.y >= keep || d.y <= -keep) continue;
                    float l = d.magnitude;
                    if (l >= keep - 0.5f) continue;
                    p += (l > 0.01f ? d / l : new Vector2(0.71f, -0.71f)) * (keep - l);
                    calm = false;
                }
                if (!calm) continue;
                c = new Vector2((p.x + w) / scale, (h - p.y) / scale);
                return true;
            }
            return false;
        }

        static float Smooth(float a, float b, float x) => Mathf.SmoothStep(0f, 1f, Mathf.InverseLerp(a, b, x));

        // A picture that faces the camera at the depth of its town. unit = the points on the screen that 1 of its own places takes.
        static void Quad(Vector3 from, Vector3 right, Vector3 up, Town t, Vector2 mid, float unit, Rect r, float show, float dark, Vector4 more, Color c, float side = 1f)
        {
            float world = t.depth / focal;
            Vector3 p = t.at * radius + (right * (mid.x - t.spot.x) + up * (mid.y - t.spot.y)) * world;
            int at = V.Count;
            for (int k = 0; k < 4; k++)
            {
                float x = k == 0 || k == 3 ? r.xMin : r.xMax, y = k < 2 ? r.yMin : r.yMax;
                V.Add(p + (right * x + up * (y * side)) * (unit * world));
                A.Add(new Vector4(x, y, show, dark));
                B.Add(more);
                C.Add(c);
            }
            T.Add(at); T.Add(at + 1); T.Add(at + 2); T.Add(at); T.Add(at + 2); T.Add(at + 3);
        }

        // ---------------------------------------------------------------- the mouse
        static Town Under(PlanetLayer pl)
        {
            if (forced >= 0) return order.Find(t => t.s.Tile.tileId == forced);
            Vector2 mouse = UI.MousePositionOnUIInverted;
            if (Find.WindowStack.GetWindowAt(mouse) != null || RM_WorldAsteroids.UnderMouse) return null;
            Vector2 m = UI.MousePositionOnUI * Prefs.UIScale - new Vector2(Screen.width, Screen.height) / 2f;
            Town best = null;
            float near = float.MaxValue;
            foreach (Town t in shown)
            {
                float d = (t.spot - m).magnitude;
                if (t.seal > 0.4f && d < Radius(t) && d < near) { best = t; near = d; }
            }
            if (best != null) return best;
            PlanetTile tile = GenWorld.MouseTile();
            if (!tile.Valid || tile.Layer != pl) return null;
            foreach (Town t in order) if (t.s.Tile == tile && t.near > 0f && !t.under) return t;
            return null;
        }

        // The name, in the game's own font over the dark of the hologram.
        static void NameOnGUI()
        {
            if (holoOf == null || holoShow <= 0f || !Drawing || holoOf.s.Destroyed) return;
            string name = holoOf.s.LabelCap;
            GameFont font = Text.Font; TextAnchor anchor = Text.Anchor; Color was = GUI.color; bool wrap = Text.WordWrap;
            Text.Font = GameFont.Medium; Text.Anchor = TextAnchor.MiddleCenter; Text.WordWrap = false;
            if (nameOf != name) { nameOf = name; nameSize = Text.CalcSize(name); placedFor = Vector4.zero; }
            Vector2 at = holoOf.s.ScreenPos() + new Vector2(nameShift, -NameAt * holoSide) * signPx / Prefs.UIScale;
            var r = new Rect(at.x - nameSize.x / 2f - 12f, at.y - nameSize.y / 2f - 4f, nameSize.x + 24f, nameSize.y + 8f);
            float show = Mathf.SmoothStep(0f, 1f, holoShow);
            GUI.color = new Color(0f, 0f, 0f, 0.55f * show);
            for (int i = 0; i < 9; i++) if (i != 4) Widgets.Label(new Rect(r.x + i % 3 - 1f, r.y + i / 3 - 1f, r.width, r.height), name);
            Color c = Color.Lerp(holoOf.p.look?.hologram ?? holoOf.s.Faction.Color, Color.white, 0.55f);
            c.a = show;
            GUI.color = c;
            Widgets.Label(r, name);
            GUI.color = was; Text.Font = font; Text.Anchor = anchor; Text.WordWrap = wrap;
        }

        // ---------------------------------------------------------------- bridge helpers (jawa/static_call)
        /// <summary>"on" with "true" or "false": the switch in Mod Settings. "hover" with the tile of a settlement: the hologram stands there, or "" for
        /// the mouse again. "where" with a tile: where it is seen. "find" with a tile: what the game finds there. "bases": the button that hides settlements. Not saved until the settings are written.</summary>
        public static string Switch(string what, string value)
        {
            if (what == "on") RM_BiomesSettings.worldSettlements = bool.Parse(value);
            else if (what == "hover") { forced = value.NullOrEmpty() ? -1 : int.Parse(value, CultureInfo.InvariantCulture); return "hover " + forced; }
            else if (what == "bases") { bool was = Find.PlaySettings.showBasesExpandingIcons; Find.PlaySettings.showBasesExpandingIcons = bool.Parse(value); return was ? "true" : "false"; }   // the button of the game
            else if (what == "where")
            {
                int tile = int.Parse(value, CultureInfo.InvariantCulture);
                Town t = order.Find(o => o.s.Tile.tileId == tile);
                if (t == null) return "no settlement of ours on tile " + tile;
                Rect r = ExpandableWorldObjectsUtility.ExpandedIconScreenRect(t.s);
                return string.Format(CultureInfo.InvariantCulture, "x={0:0.0} y={1:0.0} size={2:0.0} seal={3:0.00} town={4:0.00} near={5:0.00} dark={6:0.00} under={7} name={8}",
                    r.center.x * Prefs.UIScale, r.center.y * Prefs.UIScale, r.width * Prefs.UIScale, t.seal, t.built ? townShare : 0f, t.near, t.dark, t.under ? 1 : 0, t.s.LabelCap);
            }
            else if (what == "find")
            {
                // what the game itself finds under a mouse on the picture of this settlement, in its middle and near its edge
                Town t = order.Find(o => o.s.Tile.tileId == int.Parse(value, CultureInfo.InvariantCulture));
                if (t == null) return "no settlement of ours on tile " + value;
                Rect r = ExpandableWorldObjectsUtility.ExpandedIconScreenRect(t.s);
                // an asteroid that stands before it takes the first click, and the next click goes on to what lies behind it
                string At(float x) { List<WorldObject> l = GenWorldUI.WorldObjectsUnderMouse(new Vector2(r.center.x + x * r.width, UI.screenHeight - r.center.y)).Where(o => !RM_WorldZoom.InSpace(o)).ToList(); return l.Count == 0 ? "nothing" : l[0].LabelCap; }
                return t.s.LabelCap + " | " + At(0f) + " | " + At(0.4f);
            }
            else return "no such switch: " + what + ". " + Info();
            return Info();
        }

        public static string Info()
        {
            var sb = new StringBuilder("on=" + RM_BiomesSettings.worldSettlements + " ready=" + ready + " drawing=" + Drawing + " towns=" + order.Count + " with a town=" + order.Count(t => t.built)
                + " own=" + order.Count(t => t.own) + " seals shown=" + shown.Count + " under the mouse=" + (hover?.s.LabelCap ?? "-") + string.Format(CultureInfo.InvariantCulture, " processor={0:0.000} ms | ", frameMs) + lastBuild + " | ");
            foreach (KeyValuePair<object, People> p in peoples) sb.Append(p.Value.look?.defName ?? (p.Key as string ?? "icon " + (p.Key as Texture)?.name)).Append(':').Append(p.Value.towns.Count).Append(' ');
            return sb.ToString();
        }

        /// <summary>For the live proof: which settlements have a seal in this view, by tile, with how strongly it is drawn and how wide it is in points of the
        /// screen; before them whether one still comes or goes, and how wide the planet is.</summary>
        public static string Standing() => string.Format(CultureInfo.InvariantCulture, "height={0:0.0} fading={1} planet={2:0}", RM_WorldZoom.Height, fading,
                2f * focal / Mathf.Sqrt(Mathf.Max(1e-4f, RM_WorldZoom.Height * RM_WorldZoom.Height / (radius * radius) - 1f)))
            + string.Concat(shown.Where(t => t.seal > 0.02f).OrderBy(t => t.s.Tile.tileId).Select(t => string.Format(CultureInfo.InvariantCulture, " {0}{1}:{2:0.00}:{3:0.0}",
                t.s.Tile.tileId, t.own ? "own" : "", t.seal, 2f * Shape(t))));

        /// <summary>The seals that stand now, on the planet: xyz from its middle (radius 1), w = half the width of the seal in that measure. False: the marks of
        /// settlements are the icons of the game, and nobody here knows them.</summary>
        public static bool Standing(List<Vector4> to)
        {
            if (!Drawing) return false;
            foreach (Town t in shown) if (t.seal > 0.02f) to.Add(new Vector4(t.at.x, t.at.y, t.at.z, Shape(t) * t.depth / focal / radius));
            return true;
        }

        /// <summary>For the live proof: how many pairs of seals touch, how many hang over the rim of the planet, and how many signs of marked places lie on a seal.</summary>
        public static string Crowd()
        {
            int touch = 0, over = 0;
            float rim = radius / Mathf.Max(radius, new Vector3(placedFor.x, placedFor.y, placedFor.z).magnitude), disc = focal * Mathf.Tan(Mathf.Asin(Mathf.Min(0.999f, rim)));
            for (int i = 0; i < shown.Count; i++)
            {
                if (shown[i].seal < 0.5f) continue;
                if (shown[i].spot.magnitude + Radius(shown[i]) * 0.5f > disc + 1f) over++;
                for (int j = 0; j < i; j++)
                    if (shown[j].seal >= 0.5f && (shown[i].spot - shown[j].spot).magnitude < Radius(shown[i]) + Radius(shown[j]) - 1f) touch++;
            }
            float scale = Prefs.UIScale;
            int covered = RM_PlaceSigns.Drawn.Count(r => shown.Any(t => t.seal > 0.4f
                && (new Vector2(r.center.x * scale - Screen.width / 2f, Screen.height / 2f - r.center.y * scale) - t.spot).magnitude < Radius(t)));
            return "seals=" + shown.Count + " touch=" + touch + " over=" + over + " signs=" + RM_PlaceSigns.Drawn.Count + " covered=" + covered;
        }
    }
}
