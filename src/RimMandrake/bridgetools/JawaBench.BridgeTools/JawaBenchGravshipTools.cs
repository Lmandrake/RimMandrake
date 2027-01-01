// JawaBenchGravshipTools.cs - gravship launch, travel and landing, driven safely.
//
// GRAVSHIP_LAUNCH_TRAVEL_1 (owner, 2026-08-28: "let's see if you can do it").
//
// FACTS THAT SHAPE THIS FILE, read from 1.6 source:
//  * The vanilla flow is WorldComponent_GravshipController.InitiateTakeoff(engine, tile):
//    capture -> GenerateGravship -> ~10s cutscene -> TakeoffEnded -> AbandonMap (unless a
//    GravAnchor is on the map) + TravelTo. Arrival spawns a GravshipLandingMarker and WAITS
//    for confirmation; marker.BeginLanding(controller) is what the player's confirm does.
//  * The complete launch gate is Building_GravEngine.CanLaunch(console) PLUS the tile-picker
//    closure in CompPilotConsole.StartChoosingDestination_NewTemp: TryGetPathFuelCost with
//    (curTile, tile, 10f, engine.FuelUseageFactor), cost <= TotalFuel, distance <= layer-
//    adjusted MaxLaunchDistance, signal-jammer rule, same-tile-needs-GravAnchor rule, and
//    TileFinder.IsValidTileForNewSettlement(forGravship: true) when no map exists there.
//    We reproduce those calls argument-for-argument; an equivalent-looking check is not
//    the engine's check.
//  * The "DEV: Launch instantly" gizmo sets engine.launchInfo = new LaunchInfo { quality,
//    doNegativeOutcome } before launching. launchInfo left null NREs at landing
//    (WorldComponent_GravshipController reads launchInfo.doNegativeOutcome), so the launch
//    tool always sets it.
//  * ConsumeFuel(tile) burns proportionally from every fuel-providing facility and starts
//    the cooldown; vanilla calls it just before InitiateTakeoff. So do we.
//  * Nothing after InitiateTakeoff is undoable from the bridge, and the origin map is
//    DESTROYED at TakeoffEnded unless a GravAnchor stays behind.

using System;
using System.Collections.Generic;
using System.Linq;
using System.Text;
using System.Threading;
using System.Threading.Tasks;
using RimWorld;
using RimWorld.Planet;
using RimBridgeServer.Sdk;
using UnityEngine;
using Verse;

namespace JawaBench.BridgeTools
{
    public sealed partial class JawaBenchTerrainTools
    {
        // ------------------------------------------------------------------
        // shared: a destination tile on a named planet layer (SEABED_DESCENT_ASCENT_1). The tools used to build
        // every target on the surface, so a flight to the sea-floor layer (or orbit) could not even be asked for.
        private static PlanetTile ResolveTargetTile(int tile, string layer, out string err)
        {
            err = null;
            var grid = Find.WorldGrid;
            if (grid == null) { err = "No WorldGrid. This needs a world loaded."; return PlanetTile.Invalid; }
            PlanetLayer pl = grid.Surface;
            if (!string.IsNullOrWhiteSpace(layer))
            {
                var def = DefDatabase<PlanetLayerDef>.GetNamedSilentFail(layer.Trim());
                if (def == null) { err = "No PlanetLayerDef '" + layer + "'."; return PlanetTile.Invalid; }
                pl = grid.FirstLayerOfDef(def);
                if (pl == null) { err = "PlanetLayerDef '" + layer + "' exists but no layer of it is registered on this world."; return PlanetTile.Invalid; }
            }
            if (tile < 0 || tile >= pl.TilesCount)
            {
                err = "targetTile " + tile + " out of range (0.." + (pl.TilesCount - 1) + ") on layer " + pl.Def.defName + ".";
                return PlanetTile.Invalid;
            }
            return new PlanetTile(tile, pl);
        }

        // shared: resolve the player grav engine, preferring the current map
        // ------------------------------------------------------------------
        private static Building_GravEngine ResolveGravEngine(string expectEngineId, out string engineErr)
        {
            engineErr = null;
            var candidates = new List<Building_GravEngine>();
            foreach (var m in Find.Maps)
            {
                var e = GravshipUtility.GetPlayerGravEngine_NewTemp(m);
                if (e != null) candidates.Add(e);
            }
            if (candidates.Count == 0) { engineErr = "No player grav engine on any map."; return null; }

            Building_GravEngine engine = null;
            if (!string.IsNullOrEmpty(expectEngineId))
            {
                engine = candidates.FirstOrDefault(e => e.ThingID == expectEngineId);
                if (engine == null)
                {
                    engineErr = "expectEngineId '" + expectEngineId + "' matched no player grav engine. Present: "
                        + string.Join(", ", candidates.Select(e => e.ThingID)) + ".";
                    return null;
                }
                return engine;
            }
            if (candidates.Count == 1) return candidates[0];
            engine = candidates.FirstOrDefault(e => e.Map == Find.CurrentMap);
            if (engine != null) return engine;
            engineErr = "Multiple grav engines and none on the current map - pass expectEngineId. Present: "
                + string.Join(", ", candidates.Select(e => e.ThingID)) + ".";
            return null;
        }

