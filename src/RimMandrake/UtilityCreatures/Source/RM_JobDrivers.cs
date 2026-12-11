using System.Collections.Generic;
using RimMandrake.FlowWorks;
using RimWorld;
using UnityEngine;
using Verse;
using Verse.AI;

namespace RimMandrake.UtilityCreatures
{
	internal static class RM_UtilityJobHelper
	{
		public static float SpeciesWorkSpeed(Pawn pawn)
		{
			if (pawn == null || RM_UtilityCreaturesDefOf.RM_UtilityWorkSpeed == null)
			{
				return RM_WorkSpeedKernel.BaseSpeciesWorkSpeed;
			}
			float v = pawn.GetStatValue(RM_UtilityCreaturesDefOf.RM_UtilityWorkSpeed);
			return v > 0.1f ? v : RM_WorkSpeedKernel.BaseSpeciesWorkSpeed;
		}

		/// <summary>
		/// Yields control back to SatisfyBasicNeeds when an animal mid-command grows hungry or exhausted,
		/// so the next ThinkTree pick starts Ingest/LayDown and triggers RM_Patch_InterruptDropsCommand (bar given_up).
		/// </summary>
		public static bool NeedsUrgentBreak(Pawn pawn)
		{
			if (pawn?.needs == null)
			{
				return false;
			}
			if (pawn.needs.food != null && pawn.needs.food.CurLevelPercentage < 0.25f)
			{
				return true;
			}
			if (pawn.needs.rest != null && pawn.needs.rest.CurLevelPercentage < 0.15f)
			{
				return true;
			}
			return false;
		}

		/// <summary>
		/// The square beside `cell` (north, east, south, west) where an animal that stands on `cell` stands to dig it:
		/// one it can stand on and reach, never deeper than its own (RM_StandBesideRule). False: no such square.
		/// </summary>
		public static bool TryFindStandBeside(Pawn pawn, IntVec3 cell, out IntVec3 spot)
		{
			spot = IntVec3.Invalid;
			Map map = pawn?.Map;
			if (map == null)
			{
				return false;
			}
			RM_MapComponent_Excavation ex = map.GetComponent<RM_MapComponent_Excavation>();
			RM_CommandRecord rec = pawn.TryGetComp<CompUtilityCreature>()?.CommandRecord;
			var beside = new List<RM_StandCandidate>(4);
			for (int i = 0; i < 4; i++)
			{
				IntVec3 c = cell + GenAdj.CardinalDirections[i];
				bool usable = c.InBounds(map) && c.Standable(map) && pawn.CanReach(c, PathEndMode.OnCell, Danger.Deadly);
				bool inCommand = false;
				if (rec != null && rec.Active)
				{
					RM_CellPos pos = new RM_CellPos(c.x, c.z);
					for (int j = 0; j < rec.RemainingCells.Count && !inCommand; j++)
					{
						inCommand = rec.RemainingCells[j].Equals(pos);
					}
				}
				beside.Add(new RM_StandCandidate
				{
					Usable = usable,
					Depth = usable && ex != null ? ex.ExcavatedDepthAt(c) : 0,
					InCommand = inCommand,
				});
			}
			int pick = RM_StandBesideRule.Pick(ex != null ? ex.ExcavatedDepthAt(cell) : 0, beside);
			if (pick < 0)
			{
				return false;
			}
			spot = cell + GenAdj.CardinalDirections[pick];
			return true;
		}
	}

	/// <summary>
	/// Fells one tree using vanilla's plant-cut yield rules (R_YIELD_AS_COLONIST).
	/// Used for both player command (job.count == 1) and feller nature (job.count == 0).
	/// </summary>
	public class JobDriver_RM_FellTreeAnimal : JobDriver
	{
		private float workDone;
		private float totalWork;

		private bool IsCommand => job.count == 1;

		public override bool TryMakePreToilReservations(bool errorOnFailed)
		{
			return pawn.Reserve(job.targetA, job, 1, -1, null, errorOnFailed);
		}

