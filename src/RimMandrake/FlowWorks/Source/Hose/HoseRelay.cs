using System;
using System.Collections.Generic;
using RimMandrake.Shared.Slack;

namespace RimMandrake.FlowWorks.Hose
{
    /// <summary>
    /// Round 6 (owner 2026-10-04: "So if the hose can only reach 30 cells, how does the player go farther? Maybe they place
    /// another reel out there to connect to? If so we should show that working."). Verse-free rules of a RELAY: a hose that
    /// ends at another reel's intake feeds that reel, which lays its own hose onward.
    ///   * intake: a cell just outside the relay's footprint across one of its SIDE edges (never a corner), like a pipe or
    ///     tank coupled to a reel (HosePortRule). The hose ends on the shared edge, a coupling pointing into the relay.
    ///   * which intake: the walkable one whose centre is nearest the feeding reel's mouth; ties in side order E, N, W, S,
    ///     then the lowest cell along that side.
    ///   * a reel feeds the relay whose intake cell its laid free end is on (derived, never saved; two candidates -> the
    ///     lowest index given, the caller passes them in thing-id order).
    ///   * each hose keeps its own length cap, route search, re-route and retract: nothing about a hose changes because
    ///     it is in a chain.
    ///   * a chain may not loop back on itself (refused at lay time; ignored by the flow read).
    /// </summary>
    public static class HoseRelay
    {
        /// <summary>Work counter (review S1 perf test): how many times a reel's intake cells were enumerated.</summary>
        public static long IntakeCellCalls;

        /// <summary>The relay's intake cells, in side order E, N, W, S and along each side.</summary>
        internal static List<Cell> IntakeCells(HoseReelRect relay)
        {
            var o = new List<Cell>();
            IntakeCellsInto(relay, o);
            return o;
        }

        /// <summary>HOSE_TICK_REBUILD_ZERO_ALLOC: <see cref="IntakeCells"/> into a list the caller reuses (same cells, same order:
        /// each side in SideOrder, its edge ascending, stepped out), so a relay-index rebuild allocates nothing per reel.</summary>
        internal static void IntakeCellsInto(HoseReelRect relay, List<Cell> o)
        {
            IntakeCellCalls++;
            o.Clear();
            foreach (Cell s in HosePortRule.SideOrder)
            {
                if (s.X != 0) { int x = s.X > 0 ? relay.X0 + relay.W - 1 : relay.X0; for (int z = relay.Z0; z < relay.Z0 + relay.H; z++) o.Add(new Cell(x + s.X, z)); }
                else { int z = s.Z > 0 ? relay.Z0 + relay.H - 1 : relay.Z0; for (int x = relay.X0; x < relay.X0 + relay.W; x++) o.Add(new Cell(x, z + s.Z)); }
            }
        }

        internal static bool IsIntakeOf(HoseReelRect relay, Cell c) => IntakeCells(relay).Contains(c);

        /// <summary>REEL_LINK_FIX_IGNORES_THE_OBVIOUS_PORT (owner walk 2026-10-23: the hose went "to the western on the right,
        /// overlapping its handle and ignoring where it has an obvious hose connector"): the cells a NEW link may end on. A 2x2
        /// reel's art draws ONE hose connector, its brass nozzle, on the side it faces (HoseReelRect.Outward); the other three
        /// sides are its crank, drum and frame. So a nozzled relay offers only the two cells in front of its nozzle (both couple
        /// to the drawn nozzle, DrawnEnd); any other footprint offers every intake cell. Recognition of an existing link
        /// (IsIntakeOf / RelayOf) still reads all sides, so a hose laid before this rule keeps feeding.</summary>
        internal static List<Cell> PortCells(HoseReelRect relay)
        {
            if (!relay.HasNozzle) return IntakeCells(relay);
            V2 o = relay.Outward.Value;
            var s = new Cell((int)Math.Round(o.X), (int)Math.Round(o.Z));
            var l = new List<Cell>();
            foreach (Cell e in relay.EdgeCells(s)) l.Add(e + s);
            return l;
        }

        /// <summary>The intake a hose from <paramref name="fromMouth"/> ends on (one of <see cref="PortCells"/>, the nearest),
        /// or false when every one is blocked.</summary>
        internal static bool TryIntake(HoseReelRect relay, V2 fromMouth, Func<Cell, bool> walkable, out Cell intake)
        {
            intake = new Cell(0, 0);
            double best = double.MaxValue;
            bool found = false;
            foreach (Cell c in PortCells(relay))
            {
                if (walkable != null && !walkable(c)) continue;
                double d = V2.Dist(c.Centre, fromMouth);
                if (d < best - 1e-9) { best = d; intake = c; found = true; }
            }
            return found;
        }

        /// <summary>The unit step from the intake cell into the relay (zero when the cell is not an intake).</summary>
        internal static Cell SideInto(HoseReelRect relay, Cell intake)
        {
            foreach (Cell s in HosePortRule.SideOrder)
                foreach (Cell e in relay.EdgeCells(s))
                    if (e + s == intake) return new Cell(-s.X, -s.Z);
            return new Cell(0, 0);
        }

        /// <summary>Where the hose ends: the midpoint of the edge the intake cell shares with the relay.</summary>
        internal static V2 IntakePoint(HoseReelRect relay, Cell intake)
        {
            Cell d = SideInto(relay, intake);
            return intake.Centre + new V2(d.X * 0.5, d.Z * 0.5);
        }

