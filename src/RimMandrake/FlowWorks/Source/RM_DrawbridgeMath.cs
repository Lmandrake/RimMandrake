using System.Collections.Generic;

namespace RimMandrake.FlowWorks
{
	/// <summary>One leaf of a drawbridge: deck indices first..last (inclusive) along its bridge record, hinged at one end.
	/// HingeAtFirst: the hinge (and the winch house) is on the bank beside `first`; otherwise beside `last`.</summary>
	public struct LeafSpan
	{
		public int First;
		public int Last;
		public bool HingeAtFirst;

		public LeafSpan(int first, int last, bool hingeAtFirst)
		{
			First = first;
			Last = last;
			HingeAtFirst = hingeAtFirst;
		}

		public int Length => Last - First + 1;

		/// <summary>Squares from the hinge: 0 is the square beside the hinge bank, Length-1 the leaf's tip.</summary>
		public int FromHinge(int index)
		{
			return HingeAtFirst ? index - First : Last - index;
		}

		public bool Contains(int index)
		{
			return index >= First && index <= Last;
		}
	}

	/// <summary>
	/// DRAWBRIDGE_BUILD_MOAT_WITH_MANNERS (design/RimMandrake/flowworks_drawbridge_design_2026-10-20.md §Ruled design, phase 1
	/// "core"): the Verse-free rules of a drawbridge leaf. A drawbridge is a timber or steel suspension bridge whose deck is cut
	/// into LEAVES (R1): one leaf no longer than its material allows (Mod Settings, defaults timber 4, steel 8), hinged on the
	/// colony's bank. A longer deck is not a drawbridge (his rulings of 2026-11-03: no double drawbridges, no winch on the
	/// enemy side); a two-leaf bridge from an older save keeps its two leaves.
	///
	/// A leaf's movement is a progress count in ticks, 0 = lowered, FullTicks = raised. A leaf is rigid: off its seat
	/// (any progress) none of its squares is ground (RaisedSquares); its riders tip to the hinge bank first. Raising is a reversible
	/// state change and never a collapse (R3). Numbers are the design's proposals, never measurements.
	/// Compiled into the FlowWorks SelfTest (DrawbridgeChecks).
	/// </summary>
	public static class RM_DrawbridgeMath
	{
		/// <summary>The save record's format version (R9: versioned).</summary>
		public const int LeafRecordVersion = 1;

		/// <summary>Worked by hand at an unpowered winch: about 4 s per square (R2 proposal).</summary>
		public const int HandTicksPerSquare = 240;

		/// <summary>Driven by a powered winch: about 2 s for the whole leaf (R2 proposal).</summary>
		public const int PoweredTicksPerLeaf = 120;

		/// <summary>Only timber and steel are drawbridges (owner answer 8).</summary>
		public static bool IsDrawbridgeTier(SuspensionTier t)
		{
			return t == SuspensionTier.Timber || t == SuspensionTier.Steel;
		}

		/// <summary>The steel material: it draws cable (timber draws rope) and keeps the steel leaf's travel scale (FullTicks).
		/// Whether a leaf moves by itself is never the material's: it is the winches' power (his walk 2026-12-12, MovesByItself).</summary>
		public static bool IsSteel(SuspensionTier t)
		{
			return t == SuspensionTier.Steel;
		}

		/// <summary>Default longest leaf, by material (answer 7, proposal: timber 4, steel 8); 0 = not a drawbridge material.</summary>
		public static int DefaultMaxLeaf(SuspensionTier t)
		{
			switch (t)
			{
				case SuspensionTier.Timber: return 4;
				case SuspensionTier.Steel: return 8;
				default: return 0;
			}
		}

		/// <summary>The deck squares first..last as one leaf hinged on `colonyBankAtFirst`'s bank; null when the span is longer
		/// than one leaf, or the material is not a drawbridge material. RIMMANDRAKE_PRUNE_FLOWWORKS_DRAWBRIDGE_TO_HIS_NOV_THIRD_RULINGS
		/// (his rulings of 2026-11-03: "Remove double drawbridges: SplitLeaves goes to one leaf, spans over the max leaf are not
		/// drawbridges, ordinary bridges still allowed"; the winch and hinge stay on the friendly bank). A two-leaf bridge put a
		/// winch on the far bank. A list, so a two-leaf bridge in an older save still loads and works as it was built.</summary>
		public static List<LeafSpan> SplitLeaves(int first, int last, int maxLeaf, bool colonyBankAtFirst)
		{
			int n = last - first + 1;
			if (n < 1 || maxLeaf < 1 || n > maxLeaf)
			{
				return null;
			}
			return new List<LeafSpan> { new LeafSpan(first, last, colonyBankAtFirst) };
		}

		/// <summary>Lanes one winch lifts at its plain speed; each lane past this adds its share (WinchLoad).</summary>
		public const int WinchLanesAtPlainSpeed = 3;

		/// <summary>DRAWBRIDGE_WIDEN_FOUR_LANES_TO_MATCH (delegated: balance): the winch was sized for the old 1-to-3 widths, so
		/// up to 3 lanes it lifts at its plain speed and a wider leaf is heavier in proportion (4 lanes: 4/3 the time).</summary>
		public static float WinchLoad(int width)
		{
			return width <= WinchLanesAtPlainSpeed ? 1f : (float)width / WinchLanesAtPlainSpeed;
		}

		/// <summary>The leaf's travel scale: progress runs 0 (lowered) to this (raised). It keeps the material's old travel time
		/// in ticks (steel 2 s per leaf, timber 4 s per square), so a leaf saved part-way or raised before his walk of 2026-12-12
		/// loads at the same share of its travel. How fast the leaf now moves is TravelTicks (power or hands), never this.</summary>
		public static int FullTicks(SuspensionTier t, int length, int width, float speedMultiplier)
		{
			if (length < 1)
			{
				length = 1;
			}
			float m = speedMultiplier <= 0.01f ? 0.01f : speedMultiplier;
			int raw = IsSteel(t) ? PoweredTicksPerLeaf : HandTicksPerSquare * length;
			int ticks = (int)(raw * WinchLoad(width) / m + 0.5f);
			return ticks < length ? length : ticks;
		}

		/// <summary>Ticks a whole raise (or lower) takes now: a powered winch drives the leaf in about 2 s; worked by hand at an
		/// unpowered winch it takes about 4 s per square. The same for every material (his rule, 2026-12-12).</summary>
		public static int TravelTicks(bool byPower, int length, int width, float speedMultiplier)
		{
			if (length < 1)
			{
				length = 1;
			}
			float m = speedMultiplier <= 0.01f ? 0.01f : speedMultiplier;
			int raw = byPower ? PoweredTicksPerLeaf : HandTicksPerSquare * length;
			int ticks = (int)(raw * WinchLoad(width) / m + 0.5f);
			return ticks < 1 ? 1 : ticks;
		}

		/// <summary>The progress one drive step of `stepTicks` ticks adds, the `interval`-th step since tick 0, so a leaf whose
		/// travel scale (fullTicks) differs from its travel time crosses its whole scale in exactly travelTicks on average with
		/// integer progress: the share is the difference of two floors (stateless, no saved remainder).</summary>
		public static int StepUnits(int fullTicks, int travelTicks, int stepTicks, long interval)
		{
			if (fullTicks < 1 || travelTicks < 1 || stepTicks < 1 || interval < 0)
			{
				return 0;
			}
			long a = interval * stepTicks * fullTicks / travelTicks, b = (interval + 1) * stepTicks * fullTicks / travelTicks;
			return (int)(b - a);
		}

		/// <summary>How many squares are no longer ground at this progress. A leaf is one rigid plank on its hinge: the moment
		/// it leaves its seat (any progress at all) it is a tilting slope that nobody stands on, so EVERY square of it stops being
		/// ground at once, and it is ground again only when fully lowered. (Phase 2: this replaces phase 1's tip-first count,
		/// which left the hinge squares walkable on a tilted leaf and could not honour "tips towards hinged side".)</summary>
		public static int RaisedSquares(int progress, int fullTicks, int length)
		{
			return progress <= 0 || length < 1 ? 0 : length;
		}

		/// <summary>Is this deck index raised (not ground) at this progress?</summary>
		public static bool IsRaised(LeafSpan leaf, int index, int progress, int fullTicks)
		{
			return leaf.Contains(index) && RaisedSquares(progress, fullTicks, leaf.Length) > 0;
		}

		// ── Phase 2: the tip rule (R3) ──────────────────────────────────────────────────────────────

		/// <summary>How far (cardinal steps from the hinge bank's anchor squares) a tipped rider can land (proposal). Beyond it
		/// there is no legal bank square and the rider falls.</summary>
		public const int TipReach = 3;

		/// <summary>One pawn riding the leaf: its distance from the hinge (squares) and its cell index (the tie-break).</summary>
		public struct Rider
		{
			public int Id;
			public int FromHinge;
			public int CellIndex;

			public Rider(int id, int fromHinge, int cellIndex)
			{
				Id = id;
				FromHinge = fromHinge;
				CellIndex = cellIndex;
			}
		}

		/// <summary>R3 order: nearest the hinge first, ties by cell index, then id (fully deterministic).</summary>
		public static List<Rider> TipOrder(IEnumerable<Rider> riders)
		{
			List<Rider> l = new List<Rider>(riders);
			l.Sort((a, b) => a.FromHinge != b.FromHinge ? a.FromHinge.CompareTo(b.FromHinge)
				: a.CellIndex != b.CellIndex ? a.CellIndex.CompareTo(b.CellIndex) : a.Id.CompareTo(b.Id));
			return l;
		}