		protected override IEnumerable<Toil> MakeNewToils()
		{
			this.FailOnDespawnedOrNull(TargetIndex.A);
			yield return Toils_Goto.GotoThing(TargetIndex.A, PathEndMode.Touch);

			Toil cut = ToilMaker.MakeToil("RM_FellTreeAnimal_Cut");
			cut.initAction = delegate
			{
				workDone = 0f;
				Plant tree = TargetThingA as Plant;
				totalWork = tree?.def?.plant != null && tree.def.plant.harvestWork > 1f
					? tree.def.plant.harvestWork
					: 800f;
				pawn.pather.StopDead();
			};
			cut.tickAction = delegate
			{
				if (IsCommand && pawn.IsHashIntervalTick(60) && RM_UtilityJobHelper.NeedsUrgentBreak(pawn))
				{
					EndJobWith(JobCondition.InterruptForced);
					return;
				}
				pawn.rotationTracker.FaceTarget(TargetA);
				float rate = RM_WorkSpeedKernel.EffectiveFellWorkPerTick(
					RM_UtilityJobHelper.SpeciesWorkSpeed(pawn),
					UtilityCreaturesSettings.commandWorkSpeedMultiplier);
				workDone += rate;
				if (!IsCommand)
				{
					pawn.TryGetComp<CompUtilityCreature>()?.AddNatureWorkTicks(1);
				}
				if (workDone >= totalWork)
				{
					ReadyForNextToil();
				}
			};
			cut.defaultCompleteMode = ToilCompleteMode.Never;
			cut.handlingFacing = true;
			cut.FailOnCannotTouch(TargetIndex.A, PathEndMode.Touch);
			cut.WithProgressBar(TargetIndex.A, () => totalWork > 0f ? Mathf.Clamp01(workDone / totalWork) : 1f);
			yield return cut;

			Toil finish = ToilMaker.MakeToil("RM_FellTreeAnimal_Finish");
			finish.initAction = delegate
			{
				Plant tree = TargetThingA as Plant;
				if (tree == null || !tree.Spawned)
				{
					return;
				}
				IntVec3 cell = tree.Position;
				string treeDefName = tree.def.defName;
				int yield = tree.YieldNow();
				ThingDef woodDef = tree.def.plant?.harvestedThingDef;

				// Vanilla destructive chop (leaves stump where vanilla leaves one).
				tree.PlantCollected(pawn, PlantDestructionMode.Chop);

				// Vanilla wood yield on the ground (R_YIELD_AS_COLONIST).
				while (yield > 0 && woodDef != null)
				{
					Thing wood = ThingMaker.MakeThing(woodDef);
					wood.stackCount = Mathf.Min(yield, woodDef.stackLimit);
					yield -= wood.stackCount;
					GenPlace.TryPlaceThing(wood, cell, Map, ThingPlaceMode.Near);
				}

				CompUtilityCreature comp = pawn.TryGetComp<CompUtilityCreature>();
				if (comp != null)
				{
					comp.RecordFelledTree(treeDefName);
					if (IsCommand)
					{
						comp.MarkCommandCellDone(cell);
					}
					else
					{
						comp.RecordNatureActCompleted(cell, RM_NatureActKind.FellerCutTree);
					}
				}
			};
			finish.defaultCompleteMode = ToilCompleteMode.Instant;
			yield return finish;
		}

		public override void ExposeData()
		{
			base.ExposeData();
			Scribe_Values.Look(ref workDone, "rmFellWorkDone", 0f);
			Scribe_Values.Look(ref totalWork, "rmFellTotalWork", 0f);
		}
	}

	/// <summary>
	/// Digs one FlowWorks pit step on TargetA using the animal's own body (NO shovel check: d_no_shovel_body_digs).
	/// Uses FlowWorks' own RM_MapComponent_Excavation.DeepenWithin (colonist cap) and DigDiscovery.OnCut (spoil).
	/// job.count == 1: ordered pit (repeats cell via JobGiver until colonist dig depth); job.count == 0: one nature step.
	/// </summary>
	public class JobDriver_RM_DigPitAnimal : JobDriver
	{
		private float workDone;
		private float totalWork;

		private bool IsCommand => job.count == 1;

		public override bool TryMakePreToilReservations(bool errorOnFailed)
		{
			return pawn.Reserve(job.targetA, job, 1, -1, ReservationLayerDefOf.Floor, errorOnFailed);
		}

