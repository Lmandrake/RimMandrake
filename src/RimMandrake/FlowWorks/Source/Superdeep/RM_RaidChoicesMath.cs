using System;

namespace RimMandrake.FlowWorks
{
	/// <summary>
	/// FlowWorks 0.2.0 bar raiders_find_their_own_way (T_RAID_CHOICES_OFFLINE):
	/// pure, Verse-free model of the six raider choices against earthworks:
	/// 1. Moat assault picks swim when no dry bridge is reachable and the swimmer is capable.
	/// 2. Cover choice picks a dug trench ONLY where a way out exists (never a pit cage).
	/// 3. Rescue ladder for a fallen comrade (a short ladder at a 4 m pit fails cleanly without harm or escape).
	/// 4. Tree chop for ladder wood leaves a stump (PlantDestructionMode.Chop).
	/// 5. Jump by gear or gene, with raid jump-pack dressing gated by capability (skipping pawns already able to jump).
	/// 6. Breaking a raised drawbridge winch to leave an island when trapped.
	/// </summary>
	public static class RM_RaidChoicesMath
	{
		public enum MoatChoice
		{
			DryPath,
			Swim,
			Hold
		}

		/// <summary>1. Moat assault: takes a dry path if reachable, else swims when capable and moat is swimmable.</summary>
		public static MoatChoice ChooseMoatAssault(bool dryBridgeReachable, bool canSwim, bool moatSwimmable)
		{
			if (dryBridgeReachable) return MoatChoice.DryPath;
			if (canSwim && moatSwimmable) return MoatChoice.Swim;
			return MoatChoice.Hold;
		}

		/// <summary>2. Cover choice: accepts a dug cover square ONLY when it gives cover AND is not a cage with no way out.</summary>
		public static bool ChooseCoverCell(bool cellGivesCover, bool cellIsCageNoWayOut)
		{
			return cellGivesCover && !cellIsCageNoWayOut;
		}

		/// <summary>3. Short-ladder rescue verdict: a ladder shorter than the drop tries, leaves nobody harmed, and lets nobody out.</summary>
		public static bool ShortLadderFailsWithoutHarm(int pitDepthLevels, int ladderReachLevels, out bool freesFallen, out bool harmsClimber)
		{
			harmsClimber = false;
			if (ladderReachLevels <= 0)
			{
				freesFallen = false;
				return false;
			}
			freesFallen = pitDepthLevels <= ladderReachLevels;
			return !freesFallen;
		}

		/// <summary>4. Chopping a live wood-bearing tree for ladder wood leaves a stump.</summary>
		public static bool ChopLeavesStump(bool isTree, bool isAlreadyStump, bool yieldsWood)
		{
			return isTree && !isAlreadyStump && yieldsWood;
		}

		/// <summary>5a. Jump capability: either a charged jump pack (gear) OR a castable leap ability (gene) with enough range.</summary>
		public static bool CanJumpObstacle(bool hasJumpPackCharge, bool hasLeapGeneAbility, float jumpRange, float gapWidth)
		{
			return (hasJumpPackCharge || hasLeapGeneAbility) && jumpRange >= gapWidth && gapWidth > 0f;
		}

		/// <summary>5b. Dressing by capability: hands a jump pack only to a humanlike raider who does NOT already have jump gear
		/// or a leap gene, can wear it without dropping anything, whose faction fields packs, and whose hash falls in share.</summary>
		public static bool MayDressJumpPack(bool isHumanlike, bool alreadyHasJumpGearOrGene, bool canWearWithoutDrop,
			bool factionCanFieldPacks, int pawnId, float share)
		{
			if (!isHumanlike || alreadyHasJumpGearOrGene || !canWearWithoutDrop || !factionCanFieldPacks)
				return false;
			return RM_RaiderTrenchMath.GetsJumpPack(pawnId, share);
		}

		/// <summary>6. Island escape: attacks a reachable raised drawbridge winch when trapped on an island and winch is breakable.</summary>
		public static bool ShouldBreakWinchToLeaveIsland(bool trappedOnIsland, bool raisedWinchReachable, bool winchUnbreakable)
		{
			return trappedOnIsland && raisedWinchReachable && !winchUnbreakable;
		}
	}
}
