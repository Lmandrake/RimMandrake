// PIT_RULES_REWIRE_RELATIVE_NOT_ABSOLUTE (plan P7 of FLOWWORKS_DEPTH_REBUILD_ONE_BIG_DIG). Owner R7 (2026-10-17, by card):
// "The four rules keyed to 2 m deep (drowning, fall damage, spikes, shooting) → relative to the height difference", plus
// pit rooms by person-band pocket without the 2 m clause. Forms: the plan's veto-able defaults V2-V6. Arithmetic is the
// PRODUCTION Verse-free code (RM_RelativeRulesMath, RM_PocketGridMath, RM_PitTrapMath); the Verse-bound wiring is read from
// production source. Scenes: the 4/7/7/4 square, an 8 m drop, a ledge 3 m inside a 7 m core, water over a ledge.
using System;
using System.Diagnostics;
using System.IO;

namespace RimMandrake.FlowWorks.SelfTest
{
    internal static class RelativeRulesChecks
    {
        private static void Assert(bool ok, string msg)
        {
            if (!ok) throw new Exception(msg);
        }

        /// <summary>Melee across a cardinal step by a body of this size, through the production rule and the production climb limit.</summary>
        private static bool Reach(float size, int from, int to, bool ramp = false, bool free = false)
        {
            return RM_PitRoomMath.MeleeReaches(true, from, to, RM_PitTrapMath.ClimbLimit(size), false, 0, 0, ramp, free);
        }

        private static int PersonK => RM_PitTrapMath.ClimbLimit(1f);

        /// <summary>A w×h depth grid (notches); out of bounds answers -1 (TallestWallOver skips it) or 0 (shot rule).</summary>
        private sealed class Grid
        {
            public readonly int w, h;
            public readonly byte[] d;

            public Grid(int w, int h)
            {
                this.w = w;
                this.h = h;
                d = new byte[w * h];
            }

            public void Fill(int x0, int z0, int x1, int z1, int depth)
            {
                for (int z = z0; z <= z1; z++)
                    for (int x = x0; x <= x1; x++)
                        d[z * w + x] = (byte)depth;
            }

            public int At(int x, int z) => x < 0 || z < 0 || x >= w || z >= h ? -1 : d[z * w + x];

            public int Shot(int x, int z) => x < 0 || z < 0 || x >= w || z >= h ? 0 : d[z * w + x];

            public bool Blocked(int sx, int sz, int tx, int tz, int cliff = 4) => RM_RelativeRulesMath.ShotBlocked(Shot, sx, sz, tx, tz, cliff);
        }

        /// <summary>The 4/7/7/4 square at (x0, z0): ring 12 squares at 4 m (8 notches), core 2×2 at 7 m (14).</summary>
        private static void Square4774(Grid g, int x0, int z0)
        {
            g.Fill(x0, z0, x0 + 3, z0 + 3, 8);
            g.Fill(x0 + 1, z0 + 1, x0 + 2, z0 + 2, 14);
        }

