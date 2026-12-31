using System;
using System.Collections.Generic;
using System.Globalization;
using System.Linq;
using System.Reflection;
using HarmonyLib;
using RimWorld;
using RimWorld.Planet;
using UnityEngine;
using Verse;

namespace RimMandrake.Biomes
{
    // The signs of the marked places on the globe, and what the tile says of them. Page: design/specs/2026-12-30-marked-places/boundary.md.
    // A sign is a small painted thing that lies in the land: a flat picture on the ground, lit as the ground is, under the marks of settlements, the marks
    // of the game and the names (the user, 2026-12-31, of the flat icons before it: "They now seem quite discordant with the painterly beauty of everything else.").
    // From afar the globe is a picture first: one sign stands for its neighbours of the same family, and it gives way to the seal of a settlement. Closer,
    // each sign parts from the others; from the height 170 down every known place has its own. There it is as large as its land, in the place of the
    // landform of the look. RimWorld 1.6 has no shader of a mod: there the interface draws the same pictures.
    [StaticConstructorOnStartup]
    public static class RM_PlaceSigns
    {
        public const float SizeFar = 0.038f, SizeLeast = 27f;    // from afar: of the height of the window, and at least so many points; from the height 380 up it shrinks with the planet, as a seal does
        public const float OnGround = 0.62f;                     // close by: in widths of a tile
        public const float MidX = 0.40f, MidY = 0.50f, Box = 0.70f;      // on each picture: where the middle of the thing stands, and how much of the picture its box takes (method/bake.py)
        const float Lean = 0.4f;                                 // at the rim of the planet it leans so much toward the camera
        const int Queue = 3547;                                  // over the land, the roads, the mountain and the clouds; under the marks of the game (3550) and the names (3610)
        public static readonly List<Rect> Drawn = new List<Rect>();      // where the signs of the last frame stand

        /// <summary>The same on the planet: xyz from its middle (radius 1), w = half the width of the sign in that measure. The names keep clear of them.</summary>
        public static readonly List<Vector4> Standing = new List<Vector4>();

        static RM_KnownPlaces.Place under;                       // the sign under the mouse in the last frame that was drawn
        static int underAt = -1;
        static readonly HashSet<int> taken = new HashSet<int>();

        // one picture, its material and its mesh; for a kind and for its spent form
        sealed class Picture
        {
            public Texture2D tex;
            public Material mat;
            public Mesh mesh;
            public readonly List<Vector3> v = new List<Vector3>();
            public readonly List<Vector4> a = new List<Vector4>(), b = new List<Vector4>();
            public readonly List<Color> c = new List<Color>();
            public readonly List<int> t = new List<int>();
        }
        static readonly Dictionary<string, Picture> pictures = new Dictionary<string, Picture>();

        static RM_PlaceSigns()
        {
            var h = new Harmony("mandrake.rm.biomes.markedplaces");
            try
            {
                RM_KnownPlaces.Patch(h);
                RM_PlaceStock.Patch(h);
                h.Patch(AccessTools.Method(typeof(ExpandableWorldObjectsUtility), "ExpandableWorldObjectsOnGUI"), prefix: new HarmonyMethod(typeof(RM_PlaceSigns), nameof(OnGUI)));
                if (RM_WorldLooks.CanDraw)               // after the settlements of this frame: a sign steps aside for them
                    h.Patch(AccessTools.Method(typeof(WorldRenderer), nameof(WorldRenderer.DrawWorldLayers)), postfix: new HarmonyMethod(typeof(RM_PlaceSigns), nameof(DrawPostfix)) { priority = Priority.Last + 1 });          // and before the names, which keep clear of the signs
                h.Patch(AccessTools.Method(typeof(WorldDrawLayer_Landmarks), "DrawStandard"), prefix: new HarmonyMethod(typeof(RM_PlaceSigns), nameof(OwnLandform)));
                h.Patch(AccessTools.Method(typeof(GenWorld), "MouseTile"), postfix: new HarmonyMethod(typeof(RM_PlaceSigns), nameof(TileOfSign)));
                h.Patch(AccessTools.PropertyGetter(typeof(WorldInspectPane), "TileInspectString"), postfix: new HarmonyMethod(typeof(RM_PlaceSigns), nameof(Pane)));
                h.Patch(AccessTools.Method(typeof(WITab_Terrain), "ListGeometricDetails"), postfix: new HarmonyMethod(typeof(RM_PlaceSigns), nameof(Tab)));
            }
            catch (Exception e) { Log.Error(RM_BiomesMod.LogPrefix + "the marked places of the world map do not work in this version of the game: " + e); }
        }

