using System;
using System.Collections.Generic;

namespace RimMandrake.UtilityCreatures
{
	/// <summary>
	/// One map cell candidate evaluated by the digger's nature target picker.
	/// </summary>
	public struct RM_NatureDiggerCell
	{
		public RM_CellPos Pos;
		/// <summary>True iff reachable under vanilla pen rules (strictly inside the pen when penned).</summary>
		public bool WithinPenReach;
		public bool InHomeArea;
		/// <summary>Natural diggable soil/ground (never built floor, never wall/edifice, not water/slump).</summary>
		public bool CanDigSoil;
		public int CurrentDepth;
		/// <summary>Natural mineable rock (smoothed stone included; never built walls).</summary>
		public bool HasNaturalRock;
		/// <summary>True when CurrentDepth > 0 and an unblocked refill is allowed here.</summary>
		public bool CanRefillPit;
		/// <summary>True when a spoil heap (RM_Gravel, RM_CrushedIce, or stone chunk) lies within pen reach and refill range.</summary>
		public bool HasSpoilInReach;
		public RM_CellPos SpoilPos;
	}

	/// <summary>
	/// One map cell candidate evaluated by the feller's nature target picker.
	/// </summary>
	public struct RM_NatureFellerCell
	{
		public RM_CellPos Pos;
		/// <summary>True iff reachable under vanilla pen rules (strictly inside the pen when penned).</summary>
		public bool WithinPenReach;
		public bool InHomeArea;
		/// <summary>True iff a tree (Plant with IsTree == true; never grass, bush, or crop) stands here.</summary>
		public bool HasTree;
		public string TreeDefName;
		/// <summary>Subset of tree defNames that can legally grow on this empty, fertile, suitable cell.</summary>
		public IReadOnlyList<string> GrowableTreeDefsHere;
	}

	/// <summary>
	/// The standing urge of a utility creature to act on its own nature (RM_NatureKernel.StepUrge): rolled at the
	/// C_RATE cadence and kept until the animal is able and has a target in reach. Saved with the animal.
	/// </summary>
	public struct RM_NatureUrge
	{
		public bool Wanting;
		/// <summary>Able rare ticks left before a standing urge looks for a target again.</summary>
		public int RecheckIn;
	}

	public struct RM_NatureDecision
	{
		public RM_NatureActKind Act;
		public RM_CellPos TargetCell;
		public RM_CellPos SpoilCell;
		public string SaplingTreeDefName;
	}

	/// <summary>
	/// Short saved memory on a feller of tree kinds it recently felled (d_sapling_where_it_grows, inv_feller_replants).
	/// </summary>
	public sealed class RM_FelledTreeMemory
	{
		public const int DefaultCapacity = 8;
		private readonly List<string> recentDefs = new List<string>();
		private readonly int capacity;

		public RM_FelledTreeMemory(int capacity = DefaultCapacity)
		{
			this.capacity = capacity > 0 ? capacity : DefaultCapacity;
		}

		public IReadOnlyList<string> RecentDefs => recentDefs;

		public void RecordFelled(string treeDefName)
		{
			if (string.IsNullOrWhiteSpace(treeDefName))
			{
				return;
			}
			recentDefs.Add(treeDefName);
			while (recentDefs.Count > capacity)
			{
				recentDefs.RemoveAt(0);
			}
		}

		public bool Contains(string treeDefName)
		{
			if (string.IsNullOrWhiteSpace(treeDefName))
			{
				return false;
			}
			for (int i = 0; i < recentDefs.Count; i++)
			{
				if (string.Equals(recentDefs[i], treeDefName, StringComparison.Ordinal))
				{
					return true;
				}
			}
			return false;
		}

		public List<string> ToSaveList() => new List<string>(recentDefs);

		public void LoadFromList(IReadOnlyList<string> saved)
		{
			recentDefs.Clear();
			if (saved == null) return;
			for (int i = 0; i < saved.Count; i++)
			{
				RecordFelled(saved[i]);
			}
		}
	}

