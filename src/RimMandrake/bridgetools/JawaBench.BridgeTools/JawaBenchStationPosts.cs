// JawaBenchStationPosts.cs - beside every station sign of a walk map: one click takes the camera to the next station, a second
// small thing takes it one station back, and two keys do the same from any place on the map.
//
// The user, 2026-12-31: "Is it possible to make a little item that I can click next to every station (say S4) and it takes
// the camera automatically to the next station (S5)? That would eliminate me searching the map trying to read all the signs."
//
// The game half of JawaBenchStationPostsCore.cs (which signs are stations, where a click goes, how far the camera stands, where
// the posts stand). It reads the labels of JawaBenchReviewLabels.cs as they stand on the map, so it needs nothing from a
// walk's builder and works on a save made before it existed. Like the signs it is process memory: nothing goes into a save.
//
//  * Draw() runs in the sign drawer's Repaint. A post covers no sign and no creature: where no such place is left beside a
//    sign, that post is not drawn until the view changes, and the keys still go. Of the other places it takes the one that
//    covers the fewest buildings, items and big plants.
//  * OnInput() runs as a prefix of MapInterface.HandleMapClicks: after the windows, the tabs and the alerts took their clicks and
//    text fields their keys, and before the game reads a click on the map. It uses the event up, so the selection, a chosen
//    designator and a pawn's orders never see it. It moves the camera and nothing else, paused or not.
//  * The keys are the first pair of KeyPairs that no key binding of this game (the base game's, a mod's or his own) holds; the
//    board prints them.

using System;
using System.Collections.Generic;
using System.Linq;
using RimWorld;
using RimWorld.Planet;
using UnityEngine;
using Verse;
using Core = JawaBench.BridgeTools.JawaBenchStationPostsCore;

namespace JawaBench.BridgeTools
{
    internal static class JawaBenchStationPosts
    {
        private static readonly string[][] KeyPairs = { new[] { "Equals", "Minus" }, new[] { "F8", "F7" }, new[] { "F6", "F5" }, new[] { "Keypad9", "Keypad7" } };
        private static readonly Color NextLine = new Color(0.49f, 1f, 0.60f), NextFill = new Color(0.05f, 0.22f, 0.09f, 0.94f),
            BackLine = new Color(0.72f, 0.86f, 0.75f), BackFill = new Color(0.07f, 0.13f, 0.09f, 0.94f);
        private const float RowH = 28f, KeysH = 22f, Pad = 9f, Between = 4f;
        private const float SignPx = 28f;          // under this cell width a sign draws its first line only, and its posts are short
        private const float PostPx = 12f;          // under this cell width no post is drawn but the one he stands at
        private const float LookAgainS = 0.25f;    // a post looks for a better place this often (danger: the search every frame)

        // the parts of the screen that the game's own bars take, in UI units: colonist bar, tabs, alerts
        private const float EdgeLeft = 16f, EdgeRight = 170f, EdgeTop = 76f, EdgeBottom = 56f, EdgeBottomSelected = 250f;

        private sealed class Hit { public int From, To; public bool Next; public Rect Rect; }
        private sealed class Spot { public int Side = -1, Step; public float LookedAt = -1f, CamX, CamZ, CamSize; public bool Clear; }

        private static List<Core.Stop> _stops = new List<Core.Stop>();
        private static readonly List<Hit> Hits = new List<Hit>();
        private static readonly Dictionary<int, Spot> Spots = new Dictionary<int, Spot>();
        private static readonly Dictionary<int, Rect> SignBoxes = new Dictionary<int, Rect>();      // by Number, this frame
        private static int _mapId = -1, _gameId, _count = -1, _hitFrame = -10;
        private static object _first, _last;
        private static List<JawaReviewLabel> _mine = new List<JawaReviewLabel>();
        private static int _at, _nearestAtJump = -1;       // _at: the Number he jumped to; -1 = he has not jumped
        private static float _wholeSize;                   // the sign he jumped to is drawn whole up to this camera size
        private static KeyCode _nextKey = KeyCode.None, _backKey = KeyCode.None;
        private static int _keysFrame = -100000;
        internal static int Clicks, KeyPresses;
        private static object _lastGo;

