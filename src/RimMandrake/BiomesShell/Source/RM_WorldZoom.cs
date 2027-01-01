using System;
using System.Collections.Generic;
using System.Globalization;
using System.Linq;
using HarmonyLib;
using RimWorld;
using RimWorld.Planet;
using UnityEngine;
using Verse;

namespace RimMandrake.Biomes
{
    // One smooth, reversible zoom of the planet (his words, 2026-12-31: "There's histerisys in the zoom on the planet. [...] Then they all vanish at once.
    // Zooming in, you have to zoom in quite far before they re-appear. Strange."). Page: design/specs/2026-12-30-world-map-settlements/boundary.md.
    //
    // The wheel of the game leaves the ground for the view from orbit at the height 1100 and comes back only at 425, because the camera of the orbit
    // stands 300 higher and its own lowest place is 125. Here the wheel comes back at 1100 too. The buttons that choose a layer are the game's own.
    // The game also throws away what the camera still had to glide when it changes the layer, and counts wrong while the last change still runs; both are put right.
    //
    // And what stands in orbit is seen on the way in (his words, 2026-12-31: "When he tried to zoom in on the asteroids, they vanished before he could really see them
    // clearly. He should be able to zoom in enough to see them well and select them, THEN they should vanish if he scrolls further in still."). The game hides it as soon as
    // the ground is chosen. Here it stays, grows, takes a click, and goes only when the camera is about to go through it.
    public static class RM_WorldZoom
    {
        static AccessTools.FieldRef<WorldCameraDriver, float> wanted, offset, decay;
        static AccessTools.FieldRef<WorldCameraDriver, PlanetLayer> lastLayer;
        static WorldObject held;        // the thing in orbit that the wheel zooms in on: it keeps its place on the screen
        static Vector2 heldAt, heldMouse;
        static float heldFrom, heldHeight;
        static Quaternion heldTurn;
        static readonly List<WorldObject> found = new List<WorldObject>();
        static PlanetLayer heldIn;      // the layer where a step past the join was refused because something was chosen there

        public static void Patch(Harmony h)
        {
            try
            {
                wanted = AccessTools.FieldRefAccess<WorldCameraDriver, float>("desiredAltitude");
                offset = AccessTools.FieldRefAccess<WorldCameraDriver, float>("layerAltitudeOffset");
                decay = AccessTools.FieldRefAccess<WorldCameraDriver, float>("altitudeDecay");
                lastLayer = AccessTools.FieldRefAccess<WorldCameraDriver, PlanetLayer>("prevSelectedLayer");
                h.Patch(AccessTools.Method(typeof(WorldCameraDriver), nameof(WorldCameraDriver.WorldCameraDriverOnGUI)),
                    prefix: new HarmonyMethod(typeof(RM_WorldZoom), nameof(Before)), postfix: new HarmonyMethod(typeof(RM_WorldZoom), nameof(After)));
                h.Patch(AccessTools.Method(typeof(WorldCameraDriver), nameof(WorldCameraDriver.Update)), postfix: new HarmonyMethod(typeof(RM_WorldZoom), nameof(Keep)));
                HarmonyMethod First(string n) => new HarmonyMethod(typeof(RM_WorldZoom), n) { priority = Priority.First };      // before RM_WorldAsteroids leaves out the icons of its rocks
                Type icons = typeof(ExpandableWorldObjectsUtility);
                h.Patch(AccessTools.Method(icons, nameof(ExpandableWorldObjectsUtility.TransitionPct)), postfix: First(nameof(SharePostfix)));
                h.Patch(AccessTools.Method(icons, nameof(ExpandableWorldObjectsUtility.IsExpanded)), postfix: First(nameof(ExpandedPostfix)));
                h.Patch(AccessTools.Method(icons, nameof(ExpandableWorldObjectsUtility.ExpandedIconScreenRect)), postfix: First(nameof(GrowPostfix)));
                h.Patch(AccessTools.Method(icons, nameof(ExpandableWorldObjectsUtility.GetExpandedWorldObjectUnderMouse)), postfix: First(nameof(NearestFirstPostfix)));
                h.Patch(AccessTools.Method(typeof(WorldObjectSelectionUtility), nameof(WorldObjectSelectionUtility.HiddenBehindTerrainNow)), postfix: First(nameof(HiddenPostfix)));
                h.Patch(AccessTools.Method(typeof(WorldSelectionDrawer), "DrawSelectionBracketOnGUIFor"), prefix: First(nameof(BracketPrefix)));
            }
            catch (Exception e) { Log.Error(RM_BiomesMod.LogPrefix + "the zoom of the world map stays the game's own: " + e); }
        }

