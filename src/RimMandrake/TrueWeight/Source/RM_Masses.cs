using System;
using System.Collections.Generic;
using System.Linq;
using RimWorld;
using Verse;

namespace RimMandrake.TrueWeight
{
    /// <summary>Writes the real masses and the recipes that go with them onto the defs, and takes them back. What the defs said first is kept.</summary>
    public static class RM_Masses
    {
        private class Was
        {
            public float? mass;                               // the Mass that the def states, or nothing
            public List<ThingDefCountClass> costList;
            public int costStuff;
            public CostListForDifficulty hard; public List<ThingDefCountClass> hardList; public int hardStuff;
        }
        private static readonly Dictionary<ThingDef, Was> was = new Dictionary<ThingDef, Was>();
        private static readonly Dictionary<ThingDef, float> old = new Dictionary<ThingDef, float>();
        private static readonly Dictionary<ThingDef, RM_ThingIn> inputs = new Dictionary<ThingDef, RM_ThingIn>();
        private static readonly Dictionary<ThingDef, RM_ThingIn> ofStuff = new Dictionary<ThingDef, RM_ThingIn>();
        private static readonly Dictionary<(ThingDef, ThingDef), float> builtCache = new Dictionary<(ThingDef, ThingDef), float>();
        private static readonly Dictionary<(BuildableDef, ThingDef), List<ThingDefCountClass>> costCache = new Dictionary<(BuildableDef, ThingDef), List<ThingDefCountClass>>();
        private static RM_MassKernel kernel;
        /// <summary>Above 0 while a generator of the game picks things under a limit of mass: it counts as the base game does, so nothing comes out empty.</summary>
        [ThreadStatic] public static int countingOld;
        public static int goodsChanged, builtChanged, recipesChanged;

        public static RM_MassKernel Kernel => kernel;
        public static IEnumerable<KeyValuePair<ThingDef, RM_ThingIn>> Inputs => inputs;
        public static bool TryOld(ThingDef d, out float kg) => old.TryGetValue(d, out kg);

        /// <summary>Reads every def, as the game and the designed recipes give it to us. Restore comes first.</summary>
        public static void Read()
        {
            inputs.Clear();
            kernel = new RM_MassKernel(RM_WeightDefOf.RM_MassRules.rules, RM_Designed.Names);
            foreach (ThingDef d in DefDatabase<ThingDef>.AllDefsListForReading)
            {
                if (d.category == ThingCategory.Item && !d.IsCorpse) kernel.AddGood(new RM_Good
                    { name = d.defName, mass = Now(d), hand = d.IsWeapon || d.IsApparel, cats = d.stuffProps?.categories?.Select(c => c.defName).ToList() ?? new List<string>() });
                RM_ThingKind kind = Kind(d);
                if (kind == RM_ThingKind.Other || d.HasModExtension<RM_OwnMassExt>()) continue;
                inputs[d] = new RM_ThingIn
                {
                    name = d.defName, kind = kind, thingClass = d.thingClass?.Name ?? "", cellsX = d.size.x, cellsZ = d.size.z, fill = d.fillPercent, impassable = d.passability == Traversability.Impassable,
                    comps = d.comps?.Select(c => c.compClass?.FullName ?? "").ToList() ?? new List<string>(), rockInPlace = d.building != null && d.building.isNaturalRock,
                    massToday = Now(d), massAuthored = d.statBases != null && d.statBases.StatListContains(StatDefOf.Mass) ? Now(d) : 0f, costStuff = d.costStuffCount,
                    stuffCats = d.stuffCategories?.Select(c => c.defName).ToList() ?? new List<string>(), costList = Pairs(d.costList)
                };
            }
        }
        private static float Now(ThingDef d) => d.statBases.GetStatValueFromList(StatDefOf.Mass, StatDefOf.Mass.defaultBaseValue);
        private static List<KeyValuePair<string, int>> Pairs(List<ThingDefCountClass> l) =>
            l?.Where(c => c.thingDef != null).Select(c => new KeyValuePair<string, int>(c.thingDef.defName, c.count)).ToList() ?? new List<KeyValuePair<string, int>>();

        private static RM_ThingKind Kind(ThingDef d)
        {
            if (d.category == ThingCategory.Building) return d.IsFrame || d.IsBlueprint ? RM_ThingKind.Other : RM_ThingKind.Built;
            if (d.category != ThingCategory.Item || d.IsCorpse || typeof(MinifiedThing).IsAssignableFrom(d.thingClass) || typeof(UnfinishedThing).IsAssignableFrom(d.thingClass)) return RM_ThingKind.Other;
            // a boulder lies one to a stack as a rifle does; a mod's own boulder is known by its place among the chunks
            if (d.defName.StartsWith("Chunk", StringComparison.Ordinal) || d.IsStuff || d.IsWithinCategory(ThingCategoryDefOf.Chunks)) return RM_ThingKind.Good;
            return d.IsWeapon || d.IsApparel || !d.costList.NullOrEmpty() || d.stackLimit == 1 ? RM_ThingKind.Hand : RM_ThingKind.Good;
        }

