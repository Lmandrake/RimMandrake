// JawaBenchFixedSun.cs - on a test game a map of an Ash'karr biome gets the fixed sun of its place on Ash'karr.
//
// The rules, the curve and why: JawaBenchFixedSunCore.cs. The places: JawaBenchFixedSunPlaces.cs (fixed_sun_places.py).
// Always on, from the start of the game, so a loaded save, a new map and a walk have it with no call and nothing is written
// into a save. While Alien Worlds - Tidally Locked is on the mod list (the campaign), every hook here returns at once: that
// mod locks the sun, and what the campaign shows does not change.
//
// What it holds still for the tile of such a map:
//   - where the tile is: WorldGrid.LongLatOf answers the latitude and longitude of its place, so that every mod that works
//     the sun's height or bearing from the tile (Direct Sun's shade, the lean of trees) agrees with the light;
//   - the light: GenCelestial.CelestialSunGlow(PlanetTile, int), which each reader of daylight goes through;
//   - the direction of shadows: GenCelestial.GetLightSourceInfo;
//   - the air: no warm noon and no cold midnight (TileTemperaturesComp), and no seasons, as in the campaign.
// The clock still counts hours: people still sleep and plants still rest by it, in the campaign too.
// ⛔ NO jawa/ PREFIXES IN PROSE IN THIS FILE: build.py scans the assembly for them.
using System;
using System.Collections.Generic;
using System.Linq;
using System.Reflection;
using System.Threading;
using System.Threading.Tasks;
using HarmonyLib;
using RimBridgeServer.Sdk;
using RimWorld;
using RimWorld.Planet;
using UnityEngine;
using Verse;
using Core = JawaBench.BridgeTools.JawaBenchFixedSunCore;

namespace JawaBench.BridgeTools
{
    internal static class JawaBenchFixedSun
    {
        internal const string PlanetMod = "7f.alienworlds.tidallylocked";
        internal static volatile string Mode = Core.DefaultMode;
        internal static string InstallError = "not installed";      // null when every hook is on
        internal static int Faults;
        internal static string LastFault;
        private static bool _attempted;
        private static int _planetMod = -1;     // -1 not read; the mod list does not change while the game runs

        internal static void Install()
        {
            if (_attempted) return;
            _attempted = true;
            try
            {
                var h = new Harmony("mandrake.jawabench.fixedsun");
                h.Patch(Need(AccessTools.Method(typeof(WorldGrid), nameof(WorldGrid.LongLatOf), new[] { typeof(PlanetTile) }), "WorldGrid.LongLatOf"),
                    postfix: new HarmonyMethod(typeof(JawaBenchFixedSun), nameof(LongLatPostfix)));
                h.Patch(Need(AccessTools.Method(typeof(GenCelestial), nameof(GenCelestial.CelestialSunGlow), new[] { typeof(PlanetTile), typeof(int) }), "GenCelestial.CelestialSunGlow"),
                    postfix: new HarmonyMethod(typeof(JawaBenchFixedSun), nameof(GlowPostfix)));
                h.Patch(Need(AccessTools.Method(typeof(GenCelestial), nameof(GenCelestial.GetLightSourceInfo)), "GenCelestial.GetLightSourceInfo"),
                    postfix: new HarmonyMethod(typeof(JawaBenchFixedSun), nameof(LightPostfix)));
                h.Patch(Need(AccessTools.Method(typeof(GenTemperature), nameof(GenTemperature.SeasonalShiftAmplitudeAt), new[] { typeof(PlanetTile) }), "GenTemperature.SeasonalShiftAmplitudeAt"),
                    postfix: new HarmonyMethod(typeof(JawaBenchFixedSun), nameof(SeasonPostfix)));
                Type cached = typeof(TileTemperaturesComp).GetNestedType("CachedTileTemperatureData", BindingFlags.NonPublic | BindingFlags.Public);
                h.Patch(Need(cached == null ? null : AccessTools.Method(cached, "CalculateOutdoorTemperatureAtTile"), "TileTemperaturesComp.CachedTileTemperatureData.CalculateOutdoorTemperatureAtTile"),
                    prefix: new HarmonyMethod(typeof(JawaBenchFixedSun), nameof(AirPrefix)));
                InstallError = null;
            }
            catch (Exception e)
            {
                InstallError = e.GetType().Name + ": " + e.Message;
                Log.Warning("[JawaBench] fixed sun NOT installed whole: " + InstallError + " - a test map may have a day and a night.");
            }
        }

