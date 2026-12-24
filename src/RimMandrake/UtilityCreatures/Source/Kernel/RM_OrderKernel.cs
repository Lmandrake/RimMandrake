using System;
using System.Collections.Generic;
using System.Globalization;
using System.Text;

namespace RimMandrake.UtilityCreatures
{
	/// <summary>
	/// Pawn eligibility snapshot read at drag release.
	/// </summary>
	public struct RM_OrderPawnState
	{
		public RM_UtilitySpeciesRole Role;
		public bool IsPlayerFaction;
		public bool IsSpawned;
		public bool IsDead;
		public bool IsDowned;
		public bool IsAsleep;
		public bool InMentalState;
		public bool HasLearnedSpeciesTrainable;
	}

	/// <summary>
	/// Single dragged cell snapshot evaluated by the drag validator.
	/// Note: InHomeArea and InAnimalPen are carried explicitly so tests verify that ordered commands
	/// IGNORE home area (dig_pit) and IGNORE pen containment (R_COMMAND_LEAVES_PEN).
	/// </summary>
	public struct RM_OrderCellInfo
	{
		public RM_CellPos Pos;
		public bool InBounds;
		public bool Fogged;
		public bool HasTree;
		public bool CanDigGround;
		public string DigGroundRefusal;
		public int CurrentDepth;
		public int ColonistCap;
		public bool ReachableByAnimal;
		public bool InHomeArea;
		public bool InAnimalPen;
	}

	/// <summary>
	/// Result of validating one drag release. On refusal, Accepted is false, Message is non-empty,
	/// and AcceptedCells is empty (nothing is stored).
	/// </summary>
	public sealed class RM_OrderValidationResult
	{
		public bool Accepted;
		public RM_CommandKind Kind;
		public RM_RefusalReason Reason;
		public string Message;
		public RM_CellPos FailedCell;
		public int TargetDepth;
		public List<RM_CellPos> AcceptedCells = new List<RM_CellPos>();
	}

	/// <summary>
	/// Shipped drag validator (bars refused_at_drag, clear_trees, dig_pit, inv_refuse_at_click, R_FOOTPRINT_REFUSED_WHOLE).
	/// Verse-free: compiled directly into both RimMandrakeUtilityCreatures.dll and the net8.0 SelfTest.
	/// </summary>
	public static class RM_OrderValidator
	{
		private static RM_OrderValidationResult Refuse(RM_RefusalReason reason, string message, RM_CellPos failedCell = default)
		{
			return new RM_OrderValidationResult
			{
				Accepted = false,
				Kind = RM_CommandKind.None,
				Reason = reason,
				Message = message,
				FailedCell = failedCell,
			};
		}

		public static RM_OrderValidationResult ValidateDrag(
			RM_OrderPawnState pawn,
			RM_UtilitySettingsSnapshot settings,
			IReadOnlyList<RM_OrderCellInfo> draggedCells)
		{
			if (!settings.CommandsEnabled)
			{
				return Refuse(RM_RefusalReason.CommandsDisabled, "Utility creature commands are switched off in Mod Settings.");
			}
			if (pawn.Role == RM_UtilitySpeciesRole.None)
			{
				return Refuse(RM_RefusalReason.NotUtilitySpecies, "This creature cannot take utility work commands.");
			}
			if (!pawn.IsPlayerFaction)
			{
				return Refuse(RM_RefusalReason.NotPlayerFaction, "Only colony animals can be commanded.");
			}
			if (!pawn.IsSpawned || pawn.IsDead)
			{
				return Refuse(RM_RefusalReason.AnimalDeadOrUnspawned, "Cannot command: animal is unavailable.");
			}
			if (!pawn.HasLearnedSpeciesTrainable)
			{
				return Refuse(RM_RefusalReason.NotTrained, "Cannot command: animal has not learned its work training.");
			}
			if (pawn.IsDowned)
			{
				return Refuse(RM_RefusalReason.AnimalDowned, "Cannot command: animal is downed.");
			}
			if (pawn.IsAsleep)
			{
				return Refuse(RM_RefusalReason.AnimalAsleep, "Cannot command: animal is asleep.");
			}
			if (pawn.InMentalState)
			{
				return Refuse(RM_RefusalReason.AnimalMentalState, "Cannot command: animal is in a mental state.");
			}
			if (draggedCells == null || draggedCells.Count == 0)
			{
				return Refuse(RM_RefusalReason.EmptyArea, "No cells selected.");
			}

			if (pawn.Role == RM_UtilitySpeciesRole.Feller)
			{
				return ValidateClearTrees(draggedCells);
			}
			return ValidateDigPit(draggedCells);
		}