		/// <summary>The legal landing squares on the hinge bank, nearest first: a breadth-first walk from the anchor squares
		/// through passable squares (never through a wall or a closed gate: `passable` says), at most `reach` steps, keeping the
		/// squares that are `free` (standable, no pawn). Ties within one step keep the walk's order (starts first, then the
		/// neighbour order given).</summary>
		public static List<int> BankLandings(IList<int> starts, System.Func<int, IEnumerable<int>> neighbours, System.Func<int, bool> passable,
			System.Func<int, bool> free, int reach)
		{
			List<int> landings = new List<int>();
			HashSet<int> seen = new HashSet<int>();
			List<int> frontier = new List<int>();
			foreach (int s in starts)
			{
				if (seen.Add(s) && passable(s))
				{
					frontier.Add(s);
				}
			}
			for (int step = 0; step <= reach && frontier.Count > 0; step++)
			{
				List<int> next = new List<int>();
				foreach (int c in frontier)
				{
					if (free(c))
					{
						landings.Add(c);
					}
					if (step == reach)
					{
						continue;
					}
					foreach (int n in neighbours(c))
					{
						if (seen.Add(n) && passable(n))
						{
							next.Add(n);
						}
					}
				}
				frontier = next;
			}
			return landings;
		}

		/// <summary>Assign landings to riders in tip order: the k-th rider takes the k-th landing; riders past the last landing
		/// are the overflow and fall (review answer 1). Returns rider id → landing cell, or -1 for a faller.</summary>
		public static Dictionary<int, int> AssignTips(IEnumerable<Rider> riders, IList<int> landings)
		{
			Dictionary<int, int> to = new Dictionary<int, int>();
			int k = 0;
			foreach (Rider r in TipOrder(riders))
			{
				to[r.Id] = k < landings.Count ? landings[k] : -1;
				k++;
			}
			return to;
		}

		/// <summary>One drive step toward the target. Returns the new progress (clamped to 0..fullTicks).</summary>
		public static int Step(int progress, bool targetRaised, int fullTicks, int ticks)
		{
			int p = progress + (targetRaised ? ticks : -ticks);
			return p < 0 ? 0 : p > fullTicks ? fullTicks : p;
		}

		public static bool AtTarget(int progress, bool targetRaised, int fullTicks)
		{
			return targetRaised ? progress >= fullTicks : progress <= 0;
		}

		// ── Phase 3: control (R2, R4, owner follow-ups 2026-10-20) ─────────────────────────────────

		/// <summary>The saved order field of a leaf from before his walk of 2026-12-12 (DrawbridgeLeaf.pendingOrder): a load turns a
		/// waiting order into the leaf's target (MigrateOrder). Nothing sets it any more.</summary>
		public const int OrderNone = 0;
		public const int OrderRaise = 1;
		public const int OrderLower = 2;

		/// <summary>A leaf saved with an order still waiting for its colonist: the order becomes the target (the one order sets the
		/// target at once since 2026-12-12; the drive and the worker follow the target).</summary>
		public static bool MigrateOrder(int pendingOrder, bool targetRaised)
		{
			return pendingOrder == OrderRaise || (pendingOrder != OrderLower && targetRaised);
		}

		/// <summary>ISLAND_RAIDERS_NEVER_CROSS_LOWERED_LEAF: how long (ticks) after a raider is sent at a winch his own hits
		/// spare that winch's bridge: the attack job's expiry (600) plus a grenade's flight.</summary>
		public const int WinchAttackSpareTicks = 720;

		/// <summary>A raider sent at a winch (JobGiver_RM_DrawbridgeWinch) wants the leaf DOWN to cross it. His blast at the
		/// winch always reaches the hinge anchor beside it and often a deck; one lost square collapses the span and maroons
		/// him. So for the window his damage spares the anchors and decks of that same bridge (stampRecord -1: no attack).</summary>
		public static bool WinchAttackSpares(int stampRecord, int stampTick, int record, int now)
		{
			return stampRecord >= 0 && stampRecord == record && now >= stampTick && now - stampTick <= WinchAttackSpareTicks;
		}

		/// <summary>How often (ticks) the map's free-hostile count is re-read for peace/locked mode.</summary>
		public const int ModeCheckInterval = 60;

		/// <summary>The wall-ladder rule (answer 3): a leaf raises from either bank and lowers only from its winch (control) bank.</summary>
		public static bool MayWorkFrom(bool onControlBank, bool raise)
		{
			return raise || onControlBank;
		}

		/// <summary>His rule (walk of 2026-12-12): "If ANY of the winches are powered, the bridge can open/close itself on command
		/// without a worker. If it has no power, then clicking it creates a worker job to do so." Any material.</summary>
		public static bool MovesByItself(bool hasWinch, bool anyWinchPowered)
		{
			return hasWinch && anyWinchPowered;
		}

		/// <summary>Whether the drive moves the leaf this step: never while it is held (his Hold freezes it where it is) or with no
		/// winch house; by itself when a winch has power; else only while a colonist works the winch.</summary>
		public static bool DriveMoves(bool held, bool hasWinch, bool anyWinchPowered, bool worked)
		{
			return !held && hasWinch && (anyWinchPowered || worked);
		}

		/// <summary>Whether the leaf wants a colonist at its winch: it is short of its target, not held, and no winch has power.</summary>
		public static bool NeedsWorker(bool held, bool hasWinch, bool anyWinchPowered, bool atTarget)
		{
			return !held && hasWinch && !anyWinchPowered && !atTarget;
		}

		/// <summary>The one order (his walk of 2026-12-12: "a single order clickable anywhere on the bridge: Raise (if lowered) or
		/// Lower (if raised)"; "If the bridge is in the process of raising or lowering, clicking the Raise/Lower button again
		/// reverses the motion"): it always sends the leaf the other way from its target. Lowered or lowering: Raise; raised or
		/// raising: Lower. True = Raise.</summary>
		public static bool OneOrderRaises(bool targetRaised)
		{
			return !targetRaised;
		}

		public static string OrderLabel(bool raise)
		{
			return raise ? "Raise" : "Lower";
		}

		public const string HeldReason = "Held";

		/// <summary>Why the one order cannot be given now, or null: held (his Hold: nobody raises or lowers it), drawbridges off,
		/// no winch house to work it.</summary>
		public static string OrderRefusal(bool enabled, bool held, bool hasWinch)
		{
			if (!enabled)
			{
				return "Drawbridges are disabled.";
			}
			if (held)
			{
				return HeldReason;
			}
			return hasWinch ? null : "No winch house: build one beside the hinge anchor.";
		}

		/// <summary>The inspect line of the power rule (the brief's words): which way the leaf will move.</summary>
		public static string PowerLine(bool hasWinch, bool anyWinchPowered)
		{
			if (!hasWinch)
			{
				return "No winch house: build one beside the hinge anchor";
			}
			return anyWinchPowered ? "Moves by itself: a winch has power" : "Needs a worker at the winch: no winch has power";
		}

		/// <summary>R4 + review answer 3: only a FREE hostile locks a drawbridge: an active hostile threat that is neither held by
		/// the pit engine (trapped) nor a prisoner/captive.</summary>
		public static bool IsFreeHostile(bool hostileActiveThreat, bool trappedInPit, bool prisonerOrCaptive)
		{
			return hostileActiveThreat && !trappedInPit && !prisonerOrCaptive;
		}

		/// <summary>Peace mode (no free hostile): a leaf that is up (or going up) and not held raised lowers itself for the
		/// colony; locked mode never starts one.</summary>
		public static bool ShouldAutoLower(bool locked, bool holdRaised, int progress, bool targetRaised, bool autoLowering)
		{
			return !locked && !holdRaised && !autoLowering && (progress > 0 || targetRaised);
		}

		/// <summary>Locking cancels a pending automatic lower (R4: the switch is atomic); the leaf goes back to raised.</summary>
		public static bool ShouldCancelAutoLower(bool locked, bool autoLowering)
		{
			return locked && autoLowering;
		}

		/// <summary>A raise ordered in peace is a deliberate one and holds the leaf up; a raise ordered while locked comes down
		/// again (peace mode) once the threat is gone; a lower order always clears the hold.</summary>
		public static bool HoldAfterOrder(bool raise, bool locked, bool holdBefore)
		{
			return raise ? (!locked || holdBefore) : false;
		}

		/// <summary>Owner follow-up (2026-10-20): a destroyed winch house crashes its leaf down. True when the crash hits
		/// anything (the leaf was off its seat); a lowered leaf has nothing to crash.</summary>
		public static bool WinchLossCrashes(int progress)
		{
			return progress > 0;
		}

		/// <summary>A winch house left the map any way at all (destroyed, deconstructed, flown off on a gravship, despawned by anything else) while
		/// its leaf stayed: that is a lost winch, and the leaf crashes per WinchLossCrashes. The one exception is a winch whose
		/// bridge was itself torn loose at that same launch (RM_Patch_GravshipLaunch_Bridges): its span already fell, so there
		/// is no leaf left to crash; the link is only cleared. Deconstructing counts as losing it (the ruled general rule; a
		/// lower-then-release on deconstruct is unruled, put to the owner).</summary>
		public static bool WinchDepartureCrashes(int progress, bool bridgeTornLooseAtLaunch)
		{
			return !bridgeTornLooseAtLaunch && WinchLossCrashes(progress);
		}

		/// <summary>One leaf a newly built winch house might take (RM_Drawbridges.LinkWinch), in the map's bridge order.
		/// Planned: the one drag planned this leaf's winch on the winch's square. Beside: the winch stands cardinally beside one of
		/// the leaf's hinge anchors. Current: the leaf's record is the one the map indexes its hinge anchor to (a record torn down
		/// and not yet pruned, shadowed by a rebuild on the same squares, is not current). HasLiveWinch: it already hangs on a
		/// spawned winch.</summary>
		public struct WinchCandidate
		{
			public bool Planned;
			public bool Beside;
			public bool Current;
			public bool HasLiveWinch;
			/// <summary>The winch is of another material than the leaf's bridge: it never works it.</summary>
			public bool OtherMaterial;
		}