        // ------------------------------------------------------------------
        // shared: every gate the game itself runs before a launch, verbatim
        // ------------------------------------------------------------------
        private static List<string> GravshipLaunchGates(
            Building_GravEngine engine, PlanetTile target,
            out float cost, out int distance, out int maxDistLayerAdjusted)
        {
            var reasons = new List<string>();
            cost = -1f; distance = -1;
            var curTile = engine.Map.Tile;

            // Building_GravEngine.CanLaunch, via the console the way CanUseNow does.
            var console = engine.GravshipComponents.OfType<CompPilotConsole>().FirstOrDefault();
            if (console == null)
            {
                reasons.Add("No pilot console is linked to the engine.");
                maxDistLayerAdjusted = 0;
                return reasons;
            }
            var canUse = console.CanUseNow();     // breakdown, console-cell substructure, then engine.CanLaunch
            if (!canUse.Accepted) reasons.Add("Engine refuses: " + canUse.Reason);

            maxDistLayerAdjusted = Mathf.FloorToInt(engine.MaxLaunchDistance / target.Layer.Def.rangeDistanceFactor);

            // The tile-picker closure, argument for argument.
            if (!GravshipUtility.TryGetPathFuelCost(curTile, target, out cost, out distance, 10f, engine.FuelUseageFactor))
                reasons.Add("No fuel path to that tile (CannotLaunchDestination).");
            else
            {
                if (cost > engine.TotalFuel)
                    reasons.Add("Not enough fuel: cost " + cost.ToString("F0") + " > aboard " + engine.TotalFuel.ToString("F0") + ".");
                if (distance > maxDistLayerAdjusted)
                    reasons.Add("Beyond thruster range: distance " + distance + " > " + maxDistLayerAdjusted + ".");
            }
            if (!engine.HasSignalJammer
                && Find.WorldObjects.TryGetWorldObjectAt<MapParent>(target, out var wo)
                && wo.RequiresSignalJammerToReach)
                reasons.Add("Destination requires a signal jammer.");
            if (target == curTile && !engine.Map.listerThings.AnyThingWithDef(ThingDefOf.GravAnchor))
                reasons.Add("Cannot land on the same tile without a grav anchor.");
            var mp = Find.World.worldObjects.MapParentAt(target);
            if (mp == null || !mp.HasMap)
            {
                var sb = new StringBuilder();
                if (!TileFinder.IsValidTileForNewSettlement(target, sb, forGravship: true))
                    reasons.Add("Tile invalid for landing: " + sb);
            }
            return reasons;
        }

        [Tool(
            "jawa/gravship_status",
            Description =
                "Read the whole gravship state machine: the engine (fuel, range, cooldown, missing " +
                "components), and which of the three in-flight states the game is in - cutscene " +
                "running, travelling on the world layer, or WAITING AT A LANDING MARKER for " +
                "confirmation. That third state is the halfway point a failed or abandoned launch " +
                "strands you in; jawa/gravship_land resolves it. Read-only.",
            ResultDescription =
                "success, engines[] (thingId, map, tile, fuel, maxFuel, fuelPerTile, rangeTiles, " +
                "cooldownTicksLeft, missingComponents[], substructureCells, launchInfoSet), " +
                "cutsceneInProgress, travelling, landingConfirmationPending, landingMarker{map,x,z,rot,placed}. " +
                "placed=false: the ship came over a map that already stood, and no place is chosen yet - give x and z to jawa/gravship_land.")]
        public static async Task<object> GravshipStatus(
            IRimBridgeContext ctx,
            CancellationToken cancellationToken)
        {
            return await ctx.OnMain(() =>
            {
                if (!ModsConfig.OdysseyActive) return Fail("Odyssey is not active.");
                var engines = new List<object>();
                foreach (var m in Find.Maps)
                {
                    var e = GravshipUtility.GetPlayerGravEngine_NewTemp(m);
                    if (e == null) continue;
                    engines.Add(new
                    {
                        thingId = e.ThingID,
                        name = e.RenamableLabel,
                        mapId = m.uniqueID,
                        tile = m.Tile.tileId,
                        layer = m.Tile.LayerDef?.defName,
                        x = e.Position.x, z = e.Position.z,
                        fuel = e.TotalFuel, maxFuel = e.MaxFuel,
                        fuelPerTile = e.FuelPerTile,
                        rangeTiles = e.MaxLaunchDistance,
                        cooldownTicksLeft = Math.Max(0, e.cooldownCompleteTick - GenTicks.TicksGame),
                        missingComponents = e.MissingComponents.Select(c => c.defName).ToList(),
                        substructureCells = e.ValidSubstructureNoRegen.Count,
                        launchInfoSet = e.launchInfo != null,
                    });
                }
                var ctrl = Find.GravshipController;
                object marker = null;
                if (ctrl != null && ctrl.LandingAreaConfirmationInProgress)
                {
                    var lm = PendingLandingMarker(out var m);
                    if (lm != null && m != null)
                        marker = new { mapId = m.uniqueID, tile = m.Tile.tileId, layer = m.Tile.LayerDef?.defName, x = lm.Position.x, z = lm.Position.z, rot = lm.GravshipRotation.AsInt, placed = lm.Spawned };
                }
                return (object)new
                {
                    success = true,
                    engineCount = engines.Count,
                    engines,
                    cutsceneInProgress = WorldComponent_GravshipController.CutsceneInProgress,
                    travelling = ctrl != null && ctrl.IsGravshipTravelling,
                    landingConfirmationPending = ctrl != null && ctrl.LandingAreaConfirmationInProgress,
                    landingMarker = marker,
                    // SEABED_DESCENT_ASCENT_1's criterion reads Find.CurrentMap.Tile.Layer directly.
                    currentMapTile = Find.CurrentMap != null ? Find.CurrentMap.Tile.tileId : -1,
                    currentMapLayer = Find.CurrentMap != null ? Find.CurrentMap.Tile.LayerDef?.defName : null,
                    currentMapParent = Find.CurrentMap?.Parent?.def?.defName,
                    ticksGame = TicksGameSafe(),
                };
            }, cancellationToken);
        }

