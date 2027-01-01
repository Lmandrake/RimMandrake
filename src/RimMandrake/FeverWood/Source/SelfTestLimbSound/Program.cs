// Selftest of RM_CompTentacleLimb: every way that a limb goes back under the pool is heard, and one that is cut through is not.
using System;
using Verse;

namespace RimMandrake.FeverWood.LimbSoundSelfTest
{
    internal static class Program
    {
        private static int failed, passed;

        private static void Case(string name, bool ok, string got)
        {
            if (ok) passed++; else failed++;
            Console.WriteLine((ok ? "PASS " : "FAIL ") + name + (ok ? "" : ": " + got));
        }

        private static int Main()
        {
            int cut = Heard(40);      // 80 of its 100 hit points: severed, and still alive
            Case("a limb that is cut through does not sound as one that slid back under", cut == 0, cut + " sounds of the pool");
            int away = Heard(5);      // a light blow: it finishes withdrawing
            Case("a limb that gets away is heard going under", away == 1, away + " sounds of the pool");
            Console.WriteLine(failed == 0 ? passed + " passed" : failed + " FAILED of " + (passed + failed));
            return failed == 0 ? 0 : 1;
        }

        private static int Heard(float damage)
        {
            Map map = new Map();
            Find.CurrentMap = map;
            Find.TickManager.TicksGame = 1000;
            SoundDef.plays = 0;
            ThingWithComps limb = new ThingWithComps { Map = map, Spawned = true, HitPoints = 100, MaxHitPoints = 100 };
            RM_CompTentacleLimb comp = new RM_CompTentacleLimb { parent = limb, props = new RM_CompProperties_TentacleLimb() };
            limb.comp = comp;
            comp.PostSpawnSetup(false);
            comp.PostPostApplyDamage(new DamageInfo(), damage);
            if (!limb.Destroyed) comp.PostPostApplyDamage(new DamageInfo(), damage);
            Find.TickManager.TicksGame += 1000;
            if (!limb.Destroyed) comp.CompTick();
            return limb.Destroyed ? SoundDef.plays : -1;
        }
    }
}
