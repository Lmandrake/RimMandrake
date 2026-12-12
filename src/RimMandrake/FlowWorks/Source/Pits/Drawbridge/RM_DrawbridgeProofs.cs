using System.Collections.Generic;
using System.Linq;
using RimWorld;
using Verse;
using Verse.AI;

namespace RimMandrake.FlowWorks.Pits
{
	/// <summary>
	/// DRAWBRIDGE_BUILD_MOAT_WITH_MANNERS: the state reads and staging northstar/drawbridge_proof.py makes through the bridge
	/// (jawa/static_call, one string in, one line out: a word, then key=value tokens). Every read goes through the mod's own
	/// code path (MakeDrawbridge, Order, the work giver, Tip, the plank job and ledger). "REFUSED: ..." = the call could not run.
	/// Bank letters are record-relative: A is the bridge record's index-0 end (DRAW reports where that is as firstAt=x,z).
	/// </summary>
	public static class RM_DrawbridgeProofs
	{
		private static bool Cell(string s, out IntVec3 c)
		{
			c = IntVec3.Invalid;
			string[] p = (s ?? "").Split(',');
			if (p.Length != 2 || !int.TryParse(p[0], out int x) || !int.TryParse(p[1], out int z))
			{
				return false;
			}
			c = new IntVec3(x, 0, z);
			return true;
		}

		private static string Xz(IntVec3 c) => c.x + "," + c.z;

		private static Pawn PawnById(Map map, string id)
		{
			return map != null && int.TryParse(id, out int n) ? map.mapPawns.AllPawnsSpawned.FirstOrDefault(x => x.thingIDNumber == n) : null;
		}

		/// <summary>The drawbridge leaf holding the deck square at c (false off a leaf).</summary>
		private static bool LeafAt(Map map, IntVec3 c, out SuspensionBridgeRecord r, out DrawbridgeLeaf l)
		{
			l = null;
			r = map == null || !c.InBounds(map) ? null : RM_MapComponent_SuspensionBridges.Of(map)?.RecordAt(c);
			if (r == null || !r.IsDrawbridge || !r.TryIndexOf(c, out _, out int i))
			{
				return false;
			}
			l = RM_Drawbridges.LeafOf(r, i);
			return l != null;
		}

		private static string NoSpaces(string s) => (s ?? "-").Replace(' ', '_');

		/// <summary>"x,z" (a deck square): what the leaf's readout says of its travel and its worker (RM_Drawbridges.OrderStatusLine),
		/// the one order button's label and why it is disabled ('-': enabled), and the power line.
		/// 'ORDERLINE line | label | refusal | power line'.</summary>
		public static string ProofOrderLine(string arg)
		{
			Map map = Find.CurrentMap;
			if (map == null || !Cell(arg ?? "", out IntVec3 c) || !(RM_MapComponent_SuspensionBridges.Of(map)?.RecordAt(c) is SuspensionBridgeRecord r)
				|| !r.TryIndexOf(c, out _, out int i) || !(RM_Drawbridges.LeafOf(r, i) is DrawbridgeLeaf l))
			{
				return "REFUSED: arg must be x,z of a drawbridge deck square";
			}
			bool winch = RM_Drawbridges.HasWinch(l);
			return "ORDERLINE " + (RM_Drawbridges.OrderStatusLine(map, r, l) ?? "none") + " | " + RM_DrawbridgeMath.OrderLabel(RM_DrawbridgeMath.OneOrderRaises(l.targetRaised))
				+ " | " + (RM_DrawbridgeMath.OrderRefusal(RM_DrawbridgeSettings.drawbridgesEnabled, l.held, winch) ?? "-")
				+ " | " + RM_DrawbridgeMath.PowerLine(winch, RM_Drawbridges.AnyWinchPowered(r));
		}


