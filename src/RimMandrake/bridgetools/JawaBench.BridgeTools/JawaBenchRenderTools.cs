// JawaBenchRenderTools.cs - Group K: map things & buildings, Anomaly, save/load side
// artifacts, rendering/camera/screenshots, terrain/roof/grids (room heat), and a
// diagnostics stat-explanation tool. See
// infrastructure/state/work/BRIDGE_TOOLS_MEDIUM_REMAINING.md (Group K) for the census
// this file answers.
//
// EVERY SIGNATURE READ FROM 1.6 SOURCE, NOT REMEMBERED - GenConstruct.cs, Frame.cs,
// PowerNet.cs, CompPowerTrader.cs, GameComponent_Anomaly.cs, CompHoldingPlatformTarget.cs,
// CompStudiable.cs, Game.cs (DeinitAndRemoveMap), GameDataSaveLoader.cs, GenFilePaths.cs,
// CustomXenotype.cs, Scenario.cs, Ideo.cs, PortraitsCache.cs, TextureAtlasHelper.cs,
// GlobalTextureAtlasManager.cs, Room.cs, GenTemperature.cs, StatWorker.cs, StatExtension.cs.
//
// ONE ROW WAS ALREADY BUILT AND IS SKIPPED HERE: "lock-weather" is jawa/weather_set's
// lockWeather=true path (GameConditionDef "WeatherController" via
// GameCondition_ForceWeather) - already registers a permanent forcing condition, which
// is exactly what this row asked for. See JawaBenchEventTools.cs.
//
// TWO DLC GUARDS THAT ARE NOT OPTIONAL:
//   - jawa/anomaly_monolith_set and jawa/anomaly_containment both require
//     ModsConfig.AnomalyActive. Find.Anomaly is a GameComponent that simply is not
//     added without the DLC, and CompHoldingPlatformTarget/CompStudiable are Anomaly
//     comps that will not exist on any def without it either.
//   - jawa/artifact_transfer's xenotype kind requires ModsConfig.BiotechActive
//     (pawn.genes is a Biotech tracker) and its ideo kind requires
//     ModsConfig.IdeologyActive (mirrors jawa/ideo_of's own guard).
//
// THREAD AFFINITY: same rule as every other file here. Everything that touches game
// state - including RenderTexture/Texture2D work, which is Unity API and doubly
// unforgiving about this - is inside ctx.MainThread.InvokeAsync and nothing else is.

using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using RimBridgeServer.Sdk;
using RimWorld;
using UnityEngine;
using Verse;

