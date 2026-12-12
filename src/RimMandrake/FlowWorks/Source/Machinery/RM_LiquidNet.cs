using System.Collections.Generic;
using System.Linq;
using RimMandrake.FlowWorks.Hose;
using RimMandrake.FlowWorks.LiquidTypes;
using RimMandrake.FlowWorks.Machinery.Kits;
using RimWorld;
using Verse;

namespace RimMandrake.FlowWorks.Machinery
{
	/// <summary>Marks a ThingDef as the UNIVERSAL PIPE: the permanent per-cell line that carries any liquid (owner 2026-10-04:
	/// "universal pipes that can carry any liquid of any kind"). Built in Phase 8 as the framework's "liquid hose"
	/// (RM_HoseSpool); renamed at the hose port (2026-10-11, Q1 default) because the reel's flexible hose is FlowWorks' only
	/// hose now. NOT terrain and NOT a VE pipe.</summary>
	public class RM_UniversalPipeExtension : DefModExtension
	{
	}

	/// <summary>The extension's name for its first week (built 2026-10-05). Kept as an empty subclass so an XML patch from
	/// another mod naming it still resolves. Delete at the world remake.</summary>
	[System.Obsolete("Use RM_UniversalPipeExtension (hose port, 2026-10-11).")]
	public class RM_LiquidHoseExtension : RM_UniversalPipeExtension
	{
	}

	/// <summary>
	/// The liquid net: which tanks a pump, converter, adapter, reactor or bath bench can reach, and by which route. The RULES live
	/// in the Verse-free RM_LiquidNetKernel (selftested); this is the adapter that shows the kernel the map:
	///   * a machine reaches every tank touching it (8-way), every tank touching a universal-pipe run that touches it (pipes
	///     conduct cardinally, like a conduit), and every tank at the far end of a laid flexible hose coupled to it, to a pipe on
	///     its net, or to a relay reel on such a hose (hose port step 6);
	///   * tanks and machines never conduct: a tank is an endpoint, so two runs never merge through a tank by accident.
	/// Mod Settings: universalPipesEnabled (off: pipes conduct nothing); hose_enabled (off: hoses carry nothing).
	/// </summary>
	public static class RM_LiquidNet
	{
		/// <summary>Search cap: a pipe run longer than this is not followed further (PROVISIONAL; the component cap).</summary>
		public const int MaxPipeCells = RM_NetComponents.MaxConductors;

		public static bool IsPipe(Thing t)
		{
			return t?.def?.GetModExtension<RM_UniversalPipeExtension>() != null;
		}

		public static bool HasPipe(IntVec3 c, Map map)
		{
			List<Thing> things = c.GetThingList(map);
			for (int i = 0; i < things.Count; i++)
			{
				if (IsPipe(things[i]))
				{
					return true;
				}
			}
			return false;
		}

		// ---------------------------------------------------------------- hydraulic roles (FINAL §3.1)
		private static HashSet<ThingDef> bathBenches;

		/// <summary>Benches that are recipe users of any recipe carrying RM_RecipeLiquidExtension (resolved once).</summary>
		private static bool IsBathBench(ThingDef d)
		{
			if (bathBenches == null)
			{
				var set = new HashSet<ThingDef>();
				foreach (RecipeDef r in DefDatabase<RecipeDef>.AllDefsListForReading)
				{
					if (r.GetModExtension<RM_RecipeLiquidExtension>() == null)
					{
						continue;
					}
					foreach (ThingDef u in r.AllRecipeUsers)
					{
						set.Add(u);
					}
				}
				bathBenches = set;
			}
			return d != null && bathBenches.Contains(d);
		}

		/// <summary>What a thing is to the liquid: decided only by FlowWorks' own types. VE PipeSystem and DBH things stay visual
		/// couplings (None): liquid enters or leaves those nets through CompLiquidPipeAdapter, a Machine.</summary>
		public static RM_NetRole RoleOfThing(Thing t)
		{
			if (t == null || !t.Spawned)
			{
				return RM_NetRole.None;
			}
			RM_NetRole role = RoleOfKind(t);
			// L9 (rev 2 §3.4, owner Q4): another faction's tank or machine joins the network (taking from it is theft); with liquid
			// theft off in Mod Settings it does not join at all. Unowned things (ruins) always join.
			if ((role == RM_NetRole.Tank || role == RM_NetRole.Machine) && !RM_MachinerySettings.liquidTheftEnabled && IsForeign(t))
			{
				return RM_NetRole.None;
			}
			return role;
		}

		/// <summary>Whether <paramref name="t"/> draws from the tanks touching it: a machine, or an outside consumer (no kind of net
		/// member at all). Never a tank, a pipe, or a foreign machine refused by the liquid-theft switch.</summary>
		public static bool TouchesTanks(Thing t)
		{
			if (t == null || !t.Spawned)
			{
				return false;
			}
			return RM_LiquidNetKernel.TouchStoreFor(RoleOfKind(t), RoleOfThing(t));
		}

		/// <summary>Owned by a faction that is not the player's (an unowned ruin is not foreign).</summary>
		public static bool IsForeign(Thing t) => t?.Faction != null && !t.Faction.IsPlayer;

		/// <summary>The role by type alone (spawned or not): what HosePorts caches per def.</summary>
		public static RM_NetRole RoleOfKind(Thing t)
		{
			if (t == null)
			{
				return RM_NetRole.None;
			}
			if (t is Building_LiquidTank)
			{
				return RM_NetRole.Tank;
			}
			if (IsPipe(t))
			{
				return RM_NetRole.Pipe;
			}
			if (t is Building_LiquidPump || t is Building_RM_PoolIntake || t is Building_RM_CentralMonitor || t is Building_RM_Fountain)
			{
				return RM_NetRole.Machine;
			}
			if (t is ThingWithComps tw && (tw.GetComp<CompLiquidPipeAdapter>() != null || tw.GetComp<CompLiquidConverter>() != null
			                               || tw.GetComp<CompLiquidReactor>() != null
			                               || tw.GetComp<Sprinklers.CompRM_SprinklerBase>() != null))   // SPRINKLER_HEADS_BUILD_PUMP_REQUIRED: a head is a consumer
			{
				return RM_NetRole.Machine;
			}
			return IsBathBench(t.def) ? RM_NetRole.Machine : RM_NetRole.None;
		}

		/// <summary>The vertex a hose port thing stands for: a pipe is its cell (the cell the BFS walks), anything else itself.</summary>
		internal static object VertexOf(Thing t)
		{
			return IsPipe(t) ? (object)t.Position : t;
		}

		// ---------------------------------------------------------------- the graph the kernel reads
		internal sealed class MapGraph : IRM_NetGraph, IRM_NetNodeOrder
		{
			private readonly Map map;
			private readonly RM_HoseLinks links;

			public MapGraph(Map map, RM_HoseLinks links)
			{
				this.map = map;
				this.links = links;
			}

			public bool PipesEnabled => RM_MachinerySettings.universalPipesEnabled;

			public RM_NetRole RoleOf(object v)
			{
				if (v is IntVec3 c)
				{
					return c.InBounds(map) && HasPipe(c, map) ? RM_NetRole.Pipe : RM_NetRole.None;
				}
				if (v is CompHoseReel)
				{
					return RM_NetRole.Relay;
				}
				if (v is RM_NetPort)
				{
					return RM_NetRole.Port;
				}
				return RoleOfThing(v as Thing);
			}

			public int Order(object v) => v is Thing t ? t.thingIDNumber : 0;

			/// <summary>LIQUIDNET_REBUILD_SHRINK_TO_AFFECTED: a component's tree hangs from its least node (cells by index, then relays
			/// by thing id, then links by reel thing id), so routes never depend on which member asked first; a kept component and a
			/// fresh build agree, and a reload rebuilds the same routes.</summary>
			public int CompareNodes(object a, object b)
			{
				int ra = Rank(a), rb = Rank(b);
				if (ra != rb)
				{
					return ra.CompareTo(rb);
				}
				if (a is IntVec3 ca && b is IntVec3 cb)
				{
					return map.cellIndices.CellToIndex(ca).CompareTo(map.cellIndices.CellToIndex(cb));
				}
				if (a is CompHoseReel xa && b is CompHoseReel xb)
				{
					return xa.parent.thingIDNumber.CompareTo(xb.parent.thingIDNumber);
				}
				if (a is RM_NetLink la && b is RM_NetLink lb)
				{
					int c = ReelId(la).CompareTo(ReelId(lb));
					return c != 0 ? c : la.Id.CompareTo(lb.Id);
				}
				return 0;
			}

			private static int Rank(object v) => v is IntVec3 ? 0 : v is CompHoseReel ? 1 : v is RM_NetLink ? 2 : 3;

			private static int ReelId(RM_NetLink l) => l.Reel is CompHoseReel r && r.parent != null ? r.parent.thingIDNumber : int.MaxValue;

			private IEnumerable<object> ThingsIn(IEnumerable<IntVec3> cells, object exclude, RM_NetRole role)
			{
				foreach (IntVec3 c in cells)
				{
					if (!c.InBounds(map))
					{
						continue;
					}
					List<Thing> things = c.GetThingList(map);
					for (int i = 0; i < things.Count; i++)
					{
						if (things[i] != exclude && RoleOfThing(things[i]) == role)
						{
							yield return things[i];
						}
					}
				}
			}