        // ------------------------------------------------------------------
        // shared: the marker of the landing that waits, and the map that it belongs to
        // ------------------------------------------------------------------
        private const System.Reflection.BindingFlags GravshipPrivate =
            System.Reflection.BindingFlags.NonPublic | System.Reflection.BindingFlags.Instance | System.Reflection.BindingFlags.Static;

        // A ship that comes over a map that ALREADY STANDS holds its marker unspawned on the controller, with that map in
        // landingMap (GravshipUtility.ArriveExistingMap); only the player's move tool spawns it. A search of the maps finds nothing.
        private static GravshipLandingMarker PendingLandingMarker(out Map markerMap)
        {
            markerMap = null;
            var ctrl = Find.GravshipController;
            if (ctrl == null) return null;
            var marker = typeof(WorldComponent_GravshipController).GetField("landingMarker", GravshipPrivate)?.GetValue(ctrl) as GravshipLandingMarker;
            if (marker == null)
                foreach (var m in Find.Maps)
                {
                    marker = m.listerThings.AllThings.OfType<GravshipLandingMarker>().FirstOrDefault();
                    if (marker != null) break;
                }
            if (marker != null) markerMap = marker.Spawned ? marker.Map : ctrl.landingMap;
            return marker;
        }

        // What the player's own move tool says of one place (the engine's cell 'at', at the marker's present rotation):
        // Designator_MoveGravship itself, called with the mouse cell that gives that place. It reads Find.CurrentMap.
        private static object PlayerLandingVerdict(GravshipLandingMarker marker, Map markerMap, IntVec3 at, int maxCells, out bool accepted)
        {
            accepted = false;
            var type = typeof(Designator_MoveGravship);
            var adjust = type.GetMethod("GetSizeRotAdjustedCell", GravshipPrivate);
            var whole = type.GetMethod("ValidGravshipLocation", GravshipPrivate);
            var one = type.GetMethod("IsValidCell", GravshipPrivate);
            if (adjust == null || whole == null || one == null)
                return new { unmeasured = "Designator_MoveGravship has no longer the methods GetSizeRotAdjustedCell, ValidGravshipLocation and IsValidCell." };
            if (Find.CurrentMap != markerMap)
                return new { unmeasured = "the landing map " + markerMap.uniqueID + " is not the current map; call jawa/set_current_map first." };
            var tool = new Designator_MoveGravship(markerMap, marker);
            // The place is the mouse cell plus a shift that depends on size and rotation only; read the shift, then undo it.
            var shift = PrefabUtility.GetRoot((IntVec3)adjust.Invoke(tool, new object[] { at }), marker.gravship.Bounds.Size, marker.GravshipRotation) - at;
            var good = new List<IntVec3>(); var bad = new List<IntVec3>();
            var report = (AcceptanceReport)whole.Invoke(tool, new object[] { at - shift, good, bad });
            accepted = report.Accepted && bad.Count == 0;
            var reasons = new Dictionary<string, int>();
            var rows = new List<object>();
            foreach (var c in bad)
            {
                var why = ((AcceptanceReport)one.Invoke(null, new object[] { c, markerMap })).Reason ?? "";
                reasons.TryGetValue(why, out var n); reasons[why] = n + 1;
                if (rows.Count < maxCells) rows.Add(new { x = c.x, z = c.z, reason = why });
            }
            var all = good.Concat(bad).ToList();
            return new
            {
                accepted, reason = report.Reason, cells = all.Count, refusedCount = bad.Count, reasons, refused = rows,
                minX = all.Min(c => c.x), minZ = all.Min(c => c.z), maxX = all.Max(c => c.x), maxZ = all.Max(c => c.z),
            };
        }

        [Tool(
            "jawa/gravship_landing_check",
            Description =
                "Ask the player's own move tool (Designator_MoveGravship) whether the ship that waits to land may stand at a " +
                "place: every hull cell that it refuses, with the game's own reason. Read-only: the ship, its marker and its " +
                "rotation stay as they are. Needs a pending landing (jawa/gravship_status) and the landing map as the current " +
                "map (jawa/set_current_map). x/z is the cell of the grav engine. jawa/gravship_land checks the map bounds " +
                "only and lands where this check refuses, so call this first.",
            ResultDescription =
                "success, at{x,z,rot,mapId}, verdict{accepted, reason, cells, refusedCount, reasons{text:count}, refused[{x,z,reason}], " +
                "minX, minZ, maxX, maxZ (the box of the hull)} or verdict{unmeasured}.")]
        public static async Task<object> GravshipLandingCheck(
            IRimBridgeContext ctx,
            CancellationToken cancellationToken,
            [ToolParameter(Description = "Cell x of the grav engine at the place to test.")] int x,
            [ToolParameter(Description = "Cell z of the grav engine at the place to test.")] int z,
            [ToolParameter(Description = "Rotation 0..3 (N/E/S/W); -1 = as the marker stands.")] int rot = -1,
            [ToolParameter(Description = "Refused cells to list at most. Default 20; refusedCount counts them all.")] int maxCells = 20)
        {
            return await ctx.OnMain(() =>
            {
                if (!ModsConfig.OdysseyActive) return Fail("Odyssey is not active.");
                if (rot > 3) return Fail("rot must be 0..3, or -1.");
                var marker = PendingLandingMarker(out var markerMap);
                if (marker?.gravship == null || markerMap == null) return Fail("No landing is awaiting confirmation.");
                var rotBefore = marker.GravshipRotation;
                try
                {
                    if (rot >= 0) marker.GravshipRotation = new Rot4(rot);
                    var verdict = PlayerLandingVerdict(marker, markerMap, new IntVec3(x, 0, z), maxCells, out _);
                    return (object)new
                    {
                        success = true,
                        at = new { x, z, rot = marker.GravshipRotation.AsInt, mapId = markerMap.uniqueID },
                        verdict,
                        ticksGame = TicksGameSafe(),
                    };
                }
                finally { marker.GravshipRotation = rotBefore; }
            }, cancellationToken);
        }

