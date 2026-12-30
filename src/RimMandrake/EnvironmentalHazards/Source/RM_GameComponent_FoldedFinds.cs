using System.Collections.Generic;
using System.Linq;
using RimWorld;
using RimWorld.Planet;
using Verse;

namespace RimMandrake.EnvironmentalHazards
{
    /// <summary>What the last map of one tile folded into it. Names, not defs: a mod that left the list does not break the save.</summary>
    public class RM_FoldRecord : IExposable
    {
        public int tileId;
        public int layer;
        /// <summary>The tile's own mutators before the finds were laid, in their order (the map generator works them in that order).</summary>
        public List<string> before = new List<string>();
        /// <summary>The finds by name and, in the same order, the mutator that each one laid.</summary>
        public List<string> finds = new List<string>();
        public List<string> folded = new List<string>();
        public List<string> replaced = new List<string>();

        public RM_FoldRecord()
        {
        }

        public RM_FoldRecord(PlanetTile at, List<TileMutatorDef> own, List<RM_FoldPick> picks)
        {
            tileId = at.tileId;
            layer = RM_FoldedFinds.LayerKey(at);
            before = own.Select(m => m.defName).ToList();
            finds = picks.Select(p => p.find.name).ToList();
            folded = picks.Select(p => p.kind.feature.name).ToList();
            replaced = picks.SelectMany(p => p.replaced).ToList();
        }

        public bool SameAs(RM_FoldRecord o)
        {
            return before.SequenceEqual(o.before) && finds.SequenceEqual(o.finds) && folded.SequenceEqual(o.folded) && replaced.SequenceEqual(o.replaced);
        }

        public void ExposeData()
        {
            Scribe_Values.Look(ref tileId, "tile");
            Scribe_Values.Look(ref layer, "layer");
            Scribe_Collections.Look(ref before, "before", LookMode.Value);
            Scribe_Collections.Look(ref finds, "finds", LookMode.Value);
            Scribe_Collections.Look(ref folded, "folded", LookMode.Value);
            Scribe_Collections.Look(ref replaced, "replaced", LookMode.Value);
            if (Scribe.mode == LoadSaveMode.PostLoadInit)
            {
                before = before ?? new List<string>();
                finds = finds ?? new List<string>();
                folded = folded ?? new List<string>();
                replaced = replaced ?? new List<string>();
            }
        }
    }

    /// <summary>Keeps the record of each tile whose map got a find, and tells the landing what lies there. The game makes it by itself.</summary>
    public class RM_GameComponent_FoldedFinds : GameComponent
    {
        private List<RM_FoldRecord> records = new List<RM_FoldRecord>();

        public RM_GameComponent_FoldedFinds(Game game)
        {
        }

        public RM_FoldRecord RecordOf(PlanetTile at)
        {
            int layer = RM_FoldedFinds.LayerKey(at);
            return records.Find(r => r.tileId == at.tileId && r.layer == layer);
        }

        /// <summary>Puts this record in the place of the tile's old one; null takes the old one away.</summary>
        public void Keep(PlanetTile at, RM_FoldRecord record)
        {
            records.Remove(RecordOf(at));
            if (record != null)
            {
                records.Add(record);
            }
        }

        /// <summary>What the landing says of the finds of this map, and their names for the letter's title; false when there is nothing to say.</summary>
        public bool TryTellLanding(Map map, out string title, out string text)
        {
            title = text = null;
            RM_FoldRecord r = map.IsPocketMap ? null : RecordOf(map.Tile);
            RM_FoldedFindsExtension ext = map.Biome?.GetModExtension<RM_FoldedFindsExtension>();
            if (r == null || ext == null)
            {
                return false;
            }
            var titles = new List<string>();
            var texts = new List<string>();
            for (int i = 0; i < r.folded.Count; i++)
            {
                TileMutatorDef mutator = DefDatabase<TileMutatorDef>.GetNamedSilentFail(r.folded[i]);
                RM_FoldedFind find = ext.finds.Find(f => f.name == r.finds[i]);
                if (mutator == null || find == null || find.silent)
                {
                    continue;
                }
                string own = find.kinds.Find(k => k.mutator == mutator)?.landingText;
                titles.Add(mutator.Label(map.Tile));
                texts.Add(!own.NullOrEmpty() ? own : !find.landingText.NullOrEmpty() ? find.landingText : mutator.Description(map.Tile));
            }
            title = titles.ToCommaList();
            text = string.Join("\n\n", texts);
            return texts.Count > 0;
        }

        public override void ExposeData()
        {
            base.ExposeData();
            Scribe_Collections.Look(ref records, "foldedFinds", LookMode.Deep);
            if (Scribe.mode == LoadSaveMode.PostLoadInit)
            {
                records = records ?? new List<RM_FoldRecord>();
                records.RemoveAll(r => r == null);
            }
        }
    }
}