namespace JawaBench.BridgeTools
{
    public sealed partial class JawaBenchTerrainTools
    {
        // ================================================================
        //  jawa/blueprint_place
        // ================================================================
        [Tool(
            "jawa/blueprint_place",
            Description =
                "Place a REAL blueprint via GenConstruct.PlaceBlueprintForBuild - the same call " +
                "Designator_Build makes - so the colony's own construction WorkGivers pick it up and " +
                "build it, unlike jawa/build_batch's finished buildings. " +
                "Resolves 'def' as a ThingDef first, then a TerrainDef (for floors/bridges); a def with " +
                "no blueprintDef (BuildableByPlayer false) is REFUSED, not silently ignored. " +
                "🔑 Checked against GenConstruct.CanPlaceBlueprintAt before spawning - a cell that is " +
                "already occupied, out of the map, or otherwise invalid is refused WITH THE ENGINE'S OWN " +
                "REASON; pass ignoreValidity=true to force the spawn anyway (god-mode placement can " +
                "still succeed where the check fails). " +
                "⚠ If the def MADE FROM STUFF and no 'stuff' is given, GenStuff.DefaultStuffFor picks " +
                "one - it is never left null on a stuff-requiring def, which would otherwise silently " +
                "confuse the construction WorkGiver. " +
                "Faction defaults to the player colony ('Player'); an unresolved 'faction' name is " +
                "refused with the live faction list, never silently dropped to no-faction.",
            ResultDescription =
                "success, blueprint (id, defName, label, faction, stuff, position, rotation), " +
                "placementCheck (accepted, reason - from CanPlaceBlueprintAt, even when ignored).")]
        public static async Task<object> BlueprintPlace(
            IRimBridgeContext ctx,
            CancellationToken cancellationToken,
            [ToolParameter(Description = "ThingDef or TerrainDef defName to build, e.g. 'Wall' or 'PavedTile'.")]
            string def = null,
            [ToolParameter(Description = "Cell X.")] int x = -1,
            [ToolParameter(Description = "Cell Z.")] int z = -1,
            [ToolParameter(Description = "Rotation: north/east/south/west, n/e/s/w, or 0-3. Default north.")]
            string rot = "north",
            [ToolParameter(Description = "ThingDef defName for the stuff to build from. Omit to let GenStuff.DefaultStuffFor choose when the def requires stuff.")]
            string stuff = null,
            [ToolParameter(Description = "Faction defName, or 'Player' for the player colony (default).")]
            string faction = null,
            [ToolParameter(Description = "Skip GenConstruct.CanPlaceBlueprintAt and spawn regardless of what it says.")]
            bool ignoreValidity = false)
        {
            return await ctx.OnMain<object>(() =>
            {
                cancellationToken.ThrowIfCancellationRequested();
                string merr;
                var map = MapOrNull(out merr);
                if (map == null) return Fail(merr);
                if (string.IsNullOrWhiteSpace(def)) return Fail("Give a ThingDef or TerrainDef name in 'def'.");
                if (x < 0 || z < 0 || x >= map.Size.x || z >= map.Size.z)
                    return Fail("Cell (" + x + "," + z + ") is outside the map.");

                BuildableDef entDef = DefDatabase<ThingDef>.GetNamedSilentFail(def.Trim());
                if (entDef == null) entDef = DefDatabase<TerrainDef>.GetNamedSilentFail(def.Trim());
                if (entDef == null)
                    return Fail("No ThingDef or TerrainDef '" + def + "'.",
                        new { suggestions = DefSuggestions<ThingDef>(def) });
                if (entDef.blueprintDef == null)
                    return Fail("'" + def + "' has no blueprintDef - it is not BuildableByPlayer, so " +
                                 "GenConstruct.PlaceBlueprintForBuild would crash making one.");

                Rot4 rotation;
                if (!TryRot(rot, out rotation))
                    return Fail("rot must be north/east/south/west, n/e/s/w, or 0-3, got '" + rot + "'.");

                ThingDef stuffDef = null;
                if (!string.IsNullOrWhiteSpace(stuff))
                {
                    stuffDef = DefDatabase<ThingDef>.GetNamedSilentFail(stuff.Trim());
                    if (stuffDef == null)
                        return Fail("No ThingDef '" + stuff + "' for stuff.", new { suggestions = DefSuggestions<ThingDef>(stuff) });
                }
                else if (entDef.MadeFromStuff)
                {
                    stuffDef = GenStuff.DefaultStuffFor(entDef);
                }

                Faction fac;
                if (string.IsNullOrWhiteSpace(faction))
                {
                    fac = Faction.OfPlayer;
                }
                else
                {
                    fac = ResolveFactionArg(faction);
                    if (fac == null) return FactionNotFound(faction);
                }

                var cell = new IntVec3(x, 0, z);
                AcceptanceReport check;
                try { check = GenConstruct.CanPlaceBlueprintAt(entDef, cell, rotation, map, false, null, null, stuffDef); }
                catch (Exception ex) { check = new AcceptanceReport("CanPlaceBlueprintAt threw: " + ex.GetType().Name + ": " + ex.Message); }

                if (!check.Accepted && !ignoreValidity)
                    return Fail("Placement refused by the engine: " + check.Reason, new
                    {
                        placementCheck = new { accepted = false, reason = check.Reason }
                    });

                Blueprint_Build bp;
                try { bp = GenConstruct.PlaceBlueprintForBuild(entDef, cell, map, rotation, fac, stuffDef); }
                catch (Exception ex) { return Fail("PlaceBlueprintForBuild threw: " + ex.GetType().Name + ": " + ex.Message); }
                if (bp == null) return Fail("PlaceBlueprintForBuild returned null.");

                return new
                {
                    success = true,
                    message = "Blueprint for '" + def + "' placed at (" + x + "," + z + ").",
                    blueprint = new
                    {
                        id = bp.ThingID,
                        defName = entDef.defName,
                        label = bp.LabelCap.ToString(),
                        faction = fac != null ? fac.def.defName : null,
                        stuff = stuffDef != null ? stuffDef.defName : null,
                        position = new { x = bp.Position.x, z = bp.Position.z },
                        rotation = rotation.ToString()
                    },
                    placementCheck = new { accepted = check.Accepted, reason = check.Reason },
                    ticksGame = TicksGameSafe()
                };
            }, cancellationToken).ConfigureAwait(false);
        }