		protected override IEnumerable<Toil> MakeNewToils()
		{
			yield return Toils_Goto.GotoCell(TargetIndex.A, PathEndMode.Touch);

			// Stand beside the square, never on it: Touch is met ON the square, and an animal that digs under its feet
			// to the colonist depth stands in a pit deeper than it climbs (sitting of 2026-12-10: trapped at depth 6).
			// With no square beside it to stand on, it digs from where it stands, as it did before this toil.
			Toil stepOff = ToilMaker.MakeToil("RM_DigPitAnimal_StepOff");
			stepOff.initAction = delegate
			{
				IntVec3 spot = pawn.Position;
				if (pawn.Position == TargetLocA)
				{
					RM_UtilityJobHelper.TryFindStandBeside(pawn, TargetLocA, out spot);
				}
				// A walk to the animal's own square arrives at once (vanilla's GotoCell does the same).
				pawn.pather.StartPath(spot.IsValid ? spot : pawn.Position, PathEndMode.OnCell);
			};
			stepOff.defaultCompleteMode = ToilCompleteMode.PatherArrival;
			yield return stepOff;

			Toil dig = ToilMaker.MakeToil("RM_DigPitAnimal_Dig");
			dig.initAction = delegate
			{
				workDone = 0f;
				IntVec3 c = TargetLocA;
				RM_MapComponent_Excavation ex = Map.GetComponent<RM_MapComponent_Excavation>();
				int curDepth = ex != null ? ex.ExcavatedDepthAt(c) : 0;
				bool isHard = (RimMandrakeFlowWorksSettings.digRockGroundEnabled && RM_DigDiscovery.RockGroundAt(Map, c) != null)
					|| RM_DigSpoil.IsRubbleAt(Map, c) || RM_DigSpoil.IsIceAt(Map, c);
				int baseWork = RM_DigControlsMath.CutNotchBaseWork(
					curDepth,
					isHard,
					RimMandrakeFlowWorksSettings.digRockWorkMultiplier,
					RimMandrakeFlowWorksSettings.digCostRisesWithDepth);
				totalWork = RM_DigDepthMath.LabourWork(baseWork, RimMandrakeFlowWorksSettings.digLabourMultiplier);
				pawn.pather.StopDead();
			};
			dig.tickAction = delegate
			{
				if (IsCommand && pawn.IsHashIntervalTick(60) && RM_UtilityJobHelper.NeedsUrgentBreak(pawn))
				{
					EndJobWith(JobCondition.InterruptForced);
					return;
				}
				pawn.rotationTracker.FaceCell(TargetLocA);
				float rate = RM_WorkSpeedKernel.EffectiveDigWorkPerTick(
					RM_UtilityJobHelper.SpeciesWorkSpeed(pawn),
					UtilityCreaturesSettings.commandWorkSpeedMultiplier);
				workDone += rate;
				if (!IsCommand)
				{
					pawn.TryGetComp<CompUtilityCreature>()?.AddNatureWorkTicks(1);
				}
				if (workDone >= totalWork)
				{
					ReadyForNextToil();
				}
			};
			dig.defaultCompleteMode = ToilCompleteMode.Never;
			dig.handlingFacing = true;
			dig.FailOnCannotTouch(TargetIndex.A, PathEndMode.Touch);
			dig.WithProgressBar(TargetIndex.A, () => totalWork > 0f ? Mathf.Clamp01(workDone / totalWork) : 1f);
			yield return dig;

			Toil finish = ToilMaker.MakeToil("RM_DigPitAnimal_Finish");
			finish.initAction = delegate
			{
				IntVec3 c = TargetLocA;
				RM_MapComponent_Excavation ex = Map.GetComponent<RM_MapComponent_Excavation>();
				if (ex == null)
				{
					return;
				}
				if (!IsCommand && Map.areaManager?.Home?[c] == true)
				{
					EndJobWith(JobCondition.Incompletable);
					return;
				}

				// d_ordered_pit_depth: colonist dig depth from FlowWorks' live setting.
				int colonistCap = RimMandrakeFlowWorksSettings.MaxDigDepth;
				CompUtilityCreature comp = pawn.TryGetComp<CompUtilityCreature>();
				// An ordered pit digs to the command's target depth (flatten, or one level down), never past the colonist cap.
				int commandTarget = IsCommand && comp != null && comp.CommandRecord.TargetDepth > 0
					? System.Math.Min(comp.CommandRecord.TargetDepth, colonistCap)
					: colonistCap;
				int before = ex.ExcavatedDepthAt(c);
				// A square already at the target needs no cut (a cell dug by someone else while the animal walked).
				int after = IsCommand && before >= commandTarget ? before : ex.DeepenWithin(c, colonistCap);
				if (after > before)
				{
					Map.GetComponent<RM_MapComponent_FillCredit>()?.ClearCredit(c);
					ex.DigDiscovery.OnCut(Map, c, after, pawn);
					// Ensure FlowWorks gravel spoil appears beside pit cuts when FlowWorks' spoil is enabled
					// and soil cut yielded nothing (R_YIELD_AS_COLONIST + inv_digger_ordered_pit).
				}

				if (comp != null)
				{
					if (IsCommand)
					{
						if (after >= commandTarget || after == before)
						{
							comp.MarkCommandCellDone(c);
						}
					}
					else if (after > before)
					{
						comp.RecordNatureActCompleted(c, RM_NatureActKind.DiggerPit);
					}
				}
			};
			finish.defaultCompleteMode = ToilCompleteMode.Instant;
			yield return finish;
		}

