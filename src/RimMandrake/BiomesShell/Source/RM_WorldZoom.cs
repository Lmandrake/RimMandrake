using System;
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
    public static class RM_WorldZoom
    {
        static AccessTools.FieldRef<WorldCameraDriver, float> wanted, offset, decay;
        static AccessTools.FieldRef<WorldCameraDriver, PlanetLayer> lastLayer;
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
            }
            catch (Exception e) { Log.Error(RM_BiomesMod.LogPrefix + "the zoom of the world map stays the game's own: " + e); }
        }

        /// <summary>The camera's distance from the middle of the ground, whichever layer is chosen.</summary>
        public static float Height => (Find.WorldCamera.transform.position - Find.WorldGrid.Surface.Origin).magnitude;

        /// <summary>How much of the marks of the ground shows at this height, 1 to 0. For everything that is drawn over the ground.</summary>
        public static float Ground(float height) => (float)RM_WorldZoomKernel.Ground(height);

        /// <summary>How much of what belongs to the view from orbit shows over the ground, 0 to 1: all of it at the height where the orbit begins.</summary>
        public static float Orbit(float height) => (float)RM_WorldZoomKernel.Orbit(height);

        public struct State { public PlanetLayer layer; public float camera, wanted, desired; }

        static void Before(WorldCameraDriver __instance, out State __state)
        {
            __state = default;
            if (Find.World == null || PlanetLayer.Selected == null) return;
            PlanetLayer l = PlanetLayer.Selected;
            __state = new State { layer = l, camera = __instance.altitude + offset(__instance) + decay(__instance), desired = wanted(__instance), wanted = wanted(__instance) + l.ExtraCameraAltitude };
        }

        static void After(WorldCameraDriver __instance, State __state)
        {
            PlanetLayer was = __state.layer;
            if (was == null || Find.World == null) return;      // the game went to its menu between the two halves
            PlanetLayer now = PlanetLayer.Selected;
            if (now == null) return;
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

        // ---------------------------------------------------------------- bridge helpers (jawa/static_call)
        /// <summary>"on" with "true" or "false": the switch in Mod Settings, not saved until the settings are written. "wheel" with a number: so many steps
        /// out (or in, below 0) through the game's own reading of the wheel. "layer" with a name: that layer is chosen, as its button does. Any other word: only what is.</summary>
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
            return Info();
        }

        public static string Info()
        {
            WorldCameraDriver d = Find.WorldCameraDriver;
            return string.Format(CultureInfo.InvariantCulture, "joined={0} layer={1} height={2:0.0} wanted={3:0.0} marks={4:0.00}", RM_BiomesSettings.worldZoomJoined,
                PlanetLayer.Selected?.Def.defName, Height, wanted(d) + (PlanetLayer.Selected?.ExtraCameraAltitude ?? 0f), Ground(Height));
        }
    }
}