		/// <summary>DRAWBRIDGE_WINCH_DIAGNOSE_UNLINKED_REBUILT (live run6 2026-10-25): the leaf a new winch house takes, or -1.
		/// First the leaf planned for its square, else the first leaf beside it (a drawbridge from before the one drag, or a
		/// winch landed by gravship); either way only a current leaf with no live winch. A drawbridge destroyed and dragged again
		/// on the same squares inside the prune interval left its old record first in the list, with the same planned square and
		/// its winch cleared, so the old leaf took the new winch and the rebuilt one read linked=0 and never raised.</summary>
		public static int PickWinchLeaf(IList<WinchCandidate> leaves)
		{
			for (int pass = 0; pass < 2; pass++)
			{
				for (int i = 0; i < leaves.Count; i++)
				{
					WinchCandidate c = leaves[i];
					if (c.Current && !c.HasLiveWinch && !c.OtherMaterial && (pass == 0 ? c.Planned : c.Beside))
					{
						return i;
					}
				}
			}
			return -1;
		}

		/// <summary>DRAWBRIDGE_WINCH_DIAGNOSE_UNLINKED_REBUILT: a bridge record is forgotten at once when a new bridge is placed
		/// over every one of its squares (a live bridge cannot be built over, so a fully covered record is a torn-down one the
		/// 600-tick prune has not reached yet). A record sharing only some squares stays: a jetty rooted on a bridge's anchor
		/// shares that one square with a live bridge.</summary>
		public static bool ShadowedBy<T>(IEnumerable<T> oldCells, ICollection<T> newCells)
		{
			bool any = false;
			foreach (T c in oldCells)
			{
				if (!newCells.Contains(c))
				{
					return false;
				}
				any = true;
			}
			return any;
		}

		/// <summary>A tower may join a bridge's supports only when the bridge is not a drawbridge (a leaf swings from a bank,
		/// never from a tower: CanBeDrawbridge). Read at placement, at frame completion and at a rebuild.</summary>
		public static bool TowerMayJoin(bool isDrawbridge)
		{
			return !isDrawbridge;
		}

		public const string TowerOnDrawbridgeRefused = "A drawbridge cannot stand on towers: its leaves swing from the banks.";

		/// <summary>R11 lock readout.</summary>
		public static string LockLine(bool locked, int freeHostiles, bool holdRaised)
		{
			if (locked)
			{
				return "Locked: " + freeHostiles + " free hostile" + (freeHostiles == 1 ? "" : "s") + " on the map; it moves only when ordered";
			}
			return holdRaised ? "Peace: stays raised, as ordered" : "Peace: lowers itself for your people";
		}


		private static int Percent(bool raising, int progress, int fullTicks)
		{
			int pct = fullTicks < 1 ? 0 : (int)(100L * progress / fullTicks);
			return raising ? pct : 100 - pct;
		}

		/// <summary>DRAWBRIDGE_BUTTON_FIX_CLICK_SEEMS_DEAD: what the leaf is doing and who does it, from the click until it is done;
		/// null at rest. worker: the colonist with the winch job (null: none); atWinch: they stand at it.</summary>
		public static string OrderStatus(bool held, bool targetRaised, int progress, int fullTicks, bool hasWinch, bool anyWinchPowered,
			string worker, bool atWinch, bool anyoneCan)
		{
			if (AtTarget(progress, targetRaised, fullTicks))
			{
				return null;
			}
			string move = (targetRaised ? "Raising " : "Lowering ") + Percent(targetRaised, progress, fullTicks) + "%";
			if (held)
			{
				return move + ": held where it is";
			}
			if (!hasWinch)
			{
				return move + ": stopped, there is no winch house";
			}
			if (anyWinchPowered)
			{
				return move;
			}
			if (worker != null)
			{
				return move + ": " + worker + (atWinch ? " is at the winch" : " is on the way to the winch");
			}
			return move + (anyoneCan ? ": waiting for a colonist at the winch" : ": no colonist here can do basic work");
		}

		// ── Phase 4: raiders (R5) ───────────────────────────────────────────────────────────────

		/// <summary>The longest gap a raid plank spans (squares of hole between the two banks): a timber leaf's default.</summary>
		public const int RaidPlankMaxSpan = 4;

		/// <summary>Ticks a raider spends laying a plank at the lip (proposal: 3 s).</summary>
		public const int RaidPlankLayTicks = 180;

		/// <summary>Does a raid plank fit this crossing line? depths[0] and depths[last] are the two banks, every square between
		/// is hole: both banks at the same height, at least one square of hole, no more than maxSpan.</summary>
		public static bool RaidPlankFits(int[] depths, int maxSpan)
		{
			if (depths == null || depths.Length < 3)
			{
				return false;
			}
			int last = depths.Length - 1;
			if (depths[0] != depths[last] || last - 1 > maxSpan)
			{
				return false;
			}
			for (int i = 1; i < last; i++)
			{
				if (depths[i] <= depths[0])
				{
					return false;   // not a hole below the banks: no gap for a plank to span here
				}
			}
			return true;
		}

		/// <summary>How many planks a raid of this size brings, when it brings any (one per four raiders, at least one).</summary>
		public static int RaidPlankCount(int raiders)
		{
			return raiders <= 0 ? 0 : (raiders + 3) / 4;
		}

		/// <summary>R5 / GPT #13: each plank is laid in ONE transaction, counted exactly once. A carrier interrupted before the
		/// commit lays nothing and keeps the plank; a second commit of the same plank, or a commit on a line already laid, is
		/// refused. Per map, never saved (a laid plank is a bridge record; an unlaid one is an item).</summary>
		public sealed class PlankLedger
		{
			private readonly HashSet<int> committed = new HashSet<int>();
			private readonly HashSet<long> laidLines = new HashSet<long>();

			public int Laid => committed.Count;

			public static long LineKey(int lipCell, int farCell)
			{
				int a = lipCell < farCell ? lipCell : farCell, b = lipCell < farCell ? farCell : lipCell;
				return ((long)a << 32) | (uint)b;
			}

			public bool CanCommit(int plankId, long line)
			{
				return !committed.Contains(plankId) && !laidLines.Contains(line);
			}

			public bool TryCommit(int plankId, long line)
			{
				if (!CanCommit(plankId, line))
				{
					return false;
				}
				committed.Add(plankId);
				laidLines.Add(line);
				return true;
			}

			/// <summary>A laid plank was destroyed: its line may be planked again.</summary>
			public void Release(long line)
			{
				laidLines.Remove(line);
			}
		}

		/// <summary>Phase 6 (R7): may the gate leaf open (for a pawn the door's own faction rules already let through)? Never
		/// while its leaf is off its seat; while locked only when the player holds it open; in peace, yes.</summary>
		public static bool GateOpensFor(bool locked, bool leafUp, bool holdOpen)
		{
			if (leafUp)
			{
				return false;
			}
			return !locked || holdOpen;
		}

		/// <summary>R11 readout: "lowered", "raised", "raising 40%", "lowering 60%"; "(held)" while his Hold is on.</summary>
		public static string StateLine(int progress, bool targetRaised, int fullTicks, bool held)
		{
			string s;
			if (progress <= 0 && !targetRaised)
			{
				s = "lowered";
			}
			else if (progress >= fullTicks && targetRaised)
			{
				s = "raised";
			}
			else
			{
				int pct = fullTicks < 1 ? 0 : (int)(100L * progress / fullTicks);
				s = (targetRaised ? "raising " : "lowering ") + pct + "%";
			}
			return held ? s + " (held)" : s;
		}
	}

	/// <summary>
	/// DRAWBRIDGE_LOOKS_WIRE_PICTURES_IN_WINGS: the texPath candidates of every drawbridge picture, best first, for a material
	/// (Timber/Steel) and a look (Scrapper/Industrial/Modern/Futuristic; null = no looks loaded). 0.2.0 bar
	/// drawbridge_clean_shores_and_looks (owner: "All option A's shown for each 4 styles approved and preferred"; README "The
	/// steel drawbridge draws its look"), which replaces the 2026-10-22 card "Material picks win": a STEEL drawbridge's chosen
	/// look wins, its material's picture stands in where the look has none; a TIMBER drawbridge has its one timber look and no
	/// chooser, so it asks only its material's pictures. Names follow the installed art (bridge_art_redraw, 2026-10-21): material
	/// files are &lt;part&gt;_&lt;M&gt;[_&lt;view&gt;], look files &lt;part&gt;_&lt;view|state&gt;_&lt;Look&gt; (the winch keeps its material in the look
	/// name, as its drive differs). Pure: the game reads the first candidate that exists (RM_DrawbridgeArt);
	/// selftest_flowworks_drawbridge_art.py checks them on disk.
	/// </summary>
	public static class DrawbridgeArtPaths
	{
		public const string Dir = "Things/Building/FlowWorks/Drawbridge/";
		public static readonly string[] Looks = { "Scrapper", "Industrial", "Modern", "Futuristic" };
		public static readonly string[] LeafViews = { "Face", "Underside", "Edge" };
		public const string RaidPlankLaid = Dir + "RM_RaidPlank_Laid";
		public const string RaidPlankLaidEnd = Dir + "RM_RaidPlank_LaidEnd";

		public static string Material(SuspensionTier t)
		{
			return t == SuspensionTier.Steel ? "Steel" : "Timber";
		}

		/// <summary>The look a drawbridge of this material draws in, given its bridge's look: a steel drawbridge its chosen look,
		/// a timber one none (its one timber look; it offers no chooser, RM_SuspensionMath.OffersLookChoice).</summary>
		public static string LookFor(SuspensionTier t, string look)
		{
			return t == SuspensionTier.Steel ? look : null;
		}

		private static string[] LookThenMaterial(SuspensionTier t, string look, string lookPath, string materialPath)
		{
			look = LookFor(t, look);
			return look == null ? new[] { materialPath } : new[] { lookPath, materialPath };
		}

		/// <summary>The raised leaf, one view (Face, Underside, Edge); a single picture.</summary>
		public static string[] LeafUp(SuspensionTier t, string look, string view)
		{
			return LookThenMaterial(t, look, Dir + "RM_DrawbridgeLeafUp_" + view + "_" + look, Dir + "RM_DrawbridgeLeafUp_" + Material(t) + "_" + view);
		}

		/// <summary>The art planks beside the hinge; a single picture.</summary>
		public static string[] Planks(SuspensionTier t, string look)
		{
			return LookThenMaterial(t, look, Dir + "RM_DrawbridgePlanks_" + look, Dir + "RM_DrawbridgePlanks_" + Material(t));
		}