		/// <summary>DRAWBRIDGE_BUILD_ONE_DRAG_DOES_IT_ALL: "x1,z1;x2,z2;timber|steel[;other]": the production drawbridge button's
		/// drag (Designator_Drawbridge_*.ProofDesignate, god mode so the parts are built at once) from x1,z1 to x2,z2, the mouse
		/// going down on x1,z1; 'other' = Q/E (the winch on the other side). Then reads what the one drag made: per leaf its hinge
		/// bank and whether a spawned winch house stands on its planned square AND is linked to it; the gates on the map that
		/// stand beside a hinge anchor of this bridge.
		/// hingeAt is each leaf's hinge anchor square (lane 0), so a row can ask "the bank the drag started on" without knowing
		/// which end the record numbers from.
		/// → "ONEDRAG ok=b leaves=N hinges=A,B hingeAt=x,z|x,z winches=N linked=N winchAt=x,z|x,z gates=N reason=..."</summary>
		public static string ProofOneDrag(string arg)
		{
			Map map = Find.CurrentMap;
			string[] a = (arg ?? "").Split(';');
			if (map == null || a.Length < 3 || !Cell(a[0], out IntVec3 c1) || !Cell(a[1], out IntVec3 c2) || (a[2] != "timber" && a[2] != "steel"))
			{
				return "REFUSED: arg must be x1,z1;x2,z2;timber|steel[;other][;<Look>] on the current map";
			}
			string Fail(string why, int leaves = 0) => "ONEDRAG ok=False leaves=" + leaves + " hinges=- hingeAt=- winches=0 linked=0 winchAt=- gates=0 reason=" + NoSpaces(why);
			Designator_Drawbridge des = a[2] == "steel" ? (Designator_Drawbridge)new Designator_Drawbridge_Steel() : new Designator_Drawbridge_Timber();
			bool other = false;
			for (int i = 3; i < a.Length; i++)
			{
				if (Machinery.PipeStyles.IsLook(a[i]))
				{
					Machinery.PipeLook.Core.Pick(des, a[i]);
				}
				else
				{
					other |= a[i] == "other";
				}
			}
			bool was = DebugSettings.godMode;
			DebugSettings.godMode = true;
			string reason;
			try
			{
				reason = des.ProofDesignate(CellRect.FromLimits(c1, c2).Cells.ToList(), c1, other);
			}
			finally
			{
				DebugSettings.godMode = was;
			}
			if (reason != null)
			{
				return Fail(reason);
			}
			SuspensionBridgeRecord r = RM_MapComponent_SuspensionBridges.Of(map)?.RecordAt(c1);
			if (r == null || !r.IsDrawbridge)
			{
				return Fail("the drag placed no drawbridge record at " + Xz(c1));
			}
			int winches = 0, linked = 0, gates = 0;
			List<string> at = new List<string>();
			foreach (DrawbridgeLeaf l in r.leaves)
			{
				Building_DrawbridgeWinch w = l.plannedWinch.IsValid ? l.plannedWinch.GetFirstThing<Building_DrawbridgeWinch>(map) : null;
				if (w != null)
				{
					winches++;
					at.Add(Xz(w.Position));
					if (l.winch == w)
					{
						linked++;
					}
				}
				int gi = RM_DrawbridgePackageMath.GateIndex(l.Span);
				for (int lane = 0; lane < r.width; lane++)
				{
					IntVec3 g = r.Cell(lane, gi);
					if (g.InBounds(map) && g.GetThingList(map).Any(t => t.def == RM_DrawbridgeDefOf.RM_DrawbridgeGate))
					{
						gates++;
					}
				}
			}
			return "ONEDRAG ok=True leaves=" + r.leaves.Count + " hinges=" + string.Join(",", r.leaves.Select(l => l.hingeAtFirst ? "A" : "B"))
				+ " hingeAt=" + string.Join("|", r.leaves.Select(l => Xz(r.Cell(0, RM_DrawbridgePackageMath.HingeAnchorIndex(l.Span)))))
				+ " winches=" + winches + " linked=" + linked + " winchAt=" + (at.Count > 0 ? string.Join("|", at) : "-") + " gates=" + gates + " reason=-";
		}

