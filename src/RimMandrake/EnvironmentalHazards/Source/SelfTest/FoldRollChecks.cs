// Properties of ../RM_FoldRollKernel.cs, the hidden roll of the biome engine (plan: design/specs/2026-12-30-marks-and-landforms,
// section FOLD). Family "fold". Each check states one promise: the same seed and tile give the same finds; the share of the tiles is
// the stated one; one find's roll does not depend on the other finds; a tile's own features win; a marked tile takes only a find that
// says it may stand beside a mark; a plain shape is replaced only when the find names it and no mark stands on the tile; a mutator
// whose Mod Setting is off is no kind of a find; a second
// visit starts from the tile as it was before the first.
using System;
using System.Collections.Generic;
using System.Linq;

namespace RimMandrake.EnvironmentalHazards.SelfTest
{
    internal static class FoldRollChecks
    {
        public static int Cases;
        private static bool ok;

        private static void Check(bool good, string what)
        {
            Cases++;
            if (good) return;
            ok = false;
            Console.WriteLine("FAIL fold " + what);
        }

        private static RM_FoldFeature F(string name, string cats = "", string over = "", int priority = 0, string adds = "", string prevents = "")
        {
            return new RM_FoldFeature { name = name, categories = S(cats), overrideCategories = S(over), priority = priority, adds = S(adds), prevents = S(prevents) };
        }

        private static List<string> S(string s)
        {
            return s.Split(new[] { ',' }, StringSplitOptions.RemoveEmptyEntries).ToList();
        }

        private static RM_FoldFind Find(string name, float chance, params RM_FoldFeature[] kinds)
        {
            var f = new RM_FoldFind { name = name, chance = chance };
            foreach (RM_FoldFeature k in kinds) f.kinds.Add(new RM_FoldKind { feature = k, weight = 1f, groundOk = true });
            return f;
        }

        private static List<RM_FoldPick> Roll(int seed, int tile, List<RM_FoldFeature> own, bool marked, params RM_FoldFind[] finds)
        {
            return RM_FoldRollKernel.Roll(seed, tile, 0, finds.ToList(), own ?? new List<RM_FoldFeature>(), marked);
        }

        private static string Show(List<RM_FoldPick> picks)
        {
            return string.Join(";", picks.Select(p => p.find.name + "=" + p.kind.feature.name + "-" + string.Join("+", p.replaced)));
        }

