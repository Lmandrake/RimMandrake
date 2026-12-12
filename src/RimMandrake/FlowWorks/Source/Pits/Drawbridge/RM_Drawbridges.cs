using System.Collections.Generic;
using HarmonyLib;
using RimWorld;
using Verse;
using Verse.AI;
using Verse.AI.Group;

namespace RimMandrake.FlowWorks.Pits
{
	/// <summary>
	/// DRAWBRIDGE_BUILD_MOAT_WITH_MANNERS (design/RimMandrake/flowworks_drawbridge_design_2026-10-20.md R9): one leaf of a
	/// drawbridge, saved on its bridge record. Every leaf records its own hinge bank, control bank and movement; none of it is
	/// inferred from faction or from where pawns stand (R1). Versioned; no pathing cache is saved; a completed tip is
	/// committed once (tipCommitted) and never replayed on load.
	/// </summary>
	public class DrawbridgeLeaf : IExposable
	{
		public int version = RM_DrawbridgeMath.LeafRecordVersion;
		/// <summary>Deck indices along the bridge record, inclusive.</summary>
		public int first;
		public int last;
		/// <summary>The hinge (and its winch house) is on the bank beside `first` (record index 0, anchor A); else beside `last`.</summary>
		public bool hingeAtFirst = true;
		/// <summary>The bank the leaf is LOWERED from (the winch side, R2). Raising works from either bank.</summary>
		public bool controlAtFirst = true;
		public bool targetRaised;
		/// <summary>Ticks of travel, 0 = lowered, FullTicks = raised. An interrupted move holds its part-way point.</summary>
		public int progress;
		/// <summary>His Hold (walk of 2026-12-12): "literally freeze the bridge where it is, whether raised, lowered, or in-between
		/// and not allow anyone to raise or lower it until the toggle is released". No order, no worker, no automatic rule moves it.</summary>
		public bool held;
		/// <summary>R4: a raise ordered in peace keeps the leaf up (peace mode never lowers it); a lower clears it (HoldAfterOrder).</summary>
		public bool holdRaised;
		/// <summary>The tip rule (R3) has run for the raise now under way; cleared when the leaf is fully lowered again.</summary>
		public bool tipCommitted;
		/// <summary>Read from a save made before 2026-12-12 only: an order that was waiting for its colonist. The load turns it
		/// into the target (RM_DrawbridgeMath.MigrateOrder); the one order sets the target at once.</summary>
		public int pendingOrder;
		/// <summary>Phase 3, R4: this lower was started by peace mode (not ordered); locking cancels it.</summary>
		public bool autoLowering;
		/// <summary>Phase 3: the winch house this leaf hangs on (one per leaf, on its own hinge bank). Null: none built (or lost).</summary>
		public Building_DrawbridgeWinch winch;
		/// <summary>DRAWBRIDGE_BUILD_ONE_DRAG_DOES_IT_ALL: the square the one drag planned this leaf's winch house on (the explicit
		/// link: a winch built there takes this leaf). Invalid on a leaf from before the one drag: the old adjacency link.</summary>
		public IntVec3 plannedWinch = IntVec3.Invalid;
		// A resumed job renews its work on the first tick at the spot.
		private Pawn worker;
		private Job workJob;
		private int workedUntilTick;

		public void NoteWork(Pawn pawn, Job job, int until)
		{
			worker = pawn;
			workJob = job;
			workedUntilTick = until;
		}

		public void EndWork(Job job)
		{
			if (workJob == job)
			{
				worker = null;
				workJob = null;
			}
		}

		public bool WorkedAt(int now)
		{
			return now <= workedUntilTick && worker?.CurJob == workJob && workJob != null
				&& RM_DrawbridgeMath.MayWorkFrom(workJob.targetA.Thing is Building_DrawbridgeWinch, targetRaised);
		}

		public LeafSpan Span => new LeafSpan(first, last, hingeAtFirst);

		public void ExposeData()
		{
			Scribe_Values.Look(ref version, "v", 0);
			Scribe_Values.Look(ref first, "first", 0);
			Scribe_Values.Look(ref last, "last", 0);
			Scribe_Values.Look(ref hingeAtFirst, "hingeAtFirst", true);
			Scribe_Values.Look(ref controlAtFirst, "controlAtFirst", true);
			Scribe_Values.Look(ref targetRaised, "targetRaised", false);
			Scribe_Values.Look(ref progress, "progress", 0);
			Scribe_Values.Look(ref held, "held", false);
			Scribe_Values.Look(ref holdRaised, "holdRaised", false);
			Scribe_Values.Look(ref tipCommitted, "tipCommitted", false);
			Scribe_Values.Look(ref pendingOrder, "pendingOrder", 0);
			Scribe_Values.Look(ref autoLowering, "autoLowering", false);
			Scribe_References.Look(ref winch, "winch");
			Scribe_Values.Look(ref plannedWinch, "plannedWinch", IntVec3.Invalid);
			if (Scribe.mode == LoadSaveMode.PostLoadInit)
			{
				version = RM_DrawbridgeMath.LeafRecordVersion;
				targetRaised = RM_DrawbridgeMath.MigrateOrder(pendingOrder, targetRaised);
				pendingOrder = RM_DrawbridgeMath.OrderNone;
			}
		}
	}

	[DefOf]
	public static class WorkTypeDefOf_Drawbridge
	{
		public static WorkTypeDef BasicWorker;

		static WorkTypeDefOf_Drawbridge()
		{
			DefOfHelper.EnsureInitializedInCtor(typeof(WorkTypeDefOf_Drawbridge));
		}
	}

	/// <summary>
	/// DRAWBRIDGE_BUILD_MOAT_WITH_MANNERS, phase 1 (core): making a suspension bridge a drawbridge, moving its leaves and
	/// telling every path at once (R8). A raise or a lower is a reversible state change on the leaf record: the deck squares
	/// stay built and only stop (or start) being ground. Nothing here destroys, collapses or drops a deck square; structural
	/// failure stays the suspension bridge's own (CollapseSpan, the swing-down), which reads StructuralDeckAt and so still
	/// takes a raised leaf with its span (R6).
	/// </summary>
	public static class RM_Drawbridges
	{
		/// <summary>Leaves move in steps of this many ticks (the progress is in ticks, so the speed does not depend on it).</summary>
		public const int TickInterval = 5;

		private static readonly AccessTools.FieldRef<Pawn_PathFollower, PathEndMode> PeMode =
			AccessTools.FieldRefAccess<Pawn_PathFollower, PathEndMode>("peMode");