		/// <summary>"x1,z1;x2,z2;timber|steel;A|B[;winch]": RM_SuspensionProofs.ProofBuild (god) over the rectangle, then
		/// MakeDrawbridge with the colony bank A (record index 0) or B; 'winch' spawns one player winch house per leaf on the
		/// square beyond its hinge anchor (lane 0), linked by its own SpawnSetup (LinkWinch). A winch square holding a building
		/// is refused, never wiped (items and pawns there are moved aside).
		/// → "DRAW ok=b leaves=N tier=T hinges=A,B winchAt=x,z|x,z firstAt=x,z reason=..."</summary>
		public static string ProofMakeDrawbridge(string arg)
		{
			Map map = Find.CurrentMap;
			string[] a = (arg ?? "").Split(';');
			if (map == null || a.Length < 4 || !Cell(a[0], out IntVec3 c1) || !Cell(a[1], out IntVec3 c2)
				|| (a[2] != "timber" && a[2] != "steel") || (a[3] != "A" && a[3] != "B"))
			{
				return "REFUSED: arg must be x1,z1;x2,z2;timber|steel;A|B[;winch] on the current map";
			}
			string tier = a[2];
			bool winch = a.Length > 4 && a[4] == "winch";
			string Fail(string why, int leaves = 0) => "DRAW ok=False leaves=" + leaves + " tier=" + tier + " hinges=- winchAt=- firstAt=- reason=" + NoSpaces(why);
			string build = RM_SuspensionProofs.ProofBuild(a[0] + ";" + a[1] + ";" + tier + ";god");
			if (!build.StartsWith("BUILD ok=True"))
			{
				return Fail("build:" + build);
			}
			RM_MapComponent_SuspensionBridges comp = RM_MapComponent_SuspensionBridges.Of(map);
			SuspensionBridgeRecord r = CellRect.FromLimits(c1, c2).Cells.Select(c => comp?.RecordAt(c)).FirstOrDefault(x => x != null);
			if (r == null)
			{
				return Fail("no bridge record in the rectangle");
			}
			if (!RM_Drawbridges.MakeDrawbridge(r, a[3] == "A", out string why))
			{
				return Fail(why);
			}
			List<string> at = new List<string>();
			if (winch)
			{
				ThingDef def = tier == "steel" ? RM_DrawbridgeDefOf.RM_DrawbridgeWinch_Steel : RM_DrawbridgeDefOf.RM_DrawbridgeWinch_Timber;
				foreach (DrawbridgeLeaf l in r.leaves)
				{
					IntVec3 c = r.Cell(0, l.hingeAtFirst ? -1 : r.length);
					if (!c.InBounds(map) || c.GetEdifice(map) != null)
					{
						return Fail("winch square " + Xz(c) + " is off the map or built on", r.leaves.Count);
					}
					Thing w = ThingMaker.MakeThing(def);
					w.SetFaction(Faction.OfPlayer);
					GenSpawn.Spawn(w, c, map, WipeMode.VanishOrMoveAside);
					if (l.winch != w)
					{
						return Fail("winch at " + Xz(c) + " did not link to its leaf", r.leaves.Count);
					}
					at.Add(Xz(c));
				}
			}
			return "DRAW ok=True leaves=" + r.leaves.Count + " tier=" + tier + " hinges=" + string.Join(",", r.leaves.Select(l => l.hingeAtFirst ? "A" : "B"))
				+ " winchAt=" + (at.Count > 0 ? string.Join("|", at) : "-") + " firstAt=" + Xz(r.Cell(0, 0)) + " reason=-";
		}

		/// <summary>"x,z" (a deck square): that leaf's saved state. → "LEAF leaf=k/n progress=P full=F target=raised|lowered
		/// raised=a/b held=b winch=b powered=b self=b hold=b auto=b tip=b hinge=A|B version=V standing=a/b" (powered: this
		/// leaf's winch; self: it moves by itself, a winch of its bridge has power; hold: raised in peace stays up);
		/// "LEAF none" off a leaf (an off-map square included).</summary>
		public static string ProofLeaf(string arg)
		{
			Map map = Find.CurrentMap;
			if (map == null || !Cell(arg, out IntVec3 c))
			{
				return "REFUSED: arg must be x,z on the current map";
			}
			if (!LeafAt(map, c, out SuspensionBridgeRecord r, out DrawbridgeLeaf l))
			{
				return "LEAF none";
			}
			int full = RM_Drawbridges.FullTicks(r, l);
			int up = 0;
			for (int i = l.first; i <= l.last; i++)
			{
				if (RM_DrawbridgeMath.IsRaised(l.Span, i, l.progress, full))
				{
					up++;
				}
			}
			bool hasWinch = l.winch != null && l.winch.Spawned;
			// ISLAND_RAIDERS_NEVER_CROSS_LOWERED_LEAF: a collapsed leaf still read "progress 0, lowered"; count what stands.
			int standing = 0, squares = 0;
			for (int i = l.first; i <= l.last; i++)
			{
				for (int lane = 0; lane < r.width; lane++)
				{
					squares++;
					IntVec3 at = r.Cell(lane, i);
					if (at.InBounds(map) && at.GetFirstThing<Building_SuspensionDeck>(map) != null)
					{
						standing++;
					}
				}
			}
			return "LEAF leaf=" + (r.leaves.IndexOf(l) + 1) + "/" + r.leaves.Count + " progress=" + l.progress + " full=" + full
				+ " target=" + (l.targetRaised ? "raised" : "lowered") + " raised=" + up + "/" + l.Span.Length + " held=" + l.held
				+ " winch=" + hasWinch + " powered=" + (hasWinch && l.winch.Powered)
				+ " self=" + RM_DrawbridgeMath.MovesByItself(hasWinch, RM_Drawbridges.AnyWinchPowered(r)) + " hold=" + l.holdRaised + " auto=" + l.autoLowering
				+ " tip=" + l.tipCommitted + " hinge=" + (l.hingeAtFirst ? "A" : "B") + " version=" + l.version
				+ " standing=" + standing + "/" + squares;
		}