        private static MethodBase Need(MethodBase m, string name)
        {
            if (m == null) throw new MissingMethodException(name + " not found");
            return m;
        }

        internal static bool PlanetModLoaded()
        {
            if (_planetMod < 0)
                _planetMod = LoadedModManager.RunningModsListForReading.Any(m => m.PackageIdPlayerFacing != null
                    && m.PackageIdPlayerFacing.StartsWith(PlanetMod, StringComparison.OrdinalIgnoreCase)) ? 1 : 0;
            return _planetMod == 1;
        }

        /// <summary>The place of the map that stands on this tile, or null: no map there, or the game's own sun stays.</summary>
        internal static FixedSunPlace? PlaceAt(PlanetTile tile)
        {
            if (Mode == "off" || PlanetModLoaded() || !tile.Valid) return null;
            List<Map> maps = Current.Game?.Maps;
            if (maps == null || Find.World?.grid == null) return null;
            for (int i = 0; i < maps.Count; i++)
                if (maps[i] != null && maps[i].Tile == tile)
                    return Core.PlaceOf(Mode, false, tile.Layer.IsRootSurface, Find.WorldGrid[tile].PrimaryBiome?.defName, JawaBenchFixedSunPlaces.Table);
            return null;
        }

        private static void Fault(Exception e)
        {
            Interlocked.Increment(ref Faults);
            LastFault = e.GetType().Name + ": " + e.Message;
        }

        private static void LongLatPostfix(PlanetTile tile, ref Vector2 __result)
        {
            try { if (PlaceAt(tile) is FixedSunPlace p) __result = new Vector2(p.Lon, p.Lat); }
            catch (Exception e) { Fault(e); }
        }

        private static void GlowPostfix(PlanetTile tile, ref float __result)
        {
            try { if (PlaceAt(tile) is FixedSunPlace p) __result = Core.Glow(Core.Height(p.Lat, p.Lon)); }
            catch (Exception e) { Fault(e); }
        }

        private static void LightPostfix(Map map, GenCelestial.LightType type, ref GenCelestial.LightInfo __result)
        {
            try
            {
                if (!(PlaceAt(map.Tile) is FixedSunPlace p)) return;
                bool day = type == GenCelestial.LightType.LightingSun
                    || (type == GenCelestial.LightType.Shadow && GenCelestial.IsDaytime(Core.Glow(Core.Height(p.Lat, p.Lon))));
                Core.LightVector(Core.DayPercent(p.Lat, p.Lon), day, out float x, out float y);
                __result.vector = new Vector2(x, y);
            }
            catch (Exception e) { Fault(e); }
        }

        private static void SeasonPostfix(PlanetTile tile, ref float __result)
        {
            try { if (PlaceAt(tile) != null) __result = 0f; }
            catch (Exception e) { Fault(e); }
        }

        private static void AirPrefix(PlanetTile ___tile, ref bool includeDailyVariations)
        {
            try { if (includeDailyVariations && PlaceAt(___tile) != null) includeDailyVariations = false; }
            catch (Exception e) { Fault(e); }
        }

