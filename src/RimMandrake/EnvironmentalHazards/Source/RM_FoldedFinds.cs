using System;
using System.Collections.Generic;
using System.Linq;
using System.Reflection;
using HarmonyLib;
using RimWorld;
using RimWorld.Planet;
using Verse;

namespace RimMandrake.EnvironmentalHazards
{
    // The hidden roll in the game. MapGenerator.GenerateMap reads the tile's mutators and nothing else to learn what a tile holds, so the
    // finds are laid on the tile just before it runs: until that moment the world map, the tile's text and every tool show a plain tile.
    // The choice is RM_FoldRollKernel's, from the world seed, the tile and the find's name. The finds stay on the tile after the landing,
    // because the crew has seen them; RM_GameComponent_FoldedFinds keeps what the tile was before, so a second visit starts from the same
    // tile and gives the same map.
    [StaticConstructorOnStartup]
    public static class RM_FoldedFinds
    {
        private static HashSet<string> calledOut;

        static RM_FoldedFinds()
        {
            MethodBase target = AccessTools.Method(typeof(MapGenerator), nameof(MapGenerator.GenerateMap));
            if (target == null)
            {
                Log.Error("[RM EnvironmentalHazards] folded-finds: MapGenerator.GenerateMap not found (game update?), rule NOT armed.");
                return;
            }
            try
            {
                new Harmony("mandrake.rm.environmentalhazards").Patch(target,
                    prefix: new HarmonyMethod(typeof(RM_FoldedFinds), nameof(GenerateMap_Prefix)) { priority = Priority.First });
            }
            catch (Exception e)
            {
                Log.Error("[RM EnvironmentalHazards] folded-finds: patch failed, rule NOT armed. " + e);
            }
        }

        public static void GenerateMap_Prefix(MapParent parent, bool isPocketMap)
        {
            if (isPocketMap || parent == null || parent.HasMap || !parent.Tile.Valid)
            {
                return;
            }
            try
            {
                FoldInto(parent.Tile);
            }
            catch (Exception e)
            {
                Log.Error("[RM EnvironmentalHazards] folded-finds: the map of tile " + parent.Tile + " is made without them. " + e);
            }
        }

        /// <summary>Lays the finds of this tile on it. The tile first goes back to what it was before an earlier visit; with the switch off it
        /// stays there. A tile whose map is open is left alone: that map reads the tile's mutators while it runs.</summary>
        public static void FoldInto(PlanetTile at)
        {
            RM_GameComponent_FoldedFinds kept = Current.Game?.GetComponent<RM_GameComponent_FoldedFinds>();
            if (kept == null || Find.Maps.Any(m => !m.IsPocketMap && m.Tile == at))
            {
                return;
            }
            Tile tile = at.Tile;
            RM_FoldRecord old = kept.RecordOf(at);
            List<TileMutatorDef> own = OwnMutators(tile, old);
            List<RM_FoldPick> picks = RM_EnvironmentalHazardsSettings.foldedFindsEnabled
                ? Roll(at, tile, tile.PrimaryBiome, own) : new List<RM_FoldPick>();
            if (picks.Count == 0 && old == null)
            {
                return;
            }
            var now = new RM_FoldRecord(at, own, picks);
            if (old != null && old.SameAs(now) && now.folded.All(n => tile.Mutators.Any(m => m.defName == n)))
            {
                return;   // a second visit: the tile holds its finds already
            }
            tile.mutatorsNullable = own.Where(m => !now.replaced.Contains(m.defName)).ToList();
            Rand.PushState(Gen.HashCombineInt(Find.World.info.Seed, at.tileId));   // a mutator may draw a number when it is laid
            try
            {
                foreach (RM_FoldPick pick in picks)
                {
                    tile.AddMutator(DefDatabase<TileMutatorDef>.GetNamed(pick.kind.feature.name));
                }
            }
            finally
            {
                Rand.PopState();
            }
            kept.Keep(at, picks.Count == 0 ? null : now);
        }

        /// <summary>What stands on the tile by itself: its mutators without the finds of an earlier visit.</summary>
        public static List<TileMutatorDef> OwnMutators(Tile tile, RM_FoldRecord record)
        {
            if (record == null)
            {
                return tile.Mutators.ToList();
            }
            return RM_FoldRollKernel.OwnBefore(tile.Mutators.Select(m => m.defName).ToList(), record.before, record.folded, record.replaced)
                .Select(DefDatabase<TileMutatorDef>.GetNamedSilentFail).Where(m => m != null).ToList();
        }