		/// <summary>"x,z" (a square of a drawbridge): what its own art code draws now, through the calls the print and the draw make
		/// (LookOf, DrawbridgeArtPaths.Frame and ShoreLayersFor with the Mod Setting, LeafUp, the winch house's own Graphic). For
		/// sc_drawbridge_shores (bar drawbridge_clean_shores_and_looks). A part's picture reads its path, "missing:path" when no
		/// such texture is installed, "-" when there is none. → "DRAWART tier=T look=L|- picked=L|- clean=b pad=b footing=b
		/// ink=b gatePanel=b leaf=P winch=P frame=P edge=P moor=P"; "DRAWART none" off a drawbridge.</summary>
		public static string ProofArt(string arg)
		{
			Map map = Find.CurrentMap;
			if (map == null || !Cell(arg, out IntVec3 c))
			{
				return "REFUSED: arg must be x,z on the current map";
			}
			SuspensionBridgeRecord r = c.InBounds(map) ? RM_MapComponent_SuspensionBridges.Of(map)?.RecordAt(c) : null;
			if (r == null || !r.IsDrawbridge)
			{
				return "DRAWART none";
			}
			string look = RM_DrawbridgeArt.LookOf(r);
			DrawbridgeArtPaths.FrameArt art = DrawbridgeArtPaths.Frame(r.tier, look);
			DrawbridgeArtPaths.ShoreLayers shore = DrawbridgeArtPaths.ShoreLayersFor(RM_DrawbridgeSettings.cleanShores);
			string Has(string p) => p == null ? "-" : RM_DrawbridgeArt.MatOrNull(p) != null ? p : "missing:" + p;
			RM_DrawbridgeArt.LeafUp(r.tier, look, RM_DrawbridgeArt.LeafView.Face, out string leaf);
			Building_DrawbridgeWinch w = r.leaves.Select(l => l.winch).FirstOrDefault(x => x != null && x.Spawned);
			string winch = w?.Graphic?.path;
			return "DRAWART tier=" + r.tier + " look=" + (look ?? "-") + " picked=" + (r.look ?? "-") + " clean=" + RM_DrawbridgeSettings.cleanShores
				+ " pad=" + shore.Pad + " footing=" + shore.Footing + " ink=" + shore.Ink + " gatePanel=" + shore.GatePanel
				+ " leaf=" + (leaf ?? "-") + " winch=" + (winch ?? "-") + " frame=" + Has(art.PostLeft.Path) + " edge=" + Has(art.PostEdge.Path)
				+ " moor=" + Has(art.Moor.Path);
		}