        static RM_FoundPlacesDef Text => DefDatabase<RM_FoundPlacesDef>.AllDefsListForReading[0];

        // ---------------------------------------------------------------- which signs part at which height
        static readonly List<RM_KnownPlaces.Place> places = new List<RM_KnownPlaces.Place>();      // the known ones, and for each at the same index:
        static readonly List<string> families = new List<string>();                                // its family and state,
        static readonly List<Picture> painted = new List<Picture>();                               // its picture,
        static double[] parts = new double[0];                                                     // and the reach at which it parts from its neighbours
        static double[] faded = new double[0];                                                     // how strongly it was drawn last; below 0: not yet
        static long partsFor;

        static void Gather(RM_KnownPlaces k, PlanetLayer pl)
        {
            long now = RM_KnownPlaces.Version;
            foreach (RM_KnownPlaces.Place p in k.Places)
            {
                RM_PlaceState s = k.StateOf(p);
                if (s != RM_PlaceState.Unknown) unchecked { now = ((now * 31 + p.tile.tileId) * 31 + p.kind.order) * 31 + (int)s; }
            }
            List<Settlement> all = Find.WorldObjects.Settlements;
            for (int i = 0; i < all.Count; i++) if (all[i].Tile.Layer == pl) unchecked { now = now * 31 + all[i].Tile.tileId; }
            if (now == partsFor) return;
            places.Clear(); families.Clear(); painted.Clear();
            foreach (RM_KnownPlaces.Place p in k.Places.OrderByDescending(p => p.famous).ThenBy(p => p.kind.order).ThenBy(p => p.tile.tileId))
            {
                RM_PlaceState s = k.StateOf(p);
                if (s == RM_PlaceState.Unknown) continue;
                places.Add(p);
                families.Add(p.kind.sign + (s == RM_PlaceState.Spent ? "_Spent" : ""));
                painted.Add(PictureOf(p.kind.picture + (s == RM_PlaceState.Spent ? "_Spent" : "")));
            }
            parts = RM_KnownPlacesKernel.Part(places.Select(p => p.at).ToList(), families,
                all.Where(o => o.Tile.Layer == pl).Select(o => RM_KnownPlaces.Direction(pl.GetTileCenter(o.Tile))).ToList());
            faded = Enumerable.Repeat(-1.0, places.Count).ToArray();
            partsFor = now;
        }

        // ---------------------------------------------------------------- the pictures
        static bool failed;                                      // ours cannot be drawn on the ground: the interface draws them, and the landforms come back

        /// <summary>The signs lie on the ground of this game, and are not drawn by the interface.</summary>
        static bool OnTheGround => RM_WorldLooks.CanDraw && !failed;

        /// <summary>A painted sign stands on this tile close by: the look leaves its own landform out, or the place would be there twice.</summary>
        public static bool Paints(PlanetTile tile)
        {
            if (!OnTheGround || !RM_BiomesSettings.placesSigns) return false;
            RM_KnownPlaces k = RM_KnownPlaces.Of;
            RM_KnownPlaces.Place p = k?.At(tile);
            return p != null && k.StateOf(p) != RM_PlaceState.Unknown;
        }

        // the same for the landform of the game itself, where no painted look is chosen
        static bool OwnLandform(Landmark landmark, PlanetTile tile) => landmark?.def == null || !RM_KnownPlaces.Marks(landmark.def) || !Paints(tile);

        static Picture PictureOf(string path)
        {
            if (pictures.TryGetValue(path, out Picture p)) return p;
            return pictures[path] = new Picture { tex = ContentFinder<Texture2D>.Get(path) };
        }