        /// <summary>What one map's sun does, read from the game's own method over the next day, never from our own claim.</summary>
        internal static object Row(Map map)
        {
            var glows = new List<float>();
            bool tile = map.Tile.Valid;
            for (int i = 0; tile && i < 24; i++) glows.Add(GenCelestial.CelestialSunGlow(map.Tile, Find.TickManager.TicksAbs + i * 2500));
            string biome = tile ? Find.WorldGrid[map.Tile].PrimaryBiome?.defName : null;
            FixedSunPlace? p = PlaceAt(map.Tile);
            Vector2 at = tile ? Find.WorldGrid.LongLatOf(map.Tile) : Vector2.zero;
            double height = Core.Height(at.y, at.x);
            bool moves = Core.Moves(glows);
            return new
            {
                mapId = map.uniqueID,
                current = map == Find.CurrentMap,
                pocket = map.IsPocketMap,
                tile = map.Tile.tileId,
                biome,
                mapBiome = map.Biome?.defName,
                planetBiome = biome != null && JawaBenchFixedSunPlaces.Table.ContainsKey(biome),
                noSky = map.Biome != null && map.Biome.disableSkyLighting,
                lockedBy = p != null ? "companion" : tile && !moves && PlanetModLoaded() ? "planet_mod" : "none",
                sunMoves = tile ? (bool?)moves : null,
                place = p == null ? null : (object)new { tile = p.Value.Tile, lat = p.Value.Lat, lon = p.Value.Lon },
                sunHeight = tile && !moves ? (double?)Math.Round(height, 1) : null,
                light = tile && !moves ? Core.Light(height) : null,
                glowNow = tile ? (float?)glows[0] : null,
                glowMin = tile ? (float?)glows.Min() : null,
                glowMax = tile ? (float?)glows.Max() : null,
                skyGlow = map.skyManager.CurSkyGlow,
                outdoorTemp = map.mapTemperature.OutdoorTemp
            };
        }
    }

    public sealed partial class JawaBenchTerrainTools
    {
        [Tool(
            "jawa/fixed_sun",
            Description = "Ash'karr is locked to its star: a place there has one light for ever. On a game without the planet mod " +
                "every surface map of an Ash'karr biome gets the fixed light, shadow direction and even air of a real tile of " +
                "that biome, by itself, with no call. action=status (default): each map's sun, read over the next 24 hours from " +
                "the game's own method: sunMoves, sunHeight in degrees, light (day, dusk, night), lockedBy. action=mode with " +
                "mode=planet (the default), all (a map of any other biome too: the light of the yard where the game starts) or " +
                "off (the game's own turning sun, to compare). The mode holds until the game closes. A mod that kept the sun's " +
                "direction when its map was made reads a changed mode after a save and a load.",
            ResultDescription = "success, mode, planetMod, installed, installError, faults, lastFault, maps[] {mapId, current, tile, biome, planetBiome, " +
                "lockedBy, sunMoves, sunHeight, light, glowNow, glowMin, glowMax, skyGlow, outdoorTemp, place}.")]
        public static async Task<object> FixedSun(
            IRimBridgeContext ctx,
            CancellationToken cancellationToken,
            [ToolParameter(Description = "status | mode")] string action = "status",
            [ToolParameter(Description = "mode: planet | all | off")] string mode = "")
        {
            return await ctx.OnMain<object>(() =>
            {
                JawaBenchFixedSun.Install();
                string act = (action ?? "").Trim().ToLowerInvariant();
                if (act == "mode")
                {
                    string m = (mode ?? "").Trim().ToLowerInvariant();
                    if (!Core.Modes.Contains(m)) return Fail("mode is '" + mode + "', not one of " + string.Join(", ", Core.Modes) + ".");
                    JawaBenchFixedSun.Mode = m;
                    Find.World?.GetComponent<TileTemperaturesComp>()?.ClearCaches();
                }
                else if (act != "status") return Fail("action is '" + action + "', not status or mode.");
                return new
                {
                    success = true,
                    mode = JawaBenchFixedSun.Mode,
                    planetMod = JawaBenchFixedSun.PlanetModLoaded(),
                    installed = JawaBenchFixedSun.InstallError == null,
                    installError = JawaBenchFixedSun.InstallError,
                    faults = JawaBenchFixedSun.Faults,
                    lastFault = JawaBenchFixedSun.LastFault,
                    maps = Current.Game == null ? new List<object>() : Current.Game.Maps.Select(JawaBenchFixedSun.Row).ToList()
                };
            }, cancellationToken);
        }
    }
}
