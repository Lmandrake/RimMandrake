using System;
using System.Collections.Generic;
using System.Globalization;

namespace RimMandrake.EnvironmentalHazards
{
    // The hidden roll: which folded finds a new map gets (plan: design/specs/2026-12-30-marks-and-landforms, section FOLD). Pure rules on
    // names, with no reference to the game, so SelfTest/FoldRollChecks.cs runs this very file. RM_FoldedFinds.cs reads the tile and the
    // biome's def into these classes and lays the answer on the tile.

    /// <summary>What the rules need to know of one tile mutator.</summary>
    public class RM_FoldFeature
    {
        public string name;
        public List<string> categories = new List<string>();
        public List<string> overrideCategories = new List<string>();
        public int priority;
        /// <summary>The gen steps that it adds to the map, and those that it takes away.</summary>
        public List<string> adds = new List<string>();
        public List<string> prevents = new List<string>();
    }

    public class RM_FoldKind
    {
        public RM_FoldFeature feature;
        public float weight = 1f;
        public bool groundOk;
    }

    public class RM_FoldFind
    {
        public string name;
        public float chance;
        public bool besideAMark;
        public List<string> replaces = new List<string>();
        public List<string> notWith = new List<string>();
        public List<RM_FoldKind> kinds = new List<RM_FoldKind>();
    }

    public class RM_FoldPick
    {
        public RM_FoldFind find;
        public RM_FoldKind kind;
        /// <summary>The tile's own features that the find takes the place of.</summary>
        public List<string> replaced = new List<string>();
    }

    /// <summary>The counts of the live census of a world (RM_FoldedFindsProof.Census), one tile at a time.</summary>
    public class RM_FoldCensus
    {
        public int land;
        public int marked;
        /// <summary>The finds on a marked tile that do not say besideAMark: none, or the mark's rule is broken.</summary>
        public int onMarked;
        private readonly Dictionary<string, int> able = new Dictionary<string, int>();

        /// <summary>The tiles that can take the find.</summary>
        public int Able(string find)
        {
            able.TryGetValue(find, out int n);
            return n;
        }

        /// <summary>One land tile: its roll, and for each find of the biome whether the tile gets it with its chance at 1.</summary>
        public void Add(bool onMark, List<RM_FoldPick> picks, IEnumerable<string> finds, Func<string, bool> canTake)
        {
            land++;
            if (onMark)
            {
                marked++;
                onMarked += picks.FindAll(p => !p.find.besideAMark).Count;
            }
            foreach (string find in finds)
            {
                if (canTake(find))
                {
                    able[find] = Able(find) + 1;
                }
            }
        }
    }

    public static class RM_FoldRollKernel
    {
        /// <summary>The finds of one map, in the order of the biome's list. A find is rolled when one of its kinds may stand on this tile, so its
        /// chance is its share of the tiles that can take it. The tile's own features win over every find, and an earlier find over a later one.</summary>
        public static List<RM_FoldPick> Roll(int worldSeed, int tileId, int layerId, List<RM_FoldFind> finds, List<RM_FoldFeature> own, bool marked)
        {
            var picks = new List<RM_FoldPick>();
            var standing = new List<RM_FoldFeature>(own);
            foreach (RM_FoldFind find in finds)
            {
                if (marked && !find.besideAMark)
                {
                    continue;
                }
                var able = new List<RM_FoldPick>();
                double total = 0;
                foreach (RM_FoldKind kind in find.kinds)
                {
                    if (kind.groundOk && kind.weight > 0f && Fits(find, kind, picks, standing, own, marked, out List<string> replaced))
                    {
                        able.Add(new RM_FoldPick { find = find, kind = kind, replaced = replaced });
                        total += kind.weight;
                    }
                }
                if (able.Count == 0 || Unit(worldSeed, tileId, layerId, find.name, 0) >= find.chance)
                {
                    continue;
                }
                double at = Unit(worldSeed, tileId, layerId, find.name, 1) * total;
                RM_FoldPick pick = able[able.Count - 1];
                foreach (RM_FoldPick p in able)
                {
                    at -= p.kind.weight;
                    if (at < 0)
                    {
                        pick = p;
                        break;
                    }
                }
                picks.Add(pick);
                standing.RemoveAll(f => pick.replaced.Contains(f.name));
                standing.Add(pick.kind.feature);
            }
            return picks;
        }

