using System;
using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;
using RimBridgeServer.Sdk;
using RimWorld;
using Verse;

namespace JawaBench.BridgeTools
{
    // jawa/colonists_every_map -- the player's humanlike pawns on EVERY map, read on the main thread.
    // Why (RIMMANDRAKE_READ_COLONISTS_ON_MAIN_THREAD_SITE_HOLD_VOIDS): on RimWorld 1.7 MapPawns.AssertMainThread throws
    // "Accessing map pawns off main thread - this is never allowed due to list pooling ..." (Verse/MapPawns.cs, read via
    // RimSage 2026-12-08), and rimworld/list_colonists currentMapOnly=False answered exactly that on Steve1 and Steve2
    // (2026-12-05/06): modcheck's site hold could not read the colony and voided every chain of the run UNMEASURED.
    // MapPawns.PawnsInFaction returns a POOLED list, so the rows are built inside the main-thread call, never handed out.
    public sealed partial class JawaBenchTerrainTools
    {
        [Tool(
            "jawa/colonists_every_map",
            Description =
                "READ ONLY. The player faction's humanlike pawns (colonists and slaves) on every map, read on the main " +
                "thread, including dead pawns whose corpses are on a map. Use it instead of rimworld/list_colonists " +
                "currentMapOnly=false, which RimWorld 1.7 refuses off the main thread ('Accessing map pawns off main " +
                "thread'). Pawns in caravans or on the world are not on a map " +
                "and are not listed.",
            ResultDescription =
                "success, maps (count of maps read), count, colonists[] with pawnId (bare ThingID), name, mapIndex, " +
                "mapUniqueId, dead, humanlike (always true), factionIsPlayer (always true), isColonist, isSlave, spawned, " +
                "readErrors[] (a pawn whose row threw: could not look, never left out silently).")]
        public static async Task<object> ColonistsEveryMap(
            IRimBridgeContext ctx,
            CancellationToken cancellationToken)
        {
            return await ctx.MainThread.InvokeAsync<object>(() =>
            {
                cancellationToken.ThrowIfCancellationRequested();
                if (Current.Game == null || Find.Maps == null || Find.FactionManager == null)
                    return new { success = false, message = "No game is loaded." };
                var player = Faction.OfPlayer;
                var rows = new List<object>();
                var readErrors = new List<object>();
                var seen = new HashSet<string>();
                var corpses = new List<Corpse>();
                int maps = 0;
                foreach (var map in Find.Maps)
                {
                    if (map == null || map.mapPawns == null) continue;
                    maps++;
                    void AddPawn(Pawn p)
                    {
                        if (p == null) return;
                        try
                        {
                            if (p.Faction != player || p.RaceProps == null || !p.RaceProps.Humanlike) return;
                            if (!seen.Add(p.ThingID)) return;
                            rows.Add(new
                            {
                                pawnId = p.ThingID,
                                name = p.LabelShortCap,
                                mapIndex = map.Index,
                                mapUniqueId = map.uniqueID,
                                dead = p.Dead,
                                humanlike = true,
                                factionIsPlayer = true,
                                isColonist = p.IsColonist,
                                isSlave = p.IsSlave,
                                spawned = p.Spawned,
                            });
                        }
                        catch (Exception ex)
                        {
                            readErrors.Add(new { pawnId = p.ThingID, mapIndex = map.Index, reason = ex.GetType().Name + ": " + ex.Message });
                        }
                    }
                    foreach (var p in map.mapPawns.PawnsInFaction(player))
                        AddPawn(p);

                    corpses.Clear();
                    ThingOwnerUtility.GetAllThingsRecursively(map, ThingRequest.ForGroup(ThingRequestGroup.Corpse),
                        corpses, true);
                    foreach (var corpse in corpses)
                        AddPawn(corpse?.InnerPawn);
                }
                return new { success = true, maps, count = rows.Count, colonists = rows, readErrors };
            }, cancellationToken).ConfigureAwait(false);
        }
    }
}