        // The take-off waits for a picture of the ship, which a headless game never draws, so it stood in the cutscene for
        // ever. This does what WorldComponent_GravshipController does after the picture, with its own two steps.
        private static string LeaveWithNoPicture()
        {
            var type = typeof(WorldComponent_GravshipController);
            var ctrl = Find.GravshipController;
            var ship = type.GetField("gravship", GravshipPrivate);
            var from = type.GetField("map", GravshipPrivate)?.GetValue(ctrl) as Map;
            var ended = type.GetMethod("TakeoffEnded", GravshipPrivate);
            if (ship == null || from == null || ended == null)
                return "WorldComponent_GravshipController has no longer gravship, map or TakeoffEnded; the take-off still waits for its picture.";
            var engine = GravshipUtility.GetPlayerGravEngine_NewTemp(from);
            if (engine == null) return "the engine is no longer on its map";
            // The ordered picture is taken back: its hook would lift the ship a second time when a window draws, and without a
            // window it stays, and the next launch throws on it ("same key ... UnityEngine.Camera").
            var capturer = type.GetField("gravshipCapturer", GravshipPrivate)?.GetValue(ctrl);
            var camera = capturer?.GetType().GetField("captureCam", GravshipPrivate)?.GetValue(capturer) as Camera;
            var hooks = typeof(OnPostRenderHook).GetField("hooks", GravshipPrivate)?.GetValue(null) as System.Collections.IDictionary;
            if (camera == null || hooks == null)
                return "GravshipCapturer.captureCam or OnPostRenderHook.hooks is no longer there; the take-off still waits for its picture.";
            hooks.Remove(camera);
            camera.enabled = false; camera.targetTexture = null;
            GravshipCapturer.IsGravshipRenderInProgress = false;
            ship.SetValue(ctrl, GravshipUtility.GenerateGravship(engine));
            if (from.listerThings.AnyThingWithDef(ThingDefOf.GravAnchor))
            {
                // Rooms first: RebuildData walks the list of rooms, and a room read in that walk rebuilds the list under it
                // ("Collection was modified", NomadH6, 2026-12-24, on a map with ruins).
                from.regionAndRoomUpdater.TryRebuildDirtyRegionsAndRooms();
                from.GetComponent<VacuumComponent>()?.RebuildData();
            }
            ended.Invoke(ctrl, null);
            return null;
        }

        private static string GravshipLaunchBlockedReason()
        {
            if (WorldComponent_GravshipController.CutsceneInProgress)
                return "A gravship cutscene is already in progress.";
            var ctrl = Find.GravshipController;
            if (ctrl != null && ctrl.LandingAreaConfirmationInProgress)
                return "A landing is awaiting confirmation - use the gravship landing tool first.";
            if (ctrl != null && ctrl.IsGravshipTravelling)
                return "The gravship is already travelling.";
            return null;
        }