			public IEnumerable<object> OriginTanks(object origin)
			{
				// a machine's touch store (8-way); a tank or pipe touches no store of its own.
				// GLOWTANK_DRINK_DIAGNOSE_DRY_BESIDE_THE_SEA (live 2026-10-22): an OUTSIDE consumer -- a thing that is no kind of net
				// member, e.g. LuminousPigment's glow tank calling TanksFor by reflection -- touches tanks the same way. It was empty
				// for anything not a Machine, so a salt tank touching the glow tank was never drawn ("Dry"), while a pipe beside it
				// already worked (Seeds read any spawned origin's pipe cells). A foreign machine with liquid theft off stays
				// outside (its kind is Machine, its role None).
				return origin is Thing t && TouchesTanks(t)
					? ThingsIn(GenAdj.CellsAdjacent8Way(t), t, RM_NetRole.Tank)
					: Enumerable.Empty<object>();
			}

			public IEnumerable<object> OriginPipeCells(object origin)
			{
				if (!(origin is Thing t) || !t.Spawned)
				{
					yield break;
				}
				// he typed 2026-10-20: "A solid pipe must only be adjacent and is then drawn undernead to the center of the object":
				// every member (tank or machine) attaches through a pipe 8-way around it (corners included) or under it
				IEnumerable<IntVec3> around = GenAdj.CellsAdjacent8Way(t);
				foreach (IntVec3 c in around.Concat(t.OccupiedRect()))
				{
					if (c.InBounds(map) && HasPipe(c, map))
					{
						yield return c;
					}
				}
			}

			public IEnumerable<object> PipeTanks(object pipeCell)
			{
				var c = (IntVec3)pipeCell;
				// the mirror of OriginPipeCells: a tank 8-way around (corners included) or on a pipe cell
				return ThingsIn(GenAdj.CellsAdjacent8Way(c, Rot4.North, IntVec2.One).Concat(new[] { c }), null, RM_NetRole.Tank).Distinct();
			}

			public IEnumerable<object> PipeMachines(object pipeCell)
			{
				var c = (IntVec3)pipeCell;
				return ThingsIn(GenAdj.CellsAdjacent8Way(c, Rot4.North, IntVec2.One).Concat(new[] { c }), null, RM_NetRole.Machine).Distinct();
			}

			public IEnumerable<object> PipeNeighbours(object pipeCell)
			{
				var c = (IntVec3)pipeCell;
				for (int d = 0; d < 4; d++)
				{
					IntVec3 n = c + GenAdj.CardinalDirections[d];
					if (n.InBounds(map) && HasPipe(n, map))
					{
						yield return n;
					}
				}
				// PIPE_POLES phase 5: the pole-to-pole span edges (and each pole's fitting), built once per revision
				IList<object> extra = SpanEdges.At(c);
				for (int i = 0; i < extra.Count; i++)
				{
					yield return extra[i];
				}
			}

			private RM_PipeSpanEdges spanEdges;

			/// <summary>This revision's pipe-span edges (RM_PipePoles.EdgesFor); none while pipes or pipe poles are off.</summary>
			public RM_PipeSpanEdges SpanEdges => spanEdges ?? (spanEdges = PipesEnabled ? RM_PipePoles.EdgesFor(map) : RM_PipeSpanEdges.Empty);

			public IList<RM_NetLink> LinksAt(object v)
			{
				return links.At(v);
			}
		}

		// ---------------------------------------------------------------- topology revisions (rev 2 §3.1, build step L2)
		private sealed class NetState
		{
			public int revision;
			public bool polesOn = RM_MachinerySettings.pipePolesEnabled;
			public readonly RM_NetTopologyCache cache = new RM_NetTopologyCache();
			/// <summary>Outside consumers (kind None: no spawn/despawn bump of their own) whose store this revision cached.</summary>
			public readonly HashSet<Thing> outsideOrigins = new HashSet<Thing>();
			/// <summary>LIQUIDNET_REBUILD_SHRINK_TO_AFFECTED: the last components built, what they were built under, and what changed
			/// since (local bumps add to it; Bump makes it Full). The next revision keeps every component the change did not touch.</summary>
			public RM_NetComponents last;
			public long lastBits = -1;
			public RM_PipeSpanEdges lastEdges;
			public RM_NetDelta pending = NewDelta();

			public RM_NetComponents Next(MapGraph g, long bits)
			{
				RM_NetDelta d = pending;
				pending = NewDelta();
				// span edges are rebuilt per revision; a pipe beside a pole can change them without a span change: rebuild all then
				bool local = last != null && !d.Full && bits == lastBits && g.SpanEdges.SameAs(lastEdges);
				last = local ? new RM_NetComponents(g, RM_NetComponents.MaxConductors, last, d) : new RM_NetComponents(g);
				lastBits = bits;
				lastEdges = g.SpanEdges;
				if (local)
				{
					LocalRebuilds++;
					KeptComponents += last.Kept;
				}
				return last;
			}
		}

		private static RM_NetDelta NewDelta() => new RM_NetDelta { MemberCells = MemberCells };

		/// <summary>A member's dirty area: its rect grown by one (what it touches and what touches it).</summary>
		private static IEnumerable<object> MemberCells(object m)
		{
			return m is Thing t ? Cells(t.OccupiedRect()) : Enumerable.Empty<object>();
		}

		private static IEnumerable<object> Cells(CellRect rect)
		{
			foreach (IntVec3 c in rect.ExpandedBy(1))
			{
				yield return c;
			}
		}

		/// <summary>State read: revisions built from the last one (only touched components rebuilt) and components so kept.</summary>
		public static int LocalRebuilds, KeptComponents;

		private static readonly Dictionary<Map, NetState> states = new Dictionary<Map, NetState>();

		private static NetState StateOf(Map map)
		{
			if (!states.TryGetValue(map, out NetState s))
			{
				PruneDeadMaps();
				s = states[map] = new NetState();
			}
			return s;
		}

		/// <summary>State read: revision bumps this session (probe perf row).</summary>
		public static int Bumps;

		/// <summary>The topology changed on <paramref name="map"/> (a pipe, tank or machine spawned or despawned; a hose link
		/// appeared, went or changed an end): the next query builds new components. Cheap; never builds anything itself.</summary>
		/// <summary>set_liquid_per_tank_and_outlet: whether an Outflow end (a port of a hose reel) lets <paramref name="liquid"/> out; read from the
		/// reel each time, so a changed choice needs no rebuild of the net. A port with no reel, or with the picker off, lets any liquid out.</summary>
		public static bool OutflowAllows(RM_NetPort port, LiquidDef liquid) =>
			!(port?.Reel is CompHoseReel reel)
			|| RM_LiquidPickerMath.OutflowAllows(RM_MachinerySettings.liquidPickerEnabled, reel.chosenLiquid?.defName, liquid?.defName);

		public static void Bump(Map map)
		{
			if (map == null)
			{
				return;
			}
			NetState s = StateOf(map);
			s.revision++;
			s.outsideOrigins.Clear();
			s.pending.Full = true;
			Bumps++;
		}

		/// <summary>LIQUIDNET_REBUILD_SHRINK_TO_AFFECTED: <paramref name="t"/> changed in <paramref name="rect"/> (spawned, despawned,
		/// changed hands): a new revision that rebuilds only the components within one cell of it, or holding it.</summary>
		public static void BumpAt(Map map, Thing t, CellRect rect)
		{
			if (map == null)
			{
				return;
			}
			NetState s = StateOf(map);
			s.revision++;
			s.pending.Thing(t, Cells(rect));
			Bumps++;
		}

		/// <summary>The map's topology revision (RM_HoseLinks folds bumps it did not cause itself into its slot cache).</summary>
		internal static int RevisionOf(Map map)
		{
			return map == null ? 0 : StateOf(map).revision;
		}

		/// <summary>The hose links changed; RM_HoseLinks recorded which in LinkDelta: a new revision rebuilding only those.</summary>
		internal static void BumpLinks(Map map)
		{
			StateOf(map).revision++;
			Bumps++;
		}

		internal static RM_NetDelta LinkDelta(Map map) => StateOf(map).pending;

		/// <summary>REVIEW 2026-10-22: an outside consumer (a glow tank) is no topology member, so its despawn never bumped and
		/// its cached touch store outlived a move: reinstalled elsewhere it still drew from the tanks it used to touch. Its
		/// despawn bumps when this revision cached a store for it.</summary>
		internal static bool IsOutsideOrigin(Map map, Thing t)
		{
			return map != null && t != null && states.TryGetValue(map, out NetState s) && s.outsideOrigins.Contains(t);
		}

		/// <summary>The map's components for the current revision (RM_HoseLinks' backstop signature runs first, so a link change
		/// nobody announced still bumps the revision).</summary>
		public static RM_NetComponents Components(Map map)
		{
			RM_HoseLinks links = RM_HoseLinks.For(map);
			NetState s = StateOf(map);
			if (s.polesOn != RM_MachinerySettings.pipePolesEnabled)
			{
				// PIPE_POLES phase 5: switching pipe poles on or off adds or removes every span edge: a new revision
				s.polesOn = RM_MachinerySettings.pipePolesEnabled;
				s.revision++;
				s.pending.Full = true;
			}
			long key = RM_LiquidNetKernel.RevisionKey(s.revision, RM_MachinerySettings.universalPipesEnabled, RM_HoseSettings.enabled, RM_MachinerySettings.liquidTheftEnabled);
			long bits = (RM_MachinerySettings.universalPipesEnabled ? 1 : 0) | (RM_HoseSettings.enabled ? 2 : 0) | (RM_MachinerySettings.liquidTheftEnabled ? 4 : 0);
			return s.cache.Get(key, () => s.Next(new MapGraph(map, links), bits));
		}

