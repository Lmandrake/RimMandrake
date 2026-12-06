using System;
using System.Collections.Generic;

namespace RimMandrake.FlowWorks
{
	/// <summary>The four suspension bridge types (design/RimMandrake/flowworks_bridges_design_2026-10-17.md §6.1).</summary>
	public enum SuspensionTier
	{
		Rope = 0,
		Timber = 1,
		Steel = 2,
		Heavy = 3,
	}

	/// <summary>What one square of a dragged suspension bridge stands over (the drag validator's input).</summary>
	public enum SpanGround
	{
		/// <summary>Solid surface ground an anchor can stand on: not dug, not water, no edifice.</summary>
		Ground = 0,
		/// <summary>A dug square at least 0.5 m deep with nothing in the way: a deck may cross it.</summary>
		Hole = 1,
		/// <summary>Neither: water, a wall, a building, fog, the map edge.</summary>
		Blocked = 2,
	}

	public enum SpanLoadState
	{
		Ok = 0,
		/// <summary>At 90% of the rating or more: the inspect pane warns and the bridge creaks.</summary>
		Sagging = 1,
		/// <summary>Over the rating: the whole span gives way.</summary>
		Over = 2,
	}

	/// <summary>
	/// SUSPENSION_BRIDGE_BUILD_POSTS_AT_BOTH_ENDS (design/RimMandrake/suspension_bridge_construction_design_2026-10-18.md §1.2-§1.3,
	/// §2, §4; parent design §6): the Verse-free rules of the surface suspension bridge. A bridge is dragged like a wall,
	/// 1 to 4 squares wide (MaxWidthOf); each lane must start and end on solid ground (an anchor goes on each end) and every square between
	/// must be over a dug hole. The deck squares between two supports (the anchors, or a tower on the hole floor) form one
	/// SPAN: its length is capped per type, its load is summed together, and it gives way whole.
	///
	/// Numbers are the item's playtest starting points (load 150/600/2,000/8,000 kg per lane), never measurements.
	/// SUSPENSION_ISLANDS_BUILD_TOWERS_COST_PLENTY (owner 2026-10-25, "Suspension: 2 or 3 (towers should be VERY expensive to
	/// build, so using islands is important for resource savings)"; sizes from his 2026-10-24 words "Rope ... Only 1 square
	/// wide possible but can reach up to 12 squares ... Timber ... up to 2 cells wide and 8 squares long ... Steel and Heavy
	/// can be built up to 4 cells wide and up to 20 cells long"): the lengths are the longest run of deck squares BETWEEN TWO
	/// SUPPORTS (unsupported squares: support index gap - 1). Supports are the anchors, a row of towers (very expensive; one
	/// tower under each lane, SUSPENSION_TOWER_TUNE_NO_CHIPS_IN_STONE, so the cost scales with the width), or a restored
	/// ground island: one drag over an island becomes chained bridges, one per hole (SplitAtIslands).
	/// Compiled into the FlowWorks SelfTest (SuspensionBridgeChecks).
	/// </summary>
	public static class RM_SuspensionMath
	{
		/// <summary>Whether a bridge of this material offers Choose style (its built gizmo and its build button's look menu). The
		/// rope and the timber bridge have their one look (owner, 0.2.0 bar drawbridge_clean_shores_and_looks, README "The timber
		/// bridge has no look choice": "You don't need styles for wooden bridges: you don't have them for ropes, don't need them
		/// for wooden either."); steel and heavy keep the four looks.</summary>
		public static bool OffersLookChoice(SuspensionTier t)
		{
			return t == SuspensionTier.Steel || t == SuspensionTier.Heavy;
		}

		/// <summary>Widest drawbridge, timber or steel: 4, the widest plain bridge (DRAWBRIDGE_WIDEN_FOUR_LANES_TO_MATCH, owner card
		/// 2026-10-25 "Should drawbridges stay at most 3 wide? → Allow 4 wide"; was 1 to 3).</summary>
		public const int DrawbridgeMaxWidth = 4;

		/// <summary>RIMMANDRAKE_DRAW_SCRAPPER_JETTIES_HEAVY_BRIDGE_IN_HIS_PICKED_MANNER: whether a bridge's rope, hanger, backstay or
		/// rail on side sg (-1 or +1 along SuspensionBridgeRecord.Side, whose north-south sign is sideZ) prints above pawns. The
		/// map is seen from the south, so a rope north of the deck is behind a pawn standing on it (it prints at PawnRope, under
		/// Pawn); the south side, and both sides of a north-south run, stand beside or in front of him and print over him.</summary>
		public static bool RopeOverPawns(int sideZ, float sg)
		{
			return sideZ * sg <= 0f;
		}

