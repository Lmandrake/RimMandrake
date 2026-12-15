using System;
using System.Collections.Generic;
using System.Linq;
using System.Reflection;
using System.Threading;
using System.Threading.Tasks;
using RimBridgeServer.Sdk;
using RimWorld;
using RimWorld.Planet;
using Verse;
using Verse.AI.Group;

namespace JawaBench.BridgeTools
{
    // jawa/kill_hostiles (BRIDGE_KILL_HOSTILES_TOOL_1): review and test maps get contaminated by manhunters and raiders,
    // and the standing policy is to sweep them. Dormant pawns can answer HostileTo=false even in a hostile group.
    //
    // jawa/world_tile_cache_reset (TILE_TEMP_CACHE_RESET_TOOL_1): Tile's private caches (hillinessLabelCached,
    // cachedMinTemp, cachedMaxTemp, tmpHasSecondaryBiome/tmpSecondaryBiome) are never invalidated by RimWorld, so a
    // retiled temperature does not reach Tile.MinTemperature (and so CanEverPlantAt / plant growth) until a reload.
    // Nulling them by reflection makes the next getter call recompute. jawa/world_cache_audit (JawaBenchCacheTools.cs)
    // is the instrument: audit, reset, audit again and expect staleTotal 0.
    public sealed partial class JawaBenchTerrainTools
    {
        [Tool(
            "jawa/kill_hostiles",
            Description =
                "Kill every spawned pawn on a map that is hostile by pawn, faction or lord (manhunting " +
                "animals count; colonists, tamed animals, prisoners and neutral visitors never do). Optional filters " +
                "narrow it to a faction defName or a pawn kind/race defName. dryRun lists without killing. " +
                "destroyCorpses removes the bodies too, so a review map is left clean. hiddenOnly: only what map " +
                "generation hides (a hostile pawn in fog, dormant, or held in a container on the map such as an " +
                "ancient cryptosleep casket); each VANISHES with no death action and no corpse, its container stays.",
            ResultDescription = "success, mapId, killed (count), killedPawns[{id,kind,faction}], survivorsNonHostile " +
                "(spawned pawns left, a control: it must not drop), dryRun.")]
        public static async Task<object> KillHostiles(
            IRimBridgeContext ctx,
            CancellationToken cancellationToken,
            [ToolParameter(Description = "Map uniqueID; -1 (default) is the current map.")] int mapId = -1,
            [ToolParameter(Description = "Only pawns of this faction defName (e.g. Pirate). Empty: any hostile faction, and factionless manhunters.")] string factionDef = null,
            [ToolParameter(Description = "Only pawns whose kindDef or race defName equals this.")] string pawnDef = null,
            [ToolParameter(Description = "List what would be killed, kill nothing. Default false.")] bool dryRun = false,
            [ToolParameter(Description = "Also destroy the corpses. Default true.")] bool destroyCorpses = true,
            [ToolParameter(Description = "Only hidden hostiles (fogged, dormant or held in a container), vanished; a range " +
                "clears what map generation sealed away before its save (LeaningScrub, Steve3 2026-12-15: casket soldiers " +
                "and fleshbeast lords on four generated maps refused every read). Default false.")] bool hiddenOnly = false)
        {
            return await ctx.OnMain<object>(() =>
            {
                Map map = FwResolveMap(mapId, out string merr);
                if (map == null) return Fail(merr ?? "No map.");
                Faction player = Faction.OfPlayer;
                // A sleeper may appear only in its lord's roster. Rebuild the same census after killing,
                // since a death can change a lord's membership or spawn another pawn.
                List<Pawn> SpawnedHostiles(out int nonHostile)
                {
                    var members = new HashSet<Pawn>();
                    foreach (var lord in map.lordManager?.lords ?? new List<Lord>())
                        if (lord?.faction != null && lord.faction.HostileTo(player) && lord.ownedPawns != null)
                            members.UnionWith(lord.ownedPawns);

                    var hostiles = new List<Pawn>();
                    nonHostile = 0;
                    foreach (var p in map.mapPawns.AllPawnsSpawned.Union(members))
                    {
                        if (p == null || p.Dead || !p.Spawned || p.Map != map) continue;
                        if (p.Faction != player && !p.IsPrisonerOfColony &&
                            (members.Contains(p) || p.Faction?.HostileTo(player) == true ||
                             p.GetLord()?.faction?.HostileTo(player) == true || GenHostility.HostileTo(p, player)))
                            hostiles.Add(p);
                        else
                            nonHostile++;
                    }
                    return hostiles;
                }

                // Hidden: what map generation sealed away. Held pawns (a casket's sleepers) are not spawned, so the
                // spawned census never names them; they are read from AllPawns with a holder.
                bool Hidden(Pawn p) => !p.Spawned || p.Position.Fogged(p.Map) ||
                    (p.GetComp<CompCanBeDormant>() is CompCanBeDormant dormant && !dormant.Awake);
                List<Pawn> HiddenHostiles(out int nonHostile)
                {
                    var found = SpawnedHostiles(out nonHostile).Where(Hidden).ToList();
                    foreach (var p in map.mapPawns.AllPawns)
                        if (p != null && !p.Dead && !p.Spawned && p.holdingOwner != null && p.Faction != player &&
                            !p.IsPrisonerOfColony && (p.Faction?.HostileTo(player) == true || p.GetLord()?.faction?.HostileTo(player) == true))
                            found.Add(p);
                    // A sleeping lord can own a member that is neither spawned nor among the map's pawns (Steve3
                    // 2026-12-15: RM_CathedralRoach745059 of a LordJob_SleepThenAssaultColony, read only via the lord).
                    foreach (var lord in map.lordManager?.lords ?? new List<Lord>())
                        if (lord?.faction != null && lord.faction.HostileTo(player) && lord.ownedPawns != null)
                            foreach (var p in lord.ownedPawns)
                                if (p != null && !p.Spawned && !found.Contains(p)) found.Add(p);
                    return found;
                }

                var targets = new List<Pawn>();
                int survivors;
                var candidates = hiddenOnly ? HiddenHostiles(out survivors) : SpawnedHostiles(out survivors);
                foreach (Pawn p in candidates)
                {
                    if (!string.IsNullOrEmpty(factionDef) && (p.Faction == null || p.Faction.def.defName != factionDef)) continue;
                    if (!string.IsNullOrEmpty(pawnDef) && p.kindDef?.defName != pawnDef && p.def.defName != pawnDef) continue;
                    targets.Add(p);
                }
                var rows = targets.Select(p => new { id = p.ThingID, kind = p.kindDef?.defName, faction = p.Faction?.def.defName, held = !p.Spawned }).ToList();
                int killed = 0;
                if (!dryRun)
                {
                    foreach (Pawn p in targets)
                    {
                        if (hiddenOnly)
                        {
                            // the map's own lord first, also of a member already destroyed that the lord still lists
                            // (GetLord reads the pawn's map, which an off-map member has not)
                            foreach (var lord in (map.lordManager?.lords ?? new List<Lord>()).ToList())
                                if (lord?.ownedPawns != null && lord.ownedPawns.Contains(p)) lord.Notify_PawnLost(p, PawnLostCondition.Vanished);
                            if (!p.Destroyed)
                            {
                                if (!p.Spawned) p.holdingOwner?.Remove(p);
                                p.Destroy(DestroyMode.Vanish);
                            }
                            killed++;
                            continue;
                        }
                        if (p.Dead || !p.Spawned || p.Map != map) continue;
                        p.Kill(null);
                        killed++;
                        if (destroyCorpses && p.Corpse != null && !p.Corpse.Destroyed) p.Corpse.Destroy();
                    }
                }
                int lordsRemoved = 0;
                if (hiddenOnly && !dryRun)
                    // A sleeping lord can keep a member it has lost (Steve3 2026-12-15: RM_CathedralRoach745059 stayed
                    // listed after Notify_PawnLost and its vanish). A hostile lord with no spawned member goes with it.
                    foreach (var lord in (map.lordManager?.lords ?? new List<Lord>()).ToList())
                        if (lord?.faction != null && lord.faction.HostileTo(player) &&
                            (lord.ownedPawns == null || lord.ownedPawns.All(m => m == null || !m.Spawned)))
                        {
                            map.lordManager.RemoveLord(lord);
                            lordsRemoved++;
                        }
                // A dormant threat structure that map generation placed (an insect hive cave on a generated map, Steve3
                // 2026-12-15: Hive and GlowPod of Insect on a home_routes expedition map) is a hidden hostile too.
                var structuresRemoved = new List<object>();
                if (hiddenOnly && !dryRun)
                    foreach (var b in map.listerBuildings.allBuildingsNonColonist.ToList())
                    {
                        bool turret, spawner, asleep, causer;
                        if (b == null || b.Destroyed || !JawaBenchVitals.IsThreatStructure(b, player, out turret, out spawner, out asleep, out causer)) continue;
                        if (!asleep && !b.Position.Fogged(map)) continue;
                        structuresRemoved.Add(new { id = b.ThingID, def = b.def?.defName, x = b.Position.x, z = b.Position.z });
                        b.Destroy(DestroyMode.Vanish);
                    }
                int hostilesLeft = dryRun ? candidates.Count : (hiddenOnly ? HiddenHostiles(out survivors) : SpawnedHostiles(out survivors)).Count;
                return new
                {
                    success = true,
                    mapId = map.uniqueID,
                    dryRun,
                    matched = targets.Count,
                    killed,
                    killedPawns = rows,
                    survivorsNonHostile = survivors,
                    hostilesLeft,
                    lordsRemoved,
                    structuresRemoved,
                };
            }, cancellationToken).ConfigureAwait(false);
        }

