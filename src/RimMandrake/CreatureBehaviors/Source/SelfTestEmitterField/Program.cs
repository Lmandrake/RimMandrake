// Usage: <exe>            the game as it is: no emitter exists
//        <exe> emitter    a test emitter exists (its def is read once per process, so each world is its own run)
using System;
using RimWorld;
using Verse;

namespace RimMandrake.CreatureBehaviors.EmitterFieldSelfTest
{
    // A stand-in emitter: it covers what lies at most 5 cells away, and only while it is on.
    public class TestEmitter : ThingComp, RM_IEmitterField
    {
        public bool on = true;
        public bool FieldCovers(Thing thing) => on && Math.Abs(thing.x - parent.x) <= 5;
    }

    public static class Program
    {
        private static int fails, cases;

        private static void Check(string name, bool ok)
        {
            cases++;
            if (!ok) fails++;
            Console.WriteLine((ok ? "PASS " : "FAIL ") + name);
        }

        private static ThingWithComps Hull(Map map, int x)
        {
            var hull = new ThingWithComps { def = new ThingDef(), Map = map, HitPoints = 10, MaxHitPoints = 480, x = x };
            hull.AllComps.Add(new RM_CompSelfhealInEmitterField
                { parent = hull, props = new CompProperties_SelfhealHitpoints { ticksPerHeal = 500 } });
            map?.listerThings.all.Add(hull);
            return hull;
        }

        // A tenth of a day on each of the three tickers -> the hit points gained.
        private static int Healed(ThingWithComps hull)
        {
            int before = hull.HitPoints;
            for (int i = 0; i < 24; i++) hull.AllComps[0].CompTickRare();
            for (int i = 0; i < 3; i++) hull.AllComps[0].CompTickLong();
            for (int i = 0; i < 6000; i++) hull.AllComps[0].CompTickInterval(1);
            return hull.HitPoints - before;
        }

        public static int Main(string[] args)
        {
            var map = new Map();
            DefDatabase<ThingDef>.AllDefsListForReading.Add(new ThingDef { defName = "Wall" });
            if (args.Length == 0)
            {
                ThingWithComps hull = Hull(map, 0);
                Check("no emitter in the game: the answer is no", !RM_EmitterField.Covers(hull));
                Check("no emitter in the game: the hull gains no hit point", Healed(hull) == 0);
            }
            else
            {
                var def = new ThingDef { defName = "TestEmitter" };
                def.comps.Add(new CompProperties());
                def.comps.Add(new CompProperties { compClass = typeof(TestEmitter) });
                DefDatabase<ThingDef>.AllDefsListForReading.Add(def);
                var emitter = new ThingWithComps { def = def, Map = map };
                var field = new TestEmitter { parent = emitter };
                emitter.AllComps.Add(new ThingComp());
                emitter.AllComps.Add(field);
                map.listerThings.all.Add(emitter);

                var emitter2 = new ThingWithComps { def = def, Map = map, x = 20 };
                var field2 = new TestEmitter { parent = emitter2 };
                emitter2.AllComps.Add(new ThingComp());
                emitter2.AllComps.Add(field2);
                map.listerThings.all.Add(emitter2);

                Check("a hull in the field heals", Healed(Hull(map, 5)) == 12 + 3 + 12);
                Check("a hull covered only by a second emitter heals", Healed(Hull(map, 20)) == 12 + 3 + 12);
                Check("a hull outside the field does not heal", Healed(Hull(map, 6)) == 0);
                Check("a hull on another map does not heal", Healed(Hull(new Map(), 0)) == 0);
                Check("a thing that is not on a map is in no field", !RM_EmitterField.Covers(Hull(null, 0)));
                Check("nothing is in no field", !RM_EmitterField.Covers(null));

                ThingWithComps strideHull = Hull(map, 5);
                for (int i = 0; i < 600; i++) strideHull.AllComps[0].CompTickInterval(10);
                Check("CompTickInterval forwards delta > 1", strideHull.HitPoints - 10 == 12);

                field.on = false;
                Check("a hull covered by a second emitter heals when the first is off", Healed(Hull(map, 20)) == 12 + 3 + 12);
                ThingWithComps waiting = Hull(map, 5);
                Check("an emitter that is off heals nothing", Healed(waiting) == 0);
                for (int i = 0; i < 499; i++) waiting.AllComps[0].CompTickInterval(1);
                field.on = true;
                waiting.AllComps[0].CompTickInterval(1);
                bool noCarry = waiting.HitPoints == 10;
                for (int i = 0; i < 499; i++) waiting.AllComps[0].CompTickInterval(1);
                Check("ticks outside a field do not count toward the next hit point", noCarry && waiting.HitPoints == 11);
            }
            Console.WriteLine("{0}/{1} passed", cases - fails, cases);
            return fails == 0 ? 0 : 1;
        }
    }
}