        /// <summary>Round 7 (owner, station 42: "pipe does NOT hook up properly to the next reel station"): where the hose
        /// that ends on <paramref name="intake"/> is DRAWN to, and the direction its last stretch and end coupling point
        /// (into the relay). On a 2x2 reel: from the west, the art's one brass inlet (the coupling's face meets the inlet's
        /// face, both west cells); from the east, north or south, the place along that cell's half of the edge where the
        /// drawn reel comes closest to the edge, the coupling's face on the drawn outline (ReelIntakeGeometry, measured
        /// per look and per art: <paramref name="deployed"/> = the relay has laid its own hose). Always within
        /// <see cref="EndTolerance"/> of the footprint edge. Any other footprint: the edge midpoint (IntakePoint).</summary>
        internal static V2 DrawnEnd(HoseReelRect relay, Cell intake, string look, bool deployed, out V2 inward)
        {
            Cell d = SideInto(relay, intake);
            inward = new V2(d.X, d.Z);
            if (relay.W != 2 || relay.H != 2 || (d.X == 0 && d.Z == 0)) return IntakePoint(relay, intake);
            V2 c = relay.Centre;
            double perp, depth;
            // REEL_OUTLET_DECIDE_ALWAYS_GOES_WEST: the side and the edge cell are read in the facing's art frame (ToArt), measured
            // there (REEL_FACINGS_REDRAW_NORTH_SOUTH_OWED: north/south from their own pictures, ReelIntakeGeometry frame by
            // relay.Rot), and turned back (FromArt)
            V2 ca = relay.ToArt(intake.Centre.X - c.X, intake.Centre.Z - c.Z);
            V2 pa;
            if (Math.Abs(ca.X) >= Math.Abs(ca.Z) && ca.X < 0)       // intake on the picture's WEST side (its brass inlet)
            {
                ReelIntakeGeometry.WestInlet(look, deployed, out perp, out depth, relay.Rot);
                pa = new V2(-relay.W / 2.0 - depth, perp);
            }
            else if (Math.Abs(ca.X) >= Math.Abs(ca.Z))              // EAST
            {
                ReelIntakeGeometry.Edge(look, deployed, 0, ca.Z > 0 ? 1 : 0, out perp, out depth, relay.Rot);
                pa = new V2(relay.W / 2.0 + depth, perp);
            }
            else if (ca.Z > 0)                                      // NORTH
            {
                ReelIntakeGeometry.Edge(look, deployed, 1, ca.X > 0 ? 1 : 0, out perp, out depth, relay.Rot);
                pa = new V2(perp, relay.H / 2.0 + depth);
            }
            else                                                    // SOUTH
            {
                ReelIntakeGeometry.Edge(look, deployed, 2, ca.X > 0 ? 1 : 0, out perp, out depth, relay.Rot);
                pa = new V2(perp, -relay.H / 2.0 - depth);
            }
            return c + relay.FromArt(pa.X, pa.Z);
        }

        /// <summary>How far a drawn relay end may sit from the footprint edge (cells): the reel art overhangs or falls short
        /// of its 2x2 footprint, and the hose ends on the drawing, not in the air beside it. 0.35 for the 10-05 art at drawSize
        /// 2.8; the 2026-10-21 art at 2.15 draws up to ~0.7 inside the edge (HOSE_ENDS_FIX_MISSES_THE_PORTS).</summary>
        public const double EndTolerance = 0.75;

        /// <summary>The straight run the hose makes into its end coupling (cells), so the coupling's axis is the intake's.</summary>
        public const double EndStraight = 0.6;

        /// <summary>Signed distance of <paramref name="p"/> from the relay's edge on the side the hose comes in from (+ =
        /// outside), and whether p lies within that edge's span (between its corners).</summary>
        internal static double EdgeOffset(HoseReelRect relay, V2 inward, V2 p, out bool withinSpan)
        {
            V2 o = new V2(-inward.X, -inward.Z);
            if (o.X != 0)
            {
                double edge = o.X > 0 ? relay.X0 + relay.W : relay.X0;
                withinSpan = p.Z > relay.Z0 && p.Z < relay.Z0 + relay.H;
                return (p.X - edge) * o.X;
            }
            double ez = o.Z > 0 ? relay.Z0 + relay.H : relay.Z0;
            withinSpan = p.X > relay.X0 && p.X < relay.X0 + relay.W;
            return (p.Z - ez) * o.Z;
        }

        /// <summary>Index of the relay a hose whose free end is on <paramref name="far"/> feeds, or -1. self is skipped.</summary>
        internal static int RelayOf(Cell far, IList<HoseReelRect> reels, int self)
        {
            for (int i = 0; i < reels.Count; i++)
                if (i != self && IsIntakeOf(reels[i], far)) return i;
            return -1;
        }

        /// <summary>GPT source read 2026-10-06 B10: where a reel's hose WILL end for the loop test: a pending carry order's end
        /// (Deploy or Move) wins over the laid end, so two pending orders cannot close a ring that neither sees laid.</summary>
        public static int IntendedNext(int laidNext, bool pendingEnd, int pendingNext) => pendingEnd ? pendingNext : laidNext;