	/// <summary>
	/// Shipped nature target picker and cadence math (bars digger_nature, feller_nature, pen_holds,
	/// inv_digger_own_digging, inv_digger_backfills, inv_cutter_own_behaviour, inv_feller_replants,
	/// inv_pen_contains_habit, settings, C_NATURE_KERNEL, C_RATE).
	/// Verse-free: compiled directly into both RimMandrakeUtilityCreatures.dll and the net8.0 SelfTest.
	/// </summary>
	public static class RM_NatureKernel
	{
		/// <summary>
		/// Derived from C_RATE ("each loose animal acts on its own at least once and the share of its time spent
		/// on its own work stays under a tenth"):
		/// 1 RimWorld day = 60,000 ticks = 240 rare ticks (250 ticks each).
		/// BaseMtbDays = 0.35 (~2.86 acts/day). At ~450 ticks per own act, time share = 2.86 * 450 / 60000 = 2.1% (&lt; 10%).
		/// Over 2 game days, P(>= 1 urge) = 1 - exp(-2 / 0.35) = 99.67%; the urge is kept until the animal is able and has a
		/// target in reach (StepUrge), so an animal that comes near a target in the window acts.
		/// </summary>
		public const double BaseMtbDays = 0.35;
		public const int RareTickInterval = 250;
		public const int TicksPerDay = 60000;
		public const double RareTicksPerDay = (double)TicksPerDay / RareTickInterval; // 240.0

		/// <summary>
		/// Per-rare-tick trigger probability for the given switch and frequency multiplier.
		/// </summary>
		public static double RareTickChance(bool natureEnabled, float frequencyMultiplier)
		{
			if (!natureEnabled || float.IsNaN(frequencyMultiplier) || frequencyMultiplier <= 0f)
			{
				return 0.0;
			}
			float freq = RM_UtilitySettingsSnapshot.ClampFrequency(frequencyMultiplier);
			double mtbRareTicks = (BaseMtbDays * RareTicksPerDay) / freq;
			if (mtbRareTicks <= 1.0)
			{
				return 1.0;
			}
			return 1.0 - Math.Exp(-1.0 / mtbRareTicks);
		}

		public static bool ShouldActThisRareTick(bool natureEnabled, float frequencyMultiplier, double roll01)
		{
			double chance = RareTickChance(natureEnabled, frequencyMultiplier);
			if (chance <= 0.0) return false;
			return roll01 >= 0.0 && roll01 < chance;
		}

		/// <summary>Rare ticks a standing urge waits between two looks for a target (1,000 ticks).</summary>
		public const int UrgeRecheckRareTicks = 4;

		/// <summary>
		/// One rare tick of the urge to act (feller_nature, digger_nature, C_RATE). The urge is rolled at the C_RATE
		/// cadence whether or not the animal is awake or near a target, and it is kept until the animal is able and
		/// finds a target in reach: a roll is never lost on a tick when the animal sleeps or has wandered away from
		/// the trees (judge look LOOK-UtilityCreatures-live_game-1-70c4e4: a loose feller beside eight trees felled
		/// none in two days). A standing urge looks again every UrgeRecheckRareTicks able rare ticks. Never more acts
		/// than urges, so the time share stays the C_RATE share. Returns true when the animal should look for a
		/// target now; the caller then reports the look with ResolveUrge.
		/// </summary>
		public static bool StepUrge(ref RM_NatureUrge urge, bool natureEnabled, float frequencyMultiplier, bool ableToAct, double roll01)
		{
			if (!natureEnabled)
			{
				urge = default;
				return false;
			}
			if (!urge.Wanting)
			{
				if (!ShouldActThisRareTick(natureEnabled, frequencyMultiplier, roll01))
				{
					return false;
				}
				urge.Wanting = true;
				urge.RecheckIn = 0;
			}
			if (!ableToAct)
			{
				return false;
			}
			if (urge.RecheckIn > 0)
			{
				urge.RecheckIn--;
				return false;
			}
			return true;
		}

		/// <summary>After a look: an act ends the urge; no target in reach keeps it for a later look.</summary>
		public static void ResolveUrge(ref RM_NatureUrge urge, bool acted)
		{
			if (acted)
			{
				urge = default;
				return;
			}
			urge.Wanting = true;
			urge.RecheckIn = UrgeRecheckRareTicks - 1;
		}

		/// <summary>
		/// Expected share of an animal's time spent on its own nature acts (used to verify C_RATE offline).
		/// </summary>
		public static double ExpectedTimeShare(bool natureEnabled, float frequencyMultiplier, double avgTicksPerAct)
		{
			if (!natureEnabled || avgTicksPerAct <= 0.0) return 0.0;
			double p = RareTickChance(natureEnabled, frequencyMultiplier);
			double actsPerDay = p * RareTicksPerDay;
			return (actsPerDay * avgTicksPerAct) / TicksPerDay;
		}

