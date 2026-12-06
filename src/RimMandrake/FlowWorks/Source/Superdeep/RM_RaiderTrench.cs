using System.Collections.Generic;
using HarmonyLib;
using RimWorld;
using UnityEngine;
using Verse;
using Verse.AI;
using Verse.AI.Group;

namespace RimMandrake.FlowWorks
{
	/// <summary>
	/// RAIDERS_TRENCH_BUILD_BREACH_AND_JUMP — the Verse half (rules: RM_RaiderTrenchMath). Owner 2026-10-18 (card Q7):
	/// <i>"Go around, and breach if no way"</i>; <i>"(4) plus some may have jump packs to cross. Ladders make sense for shallower
	/// pits (they could start building them in preparation). Siege raids still work fine with mortars."</i>
	///
	/// WHY A JOB GIVER AT THE END OF THE DUTY: vanilla AssaultColony (decompiled 1.6) runs FightEnemies, the trash givers,
	/// GotoNearestHostile (needs CanReach) and last JobGiver_AISapper(canMineNonMineables=false), which returns null when even
	/// TraverseMode.PassAllDestroyableThings reaches nothing. A sheer trench is no destroyable thing: it is a missing edge in
	/// the cliff masks and a separate pocket-grid component (RM_SuperdeepTrap.RelativeVeto), so the raid stalls (live P2, day 3:
	/// STALL_FAR). JobGiver_RM_CrossTrench is appended after it (Patches/RaiderTrench), and after JobGiver_AIBreaching and
	/// JobGiver_AISapper in the Breaching and Sapper duties; it acts only when the nearest colonist (else colony building) is
	/// on a different climb-band component AND unreachable, so going around stays vanilla's and sieges (LordJob_Siege) never
	/// reach it.
	///
	/// The ladders a raider sets are portable ladders of ITS faction. With ladderNoKeys on (the default,
	/// LADDER_PARITY_BUILD_NO_KEYS_REQUIRED) RM_LadderRules.MayClimb lets every creature that can climb use any lowered
	/// ladder, the raid's and yours alike. With it off, RM_LadderRules.LadderLetsOut still lets a pawn climb a ladder of its
	/// own faction (ClimbsOwnLadder) while the prison-door rule bars every other hostile, and RM_PitPathing's closed-ladder
	/// grid leaves those cells open to that faction. Shoot the ladder (40 HP) and whoever is down there is in a pit.
	///
	/// TRENCH_CROSSING_FIX_DOWN_ACROSS_AND_UP: once the ladders stand, bank to bank is one reachability hop for the raid
	/// (RM_SuperdeepTrap.RelativeVeto joins components through ladders this pawn may use: any lowered ladder by default,
	/// only its own faction's with ladderNoKeys off), so TryCross
	/// sees the target reachable and vanilla's givers walk it down, across and up.
	/// </summary>
	public static class RM_RaiderTrench
	{
		public const int MaxLine = 160;
		public const int MaxTrenchWidth = 30;
		public const int JumpLookSquares = 4;
		public const int PlanCacheTicks = 2500;
		/// <summary>A map with fewer dug or hollow squares than this gets no jump packs handed out.</summary>
		public const int MinClimbCellsForJumpPacks = 20;

		public static bool On => RM_RaiderTrenchSettings.raiderTrenchEnabled && RimMandrakeFlowWorksSettings.superdeepCaptureEnabled
			&& RM_PocketGrid.Relative && RM_SuperdeepTrap.RuleOn;

		internal sealed class Plan
		{
			public List<IntVec3> cells;   // 0 = the lip on the raider's side; last = the first square of the far side
			public int[] depths;
		}

		private static readonly Dictionary<Lord, (int tick, IntVec3 lip)> lordLips = new Dictionary<Lord, (int, IntVec3)>();
		private static readonly HashSet<Lord> warned = new HashSet<Lord>();
		private static bool dryRun;   // ProofDecision's probe: decide, but remember and warn about nothing

		/// <summary>Lords die with the save: drop every per-lord memo when a game loads (Game.FinalizeInit).</summary>
		public static void ClearMemos()
		{
			lordLips.Clear();
			warned.Clear();
			workEnds.Clear();
			shovellers.Clear();
			dryRun = false;
		}

		// CAUSEWAY_DIAGNOSE_WAITS_AT_THE_LIP (live 2026-10-22, 4 m ring): lip raiders sat in a vanilla Wait job for 9,000 ticks
		// while ProofDecision said RM_RaiderFillTrench. A Wait no giver of ours or the duty's makes is vanilla's error-recover job
		// (Pawn_JobTracker: "started 10 jobs in one tick" -> JobUtility.TryStartErrorRecoverJob -> Wait 150): a giver whose job
		// ends the tick it starts is re-asked ten times. Every end of a trench-work job is counted here so ProofJobTrace says.
		private static readonly Dictionary<int, (int tick, JobCondition cond, int toil, int n, int sameTick)> workEnds =
			new Dictionary<int, (int, JobCondition, int, int, int)>();

		internal static void NoteWorkEnd(Pawn p, Job job, JobCondition cond, int toil)
		{
			if (p == null)
			{
				return;
			}
			if (workEnds.Count > 256)
			{
				workEnds.Clear();
			}
			int now = Find.TickManager?.TicksGame ?? 0;
			workEnds.TryGetValue(p.thingIDNumber, out (int tick, JobCondition cond, int toil, int n, int sameTick) e);
			bool instant = job != null && job.startTick == now;
			workEnds[p.thingIDNumber] = (now, cond, toil, e.n + 1, e.sameTick + (instant ? 1 : 0));
		}

		/// <summary>Bridge/debug read (jawa/static_call): the raider's duty, lord toil, current job and who gave it, how its
		/// trench-work jobs ended, and -- for the job TryCross would give now -- the reach checks the job's first toil meets
		/// (the pawn's own CanReach the giver used, vanilla StartPath's PAWNLESS CanReach answered for this walker, the immediate
		/// touch the work toil fails on, and the reservation).</summary>
		public static string ProofJobTrace(Pawn p)
		{
			if (p == null || !p.Spawned)
			{
				return "no pawn";
			}
			var sb = new System.Text.StringBuilder();
			Job cur = p.CurJob;
			sb.Append("duty=").Append(p.mindState?.duty?.def?.defName ?? "none")
			  .Append(" toil=").Append(p.GetLord()?.CurLordToil?.GetType().Name ?? "none")
			  .Append(" job=").Append(cur?.def?.defName ?? "none")
			  .Append(" giver=").Append(cur?.jobGiver?.GetType().Name ?? "none")
			  .Append(" started=").Append(cur?.startTick ?? -1)
			  .Append(" exp=").Append(cur?.expiryInterval ?? -1)
			  .Append(" enemy=").Append(p.mindState?.enemyTarget?.ToString() ?? "none");
			if (workEnds.TryGetValue(p.thingIDNumber, out (int tick, JobCondition cond, int toil, int n, int sameTick) e))
			{
				sb.Append(" | workEnds n=").Append(e.n).Append(" sameTick=").Append(e.sameTick).Append(" last=").Append(e.cond)
				  .Append("@toil").Append(e.toil).Append(" t=").Append(e.tick);
			}
			else
			{
				sb.Append(" | workEnds n=0");
			}
			Job j;
			dryRun = true;
			try
			{
				j = TryCross(p);
			}
			finally
			{
				dryRun = false;
			}
			sb.Append(" | next=").Append(j == null ? "None" : j.def.defName + " " + j.targetA);
			if (j != null && j.targetA.IsValid && !j.targetA.HasThing)
			{
				IntVec3 c = j.targetA.Cell;
				Map map = p.Map;
				bool own = p.CanReach(c, PathEndMode.Touch, Danger.Deadly);
				bool pather = RM_Patch_PathFollower_ReachWalker.As(p,
					() => map.reachability.CanReach(p.Position, c, PathEndMode.Touch, TraverseParms.For(TraverseMode.PassDoors)));
				bool immediate = p.CanReachImmediate(c, PathEndMode.Touch);
				sb.Append(" reachOwn=").Append(own).Append(" reachPather=").Append(pather).Append(" immediate=").Append(immediate)
				  .Append(" reserve=").Append(p.CanReserve(c));
			}
			return sb.ToString();
		}