        private static bool Fits(RM_FoldFind find, RM_FoldKind kind, List<RM_FoldPick> earlier, List<RM_FoldFeature> standing, List<RM_FoldFeature> own,
            bool marked, out List<string> replaced)
        {
            replaced = new List<string>();
            if (earlier.Exists(p => p.find.notWith.Contains(kind.feature.name)))   // notWith holds both ways, whichever find the list names first
            {
                return false;
            }
            foreach (RM_FoldFeature f in standing)
            {
                if (find.notWith.Contains(f.name) || f.name == kind.feature.name)
                {
                    return false;
                }
                if (!Clash(kind.feature, f))
                {
                    continue;
                }
                if (marked || !own.Contains(f) || !find.replaces.Contains(f.name) || kind.feature.priority < f.priority)
                {
                    return false;
                }
                replaced.Add(f.name);
            }
            return true;
        }

        /// <summary>Two features fight when they share a category (the game lets one drive the other off the tile), when one overrides a category
        /// of the other, or when one takes away a gen step that the other brings.</summary>
        public static bool Clash(RM_FoldFeature a, RM_FoldFeature b)
        {
            return Meet(a.categories, b.categories) || Meet(a.overrideCategories, b.categories) || Meet(b.overrideCategories, a.categories)
                || Meet(a.prevents, b.adds) || Meet(b.prevents, a.adds);
        }

        private static bool Meet(List<string> a, List<string> b)
        {
            foreach (string s in a)
            {
                if (b.Contains(s))
                {
                    return true;
                }
            }
            return false;
        }

        /// <summary>Whether this value of a Mod Setting takes a mutator's effect away: a switch that is off, or a number at `nothing` (0 when
        /// that is null).</summary>
        public static bool TakesAway(object value, string nothing)
        {
            return value is bool on ? !on : Convert.ToDouble(value, CultureInfo.InvariantCulture)
                == (nothing == null ? 0 : double.Parse(nothing, CultureInfo.InvariantCulture));
        }

        /// <summary>The features that the tile had before its last folding: the kept list when the tile still is as that folding left it, and
        /// else what stands on it now without the folded ones (somebody repainted the tile, and that wins).</summary>
        public static List<string> OwnBefore(List<string> now, List<string> before, List<string> folded, List<string> replaced)
        {
            var left = new HashSet<string>(before);
            left.ExceptWith(replaced);
            left.UnionWith(folded);
            if (left.SetEquals(now))
            {
                return new List<string>(before);
            }
            var own = new List<string>(now);
            own.RemoveAll(folded.Contains);
            return own;
        }

        /// <summary>A number from 0 up to 1 that depends on these five and on nothing else: not on the game's own random stream, the other finds of
        /// the biome, or the version of .NET.</summary>
        public static double Unit(int worldSeed, int tileId, int layerId, string find, int draw)
        {
            ulong h = 14695981039346656037UL;   // FNV-1a over the find's name
            foreach (char c in find)
            {
                h = unchecked((h ^ c) * 1099511628211UL);
            }
            h = Mix(h ^ (uint)worldSeed);
            h = Mix(h ^ (uint)tileId);
            h = Mix(h ^ ((ulong)(uint)layerId << 32 | (uint)draw));
            return (h >> 11) * (1.0 / (1UL << 53));
        }

        private static ulong Mix(ulong x)   // the finaliser of splitmix64
        {
            unchecked
            {
                x += 0x9E3779B97F4A7C15UL;
                x = (x ^ (x >> 30)) * 0xBF58476D1CE4E5B9UL;
                x = (x ^ (x >> 27)) * 0x94D049BB133111EBUL;
                return x ^ (x >> 31);
            }
        }
    }
}
