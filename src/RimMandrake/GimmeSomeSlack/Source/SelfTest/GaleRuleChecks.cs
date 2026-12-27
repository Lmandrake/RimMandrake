// His words, 2026-12-27: "REALLY high winds should actually sometimes break the power lines". The rules of ../Aerial/GaleRule.cs, run as
// RM_MapComponent_Aerial.GaleTick runs them: once a second, every span in turn, one strain at a time, a quiet spell after each snap.
using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Linq;
using RimMandrake.GimmeSomeSlack.Aerial;

namespace RimMandrake.GimmeSomeSlack.SelfTest
{
    internal static class GaleRuleChecks
    {
        private static Action<bool, string> check;
        private static void C(bool ok, string msg) => check(ok, "gale: " + msg);
        private static string F(double v) => v.ToString("0.###", CultureInfo.InvariantCulture);

        /// <summary>One gale over a colony: which spans snap, and when. <paramref name="wind"/> by tick, vanilla's scale.</summary>
        private static List<(int span, int tick)> Gale(Random rng, double[] exposure, Func<int, double> wind, bool ignition, int ticks, double setting = 1)
        {
            var lost = new List<(int, int)>();
            double held = 0; int straining = -1, since = 0, last = -1;
            for (int t = 0; t < ticks; t += GaleRule.CheckTicks)
            {
                held = GaleRule.HoldGust(held, wind(t), GaleRule.CheckTicks / 60.0);
                if (straining >= 0)
                {
                    GaleRule.Strain s = GaleRule.Next(t - since, held, ignition);
                    if (s == GaleRule.Strain.Snaps) { lost.Add((straining, t)); last = t; }
                    if (s != GaleRule.Strain.Holds) straining = -1;
                    continue;
                }
                if (!GaleRule.MayBegin(false, t, last)) continue;
                for (int i = 0; i < exposure.Length; i++)
                    if (!lost.Any(l => l.Item1 == i) && rng.NextDouble() < GaleRule.Chance(held, ignition, exposure[i], setting)) { straining = i; since = t; break; }
            }
            return lost;
        }

