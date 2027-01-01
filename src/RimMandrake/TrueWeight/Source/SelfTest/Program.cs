// Offline test of True Weight: the tables of the laws against the production kernel. Args: the mod folder. Exit 1 on a fault.
using System;
using System.Collections;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Reflection;
using System.Xml.Linq;

namespace RimMandrake.TrueWeight.SelfTest
{
    internal static class Program
    {
        private static int faults, cases;
        private static void Check(string name, bool ok, string detail = "")
        {
            cases++;
            if (ok) return;
            if (faults++ < 40) Console.WriteLine("FAIL " + name + " " + detail);
        }
        private static void Near(string name, double got, double want, double part = 0.01, double abs = 1e-4) =>
            Check(name, Math.Abs(got - want) <= part * Math.Abs(want) + abs, "got " + got.ToString("0.####") + ", want " + want.ToString("0.####"));
        private static float F(string s) => string.IsNullOrEmpty(s) ? 0f : float.Parse(s, CultureInfo.InvariantCulture);

        /// <summary>Reads a def's XML into the kernel's own classes, as the game's loader does: by field name. An element with no field is a fault.</summary>
        private static object Read(XElement e, Type t)
        {
            if (t == typeof(string)) return e.Value.Trim();
            if (t == typeof(float)) return F(e.Value);
            if (t == typeof(int)) return (int)F(e.Value);
            if (t == typeof(bool)) return bool.Parse(e.Value);
            if (t.IsGenericType)
            {
                var l = (IList)Activator.CreateInstance(t);
                foreach (XElement li in e.Elements("li")) l.Add(Read(li, t.GetGenericArguments()[0]));
                return l;
            }
            object o = Activator.CreateInstance(t);
            foreach (XElement c in e.Elements())
            {
                FieldInfo f = t.GetField(c.Name.LocalName);
                Check("field " + c.Name, f != null, "no such field on " + t.Name);
                if (f != null) f.SetValue(o, Read(c, f.FieldType));
            }
            return o;
        }
        private static List<Dictionary<string, string>> Table(string path)
        {
            string[] lines = File.ReadAllLines(path); string[] h = lines[0].Split('\t');
            return lines.Skip(1).Where(l => l.Length > 0).Select(l => { var p = l.Split('\t'); return h.Select((k, i) => (k, i)).ToDictionary(x => x.k, x => x.i < p.Length ? p[x.i] : ""); }).ToList();
        }
        private static List<string> Cut(string s) => s.Split(new[] { ';' }, StringSplitOptions.RemoveEmptyEntries).ToList();

        private static int Main(string[] a)
        {
            string mod = a[0];
            var rules = (RM_MassRules)Read(XDocument.Load(Path.Combine(mod, "Defs", "RM_MassRules.xml")).Root.Elements().First().Element("rules"), typeof(RM_MassRules));
            var law = (RM_StrengthLaw)Read(XDocument.Load(Path.Combine(mod, "Defs", "RM_StrengthLaw.xml")).Root.Elements().First().Element("law"), typeof(RM_StrengthLaw));
            void Part(string name, Action run) { int f = faults, c = cases; run(); Console.WriteLine("PART " + name + " " + (faults == f ? "PASS" : "FAIL") + " " + (cases - c - faults + f) + " of " + (cases - c)); }
            Part("masses", () => Masses(mod, rules)); Part("designed", () => Designed(mod, rules)); Part("strength", () => Strength(mod, rules, law)); Part("wagons", () => Wagons(law)); Part("room", Room);
            Console.WriteLine((faults == 0 ? "PASS " : "FAIL ") + (cases - faults) + " of " + cases + " checks");
            return faults == 0 ? 0 : 1;
        }