		public static bool IsSiege(Pawn p)
		{
			return p.GetLord()?.LordJob is LordJob_Siege;
		}

		/// <summary>FlowWorks 0.2.0 raiders_find_their_own_way (sc_raid_finds_its_way): traces active hostile raiders'
		/// own jobs (swim, ladder, chop, jump, winch break, cover choice) with zero scripted orders.</summary>
		public static string ProofRaidChoices(string arg)
		{
			Map map = Find.CurrentMap;
			if (map == null) return "REFUSED: no map";
			int swim = 0, ladder = 0, chop = 0, jump = 0, winch = 0, coverSafe = 0, coverCage = 0, raiders = 0;
			foreach (Pawn p in map.mapPawns.AllPawnsSpawned)
			{
				if (p == null || p.Dead || p.Faction == null || Faction.OfPlayer == null || !p.Faction.HostileTo(Faction.OfPlayer))
					continue;
				raiders++;
				string jdef = p.CurJob?.def?.defName ?? "";
				if (jdef == "RM_RaiderSetLadder" || jdef == "RM_RaiderTakeLadder") ladder++;
				if (jdef == "RM_RaiderChopForLadder") chop++;
				if (jdef == "CastJump" || TryGetJump(p, out _, out _, out _)) jump++;
				if (p.CurJob?.targetA.Thing is Pits.Building_DrawbridgeWinch) winch++;
				RM_MapComponent_Excavation eng = RM_SuperdeepTrap.EngineOf(map);
				if (eng != null && eng.IsDugSwimCell(p.Position)) swim++;
				if (RM_TrenchCover.IsCageFor(p, p.Position)) coverCage++;
				else if (eng != null && eng.HollowDepthAt(p.Position) > 0) coverSafe++;
			}
			return $"RAIDCHOICES raiders={raiders} swim={swim} ladder={ladder} chop={chop} jump={jump} winch={winch} coverSafe={coverSafe} coverCage={coverCage}";
		}

		/// <summary>A hostile raider of a lord that the trench is this pawn's problem for: spawned, standing, not a flyer, not
		/// trapped (a pit trap stays a trap), not climbing every wall already (climbing gear: band 0).</summary>
		public static bool Eligible(Pawn p, out int k)
		{
			k = 0;
			if (p == null || !p.Spawned || p.Downed || p.Dead || p.Faction == null || p.Faction == Faction.OfPlayer
				|| Faction.OfPlayer == null || !p.Faction.HostileTo(Faction.OfPlayer) || p.GetLord() == null)
			{
				return false;
			}
			if (RM_PocketGrid.FreePitTraveller(p))
			{
				return false;
			}
			k = RM_PocketGrid.ClimbLimitOf(p);
			if (RM_PocketGridMath.BandFor(k, RM_PocketGrid.BandCount) == 0)
			{
				return false;
			}
			return !RM_SuperdeepTrap.IsTrapped(p);
		}

		public static bool ToolUser(Pawn p)
		{
			return p.RaceProps != null && p.RaceProps.Humanlike && p.RaceProps.ToolUser;
		}

		/// <summary>The nearest free colonist, else the nearest colony building: what the raid is trying to get at.</summary>
		public static Thing TargetFor(Pawn p)
		{
			Map map = p.Map;
			Thing best = null;
			int bestD = int.MaxValue;
			foreach (Pawn c in map.mapPawns.FreeColonistsSpawned)
			{
				int d = c.Position.DistanceToSquared(p.Position);
				if (d < bestD)
				{
					bestD = d;
					best = c;
				}
			}
			if (best != null)
			{
				return best;
			}
			foreach (Building b in map.listerBuildings.allBuildingsColonist)
			{
				int d = b.Position.DistanceToSquared(p.Position);
				if (d < bestD)
				{
					bestD = d;
					best = b;
				}
			}
			return best;
		}

		/// <summary>The crossing line from <paramref name="origin"/> toward the target: the last square of the raider's own
		/// component, every square between, and the first square of the target's. False: no trench between them, a crossing
		/// wider than MaxTrenchWidth, something solid on the line, or the lip not reachable.</summary>
		internal static bool TryPlan(Pawn p, int k, Thing target, IntVec3 origin, out Plan plan)
		{
			plan = null;
			Map map = p.Map;
			RM_MapComponent_Excavation eng = RM_SuperdeepTrap.EngineOf(map);
			if (eng == null || target == null || !target.Spawned)
			{
				return false;
			}
			// FlowWorks review 2026-10-22: the pawn's own view (stride / floor), the one RelativeVeto judged it unreachable on
			RM_PocketGrid g = RM_PocketGrid.ForPawn(map, p);
			int cs = g.ComponentOf(k, p.Position);
			int ct = g.ComponentOf(k, target.Position);
			if (cs < 0 || ct < 0 || cs == ct || g.ComponentOf(k, origin) != cs)
			{
				return false;
			}
			List<(int x, int z)> line = RM_RaiderTrenchMath.CardinalLine(origin.x, origin.z, target.Position.x, target.Position.z, MaxLine);
			int exit = -1;
			for (int i = 0; i < line.Count; i++)
			{
				if (g.ComponentOf(k, new IntVec3(line[i].x, 0, line[i].z)) != cs)
				{
					exit = i;
					break;
				}
			}
			if (exit <= 0)
			{
				return false;
			}
			int far = -1;
			for (int i = exit; i < line.Count && i - exit <= MaxTrenchWidth; i++)
			{
				if (g.ComponentOf(k, new IntVec3(line[i].x, 0, line[i].z)) == ct)
				{
					far = i;
					break;
				}
			}
			if (far < 0)
			{
				return false;
			}
			// CAUSEWAY_DIAGNOSE_WAITS_AT_THE_LIP: back up the slope of a half-built causeway to its bank (RM_RaiderTrenchMath.PlanStart)
			int back = Mathf.Min(exit - 1, MaxTrenchWidth);
			var own = new int[back + 1];
			for (int i = exit - 1 - back; i <= exit - 1; i++)
			{
				var c = new IntVec3(line[i].x, 0, line[i].z);
				own[i - (exit - 1 - back)] = c.InBounds(map) ? RM_SuperdeepTrap.StepDepthAt(map, eng, c) : 0;
			}
			int start = exit - 1 - back + RM_RaiderTrenchMath.PlanStart(own, MaxTrenchWidth);
			var cells = new List<IntVec3>();
			var depths = new int[far - start + 1];
			for (int i = start; i <= far; i++)
			{
				var c = new IntVec3(line[i].x, 0, line[i].z);
				if (!c.InBounds(map) || !c.Walkable(map))
				{
					return false;
				}
				cells.Add(c);
				depths[i - start] = RM_SuperdeepTrap.StepDepthAt(map, eng, c);
			}
			if (cells[0] != p.Position && !p.CanReach(cells[0], PathEndMode.OnCell, Danger.Deadly))
			{
				return false;
			}
			plan = new Plan { cells = cells, depths = depths };
			return true;
		}

		/// <summary>One crossing point per raid: the first raider's lip, while it is on a later raider's side.</summary>
		internal static IntVec3 OriginFor(Pawn p, int k)
		{
			Lord lord = p.GetLord();
			int now = Find.TickManager?.TicksGame ?? 0;
			if (lord != null && lordLips.TryGetValue(lord, out (int tick, IntVec3 lip) e) && now - e.tick < PlanCacheTicks
				&& e.lip.InBounds(p.Map))
			{
				RM_PocketGrid g = RM_PocketGrid.ForPawn(p.Map, p);
				if (g.ComponentOf(k, e.lip) == g.ComponentOf(k, p.Position))
				{
					return e.lip;
				}
			}
			return p.Position;
		}