		private static RM_OrderValidationResult ValidateClearTrees(IReadOnlyList<RM_OrderCellInfo> draggedCells)
		{
			// R_FOOTPRINT_REFUSED_WHOLE: felling area ignores cells without trees (bushes, crops, rock, walls, bare ground).
			var seen = new HashSet<RM_CellPos>();
			var treeCells = new List<RM_CellPos>();
			var reachableTrees = new List<RM_CellPos>();

			for (int i = 0; i < draggedCells.Count; i++)
			{
				RM_OrderCellInfo c = draggedCells[i];
				if (!c.InBounds || c.Fogged || !c.HasTree)
				{
					continue;
				}
				if (!seen.Add(c.Pos))
				{
					continue;
				}
				treeCells.Add(c.Pos);
				if (c.ReachableByAnimal)
				{
					reachableTrees.Add(c.Pos);
				}
			}

			if (treeCells.Count == 0)
			{
				return Refuse(RM_RefusalReason.NoTreesInArea, "Cannot clear trees: no trees in the selected area.");
			}
			if (reachableTrees.Count == 0)
			{
				return Refuse(RM_RefusalReason.AreaUnreachable, "Cannot clear trees: animal cannot reach the selected area.", treeCells[0]);
			}

			return new RM_OrderValidationResult
			{
				Accepted = true,
				Kind = RM_CommandKind.ClearTrees,
				Reason = RM_RefusalReason.None,
				Message = null,
				TargetDepth = 0,
				AcceptedCells = reachableTrees,
			};
		}

		private static RM_OrderValidationResult ValidateDigPit(IReadOnlyList<RM_OrderCellInfo> draggedCells)
		{
			// R_FOOTPRINT_REFUSED_WHOLE: a pit footprint with ANY cell that cannot be dug is refused whole.
			// Home area is NOT a barrier for an ordered pit (dig_pit).
			// Depth rule (user's ruling at his walk, 2026-12-11): an area of uneven depth is flattened to its DEEPEST
			// square; an area that is already flat goes one level down. No square is dug below the target, and a target
			// over any square's colonist cap refuses the whole drag.
			var seen = new HashSet<RM_CellPos>();
			var unique = new List<RM_OrderCellInfo>();
			int deepest = 0;
			int shallowest = int.MaxValue;
			int lowestCap = int.MaxValue;
			RM_CellPos lowestCapPos = default;

			for (int i = 0; i < draggedCells.Count; i++)
			{
				RM_OrderCellInfo c = draggedCells[i];
				if (!seen.Add(c.Pos))
				{
					continue;
				}
				if (!c.InBounds || c.Fogged)
				{
					return Refuse(RM_RefusalReason.CellCannotBeDug, "Cannot dig pit: footprint includes out-of-bounds or fogged ground.", c.Pos);
				}
				int cap = c.ColonistCap > 0 ? c.ColonistCap : 4;
				if (!c.CanDigGround)
				{
					string why = string.IsNullOrWhiteSpace(c.DigGroundRefusal)
						? "ground cannot be dug"
						: c.DigGroundRefusal.Trim();
					return Refuse(RM_RefusalReason.CellCannotBeDug, "Cannot dig pit: " + why, c.Pos);
				}
				if (c.CurrentDepth > deepest)
				{
					deepest = c.CurrentDepth;
				}
				if (c.CurrentDepth < shallowest)
				{
					shallowest = c.CurrentDepth;
				}
				if (cap < lowestCap)
				{
					lowestCap = cap;
					lowestCapPos = c.Pos;
				}
				unique.Add(c);
			}

			if (unique.Count == 0)
			{
				return Refuse(RM_RefusalReason.EmptyArea, "No cells selected.");
			}

			bool flat = deepest == shallowest;
			int targetDepth = flat ? deepest + 1 : deepest;
			if (targetDepth > lowestCap)
			{
				return Refuse(RM_RefusalReason.CellCannotBeDug,
					flat
						? "Cannot dig pit: cell is already at colonist dig depth."
						: "Cannot dig pit: part of the area is deeper than colonists may dig the rest.",
					lowestCapPos);
			}

			// Only the squares shallower than the target are work; a square already at it needs no work and no reach.
			var cells = new List<RM_CellPos>();
			for (int i = 0; i < unique.Count; i++)
			{
				RM_OrderCellInfo c = unique[i];
				if (c.CurrentDepth >= targetDepth)
				{
					continue;
				}
				if (!c.ReachableByAnimal)
				{
					return Refuse(RM_RefusalReason.AreaUnreachable, "Cannot dig pit: animal cannot reach the selected footprint.", c.Pos);
				}
				cells.Add(c.Pos);
			}

			return new RM_OrderValidationResult
			{
				Accepted = true,
				Kind = RM_CommandKind.DigPit,
				Reason = RM_RefusalReason.None,
				Message = null,
				TargetDepth = targetDepth,
				AcceptedCells = cells,
			};
		}
	}