		/// <summary>Set by the functional script / proofs: how many toggles forced a repath, and how many pawns were re-pathed.</summary>
		public static int ToggleCount;
		public static int RepathCount;
		public static int HostileJobsEnded;

		public static float SpeedMultiplier => RM_DrawbridgeSettings.raiseSpeed;

		/// <summary>The longest leaf of this material (Mod Settings; 0 = not a drawbridge material).</summary>
		public static int MaxLeaf(SuspensionTier t)
		{
			switch (t)
			{
				case SuspensionTier.Timber: return RM_DrawbridgeSettings.maxLeafTimber;
				case SuspensionTier.Steel: return RM_DrawbridgeSettings.maxLeafSteel;
				default: return 0;
			}
		}

		public static int FullTicks(SuspensionBridgeRecord r, DrawbridgeLeaf l)
		{
			return RM_DrawbridgeMath.FullTicks(r.tier, l.Span.Length, r.width, SpeedMultiplier);
		}

		/// <summary>Whether this bridge can be a drawbridge: timber or steel, a bridge (not a jetty), no towers (a leaf swings
		/// from a bank, never from a tower), and a deck no longer than one leaf of its material (his rulings of 2026-11-03).</summary>
		public static bool CanBeDrawbridge(SuspensionBridgeRecord r, out string why)
		{
			why = null;
			if (r == null)
			{
				why = "no bridge";
			}
			else if (!RM_DrawbridgeMath.IsDrawbridgeTier(r.tier))
			{
				why = "only timber and steel bridges can be drawbridges";
			}
			else if (r.jetty)
			{
				why = "a jetty has no far bank";
			}
			else if (r.towers != null && r.towers.Count > 0)
			{
				why = "a drawbridge cannot stand on towers";
			}
			else if (RM_DrawbridgeMath.SplitLeaves(1, r.length - 2, MaxLeaf(r.tier), true) == null)
			{
				why = "too long: a " + RM_SuspensionMath.TierLabel(r.tier) + " drawbridge is one leaf, at most " + MaxLeaf(r.tier) + " squares; a longer span stays an ordinary bridge";
			}
			return why == null;
		}

		/// <summary>Which end of a planned bridge is the colony's: the one in the home area when only one is; else the one nearer
		/// the colony's buildings (their mean position); else end A.</summary>
		public static bool ColonyEndIsFirst(Map map, SuspensionBridgeRecord r)
		{
			IntVec3 a = r.Cell(0, 0), b = r.Cell(0, r.length - 1);
			Area home = map?.areaManager?.Home;
			if (home != null && a.InBounds(map) && b.InBounds(map) && home[a] != home[b])
			{
				return home[a];
			}
			List<Building> mine = map?.listerBuildings?.allBuildingsColonist;
			if (mine == null || mine.Count == 0)
			{
				return true;
			}
			long sx = 0, sz = 0;
			foreach (Building bd in mine)
			{
				sx += bd.Position.x;
				sz += bd.Position.z;
			}
			IntVec3 c = new IntVec3((int)(sx / mine.Count), 0, (int)(sz / mine.Count));
			return a.DistanceToSquared(c) <= b.DistanceToSquared(c);
		}

		/// <summary>Cut the bridge into leaves (lowered). colonyBankAtFirst: the single leaf (or the larger one) hinges on anchor A.</summary>
		public static bool MakeDrawbridge(SuspensionBridgeRecord r, bool colonyBankAtFirst, out string why)
		{
			if (!CanBeDrawbridge(r, out why))
			{
				return false;
			}
			if (r.IsDrawbridge)
			{
				why = "already a drawbridge";
				return false;
			}
			r.leaves = new List<DrawbridgeLeaf>();
			foreach (LeafSpan s in RM_DrawbridgeMath.SplitLeaves(1, r.length - 2, MaxLeaf(r.tier), colonyBankAtFirst))
			{
				r.leaves.Add(new DrawbridgeLeaf { first = s.First, last = s.Last, hingeAtFirst = s.HingeAtFirst, controlAtFirst = s.HingeAtFirst });
			}
			return true;
		}

		public static DrawbridgeLeaf LeafOf(SuspensionBridgeRecord r, int index)
		{
			if (r == null || !r.IsDrawbridge)
			{
				return null;
			}
			foreach (DrawbridgeLeaf l in r.leaves)
			{
				if (l.Span.Contains(index))
				{
					return l;
				}
			}
			return null;
		}

		/// <summary>Is the deck square on this cell a raised leaf square (the record's verdict, read on spawn)?</summary>
		public static bool RaisedAt(Map map, IntVec3 c)
		{
			SuspensionBridgeRecord r = map?.GetComponent<RM_MapComponent_SuspensionBridges>()?.RecordAt(c);
			if (r == null || !r.IsDrawbridge || !r.TryIndexOf(c, out _, out int i))
			{
				return false;
			}
			DrawbridgeLeaf l = LeafOf(r, i);
			return l != null && RM_DrawbridgeMath.IsRaised(l.Span, i, l.progress, FullTicks(r, l));
		}

		/// <summary>The player's order (his walk of 2026-12-12): it sets the leaf's target at once, and a leaf on its way the other
		/// way turns back. A winch with power then moves it by itself; with none, a colonist works the winch (WorkGiver_Drawbridge:
		/// raising from either bank, lowering only from the winch bank). Refused while held. A raise ordered in peace keeps the
		/// leaf up; one ordered while locked comes down again once the threat is gone; a lower clears that.</summary>
		public static void Order(Map map, SuspensionBridgeRecord r, DrawbridgeLeaf l, bool raise)
		{
			if (!RM_DrawbridgeSettings.drawbridgesEnabled || r == null || l == null || l.held)
			{
				return;
			}
			bool locked = FreeHostileCount(map, true) > 0;
			l.holdRaised = RM_DrawbridgeMath.HoldAfterOrder(raise, locked, l.holdRaised);
			l.targetRaised = raise;
			l.autoLowering = false;
		}

		/// <summary>The proofs' staging (RM_DrawbridgeProofs.ProofDevSet): set the target directly, kept up when raised.</summary>
		public static void DevSetTarget(DrawbridgeLeaf l, bool raise)
		{
			l.targetRaised = raise;
			l.holdRaised = raise;
		}

		/// <summary>His rule: any powered winch of this bridge moves every leaf of it by itself (a proof's held power state is
		/// re-asserted first, Building_DrawbridgeWinch.HoldProofPower).</summary>
		public static bool AnyWinchPowered(SuspensionBridgeRecord r)
		{
			bool any = false;
			if (r?.leaves == null)
			{
				return false;
			}
			foreach (DrawbridgeLeaf l in r.leaves)
			{
				Building_DrawbridgeWinch w = l.winch != null && l.winch.Spawned ? l.winch : null;
				if (w != null)
				{
					w.HoldProofPower();
					any |= w.Powered;
				}
			}
			return any;
		}