		internal static void RememberLip(Pawn p, IntVec3 lip, bool workedHere = false)
		{
			Lord lord = p.GetLord();
			if (dryRun || lord == null)
			{
				return;
			}
			if (lordLips.Count > 64)
			{
				lordLips.Clear();
				warned.Clear();
			}
			int now = Find.TickManager?.TicksGame ?? 0;
			bool have = lordLips.TryGetValue(lord, out (int tick, IntVec3 lip) e);
			int t = RM_RaiderTrenchMath.LipTick(have, e.tick, now, PlanCacheTicks, have && e.lip == lip, workedHere);
			if (t >= 0)
			{
				lordLips[lord] = (t, lip);
			}
		}

		// ── jumps ─────────────────────────────────────────────────────────

		/// <summary>A jump this pawn can make now: a worn jump pack with a charge (Verb_Jump), or a leaping ability that can be
		/// cast (Verb_CastAbilityJump: longjump legs and kin). Range in squares.</summary>
		public static bool TryGetJump(Pawn p, out Verb verb, out Ability ability, out float range)
		{
			verb = null;
			ability = null;
			range = 0f;
			List<Apparel> worn = p.apparel?.WornApparel;
			if (worn != null)
			{
				for (int i = 0; i < worn.Count; i++)
				{
					CompApparelVerbOwner owner = worn[i].GetComp<CompApparelVerbOwner>();
					if (owner == null || !owner.CanBeUsed(out string _))
					{
						continue;
					}
					foreach (Verb v in owner.AllVerbs)
					{
						if (v is Verb_Jump && v.Available())
						{
							float r = v.EffectiveRange;
							if (r > 0f)
							{
								verb = v;
								range = r;
								return true;
							}
						}
					}
				}
			}
			List<Ability> abilities = p.abilities?.AllAbilitiesForReading;
			if (abilities != null)
			{
				for (int i = 0; i < abilities.Count; i++)
				{
					Ability a = abilities[i];
					if (a.verb is Verb_CastAbilityJump && a.CanCast.Accepted)
					{
						float r = a.verb.EffectiveRange;
						if (r > 0f)
						{
							ability = a;
							range = r;
							return true;
						}
					}
				}
			}
			return false;
		}

		private static bool ValidLanding(Pawn p, IntVec3 c)
		{
			Map map = p.Map;
			if (!c.InBounds(map) || !c.Standable(map) || !c.WalkableBy(map, p) || c.GetFirstPawn(map) != null)
			{
				return false;
			}
			Building edifice = c.GetEdifice(map);
			return !(edifice is Building_Door door && !door.Open);
		}

		private static Job JumpJob(Pawn p, Plan plan, int k)
		{
			if (!RM_RaiderTrenchSettings.raiderJumpsEnabled || !TryGetJump(p, out Verb verb, out Ability ability, out float range))
			{
				return null;
			}
			Map map = p.Map;
			RM_PocketGrid g = RM_PocketGrid.ForPawn(map, p);
			int ct = g.ComponentOf(k, plan.cells[plan.cells.Count - 1]);
			// The far side continues past the plan's last square along the same direction; look a few squares on.
			IntVec3 lastStep = plan.cells[plan.cells.Count - 1] - plan.cells[plan.cells.Count - 2];
			var far = new List<IntVec3>();
			IntVec3 c0 = plan.cells[plan.cells.Count - 1];
			for (int i = 0; i < JumpLookSquares; i++)
			{
				far.Add(c0 + lastStep * i);
			}
			IntVec3 lip = plan.cells[0];
			float r2 = range * range;
			int pick = RM_RaiderTrenchMath.JumpLanding(0, far.Count, JumpLookSquares,
				i => far[i].InBounds(map) && g.ComponentOf(k, far[i]) == ct && ValidLanding(p, far[i]),
				i => far[i].DistanceToSquared(lip) <= r2 && GenSight.LineOfSight(lip, far[i], map));
			if (pick < 0)
			{
				return null;
			}
			IntVec3 land = far[pick];
			if (p.Position.DistanceToSquared(land) > r2 || !GenSight.LineOfSight(p.Position, land, map))
			{
				return p.Position == lip ? null : GotoJob(lip);
			}
			if (ability != null)
			{
				return ability.GetJob(land, land);
			}
			Job job = JobMaker.MakeJob(JobDefOf.CastJump, land);
			job.verbToUse = verb;
			return job;
		}

		// ── ladders ───────────────────────────────────────────────────────

		/// <summary>The ladder already standing in a slot: one that reaches, hung toward the slot's wall, that this pawn may
		/// climb. Null with <paramref name="blocked"/> when the square holds something else (a ramp, another ladder).</summary>
		private static Thing SlotLadder(Map map, Pawn p, IntVec3 cell, IntVec3 toward, out bool blocked)
		{
			blocked = false;
			Thing ladder = RM_LadderUtility.LadderAt(map, cell);
			if (ladder != null)
			{
				if (RM_LadderUtility.HangsToward(ladder, toward) && RM_LadderRules.LadderLetsOut(map, cell, p))
				{
					return ladder;
				}
				blocked = true;
				return null;
			}
			blocked = RM_PitRamp.RampAt(map, cell) != null;
			return null;
		}

		/// <summary>Null when ladders cannot do this crossing (<paramref name="waiting"/> false: breach instead) or cannot do it
		/// YET (<paramref name="waiting"/> true: the next slot is out of reach or another raider is setting it; think again later);
		/// else the next ladder job, or the step down into the trench once every ladder stands.
		/// <paramref name="fallShort"/> (a fetch only; RIMMANDRAKE_BUILD_RAIDERS_TRY_SHORT_LADDER_AT_FOUR_METRE_PIT): plan the
		/// slots at any depth, so a slot past the portable ladder's reach still gets its ladder; it lies flat (it reaches
		/// nothing), and once it stands the slot reads blocked, so the try is made once and the raider fights.</summary>
		internal static Job LadderJob(Pawn p, Plan plan, int k, out bool waiting, bool endsInPit = false, bool fallShort = false)
		{
			waiting = false;
			ThingDef def = RimMandrakeFlowWorks_DefOf.RM_LadderPortable;
			if (!RM_RaiderTrenchSettings.raiderLaddersEnabled || def == null || RM_RaiderTrenchDefOf.RM_RaiderSetLadder == null)
			{
				return null;
			}
			int reach = RM_LadderUtility.MaxLevelsOf(def);
			if (reach < 0)
			{
				return null;   // portable ladders switched off
			}
			List<RM_RaiderTrenchMath.LadderSlot> slots = RM_RaiderTrenchMath.LadderSlots(plan.depths, k, fallShort ? 0 : reach, endsInPit);
			if (slots == null || slots.Count == 0)
			{
				return null;
			}
			Map map = p.Map;
			for (int s = 0; s < slots.Count; s++)
			{
				IntVec3 cell = plan.cells[slots[s].cell];
				IntVec3 toward = plan.cells[slots[s].toward];
				if (SlotLadder(map, p, cell, toward, out bool blocked) != null)
				{
					continue;
				}
				if (blocked)
				{
					return null;
				}
				if (!p.CanReserve(cell) || !p.CanReach(cell, PathEndMode.Touch, Danger.Deadly))
				{
					waiting = true;
					return null;   // another raider is setting it, or the slot is past a ladder not yet set: think again later
				}
				// LADDER_PARITY_BUILD_NO_KEYS_REQUIRED: the ladder comes from (owner's order) the raider's own carried one, a
				// standing one it takes (anyone's, never one on this crossing), wood it has, or a tree it fells for wood (owner Q2:
				// "they look for something to chop down, get the wood, then build it"); none in reach: ladders cannot do it (fill)
				Job supply = RM_LadderParity.LadderSupplyJob(p, plan.cells, out bool canBuild);
				if (supply != null)
				{
					return supply;
				}
				if (!canBuild)
				{
					return null;
				}
				Warn(p, "RMFlow_RaidersSetLadders");
				Job job = JobMaker.MakeJob(RM_RaiderTrenchDefOf.RM_RaiderSetLadder, cell, toward);
				job.count = slots[s].drop;
				return job;
			}
			// Every ladder stands. Normally TryCross has already handed back to vanilla (the ladders make the target reachable:
			// TRENCH_CROSSING_FIX_DOWN_ACROSS_AND_UP); this is the fallback when the far side is still cut off for this pawn
			// (a ladder too short, a wall filled in): step into the trench, the first square off this pawn's component it can reach.
			RM_PocketGrid g = RM_PocketGrid.ForPawn(map, p);
			int cs = g.ComponentOf(k, p.Position);
			for (int i = 1; i < plan.cells.Count; i++)
			{
				IntVec3 c = plan.cells[i];
				if (g.ComponentOf(k, c) != cs && p.CanReach(c, PathEndMode.OnCell, Danger.Deadly))
				{
					return GotoJob(c);
				}
			}
			return null;   // the ladders stand and still do not do it: breach instead
		}

