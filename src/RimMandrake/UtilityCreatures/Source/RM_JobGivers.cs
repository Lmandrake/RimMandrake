using RimMandrake.FlowWorks;
using RimWorld;
using Verse;
using Verse.AI;

namespace RimMandrake.UtilityCreatures
{
	/// <summary>
	/// Gives the next job for an active player command record. Inserted at Animal_PreMain, above vanilla's random idle
	/// nodes (mate, nuzzle, start roaming) that dropped a long command between two of its steps (in-game visit 1); it
	/// yields when the animal must eat or sleep or is seriously hurt by temperature, so the needs below take the animal
	/// and the command is given up for that reason (bar given_up). Serious is the stage at which vanilla's
	/// JobGiver_SeekSafeTemperature takes the animal; a yield at Minor let nothing take it for the heat, so it wandered
	/// in the heat and the wander dropped the command.
	/// </summary>
	public class JobGiver_RM_UtilityCommand : ThinkNode_JobGiver
	{
		protected override Job TryGiveJob(Pawn pawn)
		{
			if (!UtilityCreaturesSettings.commandsEnabled || pawn == null || !pawn.Spawned || pawn.Map == null)
			{
				return null;
			}
			CompUtilityCreature comp = pawn.TryGetComp<CompUtilityCreature>();
			if (comp == null || !comp.HasActiveCommand)
			{
				return null;
			}
			if (RM_UtilityJobHelper.NeedsUrgentBreak(pawn)
				|| (pawn.health?.hediffSet != null && pawn.health.hediffSet.HasTemperatureInjury(TemperatureInjuryStage.Serious)))
			{
				return null;
			}

			Map map = pawn.Map;
			RM_CommandRecord rec = comp.CommandRecord;
			RM_CellPos pawnPos = new RM_CellPos(pawn.Position.x, pawn.Position.z);

			if (rec.Kind == RM_CommandKind.ClearTrees)
			{
				Plant nearest = null;
				int nearestDistance = int.MaxValue;
				bool treesReserved = false;
				for (int i = rec.RemainingCells.Count - 1; i >= 0; i--)
				{
					RM_CellPos next = rec.RemainingCells[i];
					IntVec3 c = new IntVec3(next.X, 0, next.Z);
					Plant tree = c.InBounds(map) ? c.GetPlant(map) : null;
					if (tree == null || !tree.Spawned || !RM_TreeRule.IsFellableTree(tree.def))
					{
						rec.MarkCellDone(next);
						continue;
					}
					if (!pawn.CanReserve(tree))
					{
						treesReserved = true;
						continue;
					}
					int distance = next.DistanceSquaredTo(pawnPos);
					if (nearest == null || distance < nearestDistance
						|| (distance == nearestDistance && (c.z < nearest.Position.z
							|| (c.z == nearest.Position.z && c.x < nearest.Position.x))))
					{
						nearest = tree;
						nearestDistance = distance;
					}
				}
				if (nearest == null)
				{
					if (treesReserved)
					{
						comp.NotifyInterrupted(RM_GiveUpReason.TreesReserved);
					}
					return null;
				}
				Job job = JobMaker.MakeJob(RM_UtilityCreaturesDefOf.RM_FellTreeAnimal, nearest);
				job.count = 1; // 1 = player command
				return job;
			}

			if (rec.Kind == RM_CommandKind.DigPit)
			{
				RM_MapComponent_Excavation ex = map.GetComponent<RM_MapComponent_Excavation>();
				// The command's own target depth (flatten to the deepest square, or one level down on a flat area), never over the colonist cap.
				int cap = System.Math.Min(rec.TargetDepth > 0 ? rec.TargetDepth : int.MaxValue, RimMandrakeFlowWorksSettings.MaxDigDepth);
				while (rec.TryPickNextCell(pawnPos, out RM_CellPos next))
				{
					IntVec3 c = new IntVec3(next.X, 0, next.Z);
					if (!c.InBounds(map) || c.GetEdifice(map) != null)
					{
						rec.MarkCellDone(next);
						continue;
					}
					int depth = ex != null ? ex.ExcavatedDepthAt(c) : 0;
					if (depth >= cap)
					{
						rec.MarkCellDone(next);
						continue;
					}
					if (!pawn.CanReserve(c, 1, -1, ReservationLayerDefOf.Floor))
					{
						return null;
					}
					Job job = JobMaker.MakeJob(RM_UtilityCreaturesDefOf.RM_DigPitAnimal, c);
					job.count = 1; // 1 = player command
					return job;
				}
				return null;
			}

			return null;
		}
	}