		/// <summary>Widest drag by kind: rope 1, timber 2, steel and heavy 4.</summary>
		public static int MaxWidthOf(SuspensionTier t)
		{
			switch (t)
			{
				case SuspensionTier.Rope: return 1;
				case SuspensionTier.Timber: return 2;
				default: return 4;
			}
		}

		/// <summary>Shortest restored-ground island along the drag: one square for the end post of the bridge before it, one
		/// for the start post of the bridge after it (an anchor is never shared by two chained bridges).</summary>
		public const int MinIslandSquares = 2;

		/// <summary>The sag warning (and creak) starts at this share of the rating.</summary>
		public const float SagFraction = 0.9f;

		/// <summary>Open-edge fall chances (construction design §2, proposals): a stagger or a blast on an edge square 25%,
		/// a slime slip on an edge square 10%. A railed square never drops anyone.</summary>
		public const float StaggerFallChance = 0.25f;
		public const float BlastFallChance = 0.25f;
		public const float SlimeFallChance = 0.10f;

		/// <summary>Railings cost this share of the deck square's own cost (design §2: +50%).</summary>
		public const float RailingCostShare = 0.5f;

		/// <summary>Ticks between two deck squares dropping when a bridge swings down from a lost anchor.</summary>
		public const int SwingTicksPerCell = 20;

		public const int AffordLight = 1;
		public const int AffordMedium = 2;
		public const int AffordHeavy = 4;

		/// <summary>Longest run of deck squares between two supports, by type (rope is longer than timber because rope bridges are).</summary>
		public static int BaseMaxLength(SuspensionTier t)
		{
			switch (t)
			{
				case SuspensionTier.Rope: return 12;
				case SuspensionTier.Timber: return 8;
				case SuspensionTier.Steel: return 20;
				default: return 20;
			}
		}

		/// <summary>Rated load of one lane of one span, kg.</summary>
		public static float BaseLoadKg(SuspensionTier t)
		{
			switch (t)
			{
				case SuspensionTier.Rope: return 150f;
				case SuspensionTier.Timber: return 600f;
				case SuspensionTier.Steel: return 2000f;
				default: return 8000f;
			}
		}

		/// <summary>The affordances a built deck lends to things built on it (timber Light; steel Light/Medium; heavy all three;
		/// rope none: walking only).</summary>
		public static int LentAffordances(SuspensionTier t)
		{
			switch (t)
			{
				case SuspensionTier.Rope: return 0;
				case SuspensionTier.Timber: return AffordLight;
				case SuspensionTier.Steel: return AffordLight | AffordMedium;
				default: return AffordLight | AffordMedium | AffordHeavy;
			}
		}

		public static string TierLabel(SuspensionTier t)
		{
			switch (t)
			{
				case SuspensionTier.Rope: return "rope";
				case SuspensionTier.Timber: return "timber";
				case SuspensionTier.Steel: return "steel";
				default: return "heavy";
			}
		}

		/// <summary>HEAVY_BRIDGE_RENAME_TRUSS_LIKE_THE_PHOTO: the player-facing name of a bridge of tier <paramref name="t"/>
		/// ("timber suspension bridge"; the heavy one is a truss, "heavy truss bridge").</summary>
		public static string BridgeName(SuspensionTier t)
		{
			return t == SuspensionTier.Heavy ? "heavy truss bridge" : TierLabel(t) + " suspension bridge";
		}

		/// <summary>The readout's opening words: "Suspension bridge (steel)", or "Heavy truss bridge".</summary>
		public static string ReadoutName(SuspensionTier t)
		{
			return t == SuspensionTier.Heavy ? "Heavy truss bridge" : "Suspension bridge (" + TierLabel(t) + ")";
		}

		/// <summary>The length cap after the Mod Settings multiplier (0.5 to 3), never below one square.</summary>
		public static int MaxLength(SuspensionTier t, float lengthMultiplier)
		{
			int n = (int)(BaseMaxLength(t) * lengthMultiplier + 0.5f);
			return n < 1 ? 1 : n;
		}

		/// <summary>A span's rating: per-lane load × lanes × the Mod Settings load multiplier (0.25 to 4).</summary>
		public static float RatingKg(SuspensionTier t, int lanes, float loadMultiplier)
		{
			return BaseLoadKg(t) * (lanes < 1 ? 1 : lanes) * loadMultiplier;
		}

		public static SpanLoadState Classify(float loadKg, float ratingKg)
		{
			if (loadKg > ratingKg)
			{
				return SpanLoadState.Over;
			}
			return loadKg >= ratingKg * SagFraction ? SpanLoadState.Sagging : SpanLoadState.Ok;
		}