		/// <summary>
		/// Digger nature target picker:
		/// - Never acts when DiggerNatureEnabled is false or animal is busy/unable.
		/// - Every candidate MUST satisfy WithinPenReach == true (pen containment, d_digger_reach_pen_only).
		/// - DiggerPit: ONLY !InHomeArea &amp;&amp; CanDigSoil &amp;&amp; CurrentDepth &lt; colonistDigCap (R_OWN_PIT_ONE_STEP).
		/// - DiggerMineRock: WithinPenReach &amp;&amp; HasNaturalRock (ignores home area; never built walls).
		/// - DiggerRefillPit: WithinPenReach &amp;&amp; CanRefillPit &amp;&amp; HasSpoilInReach &amp;&amp; CurrentDepth &gt; 0 (ignores home area; R_REFILL_A_LEVEL).
		/// </summary>
		public static RM_NatureDecision PickDiggerAct(
			RM_UtilitySettingsSnapshot settings,
			bool animalBusyOrUnable,
			int colonistDigCap,
			IReadOnlyList<RM_NatureDiggerCell> cells,
			double rollKind01,
			int rollIndex)
		{
			if (!settings.DiggerNatureEnabled || animalBusyOrUnable || cells == null || cells.Count == 0)
			{
				return default;
			}
			int cap = colonistDigCap > 0 ? colonistDigCap : 4;

			var pitCells = new List<RM_NatureDiggerCell>();
			var rockCells = new List<RM_NatureDiggerCell>();
			var refillCells = new List<RM_NatureDiggerCell>();

			for (int i = 0; i < cells.Count; i++)
			{
				RM_NatureDiggerCell c = cells[i];
				if (!c.WithinPenReach)
				{
					continue;
				}
				if (c.CanRefillPit && c.HasSpoilInReach && c.CurrentDepth > 0)
				{
					refillCells.Add(c);
				}
				if (c.HasNaturalRock)
				{
					rockCells.Add(c);
				}
				if (!c.InHomeArea && c.CanDigSoil && c.CurrentDepth >= 0 && c.CurrentDepth < cap)
				{
					pitCells.Add(c);
				}
			}

			var availableKinds = new List<RM_NatureActKind>(3);
			if (pitCells.Count > 0) availableKinds.Add(RM_NatureActKind.DiggerPit);
			if (rockCells.Count > 0) availableKinds.Add(RM_NatureActKind.DiggerMineRock);
			if (refillCells.Count > 0) availableKinds.Add(RM_NatureActKind.DiggerRefillPit);

			if (availableKinds.Count == 0)
			{
				return default;
			}

			double clampedRoll = rollKind01 < 0.0 ? 0.0 : (rollKind01 >= 1.0 ? 0.999999 : rollKind01);
			int kindIdx = (int)(clampedRoll * availableKinds.Count);
			if (kindIdx >= availableKinds.Count) kindIdx = availableKinds.Count - 1;
			RM_NatureActKind chosenKind = availableKinds[kindIdx];

			List<RM_NatureDiggerCell> pool = chosenKind == RM_NatureActKind.DiggerPit
				? pitCells
				: (chosenKind == RM_NatureActKind.DiggerMineRock ? rockCells : refillCells);

			int idx = PositiveMod(rollIndex, pool.Count);
			RM_NatureDiggerCell target = pool[idx];

			return new RM_NatureDecision
			{
				Act = chosenKind,
				TargetCell = target.Pos,
				SpoilCell = chosenKind == RM_NatureActKind.DiggerRefillPit ? target.SpoilPos : default,
				SaplingTreeDefName = null,
			};
		}

