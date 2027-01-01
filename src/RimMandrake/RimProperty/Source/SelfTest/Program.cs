// Selftest for the RM_Property fabric (PROPERTY_FABRIC_BUILD_1).
//
// WHY THIS EXISTS: same offline-selftest discipline as
// src/RimMandrake/Utils/selftest_validate_patch.py and this repo's other
// SelfTest projects. See this project's own .csproj header for exactly
// what IS and is NOT covered and why (PropertyEngine/ClaimEngine.
// ResolveClaim's public surface all no-ops with no live Game - there is
// nothing left of THEM to test offline).
//
// THREE THINGS ARE REAL, compiled straight from production source (see the
// .csproj's Compile list):
//   ClaimDecay.LifetimeTicks()/EffectiveStrength() - pure math, zero
//     live-game dependency beyond resolving UnityEngine.Mathf/Verse.GenDate
//     (a plain const), called directly.
//   ClaimantRef.Equals()/GetHashCode()/OfPawn()/OfCommons()/IsUnclaimed -
//     called directly, using NULL Pawn/Faction references. This is a valid
//     state for the struct's own contract (Kind is stored independently of
//     whether the payload resolved to a real object) and the equality
//     check every Commons-same-faction gate in TheftHauler/SalvageClaim's
//     own FloatMenuOptionProviders depends on never touches the Pawn/
//     Faction object's own fields - only reference identity.
//
// ClaimEngine.ResolveClaim's winner-picking order (strength desc, then specificity desc, then
// timestamp desc) lives in RM_PropertyKernel.Order/Specificity, which this project compiles from production
// source; PickWinner() below calls them directly. ResolveClaim itself cannot run offline (no live Game).
//
// Run:
//   python3 src/RimMandrake/Utils/selftest_property_fabric.py

using System;
using System.Collections.Generic;
using RimMandrake.Property;

namespace RimMandrake.Property.SelfTest
{
    internal static class Program
    {
        private static readonly List<string> Pass = new();
        private static readonly List<(string name, string msg)> Fail = new();

        private static void Case(string name, Action fn)
        {
            try
            {
                fn();
                Pass.Add(name);
                Console.WriteLine("ok    " + name);
            }
            catch (Exception ex)
            {
                Fail.Add((name, ex.Message));
                Console.WriteLine("FAIL  " + name + "\n        " + ex);
            }
        }

        private static void Assert(bool cond, string msg)
        {
            if (!cond) throw new Exception(msg);
        }

        private static void AssertClose(float got, float want, string msg, float eps = 0.01f)
        {
            // Written as !(<= eps), not (> eps): a NaN on either side compares false both ways and used to pass.
            if (got == want) return;    // equal infinities: their difference is NaN
            if (!(Math.Abs(got - want) <= eps))
                throw new Exception($"{msg}: got {got}, want {want}");
        }

        // ClaimEngine.ResolveClaim sorts with RM_PropertyKernel.Order over RM_PropertyKernel.Specificity (both compiled into this
        // project from production source), so the test calls those directly - no transcription to drift out of step.
        private static ClaimResolution PickWinner(List<ClaimResolution> candidates)
        {
            candidates.Sort((a, b) => RM_PropertyKernel.Order(
                a.EffectiveStrength, RM_PropertyKernel.Specificity((byte)a.Claimant.Kind), a.TimestampTicks,
                b.EffectiveStrength, RM_PropertyKernel.Specificity((byte)b.Claimant.Kind), b.TimestampTicks));
            return candidates[0];
        }

