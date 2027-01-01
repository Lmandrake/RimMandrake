// Offline check of the 0.2.0 kernels: the lights (rule and curves) and the wealth rule. It compiles the
// production Kernel files alone. Each reading is first shown to go red on a planted fault (a Kludged curve copied from the
// Refurbished one; a rule that lights an unpowered machine), then read on the shipped code.
// Run: tools/selftest.sh  (dotnet run -- --lights)
using System;

namespace RimMandrake.WreckedMachines.SelfTest
{
    internal static class LightsCheck
    {
        private const int K = RM_WreckedMachinesKernel.Kludged, R = RM_WreckedMachinesKernel.Refurbished, O = RM_WreckedMachinesKernel.Original,
            W = RM_WreckedMachinesKernel.Wrecked;
        private static int fails;

        private static void Check(string name, bool ok, string detail = "")
        {
            if (!ok) fails++;
            Console.WriteLine((ok ? "ok   " : "FAIL ") + name + (detail.Length > 0 ? "  [" + detail + "]" : ""));
        }

        private delegate float Curve(double t, int seed, int channel);

        private struct Read { public float min, max, mean, low, high, chanDiff; }

        private static Read Sample(Curve c, int seed)
        {
            var r = new Read { min = 9f };
            int n = 0, low = 0, high = 0; double sum = 0, diff = 0;
            for (double t = 0; t < 180; t += 0.05)
            {
                float a = c(t, seed, 0), b = c(t, seed, 1);
                r.min = Math.Min(r.min, a); r.max = Math.Max(r.max, a); sum += a; n++;
                if (a < 0.15f) low++;
                if (a > 1.001f) high++;
                diff += Math.Abs(a - b);
            }
            r.mean = (float)(sum / n); r.low = low / (float)n; r.high = high / (float)n; r.chanDiff = (float)(diff / n);
            return r;
        }

        /// <summary>A reader tells a Kludged light from a Refurbished one: the Kludged one nearly dies at times, its channels go
        /// their own way, and the Refurbished one never drops under its hold.</summary>
        private static bool ToldApart(Curve kludged, Curve refurbished, out string why)
        {
            for (int seed = 1; seed <= 25; seed++)
            {
                Read k = Sample(kludged, seed * 7919), r = Sample(refurbished, seed * 7919);
                if (!(k.low >= 0.03f)) { why = "seed " + seed + ": kludged share under 0.15 is " + k.low; return false; }
                if (!(k.chanDiff >= 0.12f)) { why = "seed " + seed + ": kludged channels differ by only " + k.chanDiff; return false; }
                if (!(r.min >= RM_WreckedMachinesLights.SurgeHold - 0.001f)) { why = "seed " + seed + ": refurbished drops to " + r.min; return false; }
                if (!(r.max >= 1.5f)) { why = "seed " + seed + ": refurbished never surges (max " + r.max + ")"; return false; }
                if (!(r.high <= 0.35f)) { why = "seed " + seed + ": refurbished is above 1 for " + r.high + " of the time"; return false; }
                if (!(r.chanDiff <= 0.0001f)) { why = "seed " + seed + ": refurbished channels differ"; return false; }
            }
            why = ""; return true;
        }

        private static float Shipped(int style, double t, int seed, int ch) =>
            RM_WreckedMachinesLights.Strength(style, RM_WreckedMachinesLights.Working, t, seed, ch, true);

