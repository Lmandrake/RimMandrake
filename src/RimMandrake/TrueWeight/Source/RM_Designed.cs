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
        private class WasBill { public RecipeDef recipe; public List<IngredientCount> ingredients; public ThingFilter fixedFilter, defaultFilter; }
        private class Was { public float? mass; public List<ThingDefCountClass> costList; public int costStuff; public List<WasBill> bills = new List<WasBill>(); }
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
                Was w = new Was { mass = d.statBases.StatListContains(StatDefOf.Mass) ? d.statBases.GetStatValueFromList(StatDefOf.Mass, 1f) : (float?)null, costList = d.costList, costStuff = d.costStuffCount };
                was[d] = w;
                if (r.recipe)
                {
                    d.costStuffCount = r.stuff;
                    d.costList = r.cost.Count == 0 ? null : r.cost.Select(c => new ThingDefCountClass(DefDatabase<ThingDef>.GetNamed(c.good), c.count)).ToList();
                    if (d.recipeMaker != null) Bench(d, r, w);     // also where the switch of the goods is off
                }
                // the rules add up the real stuff; without them one number must serve, and that is the mass of the usual stuff
                d.SetStatBaseValue(StatDefOf.Mass, RM_WeightSettings.built ? r.massKg : r.usualKg);
                if (!r.good) Names.Add(r.defName);
                written++;
            }
        }

        private static void Bench(ThingDef d, RM_DesignedRow row, Was w)
        {
            List<string> oldGoods = w.costList?.Where(c => c.thingDef != null).Select(c => c.thingDef.defName).ToList();
            foreach (string name in new[] { "Make_" + d.defName, "Make_" + d.defName + "Bulk" })
            {
                RecipeDef rec = DefDatabase<RecipeDef>.GetNamedSilentFail(name);
                if (rec?.products == null || rec.products.Count == 0 || rec.products[0].thingDef != d || rec.ingredients == null) continue;
                RM_BillPlan plan = row.PlanBill(d.MadeFromStuff, w.costStuff, oldGoods, rec.ingredients.Count, rec.adjustedCount);
                if (plan == null) continue;
                w.bills.Add(new WasBill { recipe = rec, ingredients = rec.ingredients, fixedFilter = rec.fixedIngredientFilter, defaultFilter = rec.defaultIngredientFilter });
                var list = new List<IngredientCount>();
                IngredientCount stuffIng = null;
                if (plan.hasStuff)
                {
                    stuffIng = new IngredientCount();
                    if (plan.reuseStuffFilter) stuffIng.filter.CopyAllowancesFrom(rec.ingredients[0].filter);
                    else foreach (ThingDef s in GenStuff.AllowedStuffsFor(d)) stuffIng.filter.SetAllow(s, true);
                    stuffIng.SetBaseCount(plan.stuffCount);
                    list.Add(stuffIng);
                }
                foreach (RM_DesignedCost c in plan.goods)
                {
                    var ing = new IngredientCount();
                    ing.filter.SetAllow(DefDatabase<ThingDef>.GetNamed(c.good), true);
                    ing.SetBaseCount(c.count);
                    list.Add(ing);
                }
                var fixedFilter = new ThingFilter();
                if (stuffIng != null) fixedFilter.CopyAllowancesFrom(stuffIng.filter);
                foreach (RM_DesignedCost c in plan.goods) fixedFilter.SetAllow(DefDatabase<ThingDef>.GetNamed(c.good), true);
                ThingFilter defaultFilter = null;
                if (rec.defaultIngredientFilter != null)
                {
                    defaultFilter = new ThingFilter();
                    defaultFilter.CopyAllowancesFrom(rec.defaultIngredientFilter);
                    foreach (string g in plan.disallow)
                    {
                        ThingDef gd = DefDatabase<ThingDef>.GetNamedSilentFail(g);
                        if (gd != null && (stuffIng == null || !stuffIng.filter.Allows(gd))) defaultFilter.SetAllow(gd, false);
                    }
                    if (plan.dropOldStuff && rec.ingredients.Count > 0)
                        foreach (ThingDef s in rec.ingredients[0].filter.AllowedThingDefs) defaultFilter.SetAllow(s, false);
                    if (stuffIng != null && !plan.reuseStuffFilter)
                        foreach (ThingDef s in stuffIng.filter.AllowedThingDefs) defaultFilter.SetAllow(s, true);
                    foreach (RM_DesignedCost c in plan.goods) defaultFilter.SetAllow(DefDatabase<ThingDef>.GetNamed(c.good), true);
                }
                rec.ingredients = list;
                rec.fixedIngredientFilter = fixedFilter;
                if (defaultFilter != null) rec.defaultIngredientFilter = defaultFilter;
            }
        }

        private static void Restore()
        {
            foreach (KeyValuePair<ThingDef, Was> e in was)
            {
                ThingDef d = e.Key; Was w = e.Value;
                if (w.mass.HasValue) d.SetStatBaseValue(StatDefOf.Mass, w.mass.Value); else d.statBases.RemoveAll(s => s.stat == StatDefOf.Mass);
                d.costList = w.costList; d.costStuffCount = w.costStuff;
                foreach (WasBill b in w.bills)
                {
                    b.recipe.ingredients = b.ingredients;
                    b.recipe.fixedIngredientFilter = b.fixedFilter;
                    b.recipe.defaultIngredientFilter = b.defaultFilter;
                }
            }
            was.Clear(); Names.Clear();
        }
    }
}