		public static bool HasWinch(DrawbridgeLeaf l)
		{
			return l?.winch != null && l.winch.Spawned;
		}

		/// <summary>From the bridges map component's tick: move every leaf that is not at its target and may move.</summary>
		public static void Tick(RM_MapComponent_SuspensionBridges comp, int now)
		{
			if (now % TickInterval != 0)
			{
				return;
			}
			IReadOnlyList<SuspensionBridgeRecord> bridges = comp.Bridges;
			for (int b = 0; b < bridges.Count; b++)
			{
				SuspensionBridgeRecord r = bridges[b];
				if (!r.IsDrawbridge)
				{
					continue;
				}
				bool powered = RM_DrawbridgeSettings.drawbridgesEnabled && AnyWinchPowered(r);
				foreach (DrawbridgeLeaf l in r.leaves)
				{
					int full = FullTicks(r, l);
					if (!RM_DrawbridgeSettings.drawbridgesEnabled)
					{
						// R11 all off: a suspension bridge stuck lowered; a raised leaf is set down (no crash, nobody hit)
						if (l.progress > 0 || l.targetRaised)
						{
							l.progress = 0;
							l.targetRaised = false;
							l.tipCommitted = false;
							l.autoLowering = false;
							Apply(comp.map, r, l);
						}
						continue;
					}
					Mode(comp.map, r, l, now);
					if (l.held)
					{
						continue;   // his Hold: nothing moves it, not even peace mode (Mode changes no target while held)
					}
					if (RM_DrawbridgeMath.AtTarget(l.progress, l.targetRaised, full))
					{
						if (l.progress == 0)
						{
							l.autoLowering = false;
						}
						continue;
					}
					if (!RM_DrawbridgeMath.DriveMoves(l.held, HasWinch(l), powered, l.WorkedAt(now)))
					{
						continue;
					}
					int step = RM_DrawbridgeMath.StepUnits(full, RM_DrawbridgeMath.TravelTicks(powered, l.Span.Length, r.width, SpeedMultiplier),
						TickInterval, now / TickInterval);
					if (step <= 0)
					{
						continue;
					}
					l.progress = RM_DrawbridgeMath.Step(l.progress, l.targetRaised, full, step);
					// R3: the moment the leaf leaves its seat its riders tip to the hinge bank (once per raise: tipCommitted is
					// saved, so a reload mid-raise never tips again); the overflow falls once the squares are open hole
					List<Pawn> fallers = null;
					if (l.progress > 0 && !l.tipCommitted)
					{
						fallers = Tip(comp.map, r, l);
						l.tipCommitted = true;
					}
					if (l.progress == 0)
					{
						l.tipCommitted = false;
					}
					Apply(comp.map, r, l);
					if (fallers != null && fallers.Count > 0)
					{
						Fall(comp.map, r, fallers);
					}
				}
			}
		}

		/// <summary>Bring every deck square of this leaf in line with its progress; any square that changed is announced at once.</summary>
		public static void Apply(Map map, SuspensionBridgeRecord r, DrawbridgeLeaf l)
		{
			if (map == null)
			{
				return;
			}
			int full = FullTicks(r, l);
			List<IntVec3> changed = null;
			for (int lane = 0; lane < r.width; lane++)
			{
				for (int i = l.first; i <= l.last; i++)
				{
					IntVec3 c = r.Cell(lane, i);
					Building_SuspensionDeck d = RM_MapComponent_SuspensionBridges.StructuralDeckAt(map, c);
					if (d == null)
					{
						continue;
					}
					bool up = RM_DrawbridgeMath.IsRaised(l.Span, i, l.progress, full);
					if (d.leafRaised != up)
					{
						d.leafRaised = up;
						if (!up)
						{
							// DRAWBRIDGE_LOWER_FIX_LIFTS_OCCUPANTS_BENEATH: whoever is down in the hole stays under the leaf
							RM_MapComponent_SuspensionBridges.Of(map)?.SettleUnder(d);
						}
						(changed ?? (changed = new List<IntVec3>())).Add(c);
					}
				}
			}
			if (changed != null)
			{
				NotifyToggled(map, changed);
			}
		}

		/// <summary>R8, the pathing contract: a square that stopped or started being ground is seen by every path NOW. The path
		/// grid recosts it, reachability forgets, the climb generation moves (cliff masks follow it), the pocket grid is rebuilt
		/// at once instead of within 60 ticks, the swim grids re-derive, and every pawn holding a path (or a pending request)
		/// over a changed square is re-pathed.</summary>
		public static void NotifyToggled(Map map, List<IntVec3> changed)
		{
			ToggleCount++;
			foreach (IntVec3 c in changed)
			{
				map.pathing?.RecalculatePerceivedPathCostAt(c);
				// DRAWBRIDGE_LEAF_FIX_RAISED_STILL_DRAWN: a deck and an anchor print in SectionLayer_ThingsGeneral, which
				// regenerates on the Things flag; Buildings alone left the lowered deck and taut ropes drawn until something
				// else dirtied the section
				map.mapDrawer?.MapMeshDirty(c, (ulong)MapMeshFlagDefOf.Things | (ulong)MapMeshFlagDefOf.Buildings);
				RM_MapComponent_SuspensionBridges.DirtyAround(map, c);
			}
			map.reachability?.ClearCache();
			RM_SuperdeepTrap.EngineOf(map)?.BumpClimbGeneration(RM_MapComponent_Excavation.GenDrawbridge);
			Swimming.RM_SwimPathing.Bump(map);
			RM_PocketGrid.ForceRebuild(map);
			RepathOver(map, changed);
			map.GetComponent<Hose.RM_MapComponent_Hoses>()?.InvalidateEnds();   // phase 5: hoses on the leaf cut / rejoin now
			Machinery.Building_RM_PowerCord.Notify_LeafToggled(map, changed);   // power cords on the leaf split / rejoin the power net now
		}

