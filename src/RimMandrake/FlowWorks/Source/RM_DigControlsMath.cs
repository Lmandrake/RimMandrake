using System;
using System.Collections.Generic;

namespace RimMandrake.FlowWorks
{
	// dig_fill_repair_in_one_place (FlowWorks 0.2.0; census: design/specs/2026-11-13-flowworks-dig-interface-census.md).
	// Pure Verse-free decision model compiled directly into RimMandrakeFlowWorks.SelfTest (DigControlsChecks.cs) and called
	// by Designator_RM_DigControls, JobDriver_DigCanal, JobDriver_FillInCanal and RM_MapComponent_GroundRestore so preview
	// cells and work are guaranteed identical to the real jobs, every supported depth is offered, loose ground (including
	// loose snow) refuses with its reason, and cancelling a fill stops spending spoil.

	public enum RM_DigOrderKind
	{
		DigStep,
		DigToDepth,
		FillStep,
		RestoreGround,
		RepairBreach,
	}

	public enum RM_DigControlGroup
	{
		Dig,
		Fill,
		Repair,
	}

	public struct RM_DigControlSettings
	{
		public bool UnifiedControlsEnabled;
		public bool DigToDepthEnabled;
		public bool FillInEnabled;
		public bool BreachRepairEnabled;
		public bool EdgeSinksEnabled;
		public bool SandMudSlidesBackEnabled;
		public bool DigRockGroundEnabled;
		public bool DigSpoilEnabled;
		public bool IceDigEnabled;
		public bool FillCostsSpoilEnabled;
		public bool CostRisesWithDepth;
		public bool MachineDigEnabled;
		public int ColonistCap;
		public int MachineCap;
		public float RockWorkMultiplier;
		public float LabourMultiplier;
	}

	public struct RM_DigCellState
	{
		public bool InBounds;
		public bool Fogged;
		public bool InNoBuildEdge;
		public bool OnEdge;
		public bool HasEdifice;
		public bool HasSuspensionPart;
		public bool HasPawn;
		public bool HasDigDesignation;
		public bool HasFillDesignation;
		public bool IsRestoreTracked;
		public bool IsSourceWater;
		public bool IsUndugWater;
		public int Depth;
		public int NaturalBedDepth;
		public int BreachScarDepth;
		public int FillCredit;
		public string TerrainDefName;
		public string TerrainCategory;
		public bool TerrainIsSoil;
		public bool TerrainIsRock;
		public bool TerrainIsLayerable;
		public bool TerrainIsDiggable;
	}

	public struct RM_DigCellPreview
	{
		public bool Accepted;
		public string Refusal;
		public int FromDepth;
		public int ToDepth;
		public int Notches;
		public long Work;
		public int SpoilCreditNeeded;
		public bool NeedsMachine;
	}

	public struct RM_DigSelectionPreview
	{
		public int AcceptedCount;
		public int RefusedCount;
		public string FirstRefusal;
		public int TotalNotches;
		public long TotalWork;
		public double DiggerHours;
		public double DiggerDays;
		public int SpoilCreditNeeded;
		public bool NeedsMachine;
	}

	public static class RM_DigControlsMath
	{
		public const string SandMudRefusal = "Sand and mud slide back in: they cannot be dug.";
		public const string LooseSnowRefusal = "Loose snow slides back in: it cannot be dug.";
		public const string SuspensionBridgeRefusal = "Remove the suspension bridge first.";

		/// <summary>The Architect > Orders button reads the same whatever order is active (walk 2026-12-12, station 86: a
		/// button named after its last mode, "Dig to 2 m", hid the Fill order from the player who looked for "Dig / Fill").</summary>
		public const string ButtonName = "Dig / Fill";

		public static string ButtonLabel(RM_DigOrderKind kind) { return ButtonName; }