        private static int Main()
        {
            // --------------------------------------------------- ClaimDecay ------
            // RIMMANDRAKE_FIX_ASSERTCLOSE_NAN_THREE_OTHER_SELFTESTS: the shared numeric assertion must reject a NaN on either
            // side, and must still accept equal values (infinities included) and values within eps.
            Case("AssertClose_rejects_NaN_and_nonfinite_mismatch", () =>
            {
                void MustThrow(float got, float want, string what)
                {
                    bool threw = false;
                    try { AssertClose(got, want, what); } catch (Exception) { threw = true; }
                    Assert(threw, "AssertClose accepted " + what);
                }
                MustThrow(float.NaN, 1f, "got NaN, want 1");
                MustThrow(1f, float.NaN, "got 1, want NaN");
                MustThrow(float.NaN, float.NaN, "got NaN, want NaN");
                MustThrow(float.PositiveInfinity, 1f, "got +inf, want 1");
                MustThrow(float.PositiveInfinity, float.NegativeInfinity, "got +inf, want -inf");
                AssertClose(1f, 1.00005f, "within eps");
                AssertClose(float.PositiveInfinity, float.PositiveInfinity, "equal infinities");
            });
            Case("LifetimeTicks_at_zero_recognizability_is_the_MIN_days", () =>
                AssertClose(ClaimDecay.LifetimeTicks(0f),
                    PropertyTuning.MinClaimLifetimeDays * 60000f, // GenDate.TicksPerDay
                    "recognizability 0 -> MinClaimLifetimeDays", 1f));
            Case("LifetimeTicks_at_full_recognizability_is_the_MAX_days", () =>
                AssertClose(ClaimDecay.LifetimeTicks(1f),
                    PropertyTuning.MaxClaimLifetimeDays * 60000f,
                    "recognizability 1 -> MaxClaimLifetimeDays", 1f));
            Case("LifetimeTicks_clamps_recognizability_above_1", () =>
                AssertClose(ClaimDecay.LifetimeTicks(5f), ClaimDecay.LifetimeTicks(1f),
                    "recognizability >1 must clamp to the same result as 1"));
            Case("LifetimeTicks_clamps_recognizability_below_0", () =>
                AssertClose(ClaimDecay.LifetimeTicks(-5f), ClaimDecay.LifetimeTicks(0f),
                    "recognizability <0 must clamp to the same result as 0"));

            Case("EffectiveStrength_at_age_zero_is_unchanged", () =>
                AssertClose(ClaimDecay.EffectiveStrength(0.8f, 0, 0.5f), 0.8f,
                    "ageTicks<=0 must return initialStrength untouched"));
            Case("EffectiveStrength_at_or_past_lifetime_is_zero", () =>
            {
                float lifetime = ClaimDecay.LifetimeTicks(0.5f);
                AssertClose(ClaimDecay.EffectiveStrength(1f, (int)lifetime, 0.5f), 0f,
                    "age == lifetime must fully decay to 0");
                AssertClose(ClaimDecay.EffectiveStrength(1f, (int)lifetime * 10, 0.5f), 0f,
                    "age >> lifetime must still be 0, not negative");
            });
            Case("EffectiveStrength_decays_linearly_to_half_at_half_lifetime", () =>
            {
                float lifetime = ClaimDecay.LifetimeTicks(0.5f);
                float got = ClaimDecay.EffectiveStrength(1f, (int)(lifetime / 2f), 0.5f);
                AssertClose(got, 0.5f, "linear decay curve: half the lifetime elapsed -> half strength left");
            });
            Case("EffectiveStrength_scales_with_initialStrength", () =>
            {
                float lifetime = ClaimDecay.LifetimeTicks(0.5f);
                float got = ClaimDecay.EffectiveStrength(0.4f, (int)(lifetime / 2f), 0.5f);
                AssertClose(got, 0.2f, "a weaker initial claim must decay proportionally, not to the same floor");
            });
            Case("EffectiveStrength_a_more_recognizable_claim_outlasts_a_less_recognizable_one", () =>
            {
                int ageTicks = (int)ClaimDecay.LifetimeTicks(0.5f); // fixed age
                float lowRecognizability = ClaimDecay.EffectiveStrength(1f, ageTicks, 0.0f);
                float highRecognizability = ClaimDecay.EffectiveStrength(1f, ageTicks, 1.0f);
                Assert(highRecognizability > lowRecognizability,
                    $"at the same age, higher recognizability must retain MORE strength (low={lowRecognizability}, high={highRecognizability})");
            });

            // ------------------------------------------------- ClaimantRef --------
            Case("Unclaimed_IsUnclaimed_is_true", () =>
                Assert(ClaimantRef.Unclaimed.IsUnclaimed, "Unclaimed.IsUnclaimed"));
            Case("OfPawn_is_not_Unclaimed", () =>
                Assert(!ClaimantRef.OfPawn(null).IsUnclaimed, "a Pawn claimant, even a null one, is not Unclaimed"));
            Case("OfCommons_is_not_Unclaimed", () =>
                Assert(!ClaimantRef.OfCommons(null).IsUnclaimed, "a Commons claimant, even a null one, is not Unclaimed"));
            Case("OfPawn_null_equals_OfPawn_null", () =>
                Assert(ClaimantRef.OfPawn(null).Equals(ClaimantRef.OfPawn(null)),
                    "same Kind, same (null) payload must be Equal - this IS the check TheftHauler/SalvageClaim's own gating relies on"));
            Case("OfCommons_null_equals_OfCommons_null", () =>
                Assert(ClaimantRef.OfCommons(null).Equals(ClaimantRef.OfCommons(null)),
                    "same Kind, same (null) payload must be Equal"));
            Case("Pawn_kind_never_equals_Commons_kind", () =>
                Assert(!ClaimantRef.OfPawn(null).Equals(ClaimantRef.OfCommons(null)),
                    "different Kind must never compare Equal, regardless of payload"));
            Case("Unclaimed_never_equals_a_claimed_ref", () =>
            {
                Assert(!ClaimantRef.Unclaimed.Equals(ClaimantRef.OfPawn(null)), "Unclaimed vs OfPawn(null)");
                Assert(!ClaimantRef.Unclaimed.Equals(ClaimantRef.OfCommons(null)), "Unclaimed vs OfCommons(null)");
            });
            Case("Unclaimed_GetHashCode_is_stable", () =>
                Assert(ClaimantRef.Unclaimed.GetHashCode() == ClaimantRef.Unclaimed.GetHashCode(),
                    "hash code must be stable across calls for the same value (dictionary-key safety)"));

            // ------------------------------------------------- ClaimEngine ---------
            // PickWinner() is the extracted transcription - see this file's own
            // header. All values below are REAL ClaimResolution/ClaimantRef.
            Case("PickWinner_higher_strength_wins_regardless_of_specificity", () =>
            {
                var weakPawn = new ClaimResolution(ClaimantRef.OfPawn(null), 0.2f, ClaimBasis.Situational, false, 100);
                var strongCommons = new ClaimResolution(ClaimantRef.OfCommons(null), 0.9f, ClaimBasis.Territorial, false, 50);
                var winner = PickWinner(new List<ClaimResolution> { weakPawn, strongCommons });
                Assert(winner.Claimant.Kind == ClaimantKind.Commons,
                    "0.9 Commons must beat 0.2 Pawn - strength is the FIRST sort key, not specificity");
            });
            Case("PickWinner_equal_strength_breaks_on_specificity_Pawn_beats_Commons", () =>
            {
                var pawn = new ClaimResolution(ClaimantRef.OfPawn(null), 0.5f, ClaimBasis.Situational, false, 100);
                var commons = new ClaimResolution(ClaimantRef.OfCommons(null), 0.5f, ClaimBasis.Territorial, false, 100);
                var winner = PickWinner(new List<ClaimResolution> { commons, pawn }); // order-independence check too
                Assert(winner.Claimant.Kind == ClaimantKind.Pawn,
                    "at equal strength, a Pawn (specificity 2) must beat Commons (specificity 1)");
            });
            Case("PickWinner_equal_strength_and_specificity_breaks_on_recency", () =>
            {
                var older = new ClaimResolution(ClaimantRef.OfCommons(null), 0.5f, ClaimBasis.Territorial, false, 100);
                var newer = new ClaimResolution(ClaimantRef.OfCommons(null), 0.5f, ClaimBasis.Territorial, false, 999);
                var winner = PickWinner(new List<ClaimResolution> { older, newer });
                Assert(winner.TimestampTicks == 999,
                    "at equal strength and specificity, the MORE RECENT timestamp must win");
            });

            // --------------------------------------------------- ClaimWipe (PROPERTY_CLAIM_ERASE_API_1) ------
            // Distinct claimants need distinct Faction/Pawn instances; plain `new` works offline (no live Game touched).
            Case("ClaimWipe_removes_every_foreign_stored_basis_and_keeps_the_colony", () =>
            {
                var colony = ClaimantRef.OfCommons(new RimWorld.Faction());
                var x = ClaimantRef.OfCommons(new RimWorld.Faction());
                var y = ClaimantRef.OfCommons(new RimWorld.Faction());
                var list = new List<ClaimRecord>
                {
                    new ClaimRecord(x, 1f, ClaimBasis.Stolen, 10),
                    new ClaimRecord(y, 1f, ClaimBasis.BattleLootOrigin, 20),
                    new ClaimRecord(colony, 1f, ClaimBasis.Purchased, 30),
                };
                var removed = new List<ClaimRecord>();
                int n = ClaimWipe.RemoveForeign(list, colony, removed);
                Assert(n == 2, "returned " + n + ", want 2");
                Assert(list.Count == 1 && list[0].Basis == ClaimBasis.Purchased && list[0].Claimant.Equals(colony), "only the colony's Purchased record survives");
                Assert(removed.Count == 2, "removed list carries the two wiped records");
            });
            Case("ClaimWipe_control_a_list_of_only_the_colony_loses_nothing", () =>
            {
                var colony = ClaimantRef.OfCommons(new RimWorld.Faction());
                var list = new List<ClaimRecord> { new ClaimRecord(colony, 1f, ClaimBasis.Gifted, 1) };
                Assert(ClaimWipe.RemoveForeign(list, colony, null) == 0 && list.Count == 1, "colony-only list must be untouched");
                Assert(ClaimWipe.RemoveForeign(null, colony, null) == 0, "null list is a zero, not a throw");
            });
            Case("ClaimWipe_empty_after_wipe_means_the_ledger_can_drop_the_entry", () =>
            {
                var colony = ClaimantRef.OfCommons(new RimWorld.Faction());
                var x = ClaimantRef.OfCommons(new RimWorld.Faction());
                var list = new List<ClaimRecord> { new ClaimRecord(x, 1f, ClaimBasis.Looted, 1) };
                ClaimWipe.RemoveForeign(list, colony, null);
                Assert(list.Count == 0, "all foreign: list ends empty");
            });

            // --------------------------------------------------- the word of a thing (WORD_OF_A_THING.md) ------
            Case("Word_a_town_starts_one_only_when_shown_there_and_somebody_looks", () =>
            {
                foreach (bool shown in new[] { false, true }) foreach (bool town in new[] { false, true }) foreach (bool looks in new[] { false, true })
                    Assert(RM_WordKernel.InTown(shown, town, looks) == (shown && town && looks), $"town {shown} {town} {looks}");
            });
            Case("Word_a_trader_must_see_the_wearer_a_voice_on_the_comms_sees_nothing", () =>
            {
                Assert(RM_WordKernel.WithTrader(true, false), "worn before the trader's eyes");
                Assert(!RM_WordKernel.WithTrader(true, true), "worn while speaking over the comms");
                Assert(!RM_WordKernel.WithTrader(false, false), "nothing shown");
            });
            Case("Word_an_offer_counts_whatever_becomes_of_it_and_a_gift_is_no_sale", () =>
            {
                Assert(RM_WordKernel.Offered(1, false), "one piece up for sale");
                Assert(!RM_WordKernel.Offered(0, false), "nothing up for sale");
                Assert(!RM_WordKernel.Offered(-3, false), "buying is no offer");
                Assert(!RM_WordKernel.Offered(1, true), "a gift");
            });
            Case("Word_arrives_after_its_days_and_not_before", () =>
            {
                int due = RM_WordKernel.Due(1000, PropertyTuning.WordDelayDays, 60000);
                Assert(due == 61000, "one day by default, got " + due);
                Assert(!RM_WordKernel.Arrives(60999, due) && RM_WordKernel.Arrives(61000, due), "on its tick");
                Assert(RM_WordKernel.Due(1000, 0f, 60000) == 1000 && RM_WordKernel.Due(1000, -1f, 60000) == 1000, "zero days: at once, never in the past");
            });
            Case("Word_says_what_was_seen_and_where", () =>
            {
                Assert(RM_WordKernel.Sentence(RM_WordEvent.Town, true, "Mos Eisley") == "You were seen wearing it in Mos Eisley.", "worn in town");
                Assert(RM_WordKernel.Sentence(RM_WordEvent.Town, false, "Mos Eisley") == "You were seen carrying it in Mos Eisley.", "carried in town");
                Assert(RM_WordKernel.Sentence(RM_WordEvent.Trader, true, "Kira") == "You wore it when you dealt with Kira.", "trader");
                Assert(RM_WordKernel.Sentence(RM_WordEvent.Offer, false, "Kira") == "You offered it for sale to Kira.", "offer");
                Assert(RM_WordKernel.Notice("The trader", false, false, "helmet", null) == "The trader looks a long time at the helmet.", "notice");
                Assert(RM_WordKernel.Notice("People in Anchorhead", true, false, "helmet", "Kik") == "People in Anchorhead look a long time at the helmet on Kik.", "notice in town");
                Assert(RM_WordKernel.Notice("The trader", false, true, "helmet", null) == "The trader asks twice about the helmet.", "a voice has no eyes");
            });

            Console.WriteLine($"\n{Pass.Count}/{Pass.Count + Fail.Count} passed");
            return Fail.Count == 0 ? 0 : 1;
        }
    }
}