	/// <summary>One square beside the square an animal is to dig.</summary>
	public struct RM_StandCandidate
	{
		/// <summary>The animal can stand on the square and reach it.</summary>
		public bool Usable;
		/// <summary>The square's pit depth (0 = ground level).</summary>
		public int Depth;
		/// <summary>The square is one that the animal's command still has to dig.</summary>
		public bool InCommand;
	}

	/// <summary>
	/// Where an animal that stands ON the square it is to dig stands instead. The walk to a dig ends at PathEndMode.Touch,
	/// which is met on the square, and the command picks the nearest square first, which is the animal's own. An animal
	/// that digs under its feet to the colonist depth stands in a pit deeper than it climbs (found live, sitting of
	/// 2026-12-10: trapped at depth 6, every later command AreaUnreachable).
	/// </summary>
	public static class RM_StandBesideRule
	{
		/// <summary>The index of the square to stand on, or -1 for none. Never a square deeper than the animal's own
		/// (ownDepth): the animal does not step down into a pit to dig. The highest ground comes first, then a square
		/// outside the command, then the order given.</summary>
		public static int Pick(int ownDepth, IList<RM_StandCandidate> beside)
		{
			int best = -1;
			if (beside == null)
			{
				return best;
			}
			for (int i = 0; i < beside.Count; i++)
			{
				RM_StandCandidate c = beside[i];
				if (!c.Usable || c.Depth > ownDepth)
				{
					continue;
				}
				if (best < 0 || c.Depth < beside[best].Depth
					|| (c.Depth == beside[best].Depth && !c.InCommand && beside[best].InCommand))
				{
					best = i;
				}
			}
			return best;
		}
	}

	/// <summary>
	/// Single active command record state machine per animal (bars given_up, inv_interrupted_dropped, inv_standing_area_or_queue).
	/// Holds AT MOST ONE command (never a queue, never a standing area). A new drag replaces any active command.
	/// An interruption drops the record completely and leaves a readable give-up message; a save/load preserves it intact.
	/// </summary>
	public sealed class RM_CommandRecord
	{
		private RM_CommandKind kind = RM_CommandKind.None;
		private int targetDepth;
		private int issuedTick;
		private readonly List<RM_CellPos> remainingCells = new List<RM_CellPos>();

		private RM_GiveUpReason lastGiveUpReason = RM_GiveUpReason.None;
		private int lastGiveUpTick = -1;
		private string lastGiveUpText = "";

		public RM_CommandKind Kind => kind;
		public int TargetDepth => targetDepth;
		public int IssuedTick => issuedTick;
		public IReadOnlyList<RM_CellPos> RemainingCells => remainingCells;
		public bool Active => kind != RM_CommandKind.None && remainingCells.Count > 0;

		public RM_GiveUpReason LastGiveUpReason => lastGiveUpReason;
		public int LastGiveUpTick => lastGiveUpTick;
		public string LastGiveUpText => lastGiveUpText;

