// The arithmetic of mass: no game, no Unity. The mod calls it with what a def says, and the offline test calls it with a table.
// The rules are those of HanSolo concepts/GimmeAHand/MASSES.md; every number stands in Defs/RM_MassRules.xml.
using System;
using System.Collections.Generic;
using System.Linq;
using System.Text.RegularExpressions;

namespace RimMandrake.TrueWeight
{
    public class RM_StuffOrder { public string stuffCategory, good; }
    public class RM_CategoryName { public string nameHolds, category; }
    public class RM_MassException { public string defName, kind, value, reason; public float mendedMassKg; }

    /// <summary>The fields of Defs/RM_MassRules.xml. A field with no reader here says nothing to the game and stands for the page.</summary>
    public class RM_MassRules
    {
        public float timesTen, litreKg;
        public List<string> heavyCategories = new List<string>();
        public string heavyByNamePrefix;
        public List<string> keepUnits = new List<string>(), gems = new List<string>();
        public string gildedStuffWeighsAs;
        public List<RM_StuffOrder> defaultStuffOrder = new List<RM_StuffOrder>();
        public int wallUnitsPerCell, coverUnitsPerCell, stoneMultiplier, furnitureDivisor;
        public float handThingMassFactor;
        public bool machineRecipeAsIs;
        public float noRecipeMachineKgPerCell;
        public string noRecipeWallStuff;
        public float noRecipeMinFill, sandbagsKgPerCell;
        public float peoplesKg, peoplesExp, animalKg, animalExp, machineBodyFactor;
        public List<string> machineFlesh = new List<string>(), peoplesClasses = new List<string>();
        public string peoplesIntelligence;
        public List<string> machineBodyClasses = new List<string>();
        public string vehicleThingClass, machineCompRegex, machineClassRegex, machineNameRegex;
        public string structureClassHolds, structureNameSuffixRegex;
        public List<string> structureNamePrefixes = new List<string>(), structureDefNames = new List<string>(), rockInPlaceFlags = new List<string>();
        public string rockInPlaceRule;
        public float noRecipeKeepFill, statedMinKg;
        public List<string> mendRulesOfClass = new List<string>();
        public List<RM_CategoryName> categoryMap = new List<RM_CategoryName>();
        public string gemCategory, nameHeavyRegex, nameHeavyNotRegex;
        public List<RM_MassException> exceptions = new List<RM_MassException>();
    }

    public class RM_Good
    {
        public string name;
        public float mass;
        public bool hand;                                   // a weapon or a garment: its name alone never makes it heavy
        public List<string> cats = new List<string>();
        public bool heavy;
    }

    public enum RM_ThingKind { Other, Good, Hand, Built }

    /// <summary>What a def says about a thing, in plain words.</summary>
    public class RM_ThingIn
    {
        public string name, thingClass = "";
        public RM_ThingKind kind;
        public List<string> comps = new List<string>();
        public int cellsX = 1, cellsZ = 1;
        public bool impassable, rockInPlace;
        public float fill, massToday = 1f, massAuthored;    // massAuthored 0: the def states none
        public List<KeyValuePair<string, int>> costList = new List<KeyValuePair<string, int>>();
        public int costStuff;
        public List<string> stuffCats = new List<string>();
        public int Cells => cellsX * cellsZ;
    }

    public class RM_MassKernel
    {
        public readonly RM_MassRules R;
        public readonly Dictionary<string, RM_Good> goods = new Dictionary<string, RM_Good>();
        private readonly Dictionary<string, string> mend = new Dictionary<string, string>();
        private readonly Regex machineComp, machineClass, machineName, structureSuffix, nameHeavy, nameHeavyNot;
        private readonly HashSet<string> heavyCats, keep, asIs;
        private float wallCellKg = -1f;

        /// <summary>asTheyAre: things whose recipe is taken as it stands, whatever the rules file says of them.</summary>
        public RM_MassKernel(RM_MassRules rules, IEnumerable<string> asTheyAre = null)
        {
            R = rules;
            machineComp = new Regex(R.machineCompRegex); machineClass = new Regex(R.machineClassRegex); machineName = new Regex(R.machineNameRegex);
            structureSuffix = new Regex(R.structureNameSuffixRegex); nameHeavy = new Regex(R.nameHeavyRegex); nameHeavyNot = new Regex(R.nameHeavyNotRegex);
            heavyCats = new HashSet<string>(R.heavyCategories); keep = new HashSet<string>(R.keepUnits);
            asIs = asTheyAre == null ? new HashSet<string>() : new HashSet<string>(asTheyAre);
            foreach (RM_MassException e in R.exceptions) if (e.kind == "mend" && R.mendRulesOfClass.Contains(e.value)) mend[e.defName] = e.value;
            foreach (string n in asIs) mend[n] = "5";
        }

        // ---- rule 1: what one unit weighs ----

        public void AddGood(RM_Good g)
        {
            bool plain = g.cats.Count == 0, gem = g.cats.Contains(R.gemCategory) || R.gems.Contains(g.name);
            foreach (string c in g.cats.ToArray())
                foreach (RM_CategoryName m in R.categoryMap) if (c.Contains(m.nameHolds) && !g.cats.Contains(m.category)) g.cats.Add(m.category);
            g.heavy = !keep.Contains(g.name) && !gem
                      && (g.cats.Any(heavyCats.Contains) || g.name.StartsWith(R.heavyByNamePrefix, StringComparison.Ordinal)
                          || plain && !g.hand && nameHeavy.IsMatch(g.name) && !nameHeavyNot.IsMatch(g.name));
            goods[g.name] = g;
        }
        public bool Heavy(string good) => goods.TryGetValue(good, out RM_Good g) && g.heavy;
        public bool Stony(string stuff) => stuff != null && goods.TryGetValue(stuff, out RM_Good g) && g.cats.Contains("Stony");
        public float UnitMass(string good)
        {
            if (good == "Chemfuel") return R.litreKg;
            if (!goods.TryGetValue(good, out RM_Good g)) return 1f;
            return g.heavy ? g.mass * R.timesTen : g.mass;
        }