        private static void Masses(string mod, RM_MassRules rules)
        {
            var k = new RM_MassKernel(rules);
            List<Dictionary<string, string>> t = Table(Path.Combine(mod, "tests", "things.tsv"));
            foreach (var r in t.Where(x => x["category"] == "Item"))
                k.AddGood(new RM_Good { name = r["defName"], mass = r["massAuthored"] == "" ? 1f : F(r["massAuthored"]), cats = Cut(r["stuffCats"]), hand = r["weapon"] == "1" || r["apparel"] == "1" });
            Near("steel", k.UnitMass("Steel"), 5); Near("silver", k.UnitMass("Silver"), 0.008); Near("chemfuel", k.UnitMass("Chemfuel"), 0.8); Near("cloth", k.UnitMass("Cloth"), 0.026);
            var mends = rules.exceptions.Where(e => e.kind == "mend").ToDictionary(e => e.defName, e => e.mendedMassKg);
            int oneUnit = 0, seen = 0;
            foreach (var r in t)
            {
                string kind = r["kind"];
                float want = F(r["massAfter"]);
                if (kind == "good" || kind == "stuff" || kind == "chunk") { Near("unit " + r["defName"], k.UnitMass(r["defName"]), want); continue; }
                if (kind != "built") continue;
                RM_ThingIn i = In(r);
                if (mends.TryGetValue(r["defName"], out float m)) want = m;
                string stuff = r["stuffUsed"] != "" ? r["stuffUsed"] : k.DefaultStuff(i);
                float got = k.BuiltMass(i, stuff); seen++;
                // the table adds the chosen stuff to the same good of the list before it takes a quarter; the game keeps two counts, so a thing may hold one unit more
                float slack = i.costStuff > 0 && i.costList.Any(p => p.Key == stuff) ? k.UnitMass(stuff) + 0.01f : 0f;
                if (slack > 0f && Math.Abs(got - want) > 0.01f * want) oneUnit++;
                Near("built " + r["defName"], got, want, 0.01, slack + 1e-4);
            }
            Check("the table has built things", seen > 600, seen.ToString());
            Console.WriteLine("masses: " + t.Count + " things read, " + seen + " built, " + oneUnit + " one unit off by the two counts");
            k.AddGood(new RM_Good { name = "RM_Barrel_FreshWater", mass = 18 }); Near("a vessel keeps its own mass: FlowWorks adds what is in it", k.UnitMass("RM_Barrel_FreshWater"), 18);
            k.AddGood(new RM_Good { name = "Jade", mass = 0.5f, cats = new List<string> { "Stony" } }); Near("jade is a gem where the game files it with the stones", k.UnitMass("Jade"), 0.5);
            // the page's own examples, and a wall of each stuff
            RM_ThingIn wall = In(t.First(x => x["defName"] == "Wall")), bed = In(t.First(x => x["defName"] == "Bed")), turret = In(t.First(x => x["defName"] == "Turret_MiniTurret"));
            Near("wall of wood", k.BuiltMass(wall, "WoodLog"), 80); Near("wall of steel", k.BuiltMass(wall, "Steel"), 100); Near("wall of granite", k.BuiltMass(wall, "BlocksGranite"), 500);
            Near("wall of uranium", k.BuiltMass(wall, "Uranium"), 200); Near("gilded wall", k.BuiltMass(wall, "Gold"), 80);
            Check("a granite wall takes 40", k.StuffCount(wall, "BlocksGranite") == 40); Check("a wood wall takes 20", k.StuffCount(wall, "WoodLog") == 20);
            Near("bed of wood", k.BuiltMass(bed, "WoodLog"), 48); Near("bed of granite", k.BuiltMass(bed, "BlocksGranite"), 150); Near("a piano is mended down", k.BuiltMass(In(t.First(x => x["defName"] == "Piano")), null), 370);
            Near("mini-turret", k.BuiltMass(turret, "Steel"), 127, 0.02, 5);
            RM_ThingIn rifle = In(t.First(x => x["defName"] == "Gun_AssaultRifle"));
            Check("a rifle takes 2 steel", k.CostList(rifle).First(p => p.Key == "Steel").Value == 2); Check("and its components", k.CostList(rifle).First(p => p.Key == "ComponentIndustrial").Value == 7);
            RM_ThingIn plate = In(t.First(x => x["defName"] == "Apparel_PlateArmor"));
            Check("plate armour takes 6 steel", k.StuffCount(plate, "Steel") == 6, k.StuffCount(plate, "Steel").ToString());
        }

