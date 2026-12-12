using System.Collections.Generic;
using System.Linq;
using HarmonyLib;
using RimWorld;
using UnityEngine;
using Verse;

namespace RimMandrake.FlowWorks.Pits
{
	/// <summary>
	/// SUSPENSION_BRIDGE_BUILD_POSTS_AT_BOTH_ENDS (construction design §1.1-§1.3, ruled model C "drag like a wall"): the build
	/// button of one suspension bridge type. Vanilla's Designator_Build answers "may this one cell take a piece?"; only the
	/// whole drag can answer "does this reach ground at both ends?", so DesignateMultiCell sees the drag and refuses it with
	/// its reason, or places an anchor on each end of every lane and deck blueprints between, and records the bridge.
	/// Registered through DesignationCategoryDef Structure's specialDesignatorClasses (Patches/Pits/RM_SuspensionBridges.xml);
	/// the deck defs set canGenerateDefaultDesignator false so vanilla makes no plain button for them.
	/// </summary>
	public abstract class Designator_SuspensionBridge : Designator_Build
	{
		protected Designator_SuspensionBridge(ThingDef deck) : base(deck)
		{
		}

		public SuspensionTier Tier => ((ThingDef)PlacingDef).GetModExtension<RM_SuspensionExtension>()?.tier ?? SuspensionTier.Timber;

		/// <summary>SUSPENSION_GRATE_BUILD_LET_THE_FIRE_UP: this button places the grated deck of its type.</summary>
		public bool Grated => ((ThingDef)PlacingDef).GetModExtension<RM_SuspensionExtension>()?.grated ?? false;

		public override bool Visible => RM_SuspensionSettings.suspensionBridgesBuildable && base.Visible;

		/// <summary>DRAWBRIDGE_BUILD_MOAT_WITH_MANNERS phase 6: this button places a drawbridge (timber or steel).</summary>
		protected virtual bool Drawbridge => false;

		public override string Desc => base.Desc + "\n\nStart on the landing, not the span: drag from the solid ground beside a dug hole, across it, to the landing on the far side: "
			+ (Drawbridge ? "1 to " + RM_SuspensionMath.DrawbridgeMaxWidth : RM_SuspensionMath.MaxWidthOf(Tier) == 1 ? "1"
				: "1 to " + RM_SuspensionMath.MaxWidthOf(Tier)) + " squares wide, at most "
			+ RM_SuspensionMath.MaxLength(Tier, RM_SuspensionSettings.suspensionLengthMultiplier)
			+ " squares between supports. To go further, restore a ground island in the hole first (Restore ground, cheap: the drag "
			+ "becomes one bridge per hole) or plan a row of towers on the hole floor, one under each square of width (very expensive). Anchors go on both ends and are built first.";

		public override AcceptanceReport CanDesignateCell(IntVec3 c)
		{
			if (!c.InBounds(Map))
			{
				return false;
			}
			if (c.Fogged(Map))
			{
				return "CannotPlaceInUndiscovered".Translate();
			}
			return true;
		}

		public override void DesignateSingleCell(IntVec3 c)
		{
			Messages.Message("Drag a suspension bridge: start on the landing (the solid ground beside a dug hole, not the span), "
				+ "drag across the hole, and end on the landing on the far side.",
				MessageTypeDefOf.RejectInput, false);
		}

		public override void DesignateMultiCell(IEnumerable<IntVec3> cells)
		{
			List<IntVec3> list = cells.ToList();
			string refusal = TryDesignate(list);
			if (refusal != null)
			{
				Messages.Message(refusal, MessageTypeDefOf.RejectInput, false);
				Finalize(false);
				return;
			}
			Finalize(true);
		}

		/// <summary>Validate the drag and place it. Null = placed; otherwise why not (nothing placed).</summary>
		public string TryDesignate(List<IntVec3> cells)
		{
			string why = PlanDragAll(cells, out List<SuspensionBridgeRecord> rs);
			if (why != null)
			{
				return why;
			}
			// SUSPENSION_ISLANDS_BUILD_TOWERS_COST_PLENTY: a drag over ground islands places one bridge per hole, all planned
			// and checked before the first is placed
			foreach (SuspensionBridgeRecord r in rs)
			{
				Place(Map, r);
				PlaceExtras(Map, r);
			}
			return null;
		}

		/// <summary>DRAWBRIDGE_BUILD_ONE_DRAG_DOES_IT_ALL: which bank the (larger) leaf hinges on. The plain bridge has none; the
		/// drawbridge buttons take the bank the drag started on.</summary>
		protected virtual bool HingeBankAtFirst(Map map, SuspensionBridgeRecord r)
		{
			return RM_Drawbridges.ColonyEndIsFirst(map, r);
		}

		/// <summary>DRAWBRIDGE_BUILD_ONE_DRAG_DOES_IT_ALL: plan the parts besides deck and anchors (null = fine, nothing to add).</summary>
		protected virtual string PlanExtras(Map map, SuspensionBridgeRecord r)
		{
			return null;
		}

		/// <summary>DRAWBRIDGE_BUILD_ONE_DRAG_DOES_IT_ALL: place the parts PlanExtras planned, after the deck is registered.</summary>
		protected virtual void PlaceExtras(Map map, SuspensionBridgeRecord r)
		{
		}