		/// <summary>Defs whose things change the topology when they spawn or despawn (pipes, tanks, machines), by def.</summary>
		private static readonly Dictionary<ThingDef, bool> topoDefs = new Dictionary<ThingDef, bool>();

		internal static bool ChangesTopology(Thing t)
		{
			if (t?.def == null)
			{
				return false;
			}
			if (!topoDefs.TryGetValue(t.def, out bool b))
			{
				topoDefs[t.def] = b = RoleOfKind(t) != RM_NetRole.None;
			}
			return b;
		}

		/// <summary>A member's store this revision: its tanks (touching first, then by hoses crossed, then by id) and routes.</summary>
		public static RM_NetResult Store(Thing origin)
		{
			if (origin?.Map == null)
			{
				return new RM_NetResult();
			}
			RM_NetComponents comps = Components(origin.Map);
			if (!ChangesTopology(origin))
			{
				StateOf(origin.Map).outsideOrigins.Add(origin);
			}
			return comps.StoreOf(origin);
		}

		/// <summary>A component this member touches is over the cap: it is refused and the member reads "network too large".</summary>
		public static bool TooLarge(Thing origin)
		{
			return origin?.Map != null && Components(origin.Map).TooLarge(origin);
		}

		/// <summary>FINAL §3.5: a tank whose route has a dead link (a hose wound in, dropped or despawned since this revision was
		/// built) is not on the net for this transfer, and the revision is bumped so the next query rebuilds.</summary>
		private static bool RouteLiveOrBump(Thing origin, RM_NetResult r, object tank)
		{
			if (!r.Routes.TryGetValue(tank, out List<RM_NetLink> route) || route.Count == 0)
			{
				return true;
			}
			if (RM_LiquidNetKernel.RouteLive(route, RM_HoseLinks.For(origin.Map).Live))
			{
				return true;
			}
			Bump(origin.Map);
			return false;
		}

		/// <summary>cs_review LIQUIDNET_SETTLE_FIX_MOVES_ACROSS_CUT_HOSE: the hose link index is cached for a tick, so a hose cut after
		/// this tick's first query still sits in the components; a settle or dump must check its route BEFORE it moves liquid
		/// (CreditRoute's check comes after the move and cannot undo it). A dead route bumps so the next query rebuilds.</summary>
		private static bool RouteDeadBump(Map map, List<RM_NetLink> route)
		{
			if (route == null || route.Count == 0 || RM_LiquidNetKernel.RouteLive(route, RM_HoseLinks.For(map).Live))
			{
				return false;
			}
			Bump(map);
			return true;
		}

		/// <summary>Every liquid tank on <paramref name="origin"/>'s net (its store, rev 2 §3.1): touching tanks first.
		/// Never includes <paramref name="origin"/> itself.</summary>
		public static List<Building_LiquidTank> TanksFor(Thing origin)
		{
			var result = new List<Building_LiquidTank>();
			RM_NetResult r = Store(origin);
			foreach (object t in r.Tanks)
			{
				if (t is Building_LiquidTank tank && tank.Spawned && tank.Map == origin.Map && RouteLiveOrBump(origin, r, t))
				{
					result.Add(tank);
				}
			}
			return result;
		}

		// ---------------------------------------------------------------- fill and draw plans (rev 2 §3.2, build step L3)
		private static List<RM_TankView> Views(List<Building_LiquidTank> tanks, LiquidDef liquid)
		{
			var v = new List<RM_TankView>(tanks.Count);
			foreach (Building_LiquidTank t in tanks)
			{
				v.Add(new RM_TankView(t.thingIDNumber, t.storedUnits, t.Capacity, !t.Empty && t.storedLiquid == liquid, t.Empty));
			}
			return v;
		}

		/// <summary>The store's tanks a machine may put liquid into (<paramref name="fill"/>: every job but Empty) or draw from
		/// (every job but Dump), rev 2 §3.2.</summary>
		private static List<Building_LiquidTank> Candidates(Thing origin, Building_LiquidTank except, bool fill)
		{
			List<Building_LiquidTank> tanks = TanksFor(origin);
			tanks.RemoveAll(t => t == except || (fill ? !t.TakesFromMachines : !t.GivesToMachines));
			return tanks;
		}

		private static List<Building_LiquidTank> FillCandidates(Thing origin, LiquidDef liquid, Building_LiquidTank except)
		{
			List<Building_LiquidTank> tanks = Candidates(origin, except, true);
			tanks.RemoveAll(t => !t.CanAccept(liquid, 1));
			return tanks;
		}

		private static List<(Building_LiquidTank tank, int units)> Parts(List<Building_LiquidTank> tanks, List<KeyValuePair<int, int>> plan)
		{
			return plan?.Select(p => (tanks[p.Key], p.Value)).ToList();
		}

		/// <summary>Where <paramref name="units"/> of <paramref name="liquid"/> go on <paramref name="origin"/>'s store: the fullest
		/// tank holding it first, then empty tanks, ties by id, split across tanks (RM_LiquidNetKernel.FillPlan, selftested).
		/// Null when it does not all fit.</summary>
		public static List<(Building_LiquidTank tank, int units)> FillPlan(Thing origin, LiquidDef liquid, int units, Building_LiquidTank except = null)
		{
			if (liquid == null)
			{
				return null;
			}
			List<Building_LiquidTank> tanks = FillCandidates(origin, liquid, except);
			return Parts(tanks, RM_LiquidNetKernel.FillPlan(Views(tanks, liquid), units));
		}

		/// <summary>Where <paramref name="units"/> of <paramref name="liquid"/> come from: the emptiest tank holding it first, ties
		/// by id, split across tanks (RM_LiquidNetKernel.DrawPlan). Null when the store holds fewer.</summary>
		public static List<(Building_LiquidTank tank, int units)> DrawPlan(Thing origin, LiquidDef liquid, int units, Building_LiquidTank except = null)
		{
			if (liquid == null)
			{
				return null;
			}
			List<Building_LiquidTank> tanks = Candidates(origin, except, false);
			return Parts(tanks, RM_LiquidNetKernel.DrawPlan(Views(tanks, liquid), units));
		}

		/// <summary>All the room <paramref name="origin"/>'s store has for <paramref name="liquid"/>.</summary>
		public static int Room(Thing origin, LiquidDef liquid, Building_LiquidTank except = null)
		{
			return liquid == null ? 0 : RM_LiquidNetKernel.FillRoom(Views(FillCandidates(origin, liquid, except), liquid));
		}

		/// <summary>All the <paramref name="liquid"/> <paramref name="origin"/>'s store holds.</summary>
		public static int Available(Thing origin, LiquidDef liquid, Building_LiquidTank except = null)
		{
			return liquid == null ? 0 : RM_LiquidNetKernel.DrawAvailable(Views(Candidates(origin, except, false), liquid));
		}

		/// <summary>The parts of <paramref name="plan"/> a move of <paramref name="moved"/> units actually committed: a Split leg
		/// puts a short move back from its LAST parts, so the first parts up to <paramref name="moved"/> are what crossed.</summary>
		public static IEnumerable<(Building_LiquidTank tank, int units)> Committed(List<(Building_LiquidTank tank, int units)> plan, int moved)
		{
			int left = moved;
			foreach ((Building_LiquidTank tank, int units) p in plan)
			{
				int u = System.Math.Min(left, p.units);
				if (u <= 0)
				{
					yield break;
				}
				yield return (p.tank, u);
				left -= u;
			}
		}

		private static readonly Dictionary<Map, RM_ConsumerRotation> rotations = new Dictionary<Map, RM_ConsumerRotation>();

		/// <summary>MAP_STATICS_PRUNE_GHOST_MAPS (C1-F2): drop the net state, rotation and hose-link index of every map that is
		/// gone. Called on a miss and by RM_MapComponent_FlowStatics when a map is removed or a game is loaded, so a removed
		/// quest map is not kept alive while the home map stays cached.</summary>
		public static void PruneDeadMaps()
		{
			foreach (Map m in states.Keys.Where(k => Find.Maps == null || !Find.Maps.Contains(k)).ToList())
			{
				states.Remove(m);
			}
			foreach (Map m in rotations.Keys.Where(k => Find.Maps == null || !Find.Maps.Contains(k)).ToList())
			{
				rotations.Remove(m);
			}
			RM_HoseLinks.PruneDeadMaps();
		}

		/// <summary>G9: the map's consumer rotation (two machines on one liquid take turns).</summary>
		public static RM_ConsumerRotation Rotation(Map map)
		{
			if (!rotations.TryGetValue(map, out RM_ConsumerRotation r))
			{
				PruneDeadMaps();
				r = rotations[map] = new RM_ConsumerRotation();
			}
			return r;
		}