		/// <summary>The name of one order, for the panel and the line at the mouse. The depth is in notches (0.5 m each).</summary>
		public static string ModeName(RM_DigOrderKind kind, int depthNotches)
		{
			switch (kind)
			{
				case RM_DigOrderKind.DigStep: return "Dig +0.5 m";
				case RM_DigOrderKind.DigToDepth: return "Dig to " + RM_Volume.FormatFloorMetres(depthNotches);
				case RM_DigOrderKind.FillStep: return "Fill in 0.5 m";
				case RM_DigOrderKind.RestoreGround: return "Restore ground";
				default: return "Repair breach";
			}
		}

		public static RM_DigControlGroup GroupOf(RM_DigOrderKind kind)
		{
			switch (kind)
			{
				case RM_DigOrderKind.DigStep:
				case RM_DigOrderKind.DigToDepth:
					return RM_DigControlGroup.Dig;
				case RM_DigOrderKind.FillStep:
				case RM_DigOrderKind.RestoreGround:
					return RM_DigControlGroup.Fill;
				default:
					return RM_DigControlGroup.Repair;
			}
		}

		/// <summary>Orders offered in the unified dig/fill/repair control under the current settings.</summary>
		public static List<RM_DigOrderKind> AvailableOrders(bool unifiedOn, bool digToDepthOn, bool fillInOn, bool breachRepairOn)
		{
			var list = new List<RM_DigOrderKind>();
			if (!unifiedOn) return list;
			list.Add(RM_DigOrderKind.DigStep);
			if (digToDepthOn) list.Add(RM_DigOrderKind.DigToDepth);
			if (fillInOn)
			{
				list.Add(RM_DigOrderKind.FillStep);
				list.Add(RM_DigOrderKind.RestoreGround);
			}
			if (breachRepairOn) list.Add(RM_DigOrderKind.RepairBreach);
			return list;
		}

		/// <summary>Every supported dig depth (1..cap in half-metre notches). Never omits a supported depth.</summary>
		public static int[] SupportedDepths(int colonistCap, bool machineDigOn, int machineCap, bool digToDepthOn)
		{
			int cap = digToDepthOn ? RM_DigDepthMath.DesignationCap(colonistCap, machineDigOn, machineCap) : 1;
			if (cap < 1) cap = 1;
			int[] depths = new int[cap];
			for (int i = 0; i < cap; i++) depths[i] = i + 1;
			return depths;
		}

		public static int ClampSelectedDepth(int target, int colonistCap, bool machineDigOn, int machineCap, bool digToDepthOn)
		{
			int cap = digToDepthOn ? RM_DigDepthMath.DesignationCap(colonistCap, machineDigOn, machineCap) : 1;
			return RM_DigDepthMath.ClampTarget(target, cap);
		}

		/// <summary>Compact quick-pick depth buttons (0.5 m, 1 m, 2 m, colonist cap, 4 m, 8 m, 12 m, max cap) so the player
		/// does not face a 40-row menu while the slider + steppers still reach every supported depth.</summary>
		public static int[] QuickDepthPresets(int colonistCap, bool machineDigOn, int machineCap, bool digToDepthOn)
		{
			int cap = digToDepthOn ? RM_DigDepthMath.DesignationCap(colonistCap, machineDigOn, machineCap) : 1;
			if (cap < 1) cap = 1;
			int[] candidates = { 1, 2, 4, colonistCap, 8, 16, 24, cap };
			var set = new SortedSet<int>();
			foreach (int c in candidates)
			{
				if (c >= 1 && c <= cap) set.Add(c);
			}
			int[] outArr = new int[set.Count];
			set.CopyTo(outArr);
			return outArr;
		}

		/// <summary>Base work of one cut notch before the labour multiplier (called by both preview and JobDriver_DigCanal).</summary>
		public static int CutNotchBaseWork(int currentDepth, bool isHardGround, float rockWorkMult, bool costRisesWithDepth)
		{
			int work = RM_DigDepthMath.WorkToCut(currentDepth + 1, costRisesWithDepth);
			if (isHardGround)
			{
				work = RM_DigDiscoveryMath.RockWork(work, rockWorkMult);
			}
			return work;
		}