		/// <summary>Validate the drag and plan it without touching the map. Null = planned (the first, or only, bridge of the
		/// drag); otherwise why not (null).</summary>
		public string PlanDrag(List<IntVec3> cells, out SuspensionBridgeRecord planned)
		{
			string why = PlanDragAll(cells, out List<SuspensionBridgeRecord> all);
			planned = all != null && all.Count > 0 ? all[0] : null;
			return why;
		}

		/// <summary>The same, every bridge of the drag: one, or (SUSPENSION_ISLANDS_BUILD_TOWERS_COST_PLENTY) one per hole when
		/// the drag crosses restored-ground islands. Null = planned; otherwise why not (null list).</summary>
		public string PlanDragAll(List<IntVec3> cells, out List<SuspensionBridgeRecord> planned)
		{
			planned = null;
			Map map = Map;
			if (cells == null || cells.Count == 0)
			{
				return RM_SuspensionMath.ValidateDrag(null, null, Tier, RM_SuspensionSettings.suspensionLengthMultiplier);
			}
			int minX = cells.Min(c => c.x), maxX = cells.Max(c => c.x), minZ = cells.Min(c => c.z), maxZ = cells.Max(c => c.z);
			int dx = maxX - minX + 1, dz = maxZ - minZ + 1;
			HashSet<IntVec3> dragged = new HashSet<IntVec3>(cells);
			List<Rot4> axes = new List<Rot4>();
			if (dz >= dx || Drawbridge)
			{
				axes.Add(Rot4.North);
			}
			if (dx >= dz || Drawbridge)
			{
				axes.Insert(dx > dz ? 0 : axes.Count, Rot4.East);
			}
			string first = null;
			foreach (Rot4 dir in axes)
			{
				SuspensionBridgeRecord r = new SuspensionBridgeRecord
				{
					tier = Tier,
					// Side is the clockwise turn of dir: North → East (+x) so lanes count from the south-west corner; East → South
					// (-z) so they count from the north-west corner.
					origin = dir == Rot4.North ? new IntVec3(minX, 0, minZ) : new IntVec3(minX, 0, maxZ),
					dir = dir,
					length = dir == Rot4.North ? dz : dx,
					width = dir == Rot4.North ? dx : dz,
					stuff = StuffDef,
					grated = Grated,
					look = RM_SuspensionLooks.LookFor(this),
				};
				// SUSPENSION_UNDERPASS_BUILD_MIND_YOUR_HEAD: the deck's height is the ends' (surface, or one dry ledge depth: a
				// sunken bridge, setting sunkenBridges)
				int d0 = EndDepth(map, r.Cell(0, 0)), d1 = EndDepth(map, r.Cell(0, r.length - 1));
				r.deckNotches = RM_SuspensionMath.DeckNotchesFor(d0, d1, RM_SuspensionSettings.sunkenBridges);
				if (r.deckNotches < 0)
				{
					// RIMMANDRAKE_SAY_FLOWWORKS_BRIDGE_DRAG_STARTS_ON_THE_LANDING: one end in the hole is a drag begun on the span
					first = first ?? RM_SuspensionMath.EndsRefusal(d0, d1);
					continue;
				}
				string why = Plan(map, r, dragged, out List<SuspensionBridgeRecord> pieces);
				// DRAWBRIDGE_BUILD_MOAT_WITH_MANNERS phase 6: a drawbridge button cuts the planned bridge into leaves (no towers,
				// no longer than one leaf of its material: his rulings of 2026-11-03), the leaf hinged on the home bank
				// DRAWBRIDGE_BUILD_ONE_DRAG_DOES_IT_ALL: hinged on the bank the drag started from, with its winch houses and gates
				if (why == null && Drawbridge && !RM_Drawbridges.MakeDrawbridge(r, HingeBankAtFirst(map, r), out string dwhy))
				{
					why = "Not a drawbridge: " + dwhy + ".";
				}
				if (why == null)
				{
					foreach (SuspensionBridgeRecord p in pieces)
					{
						why = why ?? PlanExtras(map, p);
					}
				}
				if (why == null)
				{
					planned = pieces;
					return null;
				}
				first = first ?? why;
			}
			return first;
		}