        // ------------------------------------------------------------------------------------------------ the stops

        /// <summary>Read the signs of the map again when they changed (a new label is a new object).</summary>
        private static void Refresh(Map map)
        {
            var all = JawaBenchReviewLabelDrawer.Labels;
            object first = all.Count > 0 ? all[0] : null, last = all.Count > 0 ? all[all.Count - 1] : null;
            int game = System.Runtime.CompilerServices.RuntimeHelpers.GetHashCode(Current.Game);      // a number: no old game is kept alive
            if (_gameId == game && _mapId == map.uniqueID && _count == all.Count && ReferenceEquals(first, _first) && ReferenceEquals(last, _last)) return;
            if (_gameId != game || _mapId != map.uniqueID) { _at = -1; _nearestAtJump = -1; }
            _mapId = map.uniqueID;
            _gameId = game;
            _count = all.Count;
            _first = first;
            _last = last;
            _mine = all.Where(l => l.MapId == map.uniqueID && l.Game == Current.Game).ToList();
            _stops = Core.Stops(_mine.Select(l => new Core.Sign { Title = l.Text, Tag = l.Tag, X = l.X, Z = l.Z }).ToList());
            Spots.Clear();
            Hits.Clear();
        }

        private static int Jumped => _at < 0 ? -1 : _stops.FindIndex(s => s.Number == _at);

        /// <summary>A place of the camera as the game keeps it on the map: a jump and every look after it are compared so.</summary>
        private static Vector2 OnMap(Map map, float x, float z) =>
            new Vector2(Mathf.Clamp(x, 2f, map.Size.x - 2f), Mathf.Clamp(z, 2f, map.Size.z - 2f));

        private static int AtNow(Map map)
        {
            Vector3 cam = Find.CameraDriver.MyCamera.transform.position;
            Vector2 on = OnMap(map, cam.x, cam.z);
            return Core.At(_stops, on.x, on.y, Jumped, ref _nearestAtJump);
        }

        /// <summary>The sign he jumped to is drawn whole although the camera stands far: its scene needed the far view.</summary>
        internal static bool DrawsWhole(JawaReviewLabel l)
        {
            int j = Jumped;
            return j >= 0 && Find.CameraDriver.RootSize <= _wholeSize && ReferenceEquals(LabelOf(_stops[j]), l);
        }

        private static JawaReviewLabel LabelOf(Core.Stop s) => s.Index < _mine.Count ? _mine[s.Index] : null;

        private static void ReadKeys()
        {
            if (Time.frameCount - _keysFrame < 600) return;      // he can change a binding while he plays
            _keysFrame = Time.frameCount;
            var held = new HashSet<string>();
            foreach (var b in KeyPrefs.KeyPrefsData.keyPrefs.Values) { held.Add(b.keyBindingA.ToString()); held.Add(b.keyBindingB.ToString()); }
            int i = Core.FreePair(KeyPairs, held.Contains);
            _nextKey = i < 0 ? KeyCode.None : (KeyCode)Enum.Parse(typeof(KeyCode), KeyPairs[i][0]);
            _backKey = i < 0 ? KeyCode.None : (KeyCode)Enum.Parse(typeof(KeyCode), KeyPairs[i][1]);
        }

        private static string KeyName(KeyCode k) => k == KeyCode.Equals ? "=" : k == KeyCode.Minus ? "-" : k.ToStringReadable();

        private static string KeysText() => _nextKey == KeyCode.None ? null
            : "Keys:  " + KeyName(_nextKey) + "  next station,   " + KeyName(_backKey) + "  station before";

        // ------------------------------------------------------------------------------------------------ drawing

        private struct Strip { public string Next, Back, Keys; public float NextW, BackW, KeysW, W, H; public Core.Stop NextStop, BackStop; }