		/// <summary>"x,z;raise|lower[;instant]": RM_Drawbridges.DevSetTarget. 'instant' (staging only, never a claim) also sets
		/// the progress to the target and runs what one drive step runs there: the production Tip (once per raise), Apply and
		/// Fall. → "DEVSET target=raised|lowered progress=N"</summary>
		public static string ProofDevSet(string arg)
		{
			Map map = Find.CurrentMap;
			string[] a = (arg ?? "").Split(';');
			if (map == null || a.Length < 2 || !Cell(a[0], out IntVec3 c) || (a[1] != "raise" && a[1] != "lower"))
			{
				return "REFUSED: arg must be x,z;raise|lower[;instant]";
			}
			if (!LeafAt(map, c, out SuspensionBridgeRecord r, out DrawbridgeLeaf l))
			{
				return "REFUSED: not a drawbridge leaf square";
			}
			bool raise = a[1] == "raise";
			RM_Drawbridges.DevSetTarget(l, raise);
			if (a.Length > 2 && a[2] == "instant")
			{
				l.progress = raise ? RM_Drawbridges.FullTicks(r, l) : 0;
				List<Pawn> fallers = null;
				if (l.progress > 0 && !l.tipCommitted)
				{
					fallers = RM_Drawbridges.Tip(map, r, l);
					l.tipCommitted = true;
				}
				if (l.progress == 0)
				{
					l.tipCommitted = false;
				}
				RM_Drawbridges.Apply(map, r, l);
				if (fallers != null && fallers.Count > 0)
				{
					RM_Drawbridges.Fall(map, r, fallers);
				}
			}
			return "DEVSET target=" + (l.targetRaised ? "raised" : "lowered") + " progress=" + l.progress;
		}

		/// <summary>"x,z;raise|lower[;now]": RM_Drawbridges.Order (the one button's action; it sets the target at once, so 'now'
		/// adds nothing since 2026-12-12 and is accepted for the older scenes). → "ORDER hold=b locked=b target=raised|lowered held=b"</summary>
		public static string ProofOrder(string arg)
		{
			Map map = Find.CurrentMap;
			string[] a = (arg ?? "").Split(';');
			if (map == null || a.Length < 2 || !Cell(a[0], out IntVec3 c) || (a[1] != "raise" && a[1] != "lower"))
			{
				return "REFUSED: arg must be x,z;raise|lower[;now]";
			}
			if (!LeafAt(map, c, out SuspensionBridgeRecord r, out DrawbridgeLeaf l))
			{
				return "REFUSED: not a drawbridge leaf square";
			}
			RM_Drawbridges.Order(map, r, l, a[1] == "raise");
			return "ORDER hold=" + l.holdRaised + " locked=" + (RM_Drawbridges.FreeHostileCount(map, true) > 0)
				+ " target=" + (l.targetRaised ? "raised" : "lowered") + " held=" + l.held;
		}

		/// <summary>"x,z;on|off": his Hold on the leaf (the toggle's action). → "HELD held=b progress=P target=raised|lowered"</summary>
		public static string ProofHold(string arg)
		{
			Map map = Find.CurrentMap;
			string[] a = (arg ?? "").Split(';');
			if (map == null || a.Length != 2 || !Cell(a[0], out IntVec3 c) || (a[1] != "on" && a[1] != "off"))
			{
				return "REFUSED: arg must be x,z;on|off";
			}
			if (!LeafAt(map, c, out _, out DrawbridgeLeaf l))
			{
				return "REFUSED: not a drawbridge leaf square";
			}
			l.held = a[1] == "on";
			return "HELD held=" + l.held + " progress=" + l.progress + " target=" + (l.targetRaised ? "raised" : "lowered");
		}

		/// <summary>"x,z": click the one order button of that leaf as the player does (its label, then its action when enabled);
		/// → "CLICK label=Raise|Lower disabled=reason|- target=raised|lowered"</summary>
		public static string ProofClickOrder(string arg)
		{
			Map map = Find.CurrentMap;
			if (map == null || !Cell(arg ?? "", out IntVec3 c) || !LeafAt(map, c, out SuspensionBridgeRecord r, out DrawbridgeLeaf l))
			{
				return "REFUSED: arg must be x,z of a drawbridge deck square";
			}
			Command_Action order = RM_Drawbridges.Gizmos(map, r, l).OfType<Command_Action>().FirstOrDefault();
			if (order == null)
			{
				return "REFUSED: the leaf shows no order button";
			}
			string label = order.defaultLabel;
			if (!order.Disabled)
			{
				order.action();
			}
			return "CLICK label=" + label + " disabled=" + (order.Disabled ? NoSpaces(order.disabledReason) : "-") + " target=" + (l.targetRaised ? "raised" : "lowered");
		}