        public static void Run(Action<string, Action> Case)
        {
            const int Person = 2;

            // RIMMANDRAKE_TRACE_FLOWWORKS_AWAKE_PRISONER_MEAL_SKIPPED_ONE_RUN_IN_TWO: vanilla never hand-feeds a STANDING pawn
            // (FeedPatientUtility.ShouldBeFed's first rule), and DeliverFood refuses anyone ShouldBeFed says yes to. A pit prisoner
            // who got up with tended, healing wounds (ShouldSeekMedicalRest) was told "hand-fed" while walking, so no warden
            // brought food (visit 5, sc_hole_prison run 1: tended 4, GotoWander). Range: every lip care, food allowed, downed,
            // standing and medical-rest combination (32 cases).
            Case("PitRoom_standing_prisoner_gets_food_brought_not_hand_fed", () =>
            {
                int cases = 0;
                foreach (bool lip in new[] { false, true })
                foreach (bool food in new[] { false, true })
                foreach (bool downed in new[] { false, true })
                foreach (bool standing in new[] { false, true })
                foreach (bool rest in new[] { false, true })
                {
                    cases++;
                    bool v = RM_PitRoomMath.HandFedInPit(lip, food, downed, standing, rest);
                    bool want = lip && food && (downed || (!standing && rest));
                    Assert(v == want, "lip " + lip + " food " + food + " downed " + downed + " standing " + standing + " rest " + rest + ": " + v);
                }
                Assert(!RM_PitRoomMath.HandFedInPit(true, true, false, true, true), "the visit-5 prisoner: standing, healing, gets food brought");
                Console.WriteLine("      hand-fed rule: " + cases + " cases");
                string care = RiverSwitchFlipChecks.Src("Superdeep/RM_PitPrisonCare.cs");
                RiverSwitchFlipChecks.Has(care, @"RM_PitPrisonCare\.LipCare\(p\) && RM_PitRoomMath\.HandFedInPit\(true, p\.guest\.CanBeBroughtFood, p\.Downed, p\.GetPosture\(\) == PawnPosture\.Standing, HealthAIUtility\.ShouldSeekMedicalRest\(p\)\)",
                    "the ShouldBeFed postfix reads the hand-fed rule with the pawn's posture");
            });

            Case("PitRoom_depth_three_metres_scaled_by_body_height", () =>
            {
                // PIT_ROOM_TUNE_TALL_FOLK_DIG_DEEPER (owner card 2026-10-18): 3.0 m for a person, scaled by height
                Assert(RM_PitRoomMath.DefaultRoomDepthMetres == 3.0f && RM_PitRoomMath.ReferenceHeightMetres == RM_RelativeRulesMath.HeightMetres(2),
                    "the person figure is 3.0 m for the 1.75 m person band");
                Assert(Math.Abs(RM_PitRoomMath.RoomDepthMetresFor(3f, 1.75f) - 3f) < 1e-4f, "a person: 3.0 m");
                Assert(Math.Abs(RM_PitRoomMath.RoomDepthMetresFor(3f, 3.5f) - 6f) < 1e-4f, "twice the height, twice the depth");
                Assert(RM_PitRoomMath.RoomDepthMetresFor(3f, 0.5f) < 1f, "a small creature needs under a metre");
                Assert(RM_PitRoomMath.RoomDepthMetresFor(0f, 3.5f) == 0f && RM_PitRoomMath.DeepEnoughFor(0f, 0f, 3.5f), "0 = any depth");
                Assert(RM_PitRoomMath.DeepEnoughFor(3f, 3f, 1.75f) && !RM_PitRoomMath.DeepEnoughFor(2.5f, 3f, 1.75f), "a person: 3 m holds, 2.5 m does not");
                Assert(!RM_PitRoomMath.DeepEnoughFor(5f, 3f, 3.5f) && RM_PitRoomMath.DeepEnoughFor(6f, 3f, 3.5f), "a huge creature: 6 m, not 5");
                Assert(RM_PitRoomMath.RoomDepthMetresFor(3f, float.NaN) == 3f, "a NaN height reads as a person");
                int six = RM_RelativeRulesMath.Notches(RM_PitRoomMath.DefaultRoomDepthMetres, 0);
                Assert(six == 6 && !RM_RelativeRulesMath.PitRoomCell(true, 5, six) && RM_RelativeRulesMath.PitRoomCell(true, 6, six),
                    "the room cell test at the shipped 3.0 m: a 2.5 m pocket is no room, 3.0 m is");
                string rooms = RiverSwitchFlipChecks.Src(Path.Combine("Superdeep", "RM_PitRooms.cs"));
                Assert(rooms.Contains("RM_SuperdeepTrap.IsHeld(target) && HoldsBySize(target)"), "capture-down asks the size-scaled depth");
                Assert(rooms.Contains("RM_PitRoomMath.DeepEnoughFor(floorMetres, RimMandrakeFlowWorksSettings.pitRoomMinDepthMetres, RM_Drowning.HeightOf(p))"),
                    "HoldsBySize reads the setting and the pawn's height");
                string set = RiverSwitchFlipChecks.Src("RimMandrakeFlowWorksMod.cs");
                Assert(set.Contains("Scribe_Values.Look(ref pitRoomMinDepthMetres, \"pitRoomMinDepthMetres\", 3f);"), "saved with the 3 m default");
            });
            Case("PitCapture_takes_from_the_rim_without_touching", () =>
            {
                // RIMMANDRAKE_HOLD_FLOWWORKS_PIT_PRISONERS_THREE_CAPTURE_FAULTS (live 2026-11-23, save TP_MOAT_STALL_FAILING_MOMENT):
                // a raider on the far row of a 2-wide drained moat, 2 squares from the warden's rim square, was never taken.
                Assert(RM_PitRoomMath.CaptureReach(true, false, false, 99f), "touching always reaches");
                Assert(RM_PitRoomMath.CaptureReach(false, true, true, 2f), "from the rim, in sight, 2 squares off: reaches (the failing moment)");
                Assert(RM_PitRoomMath.CaptureReach(false, true, true, RM_PitRoomMath.RadiusFor(RM_PitRoomMath.LipKind.Interact)), "talking range is the bound");
                Assert(!RM_PitRoomMath.CaptureReach(false, true, true, RM_PitRoomMath.RadiusFor(RM_PitRoomMath.LipKind.Interact) + 0.5f), "can-fail: past talking range");
                Assert(!RM_PitRoomMath.CaptureReach(false, false, true, 2f), "can-fail: not at the rim (the owner ruled the warden adjacent to the lip)");
                Assert(!RM_PitRoomMath.CaptureReach(false, true, false, 2f), "can-fail: no line of sight");
                string rooms = RiverSwitchFlipChecks.Src(Path.Combine("Superdeep", "RM_PitRooms.cs"));
                Assert(rooms.Contains("RM_PitRooms.CaptureGaveUp(pawn, Victim);") && rooms.Contains("\"RMFlow_CaptureDownGaveUp\".Translate("),
                    "can-fail: a capture that gives up says so");
            });
            // RIMMANDRAKE_ENACT_PIT_MELEE_REACH_EQUALS_CLIMB_SIZE_DECIDES (owner 2026-11-23): melee across a depth step works exactly
            // when the attacker's own body could climb it. Scenes: a sheer pit of a given depth (notches) beside the ground.
            Case("PitRoomReach_who_cannot_climb_out_cannot_melee_out_nor_be_meleed_by_its_size", () =>
            {
                foreach (int d in new[] { 3, 4, 5, 6, 16 })     // 1.5 m (shallower than a pit room) to 8 m: a person climbs 1 m
                {
                    Assert(!RM_PitTrapMath.StepAllowed(d, 0, PersonK), "scene: a person does not climb out of " + d * 0.5 + " m");
                    Assert(!Reach(1f, d, 0), "a raider " + d * 0.5 + " m down cannot strike the rim");
                    Assert(!Reach(1f, 0, d), "a same-size pawn on the rim cannot strike down " + d * 0.5 + " m");
                }
            });
            Case("PitRoomReach_who_climbs_the_step_melees_across_it_both_ways", () =>
            {
                foreach (int d in new[] { 1, 2 })
                {
                    Assert(Reach(1f, d, 0) && Reach(1f, 0, d), "a person strikes both ways across " + d * 0.5 + " m");
                }
                Assert(Reach(4f, 4, 0) && Reach(4f, 0, 4), "a thrumbo strikes both ways across the 2 m it climbs");
                Assert(Reach(1f, 8, 8) && Reach(1f, 0, 0), "no step: two on one floor fight as ever, however deep");
                Assert(Reach(1f, 8, 6), "a ledge 1 m above the floor is climbed, so it is reached");
                Assert(Reach(1f, 3, 0, ramp: true), "a ramp is sloping ground: those at its ends fight across it");
                Assert(Reach(1f, 16, 0, free: true), "a body no pit wall stops (a flyer, a jumper, one too wide for its pocket) reaches");
                Assert(RM_PitRoomMath.MeleeReaches(false, 16, 0, 1, false, 0, 0, false, false), "the switch off: vanilla melee");
            });
            Case("PitRoomReach_large_reaches_a_small_one_that_cannot_reach_back", () =>
            {
                Assert(Reach(4f, 0, 4) && !Reach(1f, 4, 0), "a thrumbo on the rim strikes a person 2 m down, who cannot strike back");
                Assert(Reach(2.4f, 0, 3) && !Reach(1f, 3, 0), "a muffalo on the rim strikes a person 1.5 m down, one way");
                Assert(Reach(1f, 0, 2) && !Reach(0.2f, 2, 0), "a person on the rim strikes a rat 1 m down, one way");
                Assert(Reach(4f, 4, 0) && !Reach(1f, 0, 4), "and from below: a thrumbo 2 m down strikes the rim, the person there cannot strike down");
            });
            Case("PitRoomReach_every_size_depth_and_direction_agrees_with_the_climb", () =>
            {
                int cases = 0;
                for (int b = 1; b <= 120; b++)
                {
                    float size = b * 0.05f;
                    int k = RM_PitTrapMath.ClimbLimit(size);
                    for (int from = 0; from <= 16; from++)
                    for (int to = 0; to <= 16; to++)
                    {
                        cases++;
                        bool r = Reach(size, from, to);
                        Assert(r == (from == to || RM_PitTrapMath.StepAllowed(from, to, k)), "size " + size + " " + from + "->" + to + ": reach " + r + " is not the climb");
                        Assert(r == Reach(size, to, from), "up and down agree for one body: size " + size + " " + from + "->" + to);
                        Assert(!r || Reach(size + 0.05f, from, to), "a larger body never reaches less: size " + size + " " + from + "->" + to);
                        Assert(!r || from == to || Reach(size, from, to + Math.Sign(from - to)), "reach never returns at a deeper step");
                        // a diagonal: both squares and both corners within K, as a diagonal climb is; equal depths need no step
                        for (int c = 0; c <= 16; c += 4)
                        {
                            bool d = RM_PitRoomMath.MeleeReaches(true, from, to, k, true, c, from, false, false);
                            Assert(d == (from == to || RM_PitTrapMath.DiagonalAllowed(from, to, c, from, k)), "diagonal " + from + "->" + to + " corner " + c);
                        }
                    }
                }
                Console.WriteLine("      reach = climb: " + cases + " size x step cases, each with 5 diagonals");
            });
            Case("PitRoomReach_one_criterion_called_by_the_walked_step_and_by_melee", () =>
            {
                string trap = RiverSwitchFlipChecks.Src(Path.Combine("Superdeep", "RM_SuperdeepTrap.cs"));
                string math = RiverSwitchFlipChecks.Src("RM_PitRoomMath.cs");
                string reach = RiverSwitchFlipChecks.Src(Path.Combine("Superdeep", "RM_Patch_PitLipMelee.cs"));
                RiverSwitchFlipChecks.Has(trap, @"return BodyTakesStep\(pawn, map, eng, from, fromD, next, toD, k, join, false\);", "the walked step asks the criterion");
                Assert(trap.Contains("return RM_PitTrapMath.BodyTakesStep(fromD, toD, k, diagonal, a, b, joined, bodyFree);"), "the walked step's criterion is the pure one");
                Assert(math.Contains("|| RM_PitTrapMath.BodyTakesStep(attackerD, targetD, bodyClimbLimit, diagonal, cornerAD, cornerBD, rampJoins, bodyFree);"), "melee reach asks the same pure one");
                Assert(reach.Contains("RM_PitRoomMath.MeleeReaches(true, a, t, RM_PocketGrid.NaturalClimbLimitOf(attacker), diagonal, ca, cb,"),
                    "the live melee rule reads the attacker's own climb limit, attacker's depth first");
                Assert(!math.Contains("MeleeAcrossLipDenied") && !reach.Contains("HeightOf") && !reach.Contains("pitRoomMinDepthMetres") && !reach.Contains("IsHeld(") ,
                    "no second reach formula: no body height, room depth or held test decides melee");
                Assert(reach.Contains("nameof(Pawn_MeleeVerbs.TryMeleeAttack)") && reach.Contains("RM_PitReach.Strikes(__instance.Pawn, target)"),
                    "the rule sits on the one door every hand attack uses");
                // live 2026-11-23: the patch file was written but not on the project's Compile list, so the game ran without it
                Assert(RiverSwitchFlipChecks.Src("RimMandrake_FlowWorks.csproj").Contains("<Compile Include=\"Superdeep\\RM_Patch_PitLipMelee.cs\" />"),
                    "the patch file is compiled into the mod");
            });
            Case("PitRoomReach_ladder_and_gear_change_climbing_not_reach", () =>
            {
                // design 2026-10-12 §8.1 "Ladders and ramps are steps", §8.2 the climb limit is the body's height
                int gear = RM_PitAccessMath.ClimbLimitWithGear(PersonK, true, true);
                Assert(RM_PitTrapMath.StepAllowed(6, 0, gear) || RM_PocketGridMath.BandFor(gear, RM_PitTrapMath.ClimbBands) == 0, "scene: gear climbs 3 m");
                Assert(RM_PitTrapMath.StepAllowed(6, 0, PersonK, false, true), "scene: a ladder joins a 3 m wall");
                string reach = RiverSwitchFlipChecks.Src(Path.Combine("Superdeep", "RM_Patch_PitLipMelee.cs"));
                Assert(!reach.Contains("ClimbLimitOf(attacker)") || reach.Replace("NaturalClimbLimitOf(attacker)", "").IndexOf("ClimbLimitOf(attacker)") < 0,
                    "reach never reads the limit that climbing gear raises");
                Assert(!reach.Contains("RM_ClimbJoins.ForPawn") && !reach.Contains("LadderRules") && reach.Contains("RM_ClimbJoins.RampJoins(map, eng, from, to, a, t)"),
                    "reach reads a ramp and never a ladder");
            });
            Case("PitRoomReach_a_raider_picks_only_what_it_strikes_or_walks_to", () =>
            {
                Assert(!RM_PitRoomMath.MeleeTargetWorth(true, false, false), "a held raider under a colonist it cannot strike: not picked");
                Assert(!RM_PitRoomMath.MeleeTargetWorth(false, true, false), "across a chasm it would reach if it were adjacent: not picked");
                Assert(RM_PitRoomMath.MeleeTargetWorth(true, true, false), "adjacent and in reach: picked");
                Assert(RM_PitRoomMath.MeleeTargetWorth(true, false, true), "a ramp or a ladder leads to its floor: picked, and walked to");
                string reach = RiverSwitchFlipChecks.Src(Path.Combine("Superdeep", "RM_Patch_PitLipMelee.cs"));
                Assert(reach.Contains("RM_PitReach.WalkIn(__instance.Pawn, target);") && reach.Contains("attacker.pather.StartPath(target, PathEndMode.OnCell);"),
                    "a chase that stopped at a rim it cannot strike across walks on to the target's floor");
            });
            Case("PitRoomReach_shooting_and_capture_from_the_rim_unchanged", () =>
            {
                string reach = RiverSwitchFlipChecks.Src(Path.Combine("Superdeep", "RM_Patch_PitLipMelee.cs"));
                Assert(!reach.Contains("typeof(Verb)") && !reach.Contains("CanHitTarget") && reach.Contains("verb == null || !verb.IsMeleeAttack"),
                    "no shooting method is patched and a ranged searcher's validator is left alone");
                Func<int, int, int> pit = (x, z) => x > 0 ? 6 : 0;
                Assert(!RM_RelativeRulesMath.ShotBlocked(pit, 0, 0, 1, 0, 4), "a gunner at the rim still shoots a raider 3 m down beside it");
                Assert(RM_RelativeRulesMath.ShotBlocked(pit, -2, 0, 1, 0, 4), "and from back off the rim still cannot");
                // 1c053b325bc5: a warden on the rim takes a held raider from above, and the raider cannot stab it
                Assert(RM_PitRoomMath.CaptureReach(false, true, true, 2f) && RM_PitRoomMath.CaptureReach(true, true, true, 1f), "the warden still takes him from the rim");
                Assert(RM_PitRoomMath.CaptureDownNext(RM_PitRoomMath.CaptureReach(false, true, true, 2f), false, 0) == RM_PitRoomMath.CaptureStep.Hold, "and holds");
                Assert(!Reach(1f, 6, 0), "a held raider who cannot climb out of 3 m does not stab the warden on the rim");
                string rooms = RiverSwitchFlipChecks.Src(Path.Combine("Superdeep", "RM_PitRooms.cs"));
                Assert(rooms.Contains("RM_PitRoomMath.CaptureDownNext(RM_PitRooms.CaptureInReach(pawn, Victim), onPit, repaths)"), "the capture job asks the rim reach");
            });
            Case("PitRoomReach_ordered_melee_at_a_sealed_rim_ends", () =>
            {
                Assert(!Reach(1f, 0, 6), "a human on the rim cannot strike the adjacent 3 m floor");
                Assert(!RM_PitTrapMath.StepAllowed(0, 6, PersonK) && RM_PitTrapMath.StepAllowed(0, 6, PersonK, ladderJoinsForPawn: true),
                    "raising the only ladder seals the floor; lowering it makes a route without extending melee reach");
                string src = RiverSwitchFlipChecks.Src(Path.Combine("Superdeep", "RM_Patch_PitLipMelee.cs"));
                string walk = DrawbridgeChecks.Body(src, "public static void WalkIn(");
                const string noRoute = "if (!CanWalkIn(attacker, target))";
                int blocked = walk.IndexOf(noRoute, StringComparison.Ordinal);
                Assert(blocked >= 0 && DrawbridgeChecks.Body(walk, noRoute).Contains("EndCurrentJob(JobCondition.Incompletable)")
                    && DrawbridgeChecks.Body(walk, noRoute).Contains("NoPath"),
                    "a sealed floor leaves the ordered melee job active at the rim without a hit");
                Assert(src.Contains("nameof(FloatMenuUtility.GetMeleeAttackAction)") && src.Contains("RM_PitReach.CanWalkIn(pawn, target.Thing)"),
                    "the drafted menu checks the same route before offering the order");
                Assert(blocked < walk.IndexOf("attacker.pather.StartPath(target, PathEndMode.OnCell);", StringComparison.Ordinal),
                    "an open route still walks onto the floor");
            });
            Case("PitCapture_follows_a_held_pawn_that_moves", () =>
            {
                // PIT_CAPTURE_FIX_HOSTILE_NOT_PRISONER: the held hostile wandered one cell in the pit (95,167 -> 96,167),
                // the warden reached the lip the job was given, no longer touched it, and the hold toil failed: no prisoner.
                Assert(RM_PitRoomMath.CaptureDownNext(true, false, 0) == RM_PitRoomMath.CaptureStep.Hold, "touching from the lip: hold");
                Assert(RM_PitRoomMath.CaptureDownNext(false, false, 0) == RM_PitRoomMath.CaptureStep.Repath,
                    "can-fail: the victim moved off the lip's reach: walk to a new lip, do not give up");
                Assert(RM_PitRoomMath.CaptureDownNext(true, true, 0) == RM_PitRoomMath.CaptureStep.Repath, "can-fail: never hold from a pit cell");
                Assert(RM_PitRoomMath.CaptureDownNext(false, false, RM_PitRoomMath.CaptureRepathLimit) == RM_PitRoomMath.CaptureStep.GiveUp,
                    "bounded: a victim that keeps moving ends the job, it does not loop");
                string rooms = RiverSwitchFlipChecks.Src(Path.Combine("Superdeep", "RM_PitRooms.cs"));
                // The dedicated pin avoids vanilla Wait's hostile auto-melee at the lip. Check both hold entry and
                // refresh, scoped to this driver, plus the helper's actual job start and bounded lifetime.
                string driver = rooms.Substring(rooms.IndexOf("class JobDriver_CaptureDown :", StringComparison.Ordinal));
                driver = driver.Substring(0, driver.IndexOf("public class JobDriver_CaptureDownPinned", StringComparison.Ordinal));
                Func<string, bool> pins = src =>
                {
                    foreach (var section in new[] {
                        new[] { "Toil reach =", "yield return reach;", "RM_PitRoomMath.CaptureDownTicks + 30" },
                        new[] { "hold.AddPreTickIntervalAction(", "yield return hold;", "ticksLeftThisToil + 30" } })
                    {
                        int start = src.IndexOf(section[0], StringComparison.Ordinal);
                        int end = start < 0 ? -1 : src.IndexOf(section[1], start, StringComparison.Ordinal);
                        if (start < 0 || end < start) return false;
                        string toil = src.Substring(start, end - start);
                        int held = toil.IndexOf("case RM_PitRoomMath.CaptureStep.Hold:", StringComparison.Ordinal);
                        int repath = toil.IndexOf("case RM_PitRoomMath.CaptureStep.Repath:", StringComparison.Ordinal);
                        if (held < 0 || repath <= held) return false;
                        string call = "JobDriver_CaptureDownPinned.Pin(Victim, pawn, " + section[2] + ");";
                        if (!toil.Contains("switch (RM_PitRoomMath.CaptureDownNext(")
                            || !toil.Substring(held, repath - held).Contains(call)
                            || System.Text.RegularExpressions.Regex.Matches(toil, @"JobDriver_CaptureDownPinned\.Pin\(").Count != 1) return false;
                    }
                    return true;
                };
                Assert(pins(driver), "capture asks the step and pins at hold entry and on hold refresh");
                foreach (string call in new[] { "JobDriver_CaptureDownPinned.Pin(Victim, pawn, RM_PitRoomMath.CaptureDownTicks + 30);",
                    "JobDriver_CaptureDownPinned.Pin(Victim, pawn, ticksLeftThisToil + 30);" })
                    Assert(!pins(driver.Replace(call, "")), "can-fail: a missing victim pin is caught: " + call);
                string pin = DrawbridgeChecks.Body(rooms, "public static void Pin(Pawn victim,");
                Func<string, bool> startsPin = src => src.Contains("Job job = JobMaker.MakeJob(RimMandrakeFlowWorks_DefOf.RM_CaptureDownPinned, warden); job.expiryInterval = ticks; victim.jobs.StartJob(job, JobCondition.InterruptForced, null, resumeCurJobAfterwards: true);");
                Assert(startsPin(pin), "the helper starts the dedicated pin job with the requested expiry");
                Assert(!startsPin(pin.Replace("victim.jobs.StartJob(job, JobCondition.InterruptForced, null, resumeCurJobAfterwards: true);", "")),
                    "can-fail: a helper that never starts the pin is caught");
                Assert(!startsPin(pin.Replace("job.expiryInterval = ticks;", "job.expiryInterval = 1;")),
                    "can-fail: a pin that expires before the hold is caught");
                string refresh = "JobDriver_CaptureDownPinned.Pin(Victim, pawn, ticksLeftThisToil + 30);";
                string wrongBranch = driver.Replace(refresh, "").Replace("case RM_PitRoomMath.CaptureStep.Repath:",
                    "case RM_PitRoomMath.CaptureStep.Repath: " + refresh);
                Assert(!pins(wrongBranch), "can-fail: refresh moved to Repath is caught");
                Func<string, bool> pinLives = src =>
                {
                    string helper = DrawbridgeChecks.Body(src, "public static void Pin(Pawn victim,");
                    string pinned = src.Substring(src.IndexOf("public class JobDriver_CaptureDownPinned", StringComparison.Ordinal));
                    string toil = DrawbridgeChecks.Body(pinned, "protected override IEnumerable<Toil> MakeNewToils()");
                    return helper.Contains("|| victim.CurJobDef == RimMandrakeFlowWorks_DefOf.RM_CaptureDownPinned) { return; }")
                        && toil.Contains("this.FailOn(() => Warden == null || Warden.CurJobDef != RimMandrakeFlowWorks_DefOf.RM_CaptureDown);")
                        && toil.Contains("pawn.pather?.StopDead();")
                        && toil.Contains("pinned.defaultCompleteMode = ToilCompleteMode.Never;");
                };
                Assert(pinLives(rooms), "a pin already running stays put, stops walking, lasts and releases when capture ends");
                foreach (string part in new[] { "|| victim.CurJobDef == RimMandrakeFlowWorks_DefOf.RM_CaptureDownPinned",
                    "this.FailOn(() => Warden == null || Warden.CurJobDef != RimMandrakeFlowWorks_DefOf.RM_CaptureDown);",
                    "pawn.pather?.StopDead();", "pinned.defaultCompleteMode = ToilCompleteMode.Never;" })
                    Assert(!pinLives(rooms.Replace(part, "")), "can-fail: pin lifetime regression caught: " + part);
            });
            Case("PitCapture_waits_for_a_held_pawn_no_lip_touches", () =>
            {
                // PITCAPTURE_DIAGNOSE_PRISONER_FLAG_BACKSLIDES: testq J20261026T004751Z / J20261101T083051Z ended held=True
                // prisoner=False. The centre of a 3x3 pit touches no lip cell, so walk's TryFindLipCell(Touch) ended the job
                // with the repath budget unspent; and a victim slipping away mid-hold failed the hold outright.
                Assert(RM_PitRoomMath.CaptureLipPick(true, true) == RM_PitRoomMath.CaptureLip.Touch, "a touching lip wins");
                Assert(RM_PitRoomMath.CaptureLipPick(false, true) == RM_PitRoomMath.CaptureLip.Wait,
                    "can-fail: no lip touches it (pit centre): wait at the nearest lip, do not end the job");
                Assert(RM_PitRoomMath.CaptureLipPick(false, false) == RM_PitRoomMath.CaptureLip.None, "no lip at all: cannot be done");
                Assert(RM_PitRoomMath.CapturePauseTicks(0) == 0, "no pause before the first walk");
                Assert(RM_PitRoomMath.CapturePauseTicks(1) == RM_PitRoomMath.CaptureRepathPauseTicks && RM_PitRoomMath.CaptureRepathPauseTicks > 0,
                    "can-fail: a repath waits, so the budget is not spent in a few ticks");
                Assert(RM_PitRoomMath.CaptureRepathLimit * RM_PitRoomMath.CaptureRepathPauseTicks + RM_PitRoomMath.CaptureDownTicks <= 900,
                    "the whole bounded chase fits pit_prison_room's 900-tick wait");
                string rooms = RiverSwitchFlipChecks.Src(Path.Combine("Superdeep", "RM_PitRooms.cs"));
                int drv = rooms.IndexOf("class JobDriver_CaptureDown", StringComparison.Ordinal);
                Assert(drv > 0, "the driver is in RM_PitRooms.cs");
                string body = rooms.Substring(drv);
                Assert(body.Contains("RM_PitRooms.FindCaptureLip(pawn, Victim.Position, out lip) == RM_PitRoomMath.CaptureLip.None"),
                    "walk ends the job only when no lip at all is in reach");
                Assert(!body.Contains("TryFindLipCell(pawn, Victim.Position, RM_PitRoomMath.LipKind.Touch"),
                    "can-fail: walk no longer gives up on a pawn no lip touches");
                Assert(!body.Contains("hold.FailOn("), "can-fail: the hold no longer fails when the victim moves");
                Assert(body.Contains("hold.AddPreTickIntervalAction(") && body.Contains("JumpToToil(pause)")
                    && body.Contains("RM_PitRoomMath.CapturePauseTicks(repaths)"),
                    "the hold re-asks CaptureDownNext and a repath goes through the pause");
                Assert(rooms.Contains("RM_PitRooms.FindCaptureLip(warden, clickedPawn.Position, out IntVec3 lip) == RM_PitRoomMath.CaptureLip.None"),
                    "the float menu offers capture down for a pawn on the pit centre");
            });
            Case("PitCapture_finds_a_wait_lip_for_a_pawn_on_the_pit_centre", () =>
            {
                // PITCAPTURE_DIAGNOSE_PRISONER_FLAG_BACKSLIDES gen 3 (blind check: the mutant 'near = false;' in FindCaptureLip
                // stayed green). Scene: a 3x3 pit at (5..7, 5..7) on a 13x13 map, the held pawn on its centre (6,6) -- where
                // the 10-26 FAIL ended. FindCaptureLip's radial search is replayed over the scene with the PRODUCTION
                // LipCandidate and RadiusFor, then the production body is pinned to that search.
                Func<int, int, bool> pit = (x, z) => x >= 5 && x <= 7 && z >= 5 && z <= 7;
                const int cx = 6, cz = 6;
                Func<RM_PitRoomMath.LipKind, int[]> nearest = kind =>
                {
                    float r = RM_PitRoomMath.RadiusFor(kind);
                    int[] best = null;
                    float bestD = float.MaxValue;
                    int span = (int)Math.Ceiling(r);
                    for (int x = cx - span; x <= cx + span; x++)
                    {
                        for (int z = cz - span; z <= cz + span; z++)
                        {
                            if ((x == cx && z == cz) || x < 0 || z < 0 || x > 12 || z > 12)
                            {
                                continue;
                            }
                            float d = (float)Math.Sqrt((x - cx) * (x - cx) + (z - cz) * (z - cz));
                            if (d < bestD && RM_PitRoomMath.LipCandidate(pit(x, z), true, d, r))
                            {
                                bestD = d;
                                best = new[] { x, z };
                            }
                        }
                    }
                    return best;
                };
                Assert(nearest(RM_PitRoomMath.LipKind.Touch) == null, "the centre of a 3x3 pit touches no lip cell (the failure's cause)");
                int[] wait = nearest(RM_PitRoomMath.LipKind.Interact);
                Assert(wait != null, "can-fail: a lip within talking range of the pit centre exists to wait at");
                Assert(!pit(wait[0], wait[1]), "can-fail: the wait cell is a lip, never a pit cell");
                Assert(Math.Abs(wait[0] - cx) + Math.Abs(wait[1] - cz) == 2 && (wait[0] == cx || wait[1] == cz),
                    "the wait cell is the nearest lip, one step outside the pit's edge");
                Assert(RM_PitRoomMath.CaptureLipPick(false, wait != null) == RM_PitRoomMath.CaptureLip.Wait,
                    "the scene picks Wait, not None: the job does not end");

                string rooms = RiverSwitchFlipChecks.Src(Path.Combine("Superdeep", "RM_PitRooms.cs"));
                int a = rooms.IndexOf("public static RM_PitRoomMath.CaptureLip FindCaptureLip(", StringComparison.Ordinal);
                int b = rooms.IndexOf("public static bool TryFindLipCell(", StringComparison.Ordinal);
                Assert(a > 0 && b > a, "FindCaptureLip precedes TryFindLipCell in RM_PitRooms.cs");
                string f = rooms.Substring(a, b - a);
                Assert(f.Contains("bool touch = TryFindLipCell(warden, victimPos, RM_PitRoomMath.LipKind.Touch, out lip);"),
                    "a touching lip is tried first");
                Assert(f.Contains("if (!touch)"), "can-fail: the wait search runs exactly when no lip touches");
                Assert(f.Contains("float radius = RM_PitRoomMath.RadiusFor(RM_PitRoomMath.LipKind.Interact);")
                    && f.Contains("GenRadial.RadialCellsAround(victimPos, radius, false)"),
                    "can-fail: the wait search spans the Interact radius around the held pawn (the scene's radius)");
                Assert(f.Contains("RM_PitRoomMath.LipCandidate(IsPitFloor(map, eng, c), c.Standable(map), c.DistanceTo(victimPos), radius)"),
                    "can-fail: the wait search filters by the production LipCandidate (the scene's filter)");
                Assert(f.Contains("float d = c.DistanceToSquared(victimPos);") && f.Contains("d >= best") && f.Contains("best = d;")
                    && f.Contains("lip = c;"), "can-fail: the wait search keeps the cell nearest the held pawn");
                Assert(f.Contains("near = lip.IsValid;"), "can-fail: a found wait lip sets near (mutant 'near = false;')");
                Assert(System.Text.RegularExpressions.Regex.Matches(f, @"\bnear\s*=[^=]").Count == 2,
                    "can-fail: near is assigned only by its declaration and by the search result");
                Assert(f.Contains("return RM_PitRoomMath.CaptureLipPick(touch, near);"), "can-fail: the pick reads both results");
            });
            Case("PitCapture_driver_repaths_from_reach_and_hold_each", () =>
            {
                // PITCAPTURE_DIAGNOSE_PRISONER_FLAG_BACKSLIDES gen 5: the earlier pins read the whole driver, so a Repath branch
                // broken in ONE of reach/hold stayed green while the other still held the strings. Each toil is pinned alone.
                string rooms = RiverSwitchFlipChecks.Src(Path.Combine("Superdeep", "RM_PitRooms.cs"));
                int drv = rooms.IndexOf("class JobDriver_CaptureDown", StringComparison.Ordinal);
                Assert(drv > 0, "the driver is in RM_PitRooms.cs");
                string body = rooms.Substring(drv);
                Func<string, string, string> span = (from, to) =>
                {
                    int i = body.IndexOf(from, StringComparison.Ordinal);
                    int j = i < 0 ? -1 : body.IndexOf(to, i + from.Length, StringComparison.Ordinal);
                    Assert(i >= 0 && j > i, "driver section " + from + " .. " + to + " found");
                    return body.Substring(i, j - i);
                };
                string pause = span("Toil pause = ToilMaker.MakeToil(\"RM_CaptureDown_Pause\");", "yield return pause;");
                string walk = span("Toil walk = ToilMaker.MakeToil(\"RM_CaptureDown_ToLip\");", "yield return walk;");
                string reach = span("Toil reach = ToilMaker.MakeToil(\"RM_CaptureDown_Reach\");", "yield return reach;");
                string hold = span("hold.AddPreTickIntervalAction(", "yield return hold;");
                Assert(body.IndexOf("yield return pause;", StringComparison.Ordinal) < body.IndexOf("yield return walk;", StringComparison.Ordinal)
                    && body.IndexOf("yield return walk;", StringComparison.Ordinal) < body.IndexOf("yield return reach;", StringComparison.Ordinal)
                    && body.IndexOf("yield return reach;", StringComparison.Ordinal) < body.IndexOf("yield return hold;", StringComparison.Ordinal),
                    "can-fail: the toils run pause -> walk -> reach -> hold, so a repath's jump to pause walks again");
                Assert(pause.Contains("int ticks = RM_PitRoomMath.CapturePauseTicks(repaths);") && pause.Contains("ReadyForNextToil();")
                    && pause.Contains("pause.defaultDuration = RM_PitRoomMath.CaptureRepathPauseTicks;")
                    && pause.Contains("pause.defaultCompleteMode = ToilCompleteMode.Delay;"),
                    "can-fail: the pause skips on the first walk and lasts CaptureRepathPauseTicks after a repath");
                Assert(walk.Contains("RM_PitRooms.FindCaptureLip(pawn, Victim.Position, out lip) == RM_PitRoomMath.CaptureLip.None")
                    && walk.Contains("job.targetB = lip;") && walk.Contains("pawn.pather.StartPath(lip, PathEndMode.OnCell);"),
                    "can-fail: walk heads for the lip FindCaptureLip chose (a Wait lip included)");
                foreach (var kv in new[] { new[] { "reach", reach }, new[] { "hold", hold } })
                {
                    string t = kv[1];
                    Assert(t.Contains("RM_PitRoomMath.CaptureDownNext(RM_PitRooms.CaptureInReach(pawn, Victim), onPit, repaths)"),
                        "can-fail: " + kv[0] + " asks CaptureDownNext with the live touch, pit and repath count");
                    int r = t.IndexOf("case RM_PitRoomMath.CaptureStep.Repath:", StringComparison.Ordinal);
                    int d = t.IndexOf("default:", StringComparison.Ordinal);
                    Assert(r > 0 && d > r, kv[0] + " has a Repath branch before its default");
                    string rep = t.Substring(r, d - r);
                    Assert(rep.Contains("repaths++;"), "can-fail: " + kv[0] + "'s repath spends the budget (else it never ends)");
                    Assert(rep.Contains("job.targetB = IntVec3.Invalid;"), "can-fail: " + kv[0] + "'s repath forgets the old lip");
                    Assert(rep.Contains("JumpToToil(pause);") && !rep.Contains("EndJobWith("),
                        "can-fail: " + kv[0] + "'s repath walks again through the pause, it does not end the job");
                    Assert(t.Substring(d).Contains("EndJobWith(JobCondition.Incompletable);"), kv[0] + ": GiveUp ends the job");
                }
                Assert(System.Text.RegularExpressions.Regex.Matches(body, @"\brepaths\s*=[^=]").Count == 0
                    && System.Text.RegularExpressions.Regex.Matches(body, @"\brepaths\+\+").Count == 2,
                    "can-fail: the repath count only ever grows, once per repath (no reset re-arms an unbounded chase)");
            });
            Case("PitPrison_food_reaches_the_centre_of_a_drained_pit", () =>
            {
                // The nearest ground cell to the centre of a 3x3 pit is two cells away.
                Assert(!RM_PitRoomMath.LipCandidate(false, true, 2f, RM_PitRoomMath.RadiusFor(RM_PitRoomMath.LipKind.Touch)),
                    "the available rim is beyond touch");
                Assert(RM_PitRoomMath.CaptureReach(false, true, true, 2f) && RM_PitRoomMath.HandFedInPit(true, true, true, false, false),
                    "capture and bedless feeding eligibility both allow the downed captive");
                Assert(!RM_PitRoomMath.CaptureReach(false, true, false, 2f) && !RM_PitRoomMath.CaptureReach(false, false, true, 2f)
                    && !RM_PitRoomMath.CaptureReach(false, true, true, 7f), "the far reach requires sight, a rim and speaking range");
                string care = RiverSwitchFlipChecks.Src(Path.Combine("Superdeep", "RM_PitPrisonCare.cs"));
                string scan = DrawbridgeChecks.Body(care, "public static void Prefix(ref LocalTargetInfo dest");
                Assert(scan.Contains("RM_PitPrisonCare.TryFindMealLip(worker, patient, out lip)"),
                    "the warden reach check has only a touching lip, so the centre prisoner gets no food job");
                Assert(care.Contains("nameof(WorkGiver_Scanner.AllowUnreachable)") && care.Contains("typeof(WorkGiver_Warden_Feed)"),
                    "the work scan uses the food giver's own reach check even if the prisoner's region is sealed");
                string rooms = RiverSwitchFlipChecks.Src(Path.Combine("Superdeep", "RM_PitRooms.cs"));
                Assert(rooms.Contains("RM_PitPrisonCare.TryFindMealLip(___pawn, patient, out lip)"), "the food job walks to the same rim used by the scan");
                string meal = DrawbridgeChecks.Body(care, "public static bool TryFindMealLip(");
                Assert(meal.Contains("RM_PitRoomMath.LipKind.Interact, out lip, rimOnly: true"), "the far lip uses the bounded, in-sight rim search");
                Assert(care.Contains("nameof(ReachabilityImmediate.CanReachImmediate)") && care.Contains("RM_PitRooms.InReachFromRim(map, start, patient.Position)"),
                    "the feed toil's immediate-touch check accepts a warden still in sight and range at the rim");
            });
            Case("PitStuck_alert_only_for_a_held_colonist_cut_off_from_food_or_bed", () =>
            {
                // PIT_ALERT_BUILD_RED_MEANS_HELP (owner card Q12, 2026-10-18)
                Assert(RM_PitRoomMath.StuckAlert(true, true, true, true, false, true, true), "held, no food: alert");
                Assert(RM_PitRoomMath.StuckAlert(true, true, true, true, true, true, false), "held, no bed: alert");
                Assert(!RM_PitRoomMath.StuckAlert(true, true, true, true, true, true, true), "held but fed and bedded in the pit: no alert");
                Assert(!RM_PitRoomMath.StuckAlert(true, true, false, true, false, true, false), "not held: no alert");
                Assert(!RM_PitRoomMath.StuckAlert(true, false, true, true, false, true, false), "not a free colonist: no alert");
                Assert(!RM_PitRoomMath.StuckAlert(false, true, true, true, false, true, false), "setting off: no alert");
                Assert(!RM_PitRoomMath.StuckAlert(true, true, true, false, false, false, false), "no needs (a mech): nothing to be cut off from");
                string a = RiverSwitchFlipChecks.Src(Path.Combine("Superdeep", "RM_PitStuckAlert.cs"));
                Assert(a.Contains("class Alert_ColonistStuckInPit : Alert_Critical") && a.Contains("RM_SuperdeepTrap.IsHeld(p)")
                    && a.Contains("RM_PitRoomMath.StuckAlert("), "the alert is the standard red one and asks the kernel");
                string set = RiverSwitchFlipChecks.Src("RimMandrakeFlowWorksMod.cs");
                Assert(set.Contains("public static bool pitStuckAlertEnabled = true;") && set.Contains("Scribe_Values.Look(ref pitStuckAlertEnabled, \"pitStuckAlertEnabled\", true);")
                    && set.Contains("ref pitStuckAlertEnabled,"), "setting: on by default, saved, on the screen");
            });
            Case("PitRain_alert_for_an_occupied_open_pit_that_rain_is_filling", () =>
            {
                // RIMMANDRAKE_WARN_WHEN_RAIN_IS_FILLING_AN_OCCUPIED_PIT_KEEP_THE_FLOOD (his card 2026-11-23: "Keep it, add a warning")
                // args: setting on, rain fills pits, the pawn is ours, it is down the pit, it stays (cannot or will not leave),
                // its square is roofed, it is raining, the liquid at its square rose lately
                Assert(RM_PitRoomMath.RainFillAlert(true, true, true, true, true, false, true, true), "occupied open pit, rain, rising: alert");
                Assert(!RM_PitRoomMath.RainFillAlert(true, true, true, true, true, true, true, true), "roofed: no alert");
                Assert(!RM_PitRoomMath.RainFillAlert(true, true, true, true, true, false, true, false), "drained (raining, not rising): no alert");
                Assert(!RM_PitRoomMath.RainFillAlert(true, true, true, false, true, false, true, true), "empty pit (our pawn is not down it): no alert");
                Assert(!RM_PitRoomMath.RainFillAlert(true, true, true, true, true, false, false, true), "no rain (filled by something else): no alert");
                Assert(!RM_PitRoomMath.RainFillAlert(true, true, true, true, false, false, true, true), "a pawn that walks out by itself: no alert");
                Assert(!RM_PitRoomMath.RainFillAlert(true, true, false, true, true, false, true, true), "not ours (a raider in the moat): no alert");
                Assert(!RM_PitRoomMath.RainFillAlert(false, true, true, true, true, false, true, true), "setting off: no alert");
                Assert(!RM_PitRoomMath.RainFillAlert(true, false, true, true, true, false, true, true), "rain fills no pits: no alert");
                // "rose lately": rain lands whole notches (the default, 0.01 a pulse of 250 ticks in rain of rate 1, is one notch
                // in 25,000 ticks); a rise stays news for two notch intervals and one look of the alert, then clears
                Assert(RM_PitRoomMath.RainTicksPerNotch(250, 1f, 0.01f) == 25000 && RM_PitRoomMath.RainTicksPerNotch(250, 0.5f, 0.01f) == 50000,
                    "a notch every 100 pulses at the default, twice as long in half the rain");
                Assert(RM_PitRoomMath.RainTicksPerNotch(250, 1f, 1f) == 250 && RM_PitRoomMath.RainTicksPerNotch(250, 4f, 1f) == 250,
                    "never sooner than one pulse (the burst cap lands more notches, not more pulses)");
                Assert(RM_PitRoomMath.RainTicksPerNotch(250, 0f, 0.01f) == int.MaxValue / 4 && RM_PitRoomMath.RainTicksPerNotch(250, 1f, 0f) == int.MaxValue / 4
                    && RM_PitRoomMath.RainTicksPerNotch(250, 1e-9f, 1e-9f) == int.MaxValue / 4, "no rain: never");
                Assert(RM_PitRoomMath.RainRising(0, 25000, 250) && RM_PitRoomMath.RainRising(50250, 25000, 250), "a rise within two notch intervals and a look");
                Assert(!RM_PitRoomMath.RainRising(50251, 25000, 250) && !RM_PitRoomMath.RainRising(int.MaxValue, 25000, 250), "older, or never: not rising");
                Assert(!RM_PitRoomMath.RainRising(-1, 25000, 250), "a rise in the future (a load): not rising");
                Assert(!RM_PitRoomMath.RainRising(int.MaxValue, int.MaxValue / 4, 250), "never rose, no rain: no overflow into a yes");
                // "ours" and "stays" (fresh read of f171e38db5): a downed colonist by a ladder, a prisoner, a slave held by the pit
                // and a pet held by the pit are each named; a free colonist by a ladder and a raider are not
                Assert(RM_PitRoomMath.RainOurs(true, false, false) && RM_PitRoomMath.RainOurs(false, true, false)
                    && RM_PitRoomMath.RainOurs(false, false, true) && !RM_PitRoomMath.RainOurs(false, false, false),
                    "ours: a player pawn (colonist or animal), a prisoner, a slave; not a raider");
                Assert(RM_PitRoomMath.RainStays(true, false, true, false, false), "a downed pawn by a lowered ladder stays");
                Assert(RM_PitRoomMath.RainStays(false, true, true, false, false), "a prisoner stays");
                Assert(RM_PitRoomMath.RainStays(false, false, true, true, false) && RM_PitRoomMath.RainStays(false, false, false, false, true),
                    "a pawn (slave, pet) with no way out of its pocket stays; without the cliff mask, one the pit holds");
                Assert(!RM_PitRoomMath.RainStays(false, false, true, false, true) && !RM_PitRoomMath.RainStays(false, false, false, true, false),
                    "a free pawn with a way out walks out: each mode reads only its own test");
                // "under open sky" is the pit's (fresh read of f171e38db5): a 3x3 pit with one roofed square over its centre,
                // a pawn at the centre: rain on the 8 open squares levels into the centre, so the pit is open to the sky
                System.Func<int, int, bool> pit3 = (x, z) => x >= 1 && x <= 3 && z >= 1 && z <= 3;
                Assert(RM_PitRoomMath.PitOpenToSky(2, 2, 6, 6, pit3, (x, z) => x == 2 && z == 2), "one roofed square over the pawn in an open pit: open");
                Assert(!RM_PitRoomMath.PitOpenToSky(2, 2, 6, 6, pit3, (x, z) => pit3(x, z)), "every pit square roofed, open ground round it: roofed");
                Assert(RM_PitRoomMath.PitOpenToSky(2, 2, 6, 6, pit3, (x, z) => false), "no roof: open");
                System.Func<int, int, bool> two = (x, z) => z == 1 && (x == 1 || x == 3);
                Assert(!RM_PitRoomMath.PitOpenToSky(1, 1, 6, 6, two, (x, z) => x == 1), "a roofed pit beside an open one it does not join: roofed");
                Assert(!RM_PitRoomMath.PitOpenToSky(0, 0, 6, 6, pit3, (x, z) => false) && !RM_PitRoomMath.PitOpenToSky(9, 9, 6, 6, pit3, (x, z) => false),
                    "a square off the pit, or off the map: not a pit open to the sky");
                string a = RiverSwitchFlipChecks.Src(Path.Combine("Superdeep", "RM_PitRainAlert.cs"));
                Assert(a.Contains("class Alert_PitFillingWithRain : Alert_Critical") && a.Contains("RM_PitRoomMath.RainFillAlert(")
                    && a.Contains("RM_PitRoomMath.RainRising(") && a.Contains("RM_PitRoomMath.RainTicksPerNotch(") && a.Contains("map.roofGrid.Roofed(") && a.Contains(".WaterDlAt("),
                    "the alert is the standard red one, asks the kernel, reads the roof and the measured liquid");
                string flat = System.Text.RegularExpressions.Regex.Replace(a, @"\s+", " ");
                Assert(flat.Contains("RM_PitRoomMath.RainOurs(p.Faction == Faction.OfPlayer, p.IsPrisonerOfColony, p.IsSlaveOfColony)")
                    && flat.Contains("RM_PitRoomMath.RainStays(p.Downed, p.IsPrisonerOfColony, RM_CliffMask.On, RM_CliffMask.On && RM_SuperdeepTrap.HasNoWayOut(p), !RM_CliffMask.On && RM_SuperdeepTrap.IsHeld(p))")
                    && flat.Contains("RM_PitRoomMath.PitOpenToSky(") && !flat.Contains("Roofed(p.Position)"),
                    "the alert asks the kernel who is ours and who stays, and reads the roof of the whole pit, not the pawn's square");
                string set = RiverSwitchFlipChecks.Src("RimMandrakeFlowWorksMod.cs");
                Assert(set.Contains("public static bool pitRainFillAlertEnabled = true;")
                    && set.Contains("Scribe_Values.Look(ref pitRainFillAlertEnabled, \"pitRainFillAlertEnabled\", true);")
                    && set.Contains("ref pitRainFillAlertEnabled,") && set.Contains("\"pitRainFillAlertEnabled\""),
                    "setting: on by default, saved, on the screen, in its section");
            });
            Case("PitStuck_walked_in_colonist_is_alerted_when_the_ladder_is_raised", () =>
            {
                Assert(!RM_PitTrapMath.HeldRelative(true, true, false, false, false, true), "default own-faction capture leaves the walker unheld");
                Assert(!RM_PitTrapMath.StepAllowed(6, 0, PersonK) && RM_PitTrapMath.StepAllowed(6, 0, PersonK, ladderJoinsForPawn: true),
                    "the walker can leave only while the ladder is lowered");
                string src = RiverSwitchFlipChecks.Src(Path.Combine("Superdeep", "RM_PitStuckAlert.cs"));
                string culprits = DrawbridgeChecks.Body(src, "private List<Thing> Culprits()");
                Assert(culprits.Contains("RM_CliffMask.On ? RM_SuperdeepTrap.HasNoWayOut(p) : RM_SuperdeepTrap.IsHeld(p)"),
                    "the alert skips an unheld colonist stranded by the raised ladder");
                Assert(culprits.Contains("if (!stuck)") && culprits.IndexOf("if (!stuck)", StringComparison.Ordinal) < culprits.IndexOf("FoodReachable(p)", StringComparison.Ordinal),
                    "the same gate stops reporting the walker when the ladder is lowered");
            });
            Case("Fall_deep_drops_can_kill_by_metres", () =>
            {
                // FALL_DAMAGE_BUILD_DEEP_DROPS_KILL (owner V3 card 2026-10-18, PROVISIONAL 6 m / 25 m)
                Func<float, float> ch = m => RM_RelativeRulesMath.FallDeathChance(m);
                Assert(ch(2f) == 0f && ch(6f) == 0f && ch(0f) == 0f && ch(-3f) == 0f && ch(float.NaN) == 0f, "no death at or under 6 m");
                Assert(ch(8f) > 0f && ch(8f) < ch(12f) && ch(12f) < ch(20f) && ch(20f) < 1f, "rises with the metres fallen");
                Assert(ch(25f) == 1f && ch(125f) == 1f, "certain at 25 m and past");
                Assert(Math.Abs(ch(15.5f) - 0.5f) < 1e-5f, "linear: halfway at 15.5 m");
                Assert(RM_RelativeRulesMath.FallDeathChance(10f, 8f, 8f) == 1f && RM_RelativeRulesMath.FallDeathChance(8f, 8f, 8f) == 0f,
                    "certain at or under the start: a step");
                string trap = RiverSwitchFlipChecks.Src(Path.Combine("Superdeep", "RM_SuperdeepTrap.cs"));
                Assert(trap.Contains("MaybeKillByFall(p, d);") && trap.Contains("RM_RelativeRulesMath.FallDeathChance(dropNotches * RM_RelativeRulesMath.MetresPerNotch,")
                    && trap.Contains("Rand.ChanceSeeded(chance,"), "the descent rolls the seeded death chance after the blunt damage");
                string set = RiverSwitchFlipChecks.Src("RimMandrakeFlowWorksMod.cs");
                foreach (string f in new[] { "public static bool fallDeathEnabled = true;", "public static float fallDeathFromMetres = 6f;", "public static float fallDeathCertainMetres = 25f;" })
                    Assert(set.Contains(f), "setting: " + f);
                Assert(RM_RelativeRulesMath.DefaultFallDeathFromMetres == 6f && RM_RelativeRulesMath.DefaultFallDeathCertainMetres == 25f, "kernel defaults = settings");
            });
            Case("Relative_spikes_on_a_sheer_drop_at_any_depth", () =>
            {
                var g = new Grid(20, 12);
                g.Fill(1, 1, 1, 1, 4);                       // a 1-wide 2 m pit
                for (int i = 0; i < 4; i++) g.Fill(4 + i, 1, 4 + i, 1, i + 1);   // a gentle 0.5 m staircase down to 2 m
                g.Fill(10, 1, 10, 1, 3);                     // a sheer 1.5 m pocket
                Square4774(g, 12, 4);                        // ledge 4 m, core 7 m
                Assert(RM_RelativeRulesMath.SheerDropAt(g.At, 1, 1, 4), "the floor of a 2 m pit takes spikes");
                Assert(RM_RelativeRulesMath.TallestWallOver(g.At, 7, 1) == 4, "a 1-wide staircase's 2 m end square: the surface beside it is a 2 m wall, so it qualifies by THAT wall");
                Assert(!RM_RelativeRulesMath.SheerDropAt(g.At, 10, 1, 4), "a sheer 1.5 m pocket is short of the 2 m drop");
                Assert(RM_RelativeRulesMath.SheerDropAt(g.At, 10, 1, 3), "and takes spikes when the setting says 1.5 m");
                Assert(RM_RelativeRulesMath.TallestWallOver(g.At, 13, 5) == 6 && RM_RelativeRulesMath.SheerDropAt(g.At, 13, 5, 4),
                    "the 7 m core under its 4 m ledge: a 3 m wall, spikes allowed (the old rule needed only D >= 4)");
                Assert(RM_RelativeRulesMath.TallestWallOver(g.At, 12, 4) == 8, "a ledge square under the surface: a 4 m wall");
                Assert(RM_RelativeRulesMath.TallestWallOver(g.At, 0, 0) == 0, "undug ground has no wall over it");
                // a gentle staircase square whose higher neighbours are all within a step: no spikes at any depth
                var s = new Grid(9, 3);
                for (int x = 0; x < 9; x++) s.Fill(x, 0, x, 2, x * 1);
                Assert(!RM_RelativeRulesMath.SheerDropAt(s.At, 8, 1, 4) && RM_RelativeRulesMath.TallestWallOver(s.At, 8, 1) == 1,
                    "the bottom of a 4 m staircase (0.5 m steps all the way) takes no spikes: no sheer drop");
            });

            Case("Relative_falls_by_metres_fallen_8m_and_capped", () =>
            {
                Assert(Math.Abs(RM_RelativeRulesMath.FallScale(0.5f) - 0.25f) < 1e-6 && RM_RelativeRulesMath.FallScale(2f) == 1f,
                    "today's fall up to 2 m (linear, 2 m = the full fall)");
                Assert(Math.Abs(RM_RelativeRulesMath.FallScale(3f) - 1.5f) < 1e-6 && Math.Abs(RM_RelativeRulesMath.FallScale(7f) - 3.5f) < 1e-6,
                    "+50% of the 2 m fall a metre past 2 m");
                Assert(RM_RelativeRulesMath.FallScaleNotches(16) == 4f, "an 8 m drop is 4 times the 2 m fall");
                Assert(RM_RelativeRulesMath.FallScaleNotches(40) == 4f && RM_RelativeRulesMath.FallScale(125f) == 4f, "capped at 4x: a 20 m fall is an 8 m fall");
                Assert(RM_RelativeRulesMath.FallScale(0f) == 0f && RM_RelativeRulesMath.FallScale(-1f) == 0f && RM_RelativeRulesMath.FallScale(float.NaN) == 0f,
                    "no drop, no damage");
                Assert(RM_RelativeRulesMath.FallScale(8f, 0f, 4f) == 1f && RM_RelativeRulesMath.FallScale(8f, 1f, 10f) == 7f
                    && RM_RelativeRulesMath.FallScale(8f, 0.5f, 0.2f) == 1f, "settings: 0 a metre = flat past 2 m; the cap never below the 2 m fall");
                // the 4/7/7/4 square: the ledge from the surface is a 4 m fall, the core from its ledge a 3 m fall, the core
                // from the surface (a push across the ledge in one go) a 7 m fall
                Assert(RM_RelativeRulesMath.FallScaleNotches(8) == 2f && RM_RelativeRulesMath.FallScaleNotches(6) == 1.5f
                    && RM_RelativeRulesMath.FallScaleNotches(14) == 3.5f, "4/7 square falls by the drop, not the depth");
                // can-fail: the dig cap never enters (dividing by an 8 m cap made a 2 m fall a quarter fall)
                Assert(RM_RelativeRulesMath.FallScaleNotches(4) == 1f, "a 2 m fall stays the full fall at every dig cap");
            });

            Case("Relative_humanlike_height_follows_body_size_not_rat_band", () =>
            {
                // RIMMANDRAKE_CLASS_DROID_AND_JAWA_GONE_IN_SHALLOW_TAR: a Jawa (0.5) and a T3 droid (0.65) were a rat's 0.5 m
                float jawa = RM_RelativeRulesMath.HumanlikeHeightMetres(0.5f), droid = RM_RelativeRulesMath.HumanlikeHeightMetres(0.65f);
                Assert(RM_RelativeRulesMath.HumanlikeHeightMetres(1f) == RM_RelativeRulesMath.HeightMetres(2), "body size 1 stays a person's 1.75 m");
                Assert(jawa > 1.1f && jawa < 1.4f && droid > 1.3f && droid < 1.55f, "a Jawa is about 1.2 m, a T3 droid about 1.4 m");
                Assert(!RM_RelativeRulesMath.HeadUnder(0.5f, jawa, false) && !RM_RelativeRulesMath.HeadUnder(0.5f, droid, false),
                    "0.5 m is not over a Jawa's or a T3 droid's head");
                Assert(RM_RelativeRulesMath.HumanlikeHeightMetres(0f) > 0f && RM_RelativeRulesMath.HumanlikeHeightMetres(float.NaN) > 0f, "never 0 or NaN");
                foreach (float h in new[] { jawa, droid })
                {
                    RM_PawnCutMath.Mode mode = RM_PawnCutMath.Decide(false, false, true, 0.5f, h, RM_UnderLiquid.CorpseMetres, 0f, out float share, out _);
                    Assert(mode == RM_PawnCutMath.Mode.Cut && share > 0f && share < 0.5f, "in 0.5 m tar most of her picture shows: " + mode + " " + share);
                }
            });

            Case("Relative_drowning_head_under_not_hole_depth", () =>
            {
                float person = RM_RelativeRulesMath.HeightMetres(Person);
                Assert(person == 1.75f && RM_RelativeRulesMath.HeightMetres(1) == 0.5f && RM_RelativeRulesMath.HeightMetres(4) == 3.5f
                    && RM_RelativeRulesMath.HeightMetres(9) == 3.5f && RM_RelativeRulesMath.HeightMetres(0) == 0.5f, "heights by size band");
                Assert(Math.Abs(RM_RelativeRulesMath.HeadUnderMetres(person, false) - 1.575f) < 1e-5 && Math.Abs(RM_RelativeRulesMath.HeadUnderMetres(person, true) - 0.35f) < 1e-5,
                    "a person's head goes under over 1.575 m standing, 0.35 m lying");
                Assert(!RM_RelativeRulesMath.HeadUnder(0.0005f, person, false), "one litre in a 7 m pit cannot drown its occupant");
                Assert(!RM_RelativeRulesMath.HeadUnder(1.5f, person, false), "a brimming 1.5 m pocket is at a person's chest");
                Assert(RM_RelativeRulesMath.HeadUnder(1.5f, person, true), "but drowns one lying in it");
                Assert(RM_RelativeRulesMath.HeadUnder(2f, person, false), "2 m of water is over a person's head");
                Assert(RM_RelativeRulesMath.HeadUnder(0.5f, RM_RelativeRulesMath.HeightMetres(1), false), "for a rat 0.5 m is over its head");
                Assert(!RM_RelativeRulesMath.HeadUnder(2f, RM_RelativeRulesMath.HeightMetres(4), false), "a thrumbo stands in 2 m");
                Assert(!RM_RelativeRulesMath.HeadUnder(1.7f, person, false, 1.0f) && RM_RelativeRulesMath.HeadUnder(1.7f, person, false, 0.9f),
                    "the head-fraction setting moves the line");
                // water over a ledge: the 4/7/7/4 square holding 56,000 L settles ring 1 m / core 4 m (P5's measured case)
                Assert(!RM_RelativeRulesMath.HeadUnder(1f, person, false), "on the ledge in 1 m: wading, not drowning");
                Assert(RM_RelativeRulesMath.HeadUnder(4f, person, false), "in the core under 4 m: head under");
                bool coreExit = RM_RelativeRulesMath.ExitInReach(14, 8, Person, false, 1f, person);
                Assert(!coreExit, "from the 7 m core the 4 m ledge is a 3 m wall: no exit for a person (drowns)");
                Assert(RM_RelativeRulesMath.ExitInReach(14, 8, Person, true, 1f, person), "a lowered ladder to the ledge is a way out");
                Assert(RM_RelativeRulesMath.ExitInReach(8, 9, Person, false, 0.5f, person), "a step it can climb into shallow water is an exit");
                Assert(!RM_RelativeRulesMath.ExitInReach(8, 9, Person, false, 2f, person), "a step into water over its head is no exit");
                float rate = RM_RelativeRulesMath.DrowningPerCheck(true, false, false, false, coreExit, 1f);
                Assert(rate > 0f, "the core pawn drowns");
                Assert(RM_RelativeRulesMath.DrowningPerCheck(true, false, false, false, coreExit, 2f) == 2f * rate, "the speed setting multiplies");
                // brim-full (152,000 L): 4 m over the ledge too; out over the lip is a 4 m wall; a swimmer keeps its head up
                Assert(RM_RelativeRulesMath.HeadUnder(4f, person, false) && !RM_RelativeRulesMath.ExitInReach(8, 0, Person, false, 0f, person),
                    "brim-full, the ledge pawn is under with no climbable exit");
                Assert(RM_RelativeRulesMath.DrowningPerCheck(true, false, true, false, false, 1f) == 0f, "the P12 hook (keeps its head up) stops it");
                // can-fail: the old rule (fill / depth at D >= 4) drowned in a 4.5 cm sheet and never in a 1.5 m pocket
                Assert(!RM_RelativeRulesMath.HeadUnder(0.045f, person, true), "a 4.5 cm sheet drowns nobody, even lying down");
            });

            Case("Relative_shooting_across_a_cliff_edge_only", () =>
            {
                // (a) the P5 finding: two pawns on one wide 2 m pit floor, 3 apart, fight normally
                var g = new Grid(30, 30);
                g.Fill(5, 5, 11, 11, 4);
                Assert(!g.Blocked(6, 8, 9, 8) && !g.Blocked(6, 6, 10, 10), "two pawns on one wide pit floor can shoot each other");
                // (b) ruling 23: from the pit only those at the edge above; into the pit only from the edge
                Assert(!g.Blocked(8, 8, 12, 8), "the pit centre shoots a pawn standing right at the edge above");
                Assert(g.Blocked(8, 8, 14, 8) && g.Blocked(14, 8, 8, 8), "but not one standing back from it, either way");
                Assert(!g.Blocked(11, 8, 12, 8), "adjacent always");
                // (c) on the surface, across a pit: no cliff stands between them (the pit is lower)
                Assert(!g.Blocked(3, 8, 14, 8), "surface to surface across a pit");
                // (d) a 1-wide pit: only its 8 neighbours, as before
                var n = new Grid(20, 20);
                n.Fill(10, 10, 10, 10, 4);
                Assert(!n.Blocked(10, 10, 11, 11) && n.Blocked(10, 10, 12, 10) && n.Blocked(10, 10, 15, 13), "a 1-wide pit: neighbours only");
                // (e) a ledge 3 m inside a 7 m core (an 8×8 square: ledge 2 wide at 4 m, core 4×4 at 7 m)
                var l = new Grid(20, 20);
                l.Fill(4, 4, 11, 11, 8);
                l.Fill(6, 6, 9, 9, 14);
                Assert(!l.Blocked(7, 7, 9, 9), "two in the core");
                Assert(!l.Blocked(7, 7, 5, 7), "the core shoots a pawn at the edge of the ledge above");
                Assert(l.Blocked(7, 7, 4, 7), "but not one at the back of the ledge (3 m wall between)");
                Assert(!l.Blocked(7, 7, 4, 7, 7), "unless the cliff setting is over 3 m");
                Assert(!l.Blocked(5, 5, 10, 10), "ledge to ledge across the core");
                Assert(l.Blocked(7, 7, 2, 7), "the core never shoots the surface (4 m and 7 m walls)");
                Assert(l.Blocked(5, 7, 2, 7) && !l.Blocked(4, 7, 3, 7), "the ledge shoots the surface only at its edge");
                // (f) the 4/7/7/4 square: ring 1 wide, so every ledge square touches the core: the core shoots the whole ledge
                var q = new Grid(10, 10);
                Square4774(q, 3, 3);
                Assert(!q.Blocked(4, 4, 6, 6) && !q.Blocked(4, 4, 3, 6) && !q.Blocked(4, 4, 6, 3), "4/7/7/4: the core and its ledge");
                Assert(q.Blocked(4, 4, 7, 4) && q.Blocked(4, 4, 8, 4) && !q.Blocked(4, 4, 6, 4), "the core shoots the ledge, never the surface past it");
                // (g) shallow digs never block: a 1 m canal, a 1.5 m pocket
                var c = new Grid(20, 5);
                c.Fill(2, 2, 17, 2, 3);
                Assert(!c.Blocked(5, 2, 15, 2) && !c.Blocked(5, 2, 10, 0), "a 1.5 m cut never blocks a shot");
            });

            Case("Relative_shooting_symmetric_whichever_end_shoots", () =>
            {
                // CLIFF_SHOT_FIX_DEPENDS_ON_SHOOTER_END (GPT FA_core_sim_3.6): (10,10) at 4, (12,11) at 0, between them (11,10)=0
                // and (11,11)=4, cliff 4. The old walk from the shooter saw (11,10) one way (blocked) and (11,11) the other (open).
                var g = new Grid(20, 20);
                g.Fill(10, 10, 10, 10, 4);
                g.Fill(11, 11, 11, 11, 4);
                Assert(!g.Blocked(10, 10, 12, 11) && !g.Blocked(12, 11, 10, 10), "can-fail: the GPT pair is open both ways (the line runs exactly between (11,10) and (11,11): a tie, benefit of the doubt)");
                // exhaustive: every pair on many random 7x7 grids of depths 0..8, cliffs 2..6, must agree both ways
                var rng = new Random(36);
                int pairs = 0;
                for (int trial = 0; trial < 300; trial++)
                {
                    var r = new Grid(7, 7);
                    for (int z = 0; z < 7; z++)
                        for (int x = 0; x < 7; x++)
                            r.Fill(x, z, x, z, rng.Next(9));
                    int cliff = 2 + rng.Next(5);
                    for (int a = 0; a < 49; a++)
                        for (int b = a + 1; b < 49; b++)
                        {
                            bool ab = r.Blocked(a % 7, a / 7, b % 7, b / 7, cliff), ba = r.Blocked(b % 7, b / 7, a % 7, a / 7, cliff);
                            Assert(ab == ba, "shot (" + (a % 7) + "," + (a / 7) + ")<->(" + (b % 7) + "," + (b / 7) + ") cliff " + cliff
                                + " trial " + trial + ": blocked one way only");
                            pairs++;
                        }
                }
                Assert(pairs == 300 * 49 * 48 / 2, "sanity: every pair was asked");
            });

            Case("Relative_shooting_line_walk_cost_measured", () =>
            {
                // A busy 250×250 map: 60 pits of 7×7 at 2-7 m and every pair of 400 pawns asked once (79,800 asks), as
                // CastPositionFinder and AttackTargetFinder would. The cost is MEASURED, not asserted tight: printed for the
                // build log; the assert only catches a blow-up (> 5 µs an ask on this machine class).
                var g = new Grid(250, 250);
                var rnd = new Random(17);
                for (int i = 0; i < 60; i++)
                {
                    int x = rnd.Next(5, 238), z = rnd.Next(5, 238);
                    g.Fill(x, z, x + 6, z + 6, rnd.Next(4, 15));
                }
                var px = new int[400];
                var pz = new int[400];
                for (int i = 0; i < 400; i++)
                {
                    px[i] = rnd.Next(0, 250);
                    pz[i] = rnd.Next(0, 250);
                }
                int asks = 0, blocked = 0;
                var sw = Stopwatch.StartNew();
                for (int i = 0; i < 400; i++)
                    for (int j = i + 1; j < 400; j++)
                    {
                        asks++;
                        if (g.Blocked(px[i], pz[i], px[j], pz[j])) blocked++;
                    }
                sw.Stop();
                double us = sw.Elapsed.TotalMilliseconds * 1000.0 / asks;
                Console.WriteLine("      shot rule: " + asks + " asks, " + blocked + " blocked, " + us.ToString("0.000") + " us/ask");
                Assert(us < 5.0, "the line walk costs " + us + " us an ask");
            });

            Case("Relative_pit_rooms_person_pocket_any_depth", () =>
            {
                // a sheer 1.5 m pocket (D 3) is a person-band pocket (a pit room only with the setting at 0); a 1 m pocket is not
                var g = new Grid(12, 7);
                g.Fill(2, 2, 4, 4, 3);
                g.Fill(7, 2, 9, 4, 2);
                var lab = RM_PocketGridMath.Label(g.d, g.w, g.h, Person);
                Assert(lab.IsPocketCell(3, 3) && !lab.IsPocketCell(8, 3), "1.5 m sheer pocket holds a person; 1 m does not");
                Assert(RM_RelativeRulesMath.PitRoomCell(lab.IsPocketCell(3, 3), 3, 0), "setting 0: the 1.5 m pocket is a pit room");
                Assert(!RM_RelativeRulesMath.PitRoomCell(lab.IsPocketCell(3, 3), 3, 4), "with a 2 m setting it is not (3 m shipped)");
                Assert(RM_RelativeRulesMath.PitRoomCell(true, 14, 4) && !RM_RelativeRulesMath.PitRoomCell(false, 14, 0)
                    && !RM_RelativeRulesMath.PitRoomCell(true, 0, 0), "a deep pocket always; a walkable bowl never; undug never");
                Assert(RM_RelativeRulesMath.Notches(0f, 0) == 0 && RM_RelativeRulesMath.Notches(2f, 0) == 4 && RM_RelativeRulesMath.Notches(1.5f) == 3
                    && RM_RelativeRulesMath.Notches(0.2f) == 1, "settings in metres read back as notches");
            });

            Case("Relative_free_fall_step_is_the_drop", () =>
            {
                Assert(RM_PitTrapMath.DryStepBaseCost(0, 4, 300) == 0 && RM_PitTrapMath.DryStepBaseCost(8, 14, 300) == 0, "a 2 m or 3 m sheer drop is a fall");
                Assert(RM_PitTrapMath.DryStepBaseCost(4, 5, 300) == 300 && RM_PitTrapMath.DryStepBaseCost(3, 4, 300) == 300,
                    "a half-metre step down past 2 m is a climb (the absolute rule priced it as a free fall)");
                Assert(RM_PitTrapMath.DryStepBaseCost(14, 8, 300) == 300, "up is a climb");
            });

            Case("Relative_rules_wired_at_call_sites", () =>
            {
                string sp = RiverSwitchFlipChecks.Src(Path.Combine("Superdeep", "RM_Spikes.cs"));
                RiverSwitchFlipChecks.Has(sp, @"int wall = TallestWallOver\(engine, c\); return wall >= need \? null", "spikes: a sheer drop of the setting's metres (V4)");
                Assert(!sp.Contains("depth >= 4"), "spikes no longer read an absolute depth");
                string sh = RiverSwitchFlipChecks.Src("RM_Patch_SuperdeepShooting.cs");
                RiverSwitchFlipChecks.Has(sh, @"return !RM_RelativeRulesMath\.ShotBlocked\(", "shooting: across a cliff edge (V5)");
                Assert(!sh.Contains("IsSuperdeepExcavation") && !sh.Contains("dx <= 1 && dz <= 1"), "no 8-way adjacency key");
                RiverSwitchFlipChecks.Has(sh, @"int d = engine\.ClimbDepthAt\(c\);", "never DepthAt (lakes would block every shot)");
                string fe = RiverSwitchFlipChecks.Src("RM_PitFillEffects.cs");
                RiverSwitchFlipChecks.Has(fe, @"public static System\.Func<Pawn, IntVec3, float, bool> keepsHeadUp", "the P12 swim hook");
                RiverSwitchFlipChecks.Has(fe, @"return RM_RelativeRulesMath\.DrowningPerCheck\(true, lying, headUp, false, exit,", "drowning: one relative rule (V2)");
                Assert(!fe.Contains("IsSuperdeepExcavation"), "drowning never asks 'dug 2 m'");
                string trap = RiverSwitchFlipChecks.Src(Path.Combine("Superdeep", "RM_SuperdeepTrap.cs"));
                RiverSwitchFlipChecks.Has(trap, @"RM_RelativeRulesMath\.FallScaleNotches\(dropNotches, RimMandrakeFlowWorksSettings\.fallDamagePerMetrePast2, RimMandrakeFlowWorksSettings\.fallDamageCap\)",
                    "falls: by metres fallen under the settings (V3)");
                RiverSwitchFlipChecks.Has(trap, @"if \(RM_PocketGrid\.Relative\) \{ int fromD = RM_TrenchStride\.StepDepthFor\(p, p\.Map, eng, from\);", "the jump gizmo: a drop over the climb limit");
                string rooms = RiverSwitchFlipChecks.Src(Path.Combine("Superdeep", "RM_PitRooms.cs"));
                RiverSwitchFlipChecks.Has(rooms, @"return RM_RelativeRulesMath\.PitRoomCell\(RM_PocketGrid\.IsPersonPocketCell\(map, c\), eng\.ExcavatedDepthRaw\(c\), MinRoomNotches\);",
                    "rooms: a person-band pocket at the setting's depth (V6)");
                Assert(!rooms.Contains("IsSuperdeepExcavation(cell)") && !rooms.Contains("IsSuperdeepExcavation(lip)")
                    && !rooms.Contains("IsSuperdeepExcavation(pawn.Position)") && !rooms.Contains("IsSuperdeepExcavation(clickedPawn.Position)"),
                    "lip service and capture-down read the room test (IsPitFloor), never D 4");
                string ex = RiverSwitchFlipChecks.Src("RM_PitExposure.cs");
                Assert(!ex.Contains("IsSuperdeepExcavation") && ex.Contains("RM_PitRooms.IsPitFloor(map, eng, c)"), "exposure and pit-room temperature: the room test");
                string fire = RiverSwitchFlipChecks.Src("RM_LiquidFire.cs");
                Assert(!fire.Contains("IsSuperdeepExcavation") && fire.Contains("bool heldInPit = RM_PitRooms.IsPitFloor(map, ex, c);")
                    && fire.Contains("!RM_PitRooms.IsPitFloor(map, ex, p.Position)"), "liquid fire's trapped occupant and the knock-back exemption: the room test");
                string cover = RiverSwitchFlipChecks.Src(Path.Combine("Pits", "Building_PitCover.cs"));
                RiverSwitchFlipChecks.Has(cover, @"RM_SpikeUtility\.TallestWallOver\(engine, loc\) < RM_PitTrapMath\.Superdeep", "a cover goes over a 2 m sheer drop");
                string step = RiverSwitchFlipChecks.Src(Path.Combine("Superdeep", "RM_PitStepCost.cs"));
                Assert(!step.Contains("IsSuperdeepRaw(c)") && step.Contains("RM_ExcavationDepth.DryTerrainFor((byte)System.Math.Min(255, depth))"),
                    "a wet dug square costs its own dry hole, not 'a 2 m pit or nothing'");
                string lab = RiverSwitchFlipChecks.Src("RM_ExcavationDepth.cs");
                Assert(!lab.Contains("\"pit \" + m"), "no 'pit' label from 2 m");
                string set = RiverSwitchFlipChecks.Src("RimMandrakeFlowWorksMod.cs");
                // review day 3: "on the screen" reads the drawn window only (the Scribe key string matched it before)
                int s0 = set.IndexOf("public void DoWindowContents(", StringComparison.Ordinal);
                int s1 = s0 < 0 ? -1 : set.IndexOf("private static void ApplyChangedSettings()", s0, StringComparison.Ordinal);
                Assert(s0 >= 0 && s1 > s0, "found the settings window");
                string screen = set.Substring(s0, s1 - s0);
                foreach (string f in new[] { "public static float shootingCliffMetres = 2f;", "public static float pitRoomMinDepthMetres = 3f;",
                    "public static float fallDamagePerMetrePast2 = 0.5f;", "public static float fallDamageCap = 4f;",
                    "public static float pitDrowningHeadFraction = 0.9f;", "public static float pitDrowningLyingFraction = 0.2f;",
                    "public static float spikeMinDropMetres = 2f;" })
                {
                    Assert(set.Contains(f), "setting: " + f);
                    string name = f.Split(' ')[3];
                    Assert(set.Contains("Scribe_Values.Look(ref " + name + ", \"" + name + "\""), "scribed: " + name);
                    Assert(System.Text.RegularExpressions.Regex.IsMatch(screen, name + @" = [^;]*list\.Slider\(" + name + ","), "on the screen: " + name);
                }
                Assert(RM_RelativeRulesMath.DefaultFallPerMetrePast == 0.5f && RM_RelativeRulesMath.DefaultFallCap == 4f
                    && RM_RelativeRulesMath.DefaultHeadFraction == 0.9f && RM_RelativeRulesMath.DefaultLyingFraction == 0.2f,
                    "the settings' literals are the math's defaults");
                Assert(RM_RelativeRulesMath.DrowningCheckTicks == RM_FillEffectMath.IntervalTicks, "the drowning rate is per the fill-effects pass");
            });

            Case("Relative_head_fraction_live_with_drowning_off", () =>
            {
                // review day 3: swimming reads the standing head fraction (who is swimming, where footing is) with drowning off,
                // so it is not greyed under the drowning switch; the lying fraction and the rate are drowning's alone.
                string set = RiverSwitchFlipChecks.Src("RimMandrakeFlowWorksMod.cs");
                string swim = RiverSwitchFlipChecks.Src(Path.Combine("Swimming", "RM_Swim.cs"));
                Assert(swim.Contains("RimMandrakeFlowWorksSettings.pitDrowningHeadFraction"), "swimming reads the head fraction");
                RiverSwitchFlipChecks.Has(set, @"\.Declare\(""pitDrowningEnabled"", ""pitDrowningRateMultiplier"", ""pitDrowningLyingFraction""\)", "drowning greys rate and lying fraction only");
                RiverSwitchFlipChecks.Has(set, @"\.Independent\([^)]*""pitDrowningHeadFraction""\)", "the head fraction is declared independent");
                Assert(!set.Contains("Dependent(list, \"pitDrowningRateMultiplier\", \"pitDrowningHeadFraction\""), "its slider is outside the greyed scope");
            });
        }
    }
}