		/// <summary>"Load 640 / 600 kg" (the inspect pane line, verify row L2).</summary>
		public static string LoadLine(float loadKg, float ratingKg)
		{
			return "Load " + Kg(loadKg) + " / " + Kg(ratingKg) + " kg";
		}

		/// <summary>The P8 readout line: "Suspension bridge (timber) · deck at surface · load 210 / 600 kg".</summary>
		public static string ReadoutLine(SuspensionTier t, float loadKg, float ratingKg)
		{
			return ReadoutName(t) + " · deck at surface · load " + Kg(loadKg) + " / " + Kg(ratingKg) + " kg";
		}

		/// <summary>The readout line with the deck's height and what it is from below (SUSPENSION_UNDERPASS_BUILD_MIND_YOUR_HEAD).</summary>
		public static string ReadoutLine(SuspensionTier t, float loadKg, float ratingKg, int deckNotches, bool passesUnder)
		{
			return ReadoutName(t) + " · " + HeightPhrase(deckNotches, passesUnder) + " · load " + Kg(loadKg)
				+ " / " + Kg(ratingKg) + " kg";
		}

		private static string Kg(float kg)
		{
			return ((int)(kg + 0.5f)).ToString("#,0", System.Globalization.CultureInfo.InvariantCulture);
		}

		/// <summary>The chance an accident drops a pawn off a deck square: zero on a railed square or one with no open edge.</summary>
		public static float FallChance(float eventChance, bool railed, bool openEdge)
		{
			return railed || !openEdge ? 0f : eventChance;
		}

		/// <summary>The supports along one lane of length n (index 0 and n-1 are the anchors): the anchors plus every tower square.</summary>
		public static List<int> Supports(int n, ICollection<int> towers)
		{
			List<int> s = new List<int> { 0 };
			for (int i = 1; i < n - 1; i++)
			{
				if (towers != null && towers.Contains(i))
				{
					s.Add(i);
				}
			}
			if (n > 1)
			{
				s.Add(n - 1);
			}
			return s;
		}

		/// <summary>Which span (0-based, from the first anchor) the deck square at index i belongs to. A tower square belongs to
		/// the span before it.</summary>
		public static int SegmentOf(int i, List<int> supports)
		{
			for (int k = 1; k < supports.Count; k++)
			{
				if (i <= supports[k])
				{
					return k - 1;
				}
			}
			return supports.Count - 2;
		}

		/// <summary>The deck indices of span k: from just after its first support through its last square (a tower square at
		/// the far end included; the anchor excluded).</summary>
		public static List<int> SegmentCells(int k, List<int> supports, int n)
		{
			List<int> cells = new List<int>();
			int from = supports[k] + 1;
			int to = supports[k + 1] == n - 1 ? n - 2 : supports[k + 1];
			for (int i = from; i <= to; i++)
			{
				cells.Add(i);
			}
			return cells;
		}

		/// <summary>The order the squares of a span drop in when it swings down: from the lost end toward the kept one.</summary>
		public static List<int> SwingOrder(List<int> segmentCells, bool lostAtLowEnd)
		{
			List<int> order = new List<int>(segmentCells);
			order.Sort();
			if (!lostAtLowEnd)
			{
				order.Reverse();
			}
			return order;
		}

		/// <summary>The refusal of a drag that begins or ends over the hole.</summary>
		public const string LandingRefusal = "Start the drag on a landing, the solid ground beside the hole, not on the span, and end it "
			+ "on the landing on the far side.";

		/// <summary>The refusal of a drag whose two ends stand at different heights, neither of them the surface beside the hole.</summary>
		public const string EndsHeightRefusal = "Both ends of a suspension bridge must stand at one height: solid surface ground, or (a "
			+ "sunken bridge) dry ledges at the same depth inside the hole.";

		/// <summary>Why a drag whose ends <see cref="DeckNotchesFor"/> refused is refused (walking depths in notches; -1 = wet or
		/// off the map): one end on the surface and the other in the hole is a drag begun on the span (LandingRefusal).</summary>
		public static string EndsRefusal(int startDepth, int endDepth)
		{
			return (startDepth == 0) != (endDepth == 0) ? LandingRefusal : EndsHeightRefusal;
		}