		/// <summary>Classify every square of the planned bridge and run the rules (RM_SuspensionMath.ValidateDrag), then the
		/// vanilla per-square placement check for each anchor and deck blueprint. SUSPENSION_ISLANDS_BUILD_TOWERS_COST_PLENTY:
		/// a plain bridge is cut at restored-ground islands (RM_SuspensionMath.SplitAtIslands) into <paramref name="pieces"/>,
		/// each checked on its own; <paramref name="r"/> itself is the one piece when there is no island (a drawbridge never
		/// splits).</summary>
		private string Plan(Map map, SuspensionBridgeRecord r, HashSet<IntVec3> dragged, out List<SuspensionBridgeRecord> pieces)
		{
			pieces = null;
			List<IList<SpanGround>> lanes = new List<IList<SpanGround>>();
			List<ICollection<int>> towers = new List<ICollection<int>>();
			for (int lane = 0; lane < r.width; lane++)
			{
				List<SpanGround> g = new List<SpanGround>();
				HashSet<int> t = new HashSet<int>();
				for (int i = 0; i < r.length; i++)
				{
					IntVec3 c = r.Cell(lane, i);
					g.Add(dragged.Contains(c) ? Classify(map, c, r.deckNotches) : SpanGround.Blocked);
					if (i > 0 && i < r.length - 1 && c.InBounds(map) && RM_MapComponent_SuspensionBridges.TowerAt(map, c))
					{
						t.Add(i);
					}
				}
				lanes.Add(g);
				towers.Add(t);
			}
			float mult = RM_SuspensionSettings.suspensionLengthMultiplier;
			List<SuspensionBridgeRecord> list = new List<SuspensionBridgeRecord>();
			if (Drawbridge)
			{
				// a drawbridge stands on no tower at all, neither a full row nor one alone (CanBeDrawbridge says the same after
				// placing); refused here first, or ValidateDrag would answer with the plain bridge's one-tower-per-row reason
				if (RM_SuspensionMath.UnionTowers(towers).Count > 0)
				{
					return RM_DrawbridgeMath.TowerOnDrawbridgeRefused;
				}
				// a drawbridge is 1 to DrawbridgeMaxWidth wide and never splits
				string dwhy = RM_SuspensionMath.ValidateDrag(lanes, towers, r.tier, mult, RM_SuspensionMath.DrawbridgeMaxWidth);
				if (dwhy != null)
				{
					return dwhy;
				}
				r.towers = new List<int>();
				list.Add(r);
			}
			else
			{
				if (lanes.Count > RM_SuspensionMath.MaxWidthOf(r.tier))
				{
					return RM_SuspensionMath.ValidateDrag(lanes, towers, r.tier, mult);
				}
				// SUSPENSION_TOWER_TUNE_NO_CHIPS_IN_STONE: a tower holds one row; only a square towered on every row is a support
				string twhy = RM_SuspensionMath.PartialTowerRefusal(towers);
				if (twhy != null)
				{
					return twhy;
				}
				HashSet<int> all = RM_SuspensionMath.FullWidthTowers(towers);
				List<int[]> split = RM_SuspensionMath.SplitAtIslands(lanes, out string iwhy);
				if (split == null)
				{
					return iwhy;
				}
				for (int k = 0; k < split.Count; k++)
				{
					int from = split[k][0], to = split[k][1];
					HashSet<int> t = RM_SuspensionMath.SliceTowers(all, from, to);
					string pwhy = RM_SuspensionMath.ValidateDrag(RM_SuspensionMath.Slice(lanes, from, to), new List<ICollection<int>> { t },
						r.tier, mult);
					if (pwhy != null)
					{
						return split.Count == 1 ? pwhy : "Bridge " + (k + 1) + " of " + split.Count + ": " + pwhy;
					}
					SuspensionBridgeRecord p = split.Count == 1 ? r : PieceOf(r, from, to);
					p.towers = t.OrderBy(i => i).ToList();
					list.Add(p);
				}
			}
			foreach (SuspensionBridgeRecord p in list)
			{
				string why = PlaceableWhy(map, p);
				if (why != null)
				{
					return list.Count == 1 ? why : "Bridge " + (list.IndexOf(p) + 1) + " of " + list.Count + ": " + why;
				}
			}
			pieces = list;
			return null;
		}

		/// <summary>Drag squares [from..to] of <paramref name="r"/> as a bridge of their own (same kind, width, height, look).</summary>
		private static SuspensionBridgeRecord PieceOf(SuspensionBridgeRecord r, int from, int to)
		{
			return new SuspensionBridgeRecord
			{
				tier = r.tier,
				origin = r.Cell(0, from),
				dir = r.dir,
				length = to - from + 1,
				width = r.width,
				stuff = r.stuff,
				grated = r.grated,
				look = r.look,
				deckNotches = r.deckNotches,
			};
		}

		/// <summary>The vanilla per-square placement check for each anchor and deck blueprint of one planned bridge (null =
		/// fine).</summary>
		private static string PlaceableWhy(Map map, SuspensionBridgeRecord r)
		{
			ThingDef anchor = RM_SuspensionDefOf.AnchorOf(r.tier);
			ThingDef deck = RM_SuspensionDefOf.DeckOf(r.tier, r.grated);
			for (int lane = 0; lane < r.width; lane++)
			{
				for (int i = 0; i < r.length; i++)
				{
					bool end = i == 0 || i == r.length - 1;
					ThingDef d = end ? anchor : deck;
					Rot4 rot = end ? (i == 0 ? r.dir : r.dir.Opposite) : r.dir;
					AcceptanceReport ok = GenConstruct.CanPlaceBlueprintAt(d, r.Cell(lane, i), rot, map, false, null, null,
						d.MadeFromStuff ? r.stuff : null);
					if (!ok.Accepted)
					{
						return (end ? "Anchor" : "Deck square " + i) + (r.width > 1 ? " of row " + (lane + 1) : "") + ": "
							+ (ok.Reason.NullOrEmpty() ? "cannot be placed there." : ok.Reason);
					}
				}
			}
			return null;
		}