        /// <summary>jawa/power_net's `net` block; null when unconnected. Shared with
        /// get_power_nets_batch so the two reads cannot disagree (BATCHREADS_BUILD_ROUND_TRIP_CUT).</summary>
        private static object PowerNetBlock(PowerNet net)
        {
            if (net == null) return null;
            return new
            {
                currentEnergyGainRate = net.CurrentEnergyGainRate(),
                currentStoredEnergy = net.CurrentStoredEnergy(),
                hasPowerSource = net.hasPowerSource,
                connectorsCount = net.connectors.Count,
                transmittersCount = net.transmitters.Count,
                powerCompsCount = net.powerComps.Count,
                batteryCompsCount = net.batteryComps.Count
            };
        }

        // ================================================================
        //  jawa/power_net
        // ================================================================
        [Tool(
            "jawa/power_net",
            Description =
                "Read a building's PowerNet - CurrentEnergyGainRate() and CurrentStoredEnergy(), plus " +
                "connector/transmitter/battery counts - and optionally force that ONE building's " +
                "CompPowerTrader.PowerOn directly, bypassing the net's own restart scheduling. " +
                "⚠ A thing with no CompPower at all is REFUSED, not reported as a net with zero of " +
                "everything. An unconnected CompPower (net == null) is a real, reportable state - " +
                "'connected: false' - not an error. " +
                "⚠ ⚠ forcePowerOn only works on a CompPowerTrader specifically - a battery, transmitter " +
                "or connector-only CompPower is refused by name, since PowerOn does not exist on those. " +
                "The setter itself can silently no-op (Log.Warning, no exception) if the parent does not " +
                "want to be on or is broken down, so powerOnAfter is READ BACK from the comp, never " +
                "assumed to equal what was requested.",
            ResultDescription =
                "success, thing (id, defName), connected, net (currentEnergyGainRate, " +
                "currentStoredEnergy, hasPowerSource, connectorsCount, transmittersCount, powerCompsCount, " +
                "batteryCompsCount) or null, isPowerTrader, powerOnBefore, powerOnAfter, " +
                "energyOutputPerTick.")]
        public static async Task<object> PowerNetTool(
            IRimBridgeContext ctx,
            CancellationToken cancellationToken,
            [ToolParameter(Description = "Thing id of a building carrying CompPower.")]
            string thing = null,
            [ToolParameter(Description = "Set CompPowerTrader.PowerOn on THIS building. Omit to only read.")]
            bool? forcePowerOn = null)
        {
            return await ctx.OnMain<object>(() =>
            {
                cancellationToken.ThrowIfCancellationRequested();
                if (Current.Game == null) return Fail("No game loaded.");

                string terr;
                var t = SystemToolsFindThing(thing, out terr);
                if (t == null) return Fail(terr ?? "No thing.");
                var twc = t as ThingWithComps;
                if (twc == null) return Fail(t.ThingID + " is not a ThingWithComps - it cannot carry CompPower.");
                var cp = twc.GetComp<CompPower>();
                if (cp == null) return Fail(t.ThingID + " (" + (t.def != null ? t.def.defName : "?") + ") has no CompPower.");

                var net = cp.PowerNet;
                var trader = cp as CompPowerTrader;

                bool? before = trader != null ? trader.PowerOn : (bool?)null;
                bool? after = before;
                if (forcePowerOn.HasValue)
                {
                    if (trader == null)
                        return Fail("CompPower on " + t.ThingID + " is a " + cp.GetType().Name +
                                    ", not a CompPowerTrader - PowerOn cannot be forced on it.");
                    try { trader.PowerOn = forcePowerOn.Value; }
                    catch (Exception ex) { return Fail("Setting PowerOn threw: " + ex.GetType().Name + ": " + ex.Message); }
                    after = trader.PowerOn;
                }

                return new
                {
                    success = true,
                    message = net == null
                        ? t.ThingID + " has CompPower but is not connected to any PowerNet."
                        : t.ThingID + "'s net: gain " + net.CurrentEnergyGainRate() + " W/tick-day, stored " + net.CurrentStoredEnergy() + ".",
                    thing = new { id = t.ThingID, defName = t.def != null ? t.def.defName : null },
                    connected = net != null,
                    net = PowerNetBlock(net),
                    isPowerTrader = trader != null,
                    powerOnBefore = before,
                    powerOnAfter = after,
                    energyOutputPerTick = trader != null ? (float?)trader.EnergyOutputPerTick : null,
                    ticksGame = TicksGameSafe()
                };
            }, cancellationToken).ConfigureAwait(false);
        }

