using System;
using System.Collections.Generic;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using RimBridgeServer.Sdk;
using RimWorld;
using Verse;
using Verse.AI.Group;
using VT = JawaBench.BridgeTools.JawaBenchVitals;

namespace JawaBench.BridgeTools
{
    // jawa/site_census: the quiet reading of EVERY map, in one main-thread call (RIMMANDRAKE_FIND_HOW_A_DORMANT_MECHANOID_CLUSTER_PASSED,
    // page design/RimMandrake/quiet_enforcement_2026-12-14.md). The danger it guards: the range census read jawa/list_pawns,
    // which reads the CURRENT map only, so the dormant mechanoids and fleshbeasts that map generation left on map 0 of the
    // Ignition range saves and on three extra maps of LeaningScrub's range were never read (2026-12-14 scan: 170 and 125
    // interferers). The Python side (src/RimMandrake/Utils/site_watch.py) calls this after every load and clock advance
    // through the shared client and decides; this tool only reads. A pawn row that throws is listed in readErrors: never
    // left out silently.
    public sealed partial class JawaBenchTerrainTools
    {
        private const int SiteCensusRowCap = 200;

        [Tool(
            "jawa/site_census",
            Description =
                "READ ONLY. The quiet reading of every map in one call: each hostile pawn (pawn.HostileTo(player), asleep, " +
                "dormant, fogged or downed included) with its lord job, every hostile lord, every hostile threat structure (the vitals classifier: turret, spawner, dormant, condition causer), downed or mental player colonists, " +
                "fires and game conditions; and the storyteller switch, the incident queue and whether the calm is on. " +
                "Changes nothing. site_watch.py (the bridge client's quiet reading) decides what is a breach.",
            ResultDescription =
                "success, ticksGame, currentMap (uniqueID), storyteller (DebugSettings.enableStoryteller), queued (incident queue " +
                "count), calm (the quiet_site calm is on), maps[]: id, index, current, size, hostiles[] (id, def, kind, faction, " +
                "x, z, downed, dormant, fogged, mental, lord), hostilesTotal, lords[] (job, faction, pawns), threats[] (id, def, faction, x, z, turret, spawner, dormant, causer), colonists[] (id, x, z, " +
                "downed, mental), fires (count), fireCells[] (first cells), conditions[] (def, forcedWeather); readErrors[].")]
        public static async Task<object> SiteCensus(IRimBridgeContext ctx, CancellationToken cancellationToken)
        {
            return await ctx.OnMain<object>(() =>
            {
                cancellationToken.ThrowIfCancellationRequested();
                if (Current.Game == null || Find.Maps == null || Faction.OfPlayer == null)
                    return new { success = false, message = "No game is loaded." };
                var player = Faction.OfPlayer;
                var readErrors = new List<string>();
                var maps = new List<object>();
                foreach (var map in Find.Maps)
                {
                    if (map == null || map.mapPawns == null) continue;
                    var hostiles = new List<object>();
                    int hostilesTotal = 0;
                    var colonists = new List<object>();
                    foreach (var p in map.mapPawns.AllPawnsSpawned.ToList())
                    {
                        try
                        {
                            if (p == null || p.Dead) continue;
                            if (p.Faction == player && p.RaceProps != null && p.RaceProps.Humanlike)
                            {
                                if (p.Downed || p.InMentalState)
                                    colonists.Add(new { id = p.ThingID, x = p.Position.x, z = p.Position.z, downed = p.Downed,
                                                        mental = p.MentalStateDef?.defName });
                                continue;
                            }
                            if (p.IsPrisonerOfColony || !p.HostileTo(player)) continue;
                            hostilesTotal++;
                            if (hostiles.Count >= SiteCensusRowCap) continue;
                            var dormant = p.GetComp<CompCanBeDormant>();
                            hostiles.Add(new
                            {
                                id = p.ThingID, def = p.def?.defName, kind = p.kindDef?.defName, faction = p.Faction?.def?.defName,
                                x = p.Position.x, z = p.Position.z, downed = p.Downed,
                                dormant = dormant != null && !dormant.Awake,
                                fogged = p.Position.InBounds(map) && map.fogGrid != null && map.fogGrid.IsFogged(p.Position),
                                mental = p.MentalStateDef?.defName,
                                lord = p.GetLord()?.LordJob?.GetType().Name,
                            });
                        }
                        catch (Exception e) { readErrors.Add("map " + map.uniqueID + " pawn " + (p?.ThingID ?? "?") + ": " + e.GetType().Name + " " + e.Message); }
                    }
                    var lords = new List<object>();
                    foreach (var l in map.lordManager?.lords ?? new List<Lord>())
                    {
                        try
                        {
                            if (l?.faction == null || !l.faction.HostileTo(player)) continue;
                            lords.Add(new { job = l.LordJob?.GetType().Name, faction = l.faction.def?.defName, pawns = l.ownedPawns?.Count ?? 0 });
                        }
                        catch (Exception e) { readErrors.Add("map " + map.uniqueID + " lord: " + e.GetType().Name + " " + e.Message); }
                    }
                    var threats = new List<object>();
                    foreach (var b in map.listerBuildings.allBuildingsNonColonist.ToList())
                    {
                        try
                        {
                            bool turret, spawner, asleep, causer;
                            if (!VT.IsThreatStructure(b, player, out turret, out spawner, out asleep, out causer)) continue;
                            threats.Add(new { id = b.ThingID, def = b.def?.defName, faction = b.Faction?.def?.defName,
                                              x = b.Position.x, z = b.Position.z, turret, spawner, dormant = asleep, causer });
                        }
                        catch (Exception e) { readErrors.Add("map " + map.uniqueID + " building " + (b?.ThingID ?? "?") + ": " + e.GetType().Name + " " + e.Message); }
                    }
                    var fires = map.listerThings.ThingsOfDef(ThingDefOf.Fire);
                    var conditions = new List<object>();
                    try
                    {
                        var all = new List<GameCondition>();
                        map.gameConditionManager.GetAllGameConditionsAffectingMap(map, all);
                        foreach (var c in all)
                            conditions.Add(new { def = c.def?.defName, forcedWeather = c is GameCondition_ForceWeather });
                    }
                    catch (Exception e) { readErrors.Add("map " + map.uniqueID + " conditions: " + e.GetType().Name + " " + e.Message); }
                    maps.Add(new
                    {
                        id = map.uniqueID, index = map.Index, current = map == Find.CurrentMap, size = map.Size.x + "x" + map.Size.z,
                        hostiles, hostilesTotal, lords, threats, colonists,
                        fires = fires.Count, fireCells = fires.Take(20).Select(f => f.Position.x + "," + f.Position.z).ToList(),
                        conditions,
                    });
                }
                return new
                {
                    success = true, ticksGame = TicksGameSafe(), currentMap = Find.CurrentMap?.uniqueID ?? -1,
                    storyteller = DebugSettings.enableStoryteller, queued = Find.Storyteller?.incidentQueue?.Count ?? -1,
                    calm = JawaBenchCalm.Active(), maps, readErrors,
                };
            }, cancellationToken).ConfigureAwait(false);
        }
    }
}