		// ---------------------------------------------------------------- hose free-end ports (rev 2 §3.3-3.6, build step L6)
		/// <summary>The free ends with <paramref name="role"/> on <paramref name="origin"/>'s networks (refused networks excluded),
		/// in reel-id order: a pump's Intake sources and Outflow destinations.</summary>
		public static List<RM_NetPort> PortsOf(Thing origin, RM_FreeEndRole role)
		{
			var ports = new List<RM_NetPort>();
			if (origin?.Map == null)
			{
				return ports;
			}
			foreach (RM_NetComponent c in Components(origin.Map).ComponentsOf(origin))
			{
				if (c.Refused)
				{
					continue;
				}
				foreach (RM_NetPort p in c.Ports)
				{
					if (p.Role == role && p.Reel is CompHoseReel && !ports.Contains(p))
					{
						ports.Add(p);
					}
				}
			}
			ports.Sort((a, b) => ((CompHoseReel)a.Reel).parent.thingIDNumber.CompareTo(((CompHoseReel)b.Reel).parent.thingIDNumber));
			// pool_intake_feeds_pump (0.2.0): fixed pool intake buildings on the network act as Intake ports
			if (role == RM_FreeEndRole.Intake && RM_MachinerySettings.poolIntakeEnabled)
			{
				var fixedIntakes = new List<Building_RM_PoolIntake>();
				foreach (RM_NetComponent c in Components(origin.Map).ComponentsOf(origin))
				{
					if (c.Refused) continue;
					foreach (object m in c.Machines)
					{
						if (m is Building_RM_PoolIntake intake && intake.Spawned && !fixedIntakes.Contains(intake))
							fixedIntakes.Add(intake);
					}
				}
				fixedIntakes.Sort((a, b) => a.thingIDNumber.CompareTo(b.thingIDNumber));
				foreach (Building_RM_PoolIntake intake in fixedIntakes)
				{
					ports.Add(new RM_NetPort { Reel = null, Cell = intake.Position, Role = RM_FreeEndRole.Intake });
				}
			}
			return ports;
		}

		/// <summary>The hose route from <paramref name="origin"/> to anything attached to one of its networks (a tank, a machine
		/// or a free-end port): the fewest hoses among the networks they share; null when they share none.</summary>
		public static List<RM_NetLink> RouteTo(Thing origin, object target)
		{
			if (origin?.Map == null || target == null)
			{
				return null;
			}
			RM_NetComponents comps = Components(origin.Map);
			List<RM_NetLink> best = null;
			foreach (RM_NetComponent c in comps.ComponentsOf(origin))
			{
				if (c.Refused || !c.Has(target))
				{
					continue;
				}
				List<RM_NetLink> r = comps.RouteIn(c, origin, target);
				if (r != null && (best == null || r.Count < best.Count))
				{
					best = r;
				}
			}
			return best;
		}

		/// <summary>Credit a COMMITTED move over the route to a port or any attached thing (L6: a pump's intake and outflow hoses).
		/// Same lease and tint rules as <see cref="Credit"/>; only inside the block of a Move that returned its units.</summary>
		public static void CreditTo(Thing origin, object target, LiquidDef liquid, int units, int cadence, System.Func<int, int> fillFrom = null)
		{
			if (origin?.Map == null || liquid == null || units <= 0)
			{
				return;
			}
			CreditRoute(origin.Map, RouteTo(origin, target), liquid, units, cadence, fillFrom);
		}

		// ---------------------------------------------------------------- held hose volume (rev 2 §3.7, build step L8)
		/// <summary>A fill source for the hoses a committed move crossed: up to n units out of <paramref name="tank"/> (when it holds
		/// <paramref name="liquid"/>), through the transfer service into the hose's ledger (RM_HoseHold.Fill adds what this returns).
		/// So "less arrives" (or a little more leaves) the first cycle a hose fills: never liquid from nothing.</summary>
		public static System.Func<int, int> FillFrom(Building_LiquidTank tank, LiquidDef liquid)
		{
			return n =>
			{
				if (tank == null || liquid == null || tank.storedLiquid != liquid)
				{
					return 0;
				}
				int k = System.Math.Min(n, tank.storedUnits);
				return k <= 0 ? 0 : RM_LiquidTransfer.Move(k, RM_TransferLeg.Store(j => tank.CanProvide(j), j => tank.TryRemoveLiquid(j), j => tank.TryAddLiquid(liquid, j)), RM_TransferLeg.Sink(null), out _);
			};
		}

		/// <summary>Units the hoses on the routes from <paramref name="origin"/> to <paramref name="targets"/> still need to be full
		/// of <paramref name="liquid"/> (a hose holding another liquid needs its whole capacity).</summary>
		public static int HoseNeed(Thing origin, IEnumerable<object> targets, LiquidDef liquid)
		{
			if (!RM_HoseSettings.hoseHoldsLiquid || origin?.Map == null)
			{
				return 0;
			}
			int need = 0;
			foreach (CompHoseReel r in RouteReels(origin, targets))
			{
				need += System.Math.Max(0, r.HeldCap - (r.heldLiquid == liquid ? r.heldUnits : 0));
			}
			return need;
		}

		private static List<CompHoseReel> RouteReels(Thing origin, IEnumerable<object> targets)
		{
			var reels = new List<CompHoseReel>();
			foreach (object t in targets)
			{
				List<RM_NetLink> route = t == null ? null : RouteTo(origin, t);
				if (route == null)
				{
					continue;
				}
				foreach (RM_NetLink l in route)
				{
					if (l.Reel is CompHoseReel r && !reels.Contains(r))
					{
						reels.Add(r);
					}
				}
			}
			return reels;
		}

		/// <summary>L8 world-to-world: a pump level whose hoses are not yet full goes INTO them (the fill is taken from the move
		/// itself, so nothing arrives this cycle). All <paramref name="units"/> are placed: a remainder past the last hose's room
		/// stays in it (a hose may hold up to one level over its capacity).</summary>
		public static void FillRoutes(Thing origin, IEnumerable<object> targets, LiquidDef liquid, int units)
		{
			int rem = units;
			CompHoseReel last = null;
			foreach (CompHoseReel r in RouteReels(origin, targets))
			{
				FillOne(r, origin.Map, liquid, n => { int g = System.Math.Min(n, rem); rem -= g; return g; });
				if (r.heldLiquid == liquid)
				{
					last = r;
				}
			}
			if (rem > 0 && last != null)
			{
				last.heldUnits += rem;
				rem = 0;
			}
			if (rem > 0)
			{
				// no hose took it (they changed under us): the level must still land somewhere real
				RM_LiquidSpill.Spill(origin.Map, origin.Position, liquid, rem);
			}
		}

		private static void FillOne(CompHoseReel r, Map map, LiquidDef liquid, System.Func<int, int> take)
		{
			object hl = r.heldLiquid;
			int held = r.heldUnits;
			RM_HoseHold.Fill(ref hl, ref held, r.HeldCap, liquid, take, (old, u) =>
			{
				// flush: the old liquid leaves out of the hose's far end first
				r.heldUnits = u;
				RM_LiquidSpill.DrainHeld(r, map, RM_LiquidSpill.DrainCell(r, map));
			});
			r.heldLiquid = hl as LiquidDef;
			r.heldUnits = held;
		}

		/// <summary>The hose links on the route from <paramref name="origin"/> to <paramref name="tank"/> (empty when it is reached by
		/// touch or pipe alone; null when it is not on the net).</summary>
		public static List<RM_NetLink> Route(Thing origin, Building_LiquidTank tank)
		{
			return tank != null && Store(origin).Routes.TryGetValue(tank, out List<RM_NetLink> r) ? r : null;
		}

		/// <summary>
		/// Credit a COMMITTED transfer (hose port step 6, FINAL §3.2; L1: only inside the block of a RM_LiquidTransfer.Move that
		/// returned its units): called once per tank leg at each of the 11 mutation sites
		/// (pump draw x2 and pour, converter input and output, pipe adapter in and out, reactor A, B and product, bath), never on
		/// a lookup, a failed call, venting or item output. Every reel on the route's hoses gets its flow lease extended and
		/// <paramref name="liquid"/> credited for its tint. The route is re-checked first (a hose wound in this tick drops it).
		/// <paramref name="cadence"/> is the crediting machine's cycle (250 for the pump and the rare-tick machines; a bath passes
		/// the hose release window, so one craft is one plump pulse).
		/// </summary>
		public static void Credit(Thing origin, Building_LiquidTank tank, LiquidDef liquid, int units, int cadence)
		{
			if (origin?.Map == null || tank == null || liquid == null || units <= 0)
			{
				return;
			}
			List<RM_NetLink> route = Route(origin, tank);
			CreditRoute(origin.Map, route, liquid, units, cadence, FillFrom(tank, liquid));
		}

		internal static void CreditRoute(Map map, List<RM_NetLink> route, LiquidDef liquid, int units, int cadence, System.Func<int, int> fillFrom = null)
		{
			if (route == null || route.Count == 0)
			{
				return;
			}
			RM_HoseLinks idx = RM_HoseLinks.For(map);
			if (!RM_LiquidNetKernel.RouteLive(route, idx.Live))
			{
				return;
			}
			int now = Find.TickManager.TicksGame;
			foreach (RM_NetLink l in route)
			{
				(l.Reel as CompHoseReel)?.CreditFlow(liquid, units, now, cadence);
			}
			// L8 (rev 2 §3.7): each hose the move crossed fills to its capacity out of the move's own tank
			if (RM_HoseSettings.hoseHoldsLiquid && fillFrom != null)
			{
				foreach (RM_NetLink l in route)
				{
					if (l.Reel is CompHoseReel r)
					{
						FillOne(r, map, liquid, fillFrom);
					}
				}
			}
		}