		/// <summary>Single source of truth for one cut notch's work (called by both preview and JobDriver_DigCanal.BaseWorkAmount).</summary>
		public static int CutNotchWork(int currentDepth, bool isHardGround, float rockWorkMult, float labourMult, bool costRisesWithDepth)
		{
			return RM_DigDepthMath.LabourWork(CutNotchBaseWork(currentDepth, isHardGround, rockWorkMult, costRisesWithDepth), labourMult);
		}

		/// <summary>Single source of truth for one fill notch's work (called by both preview and JobDriver_FillInCanal.BaseWorkAmount).</summary>
		public static int FillNotchWork(int currentDepth, float labourMult, bool costRisesWithDepth)
		{
			int d = currentDepth < 1 ? 1 : currentDepth;
			int work = RM_DigDepthMath.WorkToCut(d, costRisesWithDepth) / 2;
			return RM_DigDepthMath.LabourWork(work, labourMult);
		}

		/// <summary>Refusal reason for loose ground (sand, mud, marsh, slime, quicksand, loose snow). Null when diggable or switch off.</summary>
		public static string LooseGroundRefusal(string terrainDefName, string terrainCategory, bool isWater, bool isLayerable,
			bool isRock, bool isSoil, bool isDiggable, bool sandMudSlidesBackOn)
		{
			if (!sandMudSlidesBackOn) return null;
			RM_GroundClass cls = RM_GroundClassMath.Classify(terrainDefName, isWater, isLayerable, isRock, isSoil, isDiggable, terrainCategory);
			if (cls != RM_GroundClass.Slumps) return null;
			return RM_GroundClassMath.IsLooseSnow(terrainDefName) ? LooseSnowRefusal : SandMudRefusal;
		}

		private static string DigGroundRefusal(RM_DigCellState cell, RM_DigControlSettings s, bool surface)
		{
			string loose = LooseGroundRefusal(cell.TerrainDefName, cell.TerrainCategory, cell.IsUndugWater,
				cell.TerrainIsLayerable, cell.TerrainIsRock, cell.TerrainIsSoil, cell.TerrainIsDiggable, s.SandMudSlidesBackEnabled);
			if (loose != null) return loose;
			if (!surface) return null;
			RM_GroundClass cls = RM_GroundClassMath.Classify(cell.TerrainDefName, cell.IsUndugWater, cell.TerrainIsLayerable,
				cell.TerrainIsRock, cell.TerrainIsSoil, cell.TerrainIsDiggable, cell.TerrainCategory);
			if (cell.TerrainIsSoil || (s.DigRockGroundEnabled && cell.TerrainIsRock)) return null;
			if (s.DigSpoilEnabled && cls == RM_GroundClass.Rubble) return null;
			if (s.IceDigEnabled && cls == RM_GroundClass.Ice) return null;
			return "Must designate diggable soil, rubble, ice or bare rock ground.";
		}

		private static bool IsHardGround(RM_DigCellState cell, RM_DigControlSettings s)
		{
			RM_GroundClass cls = RM_GroundClassMath.Classify(cell.TerrainDefName, cell.IsUndugWater, cell.TerrainIsLayerable,
				cell.TerrainIsRock, cell.TerrainIsSoil, cell.TerrainIsDiggable, cell.TerrainCategory);
			return (s.DigRockGroundEnabled && cell.TerrainIsRock)
				|| (s.DigSpoilEnabled && cls == RM_GroundClass.Rubble)
				|| (s.IceDigEnabled && cls == RM_GroundClass.Ice);
		}

		private static RM_DigCellPreview Refuse(string why) => new RM_DigCellPreview { Accepted = false, Refusal = why };

		/// <summary>Exact single-cell preview for any order kind, mirroring the designators' acceptance gates and the job drivers' work.</summary>
		public static RM_DigCellPreview PreviewCell(RM_DigOrderKind kind, int targetNotches, RM_DigCellState cell, RM_DigControlSettings s)
		{
			if (!cell.InBounds || cell.Fogged) return Refuse("Out of bounds or fogged.");
			if (kind == RM_DigOrderKind.FillStep || kind == RM_DigOrderKind.RestoreGround)
			{
				return PreviewFill(kind, cell, s);
			}
			return PreviewDig(kind, targetNotches, cell, s);
		}