        /// <summary>True when laying a hose from reel <paramref name="from"/> into relay <paramref name="to"/> would close a
        /// loop: following the chain downstream from <paramref name="to"/> (next(i) = the relay i feeds, -1 = none) reaches
        /// <paramref name="from"/>.</summary>
        public static bool WouldLoop(int from, int to, Func<int, int> next)
        {
            var seen = new HashSet<int>();
            for (int i = to; i >= 0 && seen.Add(i); i = next(i))
                if (i == from) return true;
            return false;
        }

        /// <summary>The reels a chain passes through from <paramref name="start"/> downstream (start first); stops at a loop.</summary>
        public static List<int> Chain(int start, Func<int, int> next)
        {
            var o = new List<int>();
            var seen = new HashSet<int>();
            for (int i = start; i >= 0 && seen.Add(i); i = next(i)) o.Add(i);
            return o;
        }
    }
    /// <summary>
    /// Review S1 (design FINAL §3.1 "Index", G1.17): the relay adjacency of one map, built ONCE in O(reels) and shared by
    /// drawing, Loops, FeedersOf, the debug flow provider and RM_HoseLinks. Inputs are in thing-id order (the relay
    /// tie-break): each reel's footprint, its laid free end (null = not laid) and its debug-flow flag.
    ///   * next(i): the relay i's laid hose ends on (the lowest-index reel other than i with that intake cell), or -1.
    ///   * a laid edge i -> next(i) closes a loop exactly when i lies on a cycle of next (functional graph), so
    ///     Loops(i, next(i)) is a precomputed flag, and Feeders(r) = { j : next(j) = r, j not on a cycle }.
    /// </summary>
    public sealed class HoseRelayIndex
    {
        public int Count { get; private set; }
        private int[] next = new int[0];
        private bool[] onCycle = new bool[0];
        private bool[] debug = new bool[0];
        private List<int>[] feeders = new List<int>[0];
        private byte[] state = new byte[0];
        private readonly List<int> path = new List<int>();
        private readonly Dictionary<Cell, List<int>> intake = new Dictionary<Cell, List<int>>();
        private readonly Stack<List<int>> spare = new Stack<List<int>>();
        private readonly List<Cell> cells = new List<Cell>();
        private static readonly List<int> NoFeeders = new List<int>();

        /// <summary>True when any reel carries the debug-flow flag; with none the debug provider has nothing to say.</summary>
        public bool AnyDebug { get; private set; }

        /// <summary>Work counter: feeder steps the debug provider walked (review S1: an idle map walks none).</summary>
        public static long DebugWalkSteps;

        internal HoseRelayIndex(IList<HoseReelRect> rects, IList<Cell?> laidFar, IList<bool> debugFlag) => Rebuild(rects, laidFar, debugFlag);

        /// <summary>HOSE_TICK_REBUILD_ZERO_ALLOC (live loop 2026-10-28: on map1's 200 reels one rebuild took 13.4 ms with no
        /// collection counted, typically 0.8 ms; the new dictionary, its resizes and ~1600 intake lists were all garbage):
        /// the index rebuilt in place, its arrays, dictionary and lists reused, so a rebuild of the same reel count allocates
        /// nothing. Same result as a new index. The owner (RM_MapComponent_Hoses) keeps two and alternates, so an index a
        /// caller still holds is never rewritten under it by the next rebuild.</summary>
        internal void Rebuild(IList<HoseReelRect> rects, IList<Cell?> laidFar, IList<bool> debugFlag)
        {
            for (int i = 0; i < feeders.Length; i++)
                if (feeders[i] != null) { feeders[i].Clear(); spare.Push(feeders[i]); feeders[i] = null; }
            foreach (List<int> l in intake.Values) { l.Clear(); spare.Push(l); }
            intake.Clear();
            Count = rects.Count;
            AnyDebug = false;
            if (next.Length < Count)
            {
                int cap = Math.Max(Count, next.Length * 2);
                next = new int[cap];
                onCycle = new bool[cap];
                debug = new bool[cap];
                feeders = new List<int>[cap];
                state = new byte[cap];
            }
            else
            {
                Array.Clear(onCycle, 0, Count);
                Array.Clear(state, 0, Count);
            }
            for (int i = 0; i < Count; i++)
            {
                HoseRelay.IntakeCellsInto(rects[i], cells);
                foreach (Cell c in cells)
                {
                    if (!intake.TryGetValue(c, out List<int> l)) intake[c] = l = spare.Count > 0 ? spare.Pop() : new List<int>(1);
                    if (l.Count == 0 || l[l.Count - 1] != i) l.Add(i);
                }
                debug[i] = debugFlag != null && debugFlag[i];
                if (debug[i]) AnyDebug = true;
            }
            for (int i = 0; i < Count; i++) next[i] = laidFar[i].HasValue ? RelayAt(laidFar[i].Value, i) : -1;
            // cycle marking on the functional graph: 0 unvisited, 1 on the current path, 2 finished
            for (int s = 0; s < Count; s++)
            {
                if (state[s] != 0) continue;
                path.Clear();
                int i = s;
                while (i >= 0 && state[i] == 0) { state[i] = 1; path.Add(i); i = next[i]; }
                if (i >= 0 && state[i] == 1)
                    for (int k = path.IndexOf(i); k < path.Count; k++) onCycle[path[k]] = true;
                foreach (int p in path) state[p] = 2;
            }
            for (int j = 0; j < Count; j++)
            {
                int r = next[j];
                if (r < 0 || onCycle[j]) continue;
                if (feeders[r] == null) feeders[r] = spare.Count > 0 ? spare.Pop() : new List<int>();
                feeders[r].Add(j);
            }
        }

