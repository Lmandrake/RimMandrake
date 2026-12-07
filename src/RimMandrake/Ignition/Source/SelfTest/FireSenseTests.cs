// Offline tests of Fire sense and Meal before fire duty (Ignition 0.2.0, bar fire_sense; moved from Pyrelands
// T_SCENARIO_FIRE_NO_FLEE and T_SCENARIO_FIRE_DUTY onto Ignition's shipped kernel).
// Bar: "A person steps off ground that the fire has reached or is about to reach instead of standing in it, and a
// starving colonist eats before taking fire duty."
using System;
using System.Collections.Generic;
using System.IO;
using System.Xml;

namespace RimMandrake.Ignition.SelfTest
{
    internal static class FireSenseTests
    {
        public static string DefsDir;

        /// <summary>A step-away destination leads away from the fire: it is farther from every fire than the pawn is, and the
        /// straight walk to it crosses no fire cell (judge look LOOK-Ignition-blind_round-1: a destination on the far side of
        /// the fire, clear of it, passed).</summary>
        private static bool LeadsAway(int px, int pz, Cell2 dest, IReadOnlyList<Cell2> fires, out string why)
        {
            foreach (Cell2 f in fires)
            {
                double from = Math.Sqrt((px - f.X) * (px - f.X) + (pz - f.Y) * (pz - f.Y));
                double to = Math.Sqrt((dest.X - f.X) * (dest.X - f.X) + (dest.Y - f.Y) * (dest.Y - f.Y));
                if (!(to > from)) { why = $"dest ({dest.X},{dest.Y}) is {to:F2} from the fire at ({f.X},{f.Y}), the pawn {from:F2}"; return false; }
            }
            int steps = 4 * Math.Max(Math.Abs(dest.X - px), Math.Abs(dest.Y - pz)) + 1;
            for (int i = 1; i <= steps; i++)
            {
                double u = i / (double)steps;
                int cx = (int)Math.Round(px + (dest.X - px) * u), cz = (int)Math.Round(pz + (dest.Y - pz) * u);
                foreach (Cell2 f in fires)
                    if (cx == f.X && cz == f.Y) { why = $"the walk to ({dest.X},{dest.Y}) crosses the fire at ({f.X},{f.Y})"; return false; }
            }
            why = $"dest ({dest.X},{dest.Y})";
            return true;
        }