        // SystemToolsFindThing walks spawned things plus pawn equipment/apparel/inventory
        // and NOTHING ELSE. An entity on a holding platform or inside another container is
        // DESPAWNED into its holder's innerContainer, so it appears in neither list.
        // Fall back to a recursive walk of every map's thing holders (platforms, caskets,
        // carry trackers) before reporting the entity as missing. alsoGetSpawnedThings is
        // false because SystemToolsFindThing already covered the spawned lister.
        private static Thing FindThingIncludingContainers(string id, out string err)
        {
            var t = SystemToolsFindThing(id, out err);
            if (t != null || string.IsNullOrWhiteSpace(id) || Find.Maps == null) return t;

            var tok = id.Trim();
            var bare = tok.StartsWith("Thing_", StringComparison.OrdinalIgnoreCase) ? tok.Substring(6) : tok;
            var contained = new List<Thing>();
            foreach (var m in Find.Maps)
            {
                try
                {
                    ThingOwnerUtility.GetAllThingsRecursively(
                        m, ThingRequest.ForGroup(ThingRequestGroup.Everything), contained,
                        true, null, false);
                }
                catch { continue; }
                for (int i = 0; i < contained.Count; i++)
                {
                    var h = contained[i];
                    if (h != null && (h.ThingID == tok || h.ThingID == bare)) { err = null; return h; }
                }
            }
            return null;
        }