        /// <summary>The camera's distance from the middle of the ground, whichever layer is chosen.</summary>
        public static float Height => (Find.WorldCamera.transform.position - Find.WorldGrid.Surface.Origin).magnitude;

        /// <summary>How much of the marks of the ground shows at this height, 1 to 0. For everything that is drawn over the ground.</summary>
        public static float Ground(float height) => (float)RM_WorldZoomKernel.Ground(height);

        /// <summary>How much of what belongs to the view from orbit shows over the ground, 0 to 1: all of it at the height where the orbit begins.</summary>
        public static float Orbit(float height) => (float)RM_WorldZoomKernel.Orbit(height);

        public struct State { public PlanetLayer layer; public float camera, wanted, desired; public List<WorldObject> chosen; }

        static void Before(WorldCameraDriver __instance, out State __state)
        {
            __state = default;
            if (Find.World == null || PlanetLayer.Selected == null) return;
            PlanetLayer l = PlanetLayer.Selected;
            __state = new State { layer = l, camera = __instance.altitude + offset(__instance) + decay(__instance), desired = wanted(__instance), wanted = wanted(__instance) + l.ExtraCameraAltitude };
            List<WorldObject> chosen = Find.WorldSelector.SelectedObjects;
            for (int i = 0; i < chosen.Count; i++) if (InSpace(chosen[i])) { __state.chosen = new List<WorldObject>(chosen); break; }
        }

        static void After(WorldCameraDriver __instance, State __state)
        {
            PlanetLayer was = __state.layer;
            if (was == null || Find.World == null) return;      // the game went to its menu between the two halves
            PlanetLayer now = PlanetLayer.Selected;
            if (now == null) return;
            Join(__instance, __state, was, now);
            now = PlanetLayer.Selected;
            if (now != was && __state.chosen != null) Carry(__state.chosen);
            if (wanted(__instance) + now.ExtraCameraAltitude < __state.wanted - 0.01f) Hold(__instance);
        }

        static void Join(WorldCameraDriver __instance, State __state, PlanetLayer was, PlanetLayer now)
        {
            if (now != heldIn || !RM_BiomesSettings.worldZoomJoined || !Prefs.ZoomSwitchWorldLayer) heldIn = null;      // a press of a button forgets it
            if (!RM_BiomesSettings.worldZoomJoined) return;
            if (now != was)
            {
                // the game changed the layer: this step of the wheel, counted from where the camera was to go
                float step = __instance.altitude + now.ExtraCameraAltitude - offset(__instance) - __state.desired;
                Stand(__instance, now, __state.camera, __state.wanted + step);
                return;
            }
            float after = wanted(__instance) + was.ExtraCameraAltitude;
            if (!Prefs.ZoomSwitchWorldLayer || Current.ProgramState != ProgramState.Playing) return;
            PlanetLayer ground = was.zoomInToLayer;
            if (ground == null || !ground.IsRootSurface || !was.Def.isSpace) return;
            bool busy = Find.WorldSelector.NumSelectedObjects > 0 || Find.WorldTargeter.IsTargeting;
            bool held = heldIn == was;
            bool back = RM_WorldZoomKernel.BackToGround(__state.wanted, after, busy, ref held);
            heldIn = held ? was : null;
            if (!back) return;
            PlanetLayer.Selected = ground;
            Stand(__instance, ground, __state.camera, after);
        }

        // The camera stays where it is and glides on to where it was to go; only the layer is another.
        static void Stand(WorldCameraDriver d, PlanetLayer layer, float camera, float to)
        {
            d.altitude = camera - layer.ExtraCameraAltitude;
            wanted(d) = Mathf.Clamp(to - layer.ExtraCameraAltitude, WorldCameraDriver.MinAltitude, (float)RM_WorldZoomKernel.Join);
            decay(d) = layer.ExtraCameraAltitude - offset(d);
            lastLayer(d) = layer;                                       // or the game takes it for a press of the button and drops the glide
        }

