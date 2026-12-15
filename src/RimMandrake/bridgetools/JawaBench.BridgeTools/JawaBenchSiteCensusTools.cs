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
                "READ ONLY. The quiet reading of every map in one call: each hostile pawn (pawn.HostileTo(player), or of a " +
                "faction or lord hostile to the player, since HostileTo is false for an activity-dormant pawn; asleep, dormant, " +
                "fogged, downed or held in a container such as an ancient casket included) with its lord job, every hostile lord, every hostile threat structure (the vitals classifier: turret, spawner, dormant, condition causer), downed or mental player colonists, " +
                "fires and game conditions; and the storyteller switch, the incident queue and whether the calm is on. " +
                "Changes nothing. site_watch.py (the bridge client's quiet reading) decides what is a breach.",
            ResultDescription =
                "success, ticksGame, currentMap (uniqueID), storyteller (DebugSettings.enableStoryteller), queued (incident queue " +
                "count), calm (the quiet_site calm is on), maps[]: id, index, current, size, hostiles[] (id, def, kind, faction, " +
                "x, z, downed, dormant, activityDormant, hostileTo, held, fogged, mental, lord), hostilesTotal, lords[] (job, faction, pawns, members[] (id, def, spawned, dead, onMap, holder, x, z, listed; a null member reads state null): a member not in the map's pawn lists is added to hostiles with viaLord), threats[] (id, def, faction, x, z, turret, spawner, dormant, causer), colonists[] (id, x, z, " +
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
                    var listed = new HashSet<string>();
                    var colonists = new List<object>();
                    // AllPawns: spawned pawns and pawns held in a container on the map (an ancient casket's sleepers)
                    foreach (var p in map.mapPawns.AllPawns.ToList())
                    {
                        try
                        {
                            if (p == null || p.Dead) continue;
                            if (p.Faction == player && p.RaceProps != null && p.RaceProps.Humanlike && p.Spawned)
                            {
                                if (p.Downed || p.InMentalState)
                                    colonists.Add(new { id = p.ThingID, x = p.Position.x, z = p.Position.z, downed = p.Downed,
                                                        mental = p.MentalStateDef?.defName });
                                continue;
                            }
                            if (p.IsPrisonerOfColony || p.Faction == player) continue;
                            // GenHostility.HostileTo answers false for an activity-dormant pawn (Anomaly's
                            // Pawn_ActivityTracker), so a dormant cluster reads as not hostile; its faction and its lord
                            // still are (RIMMANDRAKE_FIND_HOW_A_DORMANT_MECHANOID_CLUSTER_PASSED, live proof 2026-12-14)
                            bool hostileTo = p.HostileTo(player);
                            var lordFaction = p.GetLord()?.faction;
                            if (!hostileTo && !(p.Faction != null && p.Faction.HostileTo(player))
                                && !(lordFaction != null && lordFaction.HostileTo(player))) continue;
                            hostilesTotal++;
                            listed.Add(p.ThingID);
                            if (hostiles.Count >= SiteCensusRowCap) continue;
                            var dormant = p.GetComp<CompCanBeDormant>();
                            bool activityDormant = p.activity != null && p.activity.IsDormant;
                            var at = p.PositionHeld;
                            hostiles.Add(new
                            {
                                id = p.ThingID, def = p.def?.defName, kind = p.kindDef?.defName, faction = p.Faction?.def?.defName,
                                x = at.x, z = at.z, downed = p.Downed,
                                dormant = (dormant != null && !dormant.Awake) || activityDormant || !p.Spawned,
                                activityDormant, hostileTo, held = !p.Spawned,
                                fogged = at.InBounds(map) && map.fogGrid != null && map.fogGrid.IsFogged(at),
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
                            // each member as the lord holds it: a member that the map's pawn lists do not hold (a null left
                            // by a def that did not load, a pawn not on this map) is named here, never lost
                            var members = new List<object>();
                            foreach (var m in l.ownedPawns ?? new List<Pawn>())
                            {
                                if (m == null) { members.Add(new { id = (string)null, state = "null" }); continue; }
                                var mat = m.PositionHeld;
                                members.Add(new { id = m.ThingID, def = m.def?.defName, spawned = m.Spawned, dead = m.Dead,
                                                  onMap = m.MapHeld == map, holder = m.ParentHolder?.GetType().Name,
                                                  x = mat.x, z = mat.z, listed = listed.Contains(m.ThingID) });
                                if (!m.Dead && !listed.Contains(m.ThingID))
                                {
                                    var md = m.GetComp<CompCanBeDormant>();
                                    bool mActivity = m.activity != null && m.activity.IsDormant;
                                    hostilesTotal++;
                                    listed.Add(m.ThingID);
                                    if (hostiles.Count < SiteCensusRowCap)
                                        hostiles.Add(new
                                        {
                                            id = m.ThingID, def = m.def?.defName, kind = m.kindDef?.defName,
                                            faction = m.Faction?.def?.defName ?? l.faction.def?.defName, x = mat.x, z = mat.z,
                                            downed = m.Downed, dormant = (md != null && !md.Awake) || mActivity || !m.Spawned, activityDormant = mActivity,
                                            hostileTo = m.HostileTo(player), held = !m.Spawned, viaLord = true,
                                            fogged = mat.InBounds(map) && map.fogGrid != null && map.fogGrid.IsFogged(mat),
                                            mental = m.MentalStateDef?.defName, lord = l.LordJob?.GetType().Name,
                                        });
                                }
                            }
                            lords.Add(new { job = l.LordJob?.GetType().Name, faction = l.faction.def?.defName, pawns = l.ownedPawns?.Count ?? 0,
                                            members });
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
                            conditions.Add(new
                            {
                                def = c.def?.defName,
                                forcedWeather = JawaBenchCalm.OwnsWeather(c) || JawaBenchCalmProfile.OwnsWeather(c),
                            });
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