		/// <summary>A pawn whose path crosses a changed square, or whose path is still being computed (1.6 batches path jobs: a
		/// result computed before the toggle can arrive after it), is stopped and sent again to the same destination.</summary>
		public static void RepathOver(Map map, List<IntVec3> changed)
		{
			HashSet<IntVec3> cells = new HashSet<IntVec3>(changed);
			List<Pawn> pawns = new List<Pawn>(map.mapPawns.AllPawnsSpawned);
			foreach (Pawn p in pawns)
			{
				Pawn_PathFollower pf = p?.pather;
				if (pf == null || !pf.Moving || !pf.Destination.IsValid)
				{
					continue;
				}
				bool hit = pf.curPathRequest != null;
				if (!hit && pf.curPath != null)
				{
					List<IntVec3> nodes = pf.curPath.NodesReversed;
					for (int i = 0; i < nodes.Count && !hit; i++)
					{
						hit = cells.Contains(nodes[i]);
					}
				}
				if (!hit)
				{
					continue;
				}
				if (p.HostileTo(Faction.OfPlayer) && p.GetLord() != null && p.jobs?.curJob != null)
				{
					// R5 / GPT #12: a raider's job holding a path over the leaf is ended, so its duty thinks again (and, with
					// nothing reachable, the trench rules or the winch givers take over)
					p.jobs.EndCurrentJob(JobCondition.InterruptForced);
					HostileJobsEnded++;
					continue;
				}
				LocalTargetInfo dest = pf.Destination;
				PathEndMode pe = PeMode(pf);
				pf.StopDead();
				pf.StartPath(dest, pe);
				RepathCount++;
			}
		}
			// ── Phase 2: the tip rule (R3) ──────────────────────────────────────────────────────────────

		/// <summary>Read by the functional script: pawns tipped onto a bank, hostiles tipped onto the colony bank ("pulled
		/// inside", answer 2), and overflow riders that fell.</summary>
		public static int TippedCount;
		public static int PulledInside;
		public static int FellCount;

		/// <summary>The colony bank: the first leaf made is the colony's (MakeDrawbridge adds it first).</summary>
		public static bool ColonyBankAtFirst(SuspensionBridgeRecord r)
		{
			return !r.IsDrawbridge || r.leaves[0].hingeAtFirst;
		}

		/// <summary>The bridge index of the anchor squares this leaf hinges on.</summary>
		public static int HingeIndex(DrawbridgeLeaf l)
		{
			return l.hingeAtFirst ? l.first - 1 : l.last + 1;
		}

		/// <summary>R3: everyone riding the leaf (chosen by band: PawnsOn skips the floor band underneath, flyers and the dead)
		/// goes, nearest the hinge first, to the nearest free standable square on the hinge bank reachable from the anchors
		/// without passing a wall, a closed door or the bridge itself, keeping faction, gear and job-free; no fall damage. Items
		/// slide to the hinge bank, or stay (and go down with the leaf) when it is full. Returns the overflow, who fall once the
		/// squares are hole (Fall). Never a collapse: no deck is destroyed. preview (4 slots): the plan only, nothing moved:
		/// riders, landers, fallers, free bank squares (RM_DrawbridgeProofs.ProofTipPreview reads the production plan).</summary>
		public static List<Pawn> Tip(Map map, SuspensionBridgeRecord r, DrawbridgeLeaf l, int[] preview = null)
		{
			List<Pawn> fallers = new List<Pawn>();
			if (map == null)
			{
				return fallers;
			}
			LeafSpan span = l.Span;
			CellIndices ci = map.cellIndices;
			List<RM_DrawbridgeMath.Rider> riders = new List<RM_DrawbridgeMath.Rider>();
			Dictionary<int, Pawn> byId = new Dictionary<int, Pawn>();
			List<Thing> items = new List<Thing>();
			HashSet<IntVec3> bridgeDeck = new HashSet<IntVec3>();
			for (int lane = 0; lane < r.width; lane++)
			{
				for (int i = 1; i <= r.length - 2; i++)
				{
					bridgeDeck.Add(r.Cell(lane, i));
				}
				for (int i = l.first; i <= l.last; i++)
				{
					IntVec3 c = r.Cell(lane, i);
					foreach (Pawn p in RM_MapComponent_SuspensionBridges.PawnsOn(map, c))
					{
						if (!byId.ContainsKey(p.thingIDNumber))
						{
							byId[p.thingIDNumber] = p;
							riders.Add(new RM_DrawbridgeMath.Rider(p.thingIDNumber, span.FromHinge(i), ci.CellToIndex(c)));
						}
					}
					foreach (Thing t in c.GetThingList(map))
					{
						if (t.def.category == ThingCategory.Item)
						{
							items.Add(t);
						}
					}
				}
			}
			int hinge = HingeIndex(l);
			List<int> starts = new List<int>();
			for (int lane = 0; lane < r.width; lane++)
			{
				IntVec3 a = r.Cell(lane, hinge);
				if (a.InBounds(map))
				{
					starts.Add(ci.CellToIndex(a));
				}
			}
			RM_MapComponent_Excavation eng = RM_SuperdeepTrap.EngineOf(map);
			System.Func<int, IEnumerable<int>> neighbours = idx => Cardinals(map, ci.IndexToCell(idx));
			System.Func<int, bool> passable = idx =>
			{
				IntVec3 c = ci.IndexToCell(idx);
				if (bridgeDeck.Contains(c) || !c.Walkable(map))
				{
					return false;
				}
				if (c.GetDoor(map) is Building_Door door && !door.Open)
				{
					return false;   // never through a closed gate or door
				}
				return eng == null || eng.ClimbDepthAt(c) == 0 || RM_SpanUtility.DeckedAt(map, c);
			};
			System.Func<int, bool> free = idx =>
			{
				IntVec3 c = ci.IndexToCell(idx);
				return c.Standable(map) && c.GetFirstPawn(map) == null && c.GetDoor(map) == null;
			};
			List<int> landings = RM_DrawbridgeMath.BankLandings(starts, neighbours, passable, free, RM_DrawbridgeMath.TipReach);
			Dictionary<int, int> to = RM_DrawbridgeMath.AssignTips(riders, landings);
			if (preview != null && preview.Length >= 4)
			{
				int land = 0;
				foreach (int v in to.Values)
				{
					if (v >= 0)
					{
						land++;
					}
				}
				preview[0] = riders.Count;
				preview[1] = land;
				preview[2] = riders.Count - land;
				preview[3] = landings.Count;
				return fallers;
			}
			bool colonyBank = l.hingeAtFirst == ColonyBankAtFirst(r);
			int tipped = 0, pulled = 0;
			foreach (RM_DrawbridgeMath.Rider rd in RM_DrawbridgeMath.TipOrder(riders))
			{
				Pawn p = byId[rd.Id];
				if (to[rd.Id] < 0)
				{
					fallers.Add(p);
					continue;
				}
				p.Position = ci.IndexToCell(to[rd.Id]);
				p.Notify_Teleported(true, true);
				tipped++;
				if (colonyBank && p.HostileTo(Faction.OfPlayer))
				{
					pulled++;
				}
			}
			if (items.Count > 0 && starts.Count > 0)
			{
				HashSet<IntVec3> bank = new HashSet<IntVec3>();
				foreach (int idx in RM_DrawbridgeMath.BankLandings(starts, neighbours, passable, i => ci.IndexToCell(i).Standable(map),
					RM_DrawbridgeMath.TipReach))
				{
					bank.Add(ci.IndexToCell(idx));
				}
				IntVec3 h = ci.IndexToCell(starts[0]);
				foreach (Thing t in items)
				{
					if (t.Destroyed || !t.Spawned)
					{
						continue;
					}
					IntVec3 was = t.Position;
					t.DeSpawn();
					if (!GenPlace.TryPlaceThing(t, h, map, ThingPlaceMode.Near, null, c => bank.Contains(c), null, RM_DrawbridgeMath.TipReach + 1))
					{
						GenSpawn.Spawn(t, was, map);   // the bank is full: it goes down with the leaf
					}
				}
			}
			TippedCount += tipped;
			PulledInside += pulled;
			if (tipped + fallers.Count > 0)
			{
				string msg = "The drawbridge tipped " + tipped + " onto its hinge bank" + (pulled > 0 ? " (" + pulled + " hostile pulled inside)" : "")
					+ (fallers.Count > 0 ? "; " + fallers.Count + " found no room and fell into the pit." : ".");
				List<Thing> look = new List<Thing>(byId.Values);
				Messages.Message(msg, new LookTargets(look), fallers.Count > 0 ? MessageTypeDefOf.NegativeEvent : MessageTypeDefOf.NeutralEvent);
			}
			return fallers;
		}