        static object lightOf;                                   // the look that the materials have their light from
        static void Light()
        {
            RM_WorldLookTable.Look look = RM_WorldLooks.Chosen();
            object now = look ?? (object)RM_WorldLooks.Today;
            foreach (Picture p in pictures.Values)
            {
                if (p.mat != null && lightOf == now) continue;
                if (p.mat != null) UnityEngine.Object.Destroy(p.mat);
                Shader shader = RM_WorldSeaLooks.Ours("RM_WorldPlaceSign");
                if (shader == null) throw new InvalidOperationException("no shader RM_WorldPlaceSign");
                p.mat = new Material(shader) { renderQueue = Queue, color = Color.white };
                p.mat.SetTexture("_MainTex", p.tex);
                p.mat.SetVector("_Show", new Vector4(1f, 0f, 1f, 0f));
                p.mat.SetVector("_Land", new Vector4(0f, 0f, look != null ? 1f : 0f, 0f));
                if (look == null) continue;
                RM_WorldLooks.Grade(p.mat, look);
                p.mat.color = Color.Lerp(Color.white, RM_WorldLooks.V(look["grade"].Triple("cast"), 1f), 0.5f);      // as on a town
            }
            lightOf = now;
        }

        // ---------------------------------------------------------------- drawing
        static float sizeFar, lastReach;                         // of the last frame; sizeFar = the size of a sign from afar, in points
        static readonly List<int> stand = new List<int>();       // the places whose signs stand in it, like Drawn
        static int onScreen, fading;                             // the known places on the near side in the window, and the signs that are neither whole nor gone

        static void Clear() { Drawn.Clear(); Standing.Clear(); stand.Clear(); under = null; onScreen = fading = 0; }

        static bool Here(out RM_KnownPlaces k, out PlanetLayer pl)
        {
            k = RM_KnownPlaces.Of; pl = PlanetLayer.Selected;
            return k != null && RM_BiomesSettings.placesSigns && pl == Find.WorldGrid.Surface && !WorldRendererUtility.WorldBackgroundNow;
        }

        // each drawn frame of the planet
        static void DrawPostfix()
        {
            if (!OnTheGround) return;
            Clear();
            if (!Here(out RM_KnownPlaces k, out PlanetLayer pl)) return;
            try
            {
                Gather(k, pl);
                Light();
                Place(pl, true);
                foreach (Picture p in pictures.Values)
                {
                    if (p.t.Count == 0) continue;
                    if (p.mesh == null) p.mesh = new Mesh();
                    p.mesh.Clear();
                    p.mesh.SetVertices(p.v); p.mesh.SetColors(p.c); p.mesh.SetUVs(0, p.a); p.mesh.SetUVs(1, p.b); p.mesh.SetTriangles(p.t, 0);
                    p.mesh.RecalculateBounds();
                    Graphics.DrawMesh(p.mesh, pl.Origin, Quaternion.identity, p.mat, WorldCameraManager.WorldLayer);
                }
            }
            catch (Exception e)
            {
                failed = true;
                Log.ErrorOnce(RM_BiomesMod.LogPrefix + "the signs of the marked places cannot lie on the ground, the interface draws them: " + e, 0x524d5347);
                RM_KnownPlaces.Redraw();
            }
        }

        static void OnGUI()
        {
            if (Event.current.type != EventType.Repaint) return;
            Color was = GUI.color;
            try
            {
                if (!OnTheGround)
                {
                    Clear();
                    if (!Here(out RM_KnownPlaces k, out PlanetLayer pl)) return;
                    Gather(k, pl);
                    Place(pl, false);
                }
                if (under == null) return;
                Vector2 mouse = Event.current.mousePosition;
                TooltipHandler.TipRegion(new Rect(mouse.x - 2f, mouse.y - 2f, 4f, 4f), Tip(RM_KnownPlaces.Of, under));
            }
            catch (Exception e) { Log.ErrorOnce(RM_BiomesMod.LogPrefix + "the signs of the marked places: " + e, 0x524d5348); }
            finally { GUI.color = was; }
        }