        /// <summary>The stuff that stands for a thing when nobody has chosen one.</summary>
        public string DefaultStuff(RM_ThingIn t)
        {
            if (t.costStuff <= 0) return null;
            foreach (RM_StuffOrder o in R.defaultStuffOrder) if (t.stuffCats.Contains(o.stuffCategory) && goods.ContainsKey(o.good)) return o.good;
            return goods.Values.Where(g => g.cats.Any(t.stuffCats.Contains)).Select(g => g.name).OrderBy(n => n, StringComparer.Ordinal).FirstOrDefault();
        }
        /// <summary>A thing of gold or silver is gilded: its body is wood.</summary>
        public string BodyStuff(string stuff) => stuff != null && keep.Contains(stuff) ? R.gildedStuffWeighsAs : stuff;

        // ---- rules 2 to 5: what goes into a thing ----

        /// <summary>wall, cover, structure, furniture, small machine, machine or hand.</summary>
        public string Class(RM_ThingIn t)
        {
            if (t.kind == RM_ThingKind.Hand) return "hand";
            if (t.name == "Barricade") return "cover";
            if (t.costStuff > 0 && t.impassable && t.fill >= 1f && t.costStuff <= 10 * t.Cells) return "wall";
            if (R.structureDefNames.Contains(t.name) || t.thingClass.Contains(R.structureClassHolds) || structureSuffix.IsMatch(t.name)
                || R.structureNamePrefixes.Any(p => t.name.StartsWith(p, StringComparison.Ordinal))) return "structure";
            if (t.costStuff > 0) return "furniture";
            return t.Cells == 1 ? "small machine" : "machine";
        }

        /// <summary>The number of the rule that this thing's recipe takes: 2, 3, 4 or 5.</summary>
        public int Rule(RM_ThingIn t)
        {
            string c = Class(t);
            if (c == "hand") return 4;
            if (mend.TryGetValue(t.name, out string m)) return int.Parse(m);
            return c == "wall" || c == "cover" ? 2 : c == "furniture" || c == "small machine" ? 3 : 5;
        }

        private int After(RM_ThingIn t, int rule, string good, int count)
        {
            if (count <= 0 || !Heavy(good)) return count;
            if (rule == 3) return Math.Max(1, (count + R.furnitureDivisor - 1) / R.furnitureDivisor);
            if (rule == 4) return Math.Min(count, Math.Max(1, (int)Math.Ceiling(R.handThingMassFactor * t.massToday / (double)UnitMass(good) - 1e-6)));
            return count;
        }

        /// <summary>How many units of this stuff it takes (volume one: the game itself counts gold by tens).</summary>
        public int StuffCount(RM_ThingIn t, string stuff)
        {
            if (t.costStuff <= 0) return 0;
            int rule = Rule(t);
            if (rule == 2) return (Class(t) == "wall" ? R.wallUnitsPerCell : R.coverUnitsPerCell) * t.Cells * (Stony(stuff) ? R.stoneMultiplier : 1);
            return stuff == null ? t.costStuff : After(t, rule, stuff, t.costStuff);
        }

        public List<KeyValuePair<string, int>> CostList(RM_ThingIn t)
        {
            int rule = Rule(t);
            return t.costList.Select(p => new KeyValuePair<string, int>(p.Key, After(t, rule, p.Key, p.Value))).ToList();
        }

        private bool IsMachine(RM_ThingIn t) => t.comps.Any(machineComp.IsMatch) || machineClass.IsMatch(t.thingClass) || machineName.IsMatch(t.name);

        /// <summary>What a built thing of this stuff weighs: the sum of what went into it, or the game's own number where that is higher.</summary>
        public float BuiltMass(RM_ThingIn t, string stuff)
        {
            bool designed = asIs.Contains(t.name);
            float own = designed || t.massAuthored >= R.statedMinKg ? t.massAuthored : 0f;
            if (!designed && t.name.Contains("Sandbag")) return R.sandbagsKgPerCell * t.Cells;
            string body = BodyStuff(stuff);
            if (t.costList.Count > 0 || t.costStuff > 0 && body != null)
            {
                float sum = t.costStuff > 0 && body != null ? StuffCount(t, body) * UnitMass(body) : 0f;
                foreach (KeyValuePair<string, int> p in CostList(t)) sum += p.Value * UnitMass(p.Key);
                return Math.Max(sum, own);
            }
            if (designed || t.rockInPlace) return t.massToday;
            float fill = t.impassable ? 1f : t.fill;
            if (fill <= R.noRecipeKeepFill) return t.massToday;
            if (wallCellKg < 0f) wallCellKg = R.wallUnitsPerCell * (Stony(R.noRecipeWallStuff) ? R.stoneMultiplier : 1) * UnitMass(R.noRecipeWallStuff);
            return Math.Max((IsMachine(t) ? R.noRecipeMachineKgPerCell : wallCellKg * fill) * t.Cells, own);
        }
    }
}