        // ================================================================
        //  jawa/map_drop
        // ================================================================
        [Tool(
            "jawa/map_drop",
            Description =
                "Free one map mid-session via Game.DeinitAndRemoveMap(map, notifyPlayer) - without " +
                "quitting to the main menu or saving. Deinits every map component, removes it from " +
                "Current.Game.Maps, and switches CurrentMap to whatever is left (or to the world view if " +
                "nothing is). " +
                "⚠ The Map object is DISPOSED by this call - nothing about it is readable afterward, so " +
                "this tool captures index/tile/label BEFORE calling and reports mapCountBefore/After as " +
                "the read-back proof, rather than touching the disposed object. " +
                "🔴 Every field of removedMap is a PRIMITIVE projected out before the deinit. No engine " +
                "object (Map, MapParent, PlanetTile) is ever handed to the serializer: PlanetTile.Tile " +
                "returns a Tile that refers back to the PlanetTile, so serializing one throws " +
                "'Self referencing loop detected' AFTER the map is already gone - reporting failure for " +
                "an action that succeeded.",
            ResultDescription =
                "success, message, removedMap (index, mapId, tile, tileLayer, tileValid, sizeX, sizeZ, " +
                "biome, parentDef, parentLabel, parentFaction), mapCountBefore, mapCountAfter.")]
        public static async Task<object> MapDrop(
            IRimBridgeContext ctx,
            CancellationToken cancellationToken,
            [ToolParameter(Description = "Map index to remove. Omit (-1) to use the current map.")]
            int mapIndex = -1,
            [ToolParameter(Description = "Show the player the 'colony abandoned/map removed' notification.")]
            bool notifyPlayer = true)
        {
            return await ctx.OnMain<object>(() =>
            {
                cancellationToken.ThrowIfCancellationRequested();
                if (Current.Game == null) return Fail("No game loaded.");

                Map map = mapIndex < 0 ? Find.CurrentMap : Find.Maps.FirstOrDefault(m => m.Index == mapIndex);
                if (map == null) return Fail(mapIndex < 0 ? "No current map." : "No map with index " + mapIndex + ".");

                // Everything readable about the map is projected to PRIMITIVES here, before
                // the deinit, for two independent reasons:
                //   1. DeinitAndRemoveMap disposes the Map, so nothing is readable afterward.
                //   2. BRIDGE_MAP_DROP_SERIALIZATION_LOOP_1 - map.Tile is a PlanetTile, whose
                //      .Tile property returns a Tile that refers back to it. Newtonsoft walked
                //      that and threw 'Self referencing loop detected ... Path
                //      result.removedMap.tile.Tile', so the call reported FAILURE for a map
                //      that had already been removed. Never put an engine object in a reply.
                var removedIndex = map.Index;
                var removedMapId = map.uniqueID;
                var removedTileId = map.Tile.tileId;
                bool removedTileValid = map.Tile.Valid;
                string removedTileLayer = null;
                try
                {
                    var layerDef = map.Tile.LayerDef;
                    removedTileLayer = layerDef != null ? layerDef.defName : null;
                }
                catch { removedTileLayer = null; }   // a pocket map's tile has no resolvable layer
                int removedSizeX = map.Size.x, removedSizeZ = map.Size.z;
                string removedBiome = map.Biome != null ? map.Biome.defName : null;
                var parentObj = map.Parent;
                string removedLabel = parentObj != null ? parentObj.Label : null;
                string removedParentDef = parentObj != null && parentObj.def != null ? parentObj.def.defName : null;
                string removedParentFaction = parentObj != null && parentObj.Faction != null && parentObj.Faction.def != null
                    ? parentObj.Faction.def.defName : null;
                var countBefore = Find.Maps.Count;

                try { Current.Game.DeinitAndRemoveMap(map, notifyPlayer); }
                catch (Exception ex) { return Fail("DeinitAndRemoveMap threw: " + ex.GetType().Name + ": " + ex.Message); }

                var countAfter = Find.Maps.Count;

                return new
                {
                    success = true,
                    message = "Map " + removedIndex + " (" + removedLabel + ") removed; " + countBefore + " -> " + countAfter + " map(s).",
                    removedMap = new
                    {
                        index = removedIndex,
                        mapId = removedMapId,
                        tile = removedTileId,
                        tileLayer = removedTileLayer,
                        tileValid = removedTileValid,
                        sizeX = removedSizeX,
                        sizeZ = removedSizeZ,
                        biome = removedBiome,
                        parentDef = removedParentDef,
                        parentLabel = removedLabel,
                        parentFaction = removedParentFaction
                    },
                    mapCountBefore = countBefore,
                    mapCountAfter = countAfter,
                    ticksGame = TicksGameSafe()
                };
            }, cancellationToken).ConfigureAwait(false);
        }

