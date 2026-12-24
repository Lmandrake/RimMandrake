using System;
using System.Collections.Generic;
using RimMandrake.FlowWorks;
using RimWorld;
using UnityEngine;
using Verse;
using Verse.AI;

namespace RimMandrake.UtilityCreatures
{
	public class CompProperties_UtilityCreature : CompProperties
	{
		public RM_UtilitySpeciesRole role = RM_UtilitySpeciesRole.None;

		public CompProperties_UtilityCreature()
		{
			compClass = typeof(CompUtilityCreature);
		}
	}

	/// <summary>
	/// Attached to RM_UtilityDigger and RM_UtilityFeller.
	/// Owns:
	/// - The single saved command record (RM_CommandRecord; never a queue, never a standing area).
	/// - The gizmo button gated strictly by RM_GizmoRuleKernel.Evaluate.
	/// - The drag-release validation bridge to RM_OrderValidator.ValidateDrag.
	/// - The rare-tick nature target picker bridge to RM_NatureKernel (strictly pen-bounded).
	/// - The short saved felled-tree memory (RM_FelledTreeMemory) for feller replanting.
	/// - Inspect lines and floating text signs (R_SIGN_BOTH_WAYS).
	/// </summary>
	public class CompUtilityCreature : ThingComp
	{
		/// <summary>Search radius in cells for unordered nature acts.</summary>
		public const int NatureSearchRadius = 14;

		/// <summary>Max distance in cells from a pit to search for spoil heaps during digger refill.</summary>
		public const int RefillSpoilSearchRadius = 8;

		private RM_CommandRecord commandRecord = new RM_CommandRecord();
		private readonly RM_FelledTreeMemory felledMemory = new RM_FelledTreeMemory();

		private string lastNatureActText = "";
		private int lastNatureActTick = -1;
		private int natureActCount;
		private int natureWorkTicks;

		private RM_NatureDecision pendingNatureAct;
		private bool hasPendingNatureAct;
		private RM_NatureUrge natureUrge;
		private string activeSaplingDefName;

		private string serializedCommand;
		private List<string> savedFelledDefs;

		public CompProperties_UtilityCreature Props => (CompProperties_UtilityCreature)props;
		public Pawn Animal => parent as Pawn;
		public RM_UtilitySpeciesRole Role => Props != null ? Props.role : RM_UtilitySpeciesRole.None;

		public RM_CommandRecord CommandRecord => commandRecord;
		public bool HasActiveCommand => commandRecord != null && commandRecord.Active;
		public IReadOnlyList<string> RememberedTreeDefs => felledMemory.RecentDefs;
		public string LastNatureActText => lastNatureActText;
		public int LastNatureActTick => lastNatureActTick;
		public int NatureActCount => natureActCount;
		public int NatureWorkTicks => natureWorkTicks;
		public string ActiveSaplingDefName => activeSaplingDefName;

		public TrainableDef SpeciesTrainable => Role == RM_UtilitySpeciesRole.Digger
			? RM_UtilityCreaturesDefOf.RM_Train_DigPit
			: (Role == RM_UtilitySpeciesRole.Feller ? RM_UtilityCreaturesDefOf.RM_Train_ClearTrees : null);

		public bool HasLearnedSpeciesTrainable()
		{
			Pawn p = Animal;
			TrainableDef td = SpeciesTrainable;
			return p?.training != null && td != null && p.training.HasLearned(td);
		}

		public RM_GizmoDecision EvaluateGizmo()
		{
			Pawn p = Animal;
			if (p == null)
			{
				return default;
			}
			TrainableDef vanillaDig = DefDatabase<TrainableDef>.GetNamedSilentFail("Dig");
			var input = new RM_GizmoInput
			{
				Role = Role,
				IsPlayerFaction = p.Faction == Faction.OfPlayer,
				IsDead = p.Dead,
				HasLearnedObedience = p.training != null && TrainableDefOf.Obedience != null && p.training.HasLearned(TrainableDefOf.Obedience),
				HasLearnedSpeciesTrainable = HasLearnedSpeciesTrainable(),
				HasLearnedVanillaDig = p.training != null && vanillaDig != null && p.training.HasLearned(vanillaDig),
				CommandsEnabled = UtilityCreaturesSettings.commandsEnabled,
			};
			return RM_GizmoRuleKernel.Evaluate(input);
		}

