// Offline regression: exercise the production postfix with RimWorld's product sequence
// represented by ordinary meat and leather plus the shipped race-wide shell yield.
using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Reflection;
using System.Runtime.CompilerServices;
using System.Xml.Linq;
using Verse;

namespace RimMandrake.SleepingIce.SelfTest
{
    internal static class TelluroxButcheryTest
    {
        internal static bool Run()
        {
            var patch = typeof(TelluroxButcheryTest).Assembly.GetType("RimMandrake.SleepingIce.RM_TelluroxButchery");
            if (patch != null)
                RuntimeHelpers.RunClassConstructor(patch.TypeHandle);

            var race = XDocument.Load(Path.Combine(AppContext.BaseDirectory, "RM_Tellurox.xml"))
                .Root.Elements("ThingDef").Single(def => (string)def.Element("defName") == "RM_TelluroxRace");
            var stages = race.Element("race").Element("lifeStageAges").Elements("li");
            var ordinary = new[] { new Thing("meat", 18), new Thing("leather", 12) };
            var products = ordinary.Concat(race.Element("butcherProducts").Elements()
                .Select(product => new Thing(product.Name.LocalName, (int)product))).ToArray();
            bool passed = true;
            foreach (var (age, expectedShells) in new[] { (0.1m, 0), (0.3m, 0), (0.4m, 6), (2m, 6) })
            {
                string stage = (string)stages.Last(entry => (decimal)entry.Element("minAge") <= age).Element("def");
                var output = new Pawn("RM_TelluroxRace", stage).ButcherProducts(products).ToArray();
                int shells = output.Where(t => t.def.defName == "RM_TelluroxShell").Sum(t => t.stackCount);
                if (shells != expectedShells ||
                    !output.Where(t => t.def.defName != "RM_TelluroxShell").SequenceEqual(ordinary))
                {
                    Console.Error.WriteLine($"FAIL Tellurox butchery at age {age} ({stage}): expected {expectedShells} shell plates and unchanged meat/leather, got {shells} shell plates.");
                    passed = false;
                }
            }
            if (!new Pawn("OtherRace", "AnimalJuvenile").ButcherProducts(products).SequenceEqual(products))
            {
                Console.Error.WriteLine("FAIL Tellurox butchery changed another race's products.");
                passed = false;
            }
            if (passed) Console.WriteLine("PASS Tellurox butchery");
            return passed;
        }
    }
}

// Only the API used by the production postfix. Hook installation and execution are
// stand-ins for Harmony so the same test runs against the pre-fix source.
namespace Verse
{
    internal sealed class StaticConstructorOnStartupAttribute : Attribute { }
    internal sealed record Def(string defName);
    internal sealed record AgeTracker(Def CurLifeStage);
    internal sealed class Thing
    {
        internal readonly Def def;
        internal readonly int stackCount;
        internal Thing(string name, int count) => (def, stackCount) = (new Def(name), count);
    }

    internal sealed class Pawn
    {
        internal delegate void Postfix(Pawn pawn, ref IEnumerable<Thing> products);
        internal static Postfix AfterButcherProducts;
        internal readonly Def def;
        internal readonly AgeTracker ageTracker;

        internal Pawn(string race, string stage) => (def, ageTracker) = (new Def(race), new AgeTracker(new Def(stage)));

        public IEnumerable<Thing> ButcherProducts(IEnumerable<Thing> products)
        {
            AfterButcherProducts?.Invoke(this, ref products);
            return products;
        }
    }
}

namespace HarmonyLib
{
    internal sealed class HarmonyMethod(Type type, string name)
    {
        internal readonly MethodInfo Method = type.GetMethod(name);
    }

    internal static class AccessTools
    {
        internal static MethodInfo Method(Type type, string name) => type.GetMethod(name);
    }

    internal sealed class Harmony
    {
        internal Harmony(string id) { }

        internal void Patch(MethodInfo original, HarmonyMethod postfix)
        {
            if (original != typeof(Pawn).GetMethod(nameof(Pawn.ButcherProducts)))
                throw new InvalidOperationException("Expected the pawn butchery entry point.");
            Pawn.AfterButcherProducts = postfix.Method.CreateDelegate<Pawn.Postfix>();
        }
    }
}