        // ================================================================
        //  jawa/pawn_portrait
        // ================================================================
        [Tool(
            "jawa/pawn_portrait",
            Description =
                "Render a pawn off-screen via PortraitsCache.Get - the same call the colonist bar and " +
                "character cards use - and write the result to a PNG via " +
                "TextureAtlasHelper.WriteDebugPNG(RenderTexture, path). " +
                "⚠ PortraitsCache caches by (pawn, size, rotation, ...) for ~1 real-time second and " +
                "reuses a stale frame within that window; pass forceDirty=true to call " +
                "PortraitsCache.SetDirty(pawn) first and guarantee a fresh render. " +
                "🔴 File write is READ BACK via File.Exists + size, not assumed from a successful call.",
            ResultDescription = "success, pawn, path, width, height, rotation, fileSizeBytes.")]
        public static async Task<object> PawnPortrait(
            IRimBridgeContext ctx,
            CancellationToken cancellationToken,
            [ToolParameter(Description = "Pawn id/name, as accepted by jawa/pawn_stats.")]
            string pawn = null,
            [ToolParameter(Description = "Absolute output PNG path.")]
            string path = null,
            [ToolParameter(Description = "Render width in pixels. Default 256.")]
            int width = 256,
            [ToolParameter(Description = "Render height in pixels. Default 256.")]
            int height = 256,
            [ToolParameter(Description = "north/east/south/west, n/e/s/w, or 0-3. Default south.")]
            string rotation = "south",
            [ToolParameter(Description = "Render headgear.")] bool renderHeadgear = true,
            [ToolParameter(Description = "Render worn clothes.")] bool renderClothes = true,
            [ToolParameter(Description = "Call PortraitsCache.SetDirty(pawn) first to bypass the ~1s cache.")]
            bool forceDirty = false)
        {
            return await ctx.OnMain<object>(() =>
            {
                cancellationToken.ThrowIfCancellationRequested();
                if (Current.Game == null) return Fail("No game loaded.");
                if (string.IsNullOrWhiteSpace(path)) return Fail("Give an absolute output PNG path in 'path'.");
                if (width <= 0 || height <= 0) return Fail("width and height must be positive.");

                string perr;
                var p = FindPawn(pawn, out perr);
                if (p == null) return Fail(perr ?? "No pawn.");

                Rot4 rot;
                if (!TryRot(rotation, out rot))
                    return Fail("rotation must be north/east/south/west, n/e/s/w, or 0-3, got '" + rotation + "'.");

                if (forceDirty) { try { PortraitsCache.SetDirty(p); } catch { } }

                // supersample/compensateForUIScale are OFF so the output PNG is exactly
                // width x height - PortraitsCache.Get otherwise multiplies size by 1.25
                // and Prefs.UIScale, which would make the returned dimensions a surprise.
                RenderTexture rt;
                try { rt = PortraitsCache.Get(p, new Vector2(width, height), rot, default(Vector3), 1f, false, false, renderHeadgear, renderClothes); }
                catch (Exception ex) { return Fail("PortraitsCache.Get threw: " + ex.GetType().Name + ": " + ex.Message); }
                if (rt == null) return Fail("PortraitsCache.Get returned null.");

                try { TextureAtlasHelper.WriteDebugPNG(rt, path); }
                catch (Exception ex) { return Fail("WriteDebugPNG threw: " + ex.GetType().Name + ": " + ex.Message); }

                if (!File.Exists(path)) return Fail("WriteDebugPNG returned but no file exists at '" + path + "'.");
                long size = 0;
                try { size = new FileInfo(path).Length; } catch { }

                return new
                {
                    success = true,
                    message = p.LabelShortCap + "'s portrait written to " + path + " (" + size + " bytes).",
                    pawn = new { id = p.ThingID, name = p.LabelShortCap.ToString() },
                    path,
                    width = rt.width,
                    height = rt.height,
                    rotation = rot.ToString(),
                    fileSizeBytes = size,
                    ticksGame = TicksGameSafe()
                };
            }, cancellationToken).ConfigureAwait(false);
        }

