using System;
using System.Diagnostics;
using RimMandrake.CreatureBehaviors;

// Offline selftest of the floating motion (RIMMANDRAKE_FLOATING_CREATURES_SLOWLY_BOB_AND_WANDER_OVER_A). It compiles the
// production RM_FloatMotionMath.cs. NOT covered (needs the game): the Harmony hooks, the shadow picture, the click.
public static class Program
{
    static int pass, fail;
    static void Check(string name, bool ok, string detail = "")
    {
        if (ok) pass++; else fail++;
        Console.WriteLine((ok ? "PASS  " : "FAIL  ") + name + (detail == "" ? "" : "  [" + detail + "]"));
    }

    static readonly RM_FloatMedium[] Media = { RM_FloatMedium.Air, RM_FloatMedium.Water, RM_FloatMedium.Space };

    static RM_FloatPose At(RM_FloatMedium m, int id, int tick, float cells = 1f, float strength = 1f, float aloft = 1f,
        float settle = 0f, float flight = 0f)
        => RM_FloatMotion.Pose(RM_FloatTuning.Default(m), id, tick, cells, strength, aloft, settle, flight);

    public static int Main()
    {
        foreach (RM_FloatMedium m in Media)
        {
            RM_FloatTuning t = RM_FloatTuning.Default(m);

            // 200 creatures born one after the other: at no moment do they move together, in time or in order of birth.
            float worstMean = 0f, worstPair = 0f;
            for (int tick = 0; tick < 6000; tick += 97)
            {
                double sum = 0, pair = 0, sq = 0;
                float mid = RM_FloatMotion.HeightNow(t, 1f, 1f, 0f);
                for (int i = 0; i < 200; i++)
                {
                    float a = At(m, 5000 + i, tick).dz - mid, b = At(m, 5001 + i, tick).dz - mid;
                    sum += a; pair += a * b; sq += a * a;
                }
                worstMean = Math.Max(worstMean, (float)Math.Abs(sum / 200) / t.bob);
                worstPair = Math.Max(worstPair, sq <= 0 ? 1f : (float)Math.Abs(pair / sq));
            }
            Check(m + " phases differ: 200 creatures never rise together", worstMean < 0.25f && worstPair < 0.4f && worstPair > 0f,
                "worst common share " + worstMean.ToString("0.00") + ", worst neighbour likeness " + worstPair.ToString("0.00"));

            // Bounds, over sizes and strengths; smooth from tick to tick; it really moves.
            bool inside = true, low = true, smooth = true; float seenZ = 0f, seenX = 0f, seenT = 0f, step = 0f;
            foreach (float cells in new[] { 0.2f, 1f, 5f, 12f })
                foreach (float k in new[] { 0.25f, 1f, 2f })
                    for (int id = 1; id < 40; id++)
                    {
                        RM_FloatPose was = At(m, id, 0, cells, k);
                        float s = RM_FloatMotion.SizeScale(cells), mid = RM_FloatMotion.HeightNow(t, cells, 1f, 0f);
                        for (int tick = 1; tick < 4000; tick += 1 + id % 3)
                        {
                            RM_FloatPose p = At(m, id, tick, cells, k);
                            inside &= Math.Abs(p.dz - mid) <= t.bob * s * k + 1e-4f && Math.Abs(p.dx) <= t.wander * s * k + 1e-4f
                                && Math.Abs(p.tilt) <= t.tilt * k + 1e-3f;
                            if (m != RM_FloatMedium.Space) low &= p.dz >= -1e-4f;
                            if (k == 1f && cells == 1f)
                            {
                                seenZ = Math.Max(seenZ, Math.Abs(p.dz - mid)); seenX = Math.Max(seenX, Math.Abs(p.dx));
                                seenT = Math.Max(seenT, Math.Abs(p.tilt)); step = Math.Max(step, Math.Abs(p.dz - was.dz));
                            }
                            was = p;
                        }
                    }
            smooth = step < 0.01f;
            Check(m + " offset stays in bounds at every size and strength", inside);
            Check(m + " body never goes under the ground", low);
            Check(m + " really moves up and down, sideways and tilts", seenZ > 0.5f * t.bob && seenX > 0.5f * t.wander && seenT > 0.4f * t.tilt,
                "z " + seenZ.ToString("0.000") + " x " + seenX.ToString("0.000") + " tilt " + seenT.ToString("0.0"));
            Check(m + " slow: under 0.01 cell in 3 ticks", smooth, step.ToString("0.0000"));

            RM_FloatPose p1 = At(m, 77, 1234), p2 = At(m, 77, 1234), later = At(m, 77, 1300);
            Check(m + " paused (the tick stands): no motion", p1.dx == p2.dx && p1.dz == p2.dz && p1.tilt == p2.tilt && later.dz != p1.dz);
            RM_FloatPose dead = At(m, 77, 1234, aloft: 0f);
            Check(m + " dead or downed and settled: no offset at all", dead.dx == 0f && dead.dz == 0f && dead.tilt == 0f);
            Check(m + " strength 0: it hangs still at its height", At(m, 77, 50, strength: 0f).dz == At(m, 77, 900, strength: 0f).dz
                && At(m, 77, 50, strength: 0f).dx == 0f);
        }

        Check("a large gasbag moves slower than a small one", RM_FloatMotion.PeriodSeconds(RM_FloatTuning.Default(RM_FloatMedium.Air), 9, 4f)
            > 1.5f * RM_FloatMotion.PeriodSeconds(RM_FloatTuning.Default(RM_FloatMedium.Air), 9, 0.6f));
        Check("water is slower than air, space slower than water", RM_FloatTuning.Default(RM_FloatMedium.Air).period < RM_FloatTuning.Default(RM_FloatMedium.Water).period
            && RM_FloatTuning.Default(RM_FloatMedium.Water).period < RM_FloatTuning.Default(RM_FloatMedium.Space).period);

        // Settling: down over a moment, no jump, and up again.
        float a1 = 1f, most = 0f, prev = 1f; int n = 0;
        while (a1 > 0f && n < 1000) { a1 = RM_FloatMotion.Approach(a1, false, 1); n++; float s = RM_FloatMotion.Smooth(a1); most = Math.Max(most, prev - s); prev = s; }
        Check("downed: settles over a moment, with no jump", n >= 60 && n <= 180 && most < 0.05f, n + " ticks, largest step " + most.ToString("0.000"));
        Check("up again: rises over a moment", RM_FloatMotion.Approach(0f, true, 30) > 0f && RM_FloatMotion.Approach(0f, true, 30) < 1f && RM_FloatMotion.Approach(0f, true, 9999) == 1f);

        // Who is aloft.
        Check("aloft: alive in air", RM_FloatMotion.Aloft(RM_FloatMedium.Air, false, false, false));
        Check("not aloft: dead", !RM_FloatMotion.Aloft(RM_FloatMedium.Air, true, false, false));
        Check("not aloft: downed", !RM_FloatMotion.Aloft(RM_FloatMedium.Air, false, true, false));
        Check("not aloft: a water floater on dry land", !RM_FloatMotion.Aloft(RM_FloatMedium.Water, false, false, false));
        Check("aloft: a water floater in water", RM_FloatMotion.Aloft(RM_FloatMedium.Water, false, false, true));

        // The gawpsack: its own sink (0.3 cell) and this lift add up. Settled, it hardly bobs and stays above the ground.
        float lo = 9f, hi = -9f, maxSettledRise = -9f;
        for (int tick = 0; tick < 5000; tick += 7)
        {
            RM_FloatPose gp = At(RM_FloatMedium.Air, 3, tick, 0.7f, settle: 1f);
            lo = Math.Min(lo, gp.dz); hi = Math.Max(hi, gp.dz);
            maxSettledRise = Math.Max(maxSettledRise, gp.rise);
        }
        Check("another mod's settle quiets the motion and keeps the height", hi - lo < 0.04f && lo > 0.2f, lo.ToString("0.000") + ".." + hi.ToString("0.000"));
        Check("another mod's settle lowers rise so the shadow tightens", maxSettledRise < -0.5f && maxSettledRise >= -1f, maxSettledRise.ToString("0.000"));

        // Pose.rise stays in [-1, 1] and follows the bob's sign above and below resting height.
        bool riseOk = true, risePos = false, riseNeg = false;
        foreach (RM_FloatMedium m in new[] { RM_FloatMedium.Air, RM_FloatMedium.Water })
        {
            float mid = RM_FloatMotion.HeightNow(RM_FloatTuning.Default(m), 1f, 1f, 0f);
            for (int tick = 0; tick < 4000; tick += 13)
            {
                RM_FloatPose rp = At(m, 11, tick);
                float bob = rp.dz - mid;
                riseOk &= rp.rise >= -1f && rp.rise <= 1f;
                if (bob > 1e-4f) { riseOk &= rp.rise > 0f; risePos = true; }
                if (bob < -1e-4f) { riseOk &= rp.rise < 0f; riseNeg = true; }
            }
        }
        Check("pose.rise tracks bob height in [-1, 1]", riseOk && risePos && riseNeg);

        // Underground bob clamp: when bob * strength exceeds height, air/water floaters still never dip below ground.
        RM_FloatTuning lowHover = RM_FloatTuning.Default(RM_FloatMedium.Air);
        lowHover.height = 0.10f;
        lowHover.bob = 0.09f;
        float lowMin = 9f;
        for (int id = 1; id <= 20; id++)
            for (int tick = 0; tick < 4000; tick += 7)
                lowMin = Math.Min(lowMin, RM_FloatMotion.Pose(lowHover, id, tick, 1f, 2f, 1f, 0f, 0f).dz);
        Check("low-hover custom tuning with high strength never bobs underground", lowMin >= -1e-4f && lowMin < 0.02f, lowMin.ToString("0.0000"));

        // Real flight already lifts the body 0.6 cell: our height gives way, the motion stays.
        Check("flying: the game's own lift is not doubled", RM_FloatMotion.HeightNow(RM_FloatTuning.Default(RM_FloatMedium.Air), 1f, 1f, 1f) == 0f
            && At(RM_FloatMedium.Air, 3, 100, flight: 1f).dz != At(RM_FloatMedium.Air, 3, 300, flight: 1f).dz);

        // The shadow.
        Check("shadow: paler and wider as the body rises", RM_FloatMotion.ShadowAlpha(0.4f, 1f, 1f) < RM_FloatMotion.ShadowAlpha(0.4f, -1f, 1f)
            && RM_FloatMotion.ShadowWidth(1f, 1f) > RM_FloatMotion.ShadowWidth(1f, -1f));
        Check("shadow: gone when the body lies on the ground", RM_FloatMotion.ShadowAlpha(0.4f, -1f, 0f) == 0f);
        // Seen in the game, 2026-12-25: the game's own shadow picture left the ground 4% darker, so nobody could see it.
        Check("shadow: as dark in its middle as the tuning says, soft, nothing at its edge", RM_FloatMotion.ShadowDisc(0f) == 1f
            && RM_FloatMotion.ShadowDisc(1f) == 0f && RM_FloatMotion.ShadowDisc(1.4f) == 0f && RM_FloatMotion.ShadowDisc(0.3f) > 0.75f
            && RM_FloatMotion.ShadowDisc(0.5f) > RM_FloatMotion.ShadowDisc(0.7f));
        foreach (RM_FloatMedium m in new[] { RM_FloatMedium.Air, RM_FloatMedium.Water })
            Check("shadow: seen under a floater at every height (" + m + ")", RM_FloatMotion.ShadowAlpha(RM_FloatTuning.Default(m).shadow, 1f, 1f) >= 0.15f);
        Check("shadow: none in space", !RM_FloatMotion.CastsShadow(RM_FloatMedium.Space, false, false));
        Check("shadow: none over deep water", !RM_FloatMotion.CastsShadow(RM_FloatMedium.Air, true, false) && !RM_FloatMotion.CastsShadow(RM_FloatMedium.Water, true, false));
        Check("shadow: on land, in shallows, on the sea floor", RM_FloatMotion.CastsShadow(RM_FloatMedium.Air, false, false)
            && RM_FloatMotion.CastsShadow(RM_FloatMedium.Water, true, true) && RM_FloatMotion.CastsShadow(RM_FloatMedium.Water, false, false));

        // High dial strength: even when bob * strength exceeds height, air and water never bob into the ground.
        foreach (RM_FloatMedium m in new[] { RM_FloatMedium.Air, RM_FloatMedium.Water })
        {
            float minZ = 9f;
            for (int id = 1; id < 20; id++)
                for (int tick = 0; tick < 4000; tick += 7)
                    minZ = Math.Min(minZ, At(m, id, tick, strength: 5f).dz);
            Check(m + " ground clamp holds at strength 5", minZ >= -1e-4f, "min dz " + minZ.ToString("0.0000"));
        }

        // Leaning body (Water): tilts clockwise (positive) when drifting east (dx rising), counter-clockwise when drifting west.
        double leanDot = 0, leanV2 = 0, leanT2 = 0;
        for (int id = 1; id <= 10; id++)
            for (int tick = 0; tick < 4000; tick += 5)
            {
                RM_FloatPose cur = At(RM_FloatMedium.Water, id, tick), nxt = At(RM_FloatMedium.Water, id, tick + 1);
                double vx = nxt.dx - cur.dx;
                leanDot += vx * cur.tilt; leanV2 += vx * vx; leanT2 += cur.tilt * cur.tilt;
            }
        double leanCorr = leanDot / Math.Sqrt(leanV2 * leanT2);
        Check("water leans the way it drifts", leanCorr > 0.85, "corr " + leanCorr.ToString("0.00"));

        // Settling lowers rise so the shadow tightens and darkens.
        float settledRise = -9f;
        for (int tick = 0; tick < 5000; tick += 7)
            settledRise = Math.Max(settledRise, At(RM_FloatMedium.Air, 3, tick, 0.7f, settle: 1f).rise);
        Check("settled pose tightens shadow via negative rise", settledRise < -0.5f && settledRise >= -1f, "max rise " + settledRise.ToString("0.000"));

        // The shadow of a large beast: drawn beasts of 64 x 64, two legs under a body whose tail stands high above the middle.
        {
            const int N = 64;
            float[] px = new float[N * N];
            void Box(int x0, int x1, int y0, int y1) { for (int y = y0; y < y1; y++) for (int x = x0; x < x1; x++) px[y * N + x] = 1f; }
            Box(20, 26, 8, 20); Box(44, 50, 8, 20); Box(18, 56, 20, 32); Box(4, 10, 30, 60);   // feet, body, tail
            RM_LargeShape shape = RM_LargeShadowMath.Read(px, N);
            foreach (float d in new[] { 5f, 10.18f, 16.38f })
            {
                RM_LargeShadow g = RM_LargeShadowMath.Of(shape, d, false, 0f, 0f);
                float foot = (8f / N - 0.5f) * d, cell = d / N;
                Check("large shadow " + d + ": touches the feet", g.z - g.deep / 2 < foot && g.z + g.deep / 2 > foot && g.z < foot + 12 * cell,
                    "foot " + foot.ToString("0.00") + " middle " + g.z.ToString("0.00") + " deep " + g.deep.ToString("0.00"));
                Check("large shadow " + d + ": as wide as the feet stand, and under them", g.wide > 30 * cell && g.wide < 38 * cell
                    && Math.Abs(g.x - (35f / N - 0.5f) * d) < cell, "wide " + g.wide.ToString("0.00") + " x " + g.x.ToString("0.00"));
                Check("large shadow " + d + ": a mirrored picture mirrors it", Math.Abs(g.x + RM_LargeShadowMath.Of(shape, d, true, 0f, 0f).x) < 1e-4f);
                RM_LargeShadow up = RM_LargeShadowMath.Of(shape, d, false, 0.6f, 1f);
                Check("large shadow " + d + ": in the air under the whole body and paler", up.wide > 34 * cell && up.z < foot - 0.6f
                    && up.alpha < g.alpha && up.alpha > 0f, "wide " + up.wide.ToString("0.00") + " z " + up.z.ToString("0.00"));
            }
            Check("large shadow: a mod's bogwing (3.4), thranta (4) and bulwark (2.5) have it", RM_LargeShadowMath.Takes(3.423f, false)
                && RM_LargeShadowMath.Takes(4f, false) && RM_LargeShadowMath.Takes(2.5f, false));
            Check("large shadow: the game's thrumbo (4.8) and a mod's small beast (1.8) keep the game's box",
                !RM_LargeShadowMath.Takes(4.8f, true) && !RM_LargeShadowMath.Takes(1.8f, false) && RM_LargeShadowMath.Takes(6f, true));
            Check("large shadow: an empty picture gives none", RM_LargeShadowMath.Of(RM_LargeShadowMath.Read(new float[N * N], N), 8f, false, 0f, 0f).alpha == 0f);
        }

        // Cost: 200 floaters, one pose each per frame. Danger guarded: a frame at 60 a second has 16.7 ms.
        float sink = 0f; RM_FloatTuning air = RM_FloatTuning.Default(RM_FloatMedium.Air);
        for (int i = 0; i < 20000; i++) sink += RM_FloatMotion.Pose(air, i, i, 1f, 1f, 1f, 0f, 0f).dz;
        Stopwatch w = Stopwatch.StartNew();
        for (int f = 0; f < 2000; f++) for (int i = 0; i < 200; i++) sink += RM_FloatMotion.Pose(air, i, f, 1f, 1f, 1f, 0f, 0f).dz;
        double ms = w.Elapsed.TotalMilliseconds / 2000;
        Check("cost: 200 floaters take under 0.5 ms of a frame", ms < 0.5 && sink != 0f, ms.ToString("0.0000") + " ms");

        Console.WriteLine((fail == 0 ? "OK " : "FAILED ") + pass + "/" + (pass + fail));
        return fail == 0 ? 0 : 1;
    }
}
