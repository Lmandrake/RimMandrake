using System;
using System.Collections.Generic;
using RimMandrake.FlowWorks;

namespace RimMandrake.UtilityCreatures.SelfTest
{
	/// <summary>
	/// T_ORDER_KERNEL / C_ORDER_KERNEL: sweeps drag validation (refused_at_drag, R_FOOTPRINT_REFUSED_WHOLE),
	/// single-command replacement with no queue (inv_standing_area_or_queue), interruption/give-up across every cause
	/// (given_up, inv_interrupted_dropped), and lossless save/load round-trip at every state (d_reload_not_interruption).
	/// </summary>
	internal static class OrderKernelChecks
	{
		public static void Run()
		{
			int casesRead = 0;
			int violations = 0;
			var settings = RM_UtilitySettingsSnapshot.Defaults();

			Console.WriteLine("RANGE[order]: varies role={Digger,Feller,None}, pawn states={normal,untrained,wild,dead,unspawned,downed,asleep,mental}, "
				+ "area sizes 0..9, terrain mixes (trees, non-tree plants, soil, rock/built-floor/slump, home-area on/off, pen on/off, reachability), "
				+ "depth caps 4..20, every interruption cause, and save/load at every step. "
				+ "Leaves out: real RimWorld pathing, job duration, UI drag visuals (covered by sc_command_yard).");

			// 1. Pawn-state refusal sweep across both utility species + non-utility species.
			RM_UtilitySpeciesRole[] roles = { RM_UtilitySpeciesRole.Digger, RM_UtilitySpeciesRole.Feller, RM_UtilitySpeciesRole.None };
			foreach (RM_UtilitySpeciesRole role in roles)
			{
				var validCell = new RM_OrderCellInfo
				{
					Pos = new RM_CellPos(5, 5),
					InBounds = true,
					HasTree = role == RM_UtilitySpeciesRole.Feller,
					CanDigGround = role == RM_UtilitySpeciesRole.Digger,
					CurrentDepth = 0,
					ColonistCap = RM_DigDepthMath.DefaultMaxDigDepth,
					ReachableByAnimal = true,
				};
				var list = new List<RM_OrderCellInfo> { validCell };

				for (int mask = 0; mask < 128; mask++)
				{
					var pawn = new RM_OrderPawnState
					{
						Role = role,
						IsPlayerFaction = (mask & 1) != 0,
						IsSpawned = (mask & 2) != 0,
						IsDead = (mask & 4) != 0,
						HasLearnedSpeciesTrainable = (mask & 8) != 0,
						IsDowned = (mask & 16) != 0,
						IsAsleep = (mask & 32) != 0,
						InMentalState = (mask & 64) != 0,
					};
					RM_OrderValidationResult res = RM_OrderValidator.ValidateDrag(pawn, settings, list);
					casesRead++;

					bool shouldAccept = role != RM_UtilitySpeciesRole.None
						&& pawn.IsPlayerFaction
						&& pawn.IsSpawned
						&& !pawn.IsDead
						&& pawn.HasLearnedSpeciesTrainable
						&& !pawn.IsDowned
						&& !pawn.IsAsleep
						&& !pawn.InMentalState;

					if (res.Accepted != shouldAccept)
					{
						violations++;
						Program.Assert(false, "pawn mask " + mask + " role=" + role + " expected accepted=" + shouldAccept + " got " + res.Accepted);
					}
					if (!shouldAccept)
					{
						if (string.IsNullOrWhiteSpace(res.Message) || res.AcceptedCells.Count != 0 || res.Reason == RM_RefusalReason.None)
						{
							violations++;
							Program.Assert(false, "refusal lacked message/reason or stored cells on mask " + mask);
						}
					}
				}
			}

			// 2. Digger footprint sweep: R_FOOTPRINT_REFUSED_WHOLE + home area ignored + pen ignored + FlowWorks depth cap respected.
			var digger = new RM_OrderPawnState
			{
				Role = RM_UtilitySpeciesRole.Digger,
				IsPlayerFaction = true,
				IsSpawned = true,
				HasLearnedSpeciesTrainable = true,
			};
			int[] caps = { 4, 6, 8, 12, 20 };
			foreach (int cap in caps)
			{
				for (int size = 1; size <= 9; size++)
				{
					for (int badIdx = -1; badIdx < size; badIdx++)
					{
						for (int badKind = 0; badKind < (badIdx < 0 ? 1 : 5); badKind++)
						{
							var cells = new List<RM_OrderCellInfo>(size);
							for (int i = 0; i < size; i++)
							{
								bool isBad = i == badIdx;
								cells.Add(new RM_OrderCellInfo
								{
									Pos = new RM_CellPos(10 + i, 10),
									InBounds = !(isBad && badKind == 3),
									Fogged = isBad && badKind == 4,
									CanDigGround = !(isBad && badKind == 0),
									DigGroundRefusal = (isBad && badKind == 0) ? "Must designate diggable soil, rubble, ice or bare rock ground." : null,
									CurrentDepth = (isBad && badKind == 1) ? cap : 0,
									ColonistCap = cap,
									ReachableByAnimal = !(isBad && badKind == 2),
									InHomeArea = (i % 2 == 0), // ordered dig MUST accept home-area cells
									InAnimalPen = false,       // ordered dig MUST accept cells outside pen
								});
							}
							RM_OrderValidationResult res = RM_OrderValidator.ValidateDrag(digger, settings, cells);
							casesRead++;
							if (badIdx < 0)
							{
								Program.Assert(res.Accepted && res.AcceptedCells.Count == size && res.TargetDepth == cap,
									"valid pit footprint size=" + size + " cap=" + cap + " was not accepted whole");
							}
							else
							{
								if (res.Accepted || res.AcceptedCells.Count != 0 || string.IsNullOrWhiteSpace(res.Message))
								{
									violations++;
									Program.Assert(false, "mixed footprint badIdx=" + badIdx + " badKind=" + badKind + " was not refused whole");
								}
							}
						}
					}
				}
			}

			// 3. Feller drag sweep: ignores non-tree cells (rock, walls, grass, bushes, crops); refuses bare ground / unreachable.
			var feller = new RM_OrderPawnState
			{
				Role = RM_UtilitySpeciesRole.Feller,
				IsPlayerFaction = true,
				IsSpawned = true,
				HasLearnedSpeciesTrainable = true,
			};
			for (int total = 0; total <= 8; total++)
			{
				for (int trees = 0; trees <= total; trees++)
				{
					for (int reachable = 0; reachable <= trees; reachable++)
					{
						var cells = new List<RM_OrderCellInfo>(total);
						for (int i = 0; i < total; i++)
						{
							bool hasTree = i < trees;
							bool canReach = i < reachable;
							cells.Add(new RM_OrderCellInfo
							{
								Pos = new RM_CellPos(20 + i, 20),
								InBounds = true,
								HasTree = hasTree,
								CanDigGround = false, // rock/wall/non-diggable beside trees must not block felling
								ReachableByAnimal = canReach,
								InHomeArea = (i % 2 == 0),
								InAnimalPen = false,
							});
						}
						RM_OrderValidationResult res = RM_OrderValidator.ValidateDrag(feller, settings, cells);
						casesRead++;
						if (total == 0)
						{
							Program.Assert(!res.Accepted && res.Reason == RM_RefusalReason.EmptyArea, "empty drag must refuse");
						}
						else if (trees == 0)
						{
							Program.Assert(!res.Accepted && res.Reason == RM_RefusalReason.NoTreesInArea, "no-tree drag must refuse");
						}
						else if (reachable == 0)
						{
							Program.Assert(!res.Accepted && res.Reason == RM_RefusalReason.AreaUnreachable, "unreachable trees must refuse");
						}
						else
						{
							Program.Assert(res.Accepted && res.Kind == RM_CommandKind.ClearTrees && res.AcceptedCells.Count == reachable,
								"mixed tree drag expected " + reachable + " cells, got " + res.AcceptedCells.Count);
						}
					}
				}
			}

			// 4. Command record state machine: completion, single-command replacement (no queue), every give-up cause, save round-trip.
			var rec = new RM_CommandRecord();
			var area1 = new List<RM_CellPos> { new RM_CellPos(1, 1), new RM_CellPos(2, 1), new RM_CellPos(3, 1) };
			var area2 = new List<RM_CellPos> { new RM_CellPos(9, 9), new RM_CellPos(10, 9) };

			// Accept -> complete all cells -> free.
			rec.Accept(RM_CommandKind.DigPit, area1, 4, 1000);
			Program.Assert(rec.Active && rec.RemainingCells.Count == 3 && rec.TargetDepth == 4, "accept 3 pit cells");
			for (int step = 0; step < 3; step++)
			{
				// Save/load round trip at EVERY state mid-command (d_reload_not_interruption).
				string blob = rec.SerializeState();
				RM_CommandRecord restored = RM_CommandRecord.DeserializeState(blob);
				casesRead++;
				Program.Assert(restored.Active && restored.Kind == rec.Kind && restored.RemainingCells.Count == rec.RemainingCells.Count
					&& restored.TargetDepth == rec.TargetDepth, "save/load lost command state at step " + step);

				Program.Assert(restored.TryPickNextCell(new RM_CellPos(0, 0), out RM_CellPos next), "pick next cell step " + step);
				rec.MarkCellDone(next);
			}
			Program.Assert(!rec.Active && rec.Kind == RM_CommandKind.None && rec.RemainingCells.Count == 0,
				"command did not end free after last cell");

			// New drag replaces active command — NO queue (inv_standing_area_or_queue).
			rec.Accept(RM_CommandKind.ClearTrees, area1, 0, 2000);
			rec.Accept(RM_CommandKind.ClearTrees, area2, 0, 2100);
			casesRead++;
			Program.Assert(rec.Active && rec.RemainingCells.Count == 2 && rec.LastGiveUpReason == RM_GiveUpReason.ReplacedByNewCommand,
				"new drag must replace, never queue");
			rec.MarkCellDone(new RM_CellPos(9, 9));
			rec.MarkCellDone(new RM_CellPos(10, 9));
			Program.Assert(!rec.Active, "after replaced command finishes, nothing from area1 may resume");

			// Every interruption cause drops the record cleanly and produces readable floating text + inspect line.
			var causes = new[]
			{
				("Ingest", false, false, RM_GiveUpReason.Hunger),
				("LayDown", false, false, RM_GiveUpReason.Sleep),
				("Flee", false, false, RM_GiveUpReason.FleeingDanger),
				("Wait_Downed", true, false, RM_GiveUpReason.Downed),
				("WanderConfused", false, true, RM_GiveUpReason.MentalState),
				("Wait_Wander", false, false, RM_GiveUpReason.OtherJob),
			};
			foreach (var c in causes)
			{
				RM_GiveUpReason classified = RM_CommandRecord.ClassifyInterruption(c.Item1, c.Item2, c.Item3, false);
				Program.Assert(classified == c.Item4, "ClassifyInterruption(" + c.Item1 + ") got " + classified + " expected " + c.Item4);
				Program.Assert(RM_CommandRecord.ClassifyInterruption("RM_DigPitAnimal", false, false, true) == RM_GiveUpReason.None,
					"our own command job must not classify as interruption");
				// Vanilla Pawn_JobTracker.EndCurrentJob starts a 1-tick Wait_MaintainPosture after every Succeeded job of a
				// pawn that is not moving: it is the pause between two steps of the command, never a job that takes the
				// animal (in-game visit 1: every command gave itself up after its first step, end reason OtherJob).
				Program.Assert(RM_CommandRecord.ClassifyInterruption("Wait_MaintainPosture", false, false, false) == RM_GiveUpReason.None,
					"vanilla's between-jobs Wait_MaintainPosture must not drop a command");

				rec.Accept(RM_CommandKind.DigPit, area1, 4, 3000);
				bool dropped = rec.Interrupt(classified, 3500, out string mote, out string inspect);
				casesRead++;
				Program.Assert(dropped && !rec.Active && rec.RemainingCells.Count == 0,
					"interruption " + classified + " did not drop command");
				Program.Assert(!string.IsNullOrWhiteSpace(mote) && !string.IsNullOrWhiteSpace(inspect),
					"interruption " + classified + " lacked readable text");

				// Reload after give-up stays given up (never resurrects dropped order).
				RM_CommandRecord afterReload = RM_CommandRecord.DeserializeState(rec.SerializeState());
				Program.Assert(!afterReload.Active && afterReload.LastGiveUpReason == classified
					&& afterReload.LastGiveUpText == mote, "reload after give-up altered state for " + classified);
			}

			// Commands switch off refuses drag immediately.
			RM_OrderValidationResult offRes = RM_OrderValidator.ValidateDrag(digger, RM_UtilitySettingsSnapshot.AllOff(),
				new List<RM_OrderCellInfo> { new RM_OrderCellInfo { Pos = new RM_CellPos(1, 1), InBounds = true, CanDigGround = true, ReachableByAnimal = true, ColonistCap = 4 } });
			casesRead++;
			Program.Assert(!offRes.Accepted && offRes.Reason == RM_RefusalReason.CommandsDisabled, "commands off must refuse drag");

			Console.WriteLine("METRICS[order]: cases_read=" + casesRead + " worst_violations=" + violations + " limit=0");
		}
	}
}