        // ================================================================
        //  jawa/room_heat
        // ================================================================
        [Tool(
            "jawa/room_heat",
            Description =
                "mode=set: write Room.Temperature directly at the room touching (x,z). mode=push: add " +
                "or remove energy via GenTemperature.PushHeat(cell, map, energy) - the same call an " +
                "explosion or a heater's tick uses; a heatless (unroofed) cell spreads the energy across " +
                "its roofed 8-way neighbor rooms instead of failing. " +
                "⚠ EqualizeTemperature runs every room-temperature tick and drags the result back toward " +
                "ambient over time - a pushed or set value is a ONE-TIME nudge, not a lock. " +
                "⚠ A cell with no room (outdoors, or fully unroofed with no roofed neighbor) is REFUSED " +
                "for mode=set (Room.Temperature has no meaning there) and reported as pushed:false for " +
                "mode=push (a true, unforced answer - not an error).",
            ResultDescription =
                "success, mode, cell, and for mode=set: roomId, temperatureBefore, temperatureAfter; " +
                "for mode=push: pushed, directRoom (id, temperature) or null if the energy went to " +
                "neighbor rooms instead.")]
        public static async Task<object> RoomHeat(
            IRimBridgeContext ctx,
            CancellationToken cancellationToken,
            [ToolParameter(Description = "Cell X.")] int x = -1,
            [ToolParameter(Description = "Cell Z.")] int z = -1,
            [ToolParameter(Description = "'set' or 'push'.")]
            string mode = null,
            [ToolParameter(Description = "mode=set: target temperature in °C. mode=push: energy to add (negative to remove).")]
            float value = 0f)
        {
            return await ctx.OnMain<object>(() =>
            {
                cancellationToken.ThrowIfCancellationRequested();
                string merr;
                var map = MapOrNull(out merr);
                if (map == null) return Fail(merr);
                if (x < 0 || z < 0 || x >= map.Size.x || z >= map.Size.z)
                    return Fail("Cell (" + x + "," + z + ") is outside the map.");
                var mo = (mode ?? "").Trim().ToLowerInvariant();
                if (mo != "set" && mo != "push") return Fail("mode must be 'set' or 'push', got '" + mode + "'.");

                var cell = new IntVec3(x, 0, z);
                var cellObj = new { x, z };

                if (mo == "set")
                {
                    Room room;
                    try { room = cell.GetRoom(map); } catch (Exception ex) { return Fail("GetRoom threw: " + ex.GetType().Name + ": " + ex.Message); }
                    if (room == null)
                        return Fail("No room at (" + x + "," + z + ") - Room.Temperature has no meaning outdoors.");

                    var before = room.Temperature;
                    try { room.Temperature = value; }
                    catch (Exception ex) { return Fail("Setting Room.Temperature threw: " + ex.GetType().Name + ": " + ex.Message); }
                    var after = room.Temperature;

                    return new
                    {
                        success = true,
                        message = "Room " + room.ID + " temperature " + before.ToString("0.0") + " -> " + after.ToString("0.0") + " °C.",
                        mode = mo,
                        cell = cellObj,
                        roomId = room.ID,
                        temperatureBefore = before,
                        temperatureAfter = after,
                        ticksGame = TicksGameSafe()
                    };
                }

                bool pushed;
                try { pushed = GenTemperature.PushHeat(cell, map, value); }
                catch (Exception ex) { return Fail("PushHeat threw: " + ex.GetType().Name + ": " + ex.Message); }

                Room direct;
                try { direct = cell.GetRoom(map); } catch { direct = null; }

                return new
                {
                    success = true,
                    message = pushed
                        ? "Pushed " + value + " energy at (" + x + "," + z + ")."
                        : "No room at or adjacent to (" + x + "," + z + ") - nothing received the energy.",
                    mode = mo,
                    cell = cellObj,
                    pushed,
                    directRoom = direct != null ? (object)new { id = direct.ID, temperature = direct.Temperature } : null,
                    ticksGame = TicksGameSafe()
                };
            }, cancellationToken).ConfigureAwait(false);
        }