		private static RM_DigCellPreview PreviewDig(RM_DigOrderKind kind, int targetNotches, RM_DigCellState cell, RM_DigControlSettings s)
		{
			if (kind == RM_DigOrderKind.DigToDepth && !s.DigToDepthEnabled)
				return Refuse("Deepening is switched off in this mod's settings.");
			if (kind == RM_DigOrderKind.RepairBreach && !s.BreachRepairEnabled)
				return Refuse("Breach repair is switched off in this mod's settings.");

			int cap = RM_DigDepthMath.DesignationCap(s.ColonistCap, s.MachineDigEnabled, s.MachineCap);
			int target = 0;
			if (kind == RM_DigOrderKind.DigToDepth)
			{
				target = RM_DigDepthMath.ClampTarget(targetNotches, cap);
			}
			else if (kind == RM_DigOrderKind.RepairBreach)
			{
				target = cell.BreachScarDepth > cell.Depth ? RM_DigDepthMath.ClampTarget(cell.BreachScarDepth, cap) : 0;
				if (target <= 0) return Refuse("No raider breach to repair here.");
			}

			if (cell.InNoBuildEdge && (!s.EdgeSinksEnabled || cell.OnEdge))
				return Refuse("Too close to map edge.");
			if (target == 0 && cell.HasDigDesignation)
				return Refuse("Already being dug.");
			if (cell.HasEdifice)
				return Refuse("Must designate open ground.");
			if (cell.IsUndugWater)
				return Refuse("Already water.");

			if (cell.Depth > 0)
			{
				string slumps = DigGroundRefusal(cell, s, false);
				if (slumps != null) return Refuse(slumps);
				if (!RM_DigDepthMath.MayDeepen(cell.Depth, cap))
					return Refuse("Already at the deepest digging goes.");
				if (target > 0 && cell.Depth >= target)
					return Refuse("Already deep enough.");
				if (!s.DigToDepthEnabled)
					return Refuse("Deepening is switched off in this mod's settings.");
			}
			else
			{
				string refusal = DigGroundRefusal(cell, s, true);
				if (refusal != null) return Refuse(refusal);
				if (cell.NaturalBedDepth > 0)
				{
					int first = cell.NaturalBedDepth + 1 <= cap ? cell.NaturalBedDepth + 1 : -1;
					if (first < 0)
						return Refuse(s.DigToDepthEnabled ? "This dried pond bed is already as deep as digging goes." : "Deepening is switched off in this mod's settings.");
					if (target > 0 && first > target)
						return Refuse("This dried pond bed is already deeper than the chosen depth.");
				}
			}

			if (cell.HasSuspensionPart)
				return Refuse(SuspensionBridgeRefusal);

			int from = cell.Depth;
			if (from == 0 && cell.NaturalBedDepth > 0)
			{
				int first = Math.Min(cell.NaturalBedDepth + 1, cap);
				if (first > 1) from = first - 1;
			}
			int to = target == 0 ? from + 1 : target;
			if (to <= from) return Refuse("Already deep enough.");

			bool hard = IsHardGround(cell, s);
			long totalWork = 0L;
			int notches = 0;
			for (int cur = from; cur < to; cur++)
			{
				totalWork += CutNotchWork(cur, hard, s.RockWorkMultiplier, s.LabourMultiplier, s.CostRisesWithDepth);
				notches++;
			}
			return new RM_DigCellPreview
			{
				Accepted = true,
				Refusal = null,
				FromDepth = from,
				ToDepth = to,
				Notches = notches,
				Work = totalWork,
				SpoilCreditNeeded = 0,
				NeedsMachine = to > s.ColonistCap,
			};
		}

