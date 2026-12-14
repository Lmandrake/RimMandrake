// hidden_body_shows_still_sign (FlowWorks 0.2.0, offline decider T_UNDER_LIQUID_SIGN_OFFLINE, prefix UnderLiquidSign):
// "A body hidden under tar or another opaque liquid shows a still sign over it, a person's and an animal's alike,
// and a living pawn under the liquid shows its own different sign."
//
// THE RANGE (what the game can vary for this bar), written before runtime wiring:
//   - hidden: true, false; isCorpse: true, false; isHumanlike: true (person), false (animal);
//   - clarity: 0.0 (opaque: tar, oil, blood), 0.01, 0.25, 0.45 (clear water), 1.0;
//   - bodySize: 0.2 (hare) .. 3.0 (muffalo/thrumbo).
// LEFT OUT, and why: on-screen capture of the still sign over tar vs clear water (live scene scene_hidden_body_sign).
using System;
using System.IO;

namespace RimMandrake.FlowWorks.SelfTest
{
    internal static class UnderLiquidSignChecks
    {
        private static void Assert(bool ok, string msg)
        {
            if (!ok) throw new Exception(msg);
        }

        private static void Report(string what, int worst, int limit, int count, string first)
        {
            Console.WriteLine("        " + what + ": worst " + worst + ", limit " + limit + ", cases " + count + (first == null ? "" : "; first: " + first));
            Assert(worst <= limit, what + ": worst " + worst + " over limit " + limit + " in " + count + " cases" + (first == null ? "" : "; first: " + first));
        }

        private static string Src(params string[] rel) => RiverSwitchFlipChecks.Src(Path.Combine(rel));

        public static void Run(Action<string, Action> Case)
        {
            Case("UnderLiquidSign_choice_and_scale_sweep", () =>
            {
                int bad = 0, n = 0;
                string first = null;
                float[] clarities = { 0f, 0.01f, 0.25f, 0.45f, 1.0f };
                foreach (bool hidden in new[] { false, true })
                {
                    foreach (bool corpse in new[] { false, true })
                    {
                        foreach (bool human in new[] { false, true })
                        {
                            foreach (float c in clarities)
                            {
                                n++;
                                UnderLiquidSignKind got = RM_UnderLiquidSignMath.Choose(hidden, corpse, human, c);
                                UnderLiquidSignKind want = (!hidden || c > 0f)
                                    ? UnderLiquidSignKind.None
                                    : (corpse ? UnderLiquidSignKind.StillBody : UnderLiquidSignKind.LivingBubbles);
                                if (got != want)
                                { bad++; first ??= $"hidden={hidden} corpse={corpse} human={human} c={c}: got {got}, want {want}"; }
                            }
                        }
                    }
                }
                // Distinct signs: living != corpse, human corpse == animal corpse
                n++;
                var hCorpse = RM_UnderLiquidSignMath.Choose(true, true, true, 0f);
                var aCorpse = RM_UnderLiquidSignMath.Choose(true, true, false, 0f);
                var living = RM_UnderLiquidSignMath.Choose(true, false, true, 0f);
                if (hCorpse != UnderLiquidSignKind.StillBody || aCorpse != UnderLiquidSignKind.StillBody || living != UnderLiquidSignKind.LivingBubbles || hCorpse == living)
                { bad++; first ??= $"sign distinction broken: hCorpse={hCorpse} aCorpse={aCorpse} living={living}"; }

                foreach (float bs in new[] { 0.2f, 0.5f, 1.0f, 2.0f, 3.0f })
                {
                    n++;
                    float sc = RM_UnderLiquidSignMath.StillSignScale(bs);
                    if (sc < 0.65f || sc > 1.45f) { bad++; first ??= $"scale({bs})={sc} out of bounds"; }
                }
                Report("under-liquid sign choice and scale sweep", bad, 0, n, first);
            });

            Case("UnderLiquidSign_runtime_wiring", () =>
            {
                int bad = 0, n = 0;
                string first = null;
                void Need(bool ok, string why) { n++; if (!ok) { bad++; first ??= why; } }

                string sub = Src("Superdeep", "RM_SubmergeDraw.cs");
                Need(sub.Contains("RM_UnderLiquidSignMath.Choose"), "RM_SubmergeDraw does not call RM_UnderLiquidSignMath.Choose");
                Need(sub.Contains("RM_UnderLiquidSignMath.StillSignTexPath"), "RM_SubmergeDraw does not load StillSignTexPath");
                Need(sub.Contains("RM_UnderLiquidSignMath.LivingFrothTexPath") && sub.Contains("RM_UnderLiquidSignMath.LivingBubbleTexPath"),
                    "RM_SubmergeDraw does not load LivingFrothTexPath / LivingBubbleTexPath");
                Need(sub.Contains("DrawHiddenBodySign"), "RM_SubmergeDraw missing DrawHiddenBodySign for corpse path");
                Need(sub.Contains("DrawLivingUnderLiquidSign"), "RM_SubmergeDraw missing DrawLivingUnderLiquidSign for living pawn path");
                Need(sub.Contains("ProofHiddenBodySigns"), "RM_SubmergeDraw missing ProofHiddenBodySigns");

                string csproj = Src("RimMandrake_FlowWorks.csproj");
                Need(csproj.Contains("Superdeep\\RM_UnderLiquidSignMath.cs"), "RM_UnderLiquidSignMath.cs missing from mod csproj");

                Report("under-liquid still sign runtime wiring", bad, 0, n, first);
            });
        }
    }
}
