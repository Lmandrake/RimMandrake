// The things that a designer built back from their size: no game, no Unity. The rows stand in Defs/RM_DesignedRecipes.xml.
using System;
using System.Collections.Generic;
using System.Linq;

namespace RimMandrake.TrueWeight
{
    public class RM_DesignedCost { public string good; public int count; }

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
    }
}