		/// <summary>
		/// Accept a validated command. Replaces any active command (no queue).
		/// </summary>
		public void Accept(RM_CommandKind newKind, IReadOnlyList<RM_CellPos> cells, int newTargetDepth, int nowTick)
		{
			if (newKind == RM_CommandKind.None || cells == null || cells.Count == 0)
			{
				ClearActive();
				return;
			}
			if (Active)
			{
				lastGiveUpReason = RM_GiveUpReason.ReplacedByNewCommand;
				lastGiveUpTick = nowTick;
				lastGiveUpText = FormatGiveUpText(kind, RM_GiveUpReason.ReplacedByNewCommand);
			}
			else
			{
				// The give-up line is about the animal's last command: this command is now the last one.
				lastGiveUpReason = RM_GiveUpReason.None;
				lastGiveUpTick = -1;
				lastGiveUpText = "";
			}
			kind = newKind;
			targetDepth = newKind == RM_CommandKind.DigPit ? (newTargetDepth > 0 ? newTargetDepth : 4) : 0;
			issuedTick = nowTick;
			remainingCells.Clear();
			var seen = new HashSet<RM_CellPos>();
			for (int i = 0; i < cells.Count; i++)
			{
				if (seen.Add(cells[i]))
				{
					remainingCells.Add(cells[i]);
				}
			}
		}

		/// <summary>
		/// Picks the nearest remaining cell to the animal (deterministic tie-break by Z then X).
		/// </summary>
		public bool TryPickNextCell(RM_CellPos animalPos, out RM_CellPos nextCell)
		{
			if (!Active)
			{
				nextCell = default;
				return false;
			}
			int bestIdx = 0;
			int bestDist = remainingCells[0].DistanceSquaredTo(animalPos);
			for (int i = 1; i < remainingCells.Count; i++)
			{
				RM_CellPos c = remainingCells[i];
				int d = c.DistanceSquaredTo(animalPos);
				if (d < bestDist
					|| (d == bestDist && (c.Z < remainingCells[bestIdx].Z
						|| (c.Z == remainingCells[bestIdx].Z && c.X < remainingCells[bestIdx].X))))
				{
					bestDist = d;
					bestIdx = i;
				}
			}
			nextCell = remainingCells[bestIdx];
			return true;
		}

		/// <summary>
		/// Marks one cell finished. When the last cell finishes, the command ends cleanly and the animal is free.
		/// </summary>
		public bool MarkCellDone(RM_CellPos cell)
		{
			bool removed = false;
			for (int i = remainingCells.Count - 1; i >= 0; i--)
			{
				if (remainingCells[i] == cell)
				{
					remainingCells.RemoveAt(i);
					removed = true;
				}
			}
			if (remainingCells.Count == 0 && kind != RM_CommandKind.None)
			{
				kind = RM_CommandKind.None;
				targetDepth = 0;
				if (lastGiveUpReason == RM_GiveUpReason.ReplacedByNewCommand)
				{
					lastGiveUpReason = RM_GiveUpReason.None;
					lastGiveUpTick = -1;
					lastGiveUpText = "";
				}
			}
			return removed;
		}

		/// <summary>
		/// Interrupt and drop the active command. Returns true if an active command was dropped.
		/// Nothing of the command remains to resume.
		/// </summary>
		public bool Interrupt(RM_GiveUpReason reason, int nowTick, out string floatingText, out string inspectLine)
		{
			if (!Active || reason == RM_GiveUpReason.None || reason == RM_GiveUpReason.Completed)
			{
				floatingText = null;
				inspectLine = null;
				return false;
			}
			RM_CommandKind droppedKind = kind;
			ClearActive();
			lastGiveUpReason = reason;
			lastGiveUpTick = nowTick;
			lastGiveUpText = FormatGiveUpText(droppedKind, reason);
			floatingText = lastGiveUpText;
			inspectLine = "Last command: " + lastGiveUpText;
			return true;
		}

		public void ClearActive()
		{
			kind = RM_CommandKind.None;
			targetDepth = 0;
			remainingCells.Clear();
		}