		public override void ExposeData()
		{
			base.ExposeData();
			Scribe_Values.Look(ref workDone, "rmDigWorkDone", 0f);
			Scribe_Values.Look(ref totalWork, "rmDigTotalWork", 0f);
		}
	}

	/// <summary>
	/// Digger's unordered rock mining (d_digger_habit_pits_and_rock). Mines natural rock with vanilla yield.
	/// </summary>
	public class JobDriver_RM_MineRockAnimal : JobDriver
	{
		private float workDone;
		private float totalWork;

		public override bool TryMakePreToilReservations(bool errorOnFailed)
		{
			return pawn.Reserve(job.targetA, job, 1, -1, null, errorOnFailed);
		}

		protected override IEnumerable<Toil> MakeNewToils()
		{
			this.FailOnDespawnedOrNull(TargetIndex.A);
			yield return Toils_Goto.GotoThing(TargetIndex.A, PathEndMode.Touch);

			Toil mine = ToilMaker.MakeToil("RM_MineRockAnimal_Mine");
			mine.initAction = delegate
			{
				workDone = 0f;
				Thing rock = TargetThingA;
				totalWork = rock != null && rock.HitPoints > 0 ? rock.HitPoints * 4f : 1200f;
				pawn.pather.StopDead();
			};
			mine.tickAction = delegate
			{
				pawn.rotationTracker.FaceTarget(TargetA);
				float rate = RM_WorkSpeedKernel.EffectiveDigWorkPerTick(
					RM_UtilityJobHelper.SpeciesWorkSpeed(pawn),
					UtilityCreaturesSettings.commandWorkSpeedMultiplier);
				workDone += rate;
				pawn.TryGetComp<CompUtilityCreature>()?.AddNatureWorkTicks(1);
				if (workDone >= totalWork)
				{
					ReadyForNextToil();
				}
			};
			mine.defaultCompleteMode = ToilCompleteMode.Never;
			mine.handlingFacing = true;
			mine.FailOnCannotTouch(TargetIndex.A, PathEndMode.Touch);
			mine.WithProgressBar(TargetIndex.A, () => totalWork > 0f ? Mathf.Clamp01(workDone / totalWork) : 1f);
			yield return mine;

			Toil finish = ToilMaker.MakeToil("RM_MineRockAnimal_Finish");
			finish.initAction = delegate
			{
				Mineable rock = TargetThingA as Mineable;
				if (rock == null || !rock.Spawned)
				{
					return;
				}
				IntVec3 cell = rock.Position;
				rock.DestroyMined(pawn.Faction == Faction.OfPlayer ? pawn : null);
				pawn.TryGetComp<CompUtilityCreature>()?.RecordNatureActCompleted(cell, RM_NatureActKind.DiggerMineRock);
			};
			finish.defaultCompleteMode = ToilCompleteMode.Instant;
			yield return finish;
		}

		public override void ExposeData()
		{
			base.ExposeData();
			Scribe_Values.Look(ref workDone, "rmMineWorkDone", 0f);
			Scribe_Values.Look(ref totalWork, "rmMineTotalWork", 0f);
		}
	}