		public override IEnumerable<Gizmo> CompGetGizmosExtra()
		{
			foreach (Gizmo g in base.CompGetGizmosExtra())
			{
				yield return g;
			}
			RM_GizmoDecision dec = EvaluateGizmo();
			if (!dec.ShowCommandGizmo)
			{
				yield break;
			}
			bool isDig = dec.CommandKind == RM_CommandKind.DigPit;
			yield return new Command_Action
			{
				defaultLabel = isDig ? "Dig pit" : "Clear trees",
				defaultDesc = isDig
					? "Drag a pit footprint for this animal to dig with its own body: an uneven area is dug level with its deepest square, and a level area goes one level down."
					: "Drag an area for this animal to fell every tree inside it.",
				icon = ContentFinder<Texture2D>.Get(isDig ? "UI/Designators/Mine" : "UI/Designators/HarvestWood", false) ?? BaseContent.BadTex,
				action = delegate
				{
					Find.DesignatorManager.Select(new RM_Designator_UtilityCommand(Animal, dec.CommandKind));
				},
			};
		}

		/// <summary>
		/// Validates a dragged cell list through RM_OrderValidator.ValidateDrag.
		/// On refusal: shows a RejectInput message with the reason and stores nothing.
		/// On accept: stores the single command record and starts the animal immediately.
		/// </summary>
		/// <summary>
		/// R_COMMAND_LEAVES_PEN: a rope already under way when the command is given (a handler walking to the animal, or
		/// leading it to a pen) would pull it off its command, which then reads as interrupted (in-game visit 1). The
		/// handlers' patch (RM_Patch_HandlersWaitForCommand) stops new roping only; this ends the one under way.
		/// </summary>
		private static void ReleaseFromHandlers(Pawn animal)
		{
			if (animal?.Map == null)
			{
				return;
			}
			if (animal.roping != null && animal.roping.IsRoped)
			{
				animal.roping.BreakAllRopes();
			}
			IReadOnlyList<Pawn> pawns = animal.Map.mapPawns.AllPawnsSpawned;
			for (int i = pawns.Count - 1; i >= 0; i--)
			{
				Pawn roper = pawns[i];
				if (roper == animal || roper.jobs?.curDriver == null || roper.CurJob == null)
				{
					continue;
				}
				if (roper.jobs.curDriver is JobDriver_RopeToDestination && roper.CurJob.targetA.Thing == animal)
				{
					roper.jobs.EndCurrentJob(JobCondition.InterruptForced);
				}
			}
		}

