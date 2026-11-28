// RIMMANDRAKE_BREAK_LADDER_UNDER_HEAVY_CLIMBER_LETTER_AND_CRUNCH (owner 2026-11-28): "To help avoid absurdities ladders should
// have max weight supported. Any creature attempting to use a ladder above this weight destroys the ladder with a letter and a
// crunching noise. This should include gaunt humanoids in heavy armor and gear as well as your elephant example."
// The pure half is RM_LadderWeightMath.cs; the Verse half is RM_LadderWeight.cs. Each case has a can-fail.
// The masses below are the 1.6 defs' own (read 2026-11-28 from Data/*/Defs): a pawn's Mass stat is 60 x body size
// (BasePawn / Human statBases Mass 60, StatPart_BodySize) plus StatPart_GearAndInventoryMass; marine armor 12, marine helmet
// 1.5, cataphract armor 15, cataphract helmet 2, flak vest 4, T-shirt 0.25, pants 0.5, assault rifle 3.5, granite chunk 25;
// body size elephant 4, thrumbo 4, muffalo 2.4, husky 0.86, child 0.35 (HumanlikeChild bodySizeFactor), centipede 3.
// NOT proven here: the live break (scene ladder_weight_break, FlowWorks test table).
using System;
using System.Collections.Generic;
using System.IO;

namespace RimMandrake.FlowWorks.SelfTest
{
    internal static class LadderWeightChecks
    {
        private static void Assert(bool ok, string msg)
        {
            if (!ok) throw new Exception(msg);
        }

        private static string Src(params string[] rel) => RiverSwitchFlipChecks.Src(Path.Combine(rel));

        private const float Limit = RM_LadderWeightMath.DefaultLimitKg;

        private static bool Breaks(float body, float gear = 0f, float carried = 0f, bool countCarried = false, bool on = true,
            float limit = Limit)
        {
            return RM_LadderWeightMath.Breaks(on, limit, RM_LadderWeightMath.ClimberKg(body, gear, carried, countCarried));
        }

        private sealed class Sink : RM_LadderWeightMath.IBreakSink
        {
            public int destroyed, kept, sounds;
            public readonly List<string> letters = new List<string>();
            public void DestroyLadder() => destroyed++;
            public void KeepPawnOnItsSide() => kept++;
            public void PlayCrunch() => sounds++;
            public void SendLetter(string label, string text) => letters.Add(label + "|" + text);
        }