        // ---------------------------------------------------------------- what stands in orbit, seen while the ground is chosen
        internal static bool InSpace(WorldObject o) => o.def.fullyExpandedInSpace && o.Tile.Valid && o.Tile.LayerDef.isSpace;

        /// <summary>It stands in the orbit of the ground that is chosen. The game hides such a thing; here it is seen as it is from the orbit.</summary>
        static bool Over(WorldObject o) => (RM_BiomesSettings.worldZoomJoined || RM_BiomesSettings.worldAsteroids) && InSpace(o) && PlanetLayer.Selected is PlanetLayer l
            && !l.Def.isSpace && l.Origin == o.Tile.Layer.Origin && !WorldRendererUtility.WorldBackgroundNow;

        /// <summary>A target or a way on the ground is being picked: what stands in orbit is faint and lets the mouse through.</summary>
        static bool Picking => Find.WorldTargeter.IsTargeting || Find.WorldRoutePlanner.Active;

        /// <summary>How much of it shows now: the size on the screen and the click hang on the same number.</summary>
        static float Shown(WorldObject o)
        {
            Transform cam = Find.WorldCamera.transform;
            return (float)RM_WorldZoomKernel.Space(Vector3.Dot(o.DrawPos - cam.position, cam.forward)) * (Picking ? 0.3f : 1f);
        }

        static bool Found(WorldObject o) => !Picking && RM_WorldZoomKernel.Found(Shown(o));

        static void SharePostfix(WorldObject wo, ref float __result) { if (__result > 0f && Over(wo)) __result = Shown(wo); }

        static void ExpandedPostfix(WorldObject o, ref bool __result) { if (Over(o)) __result = o.def.expandingIcon && Found(o); }

        // the game's own rule for a thing of another layer is: hidden
        static void HiddenPostfix(WorldObject o, ref bool __result) { if (__result && Over(o) && Found(o)) __result = WorldRendererUtility.HiddenBehindTerrainNow(o.DrawPos); }

        static bool BracketPrefix(WorldObject obj) => !Over(obj) || Found(obj);      // chosen, and gone: no brackets on the bare ground

        // A wreck or a platform has an icon and no rock of ours: it grows on the way in too, to three times its size, where the icon is still sharp.
        static void GrowPostfix(WorldObject o, float factor, ref Rect __result)
        {
            if (!InSpace(o) || RM_WorldAsteroids.Ours(o) || PlanetLayer.Selected == null || !Over(o) && PlanetLayer.Selected != o.Tile.Layer) return;
            Camera camera = Find.WorldCamera;
            float depth = Vector3.Dot(o.DrawPos - camera.transform.position, camera.transform.forward);
            if (depth <= 1f) return;
            float s = Mathf.Clamp(2f * RM_WorldAsteroids.sizeSmall * Focal(camera) / depth / Prefs.UIScale * factor, __result.width, 3f * __result.width);
            __result = new Rect(__result.center.x - s / 2f, __result.center.y - s / 2f, s, s);
        }

        // it stands before the land, so a click finds it before the settlement behind it; the next click finds the settlement
        static void NearestFirstPostfix(List<WorldObject> outList)
        {
            for (int i = 1, front = 0; i <= outList.Count; i++)
            {
                WorldObject o = outList[i - 1];
                if (!Over(o)) continue;
                outList.RemoveAt(i - 1); outList.Insert(front++, o);
            }
        }

        // The game drops what is chosen at a change of layer. A thing in orbit is seen on both sides of the change, so it stays chosen.
        static void Carry(List<WorldObject> chosen)
        {
            foreach (WorldObject o in chosen)
            {
                if (!InSpace(o) || o.Destroyed) continue;
                WorldSelectionDrawer.SelectTimes.TryGetValue(o, out float since);
                Find.WorldSelector.Select(o, playSound: false);
                WorldSelectionDrawer.SelectTimes[o] = since;                // the brackets do not jump again
            }
        }

