// The ten kinds of fire (RM_FireKindKernel): the order, the table's promises to the owner, the pool and the splash.
using System;
using System.Collections.Generic;

namespace RimMandrake.Ignition.SelfTest
{
    internal static class FireKindTests
    {
        public static void Run(TestRunner r)
        {
            RM_FireKindProfile P(RM_FireKind k) => RM_FireKindKernel.Of(k);
            var all = new List<RM_FireKindProfile>();
            for (int i = 1; i < RM_FireKindKernel.Count; i++) all.Add(P((RM_FireKind)i));

            r.RunCase("fire_kinds/ten_all_in_the_order_once", () =>
            {
                TestRunner.AssertTrue(all.Count == 10 && !all.Contains(null), "ten kinds, each with a profile");
                TestRunner.AssertTrue(new HashSet<RM_FireKind>(RM_FireKindKernel.Fiercest).Count == 10, "the order of fierceness names each once");
                TestRunner.AssertTrue(RM_FireKindKernel.Fiercer(RM_FireKind.Wood, RM_FireKind.Chemfuel) == RM_FireKind.Chemfuel, "chemfuel beats wood");
                TestRunner.AssertTrue(RM_FireKindKernel.Fiercer(RM_FireKind.Grass, RM_FireKind.Wood) == RM_FireKind.Wood, "a tree in grass is wood");
                TestRunner.AssertTrue(RM_FireKindKernel.Fiercer(RM_FireKind.Flesh, RM_FireKind.None) == RM_FireKind.Flesh, "none loses to any");
                TestRunner.AssertTrue(RM_FireKindKernel.Parse(" chemfuel ") == RM_FireKind.Chemfuel && RM_FireKindKernel.Parse("nonsense") == RM_FireKind.None && RM_FireKindKernel.Parse("77") == RM_FireKind.None, "names parse, nonsense is none");
            });
            r.RunCase("fire_kinds/chemfuel_is_the_most_frightening", () =>
            {
                RM_FireKindProfile c = P(RM_FireKind.Chemfuel);
                foreach (RM_FireKindProfile p in all)
                {
                    if (p == c) continue;
                    TestRunner.AssertTrue(c.SizeFull > p.SizeFull && c.LightRadius > p.LightRadius && c.Heat > p.Heat, "biggest, brightest, hottest against " + p.Kind);
                    TestRunner.AssertTrue(c.LightR + c.LightG + c.LightB > p.LightR + p.LightG + p.LightB || c.LightR > p.LightR, "brightest light against " + p.Kind);
                }
                for (int s = 0; s < 200; s++)
                {
                    double w = RM_FireKindKernel.PoolSize(c, 1.5, 6, s);
                    TestRunner.AssertTrue(w >= 2.0 && w <= 3.6, "a pool's great flame is 2 to 3.5 cells: " + w);
                }
            });
            r.RunCase("fire_kinds/the_characters", () =>
            {
                foreach (RM_FireKindProfile p in all)
                {
                    if (p.Kind != RM_FireKind.Oil) TestRunner.AssertTrue(P(RM_FireKind.Oil).Duration > p.Duration && P(RM_FireKind.Oil).Damage < p.Damage, "oil burns longest, against " + p.Kind);
                    if (p.Kind != RM_FireKind.Flesh) TestRunner.AssertTrue(P(RM_FireKind.Flesh).Heat < p.Heat, "flesh is the weakest heat, against " + p.Kind);
                }
                TestRunner.AssertTrue(P(RM_FireKind.Wood).SizeFull > P(RM_FireKind.Grass).SizeFull * 1.2, "a log wall stands above grass");
                TestRunner.AssertTrue(P(RM_FireKind.Cloth).Damage > 2 * P(RM_FireKind.Wood).Damage, "cloth is gone quickly");
                foreach (double size in new[] { 0.05, 0.1, 0.4 })
                    TestRunner.AssertTrue(RM_FireKindKernel.DrawnSize(P(RM_FireKind.Flesh), size, 0.2) >= 0.6, "a burning creature is always seen");
            });
            r.RunCase("fire_kinds/grass_front_is_todays", () =>
            {
                foreach (FuelKind f in new[] { FuelKind.Dry, FuelKind.Brush })
                {
                    FuelCatalog.TryGetProfile(f, out FuelProfile today);
                    FuelProfile now = RM_FireKindKernel.GroundProfile(RM_FireKind.Grass, today, 3.0);
                    TestRunner.AssertTrue(now.Flammability == today.Flammability && now.Duration == today.Duration && now.Smoke == today.Smoke, "unchanged for " + f);
                }
            });
            r.RunCase("fire_kinds/pool_blocks_tile_the_ground", () =>
            {
                var cells = new Dictionary<(int, int), int>();
                for (int x = -6; x < 6; x++)
                    for (int z = -6; z < 6; z++)
                    {
                        RM_FireKindKernel.BlockOf(x, z, out int bx, out int bz);
                        TestRunner.AssertTrue(x - bx >= 0 && x - bx <= 2 && z - bz >= 0 && z - bz <= 1, "each cell is in its block");
                        cells.TryGetValue((bx, bz), out int n); cells[(bx, bz)] = n + 1;
                    }
                foreach (KeyValuePair<(int, int), int> kv in cells) TestRunner.AssertTrue(kv.Value <= 6, "no block has more than six cells");
            });
            r.RunCase("fire_kinds/splash_burns_off", () =>
            {
                double s = 1.0; int t = 0;
                while (s > 0 && t < 100000) { s = RM_FireKindKernel.SplashAfter(s, 15, true); t += 15; }
                TestRunner.AssertTrue(Math.Abs(t - RM_FireKindKernel.SplashBurnTicks) <= 30, "alight a full soak lasts its ticks: " + t);
                TestRunner.AssertTrue(RM_FireKindKernel.SplashAfter(1.0, 900, false) > 0.7, "unlit it dries slowly");
            });
        }
    }
}