        // Which signs stand, where and how large. onGround: into the meshes; else the interface draws each at once.
        static void Place(PlanetLayer pl, bool onGround)
        {
            foreach (Picture p in pictures.Values) { p.v.Clear(); p.a.Clear(); p.b.Clear(); p.c.Clear(); p.t.Clear(); }
            taken.Clear();
            List<WorldObject> objects = Find.WorldObjects.AllWorldObjects;
            for (int i = 0; i < objects.Count; i++) if (objects[i].def.expandingIcon && objects[i].Tile.Layer == pl) taken.Add(objects[i].Tile.tileId);
            Transform cam = Find.WorldCamera.transform;
            Vector3 origin = pl.Origin, from = cam.position - origin, right = cam.right, up = cam.up, ahead = cam.forward;
            float height = from.magnitude, halfTan = Mathf.Tan(Find.WorldCamera.fieldOfView * Mathf.Deg2Rad / 2f), scale = Prefs.UIScale;
            float focal = Screen.height / 2f / halfTan / scale, tile = OnGround * pl.AverageTileSize;      // in points
            float far = Mathf.Max(SizeFar * Screen.height / scale, SizeLeast) * (float)RM_WorldZoomKernel.Shrink(height), wide = Screen.width / scale, high = Screen.height / scale;
            sizeFar = far;
            float air = RM_WorldZoom.Ground(height);                                               // it fades with the seals: one rule for every mark of the ground
            if (air <= 0f) return;
            // the edge of the planet on the screen: a sign that would hang over it is not drawn
            float mid = Vector3.Dot(-from, ahead), edge = focal * pl.Radius / Mathf.Sqrt(Mathf.Max(height * height - pl.Radius * pl.Radius, 1f));
            Vector2 planet = new Vector2(wide / 2f - Vector3.Dot(from, right) / mid * focal, high / 2f + Vector3.Dot(from, up) / mid * focal);
            lastReach = RM_BiomesSettings.placesThin * (float)RM_KnownPlacesKernel.Reach(height, pl.Radius, halfTan);
            Vector2 mouse = UI.MousePositionOnUIInverted;
            bool free = Find.WindowStack.GetWindowAt(mouse) == null;
            for (int i = 0; i < places.Count; i++)
            {
                RM_KnownPlaces.Place p = places[i];
                Vector3 ground = pl.GetTileCenter(p.tile), d = ground - from;
                if (Vector3.Dot(ground, d) >= 0f) continue;                                     // the far side of the planet
                float depth = Vector3.Dot(d, ahead);
                if (depth <= 1f) continue;
                Vector2 c = new Vector2(wide / 2f + Vector3.Dot(d, right) / depth * focal, high / 2f - Vector3.Dot(d, up) / depth * focal);
                float size = Mathf.Max(far, tile * focal / depth);                              // from afar it keeps its size on the screen, close by its size on the ground
                if (c.x < -size || c.y < -size || c.x > wide + size || c.y > high + size) continue;
                bool inside = c.x >= 0f && c.y >= 0f && c.x <= wide && c.y <= high;
                if (inside) onScreen++;
                double shows = RM_KnownPlacesKernel.Shows(parts[i], lastReach, Vector3.Dot(ground.normalized, (from - ground).normalized));
                if (shows < 0.5 && faded[i] <= 0.0) { faded[i] = 0.0; continue; }
                Vector2 middle = c;
                if (size < 48f && taken.Contains(p.tile.tileId)) c += new Vector2(16f, 16f);    // beside the mark of a settlement, a ship or a caravan; a larger one lies under it
                Vector2 tileAt = c;
                if (!RM_WorldSettlements.StepAside(ref c, size / 2f)) { faded[i] = 0.0; continue; }       // under the marks of settlements: it leaves them free
                shows *= RM_KnownPlacesKernel.GivesWay((c - tileAt).magnitude / size, lastReach);
                if (lastReach > 0f && (c - planet).magnitude + size * 0.6f > edge) shows = 0.0;
                faded[i] = RM_KnownPlacesKernel.Fade(faded[i], shows, Time.unscaledDeltaTime);
                if (faded[i] <= 0.0) continue;
                if (faded[i] < 1.0) fading++;
                var r = new Rect(c.x - size / 2f, c.y - size / 2f, size, size);
                bool over = free && shows >= 0.5 && r.Contains(mouse);
                if (over) { under = p; underAt = Time.frameCount; }
                if (shows >= 0.5 && inside) { Drawn.Add(r); stand.Add(i); }
                if (shows >= 0.5)
                {
                    Vector3 at = (ground + (right * (c.x - middle.x) - up * (c.y - middle.y)) * depth / focal).normalized;
                    Standing.Add(new Vector4(at.x, at.y, at.z, size * depth / focal / 2f / pl.Radius));
                }
                float drawn = over ? size * 1.12f : size;
                if (onGround)
                {
                    float world = depth / focal;
                    Lay(painted[i], ground + (right * (c.x - middle.x) - up * (c.y - middle.y)) * world, (from - ground).normalized, drawn * world, p.tile.Tile, ground, (float)faded[i] * air, over, p.kind.ofItsLand,
                        families[i].EndsWith("_Spent"), 1f - Mathf.InverseLerp(far * 1.2f, far * 3f, size));
                }
                else
                {
                    float light = p.onDaySide ? 1f : 0.62f;
                    GUI.color = new Color(light, light, Mathf.Lerp(light, 1f, 0.2f), (float)faded[i] * air);
                    float all = drawn / Box;
                    GUI.DrawTexture(new Rect(c.x - MidX * all, c.y - MidY * all, all, all), painted[i].tex);
                }
            }
        }

