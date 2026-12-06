// FlowWorks 0.2.0 raiders_find_their_own_way (T_RAID_CHOICES_OFFLINE):
// Proves the six shipped raider choices against fake maps and runtime wiring:
// 1. Moat assault picks swim when no dry bridge is reachable and the swimmer is capable.
// 2. Cover choice picks a dug trench ONLY where a way out exists (never a cage pit).
// 3. Rescue ladder for a fallen comrade: 3 m pit rescues, 4 m pit with 3 m ladder tries & falls short without harm.
// 4. Tree chop for ladder wood leaves a stump (PlantDestructionMode.Chop).
// 5. Jump by gear or gene, with raid dressing by capability (never double-dressing a leap-gene raider).
// 6. Breaking a raised drawbridge winch to leave an island.
// Planted fault: allowing cover in a pit with no way out fails RaidChoices_moat_cover_ladder_chop_jump_winch_sweep.
using System;
using System.IO;

namespace RimMandrake.FlowWorks.SelfTest
{
	internal static class RaidChoicesChecks
	{
		private static void Assert(bool cond, string msg)
		{
			if (!cond) throw new Exception(msg);
		}

		private static string ModRoot =>
			Path.GetDirectoryName(Path.GetDirectoryName(ContainerMatFixture.Root()));

		private static string SourceRoot => Path.Combine(ModRoot, "Source");