        /// <summary>Writes what the switches ask for onto the defs that Read has read.</summary>
        public static void Apply()
        {
            goodsChanged = builtChanged = recipesChanged = 0;
            foreach (KeyValuePair<ThingDef, RM_ThingIn> e in inputs)
            {
                ThingDef d = e.Key; RM_ThingIn t = e.Value;
                float kg = t.massToday;
                if (t.kind == RM_ThingKind.Good) { if (RM_WeightSettings.goods) kg = kernel.UnitMass(t.name); if (kg != t.massToday) goodsChanged++; }
                else if (t.kind == RM_ThingKind.Built && RM_WeightSettings.built)
                {
                    string stuff = kernel.DefaultStuff(t);
                    kg = kernel.BuiltMass(t, stuff);
                    if (stuff != null) ofStuff[d] = t;
                    if (kg != t.massToday) builtChanged++;
                }
                if (kg != t.massToday) { Keep(d); d.SetStatBaseValue(StatDefOf.Mass, kg); }
                float first = RM_Designed.Before(d, t.massToday);
                if (kg != first) old[d] = first;
                if (RM_WeightSettings.goods && (t.costStuff > 0 || t.costList.Count > 0)) Recipe(d, t);
            }
            Forget();
        }

        private static void Recipe(ThingDef d, RM_ThingIn t)
        {
            int stuff = kernel.StuffCount(t, kernel.BodyStuff(kernel.DefaultStuff(t)));
            List<KeyValuePair<string, int>> list = kernel.CostList(t);
            bool same = stuff == t.costStuff;
            for (int i = 0; same && i < list.Count; i++) same = list[i].Value == t.costList[i].Value;
            if (!same)
            {
                Keep(d); recipesChanged++;
                d.costStuffCount = stuff; d.costList = New(d.costList, list);
            }
            // a second recipe for a hard game keeps its own counts, by the same rule
            CostListForDifficulty h = d.costListForDifficulty;
            if (h != null)
            {
                RM_ThingIn th = new RM_ThingIn { name = t.name, kind = t.kind, thingClass = t.thingClass, comps = t.comps, cellsX = t.cellsX, cellsZ = t.cellsZ, impassable = t.impassable, fill = t.fill,
                    massToday = t.massToday, massAuthored = t.massAuthored, stuffCats = t.stuffCats, costStuff = h.costStuffCount, costList = Pairs(h.costList) };
                Keep(d);
                h.costStuffCount = kernel.StuffCount(th, kernel.BodyStuff(kernel.DefaultStuff(th))); h.costList = New(h.costList, kernel.CostList(th));
            }
            if (d.recipeMaker != null) Bench(d);
        }
        private static List<ThingDefCountClass> New(List<ThingDefCountClass> from, List<KeyValuePair<string, int>> counts)
        {
            if (from == null) return null;
            var left = counts.ToList();
            var l = new List<ThingDefCountClass>();
            foreach (ThingDefCountClass c in from)
            {
                int i = c.thingDef == null ? -1 : left.FindIndex(p => p.Key == c.thingDef.defName);
                if (i < 0) { l.Add(c); continue; }
                l.Add(new ThingDefCountClass(c.thingDef, left[i].Value) { stuff = c.stuff, color = c.color, quality = c.quality, chance = c.chance }); left.RemoveAt(i);
            }
            return l;
        }
        /// <summary>The bills that the game wrote from this recipe take its new counts: the stuff first, then the list, as it wrote them.</summary>
        internal static void Bench(ThingDef d)
        {
            foreach (string name in new[] { "Make_" + d.defName, "Make_" + d.defName + "Bulk" })
            {
                RecipeDef r = DefDatabase<RecipeDef>.GetNamedSilentFail(name);
                if (r?.products == null || r.products.Count == 0 || r.products[0].thingDef != d) continue;
                int i = 0, n = Math.Max(1, r.adjustedCount), want = (d.MadeFromStuff ? 1 : 0) + (d.CostList?.Count ?? 0);
                if (r.ingredients.Count != want) continue;          // another mod wrote this bill anew: it is left as it is
                if (d.MadeFromStuff) r.ingredients[i++].SetBaseCount(d.CostStuffCount * n);
                if (d.CostList != null) foreach (ThingDefCountClass c in d.CostList) r.ingredients[i++].SetBaseCount(c.count * n);
            }
        }