        /// <summary>The things designed from their size: recipe and mass of the shipped rows, through the rules, against the designer's table.</summary>
        private static void Designed(string mod, RM_MassRules rules)
        {
            var rows = (List<RM_DesignedRow>)Read(XDocument.Load(Path.Combine(mod, "Defs", "RM_DesignedRecipes.xml")).Root.Elements().First().Element("rows"), typeof(List<RM_DesignedRow>));
            List<Dictionary<string, string>> t = Table(Path.Combine(mod, "tests", "designed.tsv"));
            RM_MassKernel Kernel(IEnumerable<string> names)
            {
                var k = new RM_MassKernel(rules, names);
                foreach (var r in t.Where(x => x["kind"] == "good"))
                {   // the table has the mass of a unit after rule 1, so the rule must not run again; whether it is heavy still matters to rule 3
                    var g = new RM_Good { name = r["defName"], cats = Cut(r["stuffCats"]) }; k.AddGood(g);
                    g.mass = F(r["massAfter"]) / (g.heavy ? rules.timesTen : 1f);
                }
                return k;
            }
            RM_MassKernel on = Kernel(rows.Where(r => !r.good).Select(r => r.defName)), bare = Kernel(null);
            var byName = rows.ToDictionary(r => r.defName);
            Check("as many rows as things", rows.Count(r => !r.good) == t.Count(r => r["kind"] == "built") && rows.Count(r => !r.good) == 231, rows.Count.ToString());
            int halves = 0;
            foreach (var x in t.Where(r => r["kind"] == "built"))
            {
                string n = x["defName"]; RM_DesignedRow r = byName[n];
                RM_ThingIn Thing() => new RM_ThingIn { name = n, kind = RM_ThingKind.Built, cellsX = (int)F(x["cellsX"]), cellsZ = (int)F(x["cellsZ"]), massToday = F(x["massAuthored"]), massAuthored = F(x["massAuthored"]),
                    stuffCats = Cut(x["stuff"]), costStuff = (int)F(x["costStuff"]), costList = Cut(x["costList"]).Select(p => p.Split(':')).Select(p => new KeyValuePair<string, int>(p[0], (int)F(p[1]))).ToList() };
                RM_ThingIn i = Thing();
                if (r.recipe) { i.costStuff = r.stuff; i.costList = r.cost.Select(c => new KeyValuePair<string, int>(c.good, c.count)).ToList(); }
                i.massAuthored = i.massToday = r.massKg;
                string stuff = on.DefaultStuff(i);
                Check("usual stuff of " + n, (stuff ?? "") == x["stuffUsed"], stuff + ", want " + x["stuffUsed"]);
                Near("designed " + n, on.BuiltMass(i, stuff), F(x["massAfter"]), 0.01, 0.011); Near("usual mass of " + n, r.usualKg, F(x["massAfter"]), 0.001, 0.011);
                Check("stuff of " + n, on.StuffCount(i, stuff) == (int)F(x["stuffAfter"]), on.StuffCount(i, stuff).ToString());
                Check("list of " + n, string.Join(";", on.CostList(i).Select(p => p.Key + ":" + p.Value)) == x["costAfter"], string.Join(";", on.CostList(i).Select(p => p.Key + ":" + p.Value)));
                if (Math.Abs(bare.BuiltMass(i, stuff) - F(x["massAfter"])) > 0.05 * F(x["massAfter"])) halves++;
            }
            Check("a new recipe without its word to the rules makes a wrong mass", halves > 20, halves.ToString());
            Check("the great pyramid is a shell of 27,000 blocks", byName["AM_GreatPyramid"].stuff == 27000 && byName["AM_GreatPyramid"].cost.Count == 0); Near("and weighs", byName["AM_GreatPyramid"].usualKg, 337500);
            RM_DesignedRow third = rows.First(r => r.recipe && r.cost.Count > 1); string last = third.cost.Last().good;
            Check("a recipe is used where its goods are", third.Fits(g => true, true)); Check("and left alone where one is missing", !third.Fits(g => g != last, true));
            Check("a count of stuff needs a thing that takes stuff", !byName["AM_GreatPyramid"].Fits(g => true, false)); Check("a row with no recipe asks nothing", rows.First(r => !r.recipe).Fits(g => false, false));
            var plain = new RM_MassKernel(rules);                // rule 1 leaves the three goods at the mass that the design gives them
            foreach (RM_DesignedRow r in rows.Where(r => r.good)) { plain.AddGood(new RM_Good { name = r.defName, mass = r.massKg }); Near("unit " + r.defName, plain.UnitMass(r.defName), r.massKg); }
            // a designed thing with no recipe, with "Sandbag" in its name, or with a floor under statedMinKg keeps its design
            RM_MassKernel special = Kernel(new[] { "Designed_Wreck", "Designed_SandbagBarrier", "Designed_LightRug" });
            Near("designed no-recipe wreck keeps its designed mass", special.BuiltMass(new RM_ThingIn { name = "Designed_Wreck", kind = RM_ThingKind.Built, cellsX = 4, cellsZ = 2, impassable = true, fill = 1f, massToday = 1500f, massAuthored = 1500f }, null), 1500);
            Near("designed sandbag barrier keeps its designed mass", special.BuiltMass(new RM_ThingIn { name = "Designed_SandbagBarrier", kind = RM_ThingKind.Built, cellsX = 1, cellsZ = 1, costList = new List<KeyValuePair<string, int>> { new KeyValuePair<string, int>("Cloth", 20) }, massToday = 50f, massAuthored = 50f }, null), 50);
            Near("designed light rug keeps its floor below statedMinKg", special.BuiltMass(new RM_ThingIn { name = "Designed_LightRug", kind = RM_ThingKind.Built, cellsX = 1, cellsZ = 1, costList = new List<KeyValuePair<string, int>> { new KeyValuePair<string, int>("Cloth", 20) }, massToday = 4f, massAuthored = 4f }, null), 4);
            // bench bills whose designed recipe adds, removes, swaps or reorders goods rebuild ingredients and filters
            string Goods(RM_BillPlan p) => p == null ? "null" : string.Join(";", p.goods.Select(g => g.good + ":" + g.count));
            RM_BillPlan added = byName["Armchair"].PlanBill(true, 110, new string[0], 1, 1);
            Check("bench bill adding Steel to Armchair rebuilds ingredients", added != null && added.hasStuff && added.reuseStuffFilter && added.stuffCount == 110 && Goods(added) == "Steel:5" && added.disallow.Count == 0, Goods(added));
            RM_BillPlan removed = byName["AM_Pyramid"].PlanBill(true, 50, new[] { "Steel" }, 2, 1);
            Check("bench bill removing Steel from a pyramid drops Steel", removed != null && removed.hasStuff && removed.stuffCount == 1800 && Goods(removed) == "" && string.Join(";", removed.disallow) == "Steel", Goods(removed));
            RM_BillPlan swapped = new RM_DesignedRow { recipe = true, cost = new List<RM_DesignedCost> { new RM_DesignedCost { good = "WoodLog", count = 20 } } }.PlanBill(false, 0, new[] { "Steel" }, 1, 1);
            Check("bench bill swapping Steel for WoodLog updates filter and disallows Steel", swapped != null && !swapped.hasStuff && Goods(swapped) == "WoodLog:20" && string.Join(";", swapped.disallow) == "Steel", Goods(swapped));
            RM_BillPlan reordered = byName["VFES_Complex_Hmg"].PlanBill(true, 5, new[] { "ComponentIndustrial", "Steel" }, 3, 2);
            Check("bench bill reordering goods keeps each count on its own good (bulk x2)", reordered != null && reordered.stuffCount == 10 && Goods(reordered) == "Steel:40;ComponentIndustrial:12" && reordered.disallow.Count == 0, Goods(reordered));
            Check("bench bill rewritten by another mod is left alone", byName["Armchair"].PlanBill(true, 110, new string[0], 3, 1) == null);
            RM_BillPlan dropStuff = new RM_DesignedRow { recipe = true, stuff = 0, cost = new List<RM_DesignedCost> { new RM_DesignedCost { good = "Steel", count = 20 } } }.PlanBill(true, 50, new string[0], 1, 1);
            Check("bench bill removing stuff from a stuffable thing drops old stuff filter", dropStuff != null && !dropStuff.hasStuff && dropStuff.dropOldStuff && Goods(dropStuff) == "Steel:20", Goods(dropStuff));
            Console.WriteLine("designed: " + rows.Count + " rows, " + rows.Count(r => r.recipe) + " recipes, " + halves + " would weigh wrong by the plain rules");
        }