		// ── breach by fill ────────────────────────────────────────────────

		private static Job FillJob(Pawn p, Plan plan, int k)
		{
			if (!RM_RaiderTrenchSettings.raiderFillEnabled || RM_RaiderTrenchDefOf.RM_RaiderFillTrench == null)
			{
				return null;
			}
			// Owner ruling 2026-10-31: only a pit "reasonable for their effort" (at most the depth line), and "melee digs, gunners
			// cover": a raider with a gun in its hands never shovels
			if (!Shallow(plan) || !Melee(p))
			{
				return null;
			}
			int[] t = RM_RaiderTrenchMath.FillTargets(plan.depths, k);
			if (!RM_RaiderTrenchMath.StepsClimbable(t, k))
			{
				return null;
			}
			int i = RM_RaiderTrenchMath.NextFill(plan.depths, t);
			if (i < 0)
			{
				return null;
			}
			Map map = p.Map;
			RM_MapComponent_Excavation eng = RM_SuperdeepTrap.EngineOf(map);
			IntVec3 c = plan.cells[i];
			// CAUSEWAY_DIAGNOSE_WAITS_AT_THE_LIP: up to MaxFillersPerSquare raiders share a square (one a square left the rest of
			// the raid waiting at the lip); job.count carries the square's causeway target, so the driver stops at the step
			if (eng == null || !eng.CanFillIn(c) || !p.CanReserve(c, RM_RaiderTrenchMath.MaxFillersPerSquare)
				|| !p.CanReach(c, PathEndMode.Touch, Danger.Deadly))
			{
				return null;
			}
			// SHOVELS_BUILD_NO_DIGGING_BARE_HANDED (owner 2026-10-25: "raiders need shovels and a lot of time"): no shovel in the
			// pack, no causeway. A loose one within FetchRadius (the colony's too) is picked up first; with none the square is no
			// fill job (the raid then has ladders, jumps, or waits). Before the fill credit, so nobody fetches fill bare-handed.
			if (RM_Shovels.Needs(p) && !RM_Shovels.HasShovel(p))
			{
				Thing shovel = RM_Shovels.FindShovelFor(p, false, FetchRadius, true);
				return shovel == null ? null : RM_Shovels.TakeJob(shovel);
			}
			// DIG_FILL_TUNE_HOURS_OF_SHOVEL_WORK (owner card 2026-10-25): "Everyone pays." A square not yet paid for is first
			// paid for: the raider fetches gravel, crushed ice or a chunk from near by and tips it in (the colonists' fill credit);
			// with none within reach the square is no fill job at all.
			if (RimMandrakeFlowWorksSettings.fillCostsSpoilEnabled && RM_GroundClassMath.CreditShort(CreditAt(map, c)) > 0)
			{
				return FetchJob(p, c);
			}
			Warn(p, "RMFlow_RaidersFillTrench");
			Job job = JobMaker.MakeJob(RM_RaiderTrenchDefOf.RM_RaiderFillTrench, c);
			job.count = t[i];
			return job;
		}

		/// <summary>DIG_FILL_TUNE_HOURS_OF_SHOVEL_WORK: how far a raider goes for fill material (squares, straight line). A raid
		/// does not empty a colony's stockpile from across the map to cross one trench.</summary>
		public const float FetchRadius = 40f;

		internal static int CreditAt(Map map, IntVec3 c)
		{
			return map?.GetComponent<RM_MapComponent_FillCredit>()?.CreditAt(c) ?? 0;
		}

		/// <summary>Go for one unit of fill material and tip it into <paramref name="c"/>; null when none lies within
		/// <see cref="FetchRadius"/> (the raid then has no fill job here: it waits, as with no ladder wood).</summary>
		private static Job FetchJob(Pawn p, IntVec3 c)
		{
			if (RM_RaiderTrenchDefOf.RM_RaiderFetchFill == null)
			{
				return null;
			}
			Thing material = RM_DigSpoil.FindFillMaterial(p, false, FetchRadius);
			if (material == null)
			{
				return null;
			}
			Warn(p, "RMFlow_RaidersFillTrench");
			Job job = JobMaker.MakeJob(RM_RaiderTrenchDefOf.RM_RaiderFetchFill, c, material);
			job.count = 1;
			return job;
		}

		private static Job GotoJob(IntVec3 c)
		{
			Job job = JobMaker.MakeJob(JobDefOf.Goto, c, 600, true);
			job.locomotionUrgency = LocomotionUrgency.Jog;
			job.collideWithPawns = true;
			return job;
		}

		internal static void Warn(Pawn p, string key)
		{
			Lord lord = p.GetLord();
			if (dryRun || lord == null || !warned.Add(lord))
			{
				return;
			}
			Messages.Message(key.Translate(p.Faction.Name), new LookTargets(p), MessageTypeDefOf.ThreatSmall, false);
		}

		/// <summary>The whole decision for one raider (RM_RaiderTrenchMath.Choose), or null for vanilla to carry on.</summary>
		public static Job TryCross(Pawn p)
		{
			if (!On || p?.Map == null || !RM_SuperdeepTrap.AnyHole(RM_SuperdeepTrap.EngineOf(p.Map)))
			{
				return null;
			}
			bool eligible = Eligible(p, out int k);
			bool siege = eligible && IsSiege(p);
			if (!eligible || siege)
			{
				return null;
			}
			Thing target = TargetFor(p);
			if (target == null)
			{
				return null;
			}
			bool reachable = p.CanReach(target, PathEndMode.Touch, Danger.Deadly, false, false, TraverseMode.PassAllDestroyableThings);
			if (reachable)
			{
				return null;   // GoAround: the masks route round the trench; vanilla's givers act
			}
			if (!TryPlan(p, k, target, OriginFor(p, k), out Plan plan) && !TryPlan(p, k, target, p.Position, out plan))
			{
				return null;
			}
			RememberLip(p, plan.cells[0]);
			// DRAWBRIDGE_BUILD_MOAT_WITH_MANNERS phase 4 (R5): a raider carrying a plank lays it first when the gap fits
			Job plank = Pits.RM_RaidPlanks.PlankJob(p, plan.cells, plan.depths);
			if (plank != null)
			{
				return plank;
			}
			// The owner's order (RM_RaiderTrenchMath.Choose): jump, else ladders (the shallower pits), else breach by fill.
			Job jump = RM_RaiderTrenchSettings.raiderJumpsEnabled ? JumpJob(p, plan, k) : null;
			bool toolUser = ToolUser(p);
			bool ladderable = jump == null && toolUser && LaddersFeasible(p, plan, k);
			Job fill = jump == null && toolUser && !ladderable ? FillJob(p, plan, k) : null;
			Job chosen;
			switch (RM_RaiderTrenchMath.Choose(true, true, false, false, RM_RaiderTrenchSettings.raiderJumpsEnabled, jump != null,
				toolUser, RM_RaiderTrenchSettings.raiderLaddersEnabled, ladderable, RM_RaiderTrenchSettings.raiderFillEnabled, fill != null))
			{
				case RM_RaiderTrenchMath.Crossing.Jump:
					chosen = jump;
					break;
				case RM_RaiderTrenchMath.Crossing.Ladder:
				{
					// null while the next ladder's square is out of reach or taken: think again later; null because ladders cannot
					// do it after all (a slot blocked since, the ladders standing and the far side still cut off): breach by fill
					Job ladder = LadderJob(p, plan, k, out bool waiting);
					chosen = ladder ?? (waiting ? null : FillJob(p, plan, k));
					break;
				}
				case RM_RaiderTrenchMath.Crossing.Fill:
					chosen = fill;
					break;
				default:
					chosen = null;
					break;
			}
			if (chosen != null)
			{
				// the raid is still working this crossing: keep it the raid's one crossing past PlanCacheTicks
				RememberLip(p, plan.cells[0], true);
				return chosen;
			}
			// CAUSEWAY_DIAGNOSE_WAITS_AT_THE_LIP: no crossing of its own. A null here was vanilla's Wait at the lip for the rest
			// of the raid. Owner ruling 2026-10-31: "Deep pits they must go around or stand and shoot": anyone with a shot takes
			// it; without one, a raider waits only while its raid is crossing (ladders going up, or a shallow pit and a melee
			// shoveller to fill it); else it leaves.
			bool underway = ladderable || (RM_RaiderTrenchSettings.raiderFillEnabled && Shallow(plan) && RaidHasShoveller(p));
			return HoldJob(p, target, underway);
		}