		/// <summary>The walking depth (notches) an END of the drag stands at: 0 on undug ground, the dug depth of a dry ledge,
		/// -1 where no anchor can stand (wet, out of the map).</summary>
		public static int EndDepth(Map map, IntVec3 c)
		{
			if (!c.InBounds(map))
			{
				return -1;
			}
			RM_MapComponent_Excavation ex = map.GetComponent<RM_MapComponent_Excavation>();
			if (ex == null || ex.ExcavatedDepthAt(c) <= 0)
			{
				return 0;
			}
			return !ex.WetAt(c) ? ex.ExcavatedDepthAt(c) : -1;
		}

		/// <summary>What one dragged square is for a surface bridge (the posts build's reading).</summary>
		public static SpanGround Classify(Map map, IntVec3 c)
		{
			return Classify(map, c, 0);
		}

		/// <summary>What one dragged square is for a deck at <paramref name="deckNotches"/>: ground an anchor stands on (the
		/// surface, or a dry ledge at exactly the deck's height), a hole a deck may cross (at least 0.5 m below the deck), or
		/// blocked.</summary>
		public static SpanGround Classify(Map map, IntVec3 c, int deckNotches)
		{
			if (!c.InBounds(map) || c.Fogged(map))
			{
				return SpanGround.Blocked;
			}
			RM_MapComponent_Excavation ex = map.GetComponent<RM_MapComponent_Excavation>();
			Building edifice = c.GetEdifice(map);
			if (RM_SuspensionMath.EdificeBlocksSpan(edifice != null, IsWreck(edifice)) || RM_SpanUtility.DeckedAt(map, c))
			{
				return SpanGround.Blocked;
			}
			foreach (Thing t in c.GetThingList(map))
			{
				if (RM_SuspensionDefOf.IsPartDef(t.def) && !RM_MapComponent_SuspensionBridges.TowerAt(map, c))
				{
					return SpanGround.Blocked;   // another bridge is planned here
				}
			}
			if (ex != null && ex.ExcavatedDepthAt(c) > 0)
			{
				bool dryClear = !ex.WetAt(c) && c.Standable(map);
				return RM_SuspensionMath.GroundFor(ex.ExcavatedDepthAt(c), deckNotches, dryClear);
			}
			if (deckNotches > 0)
			{
				return SpanGround.Blocked;   // undug ground above a sunken deck
			}
			TerrainDef terrain = c.GetTerrain(map);
			// SUSPENSION_WATERS_BUILD_MAY_BACKTRACK (Q5): natural water (a river, a lake, the sea) is crossed like a hole; the
			// deck is a building on top and nothing converts the water
			if (terrain != null && terrain.IsWater)
			{
				return RM_SuspensionWaters.Spannable(terrain) ? SpanGround.Hole : SpanGround.Blocked;
			}
			if (terrain == null || !c.Standable(map) || (ex != null && ex.DepthAt(c) > 0))
			{
				return SpanGround.Blocked;
			}
			return SpanGround.Ground;
		}

		/// <summary>A fallen suspension bridge's wreck (RM_MapComponent_SuspensionBridges.LandWreck).</summary>
		public static bool IsWreck(Thing t)
		{
			return t != null && RM_SuspensionDefOf.RM_SuspensionWreck != null && t.def == RM_SuspensionDefOf.RM_SuspensionWreck;
		}

		/// <summary>RIMMANDRAKE_LET_FLOWWORKS_BRIDGE_SPAN_OVER_RUINED_BRIDGE_SCRAP: every wreck under a planned bridge is marked for
		/// clearing (in god mode, cleared at once, as the god-mode deck is built at once), and the player is told once.</summary>
		internal static void ClearWrecksUnder(Map map, SuspensionBridgeRecord r)
		{
			List<Thing> wrecks = new List<Thing>();
			for (int lane = 0; lane < r.width; lane++)
			{
				for (int i = 0; i < r.length; i++)
				{
					foreach (Thing t in r.Cell(lane, i).GetThingList(map))
					{
						if (IsWreck(t))
						{
							wrecks.Add(t);
						}
					}
				}
			}
			if (wrecks.Count == 0)
			{
				return;
			}
			foreach (Thing w in wrecks)
			{
				if (DebugSettings.godMode)
				{
					w.Destroy(DestroyMode.Deconstruct);
				}
				else if (map.designationManager.DesignationOn(w, DesignationDefOf.Deconstruct) == null)
				{
					map.designationManager.AddDesignation(new Designation(w, DesignationDefOf.Deconstruct));
				}
			}
			if (!DebugSettings.godMode)
			{
				Messages.Message(RM_SuspensionMath.WreckMarkedForClearing, new LookTargets(wrecks), MessageTypeDefOf.NeutralEvent, false);
			}
		}