        private static void Keep(ThingDef d)
        {
            if (was.ContainsKey(d)) return;
            CostListForDifficulty h = d.costListForDifficulty;
            was[d] = new Was { mass = d.statBases != null && d.statBases.StatListContains(StatDefOf.Mass) ? Now(d) : (float?)null, costList = d.costList, costStuff = d.costStuffCount, hard = h, hardList = h?.costList, hardStuff = h?.costStuffCount ?? 0 };
        }
        public static void Restore()
        {
            foreach (KeyValuePair<ThingDef, Was> e in was)
            {
                ThingDef d = e.Key; Was w = e.Value;
                if (w.mass.HasValue) d.SetStatBaseValue(StatDefOf.Mass, w.mass.Value); else d.statBases?.RemoveAll(s => s.stat == StatDefOf.Mass);
                d.costList = w.costList; d.costStuffCount = w.costStuff;
                if (w.hard != null) { w.hard.costList = w.hardList; w.hard.costStuffCount = w.hardStuff; }
                if (d.recipeMaker != null) Bench(d);
            }
            was.Clear(); old.Clear(); ofStuff.Clear();
            Forget();
        }
        private static void Forget()
        {
            builtCache.Clear(); costCache.Clear();
            CostListCalculator.Reset();
            StatDefOf.Mass.Worker.TryClearCache(); StatDefOf.MarketValue.Worker.TryClearCache();
        }

        /// <summary>What this thing weighs of this stuff, when its stuff decides.</summary>
        public static bool TryBuilt(ThingDef d, ThingDef stuff, out float kg)
        {
            kg = 0f;
            if (!ofStuff.TryGetValue(d, out RM_ThingIn t)) return false;
            if (!builtCache.TryGetValue((d, stuff), out kg)) builtCache[(d, stuff)] = kg = kernel.BuiltMass(t, stuff.defName);
            return true;
        }
        public static int Stuff(ThingDef d, ThingDef stuff) => inputs.TryGetValue(d, out RM_ThingIn t) ? kernel.StuffCount(t, kernel.BodyStuff(stuff.defName)) : d.costStuffCount;

        /// <summary>The cost of a built thing whose count of stuff hangs on the stuff: twice as many blocks of stone in a wall. Null: the game's own sum is right.</summary>
        public static List<ThingDefCountClass> Cost(BuildableDef b, ThingDef stuff)
        {
            if (!RM_WeightSettings.goods || stuff == null || !(b is ThingDef d) || !inputs.TryGetValue(d, out RM_ThingIn t) || t.kind != RM_ThingKind.Built || t.costStuff <= 0) return null;
            if (d.costListForDifficulty != null && d.costListForDifficulty.Applies) return null;
            if (costCache.TryGetValue((b, stuff), out List<ThingDefCountClass> l)) return l;
            int n = Stuff(d, stuff);
            if (n == d.costStuffCount) return costCache[(b, stuff)] = null;
            n = Math.Max(1, UnityEngine.Mathf.RoundToInt(n / stuff.VolumePerUnit));
            l = new List<ThingDefCountClass>(); bool put = false;
            if (d.costList != null) foreach (ThingDefCountClass c in d.costList)
                if (c.thingDef == stuff) { l.Add(new ThingDefCountClass(stuff, c.count + n)); put = true; } else l.Add(c);
            if (!put) l.Add(new ThingDefCountClass(stuff, n));
            return costCache[(b, stuff)] = l;
        }

        /// <summary>What the changed counts took from, or put on, the price that the game works out of a recipe: a piece keeps its price.</summary>
        public static float PriceBack(BuildableDef b, ThingDef stuff)
        {
            if (!(b is ThingDef d) || !was.TryGetValue(d, out Was w)) return 0f;
            bool hard = w.hard != null && w.hard.Applies;
            List<ThingDefCountClass> now = d.CostList, then = hard ? w.hardList : w.costList;
            float v = 0f;
            if (then != null) foreach (ThingDefCountClass c in then) v += c.count * c.thingDef.BaseMarketValue;
            if (now != null) foreach (ThingDefCountClass c in now) v -= c.count * c.thingDef.BaseMarketValue;
            int ds = (hard ? w.hardStuff : w.costStuff) - d.CostStuffCount;
            if (ds != 0) v += ds * (stuff == null ? 2f : stuff.GetStatValueAbstract(StatDefOf.MarketValue) / stuff.VolumePerUnit);
            return v;
        }
    }
}