		// ── the depth line and "melee digs, gunners cover" (owner ruling 2026-10-31) ──

		/// <summary>The depth line in levels (RM_RaiderTrenchMath.FillLine): the colonist hand-dig cap unless set by hand.</summary>
		public static int FillLine()
		{
			return RM_RaiderTrenchMath.FillLine(RM_RaiderTrenchSettings.raiderFillLineFollowsDigCap,
				RimMandrakeFlowWorksSettings.MaxDigDepth, RM_RaiderTrenchSettings.raiderFillMaxDepth);
		}

		private static bool Shallow(Plan plan)
		{
			return RM_RaiderTrenchMath.FillWorthIt(RM_RaiderTrenchMath.PitDepth(plan.depths), FillLine());
		}

		/// <summary>A raider without a ranged weapon in its hands: the one who digs.</summary>
		public static bool Melee(Pawn p)
		{
			ThingWithComps w = p.equipment?.Primary;
			return w == null || !w.def.IsRangedWeapon;
		}

		private static readonly Dictionary<Lord, (int tick, bool has)> shovellers = new Dictionary<Lord, (int, bool)>();
		private const int ShovellerCacheTicks = 250;

		/// <summary>Has this raider's raid a melee tool user standing who can dig (a shovel in hand, or one in fetching reach,
		/// or no shovel needed)? Cached per lord for <see cref="ShovellerCacheTicks"/>.</summary>
		private static bool RaidHasShoveller(Pawn p)
		{
			Lord lord = p.GetLord();
			if (lord == null)
			{
				return false;
			}
			int now = Find.TickManager?.TicksGame ?? 0;
			if (shovellers.TryGetValue(lord, out (int tick, bool has) e) && now - e.tick < ShovellerCacheTicks)
			{
				return e.has;
			}
			bool has = false;
			foreach (Pawn q in lord.ownedPawns)
			{
				if (q.Spawned && !q.Downed && !q.Dead && ToolUser(q) && Melee(q) && (!RM_Shovels.Needs(q) || RM_Shovels.HasShovel(q)
					|| RM_Shovels.FindShovelFor(q, false, FetchRadius, true) != null))
				{
					has = true;
					break;
				}
			}
			if (shovellers.Count > 64)
			{
				shovellers.Clear();
			}
			if (!dryRun)
			{
				shovellers[lord] = (now, has);
			}
			return has;
		}

		/// <summary>Seconds-scale: a held raider thinks again this often (and on any threat: checkOverrideOnExpire).</summary>
		public const int HoldExpiryTicks = 450;

		/// <summary>RM_RaiderTrenchMath.HoldFor made a job: shoot from here, walk to a cast position and shoot, wait (null:
		/// vanilla), or leave the map.</summary>
		private static Job HoldJob(Pawn p, Thing target, bool underway)
		{
			Verb verb = p.TryGetAttackVerb(target, false);
			bool ranged = verb != null && !verb.IsMeleeAttack;
			bool shootNow = ranged && verb.CanHitTarget(target);
			IntVec3 cast = IntVec3.Invalid;
			bool hasCast = ranged && !shootNow && CastPositionFinder.TryFindCastPosition(new CastPositionRequest
			{
				caster = p,
				target = target,
				verb = verb,
				maxRangeFromTarget = verb.verbProps.range,
				wantCoverFromTarget = true,
			}, out cast) && cast != p.Position;
			switch (RM_RaiderTrenchMath.HoldFor(underway, shootNow, hasCast))
			{
				case RM_RaiderTrenchMath.Hold.Shoot:
				{
					Job job = JobMaker.MakeJob(JobDefOf.AttackStatic, target);
					job.expiryInterval = HoldExpiryTicks;
					job.checkOverrideOnExpire = true;
					job.endIfCantShootTargetFromCurPos = true;
					return job;
				}
				case RM_RaiderTrenchMath.Hold.MoveToShoot:
				{
					Job job = JobMaker.MakeJob(JobDefOf.Goto, cast, HoldExpiryTicks, true);
					job.locomotionUrgency = LocomotionUrgency.Jog;
					return job;
				}
				case RM_RaiderTrenchMath.Hold.Leave:
				{
					if (!RCellFinder.TryFindBestExitSpot(p, out IntVec3 exit, TraverseMode.ByPawn))
					{
						return null;
					}
					Warn(p, "RMFlow_RaidersGiveUpTrench");
					Job job = JobMaker.MakeJob(JobDefOf.Goto, exit);
					job.exitMapOnArrival = true;
					job.locomotionUrgency = LocomotionUrgency.Jog;
					return job;
				}
				default:
					return null;
			}
		}

		/// <summary>Ladders cannot do it (no slot list, a drop past reach, a blocked square, ladders off): only then breach.</summary>
		private static bool LaddersFeasible(Pawn p, Plan plan, int k)
		{
			ThingDef def = RimMandrakeFlowWorks_DefOf.RM_LadderPortable;
			if (!RM_RaiderTrenchSettings.raiderLaddersEnabled || def == null)
			{
				return false;
			}
			int reach = RM_LadderUtility.MaxLevelsOf(def);
			if (reach < 0)
			{
				return false;
			}
			List<RM_RaiderTrenchMath.LadderSlot> slots = RM_RaiderTrenchMath.LadderSlots(plan.depths, k, reach);
			if (slots == null || slots.Count == 0)
			{
				return false;
			}
			for (int s = 0; s < slots.Count; s++)
			{
				SlotLadder(p.Map, p, plan.cells[slots[s].cell], plan.cells[slots[s].toward], out bool blocked);
				if (blocked)
				{
					return false;
				}
			}
			return true;
		}

		/// <summary>Bridge/debug read (jawa/static_call): what this raider would do now.</summary>
		public static string ProofDecision(Pawn p)
		{
			if (p == null || !p.Spawned)
			{
				return "no pawn";
			}
			if (!On)
			{
				return "off";
			}
			if (!Eligible(p, out int k))
			{
				return "not eligible";
			}
			if (IsSiege(p))
			{
				return "siege";
			}
			Thing target = TargetFor(p);
			if (target == null)
			{
				return "no target";
			}
			if (p.CanReach(target, PathEndMode.Touch, Danger.Deadly, false, false, TraverseMode.PassAllDestroyableThings))
			{
				return "GoAround " + target;
			}
			if (!TryPlan(p, k, target, OriginFor(p, k), out Plan plan) && !TryPlan(p, k, target, p.Position, out plan))
			{
				return "None (no crossing line) " + target;
			}
			Job j;
			dryRun = true;
			try
			{
				j = TryCross(p);
			}
			finally
			{
				dryRun = false;
			}
			return (j == null ? "None" : j.def.defName + " " + j.targetA + (j.exitMapOnArrival ? " (leave)" : "")) + " line="
				+ string.Join("/", plan.depths) + " pit=" + RM_RaiderTrenchMath.PitDepth(plan.depths) + " fillLine=" + FillLine()
				+ " melee=" + Melee(p) + " k=" + k;
		}
	}