		/// <summary>One lane of a drag, from one end to the other. Null = it can be built; otherwise the refusal, in the
		/// player's words. towers: indices along the lane where a tower stands or is planned (a support in the middle).</summary>
		public static string ValidateLane(IList<SpanGround> lane, ICollection<int> towers, SuspensionTier tier, float lengthMultiplier)
		{
			int n = lane.Count;
			if (n < 3)
			{
				return "Drag a suspension bridge from solid ground, across a dug hole, to solid ground on the far side.";
			}
			// RIMMANDRAKE_SAY_FLOWWORKS_BRIDGE_DRAG_STARTS_ON_THE_LANDING (owner walk 2026-11-20): a drag begun or ended over the
			// hole is the common mistake, so it is named in his words: the landing, not the span. One text for either end: the
			// lane runs in map order, not from where the mouse went down.
			if (lane[0] == SpanGround.Hole || lane[n - 1] == SpanGround.Hole)
			{
				return LandingRefusal;
			}
			if (lane[0] != SpanGround.Ground)
			{
				return "A suspension bridge must start on solid, undug ground with nothing built on it.";
			}
			if (lane[n - 1] != SpanGround.Ground)
			{
				return "A suspension bridge must end on solid, undug ground with nothing built on it.";
			}
			for (int i = 1; i < n - 1; i++)
			{
				if (lane[i] == SpanGround.Ground)
				{
					return "A suspension bridge must cross a hole without touching down: square " + i + " of the drag is ground. A ground "
						+ "island in the middle needs at least " + MinIslandSquares + " squares along the bridge, across its whole width.";
				}
				if (lane[i] != SpanGround.Hole)
				{
					return "A suspension bridge can only cross dug ground at least 0.5 m deep; square " + i + " of the drag is blocked.";
				}
			}
			int cap = MaxLength(tier, lengthMultiplier);
			List<int> supports = Supports(n, towers);
			for (int k = 0; k + 1 < supports.Count; k++)
			{
				int run = supports[k + 1] - supports[k] - 1;
				if (run > cap)
				{
					return "A " + BridgeName(tier) + " spans at most " + cap + " squares between supports (this span: "
						+ run + "). Fill a ground island back in (cheap) or build a tower on the hole floor (very expensive) to go further.";
				}
			}
			return null;
		}

		/// <summary>The whole drag: a rectangle lenAlong × width (every lane parallel), at most MaxWidthOf(tier) wide. Null =
		/// accepted.</summary>
		public static string ValidateDrag(IList<IList<SpanGround>> lanes, IList<ICollection<int>> towersPerLane, SuspensionTier tier,
			float lengthMultiplier)
		{
			return ValidateDrag(lanes, towersPerLane, tier, lengthMultiplier, MaxWidthOf(tier));
		}

		/// <summary>The same with an explicit widest drag (drawbridges: DrawbridgeMaxWidth). A tower holds ONE row
		/// (SUSPENSION_TOWER_TUNE_NO_CHIPS_IN_STONE, owner 2026-10-25 "Tower scales with width"; was: one tower on any row held
		/// the whole width): a square is a support only where every row has its tower (FullWidthTowers, which is what the bridge
		/// record keeps), and a tower row short of the width is refused with how many it needs (PartialTowerRefusal).</summary>
		public static string ValidateDrag(IList<IList<SpanGround>> lanes, IList<ICollection<int>> towersPerLane, SuspensionTier tier,
			float lengthMultiplier, int maxWidth)
		{
			if (lanes == null || lanes.Count == 0)
			{
				return "Drag a suspension bridge from solid ground, across a dug hole, to solid ground on the far side.";
			}
			if (lanes.Count > maxWidth)
			{
				return "A " + BridgeName(tier) + " is " + (maxWidth == 1 ? "1 square" : "1 to " + maxWidth + " squares") + " wide.";
			}
			string partial = PartialTowerRefusal(towersPerLane);
			if (partial != null)
			{
				return partial;
			}
			HashSet<int> towers = FullWidthTowers(towersPerLane);
			for (int l = 0; l < lanes.Count; l++)
			{
				string r = ValidateLane(lanes[l], towers, tier, lengthMultiplier);
				if (r != null)
				{
					return lanes.Count == 1 ? r : "Row " + (l + 1) + ": " + r;
				}
			}
			return null;
		}

		/// <summary>Every tower index on any row (a drawbridge refuses all of them).</summary>
		public static HashSet<int> UnionTowers(IList<ICollection<int>> towersPerLane)
		{
			HashSet<int> u = new HashSet<int>();
			if (towersPerLane != null)
			{
				foreach (ICollection<int> t in towersPerLane)
				{
					if (t != null)
					{
						u.UnionWith(t);
					}
				}
			}
			return u;
		}