		public static void Run(Action<string, Action> Case)
		{
			Case("RaidChoices_moat_cover_ladder_chop_jump_winch_sweep", () =>
			{
				// 1. Moat assault picks swim when no dry bridge exists and swimmer is capable.
				Assert(RM_RaidChoicesMath.ChooseMoatAssault(false, true, true) == RM_RaidChoicesMath.MoatChoice.Swim,
					"moat assault picks swim when no dry bridge and swimmer capable");
				Assert(RM_RaidChoicesMath.ChooseMoatAssault(true, true, true) == RM_RaidChoicesMath.MoatChoice.DryPath,
					"can-fail: takes dry bridge when reachable");
				Assert(RM_RaidChoicesMath.ChooseMoatAssault(false, false, true) == RM_RaidChoicesMath.MoatChoice.Hold,
					"can-fail: non-swimmer does not pick swim");

				// 2. Cover choice ONLY where a way out exists (never a pit cage with no exit).
				Assert(RM_RaidChoicesMath.ChooseCoverCell(true, false), "dug trench with exit is valid cover");
				Assert(!RM_RaidChoicesMath.ChooseCoverCell(true, true),
					"can-fail: cover must NEVER be chosen in a pit with no way out (cage)");
				Assert(!RM_RaidChoicesMath.ChooseCoverCell(false, false), "non-cover cell not picked");

				// 3. Ladder for a fallen comrade: 3 m (6-level) pit frees him; 4 m (8-level) pit with 3 m ladder falls short without harm.
				bool shortAt8 = RM_RaidChoicesMath.ShortLadderFailsWithoutHarm(8, 6, out bool frees8, out bool harms8);
				Assert(shortAt8 && !frees8 && !harms8, "4 m pit with 3 m ladder falls short without harm and frees nobody");
				bool shortAt6 = RM_RaidChoicesMath.ShortLadderFailsWithoutHarm(6, 6, out bool frees6, out bool harms6);
				Assert(!shortAt6 && frees6 && !harms6, "3 m pit with 3 m ladder succeeds without harm");
				Assert(!RM_PitAccessMath.LadderReaches(8, 0, 6) && RM_PitAccessMath.LadderReaches(6, 0, 6),
					"RM_PitAccessMath.LadderReaches agrees: 6-level ladder reaches 6, not 8");
				Assert(RM_RaiderTrenchMath.FetchFallsShort(new[] { 0, 8 }, 2, 6) && !RM_RaiderTrenchMath.FetchFallsShort(new[] { 0, 6 }, 2, 6),
					"RM_RaiderTrenchMath.FetchFallsShort agrees: 4 m pit falls short, 3 m pit rescues");

				// 4. Tree chop for wood leaves a stump.
				Assert(RM_RaidChoicesMath.ChopLeavesStump(true, false, true), "chopping a grown wood tree leaves a stump");
				Assert(!RM_RaidChoicesMath.ChopLeavesStump(true, true, true), "already a stump is not chopped again");

				// 5. Jump by gear OR gene, and dressing by capability skips pawns that already have a leap gene/gear.
				Assert(RM_RaidChoicesMath.CanJumpObstacle(true, false, 12f, 4f), "jump pack gear clears 4-cell gap");
				Assert(RM_RaidChoicesMath.CanJumpObstacle(false, true, 12f, 4f), "leap gene ability clears 4-cell gap");
				Assert(!RM_RaidChoicesMath.CanJumpObstacle(false, false, 12f, 4f), "pawn without gear or gene cannot jump");
				Assert(!RM_RaidChoicesMath.CanJumpObstacle(true, false, 3f, 4f), "jump shorter than gap fails");
				Assert(!RM_RaidChoicesMath.MayDressJumpPack(true, true, true, true, 1, 1.0f),
					"capability dressing never hands a jump pack to a raider who already has jump gear or a leap gene");
				Assert(RM_RaidChoicesMath.MayDressJumpPack(true, false, true, true, 1, 1.0f),
					"capable humanlike raider without jump ability may receive a jump pack");
				Assert(!RM_RaidChoicesMath.MayDressJumpPack(false, false, true, true, 1, 1.0f),
					"non-humanlike never dressed with jump pack");

				// 6. Island winch break.
				Assert(RM_RaidChoicesMath.ShouldBreakWinchToLeaveIsland(true, true, false),
					"trapped island raider breaks reachable raised winch");
				Assert(!RM_RaidChoicesMath.ShouldBreakWinchToLeaveIsland(false, true, false),
					"not trapped: no need to break winch");
				Assert(!RM_RaidChoicesMath.ShouldBreakWinchToLeaveIsland(true, true, true),
					"unbreakable hold stops winch break");
			});

			Case("RaidChoices_runtime_wiring", () =>
			{
				// Short ladder try in RM_RaiderTrenchMath + RM_RaiderFetchFallen + RM_RaiderTrench.
				string tm = File.ReadAllText(Path.Combine(SourceRoot, "Superdeep", "RM_RaiderTrenchMath.cs"));
				Assert(tm.Contains("FetchFallsShort("), "RM_RaiderTrenchMath.cs must implement FetchFallsShort (short ladder try)");

				string ff = File.ReadAllText(Path.Combine(SourceRoot, "Superdeep", "RM_RaiderFetchFallen.cs"));
				Assert(ff.Contains("RM_RaiderTrenchMath.FetchFallsShort(") && ff.Contains("LadderFor("),
					"RM_RaiderFetchFallen.cs must wire short-ladder try via LadderFor + FetchFallsShort");

				string rt = File.ReadAllText(Path.Combine(SourceRoot, "Superdeep", "RM_RaiderTrench.cs"));
				Assert(rt.Contains("bool fallShort = false") && rt.Contains("fallShort ? 0 : reach"),
					"RM_RaiderTrench.cs LadderJob must support fallShort try");
				Assert(rt.Contains("RM_RaidChoicesMath.MayDressJumpPack(") && rt.Contains("TryGetJump(p,"),
					"RM_RaiderTrench.cs RM_Patch_Raid_JumpPacks must dress by capability (checking existing jump gear/gene)");
				Assert(rt.Contains("Verb_Jump") && rt.Contains("Verb_CastAbilityJump"),
					"RM_RaiderTrench.cs must support both gear (Verb_Jump) and gene (Verb_CastAbilityJump)");
				Assert(rt.Contains("ProofRaidChoices("),
					"RM_RaiderTrench.cs must expose ProofRaidChoices for sc_raid_finds_its_way");

				// Cover cage guard in RM_TrenchCover.cs.
				string tc = File.ReadAllText(Path.Combine(SourceRoot, "RM_TrenchCover.cs"));
				Assert(tc.Contains("IsCageFor(") && tc.Contains("RM_RaidChoicesMath.ChooseCoverCell("),
					"RM_TrenchCover.cs must guard cover choices via IsCageFor and RM_RaidChoicesMath.ChooseCoverCell");

				// Tree chop leaves stump in RM_LadderParity.cs.
				string lp = File.ReadAllText(Path.Combine(SourceRoot, "Superdeep", "RM_LadderParity.cs"));
				Assert(lp.Contains("PlantDestructionMode.Chop"), "RM_LadderParity.cs chop must use PlantDestructionMode.Chop so stump stays");

				// Winch break in RM_DrawbridgeRaid.cs.
				string dr = File.ReadAllText(Path.Combine(SourceRoot, "Pits", "Drawbridge", "RM_DrawbridgeRaid.cs"));
				Assert(dr.Contains("JobGiver_RM_DrawbridgeWinch") && dr.Contains("JobDefOf.AttackMelee"),
					"RM_DrawbridgeRaid.cs must wire winch break via JobGiver_RM_DrawbridgeWinch + AttackMelee");
			});
		}
	}
}