		// ---------------------------------------------------------------- the liquid on a net (inspect line)
		/// <summary>RIMMANDRAKE_TELL_LIQUID_IN_EACH_FLOWWORKS_PIPE_AND_FOUNTAIN (his walk 2026-12-12): what liquid is on the pipe
		/// networks <paramref name="t"/> is on, for its inspect pane. Flowing: a committed move in the last cycle (a working pump's
		/// RecentFlowByLiquid, a Dump tank's outflow, a fountain that jets, a hose under a flow lease); the thing's own pump or
		/// fountain counts when no pipe joins it. Standing: tank stock and liquid held in hoses. A refused (too large) network
		/// adds nothing. Read only when the thing is inspected; the components are the revision's cached ones.</summary>
		public static string NetLiquidLineOf(Thing t)
		{
			if (t?.Map == null)
			{
				return null;
			}
			RM_NetComponents comps = Components(t.Map);
			var mine = new List<RM_NetComponent>();
			if (IsPipe(t))
			{
				RM_NetComponent pc = comps.ComponentOfNode(t.Position);
				if (pc != null) mine.Add(pc);
			}
			else
			{
				mine.AddRange(comps.ComponentsOf(t));
			}
			int now = Find.TickManager.TicksGame;
			var flowing = new List<string>();
			var standing = new List<string>();
			bool onNet = false;
			void Flowing(object m)
			{
				if (m is Building_LiquidPump p)
				{
					foreach (KeyValuePair<string, int> f in p.RecentFlowByLiquid())
					{
						if (f.Value > 0) flowing.Add(LabelOf(f.Key));
					}
				}
				else if (m is Building_RM_Fountain fo && fo.lastSupplyRatio > 0f && fo.activeLiquid != null)
				{
					flowing.Add(fo.activeLiquid.label);
				}
			}
			Flowing(t);
			foreach (RM_NetComponent c in mine)
			{
				if (c.Refused)
				{
					continue;
				}
				onNet = true;
				foreach (object m in c.Machines)
				{
					Flowing(m);
				}
				foreach (RM_NetPort port in c.Ports)
				{
					(string liquid, int units) d = RecentDumpFlow(port);
					if (d.units > 0) flowing.Add(LabelOf(d.liquid));
				}
				foreach (RM_NetLink l in c.Links)
				{
					if (l.Reel is CompHoseReel r)
					{
						if (r.flowUntil >= now && r.tintLiquid != null) flowing.Add(r.tintLiquid.label);
						if (r.heldUnits > 0 && r.heldLiquid != null) standing.Add(r.heldLiquid.label);
					}
				}
				foreach (object o in c.Tanks)
				{
					if (o is Building_LiquidTank tank && tank.Spawned && !tank.Empty && tank.storedLiquid != null)
					{
						standing.Add(tank.storedLiquid.label);
					}
				}
			}
			return RM_LineReadoutMath.NetLiquidLine(onNet, flowing, standing);
		}

		private static string LabelOf(string defName) => DefDatabase<LiquidDef>.GetNamedSilentFail(defName)?.label ?? defName;

		// ---------------------------------------------------------------- tank jobs: the settle (rev 2 §3.2, build step L4)
		/// <summary>State read (probe, selftests): settles run and tank-to-tank units moved this session.</summary>
		public static int Settles, SettledUnits;

		// Weak, so a map dropped by a game reload (MapRemoved never runs then) is not kept alive by this set.
		private static readonly System.Runtime.CompilerServices.ConditionalWeakTable<Map, object> toldAboutHoses = new System.Runtime.CompilerServices.ConditionalWeakTable<Map, object>();

		/// <summary>Once per pump cycle (RM_PumpMath.CycleTicks): every component holding a Fill or Empty tank settles once
		/// (RM_LiquidNetKernel.SettlePlan, selftested): Empty tanks send to Fill then Store tanks, Fill tanks pull from Empty then
		/// Store tanks, TankUnitsPerCycle each, from the stock present at the start. Owner ruling #9 ("a tank would pass liquid on
		/// to a hose screwed into it, without a pump needed") is met by these jobs: one click on the tank. Off in Mod Settings
		/// (tankModesEnabled): every tank is Store, nothing moves tank to tank. Dump tanks drain through outflow ends (L7).</summary>
		public static void SettleTick(Map map)
		{
			if (map == null || !RM_HoseSettings.tankModesEnabled)
			{
				return;
			}
			var movers = new List<Building_LiquidTank>();
			var dumps = new List<Building_LiquidTank>();
			foreach (Building b in map.listerBuildings.allBuildingsColonist)
			{
				if (b is Building_LiquidTank t && (t.EffectiveMode == RM_TankMode.Fill || t.EffectiveMode == RM_TankMode.Empty))
				{
					movers.Add(t);
				}
				else if (b is Building_LiquidTank d && d.EffectiveMode == RM_TankMode.Dump && !d.Empty)
				{
					dumps.Add(d);
				}
			}
			TellAboutTankHoses(map, movers.Count + dumps.Count);
			if (movers.Count == 0 && dumps.Count == 0)
			{
				return;
			}
			RM_NetComponents comps = Components(map);
			DumpDrain(map, comps, dumps);
			var done = new HashSet<RM_NetComponent>();
			// C1-F5: one budget per tank per settle, across every component it is in
			var sentById = new Dictionary<int, int>();
			var recvById = new Dictionary<int, int>();
			int cycle = Find.TickManager.TicksGame / RM_PumpMath.CycleTicks;
			int per = System.Math.Max(1, RM_HoseSettings.TankUnitsPerCycle);
			foreach (Building_LiquidTank mover in movers)
			{
				foreach (RM_NetComponent c in comps.ComponentsOf(mover))
				{
					if (c.Refused || !done.Add(c))
					{
						continue;
					}
					var tanks = c.Tanks.OfType<Building_LiquidTank>().Where(t => t.Spawned && t.Map == map).ToList();
					var view = tanks.Select(t => new RM_SettleTank(t.thingIDNumber, t.storedUnits, t.Capacity, t.storedLiquid, t.EffectiveMode)).ToList();
					Settles++;
					foreach ((int si, int di, int n) in RM_LiquidNetKernel.SettlePlan(view, per, cycle, sentById, recvById))
					{
						Building_LiquidTank src = tanks[si], dst = tanks[di];
						using var theftActor = RM_LiquidTheft.As(src.EffectiveMode == RM_TankMode.Empty ? src : dst);
						LiquidDef liquid = src.storedLiquid;
						List<RM_NetLink> route = comps.RouteIn(c, src, dst);
						if (RouteDeadBump(map, route))
						{
							continue;
						}
						// L1 (§4): remove from the source, add to the destination, put back on a refusal; credit only a committed move
						if (RM_LiquidTransfer.Move(n, RM_TransferLeg.Store(k => src.CanProvide(k), k => src.TryRemoveLiquid(k), k => src.TryAddLiquid(liquid, k)),
							RM_TransferLeg.Store(k => dst.CanAccept(liquid, k), k => dst.TryAddLiquid(liquid, k), k => dst.TryRemoveLiquid(k)), out RM_MoveOutcome mv) > 0)
						{
							CreditRoute(map, route, liquid, mv.Moved, RM_PumpMath.CycleTicks, FillFrom(dst, liquid));   // credit site: tank settle
							SettledUnits += mv.Moved;
							sentById[src.thingIDNumber] = (sentById.TryGetValue(src.thingIDNumber, out int s0) ? s0 : 0) + mv.Moved;
							recvById[dst.thingIDNumber] = (recvById.TryGetValue(dst.thingIDNumber, out int r0) ? r0 : 0) + mv.Moved;
						}
						if (mv.Lost > 0)
						{
							Log.ErrorOnce("[FlowWorks] tank settle: " + dst.LabelCap + " refused " + n + " " + liquid?.defName + " and " + src.LabelCap +
								" would not take them back", 0x4F5A71);
						}
					}
				}
			}
		}

		/// <summary>State read (probe, selftests): units Dump tanks drained out of Outflow ends this session.</summary>
		public static int DumpedUnits;

		private sealed class DumpFlow
		{
			public IntVec3 End;
			public int Tick;
			public string Liquid;
			public int Units;
		}

		private static readonly System.Runtime.CompilerServices.ConditionalWeakTable<CompHoseReel, DumpFlow> dumpFlows =
			new System.Runtime.CompilerServices.ConditionalWeakTable<CompHoseReel, DumpFlow>();

		private static void RecordDumpFlow(RM_NetPort port, LiquidDef liquid, int units)
		{
			var flow = dumpFlows.GetValue((CompHoseReel)port.Reel, _ => new DumpFlow());
			flow.End = (IntVec3)port.Cell;
			flow.Tick = Find.TickManager.TicksGame;
			flow.Liquid = liquid.defName;
			flow.Units = units;
		}

		/// <summary>Committed discharge in the latest settle window. Pump transfers have their own meter.</summary>
		internal static (string liquid, int units) RecentDumpFlow(RM_NetPort port)
		{
			if (port.Reel is CompHoseReel reel && dumpFlows.TryGetValue(reel, out DumpFlow flow)
				&& port.Cell is IntVec3 end && end == flow.End && Find.TickManager.TicksGame - flow.Tick < RM_PumpMath.CycleTicks)
			{
				return (flow.Liquid, flow.Units);
			}
			return (null, 0);
		}