		/// <summary>The winch house; a Graphic_Multi base path (_south/_east/_north).</summary>
		public static string[] Winch(SuspensionTier t, string look)
		{
			string[] c = LookThenMaterial(t, look, Dir + "RM_DrawbridgeWinch_" + Material(t) + "_" + look, Dir + "RM_DrawbridgeWinch_" + Material(t));
			if (c.Length == 1 || t != SuspensionTier.Steel)
			{
				return c;
			}
			// a look with no steel winch of its own hauls with rope: the Scrapper look (README L385, "The Scrapper look hauls with
			// rope"; only RM_DrawbridgeWinch_Timber_Scrapper is installed)
			return new[] { c[0], Dir + "RM_DrawbridgeWinch_Timber_" + look, c[1] };
		}

		/// <summary>The gate leaf shut or open; a base path with _south (face-on; north reuses it) and _east (edge-on).</summary>
		public static string[] Gate(SuspensionTier t, string look, bool open)
		{
			string state = open ? "Open" : "Closed";
			return LookThenMaterial(t, look, Dir + "RM_DrawbridgeGate_" + state + "_" + look, Dir + "RM_DrawbridgeGate_" + Material(t) + "_" + state);
		}

		/// <summary>Which shore layers a drawbridge prints: the hinge bank's threshold pad, the far bank's footing and its dark
		/// outline (Ink), and the gate square's panel.</summary>
		public struct ShoreLayers
		{
			public bool Pad, Footing, Ink, GatePanel;
		}

		public static ShoreLayers ShoreLayersFor(bool cleanShores)
		{
			// on (the default): the player's own floor shows on both shores (README "The timber drawbridge draws clean shores")
			return new ShoreLayers { Pad = !cleanShores, Footing = !cleanShores, Ink = !cleanShores, GatePanel = !cleanShores };
		}

		/// <summary>The gate's facing file for a door rotation: a door in an east-west wall turns North and shows its face
		/// (_south); in a north-south wall it turns East and shows its edge (_east).</summary>
		public static string GateFacing(bool rotationHorizontal)
		{
			return rotationHorizontal ? "_east" : "_south";
		}

		/// <summary>A pixel rectangle of an installed picture, as UVs (v up).</summary>
		public struct Cut
		{
			public string Path;
			public float U0, V0, U1, V1;

			public Cut(string path, float w, float h, float x0, float y0, float x1, float y1)
			{
				Path = path;
				U0 = x0 / w;
				U1 = x1 / w;
				V0 = 1f - y1 / h;
				V1 = 1f - y0 / h;
			}
		}

		/// <summary>The pieces the gate frame, its threshold and the far bank's mooring are cut from. Every piece is a rectangle of a
		/// picture the owner already picked (the open gate, the deck tile, the anchor posts): no picture is painted for the frame.</summary>
		public struct FrameArt
		{
			public Cut PostLeft, PostRight, PostEdge, Beam, BeamTop, Pad, Moor;
			public float BeamDrop, BeamDepth, MoorW, MoorH, PadTurn;
			/// <summary>How far above its foot, up the screen, a peg holds the ring its line ties to (DrawbridgeFrameMath.PegFoot):
			/// the rope lashing of a bollard peg, the pin of the steel clevis.</summary>
			public float RingUp;
			/// <summary>The posts' drawn height over PostH (1 = the 300 px of the material pictures).</summary>
			public float PostScale;
		}

		/// <summary>The scale the open gate picture is drawn at in the frame: its 300 px stand PostH tall.</summary>
		private const float GateScale = (float)(DrawbridgeFrameMath.PostH / (300.0 / 256.0));

		/// <summary>One repeat of the lintel (126 px of the picture).</summary>
		public const float BeamUnit = 126f / 256f * GateScale;

		/// <summary>The top row (px of 384) of a look's open-gate post, measured from the installed RM_DrawbridgeGate_Open_&lt;L&gt;_south
		/// (first row with alpha &gt; 16 in columns 11..66, 2026-12-05); the material pictures' posts top out at 74/77, under the 72 cut.</summary>
		public static float PostTopPx(string look)
		{
			switch (look)
			{
				case "Scrapper": return 53f;
				case "Industrial": return 66f;
				case "Modern": return 48f;
				case "Futuristic": return 70f;
				default: return 72f;
			}
		}

		public static readonly Cut Footing = new Cut("Things/Building/FlowWorks/SuspensionBridge/RM_SuspensionAnchor_Steel_north", 256, 256, 60, 120, 190, 190);

		public static FrameArt Frame(SuspensionTier t)
		{
			return Frame(t, null);
		}

		/// <summary>The frame of a drawbridge of this material in its bridge's look: a steel drawbridge in a look cuts its posts,
		/// lintel and edge from that look's open gate and its pegs from that look's anchor (README L385, "draws that look's leaf,
		/// winch, frame and pegs"); a timber one (or no look loaded) from the material's pictures.</summary>
		public static FrameArt Frame(SuspensionTier t, string look)
		{
			bool steel = t == SuspensionTier.Steel;
			look = LookFor(t, look);
			string face = Dir + "RM_DrawbridgeGate_" + Material(t) + "_Open_south", edge = Dir + "RM_DrawbridgeGate_" + Material(t) + "_Open_east";
			const string susp = "Things/Building/FlowWorks/SuspensionBridge/";
			float beam1 = steel ? 122 : 150;
			// the posts' cut: from row 72 of the material pictures (their posts top out at 74/77) or from a look's taller post top
			float top = 72f;
			if (look != null)
			{
				face = Dir + "RM_DrawbridgeGate_Open_" + look + "_south";
				edge = Dir + "RM_DrawbridgeGate_Open_" + look + "_east";
				top = PostTopPx(look) < 72f ? PostTopPx(look) : 72f;
			}
			FrameArt art = new FrameArt
			{
				PostLeft = new Cut(face, 256, 384, 11, top, 66, 372),
				PostRight = new Cut(face, 256, 384, 189, top, 244, 372),
				PostEdge = new Cut(edge, 256, 384, 94, 10, 162, 374),
				Beam = new Cut(face, 256, 384, 64, 84, 190, beam1),
				BeamTop = new Cut(face, 256, 384, 64, steel ? 86 : 88, 190, steel ? 120 : 112),
				BeamDrop = (84 - 72) / 256f * GateScale,
				BeamDepth = (beam1 - 84) / 256f * GateScale,
				Pad = steel ? new Cut(Dir + "RM_DrawbridgeLeafUp_Steel_Face", 256, 1024, 31, 256, 241, 512)
					: new Cut(susp + "RM_SuspensionDeck_Timber", 256, 256, 26, 0, 230, 256),
				PadTurn = steel ? 90f : 0f,
				Moor = steel ? new Cut(susp + "RM_SuspensionAnchor_Steel", 256, 256, 42, 134, 100, 242)
					: new Cut(susp + "RM_SuspensionAnchor_Timber_north", 256, 256, 54, 104, 108, 190),
				MoorW = steel ? 0.225f : 0.21f,
				MoorH = steel ? 0.42f : 0.335f,
				// measured on the cuts (2026-12-12): the bollard's rope lashing 0.35 of its height up, the clevis pin 0.80 up
				RingUp = steel ? 0.42f * BollardOrClevisRing(false) : 0.335f * BollardOrClevisRing(true),
				// the material posts' 300 px (72..372) stand PostH; a taller look post is drawn whole at the same px scale
				PostScale = (372f - top) / 300f,
			};
			if (look != null)
			{
				// the look's pegs: its anchor post, the timber peg cut (each look's post fills that cut, measured 0.60..0.67 of
				// its width against the timber picture's 0.64), at the timber peg's size
				art.Moor = new Cut("RimMandrake/FlowWorks/SuspensionBridge/" + look + "/RM_SuspensionAnchor_Timber_north", 256, 256, 54, 104, 108, 190);
				art.MoorW = 0.21f;
				art.MoorH = 0.335f;
				art.RingUp = 0.335f * BollardOrClevisRing(true);
			}
			return art;
		}

		/// <summary>The share of a peg's drawn height its ring stands at: a bollard's rope lashing (0.35, the timber and every look's
		/// peg) or the steel clevis's pin (0.80).</summary>
		public static float BollardOrClevisRing(bool bollard)
		{
			return bollard ? 0.35f : 0.80f;
		}

		/// <summary>The gate square's panel: half a lane of the shut gate's planks face on; a lane of the gate's edge side on.</summary>
		public static Cut GatePanel(SuspensionTier t, bool sideways)
		{
			string m = Material(t);
			if (sideways)
			{
				return new Cut(Dir + "RM_DrawbridgeGate_" + m + "_Open_east", 256, 384, 100, 90, 156, 330);
			}
			return t == SuspensionTier.Steel ? new Cut(Dir + "RM_DrawbridgeGate_Steel_Closed_south", 256, 384, 60, 158, 195, 348)
				: new Cut(Dir + "RM_DrawbridgeGate_Timber_Closed_south", 256, 384, 62, 122, 193, 348);
		}

		public enum RaidPlankPiece
		{
			None,
			Mid,
			EndNear,
			EndFar,
		}

		/// <summary>Which picture a laid raid plank square draws: its record runs lip (index 0) to far bank (length-1), planks
		/// lie on 1..length-2. The two end squares draw the end piece (hooks biting the bank), the rest the mid piece; a
		/// one-square plank draws the end hooked to the lip.</summary>
		public static RaidPlankPiece PieceAt(int index, int length)
		{
			int last = length - 2;
			if (index < 1 || index > last)
			{
				return RaidPlankPiece.None;
			}
			if (index == 1)
			{
				return RaidPlankPiece.EndNear;
			}
			return index == last ? RaidPlankPiece.EndFar : RaidPlankPiece.Mid;
		}

		/// <summary>The art's top edge (the end piece's hooks) points back toward the lip (index 0) for the near end, else along
		/// the record toward the far bank.</summary>
		public static bool TopTowardLip(RaidPlankPiece p)
		{
			return p == RaidPlankPiece.EndNear;
		}
	}