	/// <summary>
	/// Dispatches a pending unordered nature act chosen by CompUtilityCreature.CompTickRare.
	/// </summary>
	public class JobGiver_RM_UtilityNature : ThinkNode_JobGiver
	{
		protected override Job TryGiveJob(Pawn pawn)
		{
			if (pawn == null || !pawn.Spawned || pawn.Map == null)
			{
				return null;
			}
			CompUtilityCreature comp = pawn.TryGetComp<CompUtilityCreature>();
			if (comp == null || comp.HasActiveCommand)
			{
				return null;
			}
			if (!comp.ConsumePendingNatureAct(out RM_NatureDecision dec))
			{
				return null;
			}

			Map map = pawn.Map;
			IntVec3 targetCell = new IntVec3(dec.TargetCell.X, 0, dec.TargetCell.Z);
			if (!targetCell.InBounds(map))
			{
				return null;
			}

			switch (dec.Act)
			{
				case RM_NatureActKind.DiggerPit:
				{
					if (!UtilityCreaturesSettings.diggerNatureEnabled || targetCell.GetEdifice(map) != null)
					{
						return null;
					}
					if (!pawn.CanReserve(targetCell, 1, -1, ReservationLayerDefOf.Floor))
					{
						return null;
					}
					Job job = JobMaker.MakeJob(RM_UtilityCreaturesDefOf.RM_DigPitAnimal, targetCell);
					job.count = 0; // 0 = unordered nature (one step only)
					return job;
				}

				case RM_NatureActKind.DiggerMineRock:
				{
					if (!UtilityCreaturesSettings.diggerNatureEnabled)
					{
						return null;
					}
					Mineable rock = targetCell.GetEdifice(map) as Mineable;
					if (rock == null || !rock.Spawned || !pawn.CanReserve(rock))
					{
						return null;
					}
					return JobMaker.MakeJob(RM_UtilityCreaturesDefOf.RM_MineRockAnimal, rock);
				}

				case RM_NatureActKind.DiggerRefillPit:
				{
					if (!UtilityCreaturesSettings.diggerNatureEnabled)
					{
						return null;
					}
					Thing spoil = CompUtilityCreature.FindSpoilNearPitWithinPen(pawn, targetCell);
					if (spoil == null || !pawn.CanReserve(targetCell, 1, -1, ReservationLayerDefOf.Floor) || !pawn.CanReserve(spoil, 10, 1))
					{
						return null;
					}
					Job job = JobMaker.MakeJob(RM_UtilityCreaturesDefOf.RM_RefillPitAnimal, targetCell, spoil);
					job.count = 1; // take 1 spoil unit off the heap
					return job;
				}

				case RM_NatureActKind.FellerCutTree:
				{
					if (!UtilityCreaturesSettings.fellerNatureEnabled)
					{
						return null;
					}
					Plant tree = targetCell.GetPlant(map);
					if (tree == null || !tree.Spawned || !RM_TreeRule.IsFellableTree(tree.def) || !pawn.CanReserve(tree))
					{
						return null;
					}
					Job job = JobMaker.MakeJob(RM_UtilityCreaturesDefOf.RM_FellTreeAnimal, tree);
					job.count = 0; // 0 = unordered nature
					return job;
				}

				case RM_NatureActKind.FellerPlantSapling:
				{
					if (!UtilityCreaturesSettings.fellerNatureEnabled || string.IsNullOrEmpty(dec.SaplingTreeDefName))
					{
						return null;
					}
					if (!pawn.CanReserve(targetCell))
					{
						return null;
					}
					return JobMaker.MakeJob(RM_UtilityCreaturesDefOf.RM_PlantSaplingAnimal, targetCell);
				}

				default:
					return null;
			}
		}
	}
}