		/// <summary>Settle step 3 (rev 2 §3.2, §3.5, build step L7): every Dump tank drains slowly, with no pump, out of the Outflow
		/// ends on its networks (reel-id order; an end takes one drain per settle): a whole level into a channel cell that can take
		/// it, or up to DumpUnitsPerCycle onto dry ground as a cleanable spill (RM_LiquidNetKernel.DumpTake). A blocked end (full or
		/// foreign channel, wall, water) moves nothing. With no Outflow end a Dump tank waits.</summary>
		private static void DumpDrain(Map map, RM_NetComponents comps, List<Building_LiquidTank> dumps)
		{
			if (dumps.Count == 0)
			{
				return;
			}
			RM_MapComponent_Excavation ex = RM_SuperdeepTrap.EngineOf(map);
			var usedEnds = new HashSet<RM_NetPort>();
			int level = RM_PumpMath.TankUnitsPerLevel;
			foreach (Building_LiquidTank tank in dumps.OrderBy(t => t.thingIDNumber))
			{
				using var theftActor = RM_LiquidTheft.As(tank);
				int left = System.Math.Max(0, RM_HoseSettings.DumpUnitsPerCycle);
				foreach (RM_NetComponent c in comps.ComponentsOf(tank))
				{
					if (c.Refused)
					{
						continue;
					}
					foreach (RM_NetPort port in c.Ports.Where(p => p.Role == RM_FreeEndRole.Outflow && p.Reel is CompHoseReel).OrderBy(p => ((CompHoseReel)p.Reel).parent.thingIDNumber))
					{
						if (left <= 0 || tank.Empty || usedEnds.Contains(port) || !(port.Cell is IntVec3 end))
						{
							continue;
						}
						List<RM_NetLink> route = comps.RouteIn(c, tank, port);
						if (RouteDeadBump(map, route))
						{
							continue;
						}
						LiquidDef liquid = tank.storedLiquid;
						if (!OutflowAllows(port, liquid))
						{
							continue;   // this end is set to another liquid: it lets only its own out
						}
						FluidDef fluid = liquid.canalFluid;
						RM_OutletKind kind = RM_LiquidSpill.Outlet(map, ex, end, liquid, fluid, out IntVec3 cell);
						// CANAL_OVERFLOW D2 gravity feed (owner card 2026-10-22): a Dump tank stands above the ground, so against a FULL
						// channel of its water it keeps pushing and the surplus spills over that channel's lip as sheet water (exact
						// probe first; the tank leg is the reversible one). Switch off, or the sheet full: blocked, as before.
						if (kind == RM_OutletKind.Blocked && fluid != null)
						{
							long head = Sheet.RM_MapComponent_Sheet.GravityProbe(map, end, System.Math.Min(left, tank.storedUnits), fluid);
							if (head > 0)
							{
								RM_TransferLeg lip = Sheet.RM_MapComponent_Sheet.SpillLeg(map, end, fluid, RM_SheetMath.Source.Gravity);
								if (RM_LiquidTransfer.Move((int)head, RM_TransferLeg.Store(k => tank.CanProvide(k), k => tank.TryRemoveLiquid(k), k => tank.TryAddLiquid(liquid, k)), lip, out RM_MoveOutcome gm) > 0)
								{
									CreditRoute(map, route, liquid, gm.Moved, RM_PumpMath.CycleTicks, FillFrom(tank, liquid));   // credit site: gravity overflow
									left -= gm.Moved;
									usedEnds.Add(port);
									RecordDumpFlow(port, liquid, gm.Moved);
									DumpedUnits += gm.Moved;
								}
							}
							continue;
						}
						// POND_OUTLET_FIX_REJECTS_FRACTIONAL_ROOM: with exact-level water a pond short of a whole level takes what fits
						int n = kind == RM_OutletKind.Blocked ? 0
							: kind == RM_OutletKind.Body ? (int)RM_LiquidSpill.OutletRoomDl(ex, kind, cell, fluid, System.Math.Min(left, tank.storedUnits))
							: RM_LiquidNetKernel.DumpTake(left, tank.storedUnits, level, RM_LiquidSpill.WholeLevels(kind));
						if (n <= 0)
						{
							continue;
						}
						RM_TransferLeg outlet = RM_LiquidSpill.OutletLeg(map, ex, kind, cell, liquid, fluid);
						if (RM_LiquidTransfer.Move(n, RM_TransferLeg.Store(k => tank.CanProvide(k), k => tank.TryRemoveLiquid(k), k => tank.TryAddLiquid(liquid, k)), outlet, out RM_MoveOutcome mv) > 0)
						{
							CreditRoute(map, route, liquid, mv.Moved, RM_PumpMath.CycleTicks, FillFrom(tank, liquid));   // credit site: dump drain
							left -= mv.Moved;
							usedEnds.Add(port);
							RecordDumpFlow(port, liquid, mv.Moved);
							DumpedUnits += mv.Moved;
						}
					}
				}
			}
		}

		/// <summary>§3.11: a hose between two tanks used to even their levels by itself. Once per map, when such a hose is laid and
		/// no tank has a job, one message says how liquid moves now.</summary>
		private static void TellAboutTankHoses(Map map, int movers)
		{
			if (movers > 0 || toldAboutHoses.TryGetValue(map, out object _))
			{
				return;
			}
			foreach (RM_NetLink l in RM_HoseLinks.For(map).All)
			{
				if (l.A is Building_LiquidTank a && l.B is Building_LiquidTank && a.Faction == Faction.OfPlayer)
				{
					toldAboutHoses.Add(map, "told");
					Messages.Message("RMFlow_TankJobsMessage".Translate(), a, MessageTypeDefOf.NeutralEvent, historical: false);
					return;
				}
			}
		}
	}

	/// <summary>
	/// RM_HoseLinks (FINAL §3.1 "Index"; L2: kept per topology revision): every LIVE flexible hose on a map as a net conductor.
	/// A reel R contributes one link inlet(R) - far(R):
	///   inlet(R) = R itself as a RELAY vertex when other hoses end on R's intake (FeedersOf), else R's coupled neighbour when it
	///              has a hydraulic role; the reel footprint otherwise never conducts;
	///   far(R)   = the next reel when R's hose ends on its intake (a relay vertex), else what the free end couples to, when it
	///              has a hydraulic role, else -- a free end with a role (rev 2 §3.4; Capped until build step L5 adds the
	///              gizmo) -- a PORT of the hose's component.
	/// Live = hoses enabled, R Laid (Dropped and every carry/wind state carry nothing), R's lay non-null (a refused lay carries
	/// nothing), both ends spawned.
	/// The link list is rebuilt only when its SIGNATURE changes (each live reel's id, inlet and far identity, read from the
	/// reels' own 60-tick port caches and the relay index): that check is the backstop that bumps the map's topology revision
	/// for any reel state, port or coupling change nobody announced (G11). Nothing else is rebuilt per tick.
	/// HOSE_INVALIDATION_REWIRE_EVENT_DRIVEN part (b): the per-reel (inlet, far) reads are memoised in RM_HoseLinkCache. A reel
	/// is re-read only when a global input changed (settings, relay index, drawbridge leaves, a topology bump not ours), its own
	/// key changed (carry, lay, far, role, its port / free-end re-read serial), a thing its last read touched despawned, or its
	/// phased 60-tick audit came due (the window its own port and free-end caches go stale in). The signature fold and the
	/// rebuild rule are unchanged; they run over the memoised ids.
	/// </summary>
	public sealed class RM_HoseLinks
	{
		private static readonly Dictionary<Map, RM_HoseLinks> byMap = new Dictionary<Map, RM_HoseLinks>();
		private readonly Map map;
		private int checkedTick = int.MinValue;
		private ulong sig;
		private bool built;
		private readonly RM_HoseLinkCache cache = new RM_HoseLinkCache();
		private readonly List<CompHoseReel> scratch = new List<CompHoseReel>();
		private int revSeen = int.MinValue;
		private long foreignBumps;

		/// <summary>Debug / A-B: evaluate every reel on every Refresh (the pre-cache walk).</summary>
		internal static bool FullWalk;
		/// <summary>State read: reel evaluations / skips by the slot cache this session (probe perf row).</summary>
		public static long SlotEvals, SlotSkips;
		private readonly List<RM_NetLink> all = new List<RM_NetLink>();
		private readonly Dictionary<object, List<RM_NetLink>> at = new Dictionary<object, List<RM_NetLink>>();
		private static readonly List<RM_NetLink> None = new List<RM_NetLink>();

		/// <summary>State read: link-list rebuilds this session (the probe's perf row); signature checks are not counted.</summary>
		public static int Rebuilds;

		/// <summary>L5 (rev 2 §3.4): the role of a reel's free end in force (Capped with free-end roles off in Mod Settings).</summary>
		public static RM_FreeEndRole FreeEndRole(CompHoseReel r) => RM_HoseSettings.freeEndRolesEnabled ? r.freeEndRole : RM_FreeEndRole.Capped;

		private RM_HoseLinks(Map map)
		{
			this.map = map;
		}

		/// <summary>Drop the link indexes of maps that are gone (C1-F2).</summary>
		public static void PruneDeadMaps()
		{
			foreach (Map m in byMap.Keys.Where(k => Find.Maps == null || !Find.Maps.Contains(k)).ToList())
			{
				byMap.Remove(m);
			}
		}

		public static RM_HoseLinks For(Map map)
		{
			if (!byMap.TryGetValue(map, out RM_HoseLinks l))
			{
				PruneDeadMaps();
				l = byMap[map] = new RM_HoseLinks(map);
			}
			l.Refresh();
			return l;
		}

		public IReadOnlyList<RM_NetLink> All => all;

		public IList<RM_NetLink> At(object v)
		{
			return v != null && at.TryGetValue(v, out List<RM_NetLink> l) ? l : None;
		}

		/// <summary>The eligibility predicate, re-run on a route's links at transfer time (FINAL §3.5). A hose whose corridor moved
		/// and whose replan has not answered (CompHoseReel.replanPending, HOSE_RECHECK_TAME_REPLAN_OFF_TICK) carries nothing.</summary>
		public bool Live(RM_NetLink l)
		{
			return l?.Reel is CompHoseReel r && Eligible(r) && !r.replanPending && !Pits.RM_Drawbridges.HoseCut(r) && Spawned(l.A) && Spawned(l.B);
		}

