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
    // A sign is drawn on the screen, under the marks of settlements, like the marks of the game, and smaller than they are (30).
    // From afar the globe is a picture first: one sign stands for its neighbours of the same family, and it gives way to the seal of a settlement. Closer,
    // each sign parts from the others; from the height 170 down every known place has its own.
    [StaticConstructorOnStartup]
    public static class RM_PlaceSigns
    {
        public const float SizeClose = 24f, SizeFar = 15f;       // on a screen up to 768 high, close by and on the whole globe; it grows with a taller one
        public static readonly List<Rect> Drawn = new List<Rect>();      // where the signs of the last frame stand

        static readonly Dictionary<string, Texture2D> pictures = new Dictionary<string, Texture2D>();      // <family> and <family>_Spent
        static RM_KnownPlaces.Place under;                       // the sign under the mouse in the last frame that was drawn
        static int underAt = -1;
        static readonly HashSet<int> taken = new HashSet<int>();

        static RM_PlaceSigns()
        {
            foreach (string s in RM_MarkKindDef.Signs)
                foreach (string n in new[] { s, s + "_Spent" }) pictures[n] = ContentFinder<Texture2D>.Get("World/RM_Marks/" + n);
            var h = new Harmony("mandrake.rm.biomes.markedplaces");
            try
            {
                RM_KnownPlaces.Patch(h);
                RM_PlaceStock.Patch(h);
                h.Patch(AccessTools.Method(typeof(ExpandableWorldObjectsUtility), "ExpandableWorldObjectsOnGUI"), prefix: new HarmonyMethod(typeof(RM_PlaceSigns), nameof(Draw)));
                h.Patch(AccessTools.Method(typeof(GenWorld), "MouseTile"), postfix: new HarmonyMethod(typeof(RM_PlaceSigns), nameof(TileOfSign)));
                h.Patch(AccessTools.PropertyGetter(typeof(WorldInspectPane), "TileInspectString"), postfix: new HarmonyMethod(typeof(RM_PlaceSigns), nameof(Pane)));
                h.Patch(AccessTools.Method(typeof(WITab_Terrain), "ListGeometricDetails"), postfix: new HarmonyMethod(typeof(RM_PlaceSigns), nameof(Tab)));
            }
            catch (Exception e) { Log.Error(RM_BiomesMod.LogPrefix + "the marked places of the world map do not work in this version of the game: " + e); }
        }

        static RM_FoundPlacesDef Text => DefDatabase<RM_FoundPlacesDef>.AllDefsListForReading[0];

        // ---------------------------------------------------------------- which signs part at which height
        static readonly List<RM_KnownPlaces.Place> places = new List<RM_KnownPlaces.Place>();      // the known ones, and for each at the same index:
        static readonly List<string> families = new List<string>();                                // its picture,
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
            places.Clear(); families.Clear();
            foreach (RM_KnownPlaces.Place p in k.Places.OrderByDescending(p => p.famous).ThenBy(p => p.kind.order).ThenBy(p => p.tile.tileId))
            {
                RM_PlaceState s = k.StateOf(p);
                if (s == RM_PlaceState.Unknown) continue;
                places.Add(p);
                families.Add(p.kind.sign + (s == RM_PlaceState.Spent ? "_Spent" : ""));
            }
            parts = RM_KnownPlacesKernel.Part(places.Select(p => p.at).ToList(), families,
                all.Where(o => o.Tile.Layer == pl).Select(o => RM_KnownPlaces.Direction(pl.GetTileCenter(o.Tile))).ToList());
            faded = Enumerable.Repeat(-1.0, places.Count).ToArray();
            partsFor = now;
        }

        // ---------------------------------------------------------------- drawing
        static float size, lastReach;                            // of the last frame
        static readonly List<int> stand = new List<int>();       // the places whose signs stand in it, like Drawn
        static int onScreen, fading;                             // the known places on the near side in the window, and the signs that are neither whole nor gone

        static void Draw()
        {
            if (Event.current.type != EventType.Repaint) return;
            Drawn.Clear(); stand.Clear(); under = null; onScreen = fading = 0;
            RM_KnownPlaces k = RM_KnownPlaces.Of;
            PlanetLayer pl = PlanetLayer.Selected;
            if (k == null || !RM_BiomesSettings.placesSigns || pl != Find.WorldGrid.Surface) return;
            Color was = GUI.color;
            try
            {
                Gather(k, pl);
                taken.Clear();
                foreach (WorldObject o in Find.WorldObjects.AllWorldObjects) if (o.def.expandingIcon && o.Tile.Layer == pl) taken.Add(o.Tile.tileId);
                Vector3 origin = pl.Origin, from = Find.WorldCamera.transform.position - origin;
                float height = from.magnitude;
                size = Mathf.Lerp(SizeClose, SizeFar, Mathf.InverseLerp((float)RM_KnownPlacesKernel.CloseUp, 620f, height)) * Mathf.Max(1f, UI.screenHeight / 768f);
                lastReach = RM_BiomesSettings.placesThin * (float)RM_KnownPlacesKernel.Reach(height, pl.Radius, Math.Tan(Find.WorldCamera.fieldOfView * Mathf.Deg2Rad / 2f));
                Vector2 mouse = Event.current.mousePosition;
                bool free = Find.WindowStack.GetWindowAt(UI.MousePositionOnUIInverted) == null;
                for (int i = 0; i < places.Count; i++)
                {
                    RM_KnownPlaces.Place p = places[i];
                    Vector3 ground = pl.GetTileCenter(p.tile), at = origin + ground;
                    if (WorldRendererUtility.HiddenBehindTerrainNow(at)) continue;
                    Vector2 c = GenWorldUI.WorldToUIPosition(at);
                    if (c.x < 0f || c.y < 0f || c.x > UI.screenWidth || c.y > UI.screenHeight) continue;
                    onScreen++;
                    double shows = RM_KnownPlacesKernel.Shows(parts[i], lastReach, Vector3.Dot(ground.normalized, (from - ground).normalized));
                    if (shows < 0.5 && faded[i] <= 0.0) { faded[i] = 0.0; continue; }
                    if (taken.Contains(p.tile.tileId)) c += new Vector2(16f, 16f);       // beside the mark of a settlement, a ship or a caravan
                    Vector2 tile = c;
                    if (!RM_WorldSettlements.StepAside(ref c, size / 2f)) { faded[i] = 0.0; continue; }       // under the marks of settlements: it leaves them free
                    shows *= RM_KnownPlacesKernel.GivesWay((c - tile).magnitude / size, lastReach);
                    faded[i] = RM_KnownPlacesKernel.Fade(faded[i], shows, Time.unscaledDeltaTime);
                    if (faded[i] <= 0.0) continue;
                    if (faded[i] < 1.0) fading++;
                    var r = new Rect(c.x - size / 2f, c.y - size / 2f, size, size);
                    bool over = free && shows >= 0.5 && r.Contains(mouse);
                    GUI.color = new Color(1f, 1f, 1f, (float)faded[i]);
                    GUI.DrawTexture(over ? r.ExpandedBy(size * 0.15f) : r, pictures[families[i]]);
                    if (shows >= 0.5) { Drawn.Add(r); stand.Add(i); }
                    if (over) { under = p; underAt = Time.frameCount; }
                }
                GUI.color = was;
                if (under != null) TooltipHandler.TipRegion(new Rect(mouse.x - 2f, mouse.y - 2f, 4f, 4f), Tip(k, under));
            }
            catch (Exception e) { Log.ErrorOnce(RM_BiomesMod.LogPrefix + "the signs of the marked places: " + e, 0x524d5347); }
            finally { GUI.color = was; }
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
            return string.Format(CultureInfo.InvariantCulture, "reach={0:0.00} size={1:0.0} known={2} near={3} signs={4} fading={7} under={5} | {6}", lastReach * Mathf.Rad2Deg, size, places.Count, onScreen, stand.Count,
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