		/// <summary>"x,z": click that point as the player does (RM_SubmergeDraw.ProofSelectAt: the first selectable thing under the
		/// mouse) and read the selected thing's gizmos (his walk of 2026-12-12: the Railings switch and the one order anywhere on
		/// the bridge). → "GIZMOS sel=defName|none labels=a|b|c" (spaces as _; a disabled one ends "!reason")</summary>
		public static string ProofGizmosAt(string arg)
		{
			RimMandrake.FlowWorks.RM_SubmergeDraw.ProofSelectAt(arg);
			Thing t = Find.Selector.SingleSelectedThing;
			if (t == null)
			{
				return "GIZMOS sel=none labels=-";
			}
			List<string> labels = new List<string>();
			foreach (Gizmo g in t.GetGizmos())
			{
				if (g is Command cmd)
				{
					labels.Add(NoSpaces(cmd.LabelCap.ToString()) + (cmd.Disabled ? "!" + NoSpaces(cmd.disabledReason) : ""));
				}
			}
			return "GIZMOS sel=" + t.def.defName + " labels=" + (labels.Count == 0 ? "-" : string.Join("|", labels));
		}

		/// <summary>"pawnId;x,z": would that pawn get a job working that leaf? The loaded WorkGiver_Drawbridge asked as its
		/// scanner asks: each work spot (the winch house, then the far anchor) the pawn can reach, JobOnThing forced.
		/// → "WORK job=b spot=winch|far|none raise=b why=-|no_order|unreachable_winch|refused_at_far|..."</summary>
		public static string ProofWorkJob(string arg)
		{
			Map map = Find.CurrentMap;
			string[] a = (arg ?? "").Split(';');
			Pawn p = a.Length == 2 ? PawnById(map, a[0]) : null;
			if (p == null || !Cell(a[1], out IntVec3 c))
			{
				return "REFUSED: arg must be pawnId;x,z";
			}
			if (!LeafAt(map, c, out SuspensionBridgeRecord r, out DrawbridgeLeaf l))
			{
				return "REFUSED: not a drawbridge leaf square";
			}
			WorkGiver_Drawbridge giver = DefDatabase<WorkGiverDef>.AllDefsListForReading
				.FirstOrDefault(d => d.giverClass == typeof(WorkGiver_Drawbridge))?.Worker as WorkGiver_Drawbridge;
			if (giver == null)
			{
				return "REFUSED: no WorkGiverDef uses WorkGiver_Drawbridge";
			}
			bool needs = WorkGiver_Drawbridge.NeedsHands(r, l, out bool raise);
			if (!needs)
			{
				return "WORK job=False spot=none raise=" + raise + " why=no_order";
			}
			List<string> why = new List<string>();
			foreach ((Thing spot, string name) in new (Thing, string)[] { (l.winch, "winch"), (WorkGiver_Drawbridge.FarAnchor(map, r, l), "far") })
			{
				if (spot == null || !spot.Spawned)
				{
					why.Add("no_" + name);
					continue;
				}
				if (!p.CanReach(spot, giver.PathEndMode, Danger.Deadly))
				{
					why.Add("unreachable_" + name);
					continue;
				}
				if (giver.JobOnThing(p, spot, true) != null)
				{
					return "WORK job=True spot=" + name + " raise=" + raise + " why=-";
				}
				why.Add("refused_at_" + name);
			}
			return "WORK job=False spot=none raise=" + raise + " why=" + string.Join(",", why);
		}

		/// <summary>"x,z;on|off": the leaf's winch house's CompPowerTrader.PowerOn forced and held (the drive re-asserts it
		/// every step, and it is saved). → "POWER powered=b winch=b"</summary>
		public static string ProofWinchPower(string arg)
		{
			Map map = Find.CurrentMap;
			string[] a = (arg ?? "").Split(';');
			if (map == null || a.Length != 2 || !Cell(a[0], out IntVec3 c) || (a[1] != "on" && a[1] != "off"))
			{
				return "REFUSED: arg must be x,z;on|off";
			}
			if (!LeafAt(map, c, out _, out DrawbridgeLeaf l))
			{
				return "REFUSED: not a drawbridge leaf square";
			}
			Building_DrawbridgeWinch w = l.winch != null && l.winch.Spawned ? l.winch : null;
			if (w == null)
			{
				return "POWER powered=False winch=False";
			}
			w.proofPower = a[1] == "on" ? 1 : 2;
			w.HoldProofPower();
			return "POWER powered=" + w.Powered + " winch=True";
		}

