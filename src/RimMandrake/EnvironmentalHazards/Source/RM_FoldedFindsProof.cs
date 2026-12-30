// Live proof hook of the folded finds (RM_FoldedFinds.cs) for ../prove_folded_finds_live.py, by jawa/static_call. It runs the shipped
// roll; every method but SetFolded only reads.
using System.Collections.Generic;
using System.Linq;
using RimWorld;
using RimWorld.Planet;
using Verse;

namespace RimMandrake.EnvironmentalHazards
{
    public static class RM_FoldedFindsProof
    {
        /// <summary>The roll of every land tile of this world, as if each were of this biome. For each find: the tiles that can take it (its
        /// roll with the chance at 1), the tiles that get it, and the kinds. "digest" is one number over every tile's answer.</summary>
        public static string Census(string biomeDefName)
        {
            BiomeDef biome = DefDatabase<BiomeDef>.GetNamedSilentFail(biomeDefName);
            RM_FoldedFindsExtension ext = biome?.GetModExtension<RM_FoldedFindsExtension>();
            if (ext == null)
            {
                return "refused: no biome " + biomeDefName + " with folded finds";
            }
            int digest = 17;
            var census = new RM_FoldCensus();
            var got = ext.finds.ToDictionary(f => f.name, f => new Dictionary<string, int>());
            RM_GameComponent_FoldedFinds kept = Current.Game.GetComponent<RM_GameComponent_FoldedFinds>();
            foreach (Tile tile in Find.WorldGrid.Surface.Tiles.Where(t => !t.WaterCovered))
            {
                PlanetTile at = tile.tile;
                List<TileMutatorDef> own = RM_FoldedFinds.OwnMutators(tile, kept.RecordOf(at));
                List<RM_FoldPick> picks = RM_FoldedFinds.Roll(at, tile, biome, own);
                foreach (RM_FoldPick p in picks)
                {
                    got[p.find.name].TryGetValue(p.kind.feature.name, out int n);
                    got[p.find.name][p.kind.feature.name] = n + 1;
                    digest = Gen.HashCombineInt(digest, Gen.HashCombineInt(at.tileId, GenText.StableStringHash(p.kind.feature.name)));
                }
                census.Add(RM_FoldedFinds.IsMarked(tile, own), picks, ext.finds.Select(f => f.name), name =>
                {
                    RM_FoldedFind f = ext.finds.Find(x => x.name == name);
                    float chance = f.chance;
                    f.chance = 1f;
                    try
                    {
                        return RM_FoldedFinds.Roll(at, tile, biome, own).Any(p => p.find.name == name);
                    }
                    finally
                    {
                        f.chance = chance;
                    }
                });
            }
            return "land=" + census.land + ";marked=" + census.marked + ";on_marked=" + census.onMarked + ";digest=" + digest + "|"
                + string.Join("|", ext.finds.Select(f => f.name + ";" + f.chance.ToString("R", System.Globalization.CultureInfo.InvariantCulture)
                    + ";" + census.Able(f.name) + ";" + string.Join(",", got[f.name].Select(k => k.Key + ":" + k.Value))));
        }

        /// <summary>One surface tile: its biome, whether it is marked, the mutators it holds now, the mutators its roll gives, those of them
        /// whose find is silent and those whose find says besideAMark, and the record of its last map ("-" for none).</summary>
        public static string Tile(int tileId)
        {
            var at = new PlanetTile(tileId, Find.WorldGrid.Surface);
            Tile tile = at.Tile;
            RM_FoldRecord r = Current.Game.GetComponent<RM_GameComponent_FoldedFinds>().RecordOf(at);
            List<TileMutatorDef> own = RM_FoldedFinds.OwnMutators(tile, r);
            List<RM_FoldPick> picks = RM_FoldedFinds.Roll(at, tile, tile.PrimaryBiome, own);
            RM_FoldedFindsExtension ext = tile.PrimaryBiome.GetModExtension<RM_FoldedFindsExtension>();   // null: there are no picks
            return "biome=" + tile.PrimaryBiome.defName + ";marked=" + RM_FoldedFinds.IsMarked(tile, own)
                + ";now=" + string.Join(",", tile.Mutators.Select(m => m.defName))
                + ";roll=" + string.Join(",", picks.Select(p => p.kind.feature.name))
                + ";silent=" + string.Join(",", picks.Where(p => ext.finds.Find(f => f.name == p.find.name).silent).Select(p => p.kind.feature.name))
                + ";beside=" + string.Join(",", picks.Where(p => p.find.besideAMark).Select(p => p.kind.feature.name))
                + ";record=" + (r == null ? "-" : string.Join(",", r.folded));
        }