        private static readonly FieldInfo FiTmpSecondaryBiome =
            typeof(Tile).GetField("tmpSecondaryBiome", BindingFlags.NonPublic | BindingFlags.Instance);

        [Tool(
            "jawa/world_tile_cache_reset",
            Description =
                "Null Tile's private caches (hillinessLabelCached, cachedMinTemp, cachedMaxTemp, tmpHasSecondaryBiome, " +
                "tmpSecondaryBiome) by reflection on the named tiles, so the next getter recomputes them: a retiled " +
                "temperature then reaches Tile.MinTemperature, CanEverPlantAt and plant growth without a reload. " +
                "Refuses (does nothing) if any field fails to resolve. Pair with jawa/world_cache_audit: audit, reset, " +
                "audit again. A whole-planet reset needs all=true.",
            ResultDescription = "success, tilesReset, cleared per cache (how many were populated before), refused[], " +
                "verifiedNull (every targeted cache reads null after the write).")]
        public static async Task<object> WorldTileCacheReset(
            IRimBridgeContext ctx,
            CancellationToken cancellationToken,
            [ToolParameter(Description = "Comma-separated tile ids.")] string tiles = null,
            [ToolParameter(Description = "Inclusive range 'from-to'. Combines with 'tiles'.")] string range = null,
            [ToolParameter(Description = "Reset every surface tile. Default false; tiles/range are required otherwise.")] bool all = false)
        {
            return await ctx.OnMain<object>(() =>
            {
                if (FiHillinessLabelCached == null || FiCachedMinTemp == null || FiCachedMaxTemp == null
                    || FiTmpHasSecondaryBiome == null || FiTmpSecondaryBiome == null)
                    return Fail("Tile's private cache fields could not be resolved by reflection; REFUSING rather than reporting a reset that did nothing.",
                        new { hillinessLabelCached = FiHillinessLabelCached != null, cachedMinTemp = FiCachedMinTemp != null,
                              cachedMaxTemp = FiCachedMaxTemp != null, tmpHasSecondaryBiome = FiTmpHasSecondaryBiome != null,
                              tmpSecondaryBiome = FiTmpSecondaryBiome != null });
                WorldGrid grid = Find.WorldGrid;
                if (grid == null) return Fail("No world grid - is a world loaded?");
                if (!all && string.IsNullOrEmpty(tiles) && string.IsNullOrEmpty(range))
                    return Fail("Name tiles or a range, or pass all=true for the whole planet.");

                var ids = new List<int>();
                var refused = new List<object>();
                if (all) for (int i = 0; i < grid.TilesCount; i++) ids.Add(i);
                if (!string.IsNullOrEmpty(tiles))
                    foreach (string part in tiles.Split(','))
                    {
                        if (int.TryParse(part.Trim(), out int n)) ids.Add(n);
                        else refused.Add(new { value = part.Trim(), reason = "not an integer" });
                    }
                if (!string.IsNullOrEmpty(range))
                {
                    string[] ft = range.Split('-');
                    if (ft.Length == 2 && int.TryParse(ft[0].Trim(), out int a) && int.TryParse(ft[1].Trim(), out int b))
                    {
                        if (b < a) { int t = a; a = b; b = t; }
                        // TILECACHERESET_RANGE_HARDEN_CLAMP: clamp to the grid first. Unclamped, b = int.MaxValue looped
                        // forever (i <= b never fails) on the main thread, and any huge range filled ids before the bounds check.
                        int lo = Math.Max(a, 0), hi = Math.Min(b, grid.TilesCount - 1);
                        if (lo != a || hi != b) refused.Add(new { value = range, reason = "clamped to 0-" + (grid.TilesCount - 1) });
                        for (int i = lo; i <= hi; i++) ids.Add(i);
                    }
                    else refused.Add(new { value = range, reason = "not a 'from-to' range" });
                }

                int reset = 0, hill = 0, minT = 0, maxT = 0, sec = 0; bool allNull = true;
                foreach (int id in ids.Distinct())
                {
                    if (id < 0 || id >= grid.TilesCount) { if (refused.Count < 50) refused.Add(new { value = id, reason = "out of range" }); continue; }
                    Tile t = grid[id];
                    if (t == null) { if (refused.Count < 50) refused.Add(new { value = id, reason = "null tile" }); continue; }
                    if (FiHillinessLabelCached.GetValue(t) != null) hill++;
                    if (FiCachedMinTemp.GetValue(t) != null) minT++;
                    if (FiCachedMaxTemp.GetValue(t) != null) maxT++;
                    if (FiTmpHasSecondaryBiome.GetValue(t) != null) sec++;
                    FiHillinessLabelCached.SetValue(t, null);
                    FiCachedMinTemp.SetValue(t, null);
                    FiCachedMaxTemp.SetValue(t, null);
                    FiTmpHasSecondaryBiome.SetValue(t, null);
                    FiTmpSecondaryBiome.SetValue(t, null);
                    if (FiHillinessLabelCached.GetValue(t) != null || FiCachedMinTemp.GetValue(t) != null
                        || FiCachedMaxTemp.GetValue(t) != null || FiTmpHasSecondaryBiome.GetValue(t) != null
                        || FiTmpSecondaryBiome.GetValue(t) != null) allNull = false;
                    reset++;
                }
                return new
                {
                    success = allNull && reset > 0,
                    tilesReset = reset,
                    clearedPopulated = new { hilliness = hill, minTemp = minT, maxTemp = maxT, secondaryBiome = sec },
                    verifiedNull = allNull,
                    refusedCount = refused.Count,
                    refused,
                    note = "Run jawa/world_cache_audit after this to confirm; only the Tile caches are touched.",
                    ticksGame = TicksGameSafe(),
                };
            }, cancellationToken).ConfigureAwait(false);
        }
    }
}