        private static RM_ThingIn In(Dictionary<string, string> r) => new RM_ThingIn
        {
            name = r["defName"], thingClass = r["thingClass"], comps = Cut(r["comps"]), cellsX = (int)F(r["cellsX"]), cellsZ = (int)F(r["cellsZ"]), fill = F(r["fill"]),
            impassable = r["passability"] == "Impassable", rockInPlace = r["naturalRock"] == "1", massAuthored = F(r["massAuthored"]), massToday = r["massAuthored"] == "" ? 1f : F(r["massAuthored"]),
            costList = Cut(r["costList"]).Select(p => p.Split(':')).Select(p => new KeyValuePair<string, int>(p[0], (int)F(p[1]))).ToList(), costStuff = (int)F(r["costStuff"]), stuffCats = Cut(r["stuff"]),
            kind = r["kind"] == "built" ? RM_ThingKind.Built : RM_ThingKind.Hand
        };

        private static void Strength(string mod, RM_MassRules rules, RM_StrengthLaw law)
        {
            Near("human", RM_StrengthKernel.BodyMass(rules, "people", 1, 1), 60); Near("jawa", RM_StrengthKernel.BodyMass(rules, "people", 1, 0.65f), 34.27);
            Near("muffalo", RM_StrengthKernel.BodyMass(rules, "terrestrial", 1, 2.4f), 829.4); Near("lancer", RM_StrengthKernel.BodyMass(rules, "droid", 1, 1), 90);
            Near("a flier is half", RM_StrengthKernel.BodyMass(rules, "flier", 0.5f, 2), 240); Near("a gas bag", RM_StrengthKernel.BodyMass(rules, "floater", 0.1f, 2), 48);
            var own = new Dictionary<string, float>();
            foreach (XElement g in XDocument.Load(Path.Combine(mod, "Defs", "RM_CreatureBodies.xml")).Root.Elements().First().Element("groups").Elements("li"))
                if (g.Element("pack") != null) foreach (XElement c in g.Element("creatures").Elements()) own[c.Value] = F(g.Element("pack").Value);
            var kinds = new Dictionary<string, (string kind, float density)>();
            foreach (XElement g in XDocument.Load(Path.Combine(mod, "Defs", "RM_CreatureBodies.xml")).Root.Elements().First().Element("groups").Elements("li"))
                foreach (XElement c in g.Element("creatures").Elements()) kinds[c.Value] = (g.Element("kind").Value, F(g.Element("density").Value));
            int n = 0, bodies = 0;
            foreach (var r in Table(Path.Combine(mod, "tests", "strength.tsv")))
            {
                RM_Build b = law.builds.FirstOrDefault(x => x.name == r["build"]);
                Check("build " + r["build"], b != null); if (b == null) continue;
                float m = F(r["mass"]); n++;
                if (r["bodyMass"] != "" && kinds.TryGetValue(r["defName"], out var body))
                {
                    bodies++; float s = F(r["bodySize"]);
                    Near("body of " + r["defName"], RM_StrengthKernel.BodyMass(rules, body.kind, body.density, s), F(r["bodyMass"]), 0.01, 0.01);
                }
                Near("pull " + r["defName"], RM_StrengthKernel.PullDay(law, b, m), F(r["pullDay"]), 0.011, 0.001);
                float pack = r["build"] == "people" ? law.peoplePackPerSize * F(r["size"]) : RM_StrengthKernel.PackDay(law, b, m, r["packAnimal"] == "1", own.TryGetValue(r["defName"], out float o) ? o : -1f);
                Near("pack " + r["defName"], pack, F(r["packDay"]), 0.011, 0.001);
            }
            Check("the strength table was read", n > 1000, n.ToString()); Check("bodies were weighed", bodies > 500, bodies.ToString());
            Console.WriteLine("strength: " + n + " creatures");
        }

