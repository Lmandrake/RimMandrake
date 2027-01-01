using System.Collections.Generic;
using System.Text.RegularExpressions;
using RimWorld;
using RimWorld.Planet;
using Verse;

namespace RimMandrake.TrueWeight
{
    /// <summary>Defs/RM_MassRules.xml: the rules of mass, read once at the start.</summary>
    public class RM_MassRulesDef : Def { public RM_MassRules rules; }

    public class RM_CreatureGroup
    {
        public string kind, build;
        public float density = 1f, pack = -1f;
        public List<string> creatures = new List<string>();
    }
    /// <summary>Defs/RM_CreatureBodies.xml: the kind and the build of each creature.</summary>
    public class RM_CreatureBodiesDef : Def { public List<RM_CreatureGroup> groups = new List<RM_CreatureGroup>(); }

    public class RM_Ground
    {
        public string name, terrainRegex;
        public float draft;
        public List<string> roads = new List<string>();
        private Regex re;
        public bool IsGround(TerrainDef t) => terrainRegex != null && (re ?? (re = new Regex(terrainRegex))).IsMatch(t.defName);
    }
    /// <summary>Defs/RM_StrengthLaw.xml: how strong a body is, and how hard a wheel rolls.</summary>
    public class RM_StrengthLawDef : Def
    {
        public RM_StrengthLaw law;
        public float roadDraft;
        public List<RM_Ground> grounds = new List<RM_Ground>();
    }

    public class RM_Craft { public string defName, kind, reason; }
    /// <summary>Defs/RM_Crafts.xml: which shuttle flies in the air and which one reaches orbit with a full hold.</summary>
    public class RM_CraftsDef : Def { public List<RM_Craft> crafts = new List<RM_Craft>(); }

    /// <summary>On a building that a caravan takes along and beasts pull. large: which of the two holds of the settings it has.</summary>
    public class RM_WagonExt : DefModExtension { public bool large; }

    /// <summary>A def that states its own mass, and why: the rules leave it alone.</summary>
    public class RM_OwnMassExt : DefModExtension { public string reason; }

    [DefOf]
    public static class RM_WeightDefOf
    {
        public static RM_MassRulesDef RM_MassRules;
        public static RM_DesignedRecipesDef RM_DesignedRecipes;
        public static RM_CreatureBodiesDef RM_CreatureBodies;
        public static RM_StrengthLawDef RM_StrengthLaw;
        public static RM_CraftsDef RM_Crafts;
        static RM_WeightDefOf() { DefOfHelper.EnsureInitializedInCtor(typeof(RM_WeightDefOf)); }
    }
}