	/// <summary>
	/// Digger's unordered pit refill (R_REFILL_A_LEVEL, inv_digger_backfills).
	/// Carries 1 unit of nearby spoil (RM_Gravel, RM_CrushedIce, or stone chunk) into a FlowWorks pit cell
	/// and raises it by one level using FlowWorks' own FillIn(c) and RM_MapComponent_FillCredit. No shovel check.
	/// </summary>
	public class JobDriver_RM_RefillPitAnimal : JobDriver
	{
		private float workDone;
		private float totalWork;

		public override bool TryMakePreToilReservations(bool errorOnFailed)
		{
			if (!pawn.Reserve(job.targetA, job, 1, -1, ReservationLayerDefOf.Floor, errorOnFailed))
			{
				return false;
			}
			return pawn.Reserve(job.targetB, job, 10, 1, null, errorOnFailed);
		}

		protected override IEnumerable<Toil> MakeNewToils()
		{
			yield return Toils_Goto.GotoThing(TargetIndex.B, PathEndMode.ClosestTouch)
				.FailOnDespawnedOrNull(TargetIndex.B);
			yield return Toils_Haul.StartCarryThing(TargetIndex.B, false, true);
			yield return Toils_Goto.GotoCell(TargetIndex.A, PathEndMode.Touch);

			Toil tip = ToilMaker.MakeToil("RM_RefillPitAnimal_Tip");
			tip.initAction = delegate
			{
				Thing carried = pawn.carryTracker?.CarriedThing;
				RM_MapComponent_FillCredit credit = Map.GetComponent<RM_MapComponent_FillCredit>();
				if (carried == null || credit == null)
				{
					EndJobWith(JobCondition.Incompletable);
					return;
				}
				int n = carried.stackCount;
				int gained = n * RM_GroundClassMath.CreditOf(RM_DigSpoil.FillKindOf(carried.def));
				credit.AddCredit(TargetLocA, gained);
				carried.Destroy();
				// R_REFILL_A_LEVEL: a level only when the pit is paid for, as a colonist's fill. One stone chunk pays half a
				// level: its credit stays at the pit, and a later refill with a second chunk raises the level.
				if (!RM_NatureKernel.RefillRaisesLevel(credit.CreditAt(TargetLocA), RM_GroundClassMath.CreditPerNotch,
					RimMandrakeFlowWorksSettings.fillCostsSpoilEnabled))
				{
					EndJobWith(JobCondition.Succeeded);
				}
			};
			tip.defaultCompleteMode = ToilCompleteMode.Instant;
			yield return tip;

			Toil fill = ToilMaker.MakeToil("RM_RefillPitAnimal_Fill");
			fill.initAction = delegate
			{
				workDone = 0f;
				RM_MapComponent_Excavation ex = Map.GetComponent<RM_MapComponent_Excavation>();
				int cur = ex != null ? ex.ExcavatedDepthAt(TargetLocA) : 1;
				totalWork = RM_DigControlsMath.FillNotchWork(
					cur,
					RimMandrakeFlowWorksSettings.digLabourMultiplier,
					RimMandrakeFlowWorksSettings.digCostRisesWithDepth);
				pawn.pather.StopDead();
			};
			fill.tickAction = delegate
			{
				pawn.rotationTracker.FaceCell(TargetLocA);
				float rate = RM_WorkSpeedKernel.EffectiveDigWorkPerTick(
					RM_UtilityJobHelper.SpeciesWorkSpeed(pawn),
					UtilityCreaturesSettings.commandWorkSpeedMultiplier);
				workDone += rate;
				pawn.TryGetComp<CompUtilityCreature>()?.AddNatureWorkTicks(1);
				if (workDone >= totalWork)
				{
					ReadyForNextToil();
				}
			};
			fill.defaultCompleteMode = ToilCompleteMode.Never;
			fill.handlingFacing = true;
			fill.FailOnCannotTouch(TargetIndex.A, PathEndMode.Touch);
			fill.WithProgressBar(TargetIndex.A, () => totalWork > 0f ? Mathf.Clamp01(workDone / totalWork) : 1f);
			yield return fill;

			Toil finish = ToilMaker.MakeToil("RM_RefillPitAnimal_Finish");
			finish.initAction = delegate
			{
				IntVec3 c = TargetLocA;
				RM_MapComponent_Excavation ex = Map.GetComponent<RM_MapComponent_Excavation>();
				RM_MapComponent_FillCredit credit = Map.GetComponent<RM_MapComponent_FillCredit>();
				if (ex == null || !ex.CanFillIn(c))
				{
					return;
				}
				if (!RM_NatureKernel.RefillRaisesLevel(credit != null ? credit.CreditAt(c) : 0, RM_GroundClassMath.CreditPerNotch,
					RimMandrakeFlowWorksSettings.fillCostsSpoilEnabled))
				{
					return;
				}
				int before = ex.ExcavatedDepthAt(c);
				ex.FillIn(c);
				int after = ex.ExcavatedDepthAt(c);
				if (credit != null)
				{
					credit.SetCredit(c, RM_GroundClassMath.CreditAfterFill(credit.CreditAt(c), after != before));
				}
				if (after < before)
				{
					pawn.TryGetComp<CompUtilityCreature>()?.RecordNatureActCompleted(c, RM_NatureActKind.DiggerRefillPit);
				}
			};
			finish.defaultCompleteMode = ToilCompleteMode.Instant;
			yield return finish;
		}