        public static bool Run()
        {
            // 1. the curves
            Curve gutter = (t, s, c) => Shipped(RM_WreckedMachinesLights.Gutter, t, s, c);
            Curve surge = (t, s, c) => Shipped(RM_WreckedMachinesLights.Surge, t, s, c);
            Check("planted: a Kludged curve copied from Refurbished is NOT told apart", !ToldApart(surge, surge, out string why1), why1);
            Check("planted: a Refurbished curve copied from Kludged is NOT told apart", !ToldApart(gutter, gutter, out string why2), why2);
            Check("shipped: Kludged gutters, Refurbished holds and surges, told apart", ToldApart(gutter, surge, out string why3), why3);
            bool steady = true;
            for (double t = 0; t < 60; t += 0.37) steady &= Shipped(RM_WreckedMachinesLights.Steady, t, 5, 0) == 1f;
            Check("the Original is steady at 1", steady);
            Check("style by level: Kludged gutters, Refurbished surges, Original steady",
                RM_WreckedMachinesLights.StyleOf(K) == RM_WreckedMachinesLights.Gutter && RM_WreckedMachinesLights.StyleOf(R) == RM_WreckedMachinesLights.Surge
                && RM_WreckedMachinesLights.StyleOf(O) == RM_WreckedMachinesLights.Steady);
            bool bounded = true, same = true;
            for (int seed = 0; seed < 200; seed++)
                for (double t = 0; t < 40; t += 0.11)
                    for (int style = 0; style < 3; style++)
                    {
                        float s = Shipped(style, t, seed, seed % 3);
                        bounded &= s >= 0f && s <= 2f && !float.IsNaN(s);
                        same &= s == Shipped(style, t, seed, seed % 3);
                    }
            Check("every strength is inside 0..2 and a pure function of its arguments", bounded && same);
            float idleFire = RM_WreckedMachinesLights.Strength(RM_WreckedMachinesLights.Steady, RM_WreckedMachinesLights.Idle, 3, 1, 0, true);
            float idleLamp = RM_WreckedMachinesLights.Strength(RM_WreckedMachinesLights.Steady, RM_WreckedMachinesLights.Idle, 3, 1, 0, false);
            Check("a waiting fire burns low, a lamp does not dim", idleFire == RM_WreckedMachinesLights.IdleFire && idleLamp == 1f, idleFire + " / " + idleLamp);
            bool darkZero = true;
            for (int style = 0; style < 3; style++) darkZero &= RM_WreckedMachinesLights.Strength(style, RM_WreckedMachinesLights.Dark, 7.7, 3, 1, true) == 0f;
            Check("Dark is strength 0 in every style", darkZero);

            // 2. the rule (bar 8: dark without power; a wreck never lights)
            Func<int, bool, bool, bool, bool, bool, int> planted = (lv, en, pw, bd, hp, pr) => lv <= W ? 0 : (!hp || pr ? 2 : 1);   // forgets power
            Func<int, bool, bool, bool, bool, bool, int> shipped = RM_WreckedMachinesLights.State;
            Check("planted: a rule that lights an unpowered machine goes red", !RuleHolds(planted, out string why4), why4);
            Check("shipped: wreck dark, no power dark, breakdown dark, switch off dark, powered lit", RuleHolds(shipped, out string why5), why5);

            // 3. wealth (bar 9)
            bool wealth = true;
            for (int lv = -1; lv <= 3; lv++)
            {
                wealth &= RM_WreckedMachinesLights.OutOfWealth(true, true, lv) == (lv >= W && lv <= R);
                wealth &= !RM_WreckedMachinesLights.OutOfWealth(false, true, lv) && !RM_WreckedMachinesLights.OutOfWealth(true, false, lv);
            }
            Check("wealth: Wrecked, Kludged and Refurbished of a line are left out; the Original, other things and switch-off count", wealth);

            // 4. a lamp borrowed from the east picture follows the flip
            bool only = true;
            foreach (bool west in new[] { false, true })
                foreach (bool own in new[] { false, true })
                    foreach (bool flipped in new[] { false, true })
                        only &= RM_WreckedMachinesLights.MirrorsSpots(west, own, flipped) == (west && !own && flipped);
            Check("lamps are mirrored only facing west, with none authored for the west, on a flipped picture", only);
            float x = RM_WreckedMachinesLights.SpotX(0.8f, true), turn = RM_WreckedMachinesLights.SpotAngle(30f, true);
            Check("a mirrored lamp at 0.8 turned 30 sits at 0.2 turned -30", Math.Abs(x - 0.2f) < 0.0001f && turn == -30f, x + " / " + turn);
            Check("an unmirrored lamp stays", RM_WreckedMachinesLights.SpotX(0.8f, false) == 0.8f && RM_WreckedMachinesLights.SpotAngle(30f, false) == 30f);

            Console.WriteLine(fails == 0 ? "T_LIGHTS_WEALTH: PASS" : "T_LIGHTS_WEALTH: FAIL (" + fails + ")");
            return fails == 0;
        }

        private static bool RuleHolds(Func<int, bool, bool, bool, bool, bool, int> state, out string why)
        {
            foreach (int lv in new[] { W, K, R, O })
                foreach (bool en in new[] { false, true })
                    foreach (bool pw in new[] { false, true })
                        foreach (bool bd in new[] { false, true })
                            foreach (bool hp in new[] { false, true })
                                foreach (bool pr in new[] { false, true })
                                {
                                    int s = state(lv, en, pw, bd, hp, pr);
                                    bool mustDark = lv == W || !en || !pw || bd;
                                    int want = mustDark ? 0 : (!hp || pr ? 2 : 1);
                                    if (s != want)
                                    {
                                        why = "level " + lv + " enabled " + en + " powered " + pw + " broken " + bd + " hasProcess " + hp + " running " + pr + " -> " + s + ", want " + want;
                                        return false;
                                    }
                                }
            why = ""; return true;
        }
    }
}