	[HarmonyPatch(typeof(Game), nameof(Game.FinalizeInit))]
	[RimMandrake.Shared.PatchFeature("Raiders cross trenches (jump packs)", typeof(RimMandrake.FlowWorks.RM_RaiderTrenchSettings), "raiderTrenchEnabled")]
	public static class RM_Patch_GameInit_RaiderTrenchMemos
	{
		[HarmonyPostfix]
		public static void Postfix()
		{
			RM_RaiderTrench.ClearMemos();
		}
	}

	[DefOf]
	public static class RM_RaiderTrenchDefOf
	{
		public static JobDef RM_RaiderSetLadder;
		public static JobDef RM_RaiderFillTrench;

		/// <summary>DIG_FILL_TUNE_HOURS_OF_SHOVEL_WORK: fetch fill material and tip it into a trench square.</summary>
		public static JobDef RM_RaiderFetchFill;

		/// <summary>FLOWWORKS_RAIDERS_BUILD_LADDER_FOR_FALLEN: carry a downed comrade out of a pit (RM_RaiderFetchFallen).</summary>
		public static JobDef RM_RaiderFetchFallen;

		static RM_RaiderTrenchDefOf()
		{
			DefOfHelper.EnsureInitializedInCtor(typeof(RM_RaiderTrenchDefOf));
		}
	}

	/// <summary>Appended to the AssaultColony, Breaching and Sapper duties (Patches/RaiderTrench). Null unless a trench is
	/// what stands between this raider and the colony.</summary>
	public class JobGiver_RM_CrossTrench : ThinkNode_JobGiver
	{
		protected override Job TryGiveJob(Pawn pawn)
		{
			return RM_RaiderTrench.TryCross(pawn);
		}
	}

	/// <summary>Set a scaling ladder (targetA: the trench square, targetB: the wall square it hangs toward; job.count: the
	/// drop in levels) or shovel one level into a trench square (targetA), standing beside it. Re-checked at the end.</summary>
	public class JobDriver_RM_RaiderTrenchWork : JobDriver
	{
		private bool IsLadder => job.def == RM_RaiderTrenchDefOf.RM_RaiderSetLadder;

		/// <summary>One raider sets a ladder slot; up to RM_RaiderTrenchMath.MaxFillersPerSquare share a fill square (job.count
		/// stops the causeway at its step).</summary>
		public override bool TryMakePreToilReservations(bool errorOnFailed)
		{
			return pawn.Reserve(job.targetA, job, IsLadder ? 1 : RM_RaiderTrenchMath.MaxFillersPerSquare, -1, null, errorOnFailed);
		}

		private int WorkTicks()
		{
			if (IsLadder)
			{
				return RM_LadderParityMath.RaiderLadderTicks(Mathf.Max(1, job.count) * RM_Volume.MetresPerLevel,
					RM_RaiderTrenchSettings.raiderLadderSpeed, RM_LadderParity.CarriedLadder(pawn) != null);
			}
			// CAUSEWAY_DIAGNOSE_WAITS_AT_THE_LIP: one level of fill costs the same at every depth (not the deep-dig curve)
			// DIG_FILL_TUNE_HOURS_OF_SHOVEL_WORK (owner card 2026-10-25): "Everyone pays and it's backbreaking work": the colonists'
			// labour multiplier applies to raiders too (the breach speed setting stays its own knob on top)
			int work = RM_DigDepthMath.LabourWork(RM_RaiderTrenchMath.FillWorkPerLevel, RimMandrakeFlowWorksSettings.digLabourMultiplier);
			float speed = StatDefOf.MiningSpeed.Worker.IsDisabledFor(pawn) ? 0.5f : pawn.GetStatValue(StatDefOf.MiningSpeed);
			return RM_RaiderTrenchMath.FillTicks(work, speed, RM_RaiderTrenchSettings.raiderFillSpeed);
		}

		/// <summary>A fill job whose square already stands at its causeway target (job.count; -1 = unknown, an older job):
		/// another raider sharing the square shovelled the last level.</summary>
		private bool FillTargetMet()
		{
			if (IsLadder || job.count < 0)
			{
				return false;
			}
			RM_MapComponent_Excavation eng = RM_SuperdeepTrap.EngineOf(Map);   // per-tick end condition: the cached lookup
			return eng != null && RM_SuperdeepTrap.StepDepthAt(Map, eng, job.targetA.Cell) <= job.count;
		}

		protected override IEnumerable<Toil> MakeNewToils()
		{
			AddFinishAction(cond => RM_RaiderTrench.NoteWorkEnd(pawn, job, cond, CurToilIndex));
			this.FailOn(() => !RM_RaiderTrench.On);
			AddEndCondition(() => FillTargetMet() ? JobCondition.Succeeded : JobCondition.Ongoing);
			// SHOVELS_BUILD_NO_DIGGING_BARE_HANDED: the fill branch only (ladders need no shovel); rechecked every tick, so a raider
			// who lost the shovel, or a job issued before the setting went on, stops
			this.FailOn(() => !IsLadder && !RM_Shovels.Ready(pawn));
			yield return Toils_Goto.GotoCell(TargetIndex.A, PathEndMode.Touch);
			Toil work = ToilMaker.MakeToil("RM_RaiderTrenchWork");
			work.initAction = delegate
			{
				pawn.pather.StopDead();
				pawn.rotationTracker.FaceCell(job.targetA.Cell);
			};
			work.tickAction = delegate
			{
				pawn.rotationTracker.FaceCell(job.targetA.Cell);
			};
			work.defaultCompleteMode = ToilCompleteMode.Delay;
			work.defaultDuration = WorkTicks();
			work.handlingFacing = true;
			work.FailOnCannotTouch(TargetIndex.A, PathEndMode.Touch);
			work.WithProgressBarToilDelay(TargetIndex.A);
			yield return work;
			Toil done = ToilMaker.MakeToil("RM_RaiderTrenchWork_Done");
			done.initAction = delegate
			{
				Map map = pawn.Map;
				IntVec3 c = job.targetA.Cell;
				RM_MapComponent_Excavation eng = map.GetComponent<RM_MapComponent_Excavation>();
				if (eng == null)
				{
					return;
				}
				if (!IsLadder)
				{
					if (!RM_Shovels.Ready(pawn))
					{
						return;   // SHOVELS_BUILD_NO_DIGGING_BARE_HANDED: the mutation itself is gated too
					}
					if (eng.CanFillIn(c) && (job.count < 0 || RM_SuperdeepTrap.StepDepthAt(map, eng, c) > job.count))
					{
						// DIG_FILL_TUNE_HOURS_OF_SHOVEL_WORK: a level is filled only when paid for (another raider sharing the
						// square may have spent the credit); the next think fetches more
						RM_MapComponent_FillCredit credit = map.GetComponent<RM_MapComponent_FillCredit>();
						bool costs = RimMandrakeFlowWorksSettings.fillCostsSpoilEnabled && credit != null;
						if (costs && RM_GroundClassMath.CreditShort(credit.CreditAt(c)) > 0)
						{
							return;
						}
						// LADDER_PARITY_BUILD_NO_KEYS_REQUIRED: remember the depth for the Repair breach order
						int before = eng.ExcavatedDepthAt(c);
						RM_BreachScars.NoteFill(map, c);
						eng.FillIn(c);
						if (costs)
						{
							credit.SetCredit(c, RM_GroundClassMath.CreditAfterFill(credit.CreditAt(c), eng.ExcavatedDepthAt(c) != before));
						}
					}
					return;
				}
				IntVec3 wall = job.targetB.Cell;
				ThingDef def = RimMandrakeFlowWorks_DefOf.RM_LadderPortable;
				if (def == null || RM_LadderUtility.LadderAt(map, c) != null || RM_PitRamp.RampAt(map, c) != null
					|| RM_SuperdeepTrap.StepDepthAt(map, eng, c) <= RM_SuperdeepTrap.StepDepthAt(map, eng, wall))
				{
					return;
				}
				// LADDER_PARITY_BUILD_NO_KEYS_REQUIRED: a carried (or taken) ladder is set; else one is built on the spot
				Thing ladder = RM_LadderParity.TakeCarried(pawn) ?? (RM_LadderParity.SpendLadderWood(pawn) ? ThingMaker.MakeThing(def) : null);
				if (ladder == null)
				{
					return;   // no ladder carried and no wood: the next think fetches one
				}
				ladder.SetFaction(pawn.Faction);
				GenSpawn.Spawn(ladder, c, map, Rot4.FromIntVec3(wall - c));
			};
			done.defaultCompleteMode = ToilCompleteMode.Instant;
			yield return done;
		}
	}