		private void Place(Map map, SuspensionBridgeRecord r)
		{
			ClearWrecksUnder(map, r);
			ThingDef anchor = RM_SuspensionDefOf.AnchorOf(r.tier);
			ThingDef deck = RM_SuspensionDefOf.DeckOf(r.tier, r.grated);
			map.GetComponent<RM_MapComponent_SuspensionBridges>().Register(r);
			// anchors first, then the deck from both ends inward, so the god-mode path (instant build) runs the same order
			List<(int lane, int i)> order = new List<(int, int)>();
			for (int lane = 0; lane < r.width; lane++)
			{
				order.Add((lane, 0));
				order.Add((lane, r.length - 1));
			}
			for (int step = 1; step <= (r.length - 1) / 2; step++)
			{
				for (int lane = 0; lane < r.width; lane++)
				{
					int a = step, b = r.length - 1 - step;
					if (a < b)
					{
						order.Add((lane, a));
						order.Add((lane, b));
					}
					else if (a == b)
					{
						order.Add((lane, a));
					}
				}
			}
			foreach ((int lane, int i) in order)
			{
				bool end = i == 0 || i == r.length - 1;
				ThingDef d = end ? anchor : deck;
				Rot4 rot = end ? (i == 0 ? r.dir : r.dir.Opposite) : r.dir;
				IntVec3 c = r.Cell(lane, i);
				ThingDef stuff = d.MadeFromStuff ? r.stuff : null;
				ThingStyleDef style = RM_SuspensionLooks.StyleFor(d, r.look);
				if (DebugSettings.godMode)
				{
					Thing t = ThingMaker.MakeThing(d, stuff);
					t.SetFactionDirect(Faction.OfPlayer);
					RM_SuspensionLooks.Apply(t, r.look);
					GenSpawn.Spawn(t, c, map, rot);
				}
				else
				{
					GenSpawn.WipeExistingThings(c, rot, d.blueprintDef, map, DestroyMode.Deconstruct);
					GenConstruct.PlaceBlueprintForBuild(d, c, map, rot, Faction.OfPlayer, stuff, null, style);
				}
				FleckMaker.ThrowMetaPuffs(GenAdj.OccupiedRect(c, rot, d.Size), map);
			}
		}
	}

	/// <summary>DRAWBRIDGE_BUILD_MOAT_WITH_MANNERS phase 6 (R1, answer 7/8): the drawbridge build buttons. The same drag as the
	/// suspension bridge of that material; the planned bridge is cut into one leaf (or two, one hinged on each bank) by the
	/// material's longest leaf (Mod Settings). DRAWBRIDGE_BUILD_ONE_DRAG_DOES_IT_ALL (owner ruling 2026-10-25, "Drawbridges: A:
	/// one drag"): the drag is the whole drawbridge. The leaf hinges on the bank the drag STARTED on; each leaf's winch house is
	/// planned beside its hinge anchor (Q/E picks the side; the other side when the first is blocked) and, with the setting on,
	/// a gate per lane behind it. All of it is placed together and linked by the plan (RM_DrawbridgePackage); while dragging,
	/// the winch and gate squares are outlined.</summary>
	public abstract class Designator_Drawbridge : Designator_SuspensionBridge
	{
		private static readonly AccessTools.FieldRef<DesignationDragger, IntVec3> DragStart =
			AccessTools.FieldRefAccess<DesignationDragger, IntVec3>("startDragCell");

		private static readonly Color WinchEdge = new Color(1f, 0.85f, 0.2f);
		private static readonly Color GateEdge = new Color(0.4f, 0.85f, 1f);

		private readonly List<DrawbridgePart> parts = new List<DrawbridgePart>();
		private int skippedGates;
		private IntVec3 proofStart = IntVec3.Invalid;

		// the preview's cache: the drag it was planned for, and what to outline
		private int previewKey = int.MinValue;
		private readonly List<IntVec3> previewWinches = new List<IntVec3>();
		private readonly List<IntVec3> previewGates = new List<IntVec3>();

		protected Designator_Drawbridge(ThingDef deck, string label) : base(deck)
		{
			defaultLabel = label;
		}

		protected override bool Drawbridge => true;

		public override bool Visible => RM_DrawbridgeSettings.drawbridgesEnabled && base.Visible;

		public override string Desc => "A suspension bridge whose deck raises on a winch, so the moat under it is a whole pit again.\n\n"
			+ "Start the drag on the bank you want it hinged on and drag across the dug hole to solid ground, 1 to " + RM_SuspensionMath.DrawbridgeMaxWidth + " squares wide, with no towers. "
			+ "It is one leaf, up to " + RM_Drawbridges.MaxLeaf(Tier) + " squares, hinged on your starting bank; a longer span is an ordinary bridge. "
			+ "The drag also plans the winch house beside its hinge anchor (rotate with Q/E to "
			+ "put it on the other side)" + (RM_DrawbridgeSettings.gatesWithDrag ? " and a gate behind each lane" : "")
			+ ". With power at the winch it raises and lowers by itself; without, a colonist works the winch (raising from either bank, lowering only from the winch's).";

		/// <summary>The bank the drag started on (the nearer end of the bridge to the start square); the colony's bank when the
		/// start square is off the bridge's line or in its exact middle.</summary>
		protected override bool HingeBankAtFirst(Map map, SuspensionBridgeRecord r)
		{
			DesignationDragger dragger = Find.DesignatorManager?.Dragger;
			IntVec3 start = proofStart.IsValid ? proofStart : dragger != null && DragStart != null ? DragStart(dragger) : IntVec3.Invalid;
			if (start.IsValid && r.TryIndexOf(start, out _, out int i))
			{
				bool? first = RM_DrawbridgePackageMath.HingeAtFirstFromDragStart(i, r.length);
				if (first.HasValue)
				{
					return first.Value;
				}
			}
			return base.HingeBankAtFirst(map, r);
		}