		public override void ExposeData()
		{
			base.ExposeData();
			Scribe_Values.Look(ref workDone, "rmRefillWorkDone", 0f);
			Scribe_Values.Look(ref totalWork, "rmRefillTotalWork", 0f);
		}
	}

	/// <summary>
	/// Feller's unordered replanting (d_sapling_where_it_grows, inv_feller_replants).
	/// Leaves a young sapling of a kind the feller recently felled on ground where that tree can grow.
	/// </summary>
	public class JobDriver_RM_PlantSaplingAnimal : JobDriver
	{
		private const int PlantWorkTicks = 90;

		public override bool TryMakePreToilReservations(bool errorOnFailed)
		{
			return pawn.Reserve(job.targetA, job, 1, -1, null, errorOnFailed);
		}

		protected override IEnumerable<Toil> MakeNewToils()
		{
			yield return Toils_Goto.GotoCell(TargetIndex.A, PathEndMode.Touch);

			Toil plantToil = ToilMaker.MakeToil("RM_PlantSaplingAnimal_Wait");
			plantToil.defaultCompleteMode = ToilCompleteMode.Delay;
			plantToil.defaultDuration = PlantWorkTicks;
			plantToil.tickAction = delegate
			{
				pawn.rotationTracker.FaceCell(TargetLocA);
				pawn.TryGetComp<CompUtilityCreature>()?.AddNatureWorkTicks(1);
			};
			plantToil.handlingFacing = true;
			plantToil.WithProgressBarToilDelay(TargetIndex.A);
			yield return plantToil;

			Toil spawn = ToilMaker.MakeToil("RM_PlantSaplingAnimal_Spawn");
			spawn.initAction = delegate
			{
				CompUtilityCreature comp = pawn.TryGetComp<CompUtilityCreature>();
				IntVec3 c = TargetLocA;
				if (comp == null || !c.InBounds(Map) || c.GetEdifice(Map) != null || c.GetPlant(Map) != null)
				{
					return;
				}
				string defName = comp.ActiveSaplingDefName;
				ThingDef treeDef = !string.IsNullOrEmpty(defName) ? DefDatabase<ThingDef>.GetNamedSilentFail(defName) : null;
				if (!RM_TreeRule.IsFellableTree(treeDef))
				{
					return;
				}
				if (!treeDef.CanEverPlantAt(c, Map, canWipePlantsExceptTree: false, checkMapTemperature: false)
					|| c.GetFertility(Map) < treeDef.plant.fertilityMin)
				{
					return;
				}
				Plant sapling = (Plant)ThingMaker.MakeThing(treeDef);
				sapling.Growth = 0.05f;
				GenSpawn.Spawn(sapling, c, Map);
				comp.RecordNatureActCompleted(c, RM_NatureActKind.FellerPlantSapling);
			};
			spawn.defaultCompleteMode = ToilCompleteMode.Instant;
			yield return spawn;
		}
	}
}