        // ---------------------------------------------------------------- the wheel over a thing in orbit
        // The game zooms in on the middle of the screen, so an asteroid that is not there leaves the screen before it is large. One under the mouse keeps its place on the
        // screen while the wheel turns in, and on the way out up to the height where that began. A drag, a key, or a move of the mouse lets it go.
        static float Focal(Camera camera) => Screen.height / 2f / Mathf.Tan(camera.fieldOfView * Mathf.Deg2Rad / 2f);

        static void Hold(WorldCameraDriver d)
        {
            if (!new Rect(0f, 0f, UI.screenWidth, UI.screenHeight).Contains(UI.MousePositionOnUI)) return;      // outside the window it points at nothing, but the game finds a rock in the corner
            if (held != null || !RM_BiomesSettings.worldZoomJoined || Find.WindowStack.GetWindowAt(UI.MousePositionOnUIInverted) != null) return;
            ExpandableWorldObjectsUtility.GetExpandedWorldObjectUnderMouse(UI.MousePositionOnUI, found);
            WorldObject o = found.Count > 0 && InSpace(found[0]) ? found[0] : null;
            found.Clear();
            if (o == null) return;
            held = o;
            heldAt = (Vector2)Find.WorldCamera.WorldToScreenPoint(o.DrawPos) - new Vector2(Screen.width, Screen.height) / 2f;
            heldMouse = UI.MousePositionOnUI;
            heldFrom = heldHeight = Height;
            heldTurn = d.sphereRotation;
        }

        static void Keep(WorldCameraDriver __instance)
        {
            if (held == null) return;
            if (Find.World == null || PlanetLayer.Selected == null || held.Destroyed || WorldRendererUtility.WorldBackgroundNow || (UI.MousePositionOnUI - heldMouse).magnitude > 12f
                || Quaternion.Angle(__instance.sphereRotation, heldTurn) > 0.3f) { held = null; return; }
            float height = Height;
            if (height > heldFrom + 0.5f) { held = null; return; }
            if (Mathf.Abs(height - heldHeight) < 0.02f) return;
            heldHeight = height;
            Camera camera = Find.WorldCamera;
            Vector3 middle = Find.WorldGrid.Surface.Origin, at = held.DrawPos - middle;
            if (height < at.magnitude + (float)RM_WorldZoomKernel.SpaceGone / 2f) return;      // it is gone: the camera goes straight on
            float focal = Focal(camera), half = RM_WorldAsteroids.sizeLarge * focal / Mathf.Max(height - at.magnitude, (float)RM_WorldZoomKernel.WholeTo) + 10f;
            var room = new Vector2(Mathf.Max(0f, Screen.width / 2f - half), Mathf.Max(0f, Screen.height / 2f - half));
            float x = Mathf.Clamp(heldAt.x, -room.x, room.x) / focal, y = Mathf.Clamp(heldAt.y, -room.y, room.y) / focal;      // a whole rock stays whole on the screen; one that fades does not move for it
            if (!RM_WorldZoomKernel.Under(x, y, height, at.magnitude, out double r, out double u, out double a)) return;
            Quaternion turn = __instance.sphereRotation;
            if (Find.PlaySettings.lockNorthUp)
            {
                double now = Math.Asin(Mathf.Clamp(camera.transform.forward.y, -1f, 1f)), most = Mathf.Lerp(88.6f, 78f, __instance.AltitudePercent) * Mathf.Deg2Rad;      // the game's own end near the poles
                if (!RM_WorldZoomKernel.Look(at.x, at.y, at.z, r, u, a, now, most, out double lx, out double ly, out double lz)) return;
                turn = Quaternion.Inverse(Quaternion.LookRotation(new Vector3((float)lx, (float)ly, (float)lz)));
            }
            else turn = Quaternion.FromToRotation(turn * at, new Vector3((float)r, (float)u, (float)a)) * turn;
            __instance.sphereRotation = heldTurn = turn;
            camera.transform.rotation = Quaternion.Inverse(turn);
            camera.transform.position = middle - camera.transform.forward * height;
        }