		public RM_OrderValidationResult TryIssueCommand(IReadOnlyList<IntVec3> draggedCells)
		{
			Pawn p = Animal;
			Map map = p?.Map;
			var pawnState = new RM_OrderPawnState
			{
				Role = Role,
				IsPlayerFaction = p != null && p.Faction == Faction.OfPlayer,
				IsSpawned = p != null && p.Spawned,
				IsDead = p == null || p.Dead,
				IsDowned = p != null && p.Downed,
				IsAsleep = p != null && !p.Awake(),
				InMentalState = p != null && p.InMentalState,
				HasLearnedSpeciesTrainable = HasLearnedSpeciesTrainable(),
			};

			RM_UtilitySettingsSnapshot snap = UtilityCreaturesSettings.Snapshot();
			var cellInfos = new List<RM_OrderCellInfo>(draggedCells != null ? draggedCells.Count : 0);

			if (map != null && draggedCells != null)
			{
				RM_MapComponent_Excavation ex = map.GetComponent<RM_MapComponent_Excavation>();
				int colonistCap = RimMandrakeFlowWorksSettings.MaxDigDepth;
				// R_COMMAND_LEAVES_PEN: reachability during a player command ignores pen fences.
				TraverseParms cmdParms = TraverseParms.For(p, Danger.Deadly, TraverseMode.ByPawn, false, false, false);
				cmdParms.fenceBlocked = false;

				for (int i = 0; i < draggedCells.Count; i++)
				{
					IntVec3 c = draggedCells[i];
					bool inBounds = c.InBounds(map);
					bool fogged = !inBounds || c.Fogged(map);
					bool hasTree = false;
					bool canDig = false;
					string digRefusal = null;
					int depth = 0;
					bool reachable = false;
					bool inHome = false;

					if (inBounds && !fogged)
					{
						inHome = map.areaManager != null && map.areaManager.Home != null && map.areaManager.Home[c];
						Plant plant = c.GetPlant(map);
						hasTree = plant != null && RM_TreeRule.IsFellableTree(plant.def);

						depth = ex != null ? ex.ExcavatedDepthAt(c) : 0;
						TerrainDef terrain = map.terrainGrid.TopTerrainAt(c);
						if (c.GetEdifice(map) != null)
						{
							digRefusal = "Must designate open ground.";
						}
						else if (terrain == null)
						{
							digRefusal = "No ground here.";
						}
						else if (depth == 0 && terrain.IsWater)
						{
							digRefusal = "Already water.";
						}
						else if (depth == 0 && terrain.layerable)
						{
							digRefusal = "Cannot dig through built floor.";
						}
						else
						{
							digRefusal = RM_DigSpoil.DigRefusal(map, c, terrain, depth == 0);
							canDig = digRefusal == null;
						}

						reachable = map.reachability.CanReach(p.Position, c, PathEndMode.Touch, cmdParms);
						if (Role == RM_UtilitySpeciesRole.Digger && c == p.Position)
						{
							// Touch is already satisfied here, but the animal needs somewhere to step off to dig.
							reachable = reachable && RM_UtilityJobHelper.TryFindStandBeside(p, c, out _);
						}
					}

					cellInfos.Add(new RM_OrderCellInfo
					{
						Pos = new RM_CellPos(c.x, c.z),
						InBounds = inBounds,
						Fogged = fogged,
						HasTree = hasTree,
						CanDigGround = canDig,
						DigGroundRefusal = digRefusal,
						CurrentDepth = depth,
						ColonistCap = colonistCap,
						ReachableByAnimal = reachable,
						InHomeArea = inHome,
						InAnimalPen = false,
					});
				}
			}

			RM_OrderValidationResult result = RM_OrderValidator.ValidateDrag(pawnState, snap, cellInfos);
			if (!result.Accepted)
			{
				if (!string.IsNullOrEmpty(result.Message))
				{
					Messages.Message(result.Message, p, MessageTypeDefOf.RejectInput, false);
				}
				return result;
			}

			int nowTick = Find.TickManager != null ? Find.TickManager.TicksGame : 0;
			hasPendingNatureAct = false;
			commandRecord.Accept(result.Kind, result.AcceptedCells, result.TargetDepth, nowTick);
			ReleaseFromHandlers(p);
			// The player's command replaces what the animal was going to resume, as an ordered job does for a colonist.
			// A job that vanilla suspended into the queue before the command (FollowRoper under a roper's forced Wait)
			// would start at the command's first job boundary and drop it (in-game visit 2, 2 of 10 runs: OtherJob).
			p.jobs?.ClearQueuedJobs();
			p.jobs?.CheckForJobOverride();
			return result;
		}

		public bool IsOwnCommandJob(Job job)
		{
			if (job?.def == null || job.count != 1)
			{
				return false;
			}
			return job.def == RM_UtilityCreaturesDefOf.RM_DigPitAnimal
				|| job.def == RM_UtilityCreaturesDefOf.RM_FellTreeAnimal;
		}

		public void MarkCommandCellDone(IntVec3 c)
		{
			commandRecord.MarkCellDone(new RM_CellPos(c.x, c.z));
		}

		public void NotifyInterrupted(RM_GiveUpReason reason)
		{
			Pawn p = Animal;
			int nowTick = Find.TickManager != null ? Find.TickManager.TicksGame : 0;
			if (commandRecord.Interrupt(reason, nowTick, out string moteText, out _))
			{
				if (p != null && p.Spawned && p.Map != null && !string.IsNullOrEmpty(moteText))
				{
					MoteMaker.ThrowText(p.DrawPos, p.Map, moteText, Color.yellow, 4.5f);
				}
			}
		}