	/// <summary>"Some may have jump packs": on a map with a dug trench, a share of an industrial-or-better raid's people
	/// arrive wearing one (only if it displaces nothing they wear: no shield belt is swapped out). Never a siege.</summary>
	[HarmonyPatch(typeof(IncidentWorker_Raid), "PostProcessSpawnedPawns")]
	[RimMandrake.Shared.PatchFeature("Raiders cross trenches (jump packs)", typeof(RimMandrake.FlowWorks.RM_RaiderTrenchSettings), "raiderTrenchEnabled")]
	public static class RM_Patch_Raid_JumpPacks
	{
		private static ThingDef jumpPack;
		private static bool looked;

		[HarmonyPostfix]
		public static void Postfix(IncidentParms parms, List<Pawn> pawns)
		{
			if (!RM_RaiderTrench.On || !RM_RaiderTrenchSettings.raiderJumpsEnabled || RM_RaiderTrenchSettings.raiderJumpPackShare <= 0f
				|| pawns == null || !(parms?.target is Map map) || parms.raidStrategy?.Worker is RaidStrategyWorker_Siege
				|| parms.faction == null || parms.faction.def.techLevel < TechLevel.Industrial)
			{
				return;
			}
			RM_MapComponent_Excavation eng = RM_SuperdeepTrap.EngineOf(map);
			if (eng == null || eng.ClimbCellCount < RM_RaiderTrench.MinClimbCellsForJumpPacks)
			{
				return;
			}
			if (!looked)
			{
				looked = true;
				jumpPack = DefDatabase<ThingDef>.GetNamedSilentFail("Apparel_PackJump");
			}
			if (jumpPack == null)
			{
				return;
			}
			for (int i = 0; i < pawns.Count; i++)
			{
				Pawn p = pawns[i];
				if (p?.apparel == null) continue;
				bool alreadyJump = RM_RaiderTrench.TryGetJump(p, out _, out _, out _);
				if (!RM_RaidChoicesMath.MayDressJumpPack(
					p.RaceProps.Humanlike,
					alreadyJump,
					p.apparel.CanWearWithoutDroppingAnything(jumpPack),
					parms.faction.def.techLevel >= TechLevel.Industrial,
					p.thingIDNumber,
					RM_RaiderTrenchSettings.raiderJumpPackShare))
				{
					continue;
				}
				Apparel ap = (Apparel)ThingMaker.MakeThing(jumpPack, GenStuff.DefaultStuffFor(jumpPack));
				p.apparel.Wear(ap, false);
			}
		}
	}

	/// <summary>RAIDERS_TRENCH_BUILD_BREACH_AND_JUMP Mod Settings (own static class, scribed into the FlowWorks settings like
	/// RM_WallClimbSettings). Defaults are the ruling: everything on. All off: a raid facing a trench it cannot cross mills,
	/// shoots across and leaves, as before.</summary>
	public static class RM_RaiderTrenchSettings
	{
		public static bool raiderTrenchEnabled = true;
		public static bool raiderJumpsEnabled = true;
		public static bool raiderLaddersEnabled = true;
		public static bool raiderFillEnabled = true;
		public static float raiderLadderSpeed = 1f;
		/// <summary>CAUSEWAY_DIAGNOSE_WAITS_AT_THE_LIP: x18 so a pit at the depth line is shovelled inside a raid by one melee
		/// raider at the MiningSpeed floor (RM_RaiderTrenchMath.DerivedFillSpeed). Was x0.5, which no raid ever finished.</summary>
		public static float raiderFillSpeed = RM_LadderParityMath.DefaultRaiderFillSpeed;
		/// <summary>Owner ruling 2026-10-31: raiders fill only pits "reasonable for their effort". On: the depth line is the
		/// colonist hand-dig cap (a deeper pit needs droids or machines to dig, so it is "a real defense").</summary>
		public static bool raiderFillLineFollowsDigCap = true;
		/// <summary>The depth line in levels (0.5 m each) when it does not follow the dig cap.</summary>
		public static int raiderFillMaxDepth = RM_DigDepthMath.DefaultMaxDigDepth;
		/// <summary>PROVISIONAL: "some may have jump packs".</summary>
		public static float raiderJumpPackShare = 0.1f;
		/// <summary>SHOVELS_BUILD_NO_DIGGING_BARE_HANDED, PROVISIONAL (design §4a): the share of an assault raid's tool-users who
		/// bring a shovel.</summary>
		public static float raiderShovelShare = RM_ShovelMath.DefaultRaiderShovelShare;
		/// <summary>SHOVELS_BUILD_NO_DIGGING_BARE_HANDED, PROVISIONAL: a sapper raid's share (owner: "Sappers however would bring
		/// shovels &amp; ladders"). A siege brings none: it is mortar-based.</summary>
		public static float sapperShovelShare = RM_ShovelMath.DefaultSapperShovelShare;
		/// <summary>FLOWWORKS_RAIDERS_BUILD_LADDER_FOR_FALLEN: raiders set a ladder into a pit and carry out their fallen.</summary>
		public static bool raiderFetchFallenEnabled = true;

		// FLOWWORKS_RESET_BUILD_TWELVE_SCREENS_MISSING: shipped value of every public static bool/float/int setting above. MUST stay
		// below the LAST public setting field (C# runs static initialisers in textual order).
		private static readonly System.Collections.Generic.Dictionary<string, object> shippedDefaults = RM_SettingsReset.Snapshot(typeof(RM_RaiderTrenchSettings));

		/// <summary>The Reset button: every setting on this screen back to its shipped value.</summary>
		public static void ResetAll()
		{
			RM_SettingsReset.ResetAll(typeof(RM_RaiderTrenchSettings), shippedDefaults);
		}

		public static void ExposeData()
		{
			Scribe_Values.Look(ref raiderTrenchEnabled, "raiderTrenchEnabled", true);
			Scribe_Values.Look(ref raiderJumpsEnabled, "raiderJumpsEnabled", true);
			Scribe_Values.Look(ref raiderLaddersEnabled, "raiderLaddersEnabled", true);
			Scribe_Values.Look(ref raiderFillEnabled, "raiderFillEnabled", true);
			Scribe_Values.Look(ref raiderLadderSpeed, "raiderLadderSpeed", 1f);
			Scribe_Values.Look(ref raiderFillSpeed, "raiderFillSpeed", RM_LadderParityMath.DefaultRaiderFillSpeed);
			Scribe_Values.Look(ref raiderFillLineFollowsDigCap, "raiderFillLineFollowsDigCap", true);
			Scribe_Values.Look(ref raiderFillMaxDepth, "raiderFillMaxDepth", RM_DigDepthMath.DefaultMaxDigDepth);
			Scribe_Values.Look(ref raiderJumpPackShare, "raiderJumpPackShare", 0.1f);
			Scribe_Values.Look(ref raiderShovelShare, "raiderShovelShare", RM_ShovelMath.DefaultRaiderShovelShare);
			Scribe_Values.Look(ref sapperShovelShare, "sapperShovelShare", RM_ShovelMath.DefaultSapperShovelShare);
			Scribe_Values.Look(ref raiderFetchFallenEnabled, "raiderFetchFallenEnabled", true);
		}