        public static void Run(TestRunner t)
        {
            t.RunCase("fire_sense/step_away_gate_regimes_and_exemptions", () =>
            {
                // Ready walking colonist beside fire -> StepAway
                TestRunner.AssertEqual(RM_StepAwayVerdict.StepAway,
                    RM_FireSenseKernel.StepAwayGate(true, true, true, false, false, false, true, false, false, false, false, true),
                    "walking colonist beside fire steps away");
                // Downed colonist who can crawl -> CrawlAway
                TestRunner.AssertEqual(RM_StepAwayVerdict.CrawlAway,
                    RM_FireSenseKernel.StepAwayGate(true, true, true, false, true, true, true, false, false, false, false, true),
                    "downed crawler crawls away");
                // Downed colonist who cannot crawl -> SkipCannotCrawl
                TestRunner.AssertEqual(RM_StepAwayVerdict.SkipCannotCrawl,
                    RM_FireSenseKernel.StepAwayGate(true, true, true, false, true, false, true, false, false, false, false, true),
                    "immobile downed colonist skipped");
                // Switch off -> SkipDisabled
                TestRunner.AssertEqual(RM_StepAwayVerdict.SkipDisabled,
                    RM_FireSenseKernel.StepAwayGate(false, true, true, false, false, false, true, false, false, false, false, true),
                    "switch off disables step away");
                // Sprayer carrier aiming at fire -> SkipAimingSprayer (do not cancel warmup)
                TestRunner.AssertEqual(RM_StepAwayVerdict.SkipAimingSprayer,
                    RM_FireSenseKernel.StepAwayGate(true, true, true, false, false, false, true, false, false, false, true, true),
                    "sprayer carrier aiming at fire is not interrupted");
                // Drafted, firefighting/exempt, carrying pawn, player-forced, hostile, no fire, no threat
                TestRunner.AssertEqual(RM_StepAwayVerdict.SkipDrafted,
                    RM_FireSenseKernel.StepAwayGate(true, true, true, true, false, false, true, false, false, false, false, true), "drafted skipped");
                TestRunner.AssertEqual(RM_StepAwayVerdict.SkipExemptJob,
                    RM_FireSenseKernel.StepAwayGate(true, true, true, false, false, false, true, true, false, false, false, true), "exempt job skipped");
                TestRunner.AssertEqual(RM_StepAwayVerdict.SkipCarryingPawn,
                    RM_FireSenseKernel.StepAwayGate(true, true, true, false, false, false, true, false, true, false, false, true), "carrying pawn skipped");
                TestRunner.AssertEqual(RM_StepAwayVerdict.SkipPlayerForced,
                    RM_FireSenseKernel.StepAwayGate(true, true, true, false, false, false, true, false, false, true, false, true), "player forced skipped");
                TestRunner.AssertEqual(RM_StepAwayVerdict.SkipHostileOrFactionless,
                    RM_FireSenseKernel.StepAwayGate(true, true, true, false, false, false, false, false, false, false, false, true), "hostile skipped");
                TestRunner.AssertEqual(RM_StepAwayVerdict.SkipNoThreat,
                    RM_FireSenseKernel.StepAwayGate(true, true, true, false, false, false, true, false, false, false, false, false), "no threat skipped");
                Console.WriteLine("  fire_sense/step_away_gate_regimes_and_exemptions: 11 gate regimes verified");
            });

            t.RunCase("fire_sense/wall_shields_and_upwind_fire_about_to_reach_threatens", () =>
            {
                WindSample calm = new WindSample(0.0, 0.0);
                WindSample eastWind = new WindSample(3.0, 0.0); // blows toward +x
                // Same cell & 8-neighbour in same room threaten even in calm.
                TestRunner.AssertTrue(RM_FireSenseKernel.IsThreateningFire(10, 10, 1, 10, 10, 1, calm), "own cell threatens");
                TestRunner.AssertTrue(RM_FireSenseKernel.IsThreateningFire(10, 10, 1, 9, 10, 1, calm), "adjacent cell threatens");
                // Wall separating rooms shields the pawn even 1 cell away.
                TestRunner.AssertTrue(!RM_FireSenseKernel.IsThreateningFire(10, 10, 1, 9, 10, 2, eastWind, true), "fire across a room wall does not threaten");
                // Freestanding outdoor wall (same room id on both sides, lineClear=false) shields pawn from 2-cell upwind fire.
                TestRunner.AssertTrue(!RM_FireSenseKernel.IsThreateningFire(10, 10, 1, 8, 10, 1, eastWind, false), "fire behind a freestanding wall (blocked LOS) does not threaten");
                // Fire 2 cells upwind in blowing wind is about to reach pawn -> threatens!
                TestRunner.AssertTrue(RM_FireSenseKernel.IsThreateningFire(10, 10, 1, 8, 10, 1, eastWind, true), "fire 2 cells upwind in wind threatens");
                // Fire 2 cells downwind (blowing away) does not trigger the 2-cell upwind rule.
                TestRunner.AssertTrue(!RM_FireSenseKernel.IsThreateningFire(10, 10, 1, 12, 10, 1, eastWind), "fire 2 cells downwind does not threaten");
                // Fire 2 cells away in calm does not trigger the wind-approach rule.
                TestRunner.AssertTrue(!RM_FireSenseKernel.IsThreateningFire(10, 10, 1, 8, 10, 1, calm), "fire 2 cells away in calm does not threaten");
                Console.WriteLine("  fire_sense/wall_shields_and_upwind_fire_about_to_reach_threatens: 6 geometry/wind cases verified");
            });

            t.RunCase("fire_sense/pick_step_away_dest_all_directions_and_crawler", () =>
            {
                int anglesTested = 0, worstClearOk = 0;
                for (int deg = 0; deg < 360; deg += 15)
                {
                    double rad = deg * Math.PI / 180.0;
                    int fx = 20 + (int)Math.Round(Math.Cos(rad));
                    int fz = 20 + (int)Math.Round(Math.Sin(rad));
                    var fires = new List<Cell2> { new Cell2(fx, fz) };
                    bool okWalk = RM_FireSenseKernel.PickStepAwayDest(20, 20, fires, false,
                        (x, z, clr) => Math.Sqrt((x - fx) * (x - fx) + (z - fz) * (z - fz)) >= clr,
                        out Cell2 dest);
                    TestRunner.AssertTrue(okWalk, $"angle {deg}: walking dest found");
                    double dist = Math.Sqrt((dest.X - fx) * (dest.X - fx) + (dest.Y - fz) * (dest.Y - fz));
                    TestRunner.AssertTrue(dist >= RM_FireSenseKernel.SafeClear, $"angle {deg}: dest clear of fire ({dist:F2} >= {RM_FireSenseKernel.SafeClear})");
                    TestRunner.AssertTrue(LeadsAway(20, 20, dest, fires, out string why), $"angle {deg}: the walk leads away from the fire ({why})");

                    bool okCrawl = RM_FireSenseKernel.PickStepAwayDest(20, 20, fires, true,
                        (x, z, clr) => Math.Sqrt((x - fx) * (x - fx) + (z - fz) * (z - fz)) >= clr,
                        out Cell2 cdest);
                    TestRunner.AssertTrue(okCrawl, $"angle {deg}: crawler dest found");
                    double cdist = Math.Sqrt((cdest.X - 20) * (cdest.X - 20) + (cdest.Y - 20) * (cdest.Y - 20));
                    TestRunner.AssertTrue(cdist <= 5.0, $"angle {deg}: crawler dest stays nearby ({cdist:F2} <= 5)");
                    TestRunner.AssertTrue(LeadsAway(20, 20, cdest, fires, out string cwhy), $"angle {deg}: the crawl leads away from the fire ({cwhy})");
                    anglesTested++;
                    worstClearOk++;
                }
                // Blocked straight-back corridor still finds a flank cell.
                var westFire = new List<Cell2> { new Cell2(19, 20) };
                bool flank = RM_FireSenseKernel.PickStepAwayDest(20, 20, westFire, false,
                    (x, z, clr) => z != 20 && Math.Sqrt((x - 19) * (x - 19) + (z - 20) * (z - 20)) >= clr,
                    out Cell2 fdest);
                TestRunner.AssertTrue(flank && fdest.Y != 20, "blocked straight retreat fans out to flank");
                TestRunner.AssertTrue(LeadsAway(20, 20, fdest, westFire, out string fwhy), $"the flank leads away from the fire ({fwhy})");
                Console.WriteLine($"  fire_sense/pick_step_away_dest_all_directions_and_crawler: {anglesTested} angles + flank verified ({worstClearOk} clear)");
            });

            t.RunCase("fire_sense/wander_avoidance_and_meal_before_fire_duty", () =>
            {
                // Wander blocks near fire up to tryIndex 19, relaxes at 20, off when disabled or no fire.
                TestRunner.AssertTrue(RM_FireSenseKernel.ShouldBlockWander(true, true, true, 0, true), "blocks wander near fire");
                TestRunner.AssertTrue(RM_FireSenseKernel.ShouldBlockWander(true, true, true, 19, true), "still blocks at try 19");
                TestRunner.AssertTrue(!RM_FireSenseKernel.ShouldBlockWander(true, true, true, 20, true), "relaxes at try 20");
                TestRunner.AssertTrue(!RM_FireSenseKernel.ShouldBlockWander(false, true, true, 0, true), "off when fireSenseEnabled is false");
                TestRunner.AssertTrue(!RM_FireSenseKernel.ShouldBlockWander(true, false, true, 0, true), "off when map has no fire");
                TestRunner.AssertTrue(!RM_FireSenseKernel.ShouldBlockWander(true, true, false, 0, true), "humanlike only");

                // Meal before fire duty: exhaustive 32-state truth table (any map with fire, no biome gate).
                int eatCount = 0;
                for (int mask = 0; mask < 32; mask++)
                {
                    bool en = (mask & 1) != 0;
                    bool fire = (mask & 2) != 0;
                    bool col = (mask & 4) != 0;
                    bool drafted = (mask & 8) != 0;
                    bool hungry = (mask & 16) != 0;
                    bool got = RM_FireSenseKernel.ShouldEatBeforeFireDuty(en, fire, col, drafted, hungry);
                    bool want = en && fire && col && !drafted && hungry;
                    TestRunner.AssertEqual(want, got, $"meal mask={mask}");
                    if (got) eatCount++;
                }
                TestRunner.AssertEqual(1, eatCount, "exactly 1 of 32 states triggers meal before fire duty");
                Console.WriteLine("  fire_sense/wander_avoidance_and_meal_before_fire_duty: 6 wander + 32 meal states verified");
            });

            t.RunCase("fire_sense/shipped_defs_and_thinktree_wiring", () =>
            {
                string dir = DefsDir;
                if (string.IsNullOrEmpty(dir))
                    dir = Path.GetFullPath(Path.Combine("src", "RimMandrake", "Ignition", "Defs"));
                string modRoot = Path.GetDirectoryName(dir);

                var jobs = new XmlDocument();
                jobs.Load(Path.Combine(dir, "JobDefs", "RM_Ignition_Jobs.xml"));
                TestRunner.AssertTrue(jobs.SelectSingleNode("/Defs/JobDef[defName='RM_IgnitionStepAwayFromFire']") != null,
                    "RM_IgnitionStepAwayFromFire JobDef present");

                string eatPath = Path.Combine(dir, "ThinkTreeDefs", "RM_Ignition_EatBeforeFireDuty.xml");
                TestRunner.AssertTrue(File.Exists(eatPath), $"RM_Ignition_EatBeforeFireDuty.xml exists at {eatPath}");
                var eat = new XmlDocument();
                eat.Load(eatPath);
                TestRunner.AssertEqual("Humanlike_PostDuty",
                    eat.SelectSingleNode("/Defs/ThinkTreeDef[defName='RM_IgnitionEatBeforeFireDuty']/insertTag")?.InnerText?.Trim(),
                    "eat-before-fire-duty inserts at Humanlike_PostDuty (above emergency fire work)");
                TestRunner.AssertEqual("UrgentlyHungry",
                    eat.SelectSingleNode("//li[@Class='JobGiver_GetFood']/minCategory")?.InnerText?.Trim(),
                    "eat-before-fire-duty fires at UrgentlyHungry");

                // The step-away job giver runs only while the patch inserts it into HumanlikeConstant: the patch file must be
                // there and its live operation (an XML comment is no operation) must insert the job giver (judge look
                // LOOK-Ignition-blind_round-1: a missing file and a commented-out operation both passed the text search).
                string patchPath = Path.Combine(modRoot, "Patches", "RM_Ignition_StepAwayFromFire.xml");
                TestRunner.AssertTrue(File.Exists(patchPath), $"the step-away patch is shipped at {patchPath}");
                var patch = new XmlDocument();
                patch.Load(patchPath);
                bool inserted = false;
                foreach (XmlNode op in patch.SelectNodes("/Patch/Operation[@Class='PatchOperationInsert']"))
                {
                    string xpath = op.SelectSingleNode("xpath")?.InnerText ?? "";
                    bool giver = op.SelectSingleNode("value/li[@Class='RimMandrake.Ignition.JobGiver_RM_IgnitionStepAwayFromFire']") != null;
                    if (giver && xpath.Contains("ThinkTreeDef[defName=\"HumanlikeConstant\"]")) inserted = true;
                }
                TestRunner.AssertTrue(inserted, "a live PatchOperationInsert puts JobGiver_RM_IgnitionStepAwayFromFire into HumanlikeConstant");
                Console.WriteLine("  fire_sense/shipped_defs_and_thinktree_wiring: JobDef, ThinkTreeDef, and Patch verified");
            });
        }
    }
}