        private static Strip StripOf(int i, bool full)
        {
            var s = new Strip();
            int next = Core.Next(_stops.Count, i), back = Core.Back(_stops.Count, i);
            s.NextStop = _stops[next];
            s.Next = full ? Core.NextText(s.NextStop) : "Next: " + s.NextStop.Short;
            s.NextW = Wide(s.Next);
            if (back >= 0)
            {
                s.BackStop = _stops[back];
                s.Back = Core.BackText(s.BackStop);
                s.BackW = Wide(s.Back);
            }
            s.W = s.NextW + (s.Back == null ? 0f : s.BackW + Between);
            s.H = RowH;
            if (_stops[i].IsBoard && full && (s.Keys = KeysText()) != null)
            {
                s.KeysW = Wide(s.Keys);
                s.W = Mathf.Max(s.W, s.KeysW);
                s.H += Between + KeysH;
            }
            return s;
        }

        private static float Wide(string text) { Text.Font = GameFont.Small; return Text.CalcSize(text).x + 2f * Pad; }

        /// <summary>Draw the posts beside the signs drawn this frame. The caller restores the font, the anchor and the colour.</summary>
        internal static void Draw(Map map, Dictionary<JawaReviewLabel, Rect> signs, float cellPx)
        {
            Refresh(map);
            Hits.Clear();
            SignBoxes.Clear();
            _hitFrame = Time.frameCount;
            if (_stops.Count < 2) return;
            ReadKeys();
            List<Core.Box> beasts = null;
            var taken = signs.Values.Select(BoxOf).ToList();
            Vector2 mouse = Event.current.mousePosition;
            Vector3 cam = Find.CameraDriver.MyCamera.transform.position;
            float size = Find.CameraDriver.RootSize;
            int at = AtNow(map);
            foreach (int i in Enumerable.Range(0, _stops.Count).OrderBy(k => k == at ? 0 : 1))     // his own station has the first choice
            {
                var label = LabelOf(_stops[i]);
                if (label == null || !signs.TryGetValue(label, out Rect sign)) continue;
                SignBoxes[_stops[i].Number] = sign;
                bool whole = cellPx >= SignPx || DrawsWhole(label);
                if (!whole && cellPx < PostPx && i != at) continue;
                beasts = beasts ?? Creatures(map, cellPx);
                Strip strip = StripOf(i, whole);
                if (!Spots.TryGetValue(_stops[i].Number, out Spot spot)) Spots[_stops[i].Number] = spot = new Spot();
                Core.Box signBox = BoxOf(sign);
                if (spot.Clear)
                {
                    Core.Box had = Core.Beside(signBox, strip.W, strip.H, spot.Side, spot.Step);
                    bool still = spot.CamX == cam.x && spot.CamZ == cam.z && spot.CamSize == size;
                    bool under = had.Holds(mouse.x, mouse.y) && still;      // never pulled away from under his mouse
                    if (!under && (!still || Time.realtimeSinceStartup - spot.LookedAt > LookAgainS || Covers(had, taken, beasts))) spot.LookedAt = -1f;
                }
                if (!spot.Clear && Time.realtimeSinceStartup - spot.LookedAt > LookAgainS) spot.LookedAt = -1f;
                if (spot.LookedAt < 0f)
                {
                    var place = Core.Put(signBox, strip.W, strip.H, b => Cost(b, map, taken, beasts, cellPx), spot.Side, spot.Step);
                    spot.Side = place.Side;
                    spot.Step = place.Step;
                    spot.Clear = place.Clear;
                    spot.LookedAt = Time.realtimeSinceStartup;
                    spot.CamX = cam.x;
                    spot.CamZ = cam.z;
                    spot.CamSize = size;
                }
                if (!spot.Clear) continue;
                Core.Box at0 = Core.Beside(signBox, strip.W, strip.H, spot.Side, spot.Step);
                taken.Add(at0);
                float x = at0.x;
                if (strip.Back != null)
                {
                    Post(new Rect(x, at0.y, strip.BackW, RowH), strip.Back, false, i, strip.BackStop, mouse);
                    x += strip.BackW + Between;
                }
                Post(new Rect(x, at0.y, strip.NextW, RowH), strip.Next, true, i, strip.NextStop, mouse);
                if (strip.Keys != null)
                {
                    var r = new Rect(at0.x, at0.y + RowH + Between, strip.KeysW, KeysH);
                    Widgets.DrawBoxSolid(r, NextFill);
                    Words(r, strip.Keys, NextLine);
                }
            }
        }