		/// <summary>The live proof's drag (RM_DrawbridgeProofs.ProofOneDrag): TryDesignate as if the mouse went down on `start`
		/// with the placing rotation picking the winch side. Production never calls it.</summary>
		public string ProofDesignate(List<IntVec3> cells, IntVec3 start, bool otherSide)
		{
			proofStart = start;
			placingRot = otherSide ? Rot4.South : Rot4.North;
			try
			{
				return TryDesignate(cells);
			}
			finally
			{
				proofStart = IntVec3.Invalid;
			}
		}

		protected override string PlanExtras(Map map, SuspensionBridgeRecord r)
		{
			bool otherSide = RM_DrawbridgePackageMath.OtherSideFromRotation(placingRot.AsInt);
			return RM_DrawbridgePackage.PlanParts(map, r, otherSide, RM_DrawbridgeSettings.gatesWithDrag, parts, out skippedGates, out string why)
				? null : "Not a drawbridge: " + why + ".";
		}

		protected override void PlaceExtras(Map map, SuspensionBridgeRecord r)
		{
			foreach (DrawbridgePart p in parts)
			{
				RM_DrawbridgePackage.PlacePart(map, p, r.look);
			}
			if (skippedGates > 0)
			{
				Messages.Message(skippedGates + " gate square" + (skippedGates == 1 ? "" : "s") + " behind the drawbridge would not take a gate; "
					+ "the drawbridge works without one.", MessageTypeDefOf.CautionInput, false);
			}
			parts.Clear();
		}

		/// <summary>While dragging: outline where the winch houses (gold) and gates (blue) will go, re-planned only when the
		/// drag or the rotation changes.</summary>
		public override void SelectedUpdate()
		{
			base.SelectedUpdate();
			DesignationDragger dragger = Find.DesignatorManager?.Dragger;
			if (dragger == null || !dragger.Dragging || Map == null)
			{
				previewKey = int.MinValue;
				return;
			}
			List<IntVec3> cells = dragger.DragCells;
			int key = Gen.HashCombineInt(cells.Count, placingRot.AsInt);
			if (cells.Count > 0)
			{
				key = Gen.HashCombineInt(key, cells[0].GetHashCode());
				key = Gen.HashCombineInt(key, cells[cells.Count - 1].GetHashCode());
			}
			key = Gen.HashCombineInt(key, DragStart(dragger).GetHashCode());
			if (key != previewKey)
			{
				previewKey = key;
				previewWinches.Clear();
				previewGates.Clear();
				if (PlanDrag(cells, out _) == null)
				{
					foreach (DrawbridgePart p in parts)
					{
						(p.leaf >= 0 ? previewWinches : previewGates).Add(p.cell);
					}
				}
				parts.Clear();
			}
			if (previewWinches.Count > 0)
			{
				GenDraw.DrawFieldEdges(previewWinches, WinchEdge);
			}
			if (previewGates.Count > 0)
			{
				GenDraw.DrawFieldEdges(previewGates, GateEdge);
			}
		}
	}

	public class Designator_Drawbridge_Timber : Designator_Drawbridge
	{
		public Designator_Drawbridge_Timber() : base(DefDatabase<ThingDef>.GetNamed("RM_SuspensionDeck_Timber"), "timber drawbridge")
		{
		}
	}

	public class Designator_Drawbridge_Steel : Designator_Drawbridge
	{
		public Designator_Drawbridge_Steel() : base(DefDatabase<ThingDef>.GetNamed("RM_SuspensionDeck_Steel"), "steel drawbridge")
		{
		}
	}

	public class Designator_SuspensionBridge_Rope : Designator_SuspensionBridge
	{
		public Designator_SuspensionBridge_Rope() : base(DefDatabase<ThingDef>.GetNamed("RM_SuspensionDeck_Rope"))
		{
		}
	}

	public class Designator_SuspensionBridge_Timber : Designator_SuspensionBridge
	{
		public Designator_SuspensionBridge_Timber() : base(DefDatabase<ThingDef>.GetNamed("RM_SuspensionDeck_Timber"))
		{
		}
	}

	public class Designator_SuspensionBridge_Steel : Designator_SuspensionBridge
	{
		public Designator_SuspensionBridge_Steel() : base(DefDatabase<ThingDef>.GetNamed("RM_SuspensionDeck_Steel"))
		{
		}
	}

	public class Designator_SuspensionBridge_Heavy : Designator_SuspensionBridge
	{
		public Designator_SuspensionBridge_Heavy() : base(DefDatabase<ThingDef>.GetNamed("RM_SuspensionDeck_Heavy"))
		{
		}
	}

	public class Designator_SuspensionBridge_SteelGrated : Designator_SuspensionBridge
	{
		public Designator_SuspensionBridge_SteelGrated() : base(DefDatabase<ThingDef>.GetNamed("RM_SuspensionDeck_SteelGrated"))
		{
		}
	}

	public class Designator_SuspensionBridge_HeavyGrated : Designator_SuspensionBridge
	{
		public Designator_SuspensionBridge_HeavyGrated() : base(DefDatabase<ThingDef>.GetNamed("RM_SuspensionDeck_HeavyGrated"))
		{
		}
	}