        /// <summary>The reel (other than <paramref name="self"/>) with <paramref name="c"/> as an intake cell, or -1.</summary>
        internal int RelayAt(Cell c, int self)
        {
            if (!intake.TryGetValue(c, out List<int> l)) return -1;
            foreach (int i in l) if (i != self) return i;
            return -1;
        }

        /// <summary>The relay reel i's laid hose ends on, or -1 (loops included: this is the raw laid end).</summary>
        public int Next(int i) => i >= 0 && i < Count ? next[i] : -1;

        /// <summary>True when reel i's laid hose closes a loop (Loops(i, Next(i))).</summary>
        public bool OnLoop(int i) => i >= 0 && i < Count && onCycle[i];

        /// <summary>Reels feeding r, ascending (thing-id order), loops excluded.</summary>
        public IReadOnlyList<int> Feeders(int r) => r >= 0 && r < Count && feeders[r] != null ? feeders[r] : NoFeeders;

        /// <summary>HoseRelay.WouldLoop over the laid ends.</summary>
        public bool WouldLoop(int from, int to) => HoseRelay.WouldLoop(from, to, Next);

        /// <summary>HOSE_SIGNAL_TAME_WITH_EXPIRY_TICK: FedByDebug for every reel at once, walked FORWARD from each flagged reel
        /// down next() (O(reels) total, each reel marked once): reach[r] == FedByDebug(r, walkable) for r &lt; Count. A walk stops
        /// on a loop edge, a free end, a reel already marked, or a reel that is not walkable (it is marked, but passes nothing on).</summary>
        public void DebugReach(Func<int, bool> walkable, bool[] reach)
        {
            Array.Clear(reach, 0, Math.Min(reach.Length, Count));
            if (!AnyDebug) return;
            for (int d = 0; d < Count; d++)
            {
                if (!debug[d] || !walkable(d)) continue;
                for (int x = d; !onCycle[x];)
                {
                    int y = next[x];
                    if (y < 0) break;
                    DebugWalkSteps++;
                    if (reach[y]) break;
                    reach[y] = true;
                    if (!walkable(y)) break;
                    x = y;
                }
            }
        }

        /// <summary>The debug provider's chain read: does any reel feeding r down a relay chain carry the debug flag?
        /// <paramref name="walkable"/> = the feeder has a laid hose with a lay (only those pass the flag on).</summary>
        public bool FedByDebug(int r, Func<int, bool> walkable)
        {
            if (!AnyDebug || r < 0 || r >= Count) return false;
            var seen = new HashSet<int> { r };
            var stack = new Stack<int>();
            stack.Push(r);
            while (stack.Count > 0)
                foreach (int f in Feeders(stack.Pop()))
                {
                    DebugWalkSteps++;
                    if (!seen.Add(f) || !walkable(f)) continue;
                    if (debug[f]) return true;
                    stack.Push(f);
                }
            return false;
        }
    }
    /// <summary>
    /// HOSE_JOINTS_REPAIR_ENDS_MISS_THE_NOZZLES (owner 2026-10-22: <i>"I can't even tell what's going on here with the
    /// connnectors. Just look at them!"</i>, then <i>"let's try to fix the connectors"</i>). The ONE place a hose joint's
    /// geometry is decided: where each drawn fitting's face lands, where a link from a pipe/tank/pump beside a reel runs, and
    /// how far a drawn end may sit from its port before the joint check calls it a gap. The draw code (RM_MapComponent_Hoses)
    /// and the live joint check (HoseProbe "joints") both read these, and HoseJointChecks pins them offline. Lives in this
    /// file (compiled by the mod and the SelfTest alike) so no project file had to change.
    ///   * a 2x2 reel has ONE fitting, its brass nozzle (ReelIntakeGeometry.OutletTip, measured per look, art and facing):
    ///     a laid hose's coupling face sits on it; a link from a port in FRONT of the nozzle of a stored reel couples to it too;
    ///   * a port on any other side (behind the crank, above or below the drum), or in front of a reel whose nozzle already
    ///     carries its laid hose, has no fitting to meet: the link runs from the port's centre line in under the reel to its
    ///     centre (PIPE_ENDS_BUILD_MEET_IN_THE_MIDDLE, owner 2026-10-18), hidden by the reel's body, never ending in air and
    ///     never carrying a coupling floating between the two buildings.
    /// </summary>
    public static class HoseJoints
    {
        /// <summary>The joint check's tolerance (cells): a drawn end or fitting face farther than this from the point it must
        /// meet is a gap. 0.05 cell = ~6 px at the closest zoom (114 px/cell): the smallest gap the audit's crops showed was
        /// 0.1.</summary>
        public const double Tolerance = 0.05;