        // ---------------------------------------------------------------- bridge helpers (jawa/static_call)
        /// <summary>"on" with "true" or "false": the switch in Mod Settings, not saved until the settings are written. "wheel" with a number: so many steps
        /// out (or in, below 0) through the game's own reading of the wheel. "layer" with a name: that layer is chosen, as its button does. "where" and "find"
        /// with the tile of a thing in orbit: where it is on the screen and how much of it shows, and the tile of what the game finds there under a mouse. "place" with a
        /// WorldObjectDef and "unplace" with its tile: a proof puts one there and takes it away. Any other word: only what is.</summary>
        public static string Switch(string what, string value)
        {
            if (what == "on") RM_BiomesSettings.worldZoomJoined = bool.Parse(value);
            else if (what == "layer") PlanetLayer.Selected = Find.WorldGrid.PlanetLayers.Values.First(l => l.Def.defName == value);      // what the buttons of the game do
            else if (what == "wheel")
            {
                Event was = Event.current;
                try
                {
                    int n = int.Parse(value, CultureInfo.InvariantCulture);
                    for (int i = 0; i < Math.Abs(n); i++)
                    {
                        Event.current = new Event { type = EventType.ScrollWheel, delta = new Vector2(0f, 3f * Math.Sign(n)) };
                        Find.WorldCameraDriver.WorldCameraDriverOnGUI();
                    }
                }
                finally { Event.current = was; }
            }
            else if (what == "place")                                       // for a proof alone, and never saved: a thing in orbit with an icon of the game, on a free tile far from the others
            {
                PlanetLayer orbit = Find.WorldGrid.PlanetLayers.Values.First(l => l.Def.isSpace && l.Origin == Find.WorldGrid.Surface.Origin);
                List<WorldObject> there = Find.WorldObjects.AllWorldObjects.Where(o => o.Tile.Valid && o.Tile.Layer == orbit).ToList();
                WorldObject made = WorldObjectMaker.MakeWorldObject(DefDatabase<WorldObjectDef>.GetNamed(value));
                made.Tile = orbit.PlanetTileForID(Enumerable.Range(0, orbit.TilesCount).Where(t => Mathf.Abs(orbit.GetTileCenter(t).normalized.y) < 0.6f)
                    .OrderByDescending(t => there.Count == 0 ? 0f : there.Min(o => (orbit.GetTileCenter(t) - orbit.GetTileCenter(o.Tile)).sqrMagnitude)).First());
                Find.WorldObjects.Add(made);
                return made.Tile.tileId.ToString(CultureInfo.InvariantCulture);
            }
            else if (what == "unplace" || what == "where" || what == "find")
            {
                WorldObject o = Find.WorldObjects.AllWorldObjects.First(x => InSpace(x) && x.Tile.tileId.ToString(CultureInfo.InvariantCulture) == value);
                if (what == "unplace") { o.Destroy(); return "gone"; }
                Rect at = ExpandableWorldObjectsUtility.ExpandedIconScreenRect(o);
                if (what == "where") return string.Format(CultureInfo.InvariantCulture, "x={0:0.0} y={1:0.0} half={2:0.0} hidden={3} show={4:0.000}", at.center.x * Prefs.UIScale, at.center.y * Prefs.UIScale,
                    at.width / 2f * Prefs.UIScale, o.HiddenBehindTerrainNow(), ExpandableWorldObjectsUtility.TransitionPct(o));
                WorldObject first = GenWorldUI.WorldObjectsUnderMouse(new Vector2(at.center.x, UI.screenHeight - at.center.y)).FirstOrDefault();
                return first == null ? "nothing" : first.Tile.tileId.ToString(CultureInfo.InvariantCulture);
            }
            return Info();
        }

        public static string Info()
        {
            WorldCameraDriver d = Find.WorldCameraDriver;
            return string.Format(CultureInfo.InvariantCulture, "joined={0} layer={1} height={2:0.0} wanted={3:0.0} marks={4:0.00} holds={5}", RM_BiomesSettings.worldZoomJoined,
                PlanetLayer.Selected?.Def.defName, Height, wanted(d) + (PlanetLayer.Selected?.ExtraCameraAltitude ?? 0f), Ground(Height), held?.Tile.tileId ?? -1);
        }
    }
}