	/// <summary>
	/// DRAWBRIDGE_CABLES_FIX_STOP_SHORT: where a suspension / drawbridge anchor's two ropes run, read from the art (measured from
	/// the PNGs' alpha by art_source/Drawbridge/measure_cable_art.py into anchor_cable_art.json; the SelfTest grades this table
	/// against that fixture). Owner 2026-10-23: lowered, the ropes stopped short of the deck ("bridges have gaps in their support
	/// cables"); raised: "Ropes should now be slack and disconnected" (no rope across the pit, no stiff rope at the raised leaf's top).
	/// Rope frame: along 0 = the anchor square's back edge, 1 = the edge facing the deck; lateral 0 = the square's centre line,
	/// + = left of the rope's direction; both in cells. Pure: no Verse, no UnityEngine.
	/// </summary>
	public static class RM_DrawbridgeCableMath
	{
		public struct RopeArt
		{
			public double Lateral, Thick, Attach, End;

			public RopeArt(double lateral, double thick, double attach, double end)
			{
				Lateral = lateral;
				Thick = thick;
				Attach = attach;
				End = end;
			}
		}

		/// <summary>A straight rope piece in the rope frame. Painted: already in the anchor picture; else drawn by code.</summary>
		public struct Piece
		{
			public double A0, L0, A1, L1;
			public bool Painted;
		}

		/// <summary>How far a taut rope runs past the deck-facing edge, under the deck's end (no hairline seam).</summary>
		public const double DeckOverlap = 0.04;

		/// <summary>A slack rope never reaches past this along the anchor square: it lies on the bank, never over the pit.</summary>
		public const double SlackReach = 0.9;

		/// <summary>Measured by art_source/Drawbridge/measure_cable_art.py (anchor_cable_art.json). Key "look/material/facing"
		/// for the styled Timber/Steel pictures, upright bollards since ANCHOR_BOLLARD_REDRAW_LIES_DOWN_ON_DUTY: the post occludes the
		/// rope that runs away from the camera, so the attachment point differs per facing. per-facing for the styled Heavy ones since
		/// ANCHOR_BASE_REDRAW_STILL_LYING_FLAT, "base/material/facing" for the unstyled ones. Look up with
		/// <see cref="RopesFor"/>. SUSPENSION_BRIDGE_REDRAW_HEAVY_JUST_PAINTED: no Steel or Heavy rows. Those anchors are opaque
		/// cement abutments that paint their own cables (Steel: tower, main cables and backstays; Heavy: none, owner 2026-10-24
		/// "no cables"), so no rope is measured or drawn for them: KeyOf finds no table and the anchor prints as its picture.</summary>
		public static readonly Dictionary<string, RopeArt[]> Art = new Dictionary<string, RopeArt[]>
		{
			{ "Futuristic/Timber/east", new[] { new RopeArt(0.21484, 0.03906, 0.41797, 0.94922), new RopeArt(-0.21875, 0.03906, 0.41797, 0.94922) } },
			{ "Futuristic/Timber/north", new[] { new RopeArt(0.21484, 0.03906, 0.57812, 0.94922), new RopeArt(-0.21875, 0.03906, 0.57812, 0.94922) } },
			{ "Futuristic/Timber/south", new[] { new RopeArt(0.21484, 0.03906, 0.37500, 0.94922), new RopeArt(-0.21875, 0.03906, 0.37500, 0.94922) } },
			{ "Industrial/Timber/east", new[] { new RopeArt(0.23047, 0.04688, 0.41406, 0.94922), new RopeArt(-0.23242, 0.04297, 0.41406, 0.94922) } },
			{ "Industrial/Timber/north", new[] { new RopeArt(0.23047, 0.04688, 0.57422, 0.94922), new RopeArt(-0.23242, 0.04297, 0.57422, 0.94922) } },
			{ "Industrial/Timber/south", new[] { new RopeArt(0.23047, 0.04688, 0.37109, 0.94922), new RopeArt(-0.23242, 0.04297, 0.37500, 0.94922) } },
			{ "Modern/Timber/east", new[] { new RopeArt(0.20117, 0.04297, 0.41406, 0.94922), new RopeArt(-0.20508, 0.04297, 0.41406, 0.94922) } },
			{ "Modern/Timber/north", new[] { new RopeArt(0.20117, 0.04297, 0.57812, 0.94922), new RopeArt(-0.20508, 0.04297, 0.57812, 0.94922) } },
			{ "Modern/Timber/south", new[] { new RopeArt(0.20117, 0.04297, 0.60547, 0.94922), new RopeArt(-0.20508, 0.04297, 0.60547, 0.94922) } },
			{ "Scrapper/Timber/east", new[] { new RopeArt(0.21289, 0.05078, 0.41016, 0.94922), new RopeArt(-0.21289, 0.05078, 0.41016, 0.94922) } },
			{ "Scrapper/Timber/north", new[] { new RopeArt(0.21289, 0.05078, 0.57422, 0.94922), new RopeArt(-0.21289, 0.05078, 0.57422, 0.94922) } },
			{ "Scrapper/Timber/south", new[] { new RopeArt(0.21289, 0.05078, 0.37109, 0.94922), new RopeArt(-0.21289, 0.05078, 0.37109, 0.94922) } },
			{ "base/Rope/east", new[] { new RopeArt(0.29297, 0.03906, 0.40625, 1.00000), new RopeArt(-0.29297, 0.03906, 0.40625, 1.00000) } },
			{ "base/Rope/north", new[] { new RopeArt(0.29297, 0.03906, 0.51953, 1.00000), new RopeArt(-0.29297, 0.03906, 0.51953, 1.00000) } },
			{ "base/Rope/south", new[] { new RopeArt(0.29297, 0.03906, 0.36719, 1.00000), new RopeArt(-0.29297, 0.03906, 0.36719, 1.00000) } },
			{ "base/Timber/east", new[] { new RopeArt(0.18945, 0.04297, 0.41797, 1.00000), new RopeArt(-0.18945, 0.04297, 0.42188, 1.00000) } },
			{ "base/Timber/north", new[] { new RopeArt(0.18945, 0.04297, 0.55469, 1.00000), new RopeArt(-0.18945, 0.04297, 0.55469, 1.00000) } },
			{ "base/Timber/south", new[] { new RopeArt(0.18945, 0.04297, 0.37500, 1.00000), new RopeArt(-0.18945, 0.04297, 0.37500, 1.00000) } },
		};

		/// <summary>The raised leaf's edge pictures paint a stiff rope stub off the top of the hook; only the leaf body's columns
		/// (u0, u1) below the top of the hook's eye (a fraction of the picture's height from its top) are drawn. Key: the
		/// picture's name after "RM_DrawbridgeLeafUp_".</summary>
		public static readonly Dictionary<string, double[]> LeafEdgeBody = new Dictionary<string, double[]>
		{
			{ "Edge_Futuristic", new[] { 0.44922, 0.60547, 0.01562 } },
			{ "Edge_Industrial", new[] { 0.40625, 0.50781, 0.06348 } },
			{ "Edge_Modern", new[] { 0.46484, 0.58203, 0.05371 } },
			{ "Edge_Scrapper", new[] { 0.60156, 0.76562, 0.01465 } },
			{ "Steel_Edge", new[] { 0.42578, 0.54297, 0.04102 } },
			{ "Timber_Edge", new[] { 0.42578, 0.53125, 0.06250 } },
		};

		/// <summary>The art key of an anchor texture path: "&lt;look&gt;/&lt;material&gt;" for a styled picture
		/// (…/SuspensionBridge/&lt;Look&gt;/RM_SuspensionAnchor_&lt;Material&gt;), "base/&lt;material&gt;" for the unstyled one; null otherwise.</summary>
		public static string KeyOf(string texPath, bool styled)
		{
			if (string.IsNullOrEmpty(texPath))
			{
				return null;
			}
			string[] parts = texPath.Replace('\\', '/').Split('/');
			string file = parts[parts.Length - 1];
			const string pre = "RM_SuspensionAnchor_";
			if (!file.StartsWith(pre, System.StringComparison.Ordinal))
			{
				return null;
			}
			string mat = file.Substring(pre.Length);
			// the unstyled pictures live straight in SuspensionBridge/: upright per-facing bollards (Graphic_Multi) since
			// ANCHOR_BASE_REDRAW_STILL_LYING_FLAT, no longer the one rotated single
			string look = parts.Length >= 2 ? parts[parts.Length - 2] : "";
			string key = styled && look != "SuspensionBridge" ? look + "/" + mat : "base/" + mat;
			return Art.ContainsKey(key + "/east") ? key : null;
		}

		/// <summary>The rope table of one picture: its per-facing entry ("look/material/facing"; every anchor is an upright
		/// per-facing bollard), or null where none was measured (a rotated single, a _west picture of its own): the caller then
		/// prints the anchor as before (DRAWBRIDGE_ROPES_FIX_DEAD_SINGLE_FACING: the old shared-row fallback threw).</summary>
		public static RopeArt[] RopesFor(string key, string facing)
		{
			return key != null && Art.TryGetValue(key + "/" + facing, out RopeArt[] r) ? r : null;
		}

		/// <summary>Lowered: each rope is the painted run (attach → painted end) plus, where the picture stops short of the
		/// deck-facing edge, a drawn run from just inside the painted end to past the edge under the deck.</summary>
		public static List<Piece> Taut(RopeArt r)
		{
			var list = new List<Piece> { new Piece { A0 = r.Attach, L0 = r.Lateral, A1 = r.End, L1 = r.Lateral, Painted = true } };
			if (r.End < 1.0 + DeckOverlap)
			{
				double from = System.Math.Max(r.Attach, r.End - r.Thick);
				list.Add(new Piece { A0 = from, L0 = r.Lateral, A1 = 1.0 + DeckOverlap, L1 = r.Lateral, Painted = false });
			}
			return list;
		}