		public static string FormatGiveUpText(RM_CommandKind droppedKind, RM_GiveUpReason reason)
		{
			string task = droppedKind == RM_CommandKind.DigPit ? "digging" : "clearing trees";
			switch (reason)
			{
				case RM_GiveUpReason.Hunger: return "Gave up " + task + ": hungry";
				case RM_GiveUpReason.Sleep: return "Gave up " + task + ": sleepy";
				case RM_GiveUpReason.FleeingDanger: return "Gave up " + task + ": fleeing danger";
				case RM_GiveUpReason.Downed: return "Gave up " + task + ": downed";
				case RM_GiveUpReason.MentalState: return "Gave up " + task + ": mental state";
				case RM_GiveUpReason.ReplacedByNewCommand: return "Gave up " + task + ": new command";
				case RM_GiveUpReason.TreesReserved: return "Gave up " + task + ": remaining trees are reserved";
				default: return "Gave up " + task + ": interrupted";
			}
		}

		/// <summary>
		/// Classifies a newly starting job or pawn condition into a give-up cause.
		/// Returns None if the job is one of our own command jobs (continuing the active command).
		/// </summary>
		public static RM_GiveUpReason ClassifyInterruption(string newJobDefName, bool isDowned, bool inMentalState, bool isOurCommandJob)
		{
			return ClassifyInterruption(newJobDefName, isDowned, inMentalState, isOurCommandJob, false);
		}

		/// <summary>
		/// As above, with what vanilla does with the job in hand. vanillaResumes is true when the new job starts with
		/// resumeCurJobAfterwards (PawnUtility.ForceWait of a handler's rope, training or tending: the job in hand is
		/// suspended into the job queue) or is itself taken back from the job queue. A Wait that vanilla resumes is a
		/// pause in the command, not a job that takes the animal: the suspended command job starts again when it ends.
		/// </summary>
		public static RM_GiveUpReason ClassifyInterruption(string newJobDefName, bool isDowned, bool inMentalState, bool isOurCommandJob, bool vanillaResumes)
		{
			if (isOurCommandJob)
			{
				return RM_GiveUpReason.None;
			}
			if (isDowned)
			{
				return RM_GiveUpReason.Downed;
			}
			if (inMentalState)
			{
				return RM_GiveUpReason.MentalState;
			}
			if (!string.IsNullOrEmpty(newJobDefName))
			{
				// Vanilla Pawn_JobTracker.EndCurrentJob starts a 1-tick Wait_MaintainPosture after every Succeeded job of
				// a pawn that is not moving: the pause between two steps of the command, not a job that takes the animal.
				if (newJobDefName == "Wait_MaintainPosture")
				{
					return RM_GiveUpReason.None;
				}
				if (vanillaResumes && newJobDefName == "Wait")
				{
					return RM_GiveUpReason.None;
				}
				if (newJobDefName == "Ingest" || newJobDefName == "PredatorHunt")
				{
					return RM_GiveUpReason.Hunger;
				}
				if (newJobDefName == "LayDown" || newJobDefName == "LayDownAwake" || newJobDefName == "LayDownResting")
				{
					return RM_GiveUpReason.Sleep;
				}
				if (newJobDefName == "Flee" || newJobDefName == "FleeAndCower" || newJobDefName == "ExtinguishSelf")
				{
					return RM_GiveUpReason.FleeingDanger;
				}
				if (newJobDefName == "Wait_Downed")
				{
					return RM_GiveUpReason.Downed;
				}
			}
			return RM_GiveUpReason.OtherJob;
		}

		/// <summary>How long an ended order is still told: one day.</summary>
		public const int GiveUpShowTicks = 60000;

		public bool GiveUpStillTold(int nowTick)
		{
			return !Active && lastGiveUpReason != RM_GiveUpReason.None && lastGiveUpReason != RM_GiveUpReason.Completed
				&& lastGiveUpTick >= 0 && (nowTick - lastGiveUpTick) <= GiveUpShowTicks;
		}