        [Tool(
            "jawa/gravship_launch_check",
            Description =
                "Every gate the game runs before a gravship launch, reproduced argument-for-argument " +
                "from CompPilotConsole and Building_GravEngine.CanLaunch, WITHOUT launching: fuel " +
                "path and cost at this engine's own fuel factor, range at the destination layer's " +
                "distance factor, console/cooldown/thruster/substructure state, signal jammer, " +
                "same-tile grav-anchor rule, and settlement validity of the target tile. Read-only; " +
                "call before every jawa/gravship_launch.",
            ResultDescription =
                "success, wouldLaunch, reasons[] (empty when wouldLaunch), fuelCost, fuelAboard, " +
                "distance, maxDistance, engineId, originLayer, targetLayer, targetBiome, targetElevation.")]
        public static async Task<object> GravshipLaunchCheck(
            IRimBridgeContext ctx,
            CancellationToken cancellationToken,
            [ToolParameter(Description = "Destination world tile id on 'layer' (the surface when 'layer' is empty).")] int targetTile,
            [ToolParameter(Description = "Engine ThingID to assert, e.g. 'GravEngine64276'. Optional when only one engine exists.")] string expectEngineId = null,
            [ToolParameter(Description = "SEABED_DESCENT_ASCENT_1: PlanetLayerDef defName of the destination layer (e.g. RM_SeabedLayer, Orbit). Empty = the surface.")] string layer = null)
        {
            return await ctx.OnMain(() =>
            {
                if (!ModsConfig.OdysseyActive) return Fail("Odyssey is not active.");
                var blocked = GravshipLaunchBlockedReason();
                if (blocked != null) return Fail(blocked);
                var engine = ResolveGravEngine(expectEngineId, out var err);
                if (engine == null) return Fail(err);
                var target = ResolveTargetTile(targetTile, layer, out var tileErr);
                if (!target.Valid) return Fail(tileErr);
                var reasons = GravshipLaunchGates(engine, target, out var cost, out var dist, out var maxDist);
                return (object)new
                {
                    success = true,
                    wouldLaunch = reasons.Count == 0,
                    reasons,
                    engineId = engine.ThingID,
                    originTile = engine.Map.Tile.tileId,
                    originLayer = engine.Map.Tile.LayerDef?.defName,
                    targetTile,
                    targetLayer = target.LayerDef?.defName,
                    targetBiome = target.Tile?.PrimaryBiome?.defName,
                    targetElevation = target.Tile != null ? (float?)target.Tile.elevation : null,
                    fuelCost = cost,
                    fuelAboard = engine.TotalFuel,
                    distance = dist,
                    maxDistance = maxDist,
                    ticksGame = TicksGameSafe(),
                };
            }, cancellationToken);
        }

#if JAWA_GM_TOOLS
        [Tool(
            "jawa/gravship_launch",
            Description =
                "Launch the player gravship to a world tile - the vanilla dev-gizmo path: set " +
                "LaunchInfo, consume fuel, InitiateTakeoff. 🔴 NOT UNDOABLE, and the origin map is " +
                "DESTROYED when the cutscene ends unless a GravAnchor stays behind. Refuses unless " +
                "every gate jawa/gravship_launch_check reports passes; short fuel refuses, never " +
                "strands. A headless game draws no picture, so there the ship leaves at once with no cutscene (skipCutscene). " +
                "Completion is ASYNCHRONOUS: ~10s cutscene (instant with cutscenes off), " +
                "then AbandonMap+TravelTo, then world travel over game ticks, then a LANDING MARKER " +
                "waits on the destination map - poll jawa/gravship_status and finish with " +
                "jawa/gravship_land. The settle-proximity goodwill confirmation dialog is bypassed " +
                "on purpose; any goodwill consequences of landing near a faction still apply.",
            ResultDescription =
                "success, launched, dryRun, fuelCost, fuelAboard, distance, engineId, originTile, " +
                "targetTile, originMapWillBeDestroyed, skippedCutscene, nextState.")]
        public static async Task<object> GravshipLaunch(
            IRimBridgeContext ctx,
            CancellationToken cancellationToken,
            [ToolParameter(Description = "Destination world tile id on 'layer' (the surface when 'layer' is empty).")] int targetTile,
            [ToolParameter(Description = "Report what would happen without launching. DEFAULTS TRUE - pass false to actually fly.")] bool dryRun = true,
            [ToolParameter(Description = "Launch quality 0..1: sets engine.cooldownCompleteTick exactly as the takeoff ritual would " +
                "(GravshipUtility.LaunchCooldownFromQuality). Does NOT roll a landing-outcome chance: this tool reproduces the " +
                "vanilla 'DEV: Launch instantly' gizmo, which always launches with doNegativeOutcome=false: this call writes a new " +
                "launchInfo with doNegativeOutcome=false, so a launch through this tool never has a negative landing outcome.")] float quality = 1f,
            [ToolParameter(Description = "Engine ThingID to assert, e.g. 'GravEngine64276'. Optional when only one engine exists.")] string expectEngineId = null,
            [ToolParameter(Description = "SEABED_DESCENT_ASCENT_1: PlanetLayerDef defName of the destination layer (e.g. RM_SeabedLayer, Orbit). Empty = the surface.")] string layer = null,
            [ToolParameter(Description = "Leave at once, with no picture and no cutscene. A headless game always does.")] bool skipCutscene = false)
        {
            return await ctx.OnMain(() =>
            {
                if (!ModsConfig.OdysseyActive) return Fail("Odyssey is not active.");
                var blocked = GravshipLaunchBlockedReason();
                if (blocked != null) return Fail(blocked);
                var engine = ResolveGravEngine(expectEngineId, out var err);
                if (engine == null) return Fail(err);
                var target = ResolveTargetTile(targetTile, layer, out var tileErr);
                if (!target.Valid) return Fail(tileErr);

                var reasons = GravshipLaunchGates(engine, target, out var cost, out var dist, out var maxDist);
                bool anchor = engine.Map.listerThings.AnyThingWithDef(ThingDefOf.GravAnchor);
                if (reasons.Count > 0)
                    return Fail("Launch refused:\n - " + string.Join("\n - ", reasons),
                        new { fuelCost = cost, fuelAboard = engine.TotalFuel, distance = dist, maxDistance = maxDist });

                if (dryRun)
                    return (object)new
                    {
                        success = true, launched = false, dryRun = true,
                        engineId = engine.ThingID,
                        originTile = engine.Map.Tile.tileId, originLayer = engine.Map.Tile.LayerDef?.defName,
                        targetTile, targetLayer = target.LayerDef?.defName,
                        fuelCost = cost, fuelAboard = engine.TotalFuel, distance = dist,
                        originMapWillBeDestroyed = !anchor,
                        nextState = "pass dryRun=false to launch",
                        ticksGame = TicksGameSafe(),
                    };

                // The vanilla confirmed-launch closure, minus the two dialogs.
                engine.launchInfo = new LaunchInfo { quality = Mathf.Clamp01(quality), doNegativeOutcome = false };
                WorldComponent_GravshipController.DestroyTreesAroundSubstructure(engine.Map, engine.ValidSubstructure);
                Find.World.renderer.wantedMode = WorldRenderMode.None;
                // 🔑 Read the fuel BEFORE burning it. Reported after ConsumeFuel, fuelAboard
                // is the remainder, under the same name jawa/gravship_launch_check uses for
                // the pre-burn load - so a caller checking cost against aboard reads a
                // launch that had barely enough as one that could not have flown.
                float fuelAboardBefore = engine.TotalFuel;
                engine.ConsumeFuel(target);
                int originTile = engine.Map.Tile.tileId; string originLayer = engine.Map.Tile.LayerDef?.defName;
                bool noPicture = skipCutscene || JawaBenchHeadless.Headless;
                Find.GravshipController.InitiateTakeoff(engine, target);
                if (noPicture)
                {
                    string stuck;
                    try { stuck = LeaveWithNoPicture(); }
                    catch (Exception ex) { stuck = (ex is System.Reflection.TargetInvocationException && ex.InnerException != null ? ex.InnerException : ex).ToString(); }
                    if (stuck != null) return Fail("Launched, but the ship did not leave: " + stuck);
                }

                return (object)new
                {
                    success = true, launched = true, dryRun = false,
                    engineId = engine.ThingID,
                    originTile, originLayer,
                        targetTile, targetLayer = target.LayerDef?.defName,
                    fuelCost = cost, fuelAboard = fuelAboardBefore, distance = dist,
                    originMapWillBeDestroyed = !anchor,
                    skippedCutscene = noPicture,
                    nextState = noPicture ? "travel -> landing marker; poll jawa/gravship_status, then jawa/gravship_land"
                        : "cutscene -> travel -> landing marker; poll jawa/gravship_status, then jawa/gravship_land",
                    ticksGame = TicksGameSafe(),
                };
            }, cancellationToken);
        }