		/// <summary>How flat a ground coil reads on screen: its screen-vertical extent over its screen-horizontal one. A rope lying
		/// on the ground is seen as a squashed ring; a loop taller than this reads as a hook standing up (SLACK_LOOP_REDRAW_STANDS_UP_IN_PROFILE,
		/// art brief C6: the true perspective plane).</summary>
		public const double CoilAspect = 0.55;

		/// <summary>The smallest along semi-axis of an E/W coil: below it the squashed ring is too thin to read as slack.</summary>
		public const double MinCoilAlong = 0.15;

		/// <summary>A slack coil keeps this far from the square's centre line (the two ropes never cross) and from its edge.</summary>
		public const double CoilMargin = 0.05;

		/// <summary>A slack coil's semi-axis across the screen, the same in every rotation.</summary>
		public const double CoilWide = 0.15;

		/// <summary>How uneven a slack coil's turns are (radius ± this fraction).</summary>
		public const double CoilWobble = 0.10;

		/// <summary>The foot of an upright bollard in its _north picture (rope frame along): every styled Timber/Steel _north
		/// picture's lowest opaque row is along 0.270 (measured 2026-10-23, 8 pictures). The deck is up the screen there, so the
		/// post's head (the attachment point) is drawn above its foot and a coil placed ahead of the head floats at head height
		/// like a halo; the rope must drop to the ground at the foot instead (art-eval run slack_coil_20261023, GPT K1/K2).</summary>
		public const double UprightFootNorth = 0.27;

		/// <summary>Where a slack coil must lie for this print: the upright post's foot when the deck is up the screen (a styled
		/// per-facing _north print), else -1 (the coil lies ahead of the attachment point).</summary>
		public static double SlackFoot(string key, string facing)
		{
			return facing == "north" && key != null && Art.ContainsKey(key + "/north") ? UprightFootNorth : -1;
		}

		/// <summary>Raised (slack, disconnected): the rope drops from its attachment point into a coil lying flat on the bank, a
		/// ring squashed in the screen's vertical (<see cref="CoilAspect"/>) in EVERY rotation, so it lies on the ground plane and
		/// never stands up as a hook. alongScreenVertical: the rope runs up/down the screen (rotations N/S), so the coil's
		/// short axis is along the rope; else (E/W) its short axis is lateral. The coil stays on its own side of the centre line,
		/// inside the square, and never past <see cref="SlackReach"/>; it winds a little over one turn, closing inward (a loose
		/// end, not a hoop). foot >= 0 (<see cref="SlackFoot"/>): the coil lies on the ground just in front of the post, its far
		/// edge at the foot, so the rope drops down the post's front from its head into it and never crosses the post behind it
		/// (a ring round the foot drew its far arc over the post base: art-eval slack_coil_20261023_r2, LAYER_ORDER).</summary>
		public static List<(double A, double L)> Slack(RopeArt r, bool alongScreenVertical, double foot = -1, int n = 44)
		{
			double s = r.Lateral >= 0 ? 1.0 : -1.0;
			double lat = System.Math.Abs(r.Lateral);
			double alongRoom = System.Math.Max(0.06, (SlackReach - r.Attach) / 2);   // semi-axis room ahead of the bollard
			double latRoom = (0.5 - 2 * CoilMargin) / 2;                                // semi-axis room on its own side
			double ra, rl;
			if (alongScreenVertical)
			{
				rl = System.Math.Min(CoilWide, latRoom);                     // CoilWide across the screen in every rotation (_r5: E/W coils
				ra = System.Math.Min(CoilAspect * rl, alongRoom);            // were 1.4x the N/S ones)
			}
			else
			{
				ra = System.Math.Max(System.Math.Min(CoilWide, alongRoom), MinCoilAlong);
				rl = System.Math.Min(CoilAspect * ra, latRoom);
			}
			double cA = foot >= 0
				? System.Math.Max(foot - ra, ra + CoilMargin)                // on the ground in front of the upright post, touching its foot
				: System.Math.Min(r.Attach + ra, SlackReach - ra);           // a far-forward attachment (Heavy): the coil reaches back beside it
			// N/S: drawn a little inboard of the rope, so a coil behind a raised leaf (half-width ~0.40) stays hidden (run _r2: "stray ears")
			double want = alongScreenVertical ? lat - 0.04 : lat;
			double cL = s * System.Math.Min(System.Math.Max(want, CoilMargin + rl), 0.5 - CoilMargin - rl);
			// start on the coil at the point facing the attachment point and wind inward (closing to 55 %, uneven: a loose coil of
			// rope, not a turned ring) between one and two turns, so the coil ends on its outer-back side; the loose end runs from
			// there straight out across the turns, away from the centre line and the deck (_r3 "no loose end", _r5 "end points at
			// the leaf": a rope still tied on)
			double t0 = System.Math.Atan2((r.Lateral - cL) / rl, (r.Attach - cA) / ra);
			double dir = s;   // +lateral rope winds clockwise in (along, lateral): away from the centre line first
			double tail = s * (System.Math.PI / 2 + (alongScreenVertical ? 0.6 : 0.0));   // E/W: straight out sideways, clear of the post
			double sweep = 2.0 * System.Math.PI + Mod(dir * (t0 - tail), 2.0 * System.Math.PI);
			var pts = new List<(double, double)> { (r.Attach, r.Lateral) };
			for (int i = 0; i <= n; i++)
			{
				double t = (double)i / n;
				double th = t0 - dir * t * sweep;
				double k = (1.0 - 0.45 * t) * (1.0 + CoilWobble * System.Math.Sin(5.0 * System.Math.PI * t));
				pts.Add((cA + k * ra * System.Math.Cos(th), cL + k * rl * System.Math.Sin(th)));
			}
			foreach (double k in new[] { 0.95, 1.3 })
			{
				double a = System.Math.Min(System.Math.Max(cA + k * ra * System.Math.Cos(tail), 0.02), System.Math.Min(SlackReach, cA + ra));
				double l = cL + k * rl * System.Math.Sin(tail);
				l = s * System.Math.Min(System.Math.Max(s * l, CoilMargin), 0.5 - CoilMargin);
				pts.Add((a, l));
			}
			return pts;
		}

		private static double Mod(double x, double m) => ((x % m) + m) % m;

		/// <summary>The rope's direction in the picture's UV space (v up): a styled north picture and the unstyled single
		/// picture point up, south down, east right.</summary>
		public static (double U, double V) TexDir(string facing)
		{
			switch (facing)
			{
				case "east": return (1, 0);
				case "south": return (0, -1);
				default: return (0, 1);   // north, single
			}
		}

		/// <summary>Rope frame → the picture's UV.</summary>
		public static (double U, double V) ToUV(string facing, double a, double l)
		{
			(double du, double dv) = TexDir(facing);
			double lu = -dv, lv = du;   // left of the rope direction
			return (0.5 + du * (a - 0.5) + lu * l, 0.5 + dv * (a - 0.5) + lv * l);
		}

		/// <summary>UV → world offset from the printed quad's centre (a 1×1 quad, as Graphic.Print prints it): mirrored when the
		/// print flips the UVs, then turned clockwise by the print angle (Printer_Plane.PrintPlane's own turn).</summary>
		public static (double X, double Z) UVToWorld(double u, double v, bool flip, double angleDeg)
		{
			double qx = flip ? 0.5 - u : u - 0.5, qz = v - 0.5;
			double r = angleDeg * System.Math.PI / 180.0, c = System.Math.Cos(r), s = System.Math.Sin(r);
			return (qx * c + qz * s, -qx * s + qz * c);
		}

		public static (double X, double Z) ToWorld(string facing, bool flip, double angleDeg, double a, double l)
		{
			(double u, double v) = ToUV(facing, a, l);
			return UVToWorld(u, v, flip, angleDeg);
		}

		/// <summary>The rotation angle (degrees, 0 = north, 90 = east) of a world direction.</summary>
		public static double AngleOf(double dx, double dz)
		{
			return System.Math.Atan2(dx, dz) * 180.0 / System.Math.PI;
		}
	}

	/// <summary>
	/// DRAWBRIDGE_BUILD_ONE_DRAG_DOES_IT_ALL (owner ruling 2026-10-25 on BRIDGES_DIG_DESIGN_THREE_WAYS_EACH, "Drawbridges: A:
	/// one drag"): where the one drag puts the parts a drawbridge needs besides its deck and anchors. Record coordinates
	/// (lane, index): index 0 and length-1 are the anchors, lanes 0..width-1. Per leaf: ONE winch house on its hinge bank,
	/// level with the hinge anchor, just outside the deck on one side (lane width, the clockwise side, or lane -1); and,
	/// optionally, one gate per lane on the bank square behind the hinge anchor. The hinge bank is the end the player started
	/// the drag on. Pure; compiled into the FlowWorks SelfTest (DrawbridgeChecks).
	/// </summary>
	public static class RM_DrawbridgePackageMath
	{
		/// <summary>The hinge bank from where the drag started, as an index along the bridge (0 = anchor A end): the nearer
		/// end; null when the start is off the bridge or exactly in its middle (the caller then guesses the colony bank).</summary>
		public static bool? HingeAtFirstFromDragStart(int startIndex, int length)
		{
			if (length < 2 || startIndex < 0 || startIndex >= length || 2 * startIndex == length - 1)
			{
				return null;
			}
			return 2 * startIndex < length - 1;
		}

		/// <summary>The index of the anchor a leaf swings on.</summary>
		public static int HingeAnchorIndex(LeafSpan l)
		{
			return l.HingeAtFirst ? l.First - 1 : l.Last + 1;
		}

		/// <summary>The lane the winch house stands in: just past the last lane (the clockwise side), or with otherSide just
		/// before lane 0.</summary>
		public static int WinchLane(int width, bool otherSide)
		{
			return otherSide ? -1 : width;
		}

		/// <summary>The index of the gate squares: one bank square behind the hinge anchor.</summary>
		public static int GateIndex(LeafSpan l)
		{
			return l.HingeAtFirst ? l.First - 2 : l.Last + 2;
		}