		/// <summary>SUSPENSION_TOWER_TUNE_NO_CHIPS_IN_STONE: the tower indices found on EVERY row (one collection per row; a
		/// single collection stands for all rows; null or none = no towers). Only these hold the bridge up.</summary>
		public static HashSet<int> FullWidthTowers(IList<ICollection<int>> towersPerLane)
		{
			HashSet<int> f = new HashSet<int>();
			if (towersPerLane == null || towersPerLane.Count == 0)
			{
				return f;
			}
			if (towersPerLane[0] != null)
			{
				f.UnionWith(towersPerLane[0]);
			}
			for (int l = 1; l < towersPerLane.Count; l++)
			{
				if (towersPerLane[l] == null)
				{
					f.Clear();
				}
				else
				{
					f.IntersectWith(towersPerLane[l]);
				}
			}
			return f;
		}

		/// <summary>The refusal for the first square (lowest index) where some rows have a tower and others do not, in the
		/// player's words; null when every tower row is complete. A tower holds one row, so a bridge W wide needs W towers side
		/// by side.</summary>
		public static string PartialTowerRefusal(IList<ICollection<int>> towersPerLane)
		{
			if (towersPerLane == null || towersPerLane.Count < 2)
			{
				return null;
			}
			HashSet<int> any = UnionTowers(towersPerLane);
			HashSet<int> full = FullWidthTowers(towersPerLane);
			int first = -1;
			foreach (int i in any)
			{
				if (!full.Contains(i) && (first < 0 || i < first))
				{
					first = i;
				}
			}
			if (first < 0)
			{
				return null;
			}
			int have = 0;
			foreach (ICollection<int> t in towersPerLane)
			{
				if (t != null && t.Contains(first))
				{
					have++;
				}
			}
			int w = towersPerLane.Count;
			return "A tower holds one row of the bridge: this one is " + w + " squares wide, so it needs " + w
				+ " towers side by side at square " + first + " of the drag (there " + (have == 1 ? "is 1" : "are " + have)
				+ "). Drag the tower across the hole to plan the rest.";
		}

		/// <summary>SUSPENSION_ISLANDS_BUILD_TOWERS_COST_PLENTY (option C): cut one drag into chained bridges at restored-ground
		/// islands. An island is a run of interior squares that are Ground on EVERY row; it must be MinIslandSquares long or
		/// more (the bridge before it ends on its first square, the next one starts on its last; squares between stay plain
		/// ground). Ground runs touching either end of the drag are not islands: they stay inside the first/last piece so
		/// ValidateLane refuses them as before. Returns the pieces as {from, to} drag indices (inclusive; one piece covering
		/// the whole drag when there is no island) or null with the refusal in <paramref name="refusal"/>.</summary>
		public static List<int[]> SplitAtIslands(IList<IList<SpanGround>> lanes, out string refusal)
		{
			refusal = null;
			List<int[]> pieces = new List<int[]>();
			if (lanes == null || lanes.Count == 0 || lanes[0] == null)
			{
				return pieces;
			}
			int n = lanes[0].Count;
			System.Func<int, bool> allGround = i =>
			{
				foreach (IList<SpanGround> lane in lanes)
				{
					if (lane == null || i >= lane.Count || lane[i] != SpanGround.Ground)
					{
						return false;
					}
				}
				return true;
			};
			int start = 0;
			int k = 0;
			while (k < n)
			{
				if (!allGround(k))
				{
					k++;
					continue;
				}
				int a = k;
				while (k < n && allGround(k))
				{
					k++;
				}
				int b = k - 1;
				if (a == 0 || b == n - 1)
				{
					continue;   // a bank, not an island
				}
				if (b - a + 1 < MinIslandSquares)
				{
					refusal = "A ground island in the middle of a suspension bridge needs at least " + MinIslandSquares
						+ " squares along the bridge (square " + a + " of the drag is a 1-square island): one for each bridge's post.";
					return null;
				}
				pieces.Add(new[] { start, a });
				start = b;
			}
			pieces.Add(new[] { start, n - 1 });
			return pieces;
		}

		/// <summary>Squares [from..to] of every row of a drag, re-indexed from 0 (one chained piece).</summary>
		public static List<IList<SpanGround>> Slice(IList<IList<SpanGround>> lanes, int from, int to)
		{
			List<IList<SpanGround>> r = new List<IList<SpanGround>>();
			foreach (IList<SpanGround> lane in lanes)
			{
				List<SpanGround> g = new List<SpanGround>();
				for (int i = from; i <= to && i < lane.Count; i++)
				{
					g.Add(lane[i]);
				}
				r.Add(g);
			}
			return r;
		}

		/// <summary>The towers strictly inside piece [from..to], re-indexed from the piece's first square.</summary>
		public static HashSet<int> SliceTowers(ICollection<int> towers, int from, int to)
		{
			HashSet<int> r = new HashSet<int>();
			if (towers != null)
			{
				foreach (int t in towers)
				{
					if (t > from && t < to)
					{
						r.Add(t - from);
					}
				}
			}
			return r;
		}