		private static IEnumerable<int> Cardinals(Map map, IntVec3 c)
		{
			for (int i = 0; i < 4; i++)
			{
				IntVec3 n = c + GenAdj.CardinalDirections[i];
				if (n.InBounds(map))
				{
					yield return map.cellIndices.CellToIndex(n);
				}
			}
		}

		/// <summary>The overflow falls through the pit's ordinary descent event (fall damage by metres, the pit's own rules), from
		/// the deck's height on a sunken bridge. Called after Apply, when their squares are already open hole.</summary>
		public static void Fall(Map map, SuspensionBridgeRecord r, List<Pawn> fallers)
		{
			RM_MapComponent_Excavation eng = RM_SuperdeepTrap.EngineOf(map);
			RM_SuperdeepTrapState state = eng?.SuperdeepTrap;
			if (state == null)
			{
				return;
			}
			foreach (Pawn p in fallers)
			{
				if (p == null || !p.Spawned || p.Dead || p.Flying)
				{
					continue;
				}
				// the drop is only ever into open hole: a square still decked (the leaf did not lift there, or another deck
				// stands on it) or undug is ground, and the overflow simply stays on it
				if (!RM_PitPathing.IsOpenHole(map, eng, p.Position))
				{
					continue;
				}
				int drop = r.deckNotches > 0 ? System.Math.Max(0, eng.ClimbDepthAt(p.Position) - r.deckNotches) : -1;
				RM_SuperdeepTrap.OnForcedDescent(p, p.Position, state, drop);
				FellCount++;
			}
		}

		// ── Phase 3: control mode (R4), winch loss ───────────────────────────────────────────────

		private static readonly System.Runtime.CompilerServices.ConditionalWeakTable<Map, int[]> lastLocked =
			new System.Runtime.CompilerServices.ConditionalWeakTable<Map, int[]>();

		/// <summary>Is this map locked (any free hostile, R4)?</summary>
		public static bool Locked(Map map)
		{
			return FreeHostileCount(map, false) > 0;
		}

		/// <summary>Per map: [0] the free-hostile count, [1] the tick it was read (weak: a dropped map is not kept alive).</summary>
		private static readonly System.Runtime.CompilerServices.ConditionalWeakTable<Map, int[]> hostileRead =
			new System.Runtime.CompilerServices.ConditionalWeakTable<Map, int[]>();

		/// <summary>Free hostiles on the map (R4, review answer 3): active hostile threats to the colony that the pit engine does
		/// not hold trapped and that are not prisoners. fresh: count now (the commit-time check); else the count is re-read at
		/// most every ModeCheckInterval ticks.</summary>
		public static int FreeHostileCount(Map map, bool fresh)
		{
			if (map == null)
			{
				return 0;
			}
			int now = Find.TickManager?.TicksGame ?? 0;
			int[] read = hostileRead.GetValue(map, _ => new[] { 0, int.MinValue / 2 });
			if (!fresh && now - read[1] < RM_DrawbridgeMath.ModeCheckInterval)
			{
				return read[0];
			}
			int n = 0;
			foreach (Pawn p in map.mapPawns.AllPawnsSpawned)
			{
				if (!p.HostileTo(Faction.OfPlayer))
				{
					continue;
				}
				bool threat = GenHostility.IsActiveThreatTo(p, Faction.OfPlayer);
				if (RM_DrawbridgeMath.IsFreeHostile(threat, threat && RM_SuperdeepTrap.IsTrapped(p), p.IsPrisoner))
				{
					n++;
				}
			}
			read[0] = n;
			read[1] = now;
			return n;
		}

		/// <summary>R4 for one leaf: locking cancels a pending automatic lower (back to raised); in peace a leaf that is up and
		/// not held lowers itself, the hostile check made again at the moment it commits.</summary>
		private static void Mode(Map map, SuspensionBridgeRecord r, DrawbridgeLeaf l, int now)
		{
			bool locked = FreeHostileCount(map, false) > 0;
			int[] seen = lastLocked.GetValue(map, _ => new[] { -1 });
			if (seen[0] != (locked ? 1 : 0))
			{
				seen[0] = locked ? 1 : 0;
				map.reachability?.ClearCache();   // phase 6: drawbridge gates open for nobody while locked (R4, R7)
				RM_WallReach.Bump(map);   // REACH_MAP_BUILD_WALLS_AND_DEPTH_AGREE: the gates' shut state is a reach-map input
			}
			if (l.held)
			{
				return;   // his Hold: no automatic rule raises or lowers it
			}
			if (RM_DrawbridgeMath.ShouldCancelAutoLower(locked, l.autoLowering))
			{
				l.targetRaised = true;
				l.autoLowering = false;
				return;
			}
			if (RM_DrawbridgeMath.ShouldAutoLower(locked, l.holdRaised, l.targetRaised, l.autoLowering)
				&& FreeHostileCount(map, true) == 0)
			{
				l.targetRaised = false;
				l.autoLowering = true;
			}
		}

