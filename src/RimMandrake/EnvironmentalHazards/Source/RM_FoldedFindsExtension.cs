using System.Collections.Generic;
using System.Linq;
using System.Reflection;
using RimWorld;
using RimWorld.Planet;
using Verse;

namespace RimMandrake.EnvironmentalHazards
{
    // The finds that a biome folds into its maps (plan: design/specs/2026-12-30-marks-and-landforms, section FOLD; how to write one:
    // HOW_TO_FOLD.md in that folder). A BiomeDef states them in this extension; no code names a biome or a find. RM_FoldedFinds.cs rolls
    // them when a map is made; the world map shows nothing before.
    public class RM_FoldedFindsExtension : DefModExtension
    {
        public List<RM_FoldedFind> finds = new List<RM_FoldedFind>();

        public override IEnumerable<string> ConfigErrors()
        {
            foreach (string e in base.ConfigErrors())
            {
                yield return e;
            }
            var names = new HashSet<string>();
            foreach (RM_FoldedFind f in finds)
            {
                string who = "RM_FoldedFindsExtension, find '" + f.name + "': ";
                if (f.name.NullOrEmpty())
                {
                    yield return "RM_FoldedFindsExtension has a find with no name; its roll is made from the name.";
                }
                else if (!names.Add(f.name))
                {
                    yield return who + "a second find has this name; both roll alike.";
                }
                if (f.chance <= 0f || f.chance > 1f)
                {
                    yield return who + "chance " + f.chance + " is not above 0 and at most 1.";
                }
                if (f.kinds.NullOrEmpty())
                {
                    yield return who + "it has no kinds.";
                    continue;
                }
                foreach (RM_FoldedKind k in f.kinds)
                {
                    if (k.weight <= 0f)
                    {
                        yield return who + "the kind " + k.mutator + " has weight " + k.weight + " and can never come.";
                    }
                }
            }
        }
    }

    public class RM_FoldedFind
    {
        /// <summary>What the find is, in one or two words. The roll is made from it: a new name moves the find to other tiles.</summary>
        public string name;
        /// <summary>The share of the tiles that can take the find: 0.05 is one map in twenty, 1 is every map.</summary>
        public float chance;
        /// <summary>The find may also stand on a tile with a called-out mark. Say it only of a find that leaves the mark's own place whole.</summary>
        public bool besideAMark;
        /// <summary>The landing says nothing of it (for what lies on every map).</summary>
        public bool silent;
        /// <summary>What the landing says. Without it the landing gives the tile mutator's own description.</summary>
        public string landingText;
        /// <summary>Plain shapes of the tile (tile mutators, by defName) that this find takes the place of, as a flood plain takes a river's.</summary>
        public List<string> replaces = new List<string>();
        /// <summary>Tile mutators, by defName, that this find never stands with. A shared category needs no line here.</summary>
        public List<string> notWith = new List<string>();
        public RM_FoldGround ground = new RM_FoldGround();
        public List<RM_FoldedKind> kinds = new List<RM_FoldedKind>();
    }

    public class RM_FoldedKind
    {
        public TileMutatorDef mutator;
        public float weight = 1f;
        public string landingText;
        public RM_FoldGround ground = new RM_FoldGround();
    }

    public enum RM_FoldNear
    {
        Any,
        Only,
        Never
    }

    /// <summary>The ground that a find needs. An empty one is every tile of the biome.</summary>
    public class RM_FoldGround
    {
        public Hilliness minHilliness = Hilliness.Undefined;
        public Hilliness maxHilliness = Hilliness.Undefined;
        public RM_FoldNear river = RM_FoldNear.Any;
        public RM_FoldNear shore = RM_FoldNear.Any;
        public FloatRange temperature = new FloatRange(float.MinValue, float.MaxValue);

        public bool Allows(Hilliness hills, bool onRiver, bool onShore, float degrees)
        {
            return (minHilliness == Hilliness.Undefined || hills >= minHilliness)
                && (maxHilliness == Hilliness.Undefined || hills <= maxHilliness)
                && Near(river, onRiver) && Near(shore, onShore) && temperature.Includes(degrees);
        }

        private static bool Near(RM_FoldNear want, bool there)
        {
            return want == RM_FoldNear.Any || there == (want == RM_FoldNear.Only);
        }
    }

    /// <summary>On a tile mutator: the Mod Settings that take away what it makes. A find is not rolled as a mutator that is switched off, so the
    /// landing tells of nothing that is not on the map. Each mutator of ours that a biome folds in carries this, empty when no setting takes it
    /// away (selftest_folded_finds.py). The settings are the static fields of the mod that owns the mutator.</summary>
    public class RM_FoldSwitchesExtension : DefModExtension
    {
        /// <summary>"Namespace.Class.field": a switch, or a number that does nothing at 0; "Namespace.Class.field=1": a number that does nothing
        /// at 1.</summary>
        public List<string> settings = new List<string>();

        /// <summary>One of the settings takes the mutator's effect away now. A name that is not found takes nothing away: ConfigErrors says so.</summary>
        public bool Off => settings.Any(s => FieldOf(s) is FieldInfo f && RM_FoldRollKernel.TakesAway(f.GetValue(null), s.Contains("=") ? s.Split('=')[1] : null));

        private static FieldInfo FieldOf(string setting)
        {
            string path = setting.Split('=')[0];
            int dot = path.LastIndexOf('.');
            return dot < 0 ? null : GenTypes.GetTypeInAnyAssembly(path.Substring(0, dot))?.GetField(path.Substring(dot + 1), BindingFlags.Public | BindingFlags.Static);
        }

        public override IEnumerable<string> ConfigErrors()
        {
            foreach (string e in base.ConfigErrors())
            {
                yield return e;
            }
            foreach (string s in settings.Where(s => FieldOf(s) == null))
            {
                yield return "RM_FoldSwitchesExtension: no static setting " + s + "; a landing may tell of what is not on the map.";
            }
        }
    }

    /// <summary>The tile mutators that are called-out marks: a player flies to such a tile for what the mark promises, so a folded find keeps
    /// off it (RM_FoldedFind.besideAMark). A tile with a landmark is always marked; this list is for marks that have none. By defName, so a
    /// mark of a mod that is not loaded is no fault. Any mod may add a def of its own.</summary>
    public class RM_CalledOutMarksDef : Def
    {
        public List<string> mutators = new List<string>();

        public override IEnumerable<string> ConfigErrors()
        {
            foreach (string e in base.ConfigErrors())
            {
                yield return e;
            }
            if (mutators.NullOrEmpty())
            {
                yield return "it lists no tile mutator.";
            }
        }
    }
}