		public static void DoSettingsSection(Listing_Standard list)
		{
			list.GapLine();
			list.Label("Raiders against trenches");
			RimMandrake.Shared.SettingsKitDrawer.ResetButton(list, ResetAll);
			list.CheckboxLabeled("Raiders cross trenches", ref raiderTrenchEnabled,
				"On, raiders who cannot reach your colony because a trench or pit is in the way go around it if there is a way; "
			  + "if there is none they jump it, set scaling ladders, or shovel a causeway in. Sieges never do: they shell you. "
			  + "Needs \"Pits can trap whoever falls in\" and \"Pits trap by relative height\". Off: a raid facing a trench it cannot cross waits, "
			  + "shoots across and leaves.");
			list.CheckboxLabeled("  Raiders jump trenches", ref raiderJumpsEnabled,
				"Raiders with a jump pack or a leaping ability jump across a trench in range, and land on their feet.");
			int pct = Mathf.RoundToInt(raiderJumpPackShare * 100f);
			list.Label("  Raiders who bring a jump pack: " + pct + "%", tooltip:
				"On a map with a dug trench, this share of an industrial-or-better raid's people arrive wearing a jump pack (never "
			  + "one that would replace a shield belt). Sieges never. 0% = only raiders who already had one.");
			raiderJumpPackShare = Mathf.Round(list.Slider(raiderJumpPackShare, 0f, 1f) * 20f) / 20f;
			list.CheckboxLabeled("  Raiders set scaling ladders", ref raiderLaddersEnabled,
				"Raiders set portable ladders down a trench wall and up the far one when every wall is within a portable "
			  + "ladder's reach (the shallower pits). The ladder is theirs: their people climb it, yours too; shoot it (40 HP) "
			  + "and whoever is down there is in a pit. Needs \"Portable ladders\" on.");
			int ladderSec = Mathf.RoundToInt(RM_RaiderTrenchMath.LadderTicks(2.0, raiderLadderSpeed) / 60f);
			list.Label("  Scaling ladder speed: x" + raiderLadderSpeed.ToString("0.00") + "  (about " + ladderSec
			  + " s for a 2 m wall)", tooltip: "About 10 s plus 1 s a metre at x1.");
			raiderLadderSpeed = Mathf.Round(list.Slider(raiderLadderSpeed, 0.25f, 4f) * 20f) / 20f;
			list.CheckboxLabeled("  Raiders fetch their fallen", ref raiderFetchFallenEnabled,
				"When your pit holds raiders, the rest of their raid sets a ladder down into it (one they carry, take, or build from "
			  + "a tree they fell) and carries their downed up to the lip; a standing one climbs out by it. A raider under fire "
			  + "gives it up and fights, and a raid that breaks and runs leaves its fallen behind. Off: the fallen stay in the pit.");
			list.CheckboxLabeled("  Raiders breach by filling", ref raiderFillEnabled,
				"When ladders cannot do it (too deep, too narrow, ladders off), raiders shovel earth into the trench until every "
			  + "step of a one-square causeway is climbable, then walk across it. Only raiders with a shovel do (with \"Digging and "
			  + "filling need a shovel\" on): they bring their own, or pick up one lying near by, yours included.");
			int shovelPct = Mathf.RoundToInt(raiderShovelShare * 100f);
			list.Label("  Raiders who bring a shovel: " + shovelPct + "%", tooltip:
				"On a map with a dug trench, this share of a neolithic-or-better raid's people arrive with a shovel in their pack "
			  + "(wood below industrial, steel from industrial; never a siege). Their shovels are loot when they fall. 0% = only shovels they find.");
			raiderShovelShare = Mathf.Round(list.Slider(raiderShovelShare, 0f, 1f) * 20f) / 20f;
			int sapperPct = Mathf.RoundToInt(sapperShovelShare * 100f);
			list.Label("  Sappers who bring a shovel: " + sapperPct + "%", tooltip:
				"The same for a sapper raid (the raid that digs through your walls). A siege brings none: it shells you.");
			sapperShovelShare = Mathf.Round(list.Slider(sapperShovelShare, 0f, 1f) * 20f) / 20f;
			list.Label("  Breach filling speed: x" + raiderFillSpeed.ToString("0.00"), tooltip:
				"How fast raiders shovel a breach causeway into a shallow pit (shipped x18: one melee raider with the poorest mining skill fills a 2 m pit in about a third of a raid; a fair digger in about 1,750 ticks). Only melee raiders dig; gunners cover. Up to three raiders to a square. Orders > Repair breach digs it back out.");
			raiderFillSpeed = Mathf.Round(list.Slider(raiderFillSpeed, 0.25f, RM_LadderParityMath.MaxRaiderFillSpeed) * 4f) / 4f;
			list.CheckboxLabeled("  Raiders fill only pits a colonist could dig by hand", ref raiderFillLineFollowsDigCap,
				"On (shipped): the deepest pit raiders will shovel is the colonist hand-dig depth (" + RimMandrakeFlowWorksSettings.MaxDigDepth * 0.5f
				+ " m). Deeper pits, the ones that need droids or machines, they go around, shoot across, or give up and leave. Off: set the depth below.");
			if (!raiderFillLineFollowsDigCap)
			{
				list.Label("  Deepest pit raiders fill: " + (raiderFillMaxDepth * 0.5f).ToString("0.0") + " m", tooltip:
					"Raiders shovel a causeway only into a pit this deep or shallower; deeper they go around, shoot across, or leave.");
				raiderFillMaxDepth = Mathf.RoundToInt(list.Slider(raiderFillMaxDepth, 0f, 40f));
			}
		}
	}

	/// <summary>DIG_FILL_TUNE_HOURS_OF_SHOVEL_WORK (owner card 2026-10-25, "Everyone pays"): a raider carries one unit of fill
	/// material (targetB) to a trench square (targetA) and tips it in as fill credit, as a colonist filler does
	/// (JobDriver_FillInCanal). One toil layout always.</summary>
	public class JobDriver_RM_RaiderFetchFill : JobDriver
	{
		public override bool TryMakePreToilReservations(bool errorOnFailed)
		{
			return pawn.Reserve(job.targetB, job, 10, 1, null, errorOnFailed);
		}

		protected override IEnumerable<Toil> MakeNewToils()
		{
			AddFinishAction(cond => RM_RaiderTrench.NoteWorkEnd(pawn, job, cond, CurToilIndex));
			this.FailOn(() => !RM_RaiderTrench.On || !RimMandrakeFlowWorksSettings.fillCostsSpoilEnabled);
			// SHOVELS_BUILD_NO_DIGGING_BARE_HANDED: no shovel, no fill (FillJob gates new jobs; this one stops a running one)
			this.FailOn(() => !RM_Shovels.Ready(pawn));
			yield return Toils_Goto.GotoThing(TargetIndex.B, PathEndMode.ClosestTouch).FailOnDespawnedOrNull(TargetIndex.B)
				.FailOnSomeonePhysicallyInteracting(TargetIndex.B);
			yield return Toils_Haul.StartCarryThing(TargetIndex.B, false, true);
			yield return Toils_Goto.GotoCell(TargetIndex.A, PathEndMode.Touch);
			Toil tip = ToilMaker.MakeToil("RM_RaiderTipFill");
			tip.initAction = delegate
			{
				Thing carried = pawn.carryTracker.CarriedThing;
				RM_MapComponent_FillCredit credit = Map.GetComponent<RM_MapComponent_FillCredit>();
				int each = carried == null ? 0 : RM_GroundClassMath.CreditOf(RM_DigSpoil.FillKindOf(carried.def));
				if (credit == null || each <= 0 || !RM_Shovels.Ready(pawn))
				{
					EndJobWith(JobCondition.Incompletable);
					return;
				}
				credit.AddCredit(job.targetA.Cell, carried.stackCount * each);
				carried.Destroy();
			};
			tip.defaultCompleteMode = ToilCompleteMode.Instant;
			yield return tip;
		}
	}
}