        /// <summary>The centre of a fitting whose working face is at <paramref name="face"/>, pointing along <paramref name="d"/>
        /// (RM_MapComponent_Hoses.Fitting): face + d x centreOff x size. With centreOff = -JoinerFace the drawn coupling's face
        /// (art u 0.46, HO9 pins it) lands exactly on <paramref name="face"/>.</summary>
        internal static V2 FittingCentre(V2 face, V2 d, double centreOff, double size) => face + d * (centreOff * size);

        /// <summary>Where the drawn coupling's face reaches for a fitting centred at <paramref name="centre"/> (the inverse).</summary>
        internal static V2 CouplingFace(V2 centre, V2 d, double size) => centre + d * (HoseMath.JoinerFace * size);

        /// <summary>The laid hose's reel-end coupling: its face point (seated <see cref="HoseReelRect.NozzleSeat"/> into the
        /// laid art's nozzle tip) and its axis (into the reel).</summary>
        internal static V2 NozzleCoupling(HoseReelRect r, out V2 inward)
        {
            inward = -(r.Outward ?? new V2(-1, 0));
            return r.NozzleTip + inward * HoseReelRect.NozzleSeat;
        }

        /// <summary>REEL_NOZZLE_FIX_COUPLER_HIDES_UNDERNEATH (owner walk 2026-10-23: "hose coupler is beneath the drawn open pipe,
        /// nonsensically"): the layer a coupling mating onto a reel's drawn nozzle is drawn on -- vanilla BuildingOnTop (17), above
        /// the reel's own Building layer (15) and its increments, below items and pawns. The hose band (Shadows) put it under the
        /// reel sprite, so the redrawn outlet (the south picture's open bore at the camera) covered the coupling's claws.</summary>
        public const int NozzleFittingLayer = 17;
        internal static double NozzleFittingAltitude => DrawOrder.Alt(NozzleFittingLayer);

        /// <summary>Whether the coupling on a 2x2 reel's nozzle draws on top of the reel (rot: Rot4 int). West, east and south
        /// pictures draw the nozzle in view, so the coupling mates over its tip; the north picture's nozzle is behind the drum,
        /// where the hose comes out from under the reel, so its coupling stays under the sprite.</summary>
        internal static bool NozzleFittingOnTop(int rot) => ((rot % 4) + 4) % 4 != 0;

        /// <summary>A relay feed's end coupling rides on top by the same rule when it ends on the relay's nozzle side (HoseRelay.
        /// PortCells); one on another side (a link laid before REEL_LINK_FIX_IGNORES_THE_OBVIOUS_PORT) stays under the sprite.</summary>
        internal static bool RelayFittingOnTop(HoseReelRect relay, Cell intake) =>
            relay.HasNozzle && NozzleFittingOnTop(relay.Rot) && HoseRelay.PortCells(relay).Contains(intake);

        /// <summary>The STORED art's nozzle tip (a reel that has not laid its hose shows Reel_PumpHookup).</summary>
        internal static V2 StoredNozzleTip(HoseReelRect r)
        {
            ReelIntakeGeometry.OutletTip(r.Look, false, out double dx, out double dz, r.Rot);
            return r.Centre + r.FromArt(dx, dz);
        }

        /// <summary>HOSE_NET_DIAGNOSE_HALF_HOSE_HALF_PIPE (owner's walk 2026-10-22, C7 "one hose net, no pump": "half hose half
        /// pipe"): the link off a PIPE is the pipe itself run on in under the reel, drawn in the pipe's own straight tile; hose
        /// cloth laid over the pipe's cell made one run read hose, pipe, hose. Tanks, pumps and machines keep the cloth feed.</summary>
        internal static bool FeedIsPipe(HosePortKind kind) => kind == HosePortKind.Pipe;

        /// <summary>A feed polyline as straight path segments {0, x0, z0, x1, z1} for LiquidJoinRule.StripQuads.</summary>
        internal static List<double[]> FeedSegments(List<V2> path)
        {
            var o = new List<double[]>();
            if (path == null) return o;
            for (int i = 0; i + 1 < path.Count; i++)
                if (V2.Dist(path[i], path[i + 1]) > 1e-9) o.Add(new[] { 0, path[i].X, path[i].Z, path[i + 1].X, path[i + 1].Z });
            return o;
        }

        /// <summary>The altitude layer the reel's body draws on: vanilla AltitudeLayer.Building (15), the reel def's altitudeLayer.</summary>
        public const int ReelBodyLayer = 15;

        /// <summary>How far under its hose band the feed draws (cells of altitude): below the band's own fittings, which start
        /// at the band (DrawOrder.HoseBaseLift, HoseFittingLift).</summary>
        public const float FeedBelowBand = 0.0008f;

        /// <summary>Bar deployed_reel_hides_feed: the altitude a reel's feed draws at, given its hose band's base altitude
        /// (RM_MapComponent_Hoses passes the lowest band). It stays under <see cref="ReelBodyLayer"/>, so wherever the reel's
        /// picture is opaque it hides the feed.</summary>
        internal static float FeedAltitude(float bandY) => bandY - FeedBelowBand;

        /// <summary>Half the drawn width of a feed: a pipe's bore strip (LiquidJoinRule.BoreHalf) or half the flat hose's
        /// visible width (HoseMath.VisibleWidth, which follows the hose thickness setting).</summary>
        internal static double FeedHalfWidth(HosePortKind kind, double visibleWidth) =>
            FeedIsPipe(kind) ? RimMandrake.FlowWorks.Machinery.LiquidJoinRule.BoreHalf : visibleWidth / 2;