	/// <summary>
	/// SUSPENSION_JETTY_BUILD_WALK_THE_PLANK (construction design §3; owner card: "short jetty, 1-2 squares", against the
	/// none-in-v1 recommendation): the jetty button of a type (steel or heavy). Drag from the root (solid ground at the deck's
	/// height, or a suspension bridge's anchor already there) out 1 or 2 squares over a hole or water; no far end. An anchor
	/// goes on the root unless one stands there; railings are on by default (the same switch as a bridge). Its record is a
	/// one-span jetty rated at one person's weight; it fails at the root: the whole overhang at once.
	/// </summary>
	public abstract class Designator_SuspensionJetty : Designator_Build
	{
		protected Designator_SuspensionJetty(ThingDef deck) : base(deck)
		{
		}

		public SuspensionTier Tier => ((ThingDef)PlacingDef).GetModExtension<RM_SuspensionExtension>()?.tier ?? SuspensionTier.Steel;

		public override bool Visible => RM_SuspensionSettings.suspensionBridgesBuildable && base.Visible;

		public override string Desc => base.Desc + "\n\nDrag from solid ground (or a suspension bridge's anchor) out over a hole or water, 1 or 2 "
			+ "squares; it holds several people (about " + (int)RM_SuspensionMath.JettyRatingKg(RM_SuspensionSettings.suspensionLoadMultiplier)
			+ " kg). Railed on its open sides unless you switch the railings off.";

		public override AcceptanceReport CanDesignateCell(IntVec3 c)
		{
			if (!c.InBounds(Map))
			{
				return false;
			}
			return c.Fogged(Map) ? (AcceptanceReport)"CannotPlaceInUndiscovered".Translate() : (AcceptanceReport)true;
		}

		public override void DesignateSingleCell(IntVec3 c)
		{
			Messages.Message(RM_SuspensionMath.ValidateJetty(null, false, Tier), MessageTypeDefOf.RejectInput, false);
		}

		public override void DesignateMultiCell(IEnumerable<IntVec3> cells)
		{
			string refusal = TryDesignate(cells.ToList());
			if (refusal != null)
			{
				Messages.Message(refusal, MessageTypeDefOf.RejectInput, false);
				Finalize(false);
				return;
			}
			Finalize(true);
		}

		private static bool AnchorAt(Map map, IntVec3 c)
		{
			foreach (Thing t in c.GetThingList(map))
			{
				ThingDef d = t.def.IsBlueprint || t.def.IsFrame ? t.def.entityDefToBuild as ThingDef : t.def;
				if (RM_SuspensionDefOf.IsAnchorDef(d))
				{
					return true;
				}
			}
			return false;
		}

		private static Rot4 RotOf(IntVec3 v)
		{
			return v.z > 0 ? Rot4.North : v.x > 0 ? Rot4.East : v.z < 0 ? Rot4.South : Rot4.West;
		}

		/// <summary>Validate the drag (either end may be the root) and place it. Null = placed; otherwise why not.</summary>
		public string TryDesignate(List<IntVec3> cells)
		{
			Map map = Map;
			if (cells == null || cells.Count == 0)
			{
				return RM_SuspensionMath.ValidateJetty(null, false, Tier);
			}
			int minX = cells.Min(c => c.x), maxX = cells.Max(c => c.x), minZ = cells.Min(c => c.z), maxZ = cells.Max(c => c.z);
			if (minX != maxX && minZ != maxZ)
			{
				return "A jetty is one square wide.";
			}
			IntVec3 lo = new IntVec3(minX, 0, minZ), hi = new IntVec3(maxX, 0, maxZ);
			int n = System.Math.Max(maxX - minX, maxZ - minZ);
			string first = null;
			foreach ((IntVec3 root, IntVec3 far) in new[] { (lo, hi), (hi, lo) })
			{
				IntVec3 step = n == 0 ? IntVec3.North : new IntVec3(System.Math.Sign(far.x - root.x), 0, System.Math.Sign(far.z - root.z));
				bool rootAnchor = AnchorAt(map, root);
				SuspensionBridgeRecord host = rootAnchor ? map.GetComponent<RM_MapComponent_SuspensionBridges>()?.RecordAt(root) : null;
				int h = host != null ? host.deckNotches
					: RM_SuspensionMath.DeckNotchesFor(Designator_SuspensionBridge.EndDepth(map, root), Designator_SuspensionBridge.EndDepth(map, root),
						RM_SuspensionSettings.sunkenBridges);
				if (h < 0)
				{
					first = first ?? "A jetty starts on solid ground at its own height, or on a suspension bridge's anchor.";
					continue;
				}
				List<SpanGround> lane = new List<SpanGround> { rootAnchor ? SpanGround.Ground : Designator_SuspensionBridge.Classify(map, root, h) };
				for (int i = 1; i <= n; i++)
				{
					lane.Add(Designator_SuspensionBridge.Classify(map, root + step * i, h));
				}
				string why = RM_SuspensionMath.ValidateJetty(lane, rootAnchor, Tier);
				if (why == null)
				{
					SuspensionBridgeRecord r = new SuspensionBridgeRecord
					{
						tier = Tier, origin = root, dir = RotOf(step), length = n + 1, width = 1, jetty = true, railings = true,
						stuff = StuffDef, deckNotches = h, look = RM_SuspensionLooks.LookFor(this),
					};
					why = Place(map, r, rootAnchor);
					if (why == null)
					{
						return null;
					}
				}
				first = first ?? why;
			}
			return first;
		}