		/// <summary>A winch house was built: it takes the leaf the one drag planned it for (DrawbridgeLeaf.plannedWinch); failing
		/// that (a drawbridge from before the one drag, or a winch landed by gravship) the leaf whose hinge anchor it stands beside
		/// (one winch per leaf).</summary>
		public static void LinkWinch(Building_DrawbridgeWinch w)
		{
			RM_MapComponent_SuspensionBridges comp = RM_MapComponent_SuspensionBridges.Of(w.Map);
			if (comp == null)
			{
				return;
			}
			// DRAWBRIDGE_WINCH_DIAGNOSE_UNLINKED_REBUILT: the pick is RM_DrawbridgeMath.PickWinchLeaf, over every leaf in the
			// map's bridge order; a leaf whose record the map no longer indexes at its hinge anchor (torn down, shadowed by a
			// rebuild on the same squares) is never current, so a rebuilt drawbridge's winch takes the rebuilt leaf
			List<DrawbridgeLeaf> leaves = new List<DrawbridgeLeaf>();
			List<RM_DrawbridgeMath.WinchCandidate> cands = new List<RM_DrawbridgeMath.WinchCandidate>();
			foreach (SuspensionBridgeRecord r in comp.Bridges)
			{
				if (!r.IsDrawbridge)
				{
					continue;
				}
				foreach (DrawbridgeLeaf l in r.leaves)
				{
					int hinge = HingeIndex(l);
					bool beside = false, current = false;
					for (int lane = 0; lane < r.width; lane++)
					{
						IntVec3 h = r.Cell(lane, hinge);
						beside |= w.Position.AdjacentToCardinal(h);
						current |= comp.RecordAt(h) == r;
					}
					leaves.Add(l);
					cands.Add(new RM_DrawbridgeMath.WinchCandidate
					{
						Planned = l.plannedWinch == w.Position,
						Beside = beside,
						Current = current,
						HasLiveWinch = l.winch != null && l.winch.Spawned,
						OtherMaterial = w.Tier != r.tier,
					});
				}
			}
			int pick = RM_DrawbridgeMath.PickWinchLeaf(cands);
			if (pick >= 0)
			{
				leaves[pick].winch = w;
			}
		}

		/// <summary>Phase 6 (R7): the leaf a gate stands at. A gate on a leaf's own gate square (one bank square behind its hinge
		/// anchor, where the drag plans it) reads that leaf before any leaf whose hinge anchor it merely stands beside, so a gate
		/// between two parallel drawbridges reads its own (RM_DrawbridgePackageMath.PickGateLeaf); a gate built off the gate
		/// square keeps the old adjacency link.</summary>
		public static bool LeafOfGate(Building gate, out SuspensionBridgeRecord rec, out DrawbridgeLeaf leaf)
		{
			rec = null;
			leaf = null;
			RM_MapComponent_SuspensionBridges comp = gate?.Map == null ? null : RM_MapComponent_SuspensionBridges.Of(gate.Map);
			if (comp == null)
			{
				return false;
			}
			List<RM_DrawbridgePackageMath.GateCandidate> cands = new List<RM_DrawbridgePackageMath.GateCandidate>();
			List<SuspensionBridgeRecord> recs = new List<SuspensionBridgeRecord>();
			List<DrawbridgeLeaf> leaves = new List<DrawbridgeLeaf>();
			foreach (SuspensionBridgeRecord r in comp.Bridges)
			{
				if (!r.IsDrawbridge)
				{
					continue;
				}
				IntVec3 d = gate.Position - r.origin, f = r.dir.FacingCell, s = r.Side;
				int along = d.x * f.x + d.z * f.z, across = d.x * s.x + d.z * s.z;
				foreach (DrawbridgeLeaf l in r.leaves)
				{
					cands.Add(RM_DrawbridgePackageMath.GateCandidateAt(l.Span, r.width, across, along));
					recs.Add(r);
					leaves.Add(l);
				}
			}
			int pick = RM_DrawbridgePackageMath.PickGateLeaf(cands);
			if (pick < 0)
			{
				return false;
			}
			rec = recs[pick];
			leaf = leaves[pick];
			return true;
		}

		/// <summary>The leaf (and its bridge) a winch house works, or false.</summary>
		public static bool LeafOfWinch(Building_DrawbridgeWinch w, out SuspensionBridgeRecord rec, out DrawbridgeLeaf leaf)
		{
			rec = null;
			leaf = null;
			RM_MapComponent_SuspensionBridges comp = w?.Map == null ? null : RM_MapComponent_SuspensionBridges.Of(w.Map);
			if (comp == null)
			{
				return false;
			}
			foreach (SuspensionBridgeRecord r in comp.Bridges)
			{
				if (r.IsDrawbridge)
				{
					foreach (DrawbridgeLeaf l in r.leaves)
					{
						if (l.winch == w)
						{
							rec = r;
							leaf = l;
							return true;
						}
					}
				}
			}
			return false;
		}

		/// <summary>Owner follow-up (2026-10-20): a destroyed winch house crashes its leaf down, and anything under it is hit.
		/// Called on ANY despawn of the winch (RM_DrawbridgeMath.WinchDepartureCrashes); a bridge torn loose at the same gravship
		/// launch has already fallen and is only unlinked. Steel losing only its power still freezes (Tick).</summary>
		public static void Notify_WinchLost(Map map, Building_DrawbridgeWinch w)
		{
			RM_MapComponent_SuspensionBridges comp = RM_MapComponent_SuspensionBridges.Of(map);
			if (comp == null)
			{
				return;
			}
			foreach (SuspensionBridgeRecord r in comp.Bridges)
			{
				if (!r.IsDrawbridge)
				{
					continue;
				}
				foreach (DrawbridgeLeaf l in r.leaves)
				{
					if (l.winch != w)
					{
						continue;
					}
					l.winch = null;
					bool tornLoose = GravshipUtility.generatingGravship && RM_Patch_GravshipLaunch_Bridges.TornLoose.Contains(r);
					if (RM_DrawbridgeMath.WinchDepartureCrashes(l.progress, tornLoose))
					{
						Crash(map, r, l);
					}
				}
			}
		}

		public static int CrashCount;
		public static int CrashHits;