        public static void Run(Action<bool, string> chk)
        {
            check = chk;
            var rng = new Random(20261227);
            double[] ten = Enumerable.Repeat(GaleRule.Exposure(10, 0.06, 0.7071, 0), 10).ToArray();
            C(Math.Abs(ten[0] - 1) < 0.02, $"a middling span (10 cells, shipped sag, wind at a slant, open ground) counts as {F(ten[0])} (1)");

            // never under a gale: a breeze, a storm, and vanilla's common thunderstorm, a hundred days of each
            foreach (var (name, w, ign) in new[] { ("a breeze", 0.75, true), ("a strong wind", 1.4, true), ("a storm", 2.25, true), ("a storm's hardest word below gale", 2.99, true), ("a common thunderstorm without Ignition", 2.2, false) })
            {
                int n = Gale(rng, ten, _ => w, ign, 6000000).Count;
                C(n == 0, $"{name} ({F(w)}): {n} wires of ten break in a hundred days (0)");
            }
            // rare in a gale: ten spans lose about one in a long gale
            double sum = 0; int worst = 0, close = 0, pairs = 0; const int runs = 4000;
            for (int r = 0; r < runs; r++)
            {
                var l = Gale(rng, ten, _ => 4.5, true, (int)GaleRule.LongGaleTicks);
                sum += l.Count; worst = Math.Max(worst, l.Count);
                for (int i = 1; i < l.Count; i++) { pairs++; if (l[i].tick - l[i - 1].tick < GaleRule.QuietTicks) close++; }
            }
            C(sum / runs > 0.6 && sum / runs < 1.3, $"ten middling spans lose {F(sum / runs)} wires in a long gale (about one)");
            C(worst <= 6, $"the worst of {runs} long gales takes {worst} wires of ten (never all)");
            C(close == 0, $"two wires never go within {GaleRule.QuietTicks} ticks of each other ({close} of {pairs} pairs)");
            // a gale that comes in gusts, as Ignition's own does, is one gale: its lulls do not save the line
            double gusty = 0;
            for (int r = 0; r < 1000; r++) gusty += Gale(rng, ten, t => t / 60 % 3 == 0 ? 4.5 : 0.5, true, (int)GaleRule.LongGaleTicks).Count;
            C(gusty / 1000 > 0.25, $"a gale in gusts every three seconds takes {F(gusty / 1000)} of ten (over 0.25)");

            // not blind luck: a mixed line, long and across the wind against short, along it, sheltered
            double[] mixed = { GaleRule.Exposure(18, 0.06, 1, 0), GaleRule.Exposure(10, 0.06, 1, 0), GaleRule.Exposure(10, 0.06, 0.1, 0), GaleRule.Exposure(5, 0.06, 1, 0), GaleRule.Exposure(18, 0.06, 1, 1) };
            var tally = new int[mixed.Length];
            for (int r = 0; r < 4000; r++) foreach (var (span, _) in Gale(rng, mixed, _ => 4.5, true, (int)GaleRule.LongGaleTicks)) tally[span]++;
            C(tally[0] > 1.7 * tally[1] && tally[1] > 3 * tally[2] && tally[1] > 2 * tally[3] && tally[0] > 5 * tally[4],
              $"broken in 4000 long gales: long and across the wind {tally[0]}, middling across it {tally[1]}, along it {tally[2]}, short {tally[3]}, long behind a hill {tally[4]}");
            C(GaleRule.Exposure(10, 0.03, 1, 0) > 1.4 * GaleRule.Exposure(10, 0.06, 1, 0), "a wire strung tight breaks sooner than one hung slack");

            // seen coming, then the snap; a wind that drops lets it go
            C(GaleRule.StrainTicks >= 300 && GaleRule.StrainTicks <= 900, $"a wire strains {F(GaleRule.StrainTicks / 60.0)} s before it snaps (5 to 15)");
            C(GaleRule.Next(GaleRule.StrainTicks - 1, 4.5, true) == GaleRule.Strain.Holds && GaleRule.Next(GaleRule.StrainTicks, 4.5, true) == GaleRule.Strain.Snaps &&
              GaleRule.Next(100, 2.0, true) == GaleRule.Strain.Eases, "a straining wire holds to its time, snaps on it, and eases when the wind drops");
            bool smooth = true, grows = true;
            for (int a = 0; a < GaleRule.StrainTicks; a++) { double d = GaleRule.Shown(a + 1) - GaleRule.Shown(a); if (Math.Abs(d) > 0.03) smooth = false; if (d < -1e-9) grows = false; }
            C(smooth && grows && GaleRule.Shown(0) == 0 && GaleRule.Shown(GaleRule.StrainTicks) == 1, "the whipping comes on without a jump and builds to the snap");

            // one letter a gale
            C(GaleRule.LetterDue(1000, -1, 2000) && !GaleRule.LetterDue(1000, 2000, 9000) && GaleRule.LetterDue(90000, 2000, 91000) &&
              !GaleRule.LetterDue(-1, 2000, 9000) && GaleRule.LetterDue(-1, 2000, 200000), "one letter for a gale: the first wire of it, not the second, the next gale's first again, and none twice for a gale a save was loaded in");

            // when a gale began: known for one that rises while the game runs, unknown for one a load began in, over after a long lull
            GaleRule.Watch g = GaleRule.Watch.New;
            g.Look(false, 0); g.Look(true, 60); int rose = g.Since; g.Look(false, 120); g.Look(true, 300); int lull = g.Since;
            g.Look(false, 300 + GaleRule.GaleOverTicks + 60); int over = g.Since; g.Look(true, 20000); int next = g.Since;
            GaleRule.Watch h = GaleRule.Watch.New; h.Look(true, 60); h.Look(true, 120); int loaded = h.Since;
            C(rose == 60 && lull == 60 && over == -1 && next == 20000 && loaded == -1, $"a gale's start: rises at {rose}, over a lull {lull}, ended {over}, the next {next}, one a load began in {loaded} (60, 60, -1, 20000, -1)");

            // shelter: a hill upwind covers a wire, the same hill downwind does not; a roof covers it; no direction = the closed sides
            Func<int, int, bool> hillWest = (x, z) => x < 8, none = (x, z) => false;
            double lee = GaleRule.Shelter(10.5, 0.5, 10.5, 12.5, 1, 0, hillWest, none), bare = GaleRule.Shelter(10.5, 0.5, 10.5, 12.5, -1, 0, hillWest, none),
                   far = GaleRule.Shelter(20.5, 0.5, 20.5, 12.5, 1, 0, hillWest, none), roofed = GaleRule.Shelter(20.5, 0.5, 20.5, 12.5, 1, 0, none, (x, z) => z >= 6),
                   side = GaleRule.Shelter(10.5, 0.5, 10.5, 12.5, 0, 0, hillWest, none);
            C(lee == 1 && bare == 0 && far == 0 && roofed > 0.3 && roofed < 0.7 && Math.Abs(side - 0.25) < 1e-9,
              $"shelter: behind a hill {F(lee)}, the wind off the other side {F(bare)}, far from the hill {F(far)}, half roofed {F(roofed)}, wind with no direction {F(side)}");

            // the switch and its strength
            C(GaleRule.Chance(4.5, true, 1, 0) == 0 && Math.Abs(GaleRule.Chance(4.5, true, 1, 2) - 2 * GaleRule.Chance(4.5, true, 1, 1)) < 1e-12, "galeBreakStrength scales the chance, and 0 is never");
            C(GaleRule.Words(3, 0) == "First" && GaleRule.Words(1, 0) == "Exposed" && GaleRule.Words(0.3, 0) == "Safe" && GaleRule.Words(3, 0.9) == "Sheltered", "the card's four words");

            Bindings();
        }