        public static bool Run(string only)
        {
            if (only != null && only != "fold") return true;
            ok = true;
            RM_FoldFind wet = Find("wet", 0.5f, F("Pond", "Groundwater"), F("Lake", "Lake"));
            RM_FoldFind broken = Find("broken", 1f / 11f, F("Canyon", "Mountain", "BaseCaves", 5), F("Ridge", "Mountain", "BaseCaves", 5));
            RM_FoldFind caves = Find("caves", 0.05f, F("Caves", "Caves,BaseCaves"));

            // the same seed and tile: the same finds; another seed: another planet
            int moved = 0;
            for (int t = 0; t < 2000; t++)
            {
                string a = Show(Roll(77, t, null, false, wet, broken, caves));
                Check(a == Show(Roll(77, t, null, false, wet, broken, caves)), "same tile twice differs at " + t);
                if (a != Show(Roll(78, t, null, false, wet, broken, caves))) moved++;
            }
            Check(moved > 600, "another world seed moves the finds (moved " + moved + " of 2000)");

            // neighbouring tiles and seeds are independent; the share is the stated one (5 sigma)
            const int N = 40000;
            foreach (RM_FoldFind f in new[] { wet, broken, caves, Find("all", 1f, F("Dunes")), Find("none", 0f, F("X")) })
            {
                int hits = 0, pairs = 0;
                bool last = false;
                for (int t = 0; t < N; t++)
                {
                    bool hit = Roll(-1234567, t, null, false, f).Count == 1;
                    if (hit) hits++;
                    if (hit && last) pairs++;
                    last = hit;
                }
                double p = f.chance, tol = 5 * Math.Sqrt(N * p * (1 - p)), pp = p * p;
                Check(Math.Abs(hits - N * p) <= tol, f.name + " share " + hits + " of " + N + ", stated " + p);
                Check(Math.Abs(pairs - N * pp) <= 8 * Math.Sqrt(N * pp * (1 - pp)) + 1, f.name + " neighbours go together: " + pairs);
            }

            // two finds of one biome roll apart from each other, and a find added before keeps the rolls of the others
            int both = 0;
            RM_FoldFind other = Find("other", 0.5f, F("Herd", "AnimalLife"));
            for (int t = 0; t < N; t++)
            {
                List<RM_FoldPick> two = Roll(5, t, null, false, wet, other);
                if (two.Count == 2) both++;
                Check(Show(two.Where(p => p.find == wet).ToList()) == Show(Roll(5, t, null, false, other, wet).Where(p => p.find == wet).ToList()),
                    "a find rolled otherwise because another find stands before it, tile " + t);
            }
            Check(Math.Abs(both - N * 0.25) < 5 * Math.Sqrt(N * 0.25 * 0.75), "two finds are not independent: " + both);

            // the kinds of a find follow their weights
            RM_FoldFind weighted = Find("weighted", 1f, F("A"), F("B"));
            weighted.kinds[0].weight = 3f;
            int na = Enumerable.Range(0, N).Count(t => Roll(9, t, null, false, weighted)[0].kind.feature.name == "A");
            Check(Math.Abs(na - N * 0.75) < 5 * Math.Sqrt(N * 0.75 * 0.25), "weights 3 to 1 gave " + na + " of " + N);

            // and they follow them on a rare find too: the draw of the kind is not the draw of the chance
            weighted.chance = 0.1f;
            List<RM_FoldPick> rare = Enumerable.Range(0, N).SelectMany(t => Roll(9, t, null, false, weighted)).ToList();
            na = rare.Count(p => p.kind.feature.name == "A");
            Check(Math.Abs(na - rare.Count * 0.75) < 5 * Math.Sqrt(rare.Count * 0.75 * 0.25), "weights 3 to 1 on a rare find gave " + na + " of " + rare.Count);

            // ground: a kind off its ground is never taken, and the other kind takes its place at the full stated share
            RM_FoldFind ground = Find("ground", 1f, F("Wrong"), F("Right"));
            ground.kinds[0].groundOk = false;
            Check(Enumerable.Range(0, 500).All(t => Roll(9, t, null, false, ground)[0].kind.feature.name == "Right"), "a kind off its ground was taken");
            ground.kinds[1].groundOk = false;
            Check(Enumerable.Range(0, 500).All(t => Roll(9, t, null, false, ground).Count == 0), "a find with no ground was taken");

            // clashes with the tile's own features: category, override both ways, a gen step taken away both ways, the same feature, notWith
            RM_FoldFeature lodeWork = F("Site", "", "", 0, "Wreck");
            foreach (var c in new[]
            {
                new { a = F("Marsh", "Groundwater"), own = F("Oasis", "Lake,Groundwater", "", 1), clash = true },
                new { a = F("Big", "Lake", "", 9), own = F("Pool", "Lake"), clash = true },
                new { a = F("Ridge", "Mountain", "BaseCaves", 5), own = F("Caves", "Caves,BaseCaves"), clash = true },
                new { a = F("Caves", "Caves,BaseCaves"), own = F("Ridge", "Mountain", "BaseCaves", 5), clash = true },
                new { a = F("Dunes", "", "", 0, "", "Wreck"), own = lodeWork, clash = true },
                new { a = lodeWork, own = F("Dunes", "", "", 0, "", "Wreck"), clash = true },
                new { a = F("Same"), own = F("Same"), clash = true },
                new { a = F("Pond", "Groundwater"), own = F("River", "River"), clash = false },
            })
            {
                RM_FoldFind f = Find("x", 1f, c.a);
                Check((Roll(1, 1, new List<RM_FoldFeature> { c.own }, false, f).Count == 0) == c.clash, c.a.name + " on a tile of " + c.own.name);
                RM_FoldFind first = Find("first", 1f, c.own);
                Check((Roll(1, 1, null, false, first, f).Count == 1) == c.clash, c.a.name + " beside the folded find " + c.own.name);
            }
            RM_FoldFind noOre = Find("noOre", 1f, F("NoOre"));
            noOre.notWith.Add("RichOre");
            Check(Roll(1, 1, new List<RM_FoldFeature> { F("RichOre") }, false, noOre).Count == 0, "notWith is not read against the tile");
            Check(Roll(1, 1, null, false, Find("rich", 1f, F("RichOre")), noOre).Count == 1, "notWith is not read against another folded find");
            Check(Show(Roll(1, 1, null, false, noOre, Find("rich", 1f, F("RichOre")))) == "noOre=NoOre-", "a later find was laid beside one whose notWith names it");

            // a called-out mark: no find, unless the find may stand beside a mark; then the clashes still hold and nothing is replaced
            RM_FoldFind besides = Find("beside", 1f, F("Herd", "AnimalLife"));
            Check(Roll(1, 1, null, true, besides).Count == 0, "a marked tile took a find that does not say besideAMark");
            besides.besideAMark = true;
            Check(Roll(1, 1, null, true, besides).Count == 1, "a marked tile refused a find that says besideAMark");
            Check(Roll(1, 1, new List<RM_FoldFeature> { F("Few", "AnimalLife") }, true, besides).Count == 0, "besideAMark overrode a clash");

            // the live census: a marked tile is a tile that a besideAMark find can take, and only another find is wrong there
            RM_FoldFind near = Find("near", 1f, F("Herd"));
            near.besideAMark = true;
            RM_FoldFind far = Find("far", 1f, F("Pond"));
            var census = new RM_FoldCensus();
            List<RM_FoldPick> onMark = Roll(1, 1, null, true, near, far);
            census.Add(true, onMark, new[] { "near", "far" }, n => onMark.Any(p => p.find.name == n));
            Check(census.Able("near") == 1 && census.Able("far") == 0, "the census: a marked tile can take " + census.Able("near") + " near and " + census.Able("far") + " far");
            Check(census.onMarked == 0, "the census counts a besideAMark find on a marked tile as wrong");
            census.Add(true, Roll(1, 2, null, false, far), new[] { "near", "far" }, n => false);
            Check(census.onMarked == 1 && census.marked == 2 && census.land == 2, "the census does not count another find on a marked tile");

            // a plain shape gives way only to a find that names it
            RM_FoldFeature river = F("River", "River");
            RM_FoldFind flood = Find("flood", 1f, F("Flood", "River", "", 2));
            Check(Roll(1, 1, new List<RM_FoldFeature> { river }, false, flood).Count == 0, "a find took the river's place without naming it");
            flood.replaces.Add("River");
            flood.besideAMark = true;
            List<RM_FoldPick> f1 = Roll(1, 1, new List<RM_FoldFeature> { river }, false, flood);
            Check(f1.Count == 1 && f1[0].replaced.SequenceEqual(new[] { "River" }), "a named plain shape did not give way");
            Check(Roll(1, 1, new List<RM_FoldFeature> { river }, true, flood).Count == 0, "a shape gave way on a marked tile");
            Check(Roll(1, 1, null, false, Find("first", 1f, river), flood).Count == 1, "a folded find gave way to a later find");
            Check(Roll(1, 1, new List<RM_FoldFeature> { F("River", "River", "", 7) }, false, flood).Count == 0, "a shape of higher priority gave way (the game logs an error there)");
            RM_FoldFeature[] twoOwn = { river, F("Delta", "River") };
            Check(Roll(1, 1, twoOwn.ToList(), false, flood).Count == 0, "one of two clashes is named and the find was still taken");

            // a Mod Setting takes a mutator's effect away: a switch that is off, or a number at the value where it does nothing
            Check(RM_FoldRollKernel.TakesAway(false, null) && !RM_FoldRollKernel.TakesAway(true, null), "a switch reads the wrong way");
            Check(RM_FoldRollKernel.TakesAway(0, null) && RM_FoldRollKernel.TakesAway(0f, null) && !RM_FoldRollKernel.TakesAway(12, null)
                && !RM_FoldRollKernel.TakesAway(0.05f, null), "a number of 0 is not off, or another number is");
            Check(RM_FoldRollKernel.TakesAway(1f, "1") && !RM_FoldRollKernel.TakesAway(1.5f, "1") && !RM_FoldRollKernel.TakesAway(0f, "1"),
                "a number with a named value reads another value as off");

            // the second visit: the tile as it was before the first
            var before = new List<string> { "River", "Caves" };
            Check(RM_FoldRollKernel.OwnBefore(new List<string> { "Caves", "Flood" }, before, new List<string> { "Flood" }, new List<string> { "River" })
                .SequenceEqual(before), "an untouched tile is not put back whole");
            Check(RM_FoldRollKernel.OwnBefore(new List<string> { "Oasis", "Flood" }, before, new List<string> { "Flood" }, new List<string> { "River" })
                .SequenceEqual(new[] { "Oasis" }), "a tile that somebody repainted did not keep its new features");
            Console.WriteLine("  fold: " + Cases + " cases " + (ok ? "ok" : "FAIL"));
            return ok;
        }
    }
}