        private static void Post(Rect r, string text, bool next, int from, Core.Stop to, Vector2 mouse)
        {
            bool over = r.Contains(mouse);
            Widgets.DrawBoxSolid(r, next ? NextFill : BackFill);
            if (over) Widgets.DrawBoxSolid(r, new Color(1f, 1f, 1f, 0.16f));
            GUI.color = next ? NextLine : BackLine;
            Widgets.DrawBox(r, next || over ? 2 : 1);
            Words(r, text, next ? NextLine : BackLine);
            Hits.Add(new Hit { From = _stops[from].Number, To = to.Number, Next = next, Rect = r });
        }

        private static void Words(Rect r, string text, Color colour)
        {
            GUI.color = colour;
            Text.Font = GameFont.Small;
            Text.Anchor = TextAnchor.MiddleCenter;
            Widgets.Label(r, text);
            GUI.color = Color.white;
        }

        private static Core.Box BoxOf(Rect r) => new Core.Box(r.x, r.y, r.width, r.height);

        private static bool Covers(Core.Box b, List<Core.Box> signs, List<Core.Box> beasts)
        {
            foreach (var s in signs) if (b.Overlaps(s)) return true;
            foreach (var c in beasts) if (b.Overlaps(c)) return true;
            return false;
        }

        /// <summary>The screen boxes of every creature in view, by the size of its picture.</summary>
        private static List<Core.Box> Creatures(Map map, float cellPx)
        {
            var found = new List<Core.Box>();
            CellRect view = Find.CameraDriver.CurrentViewRect.ExpandedBy(4);
            foreach (Pawn p in map.mapPawns.AllPawnsSpawned)
            {
                if (!view.Contains(p.Position)) continue;
                float side = Mathf.Max(1.5f, p.def.size.x, p.def.size.z);
                var tree = p.Drawer?.renderer?.renderTree;
                if (tree != null && tree.Resolved && tree.BodyGraphic != null)      // Resolved: no graph is forced
                    side = Mathf.Max(side, tree.BodyGraphic.drawSize.x, tree.BodyGraphic.drawSize.y);
                Vector2 c = p.DrawPos.MapToUIPosition();
                float half = side * cellPx / 2f;
                found.Add(new Core.Box(c.x - half, c.y - half, 2f * half, 2f * half));
            }
            return found;
        }

        private static float Cost(Core.Box b, Map map, List<Core.Box> signs, List<Core.Box> beasts, float cellPx)
        {
            if (b.x < 2f || b.y < 2f || b.xMax > UI.screenWidth - 2f || b.yMax > UI.screenHeight - 2f) return Core.Never;
            if (Covers(b, signs, beasts)) return Core.Never;
            IntVec3 a = UI.UIToMapPosition(b.x, UI.screenHeight - b.yMax).ToIntVec3(), z = UI.UIToMapPosition(b.xMax, UI.screenHeight - b.y).ToIntVec3();
            float cost = 0f;
            for (int x = a.x; x <= z.x; x++)
                for (int y = a.z; y <= z.z; y++)
                {
                    var c = new IntVec3(x, 0, y);
                    if (!c.InBounds(map)) continue;
                    float most = 0f;
                    foreach (Thing t in map.thingGrid.ThingsListAtFast(c))
                    {
                        if (IsScene(t)) { most = 1f; break; }
                        if (t.def.category == ThingCategory.Plant)
                            most = Mathf.Max(most, t.def.plant != null && t.def.plant.IsTree ? 0.3f : 0.05f);
                    }
                    cost += most;
                }
            return cost;
        }

