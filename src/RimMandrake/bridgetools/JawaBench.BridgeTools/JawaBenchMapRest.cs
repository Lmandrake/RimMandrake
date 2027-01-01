// JawaBenchMapRest.cs - in a game with several walk maps only the map in view runs; the others rest as they stand.
//
// The user, 2026-12-31, of his walks: "Can we somehow combine them?" A tour holds several mods' walks in one game, each on its own map.
// A station shows what happens in the first minutes after he unpauses (two people settle a grudge, a fire spreads, a fighter bleeds). While
// he stands at the first mod, the scenes of the others must wait for him; and five colonies must not cost five times the frame time.
//
// On only when asked (the tool below), for the game that is loaded then: another game, or this one loaded again, runs whole. What rests: every
// thing on a map that is not in view, and what it holds (Thing.DoTick), and the map itself (its weather, fire, plants, power, mod parts). The
// clock, the planet, its people and the parts of a mod that are the game's own go on, so a resting person whose job had a time limit takes a
// new job when the map comes into view.
// Off is the default: nothing is patched before the first "on".
using System;
using System.Linq;
using System.Reflection;
using System.Threading;
using System.Threading.Tasks;
using HarmonyLib;
using RimBridgeServer.Sdk;
using Verse;

namespace JawaBench.BridgeTools
{
    internal static class JawaBenchMapRest
    {
        private static readonly System.WeakReference<Game> Asked = new System.WeakReference<Game>(null);
        private static bool _on;            // read on every tick of every thing: false costs one compare
        private static Map _view;           // the map in view at the start of this tick
        internal static bool Patched;
        internal static int RestedMapTicks;
        internal static string LastFault;

        internal static void Set(bool on)
        {
            if (on && !Patched)
            {
                var h = new Harmony("mandrake.jawabench.maprest");
                const BindingFlags F = BindingFlags.Static | BindingFlags.NonPublic;
                h.Patch(Need(AccessTools.Method(typeof(TickManager), nameof(TickManager.DoSingleTick)), "TickManager.DoSingleTick"),
                    prefix: new HarmonyMethod(typeof(JawaBenchMapRest).GetMethod(nameof(TickPrefix), F)));
                h.Patch(Need(AccessTools.Method(typeof(Thing), nameof(Thing.DoTick)), "Thing.DoTick"),
                    prefix: new HarmonyMethod(typeof(JawaBenchMapRest).GetMethod(nameof(ThingPrefix), F)));
                foreach (string name in new[] { nameof(Map.MapPreTick), nameof(Map.MapPostTick) })
                    h.Patch(Need(AccessTools.Method(typeof(Map), name), "Map." + name), prefix: new HarmonyMethod(typeof(JawaBenchMapRest).GetMethod(nameof(MapPrefix), F)));
                Patched = true;
            }
            Asked.SetTarget(on ? Current.Game : null);
            if (on) LastFault = null;
            _on = on;
            _view = on ? Find.CurrentMap : null;
        }

        private static MethodBase Need(MethodBase m, string name) => m ?? throw new MissingMethodException(name + " is not in this game version");

        internal static bool On => _on && Asked.TryGetTarget(out Game g) && g == Current.Game;

        // one view for the whole tick, so that no map runs half a tick when he goes to another map
        private static void TickPrefix()
        {
            if (!_on) return;
            try
            {
                if (!On) { _on = false; _view = null; return; }
                _view = Find.CurrentMap;
            }
            catch (Exception e) { Fault("tick", e); }
        }

        private static bool ThingPrefix(Thing __instance)
        {
            if (!_on || _view == null) return true;
            try
            {
                Map at = __instance.MapHeld;
                return at == null || at == _view;
            }
            catch (Exception e) { Fault("thing", e); return true; }
        }

        private static bool MapPrefix(Map __instance)
        {
            try
            {
                if (!_on || _view == null || __instance == _view) return true;
                RestedMapTicks++;
                return false;
            }
            catch (Exception e) { Fault("map", e); return true; }
        }

        /// <summary>A fault ends the rest, and every map runs as the game made it.</summary>
        private static void Fault(string where, Exception e)
        {
            _on = false;
            _view = null;
            LastFault = where + ": " + e.GetType().Name + ": " + e.Message;
        }
    }

    public sealed partial class JawaBenchTerrainTools
    {
        [Tool(
            "jawa/map_rest",
            Description = "DEV ONLY (a tour: several walk maps in one game). action=on: from the next tick only the map in view runs; things and maps " +
                "elsewhere rest as they stand until they come into view. It holds for the loaded game and ends when another game, or this save again, is loaded. action=off: every map runs. action=status reads it.",
            ResultDescription = "success, on, patched, view (the map id), resting[] (map ids), restedMapTicks, lastFault.")]
        public static async Task<object> MapRest(
            IRimBridgeContext ctx,
            CancellationToken cancellationToken,
            [ToolParameter(Description = "on | off | status")] string action = "status")
        {
            return await ctx.OnMain(() =>
            {
                string act = (action ?? "status").Trim().ToLowerInvariant();
                if (act != "on" && act != "off" && act != "status") return Fail("Unknown action '" + action + "'. Use on, off or status.");
                if (Current.Game == null || Find.CurrentMap == null) return Fail("No map is in view.");
                try { if (act != "status") JawaBenchMapRest.Set(act == "on"); }
                catch (Exception e) { return Fail("map rest: " + e.GetType().Name + ": " + e.Message); }
                bool on = JawaBenchMapRest.On;
                return (object)new
                {
                    success = true, on, patched = JawaBenchMapRest.Patched, view = Find.CurrentMap.uniqueID,
                    resting = on ? Find.Maps.Where(m => m != Find.CurrentMap).Select(m => m.uniqueID).ToList() : null,
                    restedMapTicks = JawaBenchMapRest.RestedMapTicks, lastFault = JawaBenchMapRest.LastFault, ticksGame = TicksGameSafe()
                };
            }, cancellationToken);
        }
    }
}