        // One picture on the ground, north up; toward the rim of the planet it leans to the camera, or it would be a line there.
        static void Lay(Picture p, Vector3 mid, Vector3 toCamera, float across, Tile tile, Vector3 onGround, float show, bool over, float ofItsLand, bool spent, float afar)
        {
            Vector3 n = (mid.normalized + toCamera * Lean).normalized, east = Vector3.Cross(n, Vector3.up);
            if (east.sqrMagnitude < 1e-7f) east = Vector3.right;
            east.Normalize();
            Vector3 north = Vector3.Cross(east, n);
            Color land = RM_WorldLooks.Shown(tile.PrimaryBiome, onGround);
            float all = across / Box;
            int at = p.v.Count;
            for (int k = 0; k < 4; k++)
            {
                float x = k == 0 || k == 3 ? 0f : 1f, y = k < 2 ? 1f : 0f;                      // on the picture, from its upper left
                p.v.Add(mid + east * ((x - MidX) * all) + north * ((MidY - y) * all));
                p.a.Add(new Vector4(x, y, show, over ? 1f : 0f));
                p.b.Add(new Vector4(spent ? 1f : 0f, afar, ofItsLand, 0f));
                p.c.Add(land);
            }
            p.t.Add(at); p.t.Add(at + 1); p.t.Add(at + 2); p.t.Add(at); p.t.Add(at + 2); p.t.Add(at + 3);
        }

        static string Tip(RM_KnownPlaces k, RM_KnownPlaces.Place p)
        {
            int more = StandsFor(places.IndexOf(p));
            return Words(k, p) + "\n\n" + p.kind.description + (more > 0 ? "\n\n" + (more == 1 ? Text.oneMore : Text.more.Formatted(more).ToString()) : "");
        }

        /// <summary>How many signs of its family are left out for this one: those that have no nearer one that stands.</summary>
        static int StandsFor(int sign)
        {
            if (sign < 0 || lastReach <= 0f) return 0;
            int n = 0;
            double cap = 2.0 * Math.Asin(Math.Min(1.0, lastReach / 2.0)) * Mathf.Rad2Deg;
            for (int i = 0; i < places.Count; i++)
            {
                if (families[i] != families[sign] || parts[i] >= lastReach) continue;
                int best = -1;
                double near = cap;
                for (int j = 0; j < places.Count; j++)
                {
                    if (families[j] != families[i] || parts[j] < lastReach) continue;
                    double d = RM_KnownPlacesKernel.Angle(places[i].at, places[j].at);
                    if (d < near) { near = d; best = j; }
                }
                if (best == sign) n++;
            }
            return n;
        }