		/// <summary>
		/// The one line of the inspect pane, as the tail of its key in Languages/English/Keyed (RM_UtilityCreatures_Pane_*):
		/// the order at work first, then why the last one was dropped, then the animal's own last act (None when there is
		/// none, or it is too old to tell). Null = no line.
		/// </summary>
		public string PaneKey(int nowTick, bool downedNow, RM_NatureActKind ownActStillTold)
		{
			if (Active)
			{
				bool last = remainingCells.Count == 1;
				if (kind == RM_CommandKind.DigPit) return last ? "Digger_DiggingLast" : "Digger_Digging";
				return last ? "Feller_FellingLast" : "Feller_Felling";
			}
			if (GiveUpStillTold(nowTick))
			{
				// It may be on its feet again within the day.
				if (lastGiveUpReason == RM_GiveUpReason.Downed && !downedNow) return "Beast_GaveUp_Recovered";
				return "Beast_GaveUp_" + lastGiveUpReason;
			}
			return ownActStillTold != RM_NatureActKind.None ? "Beast_Own_" + ownActStillTold : null;
		}

		/// <summary>The record in plain words, for the offline checks and the proof log.</summary>
		public string InspectSummary(int nowTick, int giveUpShowTicks = GiveUpShowTicks)
		{
			if (Active)
			{
				string task = kind == RM_CommandKind.DigPit ? "Digging pit" : "Clearing trees";
				return "Command: " + task + " (" + remainingCells.Count + " cell" + (remainingCells.Count == 1 ? "" : "s") + " left)";
			}
			if (!string.IsNullOrEmpty(lastGiveUpText) && lastGiveUpTick >= 0 && (nowTick - lastGiveUpTick) <= giveUpShowTicks)
			{
				return "Last command: " + lastGiveUpText;
			}
			return null;
		}

		/// <summary>
		/// Compact lossless serialization for offline save/load round-trip testing (d_reload_not_interruption)
		/// and for Scribe persistence backing.
		/// </summary>
		public string SerializeState()
		{
			var sb = new StringBuilder();
			sb.Append((int)kind).Append('|')
				.Append(targetDepth).Append('|')
				.Append(issuedTick).Append('|')
				.Append((int)lastGiveUpReason).Append('|')
				.Append(lastGiveUpTick).Append('|')
				.Append((lastGiveUpText ?? "").Replace("|", "/").Replace("\n", " ")).Append('|');
			for (int i = 0; i < remainingCells.Count; i++)
			{
				if (i > 0) sb.Append(';');
				sb.Append(remainingCells[i].X).Append(',').Append(remainingCells[i].Z);
			}
			return sb.ToString();
		}

		public static RM_CommandRecord DeserializeState(string raw)
		{
			var rec = new RM_CommandRecord();
			if (string.IsNullOrEmpty(raw))
			{
				return rec;
			}
			string[] parts = raw.Split('|');
			if (parts.Length < 7)
			{
				return rec;
			}
			if (int.TryParse(parts[0], NumberStyles.Integer, CultureInfo.InvariantCulture, out int k)
				&& Enum.IsDefined(typeof(RM_CommandKind), k))
			{
				rec.kind = (RM_CommandKind)k;
			}
			int.TryParse(parts[1], NumberStyles.Integer, CultureInfo.InvariantCulture, out rec.targetDepth);
			int.TryParse(parts[2], NumberStyles.Integer, CultureInfo.InvariantCulture, out rec.issuedTick);
			if (int.TryParse(parts[3], NumberStyles.Integer, CultureInfo.InvariantCulture, out int g)
				&& Enum.IsDefined(typeof(RM_GiveUpReason), g))
			{
				rec.lastGiveUpReason = (RM_GiveUpReason)g;
			}
			int.TryParse(parts[4], NumberStyles.Integer, CultureInfo.InvariantCulture, out rec.lastGiveUpTick);
			rec.lastGiveUpText = parts[5] ?? "";

			if (!string.IsNullOrEmpty(parts[6]))
			{
				string[] coords = parts[6].Split(';');
				for (int i = 0; i < coords.Length; i++)
				{
					string[] xz = coords[i].Split(',');
					if (xz.Length == 2
						&& int.TryParse(xz[0], NumberStyles.Integer, CultureInfo.InvariantCulture, out int x)
						&& int.TryParse(xz[1], NumberStyles.Integer, CultureInfo.InvariantCulture, out int z))
					{
						rec.remainingCells.Add(new RM_CellPos(x, z));
					}
				}
			}
			if (rec.remainingCells.Count == 0)
			{
				rec.kind = RM_CommandKind.None;
			}
			return rec;
		}
	}
}