		/// <summary>A tower's cost after the Mod Settings multiplier (0.25 to 4): base × multiplier rounded, never below 1 (a
		/// zero base stays zero).</summary>
		public static int ScaledCost(int baseCount, float multiplier)
		{
			if (baseCount <= 0)
			{
				return 0;
			}
			int n = (int)(baseCount * multiplier + 0.5f);
			return n < 1 ? 1 : n;
		}

		// ── SUSPENSION_GRATE_BUILD_LET_THE_FIRE_UP (parent design §4.1, Q4, Q9) ───────────────────────────────────

		/// <summary>Splash (slime slip, toxic fill) reaches a pawn on a grate at this share of the open-pit chance.</summary>
		public const float GrateSplashFactor = 0.5f;

		/// <summary>A pawn on a grate over burning liquid: chance per fire effects check (60 ticks) of one vanilla Burn injury, and
		/// its damage. Proposals (≈ 8 burns, ≈ 12 damage spread over the body in 2,500 ticks); never a new hediff (one kind of heat).</summary>
		public const float GrateBurnChancePerCheck = 0.2f;
		public const float GrateBurnDamage = 1.5f;

		/// <summary>Only the steel and heavy types come grated (a grate must not burn away in the fire it passes).</summary>
		public static bool MayBeGrated(SuspensionTier t)
		{
			return t == SuspensionTier.Steel || t == SuspensionTier.Heavy;
		}

		/// <summary>The splash chance on a grate: half the chance the same pawn would have standing in the hole.</summary>
		public static float GrateSplashChance(float openPitChance)
		{
			return openPitChance * GrateSplashFactor;
		}

		/// <summary>Decilitres of a spill on a deck square that drain into the hole below: all of it the hole has room for, on
		/// a grate over a dug square with the setting on; nothing otherwise (a solid deck keeps its spill as filth).</summary>
		public static long GrateDrainDl(bool grated, bool settingOn, bool dug, long spilledDl, long roomDl)
		{
			if (!grated || !settingOn || !dug || spilledDl <= 0 || roomDl <= 0)
			{
				return 0;
			}
			return spilledDl < roomDl ? spilledDl : roomDl;
		}

		// ── SUSPENSION_UNDERPASS_BUILD_MIND_YOUR_HEAD (construction design §1.4, §4; parent §5.1-§5.2, Q2, Q6, Q7) ──────────

		/// <summary>Vanilla's thin-roof collapse crush (RoofCollapserImmediate.ThinRoofCrushDamageRange, read via RimSage):
		/// what a falling deck does to a pawn under it (Q6: "hit like a roof collapse").</summary>
		public const int CrushDamageMin = 15;
		public const int CrushDamageMax = 30;

		/// <summary>Does a step from <paramref name="fromWalkDepth"/> into a deck square at <paramref name="deckNotches"/> go
		/// UNDER it (the floor band)? Only into a deck the floor band passes under, and only from below the deck: a pawn already
		/// in the floor band on a decked square, or one standing on an undecked square deeper than the deck (down in the hole).
		/// A step from the deck, an anchor or a ledge at the deck's height is onto the deck.</summary>
		public static bool StepGoesUnder(bool toPassesUnder, int deckNotches, bool fromDecked, bool fromInFloorBand, int fromWalkDepth)
		{
			if (!toPassesUnder)
			{
				return false;
			}
			return fromDecked ? fromInFloorBand : fromWalkDepth > deckNotches;
		}

		/// <summary>RIMMANDRAKE_LET_PAWN_WALK_UNDER_PLANK_COVER_BRIDGES_ALREADY_ALLOW_IT: <see cref="StepGoesUnder(bool, int, bool, bool, int)"/>
		/// for the step the path follower actually took, with the floor under the deck (<paramref name="floorNotches"/>) and
		/// the walker's climb limit <paramref name="climbLimit"/>. The pawn on an undecked square arrives where its walk
		/// could reach: a step it could only take ONTO the deck (the drop to the floor exceeds its climb, the step to the
		/// deck does not) is onto the deck, never a drop into the hole beneath it. Owner ruling: "You can't fall in by careless
		/// colonist pathing."</summary>
		public static bool StepGoesUnder(bool toPassesUnder, int deckNotches, int floorNotches, int climbLimit, bool fromDecked,
			bool fromInFloorBand, int fromWalkDepth)
		{
			bool under = StepGoesUnder(toPassesUnder, deckNotches, fromDecked, fromInFloorBand, fromWalkDepth);
			if (!under || fromDecked)
			{
				return under;
			}
			return Math.Abs(floorNotches - fromWalkDepth) <= climbLimit;
		}