		private static bool Spawned(object v)
		{
			if (v is Thing t)
			{
				return t.Spawned;
			}
			if (v is CompHoseReel r)
			{
				return r.parent.Spawned;
			}
			return v is IntVec3 || v is RM_NetPort;
		}

		internal static bool Eligible(CompHoseReel r)
		{
			return RM_HoseSettings.enabled && r?.parent != null && r.parent.Spawned && r.carry == HoseCarryState.Laid && r.lay != null;
		}

		private static long IdOf(object v)
		{
			if (v is Thing t)
			{
				return t.thingIDNumber;
			}
			if (v is CompHoseReel r)
			{
				return -1L - r.parent.thingIDNumber;
			}
			if (v is IntVec3 c)
			{
				return ((long)c.x << 40) ^ ((long)c.z << 20) ^ 0x5A5AL;
			}
			if (v is RM_NetPort p)
			{
				return ((long)(p.Cell is IntVec3 pc ? pc.x * 7919 + pc.z : 0) << 8) ^ (long)p.Role ^ 0x7E57L;
			}
			return 0;
		}

		/// <summary>The (inlet, far) of reel r if it forms a live link now, else false.</summary>
		private static bool Ends(RM_MapComponent_Hoses comp, CompHoseReel r, out object inlet, out object far, out Thing bodyPort, out Thing endPort)
		{
			inlet = far = null;
			bodyPort = endPort = null;
			if (!Eligible(r))
			{
				return false;
			}
			// DRAWBRIDGE_HOSE_FIX_STAYS_LINKED_RAISED: a hose over a raised leaf is cut (HoseEnds.Read: no end). Read it here, before
			// the relay and before a null end is taken for a free Intake/Outflow port, or the cut hose keeps moving liquid.
			if (Pits.RM_Drawbridges.HoseCut(r))
			{
				return false;
			}
			if (comp.IsFed(r))
			{
				inlet = r;
			}
			else
			{
				Thing p = bodyPort = r.Port();
				if (p != null && RM_LiquidNet.RoleOfThing(p) != RM_NetRole.None)
				{
					inlet = RM_LiquidNet.VertexOf(p);
				}
			}
			CompHoseReel relay = comp.FeedsInto(r);
			if (relay != null)
			{
				far = relay;
			}
			else
			{
				HoseFreeEnd e = r.FreeEnd();
				endPort = e.Port;
				if (e.Port != null && RM_LiquidNet.RoleOfThing(e.Port) != RM_NetRole.None)
				{
					far = RM_LiquidNet.VertexOf(e.Port);
				}
				else if (e.Port == null)
				{
					RM_FreeEndRole role = FreeEndRole(r);
					if (role != RM_FreeEndRole.Capped)
					{
						far = new RM_NetPort { Reel = r, Cell = r.far, Role = role };
					}
				}
			}
			return inlet != null && far != null && Spawned(inlet) && Spawned(far) && !Equals(inlet, far);
		}

		// HOSELINKS_REFRESH_DIAGNOSE_MAP0_TICK_SPIKE: the Refresh profile ProofTiming reads (main thread only)
		private static int pCalls, pGcCalls;
		private static double pTotalMs, pMaxMs, pGcMs;
		private static long pFindsSum, pReadsSum;
		private static string pMax = "-";

		private void Refresh()
		{
			int now = Find.TickManager?.TicksGame ?? 0;
			if (built && checkedTick == now)
			{
				return;
			}
			checkedTick = now;
			int finds0 = RimMandrake.FlowWorks.Hose.HosePorts.FindCalls, reads0 = RimMandrake.FlowWorks.Hose.HoseEnds.ReadCalls;
			int gc0 = System.GC.CollectionCount(0);
			long t0 = System.Diagnostics.Stopwatch.GetTimestamp();
			int reels = RefreshCore(now);
			double ms = (System.Diagnostics.Stopwatch.GetTimestamp() - t0) * 1000.0 / System.Diagnostics.Stopwatch.Frequency;
			int finds = RimMandrake.FlowWorks.Hose.HosePorts.FindCalls - finds0, reads = RimMandrake.FlowWorks.Hose.HoseEnds.ReadCalls - reads0;
			int gc = System.GC.CollectionCount(0) - gc0;
			pCalls++;
			pTotalMs += ms;
			pFindsSum += finds;
			pReadsSum += reads;
			if (gc > 0)
			{
				pGcCalls++;
				pGcMs += ms;
			}
			if (ms > pMaxMs)
			{
				System.Globalization.CultureInfo inv = System.Globalization.CultureInfo.InvariantCulture;
				pMaxMs = ms;
				pMax = ms.ToString("0.00", inv) + ":map" + map.Index + ":reels" + reels + ":finds" + finds + ":reads" + reads + ":gc" + gc + ":t" + now;
			}
		}

		/// <summary>"HLTIME calls=n meanMs= maxMs= max=[ms:mapN:reelsN:findsN:readsN:gcN:tN] gcCalls=n gcMs= findsMean= readsMean="
		/// over every map's Refresh since the last "reset" (HOSELINKS_REFRESH_DIAGNOSE_MAP0_TICK_SPIKE).</summary>
		public static string ProofTiming(string arg)
		{
			if ((arg ?? "").Contains("reset"))
			{
				pCalls = pGcCalls = 0;
				pTotalMs = pMaxMs = pGcMs = 0;
				pFindsSum = pReadsSum = 0;
				pMax = "-";
			}
			System.Globalization.CultureInfo inv = System.Globalization.CultureInfo.InvariantCulture;
			return "HLTIME calls=" + pCalls + " meanMs=" + (pCalls == 0 ? 0 : pTotalMs / pCalls).ToString("0.000", inv) + " maxMs=" + pMaxMs.ToString("0.00", inv)
				+ " max=[" + pMax + "] gcCalls=" + pGcCalls + " gcMs=" + pGcMs.ToString("0.0", inv)
				+ " findsMean=" + (pCalls == 0 ? 0 : (double)pFindsSum / pCalls).ToString("0.00", inv)
				+ " readsMean=" + (pCalls == 0 ? 0 : (double)pReadsSum / pCalls).ToString("0.00", inv);
		}

		/// <summary>The Refresh body; returns the number of reels on the map (walked or skipped).
		/// HOSE_INVALIDATION_REWIRE_EVENT_DRIVEN (b): a reel's Ends is re-read only when its slot is due (RM_HoseLinkCache: the
		/// global fold, its key, a watched thing gone or down, or its 60-tick phased audit); the links are re-diffed only when a
		/// slot's (ok, inlet id, far id) changed and the old signature rule then also differs.</summary>
		private int RefreshCore(int now)
		{
			RM_MapComponent_Hoses comp = map.GetComponent<RM_MapComponent_Hoses>();
			// a copy (reused, no allocation): IsFed / FeedsInto may rebuild the relay index (and its order list) mid-loop
			scratch.Clear();
			if (comp != null && RM_HoseSettings.enabled)
			{
				scratch.AddRange(comp.OrderedReels());
			}
			int rev = RM_LiquidNet.RevisionOf(map);
			if (rev != revSeen)
			{
				revSeen = rev;
				foreignBumps++;
			}
			bool every = cache.Begin(scratch.Count, GlobalKey(foreignBumps)) || FullWalk;
			bool changed = false;
			for (int i = 0; i < scratch.Count; i++)
			{
				CompHoseReel r = scratch[i];
				int id = r.parent.thingIDNumber;
				if (!cache.Due(every, i, KeyOf(r), Gone(i), now, id))
				{
					SlotSkips++;
					continue;
				}
				SlotEvals++;
				bool ok = Ends(comp, r, out object inlet, out object far, out Thing bodyPort, out Thing endPort);
				// the key is taken after Ends: a port / free-end re-read inside it bumps the reel's serial, and this read saw it
				changed |= cache.Store(i, KeyOf(r), now, id, ok, inlet, ok ? IdOf(inlet) : 0, far, ok ? IdOf(far) : 0, bodyPort, endPort, Down(bodyPort) || Down(endPort));
			}
			if (!cache.End(changed) && built)
			{
				return scratch.Count;
			}
			// the old signature rule, folded over the memoised ids (no Ends call)
			ulong h = RM_LiquidNetKernel.SigSeed ^ (RM_HoseSettings.enabled ? 1UL : 0UL);
			for (int i = 0; i < scratch.Count; i++)
			{
				if (cache.Ok(i))
				{
					h = RM_LiquidNetKernel.SigStep(h, scratch[i].parent.thingIDNumber, cache.InletId(i), cache.FarId(i));
				}
			}
			if (built && h == sig)
			{
				return scratch.Count;
			}
			sig = h;
			bool first = !built;
			built = true;
			Rebuilds++;
			var ends = new List<KeyValuePair<object, KeyValuePair<object, object>>>();
			for (int i = 0; i < scratch.Count; i++)
			{
				if (cache.Ok(i))
				{
					ends.Add(new KeyValuePair<object, KeyValuePair<object, object>>(scratch[i], new KeyValuePair<object, object>(cache.Inlet(i), cache.Far(i))));
				}
			}
			// LIQUIDNET_REBUILD_SHRINK_TO_AFFECTED: an unchanged reel keeps its link object and the net's delta records the rest, so
			// only the components a changed hose touches rebuild. A first build (no old list to diff) rebuilds everything.
			List<RM_NetLink> next = RM_NetLinkDiff.Relink(all, ends, first ? null : RM_LiquidNet.LinkDelta(map), v => v is Thing);
			all.Clear();
			at.Clear();
			foreach (RM_NetLink l in next)
			{
				all.Add(l);
				Add(l.A, l);
				Add(l.B, l);
			}
			if (first)
			{
				RM_LiquidNet.Bump(map);
			}
			else
			{
				RM_LiquidNet.BumpLinks(map);
			}
			revSeen = RM_LiquidNet.RevisionOf(map);   // our own bump is no foreign change
			return scratch.Count;
		}