		public void RecordFelledTree(string treeDefName)
		{
			felledMemory.RecordFelled(treeDefName);
		}

		public void AddNatureWorkTicks(int ticks)
		{
			if (ticks > 0) natureWorkTicks += ticks;
		}

		public void RecordNatureActCompleted(IntVec3 cell, RM_NatureActKind act)
		{
			Pawn p = Animal;
			if (p == null || p.Map == null || act == RM_NatureActKind.None)
			{
				return;
			}
			natureActCount++;
			lastNatureActTick = Find.TickManager != null ? Find.TickManager.TicksGame : 0;
			string mote = RM_NatureKernel.FormatAnimalMote(act);
			lastNatureActText = mote ?? act.ToString();

			p.Map.GetComponent<RM_MapComponent_UtilitySigns>()?.Record(cell, p, act);
			if (p.Spawned && !string.IsNullOrEmpty(mote))
			{
				MoteMaker.ThrowText(p.DrawPos, p.Map, mote, Color.white, 3.8f);
			}
		}

		public bool ConsumePendingNatureAct(out RM_NatureDecision decision)
		{
			if (!hasPendingNatureAct || pendingNatureAct.Act == RM_NatureActKind.None)
			{
				decision = default;
				return false;
			}
			decision = pendingNatureAct;
			activeSaplingDefName = decision.SaplingTreeDefName;
			pendingNatureAct = default;
			hasPendingNatureAct = false;
			return true;
		}

		public override void CompTickRare()
		{
			base.CompTickRare();
			TryEvaluateNature(forceRoll: false);
		}

		/// <summary>
		/// Evaluates one nature tick. Called from CompTickRare() during play and from the proof surface.
		/// </summary>
		public RM_NatureDecision TryEvaluateNature(bool forceRoll)
		{
			Pawn p = Animal;
			if (p == null || !p.Spawned || p.Dead || p.Map == null)
			{
				return default;
			}
			// Own work under way (a command, a pending act or its job): no new urge.
			if (HasActiveCommand || hasPendingNatureAct || IsRunningUtilityJob(p))
			{
				return default;
			}

			RM_UtilitySettingsSnapshot snap = UtilityCreaturesSettings.Snapshot();
			bool enabled = Role == RM_UtilitySpeciesRole.Digger ? snap.DiggerNatureEnabled : snap.FellerNatureEnabled;
			float freq = Role == RM_UtilitySpeciesRole.Digger ? snap.DiggerNatureFrequency : snap.FellerNatureFrequency;

			// The urge to act is rolled at the C_RATE cadence and kept until the animal is able and has a target in
			// reach: asleep, downed or out of its wits it waits, and a look that finds no target keeps it for a later
			// look (a loose feller that wandered from the trees lost every roll: judge look
			// LOOK-UtilityCreatures-live_game-1-70c4e4).
			bool able = !p.Downed && p.Awake() && !p.InMentalState;
			if (forceRoll && enabled)
			{
				natureUrge.Wanting = true;
				natureUrge.RecheckIn = 0;
			}
			if (!RM_NatureKernel.StepUrge(ref natureUrge, enabled, freq, able, Rand.Value))
			{
				return default;
			}

			RM_NatureDecision dec = Role == RM_UtilitySpeciesRole.Digger
				? EvaluateDiggerNature(p, snap)
				: (Role == RM_UtilitySpeciesRole.Feller ? EvaluateFellerNature(p, snap) : default);

			bool found = dec.Act != RM_NatureActKind.None;
			RM_NatureKernel.ResolveUrge(ref natureUrge, found);
			if (found)
			{
				pendingNatureAct = dec;
				hasPendingNatureAct = true;
				p.jobs?.CheckForJobOverride();
			}
			return dec;
		}

		private static bool IsRunningUtilityJob(Pawn p)
		{
			JobDef jd = p.CurJobDef;
			return jd == RM_UtilityCreaturesDefOf.RM_DigPitAnimal
				|| jd == RM_UtilityCreaturesDefOf.RM_FellTreeAnimal
				|| jd == RM_UtilityCreaturesDefOf.RM_MineRockAnimal
				|| jd == RM_UtilityCreaturesDefOf.RM_RefillPitAnimal
				|| jd == RM_UtilityCreaturesDefOf.RM_PlantSaplingAnimal;
		}

