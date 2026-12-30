using System;
using System.Collections.Generic;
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
    [StaticConstructorOnStartup]
    public static class RM_PlaceSigns
    {
        public const float SizeClose = 24f, SizeFar = 14f;       // on the screen, at the lowest and the highest camera
        public static readonly List<Rect> Drawn = new List<Rect>();      // where the signs of the last frame stand

        static readonly Dictionary<string, Texture2D> known = new Dictionary<string, Texture2D>(), stripped = new Dictionary<string, Texture2D>();
        static RM_KnownPlaces.Place under;                       // the sign under the mouse in the last frame that was drawn
        static int underAt = -1;
        static readonly HashSet<int> taken = new HashSet<int>();

        static RM_PlaceSigns()
        {
            foreach (string s in RM_MarkKindDef.Signs)
            {
                known[s] = ContentFinder<Texture2D>.Get("World/RM_Marks/" + s);
                stripped[s] = ContentFinder<Texture2D>.Get("World/RM_Marks/" + s + "_Spent");
            }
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

        // ---------------------------------------------------------------- drawing
        static void Draw()
        {
            if (Event.current.type != EventType.Repaint) return;
            Drawn.Clear(); under = null;
            RM_KnownPlaces k = RM_KnownPlaces.Of;
            if (k == null || !RM_BiomesSettings.placesSigns || PlanetLayer.Selected != Find.WorldGrid.Surface) return;
            try
            {
                taken.Clear();
                foreach (WorldObject o in Find.WorldObjects.AllWorldObjects) if (o.def.expandingIcon && o.Tile.Layer == PlanetLayer.Selected) taken.Add(o.Tile.tileId);
                float size = Mathf.Lerp(SizeClose, SizeFar, Find.WorldCameraDriver.AltitudePercent);
                Vector3 origin = PlanetLayer.Selected.Origin;
                Vector2 mouse = Event.current.mousePosition;
                bool free = Find.WindowStack.GetWindowAt(UI.MousePositionOnUIInverted) == null;
                foreach (RM_KnownPlaces.Place p in k.Places)
                {
                    RM_PlaceState s = k.StateOf(p);
                    if (s == RM_PlaceState.Unknown) continue;
                    Vector3 at = origin + PlanetLayer.Selected.GetTileCenter(p.tile);
                    if (WorldRendererUtility.HiddenBehindTerrainNow(at)) continue;
                    Vector2 c = GenWorldUI.WorldToUIPosition(at);
                    if (taken.Contains(p.tile.tileId)) c += new Vector2(16f, 16f);       // beside the mark of a settlement, a ship or a caravan
                    if (!RM_WorldSettlements.StepAside(ref c, size / 2f)) continue;       // under the marks of settlements: it leaves them free
                    var r = new Rect(c.x - size / 2f, c.y - size / 2f, size, size);
                    if (r.xMax < 0f || r.yMax < 0f || r.x > UI.screenWidth || r.y > UI.screenHeight) continue;
                    bool over = free && r.Contains(mouse);
                    GUI.DrawTexture(over ? r.ExpandedBy(size * 0.15f) : r, (s == RM_PlaceState.Spent ? stripped : known)[p.kind.sign]);
                    Drawn.Add(r);
                    if (over) { under = p; underAt = Time.frameCount; }
                }
                if (under != null) TooltipHandler.TipRegion(new Rect(mouse.x - 2f, mouse.y - 2f, 4f, 4f), Words(k, under) + "\n\n" + under.kind.description);
            }
            catch (Exception e) { Log.ErrorOnce(RM_BiomesMod.LogPrefix + "the signs of the marked places: " + e, 0x524d5347); }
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