		/// <summary>Everything Ends reads that is not per reel: a change re-reads every reel.</summary>
		private ulong GlobalKey(long foreign)
		{
			ulong g = RM_HoseLinkCache.Mix(RM_LiquidNetKernel.SigSeed, RM_HoseSettings.enabled ? 1 : 0);
			g = RM_HoseLinkCache.Mix(g, RM_HoseSettings.freeEndRolesEnabled ? 1 : 0);
			g = RM_HoseLinkCache.Mix(g, RM_MachinerySettings.liquidTheftEnabled ? 1 : 0);
			g = RM_HoseLinkCache.Mix(g, RM_MachinerySettings.universalPipesEnabled ? 1 : 0);
			g = RM_HoseLinkCache.Mix(g, RM_MachinerySettings.pipePolesEnabled ? 1 : 0);
			g = RM_HoseLinkCache.Mix(g, RM_MapComponent_Hoses.RelayVersion);         // laid ends, footprints, drawbridge toggles (InvalidateEnds)
			g = RM_HoseLinkCache.Mix(g, RM_MapComponent_Hoses.RelayIndexBuilds);     // the relay index (IsFed / FeedsInto) was rebuilt
			g = RM_HoseLinkCache.Mix(g, Pits.RM_Drawbridges.ToggleCount);
			g = RM_HoseLinkCache.Mix(g, Pits.RM_Drawbridges.RaisedLeafCount(map));    // HoseCut's gate; a leaf built raised toggles nothing
			return RM_HoseLinkCache.Mix(g, foreign);                                 // pipes / tanks / factions changed (topology bump)
		}

		/// <summary>Everything Ends reads from the reel itself, plus the serial its port / free-end caches bump on a changed re-read.</summary>
		private static ulong KeyOf(CompHoseReel r)
		{
			ulong k = RM_HoseLinkCache.Mix(RM_LiquidNetKernel.SigSeed, r.parent.thingIDNumber);
			k = RM_HoseLinkCache.Mix(k, (long)r.carry);
			k = RM_HoseLinkCache.Mix(k, (r.laid ? 1 : 0) | (r.parent.Spawned ? 2 : 0));
			k = RM_HoseLinkCache.Mix(k, r.lay == null ? 0 : System.Runtime.CompilerServices.RuntimeHelpers.GetHashCode(r.lay) + 1L);
			k = RM_HoseLinkCache.Mix(k, r.trail == null ? 0 : System.Runtime.CompilerServices.RuntimeHelpers.GetHashCode(r.trail) * 4096L + r.trail.Count + 1);
			k = RM_HoseLinkCache.Mix(k, ((long)r.far.x << 32) ^ (uint)r.far.z);
			k = RM_HoseLinkCache.Mix(k, (long)r.freeEndRole);
			return RM_HoseLinkCache.Mix(k, r.linkInputSerial);
		}

		/// <summary>A thing slot i's last read used (its ends, its body port, its free end's port) has despawned since.</summary>
		private bool Gone(int i)
		{
			if (i >= cache.Count)
			{
				return true;
			}
			return (cache.Ok(i) && (!Spawned(cache.Inlet(i)) || !Spawned(cache.Far(i))))
				|| (cache.WatchA(i) is Thing a && !a.Spawned) || (cache.WatchB(i) is Thing b && !b.Spawned);
		}

		/// <summary>A thing the read saw already despawned: it may respawn with no key change (the slot stays due until then).</summary>
		private static bool Down(Thing t)
		{
			return t != null && !t.Spawned;
		}

		private void Add(object v, RM_NetLink l)
		{
			if (!at.TryGetValue(v, out List<RM_NetLink> list))
			{
				at[v] = list = new List<RM_NetLink>();
			}
			list.Add(l);
		}
	}

	/// <summary>
	/// MAP_STATICS_PRUNE_GHOST_MAPS: FlowWorks keeps several static per-Map tables (net state, rotation, hose links, pit
	/// path grids with persistent NativeArrays, the dig-find pool). Each prunes dead maps on a miss, but a removed quest map
	/// would stay referenced while the home map keeps hitting. This empty component prunes them all when any map is removed
	/// (MapComponentUtility.MapRemoved runs after Game.maps drops it) and when a map finishes loading (a game reload never
	/// runs MapRemoved for the old game's maps). It saves nothing.
	/// </summary>
	public class RM_MapComponent_FlowStatics : MapComponent
	{
		public RM_MapComponent_FlowStatics(Map map) : base(map)
		{
		}

		public override void FinalizeInit()
		{
			base.FinalizeInit();
			PruneAll();
		}

		public override void MapRemoved()
		{
			base.MapRemoved();
			PruneAll();
		}

		public static void PruneAll()
		{
			RM_LiquidNet.PruneDeadMaps();
			RM_PitPathing.PruneDeadMaps();
			RM_DigDiscovery.PruneDeadMaps();
			Swimming.RM_SwimPathing.PruneDeadMaps();
		}
	}

	/// <summary>L2 (rev 2 §3.1): a pipe, tank or machine spawning or despawning bumps its map's topology revision. Building is
	/// patched (not Thing), so the cost is one cached per-def lookup per building spawn.</summary>
	[HarmonyLib.HarmonyPatch(typeof(Building), nameof(Building.SpawnSetup))]
	[RimMandrake.Shared.PatchFeature("Universal pipes", typeof(RM_MachinerySettings), "universalPipesEnabled")]
	public static class RM_Patch_NetTopologySpawn
	{
		public static void Postfix(Building __instance, Map map)
		{
			if (RM_LiquidNet.ChangesTopology(__instance))
			{
				RM_LiquidNet.BumpAt(map, __instance, __instance.OccupiedRect());
			}
		}
	}

	/// <summary>L9: a tank or machine changing hands (claimed, captured) changes whether it joins (liquid theft off): bump.</summary>
	[HarmonyLib.HarmonyPatch(typeof(Thing), nameof(Thing.SetFaction))]
	[RimMandrake.Shared.PatchFeature("Universal pipes", typeof(RM_MachinerySettings), "universalPipesEnabled")]
	public static class RM_Patch_NetTopologyFaction
	{
		public static void Postfix(Thing __instance)
		{
			if (__instance is Building && __instance.Spawned && RM_LiquidNet.ChangesTopology(__instance))
			{
				RM_LiquidNet.BumpAt(__instance.Map, __instance, __instance.OccupiedRect());
			}
		}
	}

	[HarmonyLib.HarmonyPatch(typeof(Building), nameof(Building.DeSpawn))]
	[RimMandrake.Shared.PatchFeature("Universal pipes", typeof(RM_MachinerySettings), "universalPipesEnabled")]
	public static class RM_Patch_NetTopologyDespawn
	{
		public static void Prefix(Building __instance, out KeyValuePair<Map, CellRect> __state)
		{
			__state = new KeyValuePair<Map, CellRect>(__instance.Map, __instance.OccupiedRect());
		}

		public static void Postfix(Building __instance, KeyValuePair<Map, CellRect> __state)
		{
			if (RM_LiquidNet.ChangesTopology(__instance) || RM_LiquidNet.IsOutsideOrigin(__state.Key, __instance))
			{
				RM_LiquidNet.BumpAt(__state.Key, __instance, __state.Value);
			}
		}
	}
}

namespace RimMandrake.FlowWorks.Machinery
{
	/// <summary>RIMMANDRAKE_TELL_LIQUID_IN_EACH_FLOWWORKS_PIPE_AND_FOUNTAIN: every pipe, pump, intake, monitor, fountain and fitting
	/// (RM_LiquidNet.RoleOfKind, the net's own decider) says what liquid is on its pipe network. Building does not override
	/// GetInspectString, so this one postfix reaches each of them, including the ones whose override calls base. Tanks tell their
	/// own stock and are skipped. A readout, not a mechanic: no switch of its own; with universal pipes off (Mod Settings) a pipe
	/// carries nothing and gives no line.</summary>
	[HarmonyLib.HarmonyPatch(typeof(ThingWithComps), nameof(ThingWithComps.GetInspectString))]
	public static class RM_Patch_NetLiquidInspectLine
	{
		[HarmonyLib.HarmonyPostfix]
		public static void Postfix(ThingWithComps __instance, ref string __result)
		{
			if (__instance == null || !__instance.Spawned || __instance is Pawn)
			{
				return;
			}
			RM_NetRole kind = RM_LiquidNet.RoleOfKind(__instance);
			if (kind == RM_NetRole.None || kind == RM_NetRole.Tank || (kind == RM_NetRole.Pipe && !RM_MachinerySettings.universalPipesEnabled))
			{
				return;
			}
			string line = RM_LiquidNet.NetLiquidLineOf(__instance);
			if (!string.IsNullOrEmpty(line))
			{
				__result = string.IsNullOrEmpty(__result) ? line : __result + "\n" + line;
			}
		}
	}
}