		/// <summary>
		/// Strict pen containment check (d_digger_reach_pen_only, d_feller_bounded_by_pen, pen_holds):
		/// - If the animal is inside an enclosed pen (AnimalPenUtility.GetCurrentPenOf != null), ONLY cells
		///   inside that exact pen's District (or natural rock walls directly bordering that pen's District!)
		///   are within pen reach. Nothing outside a fence is ever within reach.
		/// - If the animal is loose (not in an enclosed pen), standard reachability with fenceBlocked=true applies.
		/// </summary>
		public static bool IsCellWithinPenReach(Pawn p, IntVec3 c, bool allowRockWallBorderingPen)
		{
			Map map = p.Map;
			if (!c.InBounds(map) || c.Fogged(map))
			{
				return false;
			}
			CompAnimalPenMarker pen = AnimalPenUtility.GetCurrentPenOf(p, allowUnenclosedPens: false);
			TraverseParms parms = TraverseParms.For(p, Danger.Some, TraverseMode.ByPawn, false, false, false);
			parms.fenceBlocked = true;

			if (pen != null)
			{
				District penDistrict = pen.parent.GetDistrict();
				if (penDistrict == null)
				{
					return false;
				}
				if (c.GetDistrict(map) == penDistrict)
				{
					return map.reachability.CanReach(p.Position, c, PathEndMode.Touch, parms);
				}
				// Natural rock bordering a pen cut into mountain rock is reachable from inside the pen
				// (plan.md §Risks; pen_holds leaves out rock-walled pens on purpose), whereas anything
				// past a built fence or built wall has NO adjacent cell in penDistrict.
				if (allowRockWallBorderingPen)
				{
					Building edifice = c.GetEdifice(map);
					if (edifice is Mineable)
					{
						for (int k = 0; k < 4; k++)
						{
							IntVec3 adj = c + GenAdj.CardinalDirections[k];
							if (adj.InBounds(map) && adj.GetDistrict(map) == penDistrict)
							{
								return map.reachability.CanReach(p.Position, adj, PathEndMode.OnCell, parms);
							}
						}
					}
				}
				return false;
			}

			return map.reachability.CanReach(p.Position, c, PathEndMode.Touch, parms);
		}

		private RM_NatureDecision EvaluateDiggerNature(Pawn p, RM_UtilitySettingsSnapshot snap)
		{
			Map map = p.Map;
			RM_MapComponent_Excavation ex = map.GetComponent<RM_MapComponent_Excavation>();
			int colonistCap = RimMandrakeFlowWorksSettings.MaxDigDepth;
			var cells = new List<RM_NatureDiggerCell>();

			foreach (IntVec3 c in GenRadial.RadialCellsAround(p.Position, NatureSearchRadius, true))
			{
				if (!c.InBounds(map) || c.Fogged(map))
				{
					continue;
				}
				Building edifice = c.GetEdifice(map);
				bool isNaturalRock = edifice is Mineable m && m.def.building != null && m.def.building.isNaturalRock;
				bool withinPen = IsCellWithinPenReach(p, c, allowRockWallBorderingPen: isNaturalRock);
				if (!withinPen)
				{
					continue;
				}

				bool inHome = map.areaManager != null && map.areaManager.Home != null && map.areaManager.Home[c];
				int depth = ex != null ? ex.ExcavatedDepthAt(c) : 0;

				bool canDigSoil = false;
				if (edifice == null)
				{
					TerrainDef terrain = map.terrainGrid.TopTerrainAt(c);
					if (terrain != null && !(depth == 0 && (terrain.IsWater || terrain.layerable)))
					{
						canDigSoil = RM_DigSpoil.DigRefusal(map, c, terrain, depth == 0) == null;
					}
				}

				bool canRefill = depth > 0 && ex != null && ex.CanFillIn(c) && edifice == null;
				bool hasSpoil = false;
				RM_CellPos spoilPos = default;
				if (canRefill)
				{
					Thing spoil = FindSpoilNearPitWithinPen(p, c);
					if (spoil != null)
					{
						hasSpoil = true;
						spoilPos = new RM_CellPos(spoil.Position.x, spoil.Position.z);
					}
				}

				if (canDigSoil || isNaturalRock || (canRefill && hasSpoil))
				{
					cells.Add(new RM_NatureDiggerCell
					{
						Pos = new RM_CellPos(c.x, c.z),
						WithinPenReach = true,
						InHomeArea = inHome,
						CanDigSoil = canDigSoil,
						CurrentDepth = depth,
						HasNaturalRock = isNaturalRock,
						CanRefillPit = canRefill,
						HasSpoilInReach = hasSpoil,
						SpoilPos = spoilPos,
					});
				}
			}

			return RM_NatureKernel.PickDiggerAct(snap, false, colonistCap, cells, Rand.Value, Rand.Int);
		}