        [Tool(
            "jawa/gravship_land",
            Description =
                "Confirm the pending gravship landing. DEFAULT (skipCutscene=true): place the ship " +
                "SYNCHRONOUSLY, reproducing PlaceGravship + LandingEnded without the render chain - " +
                "measured 2026-08-28, the vanilla capture/cutscene chain WEDGES under automation " +
                "before the ship is placed, and only a save reload recovers. skipCutscene=false " +
                "runs the vanilla marker.BeginLanding cutscene instead (foreground play only). " +
                "Refuses when no landing is waiting (jawa/gravship_status names the state). Lands " +
                "at the marker's position; pass x/z (and rot 0-3) to move it first - bounds-checked " +
                "only: it lands also where the player's own tool refuses, and playerVerdict says so " +
                "(jawa/gravship_landing_check asks before). A ship over a map that already stood has no place " +
                "yet: x and z are required then. Deviation from vanilla: the game speed is left as it was (paused stays paused), not set to Normal. " +
                "A negative landing outcome applies only when the engine's launchInfo has doNegativeOutcome set, which " +
                "jawa/gravship_launch never sets.",
            ResultDescription = "success, landedAt{x,z,rot,mapId}, playerWouldAccept, playerVerdict (jawa/gravship_landing_check), moved, placed, spawnedThings, nextState.")]
        public static async Task<object> GravshipLand(
            IRimBridgeContext ctx,
            CancellationToken cancellationToken,
            [ToolParameter(Description = "Optional new marker x; requires z too.")] int x = -1,
            [ToolParameter(Description = "Optional new marker z; requires x too.")] int z = -1,
            [ToolParameter(Description = "Optional rotation 0..3 (N/E/S/W).")] int rot = -1,
            [ToolParameter(Description = "Place directly without the vanilla cutscene (DEFAULT TRUE; the cutscene wedges under automation).")] bool skipCutscene = true)
        {
            return await ctx.OnMain(() =>
            {
                if (!ModsConfig.OdysseyActive) return Fail("Odyssey is not active.");
                var ctrl = Find.GravshipController;
                if (ctrl == null || !ctrl.LandingAreaConfirmationInProgress)
                    return Fail("No landing is awaiting confirmation.");
                if (WorldComponent_GravshipController.CutsceneInProgress)
                    return Fail("A gravship cutscene is in progress - wait for it to end.");
                var marker = PendingLandingMarker(out var markerMap);
                if (marker == null) return Fail("Controller reports a pending landing but no marker was found on any map.");
                if (markerMap == null) return Fail("The landing marker belongs to no map.");

                // ⛔ EVERY ARGUMENT CHECK RUNS BEFORE THE FIRST MUTATION. Rotating the
                // marker and only then refusing a half-given x/z pair would leave the ship
                // turned by a call that reported failure.
                if ((x >= 0) != (z >= 0)) return Fail("Pass both x and z, or neither.");
                if (rot > 3) return Fail("rot must be 0..3.");
                if (!marker.Spawned && x < 0)
                    return Fail("The ship is over map " + markerMap.uniqueID + ", which already stood, and no place is chosen yet: pass x and z.");

                // Before the turn: the move tool, when it is put away, turns the ship back to how it was picked up.
                if (Find.DesignatorManager?.SelectedDesignator is Designator_MoveGravship) Find.DesignatorManager.Deselect();
                var rotBefore = marker.GravshipRotation;
                bool rotationChanged = false;
                if (rot >= 0 && marker.GravshipRotation.AsInt != rot)
                {
                    marker.GravshipRotation = new Rot4(rot);
                    rotationChanged = true;
                }

                // 🔴 THE BOUNDS CHECK RUNS EVEN WHEN ONLY rot WAS PASSED. GravshipCells
                // depends on rotation, so a rotation-only call at the marker's EXISTING
                // position can push cells off the map exactly like a move can - checking
                // only inside the x/z branch let a bare rotation slip through unchecked
                // and reach PlaceGravshipInMap with out-of-bounds cells at landing.
                var targetPos = (x >= 0 && z >= 0) ? new IntVec3(x, 0, z) : marker.Position;
                foreach (var c in marker.GravshipCells)
                    if (!(c + targetPos).InBounds(markerMap))
                    {
                        // The rotation changed GravshipCells, so it had to be applied
                        // before this check could be made - put it back on refusal.
                        if (rotationChanged) marker.GravshipRotation = rotBefore;
                        return Fail("Ship cell " + (c + targetPos) + " would be out of map bounds at that position.");
                    }

                if (Find.CurrentMap != markerMap) Current.Game.CurrentMap = markerMap;
                bool playerWouldAccept;
                var playerVerdict = PlayerLandingVerdict(marker, markerMap, targetPos, 20, out playerWouldAccept);

                bool moved = rotationChanged;
                if (x >= 0 && z >= 0)
                {
                    marker.Position = targetPos;
                    if (!marker.Spawned) GenSpawn.Spawn(marker, targetPos, markerMap);   // as Designator_MoveGravship.DesignateSingleCell does
                    marker.Notify_Moved();
                    moved = true;
                }
                var at = new { x = marker.Position.x, z = marker.Position.z, rot = marker.GravshipRotation.AsInt, mapId = markerMap.uniqueID };

                if (!skipCutscene)
                {
                    marker.BeginLanding(Find.GravshipController);
                    return (object)new
                    {
                        success = true,
                        landedAt = at,
                        playerWouldAccept, playerVerdict,
                        moved,
                        placed = false,
                        nextState = "vanilla landing cutscene (can wedge under automation); verify with jawa/gravship_status",
                        ticksGame = TicksGameSafe(),
                    };
                }

                // Direct placement: PlaceGravship + LandingEnded, minus the render chain.
                // Every call verified against 1.6 source (WorldComponent_GravshipController).
                var gravship = marker.gravship;
                if (gravship == null) return Fail("Marker holds no gravship.");
                var landPos = marker.Position;
                var landCells = new HashSet<IntVec3>(marker.GravshipCells.Select(c => c + landPos));
                WorldComponent_GravshipController.DestroyTreesAroundSubstructure(markerMap, landCells);
                marker.Destroy();
                try
                {
                    var fld = typeof(WorldComponent_GravshipController).GetField("landingMarker",
                        System.Reflection.BindingFlags.NonPublic | System.Reflection.BindingFlags.Instance);
                    fld?.SetValue(Find.GravshipController, null);
                }
                catch (Exception ex) { Log.Warning("[JawaBench] gravship_land: could not clear landingMarker: " + ex.Message); }

                List<Thing> spawnedThings;
                GravshipPlacementUtility.PlaceGravshipInMap(gravship, landPos, markerMap, out spawnedThings);
                GravshipPlacementUtility.ApplyTemperatureVacuumFromBase(gravship, landPos, markerMap);
                markerMap.listerFilthInHomeArea.RebuildAll();
                markerMap.resourceCounter.UpdateResourceCounts();
                markerMap.wealthWatcher.ForceRecount(allowDuringInit: true);
                markerMap.powerNetManager.UpdatePowerNetsAndConnections_First();
                try
                {
                    var m = typeof(GravshipPlacementUtility).GetMethod("PostSwapMap",
                        System.Reflection.BindingFlags.NonPublic | System.Reflection.BindingFlags.Static);
                    m?.Invoke(null, new object[] { gravship, spawnedThings });
                }
                catch (Exception ex) { Log.Warning("[JawaBench] gravship_land: PostSwapMap: " + ex.Message); }

                var placedEngine = gravship.Engine;
                string outcome = null;
                if (placedEngine?.launchInfo != null && placedEngine.launchInfo.doNegativeOutcome)
                {
                    var def = DefDatabase<LandingOutcomeDef>.AllDefsListForReading
                        .RandomElementByWeight(d => d.weight);
                    def.Worker.ApplyOutcome(gravship);
                    outcome = def.defName;
                }
                Current.Game.Gravship = null;

                // 🔴 LandingEnded DOES NOT ONLY CLEAR THE MARKER. It also nulls the
                // controller's own gravship, map, terrainCapture and moveDesignator, and
                // the public landingMap. Clearing landingMarker alone (above) ends the
                // confirmation prompt and nothing else - and `IsGravshipTravelling` is
                // `gravship != null`, a field still holding the ship this method just
                // placed. Left set, jawa/gravship_status reports the ship as FOREVER IN
                // FLIGHT, jawa/gravship_launch refuses every later launch as "already
                // travelling", and ExposeData writes Scribe_References to a Gravship and a
                // takeoff Map that nothing else references any more.
                // Done here, at the point LandingEnded does it: the placement calls above
                // run in vanilla while these fields are still populated.
                foreach (var ctrlField in new[] { "gravship", "map", "landingMap", "terrainCapture", "moveDesignator" })
                {
                    try
                    {
                        var cf = typeof(WorldComponent_GravshipController).GetField(ctrlField,
                            System.Reflection.BindingFlags.Public | System.Reflection.BindingFlags.NonPublic |
                            System.Reflection.BindingFlags.Instance);
                        if (cf == null)
                        {
                            Log.Warning("[JawaBench] gravship_land: no controller field '" + ctrlField +
                                        "' - RimWorld's internals moved; the controller is left mid-landing.");
                            continue;
                        }
                        cf.SetValue(Find.GravshipController, null);
                    }
                    catch (Exception ex)
                    { Log.Warning("[JawaBench] gravship_land: could not clear " + ctrlField + ": " + ex.Message); }
                }

                Find.Scenario.PostGravshipLanded(markerMap);
                try
                {
                    markerMap.mapDrawer.RegenerateLayerNow(typeof(SectionLayer_GravshipMask));
                    markerMap.mapDrawer.RegenerateLayerNow(typeof(SectionLayer_GravshipHull));
                    markerMap.mapDrawer.RegenerateLayerNow(typeof(SectionLayer_SubstructureProps));
                }
                catch (Exception ex) { Log.Warning("[JawaBench] gravship_land: mask regen: " + ex.Message); }

                return (object)new
                {
                    success = true,
                    landedAt = at,
                    playerWouldAccept, playerVerdict,
                    moved,
                    placed = placedEngine != null && placedEngine.Spawned,
                    engineId = placedEngine?.ThingID,
                    spawnedThings = spawnedThings?.Count ?? 0,
                    negativeOutcome = outcome,
                    nextState = "ship placed synchronously; verify with jawa/gravship_status and rimworld/list_colonists",
                    ticksGame = TicksGameSafe(),
                };
            }, cancellationToken);
        }