        /// <summary>A thing that somebody put there: a building that is no natural rock, or an item that is no stone chunk.</summary>
        private static bool IsScene(Thing t) =>
            t.def.category == ThingCategory.Building ? !(t.def.building != null && (t.def.building.isNaturalRock || t.def.mineable))
            : t.def.category == ThingCategory.Item && !(t.def.thingCategories != null && t.def.thingCategories.Any(k => k == ThingCategoryDefOf.Chunks || k == ThingCategoryDefOf.StoneChunks));

        // ------------------------------------------------------------------------------------------------ the click and the keys

        /// <summary>Called before the game reads a click on the map.</summary>
        internal static void OnInput()
        {
            Event e = Event.current;
            bool click = e.type == EventType.MouseDown, key = e.type == EventType.KeyDown;
            if (!click && !key) return;
            Map map = Find.CurrentMap;
            if (map == null || !WorldRendererUtility.DrawingMap || !JawaBenchReviewLabelDrawer.Visible) return;
            Refresh(map);
            if (_stops.Count < 2) return;
            if (click)
            {
                if (Time.frameCount - _hitFrame > 2) return;
                Hit hit = Hits.FirstOrDefault(h => h.Rect.Contains(e.mousePosition));
                if (hit == null || Find.WindowStack.GetWindowAt(UI.MousePosUIInvertedUseEventIfCan) != null) return;
                e.Use();
                if (e.button == 0) Go(hit.To, "click");
                return;
            }
            ReadKeys();
            if (e.keyCode == KeyCode.None || (e.keyCode != _nextKey && e.keyCode != _backKey) || e.control || e.alt || e.command) return;
            if (Find.WindowStack.AnyWindowAbsorbingAllInput || Find.WindowStack.AnySearchWidgetFocused) return;
            int at = AtNow(map), to = e.keyCode == _nextKey ? Core.Next(_stops.Count, at) : Core.Back(_stops.Count, at);
            e.Use();
            if (to >= 0) Go(_stops[to].Number, "key");
        }

        /// <summary>Move the camera to a stop, so that its sign and its whole scene are on the screen together.</summary>
        private static void Go(int number, string by)
        {
            int i = _stops.FindIndex(s => s.Number == number);
            if (i < 0) return;
            Core.Stop stop = _stops[i];
            Map map = Find.CurrentMap;
            CameraDriver cam = Find.CameraDriver;
            float sx = stop.X + 0.5f, sz = stop.Z + 0.5f;
            Vector2 sign = JawaBenchReviewLabelDrawer.SizeOf(LabelOf(stop), true);
            Strip strip = StripOf(i, true);
            // the strip finds its place above or below the sign: room for it on both sides
            float w = Mathf.Max(sign.x, strip.W), h = sign.y + 2f * (strip.H + Core.Gap);
            Core.Box scene = Core.Scene(sx, sz, SceneThings(map, i));
            float half = UI.screenHeight / 2f;
            var view = Core.Fit(scene, sx, sz, new Core.Box(-w / 2f, -h / 2f, w, h), UI.screenWidth, UI.screenHeight, EdgeLeft, EdgeRight, EdgeTop,
                Find.Selector.NumSelected > 0 ? EdgeBottomSelected : EdgeBottom, half / cam.config.sizeRange.max, half / cam.config.sizeRange.min);
            float size = half / view.CellPx;
            cam.SetRootPosAndSize(new Vector3(view.X, cam.transform.position.y, view.Z), size);
            _at = number;
            Vector2 there = OnMap(map, view.X, view.Z);
            _nearestAtJump = Core.Nearest(_stops, there.x, there.y);
            _wholeSize = size + 0.5f;
            if (by == "key") KeyPresses++; else Clicks++;
            _lastGo = new { to = stop.Short, by, x = view.X, z = view.Z, size, cellPx = view.CellPx, whole = view.Whole,
                            scene = new { scene.x, z = scene.y, scene.w, scene.h } };
        }