		public static Thing FindSpoilNearPitWithinPen(Pawn p, IntVec3 pitCell)
		{
			Map map = p.Map;
			Thing best = null;
			int bestDistSq = int.MaxValue;
			foreach (IntVec3 c in GenRadial.RadialCellsAround(pitCell, RefillSpoilSearchRadius, true))
			{
				if (!c.InBounds(map) || !IsCellWithinPenReach(p, c, allowRockWallBorderingPen: false))
				{
					continue;
				}
				List<Thing> things = c.GetThingList(map);
				for (int i = 0; i < things.Count; i++)
				{
					Thing t = things[i];
					if (t.Destroyed || !t.Spawned) continue;
					if (RM_DigSpoil.FillKindOf(t.def) == RM_CutSpoil.None) continue;
					if (!p.CanReserve(t, 10, 1)) continue;
					int d2 = c.DistanceToSquared(pitCell);
					if (d2 < bestDistSq)
					{
						bestDistSq = d2;
						best = t;
					}
				}
			}
			return best;
		}

		private RM_NatureDecision EvaluateFellerNature(Pawn p, RM_UtilitySettingsSnapshot snap)
		{
			Map map = p.Map;
			var rememberedDefs = new List<ThingDef>();
			for (int i = 0; i < felledMemory.RecentDefs.Count; i++)
			{
				ThingDef td = DefDatabase<ThingDef>.GetNamedSilentFail(felledMemory.RecentDefs[i]);
				if (RM_TreeRule.IsFellableTree(td) && !rememberedDefs.Contains(td))
				{
					rememberedDefs.Add(td);
				}
			}

			var cells = new List<RM_NatureFellerCell>();
			foreach (IntVec3 c in GenRadial.RadialCellsAround(p.Position, NatureSearchRadius, true))
			{
				if (!c.InBounds(map) || c.Fogged(map))
				{
					continue;
				}
				if (!IsCellWithinPenReach(p, c, allowRockWallBorderingPen: false))
				{
					continue;
				}
				bool inHome = map.areaManager != null && map.areaManager.Home != null && map.areaManager.Home[c];
				Plant plant = c.GetPlant(map);
				bool hasTree = plant != null && RM_TreeRule.IsFellableTree(plant.def);

				List<string> growable = null;
				if (!hasTree && plant == null && c.GetEdifice(map) == null && rememberedDefs.Count > 0)
				{
					for (int k = 0; k < rememberedDefs.Count; k++)
					{
						ThingDef td = rememberedDefs[k];
						if (td.CanEverPlantAt(c, map, canWipePlantsExceptTree: false, checkMapTemperature: false)
							&& c.GetFertility(map) >= td.plant.fertilityMin)
						{
							if (growable == null) growable = new List<string>();
							growable.Add(td.defName);
						}
					}
				}

				if (hasTree || (growable != null && growable.Count > 0))
				{
					cells.Add(new RM_NatureFellerCell
					{
						Pos = new RM_CellPos(c.x, c.z),
						WithinPenReach = true,
						InHomeArea = inHome,
						HasTree = hasTree,
						TreeDefName = hasTree ? plant.def.defName : null,
						GrowableTreeDefsHere = growable,
					});
				}
			}

			return RM_NatureKernel.PickFellerAct(snap, false, felledMemory.RecentDefs, cells, Rand.Value, Rand.Int);
		}