        public static void Run(Action<string, Action> Case)
        {
            Case("LadderWeight_limit_edge", () =>
            {
                Assert(!Breaks(Limit), "a climber exactly at the limit climbs");
                Assert(Breaks(Limit + 1f), "can-fail: a climber 1 kg over the limit breaks the ladder");
                Assert(!Breaks(99f, limit: 100f) && Breaks(101f, limit: 100f), "the limit is the setting's number, not a constant");
            });
            Case("LadderWeight_default_lines", () =>
            {
                float clothes = 0.25f + 0.5f, rifle = 3.5f;
                // Retuned by the owner, 2026-11-28: "an armored human should not break it; an armored GIANT human should. Set the
                // weight limit above any normal sized human in battle gear, or a human carrying a stone." (was 75 kg: marine and
                // cataphract armor broke a ladder)
                // an ordinary colonist: T-shirt, pants, flak vest, assault rifle, hauling a granite chunk in the hands
                Assert(!Breaks(60f, clothes + 4f + rifle, 25f), "an ordinary colonist with a rifle and a flak vest, carrying a chunk, climbs");
                Assert(!Breaks(60f, clothes + 4f + rifle, 25f, countCarried: true), "the same colonist climbs with the stone in the hands counted (93 kg)");
                Assert(!Breaks(60f, clothes + 4f + rifle), "the same colonist without the chunk climbs");
                Assert(!Breaks(60f, clothes + 12f + 1.5f + rifle), "a normal-sized human in marine armor and helmet with a rifle climbs");
                Assert(!Breaks(60f, clothes + 15f + 2f + rifle), "a normal-sized human in cataphract armor and helmet with a rifle climbs");
                Assert(Breaks(60f * 1.25f, clothes + 15f + 2f + rifle), "can-fail: a giant human (body size 1.25) in cataphract armor breaks it");
                Assert(Breaks(60f * 1.5f, clothes + 12f + 1.5f + rifle), "can-fail: a giant human (body size 1.5) in marine armor breaks it");
                Assert(Breaks(60f * 4f) && Breaks(60f * 2.4f), "can-fail: an elephant or thrumbo (240 kg) and a muffalo (144 kg) break it");
                Assert(!Breaks(60f * 0.86f), "a husky (51.6 kg) does not");
                Assert(!Breaks(60f * 0.35f, clothes), "a human child does not");
                Assert(Breaks(60f * 3f) && !Breaks(60f, 2f), "a mechanoid by the same sum: a centipede breaks it, a lancer does not");
                Assert(Limit >= 60f + clothes + 15f + 2f + rifle && Limit >= 60f + clothes + 4f + rifle + 25f
                    && Limit < 60f * 1.25f + clothes + 15f + 2f + rifle,
                    "the default lies above every normal-sized human in battle gear and a colonist carrying a stone, and below an armored giant");
            });
            Case("LadderWeight_gear_and_carried_count", () =>
            {
                Assert(!Breaks(60f, 10f), "body and light gear climb");
                Assert(Breaks(60f, 40f), "can-fail: gear and inventory count in the sum");
                Assert(Math.Abs(RM_LadderWeightMath.ClimberKg(60f, 20f, 30f, true) - 110f) < 1e-3f, "with the setting on, the carried thing counts");
                Assert(Breaks(60f, 0.75f, 60.75f, countCarried: true), "can-fail: carried counted, a rescuer carrying a colonist breaks it");
                Assert(!Breaks(60f, 0.75f, 60.75f, countCarried: false), "by default the thing in the hands does not count (rescues, hauls)");
                Assert(Math.Abs(RM_LadderWeightMath.ClimberKg(60f, -1f, -5f, true) - 60f) < 1e-3f, "a negative reading counts as nothing");
            });
            Case("LadderWeight_switch_off", () =>
            {
                Assert(!Breaks(1000f, 50f, 100f, true, on: false), "can-fail: the switch off, no ladder ever breaks");
                Assert(!RM_LadderWeightMath.HeavyTries(false, Limit, 240f, -1), "the switch off, a heavy creature does not try a ladder");
                var s = new Sink();
                Assert(!RM_LadderWeightMath.TryBreak(false, Limit, 240f, 0f, 0f, false, true, "Ellie", "wooden ladder", s), "off: no break");
                Assert(s.destroyed == 0 && s.letters.Count == 0 && s.sounds == 0 && s.kept == 0, "off: the sink is untouched");
            });
            Case("LadderWeight_break_outcome", () =>
            {
                var s = new Sink();
                Assert(RM_LadderWeightMath.TryBreak(true, Limit, 90f, 20.25f, 0f, false, true, "Hawk", "wooden ladder", s),
                    "can-fail: the giant in cataphract armor breaks it");
                Assert(s.destroyed == 1, "the ladder is destroyed once");
                Assert(s.kept == 1, "the pawn stays on the side it started");
                Assert(s.sounds == 1, "one crunch");
                Assert(s.letters.Count == 1, "one letter");
                string l = s.letters[0];
                Assert(l.Contains("Hawk") && l.Contains("too heavy") && l.Contains("broke") && l.Contains("wooden ladder"),
                    "the letter names the pawn and says it was too heavy and broke the ladder: " + l);
                var fog = new Sink();
                Assert(RM_LadderWeightMath.TryBreak(true, Limit, 240f, 0f, 0f, false, false, "an elephant", "portable ladder", fog), "fogged: breaks");
                Assert(fog.destroyed == 1 && fog.kept == 1 && fog.sounds == 1 && fog.letters.Count == 0,
                    "can-fail: under fog the ladder breaks with its crunch but sends no letter");
                var light = new Sink();
                Assert(!RM_LadderWeightMath.TryBreak(true, Limit, 60f, 8f, 25f, false, true, "Bo", "wooden ladder", light), "light: no break");
                Assert(light.destroyed == 0 && light.letters.Count == 0 && light.sounds == 0 && light.kept == 0, "light: untouched");
            });
            Case("LadderWeight_heavy_tries", () =>
            {
                Assert(RM_LadderWeightMath.HeavyTries(true, Limit, 240f, -1), "can-fail: an elephant over the limit tries a ladder");
                Assert(!RM_LadderWeightMath.HeavyTries(true, Limit, 51.6f, -1), "a dog under the limit does not (it cannot climb)");
                Assert(!RM_LadderWeightMath.HeavyTries(true, Limit, 240f, 0), "a per-creature never-climbs judgment still stands");
            });
            Case("LadderWeight_steel_never_breaks", () =>
            {
                // the owner, 2026-11-28: "The Steel Ladder should NOT BREAK from weight. Period."
                Assert(!RM_LadderWeightMath.LadderCanBreak(true), "can-fail: a steel ladder never breaks from weight");
                Assert(RM_LadderWeightMath.LadderCanBreak(false), "a wooden or portable ladder can break");
                string w = Src("Superdeep", "RM_LadderWeight.cs");
                RiverSwitchFlipChecks.Has(w, @"RM_LadderWeightMath\.LadderCanBreak\(ladder\.def == RimMandrakeFlowWorks_DefOf\.RM_LadderSteel\)",
                    "the live break asks the rule, with the steel ladder's def");
                string u = Src("Superdeep", "RM_LadderUtility.cs");
                RiverSwitchFlipChecks.Has(u, @"RM_LadderSteel && !RM_LadderParity\.ClimbEligibleByBody\(p\)",
                    "a steel ladder gives no way to a creature that only tries a ladder because it is too heavy");
            });
            Case("LadderWeight_wiring", () =>
            {
                string w = Src("Superdeep", "RM_LadderWeight.cs");
                RiverSwitchFlipChecks.Has(w, @"\[HarmonyPatch\(typeof\(Pawn_PathFollower\), ""SetupMoveIntoNextCell""\)\]",
                    "the pit step is checked where the pawn starts to climb or descend");
                RiverSwitchFlipChecks.Has(w, @"RM_LadderWeightMath\.TryBreak\(", "the live break is the tested rule");
                RiverSwitchFlipChecks.Has(w, @"MassUtility\.GearAndInventoryMass\(", "gear and inventory read from the game");
                RiverSwitchFlipChecks.Has(w, @"StatDefOf\.Mass", "body mass read from the game's Mass stat");
                RiverSwitchFlipChecks.Has(w, @"carryTracker", "the thing in the hands read from the carry tracker");
                RiverSwitchFlipChecks.Has(w, @"ResetToCurrentPosition\(\)", "the pawn stays where it started and plans again");
                string c = Src("Superdeep", "RM_WallClimb.cs");
                RiverSwitchFlipChecks.Has(c, @"RM_LadderWeight\.BreaksUnder\(pawn, ", "a ladder over a wall is checked at the climb");
                string a = Src("Superdeep", "RM_PitAccess.cs");
                RiverSwitchFlipChecks.Has(a, @"!downed && RM_LadderWeight\.TooHeavy\(p\)",
                    "no rescue ladder for a colonist on his feet who would break it at once");
                string p = Src("Superdeep", "RM_LadderParity.cs");
                RiverSwitchFlipChecks.Has(p, @"RM_LadderWeight\.HeavyTries\(p", "a heavy creature tries a ladder (ClimbEligible)");
                foreach (string f in new[] { "ladderWeightLimitOn", "ladderWeightLimitKg", "ladderWeightCountsCarried", "ladderHeavyCreaturesTry" })
                {
                    Assert(p.Contains("ref " + f + ", \"" + f + "\""), "scribed setting " + f);
                }
                string csproj = Src("RimMandrake_FlowWorks.csproj");
                Assert(csproj.Contains("Superdeep\\RM_LadderWeight.cs") && csproj.Contains("Superdeep\\RM_LadderWeightMath.cs"), "compiled");
            });
        }
    }
}