        /// <summary>The step the feed is searched along and across for cover: half a cover-grid cell (ReelCoverGrid.N).</summary>
        internal static double CoverStep => 1.0 / ReelCoverGrid.N;

        /// <summary>Whether the deployed picture of a 2x2 reel hides the feed's whole width at <paramref name="p"/>, the feed
        /// running along <paramref name="dir"/> (a unit vector) with half-width <paramref name="half"/>.</summary>
        internal static bool CrossSectionHidden(HoseReelRect reel, V2 p, V2 dir, double half)
        {
            int n = Math.Max(1, (int)Math.Ceiling(2 * half / CoverStep));
            V2 c = reel.Centre, nrm = new V2(-dir.Z, dir.X);
            for (int i = 0; i <= n; i++)
            {
                V2 q = p + nrm * (-half + 2 * half * i / n);
                if (!ReelCoverGrid.Covered(reel.Look, reel.Rot, q.X - c.X, q.Z - c.Z)) return false;
            }
            return true;
        }

        /// <summary>Whether a feed path's last point is hidden across its whole width by the deployed picture (the probe's
        /// feed_under_reel row and the ReelPort checks read this).</summary>
        internal static bool FeedEndHidden(HoseReelRect reel, List<V2> path, double half)
        {
            if (path == null || path.Count < 2) return false;
            V2 a = path[path.Count - 2], b = path[path.Count - 1];
            double len = V2.Dist(a, b);
            return len > 1e-9 && CrossSectionHidden(reel, b, (b - a) * (1 / len), half);
        }

        /// <summary>
        /// Bar deployed_reel_hides_feed ("the reel's feed pipe is hidden under its base, in every reel look"; owner 2026-11-30:
        /// "a Pipe will be installed into the Reel (draws beneath it's central base, so connection is invisible)"). A feed run
        /// on under a deployed reel to its centre showed through the picture's holes (the Modern frame's open middle, gaps
        /// between drum flanges). This cuts <paramref name="path"/> (a <see cref="ReelFeed"/> path: port centre, shared edge,
        /// then in under the reel) at the first point past the shared edge where the deployed picture covers its whole width
        /// (<see cref="ReelCoverGrid"/>): everything before the cut draws as before; nothing after it was visible except
        /// through holes. Unchanged when the reel is not a 2x2 or no point of the path is covered (nothing to hide it under).
        /// </summary>
        internal static List<V2> HideUnderArt(List<V2> path, HoseReelRect reel, double half)
        {
            if (path == null || path.Count < 2 || !reel.HasNozzle || half <= 0) return path;
            double step = CoverStep / 2;
            // each point is judged across the segment that arrives at it: that is the strip's end if the feed stops there
            for (int i = 0; i + 1 < path.Count; i++)
            {
                V2 a = path[i], b = path[i + 1];
                double len = V2.Dist(a, b);
                if (len < 1e-9) continue;
                V2 dir = (b - a) * (1 / len);
                int n = Math.Max(1, (int)Math.Ceiling(len / step));
                for (int k = i == 0 ? n : 1; k <= n; k++)   // segment 0 runs outside the reel to the shared edge: only its end
                {
                    V2 p = k == n ? b : a + (b - a) * (k / (double)n);
                    if (!CrossSectionHidden(reel, p, dir, half)) continue;
                    var o = new List<V2>();
                    for (int j = 0; j <= i; j++) o.Add(path[j]);
                    o.Add(p);
                    return o;
                }
            }
            return path;
        }

        /// <summary>
        /// The link from a pipe, tank or pump beside a reel's body to the reel (RM_MapComponent_Hoses.DrawFeed).
        /// <paramref name="side"/> = unit step from the reel to <paramref name="contact"/> (the port's cell beside it). Returns
        /// the polyline (from the port's cell centre: a pipe's centre line, or under the tank/pump body) and, when the link
        /// couples to the nozzle, the coupling's face point and axis; onNozzle false = the link runs in under the reel to its
        /// centre and no coupling is drawn. <paramref name="hideHalf"/> &gt; 0 (the feed's drawn half-width, <see cref="FeedHalfWidth"/>;
        /// RM_HoseSettings.reelFeedHidesUnderArt on) ends a feed under the deployed picture where it is first hidden
        /// (<see cref="HideUnderArt"/>); 0 keeps the run to the reel's centre.
        /// </summary>
        internal static List<V2> ReelFeed(HoseReelRect reel, Cell side, Cell contact, bool laid, out bool onNozzle, out V2 face, out V2 axis, double hideHalf = 0)
        {
            V2 p = contact.Centre, s = new V2(side.X, side.Z);
            onNozzle = false;
            face = axis = default(V2);
            V2? outw = reel.Outward;
            if (outw.HasValue && !laid && Math.Abs(outw.Value.X - s.X) < 1e-9 && Math.Abs(outw.Value.Z - s.Z) < 1e-9)
            {
                V2 tip = StoredNozzleTip(reel);
                axis = -s;
                face = tip + axis * HoseReelRect.NozzleSeat;
                // from the port's centre line, square across inside the port's cell to the nozzle's line, then straight in
                V2 jog = side.X != 0 ? new V2(p.X, tip.Z) : new V2(tip.X, p.Z);
                onNozzle = true;
                var l = new List<V2> { p };
                if (V2.Dist(jog, p) > 1e-6) l.Add(jog);
                l.Add(face - axis * 0.02);   // the hose runs into the coupling's back; the coupling face meets the tip
                return l;
            }
            var o = new List<V2> { p };
            double[] stub = RimMandrake.FlowWorks.Machinery.LiquidJoinRule.CentreStub(contact.X, contact.Z, -side.X, -side.Z, reel.X0, reel.Z0, reel.W, reel.H);
            if (stub != null) for (int i = 0; i + 1 < stub.Length; i += 2) o.Add(new V2(stub[i], stub[i + 1]));
            else o.Add(reel.Centre);
            return laid && hideHalf > 0 ? HideUnderArt(o, reel, hideHalf) : o;
        }

