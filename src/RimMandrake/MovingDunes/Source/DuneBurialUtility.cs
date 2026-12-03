using System.Collections.Generic;
using RimWorld;
using Verse;

namespace RimMandrake.MovingDunes
{
    /// <summary>
    /// The burial API — MOVING_DUNES_DESIGN.md §3. <see cref="BuryThingsAt"/> is the one
    /// call the design promises other mods: WreckedMachines' wrecks and Antiquities'
    /// digs seed caches at mapgen with it, and get the wind-shift reveal for free.
    ///
    /// It is deliberately callable on a map that is NOT a dune field: a mapgen-seeded
    /// cache on an ordinary map still holds its contents and still reveals when the sand
    /// over it drops. Only the automatic burial sweep is dune-field-only.
    /// </summary>
    public static class DuneBurialUtility
    {
        /// <summary>
        /// Buries things at a cell, merging into the cache already there if one exists.
        ///
        /// </summary>
        /// <param name="cell">Where to bury. Must be in bounds.</param>
        /// <param name="map">The map. Required.</param>
        /// <param name="things">What to bury. Spawned things are despawned into the
        /// cache; already-held things are transferred. Nulls and destroyed things are
        /// skipped.</param>
        /// <param name="depth">Sand depth to force on the cell, or a negative number to
        /// leave the grid alone. A mapgen caller normally passes the material's
        /// <c>burialDepth</c> or higher so the cache does not reveal on its first tick.</param>
        /// <returns>The cache holding the things, or null if nothing could be buried.</returns>
        public static Thing_BuriedCache BuryThingsAt(IntVec3 cell, Map map,
                                                     IEnumerable<Thing> things,
                                                     float depth = -1f)
        {
            return BuryThingsAt(cell, map, things, depth, null);
        }

        // ------------------------------------------------------------------ depth providers
        // Another mod's covering material (Ignition's ash): it registers how deep its covering lies on a cell and the depth
        // at or below which a payload shows again. A cache buried under it saves the provider id, reads that depth for its
        // reveal and never touches the sand grid. The registry is rebuilt each game start by the provider.
        private sealed class Provider
        {
            public System.Func<Map, IntVec3, float> depth;
            public float revealDepth;
        }

        private static readonly Dictionary<string, Provider> providers = new Dictionary<string, Provider>();

        /// <summary>Register (or replace) a covering material's depth read. id: a stable name, e.g.
        /// "mandrake.rm.ignition/ash".</summary>
        public static void RegisterDepthProvider(string id, System.Func<Map, IntVec3, float> depth, float revealDepth)
        {
            if (string.IsNullOrEmpty(id) || depth == null)
            {
                return;
            }
            providers[id] = new Provider { depth = depth, revealDepth = revealDepth };
        }

        /// <summary>The provider's depth on a cell and its reveal depth; false when the provider is not registered.</summary>
        public static bool TryProviderDepth(string id, Map map, IntVec3 cell, out float depth, out float revealDepth)
        {
            depth = 0f;
            revealDepth = 0f;
            Provider p;
            if (string.IsNullOrEmpty(id) || !providers.TryGetValue(id, out p) || map == null || !cell.InBounds(map))
            {
                return false;
            }
            depth = p.depth(map, cell);
            revealDepth = p.revealDepth;
            return true;
        }

        /// <summary>Bury things under a covering material: depthProvider null is sand (the depth is forced on the sand grid
        /// when not negative); a provider id buries under that provider's covering, merges only with a cache of the same
        /// provider and never writes the sand grid.</summary>
        public static Thing_BuriedCache BuryThingsAt(IntVec3 cell, Map map, IEnumerable<Thing> things, float depth,
                                                     string depthProvider)
        {
            if (string.IsNullOrEmpty(depthProvider))
            {
                depthProvider = null;
            }
            if (map == null || !cell.InBounds(map) || things == null)
            {
                return null;
            }

            // Materialise first: the caller may hand us a lazy query over the very cell
            // list we are about to mutate by despawning things out of it.
            List<Thing> toBury = new List<Thing>();
            foreach (Thing t in things)
            {
                if (t != null && !t.Destroyed && !(t is Thing_BuriedCache))
                {
                    toBury.Add(t);
                }
            }
            if (toBury.Count == 0)
            {
                return null;
            }

            Thing_BuriedCache cache = CacheAt(cell, map, depthProvider);
            if (cache == null)
            {
                Thing made = ThingMaker.MakeThing(MovingDunesDefOf.RM_Dunes_BuriedCache);
                cache = made as Thing_BuriedCache;
                if (cache == null)
                {
                    Log.ErrorOnce(MovingDunesMod.LogPrefix + "RM_Dunes_BuriedCache's thingClass is "
                                  + "not Thing_BuriedCache — nothing can ever be buried. Check the "
                                  + "ThingDef.", 0x5D07E4);
                    if (made != null)
                    {
                        made.Destroy();
                    }
                    return null;
                }
                cache.buriedAtTick = Find.TickManager.TicksGame;
                cache.depthProvider = depthProvider;
                GenSpawn.Spawn(cache, cell, map);
            }

            int accepted = 0;
            for (int i = 0; i < toBury.Count; i++)
            {
                if (cache.Accept(toBury[i]))
                {
                    accepted++;
                }
            }

            if (accepted == 0 && cache.ContentsCount == 0)
            {
                cache.Destroy();
                return null;
            }

            if (depth >= 0f && depthProvider == null)
            {
                map.sandGrid.SetDepth(cell, depth);
            }
            return cache;
        }

        /// <summary>The sand cache standing on this cell, or null.</summary>
        public static Thing_BuriedCache CacheAt(IntVec3 cell, Map map)
        {
            return CacheAt(cell, map, null);
        }

        /// <summary>The cache of one covering material (null: sand) standing on this cell, or null.</summary>
        public static Thing_BuriedCache CacheAt(IntVec3 cell, Map map, string depthProvider)
        {
            if (map == null || !cell.InBounds(map))
            {
                return null;
            }
            List<Thing> list = map.thingGrid.ThingsListAtFast(cell);
            for (int i = 0; i < list.Count; i++)
            {
                Thing_BuriedCache cache = list[i] as Thing_BuriedCache;
                if (cache != null && !cache.Destroyed && RM_CacheKernel.SameMaterial(cache.depthProvider, depthProvider))
                {
                    return cache;
                }
            }
            return null;
        }

        /// <summary>
        /// RULED (MOVING_DUNES_DESIGN.md §3): wild and unclaimed items only. Anything in
        /// a stockpile, inside the home area, or forbidden on purpose by the player is
        /// exempt — the dune does not eat the colony's stores, it eats the desert's
        /// litter. That is the whole rule, and it is what makes the mechanic feel like
        /// weather rather than theft.
        /// </summary>
        public static bool IsBurialCandidate(Thing t, Map map, float minMarketValue)
        {
            if (t == null || t.Destroyed || !t.Spawned || t is Thing_BuriedCache)
            {
                return false;
            }
            bool item = t.def != null && t.def.category == ThingCategory.Item && t.def.EverHaulable;
            if (!item)
            {
                return false;
            }
            return RM_CacheKernel.IsBurialCandidate(true, false, false, true, true, t.def.destroyOnDrop, map.areaManager.Home[t.Position],
                t.IsInAnyStorage(), t.IsForbidden(Faction.OfPlayer), map.reservationManager.IsReservedByAnyoneOf(t, Faction.OfPlayer),
                minMarketValue, t.MarketValue, t.stackCount);
        }
    }
}