        private static void Wagons(RM_StrengthLaw law)
        {
            RM_Build h = law.builds.First(x => x.name == "hooves");
            float pull = RM_StrengthKernel.PullDay(law, h, 829.44f), pack = RM_StrengthKernel.PackDay(law, h, 829.44f, true);
            Near("one horse on a road", pull / 0.085f, 1224, 0.01);
            float Load(int beasts, params (float hold, float tare)[] w)
            {
                var bs = Enumerable.Range(0, beasts).Select(i => new RM_Beast { id = i, pull = pull, pack = pack }).ToList();
                var ws = w.Select((x, i) => new RM_Wagon { id = i, hold = x.hold, tare = x.tare }).ToList();
                float all = RM_StrengthKernel.Hitch(bs, ws, 0.085f);
                foreach (RM_Wagon x in ws) Check("no wagon over its hold", x.gross <= x.hold + x.tare + 0.01f);
                Check("each beast does one thing", bs.Count(b => b.wagon >= 0) == ws.Sum(x => x.team));
                return all - w.Sum(x => x.tare);                    // what the wagons weigh stands in the window's usage
            }
            var large = (6000f, 1500f); var light = (1500f, 300f);
            Near("1 beast leaves the large wagon", Load(1, large), pack - 1500, 0.001);
            Near("2 beasts, large", Load(2, large), 2 * pull / 0.085f - 1500, 0.001);
            Near("4 beasts, large", Load(4, large), 4 * pull / 0.085f - 1500, 0.001);
            Near("8 beasts fill the large one, one is free", Load(8, large), 6000 + pack, 0.001);
            Near("1 beast, light", Load(1, light), pull / 0.085f - 300, 0.001);
            Near("3 beasts, light: two fill it", Load(3, light), 1500 + pack, 0.001);
            Near("no wagon", Load(3), 3 * pack, 0.001);
            Near("no beast", Load(0, large), -1500, 0.001);
            Near("5 beasts, large and light: all on large, light waits", Load(5, large, light), 5 * pull / 0.085f - 1500 - 300, 0.001);
            Near("8 beasts, large and light: seven fill large, one pulls light", Load(8, large, light), 6000 + pull / 0.085f - 300, 0.001);
            Near("10 beasts fill both wagons, one is free", Load(10, large, light), 6000 + 1500 + pack, 0.001);
            Check("a full large wagon needs 4 to 8 beasts", Load(6, large) < 6000 && Load(7, large) >= 6000);
            Near("a full team on sand", RM_StrengthKernel.Slower(7500, 7 * pull, 1f, 0.25f), 7500 * 0.25 / (7 * pull), 0.001);
            Near("half a load on a road", RM_StrengthKernel.Slower(7500, 7 * pull, 0.5f, 0.085f), 1, 0.001); Near("no wheels", RM_StrengthKernel.Slower(0, 0, 1f, 0.25f), 1, 0.001);
        }

        private static void Room()
        {
            Near("a stack is a place", RM_RoomKernel.Places(150, 75, 0, 0, false), 2); Near("a crate keeps its floor", RM_RoomKernel.Places(1, 1, 6, 0, false), 6);
            Near("a muffalo", RM_RoomKernel.Places(1, 1, 0, 2.4f, false), 2.4); Near("ten rifles", RM_RoomKernel.Places(10, 1, 0, 0, true), 1);
        }
    }
}