        /// <summary>A click on a sign means its tile, also where the sign is wider than the tile. Not while the player picks a target.</summary>
        static void TileOfSign(ref PlanetTile __result)
        {
            if (under != null && Time.frameCount - underAt <= 1 && !Find.WorldTargeter.IsTargeting && !Find.TilePicker.Active) __result = under.tile;
        }

        // ---------------------------------------------------------------- text
        static string Words(RM_KnownPlaces k, RM_KnownPlaces.Place p) => RM_KnownPlaces.Title(p) + (k.StateOf(p) == RM_PlaceState.Spent ? "\n" + Text.stateSpent : "");

        static RM_KnownPlaces.Place Shown(PlanetTile tile, out bool spent)
        {
            RM_KnownPlaces k = RM_KnownPlaces.Of;
            RM_KnownPlaces.Place p = k?.At(tile);
            RM_PlaceState s = p == null ? RM_PlaceState.Unknown : k.StateOf(p);
            spent = s == RM_PlaceState.Spent;
            return s == RM_PlaceState.Unknown ? null : p;
        }

        static void Pane(ref string __result)
        {
            RM_KnownPlaces.Place p = Shown(Find.WorldSelector.SelectedTile, out bool spent);
            // the first line: the pane has room for about seven, and a tile with many features would push the last one out of sight
            if (p != null) __result = Text.state + ": " + RM_KnownPlaces.KindText(p).CapitalizeFirst() + (spent ? ". " + Text.stateSpent : "") + "\n" + __result;
        }

        static void Tab(Listing_Standard listing, PlanetTile tile)
        {
            RM_KnownPlaces.Place p = Shown(tile, out bool spent);
            if (p != null) listing.LabelDouble(Text.state, RM_KnownPlaces.Title(p) + (spent ? ". " + Text.stateSpent : ""), p.kind.description);
        }

        // ---------------------------------------------------------------- the bridge (jawa/static_call)
        /// <summary>The last frame: the reach, the known places on the near side in the window, the signs that stand, by family; then one line for each sign:
        /// tile, x and y in pixels from the upper left, how many it stands for, family, title.</summary>
        public static string View()
        {
            string by = string.Join(" ", stand.GroupBy(i => families[i]).OrderBy(g => g.Key).Select(g => g.Key + ":" + g.Count()));
            return string.Format(CultureInfo.InvariantCulture, "reach={0:0.00} size={1:0.0} known={2} near={3} signs={4} fading={7} under={5} | {6}", lastReach * Mathf.Rad2Deg, sizeFar, places.Count, onScreen, stand.Count,
                    under == null ? "-" : under.tile.tileId + " " + Tip(RM_KnownPlaces.Of, under).Replace("\n", " / "), by, fading)
                + string.Concat(stand.Select((i, n) => string.Format(CultureInfo.InvariantCulture, "\n{0}\t{1:0.0}\t{2:0.0}\t{3}\t{4}\t{5}", places[i].tile.tileId, Drawn[n].center.x * Prefs.UIScale,
                    Drawn[n].center.y * Prefs.UIScale, StandsFor(i), families[i], RM_KnownPlaces.Title(places[i]))));
        }

        /// <summary>The slider of Mod Settings for this session; it is not saved until the settings are written.</summary>
        public static string Thin(string value) { RM_BiomesSettings.placesThin = float.Parse(value, CultureInfo.InvariantCulture); return "thin " + RM_BiomesSettings.placesThin; }

        /// <summary>For the bridge: the inspect pane of a tile, on one line.</summary>
        public static string PaneText(PlanetTile tile)
        {
            PlanetTile was = Find.WorldSelector.SelectedTile;
            try
            {
                Find.WorldSelector.SelectedTile = tile;
                return Find.World.UI.inspectPane.GetLabel(new Rect(0f, 0f, 400f, 30f)) + " / " + ((string)AccessTools.PropertyGetter(typeof(WorldInspectPane), "TileInspectString").Invoke(Find.World.UI.inspectPane, null)).Replace("\n", " / ").Replace("\r", "");
            }
            finally { Find.WorldSelector.SelectedTile = was; }
        }
    }
}
