using System.Collections.Generic;
using System.Linq;
using RimWorld;
using Verse;

namespace RimMandrake.TrueWeight
{
    /// <summary>Defs/RM_DesignedRecipes.xml: the things whose recipe and mass were designed from their size. They name defs by text: a mod that is missing leaves no red line.</summary>
    public class RM_DesignedRecipesDef : Def { public List<RM_DesignedRow> rows = new List<RM_DesignedRow>(); }

    /// <summary>Writes the designed recipes onto the defs before the rules of mass read them, and takes them back. It runs after every mod's patches and starts, so no load order is asked.</summary>
    public static class RM_Designed
    {
        private class Was { public float? mass; public List<ThingDefCountClass> costList; public int costStuff; }
        private static readonly Dictionary<ThingDef, Was> was = new Dictionary<ThingDef, Was>();
        /// <summary>The things whose recipe the rules take as it stands.</summary>
        public static readonly HashSet<string> Names = new HashSet<string>();
        public static int written;

        /// <summary>What the def said before the design, or this.</summary>
        public static float Before(ThingDef d, float now) => was.TryGetValue(d, out Was w) ? w.mass ?? StatDefOf.Mass.defaultBaseValue : now;

        public static void Apply()
        {
            Restore();
            written = 0;
            if (!RM_WeightSettings.designed) return;
            foreach (RM_DesignedRow r in RM_WeightDefOf.RM_DesignedRecipes.rows)
            {
                ThingDef d = DefDatabase<ThingDef>.GetNamedSilentFail(r.defName);
                if (d == null || d.HasModExtension<RM_OwnMassExt>() || !r.Fits(g => DefDatabase<ThingDef>.GetNamedSilentFail(g) != null, d.MadeFromStuff)) continue;
                if (d.statBases == null) d.statBases = new List<StatModifier>();
                was[d] = new Was { mass = d.statBases.StatListContains(StatDefOf.Mass) ? d.statBases.GetStatValueFromList(StatDefOf.Mass, 1f) : (float?)null, costList = d.costList, costStuff = d.costStuffCount };
                if (r.recipe)
                {
                    d.costStuffCount = r.stuff;
                    d.costList = r.cost.Count == 0 ? null : r.cost.Select(c => new ThingDefCountClass(DefDatabase<ThingDef>.GetNamed(c.good), c.count)).ToList();
                    if (d.recipeMaker != null) RM_Masses.Bench(d);     // also where the switch of the goods is off
                }
                // the rules add up the real stuff; without them one number must serve, and that is the mass of the usual stuff
                d.SetStatBaseValue(StatDefOf.Mass, RM_WeightSettings.built ? r.massKg : r.usualKg);
                if (!r.good) Names.Add(r.defName);
                written++;
            }
        }

        private static void Restore()
        {
            foreach (KeyValuePair<ThingDef, Was> e in was)
            {
                ThingDef d = e.Key; Was w = e.Value;
                if (w.mass.HasValue) d.SetStatBaseValue(StatDefOf.Mass, w.mass.Value); else d.statBases.RemoveAll(s => s.stat == StatDefOf.Mass);
                d.costList = w.costList; d.costStuffCount = w.costStuff;
                if (d.recipeMaker != null) RM_Masses.Bench(d);
            }
            was.Clear(); Names.Clear();
        }
    }
}