        /// <summary>The Verse side asks these rules, breaks power wires only, and leaves the mending to the player.</summary>
        private static void Bindings()
        {
            string dir = SwitchFlipChecks.AerialSourceDir();
            if (dir == null) return;
            string comp = File.ReadAllText(Path.Combine(dir, "RM_MapComponent_Aerial.cs"));
            int i = comp.IndexOf("private void GaleTick("), j = i < 0 ? -1 : comp.IndexOf("// ---- end of the gale", i);
            string body = i < 0 || j < 0 ? "" : comp.Substring(i, j - i);
            C(body.Contains("AerialSettings.galeBreaksWires") && body.Contains("GaleRule.Chance(") && body.Contains("GaleRule.Next(") && body.Contains("GaleRule.MayBegin("), "binding: GaleTick reads the switch and asks GaleRule");
            C(body.Contains("AerialLineKind.Power"), "binding: only power wires break, never a pipe on poles");
            C(body.Contains("CompAerialAnchor.Cut(") && !body.Contains("SetDesignated"), "binding: a snap is the mod's own cut (fallen live halves), and no colonist is sent out by it");
            C(body.Contains("GaleRule.LetterDue(") && body.Contains("ReceiveLetter"), "binding: one letter a gale");
            // one letter a gale holds over a load: the snap's tick is written on the span, saved, and read back as the last snap
            string anchor = File.ReadAllText(Path.Combine(dir, "CompAerialAnchor.cs"));
            C(anchor.Contains("Scribe_Values.Look(ref galeTick, \"galeTick\", -1);"), "binding: a span's gale tick is saved");
            C(body.Contains("la.galeTick = now;") && body.Contains("lb.galeTick = now;"), "binding: a snap writes its tick on both ends of the span");
            C(body.Contains("lastGaleSnap = Math.Max(lastGaleSnap, l.galeTick);") && body.Contains("int before = lastGaleSnap;") &&
              body.Contains("GaleRule.LetterDue(gale.Since, before, now)"), "binding: the last snap is read back from the spans after a load and is what the letter rule is given");
        }
    }
}