		// ONE_CLICK_KEYS: RM_UtilityCreatures_Pane_*
		public override string CompInspectStringExtra()
		{
			int now = Find.TickManager != null ? Find.TickManager.TicksGame : 0;
			bool downedNow = Animal != null && Animal.Downed;
			int cellsLeft = commandRecord.RemainingCells.Count;
			string state = commandRecord.PaneKey(now, downedNow, OwnActStillTold(now));
			if (state == null)
			{
				return null;
			}
			return ("RM_UtilityCreatures_Pane_" + state).Translate(RM_PaneText.NumberWord(cellsLeft)).Resolve();
		}

		/// <summary>The animal's own last act while its sign on the ground still stands; None after that.</summary>
		private RM_NatureActKind OwnActStillTold(int now)
		{
			return lastNatureActTick >= 0 && (now - lastNatureActTick) <= RM_MapComponent_UtilitySigns.SignLifetimeTicks
				? RM_NatureKernel.ActOfAnimalMote(lastNatureActText)
				: RM_NatureActKind.None;
		}

		// ONE_CLICK_KEYS: RM_UtilityCreatures_Card_WorkOrdered_*, RM_UtilityCreatures_Card_LastOrder_*, RM_UtilityCreatures_Card_OwnAct_*
		public override IEnumerable<StatDrawEntry> SpecialDisplayStats()
		{
			int now = Find.TickManager != null ? Find.TickManager.TicksGame : 0;
			if (commandRecord.Active)
			{
				yield return RM_PaneText.Row(parent, "RM_UtilityCreatures_Card_WorkOrdered_Label".Translate(),
					("RM_UtilityCreatures_Card_WorkOrdered_" + commandRecord.Kind).Translate(commandRecord.RemainingCells.Count),
					"RM_UtilityCreatures_Card_WorkOrdered_Report".Translate(), 0);
			}
			else if (commandRecord.GiveUpStillTold(now))
			{
				yield return RM_PaneText.Row(parent, "RM_UtilityCreatures_Card_LastOrder_Label".Translate(),
					("RM_UtilityCreatures_Card_LastOrder_" + commandRecord.LastGiveUpReason).Translate(),
					"RM_UtilityCreatures_Card_LastOrder_Report".Translate(), 1);
			}
			RM_NatureActKind own = OwnActStillTold(now);
			if (own != RM_NatureActKind.None)
			{
				yield return RM_PaneText.Row(parent, "RM_UtilityCreatures_Card_OwnAct_Label".Translate(),
					("RM_UtilityCreatures_Card_OwnAct_" + own).Translate(),
					"RM_UtilityCreatures_Card_OwnAct_Report".Translate(RM_MapComponent_UtilitySigns.SignLifetimeTicks / GenDate.TicksPerDay), 2);
			}
		}

		public override void PostExposeData()
		{
			base.PostExposeData();
			if (Scribe.mode == LoadSaveMode.Saving)
			{
				serializedCommand = commandRecord.SerializeState();
				savedFelledDefs = felledMemory.ToSaveList();
			}
			Scribe_Values.Look(ref serializedCommand, "rmUtilityCommandState", "");
			Scribe_Collections.Look(ref savedFelledDefs, "rmUtilityFelledTrees", LookMode.Value);
			Scribe_Values.Look(ref lastNatureActText, "rmUtilityLastNatureAct", "");
			Scribe_Values.Look(ref lastNatureActTick, "rmUtilityLastNatureTick", -1);
			Scribe_Values.Look(ref natureActCount, "rmUtilityNatureActCount", 0);
			Scribe_Values.Look(ref natureWorkTicks, "rmUtilityNatureWorkTicks", 0);
			Scribe_Values.Look(ref natureUrge.Wanting, "rmUtilityNatureUrge", false);
			Scribe_Values.Look(ref natureUrge.RecheckIn, "rmUtilityNatureUrgeRecheck", 0);
			if (Scribe.mode == LoadSaveMode.LoadingVars || Scribe.mode == LoadSaveMode.PostLoadInit)
			{
				commandRecord = RM_CommandRecord.DeserializeState(serializedCommand);
				felledMemory.LoadFromList(savedFelledDefs);
			}
		}
	}
}