        /// <summary>The cells of the scene of this stop (Core.Owned) among the buildings, items, creatures and staged ground around
        /// it. The board has no scene of its own.</summary>
        private static List<Core.Box> SceneThings(Map map, int stop)
        {
            var found = new List<Core.Box>();
            if (_stops[stop].IsBoard) return found;
            CellRect near = CellRect.CenteredOn(new IntVec3(_stops[stop].X, 0, _stops[stop].Z), (int)Core.SceneMaxW).ClipInsideMap(map);
            foreach (Thing t in map.listerThings.AllThings)
            {
                if (!(t is Pawn) && !IsScene(t) || !near.Contains(t.Position)) continue;
                CellRect r = t.OccupiedRect();
                found.Add(new Core.Box(r.minX, r.minZ, r.Width, r.Height));
            }
            HashSet<TerrainDef> wild = WildGround(map);
            found.AddRange(Core.Patches(near.minX, near.minZ, near.Width, near.Height, (x, z) =>
            {
                TerrainDef d = map.terrainGrid.TerrainAt(new IntVec3(x, 0, z));
                return d == null || wild.Contains(d) ? 0 : d.index + 1;
            }, Core.PatchMax));
            return Core.Owned(_stops, stop, found);
        }

        /// <summary>The ground that a map of this biome is made with. All other ground (a pit, a floor) was put there; water is
        /// told from a lake by its size (Core.Patches).</summary>
        private static HashSet<TerrainDef> WildGround(Map map)
        {
            var wild = new HashSet<TerrainDef> { TerrainDefOf.Soil, TerrainDefOf.Gravel, TerrainDefOf.Sand };
            foreach (var f in map.Biome.terrainsByFertility) wild.Add(f.terrain);
            foreach (var p in map.Biome.terrainPatchMakers) foreach (var f in p.thresholds) wild.Add(f.terrain);
            foreach (ThingDef t in DefDatabase<ThingDef>.AllDefs)
                if (t.building != null && t.building.isNaturalRock) { wild.Add(t.building.naturalTerrain); wild.Add(t.building.leaveTerrain); }
            wild.RemoveWhere(d => d == null || d.IsWater);
            return wild;
        }

        // ------------------------------------------------------------------------------------------------ what a test reads

        /// <summary>The posts as they were drawn last: every stop, where the next click goes, and the middle of each post in pixels
        /// of the game's window, for a test that clicks them with the real mouse.</summary>
        internal static object Read(Map map)
        {
            Refresh(map);
            bool fresh = Time.frameCount - _hitFrame <= 2;
            float scale = Prefs.UIScale;
            return new
            {
                stops = _stops.Select(s => new { number = s.Number, name = s.Name, x = s.X, z = s.Z }).ToList(),
                at = _stops.Count == 0 ? -1 : _stops[AtNow(map)].Number,
                nextKey = _nextKey.ToString(), backKey = _backKey.ToString(), keysText = KeysText(),
                drawn = !fresh ? null : Hits.Select(h => new
                {
                    from = h.From, to = h.To, next = h.Next, x = h.Rect.x, y = h.Rect.y, w = h.Rect.width, h = h.Rect.height,
                    px = Mathf.RoundToInt(h.Rect.center.x * scale), py = Mathf.RoundToInt(h.Rect.center.y * scale)
                }).ToList(),
                signs = !fresh ? null : SignBoxes.Select(b => new { number = b.Key, b.Value.x, b.Value.y, w = b.Value.width, h = b.Value.height }).ToList(),
                creatures = Creatures(map, UI.screenHeight / (2f * Find.CameraDriver.RootSize)).Select(c => new { c.x, c.y, c.w, c.h }).ToList(),
                screen = new { w = UI.screenWidth, h = UI.screenHeight, scale },
                clicks = Clicks, keyPresses = KeyPresses, lastGo = _lastGo,
                camera = new { x = Find.CameraDriver.MyCamera.transform.position.x, z = Find.CameraDriver.MyCamera.transform.position.z, size = Find.CameraDriver.RootSize }
            };
        }
    }
}
