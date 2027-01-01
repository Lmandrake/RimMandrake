// Selftest of RM_BiomeSoundKernel: each promise of design/specs/2026-12-31-sources-and-acoustics/boundary.md that is a
// number. What needs a map (who may call, what stands near the camera, the hush) is proven live by prove_biome_sound_live.py.
using System;
using System.Collections.Generic;
using System.Linq;

namespace RimMandrake.CreatureBehaviors.BiomeSoundSelfTest
{
    internal static class Program
    {
        private static int failed, passed;

        private static void Case(string name, bool ok, string got)
        {
            if (ok) passed++; else failed++;
            Console.WriteLine((ok ? "PASS " : "FAIL ") + name + (ok ? "" : ": " + got));
        }

        private static readonly RM_AcousticNumbers Wood = new RM_AcousticNumbers
            { farDistance = 60f, farLowPass = 1200f, lossPerDoubling = 6f, lossStart = 12f, echo = 0.4f, ring = 0.5f };

        private static int Main()
        {
            K();
            Console.WriteLine(failed == 0 ? passed + " passed" : failed + " FAILED of " + (passed + failed));
            return failed == 0 ? 0 : 1;
        }

        private static void K()
        {
            // the distance: 0 anywhere inside the picture, from its nearest edge outside
            Case("inside the picture the distance is 0", RM_BiomeSoundKernel.OutsideBy(20, 20, 10, 10, 40, 30) == 0f, "");
            Case("outside, the distance counts from the edge of the picture",
                Math.Abs(RM_BiomeSoundKernel.OutsideBy(43, 34, 10, 10, 40, 30) - 5f) < 1e-4,
                RM_BiomeSoundKernel.OutsideBy(43, 34, 10, 10, 40, 30).ToString());

            // near is plain
            RM_SoundForm near = RM_BiomeSoundKernel.Form(0f, 1f, Wood);
            Case("near is plain: no far form, full loudness, all tones, no echo, no ring",
                !near.far && near.gain == 1f && near.lowPass >= RM_BiomeSoundKernel.AllTones && near.echo == 0f && near.ring == 0f, near.ToString());

            // far takes the form, and more of it with each step away
            RM_SoundForm a = RM_BiomeSoundKernel.Form(10f, 1f, Wood), b = RM_BiomeSoundKernel.Form(35f, 1f, Wood), c = RM_BiomeSoundKernel.Form(60f, 1f, Wood);
            Case("ten cells outside the picture is the far form already", a.far && a.lowPass < 14000f && a.ring > 0f, a.ToString());
            Case("farther is duller", a.lowPass > b.lowPass && b.lowPass > c.lowPass, a + " " + b + " " + c);
            Case("farther is softer", 1f > a.gain && a.gain > b.gain && b.gain > c.gain, a + " " + b + " " + c);
            Case("farther rings more", a.ring < b.ring && b.ring < c.ring && a.echo < c.echo, a + " " + b + " " + c);
            Case("at the far distance the biome's own numbers stand", Math.Abs(c.lowPass - 1200f) < 1f && Math.Abs(c.ring - 0.5f) < 1e-3 && Math.Abs(c.echo - 0.4f) < 1e-3, c.ToString());
            RM_SoundForm d = RM_BiomeSoundKernel.Form(200f, 1f, Wood);
            Case("beyond it only the loudness goes on falling", d.lowPass == c.lowPass && d.ring == c.ring && d.gain < c.gain, d.ToString());
            Case("loudness falls by the biome's loss for each doubling",
                Math.Abs(Db(RM_BiomeSoundKernel.Form(36f, 1f, Wood).gain) - -12f) < 0.05f, Db(RM_BiomeSoundKernel.Form(36f, 1f, Wood).gain).ToString());
            Case("a voice that carries is louder far away and as dull", RM_BiomeSoundKernel.Form(60f, 3f, Wood).gain > c.gain && RM_BiomeSoundKernel.Form(60f, 3f, Wood).lowPass == c.lowPass, "");
            Case("a sound too soft to hear is known", RM_BiomeSoundKernel.TooSoft(0.004f) && !RM_BiomeSoundKernel.TooSoft(c.gain), "");
            Case("half strength of the acoustics is half way on the scale of tones",
                RM_BiomeSoundKernel.Form(60f, 1f, Wood, 0.5f).lowPass > 3000f && RM_BiomeSoundKernel.Form(60f, 1f, Wood, 0f).lowPass >= RM_BiomeSoundKernel.AllTones, RM_BiomeSoundKernel.Form(60f, 1f, Wood, 0.5f).ToString());
            Case("the engine's distance rule gives the wanted loudness",
                Math.Abs(EngineInverse(RM_BiomeSoundKernel.NearFieldFor(0.25f, 80f), 80f) - 0.25f) < 1e-4, "");

            // the pace
            Case("many of a kind call only a little more than few",
                Math.Abs(RM_BiomeSoundKernel.KindInterval(60f, 16, 1f) - 15f) < 1e-3 && Math.Abs(RM_BiomeSoundKernel.KindInterval(60f, 1, 1f) - 60f) < 1e-3, "");
            Case("a beast out of its hours does not call", float.IsPositiveInfinity(RM_BiomeSoundKernel.KindInterval(60f, 4, 0f)), "");
            Case("nobody left, no call", float.IsPositiveInfinity(RM_BiomeSoundKernel.KindInterval(60f, 0, 1f)), "");

            RM_CallPace pace = new RM_CallPace(24f);
            int ok = 0; for (int i = 0; i < 6000; i++) if (pace.Take(i * 0.1f, false)) ok++;       // ten minutes, ten beasts a second
            Case("a crowd keeps to the biome's calls in a minute", ok >= 235 && ok <= 246, ok + " in 10 minutes at 24 a minute");
            pace = new RM_CallPace(24f);
            List<float> at = new List<float>(); for (int i = 0; i < 6000; i++) if (pace.Take(i * 0.01f, false)) at.Add(i * 0.01f);
            Case("two calls never start together", at.Zip(at.Skip(1), (x, y) => y - x).Min() >= RM_CallPace.Gap - 1e-3f, "");
            pace = new RM_CallPace(24f); float t = 0f; int had = 0; while (had < 9) if (pace.Take(t += 0.1f, false)) had++;
            Case("an alarm is heard also when the number is reached", !pace.Take(t + 0.6f, false) && pace.Take(t + 0.7f, true), "");
            pace = new RM_CallPace(24f); int alarms = 0; for (int i = 0; i < 600; i++) if (pace.Take(i * 0.1f, true)) alarms++;
            Case("a hundred alarms are no din", alarms <= 40 && alarms >= 20, alarms + " alarms in a minute");
            pace = new RM_CallPace(24f); pace.Take(500f, false);
            Case("time that runs back does not lock the calls", pace.Take(3f, false), "");

            // who calls: any of them, the near ones more often
            int[] hit = new int[3]; System.Random r = new System.Random(4);
            for (int i = 0; i < 4000; i++) hit[RM_BiomeSoundKernel.Choose(new List<float> { 0f, 40f, 160f }, r.NextDouble())]++;
            Case("the near ones call more often and the far ones still call", hit[0] > hit[1] && hit[1] > hit[2] && hit[2] > 200, string.Join(",", hit));
            Case("choosing from nobody is nobody", RM_BiomeSoundKernel.Choose(new List<float>(), 0.5) == -1, "");

            // the ground near the camera
            RM_GroundCount g = new RM_GroundCount(30f);
            Case("no such ground, nothing heard", g.Nearness == 0f && g.Share == 0f, "");
            g.Look(5f, true); g.Look(5f, false);
            Case("half of the ground is half a share", Math.Abs(g.Share - 0.5f) < 1e-3, g.Share.ToString());
            float close = Near(2f), mid = Near(12f), rim = Near(27f), gone = Near(31f);
            Case("a liquid grows with nearness and is silent out of reach", close > mid && mid > rim && rim > 0f && gone == 0f, close + " " + mid + " " + rim + " " + gone);
            Case("a big water is louder than a puddle at the same distance", Near(12f, 40) > mid, "");
        }

        private static float Near(float dist, int cells = 1)
        {
            RM_GroundCount g = new RM_GroundCount(30f);
            for (int i = 0; i < cells; i++) g.Look(dist, true);
            for (int i = 0; i < 100; i++) g.Look(i * 0.3f, false);
            return g.Nearness;
        }

        private static float Db(float gain) => 20f * (float)Math.Log10(gain);
        // miniaudio's inverse distance rule with rolloff 1
        private static float EngineInverse(float min, float d) => min / (min + (Math.Max(d, min) - min));
    }
}
