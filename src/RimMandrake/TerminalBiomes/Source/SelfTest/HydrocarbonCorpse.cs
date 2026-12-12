// deliberately NOT in this pure-kernel csproj: this standalone test needs Harmony and game assemblies.
using System;
using System.Collections.Generic;
using HarmonyLib;
using RimWorld;
using Verse;
using RimMandrake.TerminalBiomes;

internal static class CorpseTest
{
    public static int Main()
    {
        var eater = new RaceProperties { foodType = FoodTypeFlags.Corpse };
        var source = new ThingDef
        {
            race = new RaceProperties(),
            modExtensions = new List<DefModExtension> { new RM_HydrocarbonLife() }
        };
        var corpse = new ThingDef
        {
            thingClass = typeof(Corpse),
            ingestible = new IngestibleProperties
            {
                sourceDef = source,
                foodType = FoodTypeFlags.Corpse,
                preferability = FoodPreferability.DesperateOnly
            }
        };
        if (!eater.CanEverEat(corpse))
        {
            Console.Error.WriteLine("FAIL fixture is already inedible before the hydrocarbon patch.");
            return 1;
        }

        new Harmony("rimmandrake.test.hydrocarbon-corpse")
            .CreateClassProcessor(typeof(RM_Patch_HydrocarbonInedible)).Patch();
        if (eater.CanEverEat(corpse))
        {
            Console.Error.WriteLine("FAIL a non-hydrocarbon eater can eat a corpse from a hydrocarbon race.");
            return 1;
        }
        Console.WriteLine("PASS hydrocarbon corpse refused by CanEverEat");
        return 0;
    }
}