        /// <summary>The surface tiles of this biome whose roll gives this mutator, at most twenty: first those where it takes the place of a shape of
        /// the tile, then by tile number.</summary>
        public static string TilesThatGet(string biomeAndMutator)
        {
            string[] want = biomeAndMutator.Split(',');
            RM_GameComponent_FoldedFinds kept = Current.Game.GetComponent<RM_GameComponent_FoldedFinds>();
            var found = new List<KeyValuePair<int, int>>();
            foreach (Tile t in Find.WorldGrid.Surface.Tiles.Where(t => t.PrimaryBiome.defName == want[0] && !Find.WorldObjects.AnyWorldObjectAt(t.tile)))
            {
                RM_FoldPick pick = RM_FoldedFinds.Roll(t.tile, t, t.PrimaryBiome, RM_FoldedFinds.OwnMutators(t, kept.RecordOf(t.tile)))
                    .Find(p => p.kind.feature.name == want[1]);
                if (pick != null)
                {
                    found.Add(new KeyValuePair<int, int>(t.tile.tileId, pick.replaced.Count));
                }
            }
            return string.Join(",", found.OrderByDescending(f => f.Value).ThenBy(f => f.Key).Take(20).Select(f => f.Key.ToString()));
        }

        /// <summary>For a flight from the open map: the land tiles near it, nearest first and at most twenty, that would get a find which the
        /// landing tells of, if they were of this biome.</summary>
        public static string NearWithAFind(string biomeDefName)
        {
            BiomeDef biome = DefDatabase<BiomeDef>.GetNamed(biomeDefName);
            List<RM_FoldedFind> finds = biome.GetModExtension<RM_FoldedFindsExtension>().finds;
            var found = new List<int>();
            Find.WorldGrid.Surface.Filler.FloodFill(Find.CurrentMap.Tile, t => true, (t, steps) =>
            {
                Tile tile = t.Tile;
                if (steps > 0 && !tile.WaterCovered && tile.hilliness != Hilliness.Impassable && !Find.WorldObjects.AnyWorldObjectAt(t)
                    && RM_FoldedFinds.Roll(t, tile, biome, tile.Mutators.ToList()).Any(p => !finds.Find(f => f.name == p.find.name).silent))
                {
                    found.Add(t.tileId);
                }
                return found.Count >= 20 || steps > 30;
            });
            return string.Join(",", found.Select(f => f.ToString()));
        }

        /// <summary>What the landing says on the open map of this tile: "title|text", or "-" for nothing.</summary>
        public static string Landing(int tileId)
        {
            Map map = Find.Maps.Find(m => !m.IsPocketMap && m.Tile == new PlanetTile(tileId, Find.WorldGrid.Surface));
            return map == null ? "refused: no map" : Current.Game.GetComponent<RM_GameComponent_FoldedFinds>()
                .TryTellLanding(map, out string title, out string text) ? title + "|" + text : "-";
        }

        /// <summary>The labels of the letters on the stack that carry what the landing says on this tile's map: "2: The Stillsand|Found here: dry lake".</summary>
        public static string LettersThatTell(int tileId)
        {
            string text = Landing(tileId).Split('|').Last();
            List<Letter> told = Find.LetterStack.LettersListForReading.Where(l => l is ChoiceLetter c && c.Text.RawText.Contains(text)).ToList();
            return told.Count + ": " + string.Join("|", told.Select(l => l.Label.RawText));
        }

        /// <summary>The open map of this tile, cell by cell: "terrain;roof;building|counts". Each of the three is one number over every cell (rock
        /// is a building); the counts are the cells of each.</summary>
        public static string Ground(int tileId)
        {
            Map map = Find.Maps.Find(m => !m.IsPocketMap && m.Tile == new PlanetTile(tileId, Find.WorldGrid.Surface));
            if (map == null)
            {
                return "refused: no map";
            }
            int terrain = 17, roof = 17, building = 17;
            var counts = new Dictionary<string, int>();
            foreach (IntVec3 c in map.AllCells)
            {
                Count(map.terrainGrid.TerrainAt(c).defName, ref terrain, counts);
                Count(map.roofGrid.RoofAt(c)?.defName, ref roof, counts);
                Count(c.GetEdifice(map)?.def.defName, ref building, counts);
            }
            return terrain + ";" + roof + ";" + building + "|" + string.Join(", ", counts.OrderByDescending(t => t.Value).Select(t => t.Key + " " + t.Value));
        }

        /// <summary>Whether this tile mutator has code or a gen step of its own, so that it must change the ground of a map; else it only sets
        /// numbers (more animals, more plants).</summary>
        public static string LaysGround(string mutator)
        {
            TileMutatorDef def = DefDatabase<TileMutatorDef>.GetNamed(mutator);
            return (def.Worker != null && def.Worker.GetType() != typeof(TileMutatorWorker) || !def.extraGenSteps.NullOrEmpty()).ToString();
        }

        private static void Count(string defName, ref int digest, Dictionary<string, int> counts)
        {
            digest = Gen.HashCombineInt(digest, defName == null ? 0 : GenText.StableStringHash(defName));
            if (defName != null)
            {
                counts.TryGetValue(defName, out int n);
                counts[defName] = n + 1;
            }
        }

        /// <summary>Sets the switch for this session (nothing is written to the settings file) and reads it back.</summary>
        public static string SetFolded(bool on)
        {
            RM_EnvironmentalHazardsSettings.foldedFindsEnabled = on;   // restore-check: ok the live script puts it back on in its finally, and no file is written
            return RM_EnvironmentalHazardsSettings.foldedFindsEnabled.ToString();
        }
    }
}
