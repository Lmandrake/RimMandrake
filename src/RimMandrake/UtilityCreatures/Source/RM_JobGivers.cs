using RimMandrake.FlowWorks;
using RimWorld;
using Verse;
using Verse.AI;

namespace RimMandrake.UtilityCreatures
{
	/// <summary>
	/// Gives the next job for an active player command record (inserted at Animal_PreWander,
	/// below SatisfyBasicNeeds so hunger/sleep preempt and trigger give-up).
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

			Map map = pawn.Map;
			RM_CommandRecord rec = comp.CommandRecord;
			RM_CellPos pawnPos = new RM_CellPos(pawn.Position.x, pawn.Position.z);

			if (rec.Kind == RM_CommandKind.ClearTrees)
			{
				while (rec.TryPickNextCell(pawnPos, out RM_CellPos next))
				{
					IntVec3 c = new IntVec3(next.X, 0, next.Z);
					Plant tree = c.InBounds(map) ? c.GetPlant(map) : null;
					if (tree == null || !tree.Spawned || tree.def.plant == null || !tree.def.plant.IsTree)
					{
						rec.MarkCellDone(next);
						continue;
					}
					if (!pawn.CanReserve(tree))
					{
						return null;
					}
					Job job = JobMaker.MakeJob(RM_UtilityCreaturesDefOf.RM_FellTreeAnimal, tree);
					job.count = 1; // 1 = player command
					return job;
				}
				return null;
			}

			if (rec.Kind == RM_CommandKind.DigPit)
			{
				RM_MapComponent_Excavation ex = map.GetComponent<RM_MapComponent_Excavation>();
				int cap = RimMandrakeFlowWorksSettings.MaxDigDepth;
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
					if (tree == null || !tree.Spawned || tree.def.plant == null || !tree.def.plant.IsTree || !pawn.CanReserve(tree))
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