		private string Place(Map map, SuspensionBridgeRecord r, bool rootAnchor)
		{
			ThingDef anchor = RM_SuspensionDefOf.AnchorOf(r.tier);
			ThingDef deck = (ThingDef)PlacingDef;
			for (int i = rootAnchor ? 1 : 0; i < r.length; i++)
			{
				ThingDef d = i == 0 ? anchor : deck;
				AcceptanceReport ok = GenConstruct.CanPlaceBlueprintAt(d, r.Cell(0, i), r.dir, map, false, null, null, d.MadeFromStuff ? r.stuff : null);
				if (!ok.Accepted)
				{
					return (i == 0 ? "Anchor" : "Jetty square " + i) + ": " + (ok.Reason.NullOrEmpty() ? "cannot be placed there." : ok.Reason);
				}
			}
			map.GetComponent<RM_MapComponent_SuspensionBridges>().Register(r);
			Designator_SuspensionBridge.ClearWrecksUnder(map, r);
			for (int i = rootAnchor ? 1 : 0; i < r.length; i++)
			{
				ThingDef d = i == 0 ? anchor : deck;
				IntVec3 c = r.Cell(0, i);
				ThingDef stuff = d.MadeFromStuff ? r.stuff : null;
				if (DebugSettings.godMode)
				{
					Thing t = ThingMaker.MakeThing(d, stuff);
					t.SetFactionDirect(Faction.OfPlayer);
					RM_SuspensionLooks.Apply(t, r.look);
					GenSpawn.Spawn(t, c, map, r.dir);
				}
				else
				{
					GenSpawn.WipeExistingThings(c, r.dir, d.blueprintDef, map, DestroyMode.Deconstruct);
					GenConstruct.PlaceBlueprintForBuild(d, c, map, r.dir, Faction.OfPlayer, stuff, null, RM_SuspensionLooks.StyleFor(d, r.look));
				}
				FleckMaker.ThrowMetaPuffs(GenAdj.OccupiedRect(c, r.dir, d.Size), map);
			}
			return null;
		}
	}

	public class Designator_SuspensionJetty_Steel : Designator_SuspensionJetty
	{
		public Designator_SuspensionJetty_Steel() : base(DefDatabase<ThingDef>.GetNamed("RM_SuspensionJetty_Steel"))
		{
		}
	}

	public class Designator_SuspensionJetty_Heavy : Designator_SuspensionJetty
	{
		public Designator_SuspensionJetty_Heavy() : base(DefDatabase<ThingDef>.GetNamed("RM_SuspensionJetty_Heavy"))
		{
		}
	}

	/// <summary>SUSPENSION_BUTTONS_DIAGNOSE_STILL_SHOWING: the tower's build button. It was vanilla's generated designator, so with
	/// "Suspension bridges can be built" off (the setting promises "no build buttons") the tower button stayed in the Structure
	/// tab while every bridge and jetty button hid. Registered as a special designator; the tower def generates no default one.</summary>
	public class Designator_SuspensionTower : Designator_Build
	{
		public Designator_SuspensionTower() : base(DefDatabase<ThingDef>.GetNamed("RM_SuspensionTower"))
		{
		}

		public override bool Visible => RM_SuspensionSettings.suspensionBridgesBuildable && base.Visible;
	}

	/// <summary>A deck square goes over a dug hole at least 0.5 m deep (the designator places them; this guards copy/paste).</summary>
	public class PlaceWorker_SuspensionOverHole : PlaceWorker
	{
		public override AcceptanceReport AllowsPlacing(BuildableDef checkingDef, IntVec3 loc, Rot4 rot, Map map, Thing thingToIgnore = null,
			Thing thing = null)
		{
			RM_MapComponent_Excavation ex = map?.GetComponent<RM_MapComponent_Excavation>();
			bool water = map != null && loc.InBounds(map) && RM_SuspensionWaters.Spannable(loc.GetTerrain(map));
			if (!water && (ex == null || !RM_SpanMath.HasDrop(ex.ExcavatedDepthAt(loc), 0)))
			{
				return "Goes over a dug hole at least 0.5 m deep, or over a river, lake or the sea.";
			}
			if (checkingDef == RM_SuspensionDefOf.RM_SuspensionTower && RM_SpanUtility.DeckedAt(map, loc))
			{
				return "Build the tower first, then drag the suspension bridge over it.";
			}
			// DRAWBRIDGE_BUILD_MOAT_WITH_MANNERS: a raised leaf (or a deck square not built yet) is not decked, so the read above
			// lets a tower through; the drawbridge itself refuses it
			if (checkingDef == RM_SuspensionDefOf.RM_SuspensionTower
				&& !RM_DrawbridgeMath.TowerMayJoin(RM_MapComponent_SuspensionBridges.Of(map)?.RecordAt(loc)?.IsDrawbridge ?? false))
			{
				return RM_DrawbridgeMath.TowerOnDrawbridgeRefused;
			}
			return true;
		}
	}
}
