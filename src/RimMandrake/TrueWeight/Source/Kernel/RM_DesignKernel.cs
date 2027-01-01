// The things that a designer built back from their size: no game, no Unity. The rows stand in Defs/RM_DesignedRecipes.xml.
using System;
using System.Collections.Generic;
using System.Linq;

namespace RimMandrake.TrueWeight
{
    public class RM_DesignedCost { public string good; public int count; }

    /// <summary>What a bench bill (Make_X / Make_XBulk) needs after a designed recipe replaces costStuffCount and costList.</summary>
    public class RM_BillPlan
    {
        public bool hasStuff, reuseStuffFilter, dropOldStuff;
        public int stuffCount;
        public List<RM_DesignedCost> goods = new List<RM_DesignedCost>();
        public List<string> disallow = new List<string>();
    }

    /// <summary>One thing with its whole design. The recipe and the mass are one row, so that neither is ever used without the other.</summary>
    public class RM_DesignedRow
    {
        public string defName, reason;
        public bool good;                                   // a good: only its unit mass is set
        public bool recipe;                                 // false: the design keeps the recipe of today, and stuff and cost say nothing
        public int stuff;
        public List<RM_DesignedCost> cost = new List<RM_DesignedCost>();
        public float massKg, usualKg;                       // massKg: of its lightest stuff, the floor under the sum of the recipe. usualKg: of its usual stuff

        /// <summary>Can this game build the thing so? A recipe may name a good of a third mod; without that mod the whole row is left alone.</summary>
        public bool Fits(Func<string, bool> hasGood, bool takesStuff) => !recipe || cost.All(c => hasGood(c.good)) && (stuff <= 0 || takesStuff);

        /// <summary>Plans the rewritten ingredients and filter changes of one bench bill, or null when another mod wrote the bill anew.</summary>
        public RM_BillPlan PlanBill(bool madeFromStuff, int oldStuff, IReadOnlyList<string> oldGoods, int billCount, int adjustedCount)
        {
            if (!recipe) return null;
            int hadStuff = madeFromStuff && oldStuff > 0 ? 1 : 0;
            int had = hadStuff + (oldGoods?.Count ?? 0);
            if (billCount != had) return null;
            int n = Math.Max(1, adjustedCount);
            bool wantStuff = madeFromStuff && stuff > 0;
            var keep = new HashSet<string>(cost.Select(c => c.good));
            return new RM_BillPlan
            {
                hasStuff = wantStuff,
                reuseStuffFilter = wantStuff && hadStuff > 0,
                dropOldStuff = !wantStuff && hadStuff > 0,
                stuffCount = wantStuff ? stuff * n : 0,
                goods = cost.Select(c => new RM_DesignedCost { good = c.good, count = c.count * n }).ToList(),
                disallow = oldGoods == null ? new List<string>() : oldGoods.Where(g => g != null && !keep.Contains(g)).Distinct().ToList()
            };
        }
    }
}