		/// <summary>Whether a winch at (lane, index) stands cardinally beside one of this leaf's hinge anchors (the old
		/// adjacency link, LinkWinch's fallback for drawbridges built before the one drag).</summary>
		public static bool BesideHinge(LeafSpan l, int width, int lane, int index)
		{
			int h = HingeAnchorIndex(l);
			if (index == h)
			{
				return lane == -1 || lane == width;
			}
			return (index == h - 1 || index == h + 1) && lane >= 0 && lane < width;
		}

		/// <summary>One leaf a drawbridge gate might belong to (RM_Drawbridges.LeafOfGate), in the map's bridge order. Behind: the
		/// gate stands on this leaf's gate square (a lane of the bridge, one bank square behind the hinge anchor). Beside: it
		/// stands cardinally beside one of the leaf's hinge anchors (the old adjacency link).</summary>
		public struct GateCandidate
		{
			public bool Behind;
			public bool Beside;
		}

		/// <summary>The candidate a gate at (lane, index) of this leaf's bridge makes.</summary>
		public static GateCandidate GateCandidateAt(LeafSpan l, int width, int lane, int index)
		{
			return new GateCandidate
			{
				Behind = lane >= 0 && lane < width && index == GateIndex(l),
				Beside = BesideHinge(l, width, lane, index),
			};
		}

		/// <summary>The leaf a gate reads (its art and its passage), or -1.</summary>
		public static int PickGateLeaf(IList<GateCandidate> leaves)
		{
			for (int i = 0; i < leaves.Count; i++)
			{
				if (leaves[i].Behind)
				{
					return i;
				}
			}
			// a gate on no leaf's gate square (built before the one drag) keeps the old adjacency link
			for (int i = 0; i < leaves.Count; i++)
			{
				if (leaves[i].Beside)
				{
					return i;
				}
			}
			return -1;
		}

		/// <summary>Q/E (the placing rotation) picks the winch side: north/east = the clockwise side, south/west = the other.</summary>
		public static bool OtherSideFromRotation(int rotAsInt)
		{
			return rotAsInt >= 2;
		}
	}

	/// <summary>DRAWBRIDGE_UP_FIX_RAISED_LOOKS_LOWERED (owner's build spec 2026-11-04, ledger note on that item): a raised leaf is a
	/// RIGID leaf turned about its hinge and seen through the map camera, never an upright picture stretched to full length (a
	/// north-running leaf drew its whole length over the gap and read lowered). The camera is oblique: a point lifted h cells
	/// draws K*h cells up the screen (+z), K = 0.5, the model the owner's v3 sheet was judged on (mockups v3 geometry.md).
	/// A point s cells along a leaf at angle a draws at s*cos(a) along the span plus K*s*sin(a) up the screen. Holds, ruled:
	/// hinge on the north bank (leaf runs south) 55 deg, hinge on the south bank (leaf runs north) 85, east and west 75. The
	/// angle is hold x rise, so angle 0 draws exactly the flat deck's footprint (no pop on the first tick). The leaf keeps
	/// its true length: it is drawn one cell slice at a time from the 1 x 4 Face picture, root slice at the hinge, tip slice
	/// at the tip, middle slices repeating, so no picture is ever stretched. Pure: offline-tested (DrawbridgeChecks,
	/// selftest_flowworks_drawbridge_pose.py) and drawn by RM_DrawbridgeArt.DrawLeafUp.</summary>
	public static class DrawbridgeLeafPose
	{
		public const double K = 0.5;
		/// <summary>Hinge on the north bank, leaf running south (span dz = -1): just enough to read as a drawbridge (owner,
		/// 2026-11-03, "I would prefer 55 deg"); it shows its top and goes edge-on only at atan(1/K) = 63.43.</summary>
		public const double HoldRunningSouth = 55.0;
		/// <summary>Hinge on the south bank, leaf running north (span dz = +1): owner by card 2026-11-03, "Row 3 hold angle -> 85".</summary>
		public const double HoldRunningNorth = 85.0;
		/// <summary>East and west (span dx = +-1): v2's 75, which he said look great.</summary>
		public const double HoldEastWest = 75.0;
		/// <summary>Picture slices in the 1 x 4 Face art, root (hinge) first.</summary>
		public const int Slices = 4;

		/// <summary>The hold angle for a leaf whose span runs (dx, dz) from its hinge.</summary>
		public static double HoldDegrees(int dx, int dz)
		{
			return dz < 0 ? HoldRunningSouth : dz > 0 ? HoldRunningNorth : HoldEastWest;
		}

		/// <summary>The angle now: rise 0..1 of the way to the hold (clamped); 0 lies flat.</summary>
		public static double AngleDegrees(int dx, int dz, double rise)
		{
			double r = rise < 0 ? 0 : rise > 1 ? 1 : rise;
			return HoldDegrees(dx, dz) * r;
		}

		/// <summary>The screen vector (x, z) one cell of leaf draws along, hinge to tip, at angle deg.</summary>
		public static void CellVector(int dx, int dz, double deg, out double x, out double z)
		{
			double a = deg * System.Math.PI / 180.0, c = System.Math.Cos(a), s = System.Math.Sin(a);
			x = dx * c;
			z = dz * c + K * s;
		}

		/// <summary>The screen vector (x, z) a whole leaf of length cells draws along, hinge to tip.</summary>
		public static void TipVector(int dx, int dz, int length, double deg, out double x, out double z)
		{
			CellVector(dx, dz, deg, out double cx, out double cz);
			x = cx * length;
			z = cz * length;
		}

		/// <summary>True when the camera sees the leaf's top (its painted face): the drawn leaf still points away from the
		/// hinge along the span. False past edge-on (only a leaf running south, beyond 63.43 deg).</summary>
		public static bool TopShows(int dx, int dz, double deg)
		{
			CellVector(dx, dz, deg, out double x, out double z);
			return dx * x + dz * z > 1e-9;
		}

		/// <summary>The share of the gap (the leaf's flat footprint along the span) that the drawn leaf no longer covers.</summary>
		public static double GapOpen(int dx, int dz, int length, double deg)
		{
			TipVector(dx, dz, length, deg, out double x, out double z);
			double along = dx * x + dz * z;   // how far into the gap the drawn tip reaches
			if (along <= 0)
			{
				return 1.0;
			}
			return System.Math.Max(0.0, 1.0 - along / length);
		}

		/// <summary>Which picture slice (0 root .. Slices-1 tip) draws cell i (0 at the hinge) of a leaf of length cells.</summary>
		public static int SliceFor(int i, int length)
		{
			if (i <= 0)
			{
				return 0;
			}
			if (i >= length - 1)
			{
				return Slices - 1;
			}
			return 1 + (i - 1) % (Slices - 2);
		}
	}

	/// <summary>RIMMANDRAKE_PRUNE_FLOWWORKS_DRAWBRIDGE_TO_HIS_NOV_THIRD_RULINGS (owner 2026-11-03: option B, "the Gate reads like the
	/// doorway that it really is"; its inside "transparent instead like a doorway"; "The NEAR (friendly) side stays taut"; the far
	/// side "slack or disconnected"): where the gate frame, the hauling lines and the far bank's mooring are drawn. One design for
	/// every width, length and direction, and it takes no material. Frame: origin the middle of the hinge lip, u cells toward
	/// the leaf's tip (fx, fz), v cells along the bridge's side (sx, sz), up cells up the screen. The copy that was solved and
	/// rendered offline is art_source/Drawbridge/frame_geometry.py; selftest_flowworks_drawbridge_frame.py keeps them equal.</summary>
	public static class DrawbridgeFrameMath
	{
		public struct P
		{
			public double X, Z;
		}

		/// <summary>The frame's plane, just behind the hinge lip.</summary>
		public const double Plane = -0.1;
		/// <summary>A post's centre stands this far outside the lanes' edge.</summary>
		public const double PostV = 0.1;
		public const double PostW = 0.22;
		/// <summary>A post's drawn height up the screen, its cap included.</summary>
		public const double PostH = 1.26;
		/// <summary>The doorway's clear height up the screen: nothing of the frame or the lines is drawn in it.</summary>
		public const double OpenH = 0.86;
		/// <summary>The height up the screen where a line runs over the lintel.</summary>
		public const double SheaveZ = 1.1;
		/// <summary>The mooring hitch's length on screen: the peg's ring lies this far past the lowered tip's eye (Ring).</summary>
		public const double MoorU = 0.26;
		/// <summary>A line reaches a winch with no measured drum (DrawbridgeWinchDrums) this far above its square's centre.</summary>
		public const double DrumZ = 0.1;
		/// <summary>The mooring hitch is cast off in the first degrees of the raise.</summary>
		public const double HitchDeg = 3.0;

		public static P At(int fx, int fz, int sx, int sz, double u, double v, double up)
		{
			return new P { X = fx * u + sx * v, Z = fz * u + sz * v + up };
		}

		/// <summary>A point of the leaf: along cells from the hinge, v cells across, `below` cells under its top, at deg.</summary>
		public static P Leaf(int fx, int fz, int sx, int sz, double along, double v, double deg, double below = 0)
		{
			double a = deg * System.Math.PI / 180.0, c = System.Math.Cos(a), s = System.Math.Sin(a);
			return At(fx, fz, sx, sz, along * c + below * s, v, DrawbridgeLeafPose.K * (along * s - below * c));
		}

		/// <summary>Where a line ties to the leaf: the corner of its drawn tip edge.</summary>
		public static P Eye(int fx, int fz, int sx, int sz, int width, int length, int sgn, double deg)
		{
			return Leaf(fx, fz, sx, sz, length, sgn * width / 2.0, deg);
		}

		public static P Sheave(int fx, int fz, int sx, int sz, int width, int sgn)
		{
			return At(fx, fz, sx, sz, Plane, sgn * (width / 2.0 + PostV), SheaveZ);
		}

		public static P Post(int fx, int fz, int sx, int sz, int width, int sgn)
		{
			return At(fx, fz, sx, sz, Plane, sgn * (width / 2.0 + PostV), 0);
		}