		/// <summary>The leaf slams down to lowered at once: everyone on its squares (down in the hole under it; nobody rides a
		/// raised leaf) is hit like a falling bridge square. The deck is not destroyed; it is ground again.</summary>
		public static void Crash(Map map, SuspensionBridgeRecord r, DrawbridgeLeaf l)
		{
			List<Pawn> hit = new List<Pawn>();
			for (int lane = 0; lane < r.width; lane++)
			{
				for (int i = l.first; i <= l.last; i++)
				{
					foreach (Thing t in r.Cell(lane, i).GetThingList(map))
					{
						if (t is Pawn p && !p.Dead && !p.Flying)
						{
							hit.Add(p);
						}
					}
				}
			}
			l.progress = 0;
			l.targetRaised = false;
			l.tipCommitted = false;
			l.autoLowering = false;
			l.holdRaised = false;
			Apply(map, r, l);
			foreach (Pawn p in hit)
			{
				if (!p.Spawned || p.Dead)
				{
					continue;
				}
				var dinfo = new DamageInfo(DamageDefOf.Crush, Rand.RangeInclusive(RM_SuspensionMath.CrushDamageMin, RM_SuspensionMath.CrushDamageMax),
					0f, -1f, null, null, null, DamageInfo.SourceCategory.Collapse);
				dinfo.SetBodyRegion(BodyPartHeight.Top, BodyPartDepth.Outside);
				p.TakeDamage(dinfo);
				CrashHits++;
			}
			CrashCount++;
			Messages.Message("A drawbridge lost its winch house and crashed down" + (hit.Count > 0 ? " on " + hit.Count + "." : "."),
				new TargetInfo(r.Cell(0, l.first), map), MessageTypeDefOf.NegativeEvent);
		}

		/// <summary>The readout lines for one leaf (R11): where it is, whether it moves by itself or needs a worker (his power
		/// rule), what it is doing and who does it, and the lock.</summary>
		public static string InspectLine(Map map, SuspensionBridgeRecord r, DrawbridgeLeaf l)
		{
			int full = FullTicks(r, l);
			int n = FreeHostileCount(map, false);
			string s = "Drawbridge leaf: " + RM_DrawbridgeMath.StateLine(l.progress, l.targetRaised, full, l.held);
			if (l.held)
			{
				s += "\nHeld: nothing raises or lowers it until Hold is turned off";
			}
			s += "\n" + RM_DrawbridgeMath.PowerLine(HasWinch(l), AnyWinchPowered(r));
			string order = OrderStatusLine(map, r, l);
			if (order != null)
			{
				s += "\n" + order;
			}
			return s + "\n" + RM_DrawbridgeMath.LockLine(n > 0, n, l.holdRaised);
		}

		/// <summary>The colonist who has this leaf's work job now, or null; atWinch: they have arrived.</summary>
		public static Pawn WorkerOf(Map map, SuspensionBridgeRecord r, DrawbridgeLeaf l, out bool atWinch)
		{
			atWinch = false;
			int index = r.leaves.IndexOf(l);
			Building_SuspensionAnchor far = WorkGiver_Drawbridge.FarAnchor(map, r, l);
			foreach (Pawn p in map.mapPawns.FreeColonistsSpawned)
			{
				Job j = p.CurJob;
				if (j == null || j.def != RM_DrawbridgeDefOf.RM_WorkDrawbridge)
				{
					continue;
				}
				Thing t = j.targetA.Thing;
				if (t != null && (t == l.winch || (t == far && j.count == index)))
				{
					atWinch = p.Position.AdjacentTo8WayOrInside(t);   // where they stand, not whether the pather still counts a move
					return p;
				}
			}
			return null;
		}

		/// <summary>DRAWBRIDGE_BUTTON_FIX_CLICK_SEEMS_DEAD: the travel and who works it (RM_DrawbridgeMath.OrderStatus); null when the
		/// leaf is at rest.</summary>
		public static string OrderStatusLine(Map map, SuspensionBridgeRecord r, DrawbridgeLeaf l)
		{
			if (!RM_DrawbridgeSettings.drawbridgesEnabled)
			{
				return null;
			}
			int full = FullTicks(r, l);
			if (RM_DrawbridgeMath.AtTarget(l.progress, l.targetRaised, full))
			{
				return null;
			}
			Pawn worker = WorkerOf(map, r, l, out bool at);
			bool any = worker != null;
			if (!any)
			{
				foreach (Pawn p in map.mapPawns.FreeColonistsSpawned)
				{
					if (!p.Downed && p.workSettings != null && p.workSettings.WorkIsActive(WorkTypeDefOf_Drawbridge.BasicWorker))
					{
						any = true;
						break;
					}
				}
			}
			return RM_DrawbridgeMath.OrderStatus(l.held, l.targetRaised, l.progress, full, HasWinch(l), AnyWinchPowered(r), worker?.LabelShortCap, at, any);
		}

		/// <summary>The one button's action: the order, and an answer at once (the click seemed dead: the order waited unseen for a
		/// colonist 50 squares away).</summary>
		public static void OrderByClick(Map map, SuspensionBridgeRecord r, DrawbridgeLeaf l)
		{
			Order(map, r, l, RM_DrawbridgeMath.OneOrderRaises(l.targetRaised));
			string line = OrderStatusLine(map, r, l);
			if (line != null)
			{
				TargetInfo at = HasWinch(l) ? new TargetInfo(l.winch) : new TargetInfo(r.Cell(0, l.first), map);
				Messages.Message(line + ".", at, MessageTypeDefOf.TaskCompletion, false);
			}
		}