        [Tool(
            "jawa/gravship_relocate_same_map",
            Description =
                "Lift a player gravship via GravshipUtility.GenerateGravship and place it synchronously at an offset (dx, dz) " +
                "on the SAME map via GravshipPlacementUtility.PlaceGravshipInMap + PostSwapMap, with no world flight or cutscene. " +
                "Generic instrument for testing gravship carry of buildings and items without flight. Refuses if Odyssey is inactive, " +
                "a gravship is already in flight or awaiting landing confirmation, or destination cells fall out of bounds.",
            ResultDescription =
                "success, engineId, fromX, fromZ, toX, toZ, despawnedInFlight, carriedCount, spawnedThings, placed, ticksGame.")]
        public static async Task<object> GravshipRelocateSameMap(
            IRimBridgeContext ctx,
            CancellationToken cancellationToken,
            [ToolParameter(Description = "Cell X offset on the current map.")] int dx = 12,
            [ToolParameter(Description = "Cell Z offset on the current map.")] int dz = 0,
            [ToolParameter(Description = "Engine ThingID to assert, e.g. 'GravEngine64276'. Optional when only one engine exists.")] string expectEngineId = null)
        {
            return await ctx.OnMain<object>(() =>
            {
                if (!ModsConfig.OdysseyActive || ThingDefOf.GravEngine == null || TerrainDefOf.Substructure == null)
                    return Fail("Odyssey gravship defs are not active.");
                if (dx == 0 && dz == 0)
                    return Fail("Give a non-zero offset (dx or dz).");
                var ctrl = Find.GravshipController;
                if (Current.Game.Gravship != null || WorldComponent_GravshipController.CutsceneInProgress
                    || (ctrl != null && (ctrl.IsGravshipTravelling || ctrl.LandingAreaConfirmationInProgress)))
                    return Fail("A gravship is already in flight or awaiting landing confirmation.");
                var engine = ResolveGravEngine(expectEngineId, out var err);
                if (engine == null) return Fail(err);
                Map map = engine.Map;
                if (map == null) return Fail("Engine is not spawned on a map.");
                engine.substructureDirty = true;
                var validCells = engine.ValidSubstructure.ToList();
                if (validCells.Count == 0)
                    return Fail("Engine " + engine.ThingID + " has no valid substructure cells.");
                var shift = new IntVec3(dx, 0, dz);
                foreach (IntVec3 c in validCells)
                {
                    IntVec3 dest = c + shift;
                    if (!dest.InBounds(map))
                        return Fail("Destination cell " + dest + " is out of map bounds.");
                }
                IntVec3 from = engine.Position;
                IntVec3 root = from + shift;
                try
                {
                    Gravship ship = GravshipUtility.GenerateGravship(engine);
                    if (ship == null) return Fail("GravshipUtility.GenerateGravship returned null.");
                    bool despawned = !engine.Spawned;
                    int carriedCount = ship.Things != null ? ship.Things.Count() : 0;
                    List<Thing> spawnedThings;
                    GravshipPlacementUtility.PlaceGravshipInMap(ship, root, map, out spawnedThings);
                    map.powerNetManager.UpdatePowerNetsAndConnections_First();
                    try
                    {
                        var m = typeof(GravshipPlacementUtility).GetMethod("PostSwapMap",
                            System.Reflection.BindingFlags.Static | System.Reflection.BindingFlags.NonPublic | System.Reflection.BindingFlags.Public);
                        m?.Invoke(null, new object[] { ship, spawnedThings });
                    }
                    catch (Exception ex) { Log.Warning("[JawaBench] gravship_relocate_same_map: PostSwapMap: " + ex.Message); }
                    return (object)new
                    {
                        success = true,
                        engineId = engine.ThingID,
                        fromX = from.x,
                        fromZ = from.z,
                        toX = engine.Position.x,
                        toZ = engine.Position.z,
                        despawnedInFlight = despawned,
                        carriedCount,
                        spawnedThings = spawnedThings?.Count ?? 0,
                        placed = engine.Spawned && engine.Map == map && engine.Position == root,
                        ticksGame = TicksGameSafe(),
                    };
                }
                finally
                {
                    Current.Game.Gravship = null;
                }
            }, cancellationToken);
        }
#endif
    }
}