		private static RM_DigCellPreview PreviewFill(RM_DigOrderKind kind, RM_DigCellState cell, RM_DigControlSettings s)
		{
			if (!s.FillInEnabled) return Refuse("Filling in is switched off in this mod's settings.");
			if (kind == RM_DigOrderKind.RestoreGround && cell.IsRestoreTracked)
				return Refuse("Already being restored.");
			if (kind == RM_DigOrderKind.FillStep && cell.HasFillDesignation)
				return Refuse("Already being filled in.");
			if (cell.HasEdifice) return Refuse("Something is built here. Remove it first.");
			if (cell.HasPawn) return Refuse("Someone is down there. Get them out first.");
			if (cell.Depth <= 0)
				return Refuse(cell.IsSourceWater ? "That is natural water, not an excavation." : "Nothing has been dug here.");
			if (cell.HasSuspensionPart)
				return Refuse(SuspensionBridgeRefusal);

			int from = cell.Depth;
			int to = kind == RM_DigOrderKind.FillStep ? from - 1 : 0;
			long totalWork = 0L;
			int notches = 0;
			for (int cur = from; cur > to; cur--)
			{
				totalWork += FillNotchWork(cur, s.LabourMultiplier, s.CostRisesWithDepth);
				notches++;
			}
			int creditNeeded = s.FillCostsSpoilEnabled ? Math.Max(0, notches * RM_GroundClassMath.CreditPerNotch - Math.Max(0, cell.FillCredit)) : 0;
			return new RM_DigCellPreview
			{
				Accepted = true,
				Refusal = null,
				FromDepth = from,
				ToDepth = to,
				Notches = notches,
				Work = totalWork,
				SpoilCreditNeeded = creditNeeded,
				NeedsMachine = false,
			};
		}

		/// <summary>Aggregated preview across a dragged selection of cells.</summary>
		public static RM_DigSelectionPreview PreviewSelection(RM_DigOrderKind kind, int targetNotches, IEnumerable<RM_DigCellState> cells, RM_DigControlSettings s)
		{
			var agg = new RM_DigSelectionPreview();
			if (cells == null) return agg;
			foreach (RM_DigCellState c in cells)
			{
				RM_DigCellPreview p = PreviewCell(kind, targetNotches, c, s);
				if (p.Accepted)
				{
					agg.AcceptedCount++;
					agg.TotalNotches += p.Notches;
					agg.TotalWork += p.Work;
					agg.SpoilCreditNeeded += p.SpoilCreditNeeded;
					if (p.NeedsMachine) agg.NeedsMachine = true;
				}
				else
				{
					agg.RefusedCount++;
					if (agg.FirstRefusal == null && !string.IsNullOrEmpty(p.Refusal))
					{
						agg.FirstRefusal = p.Refusal;
					}
				}
			}
			agg.DiggerHours = RM_DigDepthMath.HoursOfWork(agg.TotalWork);
			agg.DiggerDays = RM_DigDepthMath.DiggerDays(agg.TotalWork);
			return agg;
		}

		/// <summary>Cancel-then-fill law: a fill job aborts immediately if its RM_FillInCanal designation was cancelled.</summary>
		public static bool FillShouldContinue(bool hasFillDesignation) => hasFillDesignation;

		/// <summary>Cancel-then-fill law: a pawn may destroy/tip fill material ONLY while the RM_FillInCanal designation still
		/// stands, spoil cost is on, and credit is still owed.</summary>
		public static bool FillMaySpendSpoil(bool hasFillDesignation, bool fillCostsSpoil, int creditShort)
			=> hasFillDesignation && fillCostsSpoil && creditShort > 0;

		/// <summary>Restore-ground renewal law: put the next RM_FillInCanal order back ONLY when the previous job actually made
		/// the square shallower (<paramref name="depthNow"/> &lt; <paramref name="depthWhenTracked"/>). When the order vanished at
		/// the same depth, the player cancelled it and restore stops.</summary>
		public static bool RestoreShouldRenew(bool hasFillDesignation, int depthNow, int depthWhenTracked, bool canFill)
			=> !hasFillDesignation && canFill && depthNow > 0 && depthNow < depthWhenTracked;
	}
}