		/// <summary>RIMMANDRAKE_LET_PAWN_WALK_UNDER_PLANK_COVER_BRIDGES_ALREADY_ALLOW_IT: a walked step out of the floor band
		/// (from under a deck at floor <paramref name="fromFloorNotches"/>) onto a square not under a deck, at climb depth
		/// <paramref name="toClimbNotches"/>: is it a walk along the floor (no fall to judge), rather than an arrival from the
		/// deck's walking height? True when it left the band and the floor step drops no further than the pawn's natural climb.</summary>
		public static bool BandExitIsFloorWalk(bool fromInFloorBand, bool toUnder, int fromFloorNotches, int toClimbNotches,
			int naturalClimbLimit)
		{
			return fromInFloorBand && !toUnder
				&& !RM_PitTrapMath.ArrivalDropsTooFar(fromFloorNotches, toClimbNotches, naturalClimbLimit);
		}

		/// <summary>The deck height of a dragged bridge from its two end squares' walking depths (notches): both ends at the
		/// surface = 0; both on a ledge at the same depth with sunken bridges on = that depth; otherwise -1 (refused).</summary>
		public static int DeckNotchesFor(int startDepth, int endDepth, bool sunkenOn)
		{
			if (startDepth != endDepth || startDepth < 0)
			{
				return -1;
			}
			if (startDepth > 0 && !sunkenOn)
			{
				return -1;
			}
			return startDepth;
		}

		/// <summary>What a dragged square is for a deck at <paramref name="deckNotches"/>: an end (anchor) square sits at exactly
		/// the deck's height and is dry; a crossed square is at least one notch deeper (parent rule 3).</summary>
		/// <summary>RIMMANDRAKE_LET_FLOWWORKS_BRIDGE_SPAN_OVER_RUINED_BRIDGE_SCRAP (his walk 2026-11-20: "Would not place over a pit that
		/// had the scrap of a ruined bridge in it, even though it likely still should."): does the building standing on a dragged
		/// square block the span? A fallen bridge's wreck does not: the new bridge marks it for clearing, and the deck square goes up
		/// once it is cleared (vanilla holds the deck's construction while a blocking building stands there). Any other building
		/// blocks.</summary>
		public static bool EdificeBlocksSpan(bool hasEdifice, bool edificeIsWreck)
		{
			return hasEdifice && !edificeIsWreck;
		}

		/// <summary>The message when a new bridge marks the wreck under it for clearing (RIMMANDRAKE_LET_FLOWWORKS_BRIDGE_SPAN_OVER_RUINED_BRIDGE_SCRAP).</summary>
		public const string WreckMarkedForClearing = "The wreck of the old bridge under the new one is marked for clearing; the deck goes up over it once it is cleared.";

		public static SpanGround GroundFor(int walkDepth, int deckNotches, bool dryAndClear)
		{
			if (!dryAndClear)
			{
				return walkDepth > deckNotches ? SpanGround.Hole : SpanGround.Blocked;
			}
			if (walkDepth == deckNotches)
			{
				return SpanGround.Ground;
			}
			return walkDepth - deckNotches >= RM_SpanMath.MinDropNotches ? SpanGround.Hole : SpanGround.Blocked;
		}

		/// <summary>Construction design §1.4: a SOLID deck blocks a shot between someone on a deck and someone under a deck;
		/// a grate does not; two pawns in the same band ignore the deck.</summary>
		public static bool ShotBlockedBetweenBands(bool shooterUnder, bool shooterUnderGrate, bool shooterOnDeck,
			bool targetUnder, bool targetUnderGrate, bool targetOnDeck)
		{
			if (shooterUnder && targetOnDeck && !targetUnder)
			{
				return !shooterUnderGrate;
			}
			if (targetUnder && shooterOnDeck && !shooterUnder)
			{
				return !targetUnderGrate;
			}
			return false;
		}

		/// <summary>"deck at surface" or "deck at 4 m (sunken)": the height half of every deck readout.</summary>
		private static string DeckHeightText(int deckNotches)
		{
			return deckNotches <= 0 ? "deck at surface" : "deck at " + (deckNotches * RM_SpanMath.NotchM).ToString("0.#",
				System.Globalization.CultureInfo.InvariantCulture) + " m (sunken)";
		}

		/// <summary>The P8 readout line for any deck height: "deck at surface" or "deck at 4 m (sunken)", plus who walks under.</summary>
		public static string HeightPhrase(int deckNotches, bool passesUnder)
		{
			return DeckHeightText(deckNotches) + (passesUnder ? " · people below walk under it" : " · a wall from below");
		}

		// ── SUSPENSION_WATERS_BUILD_MAY_BACKTRACK (parent design §3, §7; Q5) ─────────────────────────────────────────