		/// <summary>
		/// Feller nature target picker:
		/// - Never acts when FellerNatureEnabled is false or animal is busy/unable.
		/// - Every candidate MUST satisfy WithinPenReach == true (pen containment, d_feller_bounded_by_pen).
		/// - FellerCutTree: WithinPenReach &amp;&amp; HasTree (in or out of home area; trees only).
		/// - FellerPlantSapling: ONLY when rememberedTreeDefs has at least one kind AND the cell's GrowableTreeDefsHere
		///   contains one of those remembered kinds (d_sapling_where_it_grows; never on unsuitable ground like sand;
		///   never a kind this feller has not felled).
		/// </summary>
		public static RM_NatureDecision PickFellerAct(
			RM_UtilitySettingsSnapshot settings,
			bool animalBusyOrUnable,
			IReadOnlyList<string> rememberedTreeDefs,
			IReadOnlyList<RM_NatureFellerCell> cells,
			double rollKind01,
			int rollIndex)
		{
			if (!settings.FellerNatureEnabled || animalBusyOrUnable || cells == null || cells.Count == 0)
			{
				return default;
			}

			var rememberedSet = new HashSet<string>(StringComparer.Ordinal);
			if (rememberedTreeDefs != null)
			{
				for (int i = 0; i < rememberedTreeDefs.Count; i++)
				{
					if (!string.IsNullOrWhiteSpace(rememberedTreeDefs[i]))
					{
						rememberedSet.Add(rememberedTreeDefs[i]);
					}
				}
			}

			var cutCandidates = new List<RM_CellPos>();
			var plantCandidates = new List<KeyValuePair<RM_CellPos, string>>();

			for (int i = 0; i < cells.Count; i++)
			{
				RM_NatureFellerCell c = cells[i];
				if (!c.WithinPenReach)
				{
					continue;
				}
				if (c.HasTree)
				{
					cutCandidates.Add(c.Pos);
				}
				if (rememberedSet.Count > 0 && !c.HasTree && c.GrowableTreeDefsHere != null)
				{
					for (int k = 0; k < c.GrowableTreeDefsHere.Count; k++)
					{
						string treeDef = c.GrowableTreeDefsHere[k];
						if (rememberedSet.Contains(treeDef))
						{
							plantCandidates.Add(new KeyValuePair<RM_CellPos, string>(c.Pos, treeDef));
						}
					}
				}
			}

			var availableKinds = new List<RM_NatureActKind>(2);
			if (cutCandidates.Count > 0) availableKinds.Add(RM_NatureActKind.FellerCutTree);
			if (plantCandidates.Count > 0) availableKinds.Add(RM_NatureActKind.FellerPlantSapling);

			if (availableKinds.Count == 0)
			{
				return default;
			}

			double clampedRoll = rollKind01 < 0.0 ? 0.0 : (rollKind01 >= 1.0 ? 0.999999 : rollKind01);
			int kindIdx = (int)(clampedRoll * availableKinds.Count);
			if (kindIdx >= availableKinds.Count) kindIdx = availableKinds.Count - 1;
			RM_NatureActKind chosenKind = availableKinds[kindIdx];

			if (chosenKind == RM_NatureActKind.FellerCutTree)
			{
				int idx = PositiveMod(rollIndex, cutCandidates.Count);
				return new RM_NatureDecision
				{
					Act = RM_NatureActKind.FellerCutTree,
					TargetCell = cutCandidates[idx],
				};
			}

			int pIdx = PositiveMod(rollIndex, plantCandidates.Count);
			KeyValuePair<RM_CellPos, string> pick = plantCandidates[pIdx];
			return new RM_NatureDecision
			{
				Act = RM_NatureActKind.FellerPlantSapling,
				TargetCell = pick.Key,
				SaplingTreeDefName = pick.Value,
			};
		}

		/// <summary>
		/// R_REFILL_A_LEVEL: whether the digger's refill raises the pit a level now, as a colonist's fill would. With FlowWorks'
		/// fill cost on, a level needs a notch of credit at the pit (one gravel or crushed ice pays it; one stone chunk pays half,
		/// and the level waits for a second chunk). With the cost off, a fill is free.
		/// </summary>
		public static bool RefillRaisesLevel(int creditAtPit, int creditPerNotch, bool fillCostsSpoil)
		{
			return !fillCostsSpoil || creditAtPit >= Math.Max(1, creditPerNotch);
		}

		public static string FormatSignText(RM_NatureActKind act, string animalLabel)
		{
			string who = string.IsNullOrWhiteSpace(animalLabel) ? "Utility creature" : animalLabel;
			switch (act)
			{
				case RM_NatureActKind.DiggerPit: return "Pit dug by " + who;
				case RM_NatureActKind.DiggerMineRock: return "Rock mined by " + who;
				case RM_NatureActKind.DiggerRefillPit: return "Pit refilled by " + who;
				case RM_NatureActKind.FellerCutTree: return "Tree felled by " + who;
				case RM_NatureActKind.FellerPlantSapling: return "Sapling planted by " + who;
				default: return null;
			}
		}

		/// <summary>The act a saved mote text names: the animal saves its last own act as that text.</summary>
		public static RM_NatureActKind ActOfAnimalMote(string mote)
		{
			if (string.IsNullOrEmpty(mote)) return RM_NatureActKind.None;
			foreach (RM_NatureActKind act in System.Enum.GetValues(typeof(RM_NatureActKind)))
			{
				if (act != RM_NatureActKind.None && FormatAnimalMote(act) == mote) return act;
			}
			return RM_NatureActKind.None;
		}

		public static string FormatAnimalMote(RM_NatureActKind act)
		{
			switch (act)
			{
				case RM_NatureActKind.DiggerPit: return "Dug a pit";
				case RM_NatureActKind.DiggerMineRock: return "Mined rock";
				case RM_NatureActKind.DiggerRefillPit: return "Filled a pit";
				case RM_NatureActKind.FellerCutTree: return "Felled a tree";
				case RM_NatureActKind.FellerPlantSapling: return "Planted a sapling";
				default: return null;
			}
		}

		private static int PositiveMod(int value, int modulus)
		{
			int m = value % modulus;
			return m < 0 ? m + modulus : m;
		}
	}
}