        // ================================================================
        //  jawa/stat_explain
        // ================================================================
        [Tool(
            "jawa/stat_explain",
            Description =
                "The number AND why it is that number: StatExtension.GetStatValue for the value, then " +
                "StatWorker.GetExplanationFull(StatRequest, numberSense, value) for the SAME breakdown " +
                "text the game's own info card tooltip shows - base value, each StatPart's contribution, " +
                "post-process steps, in order. jawa/pawn_stats and jawa/thing_stats give the number alone; " +
                "this is the only tool that gives the reasoning. Works on a pawn OR an item - both are " +
                "just Things. " +
                "⚠ An unknown StatDef is REFUSED BY NAME with suggestions, never reported as 0/empty.",
            ResultDescription =
                "success, subject (id, defName, label), count, stats[]: defName, label, value, " +
                "valueString, explanation (the full multi-line breakdown). Plus refused[] for any stat " +
                "that did not resolve.")]
        public static async Task<object> StatExplain(
            IRimBridgeContext ctx,
            CancellationToken cancellationToken,
            [ToolParameter(Description = "Thing id - a pawn or an item - as returned by jawa/list_things or jawa/list_pawns.")]
            string subject = null,
            [ToolParameter(Description = "Comma-separated StatDef defNames.")]
            string stats = null)
        {
            return await ctx.OnMain<object>(() =>
            {
                cancellationToken.ThrowIfCancellationRequested();
                if (Current.Game == null) return Fail("No game loaded.");
                if (string.IsNullOrWhiteSpace(stats)) return Fail("Give at least one StatDef name in 'stats'.");

                string terr;
                var t = SystemToolsFindThing(subject, out terr);
                if (t == null) return Fail(terr ?? "No thing.");

                var req = StatRequest.For(t);
                var rows = new List<object>();
                var refused = new List<object>();

                foreach (var raw in stats.Split(new[] { ',', ';', '\n' }, StringSplitOptions.RemoveEmptyEntries))
                {
                    cancellationToken.ThrowIfCancellationRequested();
                    var nm = raw.Trim();
                    if (nm.Length == 0) continue;
                    var sd = DefDatabase<StatDef>.GetNamedSilentFail(nm);
                    if (sd == null)
                    {
                        refused.Add(new { stat = nm, reason = "NoSuchStatDef", suggestions = DefSuggestions<StatDef>(nm) });
                        continue;
                    }

                    float v;
                    try { v = t.GetStatValue(sd); }
                    catch (Exception ex)
                    {
                        refused.Add(new { stat = nm, reason = ex.GetType().Name, message = ex.Message });
                        continue;
                    }

                    string explanation;
                    try { explanation = sd.Worker.GetExplanationFull(req, sd.toStringNumberSense, v); }
                    catch (Exception ex) { explanation = "(GetExplanationFull threw: " + ex.GetType().Name + ": " + ex.Message + ")"; }

                    string vs;
                    try { vs = sd.Worker.ValueToString(v, true, sd.toStringNumberSense); } catch { vs = v.ToString(); }

                    rows.Add(new { defName = sd.defName, label = sd.label, value = v, valueString = vs, explanation });
                }

                if (rows.Count == 0)
                    return Fail("No named stat resolved. Nothing was explained.", new { refused });

                QualityCategory qc;
                bool hasQuality = t.TryGetQuality(out qc);

                return new
                {
                    success = true,
                    message = rows.Count + " stat(s) explained for " + t.ThingID + (refused.Count > 0 ? ", " + refused.Count + " REFUSED" : "") + ".",
                    subject = new
                    {
                        id = t.ThingID,
                        defName = t.def != null ? t.def.defName : null,
                        label = t.LabelCap.ToString(),
                        quality = hasQuality ? qc.ToString() : null
                    },
                    count = rows.Count,
                    stats = rows,
                    refused,
                    ticksGame = TicksGameSafe()
                };
            }, cancellationToken).ConfigureAwait(false);
        }
    }
}