		/// <summary>"x,z;on|off": the leaf's winch house made unbreakable (no damage reaches it) or breakable again, for a
		/// control. → "HOLD held=b winch=b hp=n/max"</summary>
		public static string ProofWinchHold(string arg)
		{
			Map map = Find.CurrentMap;
			string[] a = (arg ?? "").Split(';');
			if (map == null || a.Length != 2 || !Cell(a[0], out IntVec3 c) || (a[1] != "on" && a[1] != "off"))
			{
				return "REFUSED: arg must be x,z;on|off";
			}
			if (!LeafAt(map, c, out _, out DrawbridgeLeaf l))
			{
				return "REFUSED: not a drawbridge leaf square";
			}
			Building_DrawbridgeWinch w = l.winch != null && l.winch.Spawned ? l.winch : null;
			if (w == null)
			{
				return "HOLD held=False winch=False hp=0/0";
			}
			w.proofUnbreakable = a[1] == "on";
			return "HOLD held=" + w.proofUnbreakable + " winch=True hp=" + w.HitPoints + "/" + w.MaxHitPoints;
		}

		/// <summary>"x,z" (a winch house's square): despawn it WITHOUT destroying, as GravshipUtility.GenerateGravship does to
		/// every ship thing (DestroyMode.WillReplace), then discard it (it flew away). The production loss hook is the winch's
		/// own DeSpawn. → "DESPAWN ok=T|F linkedBefore=T|F linkedAfter=T|F"</summary>
		public static string ProofWinchDespawn(string arg)
		{
			Map map = Find.CurrentMap;
			if (map == null || !Cell(arg, out IntVec3 c) || !c.InBounds(map))
			{
				return "REFUSED: arg must be x,z (a winch house square) on the current map";
			}
			Building_DrawbridgeWinch w = c.GetThingList(map).OfType<Building_DrawbridgeWinch>().FirstOrDefault();
			if (w == null)
			{
				return "DESPAWN ok=False linkedBefore=False linkedAfter=False";
			}
			bool before = RM_Drawbridges.LeafOfWinch(w, out _, out DrawbridgeLeaf l);
			w.DeSpawn(DestroyMode.WillReplace);
			bool after = l != null && l.winch == w;
			if (!w.Destroyed)
			{
				w.Destroy(DestroyMode.Vanish);
			}
			return "DESPAWN ok=True linkedBefore=" + before + " linkedAfter=" + after;
		}

		/// <summary>"x,z": the production tip plan for that leaf if it left its seat now (Tip with a preview: nobody moved).
		/// → "PREVIEW riders=N land=L fall=F free=S" (free = legal landing squares on the hinge bank within TipReach)</summary>
		public static string ProofTipPreview(string arg)
		{
			Map map = Find.CurrentMap;
			if (map == null || !Cell(arg, out IntVec3 c))
			{
				return "REFUSED: arg must be x,z on the current map";
			}
			if (!LeafAt(map, c, out SuspensionBridgeRecord r, out DrawbridgeLeaf l))
			{
				return "REFUSED: not a drawbridge leaf square";
			}
			int[] pv = new int[4];
			RM_Drawbridges.Tip(map, r, l, pv);
			return "PREVIEW riders=" + pv[0] + " land=" + pv[1] + " fall=" + pv[2] + " free=" + pv[3];
		}