        /// <summary>The joint check's one test: distance from a drawn point to the point it must meet, and whether it passes.</summary>
        internal static bool Meets(V2 drawn, V2 port, out double gap)
        {
            gap = V2.Dist(drawn, port);
            return gap <= Tolerance;
        }

        /// <summary>JOINT_GATE_HARDEN_TRUST_THE_DRAWN_BOX (audit F9: "the drawn collar's box must overlap the nozzle/port sprite
        /// box"). The opaque box of a coupling AS DRAWN (RM_MapComponent_Hoses records each one's centre, axis and size): the
        /// Coupling_Bare art runs from the hose entry at the canvas's -X edge (-0.5 size) to its brass face at +JoinerFace size
        /// along <paramref name="d"/>, and is <paramref name="band"/> x size wide (its widest opaque band, HO9 pins both).
        /// Returns the distance from <paramref name="target"/> (the measured nozzle tip or port point) to that box: 0 when the
        /// drawn collar covers the point, so a collar that stops short of the nozzle (audit D9) or floats beside a port reads as
        /// a gap even when the geometry function that placed it says otherwise.</summary>
        internal static double CollarBoxGap(V2 centre, V2 d, double size, double band, V2 target)
        {
            V2 u = d.Norm();
            V2 rel = target - centre;
            double along = rel.X * u.X + rel.Z * u.Z, perp = Math.Abs(rel.X * u.Z - rel.Z * u.X);
            double lo = -0.5 * size, hi = HoseMath.JoinerFace * size, hw = 0.5 * band * size;
            double da = along < lo ? lo - along : along > hi ? along - hi : 0;
            double dp = Math.Max(0, perp - hw);
            return Math.Sqrt(da * da + dp * dp);
        }
    }

    /// <summary>
    /// HOSE_BUILDINGS_FIX_BATTERY_HIDE_AND_SEEK (audit F2/D2: "the hose is going under the battery and wall") and
    /// HOSE_CROSSING_FIX_FLAT_AS_A_PANCAKE (audit F8/D11: two hoses "cross flat, one painted over the other with no lift or
    /// shadow"). The Verse-free half of drawing a laid hose OVER something: which stretches of a drawn pose (arc spans, cells
    /// from its start) lie over a flagged cell (a walk-over building drawn above the hose layer) or over another hose, and the
    /// pose cut to such a span. The draw (RM_MapComponent_Hoses) redraws those stretches above the building layer, or casts a
    /// crossing shadow there, and records the spans so the joint check reads what was drawn. Lives in this file (compiled
    /// by the mod and the SelfTest alike) so no project file had to change.
    /// </summary>
    public static class HoseOverDraw
    {
        /// <summary>Sampling step along the pose (cells).</summary>
        public const double Step = 0.05;
        /// <summary>A building's sprite overhangs its cell a little (a battery's is 1 x 2 on 1 x 2 cells but its outline art
        /// runs to the edge): each span over a building runs this far past the flagged cells at both ends.</summary>
        public const double BuildingMargin = 0.3;
        /// <summary>The altitude layer a hose stretch lying over a walk-over building is redrawn on (vanilla
        /// AltitudeLayer.BuildingOnTop = 17: above Building 15, below Item 18 and every pawn layer), plus the hose's base lift
        /// and its crossing band, so its top (CrossRanks bands + fittings) stays under the Item layer (SelfTest pins it).</summary>
        public const int OverBuildingLayer = 17;

        /// <summary>Arc spans {a0, a1} (sorted, merged, clipped to [0, L]) where the pose's samples satisfy
        /// <paramref name="flagged"/>, each widened by <paramref name="margin"/> at both ends.</summary>
        internal static List<double[]> SpansWhere(IList<V2> pts, Func<V2, bool> flagged, double margin)
        {
            var o = new List<double[]>();
            if (pts == null || pts.Count < 2) return o;
            double[] s = Geo.CumLen(pts);
            double L = s[s.Length - 1];
            if (L < 1e-9) return o;
            int n = Math.Max(1, (int)Math.Ceiling(L / Step));
            double start = -1, last = 0;
            int k = 0;
            for (int i = 0; i <= n; i++)
            {
                double t = L * i / n;
                while (k < s.Length - 2 && s[k + 1] < t) k++;
                double seg = s[k + 1] - s[k];
                V2 p = pts[k] + (pts[k + 1] - pts[k]) * (seg < 1e-12 ? 0 : Geo.Clamp((t - s[k]) / seg, 0, 1));
                if (flagged(p)) { if (start < 0) start = t; last = t; }
                else if (start >= 0) { Add(o, start - margin, last + margin, L); start = -1; }
            }
            if (start >= 0) Add(o, start - margin, last + margin, L);
            return o;
        }