        /// <summary>The finds that the biome's def gives this tile. Reads only.</summary>
        public static List<RM_FoldPick> Roll(PlanetTile at, Tile tile, BiomeDef biome, List<TileMutatorDef> own)
        {
            RM_FoldedFindsExtension ext = biome?.GetModExtension<RM_FoldedFindsExtension>();
            if (ext == null)
            {
                return new List<RM_FoldPick>();
            }
            return RM_FoldRollKernel.Roll(Find.World.info.Seed, at.tileId, LayerKey(at), FindsFor(ext, tile, own),
                own.Select(FeatureOf).ToList(), IsMarked(tile, own));
        }

        /// <summary>The surface is 0 in every world; the game writes it as 0 or as -1.</summary>
        public static int LayerKey(PlanetTile at)
        {
            return at.Layer.IsRootSurface ? 0 : at.Layer.LayerID;
        }

        public static bool IsMarked(Tile tile, List<TileMutatorDef> own)
        {
            if (calledOut == null)
            {
                calledOut = new HashSet<string>(DefDatabase<RM_CalledOutMarksDef>.AllDefsListForReading.SelectMany(d => d.mutators));
            }
            return tile.Landmark != null || own.Any(m => calledOut.Contains(m.defName));
        }

        /// <summary>The biome's finds for the kernel, each kind with the answer whether this tile is ground for it.</summary>
        public static List<RM_FoldFind> FindsFor(RM_FoldedFindsExtension ext, Tile tile, List<TileMutatorDef> own)
        {
            bool river = tile is SurfaceTile s && !s.Rivers.NullOrEmpty();
            bool road = tile is SurfaceTile r && !r.Roads.NullOrEmpty();
            bool shore = own.Any(m => m.categories != null && m.categories.Contains("Coast")) || (tile.OnSurface && tile.IsCoastal);
            var finds = new List<RM_FoldFind>();
            foreach (RM_FoldedFind f in ext.finds)
            {
                bool ground = f.ground.Allows(tile.hilliness, river, shore, tile.temperature);
                finds.Add(new RM_FoldFind
                {
                    name = f.name,
                    chance = f.chance,
                    besideAMark = f.besideAMark,
                    replaces = f.replaces,
                    notWith = f.notWith,
                    kinds = f.kinds.Where(k => k.mutator != null).Select(k => new RM_FoldKind
                    {
                        feature = FeatureOf(k.mutator),
                        weight = k.weight,
                        groundOk = ground && k.ground.Allows(tile.hilliness, river, shore, tile.temperature)
                            && MutatorAllows(k.mutator, tile, river, road, shore)
                    }).ToList()
                });
            }
            return finds;
        }

        /// <summary>The limits of the tile mutator's own def that its worker counts on: hills, river, road, coast, temperature, faction; and no
        /// Mod Setting takes its effect away. Its lists of biomes are not read: the biome's def names the mutator, and that is the permission.</summary>
        private static bool MutatorAllows(TileMutatorDef m, Tile tile, bool river, bool road, bool shore)
        {
            return m.EverValid()
                && !(m.GetModExtension<RM_FoldSwitchesExtension>()?.Off ?? false)
                && (m.minHilliness == Hilliness.Undefined || tile.hilliness >= m.minHilliness)
                && (m.maxHilliness == Hilliness.Undefined || tile.hilliness <= m.maxHilliness)
                && (m.canSpawnOnRiver || !river) && (m.canSpawnOnRoad || !road)
                && (m.coastSidesRange == IntRange.Invalid || (shore ? m.coastSidesRange.max > 0 : m.coastSidesRange.min <= 0))
                && m.averageTemperatureRange.Includes(tile.temperature);
        }

        private static RM_FoldFeature FeatureOf(TileMutatorDef m)
        {
            return new RM_FoldFeature
            {
                name = m.defName,
                categories = m.categories ?? new List<string>(),
                overrideCategories = m.overrideCategories ?? new List<string>(),
                priority = m.priority,
                adds = Names(m.extraGenSteps),
                prevents = Names(m.preventGenSteps)
            };
        }

        private static List<string> Names(List<GenStepDef> steps)
        {
            return steps == null ? new List<string>() : steps.Select(s => s.defName).ToList();
        }
    }
}