		/// <summary>"pawnId;lipx,z;farx,z": give the pawn an RM_RaidPlank (unless it carries one) and start the production
		/// PlankJob over that line. → "GIVE ok=b job=defName|- plank=thingId reserved=b" (reserved: the ledger already holds a
		/// laid plank on this line)</summary>
		public static string ProofGivePlank(string arg)
		{
			Map map = Find.CurrentMap;
			string[] a = (arg ?? "").Split(';');
			Pawn p = a.Length == 3 ? PawnById(map, a[0]) : null;
			if (p == null || !Cell(a[1], out IntVec3 lip) || !Cell(a[2], out IntVec3 far) || p.inventory == null || p.jobs == null)
			{
				return "REFUSED: arg must be pawnId;lipx,z;farx,z (a spawned pawn with an inventory)";
			}
			if (!RM_RaidPlanks.LineOf(map, lip, far, out List<IntVec3> cells, out int[] depths))
			{
				return "REFUSED: lip and far must be on one cardinal line on the map";
			}
			Thing plank = RM_RaidPlanks.CarriedPlank(p);
			if (plank == null)
			{
				p.inventory.innerContainer.TryAdd(ThingMaker.MakeThing(RM_DrawbridgeRaidDefOf.RM_RaidPlank));
				plank = RM_RaidPlanks.CarriedPlank(p);
			}
			long line = RM_DrawbridgeMath.PlankLedger.LineKey(map.cellIndices.CellToIndex(lip), map.cellIndices.CellToIndex(far));
			bool reserved = !RM_RaidPlanks.LedgerOf(map).CanCommit(-1, line);
			Job job = plank == null ? null : RM_RaidPlanks.PlankJob(p, cells, depths);
			if (job != null)
			{
				p.jobs.StartJob(job, JobCondition.InterruptForced);
			}
			bool ok = job != null && p.CurJob == job;
			return "GIVE ok=" + ok + " job=" + (ok ? job.def.defName : "-") + " plank=" + (plank?.thingIDNumber.ToString() ?? "-") + " reserved=" + reserved;
		}

		/// <summary>"pawnId": drop the carried plank, then end the pawn's job (InterruptForced). The plank goes first so the
		/// pawn's next think cannot take the same lay job straight back. → "INT ended=b dropped=b"</summary>
		public static string ProofInterrupt(string arg)
		{
			Map map = Find.CurrentMap;
			Pawn p = PawnById(map, arg);
			if (p == null || p.jobs == null)
			{
				return "REFUSED: arg must be a spawned pawn's id";
			}
			Job was = p.CurJob;
			Thing plank = RM_RaidPlanks.CarriedPlank(p);
			bool dropped = plank != null && p.inventory.innerContainer.TryDrop(plank, p.Position, map, ThingPlaceMode.Near, out _);
			if (p.CurJob == was && was != null)
			{
				p.jobs.EndCurrentJob(JobCondition.InterruptForced);
			}
			return "INT ended=" + (was != null && p.CurJob != was) + " dropped=" + dropped;
		}

		/// <summary>"lipx,z;farx,z": what is laid over that line. → "PLEDGER crossings=N laidCells=K reserved=0|1" (crossings:
		/// raid-plank bridge records whose two ends are this line's; laidCells: laid plank squares between the ends; reserved:
		/// the map's PlankLedger holds the line as laid)</summary>
		public static string ProofPlankLedger(string arg)
		{
			Map map = Find.CurrentMap;
			string[] a = (arg ?? "").Split(';');
			if (map == null || a.Length != 2 || !Cell(a[0], out IntVec3 lip) || !Cell(a[1], out IntVec3 far)
				|| !RM_RaidPlanks.LineOf(map, lip, far, out List<IntVec3> cells, out _))
			{
				return "REFUSED: arg must be lipx,z;farx,z on one cardinal line on the map";
			}
			int crossings = 0;
			foreach (SuspensionBridgeRecord r in RM_MapComponent_SuspensionBridges.Of(map)?.Bridges ?? new List<SuspensionBridgeRecord>())
			{
				IntVec3 e0 = r.Cell(0, 0), e1 = r.Cell(0, r.length - 1);
				if (r.raidPlank && ((e0 == lip && e1 == far) || (e0 == far && e1 == lip)))
				{
					crossings++;
				}
			}
			int laid = 0;
			for (int i = 1; i < cells.Count - 1; i++)
			{
				laid += cells[i].GetThingList(map).Count(t => t.def == RM_DrawbridgeRaidDefOf.RM_RaidPlank_Laid);
			}
			long line = RM_DrawbridgeMath.PlankLedger.LineKey(map.cellIndices.CellToIndex(lip), map.cellIndices.CellToIndex(far));
			return "PLEDGER crossings=" + crossings + " laidCells=" + laid + " reserved=" + (RM_RaidPlanks.LedgerOf(map).CanCommit(-1, line) ? 0 : 1);
		}
	}
}