        /// <summary>Spans over cells <paramref name="flagged"/> marks (a walk-over building drawn above the hose).</summary>
        internal static List<double[]> Spans(IList<V2> pts, Func<Cell, bool> flagged, double margin) =>
            SpansWhere(pts, p => flagged(p.Floor), margin);

        /// <summary>Spans where the pose passes within <paramref name="reach"/> of any of <paramref name="lowers"/> (the hoses
        /// drawn beneath it): where the two ribbons overlap, reach = the sum of their half widths.</summary>
        internal static List<double[]> CrossSpans(IList<V2> upper, IList<IList<V2>> lowers, double reach, double margin)
        {
            var near = new List<IList<V2>>();
            if (upper == null || upper.Count < 2 || lowers == null) return new List<double[]>();
            Bounds(upper, out double ux0, out double uz0, out double ux1, out double uz1);
            foreach (IList<V2> q in lowers)
            {
                if (q == null || q.Count < 2) continue;
                Bounds(q, out double x0, out double z0, out double x1, out double z1);
                if (x0 - reach > ux1 || x1 + reach < ux0 || z0 - reach > uz1 || z1 + reach < uz0) continue;
                near.Add(q);
            }
            if (near.Count == 0) return new List<double[]>();
            return SpansWhere(upper, p =>
            {
                foreach (IList<V2> q in near) if (DistToPolyline(p, q) <= reach) return true;
                return false;
            }, margin);
        }

        /// <summary>The pose between arc <paramref name="a0"/> and <paramref name="a1"/> (end points interpolated).</summary>
        internal static List<V2> Slice(IList<V2> pts, double a0, double a1)
        {
            var o = new List<V2>();
            if (pts == null || pts.Count < 2 || a1 <= a0) return o;
            double[] s = Geo.CumLen(pts);
            o.Add(PointAt(pts, s, a0));
            for (int i = 0; i < pts.Count; i++) if (s[i] > a0 + 1e-6 && s[i] < a1 - 1e-6) o.Add(pts[i]);
            o.Add(PointAt(pts, s, a1));
            return o;
        }

        /// <summary>True when arc <paramref name="t"/> lies inside one of <paramref name="spans"/>.</summary>
        internal static bool Covers(IList<double[]> spans, double t)
        {
            if (spans == null) return false;
            foreach (double[] sp in spans) if (t >= sp[0] - 1e-9 && t <= sp[1] + 1e-9) return true;
            return false;
        }

        /// <summary>Distance from <paramref name="p"/> to the polyline <paramref name="q"/> (its nearest segment).</summary>
        internal static double DistToPolyline(V2 p, IList<V2> q)
        {
            double best = double.MaxValue;
            for (int i = 1; i < q.Count; i++)
            {
                double dd = SegDist(p, q[i - 1], q[i]);
                if (dd < best) best = dd;
            }
            return best;
        }

        /// <summary>Distance from <paramref name="p"/> to the segment a-b (HOSE_DRAW_FIX_CROSS_SHADOW_QUADRATIC: one body for
        /// DistToPolyline and the indexed crossing test, so both see bit-identical distances).</summary>
        internal static double SegDist(V2 p, V2 a, V2 b)
        {
            V2 ab = b - a;
            double l2 = ab.X * ab.X + ab.Z * ab.Z;
            double u = l2 < 1e-12 ? 0 : Geo.Clamp(((p.X - a.X) * ab.X + (p.Z - a.Z) * ab.Z) / l2, 0, 1);
            return V2.Dist(a + ab * u, p);
        }

        /// <summary>The point at arc <paramref name="t"/> along the pose (clamped to its ends).</summary>
        internal static V2 PointAtArc(IList<V2> pts, double t) => PointAt(pts, Geo.CumLen(pts), t);

        private static V2 PointAt(IList<V2> pts, double[] s, double t)
        {
            int k = 0;
            while (k < s.Length - 2 && s[k + 1] < t) k++;
            double seg = s[k + 1] - s[k];
            return pts[k] + (pts[k + 1] - pts[k]) * (seg < 1e-12 ? 0 : Geo.Clamp((t - s[k]) / seg, 0, 1));
        }

        internal static void Bounds(IList<V2> q, out double x0, out double z0, out double x1, out double z1)
        {
            x0 = z0 = double.MaxValue; x1 = z1 = double.MinValue;
            foreach (V2 p in q) { x0 = Math.Min(x0, p.X); z0 = Math.Min(z0, p.Z); x1 = Math.Max(x1, p.X); z1 = Math.Max(z1, p.Z); }
        }

        private static void Add(List<double[]> o, double a0, double a1, double L)
        {
            a0 = Math.Max(0, a0); a1 = Math.Min(L, a1);
            if (a1 < a0) return;          // a zero-length span (one flagged sample, no margin) is kept: Covers still sees it
            if (o.Count > 0 && a0 <= o[o.Count - 1][1] + 1e-9) { o[o.Count - 1][1] = Math.Max(o[o.Count - 1][1], a1); return; }
            o.Add(new[] { a0, a1 });
        }
    }
}
