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
									// badKind 1: a FLAT area standing at the colonist cap (one level lower is over the cap): refused whole.
									CurrentDepth = badKind == 1 ? cap : 0,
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
								Program.Assert(res.Accepted && res.Kind == RM_CommandKind.DigPit && res.AcceptedCells.Count == size && res.TargetDepth == 1,
									"flat ground footprint size=" + size + " cap=" + cap + " must lower one level (target 1), got " + res.TargetDepth);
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

			// 2b. Dig order depth rule (user's ruling at his walk, 2026-12-11): a mixed area flattens to its DEEPEST square;
			// a flat area goes one level down; a target over a square's cap refuses the drag whole.
			{
				const int cap = 4;
				Func<int, int, int, RM_OrderCellInfo> sq = (x, depth, sqCap) => new RM_OrderCellInfo
				{
					Pos = new RM_CellPos(x, 30),
					InBounds = true,
					CanDigGround = true,
					CurrentDepth = depth,
					ColonistCap = sqCap,
					ReachableByAnimal = true,
				};
				// Mixed area (depths 0, 2, 3, 3): target = deepest (3); the two squares at 3 need no work and stay out of the work list.
				RM_OrderValidationResult mixed = RM_OrderValidator.ValidateDrag(digger, settings,
					new List<RM_OrderCellInfo> { sq(0, 0, cap), sq(1, 2, cap), sq(2, 3, cap), sq(3, 3, cap) });
				casesRead++;
				Program.Assert(mixed.Accepted && mixed.Kind == RM_CommandKind.DigPit && mixed.TargetDepth == 3,
					"mixed area must flatten to the deepest square (3), got accepted=" + mixed.Accepted + " target=" + mixed.TargetDepth);
				Program.Assert(mixed.AcceptedCells.Count == 2 && mixed.AcceptedCells.Contains(new RM_CellPos(0, 30)) && mixed.AcceptedCells.Contains(new RM_CellPos(1, 30)),
					"mixed area: only the squares shallower than the target are work, got " + mixed.AcceptedCells.Count);
				// Mixed area with the deepest square first still flattens to the deepest square (3), not the last cell's depth.
				RM_OrderValidationResult mixedDesc = RM_OrderValidator.ValidateDrag(digger, settings,
					new List<RM_OrderCellInfo> { sq(0, 3, cap), sq(1, 0, cap) });
				casesRead++;
				Program.Assert(mixedDesc.Accepted && mixedDesc.Kind == RM_CommandKind.DigPit && mixedDesc.TargetDepth == 3
					&& mixedDesc.AcceptedCells.Count == 1 && mixedDesc.AcceptedCells.Contains(new RM_CellPos(1, 30)),
					"descending-depth mixed area must still flatten to the deepest square (3), got accepted=" + mixedDesc.Accepted + " target=" + mixedDesc.TargetDepth);
				// A square at the target that no animal can reach needs no work, so it does not refuse the drag.
				RM_OrderCellInfo deepUnreachable = sq(2, 3, cap);
				deepUnreachable.ReachableByAnimal = false;
				RM_OrderValidationResult mixedUnreach = RM_OrderValidator.ValidateDrag(digger, settings,
					new List<RM_OrderCellInfo> { sq(0, 1, cap), deepUnreachable });
				casesRead++;
				Program.Assert(mixedUnreach.Accepted && mixedUnreach.Kind == RM_CommandKind.DigPit && mixedUnreach.TargetDepth == 3 && mixedUnreach.AcceptedCells.Count == 1,
					"a square at the target that needs no work must not refuse the drag for reach");
				// A shallow square that needs work and cannot be reached still refuses the mixed drag whole.
				RM_OrderCellInfo shallowUnreachable = sq(0, 1, cap);
				shallowUnreachable.ReachableByAnimal = false;
				RM_OrderValidationResult mixedShallowUnreach = RM_OrderValidator.ValidateDrag(digger, settings,
					new List<RM_OrderCellInfo> { shallowUnreachable, sq(2, 3, cap) });
				casesRead++;
				Program.Assert(!mixedShallowUnreach.Accepted && mixedShallowUnreach.AcceptedCells.Count == 0
					&& mixedShallowUnreach.Reason == RM_RefusalReason.AreaUnreachable && !string.IsNullOrWhiteSpace(mixedShallowUnreach.Message),
					"a mixed drag with an unreachable shallow square must refuse whole");
				// Flat area at ground: target 1.
				RM_OrderValidationResult flatGround = RM_OrderValidator.ValidateDrag(digger, settings,
					new List<RM_OrderCellInfo> { sq(0, 0, cap), sq(1, 0, cap), sq(2, 0, cap) });
				casesRead++;
				Program.Assert(flatGround.Accepted && flatGround.Kind == RM_CommandKind.DigPit && flatGround.TargetDepth == 1 && flatGround.AcceptedCells.Count == 3,
					"flat area at ground must go to 1, got target=" + flatGround.TargetDepth);
				// Flat area in a pit: depth + 1.
				RM_OrderValidationResult flatPit = RM_OrderValidator.ValidateDrag(digger, settings,
					new List<RM_OrderCellInfo> { sq(0, 2, cap), sq(1, 2, cap) });
				casesRead++;
				Program.Assert(flatPit.Accepted && flatPit.Kind == RM_CommandKind.DigPit && flatPit.TargetDepth == 3 && flatPit.AcceptedCells.Count == 2,
					"flat area at depth 2 must go to 3, got target=" + flatPit.TargetDepth);
				// Flat area at the cap: refused whole, with the present message.
				RM_OrderValidationResult flatCap = RM_OrderValidator.ValidateDrag(digger, settings,
					new List<RM_OrderCellInfo> { sq(0, cap, cap), sq(1, cap, cap) });
				casesRead++;
				Program.Assert(!flatCap.Accepted && flatCap.AcceptedCells.Count == 0 && flatCap.Reason == RM_RefusalReason.CellCannotBeDug
					&& flatCap.Message == "Cannot dig pit: cell is already at colonist dig depth.",
					"flat area at the cap must refuse whole with the present message");
				// Flat area where a non-first square stands at its own lower cap: refused whole.
				RM_OrderValidationResult flatCapNonFirst = RM_OrderValidator.ValidateDrag(digger, settings,
					new List<RM_OrderCellInfo> { sq(0, 2, 4), sq(1, 2, 2) });
				casesRead++;
				Program.Assert(!flatCapNonFirst.Accepted && flatCapNonFirst.AcceptedCells.Count == 0
					&& flatCapNonFirst.Reason == RM_RefusalReason.CellCannotBeDug && !string.IsNullOrWhiteSpace(flatCapNonFirst.Message),
					"a flat drag whose target exceeds a non-first square's cap must refuse whole");
				// Mixed area whose deepest square is over another square's cap: refused whole.
				RM_OrderValidationResult overCap = RM_OrderValidator.ValidateDrag(digger, settings,
					new List<RM_OrderCellInfo> { sq(0, 1, 2), sq(1, 3, 4) });
				casesRead++;
				Program.Assert(!overCap.Accepted && overCap.AcceptedCells.Count == 0 && !string.IsNullOrWhiteSpace(overCap.Message),
					"a target over one square's cap must refuse the drag whole");
				// Mixed area whose lower-cap square is not first: still refused whole.
				RM_OrderValidationResult overCapNonFirst = RM_OrderValidator.ValidateDrag(digger, settings,
					new List<RM_OrderCellInfo> { sq(0, 3, 4), sq(1, 1, 2) });
				casesRead++;
				Program.Assert(!overCapNonFirst.Accepted && overCapNonFirst.AcceptedCells.Count == 0
					&& overCapNonFirst.Reason == RM_RefusalReason.CellCannotBeDug && !string.IsNullOrWhiteSpace(overCapNonFirst.Message),
					"a target over a non-first square's cap must refuse the drag whole");
				// Mixed area whose deepest square is exactly at its cap and under every other cap: accepted (a target under the cap never refuses).
				RM_OrderValidationResult atCapMixed = RM_OrderValidator.ValidateDrag(digger, settings,
					new List<RM_OrderCellInfo> { sq(0, 0, cap), sq(1, cap, cap) });
				casesRead++;
				Program.Assert(atCapMixed.Accepted && atCapMixed.Kind == RM_CommandKind.DigPit && atCapMixed.TargetDepth == cap && atCapMixed.AcceptedCells.Count == 1,
					"a mixed area whose deepest square is at the cap flattens to the cap");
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
			Program.Assert(rec.InspectSummary(2200) == null, "a finished replacement must not show the previous command's give-up");
			RM_CommandRecord completedReplacement = RM_CommandRecord.DeserializeState(rec.SerializeState());
			Program.Assert(completedReplacement.LastGiveUpReason == RM_GiveUpReason.None
				&& completedReplacement.LastGiveUpTick < 0 && string.IsNullOrEmpty(completedReplacement.LastGiveUpText)
				&& completedReplacement.InspectSummary(2200) == null, "reload must not show a finished replacement's old give-up");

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

			// A pause that vanilla resumes is not a job that takes the animal. PawnUtility.ForceWait (a handler's rope,
			// training or tending) starts Wait with resumeCurJobAfterwards: the job in hand is suspended into the job
			// queue and comes back when the wait ends (found live, sitting of 2026-12-10: a trainer's interaction in the
			// middle of a dig dropped the command, end reason OtherJob). A Wait that nothing resumes (vanilla's Wait after
			// an errored job) and every other job stay interruptions; downed and a mental state keep their own reason.
			casesRead++;
			Program.Assert(RM_CommandRecord.ClassifyInterruption("Wait", false, false, false, true) == RM_GiveUpReason.None,
				"a forced Wait that vanilla resumes afterwards must not drop a command");
			Program.Assert(RM_CommandRecord.ClassifyInterruption("Wait_MaintainPosture", false, false, false, true) == RM_GiveUpReason.None,
				"a forced Wait_MaintainPosture that vanilla resumes afterwards must not drop a command");
			Program.Assert(RM_CommandRecord.ClassifyInterruption("Wait", false, false, false, false) == RM_GiveUpReason.OtherJob,
				"a Wait that nothing resumes is a job that took the animal");
			Program.Assert(RM_CommandRecord.ClassifyInterruption("FollowRoper", false, false, false, true) == RM_GiveUpReason.OtherJob,
				"only a wait is a pause: a resumed FollowRoper takes the animal");
			Program.Assert(RM_CommandRecord.ClassifyInterruption("Wait", true, false, false, true) == RM_GiveUpReason.Downed,
				"a downed animal gives the command up as downed, pause or not");
			Program.Assert(RM_CommandRecord.ClassifyInterruption("Wait", false, true, false, true) == RM_GiveUpReason.MentalState,
				"an animal in a mental state gives the command up for it, pause or not");

			// The give-up line is about the animal's last command: a newer command that was accepted clears the older
			// give-up, so a pit that the animal finished never reads "Last command: Gave up digging" (found live, sitting
			// of 2026-12-10: the digger finished its second pit and its inspect line still showed the first pit's give-up).
			var later = new RM_CommandRecord();
			later.Accept(RM_CommandKind.DigPit, area1, 4, 5000);
			later.Interrupt(RM_GiveUpReason.Hunger, 5100, out _, out _);
			Program.Assert(later.InspectSummary(5200) == "Last command: Gave up digging: hungry", "the give-up line after the give-up");
			later.Accept(RM_CommandKind.DigPit, area2, 4, 5300);
			casesRead++;
			Program.Assert(later.LastGiveUpReason == RM_GiveUpReason.None && later.LastGiveUpTick < 0 && string.IsNullOrEmpty(later.LastGiveUpText),
				"a newer accepted command must clear the older command's give-up");
			later.MarkCellDone(new RM_CellPos(9, 9));
			later.MarkCellDone(new RM_CellPos(10, 9));
			Program.Assert(!later.Active && later.InspectSummary(5400) == null,
				"a finished command must not show an older command's give-up line");
			RM_CommandRecord laterReload = RM_CommandRecord.DeserializeState(later.SerializeState());
			Program.Assert(laterReload.LastGiveUpReason == RM_GiveUpReason.None && laterReload.InspectSummary(5400) == null,
				"a load must not bring the cleared give-up back");

			// The pane's one line: the order at work, else why the last one was dropped, else the animal's own last act.
			var pane = new RM_CommandRecord();
			var told = new List<string>();
			Program.Assert(pane.PaneKey(0, false, RM_NatureActKind.None) == null, "an animal with nothing to tell has no pane line");
			foreach (RM_NatureActKind act in System.Enum.GetValues(typeof(RM_NatureActKind)))
			{
				casesRead++;
				Program.Assert(RM_NatureKernel.ActOfAnimalMote(act == RM_NatureActKind.None ? "" : RM_NatureKernel.FormatAnimalMote(act)) == act,
					"the saved mote text must name its act: " + act);
				if (act == RM_NatureActKind.None) continue;
				told.Add(pane.PaneKey(0, false, act));
				Program.Assert(told[told.Count - 1] == "Beast_Own_" + act, "own act " + act + " told as " + told[told.Count - 1]);
			}
			pane.Accept(RM_CommandKind.DigPit, area2, 4, 100);
			told.Add(pane.PaneKey(100, false, RM_NatureActKind.DiggerPit));
			Program.Assert(told[told.Count - 1] == "Digger_Digging", "the order at work comes before its own act");
			pane.MarkCellDone(new RM_CellPos(9, 9));
			told.Add(pane.PaneKey(100, false, RM_NatureActKind.None));
			Program.Assert(told[told.Count - 1] == "Digger_DiggingLast", "one cell left has its own line");
			pane.Accept(RM_CommandKind.ClearTrees, area2, 0, 200);
			told.Add(pane.PaneKey(200, false, RM_NatureActKind.None));
			pane.MarkCellDone(new RM_CellPos(9, 9));
			told.Add(pane.PaneKey(200, false, RM_NatureActKind.None));
			pane.ClearActive();
			told.Add(pane.PaneKey(200, false, RM_NatureActKind.FellerCutTree));
			Program.Assert(told[told.Count - 1] == "Beast_GaveUp_ReplacedByNewCommand", "a replaced order is told when the newer one is cleared unfinished");
			pane.Accept(RM_CommandKind.DigPit, area2, 4, 250);
			pane.Accept(RM_CommandKind.ClearTrees, area2, 0, 260);
			pane.MarkCellDone(new RM_CellPos(9, 9));
			pane.MarkCellDone(new RM_CellPos(10, 9));
			Program.Assert(pane.PaneKey(270, false, RM_NatureActKind.FellerCutTree) == "Beast_Own_FellerCutTree",
				"a finished newer order leaves nothing to tell of the replaced one");
			foreach (RM_GiveUpReason why in System.Enum.GetValues(typeof(RM_GiveUpReason)))
			{
				if (why == RM_GiveUpReason.None || why == RM_GiveUpReason.Completed || why == RM_GiveUpReason.ReplacedByNewCommand) continue;
				casesRead++;
				pane = new RM_CommandRecord();
				pane.Accept(RM_CommandKind.DigPit, area2, 4, 300);
				pane.Interrupt(why, 300, out _, out _);
				told.Add(pane.PaneKey(300 + RM_CommandRecord.GiveUpShowTicks, true, RM_NatureActKind.DiggerPit));
				Program.Assert(told[told.Count - 1] == "Beast_GaveUp_" + why, "give-up " + why + " told as " + told[told.Count - 1]);
				Program.Assert(pane.PaneKey(301 + RM_CommandRecord.GiveUpShowTicks, true, RM_NatureActKind.DiggerPit) == "Beast_Own_DiggerPit",
					"after a day the give-up makes room for its own act");
				if (why == RM_GiveUpReason.Downed) told.Add(pane.PaneKey(300, false, RM_NatureActKind.None));
			}
			Program.Assert(told.Contains("Beast_GaveUp_Recovered"), "an animal on its feet again must not read as lying there");
			// Its words: selftest_utilitycreatures_order_kernel.py compares these states with the shipped Keyed file.

			// An animal that stands ON the square it is to dig steps beside it first (found live, sitting of 2026-12-10:
			// the digger dug the square under its feet to depth 6, stood in a pit deeper than it climbs, and every later
			// command read AreaUnreachable). The four squares beside it, in a fixed order.
			var beside = new List<RM_StandCandidate>
			{
				new RM_StandCandidate { Usable = true, Depth = 0, InCommand = true },
				new RM_StandCandidate { Usable = true, Depth = 0, InCommand = false },
				new RM_StandCandidate { Usable = false, Depth = 0, InCommand = false },
				new RM_StandCandidate { Usable = true, Depth = 4, InCommand = false },
			};
			casesRead++;
			Program.Assert(RM_StandBesideRule.Pick(0, beside) == 1, "ground outside the command comes first");
			beside[1] = new RM_StandCandidate { Usable = false, Depth = 0, InCommand = false };
			Program.Assert(RM_StandBesideRule.Pick(0, beside) == 0, "a square of the command at ground level comes before a pit");
			beside[0] = new RM_StandCandidate { Usable = false, Depth = 0, InCommand = true };
			Program.Assert(RM_StandBesideRule.Pick(0, beside) == -1, "the animal never steps down into a deeper pit to dig");
			Program.Assert(RM_StandBesideRule.Pick(4, beside) == 3, "a square as deep as its own is a place to stand");
			beside[0] = new RM_StandCandidate { Usable = true, Depth = 2, InCommand = false };
			beside[1] = new RM_StandCandidate { Usable = true, Depth = 1, InCommand = true };
			Program.Assert(RM_StandBesideRule.Pick(2, beside) == 1, "higher ground comes before a square outside the command");
			Program.Assert(RM_StandBesideRule.Pick(0, null) == -1 && RM_StandBesideRule.Pick(0, new List<RM_StandCandidate>()) == -1,
				"no square beside it: no place to stand");

			// Commands switch off refuses drag immediately.
			RM_OrderValidationResult offRes = RM_OrderValidator.ValidateDrag(digger, RM_UtilitySettingsSnapshot.AllOff(),
				new List<RM_OrderCellInfo> { new RM_OrderCellInfo { Pos = new RM_CellPos(1, 1), InBounds = true, CanDigGround = true, ReachableByAnimal = true, ColonistCap = 4 } });
			casesRead++;
			Program.Assert(!offRes.Accepted && offRes.Reason == RM_RefusalReason.CommandsDisabled, "commands off must refuse drag");

			Console.WriteLine("METRICS[order]: cases_read=" + casesRead + " worst_violations=" + violations + " limit=0");
		}
	}
}