		/// <summary>One hauling line of the friendly bank, taut in every state: tip edge, over the lintel, (the far-side line along
		/// the lintel to the winch side,) down to the winch. It never crosses the doorway.</summary>
		public static List<P> NearLine(int fx, int fz, int sx, int sz, int width, int length, int sgn, double deg, int winchSgn, P drum)
		{
			var pts = new List<P> { Eye(fx, fz, sx, sz, width, length, sgn, deg), Sheave(fx, fz, sx, sz, width, sgn) };
			if (sgn != winchSgn)
			{
				pts.Add(Sheave(fx, fz, sx, sz, width, winchSgn));
			}
			pts.Add(drum);
			return pts;
		}

		/// <summary>His walk of 2026-12-12 ("Weird cable attachment angles when the bridge is down to the grounding pegs"): the
		/// far bank peg's ring, on screen. It lies on the straight run from the line's own pulley (Sheave) through the lowered
		/// tip's eye, MoorU past the eye, so the lowered line reaches the peg with no bend. The peg stands under its ring
		/// (PegFoot); where it stands follows from the line, never the line from the peg.</summary>
		public static P Ring(int fx, int fz, int sx, int sz, int width, int length, int sgn)
		{
			P e = Eye(fx, fz, sx, sz, width, length, sgn, 0), p = Sheave(fx, fz, sx, sz, width, sgn);
			double dx = e.X - p.X, dz = e.Z - p.Z, n = System.Math.Sqrt(dx * dx + dz * dz);
			return n < 1e-9 ? At(fx, fz, sx, sz, length + MoorU, sgn * width / 2.0, 0) : new P { X = e.X + dx / n * MoorU, Z = e.Z + dz / n * MoorU };
		}

		/// <summary>The peg's foot on the ground under its ring: ringUp is how far up the screen the peg's picture holds its ring
		/// (DrawbridgeArtPaths.FrameArt.RingUp).</summary>
		public static P PegFoot(P ring, double ringUp)
		{
			return new P { X = ring.X, Z = ring.Z - ringUp };
		}

		/// <summary>The far bank's only line: the short hitch from a peg's ring to the lowered tip, straight on from the hauling
		/// line; false once it is cast off, so at the hold nothing of the far bank's lines is drawn.</summary>
		public static bool Hitch(int fx, int fz, int sx, int sz, int width, int length, int sgn, double deg, out P a, out P b)
		{
			a = Ring(fx, fz, sx, sz, width, length, sgn);
			b = a;
			double k = 1.0 - deg / HitchDeg;
			if (k <= 0)
			{
				return false;
			}
			P e = Eye(fx, fz, sx, sz, width, length, sgn, deg);
			b = new P { X = a.X + (e.X - a.X) * k, Z = a.Z + (e.Z - a.Z) * k };
			return true;
		}

		/// <summary>The doorway seen face on (a leaf running north or south): its clear rectangle; false edge-on.</summary>
		public static bool Doorway(int fx, int fz, int sx, int sz, int width, out double x0, out double z0, out double x1, out double z1)
		{
			double half = width / 2.0 + PostV - PostW / 2;
			x0 = -half;
			x1 = half;
			z0 = At(fx, fz, sx, sz, Plane, 0, 0).Z;
			z1 = z0 + OpenH;
			return fx == 0;
		}
	}

	/// <summary>
	/// His walk of 2026-12-12 ("More thought needs to be given to where the drawn rope or cables or chains actually connect to the
	/// winch"): where a hauling line meets each winch picture's drum, per picture and facing. Measured by eye on the installed
	/// RM_DrawbridgeWinch_&lt;picture&gt;_&lt;facing&gt; (384 px, drawn 1.5 cells; the 12-part grid of
	/// art_source/Drawbridge/winch_drums.md), as the drum's centre (u right, v up, 0..1 of the picture) and radius (a share
	/// of the picture's height). A drum seen across its axis (the _south and _north pictures) gives the line its top; a drum seen
	/// end on (the _east picture, and _west, which is _east mirrored) gives the line the point where it leaves the drum's rim
	/// tangentially, over the top, toward its pulley. The points hold for a bare drum (no rope or chain painted coming off it:
	/// RIMMANDRAKE_REDRAW_DRAWBRIDGE_WINCHES_BARE_AND_PEGS_BY_STYLE redraws the pictures with the drums where they are).
	/// Pure: swept offline by DrawbridgeChecks (Drawbridge_Ends_*).
	/// </summary>
	public static class DrawbridgeWinchDrums
	{
		public struct Drum
		{
			public double U, V, R;
			/// <summary>Seen end on (a circle): the line leaves its rim tangentially. Else seen across its axis: the line leaves its top.</summary>
			public bool EndOn;

			public Drum(double gridX, double gridY, double gridR, bool endOn)
			{
				U = gridX / 12.0;
				V = 1.0 - gridY / 12.0;
				R = gridR / 12.0;
				EndOn = endOn;
			}
		}

		/// <summary>The winch picture's drawn size in cells (RM_DrawbridgeArt.Winch: Graphic_Multi at 1.5 x 1.5).</summary>
		public const double DrawSize = 1.5;

		/// <summary>Key "&lt;picture&gt;/&lt;facing&gt;": the picture is the file name after "RM_DrawbridgeWinch_" (the materials, and each
		/// look a drawbridge can draw: the steel looks and the Scrapper look's rope winch). Grid units: 12 to the picture's side,
		/// x right from its left edge, y down from its top.</summary>
		public static readonly Dictionary<string, Drum> Table = new Dictionary<string, Drum>
		{
			{ "Timber/south", new Drum(5.4, 5.05, 1.9, false) },
			{ "Timber/north", new Drum(6.6, 5.05, 1.9, false) },
			{ "Timber/east", new Drum(5.8, 5.0, 1.9, true) },
			{ "Timber_Scrapper/south", new Drum(5.0, 5.0, 1.6, false) },
			{ "Timber_Scrapper/north", new Drum(7.0, 4.95, 1.65, false) },
			{ "Timber_Scrapper/east", new Drum(6.0, 4.9, 2.1, true) },
			{ "Steel/south", new Drum(6.0, 6.0, 2.0, false) },
			{ "Steel/north", new Drum(6.0, 4.2, 2.0, false) },
			{ "Steel/east", new Drum(5.0, 6.2, 2.4, true) },
			{ "Steel_Futuristic/south", new Drum(5.9, 6.2, 2.3, false) },
			{ "Steel_Futuristic/north", new Drum(6.0, 3.0, 1.2, false) },
			{ "Steel_Futuristic/east", new Drum(6.4, 6.7, 2.9, true) },
			{ "Steel_Industrial/south", new Drum(5.7, 7.3, 1.9, false) },
			{ "Steel_Industrial/north", new Drum(6.0, 2.4, 1.8, false) },
			{ "Steel_Industrial/east", new Drum(6.5, 7.0, 2.4, true) },
			{ "Steel_Modern/south", new Drum(4.3, 4.8, 2.4, false) },
			{ "Steel_Modern/north", new Drum(7.7, 4.8, 2.4, false) },
			{ "Steel_Modern/east", new Drum(6.75, 6.15, 2.1, true) },
		};

		/// <summary>The picture name of a winch texture path ("…/RM_DrawbridgeWinch_Steel_Modern" → "Steel_Modern"), or null.</summary>
		public static string PictureOf(string texPath)
		{
			if (string.IsNullOrEmpty(texPath))
			{
				return null;
			}
			string file = texPath.Replace('\\', '/');
			file = file.Substring(file.LastIndexOf('/') + 1);
			const string pre = "RM_DrawbridgeWinch_";
			return file.StartsWith(pre, System.StringComparison.Ordinal) ? file.Substring(pre.Length) : null;
		}

		/// <summary>The drum a winch of this picture shows at this rotation (0 north, 1 east, 2 south, 3 west: the east picture
		/// mirrored, flip true); false when the picture has no measured drum.</summary>
		public static bool TryGet(string picture, int rot, out Drum drum, out bool flip)
		{
			flip = rot == 3;
			drum = default;
			string facing = rot == 0 ? "north" : rot == 2 ? "south" : "east";
			return picture != null && Table.TryGetValue(picture + "/" + facing, out drum);
		}

		/// <summary>The drum's centre on screen, the winch picture drawn centred on `centre`.</summary>
		public static DrawbridgeFrameMath.P Centre(Drum d, bool flip, DrawbridgeFrameMath.P centre)
		{
			return new DrawbridgeFrameMath.P { X = centre.X + (flip ? -1 : 1) * (d.U - 0.5) * DrawSize, Z = centre.Z + (d.V - 0.5) * DrawSize };
		}

		/// <summary>Where the line toward `toward` (its pulley) leaves the drum: the top of a drum seen across its axis; on a drum
		/// seen end on, the tangent point on the rim that lies higher on screen (the line leaves over the top), or the top when the
		/// pulley stands inside the rim.</summary>
		public static DrawbridgeFrameMath.P Anchor(Drum d, bool flip, DrawbridgeFrameMath.P centre, DrawbridgeFrameMath.P toward)
		{
			DrawbridgeFrameMath.P c = Centre(d, flip, centre);
			double r = d.R * DrawSize;
			DrawbridgeFrameMath.P top = new DrawbridgeFrameMath.P { X = c.X, Z = c.Z + r };
			if (!d.EndOn)
			{
				return top;
			}
			double dx = toward.X - c.X, dz = toward.Z - c.Z, dist = System.Math.Sqrt(dx * dx + dz * dz);
			if (dist <= r + 1e-9)
			{
				return top;
			}
			double baseAng = System.Math.Atan2(dz, dx), alpha = System.Math.Acos(r / dist);
			DrawbridgeFrameMath.P a = new DrawbridgeFrameMath.P { X = c.X + r * System.Math.Cos(baseAng + alpha), Z = c.Z + r * System.Math.Sin(baseAng + alpha) };
			DrawbridgeFrameMath.P b = new DrawbridgeFrameMath.P { X = c.X + r * System.Math.Cos(baseAng - alpha), Z = c.Z + r * System.Math.Sin(baseAng - alpha) };
			return a.Z >= b.Z ? a : b;
		}
	}
}