		/// <summary>Rope and timber lose this share of their hit points per in-game hour awash in a flood (proposal 5%).</summary>
		public const float FloodDamageFractionPerHour = 0.05f;

		public const int TicksPerHour = 2500;

		/// <summary>True on the one tick, among ticks that pass a <paramref name="gate"/>-tick cadence (now % gate == 0), that
		/// falls first inside each in-game hour. A bare now % TicksPerHour == 0 behind a 60-tick gate fires only every
		/// lcm(60, 2500) = 7500 ticks, i.e. every third hour (BRIDGE_FLOOD_FIX_RUNS_EVERY_THREE_HOURS).</summary>
		public static bool IsHourTick(int now, int gate)
		{
			int g = gate < 1 ? 1 : gate;
			int m = now % TicksPerHour;
			if (m < 0)
			{
				m += TicksPerHour;
			}
			return m < g;
		}

		/// <summary>Natural water a deck may cross (Q5): rivers and lakes with the water setting on, the sea with the sea
		/// setting on (the backtrack levers). Not water: never.</summary>
		public static bool WaterSpannable(bool isWater, bool isOcean, bool waterOn, bool seaOn)
		{
			if (!isWater)
			{
				return false;
			}
			return isOcean ? seaOn : waterOn;
		}

		/// <summary>Hit points one hour awash in a flood takes from a deck square: rope and timber 5% of their maximum (at least
		/// 1); steel and heavy nothing.</summary>
		public static int FloodDamage(SuspensionTier t, int maxHitPoints)
		{
			if (t == SuspensionTier.Steel || t == SuspensionTier.Heavy || maxHitPoints <= 0)
			{
				return 0;
			}
			int d = (int)(maxHitPoints * FloodDamageFractionPerHour + 0.5f);
			return d < 1 ? 1 : d;
		}

		// ── SUSPENSION_JETTY_BUILD_WALK_THE_PLANK (construction design §3; owner card: "short jetty, 1-2 squares") ─────────

		public const int JettyMaxCells = 2;

		/// <summary>One person's weight (proposal), × the load multiplier.</summary>
		public const float JettyLoadKg = 120f;

		public static float JettyRatingKg(float loadMultiplier)
		{
			return JettyLoadKg * loadMultiplier;
		}

		/// <summary>Only steel and heavy reach out as a jetty (as with grates).</summary>
		public static bool MayBeJetty(SuspensionTier t)
		{
			return t == SuspensionTier.Steel || t == SuspensionTier.Heavy;
		}

		/// <summary>A jetty drag, root first: the root is solid ground at the deck's height (or an anchor already standing there),
		/// then 1 or 2 squares over a hole or water; no far end. Null = accepted; otherwise the refusal in the player's words.</summary>
		public static string ValidateJetty(IList<SpanGround> lane, bool rootIsAnchor, SuspensionTier tier)
		{
			if (!MayBeJetty(tier))
			{
				return "Only steel suspension and heavy truss bridges reach out as a jetty.";
			}
			int n = lane == null ? 0 : lane.Count - 1;
			if (n < 1)
			{
				return "Drag a jetty from solid ground (or a bridge's anchor) out over a hole or water, 1 or 2 squares.";
			}
			if (!rootIsAnchor && lane[0] != SpanGround.Ground)
			{
				return "A jetty starts on solid ground at its own height, or on a suspension bridge's anchor.";
			}
			if (n > JettyMaxCells)
			{
				return "A jetty reaches at most " + JettyMaxCells + " squares out (this one: " + n + ").";
			}
			for (int i = 1; i <= n; i++)
			{
				if (lane[i] != SpanGround.Hole)
				{
					return "A jetty reaches out over a hole or water; square " + i + " is not.";
				}
			}
			return null;
		}

		/// <summary>The jetty's inspect/readout line: "Jetty (steel) · deck at surface · load 70 / 120 kg".</summary>
		public static string JettyReadoutLine(SuspensionTier t, float loadKg, float ratingKg, int deckNotches)
		{
			return "Jetty (" + TierLabel(t) + ") · " + DeckHeightText(deckNotches) + " · load " + Kg(loadKg) + " / " + Kg(ratingKg) + " kg";
		}

		/// <summary>The build-order rule (construction design §1.3): a deck square may be worked once the square next to it along
		/// its lane, toward either anchor, is a finished anchor or a finished deck square.</summary>
		public static bool MayBuildDeck(int i, int n, System.Func<int, bool> builtAt)
		{
			if (i <= 0 || i >= n - 1)
			{
				return true;
			}
			return builtAt(i - 1) || builtAt(i + 1);
		}
	}
}