		/// <summary>The player's controls for one leaf, the same on its deck, its frame and its winch house (his walk of 2026-12-12):
		/// one order, Raise when the leaf is lowered (or lowering) and Lower when it is raised (or raising), so a second click
		/// turns a moving leaf back; the winch house's placement when it has none; and Hold, which freezes it where it is.</summary>
		public static IEnumerable<Gizmo> Gizmos(Map map, SuspensionBridgeRecord r, DrawbridgeLeaf l)
		{
			if (map == null || r == null || l == null)
			{
				yield break;
			}
			bool raise = RM_DrawbridgeMath.OneOrderRaises(l.targetRaised);
			bool moving = !RM_DrawbridgeMath.AtTarget(l.progress, l.targetRaised, FullTicks(r, l));
			string status = OrderStatusLine(map, r, l);
			Command_Action order = new Command_Action
			{
				defaultLabel = RM_DrawbridgeMath.OrderLabel(raise),
				defaultDesc = (raise ? "Raise the drawbridge. Anyone on it is tipped onto the hinge bank; whoever finds no room falls into the pit. "
						+ "Raised in peacetime, it stays up; raised while hostiles are about, it lowers itself for your people once they are gone."
						: "Lower the drawbridge.")
					+ (moving ? " It turns back at once from where it is." : "")
					+ "\n\nIf any of its winches has power it moves by itself; if none has, a colonist works the winch (lowering only from the winch's bank)."
					+ (status == null ? "" : "\n\n" + status + "."),
				icon = raise ? RM_DrawbridgeArt.Icon("RM_DrawbridgeRaise", TexCommand.ForbidOff) : RM_DrawbridgeArt.Icon("RM_DrawbridgeLower", TexCommand.ForbidOn),
				action = () => OrderByClick(map, r, l),
			};
			string refused = RM_DrawbridgeMath.OrderRefusal(RM_DrawbridgeSettings.drawbridgesEnabled, l.held, HasWinch(l));
			if (refused != null)
			{
				order.Disable(refused);
			}
			yield return order;
			// DRAWBRIDGE_BUILD_ONE_DRAG_DOES_IT_ALL: the winch house has no Architect button; a leaf without one offers it here
			Command_Action place = RM_DrawbridgePackage.WinchGizmo(map, r, l);
			if (place != null)
			{
				yield return place;
			}
			yield return new Command_Toggle
			{
				defaultLabel = "Hold",
				defaultDesc = "Freeze the drawbridge where it is, raised, lowered or part way. While Hold is on nobody and nothing raises or "
					+ "lowers it: no order, no colonist, and it does not lower itself in peacetime. Turn Hold off to free it.",
				icon = RM_DrawbridgeArt.Icon("RM_DrawbridgeHoldRaised", TexCommand.HoldOpen),
				isActive = () => l.held,
				toggleAction = () => l.held = !l.held,
			};
		}

		// ── Phase 5: lines on a leaf (review answer 6) ───────────────────────────────────────────

		/// <summary>Is any of these cells a raised drawbridge leaf square? A flexible line (hose, HoseEnds.Read; power cord,
		/// Building_RM_PowerCord.TransmitsPowerNow) lying over one is disconnected while it is up.</summary>
		public static bool LineCutAt(Map map, IEnumerable<IntVec3> cells)
		{
			if (map == null || cells == null || !AnyRaised(map))
			{
				return false;
			}
			foreach (IntVec3 c in cells)
			{
				Building_SuspensionDeck d = RM_MapComponent_SuspensionBridges.StructuralDeckAt(map, c);
				if (d != null && d.Raised)
				{
					return true;
				}
			}
			return false;
		}

		/// <summary>Any leaf on the map off its seat (the cheap gate before a per-cell read).</summary>
		public static bool AnyRaised(Map map)
		{
			RM_MapComponent_SuspensionBridges comp = RM_MapComponent_SuspensionBridges.Of(map);
			if (comp == null)
			{
				return false;
			}
			foreach (SuspensionBridgeRecord r in comp.Bridges)
			{
				if (r.IsDrawbridge)
				{
					foreach (DrawbridgeLeaf l in r.leaves)
					{
						if (l.progress > 0)
						{
							return true;
						}
					}
				}
			}
			return false;
		}

		/// <summary>How many leaves on the map are off their seat (RM_HoseLinks' slot cache folds it: a leaf that arrives already
		/// raised toggles nothing, yet can cut a hose; HOSE_INVALIDATION_REWIRE_EVENT_DRIVEN).</summary>
		public static int RaisedLeafCount(Map map)
		{
			RM_MapComponent_SuspensionBridges comp = RM_MapComponent_SuspensionBridges.Of(map);
			int n = 0;
			if (comp == null)
			{
				return 0;
			}
			foreach (SuspensionBridgeRecord r in comp.Bridges)
			{
				if (r.IsDrawbridge)
				{
					foreach (DrawbridgeLeaf l in r.leaves)
					{
						if (l.progress > 0)
						{
							n++;
						}
					}
				}
			}
			return n;
		}

		/// <summary>A laid hose whose walked trail (or, for a planned hose with no trail, the straight line from reel to end)
		/// crosses a raised leaf square.</summary>
		public static bool HoseCut(Hose.CompHoseReel r)
		{
			Map map = r?.parent?.Map;
			if (map == null || !r.laid || !AnyRaised(map))
			{
				return false;
			}
			if (r.trail != null && r.trail.Count > 0)
			{
				return LineCutAt(map, r.trail);
			}
			return LineCutAt(map, GenSight.PointsOnLineOfSight(r.parent.Position, r.far));
		}

		/// <summary>The gizmos a selected deck square shows: its leaf's controls, then the dev tool.</summary>
		public static IEnumerable<Gizmo> DeckGizmos(Map map, SuspensionBridgeRecord r, IntVec3 at)
		{
			if (r != null && r.IsDrawbridge && r.TryIndexOf(at, out _, out int i) && LeafOf(r, i) is DrawbridgeLeaf l)
			{
				foreach (Gizmo g in Gizmos(map, r, l))
				{
					yield return g;
				}
			}
			foreach (Gizmo g in DevGizmos(map, r))
			{
				yield return g;
			}
		}

		/// <summary>The gizmos a selected anchor (the frame on the hinge bank, the pegs' anchor on the far bank) shows: the controls
		/// of the leaf nearest it (his walk of 2026-12-12: "a single order clickable anywhere on the bridge").</summary>
		public static IEnumerable<Gizmo> AnchorGizmos(Map map, SuspensionBridgeRecord r, IntVec3 at)
		{
			if (r == null || !r.IsDrawbridge || r.leaves == null || !r.TryIndexOf(at, out _, out int i))
			{
				yield break;
			}
			DrawbridgeLeaf near = null;
			int best = int.MaxValue;
			foreach (DrawbridgeLeaf l in r.leaves)
			{
				int d = i < l.first ? l.first - i : i > l.last ? i - l.last : 0;
				if (d < best)
				{
					best = d;
					near = l;
				}
			}
			if (near == null)
			{
				yield break;
			}
			foreach (Gizmo g in Gizmos(map, r, near))
			{
				yield return g;
			}
		}

		/// <summary>God mode: make a plain bridge a drawbridge. (His walk of 2026-12-12: "DEV: raise leaf 1" set a target no drive
		/// moved without power or a colonist, so it did nothing; it is gone, the one order moves the leaf.)</summary>
		public static IEnumerable<Gizmo> DevGizmos(Map map, SuspensionBridgeRecord r)
		{
			if (!DebugSettings.godMode || map == null || r == null || r.IsDrawbridge || !CanBeDrawbridge(r, out _))
			{
				yield break;
			}
			yield return new Command_Action
			{
				defaultLabel = "DEV: make drawbridge",
				action = () =>
				{
					if (!MakeDrawbridge(r, true, out string why))
					{
						Messages.Message("Not a drawbridge: " + why, MessageTypeDefOf.RejectInput, false);
					}
				},
			};
		}
	}
}
